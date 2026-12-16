"""Walk the Onett route in both directions of story progression.

Run python -B port/test_highway.py GAME CHECKS. Each scenario loads an
initial save in memory. Every move, transfer, checkpoint and conversation
after that is produced by the guest from ordinary controller input.
"""
from pathlib import Path
from struct import pack, unpack
import sys
from tempfile import mkdtemp

from verify import controls, run

UP, DOWN, LEFT, RIGHT, OK, RUN = 1, 2, 4, 8, 128, 512
SUMMONED, COP_ONE, ROAD_OPEN, SOUTH_ROAD, TWOSON = 21, 22, 28, 29, 30

TO_CAPTAIN = [
    # After the officer's summons, pass through the shack from behind.
    (800, DOWN, 333), (1900, DOWN, 134), (2200, RUN|RIGHT, 900),
    # Follow the lower road past the library, then turn south.
    (4200, RUN|DOWN, 1733), (6100, RUN|RIGHT, 1933),
    (8200, RUN|DOWN, 367), (8733, RUN|RIGHT, 433),
    (9333, RUN|DOWN, 633), (10133, RUN|RIGHT, 367),
    (10667, RUN|DOWN, 900), (11733, RUN|RIGHT, 333),
    (12233, RUN|DOWN, 1167), (13567, RUN|LEFT, 333),
    (14067, RUN|DOWN, 900), (15133, RUN|LEFT, 633),
    (15933, RUN|DOWN, 1600), (17700, RUN|LEFT, 633),
    # Approach the police station from the street.
    (18500, RUN|DOWN, 333), (19000, RUN|RIGHT, 1933), (21100, RUN|UP, 433),
    # Pass below both officers and speak to Strong from his left.
    (22500, DOWN, 267), (23000, RUN|LEFT, 1033), (24200, UP, 267),
    (24600, RIGHT, 170), (25100, OK),
]
ESCORT = [(25800, OK), (26500, OK), (27200, OK)]

TO_GATE = [
    # Station exterior to the narrow bend. Avoid the flowers at (1700,1904).
    (800, RUN|DOWN, 400), (1367, RUN|LEFT, 1100), (2633, RUN|DOWN, 667),
    (3467, RUN|LEFT, 567), (4200, RUN|DOWN, 433), (4800, RUN|LEFT, 267),
    (5233, RUN|DOWN, 2367),
]
SOUTH = TO_GATE + [
    # Stay west of the mushroom patrol and turn above the trees.
    (7767, RUN|LEFT, 1100), (9033, RUN|DOWN, 4133),
    (13333, RUN|LEFT, 1833), (15333, RUN|DOWN, 1100),
    # Follow the road into Twoson. Stop just above the guide.
    (17200, RUN|DOWN, 667), (18033, RUN|RIGHT, 267),
    (18467, RUN|DOWN, 1800), (20433, RUN|RIGHT, 200),
    (20800, RUN|DOWN, 200), (21167, RUN|RIGHT, 300), (21633, RUN|DOWN, 200),
]
# Hold Right through the back room, corridor and lobby in one motion.
TO_TWOSON = ([(800, RUN|RIGHT, 4700)] +
             [(ms+5900, key, duration) for ms, key, duration in SOUTH] +
             [(28200, OK)])


def test(game, evidence):
    evidence.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(prefix='highway-', dir=evidence))
    print('Evidence', folder, flush=True)

    def check(name, start, chapter, ms, moves):
        initial = pack('>16H', 0x5044, *start, 4, 72, 10, 5, 1000, 200, 6,
                       12 if start == (7569, 216) else 0, 0, chapter, 0, 1, 1)
        keys = controls(*moves)
        mode, x, y, save, result = run(
            game, game/'boothush.exe', folder, name, ms, keys,
            overlay=initial.hex(), video=2, dashboard=False)
        state = bytes.fromhex(result['inspections'][0]['bytes'])
        data = unpack('>16H', save)
        assert result['input_accounting']['delivered'] == len(keys)
        assert not result['video']['dropped_frames']
        assert data[1:3] == (x, y) and data[12] == state[12]
        assert data[4:10] == unpack('>16H', initial)[4:10]
        return mode, x, y, state, data

    # The same southbound input stops at the barriers before the trial
    # and reaches the bend below the little house after Strong's call.
    mode, x, y, state, _ = check('closed', (2024,1712), SUMMONED, 8550,
                                  TO_GATE + [(8100, OK)])
    assert mode == 2 and 1648 <= x < 1768 and y == 1999 and state[12] == SUMMONED
    mode, x, y, state, _ = check('open', (2024,1712), ROAD_OPEN, 8550, TO_GATE)
    assert mode == 1 and 1648 <= x < 1768 and 2336 <= y < 2376 and state[12] == SOUTH_ROAD

    mode, x, y, state, _ = check('station', (1456,522), SUMMONED, 34200,
                                  TO_CAPTAIN + ESCORT)
    assert (mode, x, y, state[12], state[14]) == (2, 7569, 216, COP_ONE, 63)

    mode, x, y, state, save = check('twoson', (7569,216), ROAD_OPEN, 28800, TO_TWOSON)
    assert (mode, state[12], state[14], state[15], save[10]) == (2, TWOSON, 100, 1, 13)
    assert abs(x-1248) <= 8 and 6400 <= y <= 6420
    print('PASS - station walk, escort, roadblock, clearance and Twoson guide.')


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
