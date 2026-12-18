"""Record the grand 60 Hz dual-display progress movie for MOTHERBOARD 2 v1.0.0!

    python -B port/record_finale.py GAME WORK_DIR OUT.mp4

Joins two unedited controller replays with live BootHush telemetry:
  1. Solo Ness in Magicant -> Flying Man's House -> Sea of Eden -> Ness's Nightmare
     -> Eight Sanctuaries Awakening (+40 Max HP = 184 HP!) & 4-hero reunion!
  2. The Cliff That Time Forgot -> Dr. Andonuts & Phase Distorter Mark II ->
     GIYGAS FINALE (Devil's Machine 128x128! Non-Pray deflection -> Paula's iconic
     4-Prayer Climax shattering Giygas!) -> Return home to Mom in Onett ->
     MOTHERBOARD 2 v1.0.0 ENDING & CREDITS ("THE END ... ?")!
Automatically produces a 720p *-Share.mp4 under 19.8 MB if the 1080p file
exceeds the sharing limit.
"""
import json
from pathlib import Path
from struct import unpack
import subprocess
import sys

from record import SHARE_LIMIT, render_movie, verify_capture, verify_movie
from test_finale import (
    BACK, DOWN, E, EARTHBOUND_END, F, FN_ENDING, FN_FLYING, FN_GIYGAS,
    FN_NIGHTMARE, FN_WARP, LEFT, MAGICANT_REALM, PAST_PREP, RIGHT, UP,
    seed_save, taps,
)
from verify import controls, run


# Shot 1: Solo Ness in Magicant -> Flying Man -> Sea of Eden -> Ness's Nightmare -> 184 HP awakening!
MAGICANT_SEED = seed_save(
    6016, 4536, 0, story=MAGICANT_REALM, hp=144, location=0, fnflags=0,
)
MAGICANT_EVENTS = [
    *taps(800, E, F),                               # Jump outside Flying Man's House
    (2400, UP, 700),                                # Enter Flying Man's House!
    *taps(3900, E, F),                              # Jump to Flying Man
    *taps(5500, F),                                 # Show Flying Man's courage greeting
    *taps(6700, BACK),                              # Receive courage -> FN_FLYING!
    *taps(7500, E, F),                              # Jump to Sea of Eden (5544,4280)
    *taps(9100, F, BACK),                           # Engage Ness's Nightmare (SOLO Ness!)
    *taps(10700, RIGHT, F),                         # Turn 1 Ness: Courage PSI Rockin! (0->1)
    *taps(11800, F),                                # Turn 2 Ness: Courage PSI Rockin! (stays 1)
    *taps(12900, LEFT, F),                          # Turn 3 Ness: Flying Man lends courage! (1->0)
    *taps(14000, F),                                # Turn 4 Ness: Flying Man lends courage!
    *taps(15100, DOWN, F),                          # Turn 5 Ness: Snack (0->2)
    *taps(16200, UP, F),                            # Turn 6 Ness: Flying Man lends courage! (2->0)
    *taps(17300, F),                                # Turn 7 Ness: Flying Man lends courage!
    *taps(18400, F),                                # Turn 8 Ness: Flying Man lends courage -> WIN!
    *taps(20000, F),                                # Dismiss victory -> awakens +40 Max HP!
    *taps(22200, BACK),                             # Dismiss awakening banner (4 heroes reunited!)
]

