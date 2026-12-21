"""Isolate the first Sound Stone playback on the assembled board.

Run python -B port/test_melody.py GAME NEW_EVIDENCE. The two overlays
select score 4 for this run only. No save or original ROM is needed.
"""
from pathlib import Path
import json
import math
import re
import subprocess
import sys
import wave
import numpy as np


def score_pages(game, melody):
    header = (game/'threed_data.h').read_text(encoding='utf-8')
    base = int(re.search(r'#define THREED_MELODY_OFF (\d+)UL', header)[1])
    with (game/'threed.bin').open('rb') as f:
        f.seek(base + (melody-1)*936)
        return np.frombuffer(f.read(936), np.uint8).reshape(6, 156).astype(int)


def check_selection(game, run, melody):
    """Check both recorded parts after selecting a Sound Stone at 1.75 s."""
    # A busy field fills the 65,536-event trace long before the final notes.
    # The full stems let us check the audible result, including short rests.
    period, volume, high, low, gate, _ = score_pages(game, melody)
    expected = (9, 4, 6, 2, 4, 5, 5, 1)[melody-1]

    def stem(name):
        with wave.open(str(run/('stem_'+name+'.wav')), 'rb') as f:
            assert (f.getframerate(), f.getnchannels(), f.getsampwidth()) == (44100, 1, 2)
            # Playback starts between 2.20 and 2.22 s. Leave two rows
            # of padding before the field music resumes at the end.
            f.setpos(round(2.21*44100))
            return np.frombuffer(f.readframes(154*1470), '<i2').astype(float).reshape(154, 1470)

    def intervals(active):
        edges = np.diff(np.r_[0, active, 0])
        return np.column_stack((np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)))

    def part(name, gate, hz):
        # Measure each 30 Hz row in the 500 to 1500 Hz flute band, above the
        # PSG breath. Full echo rows peak above 30 and quiet rows below 2.
        data = stem(name)
        fft = np.abs(np.fft.rfft(data * np.hanning(1470), n=4410)) / 1470
        peaks = np.argmax(fft[:, 50:150], axis=1) + 50
        level = fft[np.arange(len(data)), peaks]
        played = intervals(level > 12)
        written = intervals(gate != 0)
        assert len(played) == len(written) == expected, (melody, name, played, written)
        assert np.max(np.abs(played - written)) <= 1, (melody, name, played, written)

        # Each FFT bin is 10 Hz wide. Skip the attack and release rows,
        # where a pitch may be settling or the prior note fading out.
        for start, end in written:
            window = slice(start+1, end-1)
            cents = 1200 * np.log2(peaks[window] * 10 / hz[window])
            assert np.max(np.abs(cents)) < 25, (melody, name, start, cents)

    part('genesis_fm_ym2612', gate, ((high & 7)*256 + low) * 53267.04 / 2**(20 - (high >> 3)))
    part('pce_psg_huc6280', volume & 15, 111860 / period)
    print(f'PASS - melody #{melody}, lead notes and replies verified ({expected} each).')


def check(game, out):
    out.mkdir(parents=True, exist_ok=False)
    cmd = [game/'boothush.exe', '--machine', 'custom', '--board', game/'Phase-Distorter.bhm',
           '--images', game/'images.json', '--strict-full', '--coalesce-polls',
           '--ticks', '80000000', '--until-us', '6000000', '--timeout-ms', '90000',
           '--evidence', out/'run', '--overlay', 'pce.ram_8k:41:04',
           '--overlay', 'genesis.z80_sram_8k:8187:04',
           '--inspect-bank', 'pce.ram_8k:8:2', '--inspect-bank', 'genesis.z80_sram_8k:8166:2']
    p = subprocess.run(cmd, capture_output=True, check=True, timeout=120)
    (out/'result.json').write_bytes(p.stdout)
    result = json.loads(p.stdout)
    assert result['status'] == 'guest_time_limit' and not result.get('fault')
    assert [v['bytes'].lower() for v in result['inspections']] == ['049b', '049b']
    assert result['audio']['mix']['clipped'] == 0
    assert result['audio']['stems']['genesis.psg_sn76489']['peak'] == 0

    # Capture rising edges, including the two retriggered pitches.
    fm = []
    echo = []
    key = level = 0
    with (out/'run'/'trace.jsonl').open(encoding='utf-8') as trace:
        for line in trace:
            event = json.loads(line)
            op, addr, value = event['op'], event['address'], event['value']
            if op == 'ym2612_write':
                if addr == 0x4000:
                    reg = value
                elif reg == 0x28 and (value & 7) == 0:
                    if value and not key:
                        fm.append(event['time_ns'])
                    key = value
            elif op == 'wave_psg_write':
                if addr == 0xe800:
                    channel = value
                elif channel == 0 and addr == 0xe802:
                    period = value
                elif channel == 0 and addr == 0xe804:
                    if value & 31 and not level:
                        echo.append((event['time_ns'], 111860 / period))
                    level = value & 31
    assert len(fm) == len(echo) == 9 and not key and not level

    def samples(stem):
        with wave.open(str(out/'run'/(stem+'.wav')), 'rb') as f:
            assert (f.getframerate(), f.getnchannels(), f.getsampwidth()) == (44100, 1, 2)
            data = np.frombuffer(f.readframes(f.getnframes()), dtype='<i2')
            assert data.any() and not data[-22050:].any()
            return data

    lead = samples('stem_genesis_fm_ym2612')
    samples('stem_pce_psg_huc6280')
    # Independent DSP measurements of cartridge song $A0 in LakeSnes.
    starts = (0, 26, 51, 79, 131, 157, 183, 236, 262)
    replies = (18, 43, 70, 95, 148, 174, 201, 253, 279)
    pitch = (4820, 6440, 7232, 8120, 8120, 9664, 7232, 7232, 8120)
    # LakeSnes records whole frames. Also compare the high-resolution chip
    # writes against the 30 Hz score. Only the cold-start key can fall
    # between scheduler ticks. Later writes must all keep the same phase.
    _, volume, _, _, gate, _ = score_pages(game, 1)
    offsets = []
    peak_error = 0
    for times, reference, levels in ((fm, starts, gate),
                                     ([t for t, _ in echo], replies, volume & 15)):
        frames = (np.array(times) - fm[0]) * 60e-9
        peak_error = max(peak_error, np.max(np.abs(frames - reference)))
        error = np.abs(np.rint(frames) - reference)
        assert error.max() <= 2, (frames, reference)
        rows = np.flatnonzero(np.diff(np.r_[0, levels != 0]) == 1)
        assert len(rows) == len(times)
        offsets.extend(delta for t, delta in zip(times, frames - 2*rows) if t != fm[0])
    assert max(map(abs, offsets)) < 1, offsets
    drift_ms = (max(offsets) - min(offsets)) * 1000 / 60
    assert drift_ms < 1, offsets

    errors = []
    for i, at in enumerate(fm):
        expected = pitch[i] * 32040 / (4096 * 64)
        assert abs(1200*math.log2(echo[i][1]/expected)) < 10
        first = round(at * 44100e-9)
        data = lead[first:first+13230]
        fft = np.abs(np.fft.rfft(data * np.hanning(len(data)), n=176400))
        hz = np.argmax(fft) / 4
        errors.append(abs(1200*math.log2(hz/expected)))
    assert max(errors) < 4, errors
    print(f'PASS - 9 notes and 9 replies within 2 rounded SNES frames '
          f'({peak_error:.2f} before rounding), {drift_ms:.3f} ms drift after startup, '
          f'worst lead pitch error {max(errors):.2f} cents, silent ending.')


if __name__ == '__main__':
    check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
