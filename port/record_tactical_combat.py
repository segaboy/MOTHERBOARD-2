"""Record a 60 Hz dual-display video showcasing MOTHERBOARD 2 v1.2.0 tactical combat:
all-55 encounter counterattack bank, dynamic Lifeup / Shield / Guard menus when
snacks are empty, Jeff live ROM-stats Spy & Defense Shower, Paula PSI Shield,
custom hero names, and 4-hero quadruple rolling HP reels vs Kraken (128x64).

    python -B port/record_tactical_combat.py GAME WORK_DIR OUT.mp4
"""
import json
from pathlib import Path
from struct import pack
import shutil
import subprocess
import sys

from record import SHARE_LIMIT, render_movie, verify_capture, verify_movie
from test_shops_and_flavors import (
    BACK, DOWN, DUEL, LEFT, MENU, OK, RIGHT, UP, seed_save,
)
from verify import controls, run


def dog_spy_seed():
    block = bytearray(256)
    block[:] = bytes.fromhex(
        seed_save(1648, 1392, 4, hp=60, pp=10, goods=0, xp=0, victories=0, bat=0, flavor_ov=2)
    )
    block[0xEF] = 0x01  # SF_JEFF
    block[0x20] = 60    # Jeff HP
    block[0x21] = 2     # Jeff rockets
    return block.hex()


def paula_shield_seed():
    block = bytearray(320)
    block[:256] = bytes.fromhex(
        seed_save(1648, 1392, 4, hp=48, pp=10, goods=0, xp=240, victories=3, flavor_ov=4)
    )
    block[0xE8] = 0x40  # PF_JOINED
    block[0xE9] = 25    # Paula LV1 max HP
    block[0xEA] = 13    # Paula LV1 max PP
    names = [b'Hero', b'Star', b'Jeff', b'Poo', b'King', b'Pizza', b'Gaming']
    for idx, nm in enumerate(names):
        block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    return block.hex()


def quad_kraken_seed():
    block = bytearray(320)
    block[:32] = pack('>16H', 0x5044, 6944, 2872, 2, 144, 10, 0, 65000,
                      14000, 32, 18, 0, 67, 0, 1, 1)
    block[0x20] = 122   # Jeff HP
    block[0x21] = 9     # Jeff rockets
    block[0x22] = (65000 >> 8) & 255
    block[0x23] = 65000 & 255
    block[0x24] = 0xFF  # Fourside clear
    block[0x25] = 0xFF  # Dalaam + Poo joined
    block[0x26] = 128   # Poo HP
    block[0x27] = 76    # Poo PP
    block[0x28] = (65000 >> 8) & 255
    block[0x29] = 65000 & 255
    block[0x2A] = 0     # Scaraba start (Kraken awaits!)
    block[0x38] = 3     # Strawberry window flavor!
    block[0xE7] = 0xFF
    block[0xE8] = 0xFF  # Paula joined
    block[0xE9] = 120   # Paula HP
    block[0xEA] = 70    # Paula PP
    block[0xEB] = (65000 >> 8) & 255
    block[0xEC] = 65000 & 255
    block[0xED] = 7
    block[0xEE] = 0x7F
    block[0xEF] = 0x3F
    names = [b'Hero', b'Star', b'Jeff', b'Poo', b'King', b'Pizza', b'Gaming']
    for idx, nm in enumerate(names):
        block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    return block.hex()


SHOTS = [
    (
        'patrol_spy_guard',
        9500,
        dog_spy_seed(),
        0,
        [
            (700, DUEL),                     # Engage Runaway Dog (Mint flavor, goods=0 -> Lifeup!)
            (1800, DOWN), (2200, OK),        # Ness PSI Lifeup (0 dmg) -> Jeff's turn (Guard visible!)
            (3200, DOWN), (3700, OK),        # Jeff Spy -> "Spy: Off 4 Def 5!" (20 dmg, Dog survives @ 1 HP!)
            (5500, DOWN), (5900, OK),        # Turn 2: Ness Lifeup -> Jeff Guard!
            (7000, DOWN), (7500, RIGHT), (8000, OK),  # Jeff Guard -> "Jeff used Def. Shower!"
        ],
    ),
    (
        'paula_shield_rescue',
        10500,
        paula_shield_seed(),
        0,
        [
            (700, DUEL),                     # Starman Junior (Banana flavor, Hero & Star, goods=0!)
            (1900, OK),                      # Hero Bash -> Star's turn (dynamic Shield visible!)
            (3200, DOWN), (3700, RIGHT), (4200, OK),  # Star cast PSI Shield! (damage halved!)
            (6000, DOWN), (6500, OK),        # Hero cast PSI Lifeup! (custom name + reel heal!)
            (8000, RIGHT), (8500, OK),       # Star casts PSI Freeze!
        ],
    ),
    (
        'quad_kraken',
        14000,
        quad_kraken_seed(),
        33,
        [
            (600, OK), (1100, OK), (1600, OK), (2100, OK), (2600, OK),  # Board ship -> Kraken!
            (4600, RIGHT), (5000, OK),       # Hero: PSI Gaming!
            (6000, RIGHT), (6400, OK),       # Star: PSI Freeze! Kraken chills!
            (7400, DOWN), (7800, OK),        # Jeff: Spy -> "Spy: Kraken fears Freeze!"
            (8800, RIGHT), (9200, OK),       # Poo: PSI Starstorm! -> Kraken counterattacks!
            (10800, OK),                     # Hero: Bash
            (11600, DOWN), (12000, RIGHT), (12400, OK),  # Star: PSI Shield!
            (13100, RIGHT), (13400, OK),     # Jeff: Bottle Rocket!
        ],
    ),
]


def shoot(game, folder, name, ms, initial, entry, events):
    exe = game / 'boothush.exe'
    keys = controls(*events)
    mode, x, y, save, result = run(
        game, exe, folder, name, ms, keys,
        overlay=initial, start_night=entry, video=60, dashboard=True,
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
        raise SystemExit('Usage: python -B port/record_tactical_combat.py GAME WORK_DIR OUT.mp4')
    game, work, out = (Path(a).resolve() for a in sys.argv[1:4])
    work.mkdir(parents=True, exist_ok=False)
    total_frames = sum(shoot(game, work, name, ms, initial, entry, events) for name, ms, initial, entry, events in SHOTS)
    finish(work, out, total_frames)
    print(f'DONE: {out}', flush=True)


if __name__ == '__main__':
    main()
