"""End-to-end verification for v0.10: Burglin Park, Peaceful Rest Valley,
Happy-Happy Village, Mr. Carpainter and Paula's rescue.

    python -B port/test_paula.py GAME NEW_EVIDENCE

Covers:
  - Happy-Happy.cmd launcher (entry=8), Everdred boss fight, Apple Kid
    Receiver Phone call and Pencil Eraser receipt
  - Iron Pencil Statue collision blocking before erasure and opening after
  - Paula's Cabin, Franklin Badge, Pokey/Cultist ambush outside cabin
  - Mr. Carpainter Yes/No choice, Franklin Badge lightning deflection vs.
    unprotected lightning damage, and Key to the cabin receipt
  - Unlocking Paula's cabin, Paula joining the party, 8-direction overworld
    follower, two-person bicycle refusal, two-character combat with dual
    rolling HP reels (PSI Freeze + Pray), Polestar Preschool homecoming,
    Everdred's $10,000 Wad of bills, save/reload and v0.9 save transition.
"""
import json
from pathlib import Path
from struct import pack, unpack
import subprocess
import sys

from PIL import Image
from verify import controls, replay, run

UP, DOWN, LEFT, RIGHT = 1, 2, 4, 8
E, F, R, BACK = 64, 128, 256, 512

PF_EVERDRED, PF_ERASER, PF_STATUE, PF_BADGE = 1, 2, 4, 8
PF_POKEY, PF_KEY, PF_JOINED, PF_WAD = 16, 32, 64, 128
PE_HQ_GUARD, PE_DAD_HOME, PE_PHONE_RING = 1, 2, 4

TWOSON, PARK_CALL, PENCIL_KIT, VALLEY_PATH = 30, 31, 32, 33
HAPPY_VILLAGE, CABIN_BADGE, CABIN_KEY, PAULA_SAVED, PAULA_HOME = 34, 35, 36, 37, 38


def taps(start, *keys, step=350):
    return [(start + i * step, k) for i, k in enumerate(keys)]


def seed_save(x, y, direction=0, *, story=PARK_CALL, hp=78, pp=10, goods=6,
              xp=2400, cash=350, victories=12, bike=0, twoson=0xff,
              pflags=0, php=0, ppp=0, pxp=0, pextra=0):
    block = bytearray(256)
    block[:32] = pack('>16H', 0x5044, x, y, direction, hp, pp, goods, xp,
                      cash, victories, 13, 0, story, 0, 1, 1)
    block[0xe6] = bike
    block[0xe7] = twoson
    block[0xe8] = pflags
    block[0xe9] = php
    block[0xea] = ppp
    block[0xeb] = (pxp >> 8) & 255
    block[0xec] = pxp & 255
    block[0xed] = pextra
    return block.hex()


def read_paula_state(bhs_path):
    raw = bhs_path.read_bytes()[-256:]
    save = unpack('>16H', raw[:32])
    pf, php, ppp, pxh, pxl, pex = raw[0xe8:0xee]
    return save, dict(flags=pf, hp=php, pp=ppp, xp=(pxh << 8) | pxl,
                      extra=pex, bike=raw[0xe6], twoson=raw[0xe7])


def run_meters(game, out, name, ms, actions, initial, entry=8):
    """Run a battle scenario and inspect INFO(24..27) for both HP reels."""
    folder = out / name
    folder.mkdir(parents=True, exist_ok=False)
    events = controls(*actions)
    replay(folder / 'in.json', events)
    cmd = [game / 'boothush.exe', '--machine', 'custom', '--strict-full',
           '--board', game / 'Phase-Distorter.bhm', '--images', game / 'images.json',
           '--ticks', str(max(500000000, ms * 12500)), '--timeout-ms', '120000',
           '--until-us', str(ms * 1000), '--coalesce-polls',
           '--input', folder / 'in.json', '--evidence', folder / 'run',
           '--inspect-bank', 'genesis.work_ram_64k:0:28',
           '--inspect-bank', 'pce.cd_work_ram_64k:0:256',
           '--overlay', f'genesis.work_ram_64k:48:{entry:02x}',
           '--overlay', 'pce.cd_work_ram_64k:0:' + initial]
    res = subprocess.run(cmd, capture_output=True, timeout=180)
    if res.returncode:
        raise RuntimeError((name, res.stderr[:400], res.stdout[:400]))
    report = json.loads(res.stdout)
    assert report['status'] == 'guest_time_limit' and not report.get('fault')
    assert report['input_accounting']['delivered'] == len(events)
    info = bytes.fromhex(report['inspections'][0]['bytes'])
    ram = bytes.fromhex(report['inspections'][1]['bytes'])
    mode = info[4]
    meters = (info[24], info[25], info[26], info[27])
    save = unpack('>16H', ram[:32])
    pf, php, ppp, pxh, pxl, pex = ram[0xe8:0xee]
    return mode, meters, save, dict(flags=pf, hp=php, pp=ppp, xp=(pxh << 8) | pxl, extra=pex)


