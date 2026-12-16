"""Record the live, simultaneous sprite comparison on an unpacked build."""
from pathlib import Path
import sys
from record import SHARE_LIMIT, render_movie, verify_capture
from verify import controls, run


def movie(game, work, out, encode=False):
    exe = game/'boothush.exe'
    target = work/'compare'
    if not encode:
        keys = controls(*[(3500*n, 8) for n in range(1,6)])
        mode, _, _, _, data = run(game, exe, work, 'compare', 21000, keys,
                                   video=60, start_night=5)
        meta = bytes.fromhex(data['inspections'][0]['bytes'])
        assert mode == 3 and tuple(meta[19:22]) == (5, 8, 19)
        assert data['input_accounting']['delivered'] == len(keys)
        assert data['video']['captured_frames'] >= 1259
        assert not data['video']['dropped_frames']
    verify_capture(exe, target/'run', target/'view.bmp', target/'panel')
    render_movie(exe, target/'run', target/'panel', out)
    if out.stat().st_size > SHARE_LIMIT:
        render_movie(exe, target/'run', target/'panel',
                     out.with_stem(out.stem+'-Share'), share=True)


if __name__ == '__main__':
    movie(*(Path(a).resolve() for a in sys.argv[1:4]), encode='--encode-only' in sys.argv)
