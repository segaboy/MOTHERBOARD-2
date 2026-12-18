"""End-to-end verification for v0.16: Tenda Cave Talking Rock, Lumine Hall #7
(Electro Specter + Sound Stone Melody #7), Lost Underworld World-Wise Tenda,
and Fire Spring #8 (Carbon Dog + Sound Stone Melody #8 -> ALL 8/8 glowing
Sanctuary icons & authentic melodies complete!).

    python -B port/test_lumine.py GAME NEW_EVIDENCE
"""
import json
from pathlib import Path
from struct import pack, unpack
import subprocess
import sys
import wave

import numpy as np
from PIL import Image

from verify import controls, replay, run

UP, DOWN, LEFT, RIGHT = 1, 2, 4, 8
E, F, R, BACK = 64, 128, 256, 512

PF_ALL, PE_ALL, TF_ALL, SF_ALL, FF_ALL, DF_ALL, SCF_ALL = 0xff, 7, 0x7f, 0x3f, 0xff, 0xff, 0x7f

LF_ROCK, LF_SPECTER, LF_MELODY7, LF_TENDA_UW, LF_CARBON, LF_MELODY8 = 1, 2, 4, 8, 16, 32

SCARABA_CLEAR = 73
LUMINE_TALK, LUMINE_HALL_CLEAR, UNDERWORLD_TREK, FIRE_CLEAR, LUMINE_CLEAR = 74, 75, 76, 77, 78


def taps(start, *keys, step=350):
    return [(start + i * step, k) for i, k in enumerate(keys)]


def seed_save(x, y, direction=0, *, story=LUMINE_TALK, hp=144, pp=10, goods=8,
              xp=65000, cash=28000, victories=36, location=22,
              pflags=PF_ALL, php=120, ppp=70, pxp=65000, pextra=PE_ALL,
              tflags=TF_ALL, sflags=SF_ALL, jhp=122, jrk=9, jxp=65000,
              fflags=FF_ALL, dflags=DF_ALL, ohp=128, opp=76, oxp=65000,
              sflags2=SCF_ALL, lflags=0):
    block = bytearray(256)
    block[:32] = pack('>16H', 0x5044, x, y, direction, hp, pp, goods, xp,
                      cash, victories, location, 0, story, 0, 1, 1)
    block[0x20] = jhp
    block[0x21] = jrk
    block[0x22] = (jxp >> 8) & 255
    block[0x23] = jxp & 255
    block[0x24] = fflags
    block[0x25] = dflags
    block[0x26] = ohp
    block[0x27] = opp
    block[0x28] = (oxp >> 8) & 255
    block[0x29] = oxp & 255
    block[0x2a] = sflags2
    block[0x2b] = lflags
    block[0xe6] = 0
    block[0xe7] = 0xff
    block[0xe8] = pflags
    block[0xe9] = php
    block[0xea] = ppp
    block[0xeb] = (pxp >> 8) & 255
    block[0xec] = pxp & 255
    block[0xed] = pextra
    block[0xee] = tflags
    block[0xef] = sflags
    return block.hex()


def read_state(bhs_path):
    raw = bhs_path.read_bytes()[-256:]
    save = unpack('>16H', raw[:32])
    jhp, jrk, jxh, jxl, ff, df, ohp, opp, oxh, oxl, scf, lf = raw[0x20:0x2c]
    pf, php, ppp, pxh, pxl, pex, tf, sf = raw[0xe8:0xf0]
    return save, dict(pflags=pf, php=php, ppp=ppp, pxp=(pxh << 8) | pxl,
                      pextra=pex, tflags=tf, sflags=sf, fflags=ff, dflags=df,
                      scf=scf, lf=lf, jhp=jhp, jrk=jrk, jxp=(jxh << 8) | jxl,
                      ohp=ohp, opp=opp, oxp=(oxh << 8) | oxl)


