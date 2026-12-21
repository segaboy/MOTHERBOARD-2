"""Compare US song choices and FM pitches with a running board.

    python -B port/test_soundtrack.py GAME ROM NEW_EVIDENCE

All captures and synthetic save overlays stay in the private test directory.
"""
import json
from math import log2
from pathlib import Path
from struct import pack
import subprocess
import sys

from arrange import allocation
from score import decode
from test_finale import ENDING_HOME, seed_save
from test_sharks import taps, F, E, BACK, LEFT, RIGHT
from verify import controls, replay
from world import LANDINGS


def writes(trace):
    address = None
    with trace.open(encoding='utf-8') as fh:
        for line in fh:
            row = json.loads(line)
            if row['op'] != 'ym2612_write' or row['master'] != 'genesis.cpu_z80a':
                continue
            if row['address'] == 0x4000:
                address = row['value']
            elif row['address'] == 0x4001:
                yield row['time_ns'], address, row['value']


def compare(rom, sid, trace):
    events = decode(rom, sid, seconds=None).events
    bass = allocation(events).index(0)
    notes = [e for e in events if e.voice == bass and e.velocity and not e.drum]
    high = low = 0
    keys = []
    for ns, reg, data in writes(trace):
        if reg == 0xa4:
            high = data
        elif reg == 0xa0:
            low = data
        elif reg == 0x28 and data & 0xf0 and data & 7 == 0:
            hz = ((high & 7)*256 + low)*53267.04 / 2**(20 - (high >> 3))
            keys.append((ns*1e-9, 69 + 12*log2(hz / 440)))
    assert 20 <= len(keys) <= len(notes), (sid, len(keys))
    # Align the start of the board's first audible frame. Each later
    # attack must stay within one musical tag of its original interval.
    start = keys[0][0] - notes[0].start
    assert .11 < start < .20, (sid, start)
    timing = max(abs(t-start-e.start) for (t, _), e in zip(keys, notes))
    cents = max(abs(p-e.pitch)*100 for (_, p), e in zip(keys, notes))
    assert timing <= 1/30 and cents < 30, (sid, timing, cents)
    print(f'PASS - ${sid:02x}, {len(keys)} bass attacks within '
          f'{timing*1000:.1f} ms and {cents:.1f} cents.')


def battle_pitch(trace):
    """Measure both halves of the lead and the low answer in the first fill."""
    fm, wave, answer = [], [], []
    high = channel = low = period = 0
    for ns, reg, v in writes(trace):
        if ns >= 130_000_000:
            break
        if reg == 0xa5:
            high = v
        if reg == 0xa1:
            fm.append(((high & 7)*256 + v)*53267.04 / 2**(20 - (high >> 3)))
    with trace.open(encoding='utf-8') as stream:
        for row in map(json.loads, stream):
            ns = row['time_ns']
            if ns >= 5_100_000_000:
                break
            if row['op'] != 'wave_psg_write':
                continue
            addr, v = row['address'], row['value']
            if addr == 0xe800:
                channel = v
            elif channel == 3:
                if addr == 0xe802:
                    low = v
                elif addr == 0xe803:
                    period = low + (v << 8)
                elif addr == 0xe804 and v & 31:
                    if ns < 160_000_000:
                        wave.append(111860 / period)
                    elif ns > 4_940_000_000:
                        answer.append(111860 / period)
    # The two chips resolve the intermediate pitch at different precision.
    for line in (fm, wave):
        assert len(line) == 3 and 245 < line[0] < 250, line
        assert line[0] < line[1] < line[2] and 260 < line[2] < 263, line
    assert len(answer) == 3 and all(102 < f < 112 for f in answer), answer
    print(f'PASS - Runaway Dog lead {fm[0]:.1f} to {fm[-1]:.1f} Hz on FM, '
          f'{wave[0]:.1f} to {wave[-1]:.1f} Hz on PSG, low answer {answer[-1]:.1f} Hz.')


def battle_dac(name, trace):
    # A rest can span arbitrary time after the DAC is disabled. While
    # enabled, even the longest row update should take much less than the
    # 16.7 ms between video tags. A mean rate masks isolated stalled hits.
    active = False
    last = None
    gaps = []
    for ns, reg, data in writes(trace):
        if reg == 0x2b:
            active = bool(data & 0x80)
            if not active:
                last = None
        elif reg == 0x2a and active:
            if last is not None:
                gaps.append(ns-last)
            last = ns
    assert len(gaps) > 1000, (name, len(gaps))
    assert max(gaps) < 2_000_000, (name, max(gaps))
    print(f'PASS - {name}, longest active DAC gap {max(gaps)/1000:.1f} us.')


