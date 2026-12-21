"""Verify the cartridge masks and actual field pixels against the US image.

    python -B port/test_foreground.py GAME ROM NEW_EVIDENCE
"""
import json
from pathlib import Path
import re
from struct import unpack_from
import sys

import numpy as np

from actors import Actors
from cast import DAY_FLAGS
from test_sprite_depth import capture, check, tone_offsets
from world import World


def check_banks(game, world):
    """Read back the encoded masks, including every referenced reflection."""
    data = (game / 'field.bin').read_bytes()
    header = (game / 'atlas.h').read_text()
    offsets = {k: int(v, 16) for k, v in re.findall(r'#define ATLAS_(\w+)_OFF 0x(\w+)UL', header)}
    mapping = [world._word(0x2F101B + group*2) for group in range(32)]
    count = partial = reflected = 0
    for sid in range(20):
        start = offsets['ART'] + 32768*sid
        bank = data[start:start+32768]
        art, blocks = world._load(mapping.index(sid))
        words = {w for tiles, flags in blocks for w in tiles}
        # No descriptors select the upper plane or set bit 13 themselves.
        assert not any(w & 0x2200 for w in words)
        # Use the decoded pens in pixel order, independently of the atlas
        # importer's planar OR, reflection and mask packing.
        for word in set(range(512)) | {w & 0xc1ff for w in words}:
            graphic = word & 511
            key = graphic | ((word >> 5) & 1536)
            slot, = unpack_from('>H', data, offsets['FLIPS'] + 4096*sid + 2*key)
            assert slot < 928 and (slot or not key), (sid, word, slot)
            index = bank[0x7400 + slot]
            bits = np.unpackbits(np.frombuffer(bank, np.uint8, 8, 0x7800 + 8*index))
            upper = art[512+graphic] if graphic < 384 else bytes(64)
            flip = (7 if word & 0x4000 else 0) | (56 if word & 0x8000 else 0)
            expected = bytes(upper[p ^ flip] != 0 for p in range(64))
            assert bits.tobytes() == expected, (sid, word, slot, index)
            count += 1
            if 0 < sum(expected) < 64:
                partial += 1
                reflected += bool(flip)
    assert reflected and partial > reflected
    print(f'PASS - {count} baked tiles, {partial} partial masks including {reflected} reflections.')


def run(game, cartridge, root):
    if any((p / '.git').exists() for p in (root, *root.parents)):
        raise ValueError('Choose an evidence directory outside Git')
    flags = DAY_FLAGS | {517}
    world = World(cartridge.read_bytes(), flags | {49})
    check_banks(game, world)
    actors = Actors(world.rom)
    records = {}

    def sample(name, position, sprite, *, dx=0):
        x, y = position
        left, top = sprite.info['offset']
        left += dx
        terrain, _, mask = world.render(x+left, y+top, *sprite.size, anchor=position, priority=True)
        # The PCE field palette keeps three bits per component.
        ground = (np.asarray(terrain).astype(int) >> 5)*255//7
        pens = np.asarray(sprite.info['pens'])
        overlap = (pens != 0) & (np.asarray(mask) != 0)
        assert bool(overlap.any()) == (name != 'clear'), name
        # A pose on the near side can touch the same graphics with its
        # head. Check the source cell at the feet, including the NPC offset.
        _, cell = world.render(x+dx-4, y-4, 8, 8, anchor=position)
        behind = bool(cell[0] & 1)
        assert behind == (name not in ('clear', 'onett-front', 'twoson-front',
                                       'npc-142', 'npc-1080')), (name, cell[0])
        hidden = overlap & behind
        assert ((pens != 0) & ~hidden).any(), name
        expected = np.array(sprite)
        expected[hidden, 3] = 0
        # Lighting is generated independently for each 32x32 SAT piece.
        # The largest NPC straddles two pieces. Follow the original bounds,
        # before applying occlusion, so covering a pixel never relights it.
        palette = actors.base_palettes[sprite.info['palette_id']]
        offsets = np.zeros(pens.shape, dtype=int)
        xmin, ymin, xmax, ymax = sprite.getbbox()
        for i in range(ymin, ymax, 32):
            for j in range(xmin, xmax, 32):
                rect = np.s_[i:i+32, j:j+32]
                offsets[rect] = tone_offsets(pens[rect], palette)
        crop = np.s_[112+top:112+top+sprite.height, 128+left:128+left+sprite.width]
        source = capture(game, root, name+'-source', 0, source=True, position=position, ms=3000)[crop]
        enhanced = capture(game, root, name+'-enhanced', 0, position=position, ms=3000)[crop]
        for frame in (source, enhanced):
            assert np.array_equal(frame[hidden], ground[hidden]), (name, 'covered pixels')
        records[name] = check(name, source, enhanced, expected, offsets)
        records[name]['covered'] = int(hidden.sum())
        records[name]['in_front'] = int(overlap.sum() - hidden.sum())

    # Sub-tile offsets in both axes exercise the scrolling field, with a
    # clear control to catch masks accidentally applied to ordinary floor.
    for name, x, y in [('clear', 1648, 1392), ('onett-front', 1595, 1610),
                       ('onett-behind', 1635, 1610), ('twoson-behind', 1465, 6530),
                       ('summers', 4435, 2842), ('winters', 499, 2282),
                       ('twoson-front', 1459, 6506), ('fourside', 3107, 4010),
                       ('scaraba', 1203, 4210), ('threed', 5539, 9058)]:
        actors.set_area(x, y, flags)
        sample(name, (x, y), actors.walk(actors.ness, 4))

    # Observe real NPCs at their source positions with Ness clear of them.
    placements = list(actors.placements(0, 0, 8192, 10240, flags))
    for ident in (79, 142, 965, 1080):
        n = next(p for p in placements if p.npc == ident)
        position = n.x+40, n.y
        actors.set_area(*position, flags)
        sample(f'npc-{ident}', position, actors.walk(n.sprite, n.direction), dx=-40)

    (root / 'foreground.json').write_text(json.dumps(records, indent=2), encoding='ascii')
    print(f"PASS - {sum(r['covered'] for r in records.values())} covered and "
          f"{sum(r['in_front'] for r in records.values())} in front in each sprite mode.")


if __name__ == '__main__':
    run(*(Path(a).resolve() for a in sys.argv[1:4]))
