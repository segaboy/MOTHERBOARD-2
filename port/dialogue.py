"""Extract the opening exchange at each US field NPC's talk/check address.

Adapted from TheRunaway5/Phase-Distorter, copyright 2026 TheRunaway5, MIT.
See LICENSE-Phase-Distorter.txt and cpp/src/native/dialogue/{import.cpp,
content_layout.inc,runtime.cpp,substitutions.cpp,substitution_resources.cpp}.
Also generated/us/game/dialogue/commands/{set_argmem,test_has_enough_money,
test_character_has_item}.cpp.
This is a bounded, read-only projection of the dialogue interpreter. Each NPC
starts in the same early Onett state. No quest, item or money effects are
applied to the running game. Prompts requesting decisions end an excerpt.
"""
from pathlib import Path
import re
from struct import unpack_from


NPC_COUNT = 1584
# Select the daytime home and meal responses (94, 209) in addition to the
# encounter and visibility flags used for the field. Never modify the image.
FLAGS = frozenset((19, 94, 209, 304, 375, 422, 469, 517, 530, 531))
_NAMES = {1: "Ness", 2: "Paula", 3: "Jeff", 4: "Poo", 7: "King"}
_STRINGS = {3: "King", 4: "Steak", 5: "Rockin", 8: "Ness", 30: "Paula",
            52: "Jeff", 74: "Poo"}
# Adjacent blocks in the US content layout, excluding holes, dictionary and
# code. Each tuple is a half-open range of offsets in the headerless image.
_RANGES = ((0x50000, 0x57FC1), (0x58000, 0x5FFEC), (0x60000, 0x67EEC),
           (0x68000, 0x6FFE3), (0x70000, 0x77F00), (0x78000, 0x7FF40),
           (0x80000, 0x87F23), (0x88000, 0x8BC2D), (0x8D9ED, 0x8FFF3),
           (0x90000, 0x97FB3), (0x98000, 0x9FF2F), (0x2F4E20, 0x2FA37A),
           (0x2FA3B6, 0x2FA6D3), (0x2FA6EB, 0x2FA70F))


def _plain(data):
    return ''.join(chr(v - 0x30) if 0x50 <= v <= 0xAE else ' ' for v in data)


def _dictionary(rom):
    words = []
    for pointer in unpack_from('<768I', rom, 0x8CDED):
        start = pointer - 0xC00000
        if not 0x8BC2D <= start < 0x8CDED:
            raise ValueError('Bad US dialogue dictionary pointer')
        end = rom.index(b'\0', start, 0x8CDED)
        words.append(_plain(rom[start:end]))
    return words


def _excerpt(text, limit):
    # The US font uses @ as a speech bullet. The caller does its own layout.
    text = text.translate(str.maketrans({'@': ' ', '`': "'", '<': '"', '>': '"'}))
    text = ' '.join(text.split())
    text = re.sub(r' +([.,?!;:)])', r'\1', text)
    text = re.sub(r'\( +', '(', text)
    if not re.search('[a-zA-Z]', text):
        return ''
    if len(text) > limit or text.endswith(','):
        endings = re.finditer(r'''[.!?]+["')]*(?=\s|$)''', text)
        end = max((m.end() for m in endings if m.end() <= limit-2), default=0)
        text = text[:end] if end else text[:limit-5].rsplit(' ', 1)[0] + '...'
    if text.count('"') % 2:
        text += '"'
    if text.count('(') > text.count(')'):
        text += ')'
    return text[:limit]


# Counts following a selector, for side effects which don't supply text.
_SKIP = {
    0x18: {0: 0, 1: 1, 2: 0, 3: 1, 4: 0, 5: 2, 6: 0, 0x0A: 0},
    0x1F: {0: 2, 1: 0, 2: 1, 7: 1, 0x15: 5, 0x16: 3, 0x17: 5,
           0x1A: 3, 0x1B: 2, 0x30: 0, 0x31: 0, 0x50: 0, 0x51: 0,
           0x60: 1, 0x61: 0, 0x62: 1, 0xE4: 3, 0xE5: 1, 0xE6: 2,
           0xE7: 2, 0xE8: 1, 0xE9: 2, 0xEA: 2, 0xEB: 2, 0xEC: 2,
           0xED: 0, 0xEE: 2, 0xEF: 2, 0xF1: 4, 0xF2: 4, 0xF3: 3, 0xF4: 2},
}


