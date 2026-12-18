"""Import Dusty Dunes Desert, Fourside, Dept. Store, Moonside and Monotoli Tower.

All sprites, 18-bit paired tones, door checks, battle opcodes and dialogues
come directly from the user's US EarthBound cartridge. Pose tables and text
live inside fourside.bin at FOURSIDE_BASE (0x6e0000, cartridge 0x0c0000).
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
        ((3664, 9632), (8136, 6864)),   # Dusty Dunes -> Gold Mine
        ((8144, 6864), (3680, 9632)),   # Gold Mine -> Dusty Dunes
        ((3000, 4592), (5096, 5544)),   # Fourside -> Topolla Theater
        ((4696, 5464), (4584, 4968)),   # Topolla lobby -> Miss Fake office
        ((3608, 4280), (5304, 6840)),   # Fourside -> Department Store
        ((4368, 6240), (6120, 5096)),   # Dept. Store -> Top-floor office
        ((2592, 3856), (5432, 6600)),   # Fourside -> Jackie's Cafe
        ((3456, 4112), (5704, 5416)),   # Fourside -> Monotoli Building
        ((5896, 5992), (5656, 5984)),   # Clumsy Robot room -> Monotoli 48F
    ]:
        if doors.get(source) != target:
            raise ValueError(f'Unexpected Fourside-chapter entrance at {source}')

    # Validate the four US battle trigger opcodes (1f 23 <group16> 02).
    require(0x6858a, b'\x18\x04\x1f\x23' + (459).to_bytes(2, 'little') + b'\x02')
    require(0x6855b, b'\x18\x04\x1f\x23' + (460).to_bytes(2, 'little') + b'\x02')
    require(0x68583, b'\x18\x04\x1f\x23' + (461).to_bytes(2, 'little') + b'\x02')
    require(0x68569, b'\x18\x04\x1f\x23' + (462).to_bytes(2, 'little') + b'\x02')

    def line(addr, flags=FLAGS, **params):
        text = _read(rom, words, addr, limit=1200, prompt_limit=32, scene=True,
                     initial_flags=flags, **params)
        if not text:
            raise ValueError(f'Empty Fourside-chapter dialogue at {addr:#x}')
        return text

    def npc(ident, flags=FLAGS):
        addr, arg = unpack_from('<II', rom, 0xF8985 + 17 * ident + 9)
        return line(addr, flags, argument=arg)

    messages = [
        ('GERARDO_MINE', npc(830)),
        ('DIGGER_PRE', npc(833)),
        ('GEORGE_DIAMOND', npc(770)),
        ('FAKE_ASK', npc(839)),
        ('FAKE_PAID', line(0xC6D3C1)),
        ('LUCKY_TOPOLLA', npc(843)),
        ('SPOOK_PRE', npc(941)),
        ('SPOOK_POST', line(0xC82CEE)),
        ('CAFE_COUNTER', npc(903)),
        ('MOONSIDE_WELCOME', npc(1379)),
        ('MOONSIDE_HEAL', npc(1390)),
        ('MOONSIDE_FAKE', npc(1395)),
        ('MANI_STATUE', npc(1406)),
        ('MANI_BROKEN', npc(905)),
        ('CLUMSY_PRE', npc(883)),
        ('RUNAWAY_HELP', npc(887)),
        ('MONOTOLI_48F', npc(874)),
        ('MONOTOLI_SUMMERS', line(0xC6ED66)),
        ('PAULA_48F', npc(873)),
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

    # Static NPCs missing from default DAY_FLAGS cast + cardinal enemy patrols.
    george_pose = add_pose(173, 4, 0)     # George Montague in Dusty Dunes
    spook_pose = add_pose(455, 4, 0)      # Dept. Store Spook in top-floor office
    monotoli_pose = add_pose(164, 4, 0)   # Geldegarde Monotoli on 48F
    lucky_pose = add_pose(149, 2, 0)      # Lucky in Monotoli 48F antechamber
    cardinal_actors = (
        ow_sprite(117),  # 0: Skelpion (319)
        306,             # 1: Dept. Store blackout phantom (306)
        ow_sprite(328),  # 2: Robo-pump (279)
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

    if len(data) > 0x10000:
        raise ValueError(f'fourside.bin ({len(data)}) exceeds 64 KiB ROM bank budget')

    lines = [
        '/* Generated by fourside.py. Poses and text live in FOURSIDE_BASE (0x6e0000). */',
        '#pragma once',
        f'#define FOURSIDE_POSES ((const CastPose *)(FOURSIDE_BASE + {poses_off}UL))',
        f'#define FOURSIDE_TEXT_COUNT {len(messages)}u',
        f'#define DIGGER_X {people[833].x}',
        f'#define DIGGER_Y {people[833].y}',
        f'#define GEORGE_X {people[770].x}',
        f'#define GEORGE_Y {people[770].y}',
        f'#define SPOOK_X {people[941].x}',
        f'#define SPOOK_Y {people[941].y}',
        f'#define MANI_X {people[1406].x}',
        f'#define MANI_Y {people[1406].y}',
        f'#define CLUMSY_X {people[883].x}',
        f'#define CLUMSY_Y {people[883].y}',
        f'#define MONOTOLI_X {people[874].x}',
        f'#define MONOTOLI_Y {people[874].y}',
        f'#define PAULA48_X {people[873].x}',
        f'#define PAULA48_Y {people[873].y}',
        f'#define FS_POSE_GEORGE {george_pose}u',
        f'#define FS_POSE_SPOOK {spook_pose}u',
        f'#define FS_POSE_MONOTOLI {monotoli_pose}u',
        f'#define FS_POSE_LUCKY {lucky_pose}u',
        'static const uint16_t fourside_actor_poses[' + str(len(actor_poses)) + '] = {' + ','.join(map(str, actor_poses)) + '};',
        'enum {',
    ]
    for i, (key, _) in enumerate(messages):
        lines.append(f'    FT_{key} = {i},')
    lines.extend([
        '};',
        'static inline const char *fourside_str(unsigned id) {',
        '    if (id >= FOURSIDE_TEXT_COUNT) return (const char *)0;',
        '    const uint32_t *tab = (const uint32_t *)FOURSIDE_BASE;',
        '    return (const char *)(FOURSIDE_BASE + tab[id]);',
        '}',
    ])
    (stage / 'fourside_data.h').write_text('\n'.join(lines) + '\n', encoding='ascii')
    (stage / 'fourside.bin').write_bytes(data)
    print(f'Fourside chapter bank: {len(pieces) - 1} pose pieces, {len(messages)} scripts, {len(data)} bytes')
