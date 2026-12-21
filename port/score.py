"""Read US cartridge music sequences at build time.

Only the arrangement needs to know the original note and control stream.
The game gets FM and wavetable register tables, with no SPC700 at runtime.
"""
from dataclasses import dataclass, replace
from hashlib import sha256
from math import log2
from struct import unpack_from

from world import US_DIGEST

PITCH_BASE = 24.03


def playback_pitch(pitch, tune, steps):
    """Translate a steady written pitch when the source DSP rate wraps."""
    # Reproduce the driver's fixed-point interpolation before masking.
    # Rounding to a MIDI semitone first can cross the 14-bit boundary.
    key = round((pitch-PITCH_BASE)*256)
    note = key >> 8
    if not 1 <= note < 84 or not tune:
        return pitch
    key += max(0, note-52) + 2*min(0, note-19)
    octave, rem = divmod(key, 12*256)
    i, frac = divmod(rem, 256)
    step = steps[i] + ((steps[i+1]-steps[i])*frac >> 8)
    base = (step*2 << octave) >> 6
    rate = base*round(tune*256) >> 8
    if rate < 0x4000:
        return pitch
    # Zero is the guest's key-off sentinel. Use its lowest positive
    # pitch for subsonic rates. Each chip also limits its own period.
    hz = (rate & 0x3fff) * 32000 / (4096*15.95*tune)
    return max(.5, 69+12*log2(hz/440)) if hz else .5


@dataclass(frozen=True)
class Event:
    start: float
    end: float
    voice: int
    pitch: float
    velocity: float
    instrument: int
    drum: bool
    percussion: str = ""
    bend: tuple = ()
    vibrato: tuple = ()
    seconds_per_tick: float = 0.0
    # Absolute times and gains for a sustained note, excluding its attack.
    levels: tuple = ()


@dataclass(frozen=True)
class Song:
    events: tuple[Event, ...]
    loop_start: float
    loop_end: float


@dataclass(frozen=True)
class _Fade:
    """Driver controls use 8.8 fixed point and snap to the target at the end."""
    target: int
    first: int = 0
    length: int = 0
    source: int = 0

    def value(self, tick):
        elapsed = tick - self.first
        if elapsed >= self.length:
            return self.target << 8
        step = int(((self.target - self.source) << 8) / self.length)
        return (self.source << 8) + elapsed * step

    def to(self, tick, length, target):
        return _Fade(target, tick, length, self.value(tick) >> 8)


@dataclass
class _Voice:
    instrument: int = 0
    duration: int = 1
    expression: int = 0x7f
    volume: _Fade = _Fade(255)
    pan: _Fade = _Fade(10)
    transpose: int = 0
    detune: int = 0
    bend: tuple = ()
    vibrato: tuple = ()


def _payload(rom):
    if len(rom) == 0x300200:
        rom = rom[512:]
    if len(rom) != 0x300000 or sha256(rom).hexdigest() != US_DIGEST:
        raise ValueError('Music importer requires the US EarthBound cartridge')
    return rom


def _word(data, offset):
    return unpack_from('<H', data, offset)[0]


def battle_id(rom, group_id):
    """Index the song the US battle dispatch reads at record offset $37."""
    rom = _payload(rom)
    if not 0 <= group_id < 484:
        raise ValueError('Invalid encounter group')
    roster = unpack_from('<I', rom, 0x10c60d + 8*group_id)[0] - 0xc00000
    enemy = _word(rom, roster + 1)
    return rom[0x159589 + 94*enemy + 55]


