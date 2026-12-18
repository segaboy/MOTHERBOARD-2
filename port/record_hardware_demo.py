"""Record a 60 Hz Hardware-Ownership & Smooth-Fade Architecture Demo for MOTHERBOARD 2.

    python -B port/record_hardware_demo.py GAME WORK_DIR OUT.mp4

Demonstrates the paired Sega Genesis x TurboGrafx-16 architecture and smooth
60 Hz fade-in / fade-out improvements with clear, non-overlapping hardware
ownership banners showing exactly what Sega Genesis owns vs what TurboGrafx-16
owns in every scene:
  1. Smooth Paired-Gain Field Fades (6.6 s): 13-step 200 ms fade-in/fade-out
     across boot, battle entry, escape and bedroom teleport — zero stepped
     palette banding, live 60 Hz independent chip gains.
  2. Two-Console Onett Sunrise (6.2 s): Genesis renders night tiles while
     TurboGrafx-16 fades in warm morning light; at the 2.0 s midpoint Genesis
     silently swaps in its daytime palette while invisible, then emerges as
     TurboGrafx-16 fades out, accompanied by Z80 FM + HuC6280 PSG music.
  3. Dual-Chip Battle Distortion & 18-Bit RGB666 Sprites (10.5 s): TurboGrafx-16
     VDC draws Primary Layer 1 while Genesis VDP Plane B draws Secondary Layer 2
     and 18-bit (262,144-color) sprites — toggling Original 30 Hz alternating vs
     Enhanced 60 Hz simultaneous distortion and 15-bit vs 18-bit sprites live.
  4. Sound Stone 8/8 Dual-Chip Finale Audio (8.5 s): Genesis YM2612 FM lead
     answered by TurboGrafx-16 HuC6280 wavetable echo over dual 4bpp planes and
     all eight glowing 18-bit Sanctuary icons.
Automatically produces a 720p *-Share.mp4 under 19.8 MB if the 1080p file
exceeds the sharing limit.
"""
import json
from pathlib import Path
import struct
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

from record import SHARE_LIMIT, render_movie, verify_capture, verify_movie
import test_field_fades as tff
import test_lumine as tl
from verify import controls, run


UP, DOWN, LEFT, RIGHT, E, F, R, BACK = 1, 2, 4, 8, 64, 128, 256, 512

# Shot 1: Smooth 13-level paired-gain field fades (boot, battle, escape, bedroom teleport)
FADES_EVENTS = [
    (750, E), (1100, E),                                    # Open/close menu (instant, no fade)
    (1600, R), (2650, BACK), (3100, F),                     # Smooth fade into battle -> escape back to field
    (4250, E), (4600, F), (4900, DOWN), (5200, DOWN), (5500, F),  # Smooth fade teleport to Ness's bedroom
]

# Shot 2: Two-console Onett Sunrise (Genesis night->day swap behind TurboGrafx-16 dawn!)
SUNRISE_SEED = struct.pack('>16H', 0x5044, 7100, 872, 2, 36, 10, 3, 16, 70, 1, 0, 0, 12, 0, 0, 0).hex()
SUNRISE_EVENTS = [(800, R)]

# Shot 3: Dual-chip Battle Distortion & 18-bit Sprite Viewer (Starman Jr -> Frankystein -> Kraken -> Giygas)
BATTLE_EVENTS = [
    (600, F),                                               # Show Starman Junior (18-bit RGB666)
    (1600, R),                                              # Toggle Original 30 Hz alternating waves
    (3000, R),                                              # Back to Enhanced 60 Hz simultaneous dual-layer waves!
    (4100, UP),                                             # Toggle 15-bit SNES RGB555 sprite palette
    (5200, UP),                                             # Back to 18-bit paired RGB666 sprite depth!
    (6200, RIGHT), (6450, RIGHT), (6700, RIGHT), (6950, RIGHT), (7200, RIGHT),  # -> Frankystein Mark II (idx 8)
    (8600, LEFT), (8850, LEFT), (9100, LEFT), (9350, LEFT), (9600, LEFT),
    (9850, LEFT), (10100, LEFT), (10350, LEFT), (10600, LEFT),                  # Wrap to Giygas (idx 54)!
]

# Shot 4: Sound Stone 8/8 Glowing Sanctuary Icons (YM2612 FM Lead + HuC6280 Wavetable Echo)
STONE_SEED = tl.seed_save(6303, 9905, 6, story=tl.LUMINE_CLEAR, location=23, lflags=0x3f)
STONE_EVENTS = [(900 + i * 450, b) for i, b in enumerate((E, UP, F, UP))]

