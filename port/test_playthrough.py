"""Drive a cold New Game, replay it on the private cartridge and compare the opening.

Use a fresh work directory outside the checkout. The only New Game overlay
selects the same reduced-flash start as Play.cmd. The isolated chapter boots
are separate checks. No chapter save or objective shortcut feeds the walk.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter

RAM = 'genesis.work_ram_64k'
SAVE = 'pce.cd_work_ram_64k'
ROOT = Path(__file__).resolve().parents[1]
BUDGET_MS = 600_000
# Entry byte and expected story when the chapter banner opens.
CHAPTERS = {
    'night': (1, 1), 'homecoming': (2, 10), 'arcade': (36, 15),
    'giant-step': (3, 15), 'road': (6, 20), 'twoson': (7, 30),
    'happy-happy': (8, 31), 'lilliput': (9, 39), 'saturn': (30, 45),
    'fourside': (31, 52), 'winters': (32, 60), 'scaraba': (33, 67),
    'lumine': (34, 74), 'finale': (35, 79),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, doc):
    with path.open('x', encoding='utf-8') as f:
        json.dump(doc, f, indent=2)
        f.write('\n')


def record(game, library):
    from campaign_walk import Walker, early, late
    start = perf_counter()
    b = Walker(game, library)
    try:
        early(b)
        late(b)
        assert b.mode == 2 and b.story == 83 and b.info[54] == 1
        assert b.info[40:42] == bytes([31, 4]) and b.save[45] == 63
        # Check the 68000 actually wrote the credits to the Genesis text plane.
        # Each visible glyph is a big-endian tile entry with the UI palette.
        glyphs = b''.join(bytes([0x60, c]) for c in b'THE END ... ?')
        plane = b.read(b'genesis.vram_64k', 65536)[0xc000:0xd000]
        offset = plane.find(glyphs)
        assert offset >= 0 and offset % 128 == 6, 'Ending text missing from the dialogue window'
        return dict(ending_offset=0xc000 + offset, images_sha256=digest(game / 'images.json'),
                    board_library_sha256=digest(library),
                    wall_seconds=perf_counter() - start, guest_time_us=b.us,
                    events=b.events, milestones=b.milestones,
                    terminal_info_hex=b.info.hex(), terminal_save_hex=b.save.hex())
    finally:
        b.close()


def check_recording(game, library, recording):
    from intro_inputs import script
    assert 0xc000 <= recording['ending_offset'] < 0xd000
    assert recording['images_sha256'] == digest(game / 'images.json')
    assert recording['board_library_sha256'] == digest(library)
    intro, release = script(quick=True, shortcuts=False)
    events = recording['events']
    before = [(t, v) for t, v in events if t < release * 1000]
    assert before == [(t * 1000, v) for t, v in intro if t < release], 'Unexpected setup input'
    # No R at any time. No E after file selection and naming.
    end = recording['guest_time_us']
    assert 0 < end <= 3_300_000_000 and 0 < len(events) <= 65536
    previous = -1
    for t, v in events:
        assert type(t) is int and previous < t < end
        assert type(v) is int and 0 <= v <= 1023 and not v & 256
        assert t < release * 1000 or not v & 64, 'Objective menu was used'
        previous = t
    stages = [stage for stage, _ in recording['milestones']]
    assert stages == list(range(1, 84)), f'Unexpected story progression {stages}'
    return {'events': [dict(device_id='board.player_io', time_ns=t*1000,
                            pin='buttons', value=v) for t, v in events]}


def run_suite(bh, work, board, images, labels, recording, jobs):
    common = ['--board', str(board), '--images', str(images), '--strict-full',
              '--coalesce-polls', '--warp-idle', '--idle-labels', str(labels), '--skip-media']
    end = recording['guest_time_us']
    # Require actual credit text on screen, not just a completed save.
    observations = [(RAM, 4, '02'), (RAM, 12, '53'), (RAM, 40, '1f04'),
                    (RAM, 54, '01'), (SAVE, 24, '0053'), (SAVE, 45, '3f')]
    observations.append(('genesis.vram_64k', recording['ending_offset'],
                         ''.join(f'60{c:02x}' for c in b'THE END ... ?')))
    checks = [arg for bank, offset, value in observations
              for arg in ('--inspect-bank', f'{bank}:{offset}:{len(value)//2}')]
    args = common + ['--ticks', '30000000000', '--timeout-ms', str(BUDGET_MS),
                     '--until-us', str(end), '--overlay', RAM+':49:01',
                     '--input', str(work/'buttons.json'), *checks]
    wanted = dict(status='guest_time_limit', requested_stop_us=end,
                  warp=dict(enabled=True, skip_audio=True, skip_video=True),
                  input_accounting=dict(delivered=len(recording['events']), pending=0),
                  inspections=[dict(bytes=v) for _, _, v in observations])
    cases = [dict(name='new-game-to-credits', argv=args, expect=wanted)]
    for name, (entry, stage) in CHAPTERS.items():
        chapter = common + ['--ticks', '50000000', '--timeout-ms', '30000',
                            '--until-us', '800000', '--overlay', f'{RAM}:48:{entry:02x}',
                            '--inspect-bank', SAVE+':24:2']
        cases.append(dict(name=name, argv=chapter,
                          expect=dict(status='guest_time_limit', inspections=[dict(bytes=f'{stage:04x}')])))
    suite = work / 'suite.json'
    write(suite, dict(schema_version='boothush.verify_suite.v1', cases=cases))
    try:
        result = bh.verify_suite(suite, jobs=jobs, timeout=BUDGET_MS//1000 + 120)
    except Exception as error:
        if hasattr(error, 'report'):
            write(work / 'suite-report.json', error.report)
        raise
    write(work / 'suite-report.json', result)
    assert result['passed'] == len(cases) and not result['failed']
    return result


def compare(exe, trace, work, board, images, labels):
    # The source-lighting launcher plays 3,552 timeline frames before the reel.
    # The inclusive first sample is at 1/60 s. Stop just after the final one.
    ranges = {'opening': (0, 3552), 'publishers': (63, 595), 'dissolve': (815, 735),
              'station': (1550, 947), 'letters': (2675, 150), 'title': (2600, 952)}
    args = [exe, '--machine', 'custom', '--board', board, '--images', images,
            '--strict-full', '--coalesce-polls', '--ticks', '500000000',
            '--timeout-ms', '180000', '--until-us', '59208000', '--overlay', RAM+':49:02',
            '--warp-idle', '--idle-labels', labels, '--compare-snes', trace, '--snes-audio',
            '--snes-report', work/'comparison.json', '--capture-seconds', '60',
            '--evidence', work/'opening']
    for name, (first, count) in ranges.items():
        args.extend(['--snes-range', f'{name}:{first}:{first}:{count}'])
    start = perf_counter()
    proc = subprocess.run(args, capture_output=True, timeout=210)
    elapsed = perf_counter() - start
    m = json.loads(proc.stdout)
    if proc.returncode:
        raise RuntimeError(m.get('error', m.get('snes_comparison', m['status'])))
    assert m['status'] == 'guest_time_limit' and m['warp']['jumps'] > 0
    assert m['video']['captured_frames'] == 3552 and not m['video']['dropped_frames']
    report = m['snes_comparison']
    assert report['status'] == 'ok' and report['audio']['frames'] == 3552
    assert report['audio']['envelope_correlation'] > .98
    for name, (_, count) in ranges.items():
        assert report['segments'][name]['frames_compared'] == count, name
    opening = report['segments']['opening']
    assert opening['mean_abs_channel_error_0_to_255'] < 5
    assert opening['pixel_fraction_after_3bit_quantization'] > .95
    assert report['segments']['letters']['pixel_fraction_after_3bit_quantization'] > .995
    return dict(wall_seconds=elapsed, video=opening, audio=report['audio'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('game', 'cartridge', 'trace', 'work'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--recording', type=Path, help='reuse button timings for the identical guest and library')
    parser.add_argument('--jobs', type=int, default=4)
    args = parser.parse_args()
    if not __debug__:
        parser.error('assertions are required')
    game, cart, trace, work = (p.resolve() for p in (args.game, args.cartridge, args.trace, args.work))
    exe = Path(os.environ.get('BOOTHUSH_EXE', game/'boothush.exe')).resolve()
    lib = Path(os.environ.get('BOOTHUSH_BOARD_LIBRARY', exe.with_name('boothush_board.dll'
               if os.name == 'nt' else 'libboothush_board.so'))).resolve()
    sdk = Path(os.environ.get('BOOTHUSH_SDK', ROOT.parent/'boothush'/'sdk')).resolve()
    if any(work.is_relative_to(repo) for repo in (ROOT, sdk.parent)):
        parser.error('keep evidence outside both checkouts')
    sys.path.insert(0, str(sdk))
    from boothush import BootHush
    bh = BootHush(exe)
    work.mkdir(parents=True, exist_ok=False)
    recording = (json.loads(args.recording.read_bytes()) if args.recording else record(game, lib))
    buttons = check_recording(game, lib, recording)
    write(work/'recording.json', recording)
    write(work/'buttons.json', buttons)
    with bh.open_cartridge(cart, check_design=True, scratch_parent=work) as mounted:
        labels = mounted.root/'game'/'assets'/'dashboard.json'
        assert digest(labels) == digest(game/'dashboard.json')
        assert json.loads(mounted.images.read_bytes())['images'] == json.loads((game/'images.json').read_bytes())['images']
        comparison = compare(exe, trace, work, mounted.board, mounted.images, labels)
        # Use paths relative to the verified cartridge root. The SDK removes
        # its temporary extraction at exit, and a later mount gets a new name.
        from contextlib import chdir
        with chdir(mounted.root):
            result = run_suite(bh, work, mounted.board.relative_to(mounted.root),
                               mounted.images.relative_to(mounted.root), labels.relative_to(mounted.root),
                               recording, args.jobs)
    summary = dict(cartridge_sha256=digest(cart), executable_sha256=digest(exe),
                   library_sha256=digest(lib), input_count=len(recording['events']),
                   guest_seconds=recording['guest_time_us']/1e6,
                   controller_seconds=recording['wall_seconds'],
                   replay_ms=result['cases'][0]['elapsed_ms'], suite_ms=result['elapsed_ms'],
                   passed=result['passed'], failed=result['failed'], comparison=comparison)
    write(work/'summary.json', summary)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
