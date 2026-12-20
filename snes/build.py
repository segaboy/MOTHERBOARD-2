"""Build the offline readers and the piped LakeSnes runner with Clang or GCC."""
import argparse
import os
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--cc', default=os.environ.get('CC', 'clang'))
parser.add_argument('--only', choices=['ref', 'trace', 'live'])
parser.add_argument('--core', type=Path, default=root / 'LakeSnes',
                    help='pinned LakeSnes directory containing snes/')
parser.add_argument('--out', type=Path, default=root, help='directory for the executables')
args = parser.parse_args()
src = args.core.resolve() / 'snes'
if not (src / 'snes.h').is_file():
    parser.error(f'No LakeSnes core at {src}. Run tools/prepare.py or specify --core.')
args.out.mkdir(parents=True, exist_ok=True)
for name in ('ref', 'trace', 'live'):
    if args.only and args.only != name:
        continue
    options = ['-std=c11', '-O3', '-I'+str(src)]
    files = sorted(src.glob('*.c'))
    if name == 'trace':
        options.append('-DREF_TRACE')
        files.remove(src/'ppu.c')
        files.append(root/'trace_ppu.c')
    exe = args.out / (name + ('.exe' if os.name == 'nt' else ''))
    driver = root / ('live.c' if name == 'live' else 'ref.c')
    subprocess.run([args.cc, *options, driver, *files, '-o', exe, '-lm'], check=True)
    print('Built', exe)
