"""Import US field artwork and NPC placements using Phase Distorter's native format.

Port of cpp/src/native/{sprite_resources,sprite_appearance,world_palettes,
npc_catalog,world_party}.cpp by TheRunaway5, MIT, copyright 2026. Artwork
and NPC data come exclusively from the caller's headerless US game image.
"""

from dataclasses import dataclass
from struct import unpack_from

from PIL import Image


@dataclass(frozen=True)
class Placement:
    npc: int
    x: int
    y: int
    tileset: int
    kind: int  # 1 person, 2 item box, 3 object
    sprite: int
    direction: int
    script: int
    flag: int
    appearance: int  # 0 always, 1 flag clear, 2 flag set
    text: int
    argument: int


def _rgba(color, opaque):
    rgb = ((color >> shift) & 31 for shift in (0, 5, 10))
    return tuple((c << 3) | (c >> 2) for c in rgb) + (255 if opaque else 0,)


def _average(words):
    colors = [word for word in words if word & 0x7fff]
    if not colors:
        return (65535,) * 3
    return tuple(sum((color >> shift) & 31 for color in colors) * 8 // len(colors)
                 for shift in (0, 5, 10))


def _tint(color, scale):
    src = tuple((color >> (5 * i)) & 31 for i in range(3))
    if src[0] == src[1] == src[2]:
        scale = (sum(scale) // 3,) * 3
    return sum(min(c + 6, max(c - 6, c * scale[i] >> 8)) << (5 * i)
               for i, c in enumerate(src))


class Actors:
    """Read ROM sprites by group and pose. Directions start north, clockwise."""

    def __init__(self, rom):
        if len(rom) != 0x300000:
            raise ValueError("Expected a headerless US EarthBound image")
        self.rom = rom
        self.groups = [self._pointer(0x2f133f + 4 * i) for i in range(464)]
        starts = sorted(set(self.groups) | {0x2f4a40})
        self._counts = {a: (b - a - 9) // 2 for a, b in zip(starts, starts[1:])}
        self.ness = self.party_sprite(1)
        self.base_palettes = [unpack_from('<16H', rom, 0x30000 + 32 * p)
                              for p in range(8)]
        self.reset_palette()

    def _pointer(self, addr):
        offset = unpack_from('<I', self.rom, addr)[0] - 0xc00000
        if offset < 0 or offset >= len(self.rom):
            raise ValueError(f"Invalid actor resource pointer at {addr:#x}")
        return offset

    def _word(self, addr):
        return unpack_from('<H', self.rom, addr)[0]

    def _palette(self, palettes):
        self.palettes = [[_rgba(color, i != 0) for i, color in enumerate(row)]
                         for row in palettes]

    def reset_palette(self):
        """Restore the eight standard sprite palettes, with no local tint."""
        self._palette(self.base_palettes)

    def set_area(self, x, y, flags=frozenset()):
        """Use local tint and palette 4 substitution. Coordinates are world pixels."""
        if not (0 <= x < 8192 and 0 <= y < 10240):
            raise ValueError("Actor palette position beyond map")
        sector = self.rom[0x17a800 + (y >> 7) * 32 + (x >> 8)]
        addr = self._pointer(0x2f10fb + 4 * (sector >> 3)) + 192 * (sector & 7)
        seen = set()
        while addr not in seen:
            seen.add(addr)
            raw = unpack_from('<96H', self.rom, addr)
            flag = raw[0] & 0x7fff
            if not raw[0] or bool(flag and flag in flags) != (raw[0] > 0x8000):
                break
            addr = (self._pointer(0x2f10fb) & 0xff0000) | raw[16]
        else:
            raise ValueError("Cyclic area palette")
        ref = _average(unpack_from('<96H', self.rom, self._pointer(0x2f10ff)))
        ratio = tuple((a & 255) * 256 // r if r else 65535
                      for a, r in zip(_average(raw), ref))
        colors = self.base_palettes.copy()
        if max(ratio) <= 256:
            colors = [[_tint(c, ratio) for c in row] for row in colors]
        override = raw[32]
        if 2 <= override < 8:
            colors[4] = raw[16*(override-2):16*(override-1)]
        elif 8 <= override < 16:
            colors[4] = colors[override - 8]
        self._palette(colors)

    def party_sprite(self, member):
        """Initial sprite from the 1-based party table (1 = Ness)."""
        if not 1 <= member <= 17:
            raise IndexError(member)
        return self._word(0x3e012 + 8 * (member - 1))

    def count(self, sprite):
        if not 0 <= sprite < len(self.groups):
            raise IndexError(sprite)
        return self._counts[self.groups[sprite]]

    def walk(self, sprite, direction, step=0, *, sink=0):
        """Return either walk phase for N, NE, E, SE, S, SW, W, NW (0..7)."""
        if not 0 <= direction < 8:
            raise ValueError("Unknown facing")
        eight = self.count(sprite) >= 16
        indices = (0, 4, 1, 5, 2, 6, 3, 7) if eight else (0, 0, 1, 2, 2, 2, 3, 0)
        pose = indices[direction] * 2 + (step & 1)
        return self.frame(sprite, pose, eight=eight, sink=sink)

    def frame(self, sprite, pose, *, eight=None, sink=0):
        """Decode a pose into RGBA. Add image.info['offset'] to its world anchor."""
        count = self.count(sprite)
        if not 0 <= pose < count or sink not in (0, 1, 2):
            raise ValueError(f"Invalid pose or surface for sprite {sprite}")
        if eight is None:
            eight = count == 16
        data = self.rom
        group = self.groups[sprite]
        h, w, shape, attr, bank = unpack_from('<4B4xB', data, group)
        w, h = (w >> 4) * 8, h * 8
        ref = self._word(group + 9 + 2 * pose)
        graphics = ((bank - 0xc0) << 16) | (ref & (0xfffe if eight else 0xfff0))
        if not w or not h or graphics < 0 or graphics + w*h//2 > len(data):
            raise ValueError(f"Invalid sprite graphics {sprite}/{pose}")
        # SNES 4bpp planar tiles. Anchor odd tile heights at the canvas bottom.
        canvas = Image.new('L', ((w + 15) & ~15, (h + 15) & ~15))
        pixels = canvas.load()
        drop = 0 if ref & 2 else sink * 8
        for y in range(max(0, h-drop)):
            row = graphics + (y >> 3) * (w >> 3) * 32 + 2 * (y & 7)
            for x in range(0, w, 8):
                a, b, c, d = unpack_from('<BB14xBB', data, row)
                for j in range(8):
                    bit = 7 - j
                    pixels[x+j, y + (h & 15) + drop] = (
                        ((a >> bit) & 1) | (((b >> bit) & 1) << 1) |
                        (((c >> bit) & 1) << 2) | (((d >> bit) & 1) << 3))
                row += 32
        # Each shape has two authored layouts. Resolve mirrored piece offsets
        # and per-piece flips before first-opaque selection at overlapping pixels.
        shape_addr = self._pointer(0x42b0d + 4 * shape)
        parts = data[shape_addr]
        table = shape_addr + 2 + (ref & 1) * parts * 5
        if not 1 <= parts <= 64:
            raise ValueError("Invalid shape")
        pieces = [unpack_from('<bxBbB', data, table + i * 5) for i in range(parts)]
        left = min(p[2] for p in pieces)
        top = min(p[0] for p in pieces)
        right = max(p[2] for p in pieces) + 16
        bottom = max(p[0] for p in pieces) + 16
        out = Image.new('L', (right-left, bottom-top))
        for i in reversed(range(parts)):
            dy, flips, dx, _ = pieces[i]
            x, y = i * 16 % canvas.width, i * 16 // canvas.width * 16
            part = canvas.crop((x, y, x+16, y+16))
            if flips & 0x40:
                part = part.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            if flips & 0x80:
                part = part.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            out.paste(part, (dx-left, dy-top), part.point([0] + [255] * 255))
        palette = self.palettes[(attr >> 1) & 7]
        image = Image.new('RGBA', out.size)
        image.putdata([palette[i] for i in out.tobytes()])
        image.info['offset'] = (left, top)
        # Keep the cartridge pen even when two inks happen to match.
        image.info['pens'] = out
        image.info['palette_id'] = (attr >> 1) & 7
        return image

    def placements(self, x, y, w, h, flags=None, *, tileset=None):
        """Yield authored NPCs. flags=None includes mutually exclusive variants.

        Pass a collection of active 1-based flags to resolve initial visibility.
        Coordinates denote the anchor, before any scripted NPC movement.
        """
        for cy in range(max(0, y // 256), min(40, (y+h+255) // 256)):
            for cx in range(max(0, x // 256), min(32, (x+w+255) // 256)):
                start = self._word(0xf61e7 + (cy * 32 + cx) * 2)
                if not start:
                    continue
                start |= 0xf0000
                count = self._word(start)
                if start < 0xf6be7 or start + 2 + 4 * count > 0xf8985:
                    raise ValueError("Invalid NPC cell")
                for i in range(count):
                    npc, dy, dx = unpack_from('<HBB', self.rom, start + 2 + 4 * i)
                    px, py = cx * 256 + dx, cy * 256 + dy
                    if not (x <= px < x+w and y <= py < y+h):
                        continue
                    area = self.rom[0x17a800 + (py >> 7) * 32 + cx] >> 3
                    if tileset is not None and area != tileset:
                        continue
                    if npc >= 1584:
                        raise ValueError("Invalid NPC index")
                    fields = unpack_from('<BHBHHBII', self.rom, 0xf8985 + 17 * npc)
                    obj = Placement(npc, px, py, area, *fields)
                    if flags is not None and obj.appearance:
                        is_set = bool(obj.flag and obj.flag in flags)
                        if is_set != (obj.appearance == 2):
                            continue
                    yield obj
