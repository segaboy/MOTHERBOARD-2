"""Play Giant Step on the two-chip guest, including all four rope climbs.

Run python -B port/test_giant.py game checks/giant. The first test uses
the normal Giant-Step.cmd checkpoint and holds direction through each door.
Neither the player position nor a combat outcome is injected.
"""
from pathlib import Path
from struct import unpack
import sys
from tempfile import mkdtemp

from verify import controls, run

UP, DOWN, LEFT, RIGHT, MENU, OK, RUN = 1, 2, 4, 8, 64, 128, 512
WALK = [
    # Cross the hut and turn left in the fenced yard.
    (700, OK), (1660, LEFT, 1800), (3650, UP, 180), (4590, UP, 350),
    (5090, LEFT, 500), (5700, UP, 280),
    # Run past the mouse and ant, climb both ropes and exit onto the ledge.
    (6760, RUN|LEFT, 4933), (11900, RUN|UP, 1600), (13700, RUN|RIGHT, 3300),
    (17200, RUN|UP, 1500), (18900, RUN|LEFT, 1400), (20500, UP, 1150),
    # Cross the outdoor bridge and both sides of the short tunnel.
    (22600, DOWN, 600), (23350, RUN|LEFT, 1200), (24750, UP, 430),
    (25800, RIGHT, 1066), (27000, UP, 1050), (28650, LEFT, 1800),
    (30650, UP, 240), (31580, LEFT, 567),
    # The last two ropes are offset by 32 pixels. Approach the guardian.
    (32300, RUN|UP, 1200), (33700, RIGHT, 460), (34400, RUN|UP, 900),
    (35600, LEFT, 300), (36150, UP, 350),
]
FIGHT = [
    (38000, OK), (40300, RIGHT), (41100, OK), (42000, OK),
    (43000, LEFT), (43700, OK), (44600, OK), (45500, OK),
    (47300, OK), (48500, UP, 420), (49900, DOWN|RIGHT, 1300),
]
AFTER = [(57200, OK), (58100, MENU), (58600, UP), (59200, OK), (60200, LEFT)]


def test(root, parent):
    parent.mkdir(parents=True, exist_ok=True)
    job = Path(mkdtemp(prefix='step-', dir=parent))
    print('Evidence', job, flush=True)

    def case(name, ms, keys, battery=None):
        events = controls(*keys)
        mode, x, y, raw, report = run(
            root, root/'boothush.exe', job, name, ms, events, battery,
            video=2, dashboard=False, start_night=3)
        meta = bytes.fromhex(report['inspections'][0]['bytes'])
        save = unpack('>16H', raw)
        assert report['input_accounting']['delivered'] == len(events)
        assert not report['video']['dropped_frames']
        assert save[0] == 0x5044 and save[12] == meta[12] and save[15] == 1
        return mode, x, y, save, meta

    mode, x, y, save, meta = case('ascent', 67800, WALK+FIGHT+AFTER, 'step.bhs')
    assert (mode, meta[17], save[12], save[9]) == (3, 3, 20, 6), (mode, meta, save)
    assert 1168 < x < 1232 and 338 < y < 398 and save[1:3] == (x, y)

    # Reopen Keepsakes from the actual save, then use Go to objective to
    # return to Onett. The recorded melody remains in slot one.
    keys = [(600, MENU), (900, UP), (1200, OK), (1500, LEFT)]
    mode, _, _, second, meta = case('keepsake', 8800, keys, 'step.bhs')
    assert (mode, meta[17], second) == (3, 3, save)
    mode, x, y, back, _ = case('town', 1950, [(600, MENU), (900, OK)], 'step.bhs')
    assert (mode, x, y, back[12]) == (1, 1592, 1616, 20)

    # The optional shortcut reaches the same guardian. It cannot bypass
    # the battle to take the melody directly.
    jumps = []
    for i in range(8):
        jumps.extend([(650+1100*i, MENU), (950+1100*i, OK)])
    mode, x, y, _, meta = case('shortcut', 10300, jumps+[(9700, OK)])
    assert (mode, x, y, meta[12], meta[14]) == (2, 1088, 2168, 18, 50)
    # A slight detour along either level should reach its own roaming
    # creature. These checks start at the hut, like the full walk above.
    mouse = WALK[:6] + [(6760, DOWN, 200), (7150, RUN|LEFT, 1700)]
    ant = WALK[:8] + [(13700, DOWN, 300), (14100, RUN|RIGHT, 2000)]
    for name, ms, path, opponent in [('mouse', 10000, mouse, 4), ('ant', 17300, ant, 5)]:
        mode, _, _, _, meta = case(name, ms, path)
        assert (mode, meta[12], meta[19]) == (4, 16, opponent)
    print('PASS - four ropes, both patrols, Titanic Ant, first melody, reload and shortcut.')


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
