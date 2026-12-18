"""Record a 60 Hz dual-display progress movie for MOTHERBOARD 2 v0.15.

    python -B port/record_scaraba.py GAME WORK_DIR OUT.mp4

Joins three unedited controller replays with live BootHush telemetry:
  1. Summers dock -> Kraken (128x64 dual-layer!) -> Scaraba & Pyramid ->
     Guardian General -> Hawk Eye submarine to Deep Darkness!
  2. Deep Darkness -> Master Barf (128x64 dual-layer, Poo's Starstorm finish!) ->
     Tenda Village Cave -> Chief Tenda cured with Overcoming Shyness!
  3. Dalaam Pink Cloud Cave -> Thunder and Storm dual-layer boss -> Pink Cloud #6
     Sanctuary -> Sound Stone playback showing 6/8 glowing Sanctuary icons & Melody #6!
Automatically produces a 720p *-Share.mp4 under 19.8 MB if the 1080p file
exceeds the sharing limit.
"""
import json
from pathlib import Path
from struct import unpack
import subprocess
import sys

from record import SHARE_LIMIT, render_movie, verify_capture, verify_movie
from test_scaraba import (
    BACK, DARKNESS_BARF, DOWN, E, F, LEFT, PINK_CLOUD, RIGHT, SCARABA_CLEAR,
    SCARABA_SAIL, SCF_BARF, SCF_GENERAL, SCF_HAWKEYE, SCF_KRAKEN, SCF_MELODY6,
    SCF_TENDA, SCF_THUNDER, UP, seed_save, taps,
)
from verify import controls, run


# Shot 1: Summers Sailor -> Kraken (128x64!) -> Scaraba -> Pyramid -> Guardian General -> Hawk Eye!
KRAKEN_SEED = seed_save(6944, 2872, 2, story=SCARABA_SAIL, location=18, sflags2=0)
KRAKEN_EVENTS = [
    *taps(800, F, BACK, F),                         # Summers Sailor -> Yes -> Kraken!
    *taps(2600, RIGHT, F),                          # Turn 1 Ness: PSI Rockin!
    *taps(3500, RIGHT, F),                          # Turn 1 Paula: PSI Freeze! (Kraken chills!)
    *taps(4400, RIGHT, F),                          # Turn 1 Jeff: Bottle Rocket!
    *taps(5300, RIGHT, F),                          # Turn 1 Poo: PSI Starstorm!
    *taps(6600, RIGHT, F),                          # Turn 2 Ness: PSI Rockin!
    *taps(7500, RIGHT, F),                          # Turn 2 Paula: PSI Freeze!
    *taps(8400, RIGHT, F),                          # Turn 2 Jeff: Bottle Rocket!
    *taps(9300, RIGHT, F),                          # Turn 2 Poo: PSI Starstorm -> WIN!
    *taps(10700, F),                                # Dismiss victory -> lands in Scaraba!
    *taps(12600, BACK),                             # Dismiss Scaraba welcome
    *taps(13300, E, F),                             # Jump outside Pyramid
    (14900, UP, 700),                               # Enter Pyramid!
    *taps(16400, E, F),                             # Jump to Guardian General
    *taps(18000, F, BACK),                          # Challenge Guardian General!
    *taps(19600, F),                                # Turn 1 Ness: Bash
    *taps(20500, RIGHT, F),                         # Turn 1 Paula: PSI Freeze
    *taps(21400, RIGHT, F),                         # Turn 1 Jeff: Bottle Rocket
    *taps(22300, RIGHT, F),                         # Turn 1 Poo: PSI Starstorm
    *taps(23600, F),                                # Turn 2 Ness: Bash
    *taps(24500, RIGHT, F),                         # Turn 2 Paula: PSI Freeze
    *taps(25400, RIGHT, F),                         # Turn 2 Jeff: Bottle Rocket
    *taps(26300, RIGHT, F),                         # Turn 2 Poo: PSI Starstorm -> WIN!
    *taps(27700, F),                                # Dismiss victory -> SCF_GENERAL
    *taps(29200, BACK),                             # Dismiss General note
    *taps(29900, E, F),                             # Jump to Hawk Eye casket
    *taps(31500, F, BACK),                          # Claim Hawk Eye -> submarine to Deep Darkness!
    *taps(33500, BACK),                             # Dismiss Deep Darkness arrival
]

# Shot 2: Deep Darkness -> Master Barf (128x64 dual-layer, Starstorm blasts Barf!) -> Tenda Village Shyness Cure!
BARF_SEED = seed_save(
    5400, 7168, 6, story=DARKNESS_BARF, location=21,
    sflags2=SCF_KRAKEN | SCF_GENERAL | SCF_HAWKEYE,
)
BARF_EVENTS = [
    *taps(800, F, BACK),                            # Engage Master Barf (128x64 dual-layer!)
    *taps(2400, RIGHT, F),                          # Turn 1 Ness: PSI Rockin!
    *taps(3300, RIGHT, F),                          # Turn 1 Paula: PSI Freeze!
    *taps(4200, RIGHT, F),                          # Turn 1 Jeff: Bottle Rocket!
    *taps(5100, RIGHT, F),                          # Turn 1 Poo: Starstorm blasts Barf!
    *taps(6500, RIGHT, F),                          # Turn 2 Ness: PSI Rockin!
    *taps(7400, RIGHT, F),                          # Turn 2 Paula: PSI Freeze!
    *taps(8300, RIGHT, F),                          # Turn 2 Jeff: Bottle Rocket!
    *taps(9200, RIGHT, F),                          # Turn 2 Poo: Starstorm blasts Barf -> WIN!
    *taps(10700, F),                                # Dismiss victory -> SCF_BARF
    *taps(12200, BACK),                             # Dismiss Barf post note
    *taps(12900, E, F),                             # Jump outside Tenda Cave
    (14500, UP, 700),                               # Enter Tenda Cave!
    *taps(16000, E, F),                             # Jump to Chief Tenda
    *taps(17600, F, BACK, F),                       # Share Overcoming Shyness -> Tenda cheers!
    *taps(19400, BACK),                             # Dismiss cheer
]

