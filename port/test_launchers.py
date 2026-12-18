"""Verify all 20 Windows .cmd launchers parse valid BootHush CLI flags and boot cleanly.

    python -B port/test_launchers.py GAME WORK_DIR

Parses the exact command line from every .cmd launcher in GAME, strips only
interactive window/gamepad switches (--play-window, --gamepad), substitutes a
bounded headless run (--ticks, --until-us, --timeout-ms, isolated --battery-file
and --evidence), executes boothush.exe, and asserts clean exit, rendered frames,
and the exact expected chapter story state in saved RAM.
"""
import json
from pathlib import Path
import shlex
from struct import unpack
import subprocess
import sys


EXPECTED_CHAPTER_STORIES = {
    'Onett.cmd': 0,
    'First-Night.cmd': 1,
    'Homecoming.cmd': 10,
    'Onett-Arcade.cmd': 15,
    'Giant-Step.cmd': 15,
    'Road-to-Twoson.cmd': 20,
    'Twoson.cmd': 30,
    'Happy-Happy.cmd': 31,
    'Lilliput-Steps.cmd': 39,
    'Saturn-Valley.cmd': 45,
    'Fourside.cmd': 52,
    'Dalaam.cmd': 60,
    'Scaraba.cmd': 67,
    'Lumine.cmd': 74,
    'Finale.cmd': 79,
}

OPENING_LAUNCHERS = {
    'Play.cmd', 'Classic-Fades.cmd', 'Original-Flashes.cmd', 'Source-Colors.cmd',
}

VIEWER_LAUNCHERS = {
    'Battle-Viewer.cmd', 'Sprite-Viewer.cmd',
}

ALL_EXPECTED = set(EXPECTED_CHAPTER_STORIES) | OPENING_LAUNCHERS | VIEWER_LAUNCHERS


def parse_cmd_invocation(cmd_path: Path):
    text = cmd_path.read_text(encoding='ascii')
    lines = [l.strip() for l in text.splitlines() if 'boothush.exe' in l.lower()]
    assert len(lines) == 1, f'{cmd_path.name}: expected 1 boothush.exe invocation, found {len(lines)}'
    line = lines[0].split('>', 1)[0].strip()
    tokens = shlex.split(line, posix=False)
    tokens = [t[1:-1] if len(t) >= 2 and t[0] == '"' and t[-1] == '"' else t for t in tokens]
    assert tokens[0].lower().endswith('boothush.exe'), f'{cmd_path.name}: unexpected executable {tokens[0]!r}'
    return tokens[1:]


def to_headless(tokens, work: Path, stem: str):
    out = []
    saw_play_window = False
    saw_dashboard = False
    saw_dashboard_labels = False
    saw_scanlines = False
    battery_file = None
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok == '--play-window':
            saw_play_window = True
            i += 1
        elif tok == '--gamepad':
            i += 1
        elif tok == '--dashboard':
            saw_dashboard = True
            i += 1
        elif tok == '--scanlines':
            saw_scanlines = True
            out.extend([tok, tokens[i + 1]])
            i += 2
        elif tok in ('--ticks', '--timeout-ms', '--until-us'):
            i += 2
        elif tok == '--battery-file':
            battery_file = work / f'{stem}.bhs'
            out.extend(['--battery-file', str(battery_file)])
            i += 2
        elif tok == '--dashboard-labels':
            saw_dashboard_labels = True
            out.extend([tok, tokens[i + 1]])
            i += 2
        else:
            out.append(tok)
            i += 1
    assert saw_play_window, f'{stem}: launcher missing --play-window'
    assert saw_dashboard, f'{stem}: launcher missing --dashboard'
    assert saw_dashboard_labels, f'{stem}: launcher missing --dashboard-labels'
    assert saw_scanlines, f'{stem}: launcher missing --scanlines'
    ev = work / stem
    panel = work / f'{stem}-panel.bmp'
    out.extend([
        '--dashboard-bmp', str(panel),
        '--ticks', '100000000',
        '--timeout-ms', '30000',
        '--until-us', '450000',
        '--evidence', str(ev),
    ])
    return out, ev, battery_file, panel


def main():
    if len(sys.argv) != 3:
        raise SystemExit('usage: test_launchers.py GAME WORK_DIR')
    game = Path(sys.argv[1]).resolve()
    work = Path(sys.argv[2]).resolve()
    work.mkdir(parents=True, exist_ok=True)
    exe = game / 'boothush.exe'
    assert exe.is_file(), f'missing {exe}'

    found = {p.name for p in game.glob('*.cmd')}
    assert found == ALL_EXPECTED, f'launcher mismatch: missing={ALL_EXPECTED - found}, extra={found - ALL_EXPECTED}'

    for name in sorted(ALL_EXPECTED):
        cmd_path = game / name
        tokens = parse_cmd_invocation(cmd_path)
        args, ev, battery_file, panel = to_headless(tokens, work, cmd_path.stem)
        proc = subprocess.run(
            [str(exe), *args],
            cwd=str(game),
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert proc.returncode == 0, f'{name}: exit={proc.returncode}\nstdout={proc.stdout}\nstderr={proc.stderr}'
        report = json.loads(proc.stdout)
        ticks = report.get('ticks_completed', 0)
        assert ticks > 0, f'{name}: zero ticks executed'
        assert (ev / 'frame.ppm').is_file() and (ev / 'frame.ppm').stat().st_size > 1000, f'{name}: missing frame.ppm'
        assert panel.is_file() and panel.stat().st_size > 1000, f'{name}: missing dashboard-bmp'

        if name in EXPECTED_CHAPTER_STORIES:
            assert battery_file is not None and battery_file.is_file(), f'{name}: expected battery save'
            blob = battery_file.read_bytes()
            assert blob.startswith(b'BHBAT01\n') and len(blob) > 256, f'{name}: unexpected .bhs size {len(blob)}'
            raw = blob[-256:]
            fields = unpack('>16H', raw[:32])
            magic, x, y, _d, hp = fields[:5]
            story = fields[12]
            expected_story = EXPECTED_CHAPTER_STORIES[name]
            assert magic == 0x5044, f'{name}: bad save magic {magic:#x}'
            assert story == expected_story, f'{name}: expected story {expected_story}, got {story}'
            print(f'OK  {name:22s} story={story:2d} at ({x:4d},{y:4d}) HP={hp:3d} ticks={ticks}', flush=True)
        elif name in OPENING_LAUNCHERS:
            assert battery_file is not None and battery_file.is_file(), f'{name}: expected opening battery save'
            blob = battery_file.read_bytes()
            assert blob.startswith(b'BHBAT01\n') and len(blob) > 2048, f'{name}: expected 2048-byte Opening.bhs, got {len(blob)}'
            print(f'OK  {name:22s} opening 2048B save ticks={ticks}', flush=True)
        else:
            assert battery_file is None, f'{name}: viewer should not touch battery save'
            print(f'OK  {name:22s} viewer (no save) ticks={ticks}', flush=True)

    print(f'PASS - all {len(ALL_EXPECTED)} launchers verified headlessly with exact chapter states.', flush=True)


if __name__ == '__main__':
    main()
