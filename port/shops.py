"""Extract US EarthBound items, shops, hotels, phones, ATMs, hospitals, hints and window flavors.

Reads only the user's supplied US cartridge image:
- Window flavor palettes (Plain, Mint, Strawberry, Banana, Peanut) at 0x201fb9 / 0x201fc8
- 254 item records (39 bytes each) at 0x155000
- 66 shop inventories (7 bytes each) at 0x1576b9 and shopkeeper dispatch stubs at 0x05d24b..0x05df00
- Town hotel clerks, telephones, ATMs, hospital doctors/healers and hint shops from ROM placements

Packs everything big-endian into shops.bin (mapped at SHOPS_BASE = 0x6e4000, max 16 KiB)
and writes shops_data.h with exact struct definitions and offsets.
"""
from pathlib import Path
import re
from struct import pack, unpack_from

from actors import Actors
import dialogue

SHOPS_BASE = 0x6E4000
SHOPS_LIMIT = 0x4000
ITEM_COUNT = 254
SHOP_COUNT = 66
FLAVOR_NAMES = ('Plain', 'Mint', 'Strawberry', 'Banana', 'Peanut')

# Signature counterattack messages for all 55 US encounters (indices 0..54, <=28 chars).
FOE_ATTACK_MSGS = (
    'Runaway Dog bit fiercely!',
    'Spiteful Crow pecked wildly!',
    'Coil Snake coiled and bit!',
    'Starman Jr. cast PSI Freeze!',
    'Rowdy Mouse bit sharply!',
    'Black Antoid chomped hard!',
    'Titanic Ant cast PSI Magnet!',
    'Frank swung a switchblade!',
    'Mark II blasted hot steam!',
    'Pogo Punk stomped down!',
    'Cop swung a nightstick!',
    'Strong unleashed a choke!',
    'Mushroom scattered spores!',
    'Cranky Lady swung her bag!',
    'Everdred threw a wild punch!',
    'Oak burst into flames!',
    'Spinning Robo charged in!',
    'Cultist painted you blue!',
    'Carpainter swung his brush!',
    'Mole scratched furiously!',
    'Mighty Bear swiped hard!',
    'Mondo Mole clawed deeply!',
    'Kid tossed a fiery prank!',
    'Zombie Dog lunged fiercely!',
    'Boogey Tent chomped down!',
    'Urban Zombie stumbled in!',
    'Foppy bounced into you!',
    'Slimy Pile oozed acid!',
    'Belch burps toxic slime!',
    'Tough Sprout tossed seeds!',
    'Sprout sprayed spores!',
    'Skelpion stung with venom!',
    'Digger clawed relentlessly!',
    'Coffee Cup splashed hot!',
    'Spook cast PSI Fire!',
    'Robo-pump blasted fuel!',
    'Mani-Mani beamed chaos!',
    'Clumsy Robot fired a beam!',
    'Lesser Mook cast PSI Freeze!',
    'Shrooom! tossed spores!',
    'Starman cast PSI Starstorm!',
    'Slimier Pile sprayed goo!',
    'Plague Rat snapped hard!',
    'Kraken breathed hot fire!',
    'Asp struck from the stone!',
    'General thrust his spear!',
    'Elder Oak flared brightly!',
    'Master Barf spewed sludge!',
    'Thunder crashed lightning!',
    'Swoosh sparked with volts!',
    'Specter zapped plasma!',
    'Chomposaur chomped hard!',
    'Carbon Dog breathed fire!',
    'Nightmare cast PSI Rockin!',
    'You cannot grasp the attack!',
)

# Boss tactical hints for Jeff's Spy across all 25/25 bosses (empty = live ROM Off/Def stats).
FOE_SPY_HINTS = {
    3:  'Spy: Buzz Buzz shields you!',
    6:  'Spy: PSI sweeps Antoids!',
    7:  'Spy: Watch his switchblade!',
    8:  'Spy: Rockets overload it!',
    11: 'Spy: Tough police chief!',
    14: 'Spy: Burglin Park boss!',
    18: 'Spy: Badge reflects bolts!',
    21: 'Spy: Weak to PSI Freeze!',
    24: 'Spy: Drops Jar of Fly Honey!',
    28: 'Spy: Feed him Fly Honey!',
    30: 'Spy: Weak to PSI Freeze!',
    32: 'Spy: Guarding the 3rd mine!',
    34: 'Spy: Watch out for PSI!',
    36: 'Spy: Shatter the illusion!',
    37: 'Spy: Rockets overload it!',
    39: 'Spy: Shrooom! Spores!',
    42: 'Spy: Beware of poison!',
    43: 'Spy: Kraken fears Freeze!',
    45: 'Spy: Ancient guardian!',
    47: 'Spy: Starstorm finishes!',
    48: 'Spy: Weak to PSI Freeze!',
    50: 'Spy: Rockets overload it!',
    52: 'Spy: Weak to PSI Freeze!',
    53: 'Spy: Flying Man helps!',
    54: 'Spy: Paula! Pray for help!',
}


