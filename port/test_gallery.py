"""Compare the live, split-screen sprite pairs with the native ink maps."""
from pathlib import Path
import json
import sys

from PIL import Image
import numpy as np
from gallery import samples
from test_sprite_depth import capture, check, tone_offsets
from verify import controls, run
from world import World


def test(game, rompath, root):
    rom = World(rompath.read_bytes()).rom
    poses = list(samples(rom))
    assert len(poses) == 21
    keys = controls(*[(i*1000, 8) for i in range(1, 22)], (22000, 4),
                    (23000, 128), (24000, 128), (25000, 128))
    status = run(game, game/'boothush.exe', root, 'gallery', 26000, keys,
                 video=10, start_night=5, dashboard=False)[-1]
    assert status['input_accounting']['delivered'] == len(keys)
    assert not status['video']['dropped_frames']
    folder = root/'gallery/run'
    frames = json.loads((folder/'run_manifest.json').read_bytes())['video']['samples']

    def sample(i):
        frame = min(frames, key=lambda f: abs(f['requested_ns'] - (i*1000+800)*1000000))
        with Image.open(folder/'frames'/frame['file']) as image:
            rgb = np.asarray(image)
            return rgb[((np.arange(224)*240+223)//224)[:,None],
                       (np.arange(256)*320+255)//256]

    for i, (name, pens, colors, ramps) in enumerate(poses):
        image = sample(i)[48:176]
        x0,y0,x1,y1 = pens.getbbox()
        zoom = min(6, 128 // max(x1-x0, y1-y0))
        inks = np.asarray(pens)
        light = tone_offsets(inks, ramps)

        def zoomed(a):
            return np.repeat(np.repeat(a[y0:y1,x0:x1], zoom, axis=0), zoom, axis=1)
        pixels = zoomed(inks)
        channels = (np.array(colors)[:,None] >> np.array([0,5,10])) & 31
        rgb = ((channels << 3) | (channels >> 2))[pixels]
        h,w = pixels.shape
        x,y = (128-w)//2, (128-h)//2
        dest = np.s_[y:y+h,x:x+w]
        ref = np.zeros((128,128,4), np.uint8)
        ref[dest][:,:,:3] = rgb
        ref[dest][:,:,3] = (pixels != 0)*255
        shades = np.zeros((128,128), int)
        shades[dest] = zoomed(light)
        blank = np.full_like(image[:,:128], image[0,0])
        check(name, image[:,:128], image[:,128:], ref, shades, bare=blank)
    assert np.array_equal(sample(0), sample(21))
    assert np.array_equal(sample(20), sample(22))
    assert np.array_equal(sample(22), sample(25))
    assert len({sample(i)[48:176].tobytes() for i in (22,23,24)}) == 3
    # In the field, switching with E, R, E should be equivalent to
    # launching with the opposite work RAM flag. Compare entire frames.
    for source in (False,True):
        keys = [(600,64),(1000,256),(1400,64)]
        switched = capture(game, root, f'field-{source}', 0, keys=keys, source=source, ms=3200)
        direct = capture(game, root, f'direct-{source}', 0, source=not source,
                         keys=[keys[0], keys[2]], ms=3200)
        assert np.array_equal(switched, direct), ('field menu toggle', source)
    print('PASS - 21 live comparisons, navigation, backdrops and both field menu toggles.')


if __name__ == '__main__':
    test(*(Path(arg).resolve() for arg in sys.argv[1:4]))
