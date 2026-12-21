"""Build the big-endian Genesis/PCE field cartridge from a user's US ROM.

The 68000 can index every sector, tile, palette and collision pattern in place.
The 32 KiB stride makes switching tilesets a shift. Original graphics 0..511
remain in their original slots. The second half holds reflected versions
for VDC hardware without flips and a dictionary of foreground silhouettes.
No intermediate field images or per-camera baked screens are required.
"""
from struct import pack
from world import World, LANDINGS, decompress

_REVERSE = bytes(int(f'{i:08b}'[::-1], 2) for i in range(256))
# Each 32 KiB bank is loaded at byte 0x2000 in VDC RAM. Keep the last
# 3 KiB for the paired mixer's 1024 tile IDs and 256 eight-row masks.
_MASK_IDS = 0x7400
_MASK_ROWS = 0x7800

# Each little fan of blades occupies two 8px cells. Identify it by
# tileset and graphic, never by the color of the ground underneath it.
_TUFTS = {1: (420, 421), 2: (291, 307), 3: (9, 10),
          5: (488, 489), 6: (429, 430)}
_GRASS_SLOT = 800
_PHASES = 32


def _words(vals):
    vals = list(vals)
    return pack('>' + str(len(vals)) + 'H', *vals)


def _mirror(tile, flags):
    if flags & 0x4000:
        tile = tile.translate(_REVERSE)
    if flags & 0x8000:
        tile = b''.join(tile[p:p+2] for p in (14,12,10,8,6,4,2,0,30,28,26,24,22,20,18,16))
    return tile


def _bend(pair, lean):
    """Move one 16px-wide fan in its own four bitplanes, rooted on row 7."""
    # The shortest blades only flex at their tips. Even the strongest
    # gust stays within the original footprint. Fill edges with pen 8.
    offsets = ((0, 0, 0), (1, 0, 0), (2, 1, 0), (3, 2, 1))[abs(lean)]
    out = bytearray(pair)
    for y, shift in enumerate(offsets, 3):
        for plane in (0, 1, 16, 17):
            i = 2*y + plane
            row = (pair[i] << 8) | pair[i+32]
            bg = 0xffff if plane == 17 else 0
            ink = row ^ bg
            moved = ink >> shift if lean > 0 else ink << shift
            if moved > 0xffff or moved.bit_count() != ink.bit_count():
                raise ValueError('Grass blade extends past tile pair')
            out[i], out[i+32] = divmod(moved ^ bg, 256)
    return bytes(out)


def _grass(bank, last, pair):
    start = _GRASS_SLOT * 32
    end = start + _PHASES * 128
    if last > _GRASS_SLOT or end > _MASK_IDS:
        raise ValueError('Grass overlaps reflected tiles or foreground masks')
    if any(bank[_MASK_IDS+i] for i in pair):
        raise ValueError('Cannot animate a foreground silhouette as grass')
    normal = b''.join(bank[i*32:i*32+32] for i in pair)
    flipped = _mirror(normal[32:], 0x4000) + _mirror(normal[:32], 0x4000)
    # Mirror before bending so reflected clumps feel the same wind.
    poses = [_bend(normal, n) + _bend(flipped, n) for n in range(-3, 4)]
    bank[start:end] = poses[3] * _PHASES
    return b''.join(poses)


def _pce(rgb):
    r, g, b = rgb
    return (g >> 5) << 6 | (r >> 5) << 3 | (b >> 5)


def _foreground(raw, variants, bank):
    """Collapse the second US field plane to one bit per visible pixel."""
    # The ordinary map descriptor selects both layers. Its first 384
    # graphics have a second 4bpp tile starting 512 slots later. Pen 0
    # lets the sprite show through. Mirror both layers exactly alike.
    masks = {bytes(8): 0}
    for key, baked in enumerate(variants):
        graphic = key & 511
        # Slot zero is a real base tile and also denotes an unused variant.
        if (key and not baked) or graphic >= 384:
            continue
        src = (512 + graphic) * 32
        tile = _mirror(raw[src:src+32], (key & 1536) << 5)
        rows = bytes(tile[y] | tile[y+1] | tile[y+16] | tile[y+17]
                     for y in range(0, 16, 2))
        index = masks.setdefault(rows, len(masks))
        if index >= 256:
            raise ValueError('Out of foreground mask slots')
        bank[_MASK_IDS + baked] = index
    bank[_MASK_ROWS:_MASK_ROWS + len(masks)*8] = b''.join(masks)


