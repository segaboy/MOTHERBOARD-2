"""Verify the Onett station, highway and Twoson battle backgrounds.

Reference images were rendered independently from the US cartridge with
Phase Distorter's C++ BattleBackground::advance at revision d6b5802b4e6fec5c1f3c6781e31037d299870e24.
The witness uses the same RGB555 half addition and nearest-neighbor output
as test_raster.py. It includes a full 480-tick distortion cycle plus another
60 ticks to detect a missing phase reset. The scroll clocks keep running.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

from test_raster import HEADER
from verify import run


# Entry byte, US group, tick count, first frame and full sequence hashes.
# 50 and 51 publish both layers every tick. 70 and 71 alternate layers.
# Groups 31 and 37 use a single layer and have only one cadence.
REFERENCES = (
    (50, 451, 540, 'ebb20f223feb8f602a43b474bf22408555aea0a71f8a259c6a1e68a27f4b703b',
                   '7e002f8270a6e276660a673c0f40d4984d5266ae422b67138af01104516da778'),
    (70, 451, 540, '2575df1f955fdccf4fd7aac9726b0638e0a42dffff1007b74898d8c251088bd0',
                   '83dc340546fe4b6b2418640c7b282914f8c5a28abb2a09ffd36dee4064c22827'),
    (51, 452, 540, '473197411816654739d47d4472cfd42d437b6997ace703170f4d3abb6f153603',
                   '52ca7d76454fc1fe04c406af3c2b67b15ebc288d7aadd73790e42800c7836575'),
    (71, 452, 540, 'c9b58d19f89a5bd57586780b531d20eb25f3590e2c11311543c8a9e31fdf2110',
                   'aa61c7274798b5de22c69b25643d96b73fefef043ff0a1acbc3b930f7993e0f6'),
    (52,  31, 270, '45c2a72fda6efdffb4b105de72eebe9ffc084bd1702d053b46cc3aa905f08942',
                   '808e3aebf61e366f8080b1c856138ef3a8b462099c59568c1e3bcd1acd1dba62'),
    (53,  37, 270, '0aa0c52cf26f377582d3789d69ea6538ae48c701f9c87f558d572311dfa98770',
                   '9fc5f204b2bba3b4b0db2ac925955960e3723375a9b5fb53b803c6c0190c747a'),
)


def test(game, output):
    for entry, group, ticks, first, expected in REFERENCES:
        name = f'group-{group}-mode-{entry}'
        run(game, game/'boothush.exe', output, name, ticks*1000//60 + 1200, [],
            video=60, dashboard=False, start_night=entry, source_palette=True)
        folder = output/name/'run'
        video = json.loads((folder/'run_manifest.json').read_bytes())['video']
        assert video['capture_fps'] == 60 and not video['dropped_frames']
        digest = sha256()
        count = 0
        for sample in video['samples']:
            data = (folder/'frames'/sample['file']).read_bytes()
            assert data.startswith(HEADER) and len(data) == len(HEADER) + 320*240*3
            pixels = memoryview(data)[len(HEADER):]
            if not count:
                if sha256(pixels).hexdigest() != first:
                    continue
                begin = sample['publication']
            assert sample['publication'] == begin + count, (name, count)
            digest.update(pixels)
            count += 1
            if count == ticks:
                break
        assert count == ticks, (name, count)
        assert digest.hexdigest() == expected, (name, digest.hexdigest(), expected)
        print(f'PASS {name}, {ticks} consecutive frames', flush=True)


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