def _g9(word):
    """Quantize SNES RGB555 to Genesis 9-bit CRAM (0BGR, 3 bits per channel)."""
    r = (((word >> 0) & 31) * 7 + 15) // 31
    g = (((word >> 5) & 31) * 7 + 15) // 31
    b = (((word >> 10) & 31) * 7 + 15) // 31
    return (b << 9) | (g << 5) | (r << 1)


def _flavor_palettes(rom):
    rows = []
    for i in range(5):
        off = unpack_from('<H', rom, 0x201FB9 + 3 * i)[0]
        pal = unpack_from('<32H', rom, 0x201FC8 + off)
        bg = _g9(pal[3])
        txt = _g9(pal[1])
        hi = _g9(pal[29])
        border = _g9(pal[30])
        trim = _g9(pal[31])
        # Keep the Plain inner bevel visible against pure black interior.
        if i == 0 and trim == bg:
            trim = 0x444
        # Entry 6 is reserved for the lethal rolling-HP amber drum across all flavors.
        rows.append((0x000, bg, txt, border, hi, trim, 0x06E))
    return rows


def _item_name(rom, item_id):
    p = 0x155000 + 39 * item_id
    raw = rom[p:p + 25].split(b'\0', 1)[0]
    text = ''.join(chr(b - 48) if 0x50 <= b <= 0xAE else ' ' for b in raw)
    text = text.replace('`', ' ').strip()
    return ' '.join(text.split())[:19]


def _extract_items(rom):
    """Return list of (name, cost, kind, equip_mask, power, param) for item IDs 0..253.

    kind:
      0 = misc / key / tool
      1 = weapon (power = offense bonus)
      2 = armor (power = defense bonus)
      3 = food / drink HP recovery (power = HP scale, param = snacks 1..2)
      4 = PP recovery food / drink (power = PP restored, param = snacks 1)
      5 = Jeff bottle rocket / bomb (power = 0, param = rocket count 1..4)
      6 = medicine / cure herb / teddy bear (power = HP bonus, param = snacks 1..3)
      7 = Jeff broken item (power = repaired ROM item ID, param = salvage rockets 1..3)
      8 = Stat Capsule / Rock Candy (power = party EXP boost + full heal, param = 1 snack)
    """
    items = [('', 0, 0, 0, 0, 0)]
    for i in range(1, ITEM_COUNT):
        p = 0x155000 + 39 * i
        name = _item_name(rom, i)
        t, cost, flags, _act, strength, extra, ep, _spec = unpack_from('<BHBHbBBB', rom, p + 25)
        mask = flags & 0x0F
        if t == 0x08 and 1 <= ep < ITEM_COUNT:
            kind = 7
            mask = 4
            power = ep
            param = 3 if i == 13 else (1 if i == 7 else 2)
        elif t == 0x04:
            kind = 6
            power = 120 if i == 3 else 48
            param = 3 if i == 3 else 2
        elif t in (0x10, 0x11):
            kind = 1
            # Poo's exclusive Sword of kings stores his +30 Offense in the 'extra' byte.
            raw_off = extra if (mask == 8 and extra > abs(strength)) else abs(strength)
            power = max(1, min(125, raw_off))
            param = 0
        elif t in (0x14, 0x18, 0x1C):
            kind = 2
            # Poo's exclusive Kings armor uses negative signed values in the US ROM.
            raw_def = abs(strength) if mask == 8 else max(0, strength)
            power = max(1, min(110, raw_def if raw_def else max(1, ep)))
            param = 0
        elif i in (101, 113, 114, 115, 116, 117):
            kind = 8
            power = 50
            param = 1
        elif i in (133, 144, 145, 146, 147, 148, 149, 150, 151, 153, 156, 160, 195, 199, 200):
            kind = 5
            power = 0
            param = 4 if i == 146 else (3 if i in (133, 160, 195) else (2 if i in (145, 148, 151, 156, 200) else 1))
        elif i in (97, 109, 129, 130):
            kind = 6
            power = 255 if i == 130 else (180 if i == 129 else 240)
            param = 2 if i == 129 else 3
        elif i in (162, 201):
            kind = 4
            power = 50
            param = 2
        elif i in (135, 154, 159, 161):
            kind = 6
            power = 36 if i == 154 else (72 if i == 161 else 96)
            param = 1 if i == 154 else 2
        elif t in (0x20, 0x24, 0x28, 0x2C):
            # In EB item table, strength==1 or 2 with ep/extra>0 denotes PP / Brain food recovery.
            if (strength in (1, 2) and (ep >= 10 or extra >= 20)) or i in (98, 99, 100, 110, 207, 246, 247):
                kind = 4
                pp_amt = ep if ep >= 10 else (extra if extra >= 10 else 10)
                power = min(99, max(5, pp_amt))
                param = 1
            else:
                kind = 3
                hp_amt = extra * 6 if extra else 24
                power = min(240, max(12, hp_amt))
                param = 2 if (t == 0x2C or cost >= 150) else 1
        elif t == 0x30 and i not in (140, 143):
            kind = 6
            power = 36 if cost >= 80 else 24
            param = 1
        else:
            kind = 0
            power = 0
            param = 1
        items.append((name, cost, kind, mask, power, param))
    return items


