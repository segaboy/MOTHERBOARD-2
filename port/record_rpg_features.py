"""Record a 60 Hz dual-display progress movie for MOTHERBOARD 2 v1.2.0 RPG features:
all 5 EarthBound window flavors, Party Status & Equipment, ROM Shops, Hotel Onett,
Dad Telephone, ATM Banking, Custom Names / PSI <Favorite Thing>! and SMAAAASH!! crits.

    python -B port/record_rpg_features.py GAME WORK_DIR OUT.mp4

Joins five unedited controller replays with live BootHush 3-CPU / 11-bank telemetry:
  1. All 5 ROM window flavors cycled live + Party Status & Equipment screen.
  2. Onett Drugstore shop: buy Tee ball bat & Baseball cap, sell a spare snack.
  3. Hotel Onett lobby: call Dad on the telephone (save + EXP + ATM allowance),
     step over to the front desk, and stay the night with smooth 60 Hz fades.
  4. Onett Drugstore ATM (Strawberry flavor): withdraw & deposit Dad's funds.
  5. Custom names & Banana battle flavor: PSI Gaming! + SMAAAASH!! critical hit!
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys

from record import SHARE_LIMIT, render_movie, verify_capture, verify_movie
from test_shops_and_flavors import (
    BACK, DOWN, DUEL, LEFT, MENU, OK, RIGHT, UP, seed_save, taps,
)
from verify import controls, run


def custom_battle_seed():
    block = bytearray(320)
    block[:256] = bytes.fromhex(
        seed_save(1648, 1392, 4, hp=250, pp=10, goods=0, xp=0, victories=3, flavor_ov=4)
    )
    names = [b'Hero', b'Star', b'Jeff', b'Poo', b'King', b'Pizza', b'Gaming']
    for idx, nm in enumerate(names):
        block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    return block.hex()


SHOTS = [
    (
        'flavors_status',
        9600,
        seed_save(1648, 1392, 4, hp=55, pp=8, xp=240, cash=321,
                  bat=1, eq_w=22, eq_a=69, bank_cash=420, bank_wins=5),
        [
            (700, MENU),
            (1500, RIGHT),   # Mint
            (2300, RIGHT),   # Strawberry
            (3100, RIGHT),   # Banana
            (3900, RIGHT),   # Peanut
            (4700, UP),
            (5300, OK),      # Party Status & Equipment screen!
            (6900, RIGHT),   # Plain on Status
            (7700, RIGHT),   # Mint on Status
            (8500, BACK),
            (9000, BACK),
        ],
    ),
    (
        'drugstore',
        8600,
        seed_save(7872, 1500, 0, cash=200, goods=4, location=10, flavor_ov=2),
        [
            (700, OK),                    # Open Onett Drugstore
            (1800, DOWN), (2400, OK),     # Buy Tee ball bat ($48)
            (3500, DOWN), (4000, DOWN), (4600, OK),  # Buy Baseball cap ($19)
            (5700, DOWN), (6200, DOWN), (6800, OK),  # Sell 1 snack (+$10)
            (7800, BACK),                 # Exit shop
        ],
    ),
    (
        'hotel_and_dad',
        9600,
        seed_save(8000, 1492, 0, hp=14, pp=2, cash=100, xp=240,
                  victories=6, bank_cash=100, bank_wins=2, flavor_ov=5),
        [
            (700, OK),                    # Call Dad on Hotel Onett phone!
            (2900, OK),                   # Close Dad's call
            (3500, RIGHT, 360),           # Walk right along front of counter to Clerk (8024, 1492)
            (4000, UP, 120),
            (4400, OK),                   # Talk to Hotel Clerk ($35)
            (5800, OK),                   # Yes -> smooth 60 Hz fade + full heal!
            (7900, OK),                   # Close "Good morning!"
        ],
    ),
    (
        'atm_bank',
        7600,
        seed_save(7784, 1486, 0, cash=50, victories=8, location=10,
                  bank_cash=200, bank_wins=4, flavor_ov=3),
        [
            (700, OK),                    # Open ATM (Dad sent $100!)
            (2100, OK),                   # Withdraw $100
            (3400, DOWN), (3900, DOWN), (4500, OK),  # Deposit $100
            (5600, UP), (6200, OK),       # Withdraw All
            (7000, BACK),                 # Exit ATM
        ],
    ),
    (
        'custom_smaaash',
        12000,
        custom_battle_seed(),
        [
            (700, DUEL),                  # Engage Starman Junior (Banana flavor!)
            # 9 rapid Bash turns land deterministic SMAAAASH!! on turn 9,
            # then cast PSI Gaming! and PSI Lifeup! rescue!
            *[(1700 + i * 650, OK) for i in range(9)],
            (8400, RIGHT), (8900, OK),    # PSI Gaming!
            (10100, DOWN), (10500, LEFT), (10900, OK),  # PSI Lifeup! (0 snacks)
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
    if name == 'hotel_and_dad':
        assert int.from_bytes(save[8:10], 'big') > 14, 'Hotel stay did not complete'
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
        raise SystemExit('Usage: python -B port/record_rpg_features.py GAME WORK_DIR OUT.mp4')
    game, work, out = (Path(a).resolve() for a in sys.argv[1:4])
    work.mkdir(parents=True, exist_ok=False)
    total_frames = sum(shoot(game, work, name, ms, initial, events) for name, ms, initial, events in SHOTS)
    finish(work, out, total_frames)
    print(f'DONE: {out}', flush=True)


if __name__ == '__main__':
    main()
