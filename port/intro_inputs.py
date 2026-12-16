"""Scheduled US controller navigation. Positions in guest milliseconds."""
from verify import Path, controls, replay
def start(quick=True):
    return [(6020,64),(9200,64)] if quick else [(56300,64)]
def script(quick=True,shortcuts=False):
    seq=start(quick)
    at=seq[-1][0]+1320
    seq.extend((at+t,128) for t in (500,1160,1820,2480))
    if shortcuts:
        seq.extend((at+3490+i*1200,256) for i in range(7))
        final=at+12200
    else:
        for i in range(7):
            t=at+3900+i*2700
            seq.extend([(t,128),(t+530,1),(t+910,128),(t+1360,64)])
        final=at+23600
    seq.append((final,128))
    # First control follows 207 ticks of confirmation and 3913 cinema ticks.
    release=final+68667
    # Hold left through two 12-tick fade pairs on the way downstairs.
    doors=800
    seq.extend([(release+850,4,4460+doors),(release+5690+doors,2,420),
                (release+6220+doors,8,1910),(release+8420+doors,128)])
    return controls(*seq),release
if __name__=='__main__':
    for name,quick in [('quick',True),('opening',False)]:
        events,ms=script(quick)
        replay(Path(name+'.json'),events)
        print(name,'release',ms)
