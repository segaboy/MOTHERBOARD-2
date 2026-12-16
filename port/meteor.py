"""Onett flyovers, cards, meteor and wake-up assets for the combined board.

Build-time inputs are cartridge bytes and a controller-only reference run.
The timing table uses scroll registers and brightness, never captured pixels.
The field is the normal scrolling PCE atlas. Genesis art, kerning and actor
palettes are decoded from the source ROM. No SNES runtime is needed for play.
"""

import csv
from pathlib import Path
from struct import pack, unpack_from

from actors import Actors
from cast import _tiles
from night import FIRST_FLAGS
from sprites import shades, tone_tiles
from world import World

START = 8507
BEDROOM = 11370
CONTROL = 12420
REFERENCE_FIRST = 8300
REFERENCE_END = 13700
BASE = 0x640000
SPRITE_TILE = 1152
CARD_TILE = 1408
# Pan origins account for BG1's 10-bit wrapping and first visible scanline.
# Events 476..478 fly NW, NE and N. Event 36 shakes the room after impact.
SHOTS = (
    (8640,9059,1), (9074,9338,5),
    (9450,9887,2), (9904,10168,6),
    (10277,11088,3), (11103,11367,7),
    (11500,12420,4),
)

def write_input(path):
    """Reference host's bit layout. Based on Phase Distorter new_game.input."""
    commands = [(600,8), (1000,8)]
    commands += [(t,256) for t in (1700,1900,2100,2300,2700)]
    for k in range(7):
        t = 3100+k*800
        commands += [(t,16),(t+100,256),(t+200,8),(t+400,256)]
    Path(path).write_text(''.join(f'{t} {key}\n{t+10} 0\n' for t,key in commands),encoding='ascii')

def camera(i, row):
    scene=next((n for start,end,n in SHOTS if start<=i<end),0)
    if not scene:
        return (0,0,0,0)
    x,y=int(row['bg1x']),int(row['bg1y'])
    if scene==1:
        x,y=x+1024,y+1024
    elif scene==2:
        x,y=(x-700)%1024+1724,(y+100)%1024+924
    elif scene==3:
        x+=2048
    elif scene==4:
        x+=7168
    else:
        return (0,0,scene,int(row['brightness']))
    return (x,y+1,scene,int(row['brightness']))

