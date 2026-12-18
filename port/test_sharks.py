"""End-to-end tests for MOTHERBOARD 2 v1.2.0: Onett Arcade, Sharks (Pogo Punk),
Frank Fly, Frankystein Mark II, Mayor B.H. Pirkle (Key to the Shack) and
unlocking the Traveling Entertainer's Shack into Giant Step.

    python -B port/test_sharks.py GAME WORK_DIR
"""
from pathlib import Path
from struct import pack_into, unpack
import sys

from verify import controls, run


UP, DOWN, LEFT, RIGHT, E, F, R, BACK = 1, 2, 4, 8, 64, 128, 256, 512

TOWN_MAP = 15
SH_GUARD, SH_FRANK, SH_ROBOT, SH_KEY, SH_UNLOCK, SH_ACTIVE = 1, 2, 4, 8, 16, 32


def taps(start, *buttons, step=260):
    return [(start + i * step, b) for i, b in enumerate(buttons)]


def seed_save(x, y, direction, *, story=TOWN_MAP, hp=60, pp=10, goods=5, xp=240,
              cash=120, victories=5, location=0, shflags=SH_ACTIVE):
    buf = bytearray(256)
    pack_into(
        '>16H', buf, 0,
        0x5044, x, y, direction, hp, pp, goods, xp, cash, victories,
        location, 0, story, 0, 1, 1,
    )
    buf[0x2d] = shflags
    return buf.hex()


def read_state(folder, name, save):
    stats = unpack('>16H', save)
    raw = (folder / (name + '.bhs')).read_bytes()[-256:]
    return stats, raw[0x2d]


