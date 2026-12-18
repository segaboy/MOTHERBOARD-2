"""Standard BootHush game CLI for MOTHERBOARD 2 (doctor, build, pack, verify, test, play).

Uses the shared BootHush Python SDK for machine validation and .bhc cartridge
packaging while keeping private ROM inputs, builds, saves and cartridges outside
Git. All builds mark private_media=true in cartridge.json because the compiled
cartridge contains assets imported from the user's US EarthBound ROM.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
from struct import unpack
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
CONSOLE = {
    'id': 'org.segaboy.phase-distorter',
    'name': 'Phase Distorter',
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def discover_boothush(exe_arg=None, sdk_arg=None, builds_arg=None):
    """Locate BootHush CLI, SDK folder (containing boothush.py) and external Builds dir."""
    parent = ROOT.parent
    workspace = parent.parent if parent.name == 'Projects' else parent
    exe_name = 'boothush.exe' if os.name == 'nt' else 'boothush'

    sdk_candidates = [
        sdk_arg,
        os.environ.get('BOOTHUSH_SDK'),
        ROOT / 'boothush' / 'sdk',
        workspace / 'boothush' / 'sdk',
        workspace / 'App' / 'sdk',
    ]
    sdk = None
    for cand in sdk_candidates:
        if not cand:
            continue
        p = Path(cand).resolve()
        if (p / 'boothush.py').is_file():
            sdk = p
            break
        if (p / 'sdk' / 'boothush.py').is_file():
            sdk = p / 'sdk'
            break

    exe_candidates = [
        exe_arg,
        os.environ.get('BOOTHUSH_EXE'),
        ROOT / 'native' / exe_name,
        workspace / 'boothush' / 'out' / 'bhc-win64' / exe_name,
        workspace / 'boothush' / 'out' / 'windows' / exe_name,
        workspace / 'boothush' / 'out' / 'linux' / exe_name,
        workspace / 'App' / 'bin' / exe_name,
    ]
    exe = None
    for cand in exe_candidates:
        if not cand:
            continue
        p = Path(cand).resolve()
        if p.is_file():
            exe = p
            break

    builds_candidates = [
        builds_arg,
        os.environ.get('BOOTHUSH_BUILDS'),
        workspace / 'Builds',
    ]
    builds = None
    for cand in builds_candidates:
        if not cand:
            continue
        p = Path(cand).resolve()
        if not any((anc / '.git').exists() for anc in (p, *p.parents)):
            builds = p
            break

    return exe, sdk, builds


def load_sdk(sdk: Path):
    if sdk is None or not (sdk / 'boothush.py').is_file():
        raise SystemExit('BootHush SDK not found. Pass --sdk or set BOOTHUSH_SDK.')
    if str(sdk) not in sys.path:
        sys.path.insert(0, str(sdk))
    from boothush import BootHush
    import project as bh_project
    return BootHush, bh_project


def load_metadata():
    game = json.loads((ROOT / 'game.json').read_text(encoding='utf-8'))
    lock = json.loads((ROOT / 'project.lock.json').read_text(encoding='utf-8'))
    return game, lock


def check_pins(bh, lock: dict):
    machine = ROOT / 'machine' / 'Phase-Distorter.bhm'
    base = ROOT / lock['board']['base']
    resolved_lock = ROOT / lock['board']['lock']
    m_sha = sha256_file(machine)
    if m_sha != lock['board']['machine_sha256']:
        raise SystemExit(f'machine_sha256 mismatch: expected {lock["board"]["machine_sha256"]}, got {m_sha}')
    cat = bh.catalog(base)
    if cat['lock_sha256'] != lock['board']['base_sha256']:
        raise SystemExit(f'base_sha256 mismatch: expected {lock["board"]["base_sha256"]}, got {cat["lock_sha256"]}')
    val_machine = bh.validate(machine)
    val_lock = bh.validate(resolved_lock)
    expected = lock['board']['lock_sha256']
    if val_machine['lock_sha256'] != expected or val_lock['lock_sha256'] != expected:
        raise SystemExit(f'board lock_sha256 mismatch: expected {expected}')
    return {
        'machine_sha256': m_sha,
        'base_sha256': cat['lock_sha256'],
        'lock_sha256': val_machine['lock_sha256'],
    }


def collect_extras(game_dir: Path) -> dict:
    extras = {
        'art/cover.png': ROOT / 'docs' / 'assets' / 'motherboard-2.png',
        'controls.json': ROOT / 'port' / 'controls.json',
        'licenses/LICENSE-Phase-Distorter.txt': ROOT / 'port' / 'LICENSE-Phase-Distorter.txt',
        'licenses/LakeSnes.txt': ROOT / 'licenses' / 'LakeSnes.txt',
    }
    dashboard = game_dir / 'dashboard.json'
    if dashboard.is_file():
        extras['game/assets/dashboard.json'] = dashboard
    for lic in ('LICENSE-moira.txt', 'LICENSE-agnes.txt', 'LICENSE-mame-i286.txt'):
        p = game_dir / lic
        if p.is_file():
            extras[f'licenses/{lic}'] = p
    return extras


def cmd_doctor(args):
    exe, sdk, builds = discover_boothush(args.boothush, args.sdk, args.builds)
    game, lock = load_metadata()
    BootHush, bh_project = load_sdk(sdk)
    proj = bh_project.check(ROOT)
    if exe is None:
        raise SystemExit('BootHush executable not found. Pass --boothush or set BOOTHUSH_EXE.')
    bh = BootHush(exe)
    pins = check_pins(bh, lock)
    lib_name = 'boothush_board.dll' if os.name == 'nt' else 'libboothush_board.so'
    lib = next((p for p in (
        Path(os.environ['BOOTHUSH_BOARD_LIBRARY']) if os.environ.get('BOOTHUSH_BOARD_LIBRARY') else None,
        exe.parent / lib_name,
        exe.parent.parent / 'lib' / lib_name,
    ) if p and p.is_file()), None)
    prefix = os.environ.get('CROSS_COMPILE', 'm68k-unknown-elf-')
    m68k_gcc = shutil.which(prefix + 'gcc')
    clang = shutil.which('clang')
    report = {
        'status': 'ok',
        'game_id': proj['game_id'],
        'title': proj['title'],
        'version': proj['version'],
        'minimum_boothush_revision': lock['minimum_boothush_revision'],
        'boothush_exe': str(exe),
        'boothush_sdk': str(sdk),
        'boothush_board_library': str(lib) if lib else None,
        'builds_root': str(builds) if builds else None,
        'm68k_gcc': m68k_gcc,
        'clang': clang,
        'pins': pins,
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    if lib is None:
        raise SystemExit(f'Missing {lib_name} beside {exe}; needed for .bhc verification.')


def cmd_pack(args):
    exe, sdk, builds = discover_boothush(args.boothush, args.sdk, args.builds)
    game, lock = load_metadata()
    BootHush, _ = load_sdk(sdk)
    if exe is None:
        raise SystemExit('BootHush executable not found. Pass --boothush or set BOOTHUSH_EXE.')
    bh = BootHush(exe)
    check_pins(bh, lock)

    game_dir = Path(args.game_dir).resolve()
    images = game_dir / 'images.json'
    if not images.is_file():
        raise SystemExit(f'Missing built images manifest: {images}')

    if args.output:
        dest = Path(args.output).resolve()
    else:
        if builds is None:
            raise SystemExit('Specify --output outside Git or set BOOTHUSH_BUILDS.')
        out_dir = builds / game['game_id'] / f'v{game["version"]}' / 'dist'
        out_dir.mkdir(parents=True, exist_ok=True)
        dest = out_dir / f'motherboard-2-{game["version"]}-{args.channel}.{args.build}.bhc'

    dest.parent.mkdir(parents=True, exist_ok=True)
    info = bh.pack_cartridge(
        dest,
        ROOT / 'machine' / 'Phase-Distorter.bhm',
        images,
        game_id=game['game_id'],
        title=game['title'],
        version=game['version'],
        build=args.build,
        channel=args.channel,
        console=CONSOLE,
        extras=collect_extras(game_dir),
        expected_lock_sha256=lock['board']['lock_sha256'],
        private_media=True,
    )
    report = {
        'status': 'ok',
        'cartridge': str(dest),
        'bytes': dest.stat().st_size,
        'sha256': info['sha256'],
        'lock_sha256': info['lock_sha256'],
        'private_media': info['manifest'].get('private_media'),
        'console': info['manifest'].get('console'),
        'members': len(info['manifest']['sha256']),
    }
    print(json.dumps(report, indent=2, sort_keys=True))


def cmd_build(args):
    exe, sdk, builds = discover_boothush(args.boothush, args.sdk, args.builds)
    game, _ = load_metadata()
    if exe is None or sdk is None:
        raise SystemExit('BootHush executable and SDK are required. Pass --boothush and --sdk.')
    if args.out_dir:
        base_out = Path(args.out_dir).resolve()
    else:
        if builds is None:
            raise SystemExit('Specify --out-dir outside Git or set BOOTHUSH_BUILDS.')
        base_out = builds / game['game_id'] / f'v{game["version"]}'
    if any((anc / '.git').exists() for anc in (base_out, *base_out.parents)):
        raise SystemExit('Build output directory must stay outside Git repositories.')

    game_dir = base_out / 'game'
    cmd = [
        sys.executable, '-B', str(ROOT / 'port' / 'build.py'),
        str(Path(args.rom).resolve()), str(game_dir),
        '--cache', str(Path(args.cache).resolve()),
        '--sdk', str(sdk.parent),
        '--exe', str(exe),
    ]
    if args.prefix:
        cmd.extend(['--prefix', args.prefix])
    subprocess.run(cmd, check=True)

    bhc_out = args.output or (base_out / 'dist' / f'motherboard-2-{game["version"]}-{args.channel}.{args.build}.bhc')
    pack_ns = argparse.Namespace(
        boothush=exe, sdk=sdk, builds=builds,
        game_dir=game_dir, output=bhc_out,
        build=args.build, channel=args.channel,
    )
    cmd_pack(pack_ns)


def cmd_verify(args):
    exe, sdk, _ = discover_boothush(args.boothush, args.sdk, args.builds)
    BootHush, _ = load_sdk(sdk)
    if exe is None:
        raise SystemExit('BootHush executable not found. Pass --boothush or set BOOTHUSH_EXE.')
    bh = BootHush(exe)
    info = bh.verify_cartridge(Path(args.cartridge).resolve())
    print(json.dumps(info, indent=2, sort_keys=True))


def cmd_test(args):
    exe, sdk, _ = discover_boothush(args.boothush, args.sdk, args.builds)
    _, lock = load_metadata()
    BootHush, _ = load_sdk(sdk)
    if exe is None:
        raise SystemExit('BootHush executable not found. Pass --boothush or set BOOTHUSH_EXE.')
    bh = BootHush(exe)
    cart_path = Path(args.cartridge).resolve()

    verified = bh.verify_cartridge(cart_path)
    assert verified['lock_sha256'] == lock['board']['lock_sha256'], 'unexpected board lock hash'
    assert verified['manifest'].get('private_media') is True, 'expected private_media=true'
    assert verified['manifest'].get('console') == CONSOLE, 'unexpected console identity'
    assert 'art/cover.png' in verified['manifest']['sha256'], 'missing cover art'
    assert 'controls.json' in verified['manifest']['sha256'], 'missing controls.json'

    work_ctx = tempfile.TemporaryDirectory(prefix='mb2-bhc-test-') if not args.evidence else None
    work = Path(args.evidence).resolve() if args.evidence else Path(work_ctx.name)
    work.mkdir(parents=True, exist_ok=True)
    try:
        ev_open = work / 'onett-boot'
        run_res = bh.run_cartridge(
            cart_path,
            ticks=100_000_000,
            timeout_ms=30000,
            until_us=450_000,
            strict_full=True,
            evidence=ev_open,
        )
        assert (ev_open / 'frame.ppm').stat().st_size > 1000, 'missing Onett frame.ppm from .bhc run'
        assert (ev_open / 'mix.wav').stat().st_size > 1000, 'missing mix.wav from .bhc run'

        # Also exercise Finale Mode 35 (Magicant) with an isolated save directly from the .bhc!
        ev_finale = work / 'finale-boot'
        save_path = work / 'Finale.bhs'
        with bh.open_cartridge(cart_path) as cart:
            dash = cart.root / 'game' / 'assets' / 'dashboard.json'
            cli = [
                str(exe), '--machine', 'custom',
                '--board', str(cart.board),
                '--images', str(cart.images),
                '--strict-full', '--coalesce-polls',
                '--ticks', '100000000', '--timeout-ms', '30000', '--until-us', '450000',
                '--battery', 'pce.cd_work_ram_64k:0:256',
                '--battery-file', str(save_path),
                '--overlay', 'genesis.work_ram_64k:48:23',
                '--evidence', str(ev_finale),
            ]
            if dash.is_file():
                cli.extend(['--dashboard-bmp', str(work / 'finale-panel.bmp'),
                            '--dashboard-labels', str(dash), '--scanlines', 'soft'])
            proc = subprocess.run(cli, capture_output=True, text=True, timeout=60)
            assert proc.returncode == 0, f'Finale .bhc run failed: {proc.stdout}\n{proc.stderr}'
        blob = save_path.read_bytes()
        assert blob.startswith(b'BHBAT01\n') and len(blob) > 256, f'expected 256B Finale .bhs, got {len(blob)}'
        raw = blob[-256:]
        fields = unpack('>16H', raw[:32])
        assert fields[0] == 0x5044 and fields[12] == 79 and fields[4] == 144, f'unexpected Finale state {fields[:13]}'
        assert (ev_finale / 'frame.ppm').stat().st_size > 1000, 'missing Finale frame.ppm'
        assert (work / 'finale-panel.bmp').stat().st_size > 1000, 'missing Finale dashboard-bmp'

        print(json.dumps({
            'status': 'ok',
            'cartridge': str(cart_path),
            'sha256': verified['sha256'],
            'lock_sha256': verified['lock_sha256'],
            'onett_stop': run_res.get('stop_reason') or run_res.get('status'),
            'finale_story': fields[12],
            'finale_hp': fields[4],
        }, indent=2, sort_keys=True))
    finally:
        if work_ctx is not None:
            work_ctx.cleanup()


def cmd_play(args):
    exe, sdk, _ = discover_boothush(args.boothush, args.sdk, args.builds)
    BootHush, _ = load_sdk(sdk)
    if exe is None:
        raise SystemExit('BootHush executable not found. Pass --boothush or set BOOTHUSH_EXE.')
    bh = BootHush(exe)
    report = bh.play_cartridge(Path(args.cartridge).resolve(), gamepad=args.gamepad)
    print(json.dumps(report, indent=2, sort_keys=True))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--boothush', type=Path, help='path to boothush executable')
    cli.add_argument('--sdk', type=Path, help='path to BootHush sdk/ directory')
    cli.add_argument('--builds', type=Path, help='path to external Builds/ directory')
    sub = cli.add_subparsers(dest='command', required=True)

    sub.add_parser('doctor', help='check tools, BootHush pins and board validation')

    p_build = sub.add_parser('build', help='compile game and pack a private .bhc cartridge')
    p_build.add_argument('--rom', type=Path, required=True, help='path to US EarthBound ROM')
    p_build.add_argument('--cache', type=Path, required=True, help='offline SNES measurement cache')
    p_build.add_argument('--out-dir', type=Path, help='external output directory (outside Git)')
    p_build.add_argument('--output', type=Path, help='explicit .bhc destination (outside Git)')
    p_build.add_argument('--build', type=int, default=1)
    p_build.add_argument('--channel', choices=('dev', 'release'), default='release')
    p_build.add_argument('--prefix', default=None)

    p_pack = sub.add_parser('pack', help='pack an already-built game/ directory into a .bhc')
    p_pack.add_argument('game_dir', type=Path)
    p_pack.add_argument('--output', type=Path, help='explicit .bhc destination (outside Git)')
    p_pack.add_argument('--build', type=int, default=1)
    p_pack.add_argument('--channel', choices=('dev', 'release'), default='release')

    p_verify = sub.add_parser('verify', help='verify a .bhc cartridge through guest reset')
    p_verify.add_argument('cartridge', type=Path)

    p_test = sub.add_parser('test', help='verify and headlessly test a .bhc cartridge')
    p_test.add_argument('cartridge', type=Path)
    p_test.add_argument('--evidence', type=Path, help='optional directory for test outputs')

    p_play = sub.add_parser('play', help='launch an interactive play window for a .bhc cartridge')
    p_play.add_argument('cartridge', type=Path)
    p_play.add_argument('--gamepad', action='store_true')

    args = cli.parse_args()
    {
        'doctor': cmd_doctor,
        'build': cmd_build,
        'pack': cmd_pack,
        'verify': cmd_verify,
        'test': cmd_test,
        'play': cmd_play,
    }[args.command](args)


if __name__ == '__main__':
    main()
