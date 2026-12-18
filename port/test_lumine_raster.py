"""Verify all four v0.16 battle backgrounds pixel-for-pixel from the US ROM.

    python -B port/test_lumine_raster.py GAME ROM NEW_EVIDENCE

Independently decodes layers, palettes, scroll tracks and 8.8 distortion
tables directly from the supplied US EarthBound image and compares every
captured 60 Hz frame byte-for-byte against BootHush output. Covers:
  - Group 178 Electro Swoosh (Lumine Hall)
  - Group 470 Electro Specter (Lumine Hall #7 boss, dual-layer enhanced & alternating)
  - Group 171 Chomposaur (Lost Underworld)
  - Group 471 Carbon Dog (Fire Spring #8 boss, dual-layer enhanced & alternating)
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

from test_paula_raster import HEADER, _sim_group
from verify import run
from world import US_DIGEST


CASES = (
    (169, 178, False, 180),  # Electro Swoosh
    (170, 470, False, 180),  # Electro Specter enhanced 60 Hz (dual-layer!)
    (210, 470, True,  180),  # Electro Specter alternating 30 Hz
    (171, 171, False, 180),  # Chomposaur
    (172, 471, False, 180),  # Carbon Dog enhanced 60 Hz (dual-layer!)
    (212, 471, True,  180),  # Carbon Dog alternating 30 Hz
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
        assert start is not None and start + ticks <= len(samples), (
            f'First frame not found for {name} (captured {len(samples)} samples)'
        )
        for k, exp in enumerate(expected):
            got = (folder / 'frames' / samples[start + k]['file']).read_bytes()[len(HEADER):]
            if got != exp:
                raise AssertionError(f'{name} mismatch at tick {k}')
        print(f'PASS {name}: {ticks} exact frames, sha256={first_hash[:16]}', flush=True)


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
