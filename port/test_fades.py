"""Compare two builds at 60 Hz, before the display scaler and MP4 encoder.

python -B port/test_fades.py OLD_GAME NEW_GAME NEW_EVIDENCE [--render-reference RELEASE_GAME]

The two cold boots per version need about 3 GiB total. The first sends a
single Start press at 56.300 s. The second enters the Onett chapter directly.
No window, saved game or host input participates. Run again with the same
output root and --candidate NAME to compare another build to the same baseline.
When the art has changed since OLD_GAME, supply a separate released build with
the same art. Every captured frame must then match that release byte for byte.
OLD_GAME still provides the stepped fade curves and historical differences.

Use --five-cards with a three-card baseline to compare the redesigned
opening. Match each shared mark by its own fade anchors. Check the new
marks independently and count displayed colors on the settled title.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np


# Inclusive 60 Hz sample windows. Include the last held frame and the first
# frame at the target. Use fixed anchors, with no search for better alignment.
# Onett's first sample corresponds to source tick 8506.
OPENING = {
    'nintendo_in': (62, 90), 'nintendo_out': (269, 298),
    'ape_in': (302, 330), 'ape_out': (449, 478),
    'halken_in': (482, 510), 'halken_out': (629, 658),
    'giygas_in': (814, 983), 'station_out': (2197, 2497),
    'title_out': (3379, 3436), 'files_in': (3460, 3489),
}
MARKS = ('nintendo', 'ape', 'boothush', 'stingfeld', 'halken')
OLD_HOLDS = {'nintendo': 150, 'ape': 391, 'halken': 571}
CARDS = {mark: (63+120*i, 178+120*i) for i, mark in enumerate(MARKS)}
ONETT = {}
for n, (field, field_out, field_end, card) in enumerate([
        (8640, 8947, 9059, 9074), (9450, 9775, 9887, 9904),
        (10277, 10976, 11088, 11103)], 1):
    ONETT[f'pan{n}_in'] = field - 8507, field + 28 - 8506
    ONETT[f'pan{n}_out'] = field_out - 8507, field_end - 8506
    ONETT[f'card{n}_in'] = card - 8507, card + 42 - 8506
    ONETT[f'card{n}_out'] = card + 222 - 8507, card + 264 - 8506
ONETT['bedroom_in'] = 2993, 3022

# Quiet intervals and representative full-brightness frames are independent
# of the count of visible shades. A dark level rounding to black early in the
# old game should not force a shorter fade in the new one.
CASES = {
    'opening': (1, 59000, OPENING,
                [(0, 61), (299, 301), (479, 481), (660, 813), (2498, 2598), (3438, 3459)],
                [150, 391, 571, 1000, 1630, 2180, 3360, 3500]),
    'onett': (8, 53500, ONETT,
              [(0, 132), (555, 566), (834, 942), (1383, 1396), (1664, 1769),
               (2584, 2595), (2863, 2992)],
              [301, 698, 1100, 1510, 2200, 2715, 3100]),
}
HEADER = b'P6\n320 240\n255\n'
BLACK = hashlib.sha256(HEADER + bytes(320*240*3)).hexdigest()
Y = ((np.arange(224)*240+223)//224)[:, None]
X = ((np.arange(256)*320+255)//256)[None, :]


def capture(game, root, name):
    mode, ms, *_ = CASES[name]
    root.mkdir(exist_ok=True, parents=True)
    dst = root/name
    manifest = dst/'run_manifest.json'
    if not manifest.exists():
        args = [game/'boothush.exe', '--machine', 'custom', '--board', game/'Phase-Distorter.bhm',
                '--images', game/'images.json', '--strict-full', '--coalesce-polls',
                '--ticks', '700000000', '--until-us', str(ms*1000), '--timeout-ms', '240000',
                '--capture-seconds', '60', '--video-fps', '60',
                '--overlay', f'genesis.work_ram_64k:49:{mode:02x}', '--evidence', dst]
        if name == 'opening':
            events = [dict(device_id='board.player_io', time_ns=t*1000000, pin='buttons', value=v)
                      for t, v in [(56300, 64), (56410, 0)]]
            script = root/'input.json'
            script.write_text(json.dumps({'events': events}), encoding='ascii')
            args.extend(['--input', script])
        print('Capturing', dst, flush=True)
        p = subprocess.run(args, capture_output=True, timeout=300)
        if p.returncode:
            raise RuntimeError((p.stdout[:400], p.stderr[:400]))
    report = json.loads(manifest.read_bytes())
    images = json.loads((game/'images.json').read_bytes())
    hashes = {i['target_id']: i['sha256'] for i in images['images']}
    video = report['video']
    if (report['status'] != 'guest_time_limit' or report['requested_stop_us'] != ms*1000
            or report['guest_image_hashes'] != hashes or report['lock_sha256'] != images['board_lock_sha256']
            or report['applied_overlays'][0]['sha256'] != hashlib.sha256(bytes([mode])).hexdigest()
            or report['input_accounting']['delivered'] != (2 if name == 'opening' else 0)
            or report['audio']['mix']['clipped'] or video['dropped_frames']
            or video['capture_fps'] != 60 or video['source_format'] != 'PCE_VDC_GENESIS_VDP'
            or len(video['samples']) != video['captured_frames'] or video['captured_frames'] < ms*60//1000-1):
        raise ValueError(f'Unexpected run or stale capture in {dst}. Use a new evidence path.')
    return [s['sha256'] for s in video['samples']]


def pixels(folder, hashes, i):
    data = (folder/'frames'/f'frame_{i:04d}.ppm').read_bytes()
    if not data.startswith(HEADER) or hashlib.sha256(data).hexdigest() != hashes[i]:
        raise ValueError(f'Damaged frame {i} in {folder}')
    return np.frombuffer(data, dtype='u1', offset=len(HEADER)).reshape(240, 320, 3)[Y, X]


def colors(rgb):
    return int(np.unique(rgb.reshape(-1, 3), axis=0).shape[0])


def check_cards(folder, hashes, issues):
    """The new marks have no historical counterpart. Check all five holds."""
    from marks import load

    cards = {}
    for mark, (start, end) in CARDS.items():
        middle = (start+end)//2
        art = hashes[middle]
        if art == BLACK or any(h != art for h in hashes[start+27:end-28]):
            issues.append(f'{mark}: blank or unstable full-brightness hold')
        rgb = pixels(folder, hashes, middle)
        count = int(np.any(rgb, axis=2).sum())
        if mark not in OLD_HOLDS:
            if rgb[::223, ::255].any() or count < 400 or not (np.ptp(rgb, axis=2) > 32).any():
                issues.append(f'{mark}: missing color mark or black surround')
            page, inks = load({'boothush': 'BootHush', 'stingfeld': 'Stingfeld'}[mark])
            # On this board the paired DAC steps are at most five codes
            # apart. A correctly placed sprite stays within half that gap.
            if np.abs(rgb.astype(int) - inks[page]).max() > 2:
                issues.append(f'{mark}: wrong placement, missing pixels or incorrect inks')
        cards[mark] = dict(sample=middle, sha256=art, colors=colors(rgb), lit_pixels=count)
    if len({c['sha256'] for c in cards.values()}) != len(CARDS):
        issues.append('Duplicate publisher cards')
    return cards


def curve(folder, hashes, start, end, rising):
    luma, peak, pedestal = [], [], []
    for i in range(start, end+1):
        rgb = pixels(folder, hashes, i)
        # Luma is a weighted mean of displayed code values. Motion can change
        # that mean independently of the fade. Track the brightest channel too.
        mean = [rgb[:, :, c].mean() for c in range(3)]
        luma.append(round(float(np.dot(mean, [0.2126, 0.7152, 0.0722])), 5))
        peak.append(int(rgb.max()))
        pedestal.append(int(rgb[0, 0, 0]))
    d = np.diff(peak) * (1 if rising else -1)
    dy = np.diff(luma) * (1 if rising else -1)
    changes = np.flatnonzero(d)
    longest = int(np.diff(np.r_[0, changes+1, len(peak)]).max())
    return dict(peak_levels=len(set(peak)), held_peak_steps=int((d == 0).sum()),
                longest_peak_hold=longest, peak_reversals=int((d < 0).sum()),
                largest_reverse_step=max(0, -int(d.min())), max_peak_step=int(abs(d).max()),
                peak_change_range=[int(start+i+1) for i in changes[[0, -1]]] if changes.size else [],
                max_luma_step=round(float(abs(dy).max()), 5),
                largest_luma_reversal=max(0., round(float(-dy.min()), 5)),
                luma_levels=len(set(luma)), corner_levels=len(set(pedestal)),
                peak=peak, mean_luma=luma)


def compare(old, new, root, candidate, render_reference=None, five_cards=False):
    result = {'sample_rate': 60, 'cases': {}, 'issues': []}
    issues = result['issues']
    for name, (_, _, windows, dark, holds) in CASES.items():
        before, after = root/'before', root/candidate
        a, b = capture(old, before, name), capture(new, after, name)
        original = windows
        anchors = {i: i for i in holds}
        redesigned = five_cards and name == 'opening'
        if redesigned:
            cards = check_cards(after/name, b, issues)
            windows = {}
            for mark, (start, end) in CARDS.items():
                windows[mark+'_in'] = (start-1, start+27)
                windows[mark+'_out'] = (end-29, end)
            windows.update({key: span for key, span in original.items() if span[0] >= 658})
            dark = [(0, 61), *((end, end+4) for _, end in CARDS.values()),
                    *[(lo, hi) for lo, hi in dark if lo >= 658]]
            anchors = {cards[mark]['sample']: index for mark, index in OLD_HOLDS.items()}
            anchors.update({i: i for i in holds if i >= 658 and i != 3360})
            # The redesigned title deliberately changes the settled picture.
            title = [colors(pixels(path/name, hashes, 3360))
                     for path, hashes in ((before, a), (after, b))]
            print('Title colors at frame 3360:', *title)
            if title[1] <= title[0]:
                issues.append('No increase in visible title colors')
            holds = [card['sample'] for card in cards.values()] + [i for i in holds if i >= 658]
        historical = [i for i, old_index in anchors.items() if a[old_index] != b[i]]
        reference = a
        if render_reference is not None:
            reference = capture(render_reference, root/'release', name)
            if len(reference) != len(b):
                issues.append(f'{name}: released and candidate frame counts differ')
            changed = [i for i, (x, y) in enumerate(zip(reference, b)) if x != y]
            if changed:
                issues.append(f'{name}: {len(changed)} frames differ from release, first at {changed[0]}')
            print(f'{name}: checked {len(reference)} release frames, {len(changed)} changed, '
                  f'legacy plateau differences {historical}', flush=True)
        mismatch = [i for i in holds if reference[i] != b[i]] if render_reference else historical
        flashes = [i for lo, hi in dark for i in range(lo, hi+1) if b[i] != BLACK]
        if mismatch:
            issues.append(f'{name}: changed plateau frames {mismatch}')
        if flashes:
            issues.append(f'{name}: nonblack frames during blanking {flashes}')
        case = dict(full_frame_checks=holds, changed_full_frames=mismatch, lit_during_blank=flashes,
                    captured_frames=[len(a), len(b)], fades={})
        if redesigned:
            case.update(publishers=cards, baseline_samples=anchors, title_colors=title)
        if render_reference is not None:
            case.update(legacy_plateau_differences=historical,
                        release_frames=len(reference), changed_release_frames=changed)
        result['cases'][name] = case
        for key, (start, end) in windows.items():
            rising = key.endswith('_in')
            y = curve(after/name, b, start, end, rising)
            if redesigned and key.split('_')[0] in CARDS:
                if (y['peak_levels'] < 24 or y['max_peak_step'] > 18
                        or y['peak_reversals'] or y['largest_luma_reversal'] > .1
                        or y['peak'][0 if rising else -1] > 4):
                    issues.append(f'{key}: missed, uneven or reversed publisher fade')
            if key not in original:
                case['fades'][key] = dict(window=[start, end], before=None, after=y)
                print(f"{key:16} new mark, peak levels {y['peak_levels']:3}   "
                      f"max step {y['max_peak_step']:2}", flush=True)
                continue
            x = curve(before/name, a, *original[key], rising)
            case['fades'][key] = dict(window=[start, end], before=x, after=y)
            if redesigned:
                case['fades'][key]['baseline_window'] = original[key]
            print(f"{key:16} peak levels {x['peak_levels']:3} -> {y['peak_levels']:3}   "
                  f"max step {x['max_peak_step']:2} -> {y['max_peak_step']:2}   "
                  f"reversals {y['peak_reversals']:2}   "
                  f"peak changes {x['peak_change_range']} -> {y['peak_change_range']}", flush=True)
            if not y['peak_change_range'] or y['peak_levels'] < x['peak_levels']:
                issues.append(f'{key}: lost peak levels')
            if y['largest_reverse_step'] > max(1, x['largest_reverse_step']):
                issues.append(f'{key}: peak reversal')
            # During camera moves a new patch of scenery can raise the
            # frame mean even with a monotonic dimmer. Gate static art only.
            if not key.startswith('pan') and y['largest_luma_reversal'] > .1:
                issues.append(f'{key}: reverse luma step above 0.1')
            if y['peak'][0 if rising else -1] > 4:
                issues.append(f'{key}: black endpoint missed')
    ramps = [r for case in result['cases'].values() for r in case['fades'].values() if r['before']]
    result['more_peak_levels'] = sum(r['after']['peak_levels'] > r['before']['peak_levels'] for r in ramps)
    result['smaller_worst_luma_step'] = sum(r['after']['max_luma_step'] < r['before']['max_luma_step']
                                             for r in ramps)
    print('More peak levels:', result['more_peak_levels'], 'of', len(ramps),
          'Smaller peak luma change:', result['smaller_worst_luma_step'], 'of', len(ramps))
    # With a smooth 60 Hz baseline both builds can already have one
    # distinct level per frame. Easing softens the steps at both ends.
    if five_cards:
        def edges(c):
            return abs(c['peak'][1] - c['peak'][0]) + abs(c['peak'][-1] - c['peak'][-2])
        result['softer_edges'] = sum(edges(r['after']) < edges(r['before'])
                                     for key, r in result['cases']['opening']['fades'].items()
                                     if key.split('_')[0] in OLD_HOLDS)
        print('Softer publisher fade endpoints:', result['softer_edges'], 'of 6')
    if not (result['more_peak_levels'] or result['smaller_worst_luma_step'] or result.get('softer_edges')):
        issues.append('No measured fade improvement')
    out = root/(candidate + '-fades.json')
    out.write_text(json.dumps(result, indent=2), encoding='utf8')
    print('Wrote', out)
    if issues:
        raise SystemExit('\n'.join(issues))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('old_game', 'new_game', 'evidence'):
        parser.add_argument(arg, type=Path)
    parser.add_argument('--candidate', default='after')
    parser.add_argument('--five-cards', action='store_true',
                        help='compare five new publisher cards and enhanced title to a three-card build')
    parser.add_argument('--render-reference', type=Path,
                        help='compare every frame against a previous release with matching art')
    args = parser.parse_args()
    if not args.candidate.replace('-', '').replace('_', '').isalnum() or args.candidate in ('before', 'release'):
        parser.error('choose a candidate name distinct from before and release using letters, digits, - or _')
    reference = args.render_reference.resolve() if args.render_reference else None
    if reference:
        def images(game):
            return json.loads((game/'images.json').read_bytes())['images']
        if images(reference) == images(args.new_game) or images(reference) == images(args.old_game):
            parser.error('the rendering reference must be an independent release')
    compare(args.old_game.resolve(), args.new_game.resolve(), args.evidence.resolve(),
            args.candidate, reference, args.five_cards)
