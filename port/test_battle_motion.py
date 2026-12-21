"""Check the visible battle cadence, palette periods and a live Kraken fight.

    python -B port/test_battle_motion.py GAME NEW_EVIDENCE [BOARD_LIBRARY]
"""
from contextlib import closing
import json
import os
from pathlib import Path
import sys
from zlib import crc32

from campaign_walk import Walker, SAVE, WORK
from record_scaraba import KRAKEN_EVENTS, KRAKEN_SEED
from test_sprite_order import screen, write
from verify import controls


def deadline(n):
    # Inspect the published frame 100 us before each display boundary.
    return n * 1_000_000 // 60 - 100


def clock(board, foe, viewer):
    assert (board.mode, board.info[19], board.info[22], board.info[23]) == (
        4, foe, 0, int(viewer)), board.status()
    return int.from_bytes(board.info[20:22], 'big')


def changes(values):
    return sum(a != b for a, b in zip(values, values[1:]))


def check_period(values, period):
    assert values[period:] == values[:-period]
    assert all(values[i:] != values[:-i] for i in range(1, period))


def viewer(game, library, foe, period, source):
    frames, pens, rows = [], [], []
    with closing(Walker(game, library)) as board:
        write(board, WORK, 48, bytes([160 if foe == 40 else 111]))
        write(board, WORK, 56, bytes([source]))
        # Start on a whole cycle after the reveal. Compare two complete
        # periods including the transition back to key zero.
        for n in range(60, 3 * period + 60):
            board.advance(0, deadline(n) - board.us)
            tick = clock(board, foe, True)
            if tick < period:
                continue
            assert tick == period + len(frames), (foe, n, tick)
            frames.append(crc32(screen(board)))
            pens.append(board.read(b'genesis.cram_128b', 32))
            rows.append(board.read(b'pce.vram_64k', 65536)[0xf800:0xf9c0])
            if tick == 3 * period:
                break
    assert len(frames) == 2 * period + 1
    check_period(pens, period)
    return frames, pens, rows


def compare(game, library, foe, delay):
    period = 28 * delay
    source, pens, rows = viewer(game, library, foe, period, 1)
    smooth, _, new_rows = viewer(game, library, foe, period, 0)
    assert new_rows == rows, 'Distortion changed with palette interpolation'
    assert smooth[::delay] == source[::delay], 'Palette key shifted'
    assert all(p == pens[i - i % delay] for i, p in enumerate(pens))
    if foe == 40:  # Starman animates by palette alone.
        assert all(pic == source[i - i % delay] for i, pic in enumerate(source))
        assert changes(source) == 56 and changes(smooth) == 2 * period
        check_period(source, period)
        check_period(smooth, period)
    else:
        # Skelpion's palette passes through solid tan. The wave continues
        # behind it, so the full image need not repeat with the palette.
        assert changes(rows) == 2 * period
        assert changes(smooth) > changes(source)
    return dict(period=period, intervals=2 * period, source_changes=changes(source),
                enhanced_changes=changes(smooth), matching_keys=len(source[::delay]))


def kraken(game, library):
    events = iter(controls(*KRAKEN_EVENTS))
    ms, key = next(events)
    buttons = 0
    turns, frames, ticks = [], [], []
    with closing(Walker(game, library)) as board:
        write(board, WORK, 48, bytes([33]))
        write(board, SAVE, 0, bytes.fromhex(KRAKEN_SEED))
        for n in range(144, 504):
            while ms * 1000 <= deadline(n):
                board.advance(buttons, ms * 1000 - board.us)
                buttons = key
                ms, key = next(events)
            board.advance(buttons, deadline(n) - board.us)
            ticks.append(clock(board, 43, False))
            if not turns or turns[-1] != board.info[42]:
                turns.append(board.info[42])
            # Left of Kraken, clear of the command box and party meters.
            frames.append(crc32(screen(board)[85:145, :60].tobytes()))
    assert turns == [0, 1, 2, 3, 0, 1, 2], turns
    assert ticks == list(range(ticks[0], ticks[0] + 360)), 'Missed battle tick'
    assert changes(frames) == 359, 'Background held during live combat'
    return dict(first=ticks[0], last=ticks[-1], frames=len(frames), turns=turns)


def run(game, out, library):
    if any((p / '.git').exists() for p in out.parents):
        raise ValueError('Choose an evidence directory outside Git')
    out.mkdir(parents=True, exist_ok=False)
    report = dict(starman=compare(game, library, 40, 4), skelpion=compare(game, library, 31, 7),
                  kraken=kraken(game, library))
    (out / 'battle-motion.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('PASS - Starman 112 ticks, Skelpion 196 ticks, 360 consecutive Kraken frames.')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (3, 4):
        raise SystemExit('Use python -B port/test_battle_motion.py GAME NEW_EVIDENCE [BOARD_LIBRARY]')
    game, out = (Path(arg).resolve() for arg in sys.argv[1:3])
    default = game / ('boothush_board.dll' if os.name == 'nt' else 'libboothush_board.so')
    lib = sys.argv[3] if len(sys.argv) > 3 else os.environ.get('BOOTHUSH_BOARD_LIBRARY', default)
    run(game, out, Path(lib).resolve())
