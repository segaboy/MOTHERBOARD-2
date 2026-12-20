"""Compare test_soundtrack.py board captures with the isolated US audio driver.

    python -B port/test_arrangements.py ROM MUSIC_LIBRARY MIX_FOLDER NEW_EVIDENCE

Keep all captures outside version control. Align once at onset without stretching
either performance. Compare normalized energy so a gain boost cannot earn a pass.
"""
import argparse
import json
from pathlib import Path
import sys
import wave

import numpy as np

from test_soundtrack import writes

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'snes'))
from music import RATE, render

TRACKS = {'onett': '2e', 'twoson': '80', 'saturn': '30', 'fourside': '2f',
          'frank': '64', 'dog': '65', 'giygas': '69', 'credits': '5f'}
# Both native clocks give exactly 6.25 Hz FFT spacing. No resampling.
WINDOW_MS, HOP_MS = 160, 40
CENTERS = 31.25 * 2.0**(np.arange(28)/3.0)
DB_FLOOR = -50.0


def read(path):
    with wave.open(str(path), 'rb') as f:
        n, rate, chans = f.getnframes(), f.getframerate(), f.getnchannels()
        if (f.getsampwidth() != 2 or chans not in (1, 2) or rate < 32000
                or rate * HOP_MS % 1000):
            raise ValueError(f'{path} requires signed 16-bit mono/stereo and a compatible rate')
        x = np.frombuffer(f.readframes(n), '<i2').reshape(n, chans).astype(float)
    return x, rate


