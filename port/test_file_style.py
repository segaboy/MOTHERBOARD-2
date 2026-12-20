"""Restore the chosen window palette immediately when a saved file is opened.

python -B port/test_file_style.py GAME NEW_EVIDENCE
"""
from pathlib import Path
import json
import subprocess
import sys

from intro_inputs import start
from verify import controls, replay


def capture(game, evidence, name, flavor, cycle):
    path = evidence / name
    path.mkdir()
    script = path / 'input.json'
    # Quick title, select the first used file, then Settings, Speed and Sound.
    keys = start(quick=True) + [(11300, 128), (11700, 4), (12100, 128),
                                (12500, 128), (12900, 128)]
    if cycle:
        keys += [(13300, 2), (13700, 1)]
    replay(script, controls(*keys))
    exe = game / ('boothush.exe' if sys.platform == 'win32' else 'boothush')
    rgb = path / 'menu.rgb'
    # File 1 starts at offset 512. Its style is byte 291 of the record.
    args = [exe, '--machine', 'custom', '--board', game/'Phase-Distorter.bhm',
            '--images', game/'images.json', '--strict-full', '--coalesce-polls',
            '--warp-idle', '--idle-labels', game/'dashboard.json', '--skip-audio',
            '--ticks', '300000000', '--until-us', '14300000', '--timeout-ms', '60000',
            '--overlay', 'genesis.work_ram_64k:49:01',
            '--overlay', 'pce.cd_work_ram_64k:512:5044',
            '--overlay', f'pce.cd_work_ram_64k:803:{flavor:02x}',
            '--input', script, '--video-rgb', rgb, '--video-fps', '2']
    result = subprocess.run(args, capture_output=True, timeout=90)
    (path/'manifest.json').write_bytes(result.stdout)
    assert result.returncode == 0, (result.stdout[:500], result.stderr[:500])
    m = json.loads(result.stdout)
    assert m['status'] == 'guest_time_limit' and not m.get('fault')
    assert m['input_accounting']['delivered'] == 2 * len(keys)
    data = rgb.read_bytes()
    size = 320 * 240 * 3
    assert len(data) == size * 28
    return data[-size:]


def main(game, evidence):
    evidence.mkdir(parents=True, exist_ok=False)
    restored = capture(game, evidence, 'restored', 2, False)
    reselected = capture(game, evidence, 'reselected', 2, True)
    other = capture(game, evidence, 'other', 3, False)
    assert restored == reselected, 'Saved window style changes when re-selected'
    # Compare the stationary file window. The style cursor shifts in the
    # lower half even if the guest forgets to repaint its palette.
    top = 80 * 320 * 3
    assert restored[:top] != other[:top], 'Different saved styles rendered identically'
    print('PASS - restored window style matches the interactive choice.')


if __name__ == '__main__':
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
