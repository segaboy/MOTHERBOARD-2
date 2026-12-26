"""Verify ROM-backed shops, hotels, real presents, equipment stats and all 5 window flavors.

    python -B port/test_shops_and_flavors.py GAME NEW_EVIDENCE
"""
import json
from pathlib import Path
from struct import pack, unpack_from
import subprocess
import sys

from intro_inputs import start
from verify import controls, replay, run

UP, DOWN, LEFT, RIGHT, MENU, OK, DUEL, BACK = 1, 2, 4, 8, 64, 128, 256, 512
RAM = 'genesis.work_ram_64k'
SAVE = 'pce.cd_work_ram_64k'
CRAM = 'genesis.cram_128b'


def taps(t0, *buttons, gap=300):
    return [(t0 + i * gap, b) for i, b in enumerate(buttons)]


def seed_save(x, y, direction=0, *, story=0, hp=30, pp=10, goods=3, xp=240,
              cash=200, victories=5, location=0, bat=0, has_map=0,
              eq_w=0, eq_a=0, flavor_ov=0):
    block = bytearray(256)
    block[:32] = pack('>16H', 0x5044, x, y, direction, hp, pp, goods, xp,
                      cash, victories, location, 0, story, 0, bat, has_map)
    block[0x30] = eq_w
    block[0x34] = eq_a
    block[0x38] = flavor_ov
    return block.hex()


def read_ui_cram(game, out, name, *, keys=(), ms=1600, overlay=None, extra_overlays=()):
    p = out / name
    p.mkdir()
    script = p / 'input.json'
    replay(script, controls(*keys))
    args = [game / 'boothush.exe', '--machine', 'custom', '--strict-full',
            '--board', game / 'Phase-Distorter.bhm', '--images', game / 'images.json',
            '--coalesce-polls', '--warp-idle', '--idle-labels', game / 'dashboard.json',
            '--skip-media', '--ticks', '300000000', '--timeout-ms', '60000',
            '--until-us', str(ms * 1000), '--input', script,
            '--inspect-bank', f'{RAM}:0:64',
            '--inspect-bank', f'{SAVE}:0:256',
            '--inspect-bank', f'{CRAM}:96:14']
    if overlay:
        args.extend(['--overlay', f'{SAVE}:0:{overlay}'])
    for ov in extra_overlays:
        args.extend(['--overlay', ov])
    res = subprocess.run(args, capture_output=True, timeout=90)
    (p / 'manifest.json').write_bytes(res.stdout)
    assert res.returncode == 0, (name, res.stdout[:400], res.stderr[:400])
    m = json.loads(res.stdout)
    assert m['status'] == 'guest_time_limit' and not m.get('fault'), (name, m)
    info = bytes.fromhex(m['inspections'][0]['bytes'])
    save = bytes.fromhex(m['inspections'][1]['bytes'])
    cram = bytes.fromhex(m['inspections'][2]['bytes'])
    return info, save, cram


