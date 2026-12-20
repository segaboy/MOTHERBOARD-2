"""Check that winning, saving at YOU WON, and resuming award a boss once.

    python -B port/test_checkpoints.py GAME NEW_EVIDENCE
"""
import json
from pathlib import Path
import subprocess
import sys

from test_fourside import DEPT_BLACKOUT, MOONSIDE_ENTER, seed_save, taps
from test_paula import CABIN_BADGE, CABIN_KEY, PF_KEY, seed_save as paula_save
from test_sharks import SH_ACTIVE, SH_GUARD
from verify import controls, replay, run

OK, BACK, RIGHT, LEFT = 128, 512, 8, 4


def continue_opening(game, out, checkpoint):
    """Promote the working record into slot 1 using the normal opening menu."""
    slot = bytearray(2048)
    slot[:256] = checkpoint
    slot[511] = 1
    # A separate slot must remain unchanged through snapshot and Continue.
    slot[1024:1280] = checkpoint
    slot[1024 + 46:1024 + 48] = b'\0\0'
    slot[1024 + 240:1024 + 245] = b'Other'
    pad = controls((6020, 64), (9200, 64), (11020, OK), (11680, OK))
    replay(out/'continue.json', pad)
    args = [game/'boothush.exe', '--machine', 'custom', '--strict-full',
            '--board', game/'Phase-Distorter.bhm', '--images', game/'images.json',
            '--coalesce-polls', '--warp-idle', '--idle-labels', game/'dashboard.json',
            '--skip-media', '--ticks', '500000000', '--timeout-ms', '60000',
            '--until-us', '13900000', '--input', out/'continue.json',
            '--overlay', 'genesis.work_ram_64k:49:01',
            '--overlay', 'pce.cd_work_ram_64k:0:' + slot.hex(),
            '--inspect-bank', 'pce.cd_work_ram_64k:0:2048']
    p = subprocess.run(args, capture_output=True, timeout=75)
    (out/'opening.json').write_bytes(p.stdout)
    assert p.returncode == 0, (p.stdout[:300], p.stderr[:300])
    m = json.loads(p.stdout)
    assert m['status'] == 'guest_time_limit' and m['input_accounting']['delivered'] == len(pad)
    bank = bytes.fromhex(m['inspections'][0]['bytes'])
    assert bank[511] == 1 and bank[512:768] == checkpoint
    assert bank[1024:] == slot[1024:], 'Continue damaged another slot'
    return bank[:240]


def test(game, out):
    out.mkdir(parents=True, exist_ok=False)

    def play(name, ms, keys, slot, start=36, seed=None):
        mode, _, _, _, report = run(game, game/'boothush.exe', out, name,
                                    ms, keys, battery=slot, overlay=seed,
                                    start_night=start, dashboard=False)
        assert report['input_accounting']['delivered'] == len(keys)
        return mode, (out/slot).read_bytes()[-256:]

    fight = controls((800, OK), (1060, BACK), (2200, OK))
    mode, win = play('victory', 2890, fight, 'interrupted.bhs')
    assert mode == 5 and win[45] == SH_ACTIVE and win[18:20] == b'\0\x06'
    _, normal = play('uninterrupted', 3960, fight+controls((3200, OK)), 'normal.bhs')
    assert normal[45] == SH_ACTIVE | SH_GUARD
    _, resumed = play('resumed', 1800, [], 'interrupted.bhs')
    assert resumed == normal, 'Reload must keep the gate open and award EXP, cash and drops once'
    assert resumed[46:48] == b'\0\0'
    _, again = play('reload_again', 1800, [], 'interrupted.bhs')
    assert again == normal, 'A second reload repeated the victory'
    assert continue_opening(game, out, win) == normal[:240]
    print('PASS - chapter and opening saves resume the same victory exactly once.')

    # Carpainter gives the cabin key only after the post-victory dialogue.
    # Quitting there must keep the handoff pending, even after dismissing YOU WON.
    seed = paula_save(7552, 1936, story=CABIN_BADGE, hp=90, pflags=15)
    pad = controls(*taps(700, OK, BACK, OK, BACK), *taps(3200, RIGHT, OK),
                   (4300, OK), *taps(5300, LEFT, OK), (6500, OK))
    mode, pending = play('carpainter', 7100, pad, 'carpainter.bhs', 8, seed)
    assert mode == 2 and pending[25] == CABIN_BADGE and not pending[232] & PF_KEY
    _, awarded = play('key_reload', 1800, controls((800, BACK)), 'carpainter.bhs', 8)
    assert awarded[25] == CABIN_KEY and awarded[232] & PF_KEY
    assert awarded[46:48] == b'\0\0' and awarded[14:20] == pending[14:20]
    print('PASS - interrupting Carpainter dialogue retains the cabin key handoff.')

    # Lose Ness on the first enemy turn with Paula missing, then let Jeff win.
    seed = seed_save(6000, 5088, 0, story=DEPT_BLACKOUT, hp=1, xp=65000, jxp=65000,
                     location=16, fflags=15)
    pad = controls((800, OK), (1120, BACK),
                   *[press for i in range(6) for press in taps(2300+1000*i, RIGHT, OK)])
    _, spook = play('jeff', 8900, pad, 'spook.bhs', 31, seed)
    assert spook[24:26] == MOONSIDE_ENTER.to_bytes(2, 'big') and spook[36] == 31
    assert spook[8:10] == b'\0\1', 'A Jeff-only victory left Ness unconscious'
    _, after = play('jeff_reload', 1800, [], 'spook.bhs', 31)
    assert after == spook
    print('PASS - Ness recovers after Jeff defeats the Dept. Store Spook.')


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
