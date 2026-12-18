"""End-to-end verification for v0.13: Dusty Dunes Desert, Gold Mine & Diamond,
Topolla Theater payoff, Fourside Dept. Store blackout & Paula abduction (2-hero
Ness + Jeff combat), Neon Moonside & Evil Mani-Mani, Clumsy Robot with Runaway
Five rescue, and Paula reunion on Monotoli Building 48F.

    python -B port/test_fourside.py GAME NEW_EVIDENCE
"""
import json
from pathlib import Path
from struct import pack, unpack
import subprocess
import sys

from verify import controls, replay, run

UP, DOWN, LEFT, RIGHT = 1, 2, 4, 8
E, F, R, BACK = 64, 128, 256, 512

PF_ALL = 0xff
PE_ALL = 7
TF_ALL = 0x7f
SF_ALL = 0x3f

FF_DIGGER, FF_DIAMOND, FF_TOPOLLA, FF_PAULA_LOST = 1, 2, 4, 8
FF_SPOOK, FF_MOONSIDE, FF_CLUMSY, FF_RESCUED = 16, 32, 64, 128

MILKY_SONG = 51
DESERT_MINE, DESERT_DIAMOND, FOURSIDE_TOPOLLA, DEPT_BLACKOUT = 52, 53, 54, 55
MOONSIDE_ENTER, MONOTOLI_TOWER, MONOTOLI_RESCUE, FOURSIDE_CLEAR = 56, 57, 58, 59


def taps(start, *keys, step=350):
    return [(start + i * step, k) for i, k in enumerate(keys)]


def seed_save(x, y, direction=0, *, story=DESERT_MINE, hp=144, pp=10, goods=8,
              xp=28000, cash=1600, victories=26, location=24,
              pflags=PF_ALL, php=120, ppp=70, pxp=24500, pextra=PE_ALL,
              tflags=TF_ALL, sflags=SF_ALL, jhp=122, jrk=9, jxp=19500, fflags=0):
    block = bytearray(256)
    block[:32] = pack('>16H', 0x5044, x, y, direction, hp, pp, goods, xp,
                      cash, victories, location, 0, story, 0, 1, 1)
    block[0x20] = jhp
    block[0x21] = jrk
    block[0x22] = (jxp >> 8) & 255
    block[0x23] = jxp & 255
    block[0x24] = fflags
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
    jhp, jrk, jxh, jxl, ff = raw[0x20:0x25]
    pf, php, ppp, pxh, pxl, pex, tf, sf = raw[0xe8:0xf0]
    return save, dict(pflags=pf, php=php, ppp=ppp, pxp=(pxh << 8) | pxl,
                      pextra=pex, tflags=tf, sflags=sf, fflags=ff,
                      jhp=jhp, jrk=jrk, jxp=(jxh << 8) | jxl)


def inspect_run(game, out, name, ms, actions, initial, *, entry=31):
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
    return info, save, ram, report


