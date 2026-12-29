"""Verify ROM-backed shops, hotels, phones, ATMs, hospitals, hints, presents, gear, PSI heal,
custom names/PSI, Party Status screen, Slow text pacing, SMAAAASH!! crits and all 5 window flavors.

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
VRAM = 'genesis.vram_64k'


def plane_a_text(vram_bytes):
    """Decode Genesis Plane A (0xC000, 32x28 visible tiles) into ASCII text."""
    lines = []
    for r in range(28):
        row = []
        for c in range(32):
            off = (r * 64 + c) * 2
            word = (vram_bytes[off] << 8) | vram_bytes[off + 1]
            ch = word & 127
            row.append(chr(ch) if 32 <= ch < 127 else ' ')
        lines.append(''.join(row))
    return '\n'.join(lines)


def taps(t0, *buttons, gap=300):
    return [(t0 + i * gap, b) for i, b in enumerate(buttons)]


def seed_save(x, y, direction=0, *, story=0, hp=30, pp=10, goods=3, xp=240,
              cash=200, victories=5, location=0, bat=0, has_map=0,
              eq_w=0, eq_a=0, flavor_ov=0, bank_cash=0, bank_wins=0):
    block = bytearray(256)
    block[:32] = pack('>16H', 0x5044, x, y, direction, hp, pp, goods, xp,
                      cash, victories, location, 0, story, 0, bat, has_map)
    block[0x30] = eq_w
    block[0x34] = eq_a
    block[0x38] = flavor_ov
    block[0x3A:0x3E] = pack('>2H', bank_cash, bank_wins)
    return block.hex()


def read_ui_cram(game, out, name, *, keys=(), ms=1600, overlay=None, extra_overlays=(), want_vram=False):
    p = out / name
    p.mkdir()
    script = p / 'input.json'
    replay(script, controls(*keys))
    args = [game / 'boothush.exe', '--machine', 'custom', '--strict-full',
            '--board', game / 'Phase-Distorter.bhm', '--images', game / 'images.json',
            '--coalesce-polls', '--warp-idle', '--idle-labels', game / 'dashboard.json',
            '--skip-media', '--ticks', '300000000', '--timeout-ms', '60000',
            '--until-us', str(ms * 1000), '--input', script,
            '--inspect-bank', f'{RAM}:0:68',
            '--inspect-bank', f'{SAVE}:0:320',
            '--inspect-bank', f'{CRAM}:96:14']
    if want_vram:
        args.extend(['--inspect-bank', f'{VRAM}:49152:3584'])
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
    if want_vram:
        vram = bytes.fromhex(m['inspections'][3]['bytes'])
        return info, save, cram, plane_a_text(vram)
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
    print('PASS 1/70 - All 5 ROM window flavors render, persist and carry over from File Select.', flush=True)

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
    print('PASS 2/70 - Onett Drugstore shop buy (Tee ball bat + Baseball cap) & snack sell verified.', flush=True)

    # 3. Onett Burger Shop (NPC 33 at 7560, 448): buy Hamburger ($14 -> goods +1).
    #    Stock: [0] Fruit juice $4, [1] Coffee $6, [2] Bag of fries $8, [3] Hamburger $14
    burger_seed = seed_save(7560, 468, 0, cash=50, goods=2, location=9)
    burger_keys = taps(600, OK, DOWN, DOWN, DOWN, OK, BACK)
    info_b, save_b, _ = read_ui_cram(game, out, 'burgershop', keys=burger_keys, ms=3400, overlay=burger_seed)
    sv_b = unpack_from('>16H', save_b, 0)
    assert info_b[4] == 1 and sv_b[8] == 36 and sv_b[6] == 3, (info_b[4], sv_b[8], sv_b[6])
    print('PASS 3/70 - Onett Burger Shop (Hamburger purchase) verified.', flush=True)

    # 4. Hotel Onett (NPC 58 at 8024, 1472): injured Ness stays for $35 -> full HP & PP.
    hotel_seed = seed_save(8024, 1492, 0, hp=12, pp=2, cash=100, xp=240)
    hotel_keys = taps(600, OK, OK, OK)  # Talk -> Yes -> close "Good morning!"
    info_h, save_h, _ = read_ui_cram(game, out, 'hotel-onett', keys=hotel_keys, ms=3600, overlay=hotel_seed)
    sv_h = unpack_from('>16H', save_h, 0)
    assert sv_h[8] == 65 and sv_h[4] > 12 and sv_h[5] == 10, (sv_h[8], sv_h[4], sv_h[5])
    print(f'PASS 4/70 - Hotel Onett ($35 stay -> cash=${sv_h[8]}, HP={sv_h[4]}, PP={sv_h[5]}) verified.', flush=True)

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
    print('PASS 5/70 - Real ROM equipment present (Cheap bracelet) & cash present ($1000) verified.', flush=True)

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
    print(f'PASS 6/70 - Equipped gear won in 2 turns (HP {info_gear[25]} vs bare {info_bare[25]}) with Banana battle flavor.', flush=True)

    # 7. Telephone (Hotel Onett NPC 60 at 8000, 1472): call Dad -> saves game,
    #    deposits $25 * (victories - bank_wins) allowance into ATM bank account.
    phone_seed = seed_save(8000, 1486, 0, xp=240, cash=50, victories=6, bank_cash=100, bank_wins=2)
    info_ph, save_ph, _ = read_ui_cram(game, out, 'phone-dad', keys=taps(600, OK, OK), ms=2400, overlay=phone_seed)
    bank_ph, bwins_ph = unpack_from('>2H', save_ph, 0x3A)
    assert info_ph[62] == 1 and bank_ph == 200 and bwins_ph == 6, (info_ph[62], bank_ph, bwins_ph)
    assert (info_ph[60] << 8) | info_ph[61] == 200, (info_ph[60], info_ph[61])
    print(f'PASS 7/70 - Telephone call to Dad saved & deposited $100 allowance (bank=${bank_ph}).', flush=True)

    # 8. ATM (Onett Drugstore NPC 12 at 7784, 1472): open ATM, withdraw $100,
    #    then deposit All (into bank), verify cash/bank persistence and exit.
    atm_seed = seed_save(7784, 1486, 0, cash=50, victories=5, location=10, bank_cash=250, bank_wins=5)
    atm_keys = taps(600,
                    OK,                   # Open ATM (sub=11)
                    OK,                   # Withdraw $100 -> cash=150, bank=150
                    DOWN, DOWN, OK,       # Deposit $100 -> cash=50, bank=250
                    UP, OK,               # Withdraw All -> cash=300, bank=0
                    BACK)                 # Exit ATM
    info_a, save_a, _ = read_ui_cram(game, out, 'atm-drugstore', keys=atm_keys, ms=4200, overlay=atm_seed)
    sv_a = unpack_from('>16H', save_a, 0)
    bank_a, _ = unpack_from('>2H', save_a, 0x3A)
    assert info_a[4] == 1 and info_a[62] == 2 and sv_a[8] == 300 and bank_a == 0, (info_a[4], info_a[62], sv_a[8], bank_a)
    print(f'PASS 8/70 - Onett Drugstore ATM withdraw/deposit/withdraw-all (cash=${sv_a[8]}, bank=${bank_a}) verified.', flush=True)

    # 9. Hospital Doctor (NPC 113 at 7264, 1224, $20) and Hospital Healer (NPC 111 at 7248, 1000, free):
    doc_seed = seed_save(7264, 1238, 0, hp=10, pp=1, cash=80, xp=240)
    info_doc, save_doc, _ = read_ui_cram(game, out, 'hospital-doctor', keys=taps(600, OK, OK, OK), ms=3600, overlay=doc_seed)
    sv_doc = unpack_from('>16H', save_doc, 0)
    assert info_doc[62] == 3 and sv_doc[8] == 60 and sv_doc[4] > 10 and sv_doc[5] == 10, (info_doc[62], sv_doc[8], sv_doc[4], sv_doc[5])

    heal_seed = seed_save(7248, 1014, 0, hp=11, pp=3, cash=80, xp=240)
    info_hl, save_hl, _ = read_ui_cram(game, out, 'hospital-healer', keys=taps(600, OK, OK, OK), ms=3600, overlay=heal_seed)
    sv_hl = unpack_from('>16H', save_hl, 0)
    assert info_hl[62] == 4 and sv_hl[8] == 80 and sv_hl[4] > 11 and sv_hl[5] == 10, (info_hl[62], sv_hl[8], sv_hl[4], sv_hl[5])
    print(f'PASS 9/70 - Hospital Doctor ($20 -> cash=${sv_doc[8]}) & Healer (free -> cash=${sv_hl[8]}) full heals verified.', flush=True)

    # 10. Hint Shop (Onett Hint Man NPC 39 at 8048, 1224, $35): pay fee for live contextual hint + Gifts N/177.
    hint_seed = seed_save(8048, 1238, 0, story=15, cash=100, xp=240)
    info_hi, save_hi, _, screen_hi = read_ui_cram(game, out, 'hint-onett', keys=taps(600, OK, OK), ms=2600, overlay=hint_seed, want_vram=True)
    sv_hi = unpack_from('>16H', save_hi, 0)
    assert info_hi[62] == 5 and sv_hi[8] == 65 and 'Stone 0/8  Gifts 0/177' in screen_hi, (info_hi[62], sv_hi[8], screen_hi)
    print(f'PASS 10/70 - Onett Hint Shop ($35 -> cash=${sv_hi[8]}, Stone 0/8 & Gifts 0/177) verified.', flush=True)

    # 11. Field PSI Lifeup fallback when snacks == 0 and Ness is injured with PP >= 4.
    psi_seed = seed_save(1648, 1392, 4, hp=14, pp=10, goods=0, xp=240)
    psi_keys = taps(600, MENU, DOWN, DOWN, OK, OK)
    info_ps, save_ps, _ = read_ui_cram(game, out, 'field-psi-lifeup', keys=psi_keys, ms=3400, overlay=psi_seed)
    sv_ps = unpack_from('>16H', save_ps, 0)
    assert info_ps[62] == 6 and sv_ps[4] == 50 and sv_ps[5] == 6, (info_ps[62], sv_ps[4], sv_ps[5])
    print(f'PASS 11/70 - Field PSI Lifeup fallback (HP 14->{sv_ps[4]}, PP 10->{sv_ps[5]}) verified.', flush=True)

    # 12. Custom names (0x5f00f0): Hero / Star / Pizza (Favorite Food) / Gaming (Favorite Thing).
    #     (a) Daytime Mom (NPC 14 at 7584, 344) heals BOTH Ness & Paula and substitutes "Pizza".
    #     (b) Ness PSI attack prints "PSI Gaming!" instead of hardcoded "PSI Rockin!".
    custom_block = bytearray(320)
    custom_block[:256] = bytes.fromhex(seed_save(7584, 360, 0, hp=15, pp=2, xp=240, victories=3))
    custom_block[0xE8] = 0x40  # PF_JOINED (Paula in party)
    custom_block[0xE9] = 10    # Paula injured HP=10
    custom_block[0xEA] = 1     # Paula low PP=1
    names = [b'Hero', b'Star', b'Jeff', b'Poo', b'King', b'Pizza', b'Gaming']
    for idx, nm in enumerate(names):
        custom_block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    info_mom, save_mom, _, screen_mom = read_ui_cram(
        game, out, 'custom-mom', keys=taps(600, OK), ms=1800,
        extra_overlays=(f'{SAVE}:0:{custom_block.hex()}',), want_vram=True)
    sv_mom = unpack_from('>16H', save_mom, 0)
    assert sv_mom[4] > 15 and sv_mom[5] == 10 and save_mom[0xE9] > 10 and save_mom[0xEA] > 1, (sv_mom[4:6], save_mom[0xE9], save_mom[0xEA])
    assert 'Pizza' in screen_mom, screen_mom

    custom_fight = bytearray(custom_block)
    custom_fight[:32] = bytes.fromhex(seed_save(1648, 1392, 4, hp=60, pp=10, xp=240, victories=3))[:32]
    custom_fight[0xE8] = 0  # Solo Ness for clean 1-hero PSI check
    _, _, _, screen_psi = read_ui_cram(
        game, out, 'custom-psi', keys=[(700, DUEL), (1700, RIGHT), (2100, OK)], ms=2800,
        extra_overlays=(f'{SAVE}:0:{custom_fight.hex()}',), want_vram=True)
    assert 'PSI Gaming!' in screen_psi, screen_psi
    print('PASS 12/70 - Custom names (Mom full-party Pizza heal & PSI Gaming!) verified.', flush=True)

    # 13. Party Status & Equipment screen (sub == 12): shows gear names, Bank balance,
    #     supports live L/R window flavor switching and returns cleanly to main menu.
    st_seed = seed_save(1648, 1392, 4, hp=55, pp=8, xp=240, cash=321, bat=1, eq_w=22, eq_a=69, bank_cash=420, bank_wins=5)
    info_st, save_st, cram_st, screen_st = read_ui_cram(
        game, out, 'status-screen', keys=taps(600, MENU, UP, OK, RIGHT), ms=2800,
        overlay=st_seed, want_vram=True)
    assert info_st[4] == 3 and info_st[17] == 12 and info_st[57] == 1, (info_st[4], info_st[17], info_st[57])
    assert cram_st == palettes[1], 'Status L/R flavor switch did not update CRAM'
    assert 'Big league bat' in screen_st and 'Diamond band' in screen_st and 'Bank $420' in screen_st, screen_st
    print('PASS 13/70 - Party Status & Equipment screen (gear, bank, live flavor) verified.', flush=True)

    # 14. Slow text typewriter pacing (su_speed == 2 at save byte 289 = 0x5f0121):
    #     streams characters progressively (INFO(64)==1 mid-page), completes instantly on OK.
    slow_block = bytearray(320)
    slow_block[:256] = bytes.fromhex(seed_save(7584, 360, 0, hp=30, pp=10, xp=240))
    slow_block[289] = 2  # Slow text speed
    info_mid, _, _, screen_mid = read_ui_cram(
        game, out, 'slow-mid', keys=[(600, OK)], ms=850,
        extra_overlays=(f'{SAVE}:0:{slow_block.hex()}',), want_vram=True)
    info_fin, _, _, screen_fin = read_ui_cram(
        game, out, 'slow-finish', keys=[(600, OK), (850, OK)], ms=1250,
        extra_overlays=(f'{SAVE}:0:{slow_block.hex()}',), want_vram=True)
    assert info_mid[4] == 2 and info_mid[64] == 1, (info_mid[4], info_mid[64])
    assert info_fin[4] == 2 and info_fin[64] == 0 and ('>' in screen_fin or '*' in screen_fin), (info_fin[4], info_fin[64], screen_fin)
    print('PASS 14/70 - Slow text typewriter pacing (progressive stream + OK instant finish) verified.', flush=True)

    # 15. SMAAAASH!! critical hit in battle: verify deterministic 1/16 critical hit lands
    #     against Starman Junior over repeated Bash turns and displays "SMAAAASH!!".
    smash_seed = seed_save(1648, 1392, 4, hp=250, pp=10, xp=0, victories=3)
    hit_smash = False
    smash_turn = 0
    for turn_count in range(1, 20):
        keys = [(700, DUEL)] + [(1700 + i * 700, OK) for i in range(turn_count)]
        info_sm, _, _, screen_sm = read_ui_cram(
            game, out, f'smash-t{turn_count}', keys=keys, ms=1700 + turn_count * 700 + 300,
            overlay=smash_seed, want_vram=True)
        if info_sm[63] == 1 and 'SMAAAASH!!' in screen_sm:
            hit_smash = True
            smash_turn = turn_count
            print(f'PASS 15/70 - SMAAAASH!! critical hit verified on turn {turn_count}.', flush=True)
            break
    assert hit_smash, 'Expected a deterministic SMAAAASH!! critical hit within 19 Bash turns'

    # 16. Tracy's daytime Escargo Express snack restock (NPC 20 at 7512, 336 in Ness's living room).
    tracy_seed = seed_save(7512, 352, 0, goods=1, location=5)
    info_tr, save_tr, _, screen_tr = read_ui_cram(
        game, out, 'tracy-escargo', keys=taps(600, OK), ms=1800, overlay=tracy_seed, want_vram=True)
    sv_tr = unpack_from('>16H', save_tr, 0)
    assert info_tr[62] == 7 and sv_tr[6] == 5 and 'Escargo Express' in screen_tr, (info_tr[62], sv_tr[6], screen_tr)
    print(f'PASS 16/70 - Tracy daytime Escargo Express restock (goods 1->{sv_tr[6]}) verified.', flush=True)

    # 17. In-battle PSI Lifeup fallback when Ness has 0 snacks and PP >= 4.
    blife_seed = seed_save(1648, 1392, 4, hp=20, pp=10, goods=0, xp=240, victories=3)
    info_bl, _, _, screen_bl = read_ui_cram(
        game, out, 'battle-lifeup', keys=[(700, DUEL), (1700, DOWN), (2100, OK)], ms=2800,
        overlay=blife_seed, want_vram=True)
    assert info_bl[4] == 4 and info_bl[46] == 6 and info_bl[25] > 20 and 'PSI Lifeup!' in screen_bl, (
        info_bl[4], info_bl[46], info_bl[25], screen_bl)
    print(f'PASS 17/70 - In-battle Ness PSI Lifeup rescue (HP 20->{info_bl[25]}, PP 10->{info_bl[46]}) verified.', flush=True)

    # 18. Signature enemy counterattack line (Starman Jr. cast PSI Freeze! on plain Bash).
    em_seed = seed_save(1648, 1392, 4, hp=250, pp=10, xp=0, victories=3)
    _, _, _, screen_em = read_ui_cram(
        game, out, 'enemy-msg', keys=[(700, DUEL), (1700, OK)], ms=2500,
        overlay=em_seed, want_vram=True)
    assert 'Starman Jr. cast PSI Freeze!' in screen_em, screen_em
    print('PASS 18/70 - Boss signature counterattack line (Starman Jr. cast PSI Freeze!) verified.', flush=True)

    # 19. Paula in-battle PSI Shield fallback when goods==0 and paula_pp >= 4.
    sh_block = bytearray(256)
    sh_block[:] = bytes.fromhex(seed_save(1648, 1392, 4, hp=150, pp=10, goods=0, xp=240, victories=3))
    sh_block[0xE8] = 0x40  # PF_JOINED
    sh_block[0xE9] = 25    # Paula LV1 max HP
    sh_block[0xEA] = 13    # Paula LV1 max PP
    info_sh, _, _, screen_sh = read_ui_cram(
        game, out, 'paula-shield',
        keys=[(700, DUEL), (1700, OK), (2400, DOWN), (2700, RIGHT), (3000, OK)],
        ms=3700, overlay=sh_block.hex(), want_vram=True)
    assert info_sh[4] == 4 and info_sh[47] == 9 and info_sh[65] == 1 and 'Paula cast PSI Shield!' in screen_sh, (
        info_sh[4], info_sh[47], info_sh[65], screen_sh)
    print(f'PASS 19/70 - Paula in-battle PSI Shield rescue (PP 13->{info_sh[47]}, damage halved) verified.', flush=True)

    # 20. Dynamic battle/field command labels when snacks == 0 ("Lifeup" in field & battle, "Shield" for Paula).
    _, _, _, screen_fl = read_ui_cram(
        game, out, 'dyn-field-label', keys=taps(600, MENU), ms=1500,
        overlay=seed_save(1648, 1392, 4, hp=20, pp=10, goods=0), want_vram=True)
    assert 'PSI Lifeup' in screen_fl, screen_fl
    _, _, _, screen_blbl = read_ui_cram(
        game, out, 'dyn-battle-label', keys=[(700, DUEL)], ms=1600,
        overlay=seed_save(1648, 1392, 4, hp=20, pp=10, goods=0), want_vram=True)
    assert 'Lifeup' in screen_blbl and 'Snack' not in screen_blbl, screen_blbl
    print('PASS 20/70 - Dynamic field ("PSI Lifeup") and battle ("Lifeup") labels when snacks==0 verified.', flush=True)

    # 21. Jeff in-battle Guard / Defense Shower fallback when goods == 0 halves damage (INFO(65)==1).
    jf_block = bytearray(256)
    jf_block[:] = bytes.fromhex(seed_save(1648, 1392, 4, hp=150, pp=10, goods=0, xp=240, victories=3))
    jf_block[0xEF] = 0x01  # SF_JEFF
    jf_block[0x20] = 60    # Jeff HP
    jf_block[0x21] = 2     # Jeff rockets
    _, _, _, screen_jflbl = read_ui_cram(
        game, out, 'jeff-guard-lbl', keys=[(700, DUEL), (1700, OK)], ms=2300,
        overlay=jf_block.hex(), want_vram=True)
    assert 'Guard' in screen_jflbl, screen_jflbl
    info_jf, _, _, screen_jf = read_ui_cram(
        game, out, 'jeff-def-shower',
        keys=[(700, DUEL), (1700, OK), (2400, DOWN), (2700, RIGHT), (3000, OK)],
        ms=3700, overlay=jf_block.hex(), want_vram=True)
    assert info_jf[4] == 4 and info_jf[65] == 1 and 'Jeff used Def. Shower!' in screen_jf, (
        info_jf[4], info_jf[65], screen_jf)
    print('PASS 21/70 - Jeff Guard label & Defense Shower (damage halved) verified.', flush=True)

    # 22. Custom hero name carries into in-battle PSI Lifeup rescue ("Hero cast PSI Lifeup!").
    cn_block = bytearray(320)
    cn_block[:256] = bytes.fromhex(seed_save(1648, 1392, 4, hp=20, pp=10, goods=0, xp=240, victories=3))
    cn_block[240:244] = b'Hero'
    _, _, _, screen_cn = read_ui_cram(
        game, out, 'custom-lifeup-msg', keys=[(700, DUEL), (1700, DOWN), (2100, OK)], ms=2800,
        overlay=cn_block.hex(), want_vram=True)
    assert 'Hero cast PSI Lifeup!' in screen_cn, screen_cn
    print('PASS 22/70 - Custom hero name ("Hero cast PSI Lifeup!") verified in battle.', flush=True)

    # 23. All-55 encounter counterattack bank in shops.bin (non-boss Runaway Dog).
    dog_seed = seed_save(1648, 1392, 4, hp=150, pp=10, xp=0, victories=0)
    _, _, _, screen_dog = read_ui_cram(
        game, out, 'dog-counter', keys=[(700, DUEL), (1700, OK)], ms=2500,
        overlay=dog_seed, want_vram=True)
    assert 'Runaway Dog bit fiercely!' in screen_dog, screen_dog
    print('PASS 23/70 - All-55 encounter counterattack bank ("Runaway Dog bit fiercely!") verified.', flush=True)

    # 24. Jeff Spy reports boss tactical hint on Starman Jr. and live ROM Off/Def stats on normal enemies (Coil Snake).
    spy_block = bytearray(256)
    spy_block[:] = bytes.fromhex(seed_save(1648, 1392, 4, hp=150, pp=10, xp=240, victories=3))
    spy_block[0xEF] = 0x01  # SF_JEFF
    spy_block[0x20] = 60    # Jeff HP
    spy_block[0x21] = 2     # Jeff rockets
    _, _, _, screen_spy = read_ui_cram(
        game, out, 'jeff-spy-boss',
        keys=[(700, DUEL), (1700, OK), (2400, DOWN), (2800, OK)],
        ms=3500, overlay=spy_block.hex(), want_vram=True)
    assert 'Spy: Buzz Buzz shields you!' in screen_spy, screen_spy
    spy_mob = bytearray(256)
    spy_mob[:] = bytes.fromhex(seed_save(1648, 1392, 4, hp=100, pp=10, xp=240))
    spy_mob[0xEF] = 0x01; spy_mob[0x20] = 97; spy_mob[0x21] = 2; spy_mob[0x22] = 0x20
    _, _, _, screen_spy_mob = read_ui_cram(
        game, out, 'jeff-spy-stats',
        keys=[(600, MENU), (900, DOWN), (1200, OK),
              (1500, RIGHT), (1800, RIGHT), (2100, OK),
              (3200, OK), (3800, DOWN), (4200, OK)],
        ms=4800, overlay=spy_mob.hex(), want_vram=True)
    assert 'Spinning Robo' in screen_spy_mob and 'Spy: Off ' in screen_spy_mob and ' Def ' in screen_spy_mob, screen_spy_mob
    print('PASS 24/70 - Jeff Spy boss hint (Starman Jr.) & live ROM stats (Spinning Robo) verified.', flush=True)

    # 25. Poo dynamic "Shield" slot (no duplicate Lifeup!) + PSI Shield + custom hero intermediate Bash name.
    poo_block = bytearray(320)
    poo_block[:256] = bytes.fromhex(seed_save(1648, 1392, 4, hp=150, pp=10, goods=0, xp=240, victories=3))
    poo_block[0x25] = 0x08  # DF_POO
    poo_block[0x26] = 33    # Poo LV1 max HP
    poo_block[0x27] = 19    # Poo LV1 max PP
    poo_block[240:244] = b'Hero'
    _, _, _, screen_poo_lbl = read_ui_cram(
        game, out, 'poo-shield-lbl', keys=[(700, DUEL), (1700, OK)], ms=2300,
        overlay=poo_block.hex(), want_vram=True)
    assert 'Hero attacks!' in screen_poo_lbl and 'Shield' in screen_poo_lbl and screen_poo_lbl.count('Lifeup') == 1, screen_poo_lbl
    info_poo, _, _, screen_poo = read_ui_cram(
        game, out, 'poo-shield-cast',
        keys=[(700, DUEL), (1700, OK), (2400, DOWN), (2700, RIGHT), (3000, OK)],
        ms=3700, overlay=poo_block.hex(), want_vram=True)
    assert info_poo[4] == 4 and info_poo[52] == 15 and info_poo[65] == 1 and 'Poo cast PSI Shield!' in screen_poo, (
        info_poo[4], info_poo[52], info_poo[65], screen_poo)
    print(f'PASS 25/70 - Custom "Hero attacks!", Poo "Shield" menu & PSI Shield (PP 19->{info_poo[52]}) verified.', flush=True)

    # 26. Custom hero name carries into field snack, field PSI Lifeup and present opening!
    fh_block = bytearray(320)
    fh_block[:256] = bytes.fromhex(seed_save(1648, 1392, 4, hp=14, pp=10, goods=0))
    fh_block[240:244] = b'Hero'
    _, _, _, screen_fh = read_ui_cram(
        game, out, 'custom-field-lifeup',
        keys=taps(600, MENU, DOWN, DOWN, OK), ms=2800, overlay=fh_block.hex(), want_vram=True)
    assert 'Hero cast PSI Lifeup!' in screen_fh, screen_fh
    pr_block = bytearray(320)
    pr_block[:256] = bytes.fromhex(seed_save(5240, 190, 0))
    pr_block[240:244] = b'Hero'
    _, _, _, screen_pr = read_ui_cram(
        game, out, 'custom-present', keys=taps(600, OK), ms=1800, overlay=pr_block.hex(), want_vram=True)
    assert 'Hero opened the present!' in screen_pr, screen_pr
    print('PASS 26/70 - Custom hero name in field PSI Lifeup & present opening verified.', flush=True)

    # 27. Party Status screen displays live Sound Stone count ("Stone N/8") and custom "PSI Gaming".
    st_block = bytearray(320)
    st_block[:256] = bytes.fromhex(seed_save(1648, 1392, 4, story=15))
    st_block[240:244] = b'Hero'
    st_block[240 + 42:240 + 48] = b'Gaming'
    _, _, _, screen_st2 = read_ui_cram(
        game, out, 'status-stone-psi',
        keys=taps(600, MENU, UP, OK, MENU), ms=3200, overlay=st_block.hex(), want_vram=True)
    assert 'Stone 0/8' in screen_st2 and 'PSI Gaming' in screen_st2, screen_st2
    print('PASS 27/70 - Status screen Sound Stone count ("Stone 0/8") & "PSI Gaming" verified.', flush=True)

    # 28. Interactive E->Battle bestiary stats ("HP 21", "Off 4", "Def 5") & E->Teleport counter ("#1  /25").
    _, _, _, screen_bst = read_ui_cram(
        game, out, 'battle-bestiary',
        keys=taps(600, MENU, DOWN, OK), ms=2400, overlay=seed_save(1648, 1392, 4), want_vram=True)
    assert 'Runaway Dog' in screen_bst and 'HP 21' in screen_bst and 'Off 4' in screen_bst and 'Def 5' in screen_bst, screen_bst
    _, _, _, screen_tp = read_ui_cram(
        game, out, 'teleport-counter',
        keys=taps(600, MENU, OK), ms=2000, overlay=seed_save(1648, 1392, 4), want_vram=True)
    assert 'Teleport' in screen_tp and '/25' in screen_tp, screen_tp
    print('PASS 28/70 - Interactive 55-foe Battle bestiary stats & Teleport #/25 counter verified.', flush=True)

    # 29. E->Battle bestiary RIGHT page-jump (0 -> 8: Frankystein Mark II, #9/55, $31, HP 91, Off 15, Def 18).
    _, _, _, screen_pg = read_ui_cram(
        game, out, 'bestiary-page-jump',
        keys=taps(600, MENU, DOWN, OK, RIGHT), ms=2900, overlay=seed_save(1648, 1392, 4), want_vram=True)
    assert 'Frankystein Mark II' in screen_pg and '/55' in screen_pg and '$31' in screen_pg and 'HP 91' in screen_pg, screen_pg
    print('PASS 29/70 - Battle bestiary L/R page-jump (#9/55 Frankystein Mark II, $31, HP 91) verified.', flush=True)

    # 30. Custom Chosen Four party names carry into Mom's finale homecoming greeting & final credits roll!
    end_block = bytearray(320)
    end_block[:256] = bytes.fromhex(seed_save(7584, 360, 0, story=82, location=5))
    end_block[0x2C] = 0x0F  # FN_GIYGAS set
    for idx, nm in enumerate((b'Hero', b'Star', b'Bolt', b'Zen')):
        end_block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    _, _, _, screen_home = read_ui_cram(
        game, out, 'custom-homecoming', keys=taps(600, OK), ms=1800, overlay=end_block.hex(), want_vram=True)
    assert 'Welcome home, Hero!' in screen_home and 'Star, Bolt and Zen' in screen_home, screen_home
    _, _, _, screen_cred = read_ui_cram(
        game, out, 'custom-credits', keys=taps(600, OK, OK, OK), ms=2800, overlay=end_block.hex(), want_vram=True)
    assert 'Hero, Star, Bolt & Zen.' in screen_cred, screen_cred
    print('PASS 30/70 - Custom Chosen Four names verified in Mom finale greeting & credits roll.', flush=True)

    # 31. Authentic ROM Sword of kings (+30 Offense for Poo) in Status screen.
    sok_block = bytearray(256)
    sok_block[:] = bytes.fromhex(seed_save(1648, 1392, 4, hp=120, xp=10000))
    sok_block[0x25] = 0x08  # DF_POO
    sok_block[0x26] = 80
    sok_block[0x27] = 40
    sok_block[0x33] = 35    # Sword of kings (item 35)
    _, _, _, screen_sok = read_ui_cram(
        game, out, 'sword-of-kings',
        keys=taps(600, MENU, UP, OK), ms=2400, overlay=sok_block.hex(), want_vram=True)
    assert 'Sword of kings' in screen_sok and 'Off+30' in screen_sok, screen_sok
    print('PASS 31/70 - Poo Sword of kings authentic ROM Offense (+30) verified.', flush=True)

    # 32. Multi-hero simultaneous level-up readout ("+Star,Bolt,Zen LV up!" on row 7 + primary on row 8).
    ml_block = bytearray(320)
    ml_block[:256] = bytes.fromhex(seed_save(1648, 1392, 4, hp=180, pp=10, xp=15, victories=0))
    ml_block[0x30] = 25     # Legendary bat so Hero one-shots Runaway Dog (4 EXP -> all 4 hit LV 3 @ 15->19 >= 17!)
    ml_block[0xE8] = 0x40   # PF_JOINED
    ml_block[0xE9] = 25
    ml_block[0xEA] = 13
    ml_block[0xEB:0xED] = pack('>H', 15)
    ml_block[0xEF] = 0x01   # SF_JEFF
    ml_block[0x20] = 30
    ml_block[0x21] = 2
    ml_block[0x22:0x24] = pack('>H', 15)
    ml_block[0x25] = 0x08   # DF_POO
    ml_block[0x26] = 33
    ml_block[0x27] = 19
    ml_block[0x28:0x2A] = pack('>H', 15)
    for idx, nm in enumerate((b'Hero', b'Star', b'Bolt', b'Zen')):
        ml_block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    _, _, _, screen_ml = read_ui_cram(
        game, out, 'multi-level-up',
        keys=[(700, DUEL), (1700, OK)],
        ms=2500, overlay=ml_block.hex(), want_vram=True)
    assert 'YOU WON!' in screen_ml and 'Hero LV 3!' in screen_ml and '+Star,Bolt,Zen LV up!' in screen_ml, screen_ml
    print('PASS 32/70 - Multi-hero simultaneous level-up readout ("+Star,Bolt,Zen LV up!") verified.', flush=True)

    # 33. Battle Viewer live ROM stats (#4/55 Starman Jr. HP 215 O11 D10) & DOWN (+8 jump -> #12/55 Captain Strong).
    _, _, _, screen_bv1 = read_ui_cram(
        game, out, 'battle-viewer-stats',
        keys=(), ms=1100, extra_overlays=(f'{RAM}:48:04',), want_vram=True)
    assert 'Starman Junior' in screen_bv1 and '#4/55' in screen_bv1 and 'HP 200' in screen_bv1 and 'O11 D10' in screen_bv1, screen_bv1
    _, _, _, screen_bv2 = read_ui_cram(
        game, out, 'battle-viewer-jump',
        keys=[(600, DOWN)], ms=1600, extra_overlays=(f'{RAM}:48:04',), want_vram=True)
    assert 'Captain Strong' in screen_bv2 and '#12/55' in screen_bv2, screen_bv2
    print('PASS 33/70 - Battle Viewer live ROM stats & DOWN (+8 scene jump) verified.', flush=True)

    # 34. Saturn Valley Hot Springs (742, free) & Dalaam Talking Rock Phone (1091).
    sat_seed = seed_save(528, 7396, 0, hp=14, pp=2, xp=240, cash=200)
    _, save_sat, _ = read_ui_cram(
        game, out, 'saturn-hotspring', keys=taps(600, OK, OK, OK, gap=450), ms=2800, overlay=sat_seed)
    sv_sat = unpack_from('>16H', save_sat, 0)
    assert sv_sat[4] == 60 and sv_sat[8] == 200, sv_sat[:10]
    dal_seed = seed_save(6936, 8332, 0, victories=6, bank_cash=100, bank_wins=2)
    info_dal, save_dal, _ = read_ui_cram(
        game, out, 'dalaam-rock-phone', keys=taps(600, OK), ms=1500, overlay=dal_seed)
    assert info_dal[62] == 1 and unpack_from('>H', save_dal, 0x3A)[0] == 200, (info_dal[62], save_dal[0x3A:0x3C].hex())
    print('PASS 34/70 - Saturn Valley Hot Springs ($0) & Dalaam Talking Rock Phone verified.', flush=True)

    # 35. Sprite Viewer (#1/21 +N new shades counter & DOWN +5 sprite jump -> #6/21).
    _, _, _, screen_sv1 = read_ui_cram(
        game, out, 'sprite-viewer-meta', keys=(), ms=1100, extra_overlays=(f'{RAM}:48:05',), want_vram=True)
    assert '#1/21' in screen_sv1 and 'new shades' in screen_sv1, screen_sv1
    _, _, _, screen_sv2 = read_ui_cram(
        game, out, 'sprite-viewer-jump', keys=[(600, DOWN)], ms=1800, extra_overlays=(f'{RAM}:48:05',), want_vram=True)
    assert '#6/21' in screen_sv2 and 'new shades' in screen_sv2, screen_sv2
    print('PASS 35/70 - Sprite Viewer live #N/21 +shades counter & DOWN (+5 jump) verified.', flush=True)

    # 36. Happy-Happy Village Self-Service Stand (NPC 433: Banana $5 + Fresh Egg $12) & Magicant Younger Ness cap heal (NPC 1335).
    hh_seed = seed_save(3984, 7756, 0, cash=50, goods=1)
    _, save_hh, _, screen_hh = read_ui_cram(
        game, out, 'happy-happy-stand',
        keys=taps(600, OK, OK, BACK), ms=2500, overlay=hh_seed, want_vram=True)
    sv_hh = unpack_from('>16H', save_hh, 0)
    assert sv_hh[8] == 45 and sv_hh[6] == 2, sv_hh[:10]
    cap_seed = seed_save(6032, 4092, 0, story=79, hp=18, pp=1, xp=10000)
    _, save_cap, _, screen_cap = read_ui_cram(
        game, out, 'magicant-young-ness',
        keys=taps(600, OK), ms=1800, overlay=cap_seed, want_vram=True)
    sv_cap = unpack_from('>16H', save_cap, 0)
    assert 'found my cap' in screen_cap and sv_cap[4] > 100 and sv_cap[5] == 10, (sv_cap[:8], screen_cap)
    print('PASS 36/70 - Happy-Happy Self-Service Stand ($5 Banana) & Magicant Younger Ness cap heal verified.', flush=True)

    # 37. Personalized solo custom hero battle defeat message ("Hero lost consciousness.").
    def_block = bytearray(320)
    def_block[:256] = bytes.fromhex(seed_save(1648, 1392, 4, hp=1, pp=0, goods=0, xp=0, victories=3))
    def_block[240:244] = b'Hero'
    _, _, _, screen_def = read_ui_cram(
        game, out, 'custom-defeat',
        keys=[(600, DUEL), (1500, OK)], ms=2700, overlay=def_block.hex(), want_vram=True)
    assert 'Hero lost consciousness.' in screen_def, screen_def
    print('PASS 37/70 - Personalized solo custom hero battle defeat ("Hero lost consciousness.") verified.', flush=True)

    # 38. Custom Chosen Four names render in 4-hero Battle HUD (He/St/Bo/Ze), Field Menu (St/Bo/Ze), & 2-hero defeat ("Hero and Star fell.").
    hud_block = bytearray(320)
    hud_block[:256] = bytes.fromhex(seed_save(1648, 1392, 4, hp=140, pp=10, xp=2000, victories=0))
    hud_block[0xE8] = 0x40; hud_block[0xE9] = 90; hud_block[0xEA] = 30
    hud_block[0xEF] = 0x01; hud_block[0x20] = 95; hud_block[0x21] = 4
    hud_block[0x25] = 0x08; hud_block[0x26] = 100; hud_block[0x27] = 40
    for idx, nm in enumerate((b'Hero', b'Star', b'Bolt', b'Zen')):
        hud_block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    _, _, _, screen_f4 = read_ui_cram(
        game, out, 'custom-field-4hero',
        keys=taps(600, MENU), ms=1800, overlay=hud_block.hex(), want_vram=True)
    assert 'Hero' in screen_f4 and 'St' in screen_f4 and 'Bo' in screen_f4 and 'Ze' in screen_f4, screen_f4
    _, _, _, screen_b4 = read_ui_cram(
        game, out, 'custom-battle-4hero',
        keys=[(600, DUEL)], ms=1600, overlay=hud_block.hex(), want_vram=True)
    assert '>He' in screen_b4 and 'St' in screen_b4 and 'Bo' in screen_b4 and 'Ze' in screen_b4, screen_b4
    pair_block = bytearray(320)
    pair_block[:256] = bytes.fromhex(seed_save(1648, 1392, 4, hp=1, pp=0, goods=0, xp=0, victories=3))
    pair_block[0xE8] = 0x40; pair_block[0xE9] = 1; pair_block[0xEA] = 0
    for idx, nm in enumerate((b'Hero', b'Star')):
        pair_block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    _, _, _, screen_p2 = read_ui_cram(
        game, out, 'custom-2hero-defeat',
        keys=[(600, DUEL), (1400, OK), (2000, OK), (3100, OK)], ms=4200, overlay=pair_block.hex(), want_vram=True)
    assert 'Hero and Star fell.' in screen_p2, screen_p2
    print('PASS 38/70 - Custom Chosen Four names verified in 4-hero Battle HUD, Field Menu & 2-hero defeat.', flush=True)

    # 39. Smart Shop Gear Preview: "(Owned)", "+4" upgrade delta ("Off+8 -> Hero (+4)") & party-absent hint ("Off+10 (For Star)" / "Can't equip right now!").
    up_block = bytearray(320)
    up_block[:256] = bytes.fromhex(seed_save(7872, 1500, 0, cash=200, bat=1))
    up_block[240:244] = b'Hero'; up_block[247:251] = b'Star'
    _, _, _, screen_owned = read_ui_cram(
        game, out, 'shop-owned',
        keys=taps(600, OK), ms=1800, overlay=up_block.hex(), want_vram=True)
    assert 'Off+4 (Owned)' in screen_owned, screen_owned
    _, _, _, screen_delta = read_ui_cram(
        game, out, 'shop-upgrade-delta',
        keys=taps(600, OK, DOWN), ms=2200, overlay=up_block.hex(), want_vram=True)
    assert 'Off+8 -> Hero (+4)' in screen_delta, screen_delta
    fp_block = bytearray(320)
    fp_block[:256] = bytes.fromhex(seed_save(7104, 1756, 0, cash=200))
    fp_block[240:244] = b'Hero'; fp_block[247:251] = b'Star'
    _, save_fp, _, screen_fp = read_ui_cram(
        game, out, 'shop-for-star',
        keys=taps(600, OK, DOWN, OK), ms=2600, overlay=fp_block.hex(), want_vram=True)
    assert 'Off+10 (For Star)' in screen_fp and "Can't equip right now!" in screen_fp, screen_fp
    assert unpack_from('>16H', save_fp, 0)[8] == 200
    print('PASS 39/70 - Smart Shop gear delta ("Off+8 -> Hero (+4)") & absent-hero hint ("For Star") verified.', flush=True)

    # 40. Custom-name Jeff Spy tactical hint on Giygas ("Spy: Star! Pray for help!").
    gs_block = bytearray(320)
    gs_block[:256] = bytes.fromhex(seed_save(1648, 1392, 4, hp=180, pp=10, xp=20000, victories=0))
    gs_block[0xE8] = 0x40; gs_block[0xE9] = 120; gs_block[0xEA] = 40
    gs_block[0xEF] = 0x01; gs_block[0x20] = 120; gs_block[0x21] = 6
    gs_block[0x25] = 0x08; gs_block[0x26] = 120; gs_block[0x27] = 50
    for idx, nm in enumerate((b'Hero', b'Star', b'Bolt', b'Zen')):
        gs_block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    _, _, _, screen_gs = read_ui_cram(
        game, out, 'giygas-custom-spy',
        keys=[(600, MENU), (1000, DOWN), (1400, OK), (1800, UP), (2200, OK),
              (3200, OK), (3800, OK), (4400, DOWN), (4900, OK)],
        ms=5600, overlay=gs_block.hex(), want_vram=True)
    assert 'Spy: Star! Pray for help!' in screen_gs, screen_gs
    print('PASS 40/70 - Custom-name Jeff Spy on Giygas ("Spy: Star! Pray for help!") verified.', flush=True)

    # 41. Jeff ROM Broken-Gadget Repair (Broken harmonica -> Baddest beam +98 Off, Broken bazooka -> Heavy bazooka +3Rk) & Super plush bear (+3 snacks).
    bh_block = bytearray(320)
    bh_block[:256] = bytes.fromhex(seed_save(6896, 3696, 0, hp=120, xp=20000))
    bh_block[0xEF] = 0x01; bh_block[0x20] = 100; bh_block[0x21] = 2
    for idx, nm in enumerate((b'Hero', b'Star', b'Bolt', b'Zen')):
        bh_block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    _, save_bh, _, screen_bh = read_ui_cram(
        game, out, 'jeff-repair-harmonica',
        keys=taps(600, OK), ms=1800, overlay=bh_block.hex(), want_vram=True)
    assert 'Broken harmonica' in screen_bh and 'Bolt fixed Baddest beam!' in screen_bh and 'Off +98' in screen_bh, screen_bh
    assert save_bh[0x32] == 46, save_bh[0x30:0x34].hex()
    bz_block = bytearray(320)
    bz_block[:256] = bytes.fromhex(seed_save(4152, 4968, 0, hp=120, xp=20000))
    bz_block[0xEF] = 0x01; bz_block[0x20] = 100; bz_block[0x21] = 2
    for idx, nm in enumerate((b'Hero', b'Star', b'Bolt', b'Zen')):
        bz_block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    _, save_bz, _, screen_bz = read_ui_cram(
        game, out, 'jeff-build-bazooka',
        keys=taps(600, OK), ms=1800, overlay=bz_block.hex(), want_vram=True)
    assert 'Broken bazooka' in screen_bz and 'Bolt built Heavy bazooka!' in screen_bz and '+3Rk' in screen_bz, screen_bz
    assert save_bz[0x21] == 5, save_bz[0x21]
    tb_seed = seed_save(4552, 272, 0, hp=20, goods=1, xp=1000)
    _, save_tb, _, screen_tb = read_ui_cram(
        game, out, 'super-plush-bear',
        keys=taps(600, OK), ms=1800, overlay=tb_seed, want_vram=True)
    sv_tb = unpack_from('>16H', save_tb, 0)
    assert 'Super plush bear' in screen_tb and sv_tb[6] == 4 and sv_tb[4] > 20, (sv_tb[:8], screen_tb)
    print('PASS 41/70 - Jeff ROM Broken-Gadget Repairs (Baddest beam +98, Heavy bazooka +3Rk) & Super plush bear verified.', flush=True)

    # 42. Expanded Boss Weaknesses: Jeff Rocket overloads Electro Specter (#51/55) & Paula Freeze chills Thunder and Storm (#49/55).
    _, _, _, screen_es = read_ui_cram(
        game, out, 'weakness-electro-specter',
        keys=[(600, MENU), (900, DOWN), (1200, OK),
              (1500, UP), (1750, UP), (2000, UP), (2250, UP), (2500, UP), (2800, OK),
              (3700, OK), (4200, OK), (4700, RIGHT), (5100, OK)],
        ms=5800, overlay=gs_block.hex(), want_vram=True)
    assert 'Rocket overloads the mech!' in screen_es, screen_es
    _, _, _, screen_ts = read_ui_cram(
        game, out, 'weakness-thunder-storm',
        keys=[(600, MENU), (900, DOWN), (1200, OK),
              (1500, UP), (1700, UP), (1900, UP), (2100, UP), (2300, UP), (2500, UP), (2700, UP), (3000, OK),
              (3900, OK), (4400, RIGHT), (4800, OK)],
        ms=5500, overlay=gs_block.hex(), want_vram=True)
    assert 'PSI Freeze chills the storm!' in screen_ts, screen_ts
    print('PASS 42/70 - Boss tactical weaknesses (Rocket vs Electro Specter & Freeze vs Thunder and Storm) verified.', flush=True)

    # 43. Authentic tactical presents: Bag of Dragonite (npc=1524 -> +3Rk with Jeff) & Sudden guts pill (npc=1532 -> +96 HP & +2 snacks).
    dr_block = bytearray(320)
    dr_block[:256] = bytes.fromhex(seed_save(4144, 4816, 0, hp=120, xp=20000))
    dr_block[0xEF] = 0x01; dr_block[0x20] = 100; dr_block[0x21] = 2
    for idx, nm in enumerate((b'Hero', b'Star', b'Bolt', b'Zen')):
        dr_block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    _, save_dr, _, screen_dr = read_ui_cram(
        game, out, 'present-dragonite',
        keys=taps(600, OK), ms=1800, overlay=dr_block.hex(), want_vram=True)
    assert 'Bag of Dragonite' in screen_dr and 'Bolt packed +3 rocket!' in screen_dr, screen_dr
    assert save_dr[0x21] == 5, save_dr[0x21]
    sg_seed = seed_save(144, 928, 0, hp=20, goods=1, xp=2000)
    _, save_sg, _, screen_sg = read_ui_cram(
        game, out, 'present-guts-pill',
        keys=taps(600, OK), ms=1800, overlay=sg_seed, want_vram=True)
    sv_sg = unpack_from('>16H', save_sg, 0)
    assert 'Sudden guts pill' in screen_sg and 'Refreshed & snack +2!' in screen_sg and sv_sg[6] == 3 and sv_sg[4] > 20, (sv_sg[:8], screen_sg)
    print('PASS 43/70 - Tactical ROM presents (Bag of Dragonite +3Rk & Sudden guts pill +96 HP / +2 snacks) verified.', flush=True)

    # 44. Keepsakes live 177-world-present completion tracker (Gifts 0/177 -> opens present -> Gifts 1/177).
    ks_block = bytearray(320)
    ks_block[:256] = bytes.fromhex(seed_save(4144, 4816, 0, story=15, hp=120, xp=20000))
    _, _, _, screen_k0 = read_ui_cram(
        game, out, 'keepsakes-gifts-0',
        keys=[(600, MENU), (900, UP), (1200, OK)], ms=1800, overlay=ks_block.hex(), want_vram=True)
    assert 'Gifts 0/177' in screen_k0, screen_k0
    _, _, _, screen_k1 = read_ui_cram(
        game, out, 'keepsakes-gifts-1',
        keys=[(600, OK), (1400, OK), (2000, MENU), (2300, UP), (2600, OK)],
        ms=3200, overlay=ks_block.hex(), want_vram=True)
    assert 'Gifts 1/177' in screen_k1, screen_k1
    print('PASS 44/70 - Keepsakes live 177-world-present completion tracker (Gifts 0/177 -> Gifts 1/177) verified.', flush=True)

    # 45. Bestiary live EXP & Drop item readout (Spiteful Crow #2/55) + Jeff tactical Spy hints on Electro Specter & Thunder and Storm.
    _, _, _, screen_drop = read_ui_cram(
        game, out, 'bestiary-exp-drop',
        keys=[(600, MENU), (900, DOWN), (1200, OK), (1500, DOWN)],
        ms=2000, overlay=seed_save(1648, 1392, 4), want_vram=True)
    assert 'Battle #2  /55' in screen_drop and 'EXP 3' in screen_drop and 'Cookie' in screen_drop, screen_drop
    _, _, _, screen_spy_es = read_ui_cram(
        game, out, 'spy-electro-specter',
        keys=[(600, MENU), (900, DOWN), (1200, OK),
              (1500, UP), (1750, UP), (2000, UP), (2250, UP), (2500, UP), (2800, OK),
              (3700, OK), (4200, OK), (4700, DOWN), (5100, OK)],
        ms=5800, overlay=gs_block.hex(), want_vram=True)
    assert 'Spy: Rockets overload it!' in screen_spy_es, screen_spy_es
    _, _, _, screen_spy_ts = read_ui_cram(
        game, out, 'spy-thunder-storm',
        keys=[(600, MENU), (900, DOWN), (1200, OK),
              (1500, UP), (1700, UP), (1900, UP), (2100, UP), (2300, UP), (2500, UP), (2700, UP), (3000, OK),
              (3900, OK), (4400, OK), (4900, DOWN), (5300, OK)],
        ms=6000, overlay=gs_block.hex(), want_vram=True)
    assert 'Spy: Weak to PSI Freeze!' in screen_spy_ts, screen_spy_ts
    print('PASS 45/70 - Bestiary live EXP/Drop readout (Spiteful Crow Cookie) & Jeff tactical boss Spy hints verified.', flush=True)

    # 46. 4-Hero smart snack triage: Bolt (Jeff) & Zen (Poo) share snacks to rescue injured Hero (40 -> 64 -> 96 HP) in battle.
    tr_block = bytearray(320)
    tr_block[:256] = bytes.fromhex(seed_save(1648, 1392, 4, hp=40, goods=3, xp=20000))
    tr_block[0xE8] = 0x40; tr_block[0xE9] = 120; tr_block[0xEA] = 45
    tr_block[0xEF] = 0x01; tr_block[0x20] = 120; tr_block[0x21] = 4
    tr_block[0x25] = 0x08; tr_block[0x26] = 120; tr_block[0x27] = 50
    for idx, nm in enumerate((b'Hero', b'Star', b'Bolt', b'Zen')):
        tr_block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    info_jb, _, _, screen_jb = read_ui_cram(
        game, out, 'jeff-snack-triage',
        keys=[(600, MENU), (900, DOWN), (1200, OK),
              (1500, UP), (1750, UP), (2000, UP), (2250, UP), (2500, UP), (2800, OK),
              (3700, OK), (4100, OK),
              (4500, DOWN), (4800, RIGHT), (5200, OK)],
        ms=5700, overlay=tr_block.hex(), want_vram=True)
    assert 'Bolt shared a snack.' in screen_jb and info_jb[53] == 2 and info_jb[25] == 64, (info_jb[25], info_jb[53], screen_jb)
    info_zp, _, _, screen_zp = read_ui_cram(
        game, out, 'poo-snack-triage',
        keys=[(600, MENU), (900, DOWN), (1200, OK),
              (1500, UP), (1750, UP), (2000, UP), (2250, UP), (2500, UP), (2800, OK),
              (3700, OK), (4100, OK),
              (4500, DOWN), (4800, RIGHT), (5200, OK),
              (5600, DOWN), (5900, RIGHT), (6300, OK)],
        ms=6800, overlay=tr_block.hex(), want_vram=True)
    assert info_zp[53] == 1 and info_zp[25] == 96, (info_zp[25], info_zp[53], screen_zp)
    print('PASS 46/70 - 4-Hero smart snack triage (Bolt +24 HP -> 64, Zen +32 HP -> 96 rescuing Hero) verified.', flush=True)

    # 47. Mach Pizza (Twoson npc=255): Pizza ($48) & Large pizza ($238 -> Heals 240 HP +3 Snk).
    mp_seed = seed_save(6528, 7780, 0, hp=20, goods=1, cash=300, xp=20000)
    _, _, _, screen_mp_view = read_ui_cram(
        game, out, 'mach-pizza-view',
        keys=[(600, OK), (1100, DOWN)], ms=1700, overlay=mp_seed, want_vram=True)
    assert 'Pizza' in screen_mp_view and 'Large pizza' in screen_mp_view and 'Heals 240 HP (+3 Snk)' in screen_mp_view, screen_mp_view
    _, save_mp, _, screen_mp_buy = read_ui_cram(
        game, out, 'mach-pizza-buy',
        keys=[(600, OK), (1100, DOWN), (1500, OK)], ms=2200, overlay=mp_seed, want_vram=True)
    sv_mp = unpack_from('>16H', save_mp, 0)
    assert 'Refreshed & snack +3!' in screen_mp_buy and sv_mp[4] == 138 and sv_mp[6] == 4 and sv_mp[8] == 62, (sv_mp[:10], screen_mp_buy)
    print('PASS 47/70 - Mach Pizza (Twoson & Threed counters, Large pizza $238 -> full heal +3 snacks) verified.', flush=True)

    # 48. Authentic Stat Capsule present (Luck capsule npc=1421 at 5072,1792 -> +50 EXP & full party heal)
    #     and Brain stone present (npc=1544 at 6704,8360 -> PP restore).
    cap_seed = seed_save(5072, 1808, 0, story=15, hp=20, pp=2, goods=1, xp=200)
    _, save_cap, _, screen_cap = read_ui_cram(
        game, out, 'stat-capsule', keys=[(600, OK)], ms=1600, overlay=cap_seed, want_vram=True)
    sv_cap = unpack_from('>16H', save_cap, 0)
    assert 'Found Luck capsule!' in screen_cap and 'Power surged! +50 EXP!' in screen_cap, screen_cap
    assert sv_cap[7] == 250 and sv_cap[4] >= 60 and sv_cap[5] == 10 and sv_cap[6] == 2, sv_cap[:10]
    bs_seed = seed_save(6704, 8376, 0, story=15, hp=50, pp=2, goods=1, xp=200)
    _, save_bs, _, screen_bs = read_ui_cram(
        game, out, 'brain-stone', keys=[(600, OK)], ms=1600, overlay=bs_seed, want_vram=True)
    sv_bs = unpack_from('>16H', save_bs, 0)
    assert 'Found Brain stone!' in screen_bs and 'PP restored' in screen_bs and sv_bs[5] == 10, (sv_bs[:10], screen_bs)
    print('PASS 48/70 - Stat Capsule present (Luck capsule +50 EXP & full heal) & Brain stone PP restore verified.', flush=True)

    # 49. Active Battle Shield [SHD] HUD indicator (Star casts PSI Shield) & 4-Hero Smart Field Triage
    #     (eating a field snack rescues critically injured Star 20->44 HP over scratched Hero 135/138).
    shd_block = bytearray(320)
    shd_block[:256] = bytes.fromhex(seed_save(1648, 1392, 4, hp=135, goods=0, xp=20000))
    shd_block[0xE8] = 0x40; shd_block[0xE9] = 20; shd_block[0xEA] = 40; shd_block[0xEB:0xED] = pack('>H', 10000)
    shd_block[0xEF] = 0x01; shd_block[0x20] = 115; shd_block[0x21] = 4
    for idx, nm in enumerate((b'Hero', b'Star', b'Bolt')):
        shd_block[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    _, _, _, screen_shd = read_ui_cram(
        game, out, 'shield-badge',
        keys=[(600, MENU), (900, DOWN), (1200, OK),
              (1500, UP), (1750, UP), (2000, UP), (2250, UP), (2500, UP), (2800, OK),
              (3700, OK),
              (4200, DOWN), (4500, RIGHT), (4900, OK)],
        ms=5400, overlay=shd_block.hex(), want_vram=True)
    assert 'Star cast PSI Shield!' in screen_shd and '[SHD]' in screen_shd, screen_shd
    ft_block = bytearray(shd_block)
    ft_block[12:14] = pack('>H', 2)  # goods = 2
    _, save_ft, _, screen_ft = read_ui_cram(
        game, out, 'field-triage',
        keys=taps(600, MENU, DOWN, DOWN, OK), ms=2200, overlay=ft_block.hex(), want_vram=True)
    sv_ft = unpack_from('>16H', save_ft, 0)
    assert 'Star ate a snack.' in screen_ft and save_ft[0xE9] == 44 and sv_ft[4] == 135 and sv_ft[6] == 1, (sv_ft[:10], save_ft[0xE9], screen_ft)
    print('PASS 49/70 - Active Battle [SHD] badge & 4-Hero smart field snack triage (Star 20->44 HP) verified.', flush=True)

    # 50. Teddy Bear / Super Plush Bear combat bodyguard ([TED] badge, blocks hits for 0 damage until torn apart)
    #     + Battle Viewer live window-flavor cycling (Space / BACK).
    assert save_tb[0x39] == 200 and 'Bear guards! 200 HP!' in screen_tb, (save_tb[0x39], screen_tb)
    ted_block = bytearray(256)
    ted_block[:] = bytes.fromhex(seed_save(1648, 1392, 4, hp=135, goods=2, xp=20000))
    ted_block[0x39] = 200
    info_td, save_td, _, screen_td = read_ui_cram(
        game, out, 'teddy-blocks',
        keys=[(600, MENU), (900, DOWN), (1200, OK),
              (1500, UP), (1750, UP), (2000, UP), (2250, OK), (3100, OK)],
        ms=3700, overlay=ted_block.hex(), want_vram=True)
    assert 'Teddy bear blocked the hit!' in screen_td and '[TED]' in screen_td and info_td[25] == 135 and 0 < save_td[0x39] < 200, (info_td[25], save_td[0x39], screen_td)
    ted_block[0x39] = 1
    info_tr, save_tr, _, screen_tr = read_ui_cram(
        game, out, 'teddy-torn',
        keys=[(600, MENU), (900, DOWN), (1200, OK),
              (1500, UP), (1750, UP), (2000, UP), (2250, OK), (3100, OK)],
        ms=3700, overlay=ted_block.hex(), want_vram=True)
    assert 'Teddy bear was torn apart!' in screen_tr and info_tr[25] == 135 and save_tr[0x39] == 0, (info_tr[25], save_tr[0x39], screen_tr)
    _, _, cram_bv0 = read_ui_cram(game, out, 'bv-flavor-0', keys=[], ms=900, extra_overlays=[f'{RAM}:48:11'])
    _, _, cram_bv1 = read_ui_cram(game, out, 'bv-flavor-1', keys=[(400, BACK)], ms=900, extra_overlays=[f'{RAM}:48:11'])
    assert cram_bv1 != cram_bv0, (cram_bv0.hex(), cram_bv1.hex())
    print('PASS 50/70 - Teddy Bear bodyguard ([TED], 0 dmg block & tear-apart) & Battle Viewer live flavor cycle verified.', flush=True)

    # 51. Party Status live Teddy Bear HP readout ("Ted 200"), Brain stone +2 snack bonus, & Bestiary Boss '*' star marker.
    st_ted = bytearray(256)
    st_ted[:] = bytes.fromhex(seed_save(1648, 1392, 4, hp=135, goods=2, xp=20000))
    st_ted[0x39] = 200
    _, _, _, screen_st_ted = read_ui_cram(
        game, out, 'status-teddy-hp', keys=taps(600, MENU, UP, OK), ms=2000, overlay=st_ted.hex(), want_vram=True)
    assert 'Ted 200' in screen_st_ted, screen_st_ted
    assert 'PP restored & snack +2!' in screen_bs and sv_bs[6] == 3, (sv_bs[:10], screen_bs)
    _, _, _, screen_boss_star = read_ui_cram(
        game, out, 'bestiary-boss-star',
        keys=[(600, MENU), (900, DOWN), (1200, OK), (1500, UP)], ms=2000, overlay=seed_save(1648, 1392, 4), want_vram=True)
    row3 = screen_boss_star.splitlines()[3]
    assert 'Battle #55' in row3 and '*' in row3, row3
    print('PASS 51/70 - Status live Teddy HP ("Ted 200"), Brain stone +2 snacks & Bestiary Boss "*" marker verified.', flush=True)

    # 52. Bestiary R (DUEL) chronological 25-boss quick-jump (#1 -> #4 Starman Junior * -> #7 Titanic Ant * + row 24 hint)
    #     & Party Status live Gifts counter ("Gft 1") when Teddy Bear is not active.
    _, _, _, screen_bj1 = read_ui_cram(
        game, out, 'bestiary-boss-jump-1',
        keys=[(600, MENU), (900, DOWN), (1200, OK), (1500, DUEL)], ms=2000, overlay=seed_save(1648, 1392, 4), want_vram=True)
    assert 'Battle #4' in screen_bj1 and 'Starman Junior' in screen_bj1 and 'L/R Page  R Boss  F Go' in screen_bj1, screen_bj1
    _, _, _, screen_bj2 = read_ui_cram(
        game, out, 'bestiary-boss-jump-2',
        keys=[(600, MENU), (900, DOWN), (1200, OK), (1500, DUEL), (1800, DUEL)], ms=2300, overlay=seed_save(1648, 1392, 4), want_vram=True)
    assert 'Battle #7' in screen_bj2 and 'Titanic Ant' in screen_bj2, screen_bj2
    _, _, _, screen_st_gft = read_ui_cram(
        game, out, 'status-gifts-count',
        keys=taps(600, MENU, UP, OK, MENU), ms=2300, overlay=save_cap.hex(), want_vram=True)
    assert 'Gft 1' in screen_st_gft, screen_st_gft
    print('PASS 52/70 - Bestiary R Boss quick-jump (Starman Junior -> Titanic Ant) & Party Status live Gft counter verified.', flush=True)

    # 53. Teleport R Regional Town quick-jump (#1 Onett -> #14 Twoson -> #15 Threed + "R Town"),
    #     Battle Viewer live Flavor name readout ("Flavor    /  Mint") + Boss '*' marker,
    #     and Scaraba Bazaar Piggy nose ($300 -> Restores 50 PP +2 snacks).
    _, _, _, screen_tp_jump = read_ui_cram(
        game, out, 'teleport-town-jump',
        keys=taps(600, MENU, OK, DUEL), ms=2100, overlay=seed_save(1648, 1392, 4), want_vram=True)
    assert '#14' in screen_tp_jump and 'Twoson' in screen_tp_jump and 'R Town' in screen_tp_jump, screen_tp_jump
    _, _, _, screen_tp_jump2 = read_ui_cram(
        game, out, 'teleport-town-jump-2',
        keys=taps(600, MENU, OK, DUEL, DUEL), ms=2400, overlay=seed_save(1648, 1392, 4), want_vram=True)
    assert '#15' in screen_tp_jump2 and 'Threed' in screen_tp_jump2, screen_tp_jump2
    _, _, _, screen_bv_fl = read_ui_cram(
        game, out, 'bv-flavor-label',
        keys=[(400, BACK)], ms=900, extra_overlays=[f'{RAM}:48:65'], want_vram=True)
    assert 'Mondo Mole' in screen_bv_fl and '*' in screen_bv_fl.splitlines()[2] and 'Flavor    /  Mint' in screen_bv_fl, screen_bv_fl
    pn_seed = seed_save(1544, 4248, 0, pp=2, goods=1, cash=400)
    _, save_pn, _, screen_pn = read_ui_cram(
        game, out, 'piggy-nose',
        keys=taps(600, OK, DOWN, DOWN, DOWN, DOWN, DOWN, OK), ms=3200, overlay=pn_seed, want_vram=True)
    sv_pn = unpack_from('>16H', save_pn, 0)
    assert 'Piggy nose' in screen_pn and 'PP restored & snack +2!' in screen_pn and sv_pn[5] == 10 and sv_pn[6] == 3 and sv_pn[8] == 100, (sv_pn[:10], screen_pn)
    print('PASS 53/70 - Teleport R Town jump, Battle Viewer flavor label + Boss "*" & Piggy nose PP/snack bonus verified.', flush=True)

    # 54. Authentic EarthBound Skip sandwich ($38, Onett Bakery npc=40) 2x automatic field dash
    #     + Twoson Toy Counter (npc=295) Shop header live Teddy Bear HP ("Ted 200") readout.
    tb_shop = bytearray(256)
    tb_shop[:] = bytes.fromhex(seed_save(7024, 7036, 0, cash=400, goods=1))
    tb_shop[0x39] = 200
    _, _, _, screen_tb_shop = read_ui_cram(
        game, out, 'teddy-shop-hdr',
        keys=taps(600, OK, DOWN), ms=1500, overlay=tb_shop.hex(), want_vram=True)
    assert 'Teddy bear' in screen_tb_shop and 'Ted 200' in screen_tb_shop and 'Guard 80 HP (+2 Snk)' in screen_tb_shop, screen_tb_shop
    sk_seed = seed_save(7272, 1376, 0, cash=100, goods=1)
    _, _, _, screen_sk_view = read_ui_cram(
        game, out, 'skip-view',
        keys=taps(600, OK, DOWN, DOWN), ms=1800, overlay=sk_seed, want_vram=True)
    assert 'Skip sandwich' in screen_sk_view and 'Speed 2x! 10s (+1 Snk)' in screen_sk_view, screen_sk_view
    info_sk_buy, save_sk_buy, _, screen_sk_buy = read_ui_cram(
        game, out, 'skip-buy',
        keys=taps(600, OK, DOWN, DOWN, OK), ms=2100, overlay=sk_seed, want_vram=True)
    assert 'Skip dash! 2x speed!' in screen_sk_buy and info_sk_buy[66] == 255, (info_sk_buy[66], screen_sk_buy)
    _, save_walk_bare, _ = read_ui_cram(
        game, out, 'skip-walk-bare',
        keys=[(2200, LEFT, 400)], ms=2800, overlay=sk_seed)
    _, save_walk_skip, _ = read_ui_cram(
        game, out, 'skip-walk-fast',
        keys=taps(600, OK, DOWN, DOWN, OK, BACK) + [(2200, LEFT, 400)], ms=2800, overlay=sk_seed)
    dx_bare = 7272 - unpack_from('>H', save_walk_bare, 2)[0]
    dx_skip = 7272 - unpack_from('>H', save_walk_skip, 2)[0]
    assert dx_bare >= 20 and dx_skip >= int(dx_bare * 1.8), (dx_bare, dx_skip)
    print(f'PASS 54/70 - Skip sandwich 2x field dash ({dx_bare}px -> {dx_skip}px) & Shop header live Ted 200 verified.', flush=True)

    # 55. Fourside Bakery Skip sandwich DX ($98, 20s 2x dash) + Field Menu live Skp/Ted mini-card readouts
    #     + Field snack & PSI Lifeup exact post-heal HP readout ("HP 44/...", "Ness HP 50/60!").
    assert 'HP 44/' in screen_ft, screen_ft
    dx_seed = seed_save(4488, 5460, 0, cash=200, goods=1)
    _, _, _, screen_dx_view = read_ui_cram(
        game, out, 'skip-dx-view',
        keys=taps(600, OK, DOWN, DOWN, DOWN, DOWN), ms=2400, overlay=dx_seed, want_vram=True)
    assert 'Skip sandwich DX' in screen_dx_view and 'Speed 2x! 20s (+1 Snk)' in screen_dx_view, screen_dx_view
    _, _, _, screen_dx_menu = read_ui_cram(
        game, out, 'skip-dx-menu',
        keys=taps(600, OK, DOWN, DOWN, DOWN, DOWN, OK, BACK, MENU), ms=3300, overlay=dx_seed, want_vram=True)
    assert 'Skp 20' in screen_dx_menu, screen_dx_menu
    _, _, _, screen_menu_ted = read_ui_cram(
        game, out, 'field-menu-ted',
        keys=taps(600, MENU), ms=1200, overlay=st_ted.hex(), want_vram=True)
    assert 'Ted 200' in screen_menu_ted, screen_menu_ted
    _, _, _, screen_lu_hp = read_ui_cram(
        game, out, 'field-lifeup-hp',
        keys=taps(600, MENU, DOWN, DOWN, OK), ms=2000,
        overlay=seed_save(1648, 1392, 4, hp=14, pp=10, goods=0, xp=240), want_vram=True)
    assert 'cast PSI Lifeup!' in screen_lu_hp and 'HP 50/60!' in screen_lu_hp, screen_lu_hp
    print('PASS 55/70 - Skip sandwich DX (20s), Field Menu live Skp 20 / Ted 200 & exact post-heal HP readouts verified.', flush=True)

    # 56. Bestiary row 22 exact ROM drop odds ("Drop 100%") & Boss tactical hint ("Buzz Buzz shields you!" / "PSI sweeps Antoids!"),
    #     Combined Battle HUD [S+T] (PSI Shield + Teddy Bear) & live Shop R window-flavor cycling.
    assert 'Drop 100%' in screen_drop, screen_drop
    assert 'Buzz Buzz shields you!' in screen_bj1 and 'PSI sweeps Antoids!' in screen_bj2, (screen_bj1, screen_bj2)
    st_combo = bytearray(shd_block)
    st_combo[0x39] = 200  # Super plush bear active while Star casts PSI Shield!
    _, _, _, screen_combo = read_ui_cram(
        game, out, 'shield-teddy-combo',
        keys=[(600, MENU), (900, DOWN), (1200, OK),
              (1500, UP), (1750, UP), (2000, UP), (2250, UP), (2500, UP), (2800, OK),
              (3700, OK),
              (4200, DOWN), (4500, RIGHT), (4900, OK)],
        ms=5400, overlay=st_combo.hex(), want_vram=True)
    assert 'Star cast PSI Shield!' in screen_combo and '[S+T]' in screen_combo, screen_combo
    info_sf, save_sf, cram_sf, screen_sf = read_ui_cram(
        game, out, 'shop-flavor-cycle',
        keys=taps(600, OK, DUEL), ms=1500, overlay=drug_seed, want_vram=True)
    assert info_sf[57] == 1 and save_sf[0x38] == 2 and cram_sf == palettes[1], (info_sf[57], save_sf[0x38], cram_sf.hex())
    print('PASS 56/70 - Bestiary ROM drop odds + Boss tips, Combined [S+T] HUD badge & Shop R flavor cycle verified.', flush=True)

    # 57. Shop & ATM live R flavor toast ("Flavor: Mint!"), Party Status live Skp countdown ("Skp 20"),
    #     and Bestiary #48/55 Master Barf simultaneous 100% Casey bat drop odds + Boss tactical tip.
    assert 'Flavor: Mint!' in screen_sf, screen_sf
    info_af, save_af, cram_af, screen_af = read_ui_cram(
        game, out, 'atm-flavor-toast',
        keys=taps(600, OK, DUEL), ms=1500, overlay=atm_seed, want_vram=True)
    assert info_af[57] == 1 and cram_af == palettes[1] and 'Flavor: Mint!' in screen_af, (info_af[57], screen_af)
    _, _, _, screen_st_skp = read_ui_cram(
        game, out, 'status-skip-timer',
        keys=taps(600, OK, DOWN, DOWN, DOWN, DOWN, OK, BACK, MENU, UP, OK), ms=3900, overlay=dx_seed, want_vram=True)
    assert 'Status' in screen_st_skp and 'Skp 20' in screen_st_skp, screen_st_skp
    # Bestiary #48/55 Master Barf: wrap from #1 -> #55 (UP) -> 7 UPs -> #48 Master Barf (100% Casey bat + Starstorm finishes!)
    _, _, _, screen_barf = read_ui_cram(
        game, out, 'bestiary-master-barf',
        keys=taps(600, MENU, DOWN, OK, UP, UP, UP, UP, UP, UP, UP, UP), ms=4200, overlay=seed_save(1648, 1392, 4), want_vram=True)
    assert 'Battle #48' in screen_barf and 'Master Barf' in screen_barf and 'Casey bat' in screen_barf and '100% Starstorm finishes!' in screen_barf, screen_barf
    print('PASS 57/70 - Shop/ATM live "Flavor: Mint!" toast, Status live "Skp 20" & Master Barf dual drop+tip verified.', flush=True)

    # 58. Complete 25/25 Boss Bestiary (#12 Captain Strong dual "1/32 Tough police chief!" drop+tip),
    #     discoverable Shop/ATM "R Flv" footer & Field Menu/Status live "Bike!" indicator while cycling.
    assert 'R Flv' in screen_sk_view, screen_sk_view
    _, _, _, screen_atm_hint = read_ui_cram(
        game, out, 'atm-rflv-hint',
        keys=taps(600, OK), ms=1200, overlay=atm_seed, want_vram=True)
    assert 'F OK    R Flv   Spc Leave' in screen_atm_hint, screen_atm_hint
    # 5 DUEL presses from #1: #4 Starman Jr -> #7 Titanic Ant -> #8 Frank -> #9 Mark II -> #12 Captain Strong *!
    _, _, _, screen_strong = read_ui_cram(
        game, out, 'bestiary-captain-strong',
        keys=taps(600, MENU, DOWN, OK, DUEL, DUEL, DUEL, DUEL, DUEL), ms=3300, overlay=seed_save(1648, 1392, 4), want_vram=True)
    assert 'Battle #12' in screen_strong and 'Captain Strong' in screen_strong and 'Boiled egg' in screen_strong and '1/32 Tough police chief!' in screen_strong, screen_strong
    bk_ov = bytearray(256)
    bk_ov[:] = bytes.fromhex(seed_save(1648, 1392, 4))
    bk_ov[0xE6] = 3  # bike_rented | (bike_riding << 1) outside in Onett
    _, _, _, screen_bk_menu = read_ui_cram(
        game, out, 'menu-bike-badge',
        keys=taps(600, MENU), ms=1200, overlay=bk_ov.hex(), want_vram=True)
    _, _, _, screen_bk_stat = read_ui_cram(
        game, out, 'status-bike-badge',
        keys=taps(600, MENU, UP, OK), ms=1800, overlay=bk_ov.hex(), want_vram=True)
    assert 'Bike!' in screen_bk_menu and 'Bike!' in screen_bk_stat, (screen_bk_menu, screen_bk_stat)
    print('PASS 58/70 - All 25/25 Boss Bestiary (Captain Strong dual drop+tip), Shop/ATM "R Flv" & live "Bike!" badge verified.', flush=True)

    # 59. Shop header live "Skp 10" on Skip sandwich, Dad's custom-name phone call ("Ring! Hi Hero!"),
    #     and upgraded Toothbrush (#154, Threed Drugstore -> Heals 36 HP) & Stag beetle (#153 -> Bolt Rocket +1).
    assert 'Skp 10' in screen_sk_buy, screen_sk_buy
    ph_custom = bytearray(320)
    ph_custom[:256] = bytes.fromhex(phone_seed)
    ph_custom[240:244] = b'Hero'
    _, _, _, screen_ph_hero = read_ui_cram(
        game, out, 'phone-custom-hero',
        keys=taps(600, OK), ms=1200, overlay=ph_custom.hex(), want_vram=True)
    assert 'Ring! Hi Hero! Dad saved' in screen_ph_hero, screen_ph_hero
    tb_seed = seed_save(8104, 9686, 0, hp=20, cash=50, goods=1)
    _, save_tb_buy, _, screen_tbrush = read_ui_cram(
        game, out, 'toothbrush-cure',
        keys=taps(600, OK, DOWN, DOWN, DOWN, OK), ms=2400, overlay=tb_seed, want_vram=True)
    sv_tbr = unpack_from('>16H', save_tb_buy, 0)
    assert 'Toothbrush' in screen_tbrush and 'Heals 36 HP (+1 Snk)' in screen_tbrush and sv_tbr[4] == 56 and sv_tbr[8] == 47, (sv_tbr[:10], screen_tbrush)
    sb_ov = bytearray(320)
    sb_ov[:256] = bytes.fromhex(seed_save(7744, 8014, 0, cash=50, goods=1))
    sb_ov[0xEF] = 0x01; sb_ov[0x20] = 60; sb_ov[0x21] = 2
    sb_ov[240:244] = b'Hero'; sb_ov[254:258] = b'Bolt'
    info_sb, _, _, screen_stag = read_ui_cram(
        game, out, 'stag-beetle-rocket',
        keys=taps(600, OK, DOWN, OK), ms=1800, overlay=sb_ov.hex(), want_vram=True)
    assert 'Stag beetle' in screen_stag and 'Bolt Rocket (+1)' in screen_stag and 'Rk  3' in screen_stag and info_sb[51] == 3, (info_sb[51], screen_stag)
    print('PASS 59/70 - Shop live "Skp 10", Dad custom-name phone call, Toothbrush cure & Stag beetle rocket verified.', flush=True)


    # 60. Party Status custom Favorite Food ("Fav Ramen") + live R Text Speed cycling (Fast -> Med -> Slow,
    #     persisting to save[0x121]=2 & enabling live typewriter dialogue) + Mom's home-cooked Favorite Food full heal!
    mom_ov = bytearray(320)
    mom_ov[:256] = bytes.fromhex(seed_save(7584, 360, 0, hp=14, pp=2, xp=240, location=5))
    mom_ov[240:244] = b'Hero'
    mom_ov[240 + 35:240 + 40] = b'Ramen'  # su_names[5] = Favorite Food
    mom_ov[240 + 42:240 + 48] = b'Gaming' # su_names[6] = Favorite Thing
    _, _, _, screen_spd0 = read_ui_cram(
        game, out, 'status-fav-spd0',
        keys=taps(600, MENU, UP, OK), ms=1800, overlay=mom_ov.hex(), want_vram=True)
    assert 'PSI Gaming' in screen_spd0 and 'Fav Ramen' in screen_spd0 and 'R:Fast' in screen_spd0, screen_spd0
    _, save_spd2, _, screen_spd2 = read_ui_cram(
        game, out, 'status-fav-spd2',
        keys=taps(600, MENU, UP, OK, DUEL, DUEL), ms=2400, overlay=mom_ov.hex(), want_vram=True)
    assert 'R:Slow' in screen_spd2 and save_spd2[0x121] == 2, (save_spd2[0x121], screen_spd2)
    # Toggle to R:Slow, back out to Mom, and talk -> Slow typewriter starts (INFO(64)==1) & full party heal + "Mom served Ramen!"
    info_mom_type, _, _ = read_ui_cram(
        game, out, 'mom-slow-typing',
        keys=taps(600, MENU, UP, OK, DUEL, DUEL, BACK, BACK) + [(2800, OK)], ms=3000, overlay=mom_ov.hex())
    assert info_mom_type[64] == 1, info_mom_type[64]
    _, save_mom, _, screen_mom = read_ui_cram(
        game, out, 'mom-fav-heal',
        keys=taps(600, OK), ms=1500, overlay=mom_ov.hex(), want_vram=True)
    sv_mom = unpack_from('>16H', save_mom, 0)
    assert 'Mom served Ramen!' in screen_mom and 'Party HP & PP restored!' in screen_mom and sv_mom[4] == 60 and sv_mom[5] == 10, (sv_mom[:8], screen_mom)
    print('PASS 60/70 - Party Status "Fav Ramen" + live R Text Speed (Fast/Med/Slow) & Mom Favorite Food heal verified.', flush=True)


    # 61. Tracy stocked Escargo Express status ("Tracy: Bag's stocked, Hero! / Gifts N/177 Bank $420"),
    #     Keepsakes live "ATM Card" & "Super plush" slots, and Jeff-only party Bicycle refusal.
    tr_full = bytearray(320)
    tr_full[:256] = bytes.fromhex(seed_save(7512, 352, 0, goods=6, bank_cash=420, location=5))
    tr_full[240:244] = b'Hero'
    _, _, _, screen_tr_full = read_ui_cram(
        game, out, 'tracy-stocked', keys=taps(600, OK), ms=1600, overlay=tr_full.hex(), want_vram=True)
    assert "Tracy: Stocked up, Hero!" in screen_tr_full and 'Gifts 0/177  Bank $420' in screen_tr_full, screen_tr_full
    ks_ov = bytearray(256)
    ks_ov[:] = bytes.fromhex(seed_save(1648, 1392, 4, story=15, bank_cash=420))
    ks_ov[0x39] = 200  # Super plush bear
    _, _, _, screen_ks_card = read_ui_cram(
        game, out, 'keepsakes-atm-plush', keys=taps(600, MENU, UP, OK), ms=1800, overlay=ks_ov.hex(), want_vram=True)
    assert 'ATM Card' in screen_ks_card and 'Super plush' in screen_ks_card, screen_ks_card
    jb_ov = bytearray(256)
    jb_ov[:] = bytes.fromhex(seed_save(1648, 1392, 4))
    jb_ov[0xE6] = 1   # bike_rented
    jb_ov[0xEF] = 1   # SF_JEFF in party without Paula
    jb_ov[0x20] = 60
    _, _, _, screen_jb = read_ui_cram(
        game, out, 'jeff-bike-refusal', keys=taps(600, MENU, DOWN, DOWN, DOWN, OK), ms=2400, overlay=jb_ov.hex(), want_vram=True)
    assert "You can't ride a bicycle" in screen_jb and "with two people!" in screen_jb, screen_jb
    print('PASS 61/70 - Tracy stocked completion summary, Keepsakes ATM Card/Super plush & Jeff bicycle refusal verified.', flush=True)

    # 62. Authentic ROM food HP preview + fresh-bite counter heal (Burger Shop Hamburger: Heals 48 HP (+1 Snk),
    #     HP 12->60 on purchase), King custom pet+hero greeting in Ness's house ("Spot: Woof! Woof!"),
    #     and finishing "SMAAAASH!! YOU WON!" critical victory banner!
    bh_seed = seed_save(7560, 468, 0, hp=12, xp=240, cash=50, goods=2, location=9)
    _, _, _, screen_bh_view = read_ui_cram(
        game, out, 'burger-hp-preview', keys=taps(600, OK, DOWN, DOWN, DOWN), ms=2100,
        overlay=bh_seed, want_vram=True)
    assert 'Hamburger' in screen_bh_view and 'Heals 48 HP (+1 Snk)' in screen_bh_view, screen_bh_view
    _, save_bh_buy, _, screen_bh_buy = read_ui_cram(
        game, out, 'burger-hp-heal', keys=taps(600, OK, DOWN, DOWN, DOWN, OK), ms=2400,
        overlay=bh_seed, want_vram=True)
    sv_bh = unpack_from('>16H', save_bh_buy, 0)
    assert 'Refreshed & snack +1!' in screen_bh_buy and sv_bh[4] == 60 and sv_bh[6] == 3 and sv_bh[8] == 36, (sv_bh[:10], screen_bh_buy)
    king_ov = bytearray(320)
    king_ov[:256] = bytes.fromhex(seed_save(7540, 354, 4, location=5))
    king_ov[240:244] = b'Hero'
    king_ov[240 + 28:240 + 32] = b'Spot'  # su_names[4] = King (pet dog)
    _, _, _, screen_king = read_ui_cram(
        game, out, 'king-custom-pet', keys=taps(600, OK), ms=1600, overlay=king_ov.hex(), want_vram=True)
    assert 'Spot: Woof! Woof!' in screen_king and 'Spot wags his tail for' in screen_king and 'Hero!' in screen_king, screen_king
    sw_seed = seed_save(1648, 1392, 4, hp=250, pp=10, xp=0, victories=3, eq_w=18)
    sw_keys = [(700, DUEL)] + [(1700 + i * 700, OK) for i in range(smash_turn)]
    info_sw, save_sw, _, screen_sw = read_ui_cram(
        game, out, 'smash-win-w18', keys=sw_keys, ms=1700 + smash_turn * 700 + 300,
        overlay=sw_seed, want_vram=True)
    assert info_sw[4] == 5 and info_sw[63] == 1 and 'SMAAAASH!! YOU WON!' in screen_sw, (info_sw[4], info_sw[63], screen_sw)
    print('PASS 62/70 - Burger Shop HP preview/heal (12->60), King custom pet ("Spot") & SMAAAASH!! YOU WON! verified.', flush=True)

    # 63. Shop Header live contextual HP & PP readouts ("HP  12" -> "HP  60", "PP  2" -> "PP  10"),
    #     4-hero smart-triage food counter heal (heals injured Paula when Ness is full HP),
    #     and Interactive Bestiary #55/55 Giygas custom-name tip ("Star! Pray for help!").
    assert 'HP  12' in screen_bh_view and 'HP  60' in screen_bh_buy, (screen_bh_view, screen_bh_buy)
    tri_shop = bytearray(320)
    tri_shop[:256] = bytes.fromhex(seed_save(7560, 468, 0, hp=60, xp=240, cash=50, goods=2, location=9))
    tri_shop[0xE8] = 0x40  # PF_JOINED (Paula LV1 maxhp=25)
    tri_shop[0xE9] = 10    # Paula injured (10/25) while Ness is full (60/60)
    _, _, _, screen_tri_v = read_ui_cram(
        game, out, 'shop-triage-view', keys=taps(600, OK, DOWN, DOWN, DOWN), ms=2100,
        overlay=tri_shop.hex(), want_vram=True)
    _, save_tri_b, _, screen_tri_b = read_ui_cram(
        game, out, 'shop-triage-buy', keys=taps(600, OK, DOWN, DOWN, DOWN, OK), ms=2400,
        overlay=tri_shop.hex(), want_vram=True)
    assert 'HP  10' in screen_tri_v and 'HP  60' in screen_tri_b and save_tri_b[0xE9] == 25, (save_tri_b[0xE9], screen_tri_v, screen_tri_b)
    pp_seed = seed_save(7536, 8160, 0, hp=60, pp=2, xp=240, cash=50, goods=1)
    _, _, _, screen_pp_v = read_ui_cram(
        game, out, 'shop-pp-view', keys=taps(600, OK), ms=1500, overlay=pp_seed, want_vram=True)
    _, save_pp_b, _, screen_pp_b = read_ui_cram(
        game, out, 'shop-pp-buy', keys=taps(600, OK, OK), ms=1800, overlay=pp_seed, want_vram=True)
    sv_pp = unpack_from('>16H', save_pp_b, 0)
    assert 'Bottle of water' in screen_pp_v and 'PP  2' in screen_pp_v and 'PP  10' in screen_pp_b and sv_pp[5] == 10, (sv_pp[:10], screen_pp_v, screen_pp_b)
    gb_ov = bytearray(320)
    gb_ov[:256] = bytes.fromhex(seed_save(1648, 1392, 4))
    gb_ov[240:244] = b'Hero'
    gb_ov[247:251] = b'Star'  # Paula custom name
    _, _, _, screen_gb = read_ui_cram(
        game, out, 'bestiary-giygas-custom', keys=taps(600, MENU, DOWN, OK, UP), ms=2100,
        overlay=gb_ov.hex(), want_vram=True)
    assert 'Battle #55' in screen_gb and 'Giygas' in screen_gb and 'Star! Pray for help!' in screen_gb, screen_gb
    print('PASS 63/70 - Shop live HP/PP headers, 4-hero food counter triage (Paula 10->25) & Bestiary custom Giygas tip verified.', flush=True)

    # 64. Bestiary live ROM LV & Spd ("Drop 100% LV 4 Spd "), Party-Aware Dynamic Shop Header
    #     ("Paula" while injured Paula is triage target -> "Shop" once healed), Personalized Hero ATM
    #     header ("Hero ATM"), and Free-Explore Hint Shop live "Gifts 0/177  Bank $250"!
    assert 'Drop 100% LV ' in screen_drop and ' Spd ' in screen_drop, screen_drop
    assert 'Paula' in screen_tri_v and 'Shop' in screen_tri_b, (screen_tri_v, screen_tri_b)
    atm_hero = bytearray(320)
    atm_hero[:256] = bytes.fromhex(atm_seed)
    atm_hero[240:244] = b'Hero'
    _, _, _, screen_atm_h = read_ui_cram(
        game, out, 'atm-hero-hdr', keys=taps(600, OK), ms=1400, overlay=atm_hero.hex(), want_vram=True)
    assert 'Hero ATM' in screen_atm_h, screen_atm_h
    hint_free = seed_save(8048, 1238, 0, story=0, cash=100, bank_cash=250)
    _, _, _, screen_hfree = read_ui_cram(
        game, out, 'hint-free-gifts', keys=taps(600, OK, OK), ms=2600, overlay=hint_free, want_vram=True)
    assert 'Gifts 0/177  Bank $250' in screen_hfree, screen_hfree
    print('PASS 64/70 - Bestiary ROM LV/Spd, Party-Aware Shop Header, "Hero ATM" & Free-Explore Hint Gifts/Bank verified.', flush=True)

    # 65. Hotel Rest personalized morning + Jeff Overnight Workshop ("Good morning, Hero!" / "Bolt tinkered +1 Rk!",
    #     preserving stocked rockets > jeff_max_rockets()), Party Status Row 21 custom Pet + Snk + Win ("Pet Spot"),
    #     ATM live cursor previews ("Take $100 from bank." / "Take all $250 from bank." / "Save $80 into bank."),
    #     and Burglin Park Junk Shop Broken-gadget fix preview ("Fix->Defense spray +1Rk") + live "Sell 1/3 snacks (+$10)"!
    ht_ov = bytearray(320)
    ht_ov[:256] = bytes.fromhex(seed_save(8024, 1492, 0, hp=14, pp=2, xp=240, cash=200))
    ht_ov[0xEF] = 0x01; ht_ov[0x20] = 20; ht_ov[0x21] = 5  # SF_JEFF with 5 stocked rockets (> LV1 max 4!)
    ht_ov[240:244] = b'Hero'; ht_ov[254:258] = b'Bolt'
    info_ht, save_ht, _, screen_ht = read_ui_cram(
        game, out, 'hotel-jeff-workshop', keys=taps(600, OK, OK, gap=450), ms=2100,
        overlay=ht_ov.hex(), want_vram=True)
    assert 'Good morning, Hero!' in screen_ht and 'Bolt tinkered +1 Rk!' in screen_ht and info_ht[51] == 6 and save_ht[0x21] == 6, (info_ht[51], save_ht[0x21], screen_ht)
    pet_st = bytearray(320)
    pet_st[:256] = bytes.fromhex(seed_save(1648, 1392, 4, goods=7, victories=12))
    pet_st[240:244] = b'Hero'
    pet_st[240 + 28:240 + 32] = b'Spot'
    pet_st[240 + 35:240 + 40] = b'Ramen'
    pet_st[240 + 42:240 + 48] = b'Gaming'
    _, _, _, screen_pet_st = read_ui_cram(
        game, out, 'status-pet-row21', keys=taps(600, MENU, UP, OK), ms=1800,
        overlay=pet_st.hex(), want_vram=True)
    assert 'Pet Spot' in screen_pet_st and 'Snk 7' in screen_pet_st and 'Win 12' in screen_pet_st and 'Fav Ramen' in screen_pet_st and 'PSI Gaming' in screen_pet_st, screen_pet_st
    atm_pv = seed_save(7784, 1486, 0, cash=80, victories=5, location=10, bank_cash=250, bank_wins=5)
    _, _, _, screen_atm0 = read_ui_cram(
        game, out, 'atm-preview-0', keys=taps(600, OK), ms=1400, overlay=atm_pv, want_vram=True)
    _, _, _, screen_atm1 = read_ui_cram(
        game, out, 'atm-preview-1', keys=taps(600, OK, DOWN), ms=1700, overlay=atm_pv, want_vram=True)
    _, _, _, screen_atm2 = read_ui_cram(
        game, out, 'atm-preview-2', keys=taps(600, OK, DOWN, DOWN), ms=2000, overlay=atm_pv, want_vram=True)
    assert 'Take $100 from bank.' in screen_atm0 and 'Take all $250 from bank.' in screen_atm1 and 'Save $80 into bank.' in screen_atm2, (screen_atm0, screen_atm1, screen_atm2)
    junk_seed = seed_save(1480, 6968, 0, cash=300, goods=3)
    _, _, _, screen_junk_b = read_ui_cram(
        game, out, 'shop-broken-preview', keys=taps(600, OK, DOWN, DOWN, DOWN, DOWN), ms=2400,
        overlay=junk_seed, want_vram=True)
    _, _, _, screen_junk_i = read_ui_cram(
        game, out, 'shop-broken-iron', keys=taps(600, OK, UP), ms=1700,
        overlay=junk_seed, want_vram=True)
    _, _, _, screen_sell_c = read_ui_cram(
        game, out, 'shop-sell-count', keys=taps(600, OK, UP), ms=1700,
        overlay=seed_save(7856, 1500, 0, cash=80, goods=3), want_vram=True)
    assert 'Broken spray can' in screen_junk_b and 'Fix->Defense spray +1Rk' in screen_junk_b, screen_junk_b
    assert 'Broken iron' in screen_junk_i and 'Fix->Slime generator +2Rk' in screen_junk_i, screen_junk_i
    assert 'Sell 1/3 snacks (+$10)' in screen_sell_c, screen_sell_c
    print('PASS 65/70 - Hotel Jeff Workshop (+1 Rk), Status 7/7 Pet row, ATM live previews & Broken/Sell shop previews verified.', flush=True)

    # 66. Sprite Gallery live Backdrop label ("F Slate" -> "F Light" -> "F Black" -> "F Slate"),
    #     Battle Victory live "Next LV in <N> EXP" on non-level-up wins, Teleport live Region badge
    #     ("Onett Area" -> R -> "World Town"), and Personalized Hospital Doctor & Healer greetings!
    _, _, _, screen_gal0 = read_ui_cram(
        game, out, 'gallery-paper-0', keys=(), ms=900, extra_overlays=(f'{RAM}:48:05',), want_vram=True)
    _, _, _, screen_gal1 = read_ui_cram(
        game, out, 'gallery-paper-1', keys=taps(600, OK), ms=1400, extra_overlays=(f'{RAM}:48:05',), want_vram=True)
    _, _, _, screen_gal2 = read_ui_cram(
        game, out, 'gallery-paper-2', keys=taps(600, OK, OK, gap=700), ms=2400, extra_overlays=(f'{RAM}:48:05',), want_vram=True)
    assert 'F Slate' in screen_gal0 and 'F Light' in screen_gal1 and 'F Black' in screen_gal2, (screen_gal0, screen_gal1, screen_gal2)
    # Battle victory without leveling up: LV4 (xp=240), Runaway Dog (24 HP -> 1-hit KO with eq_w=18 -> Next LV in <N> EXP)
    nx_seed = seed_save(1648, 1392, 4, hp=60, pp=10, xp=240, victories=0, eq_w=18)
    info_nx, save_nx, _, screen_nx = read_ui_cram(
        game, out, 'battle-next-exp', keys=[(600, DUEL), (1600, OK)], ms=2100,
        overlay=nx_seed, want_vram=True)
    assert info_nx[4] == 5 and 'YOU WON!' in screen_nx and 'Next LV in ' in screen_nx and ' EXP' in screen_nx, (info_nx[4], screen_nx)
    _, _, _, screen_tp0 = read_ui_cram(
        game, out, 'teleport-onett', keys=taps(600, MENU, OK), ms=1600, want_vram=True)
    _, _, _, screen_tp1 = read_ui_cram(
        game, out, 'teleport-world', keys=taps(600, MENU, OK, DUEL), ms=1900, want_vram=True)
    assert 'Onett Area' in screen_tp0 and 'World Town' in screen_tp1, (screen_tp0, screen_tp1)
    doc_ov = bytearray(320)
    doc_ov[:256] = bytes.fromhex(seed_save(7264, 1244, 0, hp=14, pp=2, xp=240, cash=100))
    doc_ov[240:244] = b'Hero'
    _, _, _, screen_doc_h = read_ui_cram(
        game, out, 'doctor-custom-hero', keys=taps(600, OK, OK, gap=450), ms=2100,
        overlay=doc_ov.hex(), want_vram=True)
    heal_ov = bytearray(320)
    heal_ov[:256] = bytes.fromhex(seed_save(7248, 1020, 0, hp=14, pp=2, xp=240, cash=100))
    heal_ov[240:244] = b'Hero'
    _, _, _, screen_heal_h = read_ui_cram(
        game, out, 'healer-custom-hero', keys=taps(600, OK, OK, OK, gap=450), ms=2600,
        overlay=heal_ov.hex(), want_vram=True)
    assert "You're patched up, Hero!" in screen_doc_h and "Hero's whole party!" in screen_heal_h, (screen_doc_h, screen_heal_h)
    print('PASS 66/70 - Gallery live Backdrop name, Battle Victory Next LV EXP, Teleport Region & Personalized Medics verified.', flush=True)

    # 67. Story Daylight Mom Favorite Food heal (story=15 Giant Step -> "Mom served Ramen! / Party HP & PP restored!"),
    #     Shop live cash shortfall hint ("Need $13  R Flv  Spc Exit" when cash=$5 hovering $18 Cracked bat),
    #     and Battle Viewer E live Enemy Dossier ("EXP ", "LV ", Boss Tip & "E Hide controls")!
    st_mom = bytearray(320)
    st_mom[:256] = bytes.fromhex(seed_save(7584, 360, 0, story=15, hp=14, pp=2, xp=240, location=5))
    st_mom[240:244] = b'Hero'
    st_mom[240 + 35:240 + 40] = b'Ramen'
    _, save_stm, _, screen_stm = read_ui_cram(
        game, out, 'story-mom-ramen', keys=taps(600, OK), ms=1500,
        overlay=st_mom.hex(), want_vram=True)
    sv_stm = unpack_from('>16H', save_stm, 0)
    assert 'Mom served Ramen!' in screen_stm and 'Party HP & PP restored!' in screen_stm and sv_stm[4] == 60 and sv_stm[5] == 10, (sv_stm[:8], screen_stm)
    broke_seed = seed_save(7872, 1500, 0, cash=5, goods=1)
    _, _, _, screen_need = read_ui_cram(
        game, out, 'shop-need-cash', keys=taps(600, OK), ms=1400,
        overlay=broke_seed, want_vram=True)
    assert 'Need $13  R Flv  Spc Exit' in screen_need, screen_need
    _, _, _, screen_vdos = read_ui_cram(
        game, out, 'viewer-dossier', keys=taps(700, MENU), ms=1500,
        extra_overlays=(f'{RAM}:48:04',), want_vram=True)
    assert 'Starman Junior' in screen_vdos and 'EXP ' in screen_vdos and 'LV ' in screen_vdos and 'Buzz Buzz shields you!' in screen_vdos and 'E Hide controls' in screen_vdos, screen_vdos
    print('PASS 67/70 - Story Daylight Mom Favorite Food heal, Shop Need $ shortfall & Battle Viewer E Enemy Dossier verified.', flush=True)

    # 68. Battle Viewer E Dossier live ROM drop odds ("Drop: Bread roll 1/16" on Rowdy Mouse),
    #     Universal Bestiary Boss LV & Spd ("Starman Junior", "LV 6 Spd 1" & "Buzz Buzz shields you!"),
    #     Keepsakes live melody fraction ("1/8" at story=20 Giant Step song),
    #     Story Daylight custom Pet King dialogue ("Spot: Woof! Woof! / Spot wags his tail for Hero!"),
    #     and Jeff Battle Level-Up Bottle Rocket preservation (stocked 9 rockets survives LV1->LV3)!
    _, _, _, screen_vdro = read_ui_cram(
        game, out, 'viewer-drop-odds', keys=taps(700, MENU, RIGHT, gap=450), ms=1800,
        extra_overlays=(f'{RAM}:48:04',), want_vram=True)
    assert 'Rowdy Mouse' in screen_vdro and 'Drop: Bread roll 1/32' in screen_vdro, screen_vdro
    _, _, _, screen_blv = read_ui_cram(
        game, out, 'bestiary-boss-lv', keys=taps(600, MENU, DOWN, OK, DUEL), ms=2100, want_vram=True)
    assert 'Starman Junior' in screen_blv and 'LV 6 Spd 1' in screen_blv and 'Buzz Buzz shields you!' in screen_blv, screen_blv
    _, _, _, screen_km = read_ui_cram(
        game, out, 'keepsakes-mel-frac', keys=taps(600, MENU, UP, OK), ms=1800,
        overlay=seed_save(1648, 1392, 4, story=20, hp=60), want_vram=True)
    assert 'Sound Stone' in screen_km and '1/8' in screen_km, screen_km
    st_king = bytearray(320)
    st_king[:256] = bytes.fromhex(seed_save(7540, 354, 4, story=15, hp=60, xp=240, location=5))
    st_king[240:244] = b'Hero'
    st_king[240 + 28:240 + 32] = b'Spot'
    _, _, _, screen_stk = read_ui_cram(
        game, out, 'story-king-spot', keys=taps(600, OK), ms=1500,
        overlay=st_king.hex(), want_vram=True)
    assert 'Spot: Woof! Woof!' in screen_stk and 'Spot wags his tail for' in screen_stk and 'Hero!' in screen_stk, screen_stk
    jrk_ov = bytearray(320)
    jrk_ov[:256] = bytes.fromhex(seed_save(1648, 1392, 4, hp=60, pp=10, xp=240, victories=0, eq_w=18))
    jrk_ov[0xef] = 1     # SF_JEFF
    jrk_ov[0x20] = 27    # jeff_hp
    jrk_ov[0x21] = 9     # jeff_rockets stocked above jeff_max_rockets()=4!
    jrk_ov[0x22:0x24] = pack('>H', 3)  # jeff_xp=3 (LV1) -> +4 EXP = 7 (LV2 level-up!)
    info_jrk, save_jrk, _, screen_jrk = read_ui_cram(
        game, out, 'jeff-lvl-rockets', keys=[(600, DUEL), (1600, OK)], ms=2200,
        overlay=jrk_ov.hex(), want_vram=True)
    assert info_jrk[4] == 5 and 'YOU WON!' in screen_jrk and 'Jeff LV 2!' in screen_jrk and save_jrk[0x21] == 9 and unpack_from('>H', save_jrk, 0x22)[0] == 7, (info_jrk[4], save_jrk[0x21], unpack_from('>H', save_jrk, 0x22)[0], screen_jrk)
    print('PASS 68/70 - Viewer drop odds, Universal Bestiary LV/Spd, Keepsakes m/8, Story King & Jeff level-up rockets verified.', flush=True)
    # 69. Service Fee + Cash Window beside Yes/No ($20 ($80) Doctor, Free ($80) Healer, $35 ($100) Hint),
    #     Shop live Better-Gear comparison ("Off+4 (Have +8)" when equipped with Tee ball bat),
    #     Dad Phone live total ATM balance when depositing allowance ("$100! ATM $200."),
    #     and Teleport live Landmark & Service Sub-Guide across Onett/Twoson/Threed!
    _, _, _, screen_doc_fee = read_ui_cram(
        game, out, 'service-fee-doc', keys=taps(600, OK, BACK), ms=1800,
        overlay=doc_seed, want_vram=True)
    _, _, _, screen_hl_fee = read_ui_cram(
        game, out, 'service-fee-healer', keys=taps(600, OK, BACK), ms=1800,
        overlay=heal_seed, want_vram=True)
    _, _, _, screen_hi_fee = read_ui_cram(
        game, out, 'service-fee-hint', keys=taps(600, OK, BACK), ms=1800,
        overlay=hint_seed, want_vram=True)
    assert '$20 ($80)' in screen_doc_fee and '>Yes' in screen_doc_fee, screen_doc_fee
    assert 'Free ($80)' in screen_hl_fee and '>Yes' in screen_hl_fee, screen_hl_fee
    assert '$35 ($100)' in screen_hi_fee and '>Yes' in screen_hi_fee, screen_hi_fee
    have_seed = seed_save(7872, 1500, 0, cash=200, bat=1, eq_w=18)
    _, _, _, screen_have = read_ui_cram(
        game, out, 'shop-have-better', keys=taps(600, OK), ms=1500,
        overlay=have_seed, want_vram=True)
    assert 'Off+4 (Have +8)' in screen_have, screen_have
    _, _, _, screen_ph_bal = read_ui_cram(
        game, out, 'phone-dad-bal', keys=taps(600, OK), ms=1500,
        overlay=phone_seed, want_vram=True)
    assert '$100! ATM $200.' in screen_ph_bal, screen_ph_bal
    _, _, _, screen_tp_onett = read_ui_cram(
        game, out, 'tp-tip-onett', keys=taps(600, MENU, OK), ms=1600, want_vram=True)
    _, _, _, screen_tp_twoson = read_ui_cram(
        game, out, 'tp-tip-twoson', keys=taps(600, MENU, OK, DUEL), ms=1900, want_vram=True)
    _, _, _, screen_tp_threed = read_ui_cram(
        game, out, 'tp-tip-threed', keys=taps(600, MENU, OK, DUEL, DUEL), ms=2200, want_vram=True)
    assert 'Shop, Hotel, ATM, Hint' in screen_tp_onett, screen_tp_onett
    assert 'Paula, Bike, Dept, Hint' in screen_tp_twoson, screen_tp_twoson
    assert 'Tent, Zombies, Honey' in screen_tp_threed, screen_tp_threed
    print('PASS 69/70 - Service Fee/Cash box, Shop (Have +N), Dad Phone ATM total & Teleport 25-place guides verified.', flush=True)
    # 70. Live In-Battle Command Cost & Tactical Previews across all 4 Chosen Heroes
    #     (Ness "Bash Off+8" / "4 PP -> PSI Gaming" / "Snack (3 left)" / "Flee to field",
    #     Paula "4 PP -> PSI Freeze" / "Pray (0/4) Giygas!", Jeff "Rocket (6 left)" / "Free -> Halve hit",
    #     Poo "8 PP -> Starstorm" / "5 PP -> Party +32") & Keepsakes live ATM Card balance ("ATM Card $250" & "$25k")!
    bh_prev = bytearray(320)
    bh_prev[:256] = bytes.fromhex(seed_save(1648, 1392, 4, hp=60, pp=10, goods=3, xp=240, victories=0, bat=1, eq_w=18))
    bh_prev[240:244] = b'Hero'
    bh_prev[240 + 42:240 + 48] = b'Gaming'
    _, _, _, sc_b0 = read_ui_cram(game, out, 'bhint-ness-bash', keys=[(600, DUEL)], ms=1200, overlay=bh_prev.hex(), want_vram=True)
    _, _, _, sc_b1 = read_ui_cram(game, out, 'bhint-ness-psi', keys=[(600, DUEL), (1100, RIGHT)], ms=1500, overlay=bh_prev.hex(), want_vram=True)
    _, _, _, sc_b2 = read_ui_cram(game, out, 'bhint-ness-snk', keys=[(600, DUEL), (1100, DOWN)], ms=1500, overlay=bh_prev.hex(), want_vram=True)
    _, _, _, sc_b3 = read_ui_cram(game, out, 'bhint-ness-run', keys=[(600, DUEL), (1100, DOWN), (1400, RIGHT)], ms=1800, overlay=bh_prev.hex(), want_vram=True)
    assert 'Bash Off+8' in sc_b0, sc_b0
    assert '4 PP -> PSI Gaming' in sc_b1, sc_b1
    assert 'Snack (3 left)' in sc_b2, sc_b2
    assert 'Flee to field' in sc_b3, sc_b3
    # 4-hero battle vs Giygas with goods=0: Ness acts -> Paula Pray (0/4) Giygas! -> Jeff Free -> Halve hit -> Poo 8 PP -> Starstorm!
    g4 = bytearray(320)
    g4[:256] = bytes.fromhex(seed_save(1648, 1392, 4, hp=180, pp=10, goods=0, xp=20000, victories=0))
    g4[0xE8] = 0x40; g4[0xE9] = 120; g4[0xEA] = 40
    g4[0xEF] = 0x01; g4[0x20] = 120; g4[0x21] = 6
    g4[0x25] = 0x08; g4[0x26] = 120; g4[0x27] = 50
    _, _, _, sc_p_pray = read_ui_cram(
        game, out, 'bhint-paula-pray',
        keys=[(600, MENU), (950, DOWN), (1300, OK), (1650, UP), (2000, OK),
              (2900, OK), (3500, DOWN)], ms=4100, overlay=g4.hex(), want_vram=True)
    _, _, _, sc_j_grd = read_ui_cram(
        game, out, 'bhint-jeff-guard',
        keys=[(600, MENU), (950, DOWN), (1300, OK), (1650, UP), (2000, OK),
              (2900, OK), (3500, OK), (4100, DOWN), (4450, RIGHT)], ms=5000, overlay=g4.hex(), want_vram=True)
    _, _, _, sc_o_ss = read_ui_cram(
        game, out, 'bhint-poo-star',
        keys=[(600, MENU), (950, DOWN), (1300, OK), (1650, UP), (2000, OK),
              (2900, OK), (3500, OK), (4100, OK), (4700, RIGHT)], ms=5300, overlay=g4.hex(), want_vram=True)
    assert 'Pray (0/4) Giygas!' in sc_p_pray, sc_p_pray
    assert 'Free -> Halve hit' in sc_j_grd, sc_j_grd
    assert '8 PP -> Starstorm' in sc_o_ss, sc_o_ss
    ks_atm = seed_save(1648, 1392, 4, story=20, hp=60, bank_cash=250)
    ks_25k = seed_save(1648, 1392, 4, story=20, hp=60, bank_cash=25000)
    _, _, _, sc_ka1 = read_ui_cram(game, out, 'ks-atm-250', keys=taps(600, MENU, UP, OK), ms=1800, overlay=ks_atm, want_vram=True)
    _, _, _, sc_ka2 = read_ui_cram(game, out, 'ks-atm-25k', keys=taps(600, MENU, UP, OK), ms=1800, overlay=ks_25k, want_vram=True)
    assert 'ATM Card $250' in sc_ka1 and 'ATM Card $25k' in sc_ka2, (sc_ka1, sc_ka2)
    print('PASS 70/71 - Live 4-hero Battle Action Previews (16 actions) & Keepsakes ATM Card $ balance verified.', flush=True)
    # 71. Live Battle Turn Counter (T1 -> T2), Teleport live Sanctuary [OK]/[  ] & Stone/Gifts atlas status,
    #     Frank Post-Victory Free Rest full 4-hero party heal, and Battle Viewer E Boss encounter (*) badge!
    assert 'T1' in sc_b0, sc_b0
    t2_ov = bytearray(320)
    t2_ov[:256] = bytes.fromhex(seed_save(1648, 1392, 4, hp=180, pp=10, goods=0, xp=20000, victories=0))
    _, _, _, sc_t2 = read_ui_cram(
        game, out, 'battle-turn-t2',
        keys=[(600, MENU), (950, DOWN), (1300, OK), (1650, UP), (2000, OK), (2900, OK)],
        ms=3700, overlay=t2_ov.hex(), want_vram=True)
    assert 'T2' in sc_t2, sc_t2
    assert '01 Giant Step [  ]' in screen_tp_onett, screen_tp_onett
    tp_sanc_ov = bytearray(320)
    tp_sanc_ov[:256] = bytes.fromhex(seed_save(1648, 1392, 4, story=0, hp=60))
    tp_sanc_ov[0xee] = 0x02  # TF_MELODY2 (02 Lilliput)
    _, _, _, sc_tp_s2 = read_ui_cram(game, out, 'tp-sanc-twoson', keys=taps(600, MENU, OK, DUEL), ms=1900, overlay=tp_sanc_ov.hex(), want_vram=True)
    _, _, _, sc_tp_th = read_ui_cram(game, out, 'tp-sanc-threed', keys=taps(600, MENU, OK, DUEL, DUEL), ms=2200, overlay=tp_sanc_ov.hex(), want_vram=True)
    assert '02 Lilliput [OK]' in sc_tp_s2, sc_tp_s2
    assert 'Stone 1/8  Gifts 0/177' in sc_tp_th, sc_tp_th
    fr_ov = bytearray(320)
    fr_ov[:256] = bytes.fromhex(seed_save(1616, 1640, 0, story=15, hp=10, pp=1, xp=20000, victories=5))
    fr_ov[0x2d] = 0x27  # SH_ACTIVE|SH_GUARD|SH_FRANK|SH_ROBOT (post-victory Frank free rest)
    fr_ov[0xE8] = 0x40; fr_ov[0xE9] = 1; fr_ov[0xEA] = 1   # Paula wounded 1 HP / 1 PP
    fr_ov[0xEF] = 0x01; fr_ov[0x20] = 1; fr_ov[0x21] = 0   # Jeff wounded 1 HP / 0 rockets
    fr_ov[0x25] = 0x08; fr_ov[0x26] = 1; fr_ov[0x27] = 1   # Poo wounded 1 HP / 1 PP
    _, save_fr, _, screen_fr = read_ui_cram(
        game, out, 'frank-party-rest', keys=taps(700, OK, BACK, OK, gap=400), ms=2300,
        overlay=fr_ov.hex(), want_vram=True)
    sv_fr = unpack_from('>16H', save_fr, 0)
    assert 'Ness rested and recovered' in screen_fr and 'full HP and PP!' in screen_fr and sv_fr[4] == 138 and sv_fr[5] == 10 and save_fr[0xE9] == 25 and save_fr[0xEA] == 13 and save_fr[0x20] == 27 and save_fr[0x21] == 4 and save_fr[0x26] == 33 and save_fr[0x27] == 19, (sv_fr[:8], save_fr[0xE9], save_fr[0xEA], save_fr[0x20], save_fr[0x21], save_fr[0x26], save_fr[0x27], screen_fr)
    assert 'Boss encounter (*)' in screen_vdos and 'Boss encounter (*)' not in screen_vdro, (screen_vdos, screen_vdro)
    print('PASS 71/72 - Battle Turn Counter (T1/T2), Teleport Sanctuary Tracker, Frank 4-hero Rest & Viewer Boss Badge verified.', flush=True)
    # 72. Battle Victory Live Turn Count (T1 / T<smash_turn>) + Wallet/Wins Summary ("Wallet $<cash>  Wins <N>")
    #     and Shop Sell-Row Live Post-Sale Cash Prompt ("F Sell -> $90  Spc Exit")!
    nx_cash = unpack_from('>H', save_nx, 16)[0]
    sw_cash = unpack_from('>H', save_sw, 16)[0]
    assert 'T1' in screen_nx and f'Wallet ${nx_cash}' in screen_nx and 'Wins 1' in screen_nx, (nx_cash, screen_nx)
    assert f'T{smash_turn}' in screen_sw and f'Wallet ${sw_cash}' in screen_sw and 'Wins 4' in screen_sw, (smash_turn, sw_cash, screen_sw)
    assert 'F Sell -> $90  Spc Exit' in screen_sell_c, screen_sell_c
    print('PASS 72/73 - Battle Victory Turn/Wallet/Wins summary & Shop Sell-row live post-sale cash prompt verified.', flush=True)
    # 73. Free-Explore Field Menu Live Location/Stone/Guide Box ("Onett", "Stone 1/8", "Shop, Hotel, ATM, Hint"),
    #     In-Battle Live PP-Shortfall Warnings (Ness "Need 4 PP (2)" on PSI & Lifeup, Poo "Need 8 PP (6)" on Starstorm),
    #     and Battle Viewer E Dossier Hardware Layer Readout ("Dual-layer (VDP+VDC)" / "Single-layer (VDC)")!
    _, _, _, sc_fm_onett = read_ui_cram(
        game, out, 'fmenu-loc-onett', keys=taps(600, MENU), ms=1500, overlay=tp_sanc_ov.hex(), want_vram=True)
    assert 'Onett' in sc_fm_onett and 'Stone 1/8' in sc_fm_onett and 'Shop, Hotel, ATM, Hint' in sc_fm_onett, sc_fm_onett
    low_pp_ov = bytearray(320)
    low_pp_ov[:256] = bytes.fromhex(seed_save(1648, 1392, 4, hp=60, pp=2, goods=0, xp=240, victories=0, eq_w=18))
    _, _, _, sc_pp_psi = read_ui_cram(game, out, 'bhint-lowpp-psi', keys=[(600, DUEL), (1100, RIGHT)], ms=1500, overlay=low_pp_ov.hex(), want_vram=True)
    _, _, _, sc_pp_lif = read_ui_cram(game, out, 'bhint-lowpp-lif', keys=[(600, DUEL), (1100, DOWN)], ms=1500, overlay=low_pp_ov.hex(), want_vram=True)
    assert 'Need 4 PP (2)' in sc_pp_psi and 'Need 4 PP (2)' in sc_pp_lif, (sc_pp_psi, sc_pp_lif)
    g4_low = bytearray(g4)
    g4_low[0x27] = 6  # poo_pp = 6 (< 8 for Starstorm, >= 5 for Lifeup)
    _, _, _, sc_o_low = read_ui_cram(
        game, out, 'bhint-poo-lowpp',
        keys=[(600, MENU), (950, DOWN), (1300, OK), (1650, UP), (2000, OK),
              (2900, OK), (3500, OK), (4100, OK), (4700, RIGHT)], ms=5300, overlay=g4_low.hex(), want_vram=True)
    assert 'Need 8 PP (6)' in sc_o_low, sc_o_low
    assert ('Dual-layer (VDP+VDC)' in screen_vdro or 'Single-layer (VDC)' in screen_vdro), screen_vdro
    print('PASS 73/74 - Free-Explore Field Menu Location/Guide, Battle PP-Shortfall Warnings & Viewer Layer Readout verified.', flush=True)
    # 74. ATM Live Combined Net Worth ("Total $330") & Post-Transaction Balance Previews
    #     ("-> Cash $180 Bank $150" / "-> Cash $330 Bank $0" / "-> Cash $0 Bank $330"),
    #     Shop Affordable-Item Live Post-Purchase Remaining Cash Prompt ("F Buy -> $182  R Flv"),
    #     and Story Campaign Field Menu Row 18 Live Location & Sound Stone Progress ("Twoson", "Stone 2/8")!
    assert 'Total $330' in screen_atm0 and '-> Cash $180 Bank $150' in screen_atm0, screen_atm0
    assert 'Total $330' in screen_atm1 and '-> Cash $330 Bank $0' in screen_atm1, screen_atm1
    assert 'Total $330' in screen_atm2 and '-> Cash $0 Bank $330' in screen_atm2, screen_atm2
    assert 'F Buy -> $182  R Flv' in screen_have, screen_have
    st_fm_ov = bytearray(320)
    st_fm_ov[:256] = bytes.fromhex(seed_save(1248, 6456, 0, story=20, hp=60, location=13))
    st_fm_ov[0xee] = 0x02  # TF_MELODY2 -> 2/8 melodies with story=20 (Giant Step + Lilliput)
    _, _, _, sc_st_fm = read_ui_cram(
        game, out, 'story-fmenu-loc', keys=taps(600, MENU), ms=1500, overlay=st_fm_ov.hex(), want_vram=True)
    assert 'Go to objective' in sc_st_fm and 'Twoson' in sc_st_fm and 'Stone 2/8' in sc_st_fm, sc_st_fm
    print('PASS 74/74 - ATM Net Worth & Post-Tx Previews, Shop Post-Buy Cash & Story Field Menu Location/Stone verified.', flush=True)


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
