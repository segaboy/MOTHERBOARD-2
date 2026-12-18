"""End-to-end verification for v0.15: Summers Sailor & Kraken (128x64 dual-layer),
Scaraba Pyramid & Guardian General + Hawk Eye, Deep Darkness Monkey Inn & Master
Barf (128x64 dual-layer, Poo Starstorm weakness), Tenda Village Shyness Cure &
Hot Springs, and Dalaam Pink Cloud #6 (Thunder and Storm + Sound Stone Melody #6
with 6/8 glowing Sanctuary icons).

    python -B port/test_scaraba.py GAME NEW_EVIDENCE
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

PF_ALL, PE_ALL, TF_ALL, SF_ALL, FF_ALL, DF_ALL = 0xff, 7, 0x7f, 0x3f, 0xff, 0xff

SCF_KRAKEN, SCF_GENERAL, SCF_HAWKEYE, SCF_BARF = 1, 2, 4, 8
SCF_TENDA, SCF_THUNDER, SCF_MELODY6, SCF_INN = 16, 32, 64, 128

DALAAM_CLEAR = 66
SCARABA_SAIL, PYRAMID_BOSS, DARKNESS_BARF, TENDA_SHYNESS = 67, 68, 69, 70
PINK_CLOUD, PINK_CLEAR, SCARABA_CLEAR = 71, 72, 73


def taps(start, *keys, step=350):
    return [(start + i * step, k) for i, k in enumerate(keys)]


def seed_save(x, y, direction=2, *, story=SCARABA_SAIL, hp=144, pp=10, goods=8,
              xp=65000, cash=14000, victories=32, location=18,
              pflags=PF_ALL, php=120, ppp=70, pxp=65000, pextra=PE_ALL,
              tflags=TF_ALL, sflags=SF_ALL, jhp=122, jrk=9, jxp=65000,
              fflags=FF_ALL, dflags=DF_ALL, ohp=128, opp=76, oxp=65000, sflags2=0):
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
    jhp, jrk, jxh, jxl, ff, df, ohp, opp, oxh, oxl, scf = raw[0x20:0x2b]
    pf, php, ppp, pxh, pxl, pex, tf, sf = raw[0xe8:0xf0]
    return save, dict(pflags=pf, php=php, ppp=ppp, pxp=(pxh << 8) | pxl,
                      pextra=pex, tflags=tf, sflags=sf, fflags=ff, dflags=df,
                      scf=scf, jhp=jhp, jrk=jrk, jxp=(jxh << 8) | jxl,
                      ohp=ohp, opp=opp, oxp=(oxh << 8) | oxl)


def inspect_run(game, out, name, ms, actions, initial, *, entry=33, video=0):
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
    def play(name, ms, actions, *, slot=None, initial=None, entry=33):
        path = (slot or name) + '.bhs'
        keys = controls(*actions)
        mode, x, y, raw, res = run(game, game / 'boothush.exe', out, name, ms, keys,
                                   path, overlay=initial, start_night=entry,
                                   dashboard=False)
        assert res['input_accounting']['delivered'] == len(keys), name
        save, st = read_state(out / path)
        assert raw == (out / path).read_bytes()[-256:][:32]
        return (mode, x, y), save, st

    # 1. Start Scaraba.cmd (entry=33): Summers Sailor decline vs accept -> Kraken
    #    (1097 HP, 128x64 dual-layer, PSI Freeze weakness!) -> land in Scaraba ->
    #    enter Pyramid -> defeat Guardian General (831 HP) -> claim Hawk Eye ->
    #    submarine to Deep Darkness!
    sail_seed = seed_save(6944, 2872, 2, story=SCARABA_SAIL, location=18, sflags2=0)
    _, sv_no, st_no = play('sail_decline', 3800, taps(700, F, BACK, RIGHT, F, BACK), initial=sail_seed)
    assert sv_no[12] == SCARABA_SAIL and not (st_no['scf'] & SCF_KRAKEN), (sv_no, st_no)

    leg1 = [
        *taps(700, F, BACK, F),                    # Summers Sailor -> Yes -> Kraken (1097 HP)!
        *taps(2500, RIGHT, F),                     # Turn 1 Ness: PSI Rockin
        *taps(3300, RIGHT, F),                     # Turn 1 Paula: PSI Freeze (+32 Kraken chills!)
        *taps(4100, RIGHT, F),                     # Turn 1 Jeff: Bottle Rocket
        *taps(4900, RIGHT, F),                     # Turn 1 Poo: PSI Starstorm
        *taps(6100, RIGHT, F),                     # Turn 2 Ness: PSI Rockin
        *taps(6900, RIGHT, F),                     # Turn 2 Paula: PSI Freeze
        *taps(7700, RIGHT, F),                     # Turn 2 Jeff: Bottle Rocket
        *taps(8500, RIGHT, F),                     # Turn 2 Poo: PSI Starstorm -> WIN!
        *taps(9900, F),                            # Dismiss victory -> lands in Scaraba (1216,4208)!
        *taps(11700, BACK),                        # Dismiss Scaraba welcome after fade
        *taps(12400, E, F),                        # Jump outside Pyramid (1784,4904)
        (14000, UP, 700),                          # Enter Pyramid (1784,4880 -> 5688,2504)
        *taps(15500, E, F),                        # Jump to Guardian General (4272,8944)
        *taps(17000, F, BACK),                     # Challenge Guardian General (831 HP)!
        *taps(18500, F),                           # Turn 1 Ness: Bash
        *taps(19300, RIGHT, F),                    # Turn 1 Paula: PSI Freeze
        *taps(20100, RIGHT, F),                    # Turn 1 Jeff: Bottle Rocket
        *taps(20900, RIGHT, F),                    # Turn 1 Poo: PSI Starstorm
        *taps(22100, F),                           # Turn 2 Ness: Bash
        *taps(22900, RIGHT, F),                    # Turn 2 Paula: PSI Freeze
        *taps(23700, RIGHT, F),                    # Turn 2 Jeff: Bottle Rocket
        *taps(24500, RIGHT, F),                    # Turn 2 Poo: PSI Starstorm -> WIN!
        *taps(25900, F),                           # Dismiss victory -> SCF_GENERAL
        *taps(27300, BACK),                        # Dismiss General post note
        *taps(28000, E, F),                        # Jump to Hawk Eye Casket (896,3720)
        *taps(29500, F, BACK),                     # Claim Hawk Eye -> submarine to Deep Darkness!
        *taps(31400, BACK),                        # Dismiss Deep Darkness arrival after fade
    ]
    pos, save, st = play('leg1_kraken_pyramid_hawkeye', 32800, leg1, slot='campaign')
    assert pos == (1, 5632, 7168) and save[12] == DARKNESS_BARF, (pos, save, st)
    assert st['scf'] == (SCF_KRAKEN | SCF_GENERAL | SCF_HAWKEYE), st
    print('PASS 1/5 - Summers Sailor, Kraken, Scaraba Pyramid, Guardian General & Hawk Eye verified.', flush=True)

    # 2. Deep Darkness Monkey Inn free heal + Master Barf (1319 HP, 128x64 dual-layer,
    #    Poo PSI Starstorm bonus!) -> Tenda Village -> Tenda Cave Hot Springs & Chief Tenda
    #    (No declines, Yes shares Overcoming Shyness -> PINK_CLOUD!).
    inn_seed = seed_save(5496, 7368, 0, story=DARKNESS_BARF, hp=40, pp=2, location=21,
                         php=30, ppp=10, jhp=35, jrk=1, ohp=40, opp=10,
                         sflags2=SCF_KRAKEN | SCF_GENERAL | SCF_HAWKEYE)
    _, sv_inn, st_inn = play('monkey_inn_heal', 3200, taps(700, F, BACK, F, BACK), initial=inn_seed)
    assert sv_inn[4] == 144 and st_inn['php'] == 120 and st_inn['jhp'] == 122 and st_inn['ohp'] == 128, (sv_inn, st_inn)
    assert st_inn['scf'] & SCF_INN, st_inn

    tenda_seed = seed_save(464, 360, 0, story=TENDA_SHYNESS, location=22,
                           sflags2=SCF_KRAKEN | SCF_GENERAL | SCF_HAWKEYE | SCF_BARF)
    _, sv_tno, st_tno = play('tenda_decline', 3800, taps(700, F, BACK, RIGHT, F, BACK), initial=tenda_seed)
    assert sv_tno[12] == TENDA_SHYNESS and not (st_tno['scf'] & SCF_TENDA), (sv_tno, st_tno)

    leg2 = [
        *taps(700, E, F),                          # Jump facing Master Barf (5400,7168)
        *taps(2200, F, BACK),                      # Engage Master Barf (1319 HP, 128x64 dual-layer!)
        *taps(3700, F),                            # Turn 1 Ness: Bash
        *taps(4500, RIGHT, F),                     # Turn 1 Paula: PSI Freeze
        *taps(5300, RIGHT, F),                     # Turn 1 Jeff: Bottle Rocket
        *taps(6100, RIGHT, F),                     # Turn 1 Poo: Starstorm blasts Barf! (+60 bonus!)
        *taps(7300, F),                            # Turn 2 Ness: Bash
        *taps(8100, RIGHT, F),                     # Turn 2 Paula: PSI Freeze
        *taps(8900, RIGHT, F),                     # Turn 2 Jeff: Bottle Rocket
        *taps(9700, RIGHT, F),                     # Turn 2 Poo: Starstorm blasts Barf!
        *taps(10900, F),                           # Turn 3 Ness: Bash
        *taps(11700, RIGHT, F),                    # Turn 3 Paula: PSI Freeze
        *taps(12500, RIGHT, F),                    # Turn 3 Jeff: Bottle Rocket
        *taps(13300, RIGHT, F),                    # Turn 3 Poo: Starstorm blasts Barf -> WIN!
        *taps(14700, F),                           # Dismiss victory -> SCF_BARF
        *taps(16100, BACK),                        # Dismiss Barf post note
        *taps(16800, E, F),                        # Jump outside Tenda Cave (4496,7064)
        (18400, UP, 700),                          # Enter Tenda Cave (4496,7040 -> 680,112)
        *taps(19900, E, F),                        # Jump to Chief Tenda (464,360)
        *taps(21400, F, BACK, F),                  # Share Overcoming Shyness -> SCF_TENDA & full heal!
        *taps(23000, BACK),                        # Dismiss Tenda cheer
    ]
    pos, save, st = play('leg2_barf_tenda_shyness', 24200, leg2, slot='campaign')
    assert pos[0] == 1 and save[12] == PINK_CLOUD, (pos, save, st)
    assert st['scf'] == (SCF_KRAKEN | SCF_GENERAL | SCF_HAWKEYE | SCF_BARF | SCF_TENDA), st
    print('PASS 2/5 - Monkey Inn, Master Barf (128x64) & Tenda Village Shyness cure verified.', flush=True)

    # 3. Dalaam -> Pink Cloud Cave -> Thunder and Storm (2065 HP, dual-layer) ->
    #    Pink Cloud #6 Sanctuary -> authentic Pink Cloud vision & Melody #6!
    leg3 = [
        *taps(700, E, F),                          # Jump outside Pink Cloud Cave (4328,4192)
        (2300, UP, 700),                           # Enter Pink Cloud Cave (4328,4168 -> 4328,7344)
        *taps(3800, E, F),                         # Jump below Thunder and Storm (2080,5536)
        *taps(5300, F, BACK),                      # Challenge Thunder and Storm (2065 HP)!
        *taps(6800, RIGHT, F),                     # Turn 1 Ness: PSI Rockin
        *taps(7600, RIGHT, F),                     # Turn 1 Paula: PSI Freeze
        *taps(8400, RIGHT, F),                     # Turn 1 Jeff: Bottle Rocket
        *taps(9200, RIGHT, F),                     # Turn 1 Poo: PSI Starstorm
        *taps(10400, RIGHT, F),                    # Turn 2 Ness: PSI Rockin
        *taps(11200, RIGHT, F),                    # Turn 2 Paula: PSI Freeze
        *taps(12000, RIGHT, F),                    # Turn 2 Jeff: Bottle Rocket
        *taps(12800, RIGHT, F),                    # Turn 2 Poo: PSI Starstorm
        *taps(14000, F),                           # Turn 3 Ness: Bash
        *taps(14800, RIGHT, F),                    # Turn 3 Paula: PSI Freeze
        *taps(15600, RIGHT, F),                    # Turn 3 Jeff: Bottle Rocket
        *taps(16400, RIGHT, F),                    # Turn 3 Poo: PSI Starstorm
        *taps(17600, F),                           # Turn 4 Ness: Bash
        *taps(18400, RIGHT, F),                    # Turn 4 Paula: PSI Freeze
        *taps(19200, RIGHT, F),                    # Turn 4 Jeff: Bottle Rocket
        *taps(20000, RIGHT, F),                    # Turn 4 Poo: PSI Starstorm -> WIN!
        *taps(21400, F),                           # Dismiss victory -> SCF_THUNDER
        *taps(22400, E, F),                        # Jump east of Pink Cloud #6 door (2080,5512)
        (24000, LEFT, 700),                        # Enter Pink Cloud #6 Sanctuary (2056,5512 -> 3632,6192)
        (25400, LEFT, 1000),                       # Walk west onto Pink Cloud -> Melody #6!
        *taps(27200, BACK),                        # Dismiss Pink Cloud vision box
    ]
    pos, save, st = play('leg3_pink_cloud_thunder_melody6', 28600, leg3, slot='campaign')
    assert pos[0] == 1 and save[12] == SCARABA_CLEAR, (pos, save, st)
    assert st['scf'] == (SCF_KRAKEN | SCF_GENERAL | SCF_HAWKEYE | SCF_BARF | SCF_TENDA | SCF_THUNDER | SCF_MELODY6), st
    print('PASS 3/5 - Thunder and Storm boss & Pink Cloud #6 Sanctuary verified.', flush=True)

    # 4. Sound Stone #6 playback screen: 6th lit icon visually glows + authentic
    #    Pink Cloud Melody #6 FM + HuC6280 wavetable audio!
    s5_seed = seed_save(3584, 6192, 6, story=PINK_CLEAR, location=20,
                        sflags2=SCF_KRAKEN | SCF_GENERAL | SCF_HAWKEYE | SCF_BARF | SCF_TENDA | SCF_THUNDER)
    s6_seed = seed_save(3584, 6192, 6, story=SCARABA_CLEAR, location=20,
                        sflags2=SCF_KRAKEN | SCF_GENERAL | SCF_HAWKEYE | SCF_BARF | SCF_TENDA | SCF_THUNDER | SCF_MELODY6)
    open_up = taps(700, E, UP, F, UP, step=350)    # Keepsakes -> UP (Melody #5 before, Melody #6 after!)
    inf5, _, _, _, dir5 = inspect_run(game, out, 'stone_before6', 8500, open_up, s5_seed, video=4)
    inf6, _, _, _, dir6 = inspect_run(game, out, 'stone_melody6', 8500, open_up, s6_seed, video=4)
    assert inf5[29] == 4 and inf6[29] == 5, ('active_melody mismatch', inf5[29], inf6[29])

    def mid_frame(rdir):
        samples = json.loads((rdir / 'run_manifest.json').read_bytes())['video']['samples']
        s = min(samples, key=lambda x: abs(x['requested_ns'] - 2_800_000_000))
        with Image.open(rdir / 'frames' / s['file']) as im:
            return np.asarray(im)
    assert not np.array_equal(mid_frame(dir5), mid_frame(dir6)), 'Sound Stone #6 icon must visually light up'

    for stem in ('stem_genesis_fm_ym2612', 'stem_pce_psg_huc6280'):
        with wave.open(str(dir6 / (stem + '.wav')), 'rb') as wf:
            pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype='<i2')
            assert pcm.any(), f'{stem} silent during Melody #6'
    fm6 = count_fm_lead_notes(dir6 / 'trace.jsonl')
    assert fm6 >= 3, f'Expected >= 3 FM lead notes for Pink Cloud Melody #6, got {fm6}'
    print(f'PASS 4/5 - Sound Stone #6 lit icon & Melody #6 audio verified ({fm6} FM lead notes).', flush=True)

    # 5. 256-byte save reload round-trip + seamless v0.14 DALAAM_CLEAR save upgrade!
    pos_r, save_r, st_r = play('leg5_reload', 1800, taps(700, E), slot='campaign')
    assert pos_r[0] == 3 and save_r == save and st_r == st, (pos_r, save_r, st_r)

    v14_save = seed_save(3888, 4136, 6, story=DALAAM_CLEAR, location=16, sflags2=0)
    pos_v14, sv_v14, st_v14 = play('v14_upgrade', 2200, taps(700, E, F), initial=v14_save, entry=32)
    assert pos_v14 == (1, 6944, 2872) and sv_v14[12] == SCARABA_SAIL and st_v14['scf'] == 0, (pos_v14, sv_v14, st_v14)
    print('PASS 5/5 - 256-byte reload round-trip & v0.14 DALAAM_CLEAR save upgrade verified.', flush=True)


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
