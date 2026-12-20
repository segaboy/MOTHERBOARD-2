"""Arrange US song events for the Genesis and TurboGrafx-16 at build time.

The original score stays in the user's image. Only the private cartridge
contains notes. A single ROM window holds the sector maps, encounter table,
intros and loop bodies. All timing is relative to the 30 Hz audio tag.
"""
from collections import defaultdict
from math import log10
from statistics import median
from pathlib import Path

from battle import _GROUPS
from score import battle_id, decode, field_map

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
    notes = [[e for e in part if not e.drum] for part in parts]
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


def arrange(event, channel):
    # SN76489 noise supplies the snare and hats. A short tonal attack
    # gives the kick its weight.
    level = min(1., max(0., event.velocity))
    pitch = max(1, min(220, round(2*event.pitch)))
    gate = max(1, round(HZ*event.end)-round(HZ*event.start))
    if level == 0:
        return (1, 0, 0)
    if event.drum:
        pitch = {'hat': 250, 'snare': 251, 'kick': 252}[event.percussion]
        gate = min(gate, 1 if pitch == 250 else 2)
    if channel < 3:
        # Two operator levels and frequency ratio are chosen on the Z80.
        # Quantize accent strength in the YM's logarithmic attenuation units.
        patch = 3 if event.drum else 0 if not channel else 1 if event.pitch > 70 else 2
        atten = min(60, round(6 - 20*log10(level)/.75))
        value = (patch << 6) | atten
    else:
        value = max(1, round(16*level))
    # Some ambient notes last over 18 seconds. Escape only those long
    # gates, keeping the ordinary event at three bytes.
    if gate >= 255:
        return 255, gate >> 8, gate & 255, pitch, value
    return gate, pitch, value


def sequence(song):
    length = max(1, round(HZ*song.loop_end))
    repeat = max(0, min(length-1, round(HZ*song.loop_start)))
    voices = allocation(song.events)
    rows = defaultdict(dict)
    rows[0], rows[repeat] = {}, {}
    for event in song.events:
        tick = min(length-1, round(HZ*event.start))
        slot = voices[event.voice]
        rows[tick][slot] = arrange(event, slot)
    # Split long rests. The loop destination always points to a row header,
    # including when the first beat of the loop is silent.
    start_times = sorted(rows)
    data = bytearray()
    for tick, end in zip(start_times, start_times[1:] + [length]):
        if tick == repeat:
            loop_offset = len(data)
        while tick < end:
            notes = rows[tick]
            delay = min(end-tick, 255)
            data.extend((delay, sum(1 << ch for ch in notes)))
            for ch in sorted(notes):
                data.extend(notes[ch])
            tick += delay
    return bytes(data), loop_offset


def export(rom, stage):
    stage = Path(stage)
    maps = b''.join(field_map(rom, flags) for flags in STAGES)
    foes = bytes(battle_id(rom, group) for group in _GROUPS)
    # The US victory dispatch at 0x25fc6 tests the encounter group,
    # not the enemy index. The defeat message selects song 7.
    victories = bytes(0xb8 if group >= 448 else 5 for group in _GROUPS)
    data = bytearray(maps + foes + victories)
    songs = {}
    for sid in sorted(set(data) | {7, 0x5f}):
        song = decode(rom, sid, seconds=None)
        stream, loop = sequence(song)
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
    (stage/'soundtrack_data.h').write_text('\n'.join(lines)+'\n', encoding='ascii')
    (stage/'soundtrack.bin').write_bytes(data)
    print(f'Music: {len(songs)} song IDs, {len(set(maps))} map and {len(set(foes))} '
          f'battle IDs, {len(foes)} encounters, {len(data)} bytes')
