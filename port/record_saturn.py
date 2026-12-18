"""Record a 60 Hz dual-display progress movie for MOTHERBOARD 2 v0.12.

    python -B port/record_saturn.py GAME WORK_DIR OUT.mp4

Joins two unedited controller replays with live BootHush telemetry:
  1. Threed Graveyard crashed Sky Runner -> recruiting Jeff (3-hero conga
     line!) -> Saturn Valley walk -> Master Belch's Base -> Master Belch
     (128x64 sprite, Plane B interlaced bubbling slime, triple rolling HP
     reels, tossing Jar of Fly Honey & Jeff's Bottle Rockets!).
  2. Milky Well Cave -> Trillionage Sprout (dual-layer waves, triple rolling
     HP reels, Paula's PSI Freeze weakness bonus & Jeff's Bottle Rockets!) ->
     Milky Well Sanctuary #3 -> Sound Stone screen showing all three glowing
     Sanctuary icons and authentic 6-note Milky Well Melody #3 audio.
Automatically produces a 720p *-Share.mp4 under 19.8 MB if the 1080p file
exceeds the sharing limit.
"""
import json
from pathlib import Path
from struct import unpack
import subprocess
import sys

from record import SHARE_LIMIT, render_movie, verify_capture, verify_movie
from test_saturn import (
    BACK, BELCH_BASE, BELCH_CLEAR, DOWN, E, F, JEFF_CRASH, LEFT, MILKY_SONG,
    RIGHT, SF_BELCH, SF_FALLS, SF_JEFF, SF_MELODY3, SF_PASSWORD, SF_SPROUT,
    UP, seed_save, taps,
)
from verify import controls, run


# Shot 1: Recruit Jeff at the crashed Sky Runner in Threed Graveyard, walk
# with the 3-hero conga line, then confront Master Belch in his base (tossing
# Jar of Fly Honey so he gobbles it while Ness, Paula & Jeff finish him off!).
BELCH_SHOT_SEED = seed_save(
    5960, 8600, 0, story=JEFF_CRASH, hp=126, pp=10, goods=8, xp=14500,
    cash=950, victories=24, location=14, php=100, ppp=58, pxp=11000, sflags=0,
)
BELCH_SHOT_EVENTS = [
    *taps(1000, F),                                 # Talk to Jeff -> Paula's call (1 page)
    *taps(2100, F),                                 # Jeff joins! (1 page)
    *taps(3200, F),                                 # Close join box
    (3800, LEFT, 1450),                             # Walk west down Graveyard path (3-hero conga line!)
    *taps(5700, E, F),                              # Jump to Saturn Valley (272,7776)
    (7100, RIGHT, 900), (8050, UP, 750),            # Stroll Saturn Valley past Mr. Saturns with 3 heroes!
    *taps(9100, E, F),                              # Jump to Password Saturn cave door (168,7568)
    (10400, UP, 500),                               # Enter Password Saturn cave
    *taps(11600, E, F),                             # Jump to Password Saturn (3216,5240)
    *taps(12900, F, BACK),                          # Learn secret waterfall password!
    *taps(14000, E, F),                             # Jump to Grapefruit Falls hidden waterfall alcove
    *taps(15400, F, BACK, F),                       # Wait patiently -> enters Master Belch's Base!
    *taps(17200, E, F),                             # Jump right in front of Master Belch!
    *taps(18600, F),                                # Master Belch challenge (page 1 visible)
    *taps(19900, BACK),                             # Begin Master Belch dual-layer interlaced battle!
    *taps(21400, DOWN, F),                          # Turn 1 Ness: Fly Honey! (entrances Belch!)
    *taps(22400, RIGHT, F),                         # Turn 1 Paula: PSI Freeze!
    *taps(23400, RIGHT, F),                         # Turn 1 Jeff: Bottle Rocket! -> Belch gobbles honey!
    *taps(24900, RIGHT, F),                         # Turn 2 Ness: PSI Rockin!
    *taps(25900, RIGHT, F),                         # Turn 2 Paula: PSI Freeze!
    *taps(26900, RIGHT, F),                         # Turn 2 Jeff: Bottle Rocket!
    *taps(28400, RIGHT, F),                         # Turn 3 Ness: PSI Rockin!
    *taps(29400, RIGHT, F),                         # Turn 3 Paula: PSI Freeze!
    *taps(30400, RIGHT, F),                         # Turn 3 Jeff: Bottle Rocket -> WIN!
    *taps(31900, F),                                # Dismiss victory -> Belch post speech!
    *taps(33100, BACK),                             # Dismiss Belch post speech!
]

