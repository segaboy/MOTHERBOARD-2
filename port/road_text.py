"""Import the US station sequence, roadblock branches and first Twoson visits.

The guest handles controls, inventory, flags, poses and battle outcomes.
Decode authored speech and branch destinations directly from this image.
"""
from struct import unpack_from

from dialogue import FLAGS, _dictionary, _read


def export(rom, stage):
    words = _dictionary(rom)
    waiting = FLAGS | {182}
    cleared = waiting | {105}

    def require(offset, data):
        if rom[offset:offset+len(data)] != data:
            raise ValueError(f'Unexpected event sequence at US file offset {offset:#x}')

    def line(at, flags=FLAGS, **params):
        text = _read(rom, words, at, limit=1200, prompt_limit=32, scene=True,
                     initial_flags=flags, **params)
        if at == 0xC5FC04:
            # The generic excerpt parser joins ellipses across text boxes.
            # Restore breaks between Strong's radio transmissions.
            text = text.replace('?...', '? ...').replace('!......', '!... ...')
        if not text or any(len(piece) > 26 for piece in text.split()):
            raise ValueError(f'Invalid road dialogue at {at:#x}')
        return text

    def npc(ident, flags=FLAGS):
        address, arg = unpack_from('<II', rom, 0xF8985 + 17*ident + 9)
        return line(address, flags, argument=arg)

    def yes_no(offset):
        require(offset, b'\x09\x02')
        return unpack_from('<II', rom, offset+2)

    def battle(offset, group):
        require(offset, b'\x08')
        routine = unpack_from('<I', rom, offset+1)[0] - 0xC00000
        require(routine, b'\x18\x04\x1f\x23' + group.to_bytes(2, 'little') + b'\x02')
        require(offset+5, bytes.fromhex('1b 03 de 83 c6 00'))

    sign_yes, sign_no = yes_no(0x743F9)
    follow, decline = yes_no(0x76A9D)
    require(0x76B05, bytes.fromhex('0a 59 f8 c5 00'))
    before, after = [], []
    # Four independent Cop encounters, then a fifth who runs to his boss.
    # The scripted fifth speech takes priority over NPC 77's talk address.
    for ident, call in enumerate((0x5F941, 0x5F9A8, 0x5FA11, 0x5FA98), 73):
        battle(call, 451)
        require(call+11, b'\x18\x01\x01')
        before.append(npc(ident))
        after.append(line(0xC00000+call+14))
    battle(0x5FB73, 452)
    require(0x5FD62, b'\x04\x69\x00')

    tour_yes, tour_no = yes_no(0x93887)
    hotel_yes, hotel_no = yes_no(0x903B5)
    require(hotel_yes-0xC00000, bytes.fromhex('1d 14 00 00 00 00 1b 03 e1 03 c9 00'))
    # Hotel scripts choose the earliest outstanding dream after resting.
    dreams = []
    for i in range(2):
        at = 0x90F90 + 7*i
        require(at, b'\x06' + (634+i).to_bytes(2, 'little'))
        dreams.append(line(unpack_from('<I', rom, at+3)[0]))

    food, decline_food = yes_no(0x81747)
    invest, decline_invest = yes_no(0x81839)
    pay, decline_pay = yes_no(0x81893)
    if decline_food != decline_invest or decline_food != decline_pay:
        raise ValueError('Unexpected Apple Kid decision branches')
    require(food-0xC00000+13, bytes.fromhex('1c 04 08 56 e4 c5 00'))
    require(pay-0xC00000, bytes.fromhex('1d 14 c8 00 00 00 1b 03 dd 18 c8 00 1d 09 c8 00'))
    require(0x81970, bytes.fromhex('1f 41 06'))
    require(0x819DC, bytes.fromhex('1d 0e 00 b5 08 b6 dc c7 00 04 52 00'))

    lines = {
        'SIGN': npc(126), 'SIGN_YES': line(sign_yes), 'SIGN_NO': line(sign_no),
        'INVITE': npc(71, waiting), 'DECLINE': line(decline), 'FOLLOW': line(follow),
        'CHALLENGE': line(0xC5F8AB), 'FIFTH': line(0xC5FAD0),
        'STRONG': line(0xC5FB17), 'WIN': line(0xC5FB86),
        'RADIO': line(0xC5FC04), 'LUCK': line(0xC5FD22),
        'STRONG_DONE': npc(67, cleared), 'LECTURE': npc(70, waiting),
        'OFFICER68_DONE': npc(68, cleared), 'OFFICER69_DONE': npc(69, cleared),
        'GATE_EAST_CLOSED': npc(144), 'GATE_EAST_OPEN': npc(144, cleared),
        'GATE_WEST_CLOSED': npc(145), 'GATE_WEST_OPEN': npc(145, cleared),
        'TOUR': npc(303), 'TOUR_YES': line(tour_yes), 'TOUR_NO': line(tour_no),
        'HOTEL': npc(256), 'HOTEL_NO': line(hotel_no),
        'HOTEL_SHORT': line(0xC90FBE, argument=50),
        'SLEEP': line(0xC90F70), 'WAKE': line(0xC90FD4),
        'DREAM1': dreams[0], 'DREAM2': dreams[1],
        'APPLE': npc(221), 'APPLE_NO': line(decline_food), 'APPLE_EMPTY': line(0xC817B3),
        'INVEST': line(0xC817E7), 'INVEST_AGAIN': npc(221, cleared | {551}),
        'PRICE': line(invest), 'SHORT': line(0xC818DD), 'THANKS': npc(221, cleared | {112}),
        'APPLE_DONE': npc(221, cleared | {82}), 'MOUSE': npc(222),
        'GIFT': line(0xC81973), 'RECEIPT': line(0xC7DCEB, argument=1, initial_working=0xB5),
        'ZIP': line(0xC819F1),
    }
    header = ['#pragma once']
    # Burglin Park stands. Keep the prompt, item name and price tied
    # to the same record as the guests' cash deduction.
    for key, vendor, item in (('EGG', 314, 92), ('BANANA', 318, 190)):
        base = 0x155000 + item*39
        name = bytes(c-48 for c in rom[base:base+25] if c).decode('ascii')
        price = unpack_from('<H', rom, base+26)[0]
        if rom[base+25] != 32 or not price or not name:
            raise ValueError('Expected a food item for the market stall')
        lines[key] = f'{name}   ${price}\n' + npc(vendor)
        header.append(f'#define ROAD_{key}_PRICE {price}')
    blob = bytearray((stage / 'road.bin').read_bytes())
    blob.extend(bytes((-len(blob)) % 4))
    stored = {}
    def put(text):
        if text not in stored:
            stored[text] = len(blob)
            blob.extend(text.encode('ascii') + b'\0')
        return f'((const char *)(0x7d8000UL + {stored[text]}UL))'
    for key, value in lines.items():
        header.append(f'#define ROAD_{key} {put(value)}')
    for key, items in (('before', before), ('after', after)):
        entries = ',\n    '.join(map(put, items))
        header.append(f'static const char *const road_cop_{key}[4] = {{\n    {entries}\n}};')
    if len(blob) > 0x8000:
        raise ValueError('road.bin exceeds its 32 KiB bank')
    (stage / 'road.bin').write_bytes(blob)
    (stage/'road_text.h').write_text('\n'.join(header)+'\n', encoding='ascii')
