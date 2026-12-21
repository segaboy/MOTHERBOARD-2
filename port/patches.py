"""Build instrument-specific FM patches, HuC6280 waves and Z80 drum hits.

All instrument material is derived privately from the supplied cartridge.
"""
from collections import Counter, defaultdict
from statistics import median
from dataclasses import replace
from hashlib import sha256
from math import log10

import numpy as np

# The sample player uses 446 T per output sample. The first three free 32 KiB
# pages follow the main opening samples and the other two follow the reel.
DRUM_T = 446
DRUM_RATE = 3579545 / DRUM_T * (252/256)
PAGES = (61, 62, 63, 130, 131)
GAINS = (.075, .245, .54, .87)
RATES = (0, 2048, 1536, 1280, 1024, 768, 640, 512, 384, 320, 256,
         192, 160, 128, 96, 80, 64, 48, 40, 32, 24, 20, 16, 12, 10, 8,
         6, 5, 4, 3, 2, 1)


def sample_key(inst):
    return (sha256(inst.pcm.tobytes()).digest(), inst.tune, inst.loop,
            inst.adsr1, inst.adsr2, inst.gain)


def spectrum(inst):
    """Fold the measured spectrum onto a single 32-sample period.

    Long multisample loops can have many periods and a little detuning.
    Keep the strongest partial in each band along with its relative phase.
    The same analysis works on the initial transient and the loop.
    """
    data = inst.pcm[inst.loop:] if inst.loop is not None else inst.pcm
    period = 15.95 * inst.tune
    if not period or not np.any(data):
        return np.array([1.] + [0.]*14), np.zeros(15)
    raw = np.tile(data, max(1, min(32, round(12*period/len(data)))))
    spec = np.fft.rfft((raw-raw.mean())*np.hanning(len(raw)))
    bins = np.arange(len(spec))*period/len(raw)
    partials = []
    for n in range(1, 16):
        window = (bins > n-.42) & (bins < n+.42)
        partials.append(spec[np.argmax(np.abs(spec)*window)] if window.any() else 0j)
    amp = np.abs(partials)
    if amp.max() == 0:
        amp[0] = 1
    return amp/np.linalg.norm(amp), np.angle(partials)


def waveform(amp, phase):
    # Suppress high partials near the 32-step table's folding frequency.
    partials = amp*np.exp(1j*phase) * np.linspace(1., .64, 15)
    shape = np.fft.irfft(np.r_[0., partials, 0.])
    table = np.rint(shape*(15/np.max(np.abs(shape)))).astype(int)
    # Quantization should not introduce a DC offset.
    error = table.sum()
    if error:
        idx = np.argsort(table)
        fix = idx[-error:] if error > 0 else idx[:-error]
        table[fix] -= int(np.sign(error))
    return tuple((table + 16).tolist())


def fm_candidates():
    # Fit the harmonic balance to BootHush's two-operator YM2612 model.
    t = np.arange(256)*2*np.pi/256
    params, spectra = [], []
    for carrier in range(1, 5):
        for mod in range(1, 8):
            for tl in range(3, 51, 2):
                x = np.sin(t*carrier + 3.5*10**(-.0375*tl)*np.sin(t*mod))
                spec = np.abs(np.fft.rfft(x))[1:16]
                params.append((mod, carrier, tl))
                spectra.append(spec/np.linalg.norm(spec))
    return params, np.array(spectra)


def envelope(inst):
    """Sample the original sustain falloff at the board's 30 Hz rate."""
    a, b = inst.adsr1, inst.adsr2
    attack = .0001 if a & 15 == 15 else 64 * RATES[2*(a & 15)+1]/32000
    decay = RATES[16+2*((a >> 4) & 7)]*.008
    sustain = ((b >> 5)+1)/8
    tau = RATES[b & 31]*.008 if b & 31 else 100.
    for step in range(16):
        t = (step+.45)/30
        level = 1.
        if a & 128:
            if t < attack:
                level = t/attack
            else:
                t -= attack
                level = max(sustain, np.exp(-t/decay))
                level *= np.exp(-max(0., t+decay*np.log(sustain))/tau)
        yield float(level)


def contour(inst, pitch):
    """Measure the sample's attack and body independently of its ADSR."""
    falloff = np.array(list(envelope(inst)))
    period = 15.95*inst.tune
    if inst.loop is None or inst.loop < 12*period or inst.loop >= len(inst.pcm):
        return falloff
    # A sampled note often fades to a much quieter loop. Follow the RMS
    # of the recording at a representative written pitch. Average over at
    # least three cycles to avoid tracing the shape of individual waves.
    stride = period*440*2**((pitch-69)/12)/30
    width = max(3*period, stride)
    energy = inst.pcm**2
    sustain = float(energy[inst.loop:].mean())
    reference = max(1.e-9, float(energy.mean()))
    # Emphasize decaying attacks. Leave even, continuously sustained
    # samples to their envelope instead of exaggerating loop ripple.
    weight = min(1., max(0., 2.-3.*sustain/reference))
    for index in range(len(falloff)):
        start = max(0, round((index+.5)*stride-width/2))
        end = max(start+1, round(start+width))
        extra = min(end-start, max(0, end-inst.loop))
        power = (energy[start:end-extra].sum() + extra*sustain)/(end-start)
        falloff[index] *= np.clip((power/reference)**(.35*weight), .60, 1.45)
    return falloff


