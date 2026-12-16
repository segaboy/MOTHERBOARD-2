"""Verify all 240 publications against independent crops of the source map."""
from pathlib import Path
import json
from math import cos,pi
import struct
import sys
import numpy as np
from world import World
from cast import DAY_FLAGS
from night import FIRST_FLAGS
from verify import run,controls

def compare(rom, folder):
    manifest=json.loads((folder/'run_manifest.json').read_bytes())
    video=manifest['video']
    assert video['capture_fps']==60 and not video['dropped_frames']
    assert not manifest['audio']['mix']['clipped']
    samples=video['samples']
    # Find the only four seconds of uninterrupted 60 Hz scroll updates.
    keys=np.array([v['publication'] for v in samples])
    starts=[i for i in range(len(keys)-239) if np.all(np.diff(keys[i:i+240])==1)]
    def read(i):
        data=(folder/'frames'/samples[i]['file']).read_bytes()
        assert data.startswith(b'P6\n320 240\n255\n')
        return np.frombuffer(data,np.uint8,offset=15).reshape(240,320,3)
    start=next(i for i in starts if not read(i).any() and read(i+1).any())
    def atlas(flags):
        im=World(rom,flags).render(2272,240,512,224,anchor=(2400,352))[0]
        return np.asarray(im,dtype=np.int32)
    sun=atlas(DAY_FLAGS|{517})
    moon=atlas(FIRST_FLAGS)
    # Derive the VCE midtones separately from the original RGB, with
    # no offsets, indexed map data, gain values or tiles from the guest.
    r,g,b=sun.transpose(2,0,1)
    light=sun.max(axis=2)/255
    warm=np.stack((.87*r+82*light,.68*g+.12*r+12*light,.62*b+.12*r+18*light),axis=2)
    warm=np.minimum(7,np.rint(warm/36).astype(np.int32))*255//7
    def ramp(i,n):return max(0,min(255,(i*255+n//2)//n))
    rows=np.arange(240)*224//240
    cols=np.arange(320)*256//320
    bad=0
    for i in range(240):
        u=min(1,max(0,(i-18)/206))
        x=round(128+128*cos(pi*u))
        p=ramp(i-16,103) if i<120 else 255-ramp(i-120,112)
        q=ramp(i,16) if i<16 else 255-p
        view=(moon if i<120 else sun)[:,x:x+256]
        vdp=((view>>5)*36*q+127)//255
        vce=(warm[:,x:x+256]*p+127)//255
        expected=(vdp+vce)[rows[:,None],cols]
        actual=read(start+i)
        count=np.count_nonzero((actual!=expected).any(axis=2))
        if count and not bad:
            j,k=np.argwhere((actual!=expected).any(axis=2))[0]
            print('First difference',i,j,k,expected[j,k],actual[j,k],flush=True)
        bad+=count
    print('Sunrise starts at sample',start,'mismatched pixels',bad,'of',240*320*240)
    assert not bad

if __name__=='__main__':
    game,cartridge,root=(Path(n).resolve() for n in sys.argv[1:4])
    save=struct.pack('>16H',0x5044,7100,872,2,36,10,3,16,70,1,0,0,12,0,0,0)
    result=run(game,game/'boothush.exe',root,'pan',6150,controls((800,256)),
               overlay=save.hex(),video=60,dashboard=False)
    assert result[0:3]==(1,2400,352) and result[3][25]==13
    compare(cartridge.read_bytes(),root/'pan'/'run')
