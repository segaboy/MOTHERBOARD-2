"""Pack US Phase Distorter field actors for the Genesis sprite attribute table.

All sprite art and placement records come from the user's own game. See actors.py
for source credits. The guest retrieves these data by physical address, never by
a host filesystem call. The auto-generated header contains only offsets and types.
"""

from pathlib import Path
from struct import pack, pack_into

from actors import Actors


# A static daybreak snapshot. Flags show family downstairs, remove the crowd at
# the meteor and uncover the windows. This is a selection, not story execution.
DAY_FLAGS = frozenset({19, 304, 375, 422, 469, 530, 531})


# Slots 0..2 are paired CRAM and VCE colors. Plane A uses CRAM bank 3.
# The four other sprite rows use both halves of the VCE sprite palette.
# 5 and 6 only differ in the transparent entry.
BANKS = (5,7,4,None,0,1,2,3)
SLOTS = (4,5,6,7,2,0,0,1)


def original(image,box):
    pens = image.info['pens'].crop(box)
    buf = pens.tobytes()
    return SLOTS[image.info['palette_id']], [buf[i:i+pens.width]
                                           for i in range(0,len(buf),pens.width)]


def _tiles(rows, left, top, w, h):
    """Genesis SAT tiles use column-major order and the left pixel in bits 7..4."""
    result = bytearray()
    for tx in range(left, left + w * 8, 8):
        for ty in range(top, top + h * 8, 8):
            for y in range(ty, ty + 8):
                line = rows[y][tx:tx+8] if y < len(rows) else b''
                line = line.ljust(8, b'\0')
                result.extend((line[i] << 4) | line[i+1] for i in range(0, 8, 2))
    return bytes(result)