def attack_offsets(inst, pitch):
    """Recover a short pitch scoop in a recording before its steady loop."""
    period = 15.95*inst.tune
    if not period or inst.loop is None or not 20*period <= inst.loop < len(inst.pcm):
        return ()

    def fundamental(samples):
        # Padding refines the peak location. Reject noise and harmonics
        # rather than turning a change of timbre into a pitch bend.
        window = (samples - samples.mean()) * np.hanning(len(samples))
        size = 1 << (max(len(window), round(256*period))-1).bit_length()
        bins = np.abs(np.fft.rfft(window, size))
        k = int(np.argmax(bins))
        if not k or bins[k]**2 < .18*len(window)*np.dot(window, window):
            return None
        return 12*np.log2(k*period/size)

    loop = inst.pcm[inst.loop:]
    held = fundamental(np.tile(loop, int(np.ceil(16*period/len(loop)))))
    if held is None or abs(held) > .3:
        return ()
    stride = period*440*2**((pitch-69)/12)/30
    width = round(10*period)
    offsets = []
    for step in range(4):
        start = max(0, round((step+.5)*stride-width/2))
        if start+width > inst.loop:
            break
        offset = fundamental(inst.pcm[start:start+width])
        if offset is None or not .35 <= abs(offset-held) <= 1.5:
            break
        shift = round(4*(offset-held))
        if offsets and shift*offsets[0] < 0:
            break
        offsets.append(shift)
    return tuple(offsets) if len(offsets) >= 2 else ()


def motion(event, attack=()):
    """Quarter-semitone offsets for a pitch envelope and delayed vibrato.

    The original pitch command is signed. F1 bends to the offset, F2
    starts below the written note and arrives on it. A 32-tag curve
    covers the attack and first second of a sustained part.
    """
    if not attack and not event.bend and not event.vibrato:
        return bytes([128])*32
    data = bytearray()
    for n in range(32):
        tick = n / (30 * event.seconds_per_tick)
        shift = 0.
        if event.bend:
            delay, length, amount, arrive = event.bend
            amount_done = min(1., max(0., (tick-delay)/max(1, length)))
            shift += amount*(amount_done-int(arrive))
        if event.vibrato:
            delay, speed, depth = event.vibrato
            if tick > delay:
                phase = ((tick-delay)*speed/256) % 1
                shift += (1-abs((phase*4+1)%4-2))*depth/256
        recorded = attack[n] if n < len(attack) else 0
        data.append(max(0, min(255, 128+recorded+round(4*shift))))
    return bytes(data)


class Patches:
    def __init__(self):
        self.index = {}
        self.pitches = defaultdict(list)
        self.attacks = {}
        self.motions = {}
        self.combos = {}
        self.entries = []
        self.params, self.spectra = fm_candidates()

    def register(self, inst, event):
        self.pitches[sample_key(inst)].append(event.pitch)

    def add(self, inst, event):
        key = sample_key(inst)
        if key not in self.index:
            amp, phase = spectrum(inst)
            # Estimate the transient from about 12 written cycles. Keep
            # the operator ratio stable and change its modulation depth
            # as the attack gives way to the instrument's sustained sound.
            intro = inst.pcm[:max(32, round(inst.tune*16*12))]
            attack, _ = spectrum(replace(inst, pcm=intro, loop=0))
            table = waveform(.8*amp + .2*attack, phase)
            mod, carrier, _ = self.params[np.argmax(self.spectra @ (.8*amp+.2*attack))]
            def fit(profile):
                return max((self.spectra[i] @ profile, depth)
                           for i, (m, c, depth) in enumerate(self.params)
                           if m == mod and c == carrier)[1]
            first, held = fit(attack), fit(amp)
            depth = [round(held+(first-held)*np.exp(-t/2.5)+min(1., t*.3))
                     for t in range(16)]
            pitch = median(self.pitches[key] or [event.pitch])
            self.attacks[key] = attack_offsets(inst, pitch)
            env = contour(inst, pitch)
            # The FM core's own envelope falls to 25% over ~105 ms.
            # Offset that loss on sustained sounds, preserving fast plucks.
            fm = [round(-min(16, 5.1*t) - 20*log10(max(.003, vol))/.75)
                  for t, vol in enumerate(env)]
            pce = [min(32, round(vol*32)) for vol in env]
            self.index[key] = len(self.entries)
            self.entries.append((*table, *pce, *(v+16 for v in fm), *depth, mod, carrier))
        curve = motion(event, self.attacks[key])
        motion_id = self.motions.setdefault(curve, len(self.motions))
        return self.combos.setdefault((self.index[key], motion_id), len(self.combos))

    def header(self):
        if len(self.entries) > 256:
            raise ValueError('Too many patches')
        print('Program count', len(self.combos), 'Pitch curves', len(self.motions))
        periods = [max(17, min(4095, round(111860/(440*2**((i/4-69)/12))))) for i in range(441)]
        return ['static const u16 periods[] = {' + ','.join(map(str, periods)) + '};',
                'static const u8 pitch_curve[][32] = {'] + [
            '    {' + ','.join(map(str, curve)) + '},' for curve in self.motions] + [
            '};', 'static const u16 program[][2] = {'] + [
            '    {' + str(i) + ',' + str(j) + '},' for i,j in self.combos] + ['};',
                'typedef struct {u8 wave[32],amp[16],fm[16],tl[16],mod,car;} Patch;',
                'static const Patch patches[] = {'] + [
            '    {{' + ','.join(map(str, p[:32])) + '},{' + ','.join(map(str, p[32:48]))
            + '},{' + ','.join(map(str, p[48:64])) + '},{' + ','.join(map(str, p[64:80])) + '},' + ','.join(map(str, p[80:])) + '},'
            for p in self.entries] + ['};']


