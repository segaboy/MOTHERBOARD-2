"""Import the opening artwork of a US EarthBound cartridge.

ROM addresses and event timing follow the US layout in Herringway/ebsrc
(earthbound.yml, src/intro and event scripts 788-798 and 860) and the
title object table in bank E1. TheRunaway5/Phase-Distorter uses this same
layout in generated/us/game/cutscenes/intro. See the MIT notice in the port.
Only source offsets and conversion rules are stored here.
"""
from pathlib import Path
from struct import unpack_from, unpack
import sys
from PIL import Image

if not (Path(__file__).resolve().parent/'world.py').exists():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'port'))
from world import World, decompress, _rgb

# File addresses, headerless. 32x32 tile map, planar tile data, palette, bpp.
RESOURCES = {
    'nintendo': (0x215455, 0x21549e, 0x21558f, 2),
    'ape':      (0x214ec1, 0x214f2a, 0x215130, 2),
    'halken':   (0x215174, 0x2151e8, 0x2153b8, 2),
    'gas':      (0x2155d3, 0x215b33, 0x21a9b7, 8),
    'giygas':   (0x0b5f91, 0x0a2042, 0x0bcf34, 4),
    'title':    (0x21af7d, 0x21b211, 0x21cde1, 8),
    'itoi':     (0x21aadf, 0x21ab4b, 0x21ae6f, 2),
    'presents': (0x21ad01, 0x21ad4e, 0x21ae6f, 2),
}
# Each pair is an illumination interval and a resting interval, in frames.
GAS_LIGHTS = (15,100,15,80,15,60,10,40,10,30,10,20,5,15,5,10,3,8,
              2,6,2,4,2,3,2,2,2,2,2)
# Per-letter absolute origins, Q8 velocities, and final positions. Event 790-798.
LETTER_START = (-661,-501,-341,-181,-21,339,539,739,939)
LETTER_VEL = (1186,947,711,469,226,-305,-612,-918,-1223)
LETTER_END = (34,54,76,94,112,160,180,201,222)


