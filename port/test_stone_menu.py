"""Exercise successive Sound Stone selections without resetting the board.

python -B port/test_stone_menu.py GAME NEW_EVIDENCE [BOARD_LIBRARY]
"""
import ctypes as C
import json
import os
from pathlib import Path
import re
import sys

from campaign_walk import DOWN, LEFT, OK, RIGHT, SAVE, UP, WORK, Walker
from test_lumine import seed_save


def check(game, out, library):
    out.mkdir(parents=True, exist_ok=False)
    header = (game/'threed_data.h').read_text(encoding='utf-8')
    base = int(re.search(r'#define THREED_MELODY_OFF (\d+)UL', header)[1])
    scores = (game/'threed.bin').read_bytes()

    def run(name, selections, save=None):
        board = Walker(game, library)
        heard = []
        try:
            board.call('write_bank', WORK, C.c_uint64(48), bytes([35]), C.c_size_t(1))
            if save:
                block = bytes.fromhex(save)
                board.call('write_bank', SAVE, C.c_uint64(0), block, C.c_size_t(len(block)))
            board.advance(0, 700_000)
            for key in (64, UP, OK):  # E, Keepsakes, F
                board.advance(key, 110_000)
                board.advance(0, 240_000)
            for key, melody in selections:
                board.advance(key, 110_000)
                board.advance(0, 890_000)
                # Verify the actual six worker tables while music is playing.
                pce = board.read(b'pce.ram_8k', 8192)
                z80 = board.read(b'genesis.z80_sram_8k', 8192)
                assert pce[8] == z80[0x1fe6] == 4, (name, melody, 'inactive players')
                start = base + (melody-1)*936
                actual = b''.join((pce if page < 8 else z80)[page*256:page*256+156]
                                  for page in (6, 7, 14, 15, 29, 30))
                assert actual == scores[start:start+936], (name, heard, melody, 'wrong score')
                board.advance(0, 6_000_000)
                assert board.mode == 3 and board.info[17] == 3, board.status()
                heard.append(board.info[29]+1)
                assert heard[-1] == melody, (name, heard, melody)
            print(f'{name} passed with melodies {heard}.', flush=True)
        finally:
            board.close()
            with (out/(name+'.json')).open('x', encoding='utf-8') as stream:
                json.dump(dict(melodies=heard, inputs=board.events), stream, indent=2)

    run('complete', [(UP, n) for n in (8, 7, 6, 5, 4, 8)] +
        [(LEFT, 1), (RIGHT, 2), (DOWN, 3), (UP, 8)])
    # A partial save with only melodies 4 and 8 in the Up group.
    gap = seed_save(6016, 4536, story=79, location=0, dflags=2, sflags2=0, lflags=32)
    run('partial', [(UP, 8), (UP, 4), (UP, 8)], gap)


if __name__ == '__main__':
    game, out = (Path(arg).resolve() for arg in sys.argv[1:3])
    default = game / ('boothush_board.dll' if os.name == 'nt' else 'libboothush_board.so')
    library = sys.argv[3] if len(sys.argv) > 3 else os.environ.get('BOOTHUSH_BOARD_LIBRARY', default)
    check(game, out, Path(library).resolve())
