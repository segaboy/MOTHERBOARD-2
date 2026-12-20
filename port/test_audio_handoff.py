"""Check both guest sequencers at the opening DAC to field transition.

python -B port/test_audio_handoff.py GAME NEW_EVIDENCE
The synthetic Continue record lives only in a temporary RAM overlay.
"""
import json
from pathlib import Path
import struct
import subprocess
import sys

from verify import controls, replay


def test(game, out):
    out.mkdir(parents=True, exist_ok=False)
    exe = game / ('boothush.exe' if sys.platform == 'win32' else 'boothush')
    # File 1, Ness's room, first story stage. Continue before any field input.
    slot = struct.pack('>13H', 0x5044, 8120, 1104, 6, 30, 10, 3, 0, 20, 0, 2, 1, 1)
    pad = out/'buttons.json'
    keys = controls((6020, 64), (9200, 64), (11020, 128), (11680, 128))
    replay(pad, keys)

    def observe(name, stop, opening):
        args = [exe, '--machine', 'custom', '--strict-full',
                '--board', game/'Phase-Distorter.bhm', '--images', game/'images.json',
                '--coalesce-polls', '--warp-idle', '--idle-labels', game/'dashboard.json',
                '--skip-media', '--ticks', '1800000000', '--timeout-ms', '120000',
                '--until-us', str(stop), '--overlay', f'genesis.work_ram_64k:49:{opening:02x}',
                '--inspect-bank', 'pce.ram_8k:0:5',
                '--inspect-bank', 'genesis.z80_sram_8k:8160:5',
                '--inspect-bank', 'genesis.work_ram_64k:4:2',
                '--inspect-bank', 'pce.ram_8k:38:1',
                '--inspect-bank', 'genesis.z80_sram_8k:8184:1']
        if opening == 1:
            args.extend(['--input', pad, '--overlay', 'pce.cd_work_ram_64k:512:'+slot.hex()])
        proc = subprocess.run(args, timeout=135, capture_output=True)
        (out/(name+'.json')).write_bytes(proc.stdout)
        assert proc.returncode == 0, (name, proc.stdout[:300], proc.stderr[:300])
        report = json.loads(proc.stdout)
        assert report['status'] == 'guest_time_limit' and not report.get('fault')
        if opening == 1:
            assert report['input_accounting']['delivered'] == len(keys)
        pce, z80, status, pce_ack, z80_ack = [
            bytes.fromhex(item['bytes']) for item in report['inspections']]
        # Stop away from a tag edge so the two workers have completed the
        # same request. The layout is step, subdivision, serial, effect, mode.
        assert pce_ack == z80_ack == status[1:] and status[0] == 1, name
        assert pce[4] == z80[4] == 1 and pce[:2] == z80[:2], (name, pce, z80)
        assert pce[0] > 0, (name, 'field playheads never advanced')
        assert pce[2] == z80[2] and pce[3] == z80[3] == 15, (name, 'stale effect', pce, z80)
        print(f'{name} passed at step {pce[0]}, subdivision {pce[1]}, no stale effect.')

    # The first stop catches stale clicks while they would still be ringing.
    # The later checks catch a missed subdivision even after a tag wrap.
    observe('continue', 12_250_000, 1)
    observe('continued', 14_340_000, 1)
    observe('meteor', 82_100_000, 8)


if __name__ == '__main__':
    test(*(Path(arg).resolve() for arg in sys.argv[1:]))
