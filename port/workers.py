"""Guest programs for the Phase Distorter dual-donor board.

Field sequencers advance once per distinct video tag, including wrap to zero.
The opening Z80 driver sends one sample to YM2612 register $2A every 228 T
states, independently of field or cutscene frame rate. The tables below
contain "Bike Rack Boogie", a short battle loop, two story cues and UI effects.
The first Sound Stone recording is decoded from the supplied cartridge.
The register encodings follow BootHush's model of each chip.
"""
import struct


# Each measure is a bass root, three upper voicing notes and eight lead notes.
# 0 is a rest. One sixteenth lasts four 30 Hz frame tags.
_BARS = (
    (41, (57, 60, 64), (69, 0, 72, 74, 76, 0, 74, 72)),   # Fmaj7
    (40, (55, 61, 64), (73, 76, 79, 0, 0, 76, 73, 69)),   # A7/E
    (38, (53, 60, 64), (65, 0, 69, 72, 76, 74, 0, 72)),   # Dm9
    (36, (53, 58, 64), (70, 0, 67, 0, 70, 72, 74, 76)),   # C7
    (34, (53, 57, 62), (77, 0, 74, 72, 69, 0, 65, 0)),    # Bbmaj7
    (33, (55, 61, 64), (67, 69, 73, 76, 79, 0, 76, 73)),   # A7
    (38, (53, 57, 60), (74, 0, 72, 69, 65, 0, 64, 65)),   # Dm7
    (31, (53, 59, 64), (67, 71, 74, 76, 0, 74, 71, 67)),   # G13
    (43, (53, 58, 62), (70, 0, 74, 77, 81, 0, 77, 74)),   # Gm7
    (36, (52, 58, 62), (76, 0, 79, 0, 76, 74, 70, 67)),   # C9
    (41, (57, 60, 64), (69, 0, 72, 74, 76, 0, 79, 81)),   # Fmaj7
    (36, (52, 58, 62), (79, 76, 74, 70, 67, 0, 64, 67)),  # C9
    (38, (53, 56, 60), (74, 0, 77, 80, 81, 0, 74, 72)),   # Battle
    (34, (53, 56, 62), (70, 74, 77, 80, 0, 77, 74, 68)),
    (31, (53, 58, 62), (67, 70, 74, 77, 79, 0, 77, 74)),
    (33, (55, 58, 61), (73, 76, 79, 82, 81, 79, 76, 73)),
)


