"""Record a 60 Hz dual-display progress movie for MOTHERBOARD 2 v0.14.

    python -B port/record_dalaam.py GAME WORK_DIR OUT.mp4

Joins three unedited controller replays with live BootHush telemetry:
  1. Winters Rainy Circle Cave -> Shrooom! dual-layer boss battle -> Rainy Circle #4
     Sanctuary & Sound Stone Melody #4.
  2. Dr. Andonuts' Lab Sky Runner flight to Summers -> Magic Cake dream to Dalaam ->
     Mu Training -> Dalaam Palace where Prince Poo joins -> 4-hero conga line!
  3. Fourside Sewers 4-hero conga line -> Plague Rat of Doom dual-layer boss with
     QUADRUPLE rolling HP reels and Poo's PSI Starstorm -> Magnet Hill #5 Sanctuary
     -> Sound Stone playback showing 5/8 glowing Sanctuary icons and Melody #5!
Automatically produces a 720p *-Share.mp4 under 19.8 MB if the 1080p file
exceeds the sharing limit.
"""
import json
from pathlib import Path
from struct import unpack
import subprocess
import sys

from record import SHARE_LIMIT, render_movie, verify_capture, verify_movie
from test_dalaam import (
    BACK, DALAAM_CLEAR, DF_MELODY4, DF_MELODY5, DF_MU, DF_POO,
    DF_RAT, DF_REVITALIZER, DF_SHROOOM, DF_SUMMERS, DOWN, E, F,
    RIGHT, SEWER_RAT, SUMMERS_CAKE, UP, WINTERS_LAB, seed_save, taps,
)
from verify import controls, run


# Shot 1: Rainy Circle Cave -> Shrooom! dual-layer boss -> Rainy Circle #4 & Melody #4!
RAINY_SEED = seed_save(
    5128, 192, 0, story=WINTERS_LAB, hp=144, pp=10, goods=8, xp=65000,
    cash=6500, victories=30, location=17, php=120, ppp=70, pxp=42000,
    jhp=122, jrk=9, jxp=65000, dflags=DF_REVITALIZER,
)
RAINY_EVENTS = [
    *taps(800, F),                                  # Shrooom! taunt
    *taps(1900, BACK),                              # Start Shrooom! dual-layer boss!
    *taps(3400, RIGHT, F),                          # Turn 1 Ness: PSI Rockin!
    *taps(4200, RIGHT, F),                          # Turn 1 Paula: PSI Freeze!
    *taps(5000, RIGHT, F),                          # Turn 1 Jeff: Bottle Rocket!
    *taps(6100, RIGHT, F),                          # Turn 2 Ness: PSI Rockin!
    *taps(6900, RIGHT, F),                          # Turn 2 Paula: PSI Freeze!
    *taps(7700, RIGHT, F),                          # Turn 2 Jeff: Bottle Rocket!
    *taps(8800, F),                                 # Turn 3 Ness: Bash
    *taps(9600, RIGHT, F),                          # Turn 3 Paula: PSI Freeze
    *taps(10400, RIGHT, F),                         # Turn 3 Jeff: Bottle Rocket
    *taps(11500, F),                                # Turn 4 Ness: Bash
    *taps(12300, RIGHT, F),                         # Turn 4 Paula: PSI Freeze
    *taps(13100, RIGHT, F),                         # Turn 4 Jeff: Bottle Rocket
    *taps(14200, F),                                # Turn 5 Ness: Bash
    *taps(15000, RIGHT, F),                         # Turn 5 Paula: PSI Freeze
    *taps(15800, RIGHT, F),                         # Turn 5 Jeff: Bottle Rocket
    *taps(16900, F),                                # Turn 6 Ness: Bash
    *taps(17700, RIGHT, F),                         # Turn 6 Paula: PSI Freeze
    *taps(18500, RIGHT, F),                         # Turn 6 Jeff: Bottle Rocket -> WIN!
    *taps(19800, F),                                # Dismiss victory -> DF_SHROOOM
    *taps(20800, E, F),                             # Jump below Rainy Circle #4 door (5136,184)
    (22300, UP, 700),                               # Enter Rainy Circle #4 Sanctuary!
    (23700, DOWN, 350), (24100, RIGHT, 1100),       # Walk around rock to Rainy Circle spring -> Melody #4!
    *taps(26400, BACK),                             # Dismiss Sanctuary #4 vision box
]