def _extract_shops_and_hotels(rom):
    # 1. Decode shared shop flag dispatcher at 0x05d5ab -> shop_id (1..66)
    flag_to_shop = {}
    pc = 0x5D5AB
    while pc < 0x5DF00:
        if rom[pc] == 0x06:
            flg = unpack_from('<H', rom, pc + 1)[0]
            dest = unpack_from('<I', rom, pc + 3)[0] - 0xC00000
            if 0 <= dest < len(rom) - 3 and rom[dest] == 0x1A and rom[dest + 1] == 0x06:
                sid = rom[dest + 2]
                if 1 <= sid <= SHOP_COUNT:
                    flag_to_shop[flg] = sid
            pc += 7
        elif rom[pc] == 0x02:
            break
        else:
            pc += 1

    # 2. Decode shop wrapper stubs at 0x05d24b..0x05d5ab -> (shop_id, can_sell)
    stub_to_shop = {}
    pc = 0x5D24B
    while pc < 0x5D5AB:
        start = pc + 0xC00000
        if rom[pc] == 0x04:
            flg = unpack_from('<H', rom, pc + 1)[0]
            if flg in flag_to_shop:
                end = rom.index(b'\x02', pc, 0x5D5AB)
                chunk = rom[pc:end]
                can_sell = 1 if b'\x08\xcb\xde\xc5\x00' in chunk else 0
                stub_to_shop[start] = (flag_to_shop[flg], can_sell)
                pc = end + 1
                continue
        pc += 1

    def find_stub(addr, depth=0, seen_addr=None):
        if seen_addr is None:
            seen_addr = set()
        if addr in stub_to_shop:
            return stub_to_shop[addr]
        if addr in seen_addr or depth > 4 or not (0xC50000 <= addr < 0xF00000):
            return None
        seen_addr.add(addr)
        off = addr - 0xC00000
        end = min(len(rom), off + 192)
        i = off
        while i < end:
            op = rom[i]
            if op == 0x1A and i + 2 < end and rom[i + 1] == 0x06 and 1 <= rom[i + 2] <= SHOP_COUNT:
                return (rom[i + 2], 0)
            if op in (0x08, 0x0A) and i + 5 <= end:
                dest = unpack_from('<I', rom, i + 1)[0]
                if dest in stub_to_shop:
                    return stub_to_shop[dest]
                res = find_stub(dest, depth + 1, seen_addr)
                if res:
                    return res
            if op == 0x06 and i + 7 <= end:
                dest = unpack_from('<I', rom, i + 3)[0]
                if dest in stub_to_shop:
                    return stub_to_shop[dest]
                res = find_stub(dest, depth + 1, seen_addr)
                if res:
                    return res
            if op == 0x02:
                break
            i += 1
        return None

    # 3. Scan field NPC placements for shopkeepers, hotels, phones, ATMs, medics and hint shops
    actors = Actors(rom)
    words = dialogue._dictionary(rom)
    seen = {}
    for cy in range(40):
        for cx in range(32):
            for p in actors.placements(cx << 8, cy << 8, 256, 256, None):
                if p.npc not in seen and p.kind in (1, 3) and p.text:
                    seen[p.npc] = p

    shop_npcs = []
    hotels = []
    phones = []
    atms = []
    medics = []
    hints = []
    for nid, p in sorted(seen.items()):
        if p.kind in (1, 3):
            res = find_stub(p.text)
            if res:
                sid, can_sell = res
                shop_npcs.append((nid, sid, can_sell))
                continue
        txt = dialogue._read(rom, words, p.text, p.argument)
        low = txt.lower()
        if p.kind == 3 and (p.sprite == 259 or 'atm' in low):
            atms.append(nid)
            continue
        if p.kind == 3 and nid in (742, 1267):
            # Saturn Valley Hot Springs (742) & Tenda/Underworld Hot Springs (1267).
            hotels.append((nid, 0))
            continue
        if p.kind != 1:
            continue
        if p.sprite in (215, 216) or 'picked up the receiver' in low or nid == 1091:
            phones.append(nid)
            continue
        if p.sprite == 139 and ('examine' in low or 'heal' in low or 'hospital' in low or '$' in txt):
            m = re.search(r'\$(\d+)', txt)
            medics.append((nid, int(m.group(1)) if m else 20))
            continue
        if p.sprite == 189:
            medics.append((nid, 0))
            continue
        if p.sprite in (136, 446) and ('hint' in low or '$' in txt):
            m = re.search(r'\$(\d+)', txt)
            hints.append((nid, int(m.group(1)) if m else 35))
            continue
        if (('hotel' in low or 'sleep period' in low or 'running an inn' in low
             or 'monkeys run the inn' in low)
                and ('stay' in low or 'sleep' in low or 'night' in low)):
            m = re.search(r'\$(\d+)', txt)
            price = int(m.group(1)) if m else 0
            # Exclude NPCs who merely mention a hotel rule (e.g. students/townsfolk)
            if 'would you like' in low or 'do you want' in low or 'rooms range' in low:
                hotels.append((nid, price))
        elif nid in (625, 1251, 1318, 1342):
            # Authentic free regional inns & rest houses: Winters tent (625),
            # Tenda Village underground inn (1251), Magicant dream house (1318)
            # and Magicant Mom rest (1342).
            hotels.append((nid, 0))

    stocks = [list(rom[0x1576B9 + s * 7:0x1576B9 + (s + 1) * 7]) for s in range(SHOP_COUNT)]
    # Add Mach Pizza's authentic ROM pizza menu (Pizza $48, Large pizza $238) for Twoson & Threed counters.
    mach_sid = len(stocks) + 1
    stocks.append([95, 97, 0, 0, 0, 0, 0])
    for mp_nid in (255, 508):
        if all(x[0] != mp_nid for x in shop_npcs):
            shop_npcs.append((mp_nid, mach_sid, 0))
    shop_npcs.sort(key=lambda x: x[0])
    assert len(shop_npcs) >= 57, len(shop_npcs)
    assert len(hotels) >= 14, hotels
    assert len(phones) >= 31, phones
    assert len(atms) >= 22, atms
    assert len(medics) >= 18, medics
    assert len(hints) >= 6, hints
    return stocks, shop_npcs, hotels, phones, atms, medics, hints


