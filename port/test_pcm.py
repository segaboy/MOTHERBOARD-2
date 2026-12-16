"""Check the assembled cartridge's actual Z80 → YM2612 stream in BootHush.

Usage: python -B test_pcm.py GAME NEW_EVIDENCE [BOOTHUSH_EXE]
A scheduled Start press during the APE card takes the quick title path.
No SNES reference, external asset or human interaction is needed.
"""
from pathlib import Path
import json
import subprocess
import sys


def check(game, output, exe):
    output.mkdir(parents=True,exist_ok=False)
    replay=output/'start.json'
    events=[dict(device_id='board.player_io',time_ns=t*1000000,pin='buttons',value=button)
            for t,button in ((6000,64),(6160,0))]
    replay.write_text(json.dumps({'events':events}),encoding='ascii')
    run=output/'run'
    command=[exe,'--machine','custom','--board',game/'Phase-Distorter.bhm',
             '--images',game/'images.json','--strict-full','--input',replay,
             '--overlay','genesis.work_ram_64k:49:02','--ticks','75000000',
             '--until-us','9600000','--timeout-ms','90000','--coalesce-polls',
             '--evidence',run,'--inspect-bank','genesis.z80_sram_8k:8128:10']
    result=subprocess.run(command,capture_output=True,timeout=120)
    (output/'result.json').write_bytes(result.stdout)
    assert result.returncode==0,(result.stdout[:300],result.stderr[:300])
    report=json.loads(result.stdout)
    assert report['status']=='guest_time_limit'
    registers=bytes.fromhex(report['inspections'][0]['bytes'])
    assert registers[9]==2,('expected quick title cue',registers.hex())
    assert report['devices']['bank_selector_writes']>=2
    assert report['audio']['mix']['clipped']==0
    assert report['audio']['stems']['genesis.fm_ym2612']['peak']>256
    assert report['audio']['stems']['genesis.psg_sn76489']['peak']==0
    assert report['audio']['stems']['pce.psg_huc6280']['peak']==0
    rom=(game/'m68000.bin').read_bytes()
    start=0x200000+(registers[0]<<15)+((registers[1]&127)<<8)+registers[2]
    previous=address=None
    used=0
    with (run/'trace.jsonl').open(encoding='utf-8') as fh:
        for line in fh:
            row=json.loads(line)
            if row['op']!='ym2612_write' or row['master']!='genesis.cpu_z80a':
                continue
            if row['address']==0x4000:
                address=row['value']
            elif row['address']==0x4001 and address==0x2a:
                cycle=round(row['time_ns']*3579545/1_000_000_000)
                if previous is not None:
                    assert cycle-previous==228,(used,cycle-previous)
                previous=cycle
                assert row['value']==rom[start+used],(used,row['value'],rom[start+used])
                used+=1
    assert used>=32768,used
    print(f'PASS - {used} consecutive DAC writes match ROM across a bank boundary at exactly 228 Z80 cycles per sample.')


if __name__=='__main__':
    folder=Path(sys.argv[1]).resolve()
    check(folder,Path(sys.argv[2]).resolve(),
          Path(sys.argv[3]).resolve() if len(sys.argv)>3 else folder/'boothush.exe')