# Shot 3: Dalaam Pink Cloud Cave -> Thunder and Storm (dual-layer!) -> Pink Cloud #6 Sanctuary -> Sound Stone 6/8!
PINK_SEED = seed_save(
    2080, 5536, 0, story=PINK_CLOUD, location=20,
    sflags2=SCF_KRAKEN | SCF_GENERAL | SCF_HAWKEYE | SCF_BARF | SCF_TENDA,
)
PINK_EVENTS = [
    *taps(800, F),                                  # Thunder and Storm taunt
    *taps(2000, BACK),                              # Start Thunder and Storm (2065 HP, dual-layer!)
    *taps(3500, RIGHT, F),                          # Turn 1 Ness: PSI Rockin
    *taps(4400, RIGHT, F),                          # Turn 1 Paula: PSI Freeze
    *taps(5300, RIGHT, F),                          # Turn 1 Jeff: Bottle Rocket
    *taps(6200, RIGHT, F),                          # Turn 1 Poo: PSI Starstorm
    *taps(7600, RIGHT, F),                          # Turn 2 Ness: PSI Rockin
    *taps(8500, RIGHT, F),                          # Turn 2 Paula: PSI Freeze
    *taps(9400, RIGHT, F),                          # Turn 2 Jeff: Bottle Rocket
    *taps(10300, RIGHT, F),                         # Turn 2 Poo: PSI Starstorm
    *taps(11700, F),                                # Turn 3 Ness: Bash
    *taps(12600, RIGHT, F),                         # Turn 3 Paula: PSI Freeze
    *taps(13500, RIGHT, F),                         # Turn 3 Jeff: Bottle Rocket
    *taps(14400, RIGHT, F),                         # Turn 3 Poo: PSI Starstorm
    *taps(15800, F),                                # Turn 4 Ness: Bash
    *taps(16700, RIGHT, F),                         # Turn 4 Paula: PSI Freeze
    *taps(17600, RIGHT, F),                         # Turn 4 Jeff: Bottle Rocket
    *taps(18500, RIGHT, F),                         # Turn 4 Poo: PSI Starstorm -> WIN!
    *taps(20000, F),                                # Dismiss victory -> SCF_THUNDER
    *taps(21000, E, F),                             # Jump east of Pink Cloud #6 door
    (22600, LEFT, 700),                             # Enter Pink Cloud #6 Sanctuary!
    (24000, LEFT, 1000),                            # Walk onto Pink Cloud -> Melody #6!
    *taps(26000, BACK),                             # Dismiss Pink Cloud vision box
    *taps(26800, E, UP, F, UP, step=400),           # Keepsakes -> UP -> Sound Stone 6/8 glowing icons + Melody #6!
]

SHOTS = {
    'kraken': (34600, KRAKEN_EVENTS, KRAKEN_SEED),
    'barf': (20600, BARF_EVENTS, BARF_SEED),
    'pink': (34600, PINK_EVENTS, PINK_SEED),
}


def shoot(game, folder, shot, encode=False):
    ms, events, initial = SHOTS[shot]
    d = folder / shot
    exe = game / 'boothush.exe'
    if not encode:
        keys = controls(*events)
        mode, x, y, save, result = run(
            game, exe, folder, shot, ms, keys, battery=shot + '.bhs',
            overlay=initial, video=60, start_night=33,
        )
        stats = unpack('>16H', save)
        raw = (folder / (shot + '.bhs')).read_bytes()[-256:]
        scf = raw[0x2a]
        print(shot, mode, x, y, stats[12], hex(scf), flush=True)
        assert result['input_accounting']['delivered'] == len(keys)
        assert not result['video']['dropped_frames']
        if shot == 'kraken':
            assert stats[12] == DARKNESS_BARF and (scf & (SCF_KRAKEN | SCF_GENERAL | SCF_HAWKEYE)) == (SCF_KRAKEN | SCF_GENERAL | SCF_HAWKEYE), (stats[12], hex(scf))
        elif shot == 'barf':
            assert stats[12] == PINK_CLOUD and (scf & (SCF_BARF | SCF_TENDA)) == (SCF_BARF | SCF_TENDA), (stats[12], hex(scf))
        else:
            assert stats[12] == SCARABA_CLEAR and (scf & (SCF_THUNDER | SCF_MELODY6)) == (SCF_THUNDER | SCF_MELODY6), (stats[12], hex(scf))
    verify_capture(exe, d / 'run', d / 'view.bmp', d / 'panel')
    render_movie(exe, d / 'run', d / 'panel', folder / (shot + '.mp4'))


def finish(folder, out):
    listing = folder / 'shots.txt'
    listing.write_text("file 'kraken.mp4'\nfile 'barf.mp4'\nfile 'pink.mp4'\n", encoding='ascii')
    frames = sum(
        json.loads((folder / s / 'run/run_manifest.json').read_bytes())['video']['captured_frames']
        for s in ('kraken', 'barf', 'pink')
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
    for shot in sys.argv[4:] or ['kraken', 'barf', 'pink', 'finish']:
        if shot == 'finish':
            finish(folder, out)
        else:
            shoot(game, folder, shot.removesuffix('-encode'), shot.endswith('-encode'))