def _pal(rgb,level,genesis):
    # Quantize after each SNES brightness step for both sets of DACs.
    r,g,b=((v*level//15*7+127)//255 for v in rgb[:3])
    return (b<<9|g<<5|r<<1) if genesis else (g<<6|r<<3|b)

def _sprite_color(rgb,level=15):
    # Use the palette after each area's nighttime tint has been resolved.
    return sum(((v>>3)*level//15)<<(5*i) for i,v in enumerate(rgb))

def export(rom,ref_dir,stage):
    """Emit the intro ROM partition and its relocatable guest offsets."""
    world=World(rom,FIRST_FLAGS)
    data=world.rom
    actors=Actors(data)
    buf=bytearray()
    header=['/* Generated ROM assets and measured BG1 scroll / INIDISP timing. */',
            '#pragma once',f'#define MET_START {START}',f'#define MET_END {CONTROL}',
            f'#define MET_BEDROOM {BEDROOM}', f'#define MET_SPRITES {SPRITE_TILE}',
            f'#define MET_CARD {CARD_TILE}']
    def put(symbol,blob,ctype):
        buf.extend(bytes((-len(buf)) & 3))
        header.append(f'#define MET_{symbol} ((const {ctype} *)0x{BASE+len(buf):06x}UL)')
        buf.extend(blob)
    def words(symbol,vals):
        vals=list(vals)
        put(symbol,pack(f'>{len(vals)}H',*vals),'u16')
    with (Path(ref_dir)/'log.csv').open(encoding='utf-8') as f:
        frames={int(row['frame']):row for row in csv.DictReader(f) if START<=int(row['frame'])<CONTROL}
    if len(frames)!=CONTROL-START:
        raise ValueError('Incomplete Onett camera reference')
    track=[camera(i,frames[i]) for i in range(START,CONTROL)]
    for i,expected in ((8640,(1984,1657,1,1)),(9450,(1872,1313,2,1)),(10277,(2536,777,3,1)),
                       (11500,(8008,985,4,1)),(12189,(8008,1001,4,15)),(12419,(7992,995,4,15))):
        if track[i-START]!=expected:raise ValueError(f'Unexpected Onett camera at frame {i}')
    put('TRACK',b''.join(pack('>HHBB',*r) for r in track),'MeteorFrame')
    # Preserve each black/fully lit boundary from the cartridge timing.
    # The field, sprites and variable-width type all keep their normal inks.
    gain=bytearray(255 if r[3]==15 else 0 for r in track)
    for first,end,shot in SHOTS:
        lo=first-START
        hi=end-START
        left=gain.index(255,lo,hi)
        right=gain.rindex(255,lo,hi)
        for i in range(lo,left):
            gain[i]=round(255*(i-lo+1)/(left-lo+1))
        for i in range(right+1,hi):
            gain[i]=round(255*(hi-i)/(hi-right))
    put('GAIN',gain,'u8')
    # The two map palettes are the ones used by the standard field renderer.
    words('BG',(_pal(c,l,False) for g,v in [(1,0),(12,6)] for l in range(16)
                for c in world.palette(g,v)))
    # Each set of related sprites shares 15 opaque colors plus transparency.
    groups=[((2000,1584),[(204,0),(442,0),(227,4)]),
            ((8120,1106),[(373,0),(375,4)]),
            ((8120,1106),[(384,0),(378,0),(378,1)]+[(437,i) for i in range(16)])]
    palettes=[]
    art=bytearray()
    tones=bytearray()
    pieces=bytearray()
    for slot,(loc,ids) in enumerate(groups):
        actors.set_area(*loc,FIRST_FLAGS)
        colors=[None]    # Preserve opaque black independently of pen zero.
        for sprite,pose in ids:
            frame=actors.frame(sprite,pose)
            left,top=frame.info['offset']
            for _,c in frame.getcolors():
                if c[3] and c[:3] not in colors:colors.append(c[:3])
            if len(colors)>16:raise ValueError('Meteor sprite palette overflow')
            rows=[bytes(colors.index(frame.getpixel((x,y))[:3]) if frame.getpixel((x,y))[3] else 0
                        for x in range(frame.width)) for y in range(frame.height)]
            pal=[0]+[_sprite_color(c) for c in colors[1:]]+[0]*(16-len(colors))
            shade=shades(b''.join(rows),pal,frame.width,frame.height)
            for y in (0,32):
                if y>=frame.height:
                    pieces.extend(bytes(8))
                else:
                    w,h=frame.width//8,min(32,frame.height-y)//8
                    tile=SPRITE_TILE+len(art)//32
                    pieces.extend(pack('>hhHH',left,top+y,tile|(slot<<13),((w-1)<<10)|((h-1)<<8)))
                    art.extend(_tiles(rows,0,y,w,h))
                    tones.extend(tone_tiles(shade[y*frame.width:(y+8*h)*frame.width],w*8,h*8))
        palettes.extend([(0,0,0)]+colors[1:]+[(0,0,0)]*(16-len(colors)))
    assert len(pieces)==24*16 and len(art)<=(CARD_TILE-SPRITE_TILE)*32
    if len(tones)*2!=len(art) or SPRITE_TILE+len(tones)//16>1376:
        raise ValueError('Meteor sprite tone table overflow')
    words('RGB555',(_sprite_color(c,l) for l in range(16) for c in palettes))
    put('PARTS',pieces,'MeteorPart')
    put('ART',art,'u32')
    put('TONES',tones,'u32')
    header.append(f'#define MET_ART_WORDS {len(art)//4}')
    # Flyover typeface #4, 16 scanlines per glyph, ASCII 32 through 127.
    widths,bitmap,stride,h=unpack_from('<IIHH',data,0x3f054+12*4)
    assert (stride,h)==(32,16)
    widths-=0xc00000
    bitmap-=0xc00000
    put('WIDTH',bytes(1+i for i in data[widths:widths+96]),'u8')
    words('FONT',((data[o+y]<<8|data[o+16+y]) ^ 0xffff
                  for o in range(bitmap,bitmap+stride*96,stride) for y in range(16)))
    words('INK',(_pal((255,255,222),l,True) for l in range(16)))
    words('NIBBLES',(sum((i>>k&1)<<(k*4) for k in range(4)) for i in range(16)))
    if len(buf)>0x10000:raise ValueError('Onett partition overflow')
    (Path(stage)/'meteor_data.h').write_text('\n'.join(header)+'\n',encoding='ascii')
    (Path(stage)/'meteor.bin').write_bytes(buf)
    return bytes(buf)

def verify_capture(ref_dir,evidence_dir,first_reference_frame=8505):
    """Compare 4:3 guest samples against a default-name reference run.

    first_reference_frame is the SNES frame aligned with evidence time zero.
    The standalone chapter harness spends two initial ticks in pre_black()
    and init_video(), so its time origin is 8507 - 2. For a longer recording
    substitute its own origin. This is a single fixed offset for every scene.
    No per-frame search, cropping, rescaling or color tolerance is applied.
    Undo the compositor's exact 256x224 -> 320x240 nearest-neighbor expansion,
    then compare all three RGB channels at the donor DACs' common 3-bit depth.
    """
    import json
    import numpy as np
    from PIL import Image
    manifest=json.loads((Path(evidence_dir)/'run_manifest.json').read_bytes())
    raw=np.memmap(Path(ref_dir)/'frames.rgb',dtype=np.uint8,mode='r').reshape(-1,224,256,3)
    levels=((np.arange(256)*7+127)//255).astype(np.uint8)
    rows=((np.arange(224)*240+223)//224)[:,None]
    columns=((np.arange(256)*320+255)//256)[None,:]
    samples=0
    errors=0
    first=None
    for sample in manifest['video']['samples']:
        i=first_reference_frame+(int(sample['requested_ns'])*60+500000000)//1000000000
        if not START<=i<CONTROL:continue
        with Image.open(Path(evidence_dir)/'frames'/sample['file']) as img:
            if img.mode!='RGB' or img.size!=(320,240):
                raise ValueError('Expected native BootHush 320x240 RGB samples')
            actual=levels[np.asarray(img)[rows,columns]]
        wrong=int(np.count_nonzero((actual!=levels[raw[i-REFERENCE_FIRST]]).any(axis=2)))
        if wrong and first is None:first=i
        errors+=wrong
        samples+=1
    if not samples:raise ValueError('No sampled frames fell within the opening')
    return dict(samples=samples,positions=samples*256*224,mismatched_positions=errors,
                first_bad_reference_frame=first,origin=first_reference_frame)