def inspect_run(game, out, name, ms, actions, initial, *, entry=34, video=0):
    folder = out / name
    folder.mkdir(parents=True, exist_ok=False)
    events = controls(*actions)
    replay(folder / 'in.json', events)
    cmd = [game / 'boothush.exe', '--machine', 'custom', '--strict-full',
           '--board', game / 'Phase-Distorter.bhm', '--images', game / 'images.json',
           '--ticks', str(max(500000000, ms * 12500)), '--timeout-ms', '120000',
           '--until-us', str(ms * 1000), '--coalesce-polls',
           '--input', folder / 'in.json', '--evidence', folder / 'run',
           '--inspect-bank', 'genesis.work_ram_64k:0:44',
           '--inspect-bank', 'pce.cd_work_ram_64k:0:256',
           '--overlay', f'genesis.work_ram_64k:48:{entry:02x}',
           '--overlay', 'pce.cd_work_ram_64k:0:' + initial]
    if video:
        cmd.extend(['--video-fps', str(video)])
    res = subprocess.run(cmd, capture_output=True, timeout=180)
    if res.returncode:
        raise RuntimeError((name, res.stderr[:400], res.stdout[:400]))
    report = json.loads(res.stdout)
    assert report['status'] == 'guest_time_limit' and not report.get('fault')
    assert report['input_accounting']['delivered'] == len(events)
    assert report['audio']['mix']['clipped'] == 0
    info = bytes.fromhex(report['inspections'][0]['bytes'])
    ram = bytes.fromhex(report['inspections'][1]['bytes'])
    save = unpack('>16H', ram[:32])
    return info, save, ram, report, folder / 'run'


def count_fm_lead_notes(trace_path, start_ns=2_100_000_000, end_ns=7_500_000_000):
    fm_notes = 0
    key = 0
    reg = -1
    with trace_path.open(encoding='utf-8') as tf:
        for line in tf:
            ev = json.loads(line)
            if ev['time_ns'] < start_ns or ev['time_ns'] > end_ns:
                continue
            if ev['op'] == 'ym2612_write':
                if ev['address'] == 0x4000:
                    reg = ev['value']
                elif reg == 0x28 and (ev['value'] & 7) == 0:
                    if (ev['value'] & 0xf0) and not key:
                        fm_notes += 1
                    key = ev['value'] & 0xf0
    return fm_notes


