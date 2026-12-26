"""Produce fresh guests. No proprietary asset is shipped in the source tree."""
import sys, os, shutil, subprocess, argparse, json
from pathlib import Path
from hashlib import sha256
import world, atlas, cast, battle, board, font, night, re, struct
here=Path(__file__).resolve().parent
def generate(rompath,stage):
    rom=world.World(Path(rompath).read_bytes()).rom
    flags=cast.DAY_FLAGS | {517}
    a,h=atlas.build(rom,flags | {49})
    (stage/'atlas.h').write_text(h)
    c=cast.export(rom,stage/'cast.h',flags)
    b=battle.export(rom,stage/'battle.h')
    import arrange
    arrange.export(rom,stage)
    import dialogue
    d=dialogue.export(rom,stage/'dialogue.h')
    n=night.export(rom,stage/'night.h')
    t=dialogue.export_night(rom,stage/'night_dialogue.h')
    import sprites, gallery, road, road_text, bike, paula, threed, saturn, fourside, dalaam, scaraba, lumine, finale, shops
    road.export(rom,stage)
    road_text.export(rom,stage)
    bike.export(rom,stage)
    gallery.export(rom,stage)
    paula.export(rom,stage)
    threed.export(rom,stage)
    saturn.export(rom,stage)
    fourside.export(rom,stage)
    dalaam.export(rom,stage)
    scaraba.export(rom,stage)
    lumine.export(rom,stage)
    finale.export(rom,stage)
    shops.export(rom,stage)
    sprites.field(rom,stage,c,n,flags,night.FIRST_FLAGS)
    dark,h2=atlas.build(rom,night.FIRST_FLAGS | {49})
    pal=int(re.search(r'ATLAS_PALETTES_OFF (0x[0-9a-f]+)',h2)[1],16)
    assert dark[:pal]==a[:pal]
    zones=rom[0x101880:0x101880+40960:2]
    growth=struct.unpack_from('<20I',rom,0x158f49+4)
    (stage/'growth.h').write_text('static const uint32_t xp_table[20]={'+','.join(map(str,growth))+'};\n')
    print('World, cast, text, battle, night cast and script bytes:',len(a),len(c),len(d),len(b),len(n),len(t))
    assert len(a)<=0x1a0000 and len(c)<=0x24000 and len(d)<=0x1c000 and len(b)<=0xa0000
    assert len(n)<=0x10000 and len(t)<=0x10000
    (stage/'battle.bin').write_bytes(b)
    (stage/'field.bin').write_bytes(a.ljust(0x1a0000,b'\0')+c.ljust(0x24000,b'\0')+
        d.ljust(0x1c000,b'\0')+n.ljust(0x10000,b'\0')+t)
    pbin=(stage/'paula.bin').read_bytes()
    assert len(pbin)<=0x1f000
    (stage/'encounters.bin').write_bytes(pbin.ljust(0x1f000,b'\0')+dark[pal:pal+49152]+zones)
    font.generate(stage/'font.h')
    import dawn, townmap, giant
    giant.export(rom,stage)
    dawn.export(rom,stage)
    townmap.export(rom,stage)

def compile_guest(stage, tools):
    prefix=str(tools)
    gcc=prefix+'gcc'
    opts=['-m68000','-std=c11','-ffreestanding','-fno-builtin','-ffunction-sections','-fdata-sections',
          '-fno-common','-fomit-frame-pointer','-O2','-Wall','-Wextra','-Werror','-I'+str(stage),
          '-nostdlib','-nostartfiles','-Wl,--gc-sections','-T'+str(here/'rom.ld')]
    subprocess.run([gcc,*opts,here/'game.c','-lgcc','-o',stage/'game.elf'],check=True)
    subprocess.run([prefix+'objcopy','-O','binary','-j','.text',stage/'game.elf',stage/'m68000.bin'],check=True)
    subprocess.run([prefix+'objcopy','-O','binary','-j','.rodata',stage/'game.elf',stage/'rodata.bin'],check=True)
    # Cycle attribution uses this exact linked binary's wait-loop symbols.
    table=subprocess.check_output([prefix+'nm',stage/'game.elf'],text=True)
    symbols={r[2]:int(r[0],16) for r in (l.split() for l in table.splitlines()) if len(r)==3}
    labels=json.loads((stage/'dashboard.json').read_text())
    labels['genesis.cpu_m68000'].update(idle_begin=symbols['idle_begin'],idle_end=symbols['idle_end'])
    for cpu,path,needle,base in [('pce.cpu_huc6280','huc6280.bin','ad00e9c505f0f9',512),
                                   ('genesis.cpu_z80a','z80.bin','3af81f473a0060b8ca',0)]:
        code=(stage/path).read_bytes()
        begin=base+code.index(bytes.fromhex(needle))
        labels[cpu].update(idle_begin=begin,idle_end=begin+(7 if base else 11))
    (stage/'dashboard.json').write_text(json.dumps(labels,indent=2))
    print('68000 program size:',(stage/'m68000.bin').stat().st_size)
