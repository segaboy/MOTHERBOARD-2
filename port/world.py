"""Build-time field importer for the US edition of Phase Distorter.

Adapted from TheRunaway5/Phase-Distorter, copyright 2026 TheRunaway5 (MIT,
see LICENSE-Phase-Distorter.txt). Sources in cpp/src/native/ include
world_map.cpp, world_palettes.cpp, world_scene.cpp, world_movement.cpp,
world_doors.cpp, npcs/map_text.cpp and content_compression.cpp, with
cpp/include/eb/native/detail/content_decoder.hpp. Coordinates follow
cpp/include/eb/debug_destinations.inc and cpp/tools/generate_debug_destinations.py.
The host prepares static assets here. Runtime movement belongs to the guest.
"""

from hashlib import sha256
from struct import unpack_from

from PIL import Image


US_DIGEST = 'a8fe2226728002786d68c27ddddf0b90a894db52e4dfe268fdf72a68cae5f02e'
LANDINGS = {
    'Onett': (2024, 1488), 'Onett Center': (1592, 1616),
    'Bedroom': (8120, 1104), 'Wake': (8136, 1096),
    'Upstairs': (7568, 992), 'Downstairs': (7552, 344),
    'Tracy': (7656, 744), 'Arcade': (7824, 688), 'Library': (7888, 448),
    'Burger Shop': (7552, 456), 'Drug Store': (7912, 1512),
    'Bakery': (7368, 1384), 'Police Station': (7056, 344),
    'Twoson': (1408, 6560), 'Threed': (5536, 9008), 'Saturn Valley': (272, 7776),
    'Fourside': (3040, 4040), 'Winters': (496, 2312), 'Summers': (4432, 2824),
    'Scaraba': (1216, 4208), 'Dalaam': (4560, 3592), 'Deep Darkness': (5632, 7168),
    'Tenda Village': (4512, 7112), 'Lost Underworld': (2600, 2808),
    'Dusty Dunes Desert': (1280, 10008),
}
_CHUNKS = (0x160000, 0x162800, 0x165000, 0x168000, 0x16A800, 0x16D000,
           0x170000, 0x172800, 0x175000, 0x178000)
_REVERSE = bytes(int(f'{n:08b}'[::-1], 2) for n in range(256))


def decompress(data, pos, limit):
    """EarthBound DECOMP including overlapping, reversed and bit-reflected copies."""
    out = bytearray()
    while True:
        cmd = data[pos]
        pos += 1
        if cmd == 255:
            return bytes(out)
        op = cmd >> 5
        count = (cmd & 31) + 1
        if op == 7:
            op = (cmd >> 2) & 7
            count = ((cmd & 3) << 8) + data[pos] + 1
            pos += 1
        if len(out) + count * (2 if op == 2 else 1) > limit:
            raise ValueError('Resource exceeds output limit')
        if op == 0:
            out += data[pos:pos+count]
            pos += count
        elif op in (1, 2):
            out += data[pos:pos+op] * count
            pos += op
        elif op == 3:
            out.extend((data[pos] + i) & 255 for i in range(count))
            pos += 1
        else:
            src = (data[pos] << 8) | data[pos+1]
            pos += 2
            for _ in range(count):
                if not 0 <= src < len(out):
                    raise ValueError('Invalid DECOMP reference')
                val = out[src]
                out.append(_REVERSE[val] if op == 5 else val)
                src += -1 if op == 6 else 1


def _graphic(data, start):
    result = bytearray()
    for p in range(start, start + 16, 2):
        a, b, c, d = data[p], data[p+1], data[p+16], data[p+17]
        for n in range(7, -1, -1):
            result.append(((a >> n) & 1) | (((b >> n) & 1) << 1) |
                          (((c >> n) & 1) << 2) | (((d >> n) & 1) << 3))
    return bytes(result)


def _rgb(word):
    return bytes((v << 3) | (v >> 2) for v in (word & 31, word >> 5 & 31, word >> 10 & 31))