# Shot 2: The Cliff That Time Forgot -> Dr. Andonuts -> Phase Distorter Mark II ->
# GIYGAS FINALE (Paula's 4-Prayer Climax!) -> Onett Mom Homecoming -> ENDING & CREDITS!
GIYGAS_SEED = seed_save(
    1976, 2648, 0, story=PAST_PREP, hp=184, location=23,
    fnflags=FN_FLYING | FN_NIGHTMARE,
)
GIYGAS_EVENTS = [
    (800, UP, 700),                                 # Enter Cliff That Time Forgot!
    *taps(2400, E, F),                              # Jump to Dr. Andonuts by silver spire
    *taps(4000, F),                                 # Show Dr. Andonuts' Giygas briefing
    *taps(5200, BACK),                              # FN_WARP armed!
    *taps(6000, E, F),                              # Jump to Phase Distorter Mark II
    *taps(7600, F, BACK, F),                        # Board Phase Distorter -> GIYGAS!!
    *taps(9400, RIGHT, F),                          # Turn 1 Ness: PSI Rockin ("You can't grasp its form!")
    *taps(10400, DOWN, F),                          # Turn 1 Paula: PRAY #1 ("Mom & Tracy prayed!" 2500 dmg!)
    *taps(11400, DOWN, F),                          # Turn 1 Jeff: Spy ("Spy: Paula! Pray for help!")
    *taps(12400, DOWN, F),                          # Turn 1 Poo: PSI Lifeup!
    *taps(13800, F),                                # Turn 2 Ness: Bash ("You can't grasp its form!")
    *taps(14800, DOWN, F),                          # Turn 2 Paula: PRAY #2 ("Runaway Five prayed!" 2500 dmg!)
    *taps(15800, F),                                # Turn 2 Jeff: Shoot
    *taps(16800, DOWN, F),                          # Turn 2 Poo: PSI Lifeup!
    *taps(18200, F),                                # Turn 3 Ness: Bash
    *taps(19200, DOWN, F),                          # Turn 3 Paula: PRAY #3 ("Saturn Valley prayed!" 2500 dmg!)
    *taps(20200, F),                                # Turn 3 Jeff: Shoot
    *taps(21200, DOWN, F),                          # Turn 3 Poo: PSI Lifeup!
    *taps(22600, F),                                # Turn 4 Ness: Bash
    *taps(23600, DOWN, F),                          # Turn 4 Paula: PRAY #4 ("YOUR PRAYER HIT GIYGAS!" -> WIN!!)
    *taps(25300, F),                                # Dismiss final victory -> return home to Onett!
    *taps(27400, BACK),                             # Dismiss homecoming banner
    *taps(28400, F),                                # Talk to Mom downstairs -> warm welcome home!
    *taps(30000, BACK),                             # Trigger MOTHERBOARD 2 v1.0.0 ENDING & CREDITS!
    *taps(32200, F),                                # Page 2 of Credits ("CHOSEN FOUR...")
    *taps(34400, F),                                # Page 3 of Credits ("MOTHERBOARD 2 v1.0.0 — THE END ... ?")
]

SHOTS = {
    'magicant': (23600, MAGICANT_EVENTS, MAGICANT_SEED),
    'giygas': (37500, GIYGAS_EVENTS, GIYGAS_SEED),
}


def shoot(game, folder, shot, encode=False):
    ms, events, initial = SHOTS[shot]
    d = folder / shot
    exe = game / 'boothush.exe'
    if not encode:
        keys = controls(*events)
        mode, x, y, save, result = run(
            game, exe, folder, shot, ms, keys, battery=shot + '.bhs',
            overlay=initial, video=60, start_night=35,
        )
        stats = unpack('>16H', save)
        raw = (folder / (shot + '.bhs')).read_bytes()[-256:]
        fnf = raw[0x2c]
        print(shot, mode, x, y, stats[12], hex(fnf), flush=True)
        assert result['input_accounting']['delivered'] == len(keys)
        assert not result['video']['dropped_frames']
        if shot == 'magicant':
            assert stats[12] == PAST_PREP and (fnf & (FN_FLYING | FN_NIGHTMARE)) == (FN_FLYING | FN_NIGHTMARE), (stats[12], hex(fnf))
        else:
            assert stats[12] == EARTHBOUND_END and fnf == (FN_FLYING | FN_NIGHTMARE | FN_WARP | FN_GIYGAS | FN_ENDING), (stats[12], hex(fnf))
    verify_capture(exe, d / 'run', d / 'view.bmp', d / 'panel')
    render_movie(exe, d / 'run', d / 'panel', folder / (shot + '.mp4'))


def finish(folder, out):
    listing = folder / 'shots.txt'
    listing.write_text("file 'magicant.mp4'\nfile 'giygas.mp4'\n", encoding='ascii')
    frames = sum(
        json.loads((folder / s / 'run/run_manifest.json').read_bytes())['video']['captured_frames']
        for s in ('magicant', 'giygas')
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
    for shot in sys.argv[4:] or ['magicant', 'giygas', 'finish']:
        if shot == 'finish':
            finish(folder, out)
        else:
            shoot(game, folder, shot.removesuffix('-encode'), shot.endswith('-encode'))
