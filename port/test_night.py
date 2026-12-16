"""Exercise scripted checkpoints on a single battery, including one actual fight."""
from verify import run,controls,Path,sys,check_field_palette,struct
def main():
    root=Path(sys.argv[1]).resolve()
    exe=Path(sys.argv[3]).resolve() if len(sys.argv)>3 else root/'boothush.exe'
    target=Path(sys.argv[2]).resolve()
    batt='campaign.sav'
    def item(name,ms,events,stage,init=False):
        result=run(root,exe,target,name,ms,controls(*events),batt,
                   struct.pack('>15H',0x5044,8120,1104,4,30,10,3,0,20,0,2,1,1,0,0).hex() if init else None)
        assert result[3][24:26]==bytes([0,stage]),(name,result[3].hex())
        check_field_palette(target/name/'field.png')
        return result
    # Wait for both fade halves and the 10-update interaction cooldown.
    route=[(450,256),(1500,128),(1950,512)]
    for i,n in enumerate(['mom','pokey','return','knock','clothes','phone','picky'],1):
        item(n,2700,route,i+1,i==1)
    item('buzz',3650,[(450,256)]+[(1500+320*i,512) for i in range(5)],9)
    end=item('starman',5350,[(450,256),(1500,512),(2300,8),(2660,128),(3160,128),
                            (3660,4),(4090,128),(4600,128)],10)
    assert end[0]==2 and end[3][18:20]==b'\0\1', 'Expected dialogue on returning from Starman Jr.'
    print('PASS - nine consecutive opening checkpoints using quick travel and battery reloads.')
if __name__=='__main__':main()

