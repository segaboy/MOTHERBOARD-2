"""Record a 60 Hz dual-display video showcasing MOTHERBOARD 2 v1.2.0 dev.25
upgrades: Sprite-Viewer.cmd live 15-bit vs 18-bit side-by-side comparison with
#N/21 +N new shades counter & Up/Down +-5 jump, Saturn Valley Hot Springs
($0 heal), Dalaam's Talking Rock Dad telephone, and Scaraba Hotel's ATM.

    python -B port/record_sprite_and_world.py GAME WORK_DIR OUT.mp4
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys

from record import SHARE_LIMIT, render_movie, verify_capture, verify_movie
from test_shops_and_flavors import (
    BACK, DOWN, LEFT, MENU, OK, RIGHT, UP, seed_save,
)
from verify import controls, run


SHOTS = [
    (
        'sprite_viewer_18bit',
        9500,
        None,
        5,   # Sprite-Viewer.cmd (#1/21 -> RIGHT -> DOWN +5 -> F backdrop!)
        [
            (1800, RIGHT),    # #2/21
            (3200, DOWN),     # +5 jump -> #7/21!
            (4800, DOWN),     # +5 jump -> #12/21!
            (6300, OK),       # Cycle backdrop to light paper
            (7600, DOWN),     # +5 jump -> #17/21!
        ],
    ),
    (
        'saturn_hot_springs',
        6800,
        seed_save(528, 7396, 0, hp=14, pp=2, xp=240, cash=200, flavor_ov=2),
        0,
        [
            (700, OK),        # "(Hot springs... Rest here.)"
            (2200, OK),       # Confirm Yes -> smooth 60 Hz fade + full party heal ($0!)
            (4800, OK),       # Dismiss "Good morning!"
        ],
    ),
    (
        'dalaam_talking_rock',
        5500,
        seed_save(6936, 8332, 0, hp=120, xp=12000, victories=18,
                  bank_cash=400, bank_wins=14, flavor_ov=4),
        0,
        [
            (700, OK),        # Talk to Dalaam's Talking Rock -> Dad saves & wires $100!
            (3800, OK),       # Close Dad's call
        ],
    ),
    (
        'scaraba_hotel_atm',
        7000,
        seed_save(6584, 5844, 0, hp=144, cash=120, victories=24,
                  bank_cash=500, bank_wins=20, flavor_ov=3),
        0,
        [
            (700, OK),        # Open Scaraba Hotel ATM (Dad sent $100 -> $600 bank!)
            (2200, OK),       # Withdraw $100
            (3800, DOWN), (4400, OK),   # Withdraw All -> cash=$720, bank=$0!
            (5800, BACK),     # Exit ATM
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
    # Clean multi-GB uncompressed per-frame BMPs/RGB once the shot MP4 is verified.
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
        raise SystemExit('Usage: python -B port/record_sprite_and_world.py GAME WORK_DIR OUT.mp4')
    game, work, out = (Path(a).resolve() for a in sys.argv[1:4])
    work.mkdir(parents=True, exist_ok=False)
    total_frames = 0
    for name, ms, initial, entry, events in SHOTS:
        total_frames += shoot(game, work, name, ms, initial, entry, events)
    finish(work, out, total_frames)
    print(f'DONE: {out}', flush=True)


if __name__ == '__main__':
    main()
