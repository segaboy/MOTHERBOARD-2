"""Run python -B port/test_townmap.py GAME CHECKS to exercise both pocket guides."""
from pathlib import Path
from struct import pack
import sys
from tempfile import mkdtemp

from PIL import Image

from verify import controls, run

LEFT, RIGHT, MAP = 4, 8, 256


def test(game, evidence):
    evidence.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(prefix='maps-', dir=evidence))
    print('Evidence', folder, flush=True)

    def check(name, x, y, pin, moves=()):
        initial = pack('>16H', 0x5044, x, y, 4, 72, 10, 5, 1000, 200, 6,
                       13, 0, 30, 0, 1, 1)
        keys = controls((700, MAP), *((1450+i*250, m) for i,m in enumerate(moves)))
        mode, wx, wy, _, result = run(
            game, game/'boothush.exe', folder, name, 1800+len(moves)*250, keys,
            overlay=initial.hex(), dashboard=False)
        state = bytes.fromhex(result['inspections'][0]['bytes'])
        assert mode == 3 and state[17] == 4 and (wx, wy) == (x, y), (name, mode, wx, wy, state)
        # The red sprite is on the Genesis plane. Ignore the swatch in the
        # key and allow its three-pixel bob above the expected door.
        with Image.open(folder/name/'field.png') as frame:
            img = frame.convert('RGB')
        w, h = img.size
        assert (w,h) == (320,240)
        dots = [(u*256//w, v*224//h) for v in range(16,222) for u in range(w)
                if img.getpixel((u,v)) == (252,36,72)]
        px, py = pin
        assert len(dots) > 35 and all(abs(u-px)<=6 and py-19<=v<=py for u,v in dots), (name, dots)
        print(name, 'pin', pin, flush=True)
        return img.crop((0,0,320,14)).tobytes(), img.crop((150,110,245,155)).tobytes()

    here, twoson = check('entrance', 1120,5936, (49,50))
    assert check('apple-house', 7800,7912, (143,182)) == (here, twoson)
    hotel, chart = check('hotel', 7576,7256, (75,78), (RIGHT,RIGHT))
    assert chart == twoson and hotel != here
    bus, chart = check('last-place', 1408,6560, (80,84), (LEFT,))
    assert chart == twoson and bus not in (here,hotel)
    assert check('wrap', 1408,6560, (80,84), (LEFT,RIGHT)) == (here, twoson)
    home, onett = check('onett', 1456,522, (71,49))
    assert onett != twoson and home != here
    print('Town guides passed', flush=True)


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())

