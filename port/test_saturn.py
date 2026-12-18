"""End-to-end verification for v0.12: Jeff & Sky Runner, 3-character party
with triple rolling HP reels, Saturn Valley, Grapefruit Falls password,
Master Belch (Jar of Fly Honey), Trillionage Sprout and Milky Well #3.

    python -B port/test_saturn.py GAME NEW_EVIDENCE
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
SF_JEFF, SF_PASSWORD, SF_FALLS, SF_BELCH = 1, 2, 4, 8
SF_SPROUT, SF_MELODY3, SF_DRSATURN, SF_SPRINGS = 16, 32, 64, 128

THREED_TENT_CLEAR = 44
JEFF_CRASH, SATURN_VISIT, WATERFALL_KEY = 45, 46, 47
BELCH_BASE, BELCH_CLEAR, MILKY_CLEAR, MILKY_SONG = 48, 49, 50, 51


def taps(start, *keys, step=350):
    return [(start + i * step, k) for i, k in enumerate(keys)]


def seed_save(x, y, direction=0, *, story=JEFF_CRASH, hp=126, pp=10, goods=8,
              xp=14500, cash=950, victories=24, location=14,
              pflags=PF_ALL, php=100, ppp=58, pxp=11000, pextra=PE_ALL,
              tflags=TF_ALL, sflags=0, jhp=0, jrk=0, jxp=0):
    block = bytearray(256)
    block[:32] = pack('>16H', 0x5044, x, y, direction, hp, pp, goods, xp,
                      cash, victories, location, 0, story, 0, 1, 1)
    block[0x20] = jhp
    block[0x21] = jrk
    block[0x22] = (jxp >> 8) & 255
    block[0x23] = jxp & 255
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
    jhp, jrk, jxh, jxl = raw[0x20:0x24]
    pf, php, ppp, pxh, pxl, pex, tf, sf = raw[0xe8:0xf0]
    return save, dict(pflags=pf, php=php, ppp=ppp, pxp=(pxh << 8) | pxl,
                      pextra=pex, tflags=tf, sflags=sf,
                      jhp=jhp, jrk=jrk, jxp=(jxh << 8) | jxl)


def inspect_run(game, out, name, ms, actions, initial, *, entry=30, video=0):
    folder = out / name
    folder.mkdir(parents=True, exist_ok=False)
    events = controls(*actions)
    replay(folder / 'in.json', events)
    cmd = [game / 'boothush.exe', '--machine', 'custom', '--strict-full',
           '--board', game / 'Phase-Distorter.bhm', '--images', game / 'images.json',
           '--ticks', str(max(500000000, ms * 12500)), '--timeout-ms', '120000',
           '--until-us', str(ms * 1000), '--coalesce-polls',
           '--input', folder / 'in.json', '--evidence', folder / 'run',
           '--inspect-bank', 'genesis.work_ram_64k:0:36',
           '--inspect-bank', 'pce.cd_work_ram_64k:0:256',
           '--overlay', f'genesis.work_ram_64k:48:{entry:02x}',
           '--overlay', 'pce.cd_work_ram_64k:0:' + initial]
    if video:
        cmd += ['--video-fps', str(video)]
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


def test(game, out):
    def play(name, ms, actions, *, slot=None, initial=None, entry=30, video=0):
        path = (slot or name) + '.bhs'
        keys = controls(*actions)
        mode, x, y, raw, res = run(game, game / 'boothush.exe', out, name, ms, keys,
                                   path, overlay=initial, start_night=entry,
                                   video=video, dashboard=False)
        assert res['input_accounting']['delivered'] == len(keys), name
        if video:
            assert not res['video']['dropped_frames'], name
        save, st = read_state(out / path)
        assert raw == (out / path).read_bytes()[-256:][:32]
        return (mode, x, y), save, st

    # 1. Start Saturn-Valley.cmd (entry=30): recruit Jeff at crashed Sky Runner,
    #    jump to Saturn Valley, enter Password Saturn's cave and learn the
    #    secret Grapefruit Falls password ("Wait three minutes").
    leg1 = [
        *taps(700, F, BACK, BACK),                 # Talk to Jeff -> Jeff joins! (3-hero party!)
        (2200, LEFT, 600),                         # Walk west with 3-hero conga line!
        *taps(3200, E, F),                         # Jump to Saturn Valley (272,7776)
        *taps(4500, E, F),                         # Jump to west cave entrance (168,7568)
        (5800, UP, 600),                           # Enter Password Saturn's cave (168,7544 -> 3096,5224)
        *taps(7000, E, F),                         # Jump to Password Saturn (3216,5240)
        *taps(8300, F, BACK),                      # Learn password! (SF_PASSWORD, WATERFALL_KEY)
    ]
    pos, save, st = play('leg1_jeff_saturn_password', 9800, leg1, slot='campaign')
    assert pos[0] == 1 and save[12] == WATERFALL_KEY, (pos, save, st)
    assert st['sflags'] == (SF_JEFF | SF_PASSWORD), st
    assert st['jhp'] >= 87 and st['jrk'] >= 6 and st['jxp'] >= 6200, st
    print('PASS 1/6 - Jeff recruited at Sky Runner, 3-hero conga line and Saturn password verified.', flush=True)

    # 2. Dr. Saturn free 3-party heal (test both No and Yes) + negative check
    #    that Grapefruit Falls waterfall rejects entry without SF_PASSWORD,
    #    then continue campaign WITH SF_PASSWORD into Master Belch's Base!
    dr_seed = seed_save(7240, 8016, 0, story=SATURN_VISIT, hp=25, pp=2, location=15,
                        php=18, ppp=4, sflags=SF_JEFF, jhp=12, jrk=0, jxp=6200)
    _, sv_no, st_no = play('dr_saturn_no', 3600, taps(700, F, BACK, RIGHT, F, BACK), initial=dr_seed)
    assert sv_no[4] == 25 and not (st_no['sflags'] & SF_DRSATURN), (sv_no, st_no)

    _, sv_yes, st_yes = play('dr_saturn_yes', 3600, taps(700, F, BACK, F, BACK), initial=dr_seed)
    assert sv_yes[4] == 126 and sv_yes[5] == 10 and st_yes['php'] == 100 and st_yes['ppp'] == 58, (sv_yes, st_yes)
    assert st_yes['jhp'] == 87 and st_yes['jrk'] == 7 and (st_yes['sflags'] & SF_DRSATURN), st_yes

    wf_nope = seed_save(6376, 264, 0, story=SATURN_VISIT, location=15, sflags=SF_JEFF, jhp=87, jrk=7, jxp=6200)
    pos_wn, _, st_wn = play('waterfall_no_pass', 3600, taps(700, F, BACK, F, BACK), initial=wf_nope)
    assert pos_wn[1] == 6376 and not (st_wn['sflags'] & SF_FALLS), (pos_wn, st_wn)

    leg2 = [
        *taps(700, E, F),                          # Jump to Grapefruit Falls hidden alcove (6376,264)
        *taps(2100, F, BACK, F),                   # Wait silently -> enters Master Belch's Base!
    ]
    pos, save, st = play('leg2_waterfall_belch_base', 4500, leg2, slot='campaign')
    assert pos == (1, 3104, 5448) and save[12] == BELCH_BASE, (pos, save, st)
    assert st['sflags'] == (SF_JEFF | SF_PASSWORD | SF_FALLS), st
    print('PASS 2/6 - Dr. Saturn free 3-party heal and Grapefruit Falls password gate verified.', flush=True)

    # 3. Master Belch WITH vs WITHOUT Jar of Fly Honey + triple rolling HP reels
    #    + Jeff Bottle Rockets & Spy -> defeat Master Belch!
    belch_seed = seed_save(4464, 4768, 0, story=BELCH_BASE, hp=120, pp=10, location=15,
                           php=95, ppp=55, sflags=SF_JEFF | SF_PASSWORD | SF_FALLS,
                           jhp=87, jrk=7, jxp=6200)
    # Without Fly Honey: Ness Bash -> Paula PSI Freeze -> Jeff Spy -> Belch attacks & heals!
    no_honey = [
        *taps(700, F, BACK),                       # Challenge Belch -> battle
        *taps(2200, F),                            # Ness: Bash
        *taps(3000, RIGHT, F),                     # Paula: PSI Freeze
        *taps(3800, DOWN, F),                      # Jeff: Spy ("Belch loves Fly Honey!") -> Belch hits!
    ]
    inf_nh, _, _, _, _ = inspect_run(game, out, 'belch_no_honey', 5000, no_honey, belch_seed)
    assert inf_nh[4] == 4 and inf_nh[33] == 0, ('belch_honey must be 0 without tossing', inf_nh[4], inf_nh[33])
    assert inf_nh[24] > 0 and inf_nh[26] > 0 and inf_nh[31] > 0, ('all 3 rolling HP reels live', inf_nh[24], inf_nh[26], inf_nh[31])

    # With Fly Honey in campaign: Ness tosses Fly Honey -> Belch takes 0 actions while
    # Paula PSI Freeze + Jeff Bottle Rockets + Ness PSI Rockin crush Master Belch!
    leg3 = [
        *taps(700, E, F),                          # Jump to Master Belch (4464,4768)
        *taps(2100, F, BACK),                      # Challenge Belch -> fight!
        *taps(3600, DOWN, F),                      # Turn 1 Ness: Fly Honey! (entrances Belch!)
        *taps(4400, RIGHT, F),                     # Turn 1 Paula: PSI Freeze
        *taps(5200, RIGHT, F),                     # Turn 1 Jeff: Bottle Rocket! -> Belch gobbles honey (0 dmg!)
        *taps(6300, RIGHT, F),                     # Turn 2 Ness: PSI Rockin
        *taps(7100, RIGHT, F),                     # Turn 2 Paula: PSI Freeze
        *taps(7900, RIGHT, F),                     # Turn 2 Jeff: Bottle Rocket!
        *taps(9000, RIGHT, F),                     # Turn 3 Ness: PSI Rockin
        *taps(9800, RIGHT, F),                     # Turn 3 Paula: PSI Freeze
        *taps(10600, RIGHT, F),                    # Turn 3 Jeff: Bottle Rocket -> WIN!
        *taps(11800, F),                           # Dismiss victory -> Belch post speech
        *taps(12900, BACK),                        # Dismiss Belch post speech
    ]
    pos, save, st = play('leg3_master_belch', 14200, leg3, slot='campaign')
    assert pos[0] == 1 and save[12] == BELCH_CLEAR and (st['sflags'] & SF_BELCH), (pos, save, st)
    assert save[4] >= 126 and st['php'] >= 100 and st['jhp'] >= 87, ('0 damage taken with Fly Honey!', save[4], st)
    assert st['jxp'] >= 6200 + 12509, ('Jeff gained Master Belch EXP', st)
    print('PASS 3/6 - Master Belch Fly Honey distraction, triple reels & Jeff Rockets verified.', flush=True)

    # 4. Saturn Valley Hot Springs -> Milky Well Cave -> Trillionage Sprout
    #    (door blocked until defeated!) -> Milky Well Sanctuary #3 & Melody #3!
    leg4 = [
        *taps(700, E, F),                          # Jump to Saturn Valley upper ledge (552,7320)
        (2000, UP, 600),                           # Enter Milky Well Cave (552,7296 -> 7192,5064)
        *taps(3200, E, F),                         # Jump to Trillionage Sprout (7344,2328)
        (4500, UP, 700),                           # Attempt Sanctuary door -> Trillionage Sprout blocks!
        *taps(5500, BACK),                         # Skip challenge -> fight! (1048 HP!)
        *taps(7000, RIGHT, F),                     # Turn 1 Ness: PSI Rockin
        *taps(7800, RIGHT, F),                     # Turn 1 Paula: PSI Freeze (weakness bonus!)
        *taps(8600, RIGHT, F),                     # Turn 1 Jeff: Bottle Rocket!
        *taps(9700, RIGHT, F),                     # Turn 2 Ness: PSI Rockin
        *taps(10500, RIGHT, F),                    # Turn 2 Paula: PSI Freeze
        *taps(11300, RIGHT, F),                    # Turn 2 Jeff: Bottle Rocket!
        *taps(12400, F),                           # Turn 3 Ness: Bash
        *taps(13200, RIGHT, F),                    # Turn 3 Paula: PSI Freeze
        *taps(14000, RIGHT, F),                    # Turn 3 Jeff: Bottle Rocket -> WIN!
        *taps(15200, F),                           # Dismiss victory!
        (16600, UP, 900),                          # Enter Milky Well Sanctuary #3 (7344,2288 -> 632,5288)
        (18200, DOWN, 350), (18650, RIGHT, 900),   # Walk to Milky Well spring -> Melody #3!
        *taps(20200, BACK),                        # Dismiss Sanctuary #3 vision box
    ]
    pos, save, st = play('leg4_sprout_milky_melody3', 21600, leg4, slot='campaign')
    assert pos[0] == 1 and save[12] == MILKY_SONG, (pos, save, st)
    assert (st['sflags'] & (SF_SPROUT | SF_MELODY3)) == (SF_SPROUT | SF_MELODY3), st
    print('PASS 4/6 - Trillionage Sprout boss and Milky Well Sanctuary #3 recorded.', flush=True)

    # 5. Sound Stone #3 playback screen (ALL THREE glowing icons + authentic 6-note
    #    Milky Well Melody #3 FM + HuC6280 wavetable audio!).
    base_s = SF_JEFF | SF_PASSWORD | SF_FALLS | SF_BELCH | SF_SPROUT
    s2_seed = seed_save(680, 5312, 2, story=MILKY_CLEAR, location=15, sflags=base_s, jhp=95, jrk=7, jxp=18000)
    s3_seed = seed_save(680, 5312, 2, story=MILKY_SONG, location=15, sflags=base_s | SF_MELODY3, jhp=95, jrk=7, jxp=18000)
    open_s2 = taps(700, E, UP, F, RIGHT, step=350)  # Keepsakes -> Right (Melody #2, icon #3 unlit)
    open_s3 = taps(700, E, UP, F, DOWN, step=350)   # Keepsakes -> Down (Melody #3, icon #3 lit!)
    info2, _, _, _, dir2 = inspect_run(game, out, 'stone_before3', 8500, open_s2, s2_seed, video=4)
    info3, _, _, _, dir3 = inspect_run(game, out, 'stone_melody3', 8500, open_s3, s3_seed, video=4)
    assert info2[29] == 1 and info3[29] == 2, ('active_melody mismatch', info2[29], info3[29])

    def mid_frame(rdir):
        samples = json.loads((rdir / 'run_manifest.json').read_bytes())['video']['samples']
        s = min(samples, key=lambda x: abs(x['requested_ns'] - 2_800_000_000))
        with Image.open(rdir / 'frames' / s['file']) as im:
            return np.asarray(im)
    assert not np.array_equal(mid_frame(dir2), mid_frame(dir3)), 'Sound Stone #3 icon must visually light up'

    for stem in ('stem_genesis_fm_ym2612', 'stem_pce_psg_huc6280'):
        with wave.open(str(dir3 / (stem + '.wav')), 'rb') as wf:
            pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype='<i2')
            assert pcm.any(), f'{stem} silent during Melody #3'
    fm_notes = 0
    key = 0
    reg = -1
    with (dir3 / 'trace.jsonl').open(encoding='utf-8') as tf:
        for line in tf:
            ev = json.loads(line)
            if ev['time_ns'] < 1_800_000_000 or ev['time_ns'] > 7_500_000_000:
                continue
            if ev['op'] == 'ym2612_write':
                if ev['address'] == 0x4000:
                    reg = ev['value']
                elif reg == 0x28 and (ev['value'] & 7) == 0:
                    if (ev['value'] & 0xf0) and not key:
                        fm_notes += 1
                    key = ev['value'] & 0xf0
    assert fm_notes == 6, f'Expected 6 FM lead notes for Milky Well Melody #3, got {fm_notes}'
    print(f'PASS 5/6 - Sound Stone #3 lit icon & Melody #3 audio verified ({fm_notes} FM lead notes).', flush=True)

    # 6. Hot Springs heal + save/reload round-trip + seamless v0.11 save upgrade!
    sp_seed = seed_save(528, 7392, 0, story=BELCH_CLEAR, hp=30, pp=2, location=15,
                        php=20, ppp=5, sflags=SF_JEFF | SF_PASSWORD | SF_FALLS | SF_BELCH,
                        jhp=15, jrk=0, jxp=18000)
    _, sv_sp, st_sp = play('hot_springs', 2600, taps(700, F, BACK), initial=sp_seed)
    assert sv_sp[4] == 126 and st_sp['php'] == 100 and st_sp['jhp'] >= 112 and st_sp['jrk'] >= 8 and (st_sp['sflags'] & SF_SPRINGS), (sv_sp, st_sp)

    pos_r, save_r, st_r = play('leg5_reload', 1800, taps(700, E), slot='campaign')
    assert pos_r[0] == 3 and save_r == save and st_r == st, (pos_r, save_r, st_r)

    # v0.11 save at THREED_TENT_CLEAR with TF_HONEY -> E->F seamlessly transitions to JEFF_CRASH!
    v11_save = seed_save(5408, 9624, 0, story=THREED_TENT_CLEAR, tflags=TF_ALL, sflags=0)
    pos_v11, sv_v11, st_v11 = play('v11_upgrade', 2200, taps(700, E, F), initial=v11_save, entry=9)
    assert pos_v11 == (1, 5960, 8600) and sv_v11[12] == JEFF_CRASH and st_v11['sflags'] == 0, (pos_v11, sv_v11, st_v11)
    print('PASS 6/6 - Hot Springs heal, 256-byte reload round-trip and v0.11 save upgrade verified.', flush=True)


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
