"""End-to-end station gauntlet, both responses, retry and save compatibility."""
from pathlib import Path
from struct import pack, unpack
import sys
from verify import controls, run
from record_road import STATION


def test(game,out):
    def play(name,ms,steps,slot=None,initial=None):
        events=controls(*steps)
        m,x,y,raw,r=run(game,game/'boothush.exe',out,name,ms,events,
                        slot,overlay=initial,start_night=6,dashboard=False)
        meta=bytes.fromhex(r['inspections'][0]['bytes'])
        assert r['input_accounting']['delivered']==len(events)
        return m,x,y,unpack('>16H',raw),meta

    # Both answers at the sign lead to the station. Refusing the trial
    # leaves the road closed and asking again is possible.
    decline=[(700,128),(1000,8),(1300,128),(1800,512),(2300,64),(2700,128),
             (3900,128),(4400,512),(4800,8),(5200,128),(5700,512)]
    m,x,y,s,state=play('declined',6300,decline)
    assert (m,x,y,s[12],state[14])==(1,7072,408,21,0)
    m,x,y,s,state=play('all',45900,STATION,'trial.bhs')
    assert (m,x,y,s[12])==(1,7569,216,28)
    assert s[7:10]==(1761,501,11) and s[4]>0 and s[15]==1
    # A reload after the radio cannot replay the last reward.
    _,_,_,copy,_=play('cleared',950,[],'trial.bhs')
    assert copy==s
    # A checkpoint after round one re-stages the next officer with
    # exactly one award. The opening keeps its melody and inventory.
    m,_,_,s,_=play('first',16600,[k for k in STATION if k[0]<16600],'one.bhs')
    assert (m,s[9],s[12])==(5,7,23)
    m,_,_,copy,state=play('second',1800,[],'one.bhs')
    assert m==2 and s==copy and state[14]!=0
    # A player at one HP loses after the reels stop and retries the
    # current round. No rewards or story flags change.
    weak=pack('>16H',0x5044,7569,216,6,1,10,3,925,270,6,12,0,22,0,1,1).hex()
    m,_,_,s,state=play('lose',3150,[(1550,128),(2500,128)],initial=weak)
    assert (m,s[12],s[9])==(5,22,6)
    m,_,_,s,state=play('retry',5300,[(1550,128),(2500,128),(3300,128)],initial=weak)
    assert m==2 and s[12]==22 and s[9]==6 and s[4]==72
    print('PASS - both choices, all five battles, checkpoint, defeat and retry.')


if __name__=='__main__':
    test(*(Path(a).resolve() for a in sys.argv[1:3]))
