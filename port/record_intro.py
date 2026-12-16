"""Reproduce the continuous lower-flash playthrough and compare the evidence."""
import argparse
from pathlib import Path
import json
import subprocess
from record import SHARE_LIMIT, render_movie, verify_capture

def capture(game,work):
    from intro_inputs import script,replay
    work.mkdir(exist_ok=False,parents=True)
    replay(work/'input.json',script(False)[0])
    args=[game/'boothush.exe','--machine','custom','--board',game/'Phase-Distorter.bhm',
          '--images',game/'images.json','--strict-full','--coalesce-polls',
          '--ticks','1400000000','--until-us','160600000','--timeout-ms','420000',
          '--overlay','genesis.work_ram_64k:49:01','--input',work/'input.json',
          '--battery','pce.cd_work_ram_64k:0:2048','--battery-file',work/'movie.bhs',
          '--inspect-bank','genesis.work_ram_64k:0:24','--inspect-bank','pce.ram_8k:32:12',
          '--inspect-bank','genesis.z80_sram_8k:8184:3','--inspect-bank','pce.cd_work_ram_64k:0:32',
          '--evidence',work/'movie','--dashboard-labels',game/'dashboard.json',
          '--activity-json',work/'movie.json','--dashboard-bmp',work/'movie.bmp',
          '--dashboard-frames',work/'movie-panel','--video-fps','30','--capture-seconds','161']
    with open(work/'movie-result.json','wb') as out:
        subprocess.run(args,stdout=out,check=True)

def encode(game,work,out):
    dst=work/'movie'
    r=json.loads((work/'movie-result.json').read_bytes())
    assert r['status']=='guest_time_limit'
    assert r['video']['dropped_frames']==0 and r['video']['captured_frames']>=4817
    assert r['audio']['mix']['clipped']==0 and r['audio']['mix']['peak']<20500
    assert bytes.fromhex(r['inspections'][0]['bytes'])[4]==2, 'Expected Mom conversation'
    exe=game/'boothush.exe'
    render_movie(exe,dst,work/'movie-panel',out)
    if out.stat().st_size>SHARE_LIMIT:
        small=out.with_name(out.stem+'-Share.mp4')
        render_movie(exe,dst,work/'movie-panel',small,share=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('work',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--encode-only',action='store_true',
                        help='Render existing paired captures without replaying the guest.')
    args=parser.parse_args()
    game,work,out=(n.resolve() for n in (args.game,args.work,args.out))
    if not args.encode_only:
        capture(game,work)
        verify_capture(game/'boothush.exe',work/'movie',work/'movie.bmp',work/'movie-panel')
    encode(game,work,out)
