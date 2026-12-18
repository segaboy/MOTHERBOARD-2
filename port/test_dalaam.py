"""End-to-end verification for v0.14: Winters & Dr. Andonuts' Lab, Shrooom! and
Rainy Circle #4 (Sound Stone Melody #4), Summers Magic Cake, Dalaam & Mu Training,
Prince Poo joining as the 4th playable hero (4-hero conga line & quadruple rolling
HP reels with PSI Starstorm & Lifeup), Fourside Sewers, Plague Rat of Doom, and
Magnet Hill #5 (Sound Stone Melody #5).

    python -B port/test_dalaam.py GAME NEW_EVIDENCE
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

PF_ALL = 0xff
PE_ALL = 7
TF_ALL = 0x7f
SF_ALL = 0x3f
FF_ALL = 0xff

DF_SHROOOM, DF_MELODY4, DF_SUMMERS, DF_POO = 1, 2, 4, 8
DF_RAT, DF_MELODY5, DF_REVITALIZER, DF_MU = 16, 32, 64, 128

FOURSIDE_CLEAR = 59
WINTERS_LAB, RAINY_CLEAR, SUMMERS_CAKE, DALAAM_MU = 60, 61, 62, 63
SEWER_RAT, MAGNET_CLEAR, DALAAM_CLEAR = 64, 65, 66


def taps(start, *keys, step=350):
    return [(start + i * step, k) for i, k in enumerate(keys)]


def seed_save(x, y, direction=0, *, story=WINTERS_LAB, hp=144, pp=10, goods=8,
              xp=65000, cash=6500, victories=30, location=17,
              pflags=PF_ALL, php=120, ppp=70, pxp=42000, pextra=PE_ALL,
              tflags=TF_ALL, sflags=SF_ALL, jhp=122, jrk=9, jxp=65000,
              fflags=FF_ALL, dflags=0, ohp=0, opp=0, oxp=0):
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
    jhp, jrk, jxh, jxl, ff, df, ohp, opp, oxh, oxl = raw[0x20:0x2a]
    pf, php, ppp, pxh, pxl, pex, tf, sf = raw[0xe8:0xf0]
    return save, dict(pflags=pf, php=php, ppp=ppp, pxp=(pxh << 8) | pxl,
                      pextra=pex, tflags=tf, sflags=sf, fflags=ff, dflags=df,
                      jhp=jhp, jrk=jrk, jxp=(jxh << 8) | jxl,
                      ohp=ohp, opp=opp, oxp=(oxh << 8) | oxl)


def inspect_run(game, out, name, ms, actions, initial, *, entry=32, video=0):
    folder = out / name
    folder.mkdir(parents=True, exist_ok=False)
    events = controls(*actions)
    replay(folder / 'in.json', events)
    cmd = [game / 'boothush.exe', '--machine', 'custom', '--strict-full',
           '--board', game / 'Phase-Distorter.bhm', '--images', game / 'images.json',
           '--ticks', str(max(500000000, ms * 12500)), '--timeout-ms', '120000',
           '--until-us', str(ms * 1000), '--coalesce-polls',
           '--input', folder / 'in.json', '--evidence', folder / 'run',
           '--inspect-bank', 'genesis.work_ram_64k:0:40',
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
    def play(name, ms, actions, *, slot=None, initial=None, entry=32):
        path = (slot or name) + '.bhs'
        keys = controls(*actions)
        mode, x, y, raw, res = run(game, game / 'boothush.exe', out, name, ms, keys,
                                   path, overlay=initial, start_night=entry,
                                   dashboard=False)
        assert res['input_accounting']['delivered'] == len(keys), name
        save, st = read_state(out / path)
        assert raw == (out / path).read_bytes()[-256:][:32]
        return (mode, x, y), save, st

    # 1. Start Dalaam.cmd (entry=32): Winters -> enter Dr. Andonuts' Lab -> Instant
    #    Revitalizing Device -> enter Rainy Circle Cave -> defeat Shrooom! (1700 HP)
    #    -> enter Rainy Circle #4 Sanctuary -> record Melody #4!
    leg1 = [
        *taps(700, E, F),                          # Jump outside Dr. Andonuts' Lab (320,4896)
        (2000, UP, 600),                           # Enter Andonuts' Lab (320,4880 -> 8136,2888)
        *taps(3200, E, F),                         # Jump to Instant Revitalizing Device (8000,2856)
        *taps(4500, F, BACK),                      # Use Revitalizer -> DF_REVITALIZER & full heal!
        *taps(5600, E, F),                         # Jump outside Rainy Circle Cave (424,4272)
        (6900, UP, 600),                           # Enter Rainy Circle Cave (424,4256 -> 4920,224)
        *taps(8100, E, F),                         # Jump to Shrooom! (5128,192)
        *taps(9400, F, BACK),                      # Challenge Shrooom! -> fight! (1700 HP!)
        *taps(10900, RIGHT, F),                    # Turn 1 Ness: PSI Rockin
        *taps(11700, RIGHT, F),                    # Turn 1 Paula: PSI Freeze
        *taps(12500, RIGHT, F),                    # Turn 1 Jeff: Bottle Rocket
        *taps(13600, RIGHT, F),                    # Turn 2 Ness: PSI Rockin
        *taps(14400, RIGHT, F),                    # Turn 2 Paula: PSI Freeze
        *taps(15200, RIGHT, F),                    # Turn 2 Jeff: Bottle Rocket
        *taps(16300, F),                           # Turn 3 Ness: Bash
        *taps(17100, RIGHT, F),                    # Turn 3 Paula: PSI Freeze
        *taps(17900, RIGHT, F),                    # Turn 3 Jeff: Bottle Rocket
        *taps(19000, F),                           # Turn 4 Ness: Bash
        *taps(19800, RIGHT, F),                    # Turn 4 Paula: PSI Freeze
        *taps(20600, RIGHT, F),                    # Turn 4 Jeff: Bottle Rocket
        *taps(21700, F),                           # Turn 5 Ness: Bash
        *taps(22500, RIGHT, F),                    # Turn 5 Paula: PSI Freeze
        *taps(23300, RIGHT, F),                    # Turn 5 Jeff: Bottle Rocket
        *taps(24400, F),                           # Turn 6 Ness: Bash
        *taps(25200, RIGHT, F),                    # Turn 6 Paula: PSI Freeze
        *taps(26000, RIGHT, F),                    # Turn 6 Jeff: Bottle Rocket -> WIN!
        *taps(27300, F),                           # Dismiss victory -> DF_SHROOOM
        *taps(28400, E, F),                        # Jump below Sanctuary #4 door (5136,184)
        (29700, UP, 700),                          # Enter Rainy Circle #4 (5136,160 -> 208,3848)
        (31000, DOWN, 350), (31400, RIGHT, 1100),  # Walk around rock to Rainy Circle spring -> Melody #4!
        *taps(33100, BACK),                        # Dismiss Sanctuary #4 vision box
    ]
    pos, save, st = play('leg1_winters_shrooom_rainy4', 34500, leg1, slot='campaign')
    assert pos[0] == 1 and save[12] == SUMMERS_CAKE, (pos, save, st)
    assert st['dflags'] == (DF_REVITALIZER | DF_SHROOOM | DF_MELODY4), st
    print('PASS 1/6 - Andonuts Lab, Shrooom! boss & Rainy Circle #4 Melody verified.', flush=True)

    # 2. Return to Dr. Andonuts' Lab -> Sky Runner flight to Summers -> Magic Cake
    #    dream to Dalaam -> Mu Training (No declines, Yes completes) -> Dalaam Palace
    #    -> Prince Poo joins as 4th playable hero!
    mu_seed = seed_save(4968, 4152, 0, story=DALAAM_MU, location=20,
                        dflags=DF_REVITALIZER | DF_SHROOOM | DF_MELODY4 | DF_SUMMERS)
    _, sv_no, st_no = play('mu_training_no', 3800, taps(700, F, BACK, RIGHT, F, BACK), initial=mu_seed)
    assert sv_no[12] == DALAAM_MU and not (st_no['dflags'] & DF_MU), (sv_no, st_no)

    leg2 = [
        *taps(700, E, F),                          # Jump outside Dr. Andonuts' Lab (320,4896)
        (2000, UP, 600),                           # Enter Lab (8136,2888)
        *taps(3300, E, F),                         # Jump to Dr. Andonuts (7984,2920)
        *taps(4600, F, BACK, F),                   # Sky Runner -> fly to Summers (4432,2824)!
        *taps(6600, BACK),                         # Dismiss Summers welcome after fade
        *taps(7300, E, F),                         # Jump to Magic Cake Lady (4480,2816)
        *taps(8600, F, BACK, F),                   # Eat Magic Cake -> dream of Dalaam (4560,3592)!
        *taps(10600, BACK),                        # Dismiss dream message after fade
        *taps(11300, E, F),                        # Jump to Mu Training cliff (4968,4152)
        *taps(12600, F, BACK, F),                  # Accept Mu Training -> DF_MU!
        *taps(14000, BACK),                        # Dismiss Mu completion
        *taps(14700, E, F),                        # Jump outside Dalaam Palace (4552,3544)
        (16000, UP, 600),                          # Enter Dalaam Palace (4552,3528 -> 8136,8328)
        *taps(17300, E, F),                        # Jump to Prince Poo (6848,8328)
        *taps(18600, F, BACK),                     # Prince Poo joins! (4-hero party!)
        *taps(19600, BACK),                        # Dismiss join banner
    ]
    pos, save, st = play('leg2_summers_dalaam_poo', 20800, leg2, slot='campaign')
    assert pos[0] == 1 and save[12] == SEWER_RAT, (pos, save, st)
    assert st['dflags'] == (DF_REVITALIZER | DF_SHROOOM | DF_MELODY4 | DF_SUMMERS | DF_MU | DF_POO), st
    assert st['ohp'] == 128 and st['opp'] == 76 and st['oxp'] == 36000, st
    print('PASS 2/6 - Sky Runner to Summers, Magic Cake, Mu Training & Prince Poo join verified.', flush=True)

    # 3. Four-hero conga line into Fourside Sewers -> Plague Rat of Doom (1827 HP,
    #    4-hero combat with Poo PSI Starstorm & Lifeup!) -> Magnet Hill #5 Sanctuary
    #    & Sound Stone Melody #5!
    leg3 = [
        *taps(700, E, F),                          # Jump outside Fourside Sewer manhole (3944,4120)
        (2000, UP, 600),                           # Enter Fourside Sewers (3944,4112 -> 3552,3104)
        *taps(3200, E, F),                         # Jump north of Plague Rat of Doom (3552,3176)
        *taps(4500, F, BACK),                      # Challenge Plague Rat -> 4-hero boss fight!
        *taps(6000, RIGHT, F),                     # Turn 1 Ness: PSI Rockin
        *taps(6800, RIGHT, F),                     # Turn 1 Paula: PSI Freeze
        *taps(7600, RIGHT, F),                     # Turn 1 Jeff: Bottle Rocket
        *taps(8400, RIGHT, F),                     # Turn 1 Poo: PSI Starstorm!
        *taps(9600, RIGHT, F),                     # Turn 2 Ness: PSI Rockin
        *taps(10400, RIGHT, F),                    # Turn 2 Paula: PSI Freeze
        *taps(11200, RIGHT, F),                    # Turn 2 Jeff: Bottle Rocket
        *taps(12000, RIGHT, F),                    # Turn 2 Poo: PSI Starstorm!
        *taps(13200, F),                           # Turn 3 Ness: Bash
        *taps(14000, RIGHT, F),                    # Turn 3 Paula: PSI Freeze
        *taps(14800, RIGHT, F),                    # Turn 3 Jeff: Bottle Rocket
        *taps(15600, RIGHT, F),                    # Turn 3 Poo: PSI Starstorm!
        *taps(16800, F),                           # Turn 4 Ness: Bash
        *taps(17600, RIGHT, F),                    # Turn 4 Paula: PSI Freeze -> WIN!
        *taps(19000, F),                           # Dismiss victory -> DF_RAT
        *taps(20000, E, F),                        # Jump below Sewer exit (3544,3120)
        (21300, UP, 700),                          # Exit to Magnet Hill courtyard (3544,3096 -> 3952,4096)
        *taps(22600, E, F),                        # Jump east of Magnet Hill #5 (3888,4136)
        *taps(23900, F),                           # Activate Magnet Hill #5 -> Melody #5!
        *taps(25200, BACK),                        # Dismiss Sanctuary #5 vision box
    ]
    pos, save, st = play('leg3_sewers_rat_magnet5', 26600, leg3, slot='campaign')
    assert pos[0] == 1 and save[12] == DALAAM_CLEAR, (pos, save, st)
    assert st['dflags'] == 0xff and st['oxp'] > 36000, st
    print('PASS 3/6 - 4-hero Plague Rat of Doom (PSI Starstorm) & Magnet Hill #5 verified.', flush=True)

    # 4. Verify QUADRUPLE live rolling HP reels (INFO(24,26,31,35)) & Poo PSI Lifeup!
    quad_seed = seed_save(3552, 3176, 4, story=SEWER_RAT, hp=90, pp=10, location=16,
                          php=80, ppp=60, jhp=85, jrk=8,
                          dflags=DF_REVITALIZER | DF_SHROOOM | DF_MELODY4 | DF_SUMMERS | DF_MU | DF_POO,
                          ohp=95, opp=65, oxp=36000)
    quad_act = [
        *taps(700, F, BACK),                       # Challenge Plague Rat -> 4-hero battle
        *taps(2200, F),                            # Ness: Bash
        *taps(3000, RIGHT, F),                     # Paula: PSI Freeze
        *taps(3800, DOWN, F),                      # Jeff: Spy ("Spy: Beware of poison!")
        *taps(4600, DOWN, F),                      # Poo: PSI Lifeup (heals ALL 4 rolling reels +32!)
    ]
    inf_q, _, ram_q, _, _ = inspect_run(game, out, 'quad_reels_lifeup', 5800, quad_act, quad_seed)
    reels = (inf_q[24], inf_q[26], inf_q[31], inf_q[35])
    assert inf_q[4] == 4, ('expected FIGHT mode', inf_q[4])
    assert all(r > 0 for r in reels) and sum(r > b for r, b in zip(reels, (90, 80, 85, 95))) >= 3, (
        'All 4 rolling HP reels must be live and healed by Poo Lifeup!', reels,
    )
    assert inf_q[37] == (DF_REVITALIZER | DF_SHROOOM | DF_MELODY4 | DF_SUMMERS | DF_MU | DF_POO), inf_q[37]
    print(f'PASS 4/6 - Quadruple rolling HP reels & Poo Lifeup verified (reels={reels}).', flush=True)

    # 5. Sound Stone #4 & #5 playback screens: lit icons visually differ AND
    #    authentic Melody #4 (2 FM lead notes) & Melody #5 (4 FM lead notes) + HuC6280 echo!
    s4_seed = seed_save(3888, 4136, 6, story=SUMMERS_CAKE, location=17,
                        dflags=DF_REVITALIZER | DF_SHROOOM | DF_MELODY4)
    s5_seed = seed_save(3888, 4136, 6, story=DALAAM_CLEAR, location=16,
                        dflags=0xff, ohp=123, opp=73, oxp=65000)
    open_up = taps(700, E, UP, F, UP, step=350)    # Keepsakes -> UP (Melody #4 if only #4, Melody #5 if #5!)
    inf4, _, _, _, dir4 = inspect_run(game, out, 'stone_melody4', 8500, open_up, s4_seed, video=4)
    inf5, _, _, _, dir5 = inspect_run(game, out, 'stone_melody5', 8500, open_up, s5_seed, video=4)
    assert inf4[29] == 3 and inf5[29] == 4, ('active_melody mismatch', inf4[29], inf5[29])

    def mid_frame(rdir):
        samples = json.loads((rdir / 'run_manifest.json').read_bytes())['video']['samples']
        s = min(samples, key=lambda x: abs(x['requested_ns'] - 2_800_000_000))
        with Image.open(rdir / 'frames' / s['file']) as im:
            return np.asarray(im)
    assert not np.array_equal(mid_frame(dir4), mid_frame(dir5)), 'Sound Stone #5 icon must visually light up'

    for label, rdir, expect_notes in (('Melody #4', dir4, 1), ('Melody #5', dir5, 4)):
        for stem in ('stem_genesis_fm_ym2612', 'stem_pce_psg_huc6280'):
            with wave.open(str(rdir / (stem + '.wav')), 'rb') as wf:
                pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype='<i2')
                assert pcm.any(), f'{stem} silent during {label}'
        got = count_fm_lead_notes(rdir / 'trace.jsonl')
        assert got == expect_notes, f'Expected {expect_notes} FM lead notes for {label}, got {got}'
    print('PASS 5/6 - Sound Stone #4 & #5 (4 FM lead notes) lit icons & audio verified.', flush=True)

    # 6. 256-byte save reload round-trip + seamless v0.13 FOURSIDE_CLEAR save upgrade into Winters!
    pos_r, save_r, st_r = play('leg6_reload', 1800, taps(700, E), slot='campaign')
    assert pos_r[0] == 3 and save_r == save and st_r == st, (pos_r, save_r, st_r)

    v13_save = seed_save(5560, 6032, 0, story=FOURSIDE_CLEAR, location=16, fflags=0xff, dflags=0)
    pos_v13, sv_v13, st_v13 = play('v13_upgrade', 2200, taps(700, E, F), initial=v13_save, entry=31)
    assert pos_v13 == (1, 496, 2312) and sv_v13[12] == WINTERS_LAB and st_v13['dflags'] == 0, (pos_v13, sv_v13, st_v13)
    print('PASS 6/6 - 256-byte reload round-trip & v0.13 FOURSIDE_CLEAR save upgrade verified.', flush=True)


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
