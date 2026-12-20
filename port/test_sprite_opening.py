"""Compare two 103-second cold boots from the same controller script.

    python -B port/test_sprite_opening.py GAME ROM CACHE EVIDENCE

CACHE is the build reference directory. EVIDENCE must be a new path.
Allow about 750 MiB for uncompressed 15 Hz captures of both runs.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image

from actors import Actors
from intro_inputs import replay, script
from meteor import camera
from night import FIRST_FLAGS
from test_sprite_depth import tone_offsets
from world import US_DIGEST

ROWS = ((np.arange(224)*240+223)//224)[:, None]
COLS = (np.arange(256)*320+255)//256


def capture(game, out):
    out.mkdir(parents=True, exist_ok=False)
    keys, _ = script(quick=True, shortcuts=True)
    replay(out/'input.json', keys)
    exe = game/'boothush.exe' if (game/'boothush.exe').exists() else game/'boothush'

    def run(name):
        mode = '0101' if name == 'source' else '01'
        args = [exe, '--machine', 'custom', '--board', game/'Phase-Distorter.bhm',
                '--images', game/'images.json', '--strict-full', '--coalesce-polls',
                '--ticks', '1800000000', '--timeout-ms', '360000', '--until-us', '103000000',
                '--capture-seconds', '103', '--video-fps', '15',
                '--overlay', 'genesis.work_ram_64k:49:'+mode,
                '--input', out/'input.json', '--evidence', out/name,
                '--inspect-bank', 'genesis.work_ram_64k:0:54',
                '--battery', 'pce.cd_work_ram_64k:0:2048', '--battery-file', out/(name+'.bhs')]
        p = subprocess.run(args, capture_output=True, timeout=380)
        (out/(name+'.json')).write_bytes(p.stdout)
        if p.returncode:
            raise RuntimeError((name, p.stdout[:400], p.stderr[:400]))
        r = json.loads(p.stdout)
        assert r['status'] == 'guest_time_limit' and not r.get('fault')
        assert r['input_accounting']['delivered'] == len(keys)
        assert not r['audio']['mix']['clipped'] and r['audio']['mix']['nonzero_samples'] > 0
        assert not r['video']['dropped_frames'] and r['video']['captured_frames'] >= 1544
        ram = bytes.fromhex(r['inspections'][0]['bytes'])
        assert ram[49:51] == bytes([1, int(name == 'source')])
        assert ram[4] == 2 and ram[12] == 1, (name, 'expected downstairs dialogue')
        return ram[:50], r['audio']['mix']['wav_sha256'], (out/(name+'.bhs')).read_bytes()

    print('Capturing both opening sequences', flush=True)
    with ThreadPoolExecutor(2) as pool:
        source, paired = pool.map(run, ('source', 'paired'))
    assert source == paired, 'Opening state, audio or battery files differ'
    print('Matching state, audio and save files. No clipping or dropped samples.', flush=True)


def frame(out, number, mode='source'):
    # One-based sample numbers. Undo nearest-neighbor expansion exactly.
    with Image.open(out/mode/'frames'/f'frame_{number-1:04d}.ppm') as image:
        assert image.size == (320, 240)
        return np.asarray(image)[ROWS, COLS]


def reference(cache, name):
    path = cache/name/'ref'/'frames.rgb'
    return np.memmap(path, mode='r', dtype='uint8').reshape(-1, 224, 256, 3)


def shaded(rgb, mask):
    # Build an independent indexed palette, reserving index zero for
    # transparency even when the cel also contains opaque black.
    five = (rgb >> 3).astype(int)
    values = five @ np.array([1, 32, 1024]) + 1
    values[~mask] = 0
    palette, pens = np.unique(values, return_inverse=True)
    assert palette[0] == 0
    offsets = tone_offsets(pens.reshape(mask.shape), np.maximum(palette-1, 0))
    six = np.clip((five << 1) + (five >> 4) + offsets[:, :, None], 0, 63)
    return ((six << 2) | (six >> 4)).astype('uint8')


def test_previews(cache, out):
    raw = reference(cache, 'setup')
    checker = raw[(1600-1200)//4, 100, [0, 8], :]
    board_checker = frame(out, 210)[100, [0, 8], :]
    party = [(24, 22, 32, 32), (24, 54, 32, 32), (24, 86, 32, 32),
             (24, 118, 32, 32), (120, 22, 32, 32)]
    portrait = [(0, 0, 40, 64)]

    def extract(image, regions, colors):
        for x, y, w, h in regions:
            rgb = image[y:y+h, x:x+w]
            mask = ~(rgb[:, :, None, :] == colors).all(-1).any(-1)
            yield rgb, mask

    def key(image, regions, colors):
        return b''.join(mask.tobytes() + rgb[mask].tobytes()
                        for rgb, mask in extract(image, regions, colors))

    # The name entry script takes the default-name shortcut. Match cels
    # against the recorded animations independent of keyboard dwell time.
    poses = {key(raw[j], portrait, checker) for j in range((2324-1200)//4, (8184-1200)//4)}
    groups = {key(raw[(i-1200)//4], party, checker) for i in (8184, 8200)}
    counts = [0, 0]
    opaque = 0
    for n in range(199, 389):
        old = frame(out, n)
        new = frame(out, n, 'paired')
        if np.array_equal(old, new):
            continue
        confirmation = n > 340
        regions = party if confirmation else portrait
        assert key(old, regions, board_checker) in (groups if confirmation else poses), ('RGB555', n)
        expected = old.copy()
        for (x, y, w, h), (rgb, mask) in zip(regions, extract(old, regions, board_checker)):
            expected[y:y+h, x:x+w][mask] = shaded(rgb, mask)[mask]
            opaque += int(mask.sum())
        assert np.array_equal(new, expected), ('RGB666 preview', n)
        counts[int(confirmation)] += 1
    assert counts == [102, 48] and opaque == 94579, (counts, opaque)
    # The source clears the party and dialog on frame 8491. Match the
    # entire exposed checkerboard, then the 15-tick fade in both modes.
    clear = reference(cache, 'meteor')[8491-8300]
    assert ((clear == checker[0]).all(2) | (clear == checker[1]).all(2)).all()
    backdrop = np.where((clear == checker[0]).all(2)[..., None],
                        board_checker[0], board_checker[1]).astype(int)
    for n, gain in [(389, 255), (390, 187), (391, 119), (392, 51), (393, 0)]:
        expected = (backdrop*gain+127)//255
        for mode in ('source', 'paired'):
            assert np.array_equal(frame(out, n, mode), expected), ('exit fade', mode, n)
    print(f'Naming and confirmation passed for {sum(counts)} frames and {opaque} opaque pixels.')
    return opaque


def cast_at(t, shot, x, y):
    if shot in (1, 2):
        if t < 9559:
            yield 204, 0, 1968, 1504
        yield 442, 0, 2008, 1440
        if shot == 2:
            yield 204, 0, 2128, 1184
    elif shot == 3:
        yield 227, 4, 2664, 368
    else:
        yield 373, 0, 8080, 1072
        yield 375, 4, 8176, 1104
        if t < 12388:
            if t < 12164 and (t < 11588 or (t-11588)%72 >= 24):
                yield 384, 0, 8152, 1080
            if t >= 12196:
                high = t < 12255 or (t >= 12279 and (t-12279)%72 < 48)
            else:
                high = 11540 <= t < 12188 and (t-11540)%72 < 48
            yield 378, int(high), 8136, 1089
        else:
            pose = 4 if t == 12389 else 7 if t in (12404, 12405) else 6
            yield 437, pose, x+128, y+111


def test_flyovers(rom, cache, out):
    actors = Actors(rom)
    raw = reference(cache, 'meteor')
    with (cache/'meteor'/'ref'/'log.csv').open(encoding='utf-8') as f:
        rows = {int(row['frame']): row for row in csv.DictReader(f)}

    @lru_cache(maxsize=None)
    def cel(sprite, pose, interior):
        actors.set_area(*((8120, 1106) if interior else (2000, 1584)), FIRST_FLAGS)
        image = actors.frame(sprite, pose)
        rgba = np.asarray(image)
        mask = rgba[:, :, 3] > 0
        return image.info['offset'], mask, shaded(rgba[:, :, :3], mask)

    opaque = 0
    samples = [0]*4
    for n in range(395, 1371):
        # The final Yep is pressed at reference frame 8300. The quick script
        # sends it at 22720 ms (first whole tick 1364). Each 15 Hz sample
        # ends a group of four zero-based 60 Hz frames.
        t = 8300 - 1364 + 4*n - 1
        x, y, shot, level = camera(t, rows[t])
        if shot not in (1, 2, 3, 4) or level != 15:
            continue
        source = frame(out, n)
        expected = source.copy()
        keep = np.zeros((224, 256), bool)
        for sprite, pose, px, py in reversed(list(cast_at(t, shot, x, y))):
            (lx, ly), mask, colors = cel(sprite, pose, shot == 4)
            left, top = px+lx-x, py+ly-y
            h, w = mask.shape
            if left+w <= 0 or top+h <= 0 or left >= 256 or top >= 224:
                continue
            clip = np.s_[max(-top, 0):min(h, 224-top), max(-left, 0):min(w, 256-left)]
            dest = np.s_[max(top, 0):min(224, top+h), max(left, 0):min(256, left+w)]
            keep[dest] |= mask[clip]
            expected[dest][mask[clip]] = colors[clip][mask[clip]]
        if not keep.any():
            continue
        samples[shot-1] += 1
        opaque += int(keep.sum())
        assert np.array_equal(raw[t-8300][keep], source[keep]), ('RGB555', n, t)
        assert np.array_equal(frame(out, n, 'paired'), expected), ('RGB666', n, t)
    assert samples == [25, 73, 70, 222] and opaque == 476311, (samples, opaque)
    print(f'Onett and bedroom passed for {sum(samples)} frames and {opaque} opaque pixels.')
    return opaque


def run(game, cartridge, cache, out):
    rom = cartridge.read_bytes()
    if len(rom) == 0x300200:
        rom = rom[512:]
    assert sha256(rom).hexdigest() == US_DIGEST
    capture(game, out)
    pixels = test_previews(cache, out) + test_flyovers(rom, cache, out)
    print(f'PASS - {pixels} opening sprite pixels and five exit fade samples in both modes.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('game', 'rom', 'cache', 'evidence'):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    run(args.game.resolve(), args.rom.resolve(), args.cache.resolve(), args.evidence.resolve())
