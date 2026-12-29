"""Fast parallel verification suite, JUnit XML export & visual SNES diff check.

Exercises BootHush's headless testing capabilities on a packaged MOTHERBOARD 2
.bhc cartridge:
  1. In-memory BootHush.verify_cases() with --list enumeration, numeric/string
     predicate matchers ($gte, $between, $in, $prefix, $suffix, $len), --report
     JSON and --junit JUnit XML output across 10 chapter boots (Onett -> Finale).
  2. Selective single-case execution via --filter and canonical --report output.
  3. Opening SNES parity via BootHush.run(..., compare_snes=..., snes_diff_dir=...)
     generating 768x224 [SNES | PORT | 4x DIFF] worst-frame BMP diagnostics.

    python -B port/test_fast_suite.py GAME CARTRIDGE SNES_TRACE OUT_DIR
"""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SDK = Path(os.environ.get('BOOTHUSH_SDK') or (ROOT.parent / 'boothush' / 'sdk')).resolve()
sys.path.insert(0, str(SDK))
from boothush import BootHush

RAM = 'genesis.work_ram_64k'

# (case_name, mode_byte, expected_story_hex, tags)
CHAPTERS = [
    ('onett-free',      '00', '00', ['chapter', 'early']),
    ('first-night',     '01', '01', ['chapter', 'early']),
    ('homecoming',      '02', '0a', ['chapter', 'early']),
    ('giant-step',      '03', '0f', ['chapter', 'early']),
    ('onett-arcade',    '24', '0f', ['chapter', 'early']),
    ('happy-happy',     '08', '1f', ['chapter', 'mid']),
    ('saturn-valley',   '1e', '2d', ['chapter', 'mid']),
    ('fourside',        '1f', '34', ['chapter', 'mid']),
    ('dalaam',          '20', '3c', ['chapter', 'late']),
    ('finale-magicant', '23', '4f', ['chapter', 'late']),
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

        cases = []
        for name, mode_hex, story_hex, tags in CHAPTERS:
            argv = [
                '--board', board, '--images', images,
                '--ticks', '50000000', '--until-us', '900000', '--timeout-ms', '20000',
                '--warp-idle', '--idle-labels', labels, '--skip-media',
                '--overlay', f'{RAM}:48:{mode_hex}',
                '--inspect-bank', f'{RAM}:12:1',
                '--inspect-bank', 'pce.cd_work_ram_64k:0:4',
            ]
            cases.append({
                'name': name,
                'tags': tags,
                'argv': argv,
                'expect': {
                    'status': {'$type': 'string', '$casefold_eq': 'GUEST_TIME_LIMIT', '$casefold_prefix': 'GUEST_', '$casefold_suffix': '_LIMIT', '$casefold_contains': 'TIME_LIMIT', '$casefold_in': ['OK', 'GUEST_TIME_LIMIT'], '$casefold_not_in': ['ERROR', 'TIMEOUT'], '$not_prefix': 'error_', '$not_suffix': '_error', '$glob': 'guest_*_l?mit', '$not_glob': 'error_*', '$starts_with_any': ['ok_', 'guest_'], '$ends_with_any': ['_done', '_limit'], '$contains_any': ['nope', 'time'], '$in': ['guest_time_limit', 'completed'], '$not_in': ['error', 'timeout'], '$not': 'error', '$any': ['completed', {'$prefix': 'guest_'}], '$all': [{'$prefix': 'guest_'}, {'$suffix': '_limit'}], '$contains_all': ['guest', 'time', 'limit'], '$prefix': 'guest_', '$suffix': '_limit', '$not_contains': 'error'},
                    'error': {'$exists': False},
                    'devices': {'$type': 'object'},
                    'ticks_completed': {'$type': 'int', '$exists': True, '$between': [1, 50000000], '$approx': [25000000, 25000000]},
                    'warp': {'$all': [{'$has_keys': ['jumps', 'cycles'], '$not_has_keys': ['fault', 'error'], '$is_empty': False, '$keys_len': {'$gte': 2}}, {'jumps': {'$type': 'number', '$gte': 1}, 'cycles': {'$gt': 0}}]},
                    'exit_code': {'$divisible_by': 2},
                    'applied_overlays': {'$sorted': 'asc', '$is_empty': False},
                    'inspections': {'$type': 'array', '$unique': True, '$is_empty': False, '$len': 2, '$len_between': [1, 3], '$none': {'offset': 9999}, '$every': {'bytes': {'$type': 'string', '$min_len': 2, '$max_len': 8, '$hex_not_contains': 'DEAD', '$hex_not_contains_any': ['DEAD', 'BEEF']}}, '$count': [{'bytes': {'$hex_ascii': [0, 2, 'PD']}}, 1], '$all': [{'$some': {'bytes': {'$hex_len': 1, '$hex_any': ['ff', story_hex], '$hex_not_any': ['fe', 'fd'], '$hex_prefix': story_hex, '$hex_not_prefix': 'fe', '$hex_suffix': story_hex, '$hex_not_suffix': 'fe', '$hex_slice': [0, 1, story_hex], '$hex_count': [story_hex, 1], '$contains': story_hex, '$hex_eq': story_hex.upper(), '$hex_u8': [0, int(story_hex, 16)], '$hex_mask': [0, 255, int(story_hex, 16)]}}}, {'$some': {'bytes': {'$hex_len': 4, '$hex_ne': '00000000', '$hex_not_any': ['00 00 00 00', 'DE AD BE EF'], '$hex_contains_any': ['DE AD', '50 44'], '$hex_prefix': '50 44', '$hex_not_prefix': 'DE AD', '$hex_not_suffix': 'BE EF', '$hex_slice': [0, 2, {'$hex_eq': '5044'}], '$hex_popcount': [0, 2, 4], '$hex_sum_u8': [0, 2, 148], '$hex_xor_u8': [0, 2, 20], '$hex_count': ['5044', 1], '$hex_contains': '50 44', '$hex_u16_be': [0, 0x5044], '$hex_i16_be': [0, 0x5044], '$hex_u16_le': [0, 0x4450], '$hex_bits_set': [0, 0x50], '$hex_bits_clear': [0, 0xAF], '$hex_u32_be': [0, {'$gte': 0x50440000, '$lt': 0x50450000}], '$hex_ascii': [0, 2, 'PD']}}}]},
                },
            })

        # 1. --list enumeration + parallel verify_cases(--repeat 2 determinism) + JUnit XML + CSV output
        listed = bh.verify_cases(cases, list_only=True)
        assert listed['count'] == len(CHAPTERS) and listed['cases'] == [c[0] for c in CHAPTERS], listed
        assert listed.get('tags_count', {}).get('chapter') == len(CHAPTERS) and listed['tags_count'].get('early') == 5, listed
        full_report = out / 'chapters-report.json'
        junit_xml = out / 'chapters-junit.xml'
        summary_md = out / 'chapters-summary.md'
        timings_csv = out / 'chapters-timings.csv'
        rep = bh.verify_cases(cases, jobs=4, repeat=2, min_passed=len(CHAPTERS), min_pass_rate=1.0, min_executed=len(CHAPTERS), max_skipped=0, max_elapsed_ms=30000, max_total_case_ms=45000, max_case_p95_ms=10000, max_mean_case_ms=10000, max_case_median_ms=10000, max_case_stddev_ms=10000, max_case_iqr_ms=10000, min_speedup=1.1, case_max_ms=10000, slowest=3,
                              report=full_report, junit=junit_xml, junit_suite_name='motherboard-2-chapters',
                              summary_md=summary_md, csv=timings_csv, timeout=90)
        assert rep['status'] == 'passed' and rep['passed'] == len(CHAPTERS) and rep['failed'] == 0 and rep.get('min_passed') == len(CHAPTERS) and rep.get('min_pass_rate') == 1.0 and rep.get('pass_rate_passed') is True and rep.get('min_executed') == len(CHAPTERS) and rep.get('max_skipped') == 0, rep
        assert rep.get('case_max_ms') == 10000, rep
        assert rep.get('budget', {}).get('passed') is True and rep['budget']['max_elapsed_ms'] == 30000 and rep['budget']['max_total_case_ms'] == 45000 and rep['budget']['max_case_p95_ms'] == 10000 and rep['budget']['max_mean_case_ms'] == 10000 and rep['budget']['max_case_median_ms'] == 10000 and rep['budget'].get('case_stddev_passed') is True and rep['budget'].get('case_iqr_passed') is True and rep['budget'].get('max_case_iqr_ms') == 10000 and abs(rep['budget'].get('min_speedup', 0) - 1.1) < 1e-6, rep
        assert rep['summary'].get('pass_rate') == 1.0 and rep['summary'].get('stddev_ms', -1) >= 0.0 and rep['summary'].get('iqr_ms', -1) >= 0.0 and rep['summary'].get('p75_ms', -1) >= rep['summary'].get('p25_ms', 0) >= 0.0 and rep['summary'].get('mean_ms', 0) > 0 and rep['summary'].get('p95_ms', 0) >= rep['summary']['mean_ms'] * 0.5, rep['summary']
        assert len(rep['summary'].get('slowest_cases', [])) == 3, rep['summary']
        by_tag = rep['summary'].get('by_tag', {})
        assert by_tag.get('chapter', {}).get('passed') == len(CHAPTERS) and by_tag.get('early', {}).get('passed') == 5, by_tag
        assert rep.get('repeat') == 2 and all(c.get('deterministic') for c in rep['cases']), rep
        assert full_report.is_file() and junit_xml.is_file() and summary_md.is_file() and timings_csv.is_file()
        assert len(timings_csv.read_text(encoding='utf-8').strip().splitlines()) == 1 + len(CHAPTERS)
        md_txt = summary_md.read_text(encoding='utf-8')
        assert '# BootHush Verification Summary' in md_txt and '**Pass Rate**: 100.00%' in md_txt and 'stddev `' in md_txt and 'iqr `' in md_txt and 'Case Stddev Budget' in md_txt and 'Case IQR Budget' in md_txt and '## Slowest Cases' in md_txt and '| `chapter` | 10 |' in md_txt and 'p95 `' in md_txt and 'Case p95 Budget' in md_txt and 'Case Mean Budget' in md_txt and 'Case Median Budget' in md_txt and 'Parallel Speedup Budget' in md_txt, md_txt
        tree = ET.fromstring(junit_xml.read_text(encoding='utf-8'))
        assert (tree.tag, tree.attrib['name'], tree.attrib['tests'], tree.attrib['failures']) == ('testsuite', 'motherboard-2-chapters', str(len(CHAPTERS)), '0')
        assert tree.find('testcase').attrib.get('classname') == 'chapter'
        print(f"PASS 1/4 - Parallel verify_cases ({rep['passed']}/{len(CHAPTERS)} chapters x2 determinism + JUnit XML) "
              f"in {rep['elapsed_ms']:.1f} ms.", flush=True)

        # 2. Selective --filter/--exclude/--tag re-runs + --baseline regression diffing!
        filt_report = out / 'filtered-finale.json'
        frep = bh.verify_cases(cases, filter='finale', exclude='arcade', report=filt_report, timeout=30)
        assert frep['passed'] == 1 and frep['filter'] == 'finale' and frep['exclude'] == 'arcade', frep
        assert frep['summary']['slowest_case'] == 'finale-magicant' and frep['summary']['speedup'] > 0, frep['summary']
        grep = bh.verify_cases(cases, name_glob='onett-*', jobs=2, timeout=30)
        assert grep['passed'] == 2 and grep.get('name_glob') == 'onett-*' and [c['name'] for c in grep['cases']] == ['onett-free', 'onett-arcade'], grep
        eg_list = bh.verify_cases(cases, list_only=True, exclude_glob='onett-*')
        assert eg_list['count'] == len(CHAPTERS) - 2 and eg_list.get('exclude_glob') == 'onett-*', eg_list
        trep = bh.verify_cases(cases, tags=['chapter', 'late'], jobs=2, timeout=30)
        assert trep['passed'] == 2 and trep['tags'] == ['chapter', 'late'], trep
        etrep = bh.verify_cases(cases, tags=['chapter'], exclude_tags=['early', 'late'], jobs=2, timeout=30)
        assert etrep['passed'] == 3 and etrep['exclude_tags'] == ['early', 'late'], etrep
        any_list = bh.verify_cases(cases, list_only=True, tags_any=['early', 'late'])
        assert any_list['count'] == 7 and any_list['tags_any'] == ['early', 'late'], any_list
        any_rep = bh.verify_cases(cases, tags_any=['early', 'late'], jobs=4, timeout=45)
        assert any_rep['passed'] == 7 and any_rep['tags_any'] == ['early', 'late'], any_rep
        sh1 = bh.verify_cases(cases, shard='1/2', jobs=2, timeout=45)
        sh2 = bh.verify_cases(cases, shard='2/2', jobs=2, timeout=45)
        assert sh1['passed'] == 5 and sh2['passed'] == 5 and sh1['shard'] == [1, 2] and sh2['shard'] == [2, 2], (sh1, sh2)
        shuf = bh.verify_cases(cases, shuffle=42, retries=2, max_flaky=0, jobs=4, timeout=45)
        assert shuf['status'] == 'passed' and shuf['passed'] == len(CHAPTERS) and shuf['shuffle_seed'] == 42 and shuf.get('retries') == 2 and shuf.get('max_flaky') == 0 and shuf['summary'].get('flaky_cases') == 0, shuf
        sort_asc = bh.verify_cases(cases, list_only=True, sort_cases='name', offset=2, limit=3)
        sort_rev = bh.verify_cases(cases, list_only=True, sort_cases='reverse')
        assert sort_asc.get('sort_cases') == 'name' and sort_asc.get('offset') == 2 and sort_asc.get('limit') == 3 and sort_asc['cases'] == sorted(c[0] for c in CHAPTERS)[2:5], sort_asc
        assert sort_rev.get('sort_cases') == 'reverse' and sort_rev['cases'] == sorted((c[0] for c in CHAPTERS), reverse=True), sort_rev
        brep = bh.verify_cases(cases, jobs=4, baseline=full_report, sort_cases='baseline-slowest', max_slowdown=10.0, max_baseline_slowdowns=0, max_baseline_elapsed_ratio=10.0, max_baseline_elapsed_delta_ms=30000, fail_on_regressions=True, timeout=90)
        assert brep['status'] == 'passed' and brep['passed'] == len(CHAPTERS) and brep.get('sort_cases') == 'baseline-slowest', brep
        bdiff = brep['baseline']
        assert bdiff['perf_passed'] is True and bdiff.get('slowdowns_count_passed') is True and bdiff.get('max_baseline_slowdowns') == 0 and bdiff.get('wall_perf_passed') is True and bdiff.get('wall_delta_passed') is True and bdiff.get('max_baseline_elapsed_delta_ms') == 30000 and bdiff.get('fail_on_regressions') is True and bdiff.get('regressions_passed') is True and bdiff['regressions'] == [] and bdiff['fixed'] == [] and bdiff['added'] == [] and bdiff['removed'] == [], bdiff
        spt_rep = bh.verify_cases(cases, jobs=4, baseline=full_report, sort_cases='baseline-fastest', limit=3, timeout=45)
        assert spt_rep['status'] == 'passed' and spt_rep['passed'] == 3 and spt_rep.get('sort_cases') == 'baseline-fastest', spt_rep
        # Exercise --only-failed: green report reruns 0 cases; synthetic 1-failed report reruns only that chapter!
        of_green = bh.verify_cases(cases, only_failed=full_report, timeout=30)
        assert of_green['status'] == 'passed' and of_green['passed'] == 0 and of_green['cases'] == [], of_green
        synth_fail = out / 'synth-failed.json'
        synth_doc = json.loads(full_report.read_bytes())
        synth_doc['cases'][0]['passed'] = False
        synth_fail.write_text(json.dumps(synth_doc), encoding='utf-8')
        of_one = bh.verify_cases(cases, only_failed=synth_fail, timeout=30)
        assert of_one['status'] == 'passed' and of_one['passed'] == 1 and [c['name'] for c in of_one['cases']] == ['onett-free'], of_one
        print(f"PASS 2/4 - Filtered/excluded/tagged/sharded/only-failed + --baseline diff (0 regressions, "
              f"10-ch speedup {rep['summary']['speedup']:.2f}x) passed in {trep['elapsed_ms']:.1f} ms.", flush=True)

        # 3. Opening SNES parity via pure BootHush.run() with --snes-scenes JSON matrix, --snes-diff-dir, --snes-top-diffs 3, --snes-csv, --snes-summary-md, --min/max-rms-ratio, --max-audio-lag 0 & --max-audio-clip 0!
        diff_dir = out / 'snes-diffs'
        snes_rep = out / 'opening-snes.json'
        snes_md = out / 'opening-snes.md'
        snes_csv = out / 'opening-snes.csv'
        snes_audio_csv = out / 'opening-audio.csv'
        scenes_json = out / 'opening-scenes.json'
        scenes_json.write_text(json.dumps({
            'schema_version': 'boothush.snes_scenes.v1',
            'scenes': [
                {'name': 'nintendo', 'port_first': 60, 'snes_first': 60, 'count': 110},
                {'name': 'title', 'port_first': 2700, 'snes_first': 2700, 'count': 350},
                {'name': 'full', 'port_first': 0, 'snes_first': 0, 'count': 3552},
            ],
        }, indent=2) + '\n', encoding='utf-8')
        res = bh.run(
            board, images, ticks=800000000, until_us=59250000, timeout_ms=90000,
            coalesce_polls=True, warp_idle=True, idle_labels=labels,
            overlays=[(RAM, 49, b'\x02')],  # original lighting for source parity
            video_fps=60, capture_seconds=60,
            compare_snes=trace, snes_audio=True, snes_audio_first=0, snes_audio_count=3552,
            snes_scenes=scenes_json,
            snes_diff_dir=diff_dir, snes_top_diffs=3, snes_diff_scale=6, snes_csv=snes_csv, snes_audio_csv=snes_audio_csv,
            snes_report=snes_rep, snes_summary_md=snes_md,
            min_psnr=25.0, min_channel_psnr=26.0, max_channel_psnr_spread=8.0, min_p01_psnr=25.0, min_p05_psnr=26.0, min_p10_psnr=26.5, min_p25_psnr=27.5, min_p50_psnr=29.0, min_p75_psnr=31.0, min_p90_psnr=31.0, max_mae=6.0, max_channel_mae=6.0, max_channel_mae_spread=10.0, max_mean_rmse=10.0, max_p25_mae=5.0, max_p50_mae=5.5, max_p75_mae=8.5, max_p90_mae=10.0, max_p95_mae=10.5, max_p99_mae=12.0, min_worst_psnr=24.0, max_worst_mae=13.0, max_worst_bbox_frac=1.0,
            min_exact_frac=0.40, min_exact_frame_frac=0.0, min_q3_frac=0.95, min_worst_q3_frac=0.08, max_channel_bias=2.0, max_luma_diff=2.0, max_p50_luma_diff=5.0, max_p95_luma_diff=15.0, max_frame_luma_diff=45.0, max_luma_std_diff=2.0, max_luma_step_delta=12.0, min_luma_corr=0.97, max_video_lag=2,
            min_audio_corr=0.995, min_rms_ratio=0.50, max_rms_ratio=0.90, min_rms_p10_ratio=0.0, max_rms_p10_ratio=2.0, min_rms_p25_ratio=0.0, max_rms_p25_ratio=2.0, min_rms_p50_ratio=0.40, max_rms_p50_ratio=1.00, min_rms_p95_ratio=0.30, max_rms_p95_ratio=1.10, min_rms_max_ratio=0.25, max_rms_max_ratio=1.10, min_peak_ratio=0.10, max_peak_ratio=1.00, min_active_rms_ratio=0.50, max_active_rms_ratio=0.90, max_audio_mean_rms_diff=1000.0, max_audio_p50_rms_diff=800.0, max_audio_p95_rms_diff=2500.0, max_audio_max_rms_diff=5000.0,
            max_audio_lag=0, max_audio_clip=0, min_audio_peak=1000, max_audio_peak=32766, max_audio_silent_frames=2000, max_audio_silence_delta=350, min_active_audio_frac=0.75, max_diff_frames=3552, min_exact_frames=0, min_nonblack_frames=100, max_black_frame_delta=20, max_channel_err=100, min_peak_levels=2,
        )
        assert res['status'] == 'guest_time_limit'
        snes_md_txt = snes_md.read_text(encoding='utf-8')
        assert snes_md.is_file() and '# BootHush SNES Parity Report' in snes_md_txt and 'p25 PSNR' in snes_md_txt and 'p50 PSNR' in snes_md_txt and 'p01 PSNR' in snes_md_txt and 'Min Ch PSNR' in snes_md_txt and 'Ch Spread' in snes_md_txt and 'p90 MAE' in snes_md_txt and 'p95 Luma' in snes_md_txt and 'p50_ratio' in snes_md_txt and 'p95_ratio' in snes_md_txt and 'max_ratio' in snes_md_txt and 'peak_ratio' in snes_md_txt and 'Luma Corr' in snes_md_txt and 'p95_diff' in snes_md_txt and 'active_median' in snes_md_txt and 'active_frac' in snes_md_txt and 'silence_delta' in snes_md_txt, snes_md_txt
        sdoc = json.loads(snes_rep.read_bytes())
        assert sdoc.get('diff_scale') == 6, sdoc.get('diff_scale')
        assert sdoc.get('thresholds', {}).get('passed') is True, sdoc.get('thresholds')
        full_seg = sdoc['segments']['full']
        au = sdoc['audio']
        corr = au['envelope_correlation']
        assert full_seg['frames_compared'] == 3552 and full_seg['psnr_db'] >= 28.0 and corr >= 0.995, (full_seg, au)
        assert full_seg.get('exact_frames') == full_seg['frames_compared'] - full_seg['diff_frames'], full_seg
        assert full_seg.get('exact_frames', 0) >= 300 and full_seg.get('exact_frame_fraction', 0) >= 0.08 and full_seg.get('mean_rmse', 99) < 10.0 and abs(full_seg.get('black_frame_delta', 99)) <= 20, full_seg
        assert 0 <= full_seg.get('max_channel_err_port_frame', -1) < 3552, full_seg
        assert full_seg.get('luma_correlation', 0) >= 0.99 and full_seg.get('best_luma_lag_frames') == 0, full_seg
        assert full_seg.get('port_luma_std', 0) > 10.0 and full_seg.get('snes_luma_std', 0) > 10.0 and abs(full_seg.get('luma_std_diff', 99)) < 2.0 and full_seg.get('max_luma_step_delta', 999) < 12.0, full_seg
        assert 'port_mean_luma' in full_seg and 'snes_mean_luma' in full_seg and abs(full_seg.get('mean_luma_diff', 99)) <= 1.5, full_seg
        assert full_seg['diff_frames'] > 0 and len(full_seg.get('worst_diff_bbox', [])) == 4 and 0.0 < full_seg.get('worst_diff_bbox_area_frac', 0.0) <= 1.0, full_seg
        assert full_seg.get('worst_frame_q3_frac', 0.0) >= 0.08 and sdoc['segments']['nintendo'].get('worst_frame_q3_frac', 0.0) >= 0.95 and sdoc['segments']['title'].get('worst_frame_q3_frac', 0.0) >= 0.99 and len(full_seg.get('channel_psnr_rgb', [])) == 3 and min(full_seg['channel_psnr_rgb']) >= 26.0, full_seg
        assert full_seg.get('min_channel_psnr_db', 0.0) >= 29.0 and 0.0 <= full_seg.get('channel_psnr_spread_db', 99.0) <= 3.0 and full_seg.get('max_channel_mae', 99.0) <= 6.0 and 0.0 <= full_seg.get('channel_mae_spread', 99.0) <= 3.0 and 0.0 <= full_seg.get('max_channel_bias_abs', 99.0) <= 2.0 and 0.0 <= full_seg.get('p50_frame_luma_diff', 999.0) <= full_seg.get('p95_frame_luma_diff', 999.0) <= full_seg.get('max_frame_luma_diff', 999.0) <= 45.0 and 0 <= full_seg.get('worst_luma_port_frame', -1) < 3552 and full_seg.get('port_nonblack_frames', 0) >= 3000 and full_seg.get('p90_frame_psnr_db', 0.0) >= full_seg.get('p75_frame_psnr_db', 0.0) >= full_seg.get('p50_frame_psnr_db', 0.0) >= full_seg.get('p25_frame_psnr_db', 0.0) >= full_seg.get('p10_frame_psnr_db', 0.0) >= full_seg.get('p05_frame_psnr_db', 0.0) >= full_seg.get('p01_frame_psnr_db', 0.0) >= 25.0, full_seg
        assert 'peak_levels_delta' in full_seg and full_seg.get('port_distinct_peak_levels', 0) >= 30, full_seg
        assert au['best_lag_frames'] == 0 and au['port_rms_mean'] > 0 and au['rms_ratio'] > 0 and 0.0 <= au.get('rms_p10_ratio', -1.0) <= 2.0 and 0.0 <= au.get('rms_p25_ratio', -1.0) <= 2.0 and 0.4 <= au.get('rms_p50_ratio', 0.0) <= 1.0 and 0.2 <= au.get('rms_p95_ratio', 0.0) <= 1.2 and 0.1 <= au.get('rms_max_ratio', 0.0) <= 1.2 and 0.1 <= au.get('peak_ratio', 0.0) <= 1.0 and 0 <= au.get('p50_frame_rms_diff', -1) <= au.get('p95_frame_rms_diff', 0) and 0 < au.get('mean_frame_rms_diff', 0) <= au.get('p95_frame_rms_diff', 0), au
        assert au.get('port_rms_max', 0) >= au.get('port_rms_p95', 0) >= au.get('port_rms_p50', 0) >= au.get('port_rms_p25', 0) >= au.get('port_rms_p10', 0) >= 0 and au.get('snes_rms_max', 0) >= au.get('snes_rms_p95', 0) >= au.get('snes_rms_p50', 0) >= au.get('snes_rms_p25', 0) >= au.get('snes_rms_p10', 0) >= 0, au
        assert au.get('active_audio_frames', 0) > 2000 and au.get('active_frame_fraction', 0) >= 0.75 and 0.40 <= au.get('active_rms_ratio_median', 0) <= 0.95 and 0.40 <= au.get('active_rms_ratio_mean', 0) <= 1.20, au
        assert au.get('silence_frame_delta') == au['port_silent_frames'] - au['snes_silent_frames'] and abs(au['silence_frame_delta']) <= 350, au
        assert au['port_clipped_samples'] == 0 and au['port_peak_sample'] > 0 and au['snes_peak_sample'] > 0, au
        assert au['port_silent_frames'] <= 2000 and au['worst_audio_frame'] >= 0 and au['max_frame_rms_diff'] > 0, au
        assert 'worst_frame_psnr_db' in full_seg and full_seg['worst_frame_psnr_db'] > 10.0, full_seg
        assert 'p25_frame_mae' in full_seg and 'p50_frame_mae' in full_seg and full_seg['p25_frame_mae'] <= full_seg['p50_frame_mae'] <= full_seg.get('p75_frame_mae', -1) <= full_seg.get('p90_frame_mae', -1) <= full_seg['p95_frame_mae'] <= full_seg['p99_frame_mae'] and len(full_seg['mean_channel_bias_rgb']) == 3 and len(full_seg['channel_mae_rgb']) == 3, full_seg
        assert 'best_port_frame' in full_seg and 'min_frame_mae' in full_seg and full_seg['min_frame_mae'] <= full_seg['p25_frame_mae'], full_seg
        assert 'port_black_frames' in full_seg and 'snes_black_frames' in full_seg, full_seg
        tw = full_seg['top_worst_frames']
        assert len(tw) == 5 and all(tw[i]['mae'] >= tw[i + 1]['mae'] for i in range(4)), tw
        assert sum(1 for item in tw if item.get('diff_bmp') and Path(item['diff_bmp']).is_file()) == 3, tw
        csv_lines = snes_csv.read_text(encoding='utf-8').strip().splitlines()
        assert len(csv_lines) == 1 + 110 + 350 + 3552, len(csv_lines)
        assert Path(au['audio_csv_path']) == snes_audio_csv and snes_audio_csv.is_file(), au
        acsv_lines = snes_audio_csv.read_text(encoding='utf-8').strip().splitlines()
        assert acsv_lines[0] == 'frame,port_rms,snes_rms,rms_ratio' and len(acsv_lines) == 1 + au['frames'], (acsv_lines[:2], len(acsv_lines), au['frames'])
        for seg_name in ('nintendo', 'title', 'full'):
            bmp = Path(sdoc['segments'][seg_name]['worst_diff_bmp'])
            assert bmp.is_file(), bmp
            raw = bmp.read_bytes()
            assert raw[:2] == b'BM' and struct.unpack_from('<II', raw, 18) == (768, 224), bmp
        bias = [round(v, 2) for v in full_seg['mean_channel_bias_rgb']]
        print(f"PASS 3/4 - Pure SDK SNES parity + top-3 worst 768x224 diff BMPs + {len(csv_lines) - 1}-row CSV verified "
              f"(PSNR {full_seg['psnr_db']:.2f} dB, worst {full_seg['worst_frame_psnr_db']:.2f} dB, "
              f"p95 MAE {full_seg['p95_frame_mae']:.2f}, RGB bias {bias}, "
              f"audio corr {corr:.4f}, lag {au['best_lag_frames']}f, rms_ratio {au['rms_ratio']:.3f}).", flush=True)

        # 4. Ultra-fast sampled offline SNES parity (--snes-stride 6 + --snes-baseline + --max-psnr-drop 0.05) + --snes-roi logo crop!
        import time
        t0 = time.perf_counter()
        s_res = bh.run(
            board, images, ticks=800000000, until_us=59250000, timeout_ms=90000,
            coalesce_polls=True, warp_idle=True, idle_labels=labels,
            overlays=[(RAM, 49, b'\x02')],
            video_fps=60, capture_seconds=60,
            compare_snes=trace, snes_stride=6, snes_audio=True,
            snes_ranges=('full:0:0:3552',),
            snes_baseline=snes_rep, max_psnr_drop=0.05, max_channel_psnr_drop=0.2, max_channel_psnr_spread_increase=0.5, max_channel_mae_spread_increase=0.5, max_p01_psnr_drop=0.5, max_p05_psnr_drop=0.2, max_p10_psnr_drop=0.2, max_p25_psnr_drop=0.2, max_p50_psnr_drop=0.2, max_p75_psnr_drop=0.2, max_p90_psnr_drop=35.0, max_worst_psnr_drop=0.5, max_mae_increase=0.1, max_p25_mae_increase=0.5, max_p75_mae_increase=0.5, max_p90_mae_increase=0.5, max_p95_mae_increase=0.5, max_p50_luma_diff_increase=0.5, max_p95_luma_diff_increase=1.0, max_rmse_increase=0.2, max_exact_frac_drop=0.02, max_q3_frac_drop=0.01, max_luma_corr_drop=0.01, max_audio_corr_drop=0.005, max_rms_ratio_drift=0.05, max_rms_p50_ratio_drift=0.05, max_rms_p95_ratio_drift=0.05, max_rms_max_ratio_drift=0.05, max_peak_ratio_drift=0.05, max_active_rms_ratio_drift=0.05, max_audio_mean_rms_diff_increase=50.0, max_audio_p50_rms_diff_increase=50.0, max_audio_p95_rms_diff_increase=50.0,
            min_psnr=25.0, min_channel_psnr=26.0, max_channel_psnr_spread=3.0, min_p01_psnr=25.0, min_p05_psnr=26.0, min_p10_psnr=26.5, min_p25_psnr=27.5, min_p50_psnr=29.0, min_p75_psnr=31.0, min_p90_psnr=45.0, max_mae=6.0, max_channel_mae=6.0, max_channel_mae_spread=3.0, max_p25_mae=5.0, max_p75_mae=8.5, max_p90_mae=10.0, min_worst_psnr=24.0, max_worst_mae=13.0,
            min_exact_frac=0.40, min_q3_frac=0.95, min_worst_q3_frac=0.08, max_channel_bias=1.0, max_luma_diff=1.5, max_p50_luma_diff=5.0, max_p95_luma_diff=12.0, max_frame_luma_diff=45.0, min_luma_corr=0.99, max_video_lag=0, min_peak_levels=30, min_nonblack_frames=500,
            min_audio_corr=0.995, min_rms_p10_ratio=0.0, max_rms_p10_ratio=2.0, min_rms_p25_ratio=0.0, max_rms_p25_ratio=2.0, min_rms_p50_ratio=0.40, max_rms_p50_ratio=1.00, min_rms_p95_ratio=0.30, max_rms_p95_ratio=1.10, min_rms_max_ratio=0.25, max_rms_max_ratio=1.10, min_peak_ratio=0.10, max_peak_ratio=1.00, max_audio_lag=0, max_audio_clip=0, min_audio_peak=1000, max_audio_peak=32766, max_audio_mean_rms_diff=1000.0, max_audio_p50_rms_diff=800.0, max_audio_max_rms_diff=5000.0,
        )
        dt = time.perf_counter() - t0
        sc = s_res['snes_comparison']
        assert sc['stride'] == 6 and sc['thresholds']['passed'] is True, sc
        assert sc.get('baseline', {}).get('passed') is True and abs(sc['baseline']['segments']['full']['psnr_delta_db']) <= 0.05 and 'min_channel_psnr_delta_db' in sc['baseline']['segments']['full'] and 'channel_psnr_spread_delta_db' in sc['baseline']['segments']['full'] and 'channel_mae_spread_delta' in sc['baseline']['segments']['full'] and 'p01_psnr_delta_db' in sc['baseline']['segments']['full'] and 'p05_psnr_delta_db' in sc['baseline']['segments']['full'] and 'p10_psnr_delta_db' in sc['baseline']['segments']['full'] and 'p25_psnr_delta_db' in sc['baseline']['segments']['full'] and 'p50_psnr_delta_db' in sc['baseline']['segments']['full'] and 'p75_psnr_delta_db' in sc['baseline']['segments']['full'] and 'p90_psnr_delta_db' in sc['baseline']['segments']['full'] and 'worst_psnr_delta_db' in sc['baseline']['segments']['full'] and 'p25_mae_delta' in sc['baseline']['segments']['full'] and 'p75_mae_delta' in sc['baseline']['segments']['full'] and 'p90_mae_delta' in sc['baseline']['segments']['full'] and 'p95_mae_delta' in sc['baseline']['segments']['full'] and 'p50_luma_diff_delta' in sc['baseline']['segments']['full'] and 'p95_luma_diff_delta' in sc['baseline']['segments']['full'] and 'exact_frac_delta' in sc['baseline']['segments']['full'] and 'mean_rmse_delta' in sc['baseline']['segments']['full'] and abs(sc['baseline']['audio'].get('rms_ratio_delta', 99)) <= 0.05 and abs(sc['baseline']['audio'].get('rms_p50_ratio_delta', 99)) <= 0.05 and abs(sc['baseline']['audio'].get('rms_p95_ratio_delta', 99)) <= 0.05 and abs(sc['baseline']['audio'].get('rms_max_ratio_delta', 99)) <= 0.05 and abs(sc['baseline']['audio'].get('peak_ratio_delta', 99)) <= 0.05 and abs(sc['baseline']['audio'].get('active_rms_ratio_median_delta', 99)) <= 0.05 and 'mean_rms_diff_delta' in sc['baseline']['audio'] and 'p50_rms_diff_delta' in sc['baseline']['audio'] and 'p95_rms_diff_delta' in sc['baseline']['audio'], sc.get('baseline')
        assert sc['segments']['full']['frames_compared'] == 592, sc['segments']['full']
        assert sc['audio']['frames'] >= 3552 and sc['audio']['best_lag_frames'] == 0, sc['audio']
        # Also verify --snes-roi region-of-interest crop on the centered Nintendo logo band (64:80:128:64)
        roi_res = bh.run(
            board, images, ticks=80000000, until_us=3100000, timeout_ms=30000,
            coalesce_polls=True, warp_idle=True, idle_labels=labels, skip_audio=True,
            overlays=[(RAM, 49, b'\x02')],
            video_fps=60, compare_snes=trace, snes_roi=(64, 80, 128, 64),
            snes_ranges=('nintendo_roi:60:60:110',),
            min_psnr=24.0, min_q3_frac=0.90, min_worst_q3_frac=0.80,
        )
        rsc = roi_res['snes_comparison']
        assert rsc['roi'] == [64, 80, 128, 64] and rsc['thresholds']['passed'] is True, rsc
        print(f"PASS 4/4 - Stride-6 SNES parity + --snes-baseline + --snes-roi (592 video + {sc['audio']['frames']} audio frames, "
              f"PSNR {sc['segments']['full']['psnr_db']:.2f} dB, delta {sc['baseline']['segments']['full']['psnr_delta_db']:+.2f} dB, "
              f"logo ROI {rsc['segments']['nintendo_roi']['psnr_db']:.2f} dB, lag 0f) verified in {dt:.2f} s.", flush=True)


if __name__ == '__main__':
    main()