SHOTS = [
    (
        'fades', 6600, FADES_EVENTS, None, 0,
        'SCENE 1/4: SMOOTH 60 Hz PAIRED-GAIN FADES (BOOT / BATTLE / ESCAPE / TELEPORT)',
        'SEGA GENESIS (68000 + VDP + Z80)',
        'Game Logic, Sprites, UI Windows & Independent VDP Gain Ramp (13 Steps / 200 ms)',
        'TURBOGRAFX-16 (HuC6280 + VDC/VCE)',
        '256x224 Field Plane, 18-Bit Tone Map & Synchronized VCE Gain Ramp (Zero Banding)',
    ),
    (
        'sunrise', 6300, SUNRISE_EVENTS, SUNRISE_SEED, 0,
        'SCENE 2/4: TWO-CONSOLE ONETT SUNRISE — GENESIS NIGHT + TURBOGRAFX-16 DAWN',
        'SEGA GENESIS (VDP + Z80/YM2612)',
        'Draws Night Onett -> Silently Swaps Day Palette at Midpoint (Hidden) + FM Score',
        'TURBOGRAFX-16 (VDC/VCE + HuC6280)',
        'Fades In Warm Morning Light Layer Across 4-Sec Pan + PSG Sunrise Harmony',
    ),
    (
        'battle', 12400, BATTLE_EVENTS, None, 4,
        'SCENE 3/4: DUAL-LAYER 60 Hz BATTLE DISTORTION & 18-BIT RGB666 SPRITES',
        'SEGA GENESIS (68000 + VDP Plane B)',
        'Per-Scanline Wave Tables + Layer 2 Distortion + 18-Bit Sprite High Bits (43 Colors!)',
        'TURBOGRAFX-16 (VDC + VCE + Tone RAM)',
        'Layer 1 Wave Distortion (224 Scanlines @ 60 Hz) + 18-Bit Sprite Low Bits & Shading',
    ),
    (
        'stone8', 9200, STONE_EVENTS, STONE_SEED, 34,
        'SCENE 4/4: ALL 8/8 SOUND STONE SANCTUARIES — DUAL-CHIP FM + WAVETABLE AUDIO',
        'SEGA GENESIS (Z80/YM2612 + VDP SAT)',
        'US Melody #8 FM Lead + 8 Glowing 18-Bit Sanctuary Sprites & Center Orb',
        'TURBOGRAFX-16 (HuC6280 PSG + VDC/VCE)',
        'Authentic Wavetable Echo + Dual 4bpp Mosaic Backdrop (7/4-Tick Palette Clocks)',
    ),
]


def load_font(size, bold=False):
    candidates = [
        r'C:\Windows\Fonts\segoeuib.ttf' if bold else r'C:\Windows\Fonts\segoeui.ttf',
        r'C:\Windows\Fonts\consolab.ttf' if bold else r'C:\Windows\Fonts\consola.ttf',
    ]
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def make_banner(path: Path, title: str, gen_head: str, gen_body: str, tg_head: str, tg_body: str):
    """Render a crisp 1920x96 studio hardware-ownership header bar."""
    img = Image.new('RGB', (1920, 96), (11, 15, 24))
    draw = ImageDraw.Draw(img)
    f_title = load_font(20, bold=True)
    f_head = load_font(17, bold=True)
    f_body = load_font(16, bold=False)

    # Top title bar strip
    draw.rectangle([0, 0, 1920, 30], fill=(18, 24, 38))
    draw.text((20, 4), 'MOTHERBOARD 2  |  GENESIS x TURBOGRAFX-16 ARCHITECTURE', fill=(116, 232, 184), font=f_title)
    draw.text((740, 4), title, fill=(242, 246, 255), font=f_title)
    draw.line([(0, 30), (1920, 30)], fill=(48, 62, 92), width=1)

    # Left panel: SEGA GENESIS (Cobalt Blue)
    draw.rounded_rectangle([14, 36, 952, 90], radius=6, fill=(18, 34, 68), outline=(74, 148, 255), width=2)
    draw.rectangle([14, 36, 24, 90], fill=(74, 148, 255))
    draw.text((34, 40), gen_head, fill=(130, 192, 255), font=f_head)
    draw.text((34, 62), gen_body, fill=(235, 242, 255), font=f_body)

    # Right panel: TURBOGRAFX-16 (Warm Amber)
    draw.rounded_rectangle([968, 36, 1906, 90], radius=6, fill=(58, 34, 14), outline=(255, 176, 58), width=2)
    draw.rectangle([968, 36, 978, 90], fill=(255, 176, 58))
    draw.text((988, 40), tg_head, fill=(255, 206, 114), font=f_head)
    draw.text((988, 62), tg_body, fill=(255, 245, 228), font=f_body)

    draw.line([(0, 95), (1920, 95)], fill=(54, 70, 98), width=1)
    img.save(path)


