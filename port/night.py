"""Build the first-night Onett actor bank for the 68000.

Based on the US sprite and NPC tables imported in actors.py. Day and night
share the same packed CastPose / CastNPC ABI. Night also includes dormant
actors, party walk animations and the photographer's scripted poses.
"""

from pathlib import Path
from struct import pack_into, unpack_from
from tempfile import TemporaryDirectory
import re

import cast
from actors import Actors


# Opening state after waking up. Daybreak (422), lamps (517), and the
# switches that move Tracy from her bedroom to the hall (530/473) are off.
FIRST_FLAGS = frozenset({11, 375, 476, 533, 749})
# 14 Mom at home, 17/19 Pokey, 18 awake King, 22 knocking, 25 Tracy, 26/27 sleeping Ness,
# 44 Aloysius, 45 Lardna, 46 grounded Buzz Buzz, 124 seated Picky,
# 148 Mom on the doorstep. The guest selects the phase.
OPTIONAL = frozenset({14, 17, 18, 19, 22, 25, 26, 27, 44, 45, 46, 124, 148})
ENEMY_GROUPS = (330, 282, 283, 303)  # dog, crow, snake, Starman


def _select(p):
    if not (p.tileset == 1 or 14 <= p.npc <= 32 or 44 <= p.npc <= 57 or p.npc == 1412):
        return False
    return (p.npc in OPTIONAL or p.appearance == 0 or
            (p.flag in FIRST_FLAGS) == (p.appearance == 2))


def _read_macro(header, symbol):
    match = re.search(r'^#define CAST_' + symbol + r' .*?(\d+)(?:u|UL)\)*$',
                      header, re.MULTILINE)
    if not match:
        raise ValueError(f"Unexpected cast header for {symbol}")
    return int(match.group(1))


