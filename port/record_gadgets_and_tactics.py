"""Record a 1080p60 dual-display showcase video highlighting MOTHERBOARD 2 v1.2.0
dev.29-dev.31 upgrades:
  1. Smart Shop Upgrade Delta (Off+8 -> Hero (+4)) & Absent-Hero Hint (For Star)
  2. Jeff repairing Broken harmonica into Baddest beam (+98 Off) & checking Status
  3. Jeff building Heavy bazooka (+3Rk) from Broken bazooka
  4. 4-Hero Boss Tactics: Rocket overloads Electro Specter + Custom-Name Spy on Giygas!

Automatically cleans each shot's multi-GB uncompressed panel/run BMPs after encoding
and verifying its MP4 segment so disk usage stays bounded.

    python -B port/record_gadgets_and_tactics.py GAME WORK_DIR OUT.mp4
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys

from record import SHARE_LIMIT, render_movie, verify_capture, verify_movie
from test_shops_and_flavors import (
    BACK, DOWN, DUEL, LEFT, MENU, OK, RIGHT, UP, seed_save,
)
from verify import controls, run


def _named(seed_hex):
    b = bytearray(320)
    b[:256] = bytes.fromhex(seed_hex)
    for idx, nm in enumerate((b'Hero', b'Star', b'Bolt', b'Zen', b'King', b'Pizza', b'Gaming')):
        b[240 + idx * 7:240 + idx * 7 + len(nm)] = nm
    return b


def _shop_delta_ov():
    return _named(seed_save(7872, 1500, 0, cash=200, bat=1, flavor_ov=1)).hex()


def _harmonica_ov():
    b = _named(seed_save(6896, 3696, 0, hp=138, pp=10, xp=20000, flavor_ov=3))
    b[0xE8] = 0x40; b[0xE9] = 110; b[0xEA] = 40
    b[0xEF] = 0x01; b[0x20] = 115; b[0x21] = 4
    b[0x25] = 0x08; b[0x26] = 120; b[0x27] = 50
    b[0x33] = 35  # Poo Sword of kings (+30)
    return b.hex()


def _dragonite_ov():
    b = _named(seed_save(4144, 4816, 0, story=15, hp=138, pp=10, xp=20000, flavor_ov=5))
    b[0xEF] = 0x01; b[0x20] = 115; b[0x21] = 2
    return b.hex()


def _bazooka_ov():
    b = _named(seed_save(4152, 4968, 0, hp=138, pp=10, xp=20000, flavor_ov=4))
    b[0xE8] = 0x40; b[0xE9] = 110; b[0xEA] = 40
    b[0xEF] = 0x01; b[0x20] = 115; b[0x21] = 4
    return b.hex()


def _mach_pizza_ov():
    return _named(seed_save(6528, 7780, 0, hp=20, goods=1, cash=300, xp=20000, flavor_ov=3)).hex()


def _teddy_ov():
    b = _named(seed_save(1648, 1392, 4, hp=135, goods=2, xp=20000, flavor_ov=2))
    b[0x39] = 200  # Super plush bear bodyguard (200 HP)
    return b.hex()


def _skip_bakery_ov():
    return _named(seed_save(7272, 1376, 0, hp=138, cash=200, goods=1, xp=20000, flavor_ov=1)).hex()


def _mom_home_ov():
    return _named(seed_save(7584, 360, 0, hp=28, pp=2, cash=200, goods=1, xp=20000, location=5, flavor_ov=3)).hex()


def _king_keepsakes_ov():
    b = _named(seed_save(7540, 354, 4, hp=60, pp=10, cash=200, goods=6, xp=240, location=5, bank_cash=420, flavor_ov=2))
    b[240 + 28:240 + 32] = b'Spot'
    b[0x39] = 200  # Super plush bear in Keepsakes
    return b.hex()


def _burger_heal_ov():
    return _named(seed_save(7560, 468, 0, hp=12, pp=10, cash=50, goods=2, xp=240, location=9, flavor_ov=4)).hex()


def _smash_win_ov():
    return _named(seed_save(1648, 1392, 4, hp=250, pp=10, xp=0, victories=3, eq_w=18, flavor_ov=3)).hex()


def _party_triage_shop_ov():
    b = _named(seed_save(7560, 468, 0, hp=60, xp=240, cash=50, goods=2, location=9, flavor_ov=2))
    b[0xE8] = 0x40; b[0xE9] = 10  # Paula ("Star") injured 10/25 while Hero is full 60/60
    return b.hex()


def _hotel_jeff_pet_ov():
    b = _named(seed_save(8024, 1492, 0, hp=14, pp=2, xp=240, cash=200, goods=7, victories=12, flavor_ov=4))
    b[0xEF] = 0x01; b[0x20] = 20; b[0x21] = 5  # Bolt with 5 rockets -> hotel tinkers to 6!
    b[240 + 28:240 + 32] = b'Spot'
    b[240 + 35:240 + 40] = b'Ramen'
    return b.hex()


def _hero_atm_ov():
    return _named(seed_save(7784, 1486, 0, cash=80, victories=5, location=10, bank_cash=250, bank_wins=5, flavor_ov=5)).hex()


def _junk_shop_need_ov():
    return _named(seed_save(1480, 6968, 0, cash=120, goods=3, flavor_ov=3)).hex()


def _service_fee_ov():
    return _named(seed_save(7264, 1244, 0, hp=14, pp=2, xp=240, cash=80, flavor_ov=2)).hex()


def _shop_have_sell_ov():
    return _named(seed_save(7856, 1500, 0, cash=80, goods=3, bat=1, eq_w=18, flavor_ov=1)).hex()


def _teleport_sanc_ov():
    b = _named(seed_save(1648, 1392, 4, story=0, hp=60, bank_cash=250, flavor_ov=3))
    b[0xee] = 0x02  # TF_MELODY2 -> 02 Lilliput [OK]
    return b.hex()


def _battle_previews_ov():
    b = _named(seed_save(1648, 1392, 4, hp=180, pp=10, goods=0, xp=24000, flavor_ov=2))
    b[0xE8] = 0x40; b[0xE9] = 120; b[0xEA] = 45
    b[0xEF] = 0x01; b[0x20] = 120; b[0x21] = 6
    b[0x25] = 0x08; b[0x26] = 120; b[0x27] = 50
    b[0x30] = 18  # Hero Tee ball bat (+8)
    b[0x32] = 46  # Bolt Baddest beam (+98)
    return b.hex()


def _victory_summary_ov():
    return _named(seed_save(1648, 1392, 4, hp=60, pp=10, xp=240, cash=200, victories=5, bat=1, eq_w=18, flavor_ov=5)).hex()


def _tactics_ov():
    b = _named(seed_save(1648, 1392, 4, hp=180, pp=10, xp=24000, flavor_ov=2))
    b[0xE8] = 0x40; b[0xE9] = 120; b[0xEA] = 45
    b[0xEF] = 0x01; b[0x20] = 120; b[0x21] = 6
    b[0x25] = 0x08; b[0x26] = 120; b[0x27] = 50
    b[0x32] = 46  # Jeff Baddest beam (+98)
    return b.hex()


SHOTS = [
    (
        'smart_shop_deltas',
        6200,
        _shop_delta_ov(),
        0,
        [
            (700, OK),       # Open Onett Drugstore: Cracked bat -> Off+4 (Owned)
            (2300, DOWN),    # Tee ball bat -> Off+8 -> Hero (+4)!
            (3900, OK),      # Buy Tee ball bat -> Hero equipped it! Off +8
            (5300, BACK),
        ],
    ),
    (
        'jeff_fixes_baddest_beam',
        7600,
        _harmonica_ov(),
        0,
        [
            (700, OK),       # Open Broken harmonica -> Bolt fixed Baddest beam! Off +98!
            (3200, OK),      # Close dialogue
            (4200, MENU), (4700, UP), (5200, OK),   # Open Party Status showing Bolt Off+98 Baddest beam!
        ],
    ),
    (
        'jeff_builds_heavy_bazooka',
        4800,
        _bazooka_ov(),
        0,
        [
            (700, OK),       # Open Broken bazooka -> Bolt built Heavy bazooka! +3Rk!
            (3400, OK),
        ],
    ),
    (
        'dragonite_keepsakes_bestiary',
        8600,
        _dragonite_ov(),
        0,
        [
            (700, OK),       # Open Bag of Dragonite -> Bolt packed +3 rocket!
            (2800, OK),      # Dismiss dialogue
            (3600, MENU), (4000, UP), (4400, OK),   # Keepsakes: Sound Stone + Gifts 1/177!
            (6000, BACK), (6300, DOWN), (6600, DOWN), (7000, OK), (7400, DOWN),  # Battle Bestiary #2/55 EXP 3 Cookie!
        ],
    ),
    (
        'electro_specter_overload',
        7600,
        _tactics_ov(),
        0,
        [
            (600, MENU), (900, DOWN), (1200, OK),
            (1500, UP), (1750, UP), (2000, UP), (2250, UP), (2500, UP), (2850, OK),  # Electro Specter #51/55
            (3900, OK),      # Hero Bash
            (4700, OK),      # Star Bash
            (5400, RIGHT), (5850, OK),  # Bolt Bottle Rocket -> "Rocket overloads the mech!"
        ],
    ),
    (
        'twoson_mach_pizza',
        4800,
        _mach_pizza_ov(),
        0,
        [
            (700, OK),       # Open Twoson Mach Pizza counter
            (1800, DOWN),    # Highlight Large pizza ($238 -> Heals 240 HP (+3 Snk))
            (3100, OK),      # Buy Large pizza -> Refreshed & snack +3!
        ],
    ),
    (
        'teddy_bear_bodyguard',
        4800,
        _teddy_ov(),
        0,
        [
            (600, MENU), (900, DOWN), (1200, OK),
            (1500, UP), (1750, UP), (2000, UP), (2250, OK),  # Carbon Dog / high-tier foe
            (3200, OK),      # Hero Bashes -> Teddy bear blocked the hit! [TED] Taken 0!
        ],
    ),
    (
        'bestiary_boss_jump_and_status',
        8400,
        _teddy_ov(),
        0,
        [
            (600, MENU), (900, DOWN), (1200, OK),     # Open 55-enemy Bestiary
            (1700, DUEL),                             # R Boss jump -> #4/55 Starman Junior * ("Buzz Buzz shields you!")
            (2700, DUEL),                             # R Boss jump -> #7/55 Titanic Ant * ("PSI sweeps Antoids!")
            (3700, BACK), (4100, UP), (4500, OK),     # Open 25-dest Teleport
            (5100, DUEL),                             # R Town jump -> #14/25 Twoson!
            (6100, BACK), (6500, UP), (6900, OK),     # Open Party Status -> Ted 200 live readout!
        ],
    ),
    (
        'skip_dash_and_flavor_toast',
        8600,
        _skip_bakery_ov(),
        0,
        [
            (600, OK),                                # Open Onett Bakery shop
            (1300, DUEL),                             # R live window flavor -> Mint + "Flavor: Mint!" toast!
            (2100, DOWN), (2600, DOWN),               # Highlight Skip sandwich ($38, Speed 2x! 10s)
            (3400, OK),                               # Buy Skip sandwich -> "Skip dash! 2x speed!"
            (4300, BACK),                             # Exit Bakery shop
            (4800, LEFT, 600),                        # Auto 2x Skip dash across Bakery aisle!
            (5800, MENU),                             # Field Menu showing live Skp countdown!
            (6700, UP), (7100, OK),                   # Party Status showing live Skp countdown!
        ],
    ),
    (
        'mom_favorite_food_and_text_speed',
        8400,
        _mom_home_ov(),
        0,
        [
            (600, MENU), (1000, UP), (1400, OK),      # Party Status: PSI Gaming, Fav Pizza, R:Fast!
            (2400, DUEL),                             # R -> Text Speed Med
            (3200, DUEL),                             # R -> Text Speed Slow (persisted to save[0x121]=2!)
            (4200, BACK), (4600, BACK),               # Exit Status back to Mom in Onett home
            (5200, OK),                               # Talk to Mom -> Slow typewriter "Mom served Pizza!" + full HP/PP!
            (7400, OK),                               # Dismiss Mom's dialogue cleanly
        ],
    ),
    (
        'king_custom_pet_and_burger_heal',
        5800,
        _king_keepsakes_ov(),
        0,
        [
            (600, OK),                                # Talk to King -> "Spot: Woof! Woof! Spot wags his tail for Hero!"
            (2800, OK),                               # Dismiss King
            (3400, MENU), (3800, UP), (4200, OK),     # Party Status -> Bank $420 & Ted 200!
        ],
    ),
    (
        'burger_shop_fresh_heal',
        5800,
        _burger_heal_ov(),
        0,
        [
            (600, OK),                                # Open Onett Burger Shop (Strawberry/Banana flavor)
            (1300, DOWN), (1800, DOWN), (2300, DOWN), # Highlight Hamburger ($14 -> Heals 48 HP (+1 Snk)!)
            (3600, OK),                               # Buy Hamburger -> "Refreshed & snack +1!" (HP 12->60!)
            (4800, BACK),
        ],
    ),
    (
        'smash_critical_victory',
        8600,
        _smash_win_ov(),
        0,
        [
            (700, DUEL),                              # Engage Starman Jr. with Tee ball bat
            (1700, OK), (2400, OK), (3100, OK), (3800, OK),
            (4500, OK), (5200, OK), (5900, OK), (6600, OK),
            (7300, OK),                               # Turn 9 deterministic SMAAAASH!! YOU WON!
        ],
    ),
    (
        'party_shop_triage_and_junk',
        6200,
        _party_triage_shop_ov(),
        0,
        [
            (600, OK),                                # Open Burger Shop -> dynamic "Star" header + "HP  10"!
            (1500, DOWN), (2000, DOWN), (2500, DOWN), # Highlight Hamburger ($14, Heals 48 HP)
            (3700, OK),                               # Buy -> heals Star 10->25, header flips to "Shop" + "HP  60"!
            (5100, BACK),
        ],
    ),
    (
        'hotel_jeff_workshop_and_pet_status',
        7200,
        _hotel_jeff_pet_ov(),
        0,
        [
            (600, OK), (1400, OK),                    # Stay at Hotel Onett -> "Good morning, Hero! Bolt tinkered +1 Rk!"
            (3600, OK),                               # Dismiss morning dialogue
            (4300, MENU), (4800, UP), (5300, OK),     # Party Status: ALL 7/7 custom names (Hero, Bolt, Pet Spot, Fav Ramen, PSI Gaming)!
        ],
    ),
    (
        'hero_atm_previews_and_junk_need',
        6400,
        _hero_atm_ov(),
        0,
        [
            (600, OK),                                # Open "Hero ATM" -> live "Take $100 from bank."
            (1800, DOWN),                             # Highlight Withdraw All -> "Take all $250 from bank."
            (3000, DOWN),                             # Highlight Deposit $100 -> "Save $80 into bank."
            (4200, OK),                               # Deposit $80 -> "Deposited $80!"
            (5400, BACK),
        ],
    ),
    (
        'junk_shop_broken_and_need_hint',
        6000,
        _junk_shop_need_ov(),
        0,
        [
            (600, OK),                                # Open Burglin Park Junk Shop ($120 cash, Need $380 on Defense spray!)
            (1800, DOWN), (2300, DOWN), (2800, DOWN), (3300, DOWN),  # Broken spray can -> Fix->Defense spray +1Rk & Need $69!
            (4500, DOWN),                             # Broken iron -> Fix->Slime generator +2Rk & Need $29!
        ],
    ),
    (
        'gallery_backdrop_and_viewer_dossier',
        5600,
        _named(seed_save(1648, 1392, 4, flavor_ov=2)).hex(),
        4,
        [
            (700, MENU),                              # Open Battle Viewer E live Enemy Dossier (EXP, $, LV, Spd, Boss Tip & Boss encounter (*)!)
            (2400, RIGHT),                            # Next encounter dossier update (Rowdy Mouse Drop: Bread roll 1/32!)
            (3800, BACK),                             # Cycle battle window flavor live!
        ],
    ),
    (
        'service_fee_cash_window',
        4800,
        _service_fee_ov(),
        0,
        [
            (600, OK),                                # Talk to Onett Hospital Doctor
            (1400, BACK),                             # Skip to >Yes No + live "$20 ($80)" Service Fee & Cash window!
            (3100, OK),                               # Confirm heal -> "You're patched up, Hero!"
        ],
    ),
    (
        'shop_have_better_and_sell_prompt',
        5400,
        _shop_have_sell_ov(),
        0,
        [
            (600, OK),                                # Open Onett Drugstore -> "Off+4 (Have +8)" better-gear readout!
            (2100, UP),                               # Wrap to Sell 1 snack -> "Sell 1/3 snacks (+$10)" + "F Sell -> $90  Spc Exit"!
            (3700, OK),                               # Sell 1 snack -> "Sold 1 snack for $10!" ($80 -> $90)
        ],
    ),
    (
        'teleport_sanctuary_and_atm_keepsakes',
        7400,
        _teleport_sanc_ov(),
        0,
        [
            (600, MENU), (1000, OK),                  # Teleport #1/25 Onett: "Shop, Hotel, ATM, Hint" + "01 Giant Step [  ]"
            (2300, DUEL),                             # R -> Twoson: "Paula, Bike, Dept, Hint" + "02 Lilliput [OK]"!
            (3600, DUEL),                             # R -> Threed: "Tent, Zombies, Honey" + "Stone 1/8  Gifts 0/177"!
            (4900, BACK), (5300, UP), (5700, OK),     # Keepsakes: Sound Stone 1/8 + "ATM Card $250"!
        ],
    ),
    (
        'battle_4hero_command_previews',
        10400,
        _battle_previews_ov(),
        0,
        [
            (600, MENU), (900, DOWN), (1200, OK),
            (1500, UP), (1850, OK),                   # Battle Giygas -> Hero "Bash Off+8" & T1!
            (2700, RIGHT),                            # Hero PSI -> "4 PP -> PSI Gaming"!
            (3500, LEFT), (3850, OK),                 # Hero Bash -> Star turn
            (4500, DOWN),                             # Star Pray -> "Pray (0/4) Giygas!"
            (5500, UP), (5850, OK),                   # Star Bash -> Bolt turn
            (6500, DOWN), (6850, RIGHT),              # Bolt Guard -> "Free -> Halve hit"!
            (7700, UP), (8050, LEFT), (8400, OK),     # Bolt Shoot -> Zen turn
            (9000, RIGHT),                            # Zen Starstorm -> "8 PP -> Starstorm"!
        ],
    ),
    (
        'battle_victory_turn_wallet_wins',
        4200,
        _victory_summary_ov(),
        0,
        [
            (600, DUEL),                              # Engage Runaway Dog -> T1 + "Bash Off+8"!
            (1800, OK),                               # 1-turn KO -> "YOU WON! T1" + "Wallet $204  Wins 6" + "Next LV in ... EXP"!
        ],
    ),
]


def shoot(game, folder, name, ms, initial, entry, events):
    exe = game / 'boothush.exe'
    keys = controls(*events)
    mode, x, y, save, result = run(
        game, exe, folder, name, ms, keys,
        overlay=initial, start_night=entry, video=60, dashboard=True,
    )
    print(f'Shot {name}: mode={mode} pos=({x},{y}) HP={int.from_bytes(save[8:10], "big")}', flush=True)
    assert result['input_accounting']['delivered'] == len(keys)
    assert not result['video']['dropped_frames']
    d = folder / name
    verify_capture(exe, d / 'run', d / 'view.bmp', d / 'panel')
    render_movie(exe, d / 'run', d / 'panel', folder / (name + '.mp4'))
    frames = json.loads((d / 'run/run_manifest.json').read_bytes())['video']['captured_frames']
    shutil.rmtree(d / 'panel', ignore_errors=True)
    shutil.rmtree(d / 'run', ignore_errors=True)
    return frames


def finish(folder, out, frames):
    listing = folder / 'shots.txt'
    listing.write_text(
        ''.join(f"file '{name}.mp4'\n" for name, *_ in SHOTS),
        encoding='ascii',
    )
    subprocess.run(
        ['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i',
         listing, '-c', 'copy', '-movflags', '+faststart', out],
        check=True,
    )
    verify_movie(out, 1080, frames, 60)
    if out.stat().st_size > SHARE_LIMIT:
        small = out.with_stem(out.stem + '-Share')
        budget = int(SHARE_LIMIT * 0.94 * 8 * 60 / (frames * 1000)) - 112
        cmd = [
            'ffmpeg', '-v', 'error', '-nostdin', '-y', '-i', out,
            '-vf', 'scale=1280:720:flags=lanczos',
            '-c:v', 'libx264', '-preset', 'medium', '-b:v', f'{budget}k',
            '-maxrate', f'{int(budget * 1.3)}k', '-bufsize', f'{budget * 2}k',
            '-c:a', 'aac', '-b:a', '112k', '-movflags', '+faststart', small,
        ]
        subprocess.run(cmd, check=True)
        assert small.stat().st_size <= SHARE_LIMIT, small.stat().st_size
        verify_movie(small, 720, frames, 60)


def main():
    if len(sys.argv) != 4:
        raise SystemExit('Usage: python -B port/record_gadgets_and_tactics.py GAME WORK_DIR OUT.mp4')
    game, work, out = (Path(a).resolve() for a in sys.argv[1:4])
    work.mkdir(parents=True, exist_ok=False)
    total_frames = 0
    for name, ms, initial, entry, events in SHOTS:
        total_frames += shoot(game, work, name, ms, initial, entry, events)
    finish(work, out, total_frames)
    print(f'DONE: {out}', flush=True)


if __name__ == '__main__':
    main()