def test(game, folder):
    folder.mkdir(parents=True, exist_ok=True)
    exe = game / 'boothush.exe'

    # 1. Locked shack gate before beating Frank & getting Mayor Pirkle's Key.
    locked_seed = seed_save(1456, 592, 0, shflags=SH_ACTIVE)
    keys = controls((700, UP, 700))
    mode, x, y, save, res = run(
        game, exe, folder, 'locked_shack', 2200, keys,
        battery='locked_shack.bhs', overlay=locked_seed, start_night=36,
    )
    stats, shf = read_state(folder, 'locked_shack', save)
    assert res['input_accounting']['delivered'] == len(keys)
    assert mode == 2 and y < 700 and shf == SH_ACTIVE, (mode, x, y, hex(shf))
    print('PASS 1/5 - Locked Giant Step Shack gate before Mayor Pirkle verified.', flush=True)

    # 2. Arcade Yard Shark (Pogo Punk) -> Frank Fly -> back-to-back Frankystein Mark II -> Frank free rest!
    keys = controls(
        *taps(800, F, BACK),                        # Talk to Shark (npc=143) -> Pogo Punk!
        *taps(2200, F),                             # Turn 1: Bash
        *taps(3200, F),                             # Turn 2: Bash
        *taps(4200, F),                             # Turn 3: Bash -> Pogo Punk defeated!
        *taps(5600, F),                             # Dismiss victory -> SH_GUARD
        *taps(6900, BACK),                          # Dismiss Shark steps aside
        *taps(7600, E, F),                          # Jump behind Arcade to Frank (1616,1640)
        *taps(9100, F, BACK),                       # Challenge Frank Fly (BATTLES[7])!
        *taps(10600, RIGHT, F),                     # Turn 1 Frank: PSI Rockin! (0->1, ~55 dmg)
        *taps(11700, LEFT, F),                      # Turn 2 Frank: Bash (1->0) -> Frank defeated!
        *taps(13100, F),                            # Dismiss victory -> Frank summons Frankystein Mark II!
        *taps(14700, BACK),                         # Start Frankystein Mark II (BATTLES[8] dual-layer!)
        *taps(16300, RIGHT, F),                     # Turn 1 Robot: PSI Rockin! (0->1, ~55 dmg)
        *taps(17400, LEFT, F),                      # Turn 2 Robot: Bash (1->0)
        *taps(18500, F),                            # Turn 3 Robot: Bash
        *taps(19600, F),                            # Turn 4 Robot: Bash
        *taps(20700, F),                            # Turn 5 Robot: Bash -> WIN!
        *taps(22200, F),                            # Dismiss victory -> Frank tells about Mayor Pirkle!
        *taps(23800, BACK),                         # Dismiss Frank post speech
        *taps(24800, F, BACK, F),                   # Frank free rest -> Yes -> Full HP & PP!
        *taps(26400, BACK),                         # Dismiss rest message
    )
    mode, x, y, save, res = run(
        game, exe, folder, 'leg1_sharks_frank_robot', 27800, keys,
        battery='leg1_sharks_frank_robot.bhs', start_night=36,
    )
    stats, shf = read_state(folder, 'leg1_sharks_frank_robot', save)
    assert res['input_accounting']['delivered'] == len(keys)
    assert shf == (SH_ACTIVE | SH_GUARD | SH_FRANK | SH_ROBOT), (mode, x, y, stats, hex(shf))
    assert stats[4] >= 60 and stats[5] == 10, ('expected Frank full rest HP/PP', stats[4], stats[5])
    print('PASS 2/5 - Sharks (Pogo Punk), Frank Fly, Frankystein Mark II & Frank rest verified.', flush=True)

    # 3. Onett City Hall (1F -> Reception -> 2F) -> Mayor B.H. Pirkle decline & accept -> Key to the Shack!
    city_seed = seed_save(
        1616, 1640, 0, hp=stats[4], pp=10, goods=stats[6], xp=stats[7],
        cash=stats[8], victories=stats[9], shflags=shf,
    )
    keys = controls(
        *taps(800, E, F),                           # Jump outside Onett City Hall (1656,1344)
        (2300, UP, 700),                            # Enter City Hall 1F!
        *taps(3800, E, F),                          # Jump to City Hall 1F inner stairs (7704,616)
        (5300, LEFT, 700),                          # Enter City Hall 1F Reception!
        *taps(6800, E, F),                          # Jump to stairs up to 2F (7712,872)
        (8300, LEFT, 700),                          # Enter City Hall 2F (Mayor's Office)!
        *taps(9800, E, F),                          # Jump in front of Mayor B.H. Pirkle (7872,224)
        *taps(11300, F, BACK, RIGHT, F),            # Decline responsibility -> Mayor's "big cheese" rebuke!
        *taps(12900, BACK),                         # Dismiss rebuke
        *taps(13700, F, BACK, F),                   # Accept -> Mayor Pirkle gives Key to the Shack!
        *taps(15300, BACK),                         # Dismiss Key message
    )
    mode, x, y, save, res = run(
        game, exe, folder, 'leg2_city_hall_mayor', 16600, keys,
        battery='leg2_city_hall_mayor.bhs', overlay=city_seed, start_night=36,
    )
    stats2, shf2 = read_state(folder, 'leg2_city_hall_mayor', save)
    assert res['input_accounting']['delivered'] == len(keys)
    assert shf2 == (SH_ACTIVE | SH_GUARD | SH_FRANK | SH_ROBOT | SH_KEY), (mode, x, y, hex(shf2))
    print('PASS 3/5 - Onett City Hall 1F/2F & Mayor B.H. Pirkle Shack Key verified.', flush=True)

    # 4. Unlock Traveling Entertainer's Shack with Key to the Shack and walk inside into Giant Step!
    unlock_seed = seed_save(
        7872, 224, 0, hp=stats2[4], pp=10, goods=stats2[6], xp=stats2[7],
        cash=stats2[8], victories=stats2[9], shflags=shf2,
    )
    keys = controls(
        *taps(800, E, F),                           # Jump outside Traveling Entertainer's Shack (1456,592)
        (2300, UP, 700),                            # Unlock Shack with Key to the Shack!
        *taps(3700, BACK),                          # Dismiss unlock message
        (4500, UP, 700),                            # Step straight inside Shack -> Giant Step!
    )
    mode, x, y, save, res = run(
        game, exe, folder, 'leg3_unlock_shack', 6400, keys,
        battery='leg3_unlock_shack.bhs', overlay=unlock_seed, start_night=36,
    )
    stats3, shf3 = read_state(folder, 'leg3_unlock_shack', save)
    assert res['input_accounting']['delivered'] == len(keys)
    assert shf3 == (SH_ACTIVE | SH_GUARD | SH_FRANK | SH_ROBOT | SH_KEY | SH_UNLOCK), hex(shf3)
    assert x > 6800 and y > 1300, ('expected inside Giant Step Shack', x, y)
    print('PASS 4/5 - Key to the Shack unlocks Traveling Entertainer Shack into Giant Step.', flush=True)

    # 5. Reload round-trip verifying 256-byte save & Keepsakes screen!
    saved = (folder / 'leg3_unlock_shack.bhs').read_bytes()[-256:].hex()
    keys = controls(*taps(800, E, UP, F, step=350))
    mode, x, y, save, res = run(
        game, exe, folder, 'leg4_reload_keepsakes', 2800, keys,
        battery='leg4_reload_keepsakes.bhs', overlay=saved, start_night=36,
    )
    stats4, shf4 = read_state(folder, 'leg4_reload_keepsakes', save)
    assert res['input_accounting']['delivered'] == len(keys)
    assert mode == 3 and shf4 == shf3 and stats4[12] == TOWN_MAP, (mode, hex(shf4), stats4[12])
    print('PASS 5/5 - 256-byte reload round-trip & Keepsakes Key to Shack verified.', flush=True)


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
