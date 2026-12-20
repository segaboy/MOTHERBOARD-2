"""End-to-end verification for v0.11: Lilliput Steps Sanctuary #2,
Chaos Theater & Runaway Five Tour Bus, Ghost Tunnel and Threed / Boogey Tent.

    python -B port/test_threed.py GAME NEW_EVIDENCE

Covers:
  - Lilliput-Steps.cmd launcher (entry=9), Lilliput Steps Cave entry,
    Mondo Mole Sanctuary gate block + PSI Freeze boss fight, Lilliput Steps
    Sanctuary #2 melody recording and full party heal
  - Sound Stone #2 playback screen (both glowing Sanctuary icons + live
    YM2612 FM & HuC6280 wavetable Melody #2 audio verification)
  - Chaos Theater backstage Lucky/Gorgeous, Mr. Poochyfud $10,000 Wad
    payoff (both No and Yes branches)
  - Runaway Five Tour Bus outside Chaos Theater (No and Yes branches),
    animated Ghost Tunnel bus ride cutscene and Threed arrival
  - Threed Sunset Hotel ($60 short-funds rejection and paid full party heal)
  - Haunted Boogey Tent boss fight in southern Threed, Jar of Fly Honey
    from the trash can, save/reload round-trip and v0.10 PAULA_HOME upgrade.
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
TF_MONDO, TF_MELODY2, TF_LUCKY, TF_PAID = 1, 2, 4, 8
TF_THREED, TF_TENT, TF_HONEY, TF_HOTEL = 16, 32, 64, 128

PAULA_HOME = 38
LILLIPUT_CAVE, MONDO_CLEAR, CHAOS_DEBT = 39, 40, 41
BUS_READY, THREED_TOWN, THREED_TENT_CLEAR = 42, 43, 44


def taps(start, *keys, step=350):
    return [(start + i * step, k) for i, k in enumerate(keys)]


def seed_save(x, y, direction=0, *, story=LILLIPUT_CAVE, hp=102, pp=10, goods=8,
              xp=6200, cash=10450, victories=20, location=13,
              pflags=PF_ALL, php=70, ppp=40, pxp=2400, pextra=PE_ALL, tflags=0):
    block = bytearray(256)
    block[:32] = pack('>16H', 0x5044, x, y, direction, hp, pp, goods, xp,
                      cash, victories, location, 0, story, 0, 1, 1)
    block[0xe6] = 0
    block[0xe7] = 0xff
    block[0xe8] = pflags
    block[0xe9] = php
    block[0xea] = ppp
    block[0xeb] = (pxp >> 8) & 255
    block[0xec] = pxp & 255
    block[0xed] = pextra
    block[0xee] = tflags
    return block.hex()


def read_state(bhs_path):
    raw = bhs_path.read_bytes()[-256:]
    save = unpack('>16H', raw[:32])
    pf, php, ppp, pxh, pxl, pex, tf = raw[0xe8:0xef]
    return save, dict(pflags=pf, php=php, ppp=ppp, pxp=(pxh << 8) | pxl,
                      pextra=pex, tflags=tf)


def inspect_run(game, out, name, ms, actions, initial, *, entry=9, video=0):
    folder = out / name
    folder.mkdir(parents=True, exist_ok=False)
    events = controls(*actions)
    replay(folder / 'in.json', events)
    cmd = [game / 'boothush.exe', '--machine', 'custom', '--strict-full',
           '--board', game / 'Phase-Distorter.bhm', '--images', game / 'images.json',
           '--ticks', str(max(500000000, ms * 12500)), '--timeout-ms', '120000',
           '--until-us', str(ms * 1000), '--coalesce-polls',
           '--input', folder / 'in.json', '--evidence', folder / 'run',
           '--inspect-bank', 'genesis.work_ram_64k:0:32',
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
    def play(name, ms, actions, *, slot=None, initial=None, entry=9, video=0):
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

    # An early visit before rescuing Paula cannot start the Mondo Mole
    # fight, award a melody or jump seven story stages via the check key.
    from test_paula import seed_save as paula_save, HAPPY_VILLAGE
    for name, x, y, facing in [('early_mondo', 3984, 1144, 0),
                               ('early_sanctuary', 3096, 8168, 4)]:
        early = paula_save(x, y, facing, story=HAPPY_VILLAGE, pflags=7)
        pos, sv, st = play(name, 2200, taps(700, F, BACK), initial=early)
        assert pos[0] == 1 and sv[12] == HAPPY_VILLAGE and not st['tflags'], (pos, sv, st)

    # Collecting the wad before entering the cave must not skip the
    # sanctuary and silently debit $10,000.
    early = seed_save(7584, 7648, story=PAULA_HOME, tflags=TF_LUCKY)
    _, sv, st = play('early_payoff', 3400, taps(700, F, BACK, F, BACK, BACK), initial=early)
    assert sv[12] == PAULA_HOME and sv[8] == 10450 and st['tflags'] == TF_LUCKY, (sv, st)

    # A return bus trip and an unrelated Twoson door must not trigger
    # Jeff's arrival in Threed. That event belongs at the Sky Runner.
    back = seed_save(2224, 6552, story=THREED_TENT_CLEAR, tflags=0x7f)
    pos, sv, _ = play('unrelated_door', 1900, [(700, UP, 500)], initial=back)
    assert pos[1] == 7656 and sv[12] == THREED_TENT_CLEAR, (pos, sv)

    # 1. Start Lilliput-Steps.cmd (entry=9): walk right into Lilliput Steps Cave,
    #    jump to Mondo Mole, walk UP into Sanctuary door (verifying Mondo Mole
    #    blocks it!), defeat Mondo Mole with Ness PSI Rockin + Paula PSI Freeze,
    #    then enter Lilliput Steps Sanctuary #2 and record Melody #2!
    leg1 = [
        (700, RIGHT, 900),                         # Enter Lilliput Steps Cave (4208,7712 -> 3128,1672)
        *taps(2300, E, F),                         # Jump to Mondo Mole (3984, 1144)
        (3600, UP, 700),                           # Attempt Sanctuary door -> Mondo Mole blocks!
        *taps(4600, BACK),                         # Skip Mondo Mole challenge -> fight!
        *taps(6000, RIGHT, F),                     # Turn 1 Ness: PSI Rockin
        *taps(6900, RIGHT, F),                     # Turn 1 Paula: PSI Freeze! (weakness bonus!)
        *taps(7900, RIGHT, F),                     # Turn 2 Ness: PSI Rockin
        *taps(8800, RIGHT, F),                     # Turn 2 Paula: PSI Freeze!
        *taps(9800, F),                            # Turn 3 Ness: Bash
        *taps(10700, RIGHT, F),                    # Turn 3 Paula: PSI Freeze -> WIN!
        *taps(11700, F),                           # Dismiss victory -> back in cave!
        (13200, UP, 900),                          # Enter Lilliput Steps Sanctuary #2 (3984,1104 -> 3096,8104)
        (14800, DOWN, 1600),                       # Step onto Lilliput Steps clearing -> Melody #2!
        *taps(17000, BACK),                        # Dismiss Sanctuary #2 dialogue
    ]
    pos, save, st = play('leg1_lilliput_mondo_melody2', 18600, leg1, slot='campaign')
    assert pos[0] == 1 and save[12] == CHAOS_DEBT, (pos, save, st)
    assert st['tflags'] == (TF_MONDO | TF_MELODY2), st
    assert save[7] >= 6200 + 5791 and st['pxp'] >= 2400 + 5791, ('both gain Mondo Mole EXP', save, st)
    print('PASS 1/6 - Lilliput Cave, Mondo Mole PSI Freeze boss and Sanctuary #2 recorded.', flush=True)

    # 2. Verify Sound Stone #2 playback screen (both glowing icons + real Melody #2
    #    YM2612 FM + HuC6280 wavetable audio, distinct from Giant Step Melody #1!).
    s1_seed = seed_save(3096, 8168, 4, story=MONDO_CLEAR, tflags=TF_MONDO)
    s2_seed = seed_save(3096, 8168, 4, story=CHAOS_DEBT, tflags=TF_MONDO | TF_MELODY2)
    open_stone1 = taps(700, E, UP, F, LEFT, step=350)    # Keepsakes -> Left (Melody #1, icon 1 unlit)
    open_stone2 = taps(700, E, UP, F, RIGHT, step=350)   # Keepsakes -> Right (Melody #2, icon 1 lit!)
    info1, _, _, _, dir1 = inspect_run(game, out, 'stone_melody1', 3500, open_stone1, s1_seed, video=4)
    info2, _, _, _, dir2 = inspect_run(game, out, 'stone_melody2', 8500, open_stone2, s2_seed, video=4)
    assert info1[29] == 0 and info2[29] == 1, ('active_melody mismatch', info1[29], info2[29])

    # Compare the Sound Stone frames: icon #2 (Lilliput Steps) must glow differently when TF_MELODY2 is set!
    def mid_frame(rdir):
        samples = json.loads((rdir / 'run_manifest.json').read_bytes())['video']['samples']
        s = min(samples, key=lambda x: abs(x['requested_ns'] - 2_800_000_000))
        with Image.open(rdir / 'frames' / s['file']) as im:
            return np.asarray(im)
    f1, f2 = mid_frame(dir1), mid_frame(dir2)
    assert not np.array_equal(f1, f2), 'Sound Stone #2 screen must visually light up icon #2'

    # Verify authentic Melody #2 audio stems (YM2612 lead + HuC6280 echo/breath) are non-silent and unclipped,
    # and count YM2612 key-on events during Melody #2 playback in trace.jsonl.
    for stem in ('stem_genesis_fm_ym2612', 'stem_pce_psg_huc6280'):
        with wave.open(str(dir2 / (stem + '.wav')), 'rb') as wf:
            pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype='<i2')
            assert pcm.any(), f'{stem} was silent during Melody #2'
    fm_notes = 0
    key = 0
    reg = -1
    with (dir2 / 'trace.jsonl').open(encoding='utf-8') as tf:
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
    assert fm_notes == 4, f'Expected 4 FM lead notes for Lilliput Steps Melody #2, got {fm_notes}'
    print(f'PASS 2/6 - Sound Stone #2 lit icon & Melody #2 audio verified ({fm_notes} FM lead notes).', flush=True)

    # 3. Chaos Theater backstage (Lucky & Gorgeous) + Mr. Poochyfud $10,000 Wad payoff
    #    (test BOTH declining with No and accepting with Yes!).
    leg2 = [
        *taps(700, E, F),                          # Jump outside Chaos Theater (2224,6552)
        (1900, UP, 500),                           # Enter Chaos Theater lobby (2224,6528 -> 7656,7400)
        *taps(3000, E, F),                         # Jump backstage to Lucky (8080,7528)
        *taps(4300, F, BACK),                      # Talk to Lucky (sets TF_LUCKY!)
        *taps(5300, E, F),                         # Jump to Manager office Poochyfud (7584,7648)
        *taps(6600, F, BACK, RIGHT, F),            # Talk to Poochyfud -> answer No! (stays unpaid)
        *taps(8400, F, BACK, F, BACK, BACK),       # Talk to Poochyfud -> answer Yes! ($10,000 paid!)
    ]
    # Also separately check the No branch leaves TF_PAID clear!
    poochy_no_seed = seed_save(7584, 7648, 0, story=CHAOS_DEBT, cash=10450, tflags=TF_MONDO | TF_MELODY2 | TF_LUCKY)
    _, sv_no, st_no = play('poochy_decline', 3600, taps(700, F, BACK, RIGHT, F), initial=poochy_no_seed)
    assert not (st_no['tflags'] & TF_PAID) and sv_no[8] == 10450, (sv_no, st_no)

    pos, save, st = play('leg2_chaos_theater_payoff', 11000, leg2, slot='campaign')
    assert pos[0] == 1 and save[12] == BUS_READY, (pos, save, st)
    assert st['tflags'] == (TF_MONDO | TF_MELODY2 | TF_LUCKY | TF_PAID), st
    assert save[8] < 5000, ('expected $10,000 Wad deducted', save[8])
    print('PASS 3/6 - Chaos Theater Lucky, Poochyfud decline/accept and $10,000 payoff verified.', flush=True)

    # 4. Runaway Five Tour Bus outside Chaos Theater: test No branch, then Yes ->
    #    animated Ghost Tunnel bus ride cutscene -> Threed Town Center arrival!
    bus_no_seed = seed_save(2224, 6600, 0, story=BUS_READY, cash=450,
                            tflags=TF_MONDO | TF_MELODY2 | TF_LUCKY | TF_PAID)
    pos_bn, sv_bn, st_bn = play('bus_decline', 3600, taps(700, F, BACK, RIGHT, F, BACK), initial=bus_no_seed)
    assert sv_bn[12] == BUS_READY and not (st_bn['tflags'] & TF_THREED) and pos_bn[1] == 2224, (pos_bn, sv_bn, st_bn)

    leg3 = [
        *taps(700, E, F),                          # Jump outside Chaos Theater by Tour Bus (2224,6600)
        *taps(2000, F, BACK, F, BACK),             # Talk to Lucky -> Yes -> board bus -> Ghost Tunnel!
    ]
    pos, save, st = play('leg3_bus_ride_threed', 8000, leg3, slot='campaign', video=8)
    assert pos == (1, 5536, 9008) and save[12] == THREED_TOWN and save[10] == 14, (pos, save, st)
    assert st['tflags'] == (TF_MONDO | TF_MELODY2 | TF_LUCKY | TF_PAID | TF_THREED), st
    # Confirm frames animated during Ghost Tunnel cutscene (around t=4.2s vs 5.2s)
    rdir = out / 'leg3_bus_ride_threed/run'
    samples = json.loads((rdir / 'run_manifest.json').read_bytes())['video']['samples']
    fa = min(samples, key=lambda x: abs(x['requested_ns'] - 4_200_000_000))
    fb = min(samples, key=lambda x: abs(x['requested_ns'] - 5_000_000_000))
    with Image.open(rdir / 'frames' / fa['file']) as ia, Image.open(rdir / 'frames' / fb['file']) as ib:
        assert ia.tobytes() != ib.tobytes(), 'Ghost Tunnel bus ride must scroll smoothly'
    print('PASS 4/6 - Runaway Five Tour Bus, Ghost Tunnel cutscene and Threed arrival verified.', flush=True)

    # 5. Threed Sunset Hotel ($60): verify short-funds rejection and paid full party heal!
    base_threed = TF_MONDO | TF_MELODY2 | TF_LUCKY | TF_PAID | TF_THREED
    h_short = seed_save(6744, 9304, 0, story=THREED_TOWN, hp=20, pp=2, cash=30, location=14,
                        php=15, ppp=4, tflags=base_threed)
    _, sv_hs, st_hs = play('hotel_short', 3600, taps(700, F, BACK, F, BACK), initial=h_short)
    assert sv_hs[8] == 30 and sv_hs[4] == 20 and not (st_hs['tflags'] & TF_HOTEL), (sv_hs, st_hs)

    h_ok = seed_save(6744, 9304, 0, story=THREED_TOWN, hp=20, pp=2, cash=200, location=14,
                     php=15, ppp=4, tflags=base_threed)
    _, sv_ho, st_ho = play('hotel_paid', 4500, taps(700, F, BACK, F, BACK, BACK), initial=h_ok)
    assert sv_ho[8] == 140 and sv_ho[4] >= 102 and sv_ho[5] == 10, (sv_ho, st_ho)
    assert st_ho['php'] >= 70 and st_ho['ppp'] >= 40 and (st_ho['tflags'] & TF_HOTEL), st_ho
    print('PASS 5/6 - Threed Sunset Hotel short-funds check and $60 full party heal verified.', flush=True)

    # 6. Haunted Boogey Tent boss fight in southern Threed, Jar of Fly Honey,
    #    save/reload round-trip and seamless v0.10 PAULA_HOME save upgrade!
    leg4 = [
        *taps(700, E, F),                          # Jump to southern Threed Boogey Tent (5408,9680)
        *taps(2000, F, BACK),                      # Face Boogey Tent -> "Gaaoooorrgg!!!" -> fight!
        *taps(3400, RIGHT, F),                     # Turn 1 Ness: PSI Rockin
        *taps(4300, RIGHT, F),                     # Turn 1 Paula: PSI Freeze
        *taps(5300, RIGHT, F),                     # Turn 2 Ness: PSI Rockin
        *taps(6200, RIGHT, F),                     # Turn 2 Paula: PSI Freeze
        *taps(7200, F),                            # Turn 3 Ness: Bash
        *taps(8100, RIGHT, F),                     # Turn 3 Paula: PSI Freeze
        *taps(9100, F),                            # Turn 4 Ness: Bash
        *taps(10000, RIGHT, F),                    # Turn 4 Paula: PSI Freeze -> WIN!
        *taps(11200, F),                           # Dismiss victory!
        *taps(12800, E, F),                        # Jump to Trash Can (5408,9624)
        *taps(14200, F, BACK),                     # Dig out Jar of Fly Honey!
    ]
    pos, save, st = play('leg4_boogey_tent_honey', 15800, leg4, slot='campaign')
    assert pos[0] == 1 and save[12] == THREED_TENT_CLEAR, (pos, save, st)
    assert st['tflags'] == (base_threed | TF_TENT | TF_HONEY), st

    # Save/reload round-trip on campaign.bhs
    pos_r, save_r, st_r = play('leg5_reload', 1800, taps(700, E), slot='campaign')
    assert pos_r[0] == 3 and save_r == save and st_r == st, (pos_r, save_r, st_r)

    # Seamless v0.10 PAULA_HOME save upgrade: at (3752, 8144) with PF_WAD, E->F
    # transitions directly to LILLIPUT_CAVE (story=39) outside Lilliput Cave!
    v10_save = seed_save(3752, 8144, 4, story=PAULA_HOME, pflags=PF_ALL, tflags=0)
    pos_v10, sv_v10, st_v10 = play('v10_upgrade', 2200, taps(700, E, F), initial=v10_save, entry=8)
    assert pos_v10 == (1, 4184, 7712) and sv_v10[12] == LILLIPUT_CAVE and st_v10['tflags'] == 0, (pos_v10, sv_v10, st_v10)
    print('PASS 6/6 - Boogey Tent boss, Jar of Fly Honey, reload round-trip and v0.10 upgrade verified.', flush=True)


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
