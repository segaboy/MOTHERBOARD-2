"""Render one song with the supplied US cartridge and the offline LakeSnes helper."""
import argparse
import ctypes as C
from hashlib import sha256
from pathlib import Path
import wave

RATE = 32000
SIZE = 0x300000
US_DIGEST = 'a8fe2226728002786d68c27ddddf0b90a894db52e4dfe268fdf72a68cae5f02e'


def render(library, path, song, seconds):
    if not 1 <= song <= 191 or not 1 <= seconds <= 600:
        raise ValueError('Expected song 1 to 191 and duration 1 to 600 seconds')
    with path.open('rb') as f:
        data = f.read(SIZE + 513)
    rom = data[-SIZE:]
    if len(data) not in (SIZE, SIZE + 512) or sha256(rom).hexdigest() != US_DIGEST:
        raise ValueError('Expected the verified US cartridge with an optional 512-byte header')
    # Pass the same verified bytes to the C core, without reopening the ROM.
    fn = C.CDLL(str(library.resolve())).render_music
    fn.argtypes = (C.c_char_p, C.c_int, C.c_int, C.c_int, C.POINTER(C.c_int16))
    fn.restype = C.c_int
    frames = seconds * RATE
    pcm = (C.c_int16 * (frames * 2))()
    if fn(rom, len(rom), song, frames, pcm) != frames:
        raise ValueError('Could not render the complete song excerpt')
    return pcm


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('rom', type=Path)
    p.add_argument('song', type=lambda s: int(s, 0), help='song ID 1 to 191, decimal or 0x-prefixed')
    p.add_argument('wav', type=Path, help='new private WAV file outside Git')
    p.add_argument('seconds', type=int, help='duration in whole seconds, 1 to 600')
    p.add_argument('--library', type=Path, required=True, help='helper built with --only music')
    args = p.parse_args()
    out = args.wav.resolve()
    if out.suffix.lower() != '.wav' or args.wav.is_symlink() or out.exists():
        p.error('Supply a fresh .wav path')
    if any((d / '.git').exists() for d in out.parents):
        p.error('Keep measurements outside Git')
    try:
        pcm = render(args.library, args.rom, args.song, args.seconds)
        with out.open('xb') as stream, wave.open(stream, 'wb') as wav:
            wav.setparams((2, 2, RATE, 0, 'NONE', 'NONE'))
            wav.writeframes(memoryview(pcm).cast('B'))
    except (OSError, AttributeError, ValueError, wave.Error) as exc:
        p.error(str(exc))
    print(f'Wrote {args.seconds} s of song 0x{args.song:02x} to {out}')


if __name__ == '__main__':
    main()
