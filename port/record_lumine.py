"""Record a 60 Hz dual-display progress movie for MOTHERBOARD 2 v0.16.

    python -B port/record_lumine.py GAME WORK_DIR OUT.mp4

Joins two unedited controller replays with live BootHush telemetry:
  1. Lumine Hall -> Electro Specter (3092 HP dual-layer boss!) -> Lumine Hall #7
     Sanctuary & Sound Stone Melody #7!
  2. Lost Underworld dinosaurs -> Fire Spring Cave -> Carbon Dog (1672 HP dual-layer
     boss, PSI Freeze weakness!) -> Fire Spring #8 Sanctuary -> Sound Stone playback
     showing ALL EIGHT (8/8!!) GLOWING SANCTUARY ICONS & Melody #8!
Automatically produces a 720p *-Share.mp4 under 19.8 MB if the 1080p file
exceeds the sharing limit.
"""
import json
from pathlib import Path
from struct import unpack
import subprocess
import sys

from record import SHARE_LIMIT, render_movie, verify_capture, verify_movie
from test_lumine import (
    BACK, DOWN, E, F, LEFT, LF_CARBON, LF_MELODY7, LF_MELODY8, LF_ROCK,
    LF_SPECTER, LF_TENDA_UW, LUMINE_CLEAR, LUMINE_TALK, RIGHT,
    UNDERWORLD_TREK, UP, seed_save, taps,
)
from verify import controls, run


# Shot 1: Lumine Hall -> Electro Specter (3092 HP dual-layer!) -> Lumine Hall #7 & Melody #7!
LUMINE_SEED = seed_save(
    3504, 224, 0, story=LUMINE_TALK, location=22, lflags=LF_ROCK,
)
LUMINE_EVENTS = [
    *taps(800, F),                                  # Electro Specter taunt
    *taps(2000, BACK),                              # Start Electro Specter (3092 HP dual-layer!)
    *taps(3500, RIGHT, F),                          # Turn 1 Ness: PSI Rockin
    *taps(4400, RIGHT, F),                          # Turn 1 Paula: PSI Freeze
    *taps(5300, RIGHT, F),                          # Turn 1 Jeff: Bottle Rocket
    *taps(6200, RIGHT, F),                          # Turn 1 Poo: PSI Starstorm
    *taps(7600, RIGHT, F),                          # Turn 2 Ness: PSI Rockin
    *taps(8500, RIGHT, F),                          # Turn 2 Paula: PSI Freeze
    *taps(9400, RIGHT, F),                          # Turn 2 Jeff: Bottle Rocket
    *taps(10300, RIGHT, F),                         # Turn 2 Poo: PSI Starstorm
    *taps(11700, DOWN, F),                          # Turn 3 Ness: Snack
    *taps(12600, RIGHT, F),                         # Turn 3 Paula: PSI Freeze
    *taps(13500, RIGHT, F),                         # Turn 3 Jeff: Bottle Rocket
    *taps(14400, RIGHT, F),                         # Turn 3 Poo: PSI Starstorm
    *taps(15800, F),                                # Turn 4 Ness: Bash
    *taps(16700, RIGHT, F),                         # Turn 4 Paula: PSI Freeze
    *taps(17600, RIGHT, F),                         # Turn 4 Jeff: Bottle Rocket
    *taps(18500, DOWN, F),                          # Turn 4 Poo: PSI Lifeup!
    *taps(19900, F),                                # Turn 5 Ness: Bash
    *taps(20800, RIGHT, F),                         # Turn 5 Paula: PSI Freeze
    *taps(21700, RIGHT, F),                         # Turn 5 Jeff: Bottle Rocket
    *taps(22600, RIGHT, F),                         # Turn 5 Poo: PSI Starstorm
    *taps(24000, F),                                # Turn 6 Ness: Bash
    *taps(24900, RIGHT, F),                         # Turn 6 Paula: PSI Freeze
    *taps(25800, RIGHT, F),                         # Turn 6 Jeff: Bottle Rocket
    *taps(26700, RIGHT, F),                         # Turn 6 Poo: PSI Starstorm
    *taps(28100, F),                                # Turn 7 Ness: Bash
    *taps(29000, RIGHT, F),                         # Turn 7 Paula: PSI Freeze
    *taps(29900, RIGHT, F),                         # Turn 7 Jeff: Bottle Rocket
    *taps(30800, RIGHT, F),                         # Turn 7 Poo: PSI Starstorm -> WIN!
    *taps(32300, F),                                # Dismiss victory -> LF_SPECTER
    *taps(33300, E, F),                             # Jump below Lumine Hall #7 door
    (34900, UP, 700),                               # Enter Lumine Hall #7 Sanctuary!
    (36300, LEFT, 1000),                            # Step west onto glowing hall -> Melody #7!
    *taps(38400, BACK),                             # Dismiss Lumine Hall #7 vision box
]

