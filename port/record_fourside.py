"""Record a 60 Hz dual-display progress movie for MOTHERBOARD 2 v0.13.

    python -B port/record_fourside.py GAME WORK_DIR OUT.mp4

Joins two unedited controller replays with live BootHush telemetry:
  1. Fourside Department Store blackout & Paula abduction -> Dept. Store Spook
     with 2-hero Ness & Jeff combat -> Jackie's Cafe -> electric neon Moonside
     walk -> Evil Mani-Mani boss shattering the illusion into the real warehouse.
  2. Monotoli Building -> Clumsy Robot boss (Runaway Five bursts in on Turn 3
     to pull its plug!) -> Monotoli's gold 48th Floor penthouse -> Paula rescue
     reuniting the 3-hero party (Ness, Paula & Jeff)!
Automatically produces a 720p *-Share.mp4 under 19.8 MB if the 1080p file
exceeds the sharing limit.
"""
import json
from pathlib import Path
from struct import unpack
import subprocess
import sys

from record import SHARE_LIMIT, render_movie, verify_capture, verify_movie
from test_fourside import (
    BACK, DEPT_BLACKOUT, DOWN, E, F, FF_CLUMSY, FF_DIAMOND, FF_DIGGER,
    FF_MOONSIDE, FF_PAULA_LOST, FF_RESCUED, FF_SPOOK, FF_TOPOLLA,
    FOURSIDE_CLEAR, LEFT, MONOTOLI_TOWER, MOONSIDE_ENTER, RIGHT, UP,
    seed_save, taps,
)
from verify import controls, run


# Shot 1: Fourside street -> Dept. Store blackout (Paula abducted!) -> Dept.
# Store Spook (Ness + Jeff 2-hero combat) -> Jackie's Cafe -> Neon Moonside
# stroll -> Evil Mani-Mani shattering the illusion!
MOONSIDE_SEED = seed_save(
    3608, 4296, 0, story=DEPT_BLACKOUT, hp=144, pp=10, goods=8, xp=45301,
    cash=3067, victories=27, location=16, php=120, ppp=70, pxp=41801,
    jhp=122, jrk=9, jxp=36801,
    fflags=FF_DIGGER | FF_DIAMOND | FF_TOPOLLA,
)
MOONSIDE_EVENTS = [
    (800, UP, 600),                                 # Enter Fourside Dept. Store
    *taps(2000, E, F),                              # Jump to top-floor office door (4384,6240)
    (3200, LEFT, 600),                              # Blackout! Paula kidnapped!
    *taps(4700, BACK),                              # Dismiss abduction box
    (5400, LEFT, 1200),                             # Approach Dept. Store Spook -> 2-hero fight!
    *taps(7500, BACK),                              # Begin Dept. Store Spook (Ness + Jeff!)
    *taps(9000, RIGHT, F),                          # Turn 1 Ness: PSI Rockin!
    *taps(9900, RIGHT, F),                          # Turn 1 Jeff: Bottle Rocket!
    *taps(11200, RIGHT, F),                         # Turn 2 Ness: PSI Rockin!
    *taps(12100, RIGHT, F),                         # Turn 2 Jeff: Bottle Rocket!
    *taps(13400, F),                                # Turn 3 Ness: Bash
    *taps(14300, RIGHT, F),                         # Turn 3 Jeff: Bottle Rocket -> WIN!
    *taps(15700, F),                                # Dismiss victory -> Spook dying words
    *taps(16800, BACK),                             # Dismiss Spook post speech
    *taps(17600, E, F),                             # Jump to Jackie's Cafe exterior
    (18900, UP, 600),                               # Enter Jackie's Cafe
    *taps(20100, E, F),                             # Jump behind counter
    *taps(21300, F, BACK),                          # Warp straight into NEON MOONSIDE!
    *taps(23200, BACK),                             # Dismiss "Welcome to Moonside"
    (23900, DOWN, 750), (24700, RIGHT, 700),        # Walk neon Moonside streets (Ness + Jeff!)
    *taps(25700, E, F),                             # Jump to Mani-Mani Statue (7624,4736)
    *taps(27100, F),                                # Confront Fake Monotoli (show dialogue!)
    *taps(28200, BACK),                             # Begin Evil Mani-Mani battle!
    *taps(29700, F),                                # Turn 1 Ness: Bash
    *taps(30600, RIGHT, F),                         # Turn 1 Jeff: Bottle Rocket
    *taps(31900, F),                                # Turn 2 Ness: Bash
    *taps(32800, RIGHT, F),                         # Turn 2 Jeff: Bottle Rocket
    *taps(34100, F),                                # Turn 3 Ness: Bash
    *taps(35000, RIGHT, F),                         # Turn 3 Jeff: Bottle Rocket
    *taps(36300, F),                                # Turn 4 Ness: Bash
    *taps(37200, RIGHT, F),                         # Turn 4 Jeff: Bottle Rocket
    *taps(38500, F),                                # Turn 5 Ness: Bash (or Jeff Shoot)
    *taps(39400, RIGHT, F),                         # Turn 5 Jeff: Bottle Rocket (or Shoot)
    *taps(40700, F),                                # Turn 6 Shoot -> WIN!
    *taps(42100, F),                                # Dismiss victory -> illusion shatters!
    *taps(43600, BACK),                             # Dismiss broken Mani-Mani note
]

