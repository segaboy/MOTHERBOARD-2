"""Build the board through the BootHush SDK, pinning its v18 inventory."""
import json
from pathlib import Path
import shutil
from workers import pce, z80, sanctuary

def install(bh, base, out, *, rompath=None):
    out=Path(out)
    base_copy=out/base.name
    shutil.copyfile(base,base_copy)
    path=out/'Phase-Distorter.bhm'
    cpu='genesis.cpu_m68000'
    def bus(target,base,size,master=cpu,byte=False):
        return dict(cpu=master,target=target,base=base,size=size,widths=[1] if byte else [1,2,4])
    cart='genesis.boot_rom_128k'
    def rom(base,offset,length,exec=False):
        return dict(bus(cart,base,length),offset=offset,access='rx' if exec else 'r')
    machine=bh.write_machine(path,base_copy,[],donors=['genesis','pce'],boot_cpu=cpu,
        memory=[dict(id=cart,bytes=9*1024*1024)],
        board_id='phase-distorter.genesis-pce',windows=[
            rom(0,0,0x20000,True),rom(0x640000,0x20000,0x1c0000),
            rom(0xa00000,0x200000,0x200000),rom(0xd00000,0x400000,0x300000),
            dict(bus(cart,0x8000,0x8000,'genesis.cpu_z80a',True),offset=0x200000,selector=0x7000,access='r'),
            bus('pce.addon_arcade_ram_2m',0x800000,0x200000),
            bus('pce.ram_8k',0x200000,8192,byte=True),
            bus('genesis.z80_sram_8k',0x210000,8192,byte=True),
            bus('pce.vram_64k',0x220000,65536),
            bus('pce.vce_huc6260',0x230000,8,byte=True),
            bus('pce.vdc_huc6270',0xe000,4,'pce.cpu_huc6280',True),
            bus('pce.super_system_ram_192k',0x600000,192*1024),
            bus('pce.cd_work_ram_64k',0x5f0000,65536)],
        player=dict(cpu=cpu,memory='genesis.svp_dram_128k',offset=0,port=0x500000,video='pce_genesis'))
    assert not machine['summary']['unsupported_instance_ids']
    bh.resolve(path,out/'Phase-Distorter.lock.json')
    score = sanctuary(Path(rompath).read_bytes()) if rompath else {}
    (out/'huc6280.bin').write_bytes(pce(score))
    (out/'z80.bin').write_bytes(z80(score))
    labels={'$panel':dict(details=True,title='MOTHERBOARD 2   /   Genesis + TurboGrafx-16',
             simulation='genesis.work_ram_64k:0:4',phase='genesis.work_ram_64k:4:1',
             phase_names=['ONETT','FIELD','DIALOGUE','MENU','BATTLE','RESULT','LOGOS','GIYGAS','TITLE',
                          'FILES','NAMING','ONETT','METEOR','DEMO'])}
    for i,(key,sys,name,role,reply) in enumerate([
        (cpu,'GEN','68000','World / raster',''),
        ('pce.cpu_huc6280','TG16','HuC6280','Inks / scroll / PSG','pce.ram_8k:0x26:1'),
        ('genesis.cpu_z80a','GEN','Z80A','DAC / FM / FX','genesis.z80_sram_8k:0x1ff8:1')]):
        labels[key]=dict(system=sys,name=name,role=role,priority=9-i)
        if reply: labels[key].update(request='genesis.work_ram_64k:5:1',reply=reply,depends='68000')
        else: labels[key].update(monitor='genesis.work_ram_64k:0:4')
    for i,(key,name) in enumerate([
        ('genesis.work_ram_64k','Work RAM'),('pce.ram_8k','Work RAM'),('genesis.z80_sram_8k','Z80 RAM'),
        ('pce.vram_64k','Field VRAM'),('genesis.vram_64k','VDP VRAM'),('genesis.cram_128b','Color RAM'),
        ('pce.addon_arcade_ram_2m','World'),('pce.super_system_ram_192k','Battles'),
        ('genesis.svp_dram_128k','SVP RAM'),('pce.cd_work_ram_64k','Save RAM'),('genesis.boot_rom_128k','Cart ROM')]):
        labels[key]=dict(system='GEN' if key.startswith('genesis') else 'TG16',name=name,priority=max(1,9-i))
    (out/'dashboard.json').write_text(json.dumps(labels,indent=2))
    print(machine['summary']['counts'])
    return path

def manifest(bh,out):
    out=Path(out)
    def img(bank,name,**kw):
        return dict(target_id=bank,path=out/name,**kw)
    path=out/'images.json'
    bh.write_images(path,out/'Phase-Distorter.bhm',[
        img('genesis.boot_rom_128k','m68000.bin'),
        img('genesis.z80_sram_8k','z80.bin',entry_pc=0),
        img('pce.ram_8k','huc6280.bin',offset=512,entry_pc=512,cpu_id='pce.cpu_huc6280',paired_audio_id='pce.psg_huc6280'),
        img('pce.addon_arcade_ram_2m','field.bin'),
        img('pce.super_system_ram_192k','encounters.bin')],mix_q8={'master':512})

