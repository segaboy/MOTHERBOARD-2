"""Record a 60 Hz dual-display video showcasing MOTHERBOARD 2 v1.2.0 dev.22-23
upgrades: Party Status with live Sound Stone N/8 & PSI <Favorite Thing>,
25-destination Teleport & 55-enemy Battle Bestiary with L/R page-jumping and
live ROM stats, custom hero present/PSI Lifeup, and Mom's personalized Chosen
Four homecoming greeting & credits roll.

    python -B port/record_bestiary_and_finale.py GAME WORK_DIR OUT.mp4
"""
import json
from pathlib import Path
from struct import pack
import shutil
import subprocess
import sys

from record import SHARE_LIMIT, render_movie, verify_capture, verify_movie
from test_shops_and_flavors import (
    BACK, DOWN, LEFT, MENU, OK, RIGHT, UP, seed_save,
)
from verify import controls, run


def status_bestiary_seed():
    block = bytearray(320)
    block[:32] = pack('>16H', 0x5044, 1648, 1392, 4, 184, 10, 5, 65000,
                      12450, 48, 0, 0, 82, 0, 1, 1)
    block[0x20] = 122   # Jeff HP
    block[0x21] = 9     # Jeff rockets
    block[0x22] = (65000 >> 8) & 255
    block[0x23] = 65000 & 255
    block[0x24] = 0xFF  # Fourside clear
    block[0x25] = 0xFF  # Dalaam + Poo joined + Magnet Hill
    block[0x26] = 128   # Poo HP
    block[0x27] = 76    # Poo PP
    block[0x28] = (65000 >> 8) & 255
    block[0x29] = 65000 & 255
    block[0x2A] = 0xFF  # Scaraba + Pink Cloud
    block[0x2B] = 0xFF  # Lumine Hall + Fire Spring (8/8 Sound Stone!)
    block[0x30] = 25    # Ness weapon (Legendary bat)
    block[0x31] = 34    # Paula weapon (Holy fry pan)
    block[0x32] = 48    # Jeff weapon (Gaia beam)
    block[0x33] = 35    # Poo weapon (Sword of kings)
    block[0x34] = 72    # Ness armor (Goddess band)
    block[0x35] = 80    # Paula armor (Goddess ribbon)
    block[0x36] = 86    # Jeff armor (Souvenir coin)
    block[0x37] = 63    # Poo armor (Cloak of kings)
    block[0x38] = 2     # Mint window flavor
    block[0x3A:0x3E] = pack('>2H', 24800, 48)
    block[0xE7] = 0xFF  # Giant Step
    block[0xE8] = 0xFF  # Paula joined + Lilliput
    block[0xE9] = 120
    block[0xEA] = 70
    block[0xEB] = (65000 >> 8) & 255
    block[0xEC] = 65000 & 255
    block[0xED] = 7
    block[0xEE] = 0xFF  # Milky Well
    block[0xEF] = 0xFF  # Jeff joined + Rainy Circle
    names = [b'Hero', b'Star', b'Bolt', b'Zen', b'King', b'Pizza', b'Gaming']
    for idx, nm in enumerate(names):
        block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    return block.hex()


def present_lifeup_seed():
    block = bytearray(320)
    block[:256] = bytes.fromhex(
        seed_save(5240, 190, 0, hp=20, pp=10, goods=0, cash=450, flavor_ov=4)
    )
    names = [b'Hero', b'Star', b'Bolt', b'Zen', b'King', b'Pizza', b'Gaming']
    for idx, nm in enumerate(names):
        block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    return block.hex()


def finale_credits_seed():
    block = bytearray(320)
    block[:256] = bytes.fromhex(
        seed_save(7584, 360, 0, story=82, hp=184, pp=10, cash=9999, location=5, flavor_ov=3)
    )
    block[0x2C] = 0x0F  # FN_GIYGAS clear
    names = [b'Hero', b'Star', b'Bolt', b'Zen', b'King', b'Pizza', b'Gaming']
    for idx, nm in enumerate(names):
        block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    return block.hex()


def teleport_bestiary_seed():
    block = bytearray(320)
    block[:256] = bytes.fromhex(
        seed_save(1648, 1392, 4, hp=184, pp=10, goods=5, xp=65000, cash=12450,
                  victories=48, bat=1, flavor_ov=2)
    )
    block[0x30] = 25
    block[0x34] = 72
    names = [b'Hero', b'Star', b'Bolt', b'Zen', b'King', b'Pizza', b'Gaming']
    for idx, nm in enumerate(names):
        block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    return block.hex()


