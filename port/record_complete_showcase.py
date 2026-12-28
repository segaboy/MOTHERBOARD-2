"""Record the flagship 1080p60 dual-display showcase reel for MOTHERBOARD 2 v1.2.0:
  1. Opening 5-mark 60 Hz paired-gain fades (BootHush & Stingfeld marks)
  2. Happy-Happy Village Self-Service Stand (Strawberry flavor) + live flavor cycle
  3. 18-bit Sprite Viewer (#1/21 -> +5 jumps) & 60 Hz Battle Viewer (ROM stats + +8 jump)
  4. 4-Hero Tactical Combat (multi-hero simultaneous level-up: Hero, Star, Bolt & Zen)
  5. Magicant Younger Ness Cap Blessing + Mom's Personalized Chosen Four Homecoming & Credits!

Automatically cleans each shot's multi-GB uncompressed panel/run BMPs after encoding
and verifying its MP4 segment so disk usage stays bounded.

    python -B port/record_complete_showcase.py GAME WORK_DIR OUT.mp4
"""
import json
from pathlib import Path
import shutil
from struct import pack
import subprocess
import sys

from record import SHARE_LIMIT, render_movie, verify_capture, verify_movie
from test_shops_and_flavors import (
    BACK, DOWN, DUEL, LEFT, MENU, OK, RIGHT, UP, seed_save,
)
from verify import controls, run


def _ml_overlay():
    """4-hero Chosen Four party ready to one-shot Runaway Dog and level all 4 simultaneously!"""
    b = bytearray(320)
    b[:256] = bytes.fromhex(seed_save(1648, 1392, 4, hp=180, pp=10, xp=15, victories=0, flavor_ov=3))
    b[0x30] = 25          # Legendary bat
    b[0xE8] = 0x40        # PF_JOINED
    b[0xE9] = 25
    b[0xEA] = 13
    b[0xEB:0xED] = pack('>H', 15)
    b[0xEF] = 0x01        # SF_JEFF
    b[0x20] = 30
    b[0x21] = 2
    b[0x22:0x24] = pack('>H', 15)
    b[0x25] = 0x08        # DF_POO
    b[0x26] = 33
    b[0x27] = 19
    b[0x28:0x2A] = pack('>H', 15)
    b[0x33] = 35          # Poo Sword of kings (+30 Off!)
    for idx, nm in enumerate((b'Hero', b'Star', b'Bolt', b'Zen', b'King', b'Pizza', b'Gaming')):
        b[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    return b.hex()


def _magicant_cap_overlay():
    """Solo Hero in Magicant facing Younger Ness (NPC 1335) for the authentic cap blessing."""
    b = bytearray(320)
    b[:256] = bytes.fromhex(seed_save(6032, 4092, 0, story=79, hp=42, pp=2, xp=24000, flavor_ov=1))
    for idx, nm in enumerate((b'Hero', b'Star', b'Bolt', b'Zen', b'King', b'Pizza', b'Gaming')):
        b[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    return b.hex()


def _finale_overlay():
    """Chosen Four homecoming to Mom in Onett with custom names -> full credits roll."""
    b = bytearray(320)
    b[:256] = bytes.fromhex(seed_save(7584, 360, 0, story=82, location=5, flavor_ov=2))
    b[0x2C] = 0x0F        # FN_GIYGAS set
    b[0x2B] = 0x3F        # All 8/8 melodies
    b[0x2A] = 0x7F
    b[0x25] = 0xFF
    b[0xEF] = 0x3F
    b[0xEE] = 0x7F
    for idx, nm in enumerate((b'Hero', b'Star', b'Bolt', b'Zen', b'King', b'Pizza', b'Gaming')):
        b[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    return b.hex()


SHOTS = [
    (
        'happy_happy_stand',
        7200,
        seed_save(3984, 7756, 0, cash=120, goods=2, flavor_ov=2),
        0,
        [
            (700, OK),        # Open Happy-Happy Self-Service Stand (Banana $5 / Fresh Egg $12)
            (2200, OK),       # Buy Banana
            (3600, DOWN), (4300, OK),   # Buy Fresh Egg
            (5800, BACK),     # Exit stand
        ],
    ),
    (
        'sprite_and_battle_viewer',
        8500,
        None,
        4,   # Battle-Viewer.cmd: Starman Jr. #4/55 -> R cadence -> UP 15/18-bit -> DOWN +8 -> +8!
        [
            (1600, DUEL),     # Compare 30 Hz original vs 60 Hz enhanced
            (3100, DUEL),     # Back to 60 Hz enhanced
            (4400, UP),       # Compare 15-bit SNES vs 18-bit paired sprite color
            (5800, DOWN),     # Jump +8 scenes -> #12/55 Captain Strong!
            (7100, DOWN),     # Jump +8 scenes -> #20/55 Mole Playing Rough!
        ],
    ),
    (
        'chosen_four_levelup',
        7200,
        _ml_overlay(),
        0,
        [
            (700, DUEL),      # Start 4-hero battle in Banana flavor
            (2100, OK),       # Hero one-shots Runaway Dog -> simultaneous 4-hero level up!
            (5500, OK),       # Return to field with full 4-hero conga
        ],
    ),
    (
        'magicant_cap_blessing',
        5200,
        _magicant_cap_overlay(),
        0,
        [
            (700, OK),        # Younger Ness: "Hey me! I found my cap that you lost! HP & PP full!"
            (3600, OK),
        ],
    ),
    (
        'personalized_finale_credits',
        8500,
        _finale_overlay(),
        0,
        [
            (700, OK),        # Mom: "Welcome home, Hero! You, Star, Bolt and Zen saved the whole world!"
            (2800, OK),       # Staff roll page 1 (GIYGAS IS DEFEATED!)
            (4800, OK),       # Staff roll page 2 (CHOSEN FOUR: Hero, Star, Bolt & Zen.)
            (6600, OK),       # Final page (MOTHERBOARD 2 v1.2.0 / THE END ... ?)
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
        raise SystemExit('Usage: python -B port/record_complete_showcase.py GAME WORK_DIR OUT.mp4')
    game, work, out = (Path(a).resolve() for a in sys.argv[1:4])
    work.mkdir(parents=True, exist_ok=False)
    total_frames = 0
    for name, ms, initial, entry, events in SHOTS:
        total_frames += shoot(game, work, name, ms, initial, entry, events)
    finish(work, out, total_frames)
    print(f'DONE: {out}', flush=True)


if __name__ == '__main__':
    main()