# Shot 2: Monotoli Building -> Clumsy Robot (Runaway Five pulls the plug on
# Turn 3!) -> Monotoli 48F gold penthouse -> Rescue Paula (3-hero reunion!)
MONOTOLI_SEED = seed_save(
    6024, 5992, 6, story=MONOTOLI_TOWER, hp=144, pp=10, goods=8, xp=65000,
    cash=6567, victories=29, location=16, php=120, ppp=70, pxp=41801,
    jhp=122, jrk=9, jxp=65000,
    fflags=FF_DIGGER | FF_DIAMOND | FF_TOPOLLA | FF_PAULA_LOST | FF_SPOOK | FF_MOONSIDE,
)
MONOTOLI_EVENTS = [
    *taps(900, F),                                  # Clumsy Robot "Ping! Clankety clankety..."
    *taps(2200, BACK),                              # Begin Clumsy Robot boss battle!
    *taps(3700, RIGHT, F),                          # Turn 1 Ness: PSI Rockin!
    *taps(4600, RIGHT, F),                          # Turn 1 Jeff: Bottle Rocket!
    *taps(5900, RIGHT, F),                          # Turn 2 Ness: PSI Rockin!
    *taps(6800, RIGHT, F),                          # Turn 2 Jeff: Bottle Rocket!
    *taps(8100, F),                                 # Turn 3 Ness: Bash
    *taps(9000, RIGHT, F),                          # Turn 3 Jeff: Bottle Rocket -> Runaway Five unplugs -> WIN!
    *taps(10500, F),                                # Dismiss victory -> Runaway Five rescue note!
    *taps(12000, BACK),                             # Dismiss note
    *taps(12800, E, F),                             # Jump to 48F double doors (5912,5992)
    (14000, LEFT, 600),                             # Enter Monotoli's gold 48F penthouse!
    *taps(15200, E, F),                             # Approach Paula (5560,6032)
    *taps(16500, F),                                # Paula: "...Ness! You finally made it here!"
    *taps(17900, BACK),                             # Paula rejoins! -> Monotoli Summers hint!
    *taps(19400, BACK),                             # Close box -> 3-hero party reunited!
    (20100, RIGHT, 900), (21050, DOWN, 600),        # Walk gold penthouse with Ness + Paula + Jeff!
]

SHOTS = {
    'moonside': (44800, MOONSIDE_EVENTS, MOONSIDE_SEED),
    'monotoli': (22400, MONOTOLI_EVENTS, MONOTOLI_SEED),
}


def shoot(game, folder, shot, encode=False):
    ms, events, initial = SHOTS[shot]
    d = folder / shot
    exe = game / 'boothush.exe'
    if not encode:
        keys = controls(*events)
        mode, x, y, save, result = run(
            game, exe, folder, shot, ms, keys, battery=shot + '.bhs',
            overlay=initial, video=60, start_night=31,
        )
        stats = unpack('>16H', save)
        raw = (folder / (shot + '.bhs')).read_bytes()[-256:]
        ff = raw[0x24]
        print(shot, mode, x, y, stats[12], hex(ff), flush=True)
        assert result['input_accounting']['delivered'] == len(keys)
        assert not result['video']['dropped_frames']
        if shot == 'moonside':
            assert stats[12] == MONOTOLI_TOWER and (ff & (FF_SPOOK | FF_MOONSIDE)) == (FF_SPOOK | FF_MOONSIDE), (stats[12], hex(ff))
        else:
            assert stats[12] == FOURSIDE_CLEAR and ff == 0xff, (stats[12], hex(ff))
    verify_capture(exe, d / 'run', d / 'view.bmp', d / 'panel')
    render_movie(exe, d / 'run', d / 'panel', folder / (shot + '.mp4'))


def finish(folder, out):
    listing = folder / 'shots.txt'
    listing.write_text("file 'moonside.mp4'\nfile 'monotoli.mp4'\n", encoding='ascii')
    frames = sum(
        json.loads((folder / s / 'run/run_manifest.json').read_bytes())['video']['captured_frames']
        for s in ('moonside', 'monotoli')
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
    for shot in sys.argv[4:] or ['moonside', 'monotoli', 'finish']:
        if shot == 'finish':
            finish(folder, out)
        else:
            shoot(game, folder, shot.removesuffix('-encode'), shot.endswith('-encode'))
