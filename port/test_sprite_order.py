"""Check field sprite occlusion on a headless board with isolated saves.

    python -B port/test_sprite_order.py GAME NEW_EVIDENCE [BOARD_LIBRARY]

Compare the untouched screen with the same stationary scene exposing each
overlapping sprite alone. Use the board's own pixels in both color modes.
"""
from contextlib import contextmanager
import ctypes as C
import json
import os
from pathlib import Path
import struct
import sys

import numpy as np

from campaign_walk import DOWN, SAVE, UP, WORK, Walker
from test_finale import LUMINE_CLEAR, seed_save
from world import LANDINGS

VRAM, SAT = b'genesis.vram_64k', 0xfc00
HERO = (120, 96, 16, 24)


def write(board, bank, offset, data):
    board.call('write_bank', bank, C.c_uint64(offset), data, C.c_size_t(len(data)))


def entries(table):
    """Follow VDP links from slot zero, independently of tile cache order."""
    slots = {}
    slot = 0
    while True:
        assert slot < 80 and slot not in slots, ('invalid sprite link', slot)
        y, size, _, x = struct.unpack_from('>4H', table, 8 * slot)
        slots[slot] = ((x & 511) - 128, (y & 511) - 128,
                       8 * (1 + ((size >> 10) & 3)), 8 * (1 + ((size >> 8) & 3)))
        slot = size & 127
        if not slot:
            return slots


def screen(board):
    pixels = C.create_string_buffer(320 * 240 * 3)
    size = C.c_size_t()
    board.call('read_rgb24', pixels, C.c_size_t(len(pixels)), C.byref(size))
    assert size.value == len(pixels)
    return np.frombuffer(pixels.raw, np.uint8).reshape(240, 320, 3)


def inspect(board, out, label, pieces, pairs):
    """Each pair specifies the expected front and rear piece by geometry."""
    assert board.mode == 1, board.status()
    table = board.read(VRAM, 65536)[SAT:SAT+640]
    order = entries(table)
    geometry = list(order.values())
    assert all(geometry.count(p) == 1 for p in pieces), (label, geometry, pieces)
    actual = screen(board)
    (out / (label + '.ppm')).write_bytes(b'P6\n320 240\n255\n' + actual.tobytes())

    def isolated(visible):
        # The API resolves each deferred screen once. Get another idle frame
        # and undo all diagnostic writes before advancing the guest again.
        board.advance(0, 75_000)
        before = board.read(VRAM, 65536)[SAT:SAT+640]
        assert entries(before) == order, (label, 'scene moved during readback')
        altered = bytearray(before)
        for slot, bounds in order.items():
            if bounds != visible:
                struct.pack_into('>H', altered, slot * 8 + 6, 0)  # off-screen
        write(board, VRAM, SAT, bytes(altered))
        try:
            return screen(board)
        finally:
            write(board, VRAM, SAT, before)

    empty = isolated(None)
    single = [isolated(piece) for piece in pieces]
    results = []
    for front, back in pairs:
        a, b = single[front], single[back]
        # Equal colors and transparent texels cannot identify the winner.
        overlap = ((a != empty).any(2) & (b != empty).any(2) & (a != b).any(2))
        shared = int(overlap.sum())
        assert shared > 0, (label, 'no visible overlap', front, back)
        wrong = int((overlap & (actual != a).any(2)).sum())
        first = geometry.index(pieces[front]) < geometry.index(pieces[back])
        results.append(dict(front=front, back=back, shared=shared, wrong=wrong, first=first))
    return dict(x=board.x, y=board.y, pieces=pieces, pairs=results)


@contextmanager
def field(game, library, source, x, y):
    save = struct.pack('>16H', 0x5044, x, y, 4, 30, 10, 3, 0, 20, 0, 0, 0, 0, 0, 0, 0)
    board = Walker(game, library)
    try:
        write(board, WORK, 48, bytes([0, 0, source]))
        write(board, SAVE, 0, save)
        board.advance(0, 3_200_000)
        yield board
    finally:
        board.close()


