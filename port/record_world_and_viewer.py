"""Record a 60 Hz dual-display video showcasing MOTHERBOARD 2 v1.2.0 dev.24
upgrades: Battle Viewer live ROM stats (#N/55 HP / O / D) & DOWN (+8 jump),
simultaneous 4-hero level-up readout (+Star,Bolt,Zen LV up!), authentic Poo
Sword of kings (+30 Offense) on the 184/184 Chosen Four Status screen, and
Saturn Valley's free regional inn.

    python -B port/record_world_and_viewer.py GAME WORK_DIR OUT.mp4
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


def multi_levelup_seed():
    block = bytearray(320)
    block[:256] = bytes.fromhex(
        seed_save(1648, 1392, 4, hp=180, pp=10, xp=15, victories=0, flavor_ov=4)
    )
    block[0x30] = 25    # Legendary bat -> 1-hit victory on Runaway Dog (4 EXP -> LV 3!)
    block[0xE8] = 0x40  # PF_JOINED
    block[0xE9] = 25
    block[0xEA] = 13
    block[0xEB:0xED] = pack('>H', 15)
    block[0xEF] = 0x01  # SF_JEFF
    block[0x20] = 30
    block[0x21] = 2
    block[0x22:0x24] = pack('>H', 15)
    block[0x25] = 0x08  # DF_POO
    block[0x26] = 33
    block[0x27] = 19
    block[0x28:0x2A] = pack('>H', 15)
    for idx, nm in enumerate((b'Hero', b'Star', b'Bolt', b'Zen', b'King', b'Pizza', b'Gaming')):
        block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    return block.hex()


def chosen_four_status_seed():
    block = bytearray(320)
    block[:32] = pack('>16H', 0x5044, 1648, 1392, 4, 184, 10, 5, 65000,
                      12450, 48, 0, 0, 82, 0, 1, 1)
    block[0x20] = 122
    block[0x21] = 9
    block[0x22:0x24] = pack('>H', 65000)
    block[0x24] = 0xFF
    block[0x25] = 0xFF
    block[0x26] = 128
    block[0x27] = 76
    block[0x28:0x2A] = pack('>H', 65000)
    block[0x2A] = 0xFF
    block[0x2B] = 0xFF
    block[0x2C] = 0x0F  # FN_NIGHTMARE -> Ness MaxHP 184/184!
    block[0x30] = 25    # Legendary bat (Off+110)
    block[0x31] = 34    # Holy fry pan (Off+80)
    block[0x32] = 48    # Gaia beam (Off+125)
    block[0x33] = 35    # Sword of kings (Off+30!)
    block[0x34] = 72    # Goddess band (Def+80)
    block[0x35] = 80    # Goddess ribbon (Def+110)
    block[0x36] = 86    # Souvenir coin (Def+80)
    block[0x37] = 63    # Cloak of kings (Def+80)
    block[0x38] = 3     # Strawberry flavor
    block[0x3A:0x3E] = pack('>2H', 24800, 48)
    block[0xE7] = 0xFF
    block[0xE8] = 0xFF
    block[0xE9] = 120
    block[0xEA] = 70
    block[0xEB:0xED] = pack('>H', 65000)
    block[0xED] = 7
    block[0xEE] = 0xFF
    block[0xEF] = 0xFF
    for idx, nm in enumerate((b'Hero', b'Star', b'Bolt', b'Zen', b'King', b'Pizza', b'Gaming')):
        block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    return block.hex()


def saturn_inn_seed():
    return seed_save(5496, 7364, 0, hp=14, pp=2, xp=240, cash=200, flavor_ov=2)


SHOTS = [
    (
        'battle_viewer_stats',
        10500,
        None,
        4,   # Battle-Viewer.cmd (starts on #4/55 Starman Junior HP 200 O11 D10)
        [
            (1800, UP),       # Compare 15-bit SNES vs 18-bit pair
            (3200, UP),       # Back to 18-bit pair
            (4400, DOWN),     # +8 jump -> #12/55 Captain Strong!
            (6000, DOWN),     # +8 jump -> #20/55!
            (7400, DUEL),     # Toggle 60 Hz Enhanced <-> 30 Hz Original
            (8800, MENU),     # Show updated Battle Viewer controls (including Down +8)
        ],
    ),
    (
        'multi_hero_levelup',
        5500,
        multi_levelup_seed(),
        0,
        [
            (700, DUEL),      # Engage Runaway Dog with full 4-hero party!
            (1800, OK),       # Hero Legendary bat 1-hit -> YOU WON! +Star,Bolt,Zen LV up! Hero LV 3!
        ],
    ),
    (
        'chosen_four_status',
        7000,
        chosen_four_status_seed(),
        0,
        [
            (600, MENU),
            (1200, UP), (1700, OK),    # Keepsakes (8/8)
            (2500, MENU),              # Status (Hero 184/184, Zen Off+30 Sword of kings, Stone 8/8, PSI Gaming!)
            (4200, RIGHT),             # Banana flavor
            (5600, RIGHT),             # Peanut flavor
        ],
    ),
    (
        'saturn_free_inn',
        7000,
        saturn_inn_seed(),
        0,
        [
            (700, OK),        # Talk to Saturn Valley Innkeeper (free stay!)
            (2200, OK),       # Confirm Yes -> smooth 60 Hz fade + full party heal!
            (4600, OK),       # Dismiss "Good morning!"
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
        raise SystemExit('Usage: python -B port/record_world_and_viewer.py GAME WORK_DIR OUT.mp4')
    game, work, out = (Path(a).resolve() for a in sys.argv[1:4])
    work.mkdir(parents=True, exist_ok=False)
    total_frames = sum(shoot(game, work, name, ms, initial, entry, events) for name, ms, initial, entry, events in SHOTS)
    finish(work, out, total_frames)
    print(f'DONE: {out}', flush=True)


if __name__ == '__main__':
    main()
