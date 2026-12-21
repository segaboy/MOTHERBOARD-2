"""Arrange US song events for the Genesis and TurboGrafx-16 at build time.

The original score stays in the user's image. Only the private cartridge
contains notes. A single ROM window holds the sector maps, encounter table,
intros and loop bodies. All timing is relative to the 30 Hz audio tag.
"""
from collections import defaultdict
from dataclasses import replace
from math import log10
from statistics import median
from pathlib import Path
from struct import unpack_from

from battle import _GROUPS
from patches import Kits, Patches, PAGES
from timbre import instruments
from score import battle_id, decode, field_map, playback_pitch

BASE = 0xfc0000
SIZE = 0x40000
HZ = 30

# Each row selects the actual per-sector music using flags set at the
# corresponding story checkpoint. NIGHT includes Ness's house flag.
NIGHT = (11, 533)
DAY = (104, 422)
STAGES = (NIGHT, NIGHT+(18,), DAY, DAY+(71,), DAY+(71, 544),
          DAY+(71, 544, 149), DAY+(71, 544, 149, 73))


def allocation(events):
    """Keep a source part on one hardware voice through the whole song."""
    parts = [[e for e in events if e.voice == i] for i in range(8)]
    notes = [[e for e in part if not e.drum and e.velocity] for part in parts]
    sounding = [i for i in range(8) if notes[i]]
    fm = []
    if sounding:
        # FM keeps a clear, rounded low line. Give the most prominent
        # upper line the second operator pair and percussion the third.
        # A two-note pickup on a drum part should not win the bass slot.
        weight = {i: sum(e.end-e.start for e in notes[i]) for i in sounding}
        regular = [i for i in sounding if weight[i] >= max(weight.values())*.20]
        fm.append(min(regular, key=lambda i: median(e.pitch for e in notes[i])))
    if len(sounding) > 1:
        def prominence(i):
            return sum(e.velocity * min(.45, e.end-e.start) * (1 if e.pitch >= 55 else .4)
                       for e in notes[i])
        fm.append(max((i for i in sounding if i not in fm), key=prominence))
    rest = [i for i in range(8) if i not in fm]
    fm.append(max(rest, key=lambda i: (len(parts[i])-len(notes[i]), len(notes[i]))))
    order = fm + [i for i in range(8) if i not in fm]
    return tuple(order.index(i) for i in range(8))


def level_value(channel, strength, level):
    if channel < 3:
        if not level:
            return 127
        return min(78, round(12 - 20*log10(level*strength)/.75))
    return max(1, min(31, round(39*level*strength))) if level else 0


def strength(inst):
    return min(1.3, max(.48, (float(inst.pcm.std())/.26)**.65))


def arrange(event, channel, inst, kits, patches, last, steps=()):
    """A gate's high bit announces a change of instrument for this part."""
    level = min(1., max(0., event.velocity))
    if not inst.tune or (not level and not event.levels):
        return (1, 0, 0)
    if event.drum or inst.loop is None:
        return kits.select(inst, event) if level else (1, 0, 0)
    key = event.pitch
    if steps and not event.bend and not event.vibrato:
        key = playback_pitch(key, inst.tune, steps)
    pitch = max(1, min(220, round(2*key)))
    gate = max(1, round(HZ*event.end)-round(HZ*event.start))
    patch = patches.add(inst, event)
    update = last[channel] != patch
    last[channel] = patch
    # Preserve the relative loudness of the sampled instruments.
    value = level_value(channel, strength(inst), level)
    return ((min(127, gate) | (128 if update else 0),) +
            ((gate >> 8, gate & 255) if gate >= 127 else ()) +
            ((patch >> 8, patch & 255) if update else ()) + (pitch, value))