def sign_edge(game, library, source, x, anchor_y, left):
    """Keep the top of a tall sign visible as its anchor goes off screen."""
    samples = []
    linked = []
    for distance in (144, 147):
        with field(game, library, source, x, anchor_y-distance) as board:
            assert board.mode == 1 and board.y == anchor_y-distance, board.status()
            # Both signs extend 40 pixels above their anchor. Invert the
            # 320x240 scanout to compare the same five native rows.
            top = 112 + distance - 40
            rows = (np.arange(top, top+5)*240 + 223)//224
            cols = (np.arange(left, left+16)*320 + 255)//256
            samples.append(screen(board)[rows[:, None], cols])
            table = board.read(VRAM, 65536)[SAT:SAT+640]
            linked.append((left, top, 16, 32) in entries(table).values())
    wrong = int((samples[0] != samples[1]).any(2).sum())
    return dict(x=x, anchor_y=anchor_y, linked=linked, wrong=wrong)


def run(game, out, library):
    if any((p / '.git').exists() for p in out.parents):
        raise ValueError('Choose an evidence directory outside Git')
    out.mkdir(parents=True, exist_ok=False)
    report = {}
    edges = {}
    for mode, source in (('rgb555', 1), ('rgb666', 0)):
        # The Twoson sign also crosses the 256-pixel NPC lookup boundary.
        edges[mode+'-onett'] = sign_edge(game, library, source, 1968, 1504, 120)
        edges[mode+'-twoson'] = sign_edge(game, library, source, 2240, 7168, 24)
        # Keep all four party members on the same vertical track. Reverse
        # direction without resetting the board, exercising cached tiles.
        board = Walker(game, library)
        try:
            write(board, WORK, 48, bytes([35, 0, source]))
            write(board, SAVE, 0, bytes.fromhex(seed_save(*LANDINGS['Summers'], story=LUMINE_CLEAR)))
            board.advance(0, 900_000)
            for direction, key, gap in [('north', UP, 17), ('south', DOWN, -17)]:
                board.advance(key, 800_000)
                board.advance(0, 155_000)
                pieces = [(120, 96 + gap*i, 16, 24) for i in range(4)]
                pairs = [(i+1, i) if gap > 0 else (i, i+1) for i in range(3)]
                label = mode + '-' + direction
                report[label] = inspect(board, out, label, pieces, pairs)
        finally:
            board.close()

        # Place Ness on either side of the original Onett actor anchors.
        # The person has different top padding than Ness. Equal anchor Y
        # keeps Ness in front. Both pieces of the sign and car must agree.
        for name, x, y, shifts, bounds in [
            ('person', 1620, 1456, (-1, 0, 1), [(117, 97, 16, 24)]),
            ('sign', 1552, 1504, (-4, 2), [(120, 72, 16, 32), (120, 104, 16, 16)]),
            ('car', 2080, 1496, (-6, 4), [(96, 91, 32, 32), (128, 91, 16, 32)]),
        ]:
            for dy in shifts:
                with field(game, library, source, x, y+dy) as board:
                    pieces = [HERO] + [(a, b-dy, w, h) for a, b, w, h in bounds]
                    pairs = [(i, 0) if dy < 0 else (0, i) for i in range(1, len(pieces))]
                    label = f'{mode}-{name}-{y+dy}'
                    report[label] = inspect(board, out, label, pieces, pairs)

        # Two pairs of standing NPCs overlap each other away from the hero.
        with field(game, library, source, 7944, 2416) as board:
            pieces = [(24, 8, 16, 24), (24, 24, 16, 24),
                      (120, 40, 16, 24), (120, 56, 16, 24)]
            label = mode + '-crowd'
            report[label] = inspect(board, out, label, pieces, [(1, 0), (3, 2)])

    (out / 'order.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    (out / 'edges.json').write_text(json.dumps(edges, indent=2), encoding='utf-8')
    clipped = {k: v for k, v in edges.items() if v['wrong'] or not all(v['linked'])}
    assert not clipped, clipped
    cases = [(name, pair) for name, scene in report.items() for pair in scene['pairs']]
    failed = [(name, p) for name, p in cases if p['wrong'] or not p['first']]
    assert not failed, failed
    shared = sum(p['shared'] for _, p in cases)
    print(f'PASS - {len(cases)} sprite pairs, {shared} distinguishable overlaps, '
          f'{len(edges)} tall sign checks in RGB555 and RGB666.')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (3, 4):
        raise SystemExit('Use python -B port/test_sprite_order.py GAME NEW_EVIDENCE [BOARD_LIBRARY]')
    game, out = (Path(arg).resolve() for arg in sys.argv[1:3])
    default = game / ('boothush_board.dll' if os.name == 'nt' else 'libboothush_board.so')
    lib = sys.argv[3] if len(sys.argv) > 3 else os.environ.get('BOOTHUSH_BOARD_LIBRARY', default)
    run(game, out, Path(lib).resolve())
