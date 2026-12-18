"""End-to-end verification for MOTHERBOARD 2 v1.0.0: Solo Ness in Magicant &
Flying Man's House, Ness's Nightmare at the Sea of Eden (+40 Max HP awakening &
4-hero reunion), The Cliff That Time Forgot (Dr. Andonuts & Phase Distorter
Mark II), the Giygas Finale (non-Pray deflection + Paula's 4-Prayer Climax),
and the Onett Mom Homecoming + Ending Credits!

    python -B port/test_finale.py GAME NEW_EVIDENCE
"""
import json
from pathlib import Path
from struct import pack, unpack
import subprocess
import sys

from verify import controls, replay, run

UP, DOWN, LEFT, RIGHT = 1, 2, 4, 8
E, F, R, BACK = 64, 128, 256, 512

PF_ALL, PE_ALL, TF_ALL, SF_ALL, FF_ALL, DF_ALL, SCF_ALL, LF_ALL = (
    0xff, 7, 0x7f, 0x3f, 0xff, 0xff, 0x7f, 0x3f
)

FN_FLYING, FN_NIGHTMARE, FN_WARP, FN_GIYGAS, FN_ENDING = 1, 2, 4, 8, 16

LUMINE_CLEAR = 78
MAGICANT_REALM, PAST_PREP, GIYGAS_LAIR, ENDING_HOME, EARTHBOUND_END = 79, 80, 81, 82, 83


def taps(start, *keys, step=350):
    return [(start + i * step, k) for i, k in enumerate(keys)]


def seed_save(x, y, direction=0, *, story=MAGICANT_REALM, hp=144, pp=10, goods=8,
              xp=65000, cash=35000, victories=38, location=0,
              pflags=PF_ALL, php=120, ppp=70, pxp=65000, pextra=PE_ALL,
              tflags=TF_ALL, sflags=SF_ALL, jhp=122, jrk=9, jxp=65000,
              fflags=FF_ALL, dflags=DF_ALL, ohp=128, opp=76, oxp=65000,
              sflags2=SCF_ALL, lflags=LF_ALL, fnflags=0):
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
    block[0x2c] = fnflags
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
    jhp, jrk, jxh, jxl, ff, df, ohp, opp, oxh, oxl, scf, lf, fnf = raw[0x20:0x2d]
    pf, php, ppp, pxh, pxl, pex, tf, sf = raw[0xe8:0xf0]
    return save, dict(pflags=pf, php=php, ppp=ppp, pxp=(pxh << 8) | pxl,
                      pextra=pex, tflags=tf, sflags=sf, fflags=ff, dflags=df,
                      scf=scf, lf=lf, fnf=fnf, jhp=jhp, jrk=jrk, jxp=(jxh << 8) | jxl,
                      ohp=ohp, opp=opp, oxp=(oxh << 8) | oxl)


