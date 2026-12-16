"""Play from the Homecoming checkpoint to the library with normal controls."""
from verify import run, controls, Path, sys

F, SKIP, GO = 128,512,256
ROUTE = [
    (850,GO),(2050,F),(3700,SKIP),(6120,SKIP),(6730,SKIP),(7450,SKIP),
    (9200,F),(10000,SKIP),(10750,SKIP),(11500,F),(12200,SKIP),(13000,F),
    (13700,SKIP),(14600,SKIP),(15400,GO),(21100,GO),(23900,SKIP),(26000,SKIP),
    (28000,GO),(29100,F),(30100,F),(31000,SKIP),(32100,F),(33000,GO),
    (34200,8),(35200,8),(36200,8)]

def test(root,work,fps=6):
    result=run(root,root/'boothush.exe',work,'chapter',37500,controls(*ROUTE),
               'home.bhs',start_night=2,video=fps,dashboard=False)
    mode,x,y,save,report=result
    meta=bytes.fromhex(report['inspections'][0]['bytes'])
    print('state',list(meta[12:21]),save.hex(),flush=True)
    assert mode==3 and meta[17]==4 and save[24:26]==bytes([0,15]) and save[31]==1
    assert (x,y)==(7984,472) and not report['video']['dropped_frames']
    print('PASS - homecoming, Sound Stone, daybreak, photo and Town Map.')
if __name__=='__main__':
    test(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
