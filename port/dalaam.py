"""Import Winters, Rainy Circle #4, Summers, Dalaam, Poo and Magnet Hill #5.

All sprites, 18-bit paired tones, door checks, battle opcodes and dialogues
come directly from the user's US EarthBound cartridge. Pose tables and text
live inside dalaam.bin at DALAAM_BASE (0x6e8000, cartridge 0x0c8000).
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
        ((320, 4880), (8136, 2888)),    # Winters -> Dr. Andonuts' Lab
        ((424, 4256), (4920, 224)),     # Winters -> Rainy Circle Cave
        ((5136, 160), (208, 3848)),     # Behind Shrooom! -> Rainy Circle #4
        ((4552, 3528), (8136, 8328)),   # Dalaam -> Dalaam Palace
        ((3944, 4104), (3552, 3104)),   # Fourside -> Sewers
        ((3544, 3096), (3952, 4096)),   # Sewers -> Magnet Hill #5 courtyard
    ]:
        if doors.get(source) != target:
            raise ValueError(f'Unexpected Dalaam-chapter entrance at {source}')

    # Validate Shrooom! (465), Plague Rat of Doom (463) and Poo join (1f 11 04).
    require(0x68417, b'\x18\x04\x1f\x23' + (465).to_bytes(2, 'little') + b'\x02')
    require(0x68425, b'\x18\x04\x1f\x23' + (463).to_bytes(2, 'little') + b'\x02')
    require(0x923d3, bytes.fromhex('1f 11 04'))

    def line(addr, flags=FLAGS, **params):
        text = _read(rom, words, addr, limit=1200, prompt_limit=32, scene=True,
                     initial_flags=flags, **params)
        if not text:
            raise ValueError(f'Empty Dalaam-chapter dialogue at {addr:#x}')
        return text

    def npc(ident, flags=FLAGS):
        addr, arg = unpack_from('<II', rom, 0xF8985 + 17 * ident + 9)
        return line(addr, flags, argument=arg)

    messages = [
        ('REVITALIZER', npc(622)),
        ('ANDONUTS_LAB', npc(615)),
        ('SHROOOM_PRE', npc(676)),
        ('RAINY_SANCTUARY', line(0xC7C0C2)),
        ('SUMMERS_HI', npc(1057)),
        ('MAGIC_CAKE', line(0xC8B1E6)),
        ('MU_SIGN', npc(1112)),
        ('MU_DONE', line(0xC92956)),
        ('DALAAM_MASTER', npc(1089)),
        ('POO_JOIN', line(0xC923AA)),
        ('RAT_PRE', npc(995)),
        ('MAGNET_SANCTUARY', line(0xC7C25A)),
        ('SAILOR_SCARABA', npc(1063)),
    ]

    pieces = [None]
    art = bytearray()
    used = {}

    def add_pose(who, direction, step=0, hero=False):
        image = actors.walk(who, direction, step)
        box = (0, 8, 16, 32) if hero else image.getbbox()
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

    # Poo 8-direction walk (16 poses) for the complete 4-hero conga line!
    poo_poses = [add_pose(4, d, s, hero=True) for d in range(8) for s in range(2)]
    cake_lady_pose = add_pose(114, 4, 0)
    cardinal_actors = (
        ow_sprite(330),  # 0: Lesser Mook (306)
        ow_sprite(344),  # 1: Starman (303)
        ow_sprite(162),  # 2: Even Slimier Little Pile (315)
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
        raise ValueError(f'dalaam.bin ({len(data)}) exceeds 32 KiB ROM bank budget')

    lines = [
        '/* Generated by dalaam.py. Poses and text live in DALAAM_BASE (0x6e8000). */',
        '#pragma once',
        f'#define DALAAM_POSES ((const CastPose *)(DALAAM_BASE + {poses_off}UL))',
        f'#define DALAAM_TEXT_COUNT {len(messages)}u',
        f'#define SHROOOM_X {people[676].x}',
        f'#define SHROOOM_Y {people[676].y}',
        f'#define POO_THRONE_X {people[1092].x}',
        f'#define POO_THRONE_Y {people[1092].y}',
        f'#define RAT_X {people[995].x}',
        f'#define RAT_Y {people[995].y}',
        f'#define MAGNET_X {people[987].x}',
        f'#define MAGNET_Y {people[987].y}',
        f'#define DL_POSE_CAKE {cake_lady_pose}u',
        'static const uint16_t dalaam_poo_poses[16] = {' + ','.join(map(str, poo_poses)) + '};',
        'static const uint16_t dalaam_actor_poses[' + str(len(actor_poses)) + '] = {' + ','.join(map(str, actor_poses)) + '};',
        'enum {',
    ]
    for i, (key, _) in enumerate(messages):
        lines.append(f'    DT_{key} = {i},')
    lines.extend([
        '};',
        'static inline const char *dalaam_str(unsigned id) {',
        '    if (id >= DALAAM_TEXT_COUNT) return (const char *)0;',
        '    const uint32_t *tab = (const uint32_t *)DALAAM_BASE;',
        '    return (const char *)(DALAAM_BASE + tab[id]);',
        '}',
    ])
    (stage / 'dalaam_data.h').write_text('\n'.join(lines) + '\n', encoding='ascii')
    (stage / 'dalaam.bin').write_bytes(data)
    print(f'Dalaam chapter bank: {len(pieces) - 1} pose pieces, {len(messages)} scripts, {len(data)} bytes')