def hit(inst, pitch):
    # Use the driver's tuning and written pitch for each drum, including
    # tuned toms. Filter before downsampling and fade to the DAC midpoint.
    rate = 15.95*inst.tune * 440 * 2**((pitch-69)/12)
    # Approximate the source interpolator's smoothing at the BRR clock.
    # Preserve the drum's low end while taming the aliased attack.
    side = .18*min(1., (rate/32000.)**2)
    data = np.convolve(inst.pcm, (side, 1-2*side, side), mode='same')
    if rate > DRUM_RATE:
        cutoff = .91*DRUM_RATE/rate
        half = min(63, round(8/cutoff))
        win = np.sinc(np.arange(-half, half+1)*cutoff) * np.blackman(2*half+1)
        data = np.convolve(data, win/win.sum(), mode='same')
    # Keep the natural decay for up to 255 ms within the five sample pages.
    n = min(round(DRUM_RATE*.255), round(len(data)*DRUM_RATE/max(1, rate)))
    samples = np.interp(np.arange(n)*rate/DRUM_RATE, np.arange(len(data)), data)
    tail = min(n, 128)
    if tail:
        samples[-tail:] *= np.linspace(1, 0, tail)
    # A zero byte ends the hit. The worker centers the DAC when it stops.
    return np.clip(np.rint(128+127*samples), 1, 255).astype('uint8').tobytes()+b'\0'


class Kits:
    def __init__(self):
        self.uses = Counter()
        self.samples = {}
        self.keys = {}

    def register(self, inst, event):
        key = sample_key(inst)
        self.samples[key] = inst
        self.uses[key, round(event.pitch)] += 1

    def write(self, stage):
        # Always keep the highest written note for each sample. The Z80
        # can slow that recording down to reach every lower note. Spread
        # extra recordings over wider intervals, then fill any remaining
        # space with common pitches to minimize rate conversion.
        pages = {i: bytearray() for i in PAGES}
        needed, regions, common = [], [], []
        for key in self.samples:
            pitches = sorted((p for k, p in self.uses if k == key), reverse=True)
            anchor = pitches[0]
            needed.append((key, anchor))
            for pitch in pitches[1:]:
                if anchor-pitch >= 12:
                    regions.append((key, pitch))
                    anchor = pitch
                else:
                    common.append((key, pitch))
        common.sort(key=lambda pair: -self.uses[pair])
        recorded = {}
        for key, pitch in needed+regions+common:
            raw = hit(self.samples[key], pitch)
            for page, data in pages.items():
                start = (len(data)+255) & ~255
                if start+len(raw) <= 32768:
                    data.extend(bytes(start-len(data)))
                    data.extend(raw)
                    recorded[key, pitch] = (page, 128 + start//256)
                    break
        for key, pitch in self.uses:
            note = min(p for k, p in recorded if k == key and p >= pitch)
            step = round(126 * 2**((pitch-note)/12))
            if not 1 <= step <= 126:
                raise ValueError('Hit outside the sample rate range')
            self.keys[key, pitch] = (*recorded[key, note], step)
        self.count = len(recorded)
        for name, banks in [('drums', PAGES[:3]), ('drums2', PAGES[3:])]:
            (stage/(name+'.bin')).write_bytes(b''.join(pages[i].ljust(32768,b'\0') for i in banks))

    def select(self, inst, event):
        page, offset, step = self.keys[sample_key(inst), round(event.pitch)]
        gain = min(range(4), key=lambda i: abs(GAINS[i] - event.velocity))
        return step, PAGES.index(page)*4 + gain + 224, offset