def build(rom, flags=(19, 304, 375, 422, 469, 530, 531)):
    """Return (cartridge bytes, generated C99 header source)."""
    world = World(rom, flags)
    rom = world.rom
    blob = bytearray()
    header = [_PREAMBLE]

    def put(name, data, ctype='uint8_t'):
        blob.extend(bytes((-len(blob)) & 3))
        header.append(f'#define ATLAS_{name}_OFF 0x{len(blob):06x}UL')
        header.append(f'#define ATLAS_{name} ((const {ctype} *)(ATLAS_BASE + ATLAS_{name}_OFF))')
        blob.extend(data)

    mapping = [world._word(0x2F101B + group*2) for group in range(32)]
    art = bytearray(20 * 32768)
    descriptors = bytearray(20 * 32768)
    selector = bytearray(20 * 2048)
    flips = bytearray(20 * 4096)
    grass = bytearray()
    tufts = [0] * (20 * 3)
    pattern_off = {}
    for sid in range(20):
        group = mapping.index(sid)
        blocks = world._load(group)[1]
        raw = decompress(rom, world._pointer(0x2F105B + sid*4), 0x7001)
        bank = sid * 32768
        art[bank:bank + 16384] = raw[:16384]
        variants = list(range(512)) + [0]*1536
        last = 512
        for index, (tiles, flags) in enumerate(blocks):
            at = bank + index*32
            descriptors[at:at+32] = _words(tiles)
            at = sid*2048 + index*2
            selector[at:at+2] = pack('>H', pattern_off.setdefault(flags, 16*len(pattern_off)))
            for tile in tiles:
                graphic = tile & 1023
                if graphic >= 512:
                    raise ValueError('A field descriptor needs the reserved flip bank')
                key = graphic | ((tile >> 5) & 1536)
                if key < 512 or variants[key]:
                    continue
                if last >= _MASK_IDS // 32:
                    raise ValueError('Out of preflipped tile space')
                variants[key] = last
                src = graphic*32
                at = bank + last*32
                art[at:at+32] = _mirror(raw[src:src+32], tile)
                last += 1
        tileset = memoryview(art)[bank:bank+32768]
        _foreground(raw, variants, tileset)
        if sid in _TUFTS:
            tufts[sid*3:sid*3+3] = (*_TUFTS[sid], len(grass))
            grass.extend(_grass(tileset, last, _TUFTS[sid]))
        flips[sid*4096:(sid+1)*4096] = _words(variants)
    put('ART', art)
    put('BLOCKS', descriptors, 'uint16_t')
    put('COLLISION_OFFSETS', selector, 'uint16_t')
    put('COLLISIONS', b''.join(pattern_off))
    put('FLIPS', flips, 'uint16_t')
    put('MAP', _words(world.block_id(x, y) for y in range(320) for x in range(256)), 'uint16_t')
    put('GROUPS', bytes(mapping))
    put('SECTORS', rom[0x17A800:0x17B200])
    palettes = bytearray()
    for group in range(32):
        start = world._pointer(0x2F10FB + group * 4)
        end = world._pointer(0x2F10FB + group * 4 + 4) if group < 31 else 0x1AFAA7
        for v in range(8):
            # Keep the map and the actor tint on the same static event flags.
            # Flag 422 selects Onett's daytime scenery.
            if start + 192*v < end:
                colors = world.palette(group, v)
                palettes.extend(_words(_pce(c) for c in colors))
            else:
                palettes.extend(bytes(192))
    put('PALETTES', palettes, 'uint16_t')
    cells = [[] for _ in range(1280)]
    for link in world.doors():
        x, y, tx, ty = link
        cells[(y >> 8)*32 + (x >> 8)].append(pack('>4H', x, y, tx, ty))
    offsets = [0]
    for cell in cells:
        offsets.append(offsets[-1] + len(cell))
    put('DOOR_INDEX', _words(offsets), 'uint16_t')
    put('DOORS', b''.join(data for cell in cells for data in cell), 'AtlasDoor')
    header.append(f'#define ATLAS_DOOR_COUNT {offsets[-1]}u')
    put('LANDINGS', b''.join(pack('>HH', *xy) for xy in LANDINGS.values()), 'AtlasLanding')
    header.append(f'#define ATLAS_LANDING_COUNT {len(LANDINGS)}u')
    for i, key in enumerate(LANDINGS):
        header.append(f'#define LAND_{key.upper().replace(" ", "_")} {i}u')
    header.append(f'#define ATLAS_GRASS_SLOT {_GRASS_SLOT}u')
    header.append(f'#define ATLAS_GRASS_PHASES {_PHASES}u')
    put('TUFTS', _words(tufts), 'uint16_t')
    put('GRASS', grass)
    blob.extend(bytes((-len(blob)) & 15))
    header.append(f'#define ATLAS_BYTES 0x{len(blob):06x}UL')
    header.append(_FUNCTIONS)
    if len(blob) > 0x1a0000:
        raise ValueError('Atlas overlaps field cast data')
    return bytes(blob), '\n'.join(header)


