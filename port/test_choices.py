"""Replay the homecoming choices and keepsakes with a fresh game-written battery.

Usage: python test_choices.py <game directory> <evidence parent> [boothush.exe]
"""
from pathlib import Path
from struct import unpack
import sys
from tempfile import mkdtemp

from PIL import Image

from test_homecoming import ROUTE
from verify import controls, run

UP, LEFT, RIGHT, MENU, OK, GO, BACK = 1, 4, 8, 64, 128, 256, 512
WALK, TALK, VIEW = 1, 2, 3
FAREWELL, PICTURE, TOWN_MAP = 11, 14, 15
UNDERSTAND, REPEAT_STORY, LEND_MAP, MAP_RECEIPT = 35, 36, 41, 42
MINCH, HOME, LIBRARY = (7100, 872), (2640, 392), (7984, 472)


def test(root, target, exe=None):
    target.mkdir(parents=True, exist_ok=True)
    job = Path(mkdtemp(prefix="choices-", dir=target))
    print("Evidence", job, flush=True)

    def case(name, ms, keys, position, story, mode=WALK, *, pending=0,
             answer=None, sub=0, boot=False, unchanged=None):
        actions = controls(*keys)
        state, x, y, raw, report = run(
            root, exe or root / "boothush.exe", job, name, ms, actions,
            "choices.bhs", video=1, dashboard=False, start_night=2 if boot else False)
        meta = bytes.fromhex(report["inspections"][0]["bytes"])
        save = unpack(">16H", raw)
        has_map = int(story == TOWN_MAP)
        actual = (state, (x, y), *meta[12:16], *meta[17:19])
        expected = (mode, position, story, 0, pending, int(answer is not None), sub, has_map)
        assert actual == expected, (name, actual, expected)
        if answer is not None:
            assert meta[16] == answer, (name, meta[16], answer)
        assert (save[0], save[1:3], save[12], save[15]) == (0x5044, position, story, has_map)
        if unchanged is not None:
            assert raw == unchanged, (name, raw.hex(), unchanged.hex())
        io = report["input_accounting"]
        assert io["delivered"] == io["scheduled"] == len(actions) and not io["pending"]
        assert not report["video"]["dropped_frames"]
        return raw

    def dialogue(name, top):
        # Only compare text inside the box. Actors can animate between runs.
        with Image.open(job / name / "field.png") as image:
            return image.crop((24, top, 292, top + 46)).tobytes()

    # Only this boot selects Homecoming. Every later run reloads the same
    # battery. Closing the game at a prompt must leave the last checkpoint.
    night = case("family", 8900, ROUTE[:6], MINCH, FAREWELL, boot=True)
    first = [(500, OK), (1000, BACK), (1500, BACK)]
    no = first + [(1900, RIGHT), (2300, OK)]
    retry = no + [(2700, BACK)]
    second = retry + [(3100, OK), (3500, BACK)]
    yes = second + [(3900, LEFT), (4300, OK)]
    again = yes + [(4700, BACK)]
    for name, keys, event, answer in [
        ("understand", first, UNDERSTAND, 0),
        ("explain", no, UNDERSTAND, None),
        ("understand-again", retry, UNDERSTAND, 0),
        ("repeat-question", second, REPEAT_STORY, 1),
        ("repeat", yes, UNDERSTAND, None),
        ("back-to-first", again, UNDERSTAND, 0),
    ]:
        case(name, keys[-1][0] + 300, keys, MINCH, FAREWELL, TALK,
             pending=event, answer=answer, unchanged=night)
    assert dialogue("explain", 170) != dialogue("repeat", 170)

    finish = again + [(5100, OK), (5500, BACK), (5900, OK), (6300, BACK), (6700, BACK)]
    morning = finish + [(7200, GO), (12900, GO), (15700, BACK), (17800, BACK)]
    day = case("photographer", 19500, morning, HOME, PICTURE)
    photo = [(450, MENU), (800, UP), (1150, OK), (1500, OK)]
    case("photo", 2300, photo, HOME, PICTURE, VIEW, sub=5, unchanged=day)
    case("photo-close", 3100, photo + [(2300, BACK)], HOME, PICTURE, unchanged=day)

    shelf = case("library", 2200, [(600, GO)], LIBRARY, PICTURE)
    offer = [(500, OK), (900, BACK)]
    decline = offer + [(1300, RIGHT), (1700, OK)]
    accept = decline + [(2100, OK)]
    for name, keys in [("offer", offer), ("decline", decline)]:
        case(name, keys[-1][0] + 300, keys, LIBRARY, PICTURE, TALK,
             pending=LEND_MAP, answer=0, unchanged=shelf)
    assert dialogue("offer", 15) != dialogue("decline", 15)
    case("map-instructions", 2400, accept, LIBRARY, PICTURE, TALK,
         pending=MAP_RECEIPT, unchanged=shelf)
    borrowed = case("borrow", 3500, accept + [(2500, BACK), (2900, BACK)], LIBRARY, TOWN_MAP)
    case("map-reload", 1700, [(500, GO)], LIBRARY, TOWN_MAP, VIEW, sub=4, unchanged=borrowed)
    case("map-close", 2700, [(500, GO), (1700, OK)], LIBRARY, TOWN_MAP, unchanged=borrowed)
    case("already-borrowed", 1250, [(500, OK)], LIBRARY, TOWN_MAP, TALK, unchanged=borrowed)
    print("PASS - both repeats, photo review, loan decline, receipt and Town Map reload.")
    return job


if __name__ == "__main__":
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(),
         Path(sys.argv[3]).resolve() if len(sys.argv) > 3 else None)
