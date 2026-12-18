"""Record a 60 Hz Full-Campaign Highlight Showcase movie for MOTHERBOARD 2 v1.1.0.

    python -B port/record_showcase.py GAME WORK_DIR OUT.mp4

Joins five unedited live controller replays spanning the entire EarthBound saga
on BootHush's paired Genesis + TurboGrafx-16 mainboard:
  1. Master Belch (128x64 dual-layer interlaced bubbling slime, 3-hero party,
     Jar of Fly Honey, PSI Freeze & Jeff's Bottle Rockets!).
  2. Dalaam Palace: recruiting Prince Poo & walking the 4-hero conga line!
  3. Summers Sailor -> Kraken (128x64 ocean surge dual-layer, quadruple rolling
     HP reels, PSI Rockin + PSI Freeze + Bottle Rocket + PSI Starstorm!).
  4. Sound Stone playback with ALL EIGHT (8/8!) glowing Sanctuary icons and
     authentic US Melody #8 FM+PSG playback!
  5. Phase Distorter Mark II -> GIYGAS FINALE (128x128 Devil's Machine, 9999 HP,
     non-Pray deflection & Paula's iconic 4-Prayer Climax!) -> Onett Mom
     Homecoming & MOTHERBOARD 2 v1.1.0 Ending Credits ("THE END ... ?")!
Automatically produces a 720p *-Share.mp4 under 19.8 MB if the 1080p file
exceeds the sharing limit.
"""
import json
from pathlib import Path
from struct import unpack
import subprocess
import sys

from record import SHARE_LIMIT, render_movie, verify_capture, verify_movie
import test_dalaam as td
import test_finale as tf
import test_lumine as tl
import test_saturn as ts
import test_scaraba as tsc
from verify import controls, run


# Shot 1: Master Belch (128x64 dual-layer interlaced bubbling slime, 3 heroes + Fly Honey!)
BELCH_SEED = ts.seed_save(
    4464, 4768, 0, story=ts.BELCH_BASE, hp=144, pp=10, goods=8, xp=21000,
    cash=1200, victories=24, location=15, php=120, ppp=70, pxp=18000,
    sflags=ts.SF_JEFF | ts.SF_PASSWORD | ts.SF_FALLS,
    jhp=122, jrk=9, jxp=15000,
)
BELCH_EVENTS = [
    *ts.taps(700, ts.F),                            # Master Belch challenge
    *ts.taps(1800, ts.BACK),                        # Start Master Belch dual-layer battle!
    *ts.taps(3200, ts.DOWN, ts.F),                  # Turn 1 Ness: Fly Honey! (entrances Belch!)
    *ts.taps(4100, ts.RIGHT, ts.F),                 # Turn 1 Paula: PSI Freeze!
    *ts.taps(5000, ts.RIGHT, ts.F),                 # Turn 1 Jeff: Bottle Rocket!
    *ts.taps(6400, ts.RIGHT, ts.F),                 # Turn 2 Ness: PSI Rockin!
    *ts.taps(7300, ts.RIGHT, ts.F),                 # Turn 2 Paula: PSI Freeze!
    *ts.taps(8200, ts.RIGHT, ts.F),                 # Turn 2 Jeff: Bottle Rocket!
    *ts.taps(9600, ts.RIGHT, ts.F),                 # Turn 3 Ness: PSI Rockin!
    *ts.taps(10500, ts.RIGHT, ts.F),                # Turn 3 Paula: PSI Freeze!
    *ts.taps(11400, ts.RIGHT, ts.F),                # Turn 3 Jeff: Bottle Rocket -> WIN!
    *ts.taps(12900, ts.F),                          # Dismiss victory -> Belch defeated!
    *ts.taps(14100, ts.BACK),                       # Dismiss Belch post speech
]

# Shot 2: Dalaam Palace -> Prince Poo joins -> 4-hero conga line!
POO_SEED = td.seed_save(
    6848, 8328, 0, story=td.DALAAM_MU, hp=144, pp=10, goods=8, xp=65000,
    cash=10586, victories=31, location=20, php=120, ppp=70, pxp=65000,
    jhp=122, jrk=9, jxp=65000,
    dflags=td.DF_REVITALIZER | td.DF_SHROOOM | td.DF_MELODY4 | td.DF_SUMMERS | td.DF_MU,
)
POO_EVENTS = [
    *td.taps(800, td.F),                            # Prince Poo's speech
    *td.taps(2000, td.BACK),                        # Poo joins the Chosen Four!
    *td.taps(3400, td.BACK),                        # Dismiss join banner
    (4100, td.DOWN, 1100), (5250, td.RIGHT, 1100),  # Full 4-hero conga line across Dalaam Palace!
    (6400, td.LEFT, 1100), (7550, td.UP, 600),
]

