"""Validate the private US score import without producing captures.

    python -B port/test_score.py ROM
"""
from math import log2
from pathlib import Path
from struct import unpack_from
import sys
from types import SimpleNamespace

from arrange import allocation, sequence
from battle import _GROUPS
from score import Event, Song, battle_id, decode, field_id, field_map, playback_pitch, _payload
from timbre import instruments
from workers import sanctuary_melody
from world import LANDINGS


def check_priority():
    # Three simultaneous drum hits compete for two DAC slots. The quiet
    # first voice must not crowd out a strong accent. Retain the third
    # command to signal the noise fallback. Ties keep their original order.
    events = tuple(Event(0, .1, i, 60, v, i, True)
                   for i, v in enumerate((.1, .8, .8)))
    bank = [SimpleNamespace(tune=1) for _ in events]
    kits = SimpleNamespace(select=lambda inst, e: (126, 224, 128 + e.instrument))
    stream, loop = sequence(Song(events, 0, .1), bank, kits, None)
    assert loop == 0 and stream[:2] == bytes((3, 7))
    assert stream[4::3] == bytes((129, 130, 128))
    # The lowest part can be entirely muted by the original sequence.
    parts = [Event(0, .1, i, key, v, i, False)
             for i, (key, v) in enumerate(((24, 0.), (48, .5), (72, 1.)))]
    assert allocation(parts)[1] == 0
    print('PASS - two loudest simultaneous hits and audible bass allocation.')


def check_battle_rates(rom):
    # Compare against the isolated driver's voice 6 registers in the
    # first Runaway Dog fill, including one ordinary unwrapped pitch.
    notes = [e for e in decode(rom, 0x65, 6).events if e.voice == 6 and 4.6 < e.start < 5.15]
    assert [round(e.pitch) for e in notes] == [79, 77, 81, 86]
    assert [round((e.end-e.start)/e.seconds_per_tick) for e in notes] == [1, 4, 5, 2]
    steps = unpack_from('<13H', _payload(rom), 0x2609fe)
    tune = instruments(rom, 0x65, {31})[31].tune
    for note, register in zip(notes, (278, 14836, 2332, 8619)):
        key = playback_pitch(note.pitch, tune, steps)
        if note == notes[1]:
            assert key == note.pitch
        else:
            rate = 440 * 2**((key-69)/12) * 15.95 * tune
            assert round(rate * 4096 / 32000) == register
    print('PASS - Runaway Dog pitch wraps, unwrapped key and one-tick note into a rest.')


def check(rom):
    check_priority()
    check_battle_rates(rom)
    # The scripted sunrise sets the daylight flag and clears the silence
    # override. The meteor and bedroom defaults come from the cold boot.
    for place, flags, song in [
        ('Onett', (11,), 0x79), ('Onett', (104,), 0x2e),
        ('Bedroom', (533,), 0x9c), ('Bedroom', (104,), 0x17),
        ('Threed', (), 0x2c), ('Threed', (71,), 0x81),
        ('Twoson', (), 0x80), ('Fourside', (), 0x2f),
    ]:
        x, y = LANDINGS[place]
        table = field_map(rom, flags)
        assert len(table) == 2560
        assert table[(y // 128)*32 + x // 256] == field_id(rom, x, y, flags) == song, place
    # The original dispatch loads offset $37 from the first enemy record.
    combat = {group: battle_id(rom, group) for group in _GROUPS}
    assert len(combat) == 55 and len(set(combat.values())) == 12
    assert combat[2] == 0x65 and combat[448] == 0x64 and combat[475] == 0x69
    print('PASS - field flags, 2,560 sectors, 55 fights and 12 combat songs.')

    # Compare against the existing independent fixed-offset voice decoder,
    # which is itself checked against DSP captures by test_melody.py.
    attacks = 0
    for index, expected in enumerate((9, 4, 6, 2, 4, 5, 5, 1)):
        pages = sanctuary_melody(rom, index)
        stone = decode(rom, 0xa0 + index)
        for voice, gate, mask in [(0, 29, 255), (6, 7, 15)]:
            levels = [v & mask for v in pages[gate]]
            starts = [t for t, level in enumerate(levels) if level and (not t or not levels[t-1])]
            notes = [n for n in stone.events if n.voice == voice]
            assert len(starts) == len(notes) == expected
            attacks += len(starts)
            for t, note in zip(starts, notes):
                assert round(note.start * 30) == t
                hz = 440 * 2 ** ((note.pitch - 69) / 12)
                if voice == 0:
                    hi = pages[14][t]
                    fnum = (hi & 7)*256 + pages[15][t]
                    measured = 53267.04 * fnum / (1 << (20 - (hi >> 3)))
                    assert abs(1200 * log2(hz / measured)) < 1
                else:
                    assert round(111860 / hz) == pages[6][t]
    print(f'PASS - all 8 Sound Stone melodies match {attacks} worker attacks and pitches.')

    for number in range(1, 192):
        song = decode(rom, number, seconds=None)
        assert 0 <= song.loop_start < song.loop_end, number
        assert bool(song.events) == (number != 4), number
        previous = 0
        for event in song.events:
            assert previous <= event.start < event.end <= song.loop_end
            assert 0 <= event.voice < 8 and 0 < event.pitch < 128
            assert 0 <= event.velocity <= 1
            assert event.drum == bool(event.percussion)
            assert event.percussion in ('', 'kick', 'snare', 'hat')
            previous = event.start
    onett = decode(rom, 0x2e, seconds=None)
    assert len(onett.events) == 1180
    assert abs(onett.loop_start - 4.096) < .001 and abs(onett.loop_end - 69.632) < .001
    excerpt = decode(rom, 0x2e, seconds=3.5)
    assert excerpt.loop_start == 0 and excerpt.loop_end == 3.5
    assert all(note.end <= 3.5 for note in excerpt.events)
    # A cartridge instrument number alone does not identify a patch.
    for number, role in [(0x65, 'hat'), (0x2f, '')]:
        assert {n.percussion for n in decode(rom, number).events if n.instrument == 0x1c} == {role}
    print('PASS - 191 song slots including silence, phrase loops and pack-specific drums.')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit('Use python -B port/test_score.py ROM with assertions enabled')
    check(Path(sys.argv[1]).read_bytes())