# Shot 2: Lost Underworld -> Fire Spring Cave -> Carbon Dog (dual-layer, PSI Freeze!)
# -> Fire Spring #8 Sanctuary -> Sound Stone showing ALL 8/8 GLOWING SANCTUARY ICONS!
FIRE_SEED = seed_save(
    1872, 3112, 0, story=UNDERWORLD_TREK, location=23,
    lflags=LF_ROCK | LF_SPECTER | LF_MELODY7 | LF_TENDA_UW,
)
FIRE_EVENTS = [
    (800, UP, 700),                                 # Enter Fire Spring Cave!
    *taps(2400, E, F),                              # Jump below Carbon Dog (3344,6392)
    *taps(4000, F),                                 # Carbon Dog taunt
    *taps(5200, BACK),                              # Start Carbon Dog (1672 HP dual-layer!)
    *taps(6700, RIGHT, F),                          # Turn 1 Ness: PSI Rockin
    *taps(7600, RIGHT, F),                          # Turn 1 Paula: PSI Freeze (+36 Carbon chills!)
    *taps(8500, RIGHT, F),                          # Turn 1 Jeff: Bottle Rocket
    *taps(9400, RIGHT, F),                          # Turn 1 Poo: PSI Starstorm
    *taps(10800, RIGHT, F),                         # Turn 2 Ness: PSI Rockin
    *taps(11700, RIGHT, F),                         # Turn 2 Paula: PSI Freeze
    *taps(12600, RIGHT, F),                         # Turn 2 Jeff: Bottle Rocket
    *taps(13500, RIGHT, F),                         # Turn 2 Poo: PSI Starstorm
    *taps(14900, F),                                # Turn 3 Ness: Bash
    *taps(15800, RIGHT, F),                         # Turn 3 Paula: PSI Freeze
    *taps(16700, RIGHT, F),                         # Turn 3 Jeff: Bottle Rocket
    *taps(17600, RIGHT, F),                         # Turn 3 Poo: PSI Starstorm -> WIN!
    *taps(19100, F),                                # Dismiss victory -> LF_CARBON
    *taps(20100, E, F),                             # Jump below Fire Spring #8 door
    (21700, UP, 700),                               # Enter Fire Spring #8 Sanctuary!
    (23100, DOWN, 300), (23450, LEFT, 1100),        # Walk around rock to Fire Spring -> Melody #8 (8/8!!)!
    *taps(25500, BACK),                             # Dismiss Fire Spring #8 vision box
    *taps(26300, E, UP, F, UP, step=400),           # Keepsakes -> UP -> Sound Stone ALL 8/8 GLOWING ICONS!
]

SHOTS = {
    'lumine': (39800, LUMINE_EVENTS, LUMINE_SEED),
    'fire': (34200, FIRE_EVENTS, FIRE_SEED),
}


def shoot(game, folder, shot, encode=False):
    ms, events, initial = SHOTS[shot]
    d = folder / shot
    exe = game / 'boothush.exe'
    if not encode:
        keys = controls(*events)
        mode, x, y, save, result = run(
            game, exe, folder, shot, ms, keys, battery=shot + '.bhs',
            overlay=initial, video=60, start_night=34,
        )
        stats = unpack('>16H', save)
        raw = (folder / (shot + '.bhs')).read_bytes()[-256:]
        lf = raw[0x2b]
        print(shot, mode, x, y, stats[12], hex(lf), flush=True)
        assert result['input_accounting']['delivered'] == len(keys)
        assert not result['video']['dropped_frames']
        if shot == 'lumine':
            assert stats[12] == UNDERWORLD_TREK and (lf & (LF_SPECTER | LF_MELODY7)) == (LF_SPECTER | LF_MELODY7), (stats[12], hex(lf))
        else:
            assert stats[12] == LUMINE_CLEAR and (lf & (LF_CARBON | LF_MELODY8)) == (LF_CARBON | LF_MELODY8), (stats[12], hex(lf))
    verify_capture(exe, d / 'run', d / 'view.bmp', d / 'panel')
    render_movie(exe, d / 'run', d / 'panel', folder / (shot + '.mp4'))


def finish(folder, out):
    listing = folder / 'shots.txt'
    listing.write_text("file 'lumine.mp4'\nfile 'fire.mp4'\n", encoding='ascii')
    frames = sum(
        json.loads((folder / s / 'run/run_manifest.json').read_bytes())['video']['captured_frames']
        for s in ('lumine', 'fire')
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
            '-c:v', 'libx264', '-b:v', f'{budget}k', '-threads', '6',
            '-preset', 'veryfast', '-pix_fmt', 'yuv420p',
            '-passlogfile', folder / 'rate',
        ]
        subprocess.run(cmd + ['-pass', '1', '-an', '-f', 'null', '-'], check=True)
        subprocess.run(
            cmd + ['-pass', '2', '-c:a', 'aac', '-b:a', '112k', '-movflags', '+faststart', small],
            check=True,
        )
        assert small.stat().st_size <= SHARE_LIMIT
        verify_movie(small, 720, frames, 60)


if __name__ == '__main__':
    game, folder, out = (Path(a).resolve() for a in sys.argv[1:4])
    for shot in sys.argv[4:] or ['lumine', 'fire', 'finish']:
        if shot == 'finish':
            finish(folder, out)
        else:
            shoot(game, folder, shot.removesuffix('-encode'), shot.endswith('-encode'))