def field_id(rom, x, y, flags=()):
    """Evaluate a world sector's ordered music conditions. Flag IDs are 1-based."""
    rom = _payload(rom)
    if not (0 <= x < 8192 and 0 <= y < 10240):
        raise ValueError('Outside the map')
    key = rom[0x1cd637 + (y // 128)*32 + x // 256]
    return _sector(rom, key, frozenset(flags))


def field_map(rom, flags=()):
    """Return 32 x 80 music IDs indexed like World.sector, one byte per sector."""
    rom = _payload(rom)
    active = frozenset(flags)
    keys = rom[0x1cd637:0x1cd637 + 32*80]
    songs = {k: _sector(rom, k, active) for k in set(keys)}
    return bytes(songs[k] for k in keys)


def _sector(rom, key, active):
    pos = 0xf0000 + (_word(rom, 0xf58ef + 2*key) & 0x7fff)
    while True:
        rule = _word(rom, pos)
        if not rule or ((rule & 0x7fff) in active) == bool(rule & 0x8000):
            return rom[pos+2]
        pos += 4


def _load(rom, song_id):
    if not 1 <= song_id <= 191:
        raise ValueError('Invalid song ID')
    pos = 0x4f70a + 3*(song_id - 1)
    start = _word(rom, 0x26298c + 2*(song_id - 1))
    ram = bytearray(65536)
    # Install the sound program's resident songs, then the song-specific
    # pack. Each upload consists of length, ARAM address and payload.
    for pack in (1, rom[pos + 2]):
        if pack == 255:
            continue
        p = 0x4f947 + 3*pack
        k = ((rom[p] - 0xc0) << 16) + _word(rom, p + 1)
        while length := _word(rom, k):
            addr = _word(rom, k + 2)
            ram[addr:addr+length] = rom[k+4:k+4+length]
            k += 4 + length
    if not _word(ram, start):
        raise ValueError(f'Song {song_id:#x} has no sequence in the selected pack')
    return ram, start


# Roles for the shared kit and pack-specific percussion. The BRR sample
# directories distinguish looping voices from one-shots. A one-shot can
# also be pitched, so keep unclassified instruments melodic. E.g., $1C
# in Fourside carries a tune while $1C in the early fight pack is noise.
_SHARED = {0x10: 'hat', 0x13: 'hat', 0x14: 'hat', 0x15: 'kick', 0x16: 'snare'}
_KITS = {
    0x18: {0x21: 'hat'},
    0x21: {0x1f: 'hat'},
    0x23: {0x1e: 'snare'},
    0x2a: {0x1e: 'kick', 0x1f: 'snare', 0x20: 'snare', 0x21: 'hat', 0x22: 'hat'},
    0x2f: {0x1f: 'hat'},
    0x38: {0x1d: 'hat'},
    0x3c: {0x1c: 'hat'},
    0x40: {0x1b: 'hat'},
    0x46: {0x1d: 'hat'},
    0x54: {0x1d: 'kick', 0x1e: 'snare', 0x1f: 'hat'},
    0x76: {0x1c: 'hat'},
    0x7a: {0x28: 'hat'},
    0x7c: {0x1c: 'snare', 0x1d: 'hat', 0x1e: 'kick'},
    0x8b: {0x1d: 'kick'},
}


def _signed(value):
    return value if value < 128 else value - 256


class _Reader:
    def __init__(self, rom, song_id):
        self.ram, self.start = _load(rom, song_id)
        # Argument counts for the US sound driver's E0..FE opcodes.
        self.argc = rom[0x260763:0x260782]
        pack = rom[0x4f70a + 3*(song_id - 1) + 1]
        if pack == 255 and rom[0x4f70a + 3*(song_id-1)] == 0x6c:
            # The staff roll replaces even the shared instrument slots.
            self.kit = {3: 'hat', 9: 'hat', 11: 'kick', 12: 'snare'}
        else:
            self.kit = _SHARED | _KITS.get(pack, {})
        self.voices = [_Voice() for _ in range(8)]
        self.percussion = 0
        self.transpose = 0
        self.tempos = {0: 0x20}
        self.notes = []
        self.levels = []
        self.controls = [{} for _ in self.voices]
        self.master = {0: (0, 0xc0)}

    def gain(self, master, accent, volume, pan):
        # The US driver at $0E61 keeps the high byte after every multiply.
        # Take a mono average of the two pan magnitudes from $0C99.
        v = (255 * master) >> 8
        v = (v * accent) >> 8
        v = (v * volume) >> 8
        v = (v * v) >> 8

        def side(position):
            index, frac = divmod(position, 256)
            a = self.ram[0xe73 + index]
            b = self.ram[0xe74 + index]
            return (v * (a + (((b-a)*frac) >> 8))) >> 8

        # A strong centered attack around DSP level 29 is full board level.
        return min(1.0, (side(pan) + side((20 << 8) - pan)) / 58)

    def voice(self, number, ptr, tick, limit):
        state = self.voices[number]
        mem = self.ram
        calls = []
        last = None
        previous_duration = 0
        budget = 32768
        while tick < limit:
            budget -= 1
            if not budget:
                raise ValueError('Unbounded voice sequence')
            op = mem[ptr]
            ptr += 1
            if op == 0:
                if not calls:
                    return tick
                start, resume, count = calls.pop()
                if count > 1:
                    calls.append((start, resume, count - 1))
                    ptr = start
                else:
                    ptr = resume
            elif op < 0x80:
                state.duration = op
                if mem[ptr] < 0x80:
                    state.expression = mem[ptr]
                    ptr += 1
            elif op < 0xe0:
                duration = state.duration
                # The original driver indexes the gate and accent curves
                # at $6F80 and $6F88. Allow two ticks of key-off for reuse.
                gate = mem[0x6f80 + (state.expression >> 4)]
                end = min(limit, tick + max(1, min(duration - 2, (duration * gate) >> 8)))
                # A one-tick note reaches the next command before the
                # driver's key-off handler. A rest then inherits its gate.
                if op == 0xc8 or (op == 0xc9 and previous_duration == 1):
                    if last is not None:
                        self.notes[last] = replace(self.notes[last], end=end)
                elif op == 0xc9:
                    last = None
                else:
                    percussion = op >= 0xca
                    if percussion:
                        state.instrument = self.percussion + op - 0xca
                    pitch = 0xa4 if percussion else op
                    # Use the same APU clock calibration as the Sound Stone
                    # worker. Keep the written pitch separate from its envelope.
                    pitch += PITCH_BASE - 0x80 + self.transpose + state.transpose + state.detune/256
                    velocity = mem[0x6f88 + (state.expression & 15)]
                    self.levels.append((velocity, state.volume, state.pan))
                    role = self.kit.get(state.instrument, 'snare' if percussion else '')
                    last = len(self.notes)
                    self.notes.append(Event(tick, end, number, pitch, 0.0,
                                            state.instrument, bool(role), role, state.bend, state.vibrato))
                previous_duration = duration
                tick += duration
            else:
                if op == 0xff:
                    raise ValueError('Unsupported sound command FF')
                arg = mem[ptr]
                ptr += self.argc[op - 0xe0]
                if op == 0xe0:
                    state.instrument = self.percussion + arg - 0xca if arg >= 0xca else arg
                elif op == 0xe1:
                    state.pan = _Fade(min(20, arg & 31))
                elif op == 0xe2:
                    state.pan = state.pan.to(tick, arg, min(20, mem[ptr-1] & 31))
                elif op == 0xe3:
                    state.vibrato = tuple(mem[ptr-3:ptr])
                elif op == 0xe4:
                    state.vibrato = ()
                elif op == 0xe5:
                    self.master[tick] = (0, arg)
                elif op == 0xe6:
                    self.master[tick] = (arg, mem[ptr-1])
                elif op == 0xe7 and arg:
                    self.tempos[tick] = arg
                elif op == 0xe8:
                    tempo = self.tempos[max(t for t in self.tempos if t <= tick)]
                    for step in range(1, arg + 1):
                        self.tempos[tick+step] = max(1, tempo + (mem[ptr-1] - tempo)*step/arg)
                elif op == 0xe9:
                    self.transpose = _signed(arg)
                elif op == 0xea:
                    state.transpose = _signed(arg)
                elif op == 0xed:
                    state.volume = _Fade(arg)
                elif op == 0xee:
                    state.volume = state.volume.to(tick, arg, mem[ptr-1])
                elif op == 0xef:
                    start = _word(mem, ptr - 3)
                    calls.append((start, ptr, mem[ptr-1] or 256))
                    ptr = start
                elif op in (0xf1, 0xf2):
                    state.bend = (arg, mem[ptr-2], _signed(mem[ptr-1]), op == 0xf2)
                elif op == 0xf3:
                    state.bend = ()
                elif op == 0xf4:
                    state.detune = arg
                elif op == 0xfa:
                    self.percussion = arg
                if op in (0xe1, 0xe2, 0xed, 0xee):
                    self.controls[number][tick] = (state.volume, state.pan)
        return tick

    def decode(self, seconds):
        ptr = self.start
        offsets = {}
        tick = loop = 0
        # The first channel terminator ends a phrase for the entire band.
        # Other channels can fall straight through into adjacent sequences.
        for _ in range(256):
            phrase = _word(self.ram, ptr)
            if not phrase:
                break
            if phrase < 256:
                target = _word(self.ram, ptr + 2)
                loop = offsets[target]
                break
            offsets[ptr] = tick
            ptr += 2
            end = tick + 65536
            for ch, track in enumerate(unpack_from('<8H', self.ram, phrase)):
                if track:
                    end = min(end, self.voice(ch, track, tick, end))
            if end == tick or end >= tick + 65536:
                raise ValueError('Invalid song phrase')
            tick = end
        else:
            raise ValueError('Unbounded song sequence')

        # A master fade can be issued by any voice. Apply it only once
        # all eight parts are known, using the same timeline as the tempo.
        clock = [0.0]
        master = _Fade(0xc0)
        gains = []
        for t in range(tick):
            if t in self.master:
                master = master.to(t, *self.master[t])
            gains.append(master.value(t) >> 8)
            if t in self.tempos:
                period = 256 / (500 * self.tempos[t])
            clock.append(clock[-1] + period)
        stop = clock[-1] if seconds is None else min(seconds, clock[-1])
        # A volume or pan command can arrive between ties, including
        # after a silent attack. The original envelope keeps running.
        notes = []
        for n, (accent, volume, pan) in zip(self.notes, self.levels):
            if n.start >= tick or clock[n.start] >= stop:
                continue
            controls = self.controls[n.voice]
            changes = []
            for t in range(n.start, min(n.end, tick)):
                if clock[t] >= stop:
                    break
                if t in controls:
                    volume, pan = controls[t]
                value = self.gain(gains[t], accent, volume.value(t) >> 8, pan.value(t))
                if not changes or changes[-1][1] != value:
                    changes.append((clock[t], value))
                if n.drum:
                    break
            notes.append(replace(n, start=clock[n.start], end=min(stop, clock[min(tick, n.end)]),
                                 velocity=changes[0][1], levels=tuple(changes[1:]),
                                 seconds_per_tick=clock[n.start+1]-clock[n.start]))
        notes.sort(key=lambda n: (n.start, n.voice))
        return Song(tuple(notes), clock[loop] if clock[loop] < stop else 0.0, stop)


def decode(rom, song_id, seconds=60):
    """Return one pass through a sequence in seconds, bounded by seconds."""
    return _Reader(_payload(rom), song_id).decode(seconds)
