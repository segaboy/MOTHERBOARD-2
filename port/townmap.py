"""Convert the US town-guide tiles to the HuC6270 and the pins to Genesis sprites."""
from pathlib import Path
from struct import pack, iter_unpack, unpack_from

from world import World, _rgb, decompress
from atlas import _pce, _mirror
from cast import _tiles


# The pocket guide draws 8 world pixels per map pixel. Landmarks use the
# street side of the corresponding entrance. The first slot follows Ness.
PLACES = (
    ('You are here',0,0), ('Library',2128,864), ('Giant Step hut',1448,568),
    ('Home',2648,336), ('Minch house',2392,344), ('Drugstore',1600,1128),
    ('Burger shop',1736,1128), ('Town Hall',1656,1328), ('Hotel',2040,1416),
    ('Police station',2016,1704), ('Bakery',1856,1736), ('Arcade',1584,1680),
    ('Hospital',1144,1680))


# The Twoson sheet covers (768,5888)..(2815,7679). The park sign
# and the guide have distinct NPC anchors, the others use street doors.
TWOSON_PLACES = (
    ('You are here',0,0), ('Town guide',1248,6440), ('Hotel',1368,6512),
    ('Bicycle shop',1504,6512), ('Dept. store',1680,6536),
    ('Chaos Theater',2224,6528), ('Hint shop',2456,6608),
    ('Hospital',2264,6248), ('Burglin Park',1872,6904),
    ('Everdred',1352,6904), ('Preschool',2120,7056),
    ('Apple Kid',1912,7344), ('Orange Kid',1976,7280),
    ('Mach Pizza',2296,7088), ('Bus station',2472,7080))


def _strip(rom, title, number=0, count=len(PLACES)):
    """Two rows of Genesis tiles fit in the map's checkerboard margin.

    Use the same proportional type as the file menu. Keep the 14-pixel
    margin opaque, then expose the original white border and every street.
    """
    wp,gp,stride,h = unpack_from('<IIHH',rom,0x3f054)
    if (stride,h) != (32,16):
        raise ValueError('Invalid town guide font')
    widths = rom[wp-0xc00000:wp-0xc00000+96]
    offset = 0 if title else 2
    rows = [bytearray(256) for _ in range(16)]
    for y in range(14):
        rows[y+offset][:] = bytes([9])*256
    for x in range(256):
        rows[13 if title else 2][x] = 10

    def label(left,word,color,center=False):
        if center:
            left -= (sum(widths[ord(c)-32]+1 for c in word)-1)//2
        for c in word:
            idx = ord(c)-32
            start = gp-0xc00000+idx*stride
            for y,mask in enumerate(rom[start+1:start+14]):
                for x in range(widths[idx]):
                    if mask & (128 >> x) == 0:
                        rows[offset+y][left+x] = color
            left += widths[idx]+1

    def icon(left,top,shape):
        for j,row in enumerate(shape):
            for i,pen in enumerate(row):
                if pen != '.':
                    rows[top+j][left+i] = int(pen,16)

    if title:
        label(11,'PLACES',6)
        label(128,title,2,True)
        label(225,f'{number:02d}/{count}',6,True)
        arrow = ('...8','..88','.888','8888','.888','..88','...8')
        icon(65,3,arrow)
        icon(187,3,[s[::-1] for s in arrow])
    else:
        icon(11,5,('.22222.','2777772','2772772','2777772','.27772.','..272..','...2...'))
        label(22,'You',2)
        icon(55,5,('888.888','8.....8','8.....8','.......','8.....8','8.....8','888.888'))
        label(66,'Place',2)
        label(112,'Left / Right',6)
        label(196,'F',8)
        label(206,'Close',2)
    return rows


