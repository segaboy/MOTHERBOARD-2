"""Import Magicant (Flying Man & Sea of Eden / Ness's Nightmare), The Cliff That
Time Forgot (Dr. Andonuts, Apple Kid & Phase Distorter Mark II), and the Giygas
Finale & Homecoming Ending for MOTHERBOARD 2 v1.0.0.

All sprites, 18-bit paired tones, door checks, battle opcodes and dialogues
come directly from the user's US EarthBound cartridge. Pose tables and text
live inside finale.bin at FINALE_BASE (0x7fc000, cartridge 0x1dc000).
"""
from struct import pack_into, unpack_from

from actors import Actors
import cast
from dialogue import FLAGS, _dictionary, _read
import sprites
from world import World


def export(rom, stage):
    world = World(rom, cast.DAY_FLAGS | {49, 517})
    actors = Actors(rom)
    words = _dictionary(rom)
    doors = {(x, y): (tx, ty) for x, y, tx, ty in world.doors()}

    def require(offset, data):
        if rom[offset:offset+len(data)] != data:
            raise ValueError(f'Unexpected event sequence at US file offset {offset:#x}')

    for source, target in [
        ((5256, 4184), (8112, 8144)),   # Magicant -> Flying Man's House
        ((1976, 2624), (6056, 136)),    # Lost Underworld -> Cliff That Time Forgot
        ((1576, 1680), (7824, 688)),    # Onett -> Arcade
        ((1656, 1328), (8040, 616)),    # Onett -> City Hall 1F
        ((7688, 616), (7848, 872)),     # City Hall 1F -> Reception
        ((7688, 872), (7704, 232)),     # Reception -> City Hall 2F (Mayor Pirkle)
    ]:
        if doors.get(source) != target:
            raise ValueError(f'Unexpected Finale/Sharks-chapter entrance at {source}')

    # Validate Onett Sharks (432, 448, 449), Ness's Nightmare (472) and Giygas (475) opcodes.
    require(0x683e8, b'\x1f\x23' + (432).to_bytes(2, 'little'))
    require(0x683fd, b'\x1f\x23' + (448).to_bytes(2, 'little'))
    require(0x68404, b'\x1f\x23' + (449).to_bytes(2, 'little'))
    require(0x6857e, b'\x1f\x23' + (472).to_bytes(2, 'little'))
    require(0x68577, b'\x1f\x23' + (475).to_bytes(2, 'little'))

    def line(addr, flags=FLAGS, **params):
        text = _read(rom, words, addr, limit=1200, prompt_limit=32, scene=True,
                     initial_flags=flags, **params)
        if not text:
            raise ValueError(f'Empty Finale-chapter dialogue at {addr:#x}')
        return text

    def npc(ident, flags=FLAGS):
        addr, arg = unpack_from('<II', rom, 0xF8985 + 17 * ident + 9)
        return line(addr, flags, argument=arg)

    messages = [
        ('MAGICANT_HI', npc(1322)),
        ('FLYING_MAN', npc(1314)),
        ('SEA_OF_EDEN', npc(1340)),
        ('ANDONUTS_PAST', npc(1270)),
        ('APPLE_PAST', npc(1271)),
        ('SATURN_PAST', npc(1268)),
        ('SHARK_YARD', line(0xc65efc, set())),
        ('FRANK_PRE', line(0xc660a6, set())),
        ('FRANK_ROBOT', line(0xc66104, set())),
        ('FRANK_POST', line(0xc6615e, set())),
        ('FRANK_REST', line(0xc66353, set())),
        ('MAYOR_BUSY', line(0xc72dd0, set())),
        ('MAYOR_OFFER', line(0xc72af8, set())),
        ('MAYOR_KEY', line(0xc72d2f, set())),
        ('MAYOR_NO', line(0xc72ce6, set())),
        ('SHACK_LOCK', line(0xc74690, set())),
    ]

    pieces = [None]
    art = bytearray()
    used = {}

    def add_pose(who, direction, step=0):
        image = actors.walk(who, direction, step)
        box = image.getbbox()
        if box is None:
            return 0
        slot, rows = cast.original(image, box)
        ox, oy = image.info['offset']
        w, h = box[2] - box[0], box[3] - box[1]
        first = len(pieces)
        for py in range(0, h, 32):
            for px in range(0, w, 32):
                tw = (min(w - px, 32) + 7) // 8
                th = (min(h - py, 32) + 7) // 8
                tiles = cast._tiles(rows, px, py, tw, th)
                if not any(tiles):
                    continue
                key = (slot, tiles, tw, th)
                if key not in used:
                    used[key] = len(art)
                    art.extend(tiles)
                    art.extend(sprites.packed_tones(tiles, tw, th, actors.base_palettes[cast.BANKS[slot]]))
                pieces.append((used[key], ox + box[0] + px, oy + box[1] + py,
                               tw, th, slot, len(pieces) + 1))
        if len(pieces) == first:
            return 0
        pieces[-1] = (*pieces[-1][:-1], 0)
        return first

    pose_andonuts = add_pose(162, 2, 0)   # Dr. Andonuts on Cliff That Time Forgot
    pose_apple = add_pose(176, 4, 0)      # Apple Kid
    pose_distorter = add_pose(240, 4, 0)  # Phase Distorter Mark II
    pose_nightmare = add_pose(293, 4, 0)  # Ness's Nightmare statue in Sea of Eden

    data = bytearray(4 * len(messages))
    poses_off = len(data)
    data.extend(bytes(12 * len(pieces)))
    data.extend(bytes((-len(data)) % 16))
    art_off = len(data)
    data.extend(art)
    data.extend(bytes((-len(data)) % 4))

    for i in range(1, len(pieces)):
        off, x, y, w, h, slot, nxt = pieces[i]
        pack_into('>IbbBBBxH', data, poses_off + i * 12,
                  art_off + off, x, y, w, h, slot, nxt)

    seen_str = {}
    for i, (_, text) in enumerate(messages):
        if text not in seen_str:
            seen_str[text] = len(data)
            data.extend(text.encode('ascii') + b'\0')
        pack_into('>I', data, i * 4, seen_str[text])

    if len(data) > 0x4000:
        raise ValueError(f'finale.bin ({len(data)}) exceeds 16 KiB ROM bank budget')

    lines = [
        '/* Generated by finale.py. Poses and text live in FINALE_BASE (0x7fc000). */',
        '#pragma once',
        f'#define FINALE_POSES ((const CastPose *)(FINALE_BASE + {poses_off}UL))',
        f'#define FINALE_TEXT_COUNT {len(messages)}u',
        f'#define FN_POSE_ANDONUTS {pose_andonuts}u',
        f'#define FN_POSE_APPLE {pose_apple}u',
        f'#define FN_POSE_DISTORTER {pose_distorter}u',
        f'#define FN_POSE_NIGHTMARE {pose_nightmare}u',
        'enum {',
    ]
    for i, (key, _) in enumerate(messages):
        lines.append(f'    FT_{key} = {i},')
    lines.extend([
        '};',
        'static inline const char *finale_str(unsigned id) {',
        '    if (id >= FINALE_TEXT_COUNT) return (const char *)0;',
        '    const uint32_t *tab = (const uint32_t *)FINALE_BASE;',
        '    return (const char *)(FINALE_BASE + tab[id]);',
        '}',
    ])
    (stage / 'finale_data.h').write_text('\n'.join(lines) + '\n', encoding='ascii')
    (stage / 'finale.bin').write_bytes(data)
    print(f'Finale chapter bank: {len(pieces) - 1} pose pieces, {len(messages)} scripts, {len(data)} bytes')
