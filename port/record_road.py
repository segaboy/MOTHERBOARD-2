"""Two unedited controller replays, joined at the Twoson chapter break."""
import json
from pathlib import Path
from struct import unpack
import subprocess
import sys
from record import render_movie, verify_capture, verify_movie, SHARE_LIMIT
from verify import controls, run
from test_bike import SHOP, BORROW, RIDE

STATION = [(700,128),(1250,128),(1700,128),(2200,64),(2600,128),
           (3800,128),(4300,512),(4800,128),(5300,128),(11100,128),(13700,128)]
STATION += [(i,128) for i in range(14700,44801,700)]
CYCLE = SHOP+[(t+5700,*k) for t,*k in BORROW]+[(t+9700,*k) for t,*k in RIDE]
CYCLE += [(15500,2,265),(16100,8,1050),(17600,128),(17900,4,2240)]


def shoot(game, folder, shot, encode=False):
    entry, ms, events = {'station':(6,45900,STATION), 'bike':(7,21000,CYCLE)}[shot]
    d = folder/shot
    exe = game/'boothush.exe'
    if not encode:
        keys = controls(*events)
        mode,x,y,save,result = run(game,exe,folder,shot,ms,keys,battery=shot+'.bhs',
                                   video=60,start_night=entry)
        stats = unpack('>16H', save)
        print(shot, mode, x, y, stats, flush=True)
        assert result['input_accounting']['delivered'] == len(keys)
        assert not result['video']['dropped_frames']
        if entry == 6:
            assert (mode,stats[9],stats[12]) == (1,11,28)
        else:
            assert (mode,stats[12]) == (1,30)
            assert (folder/'bike.bhs').read_bytes()[-26] == 3
    verify_capture(exe,d/'run',d/'view.bmp',d/'panel')
    render_movie(exe,d/'run',d/'panel',folder/(shot+'.mp4'))


def finish(folder, out):
    listing = folder/'shots.txt'
    listing.write_text("file 'station.mp4'\nfile 'bike.mp4'\n")
    frames = sum(json.loads((folder/s/'run/run_manifest.json').read_bytes())['video']['captured_frames']
                 for s in ('station','bike'))
    subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-f','concat','-safe','0','-i',
                    listing,'-c','copy','-movflags','+faststart',out],check=True)
    verify_movie(out,1080,frames,60)
    if out.stat().st_size > SHARE_LIMIT:
        small = out.with_stem(out.stem+'-Share')
        # Keep both displays intact and budget for the complete running time.
        budget = int(SHARE_LIMIT*.94*8*60/(frames*1000))-112
        cmd = ['ffmpeg','-v','error','-nostdin','-y','-i',out,'-vf','scale=1280:720:flags=lanczos,setsar=1',
               '-c:v','libx264','-b:v',f'{budget}k','-threads','6','-preset','veryfast',
               '-pix_fmt','yuv420p','-passlogfile',folder/'rate']
        subprocess.run(cmd+['-pass','1','-an','-f','null','-'],check=True)
        subprocess.run(cmd+['-pass','2','-c:a','aac','-b:a','112k','-movflags','+faststart',small],check=True)
        assert small.stat().st_size <= SHARE_LIMIT
        verify_movie(small,720,frames,60)


if __name__ == '__main__':
    game,folder,out = (Path(a).resolve() for a in sys.argv[1:4])
    for shot in sys.argv[4:] or ['station','bike','finish']:
        if shot=='finish':finish(folder,out)
        else:shoot(game,folder,shot.removesuffix('-encode'),shot.endswith('-encode'))
