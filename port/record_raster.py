"""Record uncut guest play with the live dashboard at 60 Hz."""
from pathlib import Path
import sys
from record import SHARE_LIMIT,render_movie,verify_capture
from verify import controls,run
from test_giant import WALK,FIGHT,AFTER


def sequence(which):
    if which=='viewer':
        # Start at Starman, step through the cave, then compare the
        # alternating and simultaneous warps mid-fight on Frankystein.
        seq=[(2350,128),(6050,8),(9900,8),(13750,8),(17300,128),
             (19800,8),(22400,128),(25200,8),(28700,128),
             (30000,256),(34300,256),(38750,8),(40800,128),
             (43000,8),(47100,8),(51000,8)]
        return 4,55300,controls(*seq)
    if which=='giant':
        seq=WALK+FIGHT[:1]+[(39400,64),(43300,64)]
        seq.extend((ms+4500,*args) for ms,*args in FIGHT[1:]+AFTER)
        return 3,71600,controls(*seq)
    raise ValueError('Choose viewer or giant')


def movie(game,work,out,which,encode=False):
    exe=game/'boothush.exe'
    start,ms,keys=sequence(which)
    d=work/which
    if not encode:
        mode,x,y,save,data=run(game,exe,work,which,ms,keys,video=60,start_night=start)
        meta=bytes.fromhex(data['inspections'][0]['bytes'])
        if which=='giant':
            assert (mode,meta[17],save[25],save[31])==(3,3,20,1)
        else:
            assert (mode,meta[19],meta[22],meta[23])==(4,2,0,1)
        assert data['input_accounting']['delivered']==len(keys)
        assert data['video']['captured_frames']>=ms*60//1000-1
        assert not data['video']['dropped_frames']
        print('Verified final state',list(meta),'story',save[25],flush=True)
    verify_capture(exe,d/'run',d/'view.bmp',d/'panel')
    render_movie(exe,d/'run',d/'panel',out)
    if out.stat().st_size>SHARE_LIMIT:
        render_movie(exe,d/'run',d/'panel',out.with_stem(out.stem+'-Share'),share=True)


if __name__=='__main__':
    movie(*(Path(n).resolve() for n in sys.argv[1:4]),sys.argv[4],encode='--encode-only' in sys.argv)

