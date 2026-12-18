"""Record a 60 Hz dual-display progress movie for MOTHERBOARD 2 v1.2.0:
Onett Arcade, Sharks, Frank Fly, Frankystein Mark II, Mayor B.H. Pirkle & Shack Key!

    python -B port/record_sharks.py GAME WORK_DIR OUT.mp4

Joins two unedited controller replays with live BootHush telemetry:
  1. Onett Arcade Yard Shark (Pogo Punk) -> Frank Fly -> back-to-back
     Frankystein Mark II (dual-layer!) -> Frank's defeat & free rest!
  2. Onett City Hall (1F -> Reception -> 2F) -> Mayor B.H. Pirkle granting
     the Key to the Shack -> unlocking the Traveling Entertainer's Shack
     straight into Giant Step!
"""
import json
from pathlib import Path
from struct import unpack
import subprocess
import sys

from record import SHARE_LIMIT, render_movie, verify_capture, verify_movie
from test_sharks import (
    BACK, DOWN, E, F, LEFT, RIGHT, SH_ACTIVE, SH_FRANK, SH_GUARD, SH_KEY,
    SH_ROBOT, SH_UNLOCK, TOWN_MAP, UP, seed_save, taps,
)
from verify import controls, run


ARCADE_SEED = seed_save(1568, 1824, 0, shflags=SH_ACTIVE)
ARCADE_EVENTS = [
    *taps(800, F, BACK),                            # Challenge Arcade Yard Shark -> Pogo Punk!
    *taps(2200, F),                                 # Turn 1: Bash
    *taps(3200, F),                                 # Turn 2: Bash
    *taps(4200, F),                                 # Turn 3: Bash -> Pogo Punk defeated!
    *taps(5600, F),                                 # Dismiss victory
    *taps(6900, BACK),                              # Dismiss Shark steps aside
    *taps(7600, E, F),                              # Jump behind Arcade to Frank (1616,1640)
    *taps(9100, F),                                 # Show Frank's introduction!
    *taps(10300, BACK),                             # Start Frank Fly dual-layer battle!
    *taps(11800, RIGHT, F),                         # Turn 1 Frank: PSI Rockin! (~55 dmg)
    *taps(12900, LEFT, F),                          # Turn 2 Frank: Bash -> Frank defeated!
    *taps(14300, F),                                # Dismiss victory -> Frankystein Mark II intro!
    *taps(16100, BACK),                             # Start Frankystein Mark II dual-layer boss!
    *taps(17700, RIGHT, F),                         # Turn 1 Robot: PSI Rockin! (0->1, ~55 dmg)
    *taps(18800, LEFT, F),                          # Turn 2 Robot: Bash (1->0)
    *taps(19900, F),                                # Turn 3 Robot: Bash
    *taps(21000, F),                                # Turn 4 Robot: Bash
    *taps(22100, F),                                # Turn 5 Robot: Bash -> WIN!
    *taps(23700, F),                                # Dismiss victory -> Frank's Mayor Pirkle tip!
    *taps(25500, BACK),                             # Dismiss Frank post speech
]

MAYOR_SEED = seed_save(
    1616, 1640, 0, hp=66, pp=10, goods=4, xp=381, cash=217, victories=8,
    shflags=SH_ACTIVE | SH_GUARD | SH_FRANK | SH_ROBOT,
)
MAYOR_EVENTS = [
    *taps(800, E, F),                               # Jump outside Onett City Hall (1656,1344)
    (2300, UP, 700),                                # Enter City Hall 1F!
    *taps(3800, E, F),                              # Jump to City Hall 1F inner stairs
    (5300, LEFT, 700),                              # Enter City Hall Reception!
    *taps(6800, E, F),                              # Jump to stairs up to 2F
    (8300, LEFT, 700),                              # Enter City Hall 2F (Mayor's Office)!
    *taps(9800, E, F),                              # Jump to Mayor B.H. Pirkle!
    *taps(11300, F),                                # Show Mayor Pirkle's grand greeting!
    *taps(12900, BACK, F),                          # Accept -> Receive Key to the Shack!
    *taps(14600, BACK),                             # Dismiss Key message
    *taps(15400, E, F),                             # Jump outside Giant Step Shack!
    (17000, UP, 700),                               # Unlock Shack with Key to the Shack!
    *taps(18600, BACK),                             # Dismiss unlock banner
    (19400, UP, 700),                               # Enter Traveling Entertainer's Shack -> Giant Step!
]

SHOTS = {
    'arcade': (26900, ARCADE_EVENTS, ARCADE_SEED),
    'mayor': (21800, MAYOR_EVENTS, MAYOR_SEED),
}


def shoot(game, folder, shot, encode=False):
    ms, events, initial = SHOTS[shot]
    d = folder / shot
    exe = game / 'boothush.exe'
    if not encode:
        keys = controls(*events)
        mode, x, y, save, result = run(
            game, exe, folder, shot, ms, keys, battery=shot + '.bhs',
            overlay=initial, video=60, start_night=36,
        )
        stats = unpack('>16H', save)
        raw = (folder / (shot + '.bhs')).read_bytes()[-256:]
        shf = raw[0x2d]
        print(shot, mode, x, y, stats[12], hex(shf), flush=True)
        assert result['input_accounting']['delivered'] == len(keys)
        assert not result['video']['dropped_frames']
        if shot == 'arcade':
            assert shf == (SH_ACTIVE | SH_GUARD | SH_FRANK | SH_ROBOT), hex(shf)
        else:
            assert shf == (SH_ACTIVE | SH_GUARD | SH_FRANK | SH_ROBOT | SH_KEY | SH_UNLOCK), hex(shf)
            assert x > 6800 and y > 1300, (x, y)
    verify_capture(exe, d / 'run', d / 'view.bmp', d / 'panel')
    render_movie(exe, d / 'run', d / 'panel', folder / (shot + '.mp4'))


def finish(folder, out):
    listing = folder / 'shots.txt'
    listing.write_text("file 'arcade.mp4'\nfile 'mayor.mp4'\n", encoding='ascii')
    frames = sum(
        json.loads((folder / s / 'run/run_manifest.json').read_bytes())['video']['captured_frames']
        for s in ('arcade', 'mayor')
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
            '-vf', 'scale=1280:720:flags=lanczos,setsar=1',
            '-c:v', 'libx264', '-preset', 'slow', '-pix_fmt', 'yuv420p',
            '-b:v', f'{budget}k', '-maxrate', f'{int(budget * 1.3)}k',
            '-bufsize', f'{budget * 2}k', '-fps_mode', 'passthrough',
            '-c:a', 'aac', '-b:a', '112k', '-ac', '2', '-ar', '48000',
            '-movflags', '+faststart', small,
        ]
        subprocess.run(cmd, check=True)
        verify_movie(small, 720, frames, 60)
        assert small.stat().st_size <= SHARE_LIMIT


def main():
    if len(sys.argv) < 4:
        raise SystemExit('usage: record_sharks.py GAME WORK_DIR OUT.mp4 [SHOT|--encode SHOT|--finish]')
    game, folder, out = (Path(a).resolve() for a in sys.argv[1:4])
    folder.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) == 4:
        for name in ('arcade', 'mayor'):
            shoot(game, folder, name)
        finish(folder, out)
    elif sys.argv[4] == '--finish':
        finish(folder, out)
    elif sys.argv[4] == '--encode':
        shoot(game, folder, sys.argv[5], encode=True)
    else:
        shoot(game, folder, sys.argv[4])


if __name__ == '__main__':
    main()