def export(rombytes, header_path, flags=DAY_FLAGS, *, placement_filter=None):
    """Write a C99 index header, and return the relocatable big-endian guest bank."""
    a = Actors(rombytes)
    pieces = [None]  # Zero terminates a linked chain of sprite pieces.
    art = bytearray()
    tile_starts = {}
    pose_ids = {}

    def add(sprite, direction, step=0, hero=False, area_key=None):
        key = (sprite, direction, step, area_key)
        if key in pose_ids:
            return pose_ids[key]
        frame = a.walk(sprite, direction, step)
        box = frame.getbbox()
        if box is None:
            pose_ids[key] = 0
            return 0
        # A fixed footprint avoids changing the relative anchor between steps.
        if hero:
            box = (0, 8, 16, 32)
        ox, oy = frame.info['offset']
        slot, rows = original(frame,box)
        first = len(pieces)
        w, h = box[2] - box[0], box[3] - box[1]
        for y in range(0, h, 32):
            for x in range(0, w, 32):
                tw = (min(w-x, 32) + 7) // 8
                th = (min(h-y, 32) + 7) // 8
                data = _tiles(rows, x, y, tw, th)
                if not any(data):
                    continue
                key_tile = (data,slot,tw,th)
                if key_tile not in tile_starts:
                    tile_starts[key_tile] = len(art)
                    art.extend(data)
                pieces.append((tile_starts[key_tile], ox + box[0] + x, oy + box[1] + y,
                               tw, th, slot, len(pieces) + 1))
        pieces[-1] = (*pieces[-1][:-1], 0)
        pose_ids[key] = first
        return first

    for group in (a.ness, 437):
        for direction in range(8):
            for step in range(2):
                index = add(group, direction, step, hero=True)
                expected = 1 + (16 if group == 437 else 0) + 2 * direction + step
                if index != expected or pieces[index][3:5] != (2, 3):
                    raise ValueError("Unexpected party member geometry")

    # Build row-major cell offsets once. The 68000 reads only intersecting cells.
    records, cells = [], []
    for cy in range(40):
        for cx in range(32):
            cells.append(len(records))
            # An event-specific selection may include initially hidden actors.
            # Area palette resolution still uses the supplied snapshot flags.
            visible = None if placement_filter is not None else flags
            for p in a.placements(cx << 8, cy << 8, 256, 256, visible):
                if placement_filter is not None and not placement_filter(p):
                    continue
                # Only palette 4 can actually select a different palette table
                # by sector. Preserve global party colors for the other groups.
                area_key = None
                if ((a.rom[a.groups[p.sprite] + 3] >> 1) & 7) == 4:
                    area_key = a.rom[0x17a800 + (p.y >> 7) * 32 + cx]
                    a.set_area(p.x, p.y, flags)
                pose = add(p.sprite, p.direction, area_key=area_key)
                if area_key is not None:
                    a.reset_palette()
                if pose:
                    records.append((p.x, p.y, p.npc, pose, p.sprite, p.kind,
                                    p.tileset, p.text, p.argument))
    cells.append(len(records))
    data = bytearray()
    cell_offset = len(data)
    data.extend(pack('>1281H', *cells))
    data.extend(bytes((-len(data)) % 4))
    npc_offset = len(data)
    for row in records:
        data.extend(pack('>5H2B2I', *row))
    pose_offset = len(data)
    data.extend(bytes(len(pieces) * 12))
    data.extend(bytes((-len(data)) % 32))
    tile_offset = len(data)
    for i, row in enumerate(pieces[1:], 1):
        start, x, y, w, h, slot, link = row
        pack_into('>IbbBBBxH', data, pose_offset + i * 12,
                  tile_offset + start, x, y, w, h, slot, link)
    data.extend(art)
    if len(data) > 0x24000:
        raise ValueError("Cast exceeds the 144 KiB guest allocation")
    # Linked poses are packed top to bottom. The first piece gives the
    # highest visible row relative to the NPC's ground anchor.
    npc_rise = max((-pieces[row[3]][2] for row in records), default=0)
    header = f"""/* Generated by cast.py. Physical guest data are big-endian. */
#ifndef PHASE_FIELD_CAST_H
#define PHASE_FIELD_CAST_H
#include <stdint.h>
#ifndef CAST_BASE
#define CAST_BASE 0x9b0000UL
#endif
#define CAST_SIZE {len(data)}UL
#define CAST_NPC_COUNT {len(records)}u
#define CAST_POSE_COUNT {len(pieces)}u
#define CAST_NPC_RISE {npc_rise}
#define CAST_TILE_OFFSET {tile_offset}UL
typedef struct {{
    uint32_t offset; /* tile data = CAST_BASE + offset, 32 * w * h bytes */
    int8_t x, y;     /* add to anchor, including all linked pieces */
    uint8_t w, h, pal, reserved;
    uint16_t next;   /* 0 ends this pose, otherwise another CAST_POSES index */
}} CastPose;
typedef struct {{
    uint16_t x, y, npc, pose, sprite;
    uint8_t kind, area; /* 1 person, 2 gift, 3 object; area = sector >> 3 */
    uint32_t text, argument; /* SNES Talk/Check address, item or second address */
}} CastNPC;
typedef CastNPC CastNpc;
typedef char CastPoseSizeCheck[sizeof(CastPose) == 12 ? 1 : -1];
typedef char CastNPCSizeCheck[sizeof(CastNPC) == 20 ? 1 : -1];
/* For cell i=(y>>8)*32+(x>>8), read [CAST_CELLS[i], CAST_CELLS[i+1]). */
#define CAST_CELLS ((const uint16_t *)(CAST_BASE + {cell_offset}UL))
#define CAST_NPCS ((const CastNPC *)(CAST_BASE + {npc_offset}UL))
#define CAST_POSES ((const CastPose *)(CAST_BASE + {pose_offset}UL))
/* Clockwise directions from north, two steps per direction. */
#define CAST_HERO(pjs,dir,step) (1u + ((pjs) ? 16u : 0u) + (((dir)&7u)<<1) + ((step)&1u))
#endif
"""
    Path(header_path).write_text(header, encoding='ascii')
    return bytes(data)
