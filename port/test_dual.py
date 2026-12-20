"""Cold-boot a private .bhc and a LakeSnes source with the same button timeline.

python -B port/test_dual.py PRIVATE.bhc ROM LIVE NEW_WORK [--stride 6] [--opening]
The default plays through setup, the three flyovers, the meteor and the first
walk. --opening checks all 3552 frames without skipping ahead at the title.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

from meteor import write_input
from world import US_DIGEST

ROOT = Path(__file__).resolve().parents[1]
RAM = 'genesis.work_ram_64k'
# Source controller state to board.player_io. Reject unmapped controls.
BUTTONS = {0: 0, 8: 64, 16: 1, 64: 4, 256: 128}
OPENING = {'publishers': (63, 595), 'dissolve': (815, 735), 'station': (1550, 947),
           'letters': (2675, 150), 'title': (2600, 952)}
# Fixed probes for the confirmation fade and camera motion. A frame slip used to turn the
# first pan's mean absolute channel error from 6.6 into 44.7.
MOTION = {'fade': (8491, 16), 'pan1': (8810, 12), 'pan2': (9615, 12),
          'pan3': (10570, 12), 'impact': (12192, 12)}
NIGHT = {'logos': (0, 600), 'skip-title': (600, 500), 'files': (1100, 1200),
         'names': (2300, 6000), 'confirmation': (8300, 207), 'onett': (8507, 2863),
         'bedroom': (11370, 1050), 'walk': (12420, 120), **MOTION}


def save(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')


def controls(work):
    pad = work/'source.csv'
    write_input(pad)
    # Hold Left for a third of a second after Ness gets out of bed.
    with pad.open('a', encoding='ascii') as stream:
        stream.write('12480 64\n12500 0\n')
    events = []
    for row in pad.read_text('ascii').splitlines():
        t, buttons = map(int, row.split())
        events.append(dict(device_id='board.player_io', pin='buttons',
                           time_ns=t*1_000_000_000//60, value=BUTTONS[buttons]))
    path = work/'port.json'
    save(path, {'events': events})
    return pad, path, len(events)


def validate(result, count, events, ranges, stride, opening):
    report = result['snes_comparison']
    segments = report['segments']
    assert result['status'] == 'guest_time_limit' and result['warp']['jumps'] > 0
    assert result['video']['captured_frames'] == count and not result['video']['dropped_frames']
    assert result['input_accounting']['delivered'] == events and not result['input_accounting']['pending']
    for name, (first, length) in ranges.items():
        expected = (first+length-1)//stride - (first-1)//stride
        assert segments[name]['frames_compared'] == expected, name
    if stride == 1:
        assert report['audio']['frames'] == count
    if opening:
        assert report['audio']['envelope_correlation'] > .98
        assert segments['full']['mean_abs_channel_error_0_to_255'] < 5
        assert segments['full']['pixel_fraction_after_3bit_quantization'] > .95
    else:
        # The long naming sequence can hide a bad pan or a stuck menu.
        # Bound each scene separately, including the first walk after impact.
        limits = {'full': 10, 'logos': 2, 'skip-title': 10, 'files': 15,
                  'names': 14, 'confirmation': 12, 'onett': 5, 'bedroom': 4,
                  'walk': 7, **{name: 10 for name in MOTION}, 'impact': 6}
        for name, limit in limits.items():
            error = segments[name]['mean_abs_channel_error_0_to_255']
            assert error < limit, (name, error, segments[name]['worst_port_frame'])
        assert segments['full']['pixel_fraction_after_3bit_quantization'] > .98
        if stride == 1:
            # The longer run has lower audio agreement than the intro. Guard against further drift.
            assert report['audio']['envelope_correlation'] > .65
        ram = bytes.fromhex(result['inspections'][0]['bytes'])
        x, y = int.from_bytes(ram[6:8], 'big'), int.from_bytes(ram[8:10], 'big')
        assert ram[4] == ram[12] == 1 and 8000 < x < 8120 and 1070 < y < 1140, (x, y, ram.hex())
    return report


def run(bh, args):
    work = args.work
    source_pad, port_pad, events = ('-', None, 0) if args.opening else controls(work)
    count = 3552 if args.opening else 12540
    ranges = {'full': (0, count), **(OPENING if args.opening else NIGHT)}
    stride = args.stride
    live = [args.live, args.rom, count, source_pad, 0, stride]
    with bh.open_cartridge(args.cartridge, check_design=True, scratch_parent=work) as cart:
        labels = cart.root/'game/assets/dashboard.json'
        port = ['--board', cart.board, '--images', cart.images, '--strict-full',
                '--coalesce-polls', '--warp-idle', '--idle-labels', labels,
                '--ticks', 9_000_000_000, '--timeout-ms', 360000,
                '--until-us', count*1_000_000//60 + 5500, '--snes-stride', stride,
                '--overlay', RAM+':49:02', '--inspect-bank', RAM+':0:55']
        if port_pad:
            port += ['--input', port_pad]
        if stride == 1:
            port += ['--snes-audio', '--capture-seconds', count//60 + 1]
        else:
            port += ['--skip-audio']
        for name, (first, length) in ranges.items():
            port += ['--snes-range', f'{name}:{first}:{first}:{length}']
        try:
            result = bh.dual_playthrough(live, port, timeout=390)
        except Exception as error:
            if hasattr(error, 'report'):
                save(work/'failure.json', error.report)
            raise
    save(work/'manifest.json', result)
    report = validate(result, count, events, ranges, stride, args.opening)
    hashes = {name: hashlib.sha256(path.read_bytes()).hexdigest()
              for name, path in [('cartridge', args.cartridge), ('runner', args.live),
                                 ('host', Path(bh.executable))]}
    summary = dict(scenario='opening' if args.opening else 'new-game-to-first-walk',
                   sha256=hashes, rom_payload_sha256=US_DIGEST, events=events,
                   guest_seconds=count/60, wall_seconds=result['dual_playthrough']['wall_seconds'],
                   stride=stride, video=report['segments']['full'], audio=report.get('audio'))
    save(work/'summary.json', summary)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('cartridge', 'rom', 'live', 'work'):
        parser.add_argument(name, type=lambda p: Path(p).resolve())
    parser.add_argument('--stride', type=int, default=1,
                        help='sample every Nth frame, 1..12. Audio requires 1')
    parser.add_argument('--opening', action='store_true')
    args = parser.parse_args()
    if not __debug__ or not 1 <= args.stride <= 12 or args.opening and args.stride != 1:
        parser.error('enable assertions and use stride 1..12 (1 only for --opening)')
    if any((p/'.git').exists() for p in (args.work, *args.work.parents)):
        parser.error('keep private evidence outside Git')
    data = args.rom.read_bytes()
    if len(data) == 0x300200:
        data = data[512:]
    if hashlib.sha256(data).hexdigest() != US_DIGEST:
        parser.error('expected a US cartridge image matching the game build')
    sys.path.insert(0, os.environ.get('BOOTHUSH_SDK', str(ROOT.parent/'boothush/sdk')))
    from boothush import BootHush
    args.work.mkdir(parents=True, exist_ok=False)
    run(BootHush(os.environ['BOOTHUSH_EXE']), args)