# Shot 2: Dr. Andonuts' Lab -> Sky Runner to Summers -> Magic Cake dream ->
# Dalaam Mu Training -> Dalaam Palace -> Prince Poo joins -> 4-hero conga line!
DALAAM_SEED = seed_save(
    7984, 2920, 0, story=SUMMERS_CAKE, hp=144, pp=10, goods=8, xp=65000,
    cash=10586, victories=31, location=17, php=120, ppp=70, pxp=65000,
    jhp=122, jrk=9, jxp=65000, dflags=DF_REVITALIZER | DF_SHROOOM | DF_MELODY4,
)
DALAAM_EVENTS = [
    *taps(800, F, BACK, F),                         # Dr. Andonuts Sky Runner -> fly to Summers!
    *taps(2900, BACK),                              # Dismiss Summers welcome
    *taps(3600, E, F),                              # Jump to Magic Cake Lady (4480,2816)
    *taps(5200, F),                                 # Show Magic Cake Lady offer
    *taps(6300, BACK, F),                           # Eat Magic Cake -> Dream of Dalaam!
    *taps(8400, BACK),                              # Dismiss dream box
    *taps(9100, E, F),                              # Jump to Mu Training summit (4968,4152)
    *taps(10700, F, BACK, F),                       # Accept Mu Training -> DF_MU!
    *taps(12200, BACK),                             # Dismiss Mu completion
    *taps(12900, E, F),                             # Jump outside Dalaam Palace (4552,3544)
    (14400, UP, 600),                               # Enter Dalaam Palace!
    *taps(15800, E, F),                             # Jump to Prince Poo on throne!
    *taps(17400, F),                                # Show Poo's join speech
    *taps(18600, BACK),                             # Prince Poo joins! (4-hero party!)
    *taps(19900, BACK),                             # Dismiss join banner
    (20500, DOWN, 800), (21350, RIGHT, 1000),       # Walk Dalaam Palace as FULL 4-HERO CONGA LINE!
]