class World:
    """Headerless US game. Event flags are a set of 1-based flag numbers."""

    def __init__(self, rom, flags=()):
        if len(rom) == 0x300200:
            rom = rom[512:]
        if len(rom) != 0x300000 or sha256(rom).hexdigest() != US_DIGEST:
            raise ValueError('Expected the US EarthBound image accepted by Phase Distorter v0.5')
        self.rom = rom
        self.flags = frozenset(flags)
        self._sets = {}

    def _word(self, pos):
        return unpack_from('<H', self.rom, pos)[0]

    def _pointer(self, pos):
        off = unpack_from('<I', self.rom, pos)[0] - 0xC00000
        if not 0 <= off < len(self.rom):
            raise ValueError(f'Invalid content pointer at {pos:X}')
        return off

    def sector(self, x, y):
        if not 0 <= x < 8192 or not 0 <= y < 10240:
            return -1, -1
        return divmod(self.rom[0x17A800 + (y // 128) * 32 + x // 256], 8)

    def _load(self, group):
        i = self._word(0x2F101B + group * 2)
        if i not in self._sets:
            raw = decompress(self.rom, self._pointer(0x2F105B + 4*i), 0x7001)
            if len(raw) < 0x7000:
                raise ValueError('Truncated map graphics')
            art = [_graphic(raw, pos) for pos in range(0, 0x7000, 32)]
            raw = decompress(self.rom, self._pointer(0x2F10AB + 4*i), 960*32)
            selectors = self._pointer(0x2F117B + 4*i)
            blocks = []
            for n in range(len(raw)//32):
                pos = 0x180000 + self._word(selectors + 2*n)
                blocks.append((unpack_from('<16H', raw, 32*n), self.rom[pos:pos+16]))
            # Copy sequentially, preserving dependencies between event substitutions.
            pos = 0x100000 + self._word(0x101598 + 2*i)
            while condition := self._word(pos):
                count = self._word(pos + 2)
                pos += 4
                if ((condition & 0x7FFF) in self.flags) == bool(condition & 0x8000):
                    for k in range(pos, pos + 4*count, 4):
                        dest, source = unpack_from('<HH', self.rom, k)
                        blocks[dest] = blocks[source]
                pos += 4*count
            self._sets[i] = art, blocks
        return self._sets[i]

    def palette(self, group, variant, events=True):
        pos = self._pointer(0x2F10FB + 4*group) + 192*variant
        seen = set()
        while events and (rule := self._word(pos)):
            if ((rule & 0x7FFF) in self.flags) != (rule > 0x8000):
                break
            if pos in seen:
                raise ValueError('Cyclic map palette')
            seen.add(pos)
            pos = (pos & 0xFF0000) | self._word(pos + 32)
        return [b'\0\0\0' if i % 16 == 0 else _rgb(self._word(pos + 2*i))
                for i in range(96)]

    def block_id(self, x, y):
        """Return a 32 by 32 pixel block ID at a block coordinate."""
        i = (y >> 3) * 256 + x
        high = self.rom[_CHUNKS[8 + ((y >> 2) & 1)] + i]
        return self.rom[_CHUNKS[y & 7] + i] | (((high >> (2*(y & 3))) & 3) << 8)

    def render(self, x, y, w, h, *, anchor=None, priority=False, events=True, variant=None):
        """Return RGB and row-major collision bytes per tile (solid = flags & 0xC0).

        x/y are the absolute top left in pixels. If that corner is unaligned,
        each collision sample uses the center of its output 8x8 square.
        Use a fixed world-space anchor to hold a palette and tileset stable.
        priority=True also returns a PIL L mask of opaque foreground pixels.
        events=False skips palette substitution for an unshaded preview.
        """
        if w <= 0 or h <= 0:
            raise ValueError('Positive dimensions required')
        group, pal = self.sector(*(anchor or (x+w//2, y+h//2)))
        if group < 0:
            raise ValueError('Place the map anchor inside the world')
        art, blocks = self._load(group)
        colors = self.palette(group, pal if variant is None else variant, events)
        rgb = Image.new('RGB', (w, h))
        mask = Image.new('L', (w, h)) if priority else None
        cache = {}
        columns = (w+7)//8
        collisions = bytearray([0xC0]) * (columns * ((h+7)//8))
        for ty in range(y//8, (y+h+7)//8):
            for tx in range(x//8, (x+w+7)//8):
                dx, dy = tx*8-x, ty*8-y
                if self.sector(tx*8, ty*8)[0] != group:
                    continue
                tiles, flags = blocks[self.block_id(tx//4, ty//4)]
                tile = (ty & 3)*4 + (tx & 3)
                cx, cy = (dx + 3)//8, (dy + 3)//8
                if 0 <= cx < columns and 0 <= cy < (h+7)//8:
                    collisions[cy*columns+cx] = flags[tile]
                word = tiles[tile]
                if word not in cache:
                    idx = word & 1023
                    start = ((word >> 10 & 7) - 2) * 16
                    pixels = art[idx]
                    flip = 0
                    if word & 0xC000:
                        flip = (7 if word & 0x4000 else 0) | (56 if word & 0x8000 else 0)
                        pixels = bytes(pixels[i ^ flip] for i in range(64))
                    data = b''.join(colors[start + p] for p in pixels)
                    part = Image.frombytes('RGB', (8, 8), data)
                    fg = None
                    if priority and idx < 384:
                        # The high-priority plane has its own transparent
                        # pens. The base art also includes the ground below.
                        above = art[512 + idx]
                        fg = Image.frombytes('L', (8, 8), bytes(
                            255 if above[i ^ flip] else 0 for i in range(64)))
                    cache[word] = part, fg
                part, fg = cache[word]
                rgb.paste(part, (dx, dy))
                if fg is not None:
                    mask.paste(fg, (dx, dy))
        result = rgb, bytes(collisions)
        return result + (mask,) if priority else result

    def doors(self):
        """Yield (from_x, from_y, to_x, to_y) pixels for normal door cells.

        These are static links. Check story permission separately if needed.
        """
        for index in range(1280):
            pos = self._pointer(0x100000 + index * 4)
            count = self._word(pos)
            for j in range(count):
                y, x, kind, ref = unpack_from('<BBBH', self.rom, pos + 2 + j*5)
                if kind != 2:
                    continue
                base = 0xF0000 + (ref & 0x7FFF)
                # Three cells have pointers into the middle of records. In
                # those cases the dialogue field cannot be a ROM address
                # or null, and parsing the remainder as x/y would invent a
                # destination absent from the upstream entrance catalogue.
                script, dy, dx = unpack_from('<I2xHH', self.rom, base)
                if script and not 0xC00000 <= script < 0xF00000:
                    continue
                tx, ty = (dx + int((dy >> 14) != 2))*8, (dy & 0x3FFF)*8
                if tx < 8192 and ty < 10240:
                    yield ((index%32*32 + x)*8, (index//32*32 + y)*8, tx, ty)
