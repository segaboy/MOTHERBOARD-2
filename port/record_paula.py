"""Record a 60 Hz dual-display progress movie for MOTHERBOARD 2 v0.10.

    python -B port/record_paula.py GAME WORK_DIR OUT.mp4

Joins two unedited controller replays with live BootHush telemetry:
  1. Cult HQ -> Mr. Carpainter (fractional vertical wave + Franklin Badge
     reflecting lightning) -> Key to the cabin -> unlocking Paula's cabin
     and Paula joining the party.
  2. Paula following Ness in Peaceful Rest Valley -> two-character battle
     against Territorial Oak (dual rolling HP reels, PSI Freeze & Pray) ->
     returning with Paula to Twoson.
Automatically produces a 720p *-Share.mp4 under 19.8 MB if the 1080p file
exceeds the sharing limit.
"""
import json
from pathlib import Path
from struct import pack, unpack
import subprocess
import sys

from record import SHARE_LIMIT, render_movie, verify_capture, verify_movie
from test_paula import (
    BACK, CABIN_BADGE, DOWN, E, F, LEFT, PAULA_SAVED, PF_BADGE, PF_ERASER,
    PF_EVERDRED, PF_JOINED, PF_KEY, PF_POKEY, PF_STATUE, RIGHT, UP, seed_save,
    taps,
)
from verify import controls, run


# Shot 1: Confront Mr. Carpainter in Cult HQ (answer No), defeat him with
# Franklin Badge reflections, collect Key to the cabin, jump to cabin,
# unlock cell bars and recruit Paula!
CARPAINTER_SEED = seed_save(
    7552, 1936, 0, story=CABIN_BADGE, hp=90, pp=10, goods=6, xp=3600, cash=550,
    victories=14, pflags=PF_EVERDRED | PF_ERASER | PF_STATUE | PF_BADGE | PF_POKEY,
)
CARPAINTER_EVENTS = [
    *taps(800, F),                                  # Talk to Mr. Carpainter
    *taps(1600, F, F, F),                           # Read his offer -> Yes/No box
    *taps(3200, RIGHT, F),                          # Choose No ("my left would be just fine...")
    *taps(4100, F, F),                              # Finish intro -> boss battle!
    *taps(6000, RIGHT, F),                          # Turn 1: PSI Rockin + Badge reflects lightning!
    *taps(8100, F),                                 # Turn 2: PSI Rockin!
    *taps(10100, LEFT, F),                          # Turn 3: Bash + Badge reflects -> WIN!
    *taps(11700, F),                                # Dismiss victory -> Mani Mani apology
    *taps(12600, BACK, BACK),                       # Collect Key to the cabin!
    *taps(14100, E, F),                             # Jump to Paula's cabin exterior
    (15400, UP, 450),                               # Enter Paula's cabin
    *taps(16800, E, F),                             # Step up to cell bars
    *taps(18100, F, F, F),                          # "Ness! You got the key!" -> Yes
    *taps(19600, F, F, F, F, F),                    # Unlock bars -> "Thank you, Ness!" -> Paula joined!
    (22000, DOWN, 220), (22300, RIGHT, 900),        # Walk right with Paula trailing behind!
]

# Shot 2: Paula following Ness in Peaceful Rest Valley -> two-character battle
# against Territorial Oak (dual rolling HP reels, PSI Freeze!) -> walk through
# Twoson together past Hotel Twoson and the Cycle Shop!
JOINED_FLAGS = PF_EVERDRED | PF_ERASER | PF_STATUE | PF_BADGE | PF_POKEY | PF_KEY | PF_JOINED
PARTY_SEED = seed_save(
    4480, 1836, 0, story=PAULA_SAVED, hp=96, pp=10, goods=6, xp=4900, cash=745,
    victories=15, bike=1, pflags=JOINED_FLAGS, php=55, ppp=31, pxp=900,
)
PARTY_EVENTS = [
    (700, UP, 550),                                 # Walk north with Paula -> engage Territorial Oak!
    *taps(2300, F),                                 # Ness: Bash -> hands turn to Paula!
    *taps(3500, RIGHT, F),                          # Paula: PSI Freeze! (dual rolling reels!)
    *taps(5200, RIGHT, F),                          # Ness: PSI Rockin -> WIN!
    *taps(6700, F),                                 # Dismiss victory screen
    *taps(7700, E, F),                              # Jump to Polestar Preschool in Twoson
    (9100, LEFT, 1200),                             # Walk west into Twoson with Paula trailing!
    (10400, UP, 1400),                              # Walk north past Burglin Park & Cycle Shop!
    (11900, LEFT, 1300),                            # Walk west along Twoson main street with Paula!
    *taps(13600, E),                                # Show menu with both Ness & Paula stats!
]

SHOTS = {
    'carpainter': (23600, CARPAINTER_EVENTS, CARPAINTER_SEED),
    'party': (15200, PARTY_EVENTS, PARTY_SEED),
}


def shoot(game, folder, shot, encode=False):
    ms, events, initial = SHOTS[shot]
    d = folder / shot
    exe = game / 'boothush.exe'
    if not encode:
        keys = controls(*events)
        mode, x, y, save, result = run(
            game, exe, folder, shot, ms, keys, battery=shot + '.bhs',
            overlay=initial, video=60, start_night=8,
        )
        stats = unpack('>16H', save)
        raw = (folder / (shot + '.bhs')).read_bytes()[-256:]
        pf = raw[0xe8]
        print(shot, mode, x, y, stats[12], hex(pf), flush=True)
        assert result['input_accounting']['delivered'] == len(keys)
        assert not result['video']['dropped_frames']
        if shot == 'carpainter':
            assert stats[12] == PAULA_SAVED and (pf & PF_JOINED), (stats[12], hex(pf))
        else:
            assert mode == 3 and (pf & PF_JOINED) and stats[7] > 4900, (mode, hex(pf), stats[7])
    verify_capture(exe, d / 'run', d / 'view.bmp', d / 'panel')
    render_movie(exe, d / 'run', d / 'panel', folder / (shot + '.mp4'))


def finish(folder, out):
    listing = folder / 'shots.txt'
    listing.write_text("file 'carpainter.mp4'\nfile 'party.mp4'\n", encoding='ascii')
    frames = sum(
        json.loads((folder / s / 'run/run_manifest.json').read_bytes())['video']['captured_frames']
        for s in ('carpainter', 'party')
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
    for shot in sys.argv[4:] or ['carpainter', 'party', 'finish']:
        if shot == 'finish':
            finish(folder, out)
        else:
            shoot(game, folder, shot.removesuffix('-encode'), shot.endswith('-encode'))