# Shot 3: Fourside Sewers 4-hero conga line -> Plague Rat of Doom dual-layer boss
# with QUADRUPLE rolling HP reels & Poo PSI Starstorm -> Magnet Hill #5 Sanctuary
# -> Sound Stone playback showing 5/8 glowing Sanctuary icons & Melody #5!
MAGNET_SEED = seed_save(
    3552, 3104, 4, story=SEWER_RAT, hp=144, pp=10, goods=8, xp=65000,
    cash=10586, victories=31, location=16, php=120, ppp=70, pxp=65000,
    jhp=122, jrk=9, jxp=65000,
    dflags=DF_REVITALIZER | DF_SHROOOM | DF_MELODY4 | DF_SUMMERS | DF_MU | DF_POO,
    ohp=128, opp=76, oxp=36000,
)
MAGNET_EVENTS = [
    (800, DOWN, 950),                               # March 4-hero conga line south toward Plague Rat!
    *taps(2000, F),                                 # Plague Rat of Doom taunt
    *taps(3200, BACK),                              # Start Plague Rat of Doom (4 heroes & 4 HP reels!)
    *taps(4700, RIGHT, F),                          # Turn 1 Ness: PSI Rockin!
    *taps(5600, RIGHT, F),                          # Turn 1 Paula: PSI Freeze!
    *taps(6500, RIGHT, F),                          # Turn 1 Jeff: Bottle Rocket!
    *taps(7400, RIGHT, F),                          # Turn 1 Poo: PSI STARSTORM!!
    *taps(8800, RIGHT, F),                          # Turn 2 Ness: PSI Rockin!
    *taps(9700, RIGHT, F),                          # Turn 2 Paula: PSI Freeze!
    *taps(10600, RIGHT, F),                         # Turn 2 Jeff: Bottle Rocket!
    *taps(11500, RIGHT, F),                         # Turn 2 Poo: PSI STARSTORM!!
    *taps(12900, F),                                # Turn 3 Ness: Bash
    *taps(13800, RIGHT, F),                         # Turn 3 Paula: PSI Freeze!
    *taps(14700, RIGHT, F),                         # Turn 3 Jeff: Bottle Rocket!
    *taps(15600, RIGHT, F),                         # Turn 3 Poo: PSI STARSTORM!!
    *taps(17000, F),                                # Turn 4 Ness: Bash
    *taps(17900, RIGHT, F),                         # Turn 4 Paula: PSI Freeze -> WIN!
    *taps(19400, F),                                # Dismiss victory -> DF_RAT!
    *taps(20400, E, F),                             # Jump below Sewer exit
    (22000, UP, 700),                               # Exit into Magnet Hill #5 courtyard!
    *taps(23500, E, F),                             # Jump to Magnet Hill #5 Sanctuary
    *taps(25100, F),                                # Activate Magnet Hill #5 -> Melody #5!
    *taps(26600, BACK),                             # Dismiss Sanctuary #5 vision box
    *taps(27400, E, UP, F, UP, step=400),           # Keepsakes -> UP -> Sound Stone 5/8 glowing icons + Melody #5!
]

SHOTS = {
    'rainy': (27800, RAINY_EVENTS, RAINY_SEED),
    'dalaam': (22800, DALAAM_EVENTS, DALAAM_SEED),
    'magnet': (35200, MAGNET_EVENTS, MAGNET_SEED),
}


def shoot(game, folder, shot, encode=False):
    ms, events, initial = SHOTS[shot]
    d = folder / shot
    exe = game / 'boothush.exe'
    if not encode:
        keys = controls(*events)
        mode, x, y, save, result = run(
            game, exe, folder, shot, ms, keys, battery=shot + '.bhs',
            overlay=initial, video=60, start_night=32,
        )
        stats = unpack('>16H', save)
        raw = (folder / (shot + '.bhs')).read_bytes()[-256:]
        df = raw[0x25]
        print(shot, mode, x, y, stats[12], hex(df), flush=True)
        assert result['input_accounting']['delivered'] == len(keys)
        assert not result['video']['dropped_frames']
        if shot == 'rainy':
            assert stats[12] == SUMMERS_CAKE and (df & (DF_SHROOOM | DF_MELODY4)) == (DF_SHROOOM | DF_MELODY4), (stats[12], hex(df))
        elif shot == 'dalaam':
            assert stats[12] == SEWER_RAT and (df & (DF_SUMMERS | DF_MU | DF_POO)) == (DF_SUMMERS | DF_MU | DF_POO), (stats[12], hex(df))
        else:
            assert stats[12] == DALAAM_CLEAR and df == 0xff, (stats[12], hex(df))
    verify_capture(exe, d / 'run', d / 'view.bmp', d / 'panel')
    render_movie(exe, d / 'run', d / 'panel', folder / (shot + '.mp4'))


def finish(folder, out):
    listing = folder / 'shots.txt'
    listing.write_text("file 'rainy.mp4'\nfile 'dalaam.mp4'\nfile 'magnet.mp4'\n", encoding='ascii')
    frames = sum(
        json.loads((folder / s / 'run/run_manifest.json').read_bytes())['video']['captured_frames']
        for s in ('rainy', 'dalaam', 'magnet')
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
    for shot in sys.argv[4:] or ['rainy', 'dalaam', 'magnet', 'finish']:
        if shot == 'finish':
            finish(folder, out)
        else:
            shoot(game, folder, shot.removesuffix('-encode'), shot.endswith('-encode'))
