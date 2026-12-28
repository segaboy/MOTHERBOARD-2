"""Fast parallel verification suite & visual SNES worst-frame diff check.

Exercises BootHush's headless testing capabilities on a packaged MOTHERBOARD 2
.bhc cartridge:
  1. Parallel --verify-suite with numeric/predicate matchers ($gte, $lte, $gt,
     $in, $contains) across 10 chapter boots from Onett to the Giygas Finale.
  2. Selective single-case execution via --filter and canonical --report output.
  3. Opening SNES parity via --compare-snes + --snes-audio + --snes-diff-dir,
     generating 768x224 [SNES | PORT | 4x DIFF] worst-frame BMP diagnostics.

    python -B port/test_fast_suite.py GAME CARTRIDGE SNES_TRACE OUT_DIR
"""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SDK = Path(os.environ.get('BOOTHUSH_SDK') or (ROOT.parent / 'boothush' / 'sdk')).resolve()
sys.path.insert(0, str(SDK))
from boothush import BootHush

RAM = 'genesis.work_ram_64k'

# (case_name, mode_byte, expected_story_hex)
CHAPTERS = [
    ('onett-free',      '00', '00'),
    ('first-night',     '01', '01'),
    ('homecoming',      '02', '0a'),
    ('giant-step',      '03', '0f'),
    ('onett-arcade',    '24', '0f'),
    ('happy-happy',     '08', '1f'),
    ('saturn-valley',   '1e', '2d'),
    ('fourside',        '1f', '34'),
    ('dalaam',          '20', '3c'),
    ('finale-magicant', '23', '4f'),
]


def main():
    if len(sys.argv) != 5:
        raise SystemExit('Usage: python -B port/test_fast_suite.py GAME CARTRIDGE SNES_TRACE OUT_DIR')
    game, cart, trace, out = (Path(a).resolve() for a in sys.argv[1:5])
    out.mkdir(parents=True, exist_ok=True)
    exe = Path(os.environ.get('BOOTHUSH_EXE') or (game / 'boothush.exe')).resolve(strict=True)

    bh = BootHush(exe)
    with bh.open_cartridge(cart, check_design=True, scratch_parent=out) as mount:
        board = str(mount.board)
        images = str(mount.images)
        labels = str(mount.root / 'game' / 'assets' / 'dashboard.json')

        # 1. Parallel --verify-suite with tolerance matchers across 10 chapters
        cases = []
        for name, mode_hex, story_hex in CHAPTERS:
            argv = [
                '--board', board, '--images', images,
                '--ticks', '50000000', '--until-us', '900000', '--timeout-ms', '20000',
                '--warp-idle', '--idle-labels', labels, '--skip-media',
                '--overlay', f'{RAM}:48:{mode_hex}',
                '--inspect-bank', f'{RAM}:12:1',
            ]
            cases.append({
                'name': name,
                'argv': argv,
                'expect': {
                    'status': {'$in': ['guest_time_limit', 'completed']},
                    'ticks_completed': {'$gt': 0},
                    'warp': {'jumps': {'$gte': 1}, 'cycles': {'$gt': 0}},
                    'inspections': [{'bytes': story_hex}],
                },
            })
        suite_path = out / 'chapters-suite.json'
        suite_path.write_text(
            json.dumps({'schema_version': 'boothush.verify_suite.v1', 'jobs': 4, 'cases': cases}, indent=2),
            encoding='ascii',
        )
        full_report = out / 'chapters-report.json'
        proc = subprocess.run(
            [str(exe), '--verify-suite', str(suite_path), '--jobs', '4', '--report', str(full_report)],
            capture_output=True, text=True, timeout=60,
        )
        assert proc.returncode == 0, (proc.returncode, proc.stdout[:1000], proc.stderr[:400])
        rep = json.loads(proc.stdout)
        assert rep['status'] == 'passed' and rep['passed'] == len(CHAPTERS) and rep['failed'] == 0, rep
        assert full_report.is_file()
        print(f"PASS 1/3 - Parallel verify-suite ({rep['passed']}/{len(CHAPTERS)} chapters with $gte/$in matchers) "
              f"in {rep['elapsed_ms']:.1f} ms.", flush=True)

        # 2. Selective --filter re-run
        filt_report = out / 'filtered-finale.json'
        proc_f = subprocess.run(
            [str(exe), '--verify-suite', str(suite_path), '--filter', 'finale', '--report', str(filt_report)],
            capture_output=True, text=True, timeout=30,
        )
        assert proc_f.returncode == 0, (proc_f.returncode, proc_f.stdout[:1000])
        frep = json.loads(proc_f.stdout)
        assert frep['passed'] == 1 and frep['filter'] == 'finale', frep
        print(f"PASS 2/3 - Filtered verify-suite (--filter finale) passed in {frep['elapsed_ms']:.1f} ms.", flush=True)

        # 3. Opening SNES parity with --snes-diff-dir 768x224 worst-frame diagnostic BMPs
        diff_dir = out / 'snes-diffs'
        snes_rep = out / 'opening-snes.json'
        cmd = [
            str(exe), '--machine', 'custom',
            '--board', board, '--images', images,
            '--ticks', '800000000', '--until-us', '59250000', '--timeout-ms', '90000',
            '--warp-idle', '--idle-labels', labels,
            '--overlay', f'{RAM}:49:02',  # original lighting for source parity
            '--video-fps', '60', '--capture-seconds', '60',
            '--compare-snes', str(trace), '--snes-audio',
            '--snes-range', 'nintendo:60:60:110',
            '--snes-range', 'title:2700:2700:350',
            '--snes-range', 'full:0:0:3552',
            '--snes-diff-dir', str(diff_dir),
            '--snes-report', str(snes_rep),
        ]
        proc_s = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        assert proc_s.returncode == 0, (proc_s.returncode, proc_s.stdout[:1000], proc_s.stderr[:400])
        sdoc = json.loads(snes_rep.read_bytes())
        full_seg = sdoc['segments']['full']
        corr = sdoc['audio']['envelope_correlation']
        assert full_seg['frames_compared'] == 3552 and full_seg['psnr_db'] >= 28.0 and corr >= 0.995, (full_seg, corr)
        for seg_name in ('nintendo', 'title', 'full'):
            bmp = Path(sdoc['segments'][seg_name]['worst_diff_bmp'])
            assert bmp.is_file(), bmp
            raw = bmp.read_bytes()
            assert raw[:2] == b'BM' and struct.unpack_from('<II', raw, 18) == (768, 224), bmp
        print(f"PASS 3/3 - SNES parity + 3x 768x224 worst-frame diff BMPs verified "
              f"(PSNR {full_seg['psnr_db']:.2f} dB, audio corr {corr:.4f}).", flush=True)


if __name__ == '__main__':
    main()
