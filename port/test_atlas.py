"""Optional host-side reference test. Requires a native Clang or GCC.

Run 'python test_atlas.py PATH_TO_ROM --cc clang' from the port directory.
The compiler runs in a temporary directory. Game data travels in anonymous
pipes and never becomes part of the test program or the generated C header.
"""
import argparse
import hashlib
import os
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from atlas import build
from world import World, _graphic


_READER = r"""
#include <stdint.h>
#include <stdio.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
static uint8_t data[2097152];
#define ATLAS_BASE ((uintptr_t)data)
#include "atlas.h"

int main(void) {
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    if (fread(data, 1, ATLAS_BYTES, stdin) != ATLAS_BYTES) return 1;
    if (atlas_inside(-1,0) || atlas_inside(0,10240) ||
        atlas_tile(8192,0) || atlas_collision(0,-1) != 192) return 2;
    for (unsigned i=0; i<ATLAS_DOOR_COUNT; ++i) {
        const AtlasDoor *d = ATLAS_DOORS+i;
        if (atlas_door(d->x+5,d->y+6) != d || !atlas_inside(d->tx,d->ty)) return 3;
    }
    for (unsigned i=0; i<ATLAS_LANDING_COUNT; ++i) {
        const AtlasLanding *l = ATLAS_LANDINGS+i;
        if (!atlas_inside(l->x,l->y)) return 4;
    }
    static uint8_t row[1024*8];
    for (int y=0; y<10240; y+=8) {
        for (int x=0; x<8192; x+=8) {
            unsigned t=atlas_tile(x,y), g=atlas_group(x,y), v=atlas_variant(x,y);
            unsigned b=atlas_baked(g,t);
            uint8_t *p = row+x;
            p[0]=g; p[1]=v; p[2]=t>>8; p[3]=(uint8_t)t; p[4]=atlas_collision(x,y);
            p[5]=b>>8; p[6]=(uint8_t)b; p[7]=atlas_tileset(g);
            if (atlas_art(g,b)-ATLAS_ART != (atlas_tileset(g)*1024+b)*32) return 5;
            if (atlas_palette(g,v)-ATLAS_PALETTES != (g*8+v)*96) return 6;
        }
        if (fwrite(row,1,sizeof row,stdout) != sizeof row) return 7;
    }
    return 0;
}
"""


def run(rom, cc):
    if not __debug__:
        raise RuntimeError('Do not run this test with assertions disabled')
    flags = {19, 304, 375, 422, 469, 530, 531}
    world = World(rom, flags)
    data, header = build(rom, flags)
    offsets = {name: int(value, 16) for name, value in
               re.findall(r'#define ATLAS_(\w+)_OFF 0x([0-9a-f]+)', header)}
    host = bytearray(data)
    if sys.byteorder == 'little':
        # Only the host copy needs native-endian words. Raw planar art,
        # collision masks, sector and group tables are byte arrays.
        segments = list(offsets.items()) + [('END', len(data))]
        for (name, a), (_, b) in zip(segments, segments[1:]):
            if name not in ('ART', 'COLLISIONS', 'GROUPS', 'SECTORS'):
                host[a:b:2], host[a+1:b:2] = data[a+1:b:2], data[a:b:2]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp/'atlas.h').write_text(header, encoding='ascii')
        (tmp/'check.c').write_text(_READER, encoding='ascii')
        binary = tmp / ('check.exe' if os.name == 'nt' else 'check')
        subprocess.run([cc, '-std=c99', '-Wall', '-Werror', '-O2', 'check.c',
                        '-o', str(binary)], cwd=tmp, check=True)
        rows = subprocess.run([str(binary)], cwd=tmp, check=True, input=host,
                              stdout=subprocess.PIPE, timeout=60).stdout
    assert len(rows) == 8192*1280
    tested_tiles = set()
    tested_palettes = set()
    for y in range(320):
        for x in range(256):
            group, variant = world.sector(x*32, y*32)
            sid = world._word(0x2F101B + group*2)
            art, blocks = world._load(group)
            descriptors, flags = blocks[world.block_id(x, y)]
            if (group, variant) not in tested_palettes:
                tested_palettes.add((group, variant))
                pos = offsets['PALETTES'] + (group*8+variant)*192
                colors = struct.unpack_from('>96H', data, pos)
                for color, (r, g, b) in zip(colors, world.palette(group, variant)):
                    assert color == (g // 32)*64 + (r // 32)*8 + b // 32
            for i in range(16):
                pos = ((y*4+i//4)*1024 + (x*4+i%4))*8
                g, v, t, c, baked, s = struct.unpack_from('>BBHBHB', rows, pos)
                assert (g, v, t, c, s) == (group, variant, descriptors[i], flags[i], sid), (x,y,i)
                key = (sid, t & 0xC3FF, baked)
                if key not in tested_tiles:
                    tested_tiles.add(key)
                    flip = (7 if t & 0x4000 else 0) | (56 if t & 0x8000 else 0)
                    expected = bytes(art[t & 1023][j ^ flip] for j in range(64))
                    assert _graphic(data, offsets['ART'] + sid*32768 + baked*32) == expected, key
    links = list(world.doors())
    assert len(links) == 1072
    # The 841 Entrance records in cpp/include/eb/debug_destinations.inc
    # at TheRunaway5/Phase-Distorter d6b5802 reduce to 838 distinct targets.
    # Their digest catches misaligned records even when x/y remain in bounds.
    targets = sorted(set((tx, ty) for x, y, tx, ty in links))
    digest = hashlib.sha256(b''.join(struct.pack('>HH', *xy) for xy in targets))
    assert digest.hexdigest() == 'dc07206ba7e8065a2884baf7a69e26f1dcf6e6b567b122edc57e4e9000fcfe1b'
    assert data[offsets['DOORS']:offsets['LANDINGS']] == b''.join(
        struct.pack('>4H', *link) for link in links)
    print(f'PASS: 1,310,720 map tiles, {len(tested_tiles)} oriented graphics, '
          f'{len(tested_palettes)} palette selections, {len(links)} door cells, {len(data)} bytes')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('rom', type=Path)
    cli.add_argument('--cc', default='clang')
    args = cli.parse_args()
    run(args.rom.read_bytes(), args.cc)