_PREAMBLE = """/* Generated by atlas.py. All coordinates are world pixels.
 * This layout is for the 68000 bus. Every multi-byte field is big endian.
 * A group selects a tileset and a palette bank. Groups may share a tileset.
 * Landings use the field locations from Phase Distorter's debug picker. */
#ifndef PHASE_ATLAS_H
#define PHASE_ATLAS_H
#include <stdint.h>
#ifndef ATLAS_BASE
#define ATLAS_BASE 0x800000UL
#endif
typedef struct { uint16_t x, y, tx, ty; } AtlasDoor;
typedef struct { uint16_t x, y; } AtlasLanding;
"""

_FUNCTIONS = """
static inline int atlas_inside(int x, int y) {
    return (unsigned)x < 8192u && (unsigned)y < 10240u;
}
static inline unsigned atlas_sector(int x, int y) {
    if (!atlas_inside(x, y)) return 255u;
    return ATLAS_SECTORS[((y >> 7) << 5) | (x >> 8)];
}
static inline unsigned atlas_group(int x, int y) {
    return atlas_inside(x,y) ? atlas_sector(x,y) >> 3 : 255u;
}
static inline unsigned atlas_variant(int x, int y) {
    return atlas_inside(x,y) ? atlas_sector(x,y) & 7u : 0u;
}
static inline unsigned atlas_tileset(unsigned group) {
    return ATLAS_GROUPS[group & 31u];
}
/* Input must be on the map. Select the 4x4 block's local 8px cell. */
static inline unsigned atlas_cell(int x, int y) {
    return ((y >> 1) & 12) | ((x >> 3) & 3);
}
static inline unsigned atlas_block_id(int x, int y) {
    return ATLAS_MAP[((uint32_t)(y >> 5) << 8) | (unsigned)(x >> 5)];
}
static inline const uint16_t *atlas_block(int x, int y) {
    if (!atlas_inside(x,y)) return ATLAS_BLOCKS;
    return ATLAS_BLOCKS + ((uint32_t)atlas_tileset(atlas_group(x,y)) << 14)
                        + (atlas_block_id(x,y) << 4);
}
/* Tile format: YXPP PPGG GGGG GGGG with bit 13 = priority and
 * bits 12..10 = palette 2..7. Keep bits 15 and 14 for atlas_baked. */
static inline unsigned atlas_tile(int x, int y) {
    return atlas_inside(x,y) ? atlas_block(x,y)[atlas_cell(x,y)] : 0u;
}
static inline unsigned atlas_collision(int x, int y) {
    if (!atlas_inside(x,y)) return 0xc0u;
    unsigned index = (atlas_tileset(atlas_group(x,y)) << 10) + atlas_block_id(x,y);
    return ATLAS_COLLISIONS[ATLAS_COLLISION_OFFSETS[index] + atlas_cell(x,y)];
}
/* Raw 8x8 planar tiles. For VDC, swap each adjacent byte on 68000 stores
 * when the low bitplane belongs in the low VDC byte. */
static inline const uint8_t *atlas_art(unsigned group, unsigned graphic) {
    return ATLAS_ART + ((uint32_t)atlas_tileset(group) << 15)
                     + ((uint32_t)(graphic & 1023u) << 5);
}
static inline unsigned atlas_baked(unsigned group, unsigned tile) {
    uint32_t key = (tile & 511u) | ((tile >> 5) & 1536u);
    return ATLAS_FLIPS[((uint32_t)atlas_tileset(group) << 11) + key];
}
/* 96 PCE GGGRRRBBB words for scenery palettes 2 through 7. */
static inline const uint16_t *atlas_palette(unsigned group, unsigned variant) {
    return ATLAS_PALETTES + ((group & 31u) * 8u + (variant & 7u)) * 96u;
}
/* Match a normal door touching this pixel, ignoring event permissions. */
static inline const AtlasDoor *atlas_door(int x, int y) {
    if (!atlas_inside(x,y)) return (const AtlasDoor *)0;
    unsigned sector = ((y >> 8) << 5) | (x >> 8);
    unsigned end = ATLAS_DOOR_INDEX[sector + 1];
    for (unsigned n = ATLAS_DOOR_INDEX[sector]; n < end; ++n) {
        const AtlasDoor *d = ATLAS_DOORS + n;
        if (d->x == (x & ~7) && d->y == (y & ~7)) return d;
    }
    return (const AtlasDoor *)0;
}
#endif
"""