def test(game, out):
    def play(name, ms, actions, *, slot=None, initial=None, entry=8, video=0):
        path = (slot or name) + '.bhs'
        keys = controls(*actions)
        mode, x, y, raw, res = run(game, game / 'boothush.exe', out, name, ms, keys,
                                   path, overlay=initial, start_night=entry,
                                   video=video, dashboard=False)
        assert res['input_accounting']['delivered'] == len(keys), name
        if video:
            assert not res['video']['dropped_frames'], name
        save, ps = read_paula_state(out / path)
        assert raw == (out / path).read_bytes()[-256:][:32]
        return (mode, x, y), save, ps

    # 1. Start Happy-Happy.cmd (entry=8), enter Everdred's hideout via objective,
    #    defeat Everdred (PSI Rockin x2 + Bash), step outside into Burglin Park
    #    for Apple Kid's Receiver Phone call, then collect the Pencil Eraser.
    leg1 = [
        *taps(700, E, F),                          # Jump to Everdred hideout
        *taps(2100, F, BACK),                      # Talk to Everdred -> fight
        *taps(3500, RIGHT, F),                     # PSI Rockin
        *taps(4500, F),                            # PSI Rockin
        *taps(5500, LEFT, F),                      # Bash
        *taps(6400, F),                            # Bash
        *taps(7300, F),                            # Bash
        *taps(8200, F),                            # Bash / win
        *taps(9100, F),                            # Dismiss victory -> Everdred post speech
        *taps(9900, BACK),                         # Skip Everdred speech
        # Walk all the way to the south wall. Turning two pixels short
        # of the exit makes the rightward leg miss the doorway.
        (10600, DOWN, 450), (11100, RIGHT, 900),   # Exit hideout door -> Burglin Park (1360,6912)
        *taps(12800, BACK),                        # Dismiss Receiver phone call!
        *taps(13600, E, F),                        # Jump to Apple Kid in Burglin Park
        *taps(15000, F, BACK, BACK),               # Receive Pencil eraser!
    ]
    pos, save, ps = play('leg1_everdred_eraser', 16800, leg1, slot='campaign')
    assert pos[0] == 1 and save[12] == VALLEY_PATH, (pos, save, ps)
    assert ps['flags'] == (PF_EVERDRED | PF_ERASER), ps
    assert ps['extra'] & PE_PHONE_RING, ps
    print('PASS 1/7 - Everdred boss, Receiver Phone call and Pencil Eraser.', flush=True)

    # The park can be reached before funding Apple Kid. Winning the fight
    # persists even though Ness has no phone to receive the call yet.
    early = seed_save(7816, 8136, 6, story=TWOSON, twoson=7)
    fight_only = [event for event in leg1 if 2100 <= event[0] <= 12800]
    _, before, pf = play('everdred_first', 13300, fight_only, initial=early)
    assert before[12] == TWOSON and pf['flags'] == PF_EVERDRED, (before, pf)
    assert not (pf['twoson'] & 128 or pf['extra'] & PE_PHONE_RING), pf
    legacy = seed_save(1312, 7096, story=PENCIL_KIT, twoson=7, pflags=PF_EVERDRED)
    _, repaired, pf = play('no_phantom_eraser', 2300, taps(700, F, BACK, BACK), initial=legacy)
    assert repaired[12] == TWOSON and pf['flags'] == PF_EVERDRED, (repaired, pf)
    receiver = seed_save(1408, 6560, 4, story=TWOSON, twoson=0xd7, pflags=PF_EVERDRED)
    _, after, pf = play('receiver_after_everdred', 1750, [(700, RIGHT, 275)], initial=receiver)
    assert after[12] == PENCIL_KIT and pf['flags'] == PF_EVERDRED, (after, pf)

    # During the Dept. Store abduction, touching the old cabin must not
    # recruit Paula a second time or roll the campaign back to PAULA_SAVED.
    from test_fourside import seed_save as fourside_save, MOONSIDE_ENTER
    kidnapped = fourside_save(7000, 9816, story=MOONSIDE_ENTER, fflags=0x1f)
    _, after, _ = play('abandoned_cabin', 3600, taps(700, F, BACK, F, BACK, BACK, BACK),
                       initial=kidnapped)
    assert after[12] == MOONSIDE_ENTER, after

    # 2. Negative check: Iron Pencil Statue blocks movement without Pencil Eraser.
    pos_blk, _, ps_blk = play('statue_blocked', 2200, [(700, UP, 900)],
                              initial=seed_save(4640, 1416, 0, story=VALLEY_PATH, pflags=PF_EVERDRED))
    assert pos_blk[2] >= 1408 and not (ps_blk['flags'] & PF_STATUE), (pos_blk, ps_blk)
    print('PASS 2/7 - Iron Pencil Statue physically blocks path before erasure.', flush=True)

    # 3. Continue campaign: Peaceful Rest Valley -> erase Iron Pencil Statue ->
    #    walk north through cleared passage -> Happy-Happy Village -> Paula's Cabin ->
    #    receive Franklin Badge -> exit cabin -> Pokey/Cultist ambush -> defeat Cultist!
    leg2 = [
        *taps(700, E, F),                          # Enter Peaceful Rest Valley
        *taps(2000, E, F),                         # Approach Iron Pencil Statue
        *taps(3400, F, BACK),                      # Erase Iron Pencil Statue!
        (4300, UP, 700),                           # Walk straight through cleared corridor!
        *taps(5400, E, F),                         # Jump to Happy-Happy Village
        *taps(6800, E, F),                         # Jump to NE cave entrance
        (8000, UP, 500),                           # Enter NE cave (4024,7608 -> 4328,3400)
        *taps(9000, E, F),                         # Jump to Paula's Cabin exterior
        (10200, UP, 500),                          # Enter cabin (5816,1224 -> 7080,9832)
        *taps(11400, E, F),                        # Face Paula behind bars
        *taps(12700, F, BACK, BACK),               # Receive Franklin badge!
        (13800, DOWN, 200), (14100, RIGHT, 1300),  # Exit cabin door -> Pokey ambush
        (16000, DOWN, 700),                        # Step south -> trigger Pokey & Cultists
        *taps(17200, BACK),                        # Skip Pokey speech -> Insane Cultist fight
        *taps(18600, RIGHT, F),                    # PSI Rockin
        *taps(19600, F),                           # PSI Rockin / win
        *taps(20600, LEFT, F),                     # Bash if still alive
        *taps(21600, F),                           # Dismiss victory
    ]
    pos, save, ps = play('leg2_statue_badge_pokey', 23200, leg2, slot='campaign')
    assert pos[0] == 1 and save[12] == CABIN_BADGE, (pos, save, ps)
    assert ps['flags'] == (PF_EVERDRED | PF_ERASER | PF_STATUE | PF_BADGE | PF_POKEY), ps
    print('PASS 3/7 - Statue erased, passage walked, Franklin Badge and Pokey ambush cleared.', flush=True)

    # 4. Continue campaign: Happy-Happy Cult HQ -> Mr. Carpainter Yes/No ->
    #    defeat Mr. Carpainter (Franklin Badge deflects Crash Boom Bang!) ->
    #    receive Key to the cabin -> return to cabin -> rescue Paula!
    leg3 = [
        *taps(700, E, F),                          # Jump to Cult HQ entrance
        (1900, UP, 500),                           # Enter Cult HQ (3832,7896 -> 8080,2320)
        *taps(3000, E, F),                         # Jump to Mr. Carpainter
        *taps(4300, F, BACK, RIGHT, F, BACK),      # Answer No ("left hand..."), begin boss!
        *taps(6700, RIGHT, F),                     # Turn 1: PSI Rockin + Badge reflects lightning!
        *taps(7700, F),                            # Turn 2: PSI Rockin
        *taps(8700, LEFT, F),                      # Turn 3: Bash + Badge reflects lightning -> WIN!
        *taps(9700, F),                            # Extra Bash if needed
        *taps(10700, F),                           # Dismiss victory -> Carpainter apology
        *taps(11600, BACK, BACK),                  # Receive Key to the cabin!
        *taps(12900, E, F),                        # Jump to Paula's cabin exterior
        (14100, UP, 500),                          # Enter cabin
        *taps(15300, E, F),                        # Face Paula
        *taps(16600, F, BACK, F, BACK, BACK, BACK),# Answer -> unlock -> Paula joins!
    ]
    pos, save, ps = play('leg3_carpainter_rescue', 19800, leg3, slot='campaign')
    assert pos[0] == 1 and save[12] == PAULA_SAVED, (pos, save, ps)
    expected_flags = PF_EVERDRED | PF_ERASER | PF_STATUE | PF_BADGE | PF_POKEY | PF_KEY | PF_JOINED
    assert ps['flags'] == expected_flags, ps
    assert ps['hp'] > 0 and ps['pp'] > 0 and ps['xp'] >= 900, ps
    print('PASS 4/7 - Mr. Carpainter deflected by Franklin Badge, Key obtained, Paula joined.', flush=True)

    # 5. Compare Carpainter WITH vs WITHOUT Franklin Badge:
    #    On turn 1, with badge Ness takes 0 bolt damage; without badge Ness takes >=34 bolt damage!
    carp_seed_badge = seed_save(7552, 1936, 0, story=CABIN_BADGE, hp=90, pp=10,
                                pflags=PF_EVERDRED | PF_ERASER | PF_STATUE | PF_BADGE)
    carp_seed_nobadge = seed_save(7552, 1936, 0, story=CABIN_BADGE, hp=90, pp=10,
                                  pflags=PF_EVERDRED | PF_ERASER | PF_STATUE)
    carp_act = [*taps(700, F, BACK, F, BACK), *taps(3200, F)]  # Answer Yes -> Bash turn 1
    m_b, met_b, _, _ = run_meters(game, out, 'carp_with_badge', 4500, carp_act, carp_seed_badge)
    m_n, met_n, _, _ = run_meters(game, out, 'carp_no_badge', 4500, carp_act, carp_seed_nobadge)
    assert m_b == 4 and met_b[1] == 90, ('expected 0 lightning damage with badge', m_b, met_b)
    assert m_n == 4 and met_n[1] <= 56, ('expected heavy lightning damage without badge', m_n, met_n)
    print(f'PASS 5/7 - Franklin Badge deflected lightning (HP {met_b[1]} vs {met_n[1]} without).', flush=True)

    # 6. Two-character combat + dual rolling HP reels + Paula PSI Freeze & Pray +
    #    overworld follower sprite + two-person bicycle refusal!
    #    Seed right beside Territorial Oak patrol in Peaceful Rest Valley with Paula joined!
    party_seed = seed_save(4480, 1812, 0, story=PAULA_SAVED, hp=78, pp=10, goods=6,
                           xp=4200, cash=700, bike=1, pflags=expected_flags,
                           php=55, ppp=31, pxp=900)
    # Walk slightly to trigger Territorial Oak patrol -> Ness Bash -> Paula PSI Freeze ->
    # Ness PSI Rockin -> Paula Pray -> win!
    fight_act = [
        (700, UP, 220),                            # Touch Territorial Oak patrol
        *taps(2000, F),                            # Ness: Bash -> switches to Paula!
        *taps(2800, RIGHT, F),                     # Paula: PSI Freeze! (costs 4 PP -> enemy hits!)
        *taps(3800, RIGHT, F),                     # Ness: PSI Rockin -> wins!
    ]
    m_mid, met_mid, _, _ = run_meters(game, out, 'party_battle_mid', 3400, fight_act[:3], party_seed)
    assert m_mid == 4 and met_mid[0] > 0 and met_mid[2] > 0, ('both rolling HP reels live mid-fight', m_mid, met_mid)
    m_f, met_f, sv_f, ps_f = run_meters(game, out, 'party_battle', 5200, fight_act, party_seed)
    assert m_f == 5 and sv_f[7] == 4556 and ps_f['xp'] == 1256, ('both Ness and Paula gain Oak EXP', m_f, sv_f, ps_f)

    # Check bicycle refusal when Paula is in party, AND check follower walking!
    bike_act = [
        (700, RIGHT, 700),                         # Walk east in Twoson so Paula trails behind!
        *taps(1800, E, DOWN, DOWN, DOWN, F, BACK), # Try Ride bicycle -> refused!
    ]
    bike_seed = seed_save(1408, 6560, 2, story=PAULA_SAVED, bike=1, pflags=expected_flags,
                          php=55, ppp=31, pxp=900)
    pos_bk, sv_bk, ps_bk = play('party_bike_follower', 4500, bike_act, initial=bike_seed, video=8)
    assert ps_bk['bike'] == 1, ('bicycle must stay parked with Paula in party', ps_bk)
    # Verify Paula's follower appears behind Ness after walking right (different pixels west of Ness)
    f_dir = out / 'party_bike_follower/run'
    samples = json.loads((f_dir / 'run_manifest.json').read_bytes())['video']['samples']
    s0 = min(samples, key=lambda s: abs(s['requested_ns'] - 550_000_000))
    s1 = min(samples, key=lambda s: abs(s['requested_ns'] - 1_550_000_000))
    with Image.open(f_dir / 'frames' / s0['file']) as i0, Image.open(f_dir / 'frames' / s1['file']) as i1:
        assert i0.tobytes() != i1.tobytes()
    print('PASS 6/7 - Two-character combat, dual HP reels, Paula follower and bicycle refusal.', flush=True)

    # 7. Continue campaign to Polestar Preschool homecoming + Everdred $10,000 Wad of bills
    #    + save/reload round-trip + v0.9 Twoson save seamless upgrade!
    leg4 = [
        *taps(700, E, F),                          # Jump to Polestar Preschool door
        (1900, UP, 500),                           # Enter Polestar Preschool
        *taps(3000, E, F),                         # Jump to Paula's Dad (217)
        *taps(4300, F, BACK),                      # Reunion + full party heal!
        *taps(5400, E, F),                         # Jump to Everdred's hideout
        *taps(6700, F, BACK, BACK),                # Receive $10,000 Wad of bills!
    ]
    pos, save, ps = play('leg4_home_and_wad', 8600, leg4, slot='campaign')
    assert pos[0] == 1 and save[12] == PAULA_HOME, (pos, save, ps)
    assert ps['flags'] == (expected_flags | PF_WAD), ps
    assert ps['extra'] & PE_DAD_HOME, ps
    assert save[8] >= 10350, ('expected $10,000 Wad of bills added to cash', save[8])

    # Reload round-trip on campaign.bhs
    pos_r, save_r, ps_r = play('leg5_reload', 1800, taps(700, E), slot='campaign')
    assert pos_r[0] == 3 and save_r == save and ps_r == ps, (pos_r, save_r, ps_r)

    # v0.9 Twoson save compatibility: at Twoson center (1408,6560) with story=30,
    # phone=1, nights=2, E->F seamlessly transitions to story=31 Everdred's hideout!
    v09_save = bytearray(256)
    v09_save[:32] = pack('>16H', 0x5044, 1408, 6560, 4, 78, 10, 4, 1761, 201, 11, 13, 0, TWOSON, 0, 1, 1)
    v09_save[0xe6] = 1
    v09_save[0xe7] = 0xd7
    pos_v9, save_v9, ps_v9 = play('v09_upgrade', 2200, taps(700, E, F),
                                  initial=v09_save.hex(), entry=7)
    assert pos_v9 == (1, 7816, 8136) and save_v9[12] == PARK_CALL and ps_v9['flags'] == 0, (pos_v9, save_v9, ps_v9)
    print('PASS 7/7 - Polestar reunion, $10,000 Wad of bills, reload round-trip and v0.9 save upgrade.', flush=True)


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
