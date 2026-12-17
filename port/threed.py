"""Import Lilliput Steps, Chaos Theater, Runaway Five and Threed data.

All sprites, 18-bit paired tones, door checks, Sound Stone melodies and
script branches come directly from the user's US EarthBound cartridge.
Pose tables, melody pages and text live inside threed.bin at THREED_BASE
(0x7e8000, cartridge 0x1c8000) so the 128 KiB 68000 boot window stays compact.
"""
from pathlib import Path
from struct import pack, pack_into, unpack_from

from actors import Actors
import cast
from dialogue import FLAGS, _dictionary, _read
import sprites
import workers
from world import World


def export(rom, stage):
    world = World(rom, cast.DAY_FLAGS | {517})
    actors = Actors(rom)
    words = _dictionary(rom)
    people = {p.npc: p for p in actors.placements(0, 0, 8192, 10240, None)}
    doors = {(x, y): (tx, ty) for x, y, tx, ty in world.doors()}

    def require(offset, data):
        if rom[offset:offset+len(data)] != data:
            raise ValueError(f'Unexpected event sequence at US file offset {offset:#x}')

    for source, target in [
        ((4208, 7712), (3128, 1672)),   # Happy-Happy -> Lilliput Steps Cave
        ((3112, 1672), (4200, 7712)),   # Lilliput Steps Cave -> Happy-Happy
        ((3976, 1104), (3096, 8104)),   # Lilliput Steps Cave -> Sanctuary #2
        ((3088, 8096), (3984, 1112)),   # Sanctuary #2 -> Lilliput Steps Cave
        ((2224, 6528), (7656, 7400)),   # Twoson -> Chaos Theater lobby
        ((7432, 7400), (7656, 7656)),   # Chaos Theater lobby -> Manager office
        ((7560, 7352), (7112, 8616)),   # Chaos Theater lobby -> Stage
        ((6728, 8584), (8168, 7528)),   # Chaos Theater stage -> Backstage
        ((5528, 8968), (6888, 9320)),   # Threed -> Sunset Hotel
        ((5592, 9128), (8152, 10104)),  # Threed -> Circus Tent
        ((7880, 10176), (4488, 9432)),  # Ghost Tunnel -> Threed west road
    ]:
        if doors.get(source) != target:
            raise ValueError(f'Unexpected Threed-chapter entrance at {source}')

    # Validate Mondo Mole, Poochyfud payoff, Bus ride, Sunset Hotel and Boogey Tent.
    require(0x68410, b'\x18\x04\x1f\x23' + (455).to_bytes(2, 'little') + b'\x02')
    require(0x95b0d, bytes.fromhex('1d 01 ff b4'))
    require(0x94b0b, b'\x09\x02')
    bus_yes, bus_no = unpack_from('<II', rom, 0x94b0d)
    require(0x906a6, b'\x09\x02')
    _, hotel_no = unpack_from('<II', rom, 0x906a8)
    require(0x68538, b'\x18\x04\x1f\x23' + (458).to_bytes(2, 'little') + b'\x02')
    require(0x8eba1, bytes.fromhex('08 38 85 c6 00'))

    def line(addr, flags=FLAGS, **params):
        text = _read(rom, words, addr, limit=1200, prompt_limit=32, scene=True,
                     initial_flags=flags, **params)
        if not text:
            raise ValueError(f'Empty Threed-chapter dialogue at {addr:#x}')
        return text

    def npc(ident, flags=FLAGS):
        addr, arg = unpack_from('<II', rom, 0xF8985 + 17 * ident + 9)
        return line(addr, flags, argument=arg)

    messages = [
        ('MONDO', npc(451)),
        ('SANCTUARY2', line(0xC7BFFA)),
        ('LUCKY_DEBT', npc(248)),
        ('LUCKY_FREED', line(0xC954B3)),
        ('GORGEOUS', npc(249)),
        ('POOCHY_UNPAID', npc(253)),
        ('POOCHY_PAID1', line(0xC95AD9)),
        ('POOCHY_PAID2', line(0xC95B11)),
        ('POOCHY_DONE', line(0xC95A5F)),
        ('BUS_ASK', npc(320)),
        ('BUS_YES', line(bus_yes)),
        ('BUS_NO', line(bus_no)),
        ('BUS_SIGN', npc(373)),
        ('HOTEL_ASK', npc(483)),
        ('HOTEL_NO', line(hotel_no)),
        ('HOTEL_SHORT', line(0xC90FBE, argument=60)),
        ('HOTEL_SLEEP', line(0xC90F70)),
        ('HOTEL_WAKE', line(0xC90FD4)),
        ('TENT_ROAR', line(0xC8EB75)),
        ('FLY_HONEY', line(0xC7DACB)),
    ]

    # Decode both Sound Stone melodies (Giant Step #1 and Lilliput Steps #2)
    # into 6 x 156-byte score pages in fixed order (6, 7, 14, 15, 29, 30).
    melody_blob = bytearray()
    for m_idx in (0, 1):
        pages = workers.sanctuary_melody(rom, m_idx)
        for p in (6, 7, 14, 15, 29, 30):
            if len(pages[p]) != 156:
                raise ValueError(f'Unexpected Sound Stone melody {m_idx} page {p} length')
            melody_blob.extend(pages[p])

    # Build multi-piece linked CastPose chains (index 0 is null terminator)
    # so large sprites like the 64x48 Runaway Five Tour Bus render seamlessly.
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

    bus_poses = [add_pose(243, d, 0) for d in (0, 2, 4, 6)]
    cardinal_actors = (
        149,             # 0: Lucky
        ow_sprite(206),  # 1: Mole Playing Rough (415)
        ow_sprite(213),  # 2: Mighty Bear (331)
        ow_sprite(62),   # 3: Trick or Trick Kid (444)
        ow_sprite(76),   # 4: Zombie Dog (364)
    )
    actor_poses = []
    for who in cardinal_actors:
        for d in (0, 2, 4, 6):
            for s in range(2):
                actor_poses.append(add_pose(who, d, s))

    tent_eye_l = add_pose(271, 0, 0)
    tent_eye_r = add_pose(271, 4, 0)
    tent_mouth = [add_pose(272, 4, s) for s in range(2)]
    trash_can = add_pose(214, 4, 0)

    # Pack layout inside threed.bin (all big-endian, 4-byte aligned):
    #   [0 .. 4*N)                     text offset table (u32 BE offsets from THREED_BASE)
    #   [melody_off .. +1872)          2 Sound Stone melodies (6x156 bytes each)
    #   [poses_off .. +12*P)           CastPose[P] (index 0 null, offset from THREED_BASE)
    #   [art_off .. )                  interleaved 4bpp tiles + 2bpp tones
    #   [str_off .. )                  NUL-terminated ASCII dialogue strings
    data = bytearray(4 * len(messages))
    melody_off = len(data)
    data.extend(melody_blob)
    data.extend(bytes((-len(data)) % 4))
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

    if len(data) > 0x18000:
        raise ValueError(f'threed.bin ({len(data)}) exceeds 96 KiB ROM bank budget')

    lines = [
        '/* Generated by threed.py. Melodies, poses and text live in THREED_BASE (0x7e8000). */',
        '#pragma once',
        f'#define THREED_MELODY_OFF {melody_off}UL',
        f'#define THREED_POSES ((const CastPose *)(THREED_BASE + {poses_off}UL))',
        f'#define THREED_TEXT_COUNT {len(messages)}u',
        f'#define MONDO_X {people[451].x}',
        f'#define MONDO_Y {people[451].y}',
        f'#define LUCKY_BUS_X {people[320].x}',
        f'#define LUCKY_BUS_Y {people[320].y}',
        f'#define BUS_EXT_X {people[373].x}',
        f'#define BUS_EXT_Y {people[373].y}',
        f'#define TENT_EYE_LX {people[531].x}',
        f'#define TENT_EYE_LY {people[531].y}',
        f'#define TENT_EYE_RX {people[532].x}',
        f'#define TENT_EYE_RY {people[532].y}',
        f'#define TENT_MOUTH_X {people[533].x}',
        f'#define TENT_MOUTH_Y {people[533].y}',
        f'#define TENT_CAN_X {people[582].x}',
        f'#define TENT_CAN_Y {people[582].y}',
        f'#define TH_POSE_EYE_L {tent_eye_l}u',
        f'#define TH_POSE_EYE_R {tent_eye_r}u',
        f'#define TH_POSE_MOUTH0 {tent_mouth[0]}u',
        f'#define TH_POSE_MOUTH1 {tent_mouth[1]}u',
        f'#define TH_POSE_CAN {trash_can}u',
        'static const uint16_t threed_bus_poses[4] = {' + ','.join(map(str, bus_poses)) + '};',
        'static const uint16_t threed_actor_poses[' + str(len(actor_poses)) + '] = {' + ','.join(map(str, actor_poses)) + '};',
        'enum {',
    ]
    for i, (key, _) in enumerate(messages):
        lines.append(f'    TT_{key} = {i},')
    lines.extend([
        '};',
        'static inline const char *threed_str(unsigned id) {',
        '    if (id >= THREED_TEXT_COUNT) return (const char *)0;',
        '    const uint32_t *tab = (const uint32_t *)THREED_BASE;',
        '    return (const char *)(THREED_BASE + tab[id]);',
        '}',
    ])
    (stage / 'threed_data.h').write_text('\n'.join(lines) + '\n', encoding='ascii')
    (stage / 'threed.bin').write_bytes(data)
    print(f'Threed chapter bank: {len(pieces) - 1} pose pieces, {len(messages)} scripts, {len(data)} bytes')
