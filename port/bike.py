"""Import the Twoson cycle shop and Ness's eight-direction bicycle cels."""
from actors import Actors
import cast
import dialogue
import sprites
import workers


def _sounds():
    # One short double strike. The HuC6280 supplies the ringing body
    # and the Genesis PSG adds the high, fast-decaying metallic partial.
    strikes = []
    for n in range(16):
        age = n if n < 5 else n - 5
        pitch = 90 if n < 5 else 89
        vol = (21, 15, 11, 8, 5, 4, 3, 2, 1, 0, 0)[age]
        strikes.append((pitch, vol))
    field = list(workers._effects())[16:32]
    for mode, rows in enumerate((field, strikes)):
        pages = [bytearray() for _ in range(6)]
        for pitch, volume in rows:
            pce = workers._period(pitch)
            md = workers._period(pitch + 12) if mode else pce
            if mode:
                level = 0x9a if volume >= 20 else 0x9d if volume >= 12 else 0x9f
            else:
                level = 0x98 if volume > 16 else 0x9b if volume else 0x9f
            values = (pce & 255, pce >> 8, 0x80 | volume if volume else 0,
                      0x80 | (md & 15), md >> 4, level)
            for page, value in zip(pages, values):
                page.append(value)
        yield b''.join(pages)


def export(rom, stage):
    actors = Actors(rom)
    shop = next(p for p in actors.placements(6976, 7552, 256, 128,
                                            cast.DAY_FLAGS | {517}) if p.npc == 212)
    if shop.text != 0xc80000 or rom[0x801a2:0x801a6] != b'\x1d\x0e\x00\xb0':
        raise ValueError('Unexpected Punk-Sure shop or bicycle item')
    # Group 7 includes both wheels, shadow and rider. Keep its anchor
    # across frames. Discard only the eight fully transparent rows.
    rider = 7
    bank = cast.SLOTS[5]
    data = bytearray()
    for direction in range(8):
        for step in (0, 1):
            frame = actors.walk(rider, direction, step)
            if (frame.size != (32, 48) or frame.info['offset'] != (-16, -40)
                    or frame.getbbox()[1] < 8 or frame.info['palette_id'] != 5):
                raise ValueError('Unexpected bicycle cel')
            slot, rows = cast.original(frame, (0, 8, 32, 48))
            assert slot == bank
            # Shade the whole pose before splitting it into 32x32 and
            # 32x8 hardware sprites, including along the wheel seam.
            tones = sprites.shades(b''.join(rows), actors.base_palettes[5], 32, 40)
            for top, height in ((0, 32), (32, 8)):
                data.extend(cast._tiles(rows, 0, top, 4, height//8))
                data.extend(sprites.tone_tiles(tones[32*top:32*(top+height)], 32, height))
    assert len(data) == 16*960
    lines = ['#pragma once', '#define BIKE_BASE 0x7e0000UL',
             f'#define BIKE_SLOT {bank}', f'#define BIKE_CLERK {shop.npc}',
             f'#define BIKE_PATCH ((const u8 *)(BIKE_BASE+{len(data)}UL))']
    for effect in _sounds():
        assert len(effect) == 96
        data.extend(effect)
    words = dialogue._dictionary(rom)
    # Split the party-size check from the return offer so a solo rider
    # can also give back the item. In both cases the loan is free.
    for name, at in [('WELCOME', 0x27), ('REFUSE', 0xd2), ('RENT', 0xfc),
                     ('LEND', 0x15a), ('RETURN', 0x3fa), ('THANKS', 0x301),
                     ('KEEP', 0x42b)]:
        line = dialogue._read(rom, words, shop.text + at, limit=400, prompt_limit=9)
        if not line or (name in ('WELCOME','RENT','RETURN') and not line.endswith('?')):
            raise ValueError(f'Unreadable bicycle dialogue at {at:#x}')
        if name == 'LEND':
            line += '\nOutside, choose Ride bicycle in the menu. Press F to ring the bell.'
        lines.append(f'#define BIKE_{name} ((const char *)(BIKE_BASE+{len(data)}UL))')
        data.extend(line.encode('ascii') + b'\0')
    if len(data) > 0x20000:
        raise ValueError('Bicycle bank exceeds the mapped cartridge')
    (stage/'bike.bin').write_bytes(data)
    (stage/'bike_data.h').write_text('\n'.join(lines)+'\n', encoding='ascii')