def _read(rom, words, entry, argument=0, limit=280, *,
          initial_flags=FLAGS, prompt_limit=4, scene=False, initial_working=0):
    pc = entry - 0xC00000
    end = 0
    stack, flags = [], set(initial_flags)
    working, secondary = initial_working, 0
    saved = backup = (0, 0, 0)
    text = ''
    prompts = 0

    def take(n=1):
        nonlocal pc
        if pc + n > end:
            raise EOFError
        pc += n
        return int.from_bytes(rom[pc-n:pc], 'little')

    def field(address, size=25):
        return _plain(rom[address:address+size].split(b'\0', 1)[0])

    for _ in range(1536):
        if end == 0:
            end = next((b for a, b in _RANGES if a <= pc < b), 0)
            if not end:
                break
        if len(text) > 2 * limit or len(stack) > 12:
            break
        op = take()
        if 0x15 <= op <= 0x17:
            text += words[(op - 0x15) * 256 + take()]
        elif op >= 0x20:
            text += _plain((op,))
        elif op in (0, 1, 3, 0x12, 0x13, 0x14):
            text += ' '
            if op in (3, 0x13, 0x14) and text.strip():
                prompts += 1
                if prompts >= prompt_limit and text.rstrip().endswith(('.', '?', '!', ')', '>')):
                    break
        elif op == 2:
            if not stack:
                break
            pc, end = stack.pop()
        elif op in (4, 5, 6, 7):
            flag = take(2)
            if op == 4:
                flags.add(flag)
            elif op == 5:
                flags.discard(flag)
            elif op == 6:
                dest = take(4)
                if flag in flags:
                    pc, end = dest - 0xC00000, 0
            else:
                working = int(flag in flags)
        elif op in (8, 0x0A):
            dest = take(4)
            if op == 8:
                if not dest:
                    continue
                stack.append((pc, end))
            pc, end = dest - 0xC00000, 0
        elif op == 9:
            count = take()
            dests = [take(4) for _ in range(count)]
            if 1 <= working <= count:
                pc, end = dests[working-1] - 0xC00000, 0
        elif op in (0x0B, 0x0C):
            working = int(((working & 0xFFFF) == take()) == (op == 0x0B))
        elif op == 0x0D:
            argument = secondary if take() else working
        elif op == 0x0E:
            secondary = take() or (argument & 0xFF)
        elif op == 0x0F:
            secondary += 1
        elif op == 0x10:
            take()
        elif op in _SKIP:
            sel = take()
            if op == 0x18 and sel in (0, 4) and text.strip():
                break
            n = _SKIP[op].get(sel)
            if scene and op == 0x1F and sel in (3, 0x13, 0x1E, 0x67):
                # Wait for music, turn a character, remove actor, disable hotspot.
                n = {3: 0, 0x13: 2, 0x1E: 3, 0x67: 1}[sel]
            if n is None:
                break
            take(n)
        elif op == 0x19:
            query = take()
            if query == 0x10:
                working = int((take() or argument) == 1)
            elif query == 0x20:
                working = 1
            elif query in (0x16, 0x19):
                take(2)
                working = 0
            elif scene and query in (0x22, 0x23, 0x24):
                # Queries for character/NPC/sprite directions in cutscenes.
                take(4 if query == 0x22 else 5)
                working = 0
            else:
                break
        elif op == 0x1B:
            sel = take()
            if sel == 0:
                saved = working, argument, secondary
            elif sel == 1:
                working, argument, secondary = saved
            elif sel in (2, 3):
                dest = take(4)
                if (working == 0) == (sel == 2):
                    pc, end = dest - 0xC00000, 0
            elif sel == 4:
                working, argument = argument, working
            elif sel == 5:
                backup = working, argument, secondary
            elif sel == 6:
                working, argument, secondary = backup
        elif op == 0x1D:
            # A solo, healthy party with starter cash and no quest items.
            # Stop before any command that mutates the inventory.
            sel = take()
            if sel == 5:
                take(2)
                working = 0
            elif sel == 0x0D:
                take(2)
                working = int(take() == 0)
            elif sel == 0x14:
                working = int((take(4) or argument) > 20)
            elif sel == 0x15:
                working = take(2)
            elif sel == 0x19:
                working = int(1 < (take() or argument))
            else:
                break
        elif op == 0x1C:
            sel = take()
            if sel in (0, 8, 9, 0x11):
                take()
            elif sel == 1:
                name = _STRINGS.get(take() or argument)
                if not name:
                    break
                text += name
            elif sel == 2:
                ident = take() or argument
                if ident == 255:
                    ident = saved[0]
                if ident in _NAMES:
                    text += _NAMES[ident]
                elif 5 <= ident <= 17:
                    enemy = rom[0x158F23 + 2 * ident + 1]
                    text += field(0x15958A + 94 * enemy)
                else:
                    break
            elif sel == 3:
                text += _plain((take() or argument,))
            elif sel == 5:
                item = take() or argument
                if not 1 <= item < 254:
                    break
                text += field(0x155000 + 39 * item)
            elif sel in (0x0A, 0x0B):
                amount = take(4) or argument
                if amount > 999999:
                    break
                text += ('$' if sel == 0x0B else '') + str(amount)
            else:
                break
        else:
            # Stop at menus, inventory effects, teleports and unknown controls.
            break
    return _excerpt(text, limit)


