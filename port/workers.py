"""Guest programs for the Phase Distorter dual-donor board.

The 68000 dispatches timed note events from the supplied cartridge. The
HuC6280 plays five wavetable voices and the effect channel. The Z80 plays
three FM voices, noise and effects, or a cycle-balanced DAC stream during
cinematics. Scroll-only tags never advance either musical clock.
"""
import struct


def _hz(note):
    return 440 * 2 ** ((note - 69) / 12)


def _period(note):
    return round(111860 / _hz(note)) if note else 256


def _fm_pitch(note):
    # YM2612 high/latch, then low/commit. Maximize f-number precision.
    for block in range(8):
        fnum = round(_hz(note or 60) * (1 << (20 - block)) / 53267.04)
        if fnum < 2048:
            return block * 8 + (fnum >> 8), fnum & 255
    raise ValueError(note)


def _effects():
    """Six patches, selected by mode. Each lasts at most 16 video frames."""
    for phrase in (
        (72, 76, 79, 84), (79, 72), (84, 88), (76, 83),
        (63, 58, 50, 39), (72, 76, 79, 84, 88, 91, 96),
    ):
        for n in range(16):
            pitch = phrase[n // 2] if n // 2 < len(phrase) else 0
            yield pitch, (23 if n % 2 == 0 else 13) if pitch else 0


# Both workers read a story music selector on field tags. 0 resumes the
# ordinary score, 1 plays the four-second sunrise once and 2 holds a slow
# loop under the farewell. Value 3 acknowledges a 60 Hz scroll-only tag,
# leaving the playheads and effects at 30 Hz. 4 plays the Sound Stone.
# Dawn and Sound Stone advance one row per tag, farewell one row every
# other tag. Each chip has an independent playhead.
_PCE_SCORE = 0x29
_Z80_SCORE = 0x1FFB
_DAWN_END = 120
_FAREWELL = 128
_STONE_END = 155


def sanctuary_melody(rom, index=0):
    """Reduce US Sound Stone melodies (pack $9D chunks 1..3) to worker pages.

    Index 0 is Giant Step ($4900); index 1 is Lilliput Steps ($4AE0);
    index 2 is Milky Well ($4CC0).
    All use SPC voices 0 (lead flute), 6 (delayed echo) and 7 (breath).
    Offsets apply to the verified US image only.
    """
    from hashlib import sha256
    from world import US_DIGEST
    if len(rom) == 0x300200:
        rom = rom[512:]
    if sha256(rom).hexdigest() != US_DIGEST:
        raise ValueError('Sound Stone requires US EarthBound')
    if index == 0:
        off, expect_dst, tempo_at = 0x2cf64f, 0x4900, 24
        v0 = (0x2e, 0x3d, 0x29, 0, 0x1d)
        v6 = (0x119, 0x128, 0x112, 0x117, 0x10c)
        breaths = ((0, 36, 3), (36, 48, 9), (84, 48, 9))
    elif index == 1:
        off, expect_dst, tempo_at = 0x2cf795, 0x4ae0, 24
        v0 = (0x2e, 0x3b, 0x29, 0, 0x1b)
        v6 = (0x105, 0x10c, 0xfc, 0x103, 0x102)
        breaths = ((0, 48, 5), (48, 48, 9))
    elif index == 2:
        off, expect_dst, tempo_at = 0x2cf8ba, 0x4cc0, 24
        v0 = (0x2e, 0x3b, 0x29, 0, 0x1b)
        v6 = (0x108, 0x113, 0x101, 0x106, 0xfb)
        breaths = ((0, 48, 5), (48, 48, 9))
    elif index == 3:
        off, expect_dst, tempo_at = 0x2cf9e6, 0x4ea0, 24
        v0 = (0x2c, 0x35, 0x27, 0, None)
        v6 = (0x104, 0x10b, 0xfd, 0x102, 0xf9)
        breaths = ((0, 48, 5), (48, 48, 9))
    elif index == 4:
        off, expect_dst, tempo_at = 0x2cfb0a, 0x5080, 24
        v0 = (0x2e, 0x38, 0x27, 0, 0x2d)
        v6 = (0x116, 0x11e, 0x10d, 0x114, 0x113)
        breaths = ((0, 48, 5), (48, 48, 9))
    elif index == 5:
        off, expect_dst, tempo_at = 0x2cfc41, 0x5260, 24
        v0 = (0x2e, 0x3a, 0x27, 0, 0x2d)
        v6 = (0xe6, 0xf0, 0xdd, 0xe4, 0xe3)
        breaths = ((0, 48, 5), (48, 48, 9))
    elif index == 6:
        off, expect_dst, tempo_at = 0x2cfd4a, 0x5440, 24
        v0 = (0x2e, 0x3a, 0x27, 0, 0x2d)
        v6 = (0x124, 0x12e, 0x11b, 0x122, 0x121)
        breaths = ((0, 48, 5), (48, 48, 9))
    elif index == 7:
        off, expect_dst, tempo_at = 0x2cfe94, 0x5620, 22
        v0 = (0x2c, 0x32, 0x27, 0, None)
        v6 = (0xe1, 0xe5, 0xd8, 0xdf, 0xde)
        breaths = ((0, 48, 5), (48, 48, 9))
    else:
        raise ValueError(f'Unsupported Sound Stone melody index {index}')
    size, dest = struct.unpack_from('<HH', rom, off)
    song = rom[off+4:off+4+size]
    assert dest == expect_dst and song[tempo_at] == 0xe7
    rows_per_tick = (30 * 256) / (500 * song[tempo_at + 1])
    def row(tick):
        return round(tick * rows_per_tick)

    def voice(start, end, vibrato, tick, tuning):
        delay, speed, depth = song[vibrato:vibrato+3]
        pitches = [None] * (_STONE_END+1)
        length = 0
        pos = start
        while pos < end:
            op = song[pos]
            pos += 1
            if op == 0:
                break
            if op < 0x80:
                length = op
                if pos < end and song[pos] < 0x80:
                    pos += 1  # velocity / gate byte
                continue
            if op == 0xc9:  # rest
                tick += length
                continue
            assert op < 0xc8
            first, last = row(tick), row(tick + length - 2)
            for frame in range(first, last):
                age = frame-first
                cycles = max(0, age/rows_per_tick - delay) * speed / 256
                wave = 1 - abs(4*((cycles+0.25) % 1)-2)
                pitch = op-0x80 + 24.03 + (tuning + wave*depth)/256
                pitches[frame] = pitch, age, last-frame
            tick += length
        assert pitches[-1] is None
        return pitches

    # Voices without an F4 command retain the default detune of zero.
    lead = voice(v0[0], v0[1], v0[2], v0[3], song[v0[4]] if v0[4] is not None else 0)
    echo = voice(v6[0], v6[1], v6[2], song[v6[3]], song[v6[4]])
    pages = {p: bytearray() for p in (6, 7, 14, 15, 29, 30)}
    high, low = _fm_pitch(60)
    period = 128
    for i, (note, answer) in enumerate(zip(lead, echo)):
        gate, attenuation = 0, 52
        if note:
            pitch, age, left = note
            high, low = _fm_pitch(pitch)
            gate = 0xf0
            attenuation = (14, 9, 4, 1)[min(age, 3)] + (5 if left == 1 else 0)
        volume = 0
        if answer:
            pitch, age, left = answer
            period = _period(pitch)
            volume = 3 if age == 0 or left == 1 else 5
        air = 0
        for start, duration, level in breaths:
            if row(start) <= i < row(start+duration-2):
                age = i-row(start)
                air = round(level * (0.21 + 0.79/(1+(age/5)**2)))
        for p, value in ((6, period), (7, volume | air << 4),
                         (14, high), (15, low), (29, gate), (30, attenuation)):
            pages[p].append(value)
    return pages


def sanctuary(rom):
    return sanctuary_melody(rom, 0)


# Original music in F. Let the wavetable voices carry the suspensions
# while the two FM keys trade the rising figure and its delayed answer.
# Chords are (first row, bass, tenor, alto, soprano).
_DAWN_PAD = (
    (0,  38, 53, 57, 64),  # Dm9
    (24, 34, 53, 57, 62),  # Bbmaj7
    (48, 31, 53, 58, 62),  # Gm7
    (60, 36, 52, 58, 62),  # C9
    (72, 41, 48, 57, 67),  # Fadd9
)
_NIGHT_PAD = (
    (0,  38, 53, 57, 64),
    (32, 34, 53, 57, 62),
    (64, 31, 53, 58, 62),
    (96, 36, 53, 58, 62),
)
# Each entry gives onset, MIDI pitch and ringing time. Always leave a
# release row before reusing a key so the next attack starts cleanly.
_DAWN_KEYS = (
    ((0, 62, 11), (12, 69, 10), (24, 65, 9), (35, 72, 10),
     (48, 67, 10), (60, 64, 10), (72, 69, 12), (86, 72, 27)),
    ((6, 65, 9), (18, 76, 10), (30, 74, 10), (42, 77, 9),
     (54, 81, 8), (66, 79, 9), (78, 77, 37)),
)
_NIGHT_KEYS = (
    ((4, 69, 17), (38, 65, 12), (69, 62, 16), (105, 67, 15)),
    ((11, 76, 9), (23, 74, 7), (49, 72, 14), (90, 69, 10)),
)


def _pad_tables():
    """One byte per voice and row. Index and level occupy four bits each."""
    voices = [bytearray(256) for _ in range(4)]
    periods = bytearray(128)
    for ch, voice in enumerate(voices):
        notes = sorted({chord[1+ch] for chord in _DAWN_PAD + _NIGHT_PAD})
        assert len(notes) <= 16
        for index, note in enumerate(notes):
            period = _period(note)
            periods[16*ch+index] = period & 255
            periods[64+16*ch+index] = period >> 8
        for start, end, changes, levels in (
            (0, _DAWN_END, _DAWN_PAD, (14, 9, 8, 7)),
            (_FAREWELL, 256, _NIGHT_PAD, (6, 4, 3, 3)),
        ):
            # Keep common tones ringing across chords. Taper the final
            # chord all the way to zero before letting the field resume.
            edges = [(row, c[ch]) for row, *c in changes]
            edges = [(r, n) for i, (r, n) in enumerate(edges) if not i or n != edges[i-1][1]]
            for i, (row, note) in enumerate(edges):
                stop = edges[i+1][0] if i+1 < len(edges) else end-start
                release = 22 if start == 0 and i+1 == len(edges) else 4
                for t in range(row, stop):
                    scale = min(1, (t-row+1)/5, (stop-t-1)/release)
                    voice[start+t] = notes.index(note)*16 + round(levels[ch]*scale)
    return {26+i: table for i, table in enumerate([*voices, periods])}


def _key_tables():
    """FM pitch, key gate and separate modulator/carrier decay for two keys."""
    pages = {}
    for ch in range(2):
        base = 19 + 5*ch
        # Leave a released note's pitch unchanged during the short tail.
        pitch = 60
        for start, end, score in ((0, _FAREWELL, _DAWN_KEYS),
                                  (_FAREWELL, 256, _NIGHT_KEYS)):
            events = {t:(n, length) for t,n,length in score[ch]}
            remaining = 0
            for row in range(end-start):
                if row in events:
                    assert not remaining
                    pitch, remaining = events[row]
                    age = 0
                hi, lo = _fm_pitch(pitch)
                if remaining:
                    carrier = (6 if not start else 19) + ch + min(16, age//2)
                    carrier += max(0, 5-remaining)*5
                    mod = (16 if not start else 27) + min(30, 2*age)
                    gate = 0xF0 | ch
                    remaining -= 1
                    age += 1
                else:
                    carrier, mod, gate = 49, 48, ch
                for i, data in enumerate((hi, lo, gate, carrier, mod)):
                    pages.setdefault(base+i, bytearray()).append(data)
    return pages


class _Program:
    """Place little-endian jumps and align score pages for cheap byte indexing."""
    def __init__(self, start):
        self.start = start
        self.code = bytearray()
        self.symbols = {}
        self.fixups = []

    def put(self, *data):
        self.code.extend(data)

    def label(self, name):
        if name in self.symbols:
            raise ValueError(f'Duplicate worker label {name}')
        self.symbols[name] = self.start + len(self.code)

    def jump(self, op, name, short=False):
        self.put(op)
        self.fixups.append((len(self.code), name, short))
        self.put(0) if short else self.put(0, 0)

    def finish(self, pages):
        for i, name, short in self.fixups:
            addr = self.symbols[name]
            if short:
                struct.pack_into('b', self.code, i, addr - self.start - i - 1)
            else:
                struct.pack_into('<H', self.code, i, addr)
        for page, data in sorted(pages.items()):
            gap = page * 256 - self.start - len(self.code)
            assert gap >= 0 and len(data) <= 256
            self.code.extend(bytes(gap))
            self.code.extend(data)
        assert self.start + len(self.code) <= 0x1F00
        return bytes(self.code)


def _video_pages():
    """HuC6280 video jobs. $0C00..0FFF code, $1000..13FF exchange,
    $1400/1500 the low/high halves of one normalized card envelope.
    The field's waveform, effects and story pages remain resident.
    """
    p = _Program(0xc00)
    put = p.put
    a, b = 0x30, 0x31
    put(0xc9, 6)                                  # Battle scanlines
    p.jump(0xd0, 'opening', True)
    p.jump(0x4c, 'raster')
    p.label('opening')
    put(0xc9, 5)                                  # Title RGB
    p.jump(0xf0, 'title', True)
    put(0xc9, 1)
    p.jump(0xf0, 'card', True)
    p.jump(0x4c, 'ramp')
    p.label('card')
    # Multiply both peak gains by this frame's unsigned Q0.16 ease.
    # The 24-bit product is rounded just once, before DAC submission.
    put(0xa6, 0x2d, 0xa0, 1)                       # X envelope tick, Y layer
    p.label('scale')
    put(0xb9, 0x2b, 0, 0x85, 0x32)                 # multiplier
    put(0xa9, 0, 0x85, 0x33, 0x85, 0x34)
    put(0xa9, 8, 0x85, 0x35)
    p.label('product')
    put(0x46, 0x32)                               # LSR gain
    p.jump(0x90, 'shift', True)
    put(0x18, 0xa5, 0x33, 0x7d, 0, 0x14, 0x85, 0x33,
        0xa5, 0x34, 0x7d, 0, 0x15, 0x85, 0x34)
    p.label('shift')
    put(0x66, 0x34, 0x66, 0x33, 0xc6, 0x35)
    p.jump(0xd0, 'product', True)
    put(0x06, 0x33, 0xa5, 0x34, 0x69, 0, 0x99, a, 0, 0x88)
    p.jump(0x10, 'scale', True)
    put(0x60)

    p.label('title')
    # X walks the R,G,B triples. Y walks two banks of little-endian
    # color words. The raster uses 3+2 bits, sprites use 3+3 bits.
    put(0xa0, 0)
    for batch, end in enumerate((32,128,192)):
        if batch != 1:
            put(0xa2, 0)
        # The VDC color encoder uses GGG RRR BBB, the Genesis uses
        # 0BBB 0GGG 0RRR 0. Sprite slots 4/5 use the VCE for both words.
        label = 'ink'+str(batch)
        p.label(label)
        for k in range(3):
            put(0xbd, 0, 0x10+(batch==2), 0xe8)  # LDA source,X / INX
            put(0x85, 0x32+k)
            put(*([0x4a]*(3 if batch else 2)))
            put(0x85, 0x35+k)
            put(0xa5, 0x32+k, 0x29, 7 if batch else 3, 0x85, 0x32+k)
        for part in range(2):
            r = 0x32 if (part==0)==(batch!=0) else 0x35
            g, blue = r+1, r+2
            if part == 0 or batch == 2:
                put(0xa5, g, 0x0a,0x0a,0x0a, 0x05,r, 0x0a,0x0a,0x0a, 0x05,blue)
                put(0x99, 0, 0x12+part)
                put(0xa5, g, 0x4a, 0x4a)
            else:
                put(0xa5, g, 0x0a,0x0a,0x0a,0x0a, 0x05,r, 0x0a)
                put(0x99, 0, 0x13)
                put(0xa5, blue, 0x0a)
            put(0x99, 1, 0x12+part)
        put(0xc8, 0xc8, 0xc0, end)
        p.jump(0xd0, label, True)
    put(0x60)

    p.label('ramp')
    # Divide round(255*x/n) using eight quotient bits. The high part
    # starts at x, and the low part carries floor(n/2)-x with its borrow.
    x, n, lo, hi, half = 0x2b, 0x2d, 0x32, 0x33, 0x34
    put(0xa5, n+1, 0x4a, 0xa5, n, 0x6a, 0x85, half)
    put(0x38, 0xe5, x, 0x85, a, 0xa9, 0, 0xe5, x+1, 0x85, lo)
    put(0xa9, 0, 0xe9, 0, 0x85, hi, 0x18, 0xa5, lo, 0x65, x, 0x85, lo,
        0xa5, hi, 0x65, x+1, 0x85, hi, 0xa2, 8)
    p.label('bit')
    put(0x06, a, 0x26, lo, 0x26, hi, 0x38, 0xa5, lo, 0xe5, n,
        0xa8, 0xa5, hi, 0xe5, n+1)
    p.jump(0x90, 'keep', True)
    put(0x84, lo, 0x85, hi, 0xe6, a)
    p.label('keep')
    put(0xca)
    p.jump(0xd0, 'bit', True)
    put(0xa5, 0x2a, 0xc9, 3)
    p.jump(0xf0, 'cross', True)
    p.jump(0xb0, 'out', True)
    put(0xa5, a, 0x85, b, 0xa9, 0, 0x85, a, 0x60)
    p.label('out')
    put(0xa5, a, 0x49, 255, 0x85, a, 0xa9, 255, 0x85, b, 0x60)
    p.label('cross')
    # The opposing DAC uses floor rather than round. Carry from the
    # remainder comparison staggers the transitions by half a quantizer.
    put(0xa5, lo, 0xc5, half, 0xa5, hi, 0xe9, 0,
        0xa5, a, 0xe9, 0, 0x49, 255, 0x85, b, 0x60)

    p.label('raster')
    # MAWR is a word address. Write X then Y through VWR to emit one
    # little-endian coordinate pair for every visible row at $F800.
    x0, y0, phase, step_lo, step_hi, style, frac = range(0x2b, 0x32)
    put(0xa9, 0, 0x8d, 0, 0xe0, 0x8d, 2, 0xe0, 0x85, frac)
    put(0xa9, 0x7c, 0x8d, 3, 0xe0, 0xa9, 2, 0x8d, 0, 0xe0)
    put(0xa6, phase, 0xa0, 0, 0xa5, style, 0xc9, 3)
    p.jump(0xf0, 'vertical', True)
    put(0xc9, 2)
    p.jump(0xf0, 'alternate', True)
    put(0xc9, 4)
    p.jump(0xf0, 'alternate', True)
    # X indexes the 256 signed samples cached at $1000. Carry from the
    # fractional step advances X, including frequencies below one pixel.
    for label in ('horizontal', 'vertical', 'alternate'):
        p.label(label)
        for row in range(2 if label == 'alternate' else 1):
            put(0xa5, x0)
            if row:
                put(0x38, 0xfd, 0, 0x10)              # Odd alternating row: X0 - wave
            elif label != 'vertical':
                put(0x18, 0x7d, 0, 0x10)              # X0 + wave
            put(0x8d, 2, 0xe0, 0x98, 0x18, 0x65, y0)  # STA VWR, TYA + Y origin
            if label == 'vertical':
                put(0x18, 0x7d, 0, 0x10)
            put(0x8d, 3, 0xe0, 0xc8)                   # Commit Y, INY
            put(0xa5, frac, 0x18, 0x65, step_lo, 0x85, frac, 0x8a, 0x65, step_hi, 0xaa)
        put(0xc0, 224)
        p.jump(0xd0, label, True)
        put(0x60)
    code = p.finish({})
    assert len(code) <= 1024
    pages = {12+i//256: code[i:i+256] for i in range(0,len(code),256)}
    curve = []
    for tick in range(120):
        u = max(0., min(1., (tick-4)/28, (120-tick)/29))
        curve.append(min(65535,round(65536*u*(0.25+0.75*u*(3-2*u)))))
    pages[20] = bytes(v&255 for v in curve)
    pages[21] = bytes(v>>8 for v in curve)
    return pages


def pce(score_pages=None):
    """HuC6280 at $0200. Apply X/Y scroll, reply, then play harmony and cues."""
    p = _Program(0x200)
    put = p.put

    def sta(addr):
        put(0x8D, addr & 255, addr >> 8)

    def load_table(page):
        put(0xBD, 0, page)                         # LDA page,X

    def voice(channel, page):
        put(0xA9, channel)
        sta(0xE800)
        for i, reg in enumerate((0xE802, 0xE803, 0xE804)):
            load_table(page + i)
            sta(reg)

    # Private zero-page fields are step, subdivision, last effect serial,
    # effect cursor, state snapshot and incoming frame tag.
    step, sub, serial, effect, mode, tag, quiet = range(7)
    score, active_score, position = range(7, 10)
    put(0x78, 0xD8, 0xA9, 15, 0x85, effect)
    p.label("poll")
    # Match the last request privately. $26 always describes the last
    # published frame, even while the host is applying a palette reply.
    put(0xAD, 0, 0xE9, 0xC5, tag)                 # LDA $E900 / CMP tag
    p.jump(0xF0, "poll", True)
    put(0x85, tag)
    # Video work uses its own request, before the ordinary frame tag.
    # Do not consume a score tick or acknowledge work before it is done.
    put(0xa5, 0x2a)
    p.jump(0xf0, 'scroll', True)
    put(0x20, 0, 0x0c, 0xa5, tag)
    sta(0xe900)
    put(0xa9, 0, 0x85, 0x2a)
    p.jump(0x4c, 'poll')
    p.label('scroll')
    for index, source in ((7, 0x20), (8, 0x22)):
        put(0xA9, index)
        sta(0xE000)
        for lohi in range(2):
            put(0xA5, source + lohi)
            sta(0xE002 + lohi)
    # Snapshot the command before ACK. A display-only tag still scrolls
    # both axes and wakes the main CPU but never consumes a sound event.
    put(0xA5, _PCE_SCORE, 0xC9, 3)
    p.jump(0xD0, "music_tag", True)
    put(0xA5, tag, 0x85, 0x26)
    sta(0xE900)
    p.jump(0x4C, "poll")
    p.label("music_tag")
    put(0x85, score, 0xA5, 0x24, 0x85, mode, 0xA5, 0x25, 0xC5, serial)
    p.jump(0xF0, "ack", True)
    put(0x85, serial, 0xA5, mode, 0x0A, 0x0A, 0x0A, 0x0A, 0x85, effect)
    p.label("ack")
    put(0xA5, tag, 0x85, 0x26)
    sta(0xE900)

    # The opening uses the independent Z80 DAC driver. Keep updating
    # camera registers and acknowledging each frame. During setup use a
    # short cursor effect only when the 68000 accepts a new button edge.
    put(0xA5, mode, 0xC9, 6)                    # LDA mode / CMP #6
    p.jump(0xB0, "card", True)
    p.jump(0x4C, "live")
    p.label("card")
    put(0xA5, quiet)
    p.jump(0xF0, "hush", True)
    put(0xA6, effect, 0xE0, 144)               # menu effect rows, slots 9 or 10
    p.jump(0x90, "quiet_poll", True)
    put(0xE0, 176)
    p.jump(0xB0, "quiet_poll", True)
    put(0xA5, 0x28, 0xC9, 7)                   # full confirmation has its own cue
    p.jump(0xF0, "finish_click", True)
    put(0x8A, 0x29, 15, 0xC9, 4)
    p.jump(0x90, "click", True)
    p.label("finish_click")
    # Play a silent row and let INX park at 15. Row 16 would retrigger
    # the walk chime on the first field tag without any new button.
    put(0xA2, 14)
    p.label("click")
    voice(5, 23)
    put(0xE8, 0x86, effect)
    p.label("quiet_poll")
    p.jump(0x4C, "poll")
    p.label("hush")
    for ch in range(6):
        put(0xA9, ch)
        sta(0xE800)
        put(0xA9, 0)
        sta(0xE804)
    put(0xA9, 15, 0x85, effect, 0xA9, 0, 0x85, sub, 0xE6, quiet)
    p.jump(0x4C, "poll")
    p.label("live")
    put(0xA9, 0, 0x85, quiet)
    put(0xA5, score)
    p.jump(0xF0, "score_off", True)
    p.jump(0x4C, "story")
    p.label("score_off")
    put(0xA5, active_score)
    p.jump(0xF0, "field_fx", True)
    # A new downbeat after the cadence, matched by the Z80.
    put(0xA9, 0, 0x85, active_score, 0x85, sub, 0x85, step)
    p.label("field_fx")
    # Play the mode-specific cue independently of the score.
    put(0xA6, effect)                             # LDX effect
    voice(5, 23)
    put(0x8A, 0x29, 15, 0xC9, 15)                # Hold silent final row.
    p.jump(0xF0, "clock", True)
    put(0xE6, effect)
    p.label("clock")
    # Both workers keep the same field clock, including a counter wrap.
    put(0xE6, sub, 0xA5, sub, 0x29, 3, 0x85, sub)
    p.jump(0xD0, "notes", True)
    put(0xE6, step)
    p.label("notes")
    # New instrument data lives at $0A00 + 32*channel. Rewriting an
    # unchanged table would reset phase every tag and buzz on long notes.
    def upload(base, name):
        for value in (0x40, 0):
            put(0xA9, value)
            sta(0xE804)
        put(0xA2, 0)
        p.label(name)
        put(0xBD, base & 255, base >> 8)
        sta(0xE806)
        put(0xE8, 0xE0, 32)
        p.jump(0xD0, name, True)

    for ch in range(5):
        put(0xA9, ch)
        sta(0xE800)
        put(0xA5, 0x50, 0x29, 1 << ch)
        p.jump(0xF0, f"keep{ch}", True)
        upload(0xa00+32*ch, f"wave{ch}")
        p.label(f"keep{ch}")
        for reg, addr in ((0xE802, 0x40), (0xE803, 0x58)):
            put(0xA5, addr + ch)
            sta(reg)
        put(0xA5, 0x48 + ch)                     # Per-note gate and volume
        sta(0xE804)
    p.jump(0x4C, "poll")

    p.label("story")
    put(0xC5, active_score)
    p.jump(0xD0, "story_first", True)
    p.jump(0x4C, "story_row")
    p.label("story_first")
    put(0x85, active_score, 0xC9, 2, 0xA2, 0)   # CMP #2 / LDX #0
    p.jump(0x90, "first_row", True)
    if score_pages:
        put(0xC9, 4)
        p.jump(0xF0, "first_row", True)
    put(0xA2, _FAREWELL)
    p.label("first_row")
    put(0x86, position, 0xA9, 0, 0x85, sub)
    for ch in range(4):
        put(0xA9, ch)
        sta(0xE800)
        upload(0xb00, f"neutral{ch}")
    for ch in (4, 5):
        put(0xA9, ch)
        sta(0xE800)
        put(0xA9, 0)
        sta(0xE804)
    p.label("story_row")
    put(0xA9, 15, 0x85, effect, 0xA6, position)
    if score_pages:
        put(0xA5, active_score, 0xC9, 4)
        p.jump(0xD0, "pad", True)
        p.jump(0x4C, "stone")
        p.label("pad")
    for ch in range(4):
        put(0xA9, ch)
        sta(0xE800)
        load_table(26+ch)
        put(0x4A, 0x4A, 0x4A, 0x4A, 0xA8)     # LSR A x4 / TAY
        for i, reg in enumerate((0xE802, 0xE803)):
            put(0xB9, 64*i + 16*ch, 30)         # LDA periods,Y
            sta(reg)
        load_table(26+ch)
        put(0x29, 15, 0x09, 0x80)
        sta(0xE804)
    put(0xE0, _FAREWELL)
    p.jump(0x90, "dawn", True)
    put(0xE6, sub, 0xA5, sub, 0x29, 1)
    p.jump(0xD0, "story_done", True)
    put(0xE8)                                    # INX
    p.jump(0xD0, "story_store", True)
    put(0xA2, _FAREWELL)
    p.jump(0x4C, "story_store")
    p.label("dawn")
    put(0xE0, _DAWN_END)
    p.jump(0xB0, "story_done", True)
    put(0xE8)
    p.label("story_store")
    put(0x86, position)
    p.label("story_done")
    p.jump(0x4C, "poll")

    pages = {i: bytearray() for i in (8, 9, 23, 24, 25)}
    if score_pages:
        # Delayed second voice with its own vibrato. The low four bits
        # of page 7 carry the echo level, the upper four carry the air.
        pages.update({i: score_pages[i] for i in (6, 7)})
        p.label("stone")
        for ch, hz in enumerate((0, 56, 115, 0)):
            put(0xA9, ch)
            sta(0xE800)
            if ch == 0:
                load_table(6)
                sta(0xE802)
                put(0xA9, 0)
                sta(0xE803)
                load_table(7)
                put(0x29, 15, 0x09, 0x80)
            elif hz:
                period = round(111860 / hz)
                for reg, value in ((0xE802, period & 255), (0xE803, period >> 8)):
                    put(0xA9, value)
                    sta(reg)
                load_table(7)
                put(0x4A, 0x4A, 0x4A, 0x4A, 0x09, 0x80)
            else:
                put(0xA9, 0)
            sta(0xE804)
        put(0xE0, _STONE_END)
        p.jump(0xB0, "story_done", True)
        put(0xE8)
        p.jump(0x4C, "story_store")

    def note(ch, pitch, volume):
        period = _period(pitch)
        page = 8 + 3 * ch
        pages[page].append(period & 255)
        pages[page+1].append(period >> 8)
        pages[page+2].append(0x80 | volume if pitch and volume else 0)

    for index in range(256):
        period = max(17, min(4095, _period(index / 2)))
        pages[8].append(period & 255)
        pages[9].append(period >> 8)
    for pitch, volume in _effects():
        note(5, pitch, volume)
    # The US file menu blip is about 1.57 kHz, 4 reference frames after
    # the button. Lighter accessory tones accompany the name selector.
    for page in (23, 24, 25):
        pages[page].extend(bytes(144-len(pages[page])))
    for phrase in (((71,26), (71,0)), ((94,17), (157,11))):
        for period,level in ((71,0),(71,0),*phrase,*([(71,0)]*12)):
            pages[23].append(period)
            pages[24].append(0)
            pages[25].append(0x80|level if level else 0)
    # Restore the original soft tone for the dedicated story scores.
    from math import sin, tau
    pages[11] = bytes(round(16+15*(sin(i*tau/32)+.30*sin(3*i*tau/32))) for i in range(32))
    return p.finish(pages | _video_pages() | _pad_tables())


def z80(score_pages=None):
    """Genesis $0000. Banked PCM during the intro, FM and SN76489 in play."""
    p = _Program(0)
    put = p.put
    tag, mode, request = 0x1FF8, 0x1FF9, 0x1FFA
    command, active = 0x1FC0, 0x1FD0
    step, sub, serial, effect, state = range(0x1FE0, 0x1FE5)
    score, active_score, position = range(0x1FE5, 0x1FE8)

    def ld(addr):
        put(0x3A, addr & 255, addr >> 8)

    def store(addr):
        put(0x32, addr & 255, addr >> 8)

    def imm(value):
        put(0x3E, value)

    def table(page):
        put(0x26, page, 0x7E)                     # LD H,page / LD A,(HL)

    def ym(reg, value=None, page=None):
        imm(reg)
        store(0x4000)
        if page is None:
            imm(value)
        else:
            table(page)
        store(0x4001)

    def sn(page):
        table(page)
        store(0x7F11)

    put(0xF3)                                    # DI
    imm(15)
    store(effect)
    # Keep HL on the YM port pair during init. The compact immediate
    # writes leave room below the $0800 pitch tables for the mixer.
    put(0x21, 0x00, 0x40)                        # LD HL,$4000
    for ch, (mod, mod_tl, car_tl) in enumerate(((2, 16, 4), (3, 18, 7), (1, 32, 5))):
        for reg, val in ((0x30, mod), (0x38, 1), (0x40, mod_tl), (0x48, car_tl)):
            put(0x36, reg + ch, 0x23, 0x36, val, 0x2B)
    p.label("poll")
    ld(tag)
    put(0x47)                                    # LD B,A
    ld(0x6000)
    put(0xB8)                                    # CP B
    p.jump(0xCA, "poll")
    put(0x4F)                                    # LD C,A
    ld(mode)
    put(0xFE, 6)
    p.jump(0x38, "normal", True)
    # A silent card needs one acknowledgment, not 15,700 silent DAC
    # writes per second. Leave the Z80 on the profiled poll loop.
    ld(command+9)
    put(0xB7)
    p.jump(0xC2, "dac_init")
    put(0x79)
    store(tag)
    store(0x6000)
    p.jump(0xC3, "poll")
    p.label("normal")
    store(state)
    ld(_Z80_SCORE)
    put(0xFE, 3)
    p.jump(0x20, "music_tag", True)
    put(0x79)
    store(tag)
    store(0x6000)
    p.jump(0xC3, "poll")
    p.label("music_tag")
    store(score)
    ld(serial)
    put(0x47)
    ld(request)
    put(0xB8)
    p.jump(0xCA, "ack")
    store(serial)
    ld(state)
    put(0x87, 0x87, 0x87, 0x87)                 # mode * 16
    store(effect)
    p.label("ack")
    put(0x79)
    store(tag)
    store(0x6000)
    ld(score)
    put(0xB7)
    p.jump(0xC2, "story")
    ld(active_score)
    put(0xB7)
    p.jump(0xCA, "field_fx")
    imm(0)
    store(active_score)
    store(step)
    store(sub)
    for ch, (mod, car) in enumerate(((16, 4), (18, 7))):
        ym(0x28, ch)
        ym(0x40+ch, mod)
        ym(0x48+ch, car)
    p.label("field_fx")
    ld(effect)
    put(0x6F)                                    # LD L,A
    for page in (16, 17, 18):
        sn(page)
    put(0x7D, 0xE6, 15, 0xFE, 15)
    p.jump(0xCA, "clock")
    put(0x7D, 0x3C)
    store(effect)
    p.label("clock")
    ld(sub)
    put(0x3C, 0xE6, 3)
    store(sub)
    p.jump(0x20, "notes", True)
    ld(step)
    put(0x3C)
    store(step)
    p.label("notes")
    # A changed note retriggers the operators. Tied notes carry their
    # phase and envelope across every intervening tag.
    for ch in range(3):
        done = "held" + str(ch)
        # Update pitch and level without retriggering tied notes. The 68000 has already
        # compensated for the YM's built-in decay in the amplitude table.
        for reg, addr in ((0x48, 0x1F48), (0x40, 0x1F68)):
            imm(reg+ch)
            store(0x4000)
            ld(addr+ch)
            store(0x4001)
        ld(0x1F40 + ch)
        put(0xB7, 0x6F)
        p.jump(0x28, f"edge{ch}", True)
        ym(0xA4+ch, page=8)
        ym(0xA0+ch, page=9)
        p.label(f"edge{ch}")
        ld(0x1F50)
        put(0xE6, 1 << ch)
        p.jump(0xCA, done)
        ym(0x28, ch)
        put(0x7D, 0xB7)
        p.jump(0xCA, done)
        for reg, addr in ((0x30, 0x1F60), (0x38, 0x1F64)):
            imm(reg+ch)
            store(0x4000)
            ld(addr+ch)
            store(0x4001)
        ym(0x28, 0xF0 | ch)
        p.label(done)
    ld(0x1F56)
    put(0xB7)
    p.jump(0x28, "no_noise", True)
    imm(0xE4)
    store(0x7F11)
    ld(0x1F56)
    p.jump(0xC3, "noise")
    p.label("no_noise")
    imm(0xFF)
    p.label("noise")
    store(0x7F11)
    # Assign two independent sample cursors. A zero bank resumes a hit,
    # one cancels it and larger values start a new ROM page. The silent
    # cursor points at a reserved zero byte in SRAM.
    for i in range(2):
        request_base = 0x1F51 + 8*i
        active_base = 0x1F71 + 2*i
        hi, lo = ((0x67, 0x6F), (0x57, 0x5F))[i]  # HL and DE
        ld(request_base)
        put(0xB7)
        p.jump(0xCA, f"resume{i}")
        put(0xFE, 1)
        p.jump(0xCA, f"off{i}")
        store(active_base)
        ld(request_base+2)
        store(active_base+1)
        ld(request_base+6)
        store(0x1F77+2*i)
        imm(255)
        store(0x1F78+2*i)
        ld(request_base+1)
        put(hi)
        imm(0)
        put(lo)
        p.jump(0xC3, f"next{i}")
        p.label(f"resume{i}")
        ld(request_base+3)
        put(0xB7)
        p.jump(0xCA, f"off{i}")
        put(hi)
        ld(request_base+4)
        put(lo)
        p.jump(0xC3, f"next{i}")
        p.label(f"off{i}")
        put(0x11 if i else 0x21, 0x70, 0x1F)
        imm(10)
        store(active_base+1)
        p.label(f"next{i}")
    put(0x7C, 0xB2, 0xFE, 0x1F)                # Both point at silence?
    p.jump(0xCA, "hit_end")
    # Leave the bank selector alone on single-page beats. That reduces
    # bus traffic (and keeps key-on writes visible in the bounded trace).
    ym(0x2B, 0x80)
    imm(0x2A)
    store(0x4000)
    ld(0x1F71)
    store(0x7000)
    put(0x7E, 0xB7)
    p.jump(0xC2, "primary")
    put(0x21, 0x70, 0x1F)                        # HL at rest
    ld(0x1F73)
    store(0x7000)
    p.jump(0xC3, "hit_static")
    p.label("primary")
    ld(0x1F73)
    store(0x7000)
    put(0x1A, 0xB7)
    p.jump(0xCA, "secondary_off")
    ld(0x1F73)
    put(0x47)
    ld(0x1F71)
    put(0xB8)
    p.jump(0xC2, "hit")
    p.jump(0xC3, "hit_static")
    p.label("secondary_off")
    put(0x11, 0x70, 0x1F)                        # DE at rest
    ld(0x1F71)
    store(0x7000)
    p.jump(0xC3, "hit_static")
    p.label("hit_end")
    imm(0)
    store(0x1F54)
    store(0x1F5C)
    ym(0x2A, 0x80)
    ym(0x2B, 0)
    p.jump(0xC3, "poll")

    # The DAC path runs independently of frame rate. C is the current
    # tag, DE holds (page, request serial), HL points inside the 32K ROM
    # aperture. Only a new cue or leaving playback breaks the 228 or 360 T-state
    # period. Both mailbox accesses charge one extra wait state.
    def delay(t):
        # A DJNZ delay costs 13*n+2 T-states including LD B,n. Pad with
        # LD B,0 and NOP. Neither affects A or the branch flags.
        for n in range(t//13, -1, -1):
            for b in range(4):
                rest = t - (13*n+2 if n else 0) - 7*b
                if rest >= 0 and rest % 4 == 0:
                    if n:
                        put(0x06, n, 0x10, 0xFE)
                    for _ in range(b):
                        put(0x06, 0)
                    put(*([0]* (rest//4)))
                    return
        raise ValueError(t)

    # Interleave two source samples on the channel-6 DAC. Each gain
    # page is centered at 64, so the sum fits an unsigned byte. A stopped
    # voice holds its zero terminator until the other voice also finishes.
    from patches import DRUM_T, GAINS
    for suffix in ("", "_static"):
        p.label("hit"+suffix)
        for i in range(2):
            if suffix:
                delay(26)
            else:
                ld(0x1F71+2*i)
                store(0x7000)
            put(0x1A if i else 0x7E, 0x4F, 0xB7)  # Read byte into C
            p.jump(0x28, f"rest{i}{suffix}", True)
            ld(0x1F77+2*i)                        # Fractional step
            p.jump(0xC3, f"phase{i}{suffix}")
            p.label(f"rest{i}{suffix}")
            delay(18)                             # Zero holds the terminator
            p.label(f"phase{i}{suffix}")
            put(0x47)
            ld(0x1F78+2*i)
            put(0x80)                             # ADD A,B
            store(0x1F78+2*i)
            p.jump(0x30, f"retain{i}{suffix}", True)
            put(0x13 if i else 0x23)              # Advance on phase wrap
            p.label(f"retain{i}{suffix}")           # 118 T (117 on hold)
            put(0x79)                             # Restore byte
            if i == 0:
                store(0x1F76)
            else:
                ld(0x1F76)
                put(0xB1)                            # OR C
                p.jump(0xCA, "hit_end")
            ld(0x1F72+2*i)
            put(0x47, 0x0A)                          # LD B,A / LD A,(BC)
            if i == 0:
                store(0x1F75)                        # 172 T
            else:
                put(0x47)
                ld(0x1F75)
                put(0x80)                            # ADD A,B
                store(0x4001)                        # 207 T
        ld(tag)
        put(0x47)
        ld(0x6000)
        put(0xB8)
        p.jump(0xC2, "hit_tag"+suffix)               # 45 T
        delay(DRUM_T-434)
        p.jump(0xC3, "hit"+suffix)
        # Scroll-only tags don't advance the score, but a playing DAC
        # must continue through both halves of a 30 Hz battle row.
        # Acknowledge here with both sample cursors and the bank intact.
        p.label("hit_tag"+suffix)
        put(0x47)                                    # LD B,A (new tag)
        ld(_Z80_SCORE)
        put(0xFE, 3)
        p.jump(0xC2, "hit_pause")
        put(0x78)                                    # LD A,B
        store(tag)
        store(0x6000)
        p.jump(0xC3, "hit"+suffix)
    p.label("hit_pause")
    for op, addr in ((0x7C, 0x1F54), (0x7D, 0x1F55), (0x7A, 0x1F5C), (0x7B, 0x1F5D)):
        put(op)
        store(addr)
    p.jump(0xC3, "poll")

    def load_position(addr):
        ld(addr)
        put(0x57)                                 # LD D,A
        store(0x7000)                             # page selector, low byte
        ld(addr + 1)
        put(0x67)
        ld(addr + 2)
        put(0x6F)

    p.label("dac_init")
    put(0x79)
    store(tag)
    store(0x6000)
    for ch in range(3):
        ym(0x28, ch)
    for ch in (0x9F, 0xFF):
        imm(ch)
        store(0x7F11)
    ym(0x2B, 0x80)
    imm(0x2A)
    store(0x4000)
    p.label("dac_new")
    ld(command+9)
    put(0xB7)
    p.jump(0xCA, "dac_exit")
    ld(command+8)
    put(0x5F)                                     # LD E,A
    for i in range(3, 8):
        ld(command+i)
        store(active+i)
    load_position(command)

    # Bank B always carries the two full menu songs and the attract reel.
    # Dispatch once per cue. There is no per-sample rate test.
    put(0x7A, 0xFE, 160)                         # LD A,D / CP first B page
    put(0x38, 3)                                # JR C over the long-cue jump
    p.jump(0xC3, "sample_long")
    p.jump(0xC3, "sample")

    p.label("dac_exit")
    ym(0x2A, 0x80)
    ym(0x2B, 0)
    imm(15)
    store(effect)
    imm(0)
    store(sub)
    p.jump(0xC3, "poll")

    from pcm import CUE_SLOW_T, SAMPLE_T
    for suffix, extra in (("", 0), ("_long", CUE_SLOW_T - SAMPLE_T)):
        p.label("sample" + suffix)
        put(0x7E)                                     # LD A,(HL)     7
        store(0x4001)                                 # DAC data     13
        put(0x23, 0x7D, 0xB7)                        # INC HL, low byte test 14
        p.jump(0xCA, "dac_boundary" + suffix)                  # 44 elapsed
        ld(0x6000)                                    # 14 including wait
        put(0xB9)                                     # CP C
        p.jump(0xC2, "dac_ack" + suffix)                       # 72 elapsed
        # A confirmation redraw can take several display ticks. Pick up a
        # committed cue immediately, without waiting for the next frame tag.
        ld(command+8)
        put(0xBB)                               # CP E
        p.jump(0xC2, "dac_new")
        delay(119 + extra)
        p.jump(0xC3, "sample" + suffix)

        p.label("dac_ack" + suffix)
        # Leave a field request pending. After muting the DAC, poll will
        # process this same tag as the HuC6280's first accompaniment row.
        put(0x4F)                                     # LD C,A
        ld(mode)
        put(0xFE, 6)
        put(0x30, 3)                            # JR NC over the field exit
        p.jump(0xC3, "dac_exit")
        # The PSG handles menu clicks. Consume their sequence numbers so
        # the first normal request cannot replay the last one as a field FX.
        ld(request)
        store(serial)
        put(0x79)                                     # LD A,C
        store(tag)
        store(0x6000)
        ld(command+8)
        put(0xBB)                                     # CP E
        p.jump(0xC2, "dac_new")                       # 192 elapsed
        delay(26 + extra)
        p.jump(0xC3, "sample" + suffix)

        p.label("dac_boundary" + suffix)
        put(0x7C, 0xB7)
        p.jump(0xC2, "dac_nomap" + suffix)                     # 62 elapsed
        put(0x26, 0x80, 0x14, 0x7A)                  # LD H,$80 / INC D / LD A,D
        store(0x7000)
        p.jump(0xC3, "dac_endcheck" + suffix)
        p.label("dac_nomap" + suffix)
        delay(38)
        p.label("dac_endcheck" + suffix)                       # 100 elapsed
        ld(active+6)
        put(0xBA)
        p.jump(0xC2, "dac_otherbank" + suffix)                 # 127 elapsed
        ld(active+7)
        put(0xBC)
        p.jump(0xC2, "dac_notend" + suffix)                    # 154 elapsed
        load_position(active+3)                       # 64
        delay(extra)
        p.jump(0xC3, "sample" + suffix)
        p.label("dac_otherbank" + suffix)
        delay(27)
        p.label("dac_notend" + suffix)
        delay(64 + extra)
        p.jump(0xC3, "sample" + suffix)

    p.label("story")
    put(0x47)                                    # LD B,A
    ld(active_score)
    put(0xB8)
    p.jump(0xCA, "story_row")
    put(0x78)                                    # LD A,B
    store(active_score)
    put(0xFE, 2)
    imm(0)
    p.jump(0x38, "first_row", True)
    if score_pages:
        put(0x78, 0xFE, 4)                       # LD A,B / CP 4
        imm(0)
        p.jump(0x28, "first_row", True)
    imm(_FAREWELL)
    p.label("first_row")
    store(position)
    imm(0)
    store(sub)
    for ch in range(3):
        ym(0x28, ch)
        ym(0x30+ch, (2, 3, 1)[ch])
        ym(0x38+ch, 1)
    imm(0)
    store(0x1F54)
    store(0x1F5C)
    ym(0x2A, 0x80)
    ym(0x2B, 0)
    for value in (0x9F, 0xFF):
        imm(value)
        store(0x7F11)
    p.label("story_row")
    imm(15)
    store(effect)
    ld(position)
    put(0x6F)                                    # LD L,A
    if score_pages:
        ld(active_score)
        put(0xFE, 4)
        p.jump(0xCA, "stone")
    for ch in range(2):
        base = 19 + 5*ch
        ym(0xA4+ch, page=base)
        ym(0xA0+ch, page=base+1)
        ym(0x48+ch, page=base+3)
        ym(0x40+ch, page=base+4)
        ym(0x28, page=base+2)
    put(0x7D, 0xFE, _FAREWELL)
    p.jump(0x38, "dawn", True)
    ld(sub)
    put(0x3C)
    store(sub)
    put(0xE6, 1)
    p.jump(0xC2, "poll")
    put(0x7D, 0x3C)
    p.jump(0x20, "story_store", True)
    imm(_FAREWELL)
    p.jump(0xC3, "story_store")
    p.label("dawn")
    put(0xFE, _DAWN_END)
    p.jump(0x30, "story_done", True)
    put(0x3C)
    p.label("story_store")
    store(position)
    p.label("story_done")
    p.jump(0xC3, "poll")

    pages = {i: bytearray() for i in (*range(8, 14), 16, 17, 18)}
    if score_pages:
        pages.update({i: score_pages[i] for i in (14, 15, 29, 30)})
        p.label("stone")
        # A nearly pure sine with per-tag key level and pitch control.
        ym(0xA4, page=14)
        ym(0xA0, page=15)
        ym(0x48, page=30)
        ym(0x40, 56)
        ym(0x28, page=29)
        put(0x7D, 0xFE, _STONE_END)
        p.jump(0x30, "story_done", True)
        put(0x3C)
        p.jump(0xC3, "story_store")
    for index in range(256):
        hi, lo = _fm_pitch(min(110, index / 2))
        pages[8].append(hi)
        pages[9].append(lo)
        for page, gain in enumerate(GAINS, 10):
            sample = round((index-128)*gain) if index else 0
            pages[page].append(64+max(-63, min(63, sample)))
    for pitch, vol in _effects():
        period = _period(pitch)
        pages[16].append(0x80 | (period & 15))
        pages[17].append(period >> 4)
        pages[18].append(0x98 if vol > 16 else (0x9B if vol else 0x9F))
    return p.finish(pages | _key_tables())