def _tiles(block, bpp):
    """Convert SNES bitplane pairs into 64 pixel palette indices per tile."""
    for offset in range(0,len(block)-8*bpp+1,8*bpp):
        pix=bytearray(64)
        for plane in range(bpp):
            base=offset+(plane//2)*16+(plane%2)
            for y in range(8):
                row=block[base+y*2]
                for x in range(8):
                    pix[8*y+x] |= ((row>>(7-x)) & 1)<<plane
        yield bytes(pix)


def _background(rom, mapping, graphics, bpp):
    words=unpack('<1024H',decompress(rom,mapping,2048))
    tiles=list(_tiles(decompress(rom,graphics,65536),bpp))
    layer=bytearray(256*256)
    for i,w in enumerate(words):
        tile=tiles[w&1023]
        bank=((w>>10)&7)<<bpp if bpp<8 else 0
        flip=(7 if w&0x4000 else 0)^(56 if w&0x8000 else 0)
        at=(i//32)*2048 + (i%32)*8
        for y in range(8):
            for x in range(8):
                c=tile[(8*y+x)^flip]
                layer[at+y*256+x]=bank+c if c else 0
    return Image.frombytes('L',(256,256),bytes(layer))


def _letter(rom,tiles,offset):
    """Expand an OAM group to a compact 24x48 mask. Values 1..15 use OBJ palette 0."""
    pixels=bytearray(24*48)
    while True:
        y,word,x,flags=unpack_from('<bHbB',rom,offset)
        offset+=5
        x+=12
        y+=24
        n=2 if flags&1 else 1
        for j in range(n):
            for i in range(n):
                tile=tiles[(word&511)+j*16+i]
                for row in range(8):
                    p=(y+j*8+row)*24+x+i*8
                    pixels[p:p+8]=tile[row*8:row*8+8]
        if flags&128:
            break
    return Image.frombytes('L',(24,48),bytes(pixels))


def rgb(indices,pal,brightness=15):
    result=indices.copy()
    colors=b''.join(map(_rgb,pal))
    if brightness!=15:
        colors=bytes(value*brightness//15 for value in colors)
    result.putpalette(colors)
    return result.convert('RGB')


def letter_positions(frame):
    """Object centers. Frame 1 starts motion, frame 151 pins all nine letters."""
    if frame>150:
        return LETTER_END
    return tuple(x+((v*frame+128)>>8) for x,v in zip(LETTER_START,LETTER_VEL))


def _palette_series(rom,offset,count):
    raw=decompress(rom,offset,count*32)
    return tuple(unpack_from('<16H',raw,i) for i in range(0,len(raw),32))


def _title_fade(pal,f):
    """165 Q8 palette steps spread over the NTSC display frames.

    The script updates all 256 colors, so vblank sometimes catches an
    unfinished upload. The 78:95 ratio and stall phase fit the US boot
    trace. Six partial updates straddle changes to visible palette words.
    Each entry holds the old step and length of the newly written prefix.
    """
    step,phase=divmod((f-2960)*78+71,95)
    step-=36<=phase<=52
    split={2981:(17,7),2991:(25,15),3053:(76,15),
           3076:(95,9),3104:(118,5),3115:(127,16)}
    step,prefix=split.get(f,(step,0))
    def fade(w,k):
        return sum(((((w>>s)&31)*256//165)*k>>8)<<s for s in (0,5,10))
    return tuple(fade(w,step+(i<prefix)) for i,w in enumerate(pal))


def title_brightness(frame):
    """INIDISP brightness. Starts at 15, falls by 1 every four frames."""
    return max(0,min(15,15-(frame-3488)//4))


class Opening:
    def __init__(self, data):
        rom=World(data).rom
        self.layers={}
        self.palettes={}
        for name,(arr,art,pal,depth) in RESOURCES.items():
            self.layers[name]=_background(rom,arr,art,depth)
            if name=='giygas':
                raw=rom[pal:pal+32]
            else:
                raw=decompress(rom,pal,512)
            self.palettes[name]=unpack('<%dH'%(len(raw)//2),raw)
        self.palettes['flash']=unpack('<256H',decompress(rom,0x21aa5d,512))
        self.palettes['white']=unpack('<16H',decompress(rom,0x21ae7c,32))
        self.sine=unpack_from('<256b',rom,0xb425)
        self.distortion=unpack_from('<HBHHb',rom,0xafe9a)
        self.sweep=_palette_series(rom,0x21ae83,14)
        self.glow=_palette_series(rom,0x21aefd,20)
        tiles=list(_tiles(decompress(rom,0x21c6e5,32768)[:16384],4))
        self.letters=tuple(_letter(rom,tiles,0x210000+p) for p in unpack_from('<9H',rom,0x21cf9d))
        self._masks=[(im.point(lambda i:i+128),im.point(lambda i:255 if i else 0))
                     for im in self.letters]

    def image(self,name):
        """SNES visible scanlines, without any RAM-dependent effects."""
        layer=self.layers['gas' if name=='flash' else name]
        pal=self.palettes[name]
        if name=='title':
            pal+=self.sweep[-1]  # The central B shares the sprite palette.
        return rgb(layer.crop((0,1,256,225)),pal)

    def title_palette(self,frame):
        """CGRAM 0..143 at the visible scanlines. Frame 0 is console reset."""
        if frame<2856:
            value=(max(0,min(59,frame-2614))*(31*256//60))>>8
            return (0,)*129+(value*0x421,)*15
        if frame<2858:
            bg=(0xffff,)*128
        elif frame<2960:
            bg=(0,)*128
        elif frame<3162:
            bg=_title_fade(self.palettes['title'],frame)
        else:
            bg=self.palettes['title'][:112]+self.glow[min(19,(frame-3162)//8)]
        return bg+self.sweep[min(13,(frame-2856)//2)]

    def title_indices(self,t):
        """8bpp pixel indices, with all nine OBJ groups in front of the BG."""
        indices=self.layers['title'].crop((0,1,256,225))
        if t>0:
            for (letter,mask),x in zip(self._masks,letter_positions(t)):
                indices.paste(letter,(x-12,75),mask)
        return indices

    def title_frame(self,frame):
        """RGB reference for US cold boot frames 2600..3551, zero based."""
        return rgb(self.title_indices(frame-2675),self.title_palette(frame),
                   title_brightness(frame))

    def title(self,frame=151,glow=19,sweep=13):
        """Composite each independent title object over the selected background palette."""
        palette=list(self.palettes['title'])
        if glow is not None:
            palette[112:128]=self.glow[glow]
        if frame<=150:
            palette=[0]*128
        palette.extend(self.sweep[sweep] if frame>150 else self.palettes['white'])
        return rgb(self.title_indices(frame),palette)


if __name__=='__main__':
    assets=Opening(Path(sys.argv[1]).read_bytes())
    out=Path(sys.argv[2])
    out.mkdir(parents=True,exist_ok=True)
    for layer in [*RESOURCES,'flash']:
        image=assets.image(layer)
        image.save(out/(layer+'.png'))
        print(layer, len(image.getcolors(1024)), sorted(set(assets.layers['gas' if layer=='flash' else layer].tobytes())))
    assets.title().save(out/'assembled.png')
    assets.title(117).save(out/'assembling.png')
