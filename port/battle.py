"""EarthBound US battle import for paired PCE and Genesis tile maps.

Adapted from TheRunaway5/Phase-Distorter (2026, MIT), cpp/src/native/
battle/{enemy_resources,encounter_resources}.cpp, battle_combatants.cpp,
battle_background.cpp, battle_background_scene.cpp and battle/actions/
{physical,dispatch,rules}.cpp. See the accompanying
LICENSE-Phase-Distorter.txt. The HuC6280 and 68000 each drive one plane.
"""

import hashlib
from pathlib import Path
import struct

from world import US_DIGEST, _graphic, decompress


# US encounter groups with authored background layer pairs.
_GROUPS = (2, 1, 3, 474, 202, 199, 450, 448, 449, 432,
           451, 452, 31, 37,  # Cop, Captain Strong, mushroom, Cranky Lady
           453, 48, 49, 434, 454,  # Everdred, Territorial Oak, Spinning Robo, Insane Cultist, Mr. Carpainter
           206, 213, 455, 62, 76, 458,  # Mole Playing Rough, Mighty Bear, Mondo Mole, Trick or Trick Kid, Zombie Dog, Boogey Tent
           215, 223, 231, 456, 245, 457,  # Urban Zombie, Foppy, Slimy Little Pile, Master Belch, Tough Mobile Sprout, Trillionage Sprout
           117, 459, 271, 460, 328, 461, 462,  # Skelpion, Guardian Digger, Scalding Coffee Cup, Dept. Store Spook, Robo-pump, Evil Mani-Mani, Clumsy Robot
           330, 465, 344, 162, 463,  # Lesser Mook, Shrooom!, Starman, Even Slimier Little Pile, Plague Rat of Doom
           467, 444, 468, 154, 469, 464,  # Kraken, Lethal Asp Hieroglyph, Guardian General, Hostile Elder Oak, Master Barf, Thunder and Storm
           178, 470, 171, 471,  # Electro Swoosh, Electro Specter, Chomposaur, Carbon Dog
           472, 475)  # Ness's Nightmare, Giygas


def _word(rom, pos):
    return struct.unpack_from('<H', rom, pos)[0]


def _pointer(rom, pos):
    offset = struct.unpack_from('<I', rom, pos)[0] - 0xc00000
    if not 0 <= offset < len(rom):
        raise ValueError('Invalid battle resource pointer')
    return offset


