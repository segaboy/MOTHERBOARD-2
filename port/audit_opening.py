"""Compare a 60 Hz non-interactive paired-board run with nominal SNES frames.

Pass a reference cache with snes/trace and attract/reel followed by the
BootHush evidence directory. Column and row recovery uses the exact inverse
of the nearest-neighbor scanout. No per-frame offset search is performed.
"""
import numpy as np
from pathlib import Path
from PIL import Image
import sys,json,wave

def compare(cache,ev):
    info=json.loads((ev/'run_manifest.json').read_bytes())['video']
    assert info['capture_fps']==60 and not info['dropped_frames']
    assert info['captured_frames']>=7925
    refs=[cache/'snes/trace',cache/'attract/reel']
    boot,reel=[np.memmap(path/'frames.rgb','u1','r').reshape(-1,224,256,3) for path in refs]
    rows=((np.arange(224)*240+223)//224)[:,None]
    cols=((np.arange(256)*320+255)//256)[None,:]
    # Compare RGB channels directly, then compare the three-bit values
    # available with these color encoders. We retain differences in the report.
    level=((np.arange(256)*7+127)//255).astype(np.uint8)
    report={}
    for name,start,end in [('logos',0,660),('giygas',660,1550),('station',1550,2497),
                           ('title',2497,3552),('attract',3552,7925)]:
        err=wrong=0
        for t in range(start,end):
            with Image.open(ev/'frames'/f'frame_{t:04d}.ppm') as image:
                pixels=np.asarray(image)[rows,cols]
            ref=boot[t] if t<3552 else reel[t-3552]
            err+=int(np.abs(pixels.astype(np.int16)-ref).sum())
            wrong+=int((level[pixels]!=level[ref]).any(axis=2).sum())
        count=(end-start)*224*256
        report[name]={'frames':end-start,'first':start,'last':end-1,
            'mean_absolute_channel_error_0_to_255':round(err/(3*count),4),
            'pixel_fraction_matching_after_3bit_quantization':round(1-wrong/count,6)}
        print(name,report[name],flush=True)
    with wave.open(str(ev/'mix.wav'),'rb') as wav:
        out=np.frombuffer(wav.readframes(3552*735),'<i2').reshape(3552,735,-1)
    source=np.fromfile(refs[0]/'audio.pcm',dtype='<i2',count=3552*735*2).reshape(3552,735,2)
    def envelope(a):return np.sqrt((a.astype(float)**2).mean((1,2)))
    report['opening_audio_envelope_correlation_720_through_3549']=round(
        float(np.corrcoef(envelope(out)[720:3550],envelope(source)[720:3550])[0,1]),6)
    return report
if __name__=='__main__':
    result=compare(Path(sys.argv[1]),Path(sys.argv[2]))
    Path(sys.argv[3]).write_text(json.dumps(result,indent=2)+'\n')