def _expand(actors, blob, header):
    """Add follower poses without changing the public palette or cell layout."""
    pose_start = _read_macro(header, 'POSES')
    npc_start = _read_macro(header, 'NPCS')
    tile_start = _read_macro(header, 'TILE_OFFSET')
    count = _read_macro(header, 'POSE_COUNT')
    npc_count = _read_macro(header, 'NPC_COUNT')
    macros = []
    ids = {}
    for i in range(npc_count):
        npc, pose = unpack_from('>HH', blob, npc_start + i * 20 + 4)
        ids[npc] = (i, pose)
    required = OPTIONAL | {15, 16, 21, 30, 47, 161, 187, 188, 198, 1412}
    if not required <= ids.keys():
        raise ValueError(f"Missing first-night placements: {required - ids.keys()}")
    for npc in sorted(ids):
        i, pose = ids[npc]
        macros.append(f'#define NIGHT_POSE_{npc} {pose}u')
        macros.append(f'#define NIGHT_NPC_{npc} (NIGHT_NPCS + {i}u)')
    optional = ' || '.join(f'((id)=={i}u)' for i in sorted(OPTIONAL))
    macros.append(f'#define NIGHT_OPTIONAL(id) ({optional})')
    art = bytearray(blob[tile_start:])
    poses = [None]
    starts = {}
    for i in range(1, count):
        old, x, y, w, h, slot, link = unpack_from('>IbbBBBxH', blob, pose_start + i * 12)
        pos = old - tile_start
        poses.append((pos, x, y, w, h, slot, link))
        starts[bytes(art[pos:pos + 32*w*h]),slot,w,h] = pos

    def append(frame):
        l, t, r, b = frame.getbbox()
        x, y = frame.info['offset']
        w, h = (r - l + 7) // 8, (b - t + 7) // 8
        if not (1 <= w <= 4 and 1 <= h <= 4):
            raise ValueError("Follower does not fit one SAT entry")
        slot, rows = cast.original(frame, (l, t, r, b))
        pixels = cast._tiles(rows, 0, 0, w, h)
        key = (pixels,slot,w,h)
        if key not in starts:
            starts[key] = len(art)
            art.extend(pixels)
        poses.append((starts[key], x+l, y+t, w, h, slot, 0))
        return len(poses)-1

    # Use the placement's own group for the parents and the insect. The same
    # two Buzz Buzz frames supply the wing beats while the guest moves him.
    def placed_sprite(npc):
        return unpack_from('>H', blob, npc_start + ids[npc][0] * 20 + 8)[0]

    for name, sprite in (('KING', 40), ('POKEY', 44), ('PICKY', 45),
                         ('ALOYSIUS', placed_sprite(44)), ('LARDNA', placed_sprite(45)),
                         ('BUZZ', placed_sprite(46)), ('PHOTO', 143)):
        first = len(poses)
        for direction in range(8):
            for step in range(2):
                append(actors.walk(sprite, direction, step))
        macros.append(f'#define NIGHT_{name}(dir,step) ({first}u + (((dir)&7u)<<1) + ((step)&1u))')
    # The photo event calls groups 143 and 344 at C7AB53 and C7AB67,
    # then switches Ness to group 14 at C7AC2D. These extra tiles use
    # the daytime cast's palette indices, including the camera prop.
    for name, sprite in (('SHADOW', 344), ('PEACE', 14), ('CAMERA', 449)):
        pose = append(actors.walk(sprite, 4))
        macros.append(f'#define NIGHT_{name} {pose}u')
    sleep_alt = append(actors.walk(378, 4, 1))
    macros.extend(('#define NIGHT_SLEEP NIGHT_POSE_26', '#define NIGHT_ZZZ NIGHT_POSE_27',
                   f'#define NIGHT_SLEEP_ALT {sleep_alt}u',
                   '#define NIGHT_BREATHE(step) (((step)&1u) ? NIGHT_SLEEP_ALT : NIGHT_SLEEP)'))
    first = len(poses)
    for sprite in ENEMY_GROUPS:
        # Four-direction groups use the same diagonal fallback as Phase Distorter.
        # Repeated poses share graphics bytes and keep constant-time indexing.
        for direction in range(8):
            for step in range(2):
                append(actors.walk(sprite, direction, step))
    macros.extend(('/* 0 dog, 1 crow, 2 snake, 3 Starman. */',
                   f'#define NIGHT_ENEMY(id,dir,step) ({first}u + (((id)&3u)<<4) + (((dir)&7u)<<1) + ((step)&1u))'))

    result = bytearray(blob[:pose_start])
    result.extend(bytes(len(poses)*12))
    result.extend(bytes((-len(result)) % 32))
    for i, row in enumerate(poses[1:], 1):
        pack_into('>IbbBBBxH', result, pose_start + i*12, len(result) + row[0], *row[1:])
    new_tile_start = len(result)
    result.extend(art)
    if len(result) >= 65536:
        raise ValueError("Night cast must fit below 64 KiB")
    header = header.replace('Generated by cast.py', 'Generated by night.py')
    header = header.replace('CAST_', 'NIGHT_').replace('0x9b0000UL', '0x9e0000UL')
    header = header.replace(f'NIGHT_SIZE {len(blob)}UL', f'NIGHT_SIZE {len(result)}UL')
    header = header.replace(f'NIGHT_POSE_COUNT {count}u', f'NIGHT_POSE_COUNT {len(poses)}u')
    header = header.replace(f'NIGHT_TILE_OFFSET {tile_start}UL', f'NIGHT_TILE_OFFSET {new_tile_start}UL')
    first, last = header.index('typedef struct'), header.index('/* For cell i=')
    header = (header[:first] + '#ifndef PHASE_FIELD_CAST_H\n' + header[first:last] +
              '#endif\n' + header[last:])
    header = header.rstrip().removesuffix('#endif') + '\n'.join(macros) + '\n#endif\n'
    return bytes(result), header


def export(rombytes, header_path):
    """Write night.h and return big-endian guest data for NIGHT_BASE."""
    with TemporaryDirectory(dir=Path(header_path).parent) as stage:
        temp_header = Path(stage) / 'cast.h'
        data = cast.export(rombytes, temp_header, FIRST_FLAGS, placement_filter=_select)
        header = temp_header.read_text(encoding='ascii')
    data, header = _expand(Actors(rombytes), data, header)
    Path(header_path).write_text(header, encoding='ascii')
    return data
