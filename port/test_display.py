"""Presentation regressions on a built game. Uses a hidden test HWND only."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def run(game, hidden, tmp):
    exe = game / 'boothush.exe'
    root = Path(__file__).resolve().parents[1]
    verify = next((p for p in (root / 'boothush/tests/verify_dashboard.py',
                               root.parent / 'boothush/tests/verify_dashboard.py') if p.is_file()),
                  root / 'boothush/tests/verify_dashboard.py')
    common = ['--machine', 'custom', '--board', game/'Phase-Distorter.bhm',
              '--images', game/'images.json', '--strict-full', '--coalesce-polls',
              '--ticks', '60000000', '--timeout-ms', '45000']
    original = None
    screens = []
    for mode in ('off', 'soft', 'strong'):
        image = tmp / (mode+'.bmp')
        evidence = tmp / mode
        data = json.loads(subprocess.check_output([exe, *common, '--until-us', '1150000',
            '--evidence', evidence, '--dashboard-labels', game/'dashboard.json',
            '--dashboard-bmp', image, '--scanlines', mode]))
        assert data['presentation'] == dict(scanlines=mode, source_width=256, source_height=224)
        subprocess.run([sys.executable, '-B', verify, evidence, image, '--boothush', exe], check=True)
        raw = image.read_bytes()[54:]
        panel = b''.join(raw[(y*1920+1440)*4:(y+1)*1920*4] for y in range(1080))
        guest = [data[k] for k in ('audio','video','masters','devices')]
        if original is None:
            original = (guest, panel)
        assert (guest, panel) == original, 'filter changed either guest or telemetry'
        screens.append(raw)
    assert len(set(screens)) == 3
    print('PASS: three distinct outputs, identical guest state, PCM, publications and telemetry.')
    if not hidden:
        return
    settings = json.loads((game/'dashboard.json').read_bytes())
    settings['$panel']['profile'] = True
    labels = tmp/'test.json'
    labels.write_text(json.dumps(settings))
    windows = []
    for start, end in [('off','soft'), ('soft','strong'), ('strong','off')]:
        # The test executable posts one F3 keydown and an autorepeat, then
        # exercises F2, F11, focus, guest controls and Esc. No desktop input.
        activity = tmp/(start+'-activity.json')
        result = json.loads(subprocess.check_output([hidden, *common, '--until-us', '4500000',
            '--activity-json', activity,
            '--play-window', '--dashboard', '--dashboard-labels', labels, '--scanlines', start,
            '--overlay', 'genesis.work_ram_64k:49:01']))
        assert result['status'] == 'window_closed'
        assert result['play']['input'] == 'hidden_test_messages'
        assert result['presentation']['scanlines'] == end
        profile = json.loads(activity.read_bytes())['host_profile']
        assert profile['draws'] > 100
        assert result['play']['output_failures'] == 0
        windows.append(result['play']['pcm_sha256'])
        print('F3', start, 'to', end, profile, result['video']['published_frames'])
    assert len(set(windows)) == 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game', type=Path)
    parser.add_argument('--hidden-test', type=Path)
    args = parser.parse_args()
    if args.hidden_test and args.hidden_test.name != 'boothush_board_window_test.exe':
        parser.error('use the dedicated hidden test binary for --hidden-test')
    with tempfile.TemporaryDirectory() as scratch:
        run(args.game.resolve(), args.hidden_test, Path(scratch))
