"""Pack the original Onett tiles twice, once for each video bus.

The 68000 still reads the live atlas for both name tables. All 64 columns
along this camera track use exactly four of the source subpalettes.
"""
from math import cos, pi
from struct import pack
from world import World
from night import FIRST_FLAGS
from cast import DAY_FLAGS

def export(rom, stage):
    day = World(rom, DAY_FLAGS | {517})
    night = World(rom, FIRST_FLAGS)
    grp, variant = day.sector(2400,352)
    tiles, blocks = day._load(grp)
    for y in range(240,464,8):
        for x in range(2272,2784,8):
            word = blocks[day.block_id(x//32,y//32)][0][y//8%4*4+x//8%4]
            assert word&1023 < 512 and 2 <= (word>>10)&7 <= 5
            assert day.sector(x,y)[0] == grp
    blob = bytearray()
    header = ['#pragma once']
    def put(key,ctype,data):
        header.append(f'#define DAWN_{key} ((const {ctype} *)0x{0x650000+len(blob):06x}UL)')
        blob.extend(data)
    put('ART','u32',bytes(t[i]*16+t[i+1] for t in tiles[:512] for i in range(0,64,2)))
    assert len(blob)==16384
    for key,w in [('NIGHT',night),('DAY',day)]:
        colors = w.palette(grp,variant)
        put(key,'u16',pack('>64H',*(sum((v>>5)<<(4*i+1) for i,v in enumerate(c))
                                    for c in colors[:64])))
    # The VCE is the middle exposure. Warm the eastern light, but leave
    # outlines dark and keep the identity of the two endpoint palettes.
    amber=[]
    for r,g,b in colors:
        light=max(r,g,b)/255
        red=min(7,round((.87*r+82*light)/36))
        green=min(7,round((.68*g+.12*r+12*light)/36))
        blue=min(7,round((.62*b+.12*r+18*light)/36))
        amber.append((green<<6)|(red<<3)|blue)
    put('AMBER','u16',pack('>96H',*amber))
    # One hardware scroll position per 60 Hz tick. Ease at both houses.
    put('SCROLL','u16',pack('>240H',*(round(128+128*cos(pi*min(1,max(0,(t-18)/206))))
                                     for t in range(240))))
    assert len(blob) <= 65536
    (stage/'dawn.bin').write_bytes(blob)
    (stage/'dawn_data.h').write_text('\n'.join(header)+'\n',encoding='ascii')