# Shot 2: Milky Well Cave -> Trillionage Sprout (dual-layer boss with triple
# rolling HP reels, Paula's PSI Freeze weakness bonus & Jeff's Bottle Rockets!)
# -> Milky Well Sanctuary #3 -> Sound Stone screen with ALL THREE glowing icons!
MILKY_SHOT_SEED = seed_save(
    7344, 2328, 0, story=BELCH_CLEAR, hp=144, pp=10, goods=8, xp=27009,
    cash=1614, victories=25, location=15, php=120, ppp=70, pxp=23509,
    sflags=SF_JEFF | SF_PASSWORD | SF_FALLS | SF_BELCH,
    jhp=122, jrk=9, jxp=18709,
)
MILKY_SHOT_EVENTS = [
    (800, UP, 400),                                 # Approach Trillionage Sprout -> 1-page challenge!
    *taps(2200, F),                                 # Begin Trillionage Sprout dual-layer boss battle!
    *taps(3700, RIGHT, F),                          # Turn 1 Ness: PSI Rockin!
    *taps(4700, RIGHT, F),                          # Turn 1 Paula: PSI Freeze! (Weak spot hit!)
    *taps(5700, RIGHT, F),                          # Turn 1 Jeff: Bottle Rocket!
    *taps(7200, RIGHT, F),                          # Turn 2 Ness: PSI Rockin!
    *taps(8200, RIGHT, F),                          # Turn 2 Paula: PSI Freeze!
    *taps(9200, RIGHT, F),                          # Turn 2 Jeff: Bottle Rocket!
    *taps(10700, F),                                # Turn 3 Ness: Bash
    *taps(11700, RIGHT, F),                         # Turn 3 Paula: PSI Freeze!
    *taps(12700, RIGHT, F),                         # Turn 3 Jeff: Bottle Rocket -> WIN!
    *taps(14200, F),                                # Dismiss victory!
    (15500, UP, 900),                               # Enter Milky Well Sanctuary #3!
    (17000, DOWN, 350), (17450, RIGHT, 900),        # Walk to Milky Well spring -> Melody #3!
    *taps(19000, BACK),                             # Dismiss Sanctuary #3 vision box
    *taps(19800, E, UP, F, DOWN, step=420),         # Keepsakes -> Down -> Sound Stone #3 (ALL 3 LIT!)
]

SHOTS = {
    'belch': (34200, BELCH_SHOT_EVENTS, BELCH_SHOT_SEED),
    'milky': (26200, MILKY_SHOT_EVENTS, MILKY_SHOT_SEED),
}


def shoot(game, folder, shot, encode=False):
    ms, events, initial = SHOTS[shot]
    d = folder / shot
    exe = game / 'boothush.exe'
    if not encode:
        keys = controls(*events)
        mode, x, y, save, result = run(
            game, exe, folder, shot, ms, keys, battery=shot + '.bhs',
            overlay=initial, video=60, start_night=30,
        )
        stats = unpack('>16H', save)
        raw = (folder / (shot + '.bhs')).read_bytes()[-256:]
        sf = raw[0xef]
        print(shot, mode, x, y, stats[12], hex(sf), flush=True)
        assert result['input_accounting']['delivered'] == len(keys)
        assert not result['video']['dropped_frames']
        if shot == 'belch':
            assert stats[12] == BELCH_CLEAR and (sf & (SF_JEFF | SF_BELCH)) == (SF_JEFF | SF_BELCH), (stats[12], hex(sf))
        else:
            assert stats[12] == MILKY_SONG and (sf & (SF_SPROUT | SF_MELODY3)) == (SF_SPROUT | SF_MELODY3), (stats[12], hex(sf))
    verify_capture(exe, d / 'run', d / 'view.bmp', d / 'panel')
    render_movie(exe, d / 'run', d / 'panel', folder / (shot + '.mp4'))


def finish(folder, out):
    listing = folder / 'shots.txt'
    listing.write_text("file 'belch.mp4'\nfile 'milky.mp4'\n", encoding='ascii')
    frames = sum(
        json.loads((folder / s / 'run/run_manifest.json').read_bytes())['video']['captured_frames']
        for s in ('belch', 'milky')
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
    for shot in sys.argv[4:] or ['belch', 'milky', 'finish']:
        if shot == 'finish':
            finish(folder, out)
        else:
            shoot(game, folder, shot.removesuffix('-encode'), shot.endswith('-encode'))
