"""Regression test for BootHush .bhc cartridge packaging, private_media guard and execution.

    python -B port/test_cartridge.py GAME WORK_DIR [--boothush EXE] [--sdk SDK]

1. Verifies `tools/game.py doctor` succeeds against pinned BootHush & machine locks.
2. Confirms packing a private_media=true .bhc inside the Git repository is REJECTED.
3. Packs a fresh .bhc in WORK_DIR (outside Git), verifies it through `bh_board_open`,
   and runs `tools/game.py test` directly against the closed .bhc file (both Onett boot
   and Finale Mode 35 Magicant check with isolated temporary save RAM).
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('game', type=Path)
    cli.add_argument('work', type=Path)
    cli.add_argument('--boothush', type=Path, default=None)
    cli.add_argument('--sdk', type=Path, default=None)
    args = cli.parse_args()

    game = args.game.resolve()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    tool = [sys.executable, '-B', str(ROOT / 'tools' / 'game.py')]
    if args.boothush:
        tool.extend(['--boothush', str(args.boothush.resolve())])
    if args.sdk:
        tool.extend(['--sdk', str(args.sdk.resolve())])

    # 1. Doctor check
    doc_proc = subprocess.run([*tool, 'doctor'], capture_output=True, text=True, check=True)
    doc = json.loads(doc_proc.stdout)
    assert doc['status'] == 'ok', doc
    print('OK 1/4 - tools/game.py doctor passed:', doc['pins']['lock_sha256'][:16], flush=True)

    # 2. Private media inside Git must be rejected
    bad_dest = ROOT / 'should-not-pack-private.bhc'
    assert not bad_dest.exists()
    bad_proc = subprocess.run(
        [*tool, 'pack', str(game), '--output', str(bad_dest), '--build', '1', '--channel', 'dev'],
        capture_output=True, text=True,
    )
    assert bad_proc.returncode != 0 and not bad_dest.exists(), 'private_media .bhc inside Git was not rejected!'
    print('OK 2/4 - private_media=true Git-repo guard rejected in-tree .bhc destination.', flush=True)

    # 3. Pack fresh .bhc outside Git
    bhc = work / 'motherboard-2-test.bhc'
    if bhc.exists():
        bhc.unlink()
    pack_proc = subprocess.run(
        [*tool, 'pack', str(game), '--output', str(bhc), '--build', '1', '--channel', 'release'],
        capture_output=True, text=True, check=True,
    )
    packed = json.loads(pack_proc.stdout)
    assert packed['private_media'] is True and bhc.is_file(), packed
    print(f"OK 3/4 - packed {bhc.name}: {packed['bytes']:,} bytes, sha256={packed['sha256'][:16]}", flush=True)

    # 4. Verify + headless gameplay tests directly against the .bhc
    ev = work / 'bhc-evidence'
    test_proc = subprocess.run(
        [*tool, 'test', str(bhc), '--evidence', str(ev)],
        capture_output=True, text=True,
    )
    assert test_proc.returncode == 0, f'game.py test failed:\nstdout={test_proc.stdout}\nstderr={test_proc.stderr}'
    tested = json.loads(test_proc.stdout)
    assert tested['status'] == 'ok' and tested['finale_story'] == 79 and tested['finale_hp'] == 144, tested
    print('OK 4/4 - .bhc verified through bh_board_open and passed Onett + Finale headless runs.', flush=True)
    print('PASS - BootHush .bhc cartridge packaging, privacy guard and execution verified.', flush=True)


if __name__ == '__main__':
    main()
