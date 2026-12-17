"""Record a 60 Hz dual-display progress movie for MOTHERBOARD 2 v0.11.

    python -B port/record_threed.py GAME WORK_DIR OUT.mp4

Joins two unedited controller replays with live BootHush telemetry:
  1. Lilliput Steps Cave -> Mondo Mole (dual-layer vertical + horizontal
     waves, Paula's PSI Freeze weakness bonus, dual rolling HP reels) ->
     Lilliput Steps Sanctuary #2 melody recording -> Sound Stone playback
     screen showing both glowing Sanctuary icons and Melody #2 audio.
  2. Chaos Theater Manager office -> paying Mr. Poochyfud $10,000 ->
     boarding the Runaway Five Tour Bus -> animated Ghost Tunnel bus ride ->
     Threed arrival -> haunted Boogey Tent dual-layer boss battle.
Automatically produces a 720p *-Share.mp4 under 19.8 MB if the 1080p file
exceeds the sharing limit.
"""
import json
from pathlib import Path
from struct import unpack
import subprocess
import sys

from record import SHARE_LIMIT, render_movie, verify_capture, verify_movie
from test_threed import (
    BACK, CHAOS_DEBT, DOWN, E, F, LEFT, LILLIPUT_CAVE, PF_ALL, RIGHT,
    TF_MELODY2, TF_MONDO, TF_PAID, TF_TENT, TF_THREED, THREED_TOWN, UP,
    seed_save, taps,
)
from verify import controls, run


# Shot 1: Mondo Mole dual-layer boss fight with Paula's PSI Freeze ->
# Lilliput Steps Sanctuary #2 recording -> Sound Stone screen with BOTH
# glowing Sanctuary icons & Melody #2 playback!
LILLIPUT_SEED = seed_save(
    3984, 1144, 0, story=LILLIPUT_CAVE, hp=102, pp=10, goods=8, xp=6200,
    cash=10450, victories=20, pflags=PF_ALL, php=70, ppp=40, pxp=2400, tflags=0,
)
LILLIPUT_EVENTS = [
    (800, UP, 400),                                 # Approach Mondo Mole -> 1-page challenge!
    *taps(2300, F),                                 # Begin Mondo Mole dual-layer boss battle!
    *taps(3800, RIGHT, F),                          # Turn 1 Ness: PSI Rockin!
    *taps(4900, RIGHT, F),                          # Turn 1 Paula: PSI Freeze! (Mondo shivers!)
    *taps(6500, RIGHT, F),                          # Turn 2 Ness: PSI Rockin!
    *taps(7600, RIGHT, F),                          # Turn 2 Paula: PSI Freeze!
    *taps(9200, F),                                 # Turn 3 Ness: Bash
    *taps(10300, RIGHT, F),                         # Turn 3 Paula: PSI Freeze -> WIN!
    *taps(12000, F),                                # Dismiss victory + level up!
    (13300, UP, 900),                               # Enter Lilliput Steps Sanctuary #2!
    (14900, DOWN, 1500),                            # Step onto footprint clearing -> Melody #2!
    *taps(17600, F),                                # Dismiss Sanctuary #2 vision box
    *taps(18300, E, UP, F, RIGHT, step=420),        # Keepsakes -> Right -> Sound Stone #2!
]

# Shot 2: Pay off Mr. Poochyfud $10,000 at Chaos Theater -> board the
# Runaway Five Tour Bus -> ride through the Ghost Tunnel -> arrive in Threed ->
# confront the haunted Boogey Tent in southern Threed!
THREED_SEED = seed_save(
    7584, 7648, 0, story=CHAOS_DEBT, hp=120, pp=10, goods=8, xp=11991,
    cash=10850, victories=21, pflags=PF_ALL, php=95, ppp=55, pxp=8191,
    tflags=TF_MONDO | TF_MELODY2,
)
THREED_EVENTS = [
    *taps(800, F),                                  # Talk to Poochyfud (page 1)
    *taps(1900, F),                                 # Page 2 + Yes/No prompt
    *taps(2800, F),                                 # Yes -> "Yipes! You surprised me..."
    *taps(3900, F),                                 # "I got the money, of course..." (page 1)
    *taps(5000, F),                                 # Page 2
    *taps(5900, F),                                 # Finish Poochyfud speech
    *taps(6600, E, F),                              # Jump outside Chaos Theater by Tour Bus!
    *taps(8300, F),                                 # Talk to Lucky -> Yes/No prompt
    *taps(9500, F),                                 # Yes -> "Oh yeah! Let's go! Get on the bus!"
    *taps(10600, F),                                # Launch Ghost Tunnel Tour Bus cutscene!
    (14700, DOWN, 450),                             # Step south in Threed town square with Paula
    *taps(15500, E, F),                             # Jump to southern Threed Boogey Tent!
    *taps(17300, F),                                # Face Boogey Tent -> "Gaaoooorrgg!!!"
    *taps(18300, F),                                # Begin Boogey Tent dual-layer battle!
    *taps(19700, RIGHT, F),                         # Turn 1 Ness: PSI Rockin!
    *taps(20800, RIGHT, F),                         # Turn 1 Paula: PSI Freeze!
    *taps(22300, RIGHT, F),                         # Turn 2 Ness: PSI Rockin!
    *taps(23400, RIGHT, F),                         # Turn 2 Paula: PSI Freeze!
]

SHOTS = {
    'lilliput': (24800, LILLIPUT_EVENTS, LILLIPUT_SEED),
    'threed': (24800, THREED_EVENTS, THREED_SEED),
}


def shoot(game, folder, shot, encode=False):
    ms, events, initial = SHOTS[shot]
    d = folder / shot
    exe = game / 'boothush.exe'
    if not encode:
        keys = controls(*events)
        mode, x, y, save, result = run(
            game, exe, folder, shot, ms, keys, battery=shot + '.bhs',
            overlay=initial, video=60, start_night=9,
        )
        stats = unpack('>16H', save)
        raw = (folder / (shot + '.bhs')).read_bytes()[-256:]
        tf = raw[0xee]
        print(shot, mode, x, y, stats[12], hex(tf), flush=True)
        assert result['input_accounting']['delivered'] == len(keys)
        assert not result['video']['dropped_frames']
        if shot == 'lilliput':
            assert stats[12] == CHAOS_DEBT and (tf & (TF_MONDO | TF_MELODY2)) == (TF_MONDO | TF_MELODY2), (stats[12], hex(tf))
        else:
            assert mode == 4 and stats[12] == THREED_TOWN and (tf & (TF_PAID | TF_THREED)) == (TF_PAID | TF_THREED), (mode, stats[12], hex(tf))
    verify_capture(exe, d / 'run', d / 'view.bmp', d / 'panel')
    render_movie(exe, d / 'run', d / 'panel', folder / (shot + '.mp4'))


def finish(folder, out):
    listing = folder / 'shots.txt'
    listing.write_text("file 'lilliput.mp4'\nfile 'threed.mp4'\n", encoding='ascii')
    frames = sum(
        json.loads((folder / s / 'run/run_manifest.json').read_bytes())['video']['captured_frames']
        for s in ('lilliput', 'threed')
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
    for shot in sys.argv[4:] or ['lilliput', 'threed', 'finish']:
        if shot == 'finish':
            finish(folder, out)
        else:
            shoot(game, folder, shot.removesuffix('-encode'), shot.endswith('-encode'))