def export(rombytes, output_header_path):
    """Return a big-endian offset table followed by NUL-terminated ASCII."""
    if len(rombytes) != 0x300000:
        raise ValueError('Expected the headerless US image')
    words = _dictionary(rombytes)
    records = [unpack_from('<B8xII', rombytes, 0xF8985 + 17 * i)
               for i in range(NPC_COUNT)]
    messages = []
    for kind, ptr, arg in records:
        if not ptr or kind == 2:
            messages.append('')
            continue
        try:
            messages.append(_read(rombytes, words, ptr, arg))
        except EOFError:
            messages.append('')
    out = bytearray(4 * NPC_COUNT)
    offsets = {'': 0}
    for i, text in enumerate(messages):
        if text not in offsets:
            offsets[text] = len(out)
            out.extend(text.encode('ascii') + b'\0')
        out[4*i:4*i+4] = offsets[text].to_bytes(4, 'big')
    if len(out) > 160 * 1024:
        raise ValueError('Dialogue exceeds the 160 KiB asset budget')
    Path(output_header_path).write_text(
        '#pragma once\n'
        'static inline const char *dialogue(unsigned npc) {\n'
        '    if (npc >= 1584u) return (const char *)0;\n'
        '    const unsigned char *base = (const unsigned char *)DIALOGUE_BASE;\n'
        '    const unsigned char *p = base + npc * 4u;\n'
        '    unsigned long off = ((unsigned long)p[1] << 16) | ((unsigned long)p[2] << 8) | p[3];\n'
        '    return off ? (const char *)(base + off) : (const char *)0;\n'
        '}\n', encoding='ascii')
    return bytes(out)