SHOTS = [
    (
        'keepsakes_status',
        9500,
        status_bestiary_seed(),
        [
            (600, MENU),
            (1300, UP), (1900, OK),          # E -> Keepsakes (ALL 8 COMPLETE!)
            (3800, MENU),                    # E -> Status (4 heroes, endgame gear, Stone 8/8, PSI Gaming!)
            (5800, RIGHT),                   # Cycle Strawberry on Status
            (7200, RIGHT),                   # Cycle Banana on Status
            (8500, RIGHT),                   # Cycle Peanut on Status
        ],
    ),
    (
        'teleport_bestiary',
        10500,
        teleport_bestiary_seed(),
        [
            (600, MENU),
            (1300, OK),                      # E -> Teleport (#1/25)
            (2300, RIGHT), (3100, RIGHT),    # L/R page-jump (+8 -> #9/25 -> #17/25!)
            (4000, BACK),                    # Back to main menu
            (4700, DOWN), (5300, OK),        # E -> Battle (#1/55 Runaway Dog, $4, HP 21, Off 4, Def 5)
            (6800, RIGHT),                   # Page-jump -> #9/55 Frankystein Mark II ($31, HP 91, Off 15, Def 18)
            (8500, OK),                      # Launch straight into 18-bit Frankystein Mark II battle!
        ],
    ),
    (
        'present_lifeup',
        6500,
        present_lifeup_seed(),
        [
            (700, OK),                       # Hero opened the present! Found Cheap bracelet! Def +5!
            (2400, OK),                      # Close present box
            (3100, MENU),                    # Open main menu (goods=0 -> PSI Lifeup!)
            (3800, DOWN), (4200, DOWN), (4700, OK),  # Hero cast PSI Lifeup! (HP 20 -> 56)
        ],
    ),
    (
        'personalized_finale',
        11000,
        finale_credits_seed(),
        [
            (700, OK),                       # Talk to Mom -> "Welcome home, Hero! You, Star, Bolt and Zen..."
            (3200, OK),                      # Credits page 1: GIYGAS IS DEFEATED!
            (5600, OK),                      # Credits page 2: CHOSEN FOUR: Hero, Star, Bolt & Zen.
            (8200, OK),                      # Credits page 3: MOTHERBOARD 2 v1.2.0 / THE END ... ?
        ],
    ),
]


def shoot(game, folder, name, ms, initial, events):
    exe = game / 'boothush.exe'
    keys = controls(*events)
    mode, x, y, save, result = run(
        game, exe, folder, name, ms, keys,
        overlay=initial, video=60, dashboard=True,
    )
    print(f'Shot {name}: mode={mode} pos=({x},{y}) HP={int.from_bytes(save[8:10], "big")}', flush=True)
    assert result['input_accounting']['delivered'] == len(keys)
    assert not result['video']['dropped_frames']
    d = folder / name
    verify_capture(exe, d / 'run', d / 'view.bmp', d / 'panel')
    render_movie(exe, d / 'run', d / 'panel', folder / (name + '.mp4'))
    frames = json.loads((d / 'run/run_manifest.json').read_bytes())['video']['captured_frames']
    shutil.rmtree(d / 'panel', ignore_errors=True)
    shutil.rmtree(d / 'run', ignore_errors=True)
    return frames


def finish(folder, out, frames):
    listing = folder / 'shots.txt'
    listing.write_text(
        ''.join(f"file '{name}.mp4'\n" for name, *_ in SHOTS),
        encoding='ascii',
    )
    subprocess.run(
        ['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i',
         listing, '-c', 'copy', '-movflags', '+faststart', out],
        check=True,
    )
    verify_movie(out, 1080, frames, 60)
    if out.stat().st_size > SHARE_LIMIT:
        small = out.with_stem(out.stem + '-Share')
        budget = int(SHARE_LIMIT * 0.94 * 8 * 60 / (frames * 1000)) - 112
        cmd = [
            'ffmpeg', '-v', 'error', '-nostdin', '-y', '-i', out,
            '-vf', 'scale=1280:720:flags=lanczos',
            '-c:v', 'libx264', '-preset', 'medium', '-b:v', f'{budget}k',
            '-maxrate', f'{int(budget * 1.3)}k', '-bufsize', f'{budget * 2}k',
            '-c:a', 'aac', '-b:a', '112k', '-movflags', '+faststart', small,
        ]
        subprocess.run(cmd, check=True)
        assert small.stat().st_size <= SHARE_LIMIT, small.stat().st_size
        verify_movie(small, 720, frames, 60)


def main():
    if len(sys.argv) != 4:
        raise SystemExit('Usage: python -B port/record_bestiary_and_finale.py GAME WORK_DIR OUT.mp4')
    game, work, out = (Path(a).resolve() for a in sys.argv[1:4])
    work.mkdir(parents=True, exist_ok=False)
    total_frames = sum(shoot(game, work, name, ms, initial, events) for name, ms, initial, events in SHOTS)
    finish(work, out, total_frames)
    print(f'DONE: {out}', flush=True)


if __name__ == '__main__':
    main()
