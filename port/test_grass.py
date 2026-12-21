"""Check the live field's grass patterns and pixels on a headless board.

    python -B port/test_grass.py GAME NEW_EVIDENCE [BOARD_LIBRARY]

Use isolated saves at tile-aligned viewpoints with no moving actors.
"""
import json
import os
from pathlib import Path
import sys

import numpy as np

from campaign_walk import LEFT, RIGHT
from test_sprite_order import field, screen


SCENES = {
    'onett': (2464, 1712),
    'twoson': (2496, 7312),
    'happy-happy': (3648, 8136),
    'threed': (4896, 8496),
    'magicant': (6112, 4472),
    'saturn-valley': (544, 7320),
    'bedroom': (8120, 1104),
}
START, END = 0x2000 + 800 * 32, 0x9400
MENU = 64


def vram(board):
    return board.read(b'pce.vram_64k', 65536)


def scroll(board):
    """Let the right edge scroll out of view, then load its tiles again."""
    def visible():
        bat = np.frombuffer(vram(board), '<u2', 4096).reshape(64, 64)
        return {(tx, ty): int(bat[ty % 64, tx % 64])
                for tx in range((board.x-128)//8, (board.x+128)//8)
                for ty in range((board.y-112)//8, (board.y+112)//8)
                if 800 <= (int(bat[ty % 64, tx % 64]) & 4095) - 256 < 928}

    before = visible()
    assert any(tile & 2 for tile in before.values()), 'missing reflected grass'
    board.advance(LEFT, 570_000)
    gone = before.keys() - visible().keys()
    board.advance(RIGHT, 570_000)
    board.advance(0, 200_000)
    after = visible()
    assert gone and gone <= after.keys(), 'grass did not leave and return'
    assert all(after[pos] == tile for pos, tile in before.items()), 'phase shifted on scroll'
    return len(gone)


def inspect(board, name, x, y):
    assert (board.mode, board.x, board.y) == (1, x, y), board.status()
    base, still = vram(board), screen(board)
    # The circular name table addresses 8px tiles in world coordinates.
    bat = np.frombuffer(base, '<u2', 4096).reshape(64, 64)
    rows = (np.arange(28) + (y-112)//8) % 64
    cols = (np.arange(32) + (x-128)//8) % 64
    slots = (bat[rows[:, None], cols] & 4095).astype(int) - 256
    grass = (slots >= 800) & (slots < 928)
    outdoor = name != 'bedroom'
    if outdoor:
        # Each phase starts with the same calm pair and its reflection.
        assert base[START:END] == base[START:START+128] * 32, (name, 'initial pose')
        assert len(set(slots[grass] // 4)) > 1, (name, 'missing staggered grass')
        # Ignore pairs clipped by the screen edge. Both halves share a phase.
        left = grass[:, :-1] & (slots[:, :-1] % 2 == 0)
        right = grass[:, 1:] & (slots[:, 1:] % 2 == 1)
        assert np.array_equal(left, right) and np.all(
            slots[:, :-1][left] + 1 == slots[:, 1:][right]), (name, 'split tuft')

    # Map the board's nearest-neighbor 320x240 output to the native field.
    sy, sx = np.arange(240)*224//240, np.arange(320)*256//320
    allowed = grass[sy[:, None]//8, sx//8] & (sy[:, None] % 8 != 7) & outdoor
    roots = np.frombuffer(base[START:END], 'u1').reshape(-1, 16)[:, 14:]
    peak = stagger = 0
    for _ in range(40):
        board.advance(0, 100_000)
        assert (board.mode, board.x, board.y) == (1, x, y), board.status()
        current = vram(board)
        assert current[:START] == base[:START] and current[END:0xa000] == base[END:0xa000], (
            name, 'changed name table, unrelated art or foreground masks')
        poses = current[START:END]
        if outdoor:
            # Row 7 is the final two bytes in each pair of bitplanes.
            assert np.array_equal(np.frombuffer(poses, 'u1').reshape(-1, 16)[:, 14:], roots), (
                name, 'moving roots')
            stagger = max(stagger, len({poses[i:i+128] for i in range(0, len(poses), 128)}))
        else:
            assert poses == base[START:END], 'indoor art changed'
        changed = (screen(board) != still).any(2)
        assert not (changed & ~allowed).any(), (name, 'motion outside the grass')
        peak = max(peak, int(changed.sum()))
    if outdoor:
        assert peak > 0 and stagger >= 3, (name, 'missing breeze', peak, stagger)
    result = dict(position=[x, y], peak_changed_pixels=peak, simultaneous_poses=stagger)
    if name == 'onett':
        board.tap(MENU)
        paused = vram(board)[START:END]
        board.advance(0, 600_000)
        assert board.mode == 3 and vram(board)[START:END] == paused, 'menu did not pause grass'
        board.tap(MENU)
        board.advance(0, 500_000)
        assert board.mode == 1 and vram(board)[START:END] != paused, 'grass did not resume'
        result['reloaded_tiles'] = scroll(board)
    return result


def run(game, out, library):
    if any((p / '.git').exists() for p in out.parents):
        raise ValueError('Choose an evidence directory outside Git')
    out.mkdir(parents=True, exist_ok=False)
    results = {}
    for name, (x, y) in SCENES.items():
        with field(game, library, 0, x, y) as board:
            results[name] = inspect(board, name, x, y)
    (out / 'grass.json').write_text(json.dumps(results, indent=2), encoding='ascii')
    print('PASS - six outdoor views, stationary roots, menu pause and indoor control.')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (3, 4):
        raise SystemExit('Use python -B port/test_grass.py GAME NEW_EVIDENCE [BOARD_LIBRARY]')
    game, out = (Path(arg).resolve() for arg in sys.argv[1:3])
    default = game / ('boothush_board.dll' if os.name == 'nt' else 'libboothush_board.so')
    lib = sys.argv[3] if len(sys.argv) > 3 else os.environ.get('BOOTHUSH_BOARD_LIBRARY', default)
    run(game, out, Path(lib).resolve())
