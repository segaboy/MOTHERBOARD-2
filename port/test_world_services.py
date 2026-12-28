"""Comprehensive parallel headless audit of ALL 55 encounters in Battle Viewer
plus multi-town world services (8 hotels, 6 hint shops, regional ROM shops)
using BootHush's parallel --verify-suite engine.

    python -B port/test_world_services.py GAME CARTRIDGE OUT_DIR
"""
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SDK = Path(os.environ.get('BOOTHUSH_SDK') or (ROOT.parent / 'boothush' / 'sdk')).resolve()
sys.path.insert(0, str(SDK))
from boothush import BootHush

from test_shops_and_flavors import (
    BACK, DOWN, OK, SAVE, RAM, VRAM, plane_a_text, seed_save, taps,
)
from verify import controls, replay

# All 14 live DAY_FLAGS hotels, free rest houses & hot springs across EarthBound!
# (name, x, y, expected_price)
WORLD_HOTELS = [
    ('onett-hotel',       8024, 1492, 35),
    ('twoson-hotel',      7576, 7252, 50),
    ('threed-hotel',      6744, 9300, 60),
    ('winters-rest',      4152, 5988, 0),
    ('saturn-hotspring',   528, 7396, 0),
    ('dunes-hotel',       7720, 2172, 70),
    ('fourside-hotel',    5976, 6100, 75),
    ('summers-hotel',     7896, 6988, 15),
    ('monkey-inn-free',   5496, 7364, 0),
    ('tenda-inn-free',     464,  132, 0),
    ('tenda-hotspring',    304,  180, 0),
    ('scaraba-hotel',     6552, 5852, 75),
    ('magicant-dream',    7544, 8028, 0),
    ('magicant-mom-rest', 6312, 4436, 0),
]

# All 6 EarthBound Hint Shops (Onett -> Scaraba)
# (name, x, y, expected_price)
WORLD_HINTS = [
    ('onett-hint',     8048, 1244, 35),
    ('twoson-hint',    8048, 7260, 50),
    ('threed-hint',    8048, 9820, 60),
    ('fourside-hint',  2776, 4468, 75),
    ('summers-hint',   6288, 2700, 150),
    ('scaraba-hint',   1360, 4692, 100),
]

# Regional Hospital Doctors & Free Healers across towns
# (name, x, y, expected_price, expected_service_code)
WORLD_MEDICS = [
    ('onett-doctor',      7264, 1244, 20, 3),
    ('onett-healer',      7248, 1020,  0, 4),
    ('twoson-doctor',     7776, 7388, 30, 3),
    ('happy-happy-doc',   7576, 1764, 35, 3),
    ('threed-doctor',     7264, 9948, 40, 3),
    ('fourside-healer',   5584, 6236,  0, 4),
    ('summers-doctor',    7264, 9692, 70, 3),
    ('scaraba-doctor',    7824, 8532, 80, 3),
]

# Regional telephones (sprite=216 desk/payphones + Dalaam Talking Rock!)
# (name, x, y, direction)
WORLD_PHONES = [
    ('onett-drugstore-payphone', 7800, 1504, 4),
    ('happy-happy-phone',        7032, 1760, 4),
    ('summers-hotel-phone',      6720, 9428, 0),
    ('dalaam-talking-rock',      6936, 8332, 0),
]

# Key regional ROM shops across towns (Onett -> Happy-Happy Stand -> Threed -> Magicant)
WORLD_SHOPS = [
    ('onett-drugstore',   7872, 1500),
    ('twoson-dept',       6568, 7308),
    ('twoson-mach-pizza', 6528, 7780),
    ('burglin-bakery',    1480, 6972),
    ('happy-happy',       7104, 1756),
    ('happy-happy-stand', 3984, 7756),
    ('threed-shop',       8128, 9692),
    ('threed-mach-pizza', 7040, 9444),
    ('magicant-shop',     7568, 7772),
]


