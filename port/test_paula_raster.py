"""Verify all five v0.10 battle backgrounds pixel-for-pixel from the US ROM.

    python -B port/test_paula_raster.py GAME ROM NEW_EVIDENCE

Independently decodes layers, palettes, scroll tracks and 8.8 distortion
tables directly from the supplied US EarthBound image (matching the 65816
HDMA loop at C0:ACC2 and Phase Distorter's BattleBackground::advance) and
compares every captured 60 Hz frame byte-for-byte against BootHush output.
Covers:
  - Group 453 Everdred (dual-layer vertical waves, enhanced & alternating)
  - Group  48 Territorial Oak (single-layer horizontal wave)
  - Group  49 Spinning Robo (single-layer vertical wave)
  - Group 434 Insane Cultist (dual-layer horizontal waves, enhanced & alternating)
  - Group 454 Mr. Carpainter (single-layer 8.8 fractional vertical wave 0x00e0)
"""
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from
import sys

import numpy as np
from PIL import Image

from verify import run
from world import US_DIGEST, _graphic, decompress


HEADER = b'P6\n320 240\n255\n'
# (entry byte, US group, alternating, frame count)
CASES = (
    (54, 453, False, 180),  # Everdred enhanced 60 Hz
    (74, 453, True,  180),  # Everdred alternating 30 Hz
    (55,  48, False, 180),  # Territorial Oak
    (56,  49, False, 180),  # Spinning Robo
    (57, 434, False, 180),  # Insane Cultist enhanced 60 Hz
    (77, 434, True,  180),  # Insane Cultist alternating 30 Hz
    (58, 454, False, 240),  # Mr. Carpainter fractional vertical wave (freq 0x00e0)
)


def _ptr(rom, pos):
    return unpack_from('<I', rom, pos)[0] - 0xc00000