def _homecoming(rom, words, flags):
    """Import the Minch family, Buzz Buzz, photographer and library scenes.

    The 68000 plays the movement, lighting and item effects. Read the ROM
    dispatch tables for the possible replies and validate the intervening
    commands so an incompatible layout cannot silently join wrong scenes.
    """
    def line(address, *, initial_flags=flags, **params):
        text = _read(rom, words, address, limit=1400, prompt_limit=28,
                     initial_flags=initial_flags, scene=True, **params)
        if not text:
            raise ValueError(f'Empty homecoming event at {address:#x}')
        return text

    def window(start):
        offset = start - 0xC00000
        if rom[offset-3:offset] != b'\x18\x01\x01':
            raise ValueError(f'Missing dialogue window at {start:#x}')
        return line(start)

    def choices(table):
        if rom[table-2:table] != b'\x09\x02':
            raise ValueError(f'Expected two dialogue branches at {table:#x}')
        return unpack_from('<II', rom, table)

    def receipt(command, item):
        # Both handoffs call the generic "got" message with Ness in
        # argument memory and the awarded item ID in working memory.
        if rom[command:command+4] != bytes((0x1D, 0x0E, 0, item)):
            raise ValueError(f'Unexpected reward at {command:#x}')
        return line(0xC7DCEB, argument=1, initial_working=item)

    understand, explain = choices(0x5F395)
    repeat, finish = choices(0x5F4EC)
    # Key items are separate from snacks. In each scene take the branch
    # for available inventory space, skipping the full-inventory response.
    if rom[finish-0xC00000+6:0x5F503] != bytes.fromhex('1d03ff 1b02 75f5c500'):
        raise ValueError('Unexpected Sound Stone inventory branch')
    librarian = unpack_from('<I', rom, 0xF8985 + 17 * 98 + 9)[0]
    accept, decline = choices(0x7328E)
    if (choices(0x732D4) != (accept, decline) or
            rom[accept-0xC00000:0x732EA] != bytes.fromhex('1d03ff 1b02 a733c700')):
        raise ValueError('Unexpected library loan choices')
    # The original X-button and physical controller directions do not apply.
    loan, marker, _ = line(0xC732EA).partition('Pressing the X Button')
    if not marker:
        raise ValueError('Missing Town Map controls')
    loan += 'Press R or Back on your controller to see the map.'
    return (
        line(0xC5EF3E),                # 7  Aloysius, before the boys go upstairs
        window(0xC5EFB5),              # 8  loan
        window(0xC5F097),              # 9  Lardna
        window(0xC5F112),              # 10 swat
        window(0xC5F21F),              # 11 fallen Buzz Buzz
        window(0xC5F27D),              # 12 first question
        line(understand),              # 13 second question
        line(finish)+' '+line(0xC5F503), # 14 farewell with room for the Stone
        receipt(0x5F547, 0xC4),        # 15 Sound Stone receipt
        line(explain),                 # 16 first answer No, ask again
        line(repeat),                  # 17 second answer Yes, ask first again
        line(0xC7AB88),                # 18 photographer, after camera setup
        window(0xC7AC5E),              # 19 after shutter
        line(librarian),               # 20 map loan prompt
        loan,                          # 21 borrow and explain controls
        line(decline),                 # 22 ask again
        line(librarian, initial_flags=flags | {511}), # 23 already borrowed
        receipt(0x73399, 0xCA),        # 24 Town Map receipt
    )