def main():
    if len(sys.argv) != 4:
        raise SystemExit('Usage: python -B port/test_world_services.py GAME CARTRIDGE OUT_DIR')
    game, cart, out = (Path(a).resolve() for a in sys.argv[1:4])
    out.mkdir(parents=True, exist_ok=True)
    exe = Path(os.environ.get('BOOTHUSH_EXE') or (game / 'boothush.exe')).resolve(strict=True)
    bh = BootHush(exe)

    with bh.open_cartridge(cart, check_design=True, scratch_parent=out) as mount:
        board = str(mount.board)
        images = str(mount.images)
        labels = str(mount.root / 'game' / 'assets' / 'dashboard.json')

        # 1. All 55 encounters verified headlessly in parallel via Battle Viewer entry keys!
        #    Encounters 0..39 -> key = 80 + foe; Encounters 40..54 -> key = 160 + (foe - 40)
        battle_cases = []
        for foe in range(55):
            key = (80 + foe) if foe < 40 else (160 + foe - 40)
            battle_cases.append({
                'name': f'battle-{foe:02d}',
                'argv': [
                    '--board', board, '--images', images,
                    '--ticks', '40000000', '--until-us', '550000', '--timeout-ms', '15000',
                    '--warp-idle', '--idle-labels', labels, '--skip-media', '--skip-audio',
                    '--overlay', f'{RAM}:48:{key:02x}',
                    '--inspect-bank', f'{RAM}:4:1',    # mode == 4 (BATTLE)
                    '--inspect-bank', f'{RAM}:19:1',   # foe index == foe
                ],
                'expect': {
                    'status': 'guest_time_limit',
                    'inspections': [
                        {'bytes': '04'},
                        {'bytes': f'{foe:02x}'},
                    ],
                },
            })

        brep = bh.verify_cases(battle_cases, jobs=4, report=out / 'all-55-battles.json', timeout=90)
        assert brep['status'] == 'passed' and brep['passed'] == 55 and brep['failed'] == 0, brep
        print(f"PASS 1/5 - All 55/55 EarthBound encounters booted & verified in parallel in {brep['elapsed_ms']:.1f} ms "
              f"(speedup {brep['summary']['speedup']:.2f}x).", flush=True)

        # 2. All 13 regional town hotels & free inns verified in parallel (stay -> cash -= price, HP restored to 60)!
        hotel_in = out / 'hotel_input.json'
        replay(hotel_in, controls(*taps(600, OK, OK, OK, gap=450)))
        hotel_cases = []
        for name, hx, hy, price in WORLD_HOTELS:
            start_cash = 200
            exp_cash = start_cash - price
            seed = seed_save(hx, hy, 0, hp=14, pp=2, xp=240, cash=start_cash)
            hotel_cases.append({
                'name': name,
                'argv': [
                    '--board', board, '--images', images,
                    '--ticks', '80000000', '--until-us', '2800000', '--timeout-ms', '20000',
                    '--coalesce-polls', '--warp-idle', '--idle-labels', labels, '--skip-media', '--skip-audio',
                    '--input', str(hotel_in),
                    '--overlay', f'{SAVE}:0:{seed}',
                    '--inspect-bank', f'{SAVE}:8:2',    # HP -> 60 (0x003c)
                    '--inspect-bank', f'{SAVE}:16:2',   # cash -> start_cash - price
                ],
                'expect': {
                    'status': 'guest_time_limit',
                    'inspections': [
                        {'bytes': '003c'},
                        {'bytes': f'{exp_cash:04x}'},
                    ],
                },
            })
        hrep = bh.verify_cases(hotel_cases, jobs=4, report=out / 'all-14-hotels.json', timeout=90)
        assert hrep['status'] == 'passed' and hrep['passed'] == len(WORLD_HOTELS) and hrep['failed'] == 0, hrep
        print(f"PASS 2/5 - All {len(WORLD_HOTELS)}/{len(WORLD_HOTELS)} EarthBound inns & rest houses (Onett -> Magicant) "
              f"verified in {hrep['elapsed_ms']:.1f} ms.", flush=True)

        # 3. Multi-town ROM shops open live shop UI (mode=MENU=3) & exit cleanly in parallel!
        shop_in = out / 'shop_input.json'
        replay(shop_in, controls(*taps(600, OK, gap=400)))
        shop_cases = []
        for name, sx, sy in WORLD_SHOPS:
            seed = seed_save(sx, sy, 0, cash=500, goods=2)
            shop_cases.append({
                'name': name,
                'argv': [
                    '--board', board, '--images', images,
                    '--ticks', '50000000', '--until-us', '1200000', '--timeout-ms', '20000',
                    '--coalesce-polls', '--warp-idle', '--idle-labels', labels, '--skip-media', '--skip-audio',
                    '--input', str(shop_in),
                    '--overlay', f'{SAVE}:0:{seed}',
                    '--inspect-bank', f'{RAM}:4:1',     # mode == 3 (MENU/SHOP)
                    '--inspect-bank', f'{VRAM}:49152:512',
                ],
                'expect': {
                    'status': 'guest_time_limit',
                    'inspections': [
                        {'bytes': '03'},
                        {'bytes': {'$len': 1024}},
                    ],
                },
            })
        srep = bh.verify_cases(shop_cases, jobs=4, report=out / 'regional-shops.json', timeout=90)
        assert srep['status'] == 'passed' and srep['passed'] == len(WORLD_SHOPS) and srep['failed'] == 0, srep
        print(f"PASS 3/5 - {len(WORLD_SHOPS)}/{len(WORLD_SHOPS)} regional ROM shops across Onett -> Magicant "
              f"verified in {srep['elapsed_ms']:.1f} ms.", flush=True)

        # 4. Newly captured regional payphones/desk phones (sprite 216 + Dalaam Talking Rock) & Scaraba Hotel ATM!
        svc_cases = []
        for name, px, py, pdir in WORLD_PHONES:
            seed = seed_save(px, py, pdir, victories=6, bank_cash=100, bank_wins=2)
            svc_cases.append({
                'name': name,
                'argv': [
                    '--board', board, '--images', images,
                    '--ticks', '50000000', '--until-us', '1400000', '--timeout-ms', '20000',
                    '--coalesce-polls', '--warp-idle', '--idle-labels', labels, '--skip-media', '--skip-audio',
                    '--input', str(shop_in),
                    '--overlay', f'{SAVE}:0:{seed}',
                    '--inspect-bank', f'{RAM}:62:1',    # last_service == 1 (phone)
                    '--inspect-bank', f'{SAVE}:58:2',   # bank_cash == 200 (0x00c8)
                ],
                'expect': {
                    'status': 'guest_time_limit',
                    'inspections': [{'bytes': '01'}, {'bytes': '00c8'}],
                },
            })
        # Scaraba Hotel ATM (NPC 1375 at 6584, 5824)
        atm_seed = seed_save(6584, 5844, 0, victories=6, bank_cash=100, bank_wins=2)
        svc_cases.append({
            'name': 'scaraba-hotel-atm',
            'argv': [
                '--board', board, '--images', images,
                '--ticks', '50000000', '--until-us', '1400000', '--timeout-ms', '20000',
                '--coalesce-polls', '--warp-idle', '--idle-labels', labels, '--skip-media', '--skip-audio',
                '--input', str(shop_in),
                '--overlay', f'{SAVE}:0:{atm_seed}',
                '--inspect-bank', f'{RAM}:4:1',     # mode == 3 (ATM menu)
                '--inspect-bank', f'{RAM}:62:1',    # last_service == 2 (ATM)
            ],
            'expect': {
                'status': 'guest_time_limit',
                'inspections': [{'bytes': '03'}, {'bytes': '02'}],
            },
        })
        vrep = bh.verify_cases(svc_cases, jobs=4, report=out / 'phones-and-atm.json', timeout=90)
        assert vrep['status'] == 'passed' and vrep['passed'] == len(svc_cases) and vrep['failed'] == 0, vrep
        print(f"PASS 4/5 - {len(WORLD_PHONES)} regional phones (Onett/Happy-Happy/Summers/Dalaam) + Scaraba ATM "
              f"verified in {vrep['elapsed_ms']:.1f} ms.", flush=True)

        # 5. All 6/6 Hint Shops + 8 regional Hospital Doctors & Healers verified in parallel!
        hm_cases = []
        for name, hx, hy, price in WORLD_HINTS:
            start_cash = 300
            exp_cash = start_cash - price
            seed = seed_save(hx, hy, 0, cash=start_cash)
            hm_cases.append({
                'name': name,
                'argv': [
                    '--board', board, '--images', images,
                    '--ticks', '80000000', '--until-us', '2800000', '--timeout-ms', '20000',
                    '--coalesce-polls', '--warp-idle', '--idle-labels', labels, '--skip-media', '--skip-audio',
                    '--input', str(hotel_in),
                    '--overlay', f'{SAVE}:0:{seed}',
                    '--inspect-bank', f'{RAM}:62:1',    # last_service == 5 (hint)
                    '--inspect-bank', f'{SAVE}:16:2',   # cash -> start_cash - price
                ],
                'expect': {
                    'status': 'guest_time_limit',
                    'inspections': [{'bytes': '05'}, {'bytes': f'{exp_cash:04x}'}],
                },
            })
        for name, mx, my, price, svc_code in WORLD_MEDICS:
            start_cash = 300
            exp_cash = start_cash - price
            seed = seed_save(mx, my, 0, hp=14, pp=2, xp=240, cash=start_cash)
            hm_cases.append({
                'name': name,
                'argv': [
                    '--board', board, '--images', images,
                    '--ticks', '80000000', '--until-us', '2800000', '--timeout-ms', '20000',
                    '--coalesce-polls', '--warp-idle', '--idle-labels', labels, '--skip-media', '--skip-audio',
                    '--input', str(hotel_in),
                    '--overlay', f'{SAVE}:0:{seed}',
                    '--inspect-bank', f'{RAM}:62:1',    # last_service == 3 (doc) or 4 (healer)
                    '--inspect-bank', f'{SAVE}:8:2',    # HP -> 60 (0x003c)
                    '--inspect-bank', f'{SAVE}:16:2',   # cash -> start_cash - price
                ],
                'expect': {
                    'status': 'guest_time_limit',
                    'inspections': [
                        {'bytes': f'{svc_code:02x}'},
                        {'bytes': '003c'},
                        {'bytes': f'{exp_cash:04x}'},
                    ],
                },
            })
        hmrep = bh.verify_cases(hm_cases, jobs=4, report=out / 'hints-and-medics.json', timeout=90)
        assert hmrep['status'] == 'passed' and hmrep['passed'] == len(hm_cases) and hmrep['failed'] == 0, hmrep
        print(f"PASS 5/5 - All {len(WORLD_HINTS)}/{len(WORLD_HINTS)} Hint Shops + {len(WORLD_MEDICS)} regional Doctors/Healers "
              f"verified in {hmrep['elapsed_ms']:.1f} ms.", flush=True)


if __name__ == '__main__':
    main()
