"""Import US cartridge BRR samples and their instrument settings at build time."""
from dataclasses import dataclass
from struct import unpack_from

import numpy as np

from score import _payload, _word


@dataclass(frozen=True)
class Instrument:
    pcm: np.ndarray
    loop: int | None
    tune: float
    adsr1: int
    adsr2: int
    gain: int
    srcn: int


def _decode(ram, start, repeat):
    """Decode a single pass, retaining the sample index of a loop block."""
    pcm = []
    prev = older = 0
    for block in range(start, len(ram)-8, 9):
        flags = ram[block]
        scale, filt = flags >> 4, (flags >> 2) & 3
        for pair in ram[block+1:block+9]:
            for value in (pair >> 4, pair & 15):
                if value >= 8:
                    value -= 16
                # The DSP uses signed 15-bit history and arithmetic shifts.
                x = (value << scale) >> 1 if scale <= 12 else (value >> 3) << 12
                if filt == 1:
                    x += prev + ((-prev) >> 4)
                elif filt == 2:
                    x += 2*prev + ((-3*prev) >> 5) - older + (older >> 4)
                elif filt == 3:
                    x += 2*prev + ((-13*prev) >> 6) - older + ((3*older) >> 4)
                x = max(-32768, min(32767, x))
                prev, older = ((x + 16384) & 32767) - 16384, prev
                pcm.append(prev)
        if flags & 1:
            loop = None
            if flags & 2 and start <= repeat <= block and (repeat-start) % 9 == 0:
                loop = (repeat-start)//9 * 16
            return np.asarray(pcm, dtype=np.float64) / 16384, loop
    raise ValueError('Unterminated BRR sample')


def instruments(rom, song_id, used):
    """Resolve the two song-specific instrument packs into private PCM.

    Unassigned entries and hardware noise voices have no BRR data. Return
    one silent block for them so they never alias instrument zero.
    """
    rom = _payload(rom)
    if not 1 <= song_id <= 191:
        raise ValueError('Invalid song ID')
    ram = bytearray(65536)
    pos = 0x4f70a + 3*(song_id-1)
    for pack in (1, *rom[pos:pos+2]):
        if pack == 255:
            continue
        addr = 0x4f947 + pack*3
        p = ((rom[addr]-0xc0) << 16) + _word(rom, addr+1)
        while size := _word(rom, p):
            dest = _word(rom, p+2)
            ram[dest:dest+size] = rom[p+4:p+4+size]
            p += 4 + size

    result = {}
    samples = {}
    for i in sorted(used):
        if not 0 <= i < 64:
            raise ValueError('Invalid instrument ID')
        srcn, a, b, gain, coarse, fine = unpack_from('6B', ram, 0x6e00 + 6*i)
        tune = coarse + fine/256
        start, repeat = unpack_from('<HH', ram, 0x6c00 + srcn*4)
        if srcn & 128 or not tune or not start:
            pcm, loop = np.zeros(16), None
        else:
            key = start, repeat
            if key not in samples:
                samples[key] = _decode(ram, start, repeat)
            pcm, loop = samples[key]
        result[i] = Instrument(pcm, loop, tune, a, b, gain, srcn)
    return result