def sequence(song, bank, kits, patches, steps=()):
    length = max(1, round(HZ*song.loop_end))
    repeat = max(0, min(length-1, round(HZ*song.loop_start)))
    voices = allocation(song.events)
    rows = defaultdict(dict)
    rows[0], rows[repeat] = {}, {}
    for event in song.events:
        tick = min(length-1, round(HZ*event.start))
        ch = voices[event.voice]
        inst = bank[event.instrument]
        if event.levels and not event.drum and inst.tune and inst.loop is not None:
            # Coalesce source ticks sharing a board tag before quantizing
            # their gain. Never emit a change past the gate or across a loop.
            stop = min(round(HZ*event.end), repeat if tick < repeat else length)
            moves = {round(HZ*t): gain for t, gain in event.levels if round(HZ*t) < stop}
            if tick in moves:
                event = replace(event, velocity=moves.pop(tick))
            scale = strength(inst)
            previous = level_value(ch, scale, event.velocity)
            silent = 127 if ch < 3 else 0
            final = max(moves, default=tick)
            for tag, gain in moves.items():
                value = level_value(ch, scale, gain)
                # Drop one-step jitter to fit the 256 KiB score bank. Always
                # retain the end of the ramp and transitions through silence.
                if value != previous and (tag == final or silent in (value, previous)
                                          or abs(value - previous) >= 2):
                    rows[tag][ch] = value
                    previous = value
        rows[tick][ch] = event
    start_times = sorted(rows)
    data = bytearray()
    last = [None]*8
    for tick, end in zip(start_times, start_times[1:] + [length]):
        if tick == repeat:
            loop_offset = len(data)
            last = [None]*8
        while tick < end:
            notes = rows[tick]
            delay = min(end-tick, 255)
            data.extend((delay, sum(1 << ch for ch in notes)))
            # The Z80 has two DAC slots. When several samples coincide,
            # give the two strongest hits first choice. Only exchange sample
            # commands, which all clear the gate and leave the patch intact.
            hits = []
            for ch, event in sorted(notes.items()):
                if isinstance(event, int):
                    # Zero gate changes the gain without restarting the voice.
                    data.extend((0, event))
                    continue
                command = arrange(event, ch, bank[event.instrument], kits, patches, last, steps)
                if command[-2] >= 224:
                    hits.append((len(data), event.velocity, command))
                data.extend(command)
            if len(hits) > 2:
                ranked = sorted(hits, key=lambda h: h[1], reverse=True)
                for (pos, _, _), (_, _, command) in zip(hits, ranked):
                    data[pos:pos+3] = bytes(command)
            tick += delay
    return bytes(data), loop_offset


def export(rom, stage):
    stage = Path(stage)
    # Resident driver's octave table at sound RAM $0EBC.
    steps = unpack_from('<13H', rom, 0x2609fe)
    maps = b''.join(field_map(rom, flags) for flags in STAGES)
    foes = bytes(battle_id(rom, group) for group in _GROUPS)
    # The US victory dispatch at 0x25fc6 tests the encounter group,
    # not the enemy index. The defeat message selects song 7.
    victories = bytes(0xb8 if group >= 448 else 5 for group in _GROUPS)
    data = bytearray(maps + foes + victories)
    songs = {}
    kits, patches, material = Kits(), Patches(), {}
    for sid in sorted(set(data) | {7, 0x5f}):
        song = decode(rom, sid, seconds=None)
        bank = instruments(rom, sid, {e.instrument for e in song.events})
        material[sid] = song, bank
        for event in song.events:
            if event.drum or bank[event.instrument].loop is None:
                kits.register(bank[event.instrument], event)
            else:
                patches.register(bank[event.instrument], event)
    kits.write(stage)
    for sid, (song, bank) in material.items():
        stream, loop = sequence(song, bank, kits, patches, steps)
        start = BASE + len(data)
        songs[sid] = (start, start + loop, start + len(stream))
        data.extend(stream)
    if len(data) > SIZE:
        raise ValueError(f'Score exceeds cartridge by {len(data)-SIZE} bytes')
    lines = ['/* Generated from the supplied US cartridge. */',
             f'#define MUSIC_MAP ((const u8 *)0x{BASE:x}UL)',
             f'#define MUSIC_BATTLE ((const u8 *)0x{BASE+len(maps):x}UL)',
             f'#define MUSIC_WON ((const u8 *)0x{BASE+len(maps)+len(foes):x}UL)',
             'typedef struct { const u8 *start, *loop, *end; } MusicTrack;',
             'static const MusicTrack tracks[] = {']
    for sid, addresses in songs.items():
        record = ','.join(f'(const u8 *)0x{p:x}UL' for p in addresses)
        lines.append(f'    [{sid}]={{{record}}},')
    lines.append('};')
    lines.append('static const u8 drum_page[] = {' + ','.join(map(str, PAGES)) + '};')
    lines.extend(patches.header())
    print(f'Patches: {len(patches.entries)}, drum hits: {kits.count}')
    (stage/'soundtrack_data.h').write_text('\n'.join(lines)+'\n', encoding='ascii')
    (stage/'soundtrack.bin').write_bytes(data)
    print(f'Music: {len(songs)} song IDs, {len(set(maps))} map and {len(set(foes))} '
          f'battle IDs, {len(foes)} encounters, {len(data)} bytes')