# Shot 3: Summers Sailor -> Kraken (128x64 ocean surge dual-layer, 4 heroes!)
KRAKEN_SEED = tsc.seed_save(6944, 2872, 2, story=tsc.SCARABA_SAIL, location=18, sflags2=0)
KRAKEN_EVENTS = [
    *tsc.taps(800, tsc.F, tsc.BACK, tsc.F),         # Summers Sailor -> Yes -> Kraken!
    *tsc.taps(2600, tsc.RIGHT, tsc.F),              # Turn 1 Ness: PSI Rockin!
    *tsc.taps(3500, tsc.RIGHT, tsc.F),              # Turn 1 Paula: PSI Freeze!
    *tsc.taps(4400, tsc.RIGHT, tsc.F),              # Turn 1 Jeff: Bottle Rocket!
    *tsc.taps(5300, tsc.RIGHT, tsc.F),              # Turn 1 Poo: PSI Starstorm!
    *tsc.taps(6600, tsc.RIGHT, tsc.F),              # Turn 2 Ness: PSI Rockin!
    *tsc.taps(7500, tsc.RIGHT, tsc.F),              # Turn 2 Paula: PSI Freeze!
    *tsc.taps(8400, tsc.RIGHT, tsc.F),              # Turn 2 Jeff: Bottle Rocket!
    *tsc.taps(9300, tsc.RIGHT, tsc.F),              # Turn 2 Poo: PSI Starstorm -> WIN!
    *tsc.taps(10700, tsc.F),                        # Dismiss victory -> lands in Scaraba!
    *tsc.taps(12200, tsc.BACK),                     # Dismiss Scaraba welcome
]

# Shot 4: ALL EIGHT (8/8!) Glowing Sound Stone Sanctuary Icons & Melody #8!
STONE8_SEED = tl.seed_save(
    6303, 9905, 6, story=tl.LUMINE_CLEAR, location=23, lflags=0x3f,
)
STONE8_EVENTS = [
    *tl.taps(900, tl.E, tl.UP, tl.F, tl.UP, step=450),  # Menu -> Keepsakes -> UP -> 8/8 Sound Stone!
]

# Shot 5: Phase Distorter Mark II -> GIYGAS (128x128, 9999 HP, Paula's 4-Prayer Climax!) -> THE END!
GIYGAS_SEED = tf.seed_save(
    6032, 272, 2, story=tf.GIYGAS_LAIR, hp=184, location=23,
    fnflags=tf.FN_FLYING | tf.FN_NIGHTMARE | tf.FN_WARP,
)
GIYGAS_EVENTS = [
    *tf.taps(900, tf.F, tf.BACK, tf.F),             # Board Phase Distorter Mark II -> GIYGAS!!
    *tf.taps(2700, tf.RIGHT, tf.F),                 # Turn 1 Ness: PSI Rockin ("You can't grasp its form!")
    *tf.taps(3700, tf.DOWN, tf.F),                  # Turn 1 Paula: PRAY #1 ("Mom & Tracy prayed!" 2500 dmg!)
    *tf.taps(4700, tf.DOWN, tf.F),                  # Turn 1 Jeff: Spy ("Spy: Paula! Pray for help!")
    *tf.taps(5700, tf.DOWN, tf.F),                  # Turn 1 Poo: PSI Lifeup!
    *tf.taps(7100, tf.F),                           # Turn 2 Ness: Bash
    *tf.taps(8100, tf.DOWN, tf.F),                  # Turn 2 Paula: PRAY #2 ("Runaway Five prayed!" 2500 dmg!)
    *tf.taps(9100, tf.F),                           # Turn 2 Jeff: Shoot
    *tf.taps(10100, tf.DOWN, tf.F),                 # Turn 2 Poo: PSI Lifeup!
    *tf.taps(11500, tf.F),                          # Turn 3 Ness: Bash
    *tf.taps(12500, tf.DOWN, tf.F),                 # Turn 3 Paula: PRAY #3 ("Saturn Valley prayed!" 2500 dmg!)
    *tf.taps(13500, tf.F),                          # Turn 3 Jeff: Shoot
    *tf.taps(14500, tf.DOWN, tf.F),                 # Turn 3 Poo: PSI Lifeup!
    *tf.taps(15900, tf.F),                          # Turn 4 Ness: Bash
    *tf.taps(16900, tf.DOWN, tf.F),                 # Turn 4 Paula: PRAY #4 ("YOUR PRAYER HIT GIYGAS!" -> WIN!!)
    *tf.taps(18600, tf.F),                          # Dismiss final victory -> return home to Onett!
    *tf.taps(20600, tf.BACK),                       # Dismiss homecoming banner
    *tf.taps(21600, tf.F),                          # Talk to Mom downstairs
    *tf.taps(23200, tf.BACK),                       # Trigger MOTHERBOARD 2 v1.1.0 ENDING & CREDITS!
    *tf.taps(25400, tf.F),                          # Page 2 of Credits ("CHOSEN FOUR...")
    *tf.taps(27600, tf.F),                          # Page 3 of Credits ("MOTHERBOARD 2 v1.1.0 — THE END ... ?")
]

