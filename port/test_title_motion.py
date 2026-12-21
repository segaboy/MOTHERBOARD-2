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
    return [x+12 for x, y, w, h in slots.values() if y == 75 and w == h == 24]


def colors(rgb):
    return len(np.unique(rgb.reshape(-1, 3), axis=0))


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


def inspect(game, library, mask, source):
    board = Walker(game, library)
    try:
        write(board, WORK, 49, bytes([1, source]))
        states, poses, face, credits, halo = {}, {}, {}, {}, {}
        for tick in range(2614, 3549):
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
            if 2960 <= tick <= 3162:
                credits[tick] = crc32(frame[190:220])
            if 3154 <= tick <= 3306:
                # The lettering stays constant here, verified separately.
                # Exclude the credit lines and include every halo ring.
                halo[tick] = crc32(frame[:190])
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
    assert enhanced['colors'] >= 2 * original
    assert enhanced['letter_colors'] >= 3 * source['letter_colors'] > 0
    assert enhanced['centers'] == source['centers']
    short_title(game, library, loop)
    report = dict(classic_colors=original, rgb666=enhanced, rgb555=source, loop_ticks=len(loop))
    (out / 'title.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(f"PASS - {enhanced['colors']} title colors vs {original} classic, "
          f"{enhanced['letter_colors']} lettering shades, {len(loop)} short-title ticks matched.")


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (3, 4):
        raise SystemExit('Use python -B port/test_title_motion.py GAME NEW_EVIDENCE [BOARD_LIBRARY]')
    game, out = (Path(arg).resolve() for arg in sys.argv[1:3])
    default = game / ('boothush_board.dll' if os.name == 'nt' else 'libboothush_board.so')
    lib = sys.argv[3] if len(sys.argv) > 3 else os.environ.get('BOOTHUSH_BOARD_LIBRARY', default)
    run(game, out, Path(lib).resolve())
