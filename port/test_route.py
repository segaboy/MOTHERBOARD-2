"""One continuous new game through Starman Junior with the in-game shortcut."""
from verify import controls, run, Path, sys
from test_walk import ROUTE

def script():
    # Walk through both doors and speak to Mom, then jump to objectives with R.
    seq=list(ROUTE)
    for start in (16800,19200,23800,26200,28600,31000):
        # Wait for the objective warp and interaction cooldown before F.
        seq.extend(((start,256),(start+1050,128),(start+1650,512)))
    seq.append((33400,256))
    seq.extend((34450+520*i,512) for i in range(4))
    seq.extend(((37200,256),(38500,512),(39400,8),(39800,128),
                (40600,128),(41200,4),(41700,128)))
    return controls(*seq)

def test(root,target):
    mode,x,y,save,result=run(root,root/'boothush.exe',target,'route',42800,script(),
                              'route.bhs',start_night=True)
    assert (mode,save[24:26],save[18:20])==(5,b'\0\n',b'\0\1'), (mode,x,y,save.hex())
    assert result['video']['published_frames']>1024
    check=run(root,root/'boothush.exe',target,'after',1150,[],'route.bhs',start_night=True)
    assert check[3][24:26]==b'\0\n' and check[3][18:20]==b'\0\1'
    print("PASS - opening through Starman Junior in a single run, followed by a reload.")
if __name__=='__main__':
    test(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
