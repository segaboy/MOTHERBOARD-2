"""Check real board pixels against the US cartridge in both sprite modes.

    python -B port/test_sprite_depth.py GAME ROM NEW_EVIDENCE

No packed guest palettes or tone maps are used as reference inputs.
"""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, unpack_from
import subprocess
import sys

import numpy as np
from PIL import Image

from actors import Actors
from cast import DAY_FLAGS
from night import FIRST_FLAGS
from verify import controls, replay
from world import US_DIGEST, decompress

GROUPS = (2, 1, 3, 474, 202, 199, 450, 448, 449, 432, 451, 452, 31, 37,
          453, 48, 49, 434, 454, 206, 213, 455, 62, 76, 458,
          215, 223, 231, 456, 245, 457,
          117, 459, 271, 460, 328, 461, 462,
          330, 465, 344, 162, 463,
          467, 444, 468, 154, 469, 464,
          178, 470, 171, 471,
          472, 475)


def capture(game, root, label, entry, *, source=False, keys=(), ms=950, position=None):
    out = root / label
    out.mkdir(parents=True, exist_ok=False)
    events = controls(*keys)
    replay(out / 'keys.json', events)
    cmd = [game / 'boothush.exe', '--machine', 'custom', '--strict-full',
           '--board', game / 'Phase-Distorter.bhm', '--images', game / 'images.json',
           '--input', out / 'keys.json', '--coalesce-polls', '--ticks', '100000000',
           '--timeout-ms', '90000', '--until-us', str(ms * 1000),
           '--overlay', f'genesis.work_ram_64k:48:{entry:02x}00{int(source):02x}',
           '--evidence', out / 'run']
    if position is not None:
        save = pack('>16H', 0x5044, *position, 4, 30, 10, 3, 0, 20, 0, 0, 0, 0, 0, 0, 0)
        cmd += ['--overlay', 'pce.cd_work_ram_64k:0:' + save.hex()]
    result = subprocess.run(cmd, capture_output=True, timeout=120)
    (out / 'result.json').write_bytes(result.stdout)
    if result.returncode:
        raise RuntimeError((label, result.stderr[:500], result.stdout[:500]))
    report = json.loads(result.stdout)
    assert report['status'] == 'guest_time_limit' and not report.get('fault')
    assert report['input_accounting']['delivered'] == len(events)
    assert not report['audio']['mix']['clipped']
    with Image.open(out / 'run' / 'frame.ppm') as image:
        assert image.size == (320, 240)
        # Invert nearest-neighbor scanout. Every original row and column
        # survives, including the right and bottom edges.
        rgb = np.asarray(image)
        native = rgb[((np.arange(224)*240+223)//224)[:, None],
                     (np.arange(256)*320+255)//256]
        assert np.array_equal(rgb, native[(np.arange(240)*224//240)[:, None],
                                          np.arange(320)*256//320])
        return native


def tone_offsets(indices, words):
    """Independent pairwise color and run mask, before hardware tiling."""
    edge = np.pad(indices, 4)
    h, w = indices.shape
    ramp = (np.asarray(words,dtype=int)[:, None] >> np.array([0, 5, 10])) & 31
    peak = ramp.max(axis=1)
    # Compare channel ratios without dividing by a black pen.
    scaled = ramp[:,None,:]*peak[None,:,None]
    compatible = (np.abs(scaled-scaled.transpose(1,0,2)).max(axis=2)
                  <= 4*np.maximum.outer(peak,peak))
    compatible &= (np.abs(np.subtract.outer(peak,peak))<=13) & (peak[None,:]>=9)
    compatible[:,0] = False
    def extent(dx, dy):
        same = [compatible[indices,edge[4+d*dy:4+d*dy+h, 4+d*dx:4+d*dx+w]] for d in range(1,5)]
        return np.logical_and.accumulate(same).sum(axis=0, dtype=int)

    top, bottom = extent(0, -1), extent(0, 1)
    left, right = extent(-1, 0), extent(1, 0)
    value = (ramp @ np.array([3, 6, 1]))[indices]
    flat = ((indices == 0) | (peak[indices]<9) | (value >= 290) |
            (top+bottom == 0) | (left+right == 0) | (top+bottom+left+right < 4))
    light = 2*(bottom-top)+right-left
    return np.select([flat, light > 3, light < -4, light < -1], [0, 2, -3, -1], default=0)


def opponent(rom, group):
    """Decode planar tiles directly, independently of the battle importer."""
    roster = unpack_from('<I', rom, 0x10c60d+group*8)[0]-0xc00000
    record = 0x159589 + 94 * unpack_from('<H', rom, roster+1)[0]
    name = ''.join(chr(k-48) for k in rom[record+1:record+26] if k).replace('|', 'Ness')
    index = unpack_from('<H', rom, record+28)[0]
    pointer, shape = unpack_from('<IB', rom, 0xe62ee+5*(index-1))
    nx, ny = {1: (1, 1), 3: (1, 2), 4: (2, 2), 5: (4, 2), 6: (4, 4)}[shape]
    data = decompress(rom, pointer-0xc00000, nx*ny*512)
    bits = np.unpackbits(np.frombuffer(data, np.uint8)).reshape(ny, nx, 4, 4, 2, 8, 2, 8)
    planes = bits.transpose(0, 2, 5, 1, 3, 7, 4, 6).reshape(ny*32, nx*32, 4)
    indices = planes @ np.array([1, 2, 4, 8])
    words = np.frombuffer(rom, '<u2', count=16, offset=0xe6514+32*rom[record+53])
    palette = (words[:, None] >> np.array([0, 5, 10])) & 31
    sprite = np.zeros((*indices.shape, 4), dtype=np.uint8)
    sprite[:, :, :3] = ((palette << 3) | (palette >> 2))[indices]
    sprite[:, :, 3] = (indices != 0)*255
    return name, sprite, tone_offsets(indices, words)


def check(name, original, enhanced, expected, offsets, *, bare=None):
    """All opaque texels must be exact in RGB555 and legal shades in RGB666."""
    mask = expected[:, :, 3] != 0
    src = expected[mask, :3]
    old, new = original[mask], enhanced[mask]
    mismatch = np.count_nonzero((old != src).any(axis=1))
    assert not mismatch, (name, 'RGB555 mismatches', mismatch, len(src))
    if bare is not None:
        for render in (original, enhanced):
            assert np.array_equal(render[~mask], bare[~mask]), (name, 'silhouette or background changed')
    five = (src >> 3).astype(int)
    anchor = (five << 1) | (five >> 4)
    values = np.clip(anchor + offsets[mask, None], 0, 63)
    valid = (values << 2) | (values >> 4)
    mismatch = np.count_nonzero((valid != new).any(axis=1))
    assert not mismatch, (name, 'RGB666 mismatches', mismatch, len(src))
    five_bit_levels = [(i << 3) | (i >> 2) for i in range(32)]
    report = dict(opaque=len(src), source_colors=len(np.unique(src, axis=0)),
                  enhanced_colors=len(np.unique(new, axis=0)),
                  tone_adjusted=int(np.count_nonzero(offsets[mask])),
                  outside_rgb555=int((~np.isin(new, five_bit_levels)).any(axis=1).sum()))
    print(name, report, flush=True)
    return report


def run(game, cartridge, root):
    rom = cartridge.read_bytes()
    if len(rom) == 0x300200:
        rom = rom[512:]
    assert sha256(rom).hexdigest() == US_DIGEST
    records = {}
    actors = Actors(rom)
    for name, start, x, y, direction, flags in [
            ('Day', 0, 1648, 1392, 4, DAY_FLAGS | {517}),
            ('Night', 2, 2552, 524, 0, FIRST_FLAGS)]:
        actors.set_area(x, y, flags)
        sprite = actors.walk(actors.ness, direction)
        dx, dy = sprite.info['offset']
        crop = np.s_[112+dy:112+dy+sprite.height, 128+dx:128+dx+sprite.width]
        source = capture(game, root, name+'-source', start, source=True, ms=3000)
        enhanced = capture(game, root, name+'-enhanced', start, ms=3000)
        pens = np.asarray(sprite.info['pens'])
        offsets = tone_offsets(pens, actors.base_palettes[sprite.info['palette_id']])
        records[name] = check(name, source[crop], enhanced[crop], np.asarray(sprite), offsets)

    # Sample five additional sprite banks, including local palette overrides.
    # Put Ness 40 pixels to the right to expose the entire target.
    flags = DAY_FLAGS | {517}
    placements = list(actors.placements(0, 0, 8192, 10240, flags))
    for ident in (198, 677, 130, 450, 1167):
        n = next(p for p in placements if p.npc == ident)
        name = f'npc-{ident}'
        position = (n.x+40, n.y)
        actors.set_area(*position, flags)
        sprite = actors.walk(n.sprite, n.direction)
        dx, dy = sprite.info['offset']
        crop = np.s_[112+dy:112+dy+sprite.height, 88+dx:88+dx+sprite.width]
        source = capture(game, root, name+'-source', 0, source=True, ms=1100, position=position)
        enhanced = capture(game, root, name+'-enhanced', 0, ms=1100, position=position)
        pens = np.asarray(sprite.info['pens'])
        offsets = tone_offsets(pens, actors.base_palettes[sprite.info['palette_id']])
        records[name] = check(name, source[crop], enhanced[crop], np.asarray(sprite), offsets)

    for index, group in enumerate(GROUPS):
        name, image, shading = opponent(rom, group)
        expected = np.zeros((224, 256, 4), dtype=np.uint8)
        offsets = np.zeros((224, 256), dtype=int)
        h, w = image.shape[:2]
        expected[112-h//2:112+h//2, 128-w//2:128+w//2] = image
        offsets[112-h//2:112+h//2, 128-w//2:128+w//2] = shading
        if group == 450:
            # Both Antoids use a different palette from the guardian.
            _, ant, ant_shading = opponent(rom, 199)
            for left in (52, 172):
                expected[106:138, left:left+32] = ant
                offsets[106:138, left:left+32] = ant_shading
        entry = 4 if group == 474 else (120+index if index >= 40 else 80+index if index >= 19 else 40+index)
        ms = 3000 if entry == 4 else 950
        tag = f'group-{group}-'
        bare = capture(game, root, tag+'bare', entry, ms=ms)
        keys = [(600, 128)]
        enhanced = capture(game, root, tag+'enhanced', entry, keys=keys, ms=ms)
        source = capture(game, root, tag+'source', entry, source=True, keys=keys, ms=ms)
        records[name] = check(name, source, enhanced, expected, offsets, bare=bare)
        if group == 474:
            switch = capture(game, root, tag+'switch', entry, keys=keys+[(830, 1)], ms=ms+500)
            mask = expected[:, :, 3] != 0
            assert np.array_equal(switch[mask], source[mask]), 'viewer sprite color toggle'

    (root / 'sprite-depth.json').write_text(json.dumps(records, indent=2), encoding='ascii')
    assert all(v['enhanced_colors'] > v['source_colors'] and v['outside_rgb555']
               and v['tone_adjusted'] for v in records.values())
    print('PASS - source color, extra tones, unchanged battle silhouettes and sprite toggle.')


if __name__ == '__main__':
    run(*(Path(a).resolve() for a in sys.argv[1:4]))
