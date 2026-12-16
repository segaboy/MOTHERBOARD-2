"""Replay the trip to Punk-Sure from Twoson, using the guest's own saves."""
from pathlib import Path
import json
import sys

from verify import controls, run

UP, DOWN, LEFT, RIGHT, MENU, OK = 1, 2, 4, 8, 64, 128
# Head south from the greeter, turn east on the sidewalk, then enter the shop.
SHOP = [(650, DOWN, 900), (1700, RIGHT, 3133), (5000, UP, 166)]
COUNTER = [(650, LEFT, 500), (1333, UP, 200)]
BORROW = COUNTER + [(1750, OK), (2200, OK), (2650, OK), (3100, OK),
                    (3500, OK), (3900, OK)]
RIDE = [(650, DOWN, 210), (1050, RIGHT, 650), (2600, MENU), (3000, DOWN),
        (3400, DOWN), (3800, DOWN), (4300, OK), (5000, OK)]


def bell(trace, start):
    """Check both strikes in both workers' PSG register writes."""
    pce = []
    md = []
    channel = period = None
    with trace.open(encoding='ascii') as src:
        for line in src:
            e = json.loads(line)
            if not start <= e['time_ns']*1e-6 < start+480:
                continue
            a, v = e['address'], e['value']
            if e['op'] == 'wave_psg_write':
                if a == 0xe800:
                    channel = v
                if channel == 5:
                    if a == 0xe802:
                        period = v
                    elif a == 0xe804 and v == 0x95:
                        pce.append(period)
            elif e['op'] == 'psg_write':
                if 0x80 <= v <= 0x8f:
                    low = v & 15
                elif v < 0x40:
                    period_md = (v << 4) | low
                elif v == 0x9a:
                    md.append(period_md)
    assert pce == [76,80] and md == [38,40], (pce, md)


def test(game, root):
    root.mkdir(parents=True, exist_ok=False)
    save = root/'twoson.bhs'

    def case(name, ms, steps, expected):
        events = controls(*steps)
        state, x, y, ram, report = run(game, game/'boothush.exe', root, name, ms, events,
                                       save.name, start_night=7, dashboard=False)
        assert report['input_accounting']['delivered'] == len(events)
        assert state == 1, (name, state, x, y)
        raw = save.read_bytes()[-256:]
        assert raw[:32] == ram and raw[230] == expected, (name, raw[230], expected)
        assert int.from_bytes(raw[2:4], 'big') == x and int.from_bytes(raw[4:6], 'big') == y
        return x, y, int.from_bytes(raw[16:18], 'big')

    x, y, cash = case('shop', 6200, SHOP, 0)
    assert (x, y) == (7112,7656)
    entrance = save.read_bytes()
    decline = COUNTER+[(1750,OK), (2200,OK), (2650,RIGHT), (3000,OK), (3400,OK)]
    assert case('decline', 3900, decline, 0)[2] == cash
    # Rewind to the real shop entrance save for the other answer.
    save.write_bytes(entrance)
    assert case('borrow', 4250, BORROW, 1)[2] == cash
    assert case('mount', 5600, RIDE, 3) == (1512,6520,cash)
    bell(root/'mount/run/trace.jsonl', 5000)
    mounted = save.read_bytes()
    # The worker patches and bike speed must survive a complete restart.
    x,y,_ = case('ride', 2900, [(700,DOWN,265), (1500,LEFT,525), (2200,OK)], 3)
    assert 1390 <= x <= 1416 and 6566 <= y <= 6584, (x, y)
    bell(root/'ride/run/trace.jsonl', 2200)
    case('park', 2600, [(700,MENU),(1000,DOWN),(1300,DOWN),(1600,DOWN),(1900,OK)], 1)
    save.write_bytes(mounted)
    assert case('enter', 1950, [(700,UP|LEFT,135)], 1) == (7112,7656,cash)
    accept = COUNTER+[(1750,OK),(2200,OK),(2600,OK)]
    assert case('return', 3200, accept, 0)[2] == cash
    print('PASS - Twoson shop, loan, both PSGs, riding, reload, parking, automatic dismount and return.')


if __name__ == '__main__':
    test(*(Path(arg).resolve() for arg in sys.argv[1:3]))
