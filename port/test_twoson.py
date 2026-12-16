"""Run Twoson's chapter launcher through the guide, hotel and Apple Kid.

    python -B port/test_twoson.py GAME NEW_EVIDENCE

The main route uses the real menu's objective shortcuts. Extra tests
start from isolated saves outside the market or at the relevant desks.
"""
from pathlib import Path
from struct import pack, unpack
import json
import sys

from PIL import Image
from verify import controls, run

E, F, BACK, RIGHT = 64, 128, 512, 8


def taps(start, *keys):
    return [(start+i*350, key) for i, key in enumerate(keys)]


ROUTE = [
    *taps(700,F,F,BACK), *taps(2200,E,F),                       # guide
    *taps(3600,F,F,F), (5600,BACK), (6850,F),                    # first dream
    *taps(7350,E,F), *taps(9000,F,BACK,F,F,BACK),                # free rental
    *taps(12000,E,F), *taps(13300,F,BACK,F,F,F,BACK),            # food and $200
    *taps(15700,E,F), *taps(17100,F,BACK,BACK,BACK),             # receiver
    *taps(18900,E,F), *taps(20200,F,F,F), (22200,BACK), (23500,F),
    *taps(24000,E,F),                                            # center
]


def seed(x, y, direction=0, cash=501, snacks=5, visits=7):
    block = bytearray(256)
    block[:32] = pack('>16H',0x5044,x,y,direction,25,3,snacks,1761,cash,11,13,0,30,0,1,1)
    block[231] = visits
    return block.hex()


def test(game, out):
    def play(name, duration, actions, *, slot=None, initial=None, video=0):
        path = (slot or name)+'.bhs'
        keys = controls(*actions)
        mode, x, y, raw, result = run(game, game/'boothush.exe', out, name,
                                      duration, keys, path, overlay=initial,
                                      start_night=7, video=video, dashboard=False)
        save = unpack('>16H',raw)
        assert result['input_accounting']['delivered'] == len(keys)
        if video:assert not result['video']['dropped_frames']
        current = (out/path).read_bytes()[-256:]
        assert current[:32] == raw and save[12] == 30 and save[15] == 1
        return (mode,x,y),save,current[230:232]

    position, save, flags = play('tour',26100,ROUTE,video=8)
    assert position == (1,1408,6560), position
    assert save[4:7] == (78,10,4) and save[8] == 201
    assert flags == bytes([1,0xd7]), flags
    # Each dream hides the desk and all sprites. The two pages must differ.
    folder = out/'tour/run'
    frames = json.loads((folder/'run_manifest.json').read_bytes())['video']['samples']
    pages = []
    for ms in (5100,21700):
        sample = min(frames,key=lambda f: abs(f['requested_ns']-ms*1000000))
        with Image.open(folder/'frames'/sample['file']) as frame:
            assert frame.crop((0,92,320,240)).getbbox() is None
            page = frame.crop((0,0,320,90))
            assert page.getbbox()
            pages.append(page.tobytes())
    assert pages[0] != pages[1]
    pos, after, reloaded = play('reload',1800,taps(650,E,1,F),slot='tour')
    assert pos == (3,1408,6560) and save == after and flags == reloaded

    # No tour, stay, loan, food or investment. No cash or item should move.
    declines = [*taps(700,F,RIGHT,F,BACK), *taps(2300,E,F),
                *taps(3800,F,RIGHT,F,BACK), *taps(5400,E,F),
                *taps(7000,F,BACK,RIGHT,F,BACK), *taps(9000,E,F),
                *taps(10600,F,BACK,RIGHT,F,BACK)]
    pos, s, f = play('decline',12900,declines)
    assert pos == (1,7800,7912) and s[6:9] == (5,1761,501) and f == bytes([0,7]), (pos,s,f)

    # Feed once, decline the price, reload, then accept. No second food debit.
    pos, s, f = play('feed',3300,taps(700,F,BACK,F,F,RIGHT,F,BACK),
                     initial=seed(7800,7912))
    assert s[6] == 4 and s[8] == 501 and f[1] == 39, (pos,s,f)
    pos, s, f = play('pay',2450,taps(700,F,F,F,BACK),slot='feed')
    assert s[6] == 4 and s[8] == 301 and f[1] == 71, (pos,s,f)
    pos, s, f = play('no-funds',2450,taps(700,F,F,F,BACK),
                     initial=seed(7800,7912,cash=199,visits=39))
    assert s[8] == 199 and f[1] == 39
    pos, s, f = play('no-room',1950,taps(700,F,F,BACK),
                     initial=seed(7576,7256,cash=49))
    assert s[4:6] == (25,3) and s[8] == 49 and f[1] == 7

    # With no food, the objective leads to the banana stand. Buying a
    # snack sends the next objective back to Apple Kid.
    pos, s, f = play('market',5100,[*taps(700,E,F),*taps(2300,F,F,BACK),*taps(3600,E,F)],
                     initial=seed(1408,6560,snacks=0))
    assert pos == (1,7800,7912) and s[6] == 1 and s[8] == 496, (pos,s,f)
    pos, s, f = play('egg',2350,taps(700,F,F,BACK),
                     initial=seed(1560,6880,6))
    assert s[6] == 6 and s[8] == 489, (pos,s,f)
    print('PASS - both dreams, bike, vendors, food, investment, gift, reloads and declines.')


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
