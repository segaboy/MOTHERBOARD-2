"""Import Burglin Park, Peaceful Rest Valley and Happy-Happy Village data.

All sprites, 18-bit paired tones, door checks and script branches come
directly from the user's US EarthBound cartridge. Pose tables and text
live inside paula.bin at PAULA_BASE (0x600000) so the 128 KiB 68000 boot
window stays compact.
"""
from pathlib import Path
from struct import pack, pack_into, unpack_from

from actors import Actors
import cast
from dialogue import FLAGS, _dictionary, _read
import sprites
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
        ((1352, 6904), (7848, 8168)),   # Everdred's hideout
        ((2120, 7056), (7720, 7528)),   # Polestar Preschool
        ((7432, 7528), (6888, 7784)),   # Polestar residence
        ((3632, 7104), (6936, 10056)),  # Twoson east tunnel
        ((7920, 10056), (4280, 2248)),  # Peaceful Rest Valley entry
        ((5960, 1568), (4888, 2504)),   # Happy-Happy tunnel entry
        ((5360, 2504), (3536, 7584)),   # Happy-Happy Village entry
        ((4024, 7608), (4328, 3400)),   # NE cave toward cabin
        ((3848, 3400), (5944, 1104)),   # Cabin valley exit
        ((5816, 1224), (7080, 9832)),   # Paula's mountain cabin
        ((3832, 7896), (8080, 2320)),   # Happy-Happy Cult HQ
        ((7968, 1744), (7472, 1936)),   # Carpainter's sanctum
    ]:
        if doors.get(source) != target:
            raise ValueError(f'Unexpected Paula-chapter entrance at {source}')

    # Validate key battle calls, item awards and choice tables in the US ROM.
    require(0x6846b, b'\x18\x04\x1f\x23' + (453).to_bytes(2, 'little') + b'\x02')
    require(0x95c5b, bytes.fromhex('08 6b 84 c6 00 1b 03 de 83 c6 00 18 01 01'))
    require(0x82012, bytes.fromhex('1d 0e 00 b8 08 b6 dc c7 00'))
    require(0x2f9661, bytes.fromhex('1d 0e 00 01'))
    require(0x980b7, b'\x09\x02')
    carp_yes, carp_no = unpack_from('<II', rom, 0x980b9)
    require(0x6847a, bytes.fromhex('1d 05 ff 01 1b 03 a6 84 c6 00'))
    require(0x9826c, bytes.fromhex('1d 0e 00 ab 08 b6 dc c7 00'))
    require(0x795d5, bytes.fromhex('70 58 08 4e e7 c7 00'))
    require(0x795f4, b'\x18\x01\x01')
    require(0x796b8, bytes.fromhex('1f 11 02'))

    def line(addr, flags=FLAGS, **params):
        text = _read(rom, words, addr, limit=1200, prompt_limit=32, scene=True,
                     initial_flags=flags, **params)
        if not text:
            raise ValueError(f'Empty Paula-chapter dialogue at {addr:#x}')
        return text

    def npc(ident, flags=FLAGS):
        addr, arg = unpack_from('<II', rom, 0xF8985 + 17 * ident + 9)
        return line(addr, flags, argument=arg)

    def receipt(item):
        return line(0xC7DCEB, argument=1, initial_working=item)

    cleared = FLAGS | {182, 105}
    messages = [
        ('EVERDRED_PRE', npc(254)),
        ('EVERDRED_POST', line(0xC95C69)),
        ('EVERDRED_WAIT', npc(254, cleared | {66})),
        ('EVERDRED_PARENTS', npc(254, cleared | {13})),
        ('EVERDRED_WAD', npc(254, cleared | {12})),
        ('EVERDRED_WAD_DONE', npc(254, cleared | {85})),
        ('WAD_GOT', receipt(0xB4)),
        ('APPLE_CALL', line(0xC7917C)),
        ('APPLE_PARK', npc(336)),
        ('ERASER_GOT', receipt(0xB8)),
        ('MOUSE_PARK', npc(335)),
        ('STATUE_BLOCK', npc(450)),
        ('STATUE_ERASE', line(0xC7911E)),
        ('POKEY_CABIN', npc(439)),
        ('PAULA_FIRST', npc(437)),
        ('PAULA_WAIT', line(0xEF95A3)),
        ('BADGE_GOT', receipt(0x01)),
        ('HQ_GUARD', npc(385)),
        ('CARPAINTER_ASK', npc(376)),
        ('CARPAINTER_YES', line(carp_yes)),
        ('CARPAINTER_NO', line(carp_no)),
        ('CARPAINTER_WIN', line(0xC9817D)),
        ('CARPAINTER_DONE', line(0xC982B3)),
        ('KEY_GOT', receipt(0xAB)),
        ('PAULA_KEY_ASK', line(0xEF9737)),
        ('PAULA_USE_KEY', line(0xC795D5)),
        ('PAULA_FREE', line(0xC795F7)),
        ('PAULA_JOIN', line(0xC796CC)),
        ('CARPAINTER_AWAKE', npc(426)),
        ('DAD_WORRIED', npc(217)),
        ('DAD_RELIEVED', line(0xC80E61)),
        ('DAD_GOODBYE', line(0xC798BF)),
        ('CULTIST_SORRY', npc(396)),
    ]

    # Build poses and tile+tone data inside paula.bin.
    # Indices 0..15: Paula (8 dirs x 2 steps).
    # Indices 16+8*k: cardinal actors (4 dirs x 2 steps).
    pose_rows = []
    art = bytearray()
    used = {}

    def add_pose(who, direction, step, hero=False):
        image = actors.walk(who, direction, step)
        box = (0, 8, 16, 32) if hero else image.getbbox()
        slot, rows = cast.original(image, box)
        w = (box[2] - box[0] + 7) // 8
        h = (box[3] - box[1] + 7) // 8
        if max(w, h) > 4:
            raise ValueError(f'Large Paula-chapter actor sprite {who}')
        tiles = cast._tiles(rows, 0, 0, w, h)
        key = (slot, tiles, w, h)
        if key not in used:
            used[key] = len(art)
            art.extend(tiles)
            art.extend(sprites.packed_tones(tiles, w, h, actors.base_palettes[cast.BANKS[slot]]))
        dx, dy = image.info['offset']
        pose_rows.append((used[key], dx + box[0], dy + box[1], w, h, slot))

    for d in range(8):
        for s in range(2):
            add_pose(2, d, s, hero=True)

    oak_spr = world._word(0x159589 + 94 * 81 + 30)
    robo_spr = world._word(0x159589 + 94 * 51 + 30)
    cardinal = (
        people[254].sprite,  # 0: Everdred
        people[336].sprite,  # 1: Apple Kid (Park)
        people[335].sprite,  # 2: Mouse (Park)
        people[439].sprite,  # 3: Pokey (Cabin)
        people[440].sprite,  # 4: Insane Cultist
        oak_spr,             # 5: Territorial Oak
        robo_spr,            # 6: Spinning Robo
        people[426].sprite,  # 7: Carpainter (awakened)
    )
    for who in cardinal:
        for d in (0, 2, 4, 6):
            for s in range(2):
                add_pose(who, d, s, hero=False)

    # Pack layout inside paula.bin (all big-endian, 4-byte aligned):
    #   [0 .. 4*N)                  text offset table (u32 BE offsets from PAULA_BASE)
    #   [poses_off .. poses_off+12*P) CastPose[P] (with offset from PAULA_BASE)
    #   [art_off .. )               interleaved 4bpp tiles + 2bpp tones
    #   [str_off .. )               NUL-terminated ASCII dialogue strings
    data = bytearray(4 * len(messages))
    poses_off = len(data)
    data.extend(bytes(12 * len(pose_rows)))
    data.extend(bytes((-len(data)) % 16))
    art_off = len(data)
    data.extend(art)
    data.extend(bytes((-len(data)) % 4))

    for i, (off, x, y, w, h, slot) in enumerate(pose_rows):
        pack_into('>IbbBBBxH', data, poses_off + i * 12,
                  art_off + off, x, y, w, h, slot, 0)

    seen_str = {}
    for i, (_, text) in enumerate(messages):
        if text not in seen_str:
            seen_str[text] = len(data)
            data.extend(text.encode('ascii') + b'\0')
        pack_into('>I', data, i * 4, seen_str[text])

    if len(data) > 0x1f000:
        raise ValueError(f'paula.bin ({len(data)}) exceeds 124 KiB Super System RAM budget')

    lines = [
        '/* Generated by paula.py. Poses and text live in PAULA_BASE (0x600000). */',
        '#pragma once',
        f'#define PAULA_POSES ((const CastPose *)(PAULA_BASE + {poses_off}UL))',
        f'#define PAULA_TEXT_COUNT {len(messages)}u',
        f'#define EVERDRED_X {people[254].x}',
        f'#define EVERDRED_Y {people[254].y}',
        f'#define PARK_APPLE_X {people[336].x}',
        f'#define PARK_APPLE_Y {people[336].y}',
        f'#define PARK_MOUSE_X {people[335].x}',
        f'#define PARK_MOUSE_Y {people[335].y}',
        f'#define STATUE_X {people[450].x}',
        f'#define STATUE_Y {people[450].y}',
        f'#define POKEY_CABIN_X {people[439].x}',
        f'#define POKEY_CABIN_Y {people[439].y}',
        f'#define CARP_AWAKE_X {people[426].x}',
        f'#define CARP_AWAKE_Y {people[426].y}',
        'enum {',
    ]
    for i, (key, _) in enumerate(messages):
        lines.append(f'    PT_{key} = {i},')
    lines.extend([
        '};',
        'static inline const char *paula_str(unsigned id) {',
        '    if (id >= PAULA_TEXT_COUNT) return (const char *)0;',
        '    const uint32_t *tab = (const uint32_t *)PAULA_BASE;',
        '    return (const char *)(PAULA_BASE + tab[id]);',
        '}',
    ])
    (stage / 'paula_data.h').write_text('\n'.join(lines) + '\n', encoding='ascii')
    (stage / 'paula.bin').write_bytes(data)
    print(f'Paula chapter bank: {len(pose_rows)} poses, {len(messages)} scripts, {len(data)} bytes')