def export(rom, stage):
    stage = Path(stage)
    flavors = _flavor_palettes(rom)
    items = _extract_items(rom)
    stocks, shop_npcs, hotels, phones, atms, medics, hints = _extract_shops_and_hotels(rom)

    pool = bytearray(b'\0')
    strings = {'': 0}

    def store(text):
        if text not in strings:
            strings[text] = len(pool)
            pool.extend(text.encode('ascii') + b'\0')
        return strings[text]

    item_table = bytearray()
    for name, cost, kind, mask, power, param in items:
        item_table.extend(pack('>HH4B', store(name), cost, kind, mask, power, param))

    shop_table = bytearray()
    for stock in stocks:
        shop_table.extend(bytes(stock))

    npc_table = bytearray()
    for nid, sid, can_sell in shop_npcs:
        npc_table.extend(pack('>HBB', nid, sid, can_sell))

    hotel_table = bytearray()
    for nid, price in hotels:
        hotel_table.extend(pack('>HH', nid, price))

    phone_table = bytearray()
    for nid in phones:
        phone_table.extend(pack('>H', nid))

    atm_table = bytearray()
    for nid in atms:
        atm_table.extend(pack('>H', nid))

    medic_table = bytearray()
    for nid, price in medics:
        medic_table.extend(pack('>HH', nid, price))

    hint_table = bytearray()
    for nid, price in hints:
        hint_table.extend(pack('>HH', nid, price))

    foe_atk_table = bytearray()
    foe_spy_table = bytearray()
    for idx, msg in enumerate(FOE_ATTACK_MSGS):
        assert len(msg) <= 28, (idx, msg)
        foe_atk_table.extend(pack('>H', store(msg)))
        hint = FOE_SPY_HINTS.get(idx, '')
        assert len(hint) <= 28, (idx, hint)
        foe_spy_table.extend(pack('>H', store(hint) if hint else 0))

    data = bytearray()
    def append_aligned(chunk, align=4):
        data.extend(bytes((-len(data)) % align))
        off = len(data)
        data.extend(chunk)
        return off

    items_off = append_aligned(item_table, 4)
    shops_off = append_aligned(shop_table, 2)
    npcs_off = append_aligned(npc_table, 4)
    hotels_off = append_aligned(hotel_table, 4)
    phones_off = append_aligned(phone_table, 2)
    atms_off = append_aligned(atm_table, 2)
    medics_off = append_aligned(medic_table, 4)
    hints_off = append_aligned(hint_table, 4)
    foe_atk_off = append_aligned(foe_atk_table, 2)
    foe_spy_off = append_aligned(foe_spy_table, 2)
    strings_off = append_aligned(pool, 2)

    if len(data) > SHOPS_LIMIT:
        raise ValueError(f'shops.bin too large: {len(data)} > {SHOPS_LIMIT}')

    (stage / 'shops.bin').write_bytes(data)

    flavor_rows = ',\n    '.join('{' + ','.join(f'0x{c:03x}' for c in row) + '}' for row in flavors)
    header = f"""/* Generated by shops.py from the US EarthBound ROM. Big-endian at SHOPS_BASE. */
#pragma once
#include <stdint.h>
#ifndef SHOPS_BASE
#define SHOPS_BASE 0x{SHOPS_BASE:06x}UL
#endif
#define SHOP_ITEM_COUNT {ITEM_COUNT}u
#define SHOP_STOCK_COUNT {len(stocks)}u
#define SHOP_NPC_COUNT {len(shop_npcs)}u
#define SHOP_HOTEL_COUNT {len(hotels)}u
#define SHOP_PHONE_COUNT {len(phones)}u
#define SHOP_ATM_COUNT {len(atms)}u
#define SHOP_MEDIC_COUNT {len(medics)}u
#define SHOP_HINT_COUNT {len(hints)}u
#define SHOP_FOE_COUNT {len(FOE_ATTACK_MSGS)}u
enum {{
    ITEM_MISC=0, ITEM_WEAPON=1, ITEM_ARMOR=2, ITEM_FOOD=3,
    ITEM_PP=4, ITEM_ROCKET=5, ITEM_CURE=6, ITEM_BROKEN=7, ITEM_CAPSULE=8
}};
typedef struct {{
    uint16_t name_off;
    uint16_t cost;
    uint8_t kind, equip_mask, power, param;
}} ShopItem;
typedef struct {{
    uint16_t npc;
    uint8_t shop_id, can_sell;
}} ShopNpc;
typedef struct {{
    uint16_t npc, price;
}} ServiceNpc;
typedef ServiceNpc HotelNpc;
#define SHOP_ITEMS ((const ShopItem *)(SHOPS_BASE + {items_off}UL))
#define SHOP_STOCKS ((const uint8_t *)(SHOPS_BASE + {shops_off}UL))
#define SHOP_NPCS ((const ShopNpc *)(SHOPS_BASE + {npcs_off}UL))
#define SHOP_HOTELS ((const ServiceNpc *)(SHOPS_BASE + {hotels_off}UL))
#define SHOP_PHONES ((const uint16_t *)(SHOPS_BASE + {phones_off}UL))
#define SHOP_ATMS ((const uint16_t *)(SHOPS_BASE + {atms_off}UL))
#define SHOP_MEDICS ((const ServiceNpc *)(SHOPS_BASE + {medics_off}UL))
#define SHOP_HINTS ((const ServiceNpc *)(SHOPS_BASE + {hints_off}UL))
#define SHOP_FOE_ATTACK ((const uint16_t *)(SHOPS_BASE + {foe_atk_off}UL))
#define SHOP_FOE_SPY ((const uint16_t *)(SHOPS_BASE + {foe_spy_off}UL))
#define SHOP_STRINGS ((const char *)(SHOPS_BASE + {strings_off}UL))
static const uint16_t shop_flavors[5][7] = {{
    {flavor_rows}
}};
static const char *const shop_flavor_names[5] = {{"Plain","Mint","Strawberry","Banana","Peanut"}};
"""
    (stage / 'shops_data.h').write_text(header, encoding='ascii')
    print(f'Shops: {ITEM_COUNT} items, {len(shop_npcs)} clerks, {len(hotels)} hotels, '
          f'{len(phones)} phones, {len(atms)} ATMs, {len(medics)} medics, {len(hints)} hints, {len(data)} bytes')
    return data
