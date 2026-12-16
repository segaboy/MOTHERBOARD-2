"""Pack a magnified inspection set for the guest. Both sides use the same SAT tiles."""
import json
from PIL import Image
import battle, cast, sprites
from actors import Actors


def samples(rom):
    actor = Actors(rom)
    actor.set_area(1648, 1392, cast.DAY_FLAGS | {517})

    def pose(name, ident):
        art = actor.walk(ident, 4)
        bank = art.info['palette_id']
        pens = art.info['pens']
        colors = [sum((v >> 3) << (5*j) for j, v in enumerate(c[:3]))
                  for c in actor.palettes[bank]]
        return name, pens, colors, actor.base_palettes[bank]

    yield pose('Ness', actor.ness)
    for group in (474, 448, 432, 449, 450, 2, 1, 3, 202, 199, 451, 452, 31, 37):
        name, _, palette, w, h, raw = battle._enemy(rom, group)
        yield name, Image.frombytes('L', (w, h), bytes(raw)), palette, palette
    for ident, name in ((7, 'Ness on a bicycle'), (40, 'King'), (44, 'Pokey'), (45, 'Picky'),
                        (143, 'Photographer'), (437, 'Ness in pajamas')):
        yield pose(name, ident)


def export(rom, stage):
    data = bytearray()
    lines = ['static const Gallery gallery[] = {']
    for name, pens, palette, shape_colors in samples(rom):
        tone = sprites.shades(pens.tobytes(), shape_colors, *pens.size)
        opaque = [(palette[p] & 32767, t) for p,t in zip(pens.tobytes(), tone) if p]
        source = {rgb for rgb,_ in opaque}
        def channel(v, t):
            return min(63, max(0, (v << 1) + (v >> 4) + (0,-3,-1,2)[t]))
        mixed = {tuple(channel((c >> s) & 31, t) for s in (0,5,10)) for c,t in opaque}
        # Magnify both the ink and the original per-pixel tone. Recomputing
        # lighting on an enlarged cel would invent detail absent in play.
        bounds = pens.getbbox()
        w, h = pens.crop(bounds).size
        zoom = min(6, 128 // max(w,h)) or 1
        w, h = w * zoom, h * zoom
        cols, rows = (w+31)//32, (h+31)//32
        assert cols <= 4 and rows <= 4 and len(palette) == 16
        width, height = cols*32, rows*32
        def enlarge(img):
            sheet = Image.new('L', (width,height))
            sheet.paste(img.crop(bounds).resize((w,h), Image.Resampling.NEAREST),
                        ((width-w)//2, (height-h)//2))
            return sheet.tobytes()
        lines.append('    {%s,%d,%d,%d,%d,%d,%d,{%s}},' % (
            json.dumps(name), len(data), cols, rows, zoom, len(source), len(mixed),
            ','.join(map(str, palette))))
        data.extend(battle._sprite(enlarge(pens), width, height))
        levels = enlarge(Image.frombytes('L', pens.size, tone))
        for y in range(0,height,32):
            for x in range(0,width,32):
                at = y*width+x
                patch = b''.join(levels[at+i*width:at+i*width+32] for i in range(32))
                data.extend(sprites.tone_tiles(patch,32,32))
    lines.append('};')
    (stage/'gallery_data.h').write_text('\n'.join(lines)+'\n', encoding='ascii')
    (stage/'gallery.bin').write_bytes(data)
