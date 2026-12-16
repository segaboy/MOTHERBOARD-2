"""Isolate the first Sound Stone playback on the assembled board.

Run python -B port/test_melody.py GAME NEW_EVIDENCE. The two overlays
select score 4 for this run only. No save or original ROM is needed.
"""
from pathlib import Path
import json
import math
import subprocess
import sys
import wave
import numpy as np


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
    errors = []
    for i, at in enumerate(fm):
        assert abs((at-fm[0])*60e-9 - starts[i]) <= 2
        assert abs((echo[i][0]-fm[0])*60e-9 - replies[i]) <= 2
        expected = pitch[i] * 32040 / (4096 * 64)
        assert abs(1200*math.log2(echo[i][1]/expected)) < 10
        first = round(at * 44100e-9)
        data = lead[first:first+13230]
        fft = np.abs(np.fft.rfft(data * np.hanning(len(data)), n=176400))
        hz = np.argmax(fft) / 4
        errors.append(abs(1200*math.log2(hz/expected)))
    assert max(errors) < 4, errors
    print(f'PASS - 9 notes and 9 replies within 2 SNES frames, '
          f'worst lead pitch error {max(errors):.2f} cents, silent ending.')


if __name__ == '__main__':
    check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