def _decode_layer(rom, number):
    cfg = rom[0xadca1 + number * 17 : 0xadca1 + (number + 1) * 17]
    art_id, pal_id, depth = cfg[:3]
    pal = np.frombuffer(rom, '<u2', count=16, offset=_ptr(rom, 0xadad9 + pal_id * 4))
    gfx = decompress(rom, _ptr(rom, 0xad7a1 + art_id * 4), 0x5000)
    arr = decompress(rom, _ptr(rom, 0xad93d + art_id * 4), 0x800)
    tiles = []
    for pos in range(0, len(gfx), depth * 8):
        raw = gfx[pos:pos + depth * 8].ljust(32, b'\0')
        tiles.append(np.frombuffer(_graphic(raw, 0), np.uint8).reshape(8, 8))
    img = np.zeros((256, 256), dtype=np.uint8)
    for i in range(1024):
        entry = unpack_from('<H', arr, i * 2)[0]
        t = tiles[entry & 1023]
        if entry & 0x4000:
            t = t[:, ::-1]
        if entry & 0x8000:
            t = t[::-1, :]
        extra = ((entry >> 10) & 7) << depth
        ty, tx = divmod(i, 32)
        img[ty * 8 : ty * 8 + 8, tx * 8 : tx * 8 + 8] = np.where(t, t + extra, 0)
    import math
    style, lo, hi, lo2, hi2, delay = cfg[3:9]
    n = 1 << depth
    cnt = hi - lo + 1
    cnt2 = hi2 - lo2 + 1 if style == 2 else 1
    if not (delay and style in (1, 2, 3)):
        period = 1
    elif style == 1:
        period = cnt
    elif style == 2:
        period = math.lcm(cnt, cnt2)
    else:
        period = 2 * cnt
    palettes = []
    for step in range(period):
        colors = list(pal[:n])
        if delay and style in (1, 2, 3):
            if style == 2:
                for i in range(cnt):
                    colors[lo + i] = pal[lo + (i - step) % cnt]
                for i in range(cnt2):
                    colors[lo2 + i] = pal[lo2 + (i - step) % cnt2]
            else:
                for i in range(cnt):
                    k = (i - step if style == 1 else i + step) % period
                    if k >= cnt:
                        k = period - 1 - k
                    colors[lo + i] = pal[lo + k]
        c = np.asarray(colors, dtype=np.uint16)
        rgb5 = np.stack([(c >> s) & 31 for s in (0, 5, 10)], axis=-1).astype(np.uint8)
        palettes.append(rgb5)
    d = rom[0xaf708 + cfg[13] * 17 : 0xaf719 + cfg[13] * 17]
    sine = np.frombuffer(rom, '<i1', count=256, offset=0xb425).astype(np.int32)
    wave = (sine * int(d[6]) // 256).astype(np.int8).astype(np.int32)
    tracks = [unpack_from('<Hhhhh', rom, 0xaf258 + idx * 10) if idx else (0, 0, 0, 0, 0)
              for idx in cfg[9:11]]
    return dict(
        img=img, palettes=palettes, delay=delay, period=period,
        style=d[2], freq16=unpack_from('<H', d, 3)[0], speed=d[7], accel=d[14],
        wave_dur=unpack_from('<H', d, 0)[0], paired=int(cfg[10] != 0),
        tracks=tracks, wave=wave,
    )


def _sim_group(rom, group, alternating, ticks):
    pri, sec = unpack_from('<HH', rom, 0xbd89a + group * 4)
    clip_style = rom[0x10c614 + group * 8] & 3
    top = 0 if not clip_style else 37 + 10 * clip_style
    bot = 224 if not clip_style else 186 - 10 * clip_style
    layers = [_decode_layer(rom, pri), _decode_layer(rom, sec) if sec else None]
    state = []
    for L in layers:
        if L is None:
            state.append(None)
        else:
            state.append(dict(
                x=0, y=0, vx=0, vy=0, rem=1, wave_left=L['wave_dur'],
                track=0, phase=L['speed'], pal=0, left=1, cur_pal=L['palettes'][0],
                old_phase=0, old_base=0,
            ))
    ys = np.arange(224, dtype=np.int32)
    xs = np.arange(256, dtype=np.int32)[None, :]
    sy_map = (np.arange(240) * 224 // 240)[:, None]
    sx_map = (np.arange(320) * 256 // 320)[None, :]
    dual = layers[1] is not None

    for clock in range(ticks):
        planes = []
        opaque = []
        for idx, (L, o) in enumerate(zip(layers, state)):
            if L is None:
                continue
            if o['left']:
                o['left'] -= 1
                if o['left'] == 0:
                    o['cur_pal'] = L['palettes'][o['pal']]
                    o['pal'] = (o['pal'] + 1) % L['period']
                    o['left'] = L['delay']
            if o['rem']:
                o['rem'] -= 1
                if o['rem'] == 0:
                    o['track'] = (o['track'] ^ 1) & L['paired']
                    dur, vx, vy, ax, ay = L['tracks'][o['track']]
                    o['rem'], o['vx'], o['vy'] = dur, vx, vy
            _, _, _, ax, ay = L['tracks'][o['track']]
            o['vx'] = (o['vx'] + ax) & 0xffff
            o['vy'] = (o['vy'] + ay) & 0xffff
            o['x'] = (o['x'] + o['vx']) & 0xffff
            o['y'] = (o['y'] + o['vy']) & 0xffff
            dx, dy = o['x'] >> 8, o['y'] >> 8
            if L['wave_dur']:
                if o['wave_left'] == 0:
                    o['wave_left'] = L['wave_dur']
                    o['phase'] = L['speed']
                o['wave_left'] -= 1
            o['phase'] = (o['phase'] + L['accel']) & 255
            phase = (o['phase'] + (dy if L['style'] <= 2 else 0)) & 255
            base = dy if L['style'] >= 3 else dx
            held = alternating and dual and (clock & 1) != idx
            flat = held and clock == 0
            if held:
                phase, base = o['old_phase'], o['old_base']
            o['old_phase'], o['old_base'] = phase, base

            step = 0 if flat else L['freq16']
            p0 = 0 if flat else (phase << 8)
            p16 = (p0 + ys * step) & 0xffff
            w = L['wave'][p16 >> 8]
            if L['style'] == 3:
                row_y = (base + 1 + ys + w) & 255
                row_x = np.full(224, dx & 255, dtype=np.int32)
            else:
                if L['style'] in (2, 4):
                    w = np.where(ys & 1, -w, w)
                row_x = (base + w) & 255
                row_y = (dy + 1 + ys) & 255
            sampled = L['img'][row_y[:, None], (row_x[:, None] + xs) & 255]
            # Build the expected RGB555 pens from the ROM at this absolute
            # clock, independently of the guest's per-pen lookup table.
            colors = o['cur_pal']
            if L['delay'] and not alternating:
                key, sub = divmod(clock, L['delay'])
                source = L['palettes'][key % L['period']].astype(np.int32)
                target = L['palettes'][(key + 1) % L['period']].astype(np.int32)
                colors = source + ((target-source)*sub + L['delay']//2) // L['delay']
            planes.append(colors[sampled])
            opaque.append(sampled != 0)

        if dual:
            blended = (planes[0].astype(np.uint16) + planes[1].astype(np.uint16)) >> 1
            rgb5 = np.where(opaque[1][:, :, None], blended, planes[0].astype(np.uint16))
        else:
            rgb5 = planes[0].astype(np.uint16)
        rgb8 = ((rgb5 << 3) | (rgb5 >> 2)).astype(np.uint8)
        if clip_style:
            rgb8[:top] = 0
            rgb8[bot:] = 0
        scaled = rgb8[sy_map, sx_map]
        yield scaled.tobytes()


def test(game, rompath, output):
    raw = rompath.read_bytes()
    if len(raw) == 0x300200:
        raw = raw[512:]
    assert sha256(raw).hexdigest() == US_DIGEST
    for entry, group, alt, ticks in CASES:
        name = f'group-{group}-mode-{entry}'
        run(game, game / 'boothush.exe', output, name, ticks * 1000 // 60 + 1400, [],
            video=60, dashboard=False, start_night=entry)
        folder = output / name / 'run'
        video = json.loads((folder / 'run_manifest.json').read_bytes())['video']
        assert video['capture_fps'] == 60 and not video['dropped_frames']
        expected = list(_sim_group(raw, group, alt, ticks))
        first_hash = sha256(expected[0]).hexdigest()
        samples = video['samples']
        start = None
        for i, s in enumerate(samples):
            data = (folder / 'frames' / s['file']).read_bytes()
            assert data.startswith(HEADER) and len(data) == len(HEADER) + 320 * 240 * 3
            if sha256(memoryview(data)[len(HEADER):]).hexdigest() == first_hash:
                start = i
                break
        assert start is not None, f'{name} never displayed expected frame 0 ({first_hash})'
        assert start + ticks <= len(samples), f'{name} too few samples after frame 0'
        seq = sha256()
        for k in range(ticks):
            s = samples[start + k]
            assert s['publication'] == samples[start]['publication'] + k, (name, k)
            data = (folder / 'frames' / s['file']).read_bytes()
            pix = data[len(HEADER):]
            assert pix == expected[k], f'{name} pixel mismatch at tick {k}'
            seq.update(pix)
        print(f'PASS {name}: {ticks} exact frames, sha256={seq.hexdigest()[:16]}', flush=True)


if __name__ == '__main__':
    test(*(Path(a).resolve() for a in sys.argv[1:4]))
