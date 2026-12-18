"""Verify all six v0.12 battle backgrounds pixel-for-pixel from the US ROM.

    python -B port/test_saturn_raster.py GAME ROM NEW_EVIDENCE

Independently decodes layers, palettes, scroll tracks and 8.8 distortion
tables directly from the supplied US EarthBound image and compares every
captured 60 Hz frame byte-for-byte against BootHush output. Covers:
  - Group 215 Urban Zombie (single-layer)
  - Group 223 Foppy (dual-layer horizontal, enhanced & alternating)
  - Group 231 Slimy Little Pile (vertical + Plane B interlaced horizontal, both modes)
  - Group 456 Master Belch (horizontal + Plane B interlaced horizontal, both modes)
  - Group 245 Tough Mobile Sprout (single-layer)
  - Group 457 Trillionage Sprout (dual-layer vertical + static, both modes)
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

from test_paula_raster import HEADER, _sim_group
from verify import run
from world import US_DIGEST


CASES = (
    (105, 215, False, 180),  # Urban Zombie
    (106, 223, False, 180),  # Foppy enhanced 60 Hz
    (146, 223, True,  180),  # Foppy alternating 30 Hz
    (107, 231, False, 180),  # Slimy Little Pile enhanced 60 Hz (Plane B interlaced)
    (147, 231, True,  180),  # Slimy Little Pile alternating 30 Hz
    (108, 456, False, 180),  # Master Belch enhanced 60 Hz (Plane B interlaced)
    (148, 456, True,  180),  # Master Belch alternating 30 Hz
    (109, 245, False, 180),  # Tough Mobile Sprout
    (110, 457, False, 180),  # Trillionage Sprout enhanced 60 Hz
    (150, 457, True,  180),  # Trillionage Sprout alternating 30 Hz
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