def composite_annotated(raw_mp4: Path, banner_png: Path, out_mp4: Path):
    """Place the 96px ownership header above a 1750x984 centered 16:9 BootHush feed (exact 60 Hz frame count!)."""
    flt = (
        '[0:v]scale=1750:984:flags=lanczos,pad=1920:1080:85:96:color=#0B0F18[vid];'
        '[vid][1:v]overlay=0:0,setsar=1[out]'
    )
    subprocess.run(
        [
            'ffmpeg', '-nostdin', '-v', 'error', '-y',
            '-i', str(raw_mp4), '-i', str(banner_png),
            '-filter_complex', flt, '-map', '[out]', '-map', '0:a',
            '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p',
            '-fps_mode', 'passthrough', '-c:a', 'copy', '-movflags', '+faststart', str(out_mp4),
        ],
        check=True,
    )


def main():
    if len(sys.argv) < 4:
        raise SystemExit('usage: record_hardware_demo.py GAME WORK_DIR OUT.mp4 [--finish]')
    game, folder, out = (Path(a).resolve() for a in sys.argv[1:4])
    finish_only = len(sys.argv) >= 5 and sys.argv[4] == '--finish'
    folder.mkdir(parents=True, exist_ok=True)
    exe = game / 'boothush.exe'

    annotated = []
    total_frames = 0
    for name, ms, events, initial, start_night, title, gh, gb, th, tb in SHOTS:
        d = folder / name
        raw_mp4 = folder / f'{name}-raw.mp4'
        if not finish_only:
            keys = controls(*events)
            mode, x, y, save, result = run(
                game, exe, folder, name, ms, keys, battery=None if start_night == 4 else name + '.bhs',
                overlay=initial, video=60, start_night=start_night,
            )
            print(f'{name:8s} mode={mode} at ({x},{y}) frames={result["video"]["captured_frames"]}', flush=True)
            assert result['input_accounting']['delivered'] == len(keys)
            assert not result['video']['dropped_frames']
            verify_capture(exe, d / 'run', d / 'view.bmp', d / 'panel')
            render_movie(exe, d / 'run', d / 'panel', raw_mp4)
        banner = folder / f'{name}-banner.png'
        make_banner(banner, title, gh, gb, th, tb)
        ann_mp4 = folder / f'{name}-annotated.mp4'
        composite_annotated(raw_mp4, banner, ann_mp4)
        annotated.append(ann_mp4)
        total_frames += json.loads((d / 'run/run_manifest.json').read_bytes())['video']['captured_frames']

    listing = folder / 'shots.txt'
    listing.write_text(''.join(f"file '{p.name}'\n" for p in annotated), encoding='ascii')
    subprocess.run(
        ['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i',
         str(listing), '-c', 'copy', '-movflags', '+faststart', str(out)],
        check=True,
    )
    verify_movie(out, 1080, total_frames, 60)
    if out.stat().st_size > SHARE_LIMIT:
        small = out.with_stem(out.stem + '-Share')
        budget = int(SHARE_LIMIT * 0.94 * 8 * 60 / (total_frames * 1000)) - 112
        subprocess.run(
            [
                'ffmpeg', '-v', 'error', '-nostdin', '-y', '-i', str(out),
                '-vf', 'scale=1280:720:flags=lanczos,setsar=1',
                '-c:v', 'libx264', '-preset', 'slow', '-pix_fmt', 'yuv420p',
                '-b:v', f'{budget}k', '-maxrate', f'{int(budget * 1.3)}k',
                '-bufsize', f'{budget * 2}k', '-fps_mode', 'passthrough',
                '-c:a', 'aac', '-b:a', '112k', '-ac', '2', '-ar', '48000',
                '-movflags', '+faststart', str(small),
            ],
            check=True,
        )
        verify_movie(small, 720, total_frames, 60)
        assert small.stat().st_size <= SHARE_LIMIT
    print(f'DONE: {out} ({total_frames} frames, {out.stat().st_size:,} bytes)', flush=True)


if __name__ == '__main__':
    main()
