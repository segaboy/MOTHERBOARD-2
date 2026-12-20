"""Build the offline readers and the piped LakeSnes runner with Clang or GCC."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--cc', default=os.environ.get('CC', 'clang'))
parser.add_argument('--only', choices=['ref', 'trace', 'live', 'music'])
parser.add_argument('--core', type=Path, default=root / 'LakeSnes',
                    help='pinned LakeSnes directory containing snes/')
parser.add_argument('--out', type=Path, default=root, help='directory for the native tools')
args = parser.parse_args()
src = args.core.resolve() / 'snes'
if not (src / 'snes.h').is_file():
    parser.error(f'No LakeSnes core at {src}. Run tools/prepare.py or specify --core.')
out = args.out.resolve()
if args.only == 'music' and any((d / '.git').exists() for d in (out, *out.parents)):
    parser.error('Build the optional music helper with --out in a private directory outside Git')
args.out.mkdir(parents=True, exist_ok=True)
for name in ([args.only] if args.only else ['ref', 'trace', 'live']):
    options = ['-std=c11', '-O3', '-I'+str(src)]
    files = sorted(src.glob('*.c'))
    if name == 'trace':
        options.append('-DREF_TRACE')
        files.remove(src/'ppu.c')
        files.append(root/'trace_ppu.c')
    suffix = '.exe' if os.name == 'nt' else ''
    if name == 'music':
        options += ['-shared', '-fPIC']
        suffix = {'win32': '.dll', 'darwin': '.dylib'}.get(sys.platform, '.so')
    output = args.out / (name + suffix)
    driver = root / ('ref.c' if name == 'trace' else name + '.c')
    subprocess.run([args.cc, *options, driver, *files, '-o', output, '-lm'], check=True)
    print('Built', output)
