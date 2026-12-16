"""Record a continuous 60 Hz battle, escape, teleport and walk downstairs."""
from pathlib import Path
import sys
from record import SHARE_LIMIT, render_movie, verify_capture
from test_field_fades import ACTIONS
from test_walk import ROUTE
from verify import controls, run

def record(game, work, output):
    exe = game / 'boothush.exe'
    # The daytime version of Mom stands further left than at night.
    route = ACTIONS + controls(*[(ms + 5250, *rest) for ms, *rest in ROUTE[:2]],
                               (12670,8,1420), (14250,1,100), (14600,128))
    mode, x, y, _, report = run(game, exe, work, 'field', 16100, route, video=60)
    print('Final state', mode, x, y, flush=True)
    assert mode == 2 and abs(x-7584) < 12 and abs(y-344) < 25
    assert report['input_accounting']['delivered'] == len(route)
    folder = work / 'field'
    evidence, panels = folder / 'run', folder / 'panel'
    verify_capture(exe, evidence, folder/'view.bmp', panels)
    render_movie(exe, evidence, panels, output)
    if output.stat().st_size > SHARE_LIMIT:
        render_movie(exe, evidence, panels, output.with_stem(output.stem+'-Share'), share=True)

if __name__ == '__main__':
    record(*(Path(p).resolve() for p in sys.argv[1:4]))