def check(game, rom, out):
    out.mkdir(parents=True, exist_ok=False)
    exe = game / ('boothush.exe' if sys.platform == 'win32' else 'boothush')

    def play(name, entry, ms, keys=(), save=None, menu=False):
        args = [exe, '--machine', 'custom', '--strict-full',
                '--board', game/'Phase-Distorter.bhm', '--images', game/'images.json',
                '--coalesce-polls', '--warp-idle', '--idle-labels', game/'dashboard.json',
                '--ticks', '900000000', '--timeout-ms', '110000',
                '--until-us', str(ms*1000), '--capture-seconds', str(ms//1000+1),
                '--evidence', out/name, '--inspect-bank', 'genesis.work_ram_64k:0:56',
                '--inspect-bank', 'genesis.z80_sram_8k:8128:10',
                '--overlay', f'genesis.work_ram_64k:48:{entry:02x}']
        if save:
            args += ['--overlay', 'pce.cd_work_ram_64k:0:'+save.hex()]
        if menu:
            args += ['--overlay', 'genesis.work_ram_64k:49:02']
        if keys:
            pad = out/(name+'.pad.json')
            replay(pad, controls(*keys))
            args += ['--input', pad]
        proc = subprocess.run(args, capture_output=True, timeout=135)
        (out/(name+'.json')).write_bytes(proc.stdout)
        assert proc.returncode == 0, (name, proc.stdout[:300], proc.stderr[:300])
        m = json.loads(proc.stdout)
        assert m['status'] == 'guest_time_limit' and not m.get('fault'), name
        if keys:
            assert m['input_accounting']['delivered'] == 2*len(keys), name
        audio = m['audio']
        assert audio['mix']['clipped'] == 0 and audio['mix']['rms'] > 100, name
        assert audio['stems']['genesis.fm_ym2612']['peak'] > 256, name
        if not menu:
            assert audio['stems']['pce.psg_huc6280']['peak'] > 256, name
        return [bytes.fromhex(i['bytes']) for i in m['inspections']]

    for name, entry, seconds, song, place in [
            ('onett', 0, 30, 0x2e, None), ('twoson', 7, 22, 0x80, None),
            ('threed', 30, 16, 0x2c, None), ('desert', 31, 16, 0x33, None),
            ('saturn', 0, 20, 0x30, 'Saturn Valley'), ('fourside', 0, 22, 0x2f, 'Fourside'),
            ('dog', 40, 14, 0x65, None), ('frank', 47, 14, 0x64, None),
            ('giygas', 174, 18, 0x69, None)]:
        save = None
        if place:
            save = pack('>16H', 0x5044, *LANDINGS[place], 6, 30, 10, 3, 0, 20,
                        0, list(LANDINGS).index(place), 0, 0, 0, 0, 0)
        ram, _ = play(name, entry, seconds*1000, save=save)
        assert (ram[4], ram[55]) == (4 if entry >= 40 else 1, song), (name, ram.hex())
        if name in ('onett', 'twoson'):
            compare(rom, song, out/name/'trace.jsonl')
        if name in ('dog', 'frank'):
            battle_dac(name, out/name/'trace.jsonl')
        if name == 'dog':
            battle_pitch(out/name/'trace.jsonl')
    print('PASS - six field mixes and three battles, FM and wavetable active, no clipping.')

    shark = [*taps(800, F, BACK), (2200, F)]
    frank = shark + [(3200, F), (4200, F), (5600, F), (6900, BACK), *taps(7600, E, F),
                     *taps(9100, F, BACK), *taps(10600, RIGHT, F), *taps(11700, LEFT, F)]
    weak = pack('>16H', 0x5044, 7569, 216, 6, 1, 10, 3, 925, 270, 6, 12, 0, 22, 0, 1, 1)
    loss = [(1550, F), (2500, F)]
    for name, entry, stop, keys, save, song in [
            ('win', 36, 2890, shark, None, 5), ('boss', 36, 12600, frank, None, 0xb8),
            ('lose', 6, 3150, loss, weak, 7), ('retry', 6, 3400, loss+[(3300, F, 80)], weak, 7)]:
        ram, _ = play(name, entry, stop, keys, save)
        assert (ram[4], ram[55]) == (5, song), (name, ram.hex())
    print('PASS - both victory cues and defeat through the outgoing retry fade.')

    home = bytes.fromhex(seed_save(7584, 360, story=ENDING_HOME, hp=184, location=5, fnflags=15))
    for name, stop, keys, song in [('welcome', 1570, [(700, F)], 0x5d),
                                   ('credits', 29000, [(700, F), (1700, BACK)], 0x5f)]:
        ram, _ = play(name, 35, stop, keys, home)
        assert (ram[4], ram[12], ram[55]) == (2, 83, song), (name, ram.hex())
    print('PASS - homecoming continues until the staff roll starts.')

    _, z80 = play('menu', 0, 9550, [(6020, E), (8500, E)], menu=True)
    assert z80[9] == 3, z80.hex()
    times = [round(ns*3579545/1e9) for ns, reg, _ in writes(out/'menu'/'trace.jsonl')
             if reg == 0x2a and ns >= 8_600_000_000]
    assert len(times) >= 2000 and all(b-a == 360 for a, b in zip(times, times[1:])), len(times)
    print(f'PASS - {len(times)} consecutive menu DAC writes at 360 Z80 cycles per sample.')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit('Use python -B port/test_soundtrack.py GAME ROM NEW_EVIDENCE')
    check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).read_bytes(), Path(sys.argv[3]).resolve())
