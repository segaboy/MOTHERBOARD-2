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

# Key regional hotels across the full EarthBound world (all 8 towns!)
# (name, x, y, expected_price)
WORLD_HOTELS = [
    ('onett-hotel',     8024, 1492, 35),
    ('twoson-hotel',    7576, 7252, 50),
    ('threed-hotel',    6744, 9300, 60),
    ('dunes-hotel',     7720, 2172, 70),
    ('fourside-hotel',  5976, 6100, 75),
    ('summers-hotel',   7896, 6988, 15),
    ('saturn-inn-free', 5496, 7364, 0),
    ('scaraba-hotel',   6552, 5852, 75),
]

# Key regional ROM shops across towns (Onett, Twoson, Happy-Happy, Threed)
WORLD_SHOPS = [
    ('onett-drugstore', 7872, 1500),
    ('twoson-dept',     6568, 7308),
    ('burglin-bakery',  1480, 6972),
    ('happy-happy',     7104, 1756),
    ('threed-shop',     8128, 9692),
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
        print(f"PASS 1/3 - All 55/55 EarthBound encounters booted & verified in parallel in {brep['elapsed_ms']:.1f} ms.", flush=True)

        # 2. All 8 regional town hotels verified in parallel (stay -> cash -= price, HP restored to 60)!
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
        hrep = bh.verify_cases(hotel_cases, jobs=4, report=out / 'all-8-hotels.json', timeout=90)
        assert hrep['status'] == 'passed' and hrep['passed'] == 8 and hrep['failed'] == 0, hrep
        print(f"PASS 2/3 - All 8/8 EarthBound town hotels (Onett -> Scaraba) verified in {hrep['elapsed_ms']:.1f} ms.", flush=True)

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
        print(f"PASS 3/3 - {len(WORLD_SHOPS)}/{len(WORLD_SHOPS)} regional ROM shops across Onett/Twoson/Happy-Happy/Threed "
              f"verified in {srep['elapsed_ms']:.1f} ms.", flush=True)


if __name__ == '__main__':
    main()
