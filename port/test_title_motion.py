"""Probe actual title pixels and sprite positions on isolated headless boards.

    python -B port/test_title_motion.py GAME NEW_EVIDENCE [BOARD_LIBRARY]
"""
import json
import os
from pathlib import Path
import sys
from zlib import crc32

import numpy as np

from campaign_walk import Walker, WORK
from opening import LETTER_END
from test_sprite_order import SAT, VRAM, entries, screen, write


def advance(board, tick, buttons=0):
    # Sample after the guest's register writes, before the next display tick.
    board.advance(buttons, tick * 1_000_000 // 60 + 7_000 - board.us)
    assert board.mode == 8, board.status()


def centers(board):
    slots = entries(board.read(VRAM, 65536)[SAT:SAT+640])
    # The new bands are 16 px tall. The fixed B also has a piece at
    # y=75, while the classic layout keeps the B on a background plane.
    return [x+12 for x, y, w, h in slots.values()
            if y == 75 and w == 24 and h in (16, 24) and x != 126]


def colors(rgb):
    r, g, b = rgb.reshape(-1, 3).astype(np.uint32).T
    return len(np.unique((r << 16) | (g << 8) | b))


def shine(samples, mask):
    """Track the vertical center of the light inside the settled silhouette."""
    frames = np.array(samples)
    assert np.array_equal(frames[0], frames[-1])
    # Weight each scanline equally so the projecting B can be measured
    # alongside the wider middle of the word.
    y = np.nonzero(mask)[0] * 224 // 240
    weights = np.maximum(1, np.bincount(y))
    gain = (frames.astype(float) - frames[0]) @ [0.2126, 0.7152, 0.0722]
    rows = np.maximum(0, [np.bincount(y, r) / weights for r in gain])
    active = rows.max(1) > rows.max() * .1
    assert active.any(), 'No light crossed the letters'
    path = (rows[active] @ np.arange(len(weights))) / rows[active].sum(1)
    # The light must reach the top, then return to the lower half.
    turn = int(path.argmin())
    assert 0 < turn < len(path)-1, 'One-way reflection'
    travel = min(path[:turn].max(), path[turn+1:].max()) - path[turn]
    assert travel >= 25, ('Reflection travel', travel)
    change = np.any(frames[1:] != frames[:-1], axis=(1, 2))
    # The primary sweep has 54 display intervals between its two endpoints.
    # Require actual changes throughout, not just a high count of keys.
    if len(frames) == 55:
        assert (change[:-1] | change[1:]).all(), 'Sweep held for more than two ticks'
    return dict(intervals=len(change), changes=int(change.sum()),
                peak_colors=max(map(colors, frames)), total_colors=colors(frames),
                travel_px=round(float(travel), 2))


def glow_shape(frame):
    # The top-left corner of the E is at native (27,80). The old diamond
    # glow made both samples ten pixels away and equally bright. The new
    # diagonal should be slightly brighter than the vertical sample.
    def green(x, y):
        return int(frame[(y*240+223)//224, (x*320+255)//256, 1])
    diagonal = green(22, 75) - green(27, 70)
    assert 0 < diagonal <= 66, ('Glow corner', diagonal)
    return diagonal


def pulse(levels):
    """Measure the glow alone, excluding the letters, credits and backdrop."""
    light = np.array(levels) / levels[0] - 1
    assert len(light) == 186 and light[-1] == 0
    assert .005 < light.max() < .09 and light.min() >= -.005, 'Pulse amplitude'
    assert 55 < light.argmax() < 130, 'Pulse phase'
    assert np.abs(np.diff(light)).max() < .015, 'Abrupt pulse step'
    return round(float(light.max()*100), 3)


def classic(game, library):
    board = Walker(game, library)
    try:
        write(board, WORK, 49, b'\x03')
        advance(board, 2826)
        assert tuple(centers(board)) == LETTER_END
        mask = screen(board).any(2)
        advance(board, 3360)
        return mask, colors(screen(board))
    finally:
        board.close()


def palette_ack(board, tick):
    # Sample both the HuC6280 ink job and the 68000 copying the result.
    # A palette request must never look like a frame from 128 ticks ago.
    start = tick * 1_000_000 // 60
    active = False
    for offset in range(0, 7_000, 200):
        board.advance(0, start + offset - board.us)
        worker = board.read(b'pce.ram_8k', 0x2b)
        active |= worker[0x2a] == 5
        lag = (board.info[5] - worker[0x26]) & 255
        assert lag <= 1, ('HuC6280 frame acknowledgement', tick, offset, lag)
    assert active and not worker[0x2a], 'Missing or unfinished title palette job'


def inspect(game, library, mask, source):
    board = Walker(game, library)
    try:
        write(board, WORK, 49, bytes([1, source]))
        states, poses, face, credits, halo = {}, {}, {}, {}, {}
        sweep, reflection, levels = [], [], []
        for tick in range(2614, 3549):
            if tick == 2820:
                palette_ack(board, tick)
            advance(board, tick)
            assert board.x == tick, board.status()
            frame = screen(board)
            states[tick] = crc32(frame)
            if 2810 <= tick <= 2826:
                poses[tick] = centers(board)
            if 2825 <= tick <= 2960:
                # No blink, inversion or dropped pieces during the sweep.
                assert np.array_equal(frame.any(2), mask), tick
            if 2856 <= tick <= 3491:
                face[tick] = crc32(frame[mask])
            if 2856 <= tick <= 2910:
                sweep.append(frame[mask])
            if 2960 <= tick <= 3162:
                credits[tick] = crc32(frame[190:220])
            if 3154 <= tick <= 3306:
                # The lettering stays constant here, verified separately.
                # Exclude the credit lines and include every halo ring.
                halo[tick] = crc32(frame[:190])
            if tick == 3306:
                corner = glow_shape(frame)
                ring = ~mask[:190] & np.any(frame[:190] != frame[0, 0], axis=2)
                assert ring.any()
            if 3306 <= tick <= 3491:
                reflection.append(frame[mask])
                levels.append(float(frame[:190][ring].mean(0) @ [0.2126, 0.7152, 0.0722]))
            if tick == 3360:
                displayed, lettering = colors(frame), colors(frame[mask])
        assert not frame.any()
        # All nine letters close on their original marks without reversal
        # or overshoot. Their last five ticks are slower than the first five
        # after the last letter enters the viewport.
        distance = np.abs(np.array(list(poses.values())) - LETTER_END)
        assert not distance[-2:].any() and (np.diff(distance, axis=0) <= 0).all()
        assert distance[0].sum() - distance[5].sum() > distance[10].sum()
        assert face[2856] == face[3491]
        assert all(face[t] == face[2856] for t in range(2910, 3307))

        def distinct(start, end):
            return len({states[t] for t in range(start, end+1)})

        assert distinct(2614, 2674) == 61 and distinct(3491, 3548) == 58
        assert distinct(2825, 2856) == 32 and distinct(2856, 2910) >= 45
        assert len(set(credits.values())) >= 160 and len(set(halo.values())) >= 40
        assert distinct(3306, 3491) >= 100 and states[3306] == states[3491]
        report = dict(colors=displayed, letter_colors=lettering, centers=poses,
                      metal=shine(sweep, mask), sheen=shine(reflection, mask),
                      corner_green_delta=corner, pulse_percent=pulse(levels),
                      initial_fade=distinct(2614, 2674), warmup=distinct(2825, 2856),
                      sweep=distinct(2856, 2910), credits=len(set(credits.values())),
                      halo=len(set(halo.values())), reflection=distinct(3306, 3491),
                      closing_fade=distinct(3491, 3548))
        return report, [states[t] for t in range(3306, 3492)]
    finally:
        board.close()


def short_title(game, library, loop):
    board = Walker(game, library)
    try:
        write(board, WORK, 49, b'\x01')
        board.advance(0, 6_007_000)
        advance(board, 361, 64)
        # Skip from a publisher mark. After the short fade-in, compare one
        # complete cycle and both ends of the join with the full opening.
        for n in range(7, 7+len(loop)):
            advance(board, 361+84+n)
            assert board.x == 84+n and crc32(screen(board)) == loop[n % len(loop)], board.status()
    finally:
        board.close()


def run(game, out, library):
    if any((p / '.git').exists() for p in out.parents):
        raise ValueError('Choose an evidence directory outside Git')
    out.mkdir(parents=True, exist_ok=False)
    mask, original = classic(game, library)
    enhanced, loop = inspect(game, library, mask, 0)
    source, _ = inspect(game, library, mask, 1)
    # dev.10 showed at most 56 simultaneous RGB values inside the letters
    # and 332 across this same 54-tick sweep. Exclude the glow and credits.
    assert enhanced['metal']['intervals'] == enhanced['metal']['changes'] == 54
    assert enhanced['metal']['peak_colors'] > 56
    assert enhanced['metal']['total_colors'] > 332
    assert enhanced['colors'] >= 2 * original
    assert enhanced['letter_colors'] >= 3 * source['letter_colors'] > 0
    assert enhanced['centers'] == source['centers']
    short_title(game, library, loop)
    report = dict(classic_colors=original, rgb666=enhanced, rgb555=source, loop_ticks=len(loop))
    (out / 'title.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(f"PASS - {enhanced['colors']} title colors vs {original} classic, "
          f"{enhanced['letter_colors']} lettering shades, {len(loop)} short-title ticks matched.")
    print(f"Metal sweep: {enhanced['metal']['changes']}/54 ticks changed, "
          f"{enhanced['metal']['peak_colors']} peak colors, "
          f"glow pulse +{enhanced['pulse_percent']}%.")


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (3, 4):
        raise SystemExit('Use python -B port/test_title_motion.py GAME NEW_EVIDENCE [BOARD_LIBRARY]')
    game, out = (Path(arg).resolve() for arg in sys.argv[1:3])
    default = game / ('boothush_board.dll' if os.name == 'nt' else 'libboothush_board.so')
    lib = sys.argv[3] if len(sys.argv) > 3 else os.environ.get('BOOTHUSH_BOARD_LIBRARY', default)
    run(game, out, Path(lib).resolve())
