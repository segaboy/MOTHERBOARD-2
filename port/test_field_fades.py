"""Check the Onett shortcut, fight, escape and teleport in one cold boot.

python -B port/test_field_fades.py GAME NEW_EVIDENCE

Uses ordinary controls and about 90 MiB of 60 Hz video. No save, position
override, mode switch or display filter participates.
"""
import argparse
import hashlib
import json
from pathlib import Path

from verify import controls, run


MENU, F, DOWN, R, SPACE = 64, 128, 2, 256, 512
ACTIONS = controls((750, MENU), (1100, MENU),                  # Open and close, no fade.
                   (1600, R), (2650, SPACE), (3100, F),        # Fight and escape.
                   (4250, MENU), (4600, F), (4900, DOWN),     # Teleport to bedroom.
                   (5200, DOWN), (5500, F))
END_MS = 6600
HEADER = b'P6\n320 240\n255\n'


def read_rgb(folder, sample):
    data = (folder / sample['file']).read_bytes()
    if (not data.startswith(HEADER) or len(data) != len(HEADER) + 320 * 240 * 3
            or hashlib.sha256(data).hexdigest() != sample['sha256']):
        raise ValueError(f"Damaged capture at {sample['file']}")
    return data[len(HEADER):]


def measure(folder, samples):
    # With exact RGB555 the Dog scene tops out at the white of the
    # Genesis text (252). The field still has a full-scale VCE color.
    peak = [max(read_rgb(folder, s)) for s in samples]
    def white(name):
        return 252 if name in ('fight_in','escape_out') else 255
    ramps = {}
    covered = set()

    def ramp(name, black, full):
        # From black to full in either direction. Each scene has a known full-scale channel.
        direction = 1 if full > black else -1
        indices = range(black, full + direction, direction)
        levels = [peak[i] for i in indices]
        steps = [b - a for a, b in zip(levels, levels[1:])]
        if (levels[0] != 0 or levels[-1] != white(name) or len(set(levels)) < 9
                or min(steps) < 0 or max(steps) > 40 or len(levels) > 25):
            raise ValueError(f'{name} has a missing, uneven or reversed fade: {levels}')
        # A peak alone can hide a stale sprite, a premature field swap or
        # a menu left at full brightness. Check every RGB channel on both
        # planes, using the nearest full frame, ignoring idle animation.
        base = read_rgb(folder, samples[full])
        for i, level in zip(indices, levels):
            # Recover the exact commanded gain for the measured peak.
            # For this 12-tick ramp each measured level is unique.
            candidates = [((255*t+6)//12 if direction==1 else 255-(255*(12-t)+6)//12)
                          for t in range(13)]
            gain, = [g for g in candidates if (white(name)*g+127)//255 == level]
            lut = bytes((c * gain + 127) // 255 for c in range(256))
            if base.translate(lut) != read_rgb(folder, samples[i]):
                raise ValueError(f'{name} changed its picture at sample {i}, gain {gain}')
        ramps[name] = dict(first=min(full, black), last=max(full, black),
                           peak=levels[::direction], distinct=len(set(levels)))
        covered.update(indices)

    # Time windows include idle frames on each side of the transitions.
    # Require a single contiguous blackout between two complete ramps.
    for name, start, end in [('boot', 0, 700), ('fight', 1550, 2550),
                             ('escape', 3000, 4100), ('teleport', 5400, 6500)]:
        window = [i for i, s in enumerate(samples)
                  if start * 1000000 <= s['requested_ns'] < end * 1000000]
        black = [i for i in window if not peak[i]]
        if not black or len(black) != black[-1] - black[0] + 1 or len(black) > 15:
            raise ValueError(f'{name} should reach black once, got {black}')
        covered.update(black)
        before = [i for i in window if i < black[0] and peak[i] == white(name+"_out")]
        after = [i for i in window if i > black[-1] and peak[i] == white(name+"_in")]
        if not after or (name != 'boot' and not before):
            raise ValueError(f'{name} did not reach full brightness')
        if name != 'boot':
            ramp(name + '_out', black[0], before[-1])
        elif black[0] != 0:
            raise ValueError('Onett flashed before the first fade')
        ramp(name + '_in', black[-1], after[0])

    for i, value in enumerate(peak):
        in_fight = ramps['fight_in']['last'] < i < ramps['escape_out']['first']
        if i not in covered and value != (252 if in_fight else 255):
            raise ValueError(f'Unscheduled dimming at sample {i} ({value})')

    def picture(ms):
        return next(s['sha256'] for s in samples if s['requested_ns'] >= ms * 1000000)

    # Compare the two visits to the same menu and the unobscured Onett
    # field before and after battle. The battle palette can cycle freely.
    menu, field, battle, room = map(picture, (950, 1350, 2300, 6500))
    if (menu != picture(4400) or field != picture(4050)
            or len({menu, field, battle, room}) != 4):
        raise ValueError('Menu, battle, field return or destination mismatch')
    return ramps


def test(game, evidence):
    mode, x, y, save, result = run(game, game / 'boothush.exe', evidence, 'field',
                                   END_MS, ACTIONS, video=60, dashboard=False)
    video = result['video']
    samples = video['samples']
    if ((mode, x, y) != (1, 8120, 1104) or save[18:22] != bytes([0, 0, 0, 2])
            or result['input_accounting']['delivered'] != len(ACTIONS)
            or video['capture_fps'] != 60 or video['dropped_frames']
            or len(samples) != video['captured_frames'] or len(samples) < END_MS * 60 // 1000 - 1):
        raise ValueError('Unexpected destination, battle outcome, input or capture count')
    ramps = measure(evidence / 'field' / 'run' / 'frames', samples)
    report = dict(fps=60, frames=len(samples), destination=[x, y], ramps=ramps)
    (evidence / 'field' / 'fades.json').write_text(json.dumps(report, indent=2), encoding='ascii')
    for name, r in ramps.items():
        print(f"{name:14} {r['distinct']:2} levels, frames {r['first']} to {r['last']}")
    print('PASS - Onett, menu, fight, escape and bedroom teleport.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game', type=Path)
    parser.add_argument('evidence', type=Path)
    args = parser.parse_args()
    test(args.game.resolve(), args.evidence.resolve())
