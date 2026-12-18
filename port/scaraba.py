"""Import Summers->Scaraba sea voyage (Kraken), Pyramid (Guardian General &
Hawk Eye), Deep Darkness (Monkey Inn & Master Barf), Tenda Village (Shyness
cure & Chief Tenda), and Dalaam Pink Cloud #6 (Thunder and Storm, Melody #6).

All sprites, 18-bit paired tones, door checks, battle opcodes and dialogues
come directly from the user's US EarthBound cartridge. Pose tables and text
live inside scaraba.bin at SCARABA_BASE (0x7f4000, cartridge 0x1d4000).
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
    people = {p.npc: p for p in actors.placements(0, 0, 8192, 10240, None)}
    doors = {(x, y): (tx, ty) for x, y, tx, ty in world.doors()}

    def require(offset, data):
        if rom[offset:offset+len(data)] != data:
            raise ValueError(f'Unexpected event sequence at US file offset {offset:#x}')

    for source, target in [
        ((1784, 4880), (5688, 2504)),   # Scaraba -> Pyramid
        ((4496, 7040), (680, 112)),     # Tenda Village -> Tenda Cave
        ((4328, 4168), (4328, 7344)),   # Dalaam -> Pink Cloud Cave
        ((2056, 5512), (3632, 6192)),   # Pink Cloud Cave -> Pink Cloud #6 Sanctuary
    ]:
        if doors.get(source) != target:
            raise ValueError(f'Unexpected Scaraba-chapter entrance at {source}')

    # Validate Kraken (467), Guardian General (468), Master Barf (469) and
    # Thunder and Storm (464) battle opcodes directly in the US ROM.
    require(0x685af, b'\x1f\x23' + (467).to_bytes(2, 'little'))
    require(0x2f9451, b'\x1f\x23' + (468).to_bytes(2, 'little'))
    require(0x68572, b'\x1f\x23' + (469).to_bytes(2, 'little'))
    require(0x6842e, b'\x1f\x23' + (464).to_bytes(2, 'little'))

    def line(addr, flags=FLAGS, **params):
        text = _read(rom, words, addr, limit=1200, prompt_limit=32, scene=True,
                     initial_flags=flags, **params)
        if not text:
            raise ValueError(f'Empty Scaraba-chapter dialogue at {addr:#x}')
        return text

    def npc(ident, flags=FLAGS):
        addr, arg = unpack_from('<II', rom, 0xF8985 + 17 * ident + 9)
        return line(addr, flags, argument=arg)

    messages = [
        ('SAILOR_ASK', npc(1063)),
        ('SCARABA_LOCAL', npc(1145)),
        ('PYRAMID_CASKET', npc(1193)),
        ('DARKNESS_GUIDE', npc(1238)),
        ('MONKEY_INN', npc(1228)),
        ('TENDA_SHY', npc(1252)),
        ('TENDA_SPRING', npc(1267)),
        ('THUNDER_PRE', npc(1118)),
        ('PINK_SANCTUARY', line(0xC7C32C)),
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

    def ow_sprite(group_id):
        ptr = world._pointer(0x10c60d + group_id * 8)
        eid = world._word(ptr + 1)
        return world._word(0x159589 + 94 * eid + 30)

    barf_pose = add_pose(ow_sprite(469), 2, 0)  # Master Barf (spr=328) facing east
    cardinal_actors = (
        ow_sprite(444),  # 0: Lethal Asp Hieroglyph (320)
        ow_sprite(154),  # 1: Hostile Elder Oak (297)
    )
    actor_poses = []
    for who in cardinal_actors:
        for d in (0, 2, 4, 6):
            for s in range(2):
                actor_poses.append(add_pose(who, d, s))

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

    if len(data) > 0x8000:
        raise ValueError(f'scaraba.bin ({len(data)}) exceeds 32 KiB ROM bank budget')

    lines = [
        '/* Generated by scaraba.py. Poses and text live in SCARABA_BASE (0x7f4000). */',
        '#pragma once',
        f'#define SCARABA_POSES ((const CastPose *)(SCARABA_BASE + {poses_off}UL))',
        f'#define SCARABA_TEXT_COUNT {len(messages)}u',
        f'#define GENERAL_X {people[1180].x}',
        f'#define GENERAL_Y {people[1180].y}',
        f'#define THUNDER_X {people[1118].x}',
        f'#define THUNDER_Y {people[1118].y}',
        f'#define SC_POSE_BARF {barf_pose}u',
        'static const uint16_t scaraba_actor_poses[' + str(len(actor_poses)) + '] = {' + ','.join(map(str, actor_poses)) + '};',
        'enum {',
    ]
    for i, (key, _) in enumerate(messages):
        lines.append(f'    SC_{key} = {i},')
    lines.extend([
        '};',
        'static inline const char *scaraba_str(unsigned id) {',
        '    if (id >= SCARABA_TEXT_COUNT) return (const char *)0;',
        '    const uint32_t *tab = (const uint32_t *)SCARABA_BASE;',
        '    return (const char *)(SCARABA_BASE + tab[id]);',
        '}',
    ])
    (stage / 'scaraba_data.h').write_text('\n'.join(lines) + '\n', encoding='ascii')
    (stage / 'scaraba.bin').write_bytes(data)
    print(f'Scaraba chapter bank: {len(pieces) - 1} pose pieces, {len(messages)} scripts, {len(data)} bytes')