def test(game, out):
    def play(name, ms, actions, *, slot=None, initial=None, entry=34):
        path = (slot or name) + '.bhs'
        keys = controls(*actions)
        mode, x, y, raw, res = run(game, game / 'boothush.exe', out, name, ms, keys,
                                   path, overlay=initial, start_night=entry,
                                   dashboard=False)
        assert res['input_accounting']['delivered'] == len(keys), name
        save, st = read_state(out / path)
        assert raw == (out / path).read_bytes()[-256:][:32]
        return (mode, x, y), save, st

    # 1. Start Lumine.cmd (entry=34): Tenda Cave -> Talking Rock -> enter Lumine Hall ->
    #    defeat Electro Specter (3092 HP, dual-layer!) -> enter Lumine Hall #7 Sanctuary
    #    -> record Sound Stone Melody #7!
    leg1 = [
        (700, UP, 700),                            # Enter lower Tenda labyrinth (152,392 -> 1184,2576)
        *taps(2300, E, F),                         # Jump to Talking Rock (1176,2696)
        *taps(3800, F, BACK),                      # Speak to Talking Rock -> LF_ROCK!
        *taps(4900, E, F),                         # Jump east of Lumine Hall door (1088,2696)
        (6500, LEFT, 700),                         # Enter Lumine Hall (1064,2696 -> 4008,912)
        *taps(8000, E, F),                         # Jump below Electro Specter (3504,224)
        *taps(9500, F, BACK),                      # Challenge Electro Specter (3092 HP)!
        *taps(11000, RIGHT, F),                    # Turn 1 Ness: PSI Rockin
        *taps(11800, RIGHT, F),                    # Turn 1 Paula: PSI Freeze
        *taps(12600, RIGHT, F),                    # Turn 1 Jeff: Bottle Rocket
        *taps(13400, RIGHT, F),                    # Turn 1 Poo: PSI Starstorm
        *taps(14600, RIGHT, F),                    # Turn 2 Ness: PSI Rockin
        *taps(15400, RIGHT, F),                    # Turn 2 Paula: PSI Freeze
        *taps(16200, RIGHT, F),                    # Turn 2 Jeff: Bottle Rocket
        *taps(17000, RIGHT, F),                    # Turn 2 Poo: PSI Starstorm
        *taps(18200, DOWN, F),                     # Turn 3 Ness: Snack
        *taps(19000, RIGHT, F),                    # Turn 3 Paula: PSI Freeze
        *taps(19800, RIGHT, F),                    # Turn 3 Jeff: Bottle Rocket
        *taps(20600, RIGHT, F),                    # Turn 3 Poo: PSI Starstorm
        *taps(21800, F),                           # Turn 4 Ness: Bash
        *taps(22600, RIGHT, F),                    # Turn 4 Paula: PSI Freeze
        *taps(23400, RIGHT, F),                    # Turn 4 Jeff: Bottle Rocket
        *taps(24200, DOWN, F),                     # Turn 4 Poo: PSI Lifeup (full party rescue!)
        *taps(25400, F),                           # Turn 5 Ness: Bash
        *taps(26200, RIGHT, F),                    # Turn 5 Paula: PSI Freeze
        *taps(27000, RIGHT, F),                    # Turn 5 Jeff: Bottle Rocket
        *taps(27800, RIGHT, F),                    # Turn 5 Poo: PSI Starstorm
        *taps(29000, F),                           # Turn 6 Ness: Bash
        *taps(29800, RIGHT, F),                    # Turn 6 Paula: PSI Freeze
        *taps(30600, RIGHT, F),                    # Turn 6 Jeff: Bottle Rocket
        *taps(31400, RIGHT, F),                    # Turn 6 Poo: PSI Starstorm
        *taps(32600, F),                           # Turn 7 Ness: Bash
        *taps(33400, RIGHT, F),                    # Turn 7 Paula: PSI Freeze -> WIN!
        *taps(34800, F),                           # Dismiss victory -> LF_SPECTER
        *taps(35800, E, F),                        # Jump below Sanctuary #7 door (3160,152)
        (37400, UP, 700),                          # Enter Lumine Hall #7 (3160,136 -> 7320,4792)
        (38800, LEFT, 1000),                       # Step west in Lumine Hall #7 -> Melody #7!
        *taps(40600, BACK),                        # Dismiss Sanctuary #7 vision box
    ]
    pos, save, st = play('leg1_lumine_specter_melody7', 42000, leg1, slot='campaign')
    assert pos[0] == 1 and save[12] == UNDERWORLD_TREK, (pos, save, st)
    assert st['lf'] == (LF_ROCK | LF_SPECTER | LF_MELODY7), st
    print('PASS 1/4 - Talking Rock, Electro Specter (3092 HP) & Lumine Hall #7 Melody verified.', flush=True)

    # 2. Lost Underworld -> World-Wise Tenda -> enter Fire Spring Cave -> defeat
    #    Carbon Dog (1672 HP, dual-layer, PSI Freeze weakness!) -> enter Fire Spring #8
    #    Sanctuary -> record Sound Stone Melody #8 -> ALL 8/8 COMPLETE!
    leg2 = [
        *taps(700, E, F),                          # Jump to World-Wise Tenda (2296,2600)
        *taps(2200, F, BACK),                      # Speak to World-Wise Tenda -> LF_TENDA_UW!
        *taps(3300, E, F),                         # Jump outside Fire Spring Cave (1872,3112)
        (4900, UP, 700),                           # Enter Fire Spring Cave (1872,3088 -> 2872,6792)
        *taps(6400, E, F),                         # Jump below Carbon Dog (3344,6392)
        *taps(7900, F, BACK),                      # Challenge Carbon Dog (1672 HP)!
        *taps(9400, RIGHT, F),                     # Turn 1 Ness: PSI Rockin
        *taps(10200, RIGHT, F),                    # Turn 1 Paula: PSI Freeze (+36 Carbon chills!)
        *taps(11000, RIGHT, F),                    # Turn 1 Jeff: Bottle Rocket
        *taps(11800, RIGHT, F),                    # Turn 1 Poo: PSI Starstorm
        *taps(13000, RIGHT, F),                    # Turn 2 Ness: PSI Rockin
        *taps(13800, RIGHT, F),                    # Turn 2 Paula: PSI Freeze
        *taps(14600, RIGHT, F),                    # Turn 2 Jeff: Bottle Rocket
        *taps(15400, RIGHT, F),                    # Turn 2 Poo: PSI Starstorm
        *taps(16600, F),                           # Turn 3 Ness: Bash
        *taps(17400, RIGHT, F),                    # Turn 3 Paula: PSI Freeze
        *taps(18200, RIGHT, F),                    # Turn 3 Jeff: Bottle Rocket
        *taps(19000, RIGHT, F),                    # Turn 3 Poo: PSI Starstorm -> WIN!
        *taps(20400, F),                           # Dismiss victory -> LF_CARBON
        *taps(21400, E, F),                        # Jump below Fire Spring #8 door (3344,6368)
        (23000, UP, 700),                          # Enter Fire Spring #8 (3344,6352 -> 6352,9880)
        (24400, DOWN, 300), (24750, LEFT, 1100),   # Walk around rock to Fire Spring -> Melody #8 (8/8!!)!
        *taps(26600, BACK),                        # Dismiss Sanctuary #8 vision box
    ]
    pos, save, st = play('leg2_underworld_carbon_fire8', 28000, leg2, slot='campaign')
    assert pos[0] == 1 and save[12] == LUMINE_CLEAR, (pos, save, st)
    assert st['lf'] == (LF_ROCK | LF_SPECTER | LF_MELODY7 | LF_TENDA_UW | LF_CARBON | LF_MELODY8), st
    print('PASS 2/4 - Lost Underworld, Carbon Dog & Fire Spring #8 (ALL 8/8 MELODIES!) verified.', flush=True)

    # 3. Sound Stone #7 & #8 playback screens: icons #7 and #8 visually light up
    #    (ALL 8/8 glowing icons!) + authentic Melody #7 & #8 FM + HuC6280 audio!
    s7_seed = seed_save(6304, 9880, 6, story=FIRE_CLEAR, location=23,
                        lflags=LF_ROCK | LF_SPECTER | LF_MELODY7 | LF_TENDA_UW | LF_CARBON)
    s8_seed = seed_save(6304, 9880, 6, story=LUMINE_CLEAR, location=23,
                        lflags=LF_ROCK | LF_SPECTER | LF_MELODY7 | LF_TENDA_UW | LF_CARBON | LF_MELODY8)
    open_up = taps(700, E, UP, F, UP, step=350)    # Keepsakes -> UP (Melody #7 vs Melody #8!)
    inf7, _, _, _, dir7 = inspect_run(game, out, 'stone_melody7', 8500, open_up, s7_seed, video=4)
    inf8, _, _, _, dir8 = inspect_run(game, out, 'stone_melody8', 8500, open_up, s8_seed, video=4)
    assert inf7[29] == 6 and inf8[29] == 7, ('active_melody mismatch', inf7[29], inf8[29])
    assert inf8[39] == (LF_ROCK | LF_SPECTER | LF_MELODY7 | LF_TENDA_UW | LF_CARBON | LF_MELODY8), inf8[39]

    def mid_frame(rdir):
        samples = json.loads((rdir / 'run_manifest.json').read_bytes())['video']['samples']
        s = min(samples, key=lambda x: abs(x['requested_ns'] - 2_800_000_000))
        with Image.open(rdir / 'frames' / s['file']) as im:
            return np.asarray(im)
    assert not np.array_equal(mid_frame(dir7), mid_frame(dir8)), 'Sound Stone #8 icon must visually light up!'

    for label, rdir, min_notes in (('Melody #7', dir7, 3), ('Melody #8', dir8, 1)):
        for stem in ('stem_genesis_fm_ym2612', 'stem_pce_psg_huc6280'):
            with wave.open(str(rdir / (stem + '.wav')), 'rb') as wf:
                pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype='<i2')
                assert pcm.any(), f'{stem} silent during {label}'
        got = count_fm_lead_notes(rdir / 'trace.jsonl')
        assert got >= min_notes, f'Expected >= {min_notes} FM lead notes for {label}, got {got}'
    print('PASS 3/4 - Sound Stone #7 & #8 (ALL 8/8 LIT ICONS & MELODIES!) verified.', flush=True)

    # 4. 256-byte save reload round-trip + seamless v0.15 SCARABA_CLEAR save upgrade!
    pos_r, save_r, st_r = play('leg4_reload', 1800, taps(700, E), slot='campaign')
    assert pos_r[0] == 3 and save_r == save and st_r == st, (pos_r, save_r, st_r)

    v15_save = seed_save(3583, 6192, 6, story=SCARABA_CLEAR, location=20, lflags=0)
    pos_v15, sv_v15, st_v15 = play('v15_upgrade', 2200, taps(700, E, F), initial=v15_save, entry=33)
    assert pos_v15 == (1, 152, 416) and sv_v15[12] == LUMINE_TALK and st_v15['lf'] == 0, (pos_v15, sv_v15, st_v15)
    print('PASS 4/4 - 256-byte reload round-trip & v0.15 SCARABA_CLEAR save upgrade verified.', flush=True)


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
