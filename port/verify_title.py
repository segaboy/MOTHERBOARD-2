"""Check the ROM decoder, independently of the target machine's conversion.

Run 'python verify_title.py ROM path/to/trace' after a 3600-frame trace
of a cold boot with no input, first=0 and stride=1. No screenshots, trace
or ROM data are embedded in this test.
"""
from pathlib import Path
from struct import unpack
from sys import argv
from PIL import Image, ImageChops
from opening import Opening


def verify(a,trace):
    with (trace/'frames.rgb').open('rb') as frames, (trace/'cgram.bin').open('rb') as cgram:
        def check(frame,actual):
            size=256*224*3
            frames.seek(size*frame)
            ref=Image.frombytes('RGB',(256,224),frames.read(size))
            diff=ImageChops.difference(ref,actual)
            if diff.getbbox():
                raise AssertionError(f'Frame {frame}, RGB mismatch in {diff.getbbox()}')

        for name,start,end in [('nintendo',63,298),('ape',303,478),('halken',483,658)]:
            layer=a.image(name)
            for f in range(start,end):
                brightness=min(15,(f-start+3)//2,(end-f+1)//2)
                check(f,layer.point(lambda x:x*brightness//15))
            print(name,end-start,'RGB frames match')

        for f in range(2600,3552):
            check(f,a.title_frame(f))
            cgram.seek(512*f)
            if unpack('<144H',cgram.read(288))!=a.title_palette(f):
                raise AssertionError(f'Frame {f}, CGRAM indices 0..143 differ')
        print('title 952 RGB frames and all 144 used CGRAM entries match')


if __name__=='__main__':
    verify(Opening(Path(argv[1]).read_bytes()),Path(argv[2]))