def _pattern():
    """Emit one row per step. The last 64 rows are the combat loop."""
    for i, (root, chord, tune) in enumerate(_BARS):
        fight = i >= 12
        following = _BARS[{11: 0, 15: 12}.get(i, i + 1)][0]
        fifth = 45 if i == 1 else root + 7
        bass = (root, 0, 0, root+12, 0, 0, fifth, 0,
                root, 0, root+12, 0, 0, fifth, 0, following-1)
        if fight:
            bass = (root, 0, root, root+12, fifth, 0, root+12, 0,
                    root, 0, root+12, root, 0, fifth, root, following-1)
        for n in range(16):
            # Anticipate every other downbeat and leave space for the response.
            lead = tune[n // 2] if (n % 2 == 0) else 0
            if n % 8 == 6 and i % 2 == 0:
                lead = 0
            if n % 8 == 5 and i % 2 == 0:
                lead = tune[(n + 1) // 2]
            kick = n in ((0, 3, 6, 8, 10, 15) if fight else (0, 6, 8, 14))
            snare = n in (4, 12) or (i % 4 == 3 and n in (13, 15))
            hat = n % 2 == 0 or (fight and n % 4 == 3)
            stab = (11, 8, 6, 10, 7, 5, 4, 3, 9, 6, 10, 7, 5, 4, 3, 2)[n]
            arp = chord[(n // 2 + i) % 3] + 12
            yield bass[n], lead, kick, snare, hat, chord, stab, arp, n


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
        v6 = (0x104, 0x10c, 0xfc, 0x102, 0x101)
        breaths = ((0, 48, 5), (48, 48, 9))
    elif index == 2:
        off, expect_dst, tempo_at = 0x2cf8ba, 0x4cc0, 24
        v0 = (0x2e, 0x3b, 0x29, 0, 0x1b)
        v6 = (0x108, 0x113, 0x101, 0x106, 0xfb)
        breaths = ((0, 48, 5), (48, 48, 9))
    elif index == 3:
        off, expect_dst, tempo_at = 0x2cf9e6, 0x4ea0, 24
        v0 = (0x2c, 0x35, 0x27, 0, 0x1b)
        v6 = (0x104, 0x10b, 0xfd, 0x102, 0xf7)
        breaths = ((0, 48, 5), (48, 48, 9))
    elif index == 4:
        off, expect_dst, tempo_at = 0x2cfb0a, 0x5080, 24
        v0 = (0x2e, 0x38, 0x27, 0, 0x1b)
        v6 = (0x116, 0x11e, 0x10d, 0x114, 0x109)
        breaths = ((0, 48, 5), (48, 48, 9))
    elif index == 5:
        off, expect_dst, tempo_at = 0x2cfc41, 0x5260, 24
        v0 = (0x2e, 0x3a, 0x27, 0, 0x1b)
        v6 = (0xe6, 0xf0, 0xdd, 0xe4, 0xd9)
        breaths = ((0, 48, 5), (48, 48, 9))
    elif index == 6:
        off, expect_dst, tempo_at = 0x2cfd4a, 0x5440, 24
        v0 = (0x2e, 0x3a, 0x27, 0, 0x1b)
        v6 = (0x124, 0x12e, 0x11b, 0x122, 0x117)
        breaths = ((0, 48, 5), (48, 48, 9))
    elif index == 7:
        off, expect_dst, tempo_at = 0x2cfe94, 0x5620, 22
        v0 = (0x2c, 0x32, 0x27, 0, 0x1b)
        v6 = (0xe1, 0xe5, 0xd8, 0xdf, 0xd4)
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

    lead = voice(v0[0], v0[1], v0[2], v0[3], song[v0[4]])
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
    put(0xAD, 0, 0xE9, 0xC5, 0x26)                # LDA $E900 / CMP ack
    p.jump(0xF0, "poll", True)
    put(0x85, tag)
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
    put(0xA2, 15)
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
    put(0xA5, sub, 0xAA, 0x18, 0x69, 1, 0x29, 3, 0x85, sub, 0x8A)
    p.jump(0xF0, "play", True)
    p.jump(0x4C, "poll")
    p.label("play")
    put(0xA6, step, 0xA5, mode, 0xC9, 4)
    p.jump(0xD0, "field", True)
    put(0xE0, 192)
    p.jump(0xB0, "selected", True)
    put(0xA2, 192)
    p.jump(0x4C, "selected")
    p.label("field")
    put(0xE0, 192)
    p.jump(0x90, "selected", True)
    put(0xA2, 0)
    p.label("selected")
    for ch in range(5):
        voice(ch, 8 + ch * 3)
    put(0xE8, 0x86, step)
    p.jump(0x4C, "poll")

    p.label("story")
    put(0xC5, active_score)
    p.jump(0xF0, "story_row", True)
    put(0x85, active_score, 0xC9, 2, 0xA2, 0)   # CMP #2 / LDX #0
    p.jump(0x90, "first_row", True)
    if score_pages:
        put(0xC9, 4)
        p.jump(0xF0, "first_row", True)
    put(0xA2, _FAREWELL)
    p.label("first_row")
    put(0x86, position, 0xA9, 0, 0x85, sub)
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

    pages = {i: bytearray() for i in range(8, 26)}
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

    rows = list(_pattern())
    for i, (_, _, _, _, _, chord, level, arp, n) in enumerate(rows):
        for ch, pitch in enumerate(chord):
            note(ch, pitch, level)
        note(3, arp, (2, 5, 9, 4)[n % 4])
        anchor, length = (0, 192) if i < 192 else (192, 64)
        echo = rows[anchor + (i - anchor - 3) % length][1]
        note(4, echo, 7)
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
    return p.finish(pages | _pad_tables())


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
    # Bass, electric keys and a short pitch-dropping kick. Operator levels
    # and multipliers use the model's modulator and carrier slots.
    for ch, (mod, mod_tl, car_tl) in enumerate(((2, 16, 4), (3, 18, 7), (1, 32, 5))):
        for reg, val in ((0x30, mod), (0x38, 1), (0x40, mod_tl), (0x48, car_tl)):
            ym(reg + ch, val)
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
    put(0x47, 0x3C, 0xE6, 3)
    store(sub)
    put(0x78, 0xB7)                              # LD A,B / OR A
    p.jump(0xCA, "play")
    put(0xFE, 1)
    p.jump(0xC2, "poll")
    # Taper noise and kick after one frame.
    imm(0xFF)
    store(0x7F11)
    hi, lo = _fm_pitch(32)
    ym(0xA6, hi)
    ym(0xA2, lo)
    ym(0x28, 2)
    p.jump(0xC3, "poll")
    p.label("play")
    ld(step)
    put(0x6F)
    ld(state)
    put(0xFE, 4)
    p.jump(0xC2, "field")
    put(0x7D, 0xFE, 192)
    p.jump(0x30, "selected", True)              # JR NC
    put(0x2E, 192)
    p.jump(0xC3, "selected")
    p.label("field")
    put(0x7D, 0xFE, 192)
    p.jump(0x38, "selected", True)              # JR C
    put(0x2E, 0)
    p.label("selected")
    for ch in range(2):
        base = 5 + 3 * ch
        ym(0x28, ch)
        ym(0xA4 + ch, page=base)
        ym(0xA0 + ch, page=base + 1)
        ym(0x28, page=base + 2)
    hi, lo = _fm_pitch(43)
    ym(0xA6, hi)
    ym(0xA2, lo)
    ym(0x28, page=11)
    sn(12)
    sn(13)
    put(0x7D, 0x3C)
    store(step)
    p.jump(0xC3, "poll")

    # The DAC path runs independently of frame rate. C is the current
    # tag, DE holds (page, request serial), HL points inside the 32K ROM
    # aperture. Only a new cue or leaving playback breaks the 228 T-state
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

    p.label("sample")
    put(0x7E)                                     # LD A,(HL)     7
    store(0x4001)                                 # DAC data     13
    put(0x23, 0x7D, 0xB7)                        # INC HL, low byte test 14
    p.jump(0xCA, "dac_boundary")                  # 44 elapsed
    ld(0x6000)                                    # 14 including wait
    put(0xB9)                                     # CP C
    p.jump(0xC2, "dac_ack")                       # 72 elapsed
    delay(146)
    p.jump(0xC3, "sample")

    p.label("dac_ack")
    put(0x4F)
    store(tag)
    store(0x6000)
    ld(mode)
    put(0xFE, 6)
    p.jump(0x38, "dac_exit", True)
    ld(command+8)
    put(0xBB)                                     # CP E
    p.jump(0xC2, "dac_new")                       # 157 elapsed
    delay(61)
    p.jump(0xC3, "sample")

    p.label("dac_exit")
    ym(0x2A, 0x80)
    ym(0x2B, 0)
    imm(15)
    store(effect)
    imm(0)
    store(sub)
    p.jump(0xC3, "poll")

    p.label("dac_boundary")
    put(0x7C, 0xB7)
    p.jump(0xC2, "dac_nomap")                     # 62 elapsed
    put(0x26, 0x80, 0x14, 0x7A)                  # LD H,$80 / INC D / LD A,D
    store(0x7000)
    p.jump(0xC3, "dac_endcheck")
    p.label("dac_nomap")
    delay(38)
    p.label("dac_endcheck")                       # 100 elapsed
    ld(active+6)
    put(0xBA)
    p.jump(0xC2, "dac_otherbank")                 # 127 elapsed
    ld(active+7)
    put(0xBC)
    p.jump(0xC2, "dac_notend")                    # 154 elapsed
    load_position(active+3)                       # 64
    p.jump(0xC3, "sample")
    p.label("dac_otherbank")
    delay(27)
    p.label("dac_notend")
    delay(64)
    p.jump(0xC3, "sample")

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

    pages = {i: bytearray() for i in (*range(5, 14), 16, 17, 18)}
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
    for bass, lead, kick, snare, hat, *_ in _pattern():
        for ch, pitch in enumerate((bass, lead)):
            base = 5 + ch * 3
            hi, lo = _fm_pitch(pitch)
            pages[base].append(hi)
            pages[base+1].append(lo)
            pages[base+2].append(ch | (0xF0 if pitch else 0))
        pages[11].append(0xF2 if kick else 2)
        pages[12].append(0xE6 if snare else 0xE4)
        pages[13].append(0xF5 if snare else (0xFA if hat else 0xFF))
    for pitch, vol in _effects():
        period = _period(pitch)
        pages[16].append(0x80 | (period & 15))
        pages[17].append(period >> 4)
        pages[18].append(0x98 if vol > 16 else (0x9B if vol else 0x9F))
    return p.finish(pages | _key_tables())