def test(game, out):
    def play(name, ms, actions, *, slot=None, initial=None, entry=31):
        path = (slot or name) + '.bhs'
        keys = controls(*actions)
        mode, x, y, raw, res = run(game, game / 'boothush.exe', out, name, ms, keys,
                                   path, overlay=initial, start_night=entry,
                                   dashboard=False)
        assert res['input_accounting']['delivered'] == len(keys), name
        save, st = read_state(out / path)
        assert raw == (out / path).read_bytes()[-256:][:32]
        return (mode, x, y), save, st

    # 1. Start Fourside.cmd (entry=31): Dusty Dunes -> enter Gold Mine -> defeat
    #    Guardian Digger -> meet George Montague on the desert road -> Diamond!
    leg1 = [
        *taps(700, E, F),                          # Jump to Gold Mine entrance (3664,9648)
        (2000, UP, 600),                           # Enter Gold Mine (3664,9632 -> 8136,6864)
        *taps(3200, E, F),                         # Jump to Guardian Digger (6552,6616)
        *taps(4500, F, BACK),                      # Challenge Guardian Digger -> fight! (386 HP)
        *taps(6000, RIGHT, F),                     # Turn 1 Ness: PSI Rockin
        *taps(6800, RIGHT, F),                     # Turn 1 Paula: PSI Freeze
        *taps(7600, RIGHT, F),                     # Turn 1 Jeff: Bottle Rocket (~360 dmg)
        *taps(8800, RIGHT, F),                     # Turn 2 Ness: PSI Rockin -> WIN!
        *taps(9900, F),                            # Dismiss victory
        *taps(10900, BACK),                        # Dismiss post-battle note
        *taps(11800, E, F),                        # Jump to George Montague (5000,10024)
        *taps(13200, F, BACK),                     # Receive Diamond!
    ]
    pos, save, st = play('leg1_mine_digger_diamond', 14800, leg1, slot='campaign')
    assert pos[0] == 1 and save[12] == FOURSIDE_TOPOLLA, (pos, save, st)
    assert st['fflags'] == (FF_DIGGER | FF_DIAMOND), st
    print('PASS 1/6 - Dusty Dunes Gold Mine, Guardian Digger and George Diamond verified.', flush=True)

    # 2. Topolla Theater: Miss Fake No (keeps unpaid) vs Yes (rips contract -> DEPT_BLACKOUT!)
    fake_seed = seed_save(4464, 4960, 0, story=FOURSIDE_TOPOLLA, location=16,
                          fflags=FF_DIGGER | FF_DIAMOND)
    _, sv_no, st_no = play('miss_fake_no', 3800, taps(700, F, BACK, RIGHT, F, BACK), initial=fake_seed)
    assert sv_no[12] == FOURSIDE_TOPOLLA and not (st_no['fflags'] & FF_TOPOLLA), (sv_no, st_no)

    leg2 = [
        *taps(700, E, F),                          # Jump to Topolla Theater exterior (3008,4608)
        (2000, UP, 700),                           # Enter Topolla Theater (3008,4584 -> 5096,5544)
        *taps(3300, E, F),                         # Jump to Miss Fake office (4464,4960)
        *taps(4600, F, BACK, F, BACK),             # Pay with Diamond -> Runaway Five freed!
    ]
    pos, save, st = play('leg2_topolla_payoff', 6800, leg2, slot='campaign')
    assert pos[0] == 1 and save[12] == DEPT_BLACKOUT, (pos, save, st)
    assert st['fflags'] == (FF_DIGGER | FF_DIAMOND | FF_TOPOLLA), st
    print('PASS 2/6 - Topolla Theater Miss Fake decline/accept Diamond payoff verified.', flush=True)

    # 3. Fourside Dept. Store blackout -> Paula abducted -> Ness + Jeff 2-hero combat
    #    (dual reels 0 & 2 live, Paula absent!) -> defeat Dept. Store Spook!
    leg3 = [
        *taps(700, E, F),                          # Jump to Dept. Store entrance (3608,4296)
        (2000, UP, 600),                           # Enter Dept. Store (3608,4280 -> 5304,6840)
        *taps(3200, E, F),                         # Jump to top-floor office door (4384,6240)
        (4500, LEFT, 600),                         # Cross door -> BLACKOUT! Paula kidnapped!
        *taps(5600, BACK),                         # Dismiss abduction box
        (6300, LEFT, 1200),                        # Walk west -> Dept. Store Spook ambushes!
        *taps(7900, BACK),                         # Skip speech -> Dept. Store Spook (610 HP, Ness+Jeff!)
        *taps(9400, F),                            # Turn 1 Ness: Bash
        *taps(10200, RIGHT, F),                    # Turn 1 Jeff: Bottle Rocket
        *taps(11300, F),                           # Turn 2 Ness: Bash
        *taps(12100, RIGHT, F),                    # Turn 2 Jeff: Bottle Rocket
        *taps(13200, F),                           # Turn 3 Ness: Bash
        *taps(14000, RIGHT, F),                    # Turn 3 Jeff: Bottle Rocket
        *taps(15100, F),                           # Turn 4 Ness: Bash
        *taps(15900, RIGHT, F),                    # Turn 4 Jeff: Bottle Rocket -> WIN!
        *taps(17100, F),                           # Dismiss victory -> Spook dying words
        *taps(18000, BACK),                        # Dismiss Spook post speech
    ]
    pos, save, st = play('leg3_dept_spook', 19200, leg3, slot='campaign')
    assert pos[0] == 1 and save[12] == MOONSIDE_ENTER, (pos, save, st)
    assert st['fflags'] == (FF_DIGGER | FF_DIAMOND | FF_TOPOLLA | FF_PAULA_LOST | FF_SPOOK), st
    print('PASS 3/6 - Dept. Store blackout, Paula abduction & Ness+Jeff Spook boss verified.', flush=True)

    # 4. Jackie's Cafe -> Neon Moonside -> Moonside reverse-speak Healer -> Evil Mani-Mani
    #    (860 HP, Ness+Jeff) -> shatters illusion into broken Mani-Mani warehouse!
    heal_seed = seed_save(7856, 3888, 0, story=MOONSIDE_ENTER, hp=30, pp=2, location=16,
                          jhp=25, jrk=0, fflags=FF_DIGGER | FF_DIAMOND | FF_TOPOLLA | FF_PAULA_LOST | FF_SPOOK)
    _, sv_mh, st_mh = play('moonside_healer', 2600, taps(700, F, BACK), initial=heal_seed)
    assert sv_mh[4] == 144 and sv_mh[5] == 10 and st_mh['jhp'] == 112 and st_mh['jrk'] == 8, (sv_mh, st_mh)

    leg4 = [
        *taps(700, E, F),                          # Jump to Jackie's Cafe exterior (2592,3872)
        (2000, UP, 600),                           # Enter Jackie's Cafe (2592,3856 -> 5432,6600)
        *taps(3200, E, F),                         # Jump behind counter (5456,6616)
        *taps(4500, F, BACK),                      # Check behind counter -> warp to NEON MOONSIDE!
        *taps(5700, BACK),                         # Dismiss "Welcome to Moonside"
        *taps(6500, E, F),                         # Jump to Mani-Mani Statue (7624,4736)
        *taps(7800, F, BACK),                      # Confront Fake Monotoli -> Evil Mani-Mani! (860 HP)
        *taps(9300, F),                            # Turn 1 Ness: Bash
        *taps(10100, RIGHT, F),                    # Turn 1 Jeff: Bottle Rocket
        *taps(11200, DOWN, F),                     # Turn 2 Ness: Snack (rescue rolling HP!)
        *taps(12000, RIGHT, F),                    # Turn 2 Jeff: Bottle Rocket
        *taps(13100, DOWN, F),                     # Turn 3 Ness: Snack
        *taps(13900, RIGHT, F),                    # Turn 3 Jeff: Bottle Rocket
        *taps(15000, F),                           # Turn 4 Ness: Bash
        *taps(15800, RIGHT, F),                    # Turn 4 Jeff: Bottle Rocket
        *taps(16900, F),                           # Turn 5 Ness: Bash (or Jeff Shoot)
        *taps(17700, RIGHT, F),                    # Turn 5 Jeff: Bottle Rocket (5th rocket!)
        *taps(18800, F),                           # Turn 6 Shoot
        *taps(19800, F),                           # Turn 7 Shoot -> WIN!
        *taps(21000, F),                           # Dismiss victory -> wakes in warehouse!
        *taps(22000, BACK),                        # Dismiss broken Mani-Mani note
    ]
    pos, save, st = play('leg4_moonside_mani_mani', 23400, leg4, slot='campaign')
    assert pos == (1, 4768, 5024) and save[12] == MONOTOLI_TOWER, (pos, save, st)
    assert st['fflags'] & FF_MOONSIDE, st
    print('PASS 4/6 - Jackie Cafe, Neon Moonside healer & Evil Mani-Mani illusion break verified.', flush=True)

    # 5. Monotoli Building -> Clumsy Robot (962 HP; Runaway Five unplugs it on Turn 3!)
    #    -> enter Monotoli 48F penthouse -> rescue Paula (3-hero party reunited!).
    leg5 = [
        *taps(700, E, F),                          # Jump to Monotoli Building exterior (3456,4128)
        (2000, UP, 600),                           # Enter Monotoli Lobby (3456,4112 -> 5704,5416)
        *taps(3200, E, F),                         # Jump to Clumsy Robot antechamber (6024,5992)
        *taps(4500, F, BACK),                      # Face Clumsy Robot -> fight! (962 HP)
        *taps(6000, RIGHT, F),                     # Turn 1 Ness: PSI Rockin
        *taps(6800, RIGHT, F),                     # Turn 1 Jeff: Bottle Rocket
        *taps(7900, RIGHT, F),                     # Turn 2 Ness: PSI Rockin
        *taps(8700, RIGHT, F),                     # Turn 2 Jeff: Bottle Rocket
        *taps(9800, F),                            # Turn 3 Ness: Bash
        *taps(10600, RIGHT, F),                    # Turn 3 Jeff: Bottle Rocket -> Runaway Five unplugs -> WIN!
        *taps(11800, F),                           # Dismiss victory -> Runaway Five note
        *taps(12800, BACK),                        # Dismiss note
        *taps(13600, E, F),                        # Jump to 48F double doors (5912,5992)
        (14900, LEFT, 600),                        # Enter Monotoli 48F penthouse (5896,5992 -> 5656,5984)
        *taps(16100, E, F),                        # Jump to captive Paula (5560,6032)
        *taps(17400, F, BACK, BACK),               # Rescue Paula! (3-hero party reunited + Summers hint!)
    ]
    pos, save, st = play('leg5_clumsy_monotoli_paula', 19400, leg5, slot='campaign')
    assert pos[0] == 1 and save[12] == FOURSIDE_CLEAR, (pos, save, st)
    assert st['fflags'] == 0xff, st
    assert save[4] == 144 and st['php'] == 120 and st['jhp'] == 122, (save[4], st)
    print('PASS 5/6 - Clumsy Robot, Runaway Five rescue & Paula 48F reunion verified.', flush=True)

    # 6. Verify Ness+Jeff 2-hero live rolling reels during abduction + reload round-trip
    #    + seamless v0.12 MILKY_SONG save upgrade into Dusty Dunes Desert!
    duet_seed = seed_save(7624, 4736, 0, story=MOONSIDE_ENTER, hp=120, pp=10, location=16,
                          jhp=110, jrk=7, fflags=FF_DIGGER | FF_DIAMOND | FF_TOPOLLA | FF_PAULA_LOST | FF_SPOOK)
    inf_d, _, _, _ = inspect_run(game, out, 'duet_reels', 4200,
                                 [*taps(700, F, BACK), *taps(2200, F), *taps(3000, DOWN, F)],
                                 duet_seed)
    assert inf_d[4] == 4 and inf_d[24] > 0 and inf_d[31] > 0 and inf_d[34] == (FF_DIGGER | FF_DIAMOND | FF_TOPOLLA | FF_PAULA_LOST | FF_SPOOK), inf_d[24:36]

    pos_r, save_r, st_r = play('leg6_reload', 1800, taps(700, E), slot='campaign')
    assert pos_r[0] == 3 and save_r == save and st_r == st, (pos_r, save_r, st_r)

    v12_save = seed_save(674, 5315, 2, story=MILKY_SONG, location=15, fflags=0)
    pos_v12, sv_v12, st_v12 = play('v12_upgrade', 2200, taps(700, E, F), initial=v12_save, entry=30)
    assert pos_v12 == (1, 1280, 10008) and sv_v12[12] == DESERT_MINE and st_v12['fflags'] == 0, (pos_v12, sv_v12, st_v12)
    print('PASS 6/6 - Ness+Jeff dual reels, 256-byte reload round-trip & v0.12 save upgrade verified.', flush=True)


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