def cinematics(rompath,stage,cache):
    import setup,prelude,meteor,pcm,attract
    rom=world.World(Path(rompath).read_bytes()).rom
    folder=here.parent/'snes'
    suffix='.exe' if os.name=='nt' else ''
    ref=folder/('ref'+suffix)
    trace=folder/('trace'+suffix)
    cache.mkdir(exist_ok=True,parents=True)
    (cache/'meteor').mkdir(exist_ok=True)
    new=cache/'meteor/newgame.csv'
    if not new.exists():meteor.write_input(new)
    def reference(runner,name,n,pad,first,stride):
        directory=cache/name
        directory.parent.mkdir(parents=True,exist_ok=True)
        if not directory.exists():
            subprocess.run([runner,rompath,directory,str(n),pad,str(first),str(stride),'0'],check=True)
        if (directory/'frames.rgb').stat().st_size < ((n-first+stride-1)//stride)*256*224*3:
            raise ValueError('Truncated reference run '+str(directory))
        return directory
    ref_boot=reference(trace,'snes/trace',3600,'-',0,1)
    ref_menu=reference(ref,'setup/ref',8510,new,1200,4)
    ref_story=reference(ref,'meteor/ref',13700,new,8300,1)
    ref_reel=reference(ref,'attract/reel',8400,'-',3552,1)
    prelude.export(rom,ref_boot,stage)
    meteor.export(rom,ref_story,stage)
    setup.export(rom,stage/'setup_data.h',ref_menu/'frames.rgb')
    pcm.export(rompath,stage,cache,ref)
    attract.export(ref_reel,stage)

def cartridge(stage):
    output=bytearray(9<<20)
    parts=[(0,'m68000'),(0x020000,'meteor'),(0x030000,'dawn'),(0x040000,'townmap'),
           (0x050000,'marks'),
           (0x060000,'setup'),(0x0b8000,'saturn'),(0x0c0000,'fourside'),(0x0c4000,'shops'),(0x0c8000,'dalaam'),(0x0d0000,'rodata'),(0x0e0000,'prelude'),(0x140000,'sprites'),
           (0x180000,'gallery'),(0x1b8000,'road'),(0x1c0000,'bike'),
           (0x1c4000,'font'),(0x1c5000,'giant'),(0x1c8000,'threed'),(0x1d4000,'scaraba'),(0x1d8000,'lumine'),(0x1dc000,'finale'),
           (0x200000,'pcm'),(0x3e8000,'drums'),(0x400000,'attract'),
           (0x610000,'drums2'),(0x620000,'battle'),(0x6c0000,'soundtrack'),(0x700000,'pcm_attract')]
    for i,(offset,name) in enumerate(parts):
        data=(stage/(name+'.bin')).read_bytes()
        limit=parts[i+1][0] if i+1<len(parts) else len(output)
        if not data or offset+len(data)>limit:raise ValueError('Invalid size of '+name)
        output[offset:offset+len(data)]=data
    (stage/'m68000.bin').write_bytes(output)

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('rom',type=Path)
    cli.add_argument('out',type=Path)
    cli.add_argument('--cache',type=Path,default=here.parent/'measurements')
    cli.add_argument('--sdk',type=Path,default=here.parent/'boothush')
    cli.add_argument('--exe',type=Path,default=here.parent/'native'/('boothush.exe' if os.name=='nt' else 'boothush'))
    cli.add_argument('--prefix',default=os.environ.get('CROSS_COMPILE','m68k-unknown-elf-'))
    args=cli.parse_args()
    sys.path.insert(0,str(args.sdk/'sdk'))
    from boothush import BootHush
    bh=BootHush(args.exe)
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    board.install(bh,args.sdk/'boards/idea0002-full-v18.lock.json',out,rompath=args.rom)
    generate(args.rom,out)
    cinematics(args.rom,out,args.cache.resolve())
    compile_guest(out,args.prefix)
    cartridge(out)
    board.manifest(bh,out)
    shutil.copy2(args.exe,out/args.exe.name)
    for p in ('README.md','LICENSE-Phase-Distorter.txt'):
        shutil.copy2(here/p,out/p)
    for p in ('Play.cmd','Classic-Fades.cmd','Original-Flashes.cmd','Onett.cmd','First-Night.cmd','Homecoming.cmd','Onett-Arcade.cmd','Giant-Step.cmd','Battle-Viewer.cmd','Sprite-Viewer.cmd','Source-Colors.cmd','Road-to-Twoson.cmd','Twoson.cmd','Happy-Happy.cmd','Lilliput-Steps.cmd','Saturn-Valley.cmd','Fourside.cmd','Dalaam.cmd','Scaraba.cmd','Lumine.cmd','Finale.cmd'):
        (out/p).write_bytes((here/p).read_text().replace('\n','\r\n').encode('ascii'))
    for p in ('moira','agnes','mame-i286'):
        shutil.copy2(args.sdk/'third_party'/p/'LICENSE',out/('LICENSE-'+p+'.txt'))
    print('Board and guests ready in',out)
if __name__=='__main__': main()