def _guide(world, put, header, entries, prefix, city, ox, oy):
    # Resolve interior locations to the exterior entrances on the paper map.
    # Additional floors use their main building's door. Look up the area
    # code at build time rather than scanning the door list each frame.
    doors = list(world.doors())
    from actors import Actors
    anchors = {(p.x,p.y) for p in Actors(world.rom).placements(768,5888,2048,1792)
               if p.npc in (303,369)} if city == 2 else set()
    for name,x,y in entries[1:]:
        if (x,y) not in anchors and not any(abs(x-dx)<=8 and y==dy for dx,dy,*_ in doors):
            raise ValueError(f'Unknown point of interest: {name}')
    places = {}
    for x,y,tx,ty in doors:
        g,v = world.sector(tx,ty)
        if g == city or world.sector(x,y)[0] != city:
            continue
        if city==1 and 1008<=x<=2808 and 248<=y<=1792:
            places.setdefault(8*g+v,(x,y))
        if city==2 and 1008<=x<=2528 and 6200<=y<=7380:
            places.setdefault(8*g+v,(x,y))
    if city==1:
        for wx,wy in [(8120,1104),(7656,744)]:
            g,v = world.sector(wx,wy)
            places[8*g+v] = 2648,336
    else:
        # Auxiliary floors use their main entrance. The C lookup also
        # bounds the Twoson interior region because sector IDs are shared.
        for wx,wy,x,y in [(6888,7784,2120,7056), (8136,8936,2120,7056),
                         (7112,8616,2224,6528), (7776,7368,2264,6248),
                         (7824,7744,2264,6248)]:
            g,v = world.sector(wx,wy)
            places[8*g+v] = x,y
    positions = bytearray(256*2)
    for sec,(x,y) in places.items():
        positions[2*sec:2*sec+2] = bytes(((x-ox)//8,(y-oy)//8))
    put(prefix+'EXITS','u8',positions)
    put(prefix+'POINTS','u8',bytes(c for _,x,y in entries[1:] for c in ((x-ox)//8,(y-oy)//8)))
    header.append(f'#define TOWN_{prefix}COUNT {len(entries)}')
    # A shared dictionary keeps navigation to 64 name-table writes.
    indices = []
    art = {}
    for i,title in enumerate([name for name,_,_ in entries]+['']):
        rows = _strip(world.rom,title,i+1,len(entries))
        for y in (0,8):
            for x in range(0,256,8):
                tile = _tiles(rows,x,y,1,1)
                indices.append(art.setdefault(tile,len(art)))
    if len(art)>1536-1164:
        raise ValueError('Town map labels extend into Plane A')
    put(prefix+'GUIDE','u32',b''.join(art))
    put(prefix+'LABELS','u16',pack(f'>{len(indices)}H',*indices))
    header.append(f'#define TOWN_{prefix}GUIDE_WORDS {len(art)*8}')


def _sheet(world, put, header, index, prefix):
    data = decompress(world.rom, world._pointer(0x202190+index*4), 18496)
    if len(data) != 18496:
        raise ValueError('Unexpected town map length')
    palette = [_pce(_rgb(n)) for n, in iter_unpack('<H', data[:64])]
    put(prefix+'COLORS', 'u16', pack('>32H', *palette))
    # The PCE has no tile flip attributes. Deduplicate after reflecting.
    patterns = {}
    cells = bytearray(64*28*2)
    for i, (attr,) in enumerate(iter_unpack('<H',data[64:64+32*28*2])):
        offset = 2112 + (attr & 1023)*32
        tile = _mirror(data[offset:offset+32], attr)
        if len(tile) != 32 or (attr & 0x1c00) > 0x400:
            raise ValueError('Bad town map cell')
        n = patterns.setdefault(tile, len(patterns))
        pos = ((i//32)*64 + i%32)*2
        cells[pos:pos+2] = pack('<H', (n+256) | ((attr & 0x400)<<2))
    put(prefix+'CELLS', 'u32', cells)
    put(prefix+'PATTERNS', 'u32', b''.join(patterns))
    header.append(f'#define TOWN_{prefix}WORDS {len(patterns)*8}')


def export(rombytes, stage):
    stage = Path(stage)
    world = World(rombytes)
    out = bytearray()
    header = ['#pragma once']

    def put(key, ctype, payload):
        out.extend(bytes(-len(out) % 4))
        header.append(f'#define TOWN_{key} ((const {ctype} *)0x{0x660000+len(out):06x}UL)')
        out.extend(payload)

    _sheet(world, put, header, 0, '')
    pin = (
        '0000011111100000','0000112222110000','0001227777221000','0012277777722100',
        '0012771111772100','0012771221772100','0012771221772100','0012771111772100',
        '0012277777722100','0001227777221000','0000122772210000','0000012772100000',
        '0000011221100000','0000001221000000','0000000110000000','0000000000000000')
    pointer = _tiles([bytes(map(int,row)) for row in pin],0,0,2,2)
    # Four gold corners alternate between two radii. The centre stays open
    # so the player pin and the selected building are visible together.
    for d in (0,1):
        bits = [bytearray(16) for _ in range(16)]
        for j in range(16):
            for i in range(16):
                x,y = sorted((min(i,15-i)-d, min(j,15-j)-d))
                bits[j][i] = 8 if x==1 and 1<=y<=4 else 1 if 0<=x<=2 and y<=5 else 0
        pointer += _tiles(bits,0,0,2,2)
    put('PINS','u32',pointer)
    _guide(world,put,header,PLACES,'',1,888,128)
    _sheet(world,put,header,1,'TWO_')
    _guide(world,put,header,TWOSON_PLACES,'TWO_',2,768,5888)
    if len(out)>0x20000:
        raise ValueError('Town map exceeds the cartridge window')
    (stage/'townmap_data.h').write_text('\n'.join(header)+'\n',encoding='ascii')
    (stage/'townmap.bin').write_bytes(out)
    return bytes(out)