def export_night(rombytes, header_path):
    """Store the first-night branch separately, including the second wake-up.

    Door actor 22 has no Talk address. The authored knocking event at C5E7AC
    removes the door, creates actor 17 and calls his dialogue at C5E80A.
    Resolve that call so either interaction can present the opening exchange.
    """
    from actors import Actors

    words = _dictionary(rombytes)
    after_noise = {471}
    after_hill = after_noise | {472, 474}
    after_sleep = (after_hill - {474}) | {295, 469, 530, 473, 468, 749}
    answered = (after_sleep - {295, 473}) | {97, 301, 467, 531}
    searching = answered | {96, 466}
    events = {14: after_sleep, 17: answered, 18: searching, 19: searching,
              20: answered, 22: answered, 25: after_sleep, 124: searching,
              148: after_hill}
    after_swat = searching | {104, 107, 303}
    repeats = {14: searching, 15: after_noise, 17: searching, 22: searching,
               44: after_swat, 45: after_swat,
               155: after_hill, 161: after_hill}
    # Scripted scenes have no permanent NPC address. Each entry points just
    # after OPEN_WINDOW in the original Eevent0 / Onett2 dialogue blocks.
    scenes = (
        0xC5E9B6,  # King runs home
        0xC5EA55,  # buzzing sound
        0xC5EB0E,  # visitor from the future
        0xC5EE5B,  # joins the party
        0xC5EE91,  # Pokey reacts
        0xC67513,  # Starman Jr. challenge
        0xC675CB,  # Buzz Buzz after the Starman fight
    )
    # Two NPC tables, then the scene table. Use 16-bit big-endian offsets
    # within this bank, independent of the original SNES pointers.
    homecoming = _homecoming(rombytes, words, searching)
    scene_count = len(scenes) + len(homecoming)
    out = bytearray(4 * NPC_COUNT + 2 * scene_count)
    offsets = {'': 0}

    def store(slot, text):
        if text not in offsets:
            offsets[text] = len(out)
            out.extend(text.encode('ascii') + b'\0')
        out[slot*2:slot*2+2] = offsets[text].to_bytes(2, 'big')

    actors = Actors(rombytes)
    for row in actors.placements(0, 0, 8192, 10240):
        if row.kind == 2 or not (row.tileset in (1, 12, 16) or 44 <= row.npc <= 57):
            continue
        npc, addr = row.npc, row.text
        if npc == 22:
            if rombytes[0x5E80A] != 8:
                raise ValueError('Expected a call in the US knocking event')
            addr = unpack_from('<I', rombytes, 0x5E80B)[0]
        if not addr:
            continue
        for bank, flags in enumerate((events.get(npc, ()), repeats.get(npc))):
            if flags is None:
                continue
            try:
                # Dialogue with a story choice should reach the question.
                # The longest speech here is Pokey asking for help.
                story = npc in (14, 15, 17, 19, 22, 124, 148, 161)
                text = _read(rombytes, words, addr, row.argument,
                             limit=950 if story else 280, initial_flags=flags,
                             prompt_limit=24 if story else 4, scene=True)
            except EOFError:
                continue
            store(bank * NPC_COUNT + npc, text)
    for i, entry in enumerate(scenes):
        if rombytes[entry-0xC00003:entry-0xC00000] != b'\x18\x01\x01':
            raise ValueError(f'Invalid opening event address {entry:#x}')
        text = _read(rombytes, words, entry, limit=1400, prompt_limit=28,
                     initial_flags=searching, scene=True)
        if not text:
            raise ValueError(f'No dialogue at event address {entry:#x}')
        store(2 * NPC_COUNT + i, text)
    for i, text in enumerate(homecoming, len(scenes)):
        store(2 * NPC_COUNT + i, text)
    if len(out) > 40 * 1024:
        raise ValueError('Night dialogue exceeds the 40 KiB asset budget')
    Path(header_path).write_text(
        '#pragma once\n'
        'static inline const char *night_lookup(unsigned npc, unsigned alternate) {\n'
        f'    if (npc >= 1584u || alternate > 2u || (alternate == 2u && npc >= {scene_count}u)) return (const char *)0;\n'
        '    const unsigned char *base = (const unsigned char *)NIGHT_DIALOGUE_BASE;\n'
        '    const unsigned char *p = base + 2u * (npc + alternate * 1584u);\n'
        '    unsigned off = ((unsigned)p[0] << 8) | p[1];\n'
        '    return off ? (const char *)(base + off) : (const char *)0;\n'
        '}\n'
        'static inline const char *night_dialogue(unsigned npc) {\n'
        '    return night_lookup(npc, 0);\n'
        '}\n'
        'static inline const char *night_repeat(unsigned npc) {\n'
        '    return night_lookup(npc, 1);\n'
        '}\n'
        'static inline const char *night_event(unsigned index) {\n'
        '    return night_lookup(index, 2);\n'
        '}\n', encoding='ascii')
    return bytes(out)