def _enemy(rom, group):
    roster = _pointer(rom, 0x10c60d + group*8)
    if rom[roster] != 1 or (rom[roster+3] not in (0, 255) and group not in (450, 215, 245, 456, 457, 460, 162, 475)):
        raise ValueError('Expected a single-opponent battle')
    eid = _word(rom, roster+1)
    record = 0x159589 + 94*eid
    name = bytes(n-48 for n in rom[record+1:record+26] if n).decode('ascii').replace('|', 'Ness')
    stats = (*struct.unpack_from('<HHIH', rom, record+33),
             *(rom[record+i] for i in (54, 56, 58, 60)))
    shape_ptr = 0xe62ee + 5*(_word(rom, record+28)-1)
    shape = rom[shape_ptr+4]
    cols = 1 if shape in (1, 3) else 2 if shape < 5 else 4
    rows = 1 if shape < 3 else 2 if shape < 6 else 4
    art = decompress(rom, _pointer(rom, shape_ptr), 512*cols*rows)
    palette = struct.unpack_from('<16H', rom, 0xe6514 + 32*rom[record+53])
    width, height = cols*32, rows*32
    pixels = bytearray(width*height)
    for ty in range(rows*4):
        for tx in range(cols*4):
            block = (ty//4)*cols + tx//4
            tile = _graphic(art, 512*block + 32*((ty%4)*4 + tx%4))
            for row in range(8):
                at = (ty*8+row)*width + tx*8
                pixels[at:at+8] = tile[row*8:row*8+8]
    return name, stats, palette, width, height, pixels


def _layer(rom, number):
    cfg = rom[0xadca1+number*17:0xadca1+(number+1)*17]
    art, pal, depth = cfg[:3]
    palette = struct.unpack_from('<16H', rom, _pointer(rom, 0xadad9 + pal*4))
    gfx = decompress(rom, _pointer(rom, 0xad7a1 + art*4), 0x5000)
    arr = decompress(rom, _pointer(rom, 0xad93d + art*4), 0x800)
    # Canonical 2-bit and 4-bit planar tiles, with both flip axes resolved.
    tiles = []
    for pos in range(0, len(gfx), depth*8):
        raw = gfx[pos:pos+depth*8].ljust(32, b'\0')
        tiles.append(_graphic(raw, 0))
    indices = bytearray(65536)
    for i, (entry,) in enumerate(struct.iter_unpack('<H', arr)):
        src = tiles[entry & 1023]
        flip = (7 if entry & 0x4000 else 0) ^ (56 if entry & 0x8000 else 0)
        extra = ((entry >> 10) & 7) << depth
        base = i//32 * 2048 + (i%32)*8
        for y in range(8):
            for x in range(8):
                val = src[(y*8+x)^flip]
                indices[base+256*y+x] = extra+val if val else 0
    return indices, palette, cfg


def _pack_tile(tile):
    raw = bytearray(32)
    for plane in range(4):
        for y in range(8):
            lane = 0
            for x in range(8):
                lane |= ((tile[y*8+x] >> plane) & 1) << (7-x)
            raw[16*(plane//2) + y*2 + plane%2] = lane
    return bytes(raw)



def _md(tile):
    return bytes(a*16+b for a,b in zip(tile[::2],tile[1::2]))


def _art(field, md):
    # Relative to the start of each chip's pattern table. Deduplicate the
    # source *after* resolving flips. Never combine or warp the two layers.
    patterns = {}
    cells = bytearray()
    for i in range(1024):
        start = i//32 * 2048 + (i%32)*8
        tile = b''.join(field[y:y+8] for y in range(start, start+2048, 256))
        index = patterns.setdefault(tile, len(patterns))
        cells.extend(struct.pack('>H' if md else '<H', index+(384 if md else 64)))
    return cells + b''.join((_md if md else _pack_tile)(p) for p in patterns)


def _sprite(pixels, width, height):
    # Column-major 4 by 4 hardware sprites, row-major sprite blocks.
    data = bytearray()
    for y in range(0,height,32):
        for x in range(0,width,32):
            for dx in range(0,32,8):
                for dy in range(0,32,8):
                    start = (y+dy)*width+x+dx
                    data += _md(b''.join(pixels[start+i*width:start+i*width+8] for i in range(8)))
    return data


def _sprite_tones(pixels, colors, width, height):
    """Shade the entire pose before splitting into SAT blocks to avoid seams."""
    from sprites import shades, tone_tiles
    tones = shades(bytes(pixels), colors, width, height)
    out = bytearray()
    for y in range(0, height, 32):
        for x in range(0, width, 32):
            start = y * width + x
            block = b''.join(tones[start+i*width:start+i*width+32] for i in range(32))
            out.extend(tone_tiles(block, 32, 32))
    return out


def _split(rgb, md):
    # VCE and CRAM hold complementary parts of the same 15-bit color.
    channels = [(rgb >> shift) & 31 for shift in (0,5,10)]
    upper,lower = ([v >> 2 for v in channels],[v & 3 for v in channels])
    (r,g,b),(rr,gg,bb) = (lower, upper) if md else (upper, lower)
    return (g<<6)|(r<<3)|b, (bb<<9)|(gg<<5)|(rr<<1)


def _palette(c, pal, md, ramp_index):
    import math
    style,lo,hi,lo2,hi2,delay = c[3:9]
    if style not in (0,1,2,3) or (style!=2 and (lo2 or hi2)):
        raise ValueError("Unsupported palette animation")
    count = hi-lo+1
    count2 = hi2-lo2+1 if style==2 else 1
    if not (delay and style):
        period = 1
    elif style==1:
        period = count
    elif style==2:
        period = math.lcm(count, count2)
    else:
        period = 2*count
    n = 1 << c[2]
    keys = []
    for step in range(period):
        colors = list(pal[:n])
        if delay and style:
            if style==2:
                for i in range(count):
                    colors[lo+i]=pal[lo+(i-step)%count]
                for i in range(count2):
                    colors[lo2+i]=pal[lo2+(i-step)%count2]
            else:
                for i in range(count):
                    k = (i-step if style==1 else i+step)%period
                    if k >= count: k=period-1-k
                    colors[lo+i]=pal[lo+k]
        keys.append(colors)
    # A rotation repeatedly visits the same pairs of pens. Store one
    # offset per pen, sharing ramps across phases and battle scenes.
    span = delay or 1
    data = bytearray()
    for now, following in zip(keys, keys[1:] + keys[:1]):
        for a, b in zip(now, following):
            data.extend(struct.pack('>H', ramp_index(a, b, span, md)))
    return data,period


def _stones(rom):
    """Keep all 4bpp indices. Center orb and Sanctuary #2 lit icon use separate palettes."""
    from cast import _tiles
    from sprites import shades, tone_tiles
    art = decompress(rom, 0xedd5d, 0x2c00)
    colors = [struct.unpack_from('<16H', rom, 0xef806 + 32*pal)
              for pal in (rom[0x4ac93], 0, 5, rom[0x4ac94])]
    body, tones, positions = bytearray(), bytearray(), []

    def append(tile, cells, slot):
        size = cells * 8
        rows = [bytearray() for _ in range(size)]
        for ty in range(cells):
            for tx in range(cells):
                pixels = _graphic(art, 32*(tile + 16*ty + tx))
                for y in range(8):
                    rows[8*ty+y].extend(pixels[8*y:8*y+8])
        body.extend(_tiles(rows, 0, 0, cells, cells))
        field = shades(b''.join(rows), colors[slot], size, size)
        tones.extend(tone_tiles(field, size, size))

    for i in range(8):
        positions.append((rom[0x4ac7b+i], rom[0x4ac83+i]))
        append(rom[0x4ac8b+i] + (128 if i == 0 else 0), 4, 0 if i == 0 else 1)
    for frame in range(4):
        append(320 + 2*frame, 2, 2)
    # Lit Sanctuary icons #2..#8 (tiles 272..383, filling sprite VRAM cleanly before Plane B at 384).
    for i in range(1, 8):
        append(rom[0x4ac8b + i] + 128, 4, 3)
    return body, tones, positions, colors


def export(rom, output_header_path):
    if len(rom)==0x300200:rom=rom[512:]
    if hashlib.sha256(rom).hexdigest()!=US_DIGEST:
        raise ValueError("Battle assets require US EarthBound")
    # Reserve the front of battle.bin for the big-endian Battle[BATTLE_COUNT]
    # table so encounter metadata never occupies the 128 KiB 68000 boot ROM.
    battle_stride = 212
    data=bytearray(len(_GROUPS) * battle_stride)
    offsets={}
    def store(block, align=4):
        block=bytes(block)
        if block not in offsets:
            pad = (-len(data)) % align
            if pad:
                data.extend(bytes(pad))
            offsets[block]=len(data)
            data.extend(block)
        return offsets[block]
    def seq(items):
        return '{'+','.join(map(str,items))+'}'
    ramps = bytearray()
    starts = {}
    def ramp_index(a, b, span, md):
        key = (a, b, span, md)
        if key not in starts:
            starts[key] = len(ramps) // 4
            # Interpolate before splitting each RGB555 pen between the
            # two chips. The next key lands on its exact original tick.
            for t in range(span):
                color = 0
                for shift in (0, 5, 10):
                    x, y = (a >> shift) & 31, (b >> shift) & 31
                    color |= ((x*(span-t) + y*t + span//2) // span) << shift
                ramps.extend(struct.pack('>HH', *_split(color, md)))
        return starts[key]
    def layer_raw(number,md):
        if not number:
            return (0,0,0,0, 0,0,0,0,0,0,0,0, 0,0, ((0,0,0,0,0),(0,0,0,0,0)))
        field,colors,c=_layer(rom,number)
        if max(field)>=(1<<c[2]):raise ValueError('Unexpected tile bank')
        image=_art(field,md)
        if len(image)>(0x7800 if md else 0xa100):raise ValueError('Out of tile space')
        palette,steps=_palette(c,colors,md,ramp_index)
        d=rom[0xaf708+c[13]*17:0xaf719+c[13]*17]
        if any(d[i] for i in (5,*range(8,14),15,16)) or any(c[14:]):
            raise ValueError('Dynamic distortion program needs an extended decoder')
        if md and d[2] not in (0,1,2,3,4):
            raise ValueError('Plane B requires supported horizontal or vertical waves')
        sine=struct.unpack_from('<256b',rom,0xb425)
        wave=bytes((s*d[6]//256)&255 for s in sine)
        if any(c[11:13]):raise ValueError('Additional scroll track')
        tracks=tuple(struct.unpack_from('<Hhhhh',rom,0xaf258+i*10) if i else (0,0,0,0,0) for i in c[9:11])
        return (store(image),len(image),store(palette),store(wave),
                c[8],steps,1<<c[2],d[2],d[7],d[14],int(c[10]!=0),0,
                _word(d,3),_word(d,0),tracks)
    def pack_raster(r):
        t0, t1 = r[14]
        return struct.pack('>IIIIBBBBBBBBHH', *r[:14]) + struct.pack('>Hhhhh', *t0) + struct.pack('>Hhhhh', *t1)
    def layer_c(number, md):
        r = layer_raw(number, md)
        if not number:
            return '{0}'
        tracks = seq([seq(t) for t in r[14]])
        return seq((*r[:14], tracks))
    minion=_enemy(rom,199)
    for idx, group in enumerate(_GROUPS):
        name,stats,enemy,w,h,pixels=_enemy(rom,group)
        art=_sprite(pixels,w,h)
        tones=_sprite_tones(pixels,enemy,w,h)
        companions=[0]*16
        if group==450:
            # Both Antoids share one immutable sprite and an independent
            # VCE palette, so neither borrows the background's CRAM entries.
            _,_,companions,cw,ch,body=minion
            art+=_sprite(body,cw,ch)
            tones+=_sprite_tones(body,companions,cw,ch)
        if len(tones)*2!=len(art):
            raise ValueError('Battle tone plane does not match sprite tiles')
        eid=_word(rom, _pointer(rom,0x10c60d+group*8)+1)
        rate,item=rom[0x159589+94*eid+87:0x159589+94*eid+89]
        pos=0x155000+39*item
        drop=bytes(n-48 for n in rom[pos:pos+25] if n).decode('ascii') if item else ''
        primary,secondary=struct.unpack_from('<HH',rom,0xbd89a+group*4)
        style=rom[0x10c614+group*8]&3
        clip=0 if not style else (37+10*style)<<8 | (186-10*style)
        rec = (
            struct.pack('>II', store(name.encode('ascii') + b'\0', 1), store(drop.encode('ascii') + b'\0', 1))
            + struct.pack('>8H', *(min(s, 65535) for s in stats))
            + struct.pack('>4H', eid, rate, item, 0)
            + struct.pack('>III', store(art), len(art), store(tones))
            + struct.pack('>4H', w, h, clip, 0)
            + struct.pack('>16H', *enemy)
            + struct.pack('>16H', *companions)
            + pack_raster(layer_raw(primary, False))
            + pack_raster(layer_raw(secondary, True))
        )
        assert len(rec) == battle_stride
        data[idx*battle_stride:(idx+1)*battle_stride] = rec
    # The 4bpp playback scene selects the second artwork as main.
    stone=seq([layer_c(229,False),layer_c(228,True)])
    pixels,tones,xy,inks=_stones(rom)
    if len(pixels)!=256*32 or len(tones)!=256*16:
        raise ValueError('Invalid Sound Stone sprites')
    positions=seq([seq(a) for a in xy])
    bank=store(pixels)
    tone_bank=store(tones)
    colors=seq(seq(row) for row in inks)
    ramp_bank=store(ramps)
    if len(data)>0xa0000: raise ValueError('Battle data overlaps the soundtrack bank')
    header = """/* Generated from the US cartridge. Offsets are relative to BATTLE_BASE. */
#ifndef PHASE_BATTLE_H
#define PHASE_BATTLE_H
#include <stdint.h>
#define BATTLE_COUNT %d
#define BATTLE_RAMPS ((const uint16_t *)(BATTLE_BASE + %dUL))
typedef struct {
    uint16_t duration;
    int16_t vx,vy,ax,ay;
} Drift;
typedef struct {
    uint32_t art,size,colors,wave;
    uint8_t delay,period,pens,style,speed,accel,paired,pad;
    uint16_t frequency,wave_duration;
    Drift track[2];
} Raster;
typedef struct {
    uint32_t name,item_name;
    uint16_t hp,pp,exp,money,level,offense,defense,speed;
    uint16_t enemy_id,drop_rate,item,pad;
    uint32_t art,size,tones;
    uint16_t w,h,clip,pad2;
    uint16_t palette[16],companions[16];
    Raster layers[2];
} Battle;
_Static_assert(sizeof(Drift)==10 && sizeof(Raster)==48 && sizeof(Battle)==212, "Battle ABI");
static const Raster stone_layers[2] = %s;
static const uint8_t stone_xy[8][2] = %s;
#define STONE_ART (BATTLE_BASE+%dUL)
#define STONE_TONES (BATTLE_BASE+%dUL)
static const uint16_t stone_rgb555[4][16] = %s;
#define BATTLES ((const Battle *)BATTLE_BASE)
static inline const char *battle_name(const Battle *b) {
    return (const char *)(BATTLE_BASE + b->name);
}
static inline const char *battle_item(const Battle *b) {
    return (const char *)(BATTLE_BASE + b->item_name);
}
/* Physical hits take the roll closest to 128, then apply +/-25%% variance.
   Inputs are the small attack and defense stats for the opening encounters. */
static inline unsigned battle_bash(unsigned offense, unsigned defense,
                                   uint8_t roll1, uint8_t roll2) {
    if (offense * 2u <= defense) return 1;
    unsigned power = offense * 2u - defense;
    unsigned d1 = roll1 < 128 ? 128u - roll1 : roll1 - 128u;
    unsigned d2 = roll2 < 128 ? 128u - roll2 : roll2 - 128u;
    unsigned delta = (power * (d1 <= d2 ? d1 : d2)) >> 9;
    return (d1 <= d2 ? roll1 : roll2) < 128 ? power - delta : power + delta;
}
/* Ordinary target without status effects. roll must be in [0,500). */
static inline int battle_dodge(unsigned attacker_speed, unsigned target_speed,
                               unsigned roll) {
    return roll + attacker_speed < 2u * target_speed;
}
#endif
""" % (len(_GROUPS),ramp_bank,stone,positions,bank,tone_bank,colors)
    Path(output_header_path).write_text(header, encoding='ascii')
    return bytes(data)