def test(game, out):
    out.mkdir(parents=True, exist_ok=False)

    # 1. All 5 EarthBound window flavors (Plain, Mint, Strawberry, Banana, Peanut)
    #    live-cycled via E -> RIGHT and persisted to save RAM + Genesis CRAM bank 3.
    palettes = {}
    for idx in range(5):
        keys = taps(600, MENU, *([RIGHT] * idx))
        info, save, cram = read_ui_cram(game, out, f'flavor-{idx}', keys=keys, ms=2800)
        assert info[4] == 3 and info[57] == idx, (idx, info[4], info[57])
        assert cram[12:14] == b'\x00\x6e', f'Lethal HP amber entry damaged in flavor {idx}: {cram.hex()}'
        palettes[idx] = cram
        if idx > 0:
            assert save[0x38] == idx + 1, (idx, save[0x38])
    assert len(set(palettes.values())) == 5, 'All 5 window flavors must produce distinct CRAM palettes'

    # Reload a Mint save and confirm CRAM bank 3 starts in Mint immediately.
    mint_seed = seed_save(1648, 1392, 4, flavor_ov=2)
    info_m, _, cram_m = read_ui_cram(game, out, 'flavor-reload-mint', ms=1200, overlay=mint_seed)
    assert info_m[57] == 1 and cram_m == palettes[1], (info_m[57], cram_m.hex(), palettes[1].hex())

    # Carry a Strawberry (2) setting from Opening.bhs slot 1 through Continue into gameplay.
    slot = bytearray(2048)
    slot[512:768] = bytes.fromhex(seed_save(1648, 1392, 4))
    slot[512 + 291] = 2  # Strawberry flavor in slot 1 settings
    cont_keys = start(quick=True) + [(11020, OK), (11680, OK)]
    info_s, _, cram_s = read_ui_cram(
        game, out, 'flavor-opening-continue', keys=cont_keys, ms=14200,
        extra_overlays=(f'{RAM}:49:01', f'{SAVE}:0:{slot.hex()}'))
    assert info_s[57] == 2 and cram_s == palettes[2], (info_s[57], cram_s.hex(), palettes[2].hex())
    print('PASS 1/6 - All 5 ROM window flavors render, persist and carry over from File Select.', flush=True)

    # 2. Onett Drugstore (NPC 9 at 7872, 1480): open shop, buy Tee ball bat ($48)
    #    and Baseball cap ($19), sell 1 snack (+$10), verify stats & save persistence.
    #    Stock: [0] Cracked bat $18, [1] Tee ball bat $48, [2] Yo-yo $29,
    #           [3] Baseball cap $19, [4] Cheap bracelet $98, [5] Sell 1 snack +$10
    drug_seed = seed_save(7872, 1500, 0, cash=200, goods=4, location=10)
    drug_keys = taps(600,
                     OK,                 # Talk to Drugstore clerk -> sub=10 shop
                     DOWN, OK,           # Buy Tee ball bat ($48 -> cash 152, eq_w=18)
                     DOWN, DOWN, OK,     # Buy Baseball cap ($19 -> cash 133, eq_a=74)
                     DOWN, DOWN, OK,     # Sell 1 snack (+$10 -> cash 143, goods=3)
                     BACK)               # Exit shop
    info_d, save_d, _ = read_ui_cram(game, out, 'drugstore', keys=drug_keys, ms=4600, overlay=drug_seed)
    sv_d = unpack_from('>16H', save_d, 0)
    assert info_d[4] == 1, f'Expected WALK after exiting shop, got mode={info_d[4]}'
    assert sv_d[8] == 143 and sv_d[6] == 3, f'Expected cash=$143 goods=3, got {sv_d[8]}, {sv_d[6]}'
    assert sv_d[14] == 1 and save_d[0x30] == 18 and save_d[0x34] == 74, (sv_d[14], save_d[0x30], save_d[0x34])
    assert info_d[58] == 18 and info_d[59] == 74, (info_d[58], info_d[59])
    print('PASS 2/6 - Onett Drugstore shop buy (Tee ball bat + Baseball cap) & snack sell verified.', flush=True)

    # 3. Onett Burger Shop (NPC 33 at 7560, 448): buy Hamburger ($14 -> goods +1).
    #    Stock: [0] Fruit juice $4, [1] Coffee $6, [2] Bag of fries $8, [3] Hamburger $14
    burger_seed = seed_save(7560, 468, 0, cash=50, goods=2, location=9)
    burger_keys = taps(600, OK, DOWN, DOWN, DOWN, OK, BACK)
    info_b, save_b, _ = read_ui_cram(game, out, 'burgershop', keys=burger_keys, ms=3400, overlay=burger_seed)
    sv_b = unpack_from('>16H', save_b, 0)
    assert info_b[4] == 1 and sv_b[8] == 36 and sv_b[6] == 3, (info_b[4], sv_b[8], sv_b[6])
    print('PASS 3/6 - Onett Burger Shop (Hamburger purchase) verified.', flush=True)

    # 4. Hotel Onett (NPC 58 at 8024, 1472): injured Ness stays for $35 -> full HP & PP.
    hotel_seed = seed_save(8024, 1492, 0, hp=12, pp=2, cash=100, xp=240)
    hotel_keys = taps(600, OK, OK, OK)  # Talk -> Yes -> close "Good morning!"
    info_h, save_h, _ = read_ui_cram(game, out, 'hotel-onett', keys=hotel_keys, ms=3600, overlay=hotel_seed)
    sv_h = unpack_from('>16H', save_h, 0)
    assert sv_h[8] == 65 and sv_h[4] > 12 and sv_h[5] == 10, (sv_h[8], sv_h[4], sv_h[5])
    print(f'PASS 4/6 - Hotel Onett ($35 stay -> cash=${sv_h[8]}, HP={sv_h[4]}, PP={sv_h[5]}) verified.', flush=True)

    # 5. Real ROM presents:
    #    (a) Equipment present NPC 1449 (5240, 176) -> Cheap bracelet (item 64, +5 Def)
    #    (b) Cash present NPC 1495 (2600, 9840) -> $1000 (argument 1256)
    eq_seed = seed_save(5240, 190, 0, cash=50, goods=3)
    info_p1, save_p1, _ = read_ui_cram(game, out, 'present-equip', keys=taps(600, OK, OK), ms=2200, overlay=eq_seed)
    assert save_p1[0x34] == 64 and info_p1[59] == 64, (save_p1[0x34], info_p1[59])

    cash_seed = seed_save(2600, 9854, 0, cash=50, goods=3)
    _, save_p2, _ = read_ui_cram(game, out, 'present-cash', keys=taps(600, OK, OK), ms=2200, overlay=cash_seed)
    sv_p2 = unpack_from('>16H', save_p2, 0)
    assert sv_p2[8] == 1050, f'Expected $1050 after opening $1000 present, got ${sv_p2[8]}'
    print('PASS 5/6 - Real ROM equipment present (Cheap bracelet) & cash present ($1000) verified.', flush=True)

    # 6. Combat balance & battle window flavor:
    #    Start a Banana-flavor battle against Starman Junior (victories=3 -> R launches foe 3)
    #    with bare hands vs Big league bat (+54 Off) + Diamond band (+50 Def).
    #    After two Bash turns, equipped Ness finishes in RESULT (5) with minimal HP loss,
    #    while bare-handed Ness stays in FIGHT (4) and takes heavier damage, and battle CRAM
    #    bank 3 preserves the Banana window flavor.
    bare_seed = seed_save(1648, 1392, 4, hp=60, xp=240, victories=3, flavor_ov=4)
    gear_seed = seed_save(1648, 1392, 4, hp=60, xp=240, victories=3, bat=1, eq_w=22, eq_a=69, flavor_ov=4)
    fight_keys = [(700, DUEL), (1700, OK), (2600, OK)]
    info_bare, _, cram_bare = read_ui_cram(game, out, 'fight-bare', keys=fight_keys, ms=3400, overlay=bare_seed)
    info_gear, _, cram_gear = read_ui_cram(game, out, 'fight-gear', keys=fight_keys, ms=3400, overlay=gear_seed)
    assert cram_bare == palettes[3] and cram_gear == palettes[3], 'Battle lost Banana window flavor'
    assert info_bare[4] == 4 and info_gear[4] == 5, (
        f'Expected bare hands still in FIGHT (4) and Big league bat to finish in RESULT (5), '
        f'got bare={info_bare[4]} gear={info_gear[4]}')
    assert info_gear[25] > info_bare[25], (
        f'Expected Diamond band (+50 Def) to preserve more HP: gear={info_gear[25]} vs bare={info_bare[25]}')
    print(f'PASS 6/6 - Equipped gear won in 2 turns (HP {info_gear[25]} vs bare {info_bare[25]}) with Banana battle flavor.', flush=True)


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
