"""Check the live SNES stream against pinned offline boot and controller traces."""
import argparse
import hashlib
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from threading import Timer
from time import perf_counter

RGB_BYTES = 256 * 224 * 3
PCM_BYTES = 735 * 4
US_DIGEST = 'a8fe2226728002786d68c27ddddf0b90a894db52e4dfe268fdf72a68cae5f02e'
# Offline measurements from the same US payload and the pinned LakeSnes core.
# Hash each stream separately. A framing, stride or audio offset bug changes both.
TRACES = {
    (3600, 0, 1): ('1081cbdefdfa885eabaf2e9b214b18e4f51341a79ea4770735e119fac6448e88',
                   'afd95f22791552d293c082839ae351d966d947b9c4c3f5b9df24f7f6d73b15de'),
    (1800, 0, 1): ('9956b0ee177dace9e75ca03a7ea22daef4b573950162ad12e09a8335502ea1f5',
                   '3742c1b57eac229428a211c4eaf59ce081a1b1f3090557b5e7921a752553dc0e'),
    (1579, 907, 17): ('219aaa43da2517c97376a6322da5db7154e4f07b1bc85aa76c0b8260e3c64586',
                      '20709a1e6b525dbf985c54a5a0c222fc4b0cd84b2ebfbe608940fa6f39484da4'),
}


def compare(cmd, pad, stop, first, stride):
    rgb, pcm = hashlib.sha256(), hashlib.sha256()
    frames = range(first, stop, stride)
    started = perf_counter()
    with subprocess.Popen([*cmd, str(stop), pad, str(first), str(stride)],
                          stdout=subprocess.PIPE, stdin=subprocess.DEVNULL) as child:
        timer = Timer(120, child.kill)
        timer.start()
        try:
            for frame in frames:
                packet = child.stdout.read(RGB_BYTES + PCM_BYTES)
                if len(packet) != RGB_BYTES + PCM_BYTES:
                    raise AssertionError(f'Short stream at frame {frame}')
                rgb.update(memoryview(packet)[:RGB_BYTES])
                pcm.update(memoryview(packet)[RGB_BYTES:])
            if child.stdout.read(1) or child.wait(timeout=10):
                raise AssertionError('Unexpected trailing output or exit code')
        finally:
            timer.cancel()
            if child.poll() is None:
                child.kill()
    if (rgb.hexdigest(), pcm.hexdigest()) != TRACES[stop, first, stride]:
        raise AssertionError(f'Expected offline reference at {stop, first, stride}')
    print(f'{len(frames)} packets from {stop} cold-boot frames in '
          f'{perf_counter() - started:.3f}s, exact RGB and PCM', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('live', type=Path)
    parser.add_argument('rom', type=Path)
    parser.add_argument('work', type=Path, help='private scratch directory under Builds')
    args = parser.parse_args()
    data = args.rom.read_bytes()
    if len(data) not in (3145728, 3146240) or hashlib.sha256(data[-3145728:]).hexdigest() != US_DIGEST:
        parser.error('Supply the expected US cartridge')
    if any((d / '.git').exists() for d in [args.work.resolve(), *args.work.resolve().parents]):
        parser.error('Keep scratch space outside Git')
    cmd = [args.live.resolve(), args.rom]
    args.work.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.work) as tmp:
        pad = Path(tmp) / 'controller.csv'
        pad.write_text('600,8\n610,0\n1000,8\n1010,0\n1700,256\n1710,0\n', encoding='ascii')
        for stop, first, stride in TRACES:
            compare(cmd, '-' if stop == 3600 else pad, stop, first, stride)
        for bad in ('0,4096', '0,-1', '0,2\n0,3', '0,1junk', '0,2\n1,2\n0,0'):
            pad.write_text(bad, encoding='ascii')
            proc = subprocess.run([*cmd, '3', pad], capture_output=True, timeout=10)
            if proc.returncode != 1 or b'Invalid pad event' not in proc.stderr:
                raise AssertionError(f'Malformed controller input accepted: {bad}')
        for bad in (['0'], ['5', '-', '5'], ['2', '-', '0', '0'], ['2junk']):
            proc = subprocess.run([*cmd, *bad], capture_output=True, timeout=10)
            if proc.returncode != 1 or proc.stdout:
                raise AssertionError(f'Invalid run bounds accepted: {bad}')
    print('Invalid pad events and bounds rejected')


if __name__ == '__main__':
    main()
