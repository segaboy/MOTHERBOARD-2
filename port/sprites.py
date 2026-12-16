"""Deterministic paired sprite data for the Genesis + TG16 board.

The four tone codes select 0, -3, -1 or +2 on a six-bit channel. Work on
whole cels before hardware tiling. No lookups use screen position or time.
"""
from functools import lru_cache


@lru_cache(maxsize=512)
def _tones(data, palette, w, h):
    table = bytearray(w*h)
    # A pen must have some body before we shade it. Preserve fine outlines,
    # small facial features and the lightest and darkest authored inks.
    # Follow same-hue ramps across authored color steps. A change of
    # material or the dark keyline ends a run even when both pens touch.
    rgb = [tuple((c>>k)&31 for k in (0,5,10)) for c in palette]
    peaks = [max(c) for c in rgb]
    runs = []
    for i,(r,g,b) in enumerate(rgb):
        a=peaks[i]
        compatible=set()
        if i and a>=9 and 3*r+6*g+b<290:
            for j,other in enumerate(rgb):
                t=peaks[j]
                if j and t>=9 and abs(a-t)<=13 and all(
                        abs(u*t-v*a)<=4*max(a,t) for u,v in zip(rgb[i],other)):
                    compatible.add(j)
        runs.append(compatible)
    for y in range(h):
        for x in range(w):
            at=y*w+x
            c=data[at]
            same=runs[c]
            if not same:
                continue
            # Edge distances within a single material. Thin runs, holes
            # and isolated pixels never borrow a neighboring pen's hue.
            left=right=up=down=0
            while left<min(4,x) and data[at-left-1] in same:left+=1
            while right<min(4,w-1-x) and data[at+right+1] in same:right+=1
            while up<min(4,y) and data[at-w*(up+1)] in same:up+=1
            while down<min(4,h-1-y) and data[at+w*(down+1)] in same:down+=1
            if left+right<1 or up+down<1 or left+right+up+down<4:
                continue
            # A soft upper-left light with a narrow lower shadow. A flat
            # center, no outline expansion, and no temporal dithering.
            slope=(down-up)*2+right-left
            if slope>=4:table[at]=3
            elif slope<=-5:table[at]=1
            elif slope<=-2:table[at]=2
    return bytes(table)


def shades(data,palette,width,height):
    if len(data)!=width*height or not palette or max(data,default=0)>=len(palette):
        raise ValueError('Invalid sprite pixels or palette')
    return _tones(bytes(data),tuple(palette),width,height)


def tone_tiles(shade,width,height):
    """Match Genesis column-major tile order. Each 8x8 tile takes 16 bytes."""
    if width%8 or height%8 or len(shade)!=width*height or max(shade,default=0)>3:
        raise ValueError('Invalid tone plane geometry or code')
    raw=bytearray()
    for x in range(0,width,8):
        for y in range(height):
            i=y*width+x
            for j in (i,i+4):
                raw.append((shade[j]<<6)|(shade[j+1]<<4)|(shade[j+2]<<2)|shade[j+3])
    return bytes(raw)


def packed_tones(art,tw,th,pal):
    """Shade across tile boundaries, including wide atomic sprite pieces."""
    w,h=tw*8,th*8
    pixels=bytearray(w*h)
    for i,byte in enumerate(art):
        x,y=divmod(i//4,h)
        pos=y*w+x*8+(i&3)*2
        pixels[pos]=byte>>4
        pixels[pos+1]=byte&15
    return tone_tiles(shades(pixels,pal,w,h),w,h)


def field(rom,stage,day,night,day_flags,night_flags):
    from actors import Actors
    from cast import BANKS
    from struct import unpack_from,pack
    from night import _read_macro
    actors=Actors(rom)
    # Guest ROM 0x760000. Index lighting by the player's world sector,
    # with one leaf per day/night snapshot and 256 bytes per sector.
    data=bytearray(2*256*256)
    sector_keys=rom[0x17a800:0x17a800+32*80]
    for time,flags in enumerate((day_flags,night_flags)):
        for sector in set(sector_keys):
            i=sector_keys.index(sector)
            actors.set_area((i%32)*256,(i//32)*128,flags)
            for slot,source in enumerate(BANKS):
                if source is None:continue
                palette=actors.palettes[source]
                start=time*65536+sector*256+slot*32
                data[start:start+32]=pack('>16H',*(sum((v>>3)<<(5*j) for j,v in enumerate(c[:3]))
                                                     for c in palette))
            if actors.palettes[5][1:]!=actors.palettes[6][1:]:
                raise ValueError('Party rows diverged')
    lines=['#define SPRITE_BANK 0x760000UL']
    for name,bank in (('cast',day),('night',night)):
        hdr=(stage/(name+'.h')).read_text().replace('NIGHT_','CAST_')
        first=_read_macro(hdr,'TILE_OFFSET')
        start=_read_macro(hdr,'POSES')
        offset=len(data)
        lines.append(f'#define {name.upper()}_TONES (SPRITE_BANK+{offset}UL)')
        data.extend(bytes((len(bank)-first)//2))
        done=set()
        for i in range(1,_read_macro(hdr,'POSE_COUNT')):
            pos,tw,th,slot=unpack_from('>IxxBBB',bank,start+12*i)
            if pos in done:continue
            done.add(pos)
            depth=packed_tones(bank[pos:pos+32*tw*th],tw,th,
                               actors.base_palettes[BANKS[slot]])
            dest=offset+(pos-first)//2
            data[dest:dest+len(depth)]=depth
    (stage/'sprite_data.h').write_text('\n'.join(lines)+'\n',encoding='ascii')
    (stage/'sprites.bin').write_bytes(data)


