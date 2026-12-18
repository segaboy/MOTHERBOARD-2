"""Import Jeff, Sky Runner, Saturn Valley, Master Belch's Base and Milky Well.

All sprites, 18-bit paired tones, door checks and script branches come
directly from the user's US EarthBound cartridge. Pose tables and text
live inside saturn.bin at SATURN_BASE (0x6d8000, cartridge 0x0b8000).
"""
from pathlib import Path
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
        ((6760, 672), (7448, 3288)),    # Grapefruit Falls -> Saturn tunnel
        ((6896, 3528), (208, 7952)),    # Saturn tunnel -> Saturn Valley
        ((440, 7704), (7264, 8008)),    # Saturn Valley -> Dr. Saturn's hut
        ((168, 7544), (3096, 5224)),    # Saturn Valley -> Password Saturn's cave
        ((6368, 256), (6376, 264)),     # Grapefruit Falls waterfall alcove
        ((3104, 5424), (6376, 264)),    # Belch Base exit -> Grapefruit Falls
        ((4464, 4720), (7448, 7112)),   # Behind Master Belch -> back tunnel
        ((8152, 7112), (432, 7336)),    # Back tunnel -> Saturn Valley upper ledge
        ((552, 7296), (7192, 5064)),    # Saturn Valley -> Milky Well Cave
        ((7344, 2288), (632, 5288)),    # Behind Trillionage Sprout -> Milky Well #3
    ]:
        if doors.get(source) != target:
            raise ValueError(f'Unexpected Saturn-chapter entrance at {source}')

    # Validate Master Belch, Trillionage Sprout, Dr. Saturn Yes/No and Jeff join opcode.
    require(0x68554, b'\x18\x04\x1f\x23' + (456).to_bytes(2, 'little') + b'\x02')
    require(0x6841e, b'\x18\x04\x1f\x23' + (457).to_bytes(2, 'little') + b'\x02')
    require(0x90233, b'\x09\x02')
    dr_yes, dr_no = unpack_from('<II', rom, 0x90235)
    require(0x79f3b, bytes.fromhex('1f 11 03'))

    def line(addr, flags=FLAGS, **params):
        text = _read(rom, words, addr, limit=1200, prompt_limit=32, scene=True,
                     initial_flags=flags, **params)
        if not text:
            raise ValueError(f'Empty Saturn-chapter dialogue at {addr:#x}')
        return text

    def npc(ident, flags=FLAGS):
        addr, arg = unpack_from('<II', rom, 0xF8985 + 17 * ident + 9)
        return line(addr, flags, argument=arg)

    messages = [
        ('JEFF_CALL', line(0xC68D76)),
        ('SKY_FIX', line(0xC91F9C)),
        ('SATURN_WELCOME', npc(718)),
        ('SATURN_FALLS', npc(722)),
        ('SATURN_PASSWORD', npc(739)),
        ('DRSATURN_ASK', npc(712)),
        ('DRSATURN_YES', line(0xC90274)),
        ('DRSATURN_NO', line(dr_no)),
        ('HOT_SPRINGS', npc(742)),
        ('WATERFALL_ASK', line(0xEF62F5)),
        ('BELCH_HINT', npc(688)),
        ('BELCH_PRE', npc(697)),
        ('BELCH_POST', line(0xEF65C8)),
        ('SPROUT_PRE', npc(705)),
        ('MILKY_SANCTUARY', line(0xC7C18A)),
        ('MILKY_SIGN', npc(743)),
    ]

    # Build multi-piece linked CastPose chains (index 0 null terminator).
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

    # Jeff 8-direction walk (16 poses) for 3-character party conga line.
    jeff_poses = [add_pose(3, d, s, hero=True) for d in range(8) for s in range(2)]
    sky_runner_pose = add_pose(210, 4, 0)
    cardinal_actors = (
        ow_sprite(215),  # 0: Urban Zombie (308)
        ow_sprite(223),  # 1: Foppy (278)
        ow_sprite(231),  # 2: Slimy Little Pile (315)
        ow_sprite(245),  # 3: Tough Mobile Sprout (317)
    )
    actor_poses = []
    for who in cardinal_actors:
        for d in (0, 2, 4, 6):
            for s in range(2):
                actor_poses.append(add_pose(who, d, s))

    # Pack layout inside saturn.bin (all big-endian, 4-byte aligned):
    #   [0 .. 4*N)                     text offset table (u32 BE offsets from SATURN_BASE)
    #   [poses_off .. +12*P)           CastPose[P] (index 0 null, offset from SATURN_BASE)
    #   [art_off .. )                  interleaved 4bpp tiles + 2bpp tones
    #   [str_off .. )                  NUL-terminated ASCII dialogue strings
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

    if len(data) > 0x28000:
        raise ValueError(f'saturn.bin ({len(data)}) exceeds 160 KiB ROM bank budget')

    lines = [
        '/* Generated by saturn.py. Poses and text live in SATURN_BASE (0x6d8000). */',
        '#pragma once',
        f'#define SATURN_POSES ((const CastPose *)(SATURN_BASE + {poses_off}UL))',
        f'#define SATURN_TEXT_COUNT {len(messages)}u',
        '#define SKY_RUNNER_X 5960',
        '#define SKY_RUNNER_Y 8564',
        f'#define BELCH_X {people[697].x}',
        f'#define BELCH_Y {people[697].y}',
        f'#define SPROUT_X {people[705].x}',
        f'#define SPROUT_Y {people[705].y}',
        f'#define MILKY_WELL_X {people[704].x}',
        f'#define MILKY_WELL_Y {people[704].y}',
        f'#define SA_POSE_SKYRUNNER {sky_runner_pose}u',
        'static const uint16_t saturn_jeff_poses[16] = {' + ','.join(map(str, jeff_poses)) + '};',
        'static const uint16_t saturn_actor_poses[' + str(len(actor_poses)) + '] = {' + ','.join(map(str, actor_poses)) + '};',
        'enum {',
    ]
    for i, (key, _) in enumerate(messages):
        lines.append(f'    ST_{key} = {i},')
    lines.extend([
        '};',
        'static inline const char *saturn_str(unsigned id) {',
        '    if (id >= SATURN_TEXT_COUNT) return (const char *)0;',
        '    const uint32_t *tab = (const uint32_t *)SATURN_BASE;',
        '    return (const char *)(SATURN_BASE + tab[id]);',
        '}',
    ])
    (stage / 'saturn_data.h').write_text('\n'.join(lines) + '\n', encoding='ascii')
    (stage / 'saturn.bin').write_bytes(data)
    print(f'Saturn chapter bank: {len(pieces) - 1} pose pieces, {len(messages)} scripts, {len(data)} bytes')
