"""Walk from a clean first-night boot to Mom, including both doors and the clothing change.

Usage: python test_walk.py <game directory> <evidence parent> [boothush.exe]
No battery, position, inventory or story overlays are supplied. The only boot
selection is the same first-night switch used by the game's launch command.
"""
from pathlib import Path
from struct import unpack_from
from tempfile import mkdtemp
import sys

from verify import check_field_palette, controls, run


LEFT, DOWN, RIGHT, CHECK = 4, 2, 8, 128
# The held direction survives each door, but field movement pauses for
# twelve 60 Hz ticks of fade-out and twelve of fade-in at each transfer.
DOOR_MS = 400
ROUTE = (
    (1300, LEFT, 4500 + 2*DOOR_MS),  # Wake, leave the bedroom and follow the hall.
    (6150 + 2*DOOR_MS, DOWN, 400),   # Walk below the furniture on the first floor.
    (6620 + 2*DOOR_MS, RIGHT, 1940),
    (8900 + 2*DOOR_MS, CHECK),       # Talk to Mom.
    (12400, CHECK),      # Continue her second page.
    (15800, CHECK),      # Finish and change out of pajamas.
)
ACTIONS = controls(*ROUTE)
END_MS = 16500


def test_walk(root, exe, target):
    target.mkdir(parents=True, exist_ok=True)
    job = Path(mkdtemp(dir=target, prefix="first-night-walk-"))
    print(f"Writing walking evidence in {job}", flush=True)

    def checkpoint(label, ms, dashboard=False):
        inputs = [(t, buttons) for t, buttons in ACTIONS if t <= ms]
        mode, x, y, save, _ = run(root, exe, job, label, ms, inputs,
                                   dashboard=dashboard, start_night=True)
        check_field_palette(job/label/'field.png')
        style, story = unpack_from('>HH', save, 22)
        return mode, x, y, style, story

    hall = checkpoint("upstairs", 4300 + DOOR_MS)
    assert hall[0] == 1 and 7448 <= hall[1] <= 7656 and hall[2:] == (1000, 1, 1), hall
    mom = checkpoint("mom", 9600 + 2*DOOR_MS, dashboard=True)
    assert (mom[0] == 2 and abs(mom[1] - 7640) <= 30 and abs(mom[2] - 360) <= 20
            and mom[3:] == (1, 1)), mom
    changed = checkpoint("ready-for-hill", END_MS, dashboard=True)
    assert changed == (1, 8120, 1104, 0, 2), changed
    print("PASS - crossed both doors on foot, spoke to Mom and unlocked the hill.")
    return job


if __name__ == '__main__':
    package = Path(sys.argv[1]).resolve()
    runner = Path(sys.argv[3]).resolve() if len(sys.argv) > 3 else package / "boothush.exe"
    test_walk(package, runner, Path(sys.argv[2]).resolve())