def inspect_run(game, out, name, ms, actions, initial, *, entry=35):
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
    def play(name, ms, actions, *, slot=None, initial=None, entry=35):
        path = (slot or name) + '.bhs'
        keys = controls(*actions)
        mode, x, y, raw, res = run(game, game / 'boothush.exe', out, name, ms, keys,
                                   path, overlay=initial, start_night=entry,
                                   dashboard=False)
        assert res['input_accounting']['delivered'] == len(keys), name
        save, st = read_state(out / path)
        assert raw == (out / path).read_bytes()[-256:][:32]
        return (mode, x, y), save, st

    # 1. Start Finale.cmd (entry=35): Solo Ness in Magicant -> Flying Man's House
    #    -> Sea of Eden -> conquer Ness's Nightmare (1654 HP) solo -> +40 Max HP
    #    (184 HP!) & 4-hero reunion at Lost Underworld cliff door!
    leg1 = [
        *taps(700, E, F),                          # Jump outside Flying Man's House (5256,4208)
        (2300, UP, 700),                           # Enter Flying Man's House (5256,4184 -> 8112,8144)
        *taps(3800, E, F),                         # Jump to Flying Man (8040,8152)
        *taps(5300, F, BACK),                      # Receive Flying Man's courage -> FN_FLYING!
        *taps(6400, E, F),                         # Jump to Sea of Eden (5544,4280)
        *taps(7900, F, BACK),                      # Challenge Ness's Nightmare (1654 HP, SOLO Ness!)
        *taps(9400, RIGHT, F),                     # Turn 1 Ness: Courage PSI Rockin (action 0->1, ~312)
        *taps(10400, F),                           # Turn 2 Ness: Courage PSI Rockin (stays 1, ~312)
        *taps(11400, LEFT, F),                     # Turn 3 Ness: Courage Bash (1->0, ~255)
        *taps(12400, F),                           # Turn 4 Ness: Courage Bash (stays 0, ~255)
        *taps(13400, DOWN, F),                     # Turn 5 Ness: Snack (0->2, safe HP!)
        *taps(14400, UP, F),                       # Turn 6 Ness: Courage Bash (2->0, ~255)
        *taps(15400, F),                           # Turn 7 Ness: Courage Bash (stays 0, ~255)
        *taps(16400, F),                           # Turn 8 Ness: Courage Bash -> WIN!
        *taps(17900, F),                           # Dismiss victory -> awakens +40 Max HP (184 HP)!
        *taps(19800, BACK),                        # Dismiss awakening banner after fade
    ]
    pos, save, st = play('leg1_magicant_nightmare', 21200, leg1, slot='campaign')
    assert pos == (1, 1976, 2648) and save[12] == PAST_PREP, (pos, save, st)
    assert save[4] == 184 and st['fnf'] == (FN_FLYING | FN_NIGHTMARE), (save[4], st)
    print('PASS 1/5 - Solo Magicant, Flying Man, Ness Nightmare & +40 HP (184 HP) awakening verified.', flush=True)

    # 2. The Cliff That Time Forgot -> Dr. Andonuts -> Phase Distorter Mark II
    #    (No declines, Yes warps to GIYGAS!) -> Paula's 4-Prayer Climax shatters Giygas
    #    -> returns home to Onett (7584, 360)!
    dist_seed = seed_save(6032, 272, 2, story=GIYGAS_LAIR, hp=184, location=23,
                          fnflags=FN_FLYING | FN_NIGHTMARE | FN_WARP)
    _, sv_no, st_no = play('distorter_decline', 3800, taps(700, F, BACK, RIGHT, F, BACK), initial=dist_seed)
    assert sv_no[12] == GIYGAS_LAIR and not (st_no['fnf'] & FN_GIYGAS), (sv_no, st_no)

    leg2 = [
        (700, UP, 700),                            # Enter Cliff That Time Forgot (1976,2624 -> 6056,136)
        *taps(2300, E, F),                         # Jump east of Dr. Andonuts (5800,176)
        *taps(3800, F, BACK),                      # Speak to Dr. Andonuts -> FN_WARP!
        *taps(4900, E, F),                         # Jump west of Phase Distorter Mark II (6032,272)
        *taps(6400, F, BACK, F),                   # Board Phase Distorter -> GIYGAS (9999 HP)!
        *taps(8200, RIGHT, F),                     # Turn 1 Ness: PSI Rockin (deflected: "You can't grasp its form!")
        *taps(9000, DOWN, F),                      # Turn 1 Paula: PRAY #1 ("Mom & Tracy prayed!" 2500 dmg!)
        *taps(9800, DOWN, F),                      # Turn 1 Jeff: Spy ("Spy: Paula! Pray for help!")
        *taps(10600, DOWN, F),                     # Turn 1 Poo: PSI Lifeup (full party heal!)
        *taps(11800, F),                           # Turn 2 Ness: Bash (deflected)
        *taps(12600, DOWN, F),                     # Turn 2 Paula: PRAY #2 ("Runaway Five prayed!" 2500 dmg!)
        *taps(13400, F),                           # Turn 2 Jeff: Shoot (deflected)
        *taps(14200, DOWN, F),                     # Turn 2 Poo: PSI Lifeup
        *taps(15400, F),                           # Turn 3 Ness: Bash (deflected)
        *taps(16200, DOWN, F),                     # Turn 3 Paula: PRAY #3 ("Saturn Valley prayed!" 2500 dmg!)
        *taps(17000, F),                           # Turn 3 Jeff: Shoot (deflected)
        *taps(17800, DOWN, F),                     # Turn 3 Poo: PSI Lifeup
        *taps(19000, F),                           # Turn 4 Ness: Bash (deflected)
        *taps(19800, DOWN, F),                     # Turn 4 Paula: PRAY #4 ("YOUR PRAYER HIT GIYGAS!" -> WIN!!)
        *taps(21300, F),                           # Dismiss final victory -> returns home to Onett!
        *taps(23200, BACK),                        # Dismiss homecoming banner after fade
    ]
    pos, save, st = play('leg2_cliff_distorter_giygas', 24600, leg2, slot='campaign')
    assert pos == (1, 7584, 360) and save[12] == ENDING_HOME, (pos, save, st)
    assert st['fnf'] == (FN_FLYING | FN_NIGHTMARE | FN_WARP | FN_GIYGAS), st
    print('PASS 2/5 - Cliff That Time Forgot, Phase Distorter & Giygas 4-Prayer Climax verified.', flush=True)

    # 3. Verify Giygas live telemetry: non-Pray attacks keep giygas_prayers == 0,
    #    then Paula's Pray increments INFO(41) == 1 with all 4 rolling reels live!
    inf_np, _, _, _ = inspect_run(game, out, 'giygas_deflect', 3600,
                                  [*taps(700, F, BACK, F), *taps(2500, RIGHT, F)],
                                  dist_seed)
    assert inf_np[4] == 4 and inf_np[41] == 0, ('Non-Pray must keep giygas_prayers=0', inf_np[4], inf_np[41])

    inf_p1, _, _, _ = inspect_run(game, out, 'giygas_pray1', 4400,
                                  [*taps(700, F, BACK, F), *taps(2500, F), *taps(3300, DOWN, F)],
                                  dist_seed)
    assert inf_p1[4] == 4 and inf_p1[41] == 1, ('Paula Pray #1 must set INFO(41)=1', inf_p1[4], inf_p1[41])
    assert inf_p1[24] > 0 and inf_p1[26] > 0 and inf_p1[31] > 0 and inf_p1[35] > 0, inf_p1[24:36]
    print('PASS 3/5 - Giygas attack deflection & Paula Pray live telemetry verified.', flush=True)

    # 4. Onett Homecoming -> Mom greeting -> MOTHERBOARD 2 v1.0.0 Ending & Credits!
    leg4 = [
        *taps(700, F),                             # Talk to Mom downstairs -> homecoming speech
        *taps(1700, BACK),                         # Trigger MOTHERBOARD 2 v1.0.0 Ending & Credits!
        *taps(3200, BACK),                         # Finish reading Credits ("THE END ... ?")
    ]
    pos, save, st = play('leg4_homecoming_ending', 4500, leg4, slot='campaign')
    assert pos == (1, 7584, 360) and save[12] == EARTHBOUND_END, (pos, save, st)
    assert st['fnf'] == (FN_FLYING | FN_NIGHTMARE | FN_WARP | FN_GIYGAS | FN_ENDING), st
    print('PASS 4/5 - Onett Mom Homecoming & MOTHERBOARD 2 v1.0.0 Ending Credits verified.', flush=True)

    # 5. 256-byte save reload round-trip + seamless v0.16 LUMINE_CLEAR save upgrade!
    pos_r, save_r, st_r = play('leg5_reload', 1800, taps(700, E), slot='campaign')
    assert pos_r[0] == 3 and save_r == save and st_r == st, (pos_r, save_r, st_r)

    v16_save = seed_save(6303, 9905, 6, story=LUMINE_CLEAR, hp=144, location=23, fnflags=0)
    pos_v16, sv_v16, st_v16 = play('v16_upgrade', 2200, taps(700, E, F), initial=v16_save, entry=34)
    assert pos_v16 == (1, 6016, 4536) and sv_v16[12] == MAGICANT_REALM and st_v16['fnf'] == 0, (pos_v16, sv_v16, st_v16)
    print('PASS 5/5 - 256-byte reload round-trip & v0.16 LUMINE_CLEAR upgrade into Magicant verified.', flush=True)


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
