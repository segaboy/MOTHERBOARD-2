"""Run short headless scenarios on an unpacked game, without touching play saves."""
import json,sys,subprocess,struct,hashlib,shutil
from pathlib import Path
from PIL import Image
def check_field_palette(path, battle=False):
    # Check both native DAC ramps, 18-bit sprites and 15-bit battle planes.
    levels={36*i for i in range(8)} | {255*i//7 for i in range(8)}
    levels.update((i<<2)|(i>>4) for i in range(64))
    if battle:levels.update((i<<3)|(i>>2) for i in range(32))
    with Image.open(path) as image:
        values=set(image.convert('RGB').tobytes())
    assert len(values)>3 and values<=levels,(path,max(values),values-levels)

def replay(path,actions):
    events=[]
    for ms,val in actions:
        events.append(dict(device_id='board.player_io',time_ns=int(ms*1e6),pin='buttons',value=val))
    path.write_text(json.dumps(dict(events=events),indent=2))
def controls(*args):
    out=[]
    for p in args:
        ms,key,*length=p
        out.extend([(ms,key),(ms+(length[0] if length else 110),0)])
    return out
def run(root,exe,target,name,ms,actions,battery=None,overlay=None,video=0,dashboard=True,start_night=False,
        source_palette=False):
    out=target/name
    out.mkdir(parents=True,exist_ok=False)
    replay(out/'in.json',actions)
    args=[exe,'--machine','custom','--board',root/'Phase-Distorter.bhm','--strict-full','--images',root/'images.json',
        '--ticks',str(max(500000000,ms*12500)),'--timeout-ms','450000','--until-us',str(int(ms*1000)),'--coalesce-polls',
        '--input',out/'in.json','--evidence',out/'run','--inspect-bank','genesis.work_ram_64k:0:24',
        '--inspect-bank','pce.ram_8k:32:7','--inspect-bank','genesis.z80_sram_8k:8184:3',
        '--inspect-bank','pce.cd_work_ram_64k:0:32']
    if dashboard:
        args+=['--dashboard-labels',root/'dashboard.json','--dashboard-bmp',out/'view.bmp','--activity-json',out/'activity.json']
    if battery:args+=['--battery','pce.cd_work_ram_64k:0:256','--battery-file',target/battery]
    if overlay:args+=['--overlay','pce.cd_work_ram_64k:0:'+overlay]
    if start_night:args+=['--overlay',f'genesis.work_ram_64k:48:{int(start_night):02x}']
    if source_palette:args+=['--overlay','genesis.work_ram_64k:56:01']
    if video:
        args+=['--video-fps',str(video),'--capture-seconds',str((ms+999)//1000)]
        if dashboard:args+=['--dashboard-frames',out/'panel']
    p=subprocess.run(args,timeout=480,capture_output=True)
    (out/'result.json').write_bytes(p.stdout)
    if p.returncode:raise ValueError((name,p.stdout[:300],p.stderr[:300]))
    m=json.loads(p.stdout)
    assert m['status']=='guest_time_limit' and not m.get('fault')
    meta,huc,z80,save=(bytes.fromhex(i['bytes']) for i in m['inspections'])
    frames=int.from_bytes(meta[:4],'little')
    mode,tag,x,y=struct.unpack_from('>BBHH',meta,4)
    assert m['video']['published_frames']>0
    assert m['audio']['mix']['clipped']==0
    assert len(m['masters'])==3
    if dashboard:
        stats=json.loads((out/'activity.json').read_bytes())
        assert len(stats['cpus'])==3 and len(stats['banks'])==11
        for cpu in stats['cpus'].values():
            assert cpu['idle_cycles']+cpu['non_idle_cycles']==cpu['cycles']
            assert cpu['non_idle_cycles'] and cpu['writes']
        assert all(0<b['populated_bytes']<=b['usable_bytes'] for b in stats['banks'].values())
        assert m['video']['source_format']=='PCE_VDC_GENESIS_VDP'
        assert m['devices']['pce.vdc_huc6270']['writes'] and m['devices']['pce.vce_huc6260']['writes']
        assert m['devices']['genesis.vdp_315_5313']['data_writes']
    # A bounded run can end in the middle of the next handshake.
    assert ((tag-huc[6])&255)<2 and ((tag-z80[0])&255)<2
    print(name,frames,'frames',mode,'at',x,y,'Ack',huc[6],z80[0],'HP',int.from_bytes(save[8:10],'big'),flush=True)
    im=Image.open(out/'run/frame.ppm')
    im.save(out/'field.png')
    if dashboard:Image.open(out/'view.bmp').resize((1280,720)).save(out/'view.png')
    return mode,x,y,save,m
def home(x,y,d):
    return struct.pack('>12H',0x5044,x,y,d,30,10,3,0,0,0,2,0).hex()
def test(root,exe,target):
    def case(*args,**kw):return run(root,exe,target,*args,**kw)
    menu=controls((480,64))
    move=controls((450,2,450))
    battle=controls((450,256))
    win=battle+controls((1050,8),(1350,128))
    # Three prior wins select the strongest free-play enemy. One HP
    # forces a loss, which takes a different return path than victory.
    weak=struct.pack('>12H',0x5044,1648,1392,4,1,10,3,0,0,3,0,0).hex()
    loss=battle+controls((1200,128))
    tests=[
        ('onett',1000,[],None,0),('walk',1200,move,None,1),('restore',950,[],None,0),
        ('menu',1100,menu,None,3),('warp',2200,menu+controls((700,128),(920,2),(1150,2),(1450,128)),None,1),
        ('check',1050,controls((500,128)),home(7584,360,0),2),
        ('door',1400,controls((450,4,420)),home(7984,1104,6),1),
        ('fight',1150,battle,None,4),('win',1800,win,None,5),
        ('return',2400,win+controls((1750,128)),None,1),
        ('loss',1680,loss,weak,5),('retry',2450,loss+controls((1780,128)),weak,1)]
    result={}
    for name,t,a,overlay,state in tests:
        res=case(name,t,a,'test.sav' if name in ('walk','restore') else None,overlay)
        result[name]=res
        assert res[0]==state,(name,res[0],state)
        check_field_palette(target/name/'field.png', state in (4,5))
    assert result['onett'][1:3]!=result['walk'][1:3]==result['restore'][1:3]
    assert result['warp'][1:3]==(8120,1104)
    assert result['door'][1]<7800
    assert result['win'][3][18:20]==b'\0\1'
    assert result['return'][1:3]==result['onett'][1:3]
    assert result['retry'][1:3]==(8120,1104)
    assert struct.unpack_from('>HH',result['retry'][3],8)==(30,10)
    assert result['walk'][-1]['devices']['genesis.addon_svp']['ops_executed']
    stems=result['walk'][-1]['audio']['stems']
    assert len(stems)==3 and all(not s['dropped_samples'] for s in stems.values())
    assert any(s['peak'] for s in stems.values())
    plain=case('plain',1200,move,dashboard=False)
    for k in ('video','audio','masters','devices','inspections'):
        assert result['walk'][-1][k]==plain[-1][k],k
    print('PASS - controls, battery, area transfer, dialogue, victory, defeat and instrumentation parity.')
if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    test(root,Path(sys.argv[3]).resolve() if len(sys.argv)>3 else root/'boothush.exe',Path(sys.argv[2]).resolve())

