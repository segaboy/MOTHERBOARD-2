"""Verify all six v0.11 battle backgrounds pixel-for-pixel from the US ROM.

    python -B port/test_threed_raster.py GAME ROM NEW_EVIDENCE

Independently decodes layers, palettes, scroll tracks and 8.8 distortion
tables directly from the supplied US EarthBound image and compares every
captured 60 Hz frame byte-for-byte against BootHush output. Covers:
  - Group 206 Mole Playing Rough (single-layer)
  - Group 213 Mighty Bear (single-layer)
  - Group 455 Mondo Mole (dual-layer vertical + horizontal, enhanced & alternating)
  - Group  62 Trick or Trick Kid (single-layer)
  - Group  76 Zombie Dog (single-layer)
  - Group 458 Boogey Tent (dual-layer vertical waves, enhanced & alternating)
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

from test_paula_raster import HEADER, _sim_group
from verify import run
from world import US_DIGEST


# (entry byte, US group, alternating, frame count)
# Uses disjoint v0.11 ranges 80+index (enhanced) and 120+index (alternating).
CASES = (
    ( 99, 206, False, 180),  # Mole Playing Rough
    (100, 213, False, 180),  # Mighty Bear
    (101, 455, False, 180),  # Mondo Mole enhanced 60 Hz
    (141, 455, True,  180),  # Mondo Mole alternating 30 Hz
    (102,  62, False, 180),  # Trick or Trick Kid
    (103,  76, False, 180),  # Zombie Dog
    (104, 458, False, 180),  # Boogey Tent enhanced 60 Hz
    (144, 458, True,  180),  # Boogey Tent alternating 30 Hz
)


def test(game, rompath, output):
    raw = rompath.read_bytes()
    if len(raw) == 0x300200:
        raw = raw[512:]
    assert sha256(raw).hexdigest() == US_DIGEST
    for entry, group, alt, ticks in CASES:
        name = f'group-{group}-mode-{entry}'
        run(game, game / 'boothush.exe', output, name, ticks * 1000 // 60 + 1400, [],
            video=60, dashboard=False, start_night=entry)
        folder = output / name / 'run'
        video = json.loads((folder / 'run_manifest.json').read_bytes())['video']
        assert video['capture_fps'] == 60 and not video['dropped_frames']
        expected = list(_sim_group(raw, group, alt, ticks))
        first_hash = sha256(expected[0]).hexdigest()
        samples = video['samples']
        start = None
        for i, s in enumerate(samples):
            data = (folder / 'frames' / s['file']).read_bytes()
            assert data.startswith(HEADER) and len(data) == len(HEADER) + 320 * 240 * 3
            if sha256(memoryview(data)[len(HEADER):]).hexdigest() == first_hash:
                start = i
                break
        assert start is not None, f'{name} never displayed expected frame 0 ({first_hash})'
        assert start + ticks <= len(samples), f'{name} too few samples after frame 0'
        seq = sha256()
        for k in range(ticks):
            s = samples[start + k]
            assert s['publication'] == samples[start]['publication'] + k, (name, k)
            data = (folder / 'frames' / s['file']).read_bytes()
            pix = data[len(HEADER):]
            assert pix == expected[k], f'{name} pixel mismatch at tick {k}'
            seq.update(pix)
        print(f'PASS {name}: {ticks} exact frames, sha256={seq.hexdigest()[:16]}', flush=True)


if __name__ == '__main__':
    test(*(Path(a).resolve() for a in sys.argv[1:4]))
