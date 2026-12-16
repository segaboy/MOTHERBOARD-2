"""Build the offline reference readers with Clang or GCC on PATH."""
import argparse
import os
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parent
src = root / 'LakeSnes' / 'snes'
parser = argparse.ArgumentParser()
parser.add_argument('--cc', default=os.environ.get('CC', 'clang'))
parser.add_argument('--only', choices=['ref','trace'])
args = parser.parse_args()
for name in ('ref', 'trace'):
    if args.only and args.only != name:
        continue
    options = ['-std=c11', '-O3', '-I'+str(src)]
    files = sorted(src.glob('*.c'))
    if name == 'trace':
        options.append('-DREF_TRACE')
        files.remove(src/'ppu.c')
        files.append(root/'trace_ppu.c')
    exe = root / (name + ('.exe' if os.name == 'nt' else ''))
    subprocess.run([args.cc, *options, root/'ref.c', *files, '-o', exe, '-lm'], check=True)
    print('Built', exe)
