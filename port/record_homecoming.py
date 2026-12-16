"""Walk to the Minch house, collect the Sound Stone, visit home and borrow the map.

Uses the Homecoming launcher checkpoint. No positioning, save overlays,
R jumps, spliced footage or post-processed transitions.
"""
from pathlib import Path
import sys
from record import SHARE_LIMIT,render_movie,verify_capture
from verify import controls,run

def route():
    # Hold directions across door fades. Bit 9 doubles walking speed.
    dad=[(600,1,1170),(1920,4,1900),(3970,1,1100),(5730,4,3800),
         (9680,1,130),(10030,128)]
    family=[(12100,512),(14600,512),(15500,512),(16400,512),(18600,128),
            (19500,512),(20400,512),(21000,128),(21800,512),(22500,128),
            (23200,512),(24200,512),(25000,8,3400)]
    photo=[(33600,2,870),(34620,8,2900),(37700,1,365),(40000,512),(42500,512)]
    library=[(600,514,200),(930,520,900),(1960,514,1933),(4023,516,667),
             (4820,514,1033),(5983,516,1933),(8046,514,300),(8476,516,1533),
             (10139,513,267),(10536,4,167),(10833,513,333),
             (11900,4,1470),(13520,1,420),(14100,128)]
    town=[(t+43800,*keys) for t,*keys in library]
    town.extend([(59000,128),(60000,512),(61000,512),(62000,256),
                 (63500,8),(64600,8),(65900,8),(67100,8)])
    # Add reading time on the held dialogue screens.
    pauses=[12100,14600,15500,16400,19500,20400,21000,21800,22500,
            23200,24200,40000,42500,59000,60000,61000]
    return controls(*[(t+sum(t>=p for p in pauses)*1000,*keys)
                      for t,*keys in dad+family+photo+town])

def movie(game,work,out,encode=False):
    exe=game/'boothush.exe'
    if not encode:
        keys=route()
        mode,x,y,save,data=run(game,exe,work,'homecoming',84500,keys,video=60,start_night=2)
        meta=bytes.fromhex(data['inspections'][0]['bytes'])
        print('Final state',list(meta[:21]),'story',save[25],'map',save[31],flush=True)
        assert (mode,meta[17],save[25],save[31])==(3,4,15,1)
        assert abs(x-7984)<=6 and abs(y-464)<=6
        assert data['input_accounting']['delivered']==len(keys)
        assert data['video']['captured_frames']>=5069 and not data['video']['dropped_frames']
    d=work/'homecoming'
    verify_capture(exe,d/'run',d/'view.bmp',d/'panel')
    render_movie(exe,d/'run',d/'panel',out)
    if out.stat().st_size>SHARE_LIMIT:
        render_movie(exe,d/'run',d/'panel',out.with_stem(out.stem+'-Share'),share=True)

if __name__=='__main__':
    movie(*(Path(n).resolve() for n in sys.argv[1:4]),encode='--encode-only' in sys.argv)