SHOTS = [
    ('belch',  15400, BELCH_EVENTS,  BELCH_SEED,  30),
    ('poo',     9500, POO_EVENTS,    POO_SEED,    32),
    ('kraken', 13500, KRAKEN_EVENTS, KRAKEN_SEED, 33),
    ('stone8',  9500, STONE8_EVENTS, STONE8_SEED, 34),
    ('giygas', 30800, GIYGAS_EVENTS, GIYGAS_SEED, 35),
]
SHOT_MAP = {s[0]: s[1:] for s in SHOTS}


def shoot(game, folder, shot, encode=False):
    ms, events, initial, start_night = SHOT_MAP[shot]
    d = folder / shot
    exe = game / 'boothush.exe'
    if not encode:
        keys = controls(*events)
        mode, x, y, save, result = run(
            game, exe, folder, shot, ms, keys, battery=shot + '.bhs',
            overlay=initial, video=60, start_night=start_night,
        )
        stats = unpack('>16H', save)
        raw = (folder / (shot + '.bhs')).read_bytes()[-256:]
        print(shot, mode, x, y, 'story=', stats[12], 'HP=', stats[4], flush=True)
        assert result['input_accounting']['delivered'] == len(keys)
        assert not result['video']['dropped_frames']
        if shot == 'belch':
            assert stats[12] == ts.BELCH_CLEAR and (raw[0xef] & ts.SF_BELCH), (stats[12], hex(raw[0xef]))
        elif shot == 'poo':
            assert stats[12] == td.SEWER_RAT and (raw[0x25] & td.DF_POO), (stats[12], hex(raw[0x25]))
        elif shot == 'kraken':
            assert stats[12] == tsc.PYRAMID_BOSS and (raw[0x2a] & tsc.SCF_KRAKEN), (stats[12], hex(raw[0x2a]))
        elif shot == 'stone8':
            assert stats[12] == tl.LUMINE_CLEAR and raw[0x2b] == 0x3f, (stats[12], hex(raw[0x2b]))
        elif shot == 'giygas':
            assert stats[12] == tf.EARTHBOUND_END and raw[0x2c] == 0x1f, (stats[12], hex(raw[0x2c]))
    verify_capture(exe, d / 'run', d / 'view.bmp', d / 'panel')
    render_movie(exe, d / 'run', d / 'panel', folder / (shot + '.mp4'))


def finish(folder, out):
    listing = folder / 'shots.txt'
    listing.write_text(''.join(f"file '{name}.mp4'\n" for name, *_ in SHOTS), encoding='ascii')
    frames = sum(
        json.loads((folder / name / 'run/run_manifest.json').read_bytes())['video']['captured_frames']
        for name, *_ in SHOTS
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
        raise SystemExit('usage: record_showcase.py GAME WORK_DIR OUT.mp4 [SHOT|--encode SHOT|--finish]')
    game, folder, out = (Path(a).resolve() for a in sys.argv[1:4])
    folder.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) == 4:
        for name, *_ in SHOTS:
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
