"""Check gain changes on sustained notes, with optional private evidence.

    python -B port/test_expression.py [ROM [MUSIC/credits/trace.jsonl]]

Without arguments this uses synthetic parts only. The optional trace comes
from test_soundtrack.py and covers the staff roll's fade-in.
"""
from dataclasses import replace
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

from arrange import allocation, sequence
from score import Event, Song, decode
from patches import DRUM_RATE, attack_offsets, contour, envelope, hit, motion


def check_attack():
    # A pitched recording starts one semitone flat. Preserve its scoop
    # alongside an independent scripted rise, then return to the script.
    phase = 2*np.pi*np.arange(2048)/32
    loop = np.sin(phase[:256])
    def offsets(ratio):
        inst = SimpleNamespace(tune=2., loop=len(phase), pcm=np.r_[np.sin(phase*ratio), loop])
        return attack_offsets(inst, 60)

    assert offsets(0) == offsets(1) == offsets(2) == ()
    scoop = offsets(2**(-1/12))
    assert scoop == (-4,)*4 and offsets(2**(1/12)) == (4,)*4
    e = Event(0, 1, 0, 60, .7, 0, False, bend=(0, 4, 2, False), seconds_per_tick=1/30)
    assert motion(e, scoop)[:6] == bytes((124, 126, 128, 130, 136, 136))
    print('PASS - recorded pitch changes combine with bends and ignore silence and harmonics.')


def check_contour():
    # A sustained sample should keep its programmed envelope. A pluck
    # should settle into its quieter loop sooner at a higher pitch.
    wave = .5*np.sin(2*np.pi*np.arange(4096)/32)
    inst = SimpleNamespace(tune=2, loop=2048, pcm=wave.copy(), adsr1=0x8f, adsr2=0xe0)
    assert np.allclose(contour(inst, 60), list(envelope(inst)))
    inst.pcm[1024:] *= .2
    low, high = contour(inst, 48), contour(inst, 72)
    assert high[0] > high[-1] and low[4] > high[4]
    assert np.allclose(low[-3:], high[-3:])
    inst.loop = None
    pcm = hit(inst, 60)
    assert len(pcm) == round(DRUM_RATE*.255) + 1
    assert pcm[-2:] == bytes((128, 0)) and 0 not in pcm[:-1]
    assert len(set(pcm[round(.20*DRUM_RATE):-128])) > 8
    print('PASS - measured decay, steady sustain, drum tail and DAC terminator.')


def check_rows():
    inst = SimpleNamespace(tune=1, loop=0, pcm=np.array([-.26, .26]))
    patches = SimpleNamespace(add=lambda inst, event: 0)
    # Two source values land on the initial tag. The last one wins. The
    # silent tag must not release the note or restart it on the next rise.
    note = Event(0, 1, 0, 48, .9, 0, False,
                 levels=((.001, .5), (.01, 1.), (.3, 0.), (.6, 1.), (.999, .5)))
    # The same patch must be explicitly selected again at the loop.
    repeat = replace(note, start=1, end=2, levels=(), velocity=1.)
    stream, loop = sequence(Song((note, repeat), 1, 2), {0: inst}, None, patches)
    assert stream[:loop] == bytes((9, 1, 158, 0, 0, 96, 12,
                                  9, 1, 0, 127, 12, 1, 0, 12)), stream
    assert stream[loop:] == bytes((30, 1, 158, 0, 0, 96, 12)), stream
    print('PASS - same-tag changes, muted sustain, key-on and loop boundary.')


def check_song(rom, trace):
    song = decode(rom, 0x5f, seconds=None)
    lead = next(e for e in song.events if e.voice == 3)
    assert lead.velocity == 0 and lead.end - lead.start > 30
    # At the source DSP, this initially silent part rises to 12 on both
    # sides. Its fade-out starts during a tie, before a different phrase.
    assert max(gain for _, gain in lead.levels) == 24 / 58
    assert lead.levels[-1][1] == 2 / 58
    excerpt = next(e for e in decode(rom, 0x5f, 7).events if e.voice == 3)
    assert excerpt.levels == tuple(p for p in lead.levels if p[0] < 7)
    print('PASS - tied staff-roll note fades in and out across 31 seconds.')
    if not trace:
        return
    target = allocation(song.events)[lead.voice] - 3
    assert target >= 0, 'The sustained part should use the wavetable player'
    channel = None
    levels = []
    uploads = 0
    with trace.open(encoding='utf-8') as rows:
        for row in map(json.loads, rows):
            if row['op'] != 'wave_psg_write':
                continue
            reg, value = row['address'], row['value']
            if reg == 0xe800:
                channel = value
            if channel != target or not 2e9 <= row['time_ns'] < 14e9:
                continue
            if reg == 0xe806:
                uploads += 1
            elif reg == 0xe804:
                levels.append(value & 31)
    assert uploads == 32 and len(set(levels)) >= 5, (uploads, set(levels))
    assert levels[0] == 0 and levels == sorted(levels)
    print('PASS - the board raises the level after one waveform upload.')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) > 3:
        raise SystemExit('Use python -B port/test_expression.py [ROM [CREDITS_TRACE]]')
    check_attack()
    check_contour()
    check_rows()
    if len(sys.argv) > 1:
        check_song(Path(sys.argv[1]).read_bytes(), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