def onset(x, rate, start=0.0):
    # Use a single threshold per recording. Ignore the welcome dialogue in
    # the credits fixture, whose trigger is the second scripted button.
    base = round(start * rate)
    length = min(1000, (len(x)-base) * 1000 // rate)
    if length <= 0:
        raise ValueError('No samples after cue trigger')
    edges = base + np.rint(np.arange(length + 1) * rate / 1000).astype(int)
    power = np.mean(x[base:edges[-1]]**2, axis=1)
    levels = np.sqrt(np.add.reduceat(power, edges[:-1]-base) / np.diff(edges))
    if not levels.max():
        raise ValueError('Silent first second, no onset to align')
    return int(edges[np.flatnonzero(levels >= 0.05 * levels.max())[0]])


def spectrum(x, rate, frames):
    # Hann windows, channel powers averaged without phase cancellation.
    length = rate * WINDOW_MS // 1000
    stride = rate * HOP_MS // 1000
    win = np.hanning(length)
    windows = np.lib.stride_tricks.sliding_window_view(x, length, axis=0)[::stride][:frames]
    # Shared FFT grid ends at the original DSP Nyquist frequency.
    bins = int(16000 * WINDOW_MS / 1000) + 1
    power = np.mean(np.abs(np.fft.rfft(windows * win, axis=-1)[..., :bins])**2, axis=1)
    hz = np.arange(bins) * (1000 / WINDOW_MS)
    # Split each FFT bin's energy across adjacent 1/3 octave centers.
    keep = hz >= 20
    index = np.clip(3 * np.log2(hz[keep]/CENTERS[0]), 0, len(CENTERS)-1)
    i = np.floor(index).astype(int)
    j = np.minimum(i+1, len(CENTERS)-1)
    frac = index-i
    weights = np.zeros((len(index), len(CENTERS)))
    weights[np.arange(len(i)), i] = 1.0-frac
    weights[np.arange(len(i)), j] += frac
    energy = power[:, keep] @ weights
    if not energy.sum():
        raise ValueError('No in-band energy')
    return energy / energy.sum()


def db(p):
    return 10*np.log10(np.maximum(p, 10.0**(DB_FLOOR/10)))


def metrics(ref, value):
    # Similarity is the overlap of square-root energy distributions.
    # 1 is identical, 0 means no shared support. Overall gain divides out.
    a, b = ref.sum(axis=0), value.sum(axis=0)
    return {
        'band_overlap': float(np.sqrt(a*b).sum().clip(0, 1)),
        'band_mae_db': float(np.abs(db(a)-db(b)).mean()),
        'time_band_overlap': float(np.sqrt(ref*value).sum().clip(0, 1)),
    }


def compare(name, files, seconds):
    inputs = {}
    frames = (round(seconds*1000) - WINDOW_MS)//HOP_MS+1
    for role, path in files.items():
        x, rate = read(path)
        trigger = 1.7 if name == 'credits' and role != 'source' else 0.0
        pos = onset(x, rate, trigger)
        inputs[role] = x[pos:], rate, pos
        frames = min(frames, (((len(x)-pos)*1000//rate) - WINDOW_MS)//HOP_MS + 1)
    if frames < 1:
        raise ValueError(f'{name} has less than one window after onset')
    ms = WINDOW_MS + (frames-1)*HOP_MS
    result = {'seconds': ms/1000, 'windows': frames}
    for role, (x, rate, pos) in inputs.items():
        x = x[:rate*ms//1000]
        spec = spectrum(x, rate, frames)
        rms = np.mean(x**2)**0.5
        details = dict(file=str(files[role]), rate=rate, onset_sample=pos, onset_seconds=pos/rate,
                       rms=float(rms), rms_dbfs=float(20*np.log10(rms/32768)),
                       peak=float(np.max(abs(x))), band_power=spec.sum(axis=0).tolist())
        if role == 'source':
            ref = spec
        else:
            details.update(metrics(ref, spec))
            details['gain_error_db'] = details['rms_dbfs'] - result['source']['rms_dbfs']
        result[role] = details
    return result


def check_voices(trace):
    with trace.open(encoding='utf-8') as f:
        samples = [r['value'] for r in map(json.loads, f)
                   if r['op'] == 'wave_psg_write' and r['address'] == 0xe806
                   and r['master'] == 'pce.cpu_huc6280']
    assert len(samples) % 32 == 0 and all(0 <= v < 32 for v in samples), trace
    tables = {tuple(samples[i:i+32]) for i in range(0, len(samples), 32)}
    assert sum(len(set(waveform)) > 1 for waveform in tables) >= 2, trace

    # Two variable-rate samples share one DAC. Row service occasionally
    # stretches a sample interval. Most writes must keep the mixer cadence.
    dac = [(round(ns*3579545/1e9), v) for ns, reg, v in writes(trace) if reg == 0x2a]
    assert len(dac) > 5000 and len({v for _, v in dac}) > 16, trace
    gaps = np.diff([t for t, _ in dac])
    steady = float(np.mean((444 <= gaps) & (gaps <= 446)))
    assert steady > .95, (trace, steady)
    return dict(waveforms=len(tables), dac_writes=len(dac), steady_fraction=steady)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('rom', 'library', 'mixes', 'out'):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    if args.out.is_symlink() or out.exists() or any((d/'.git').exists() for d in out.parents):
        parser.error('Choose a fresh evidence directory outside Git')
    out.mkdir(parents=True)
    results = {}
    for name, song in TRACKS.items():
        ref = out / f'{song}.wav'
        pcm = render(args.library, args.rom, int(song, 16), 14)
        with ref.open('xb') as stream, wave.open(stream, 'wb') as wav:
            wav.setparams((2, 2, RATE, 0, 'NONE', 'NONE'))
            wav.writeframes(memoryview(pcm).cast('B'))
        folder = args.mixes / name
        result = compare(name, {'source': ref, 'port': folder/'mix.wav'}, 12)
        results[name] = result
        if name in ('onett', 'twoson'):
            result['voices'] = check_voices(folder/'trace.jsonl')
        p = result['port']
        print(f"{name:10s} {p['band_mae_db']:.2f} dB mean error, "
              f"{p['time_band_overlap']:.3f} time-band overlap")

    (out/'results.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
    for name, result in results.items():
        p = result['port']
        assert result['seconds'] == 12 and p['peak'] < 32767, name
        assert p['band_overlap'] > .94 and p['time_band_overlap'] > .80, name
    assert np.mean([r['port']['time_band_overlap'] for r in results.values()]) > .90
    assert np.mean([r['port']['band_mae_db'] for r in results.values()]) < 4
    print('PASS - eight arrangements, waveform uploads and sample timing.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without optimization so checks stay enabled')
    main()
