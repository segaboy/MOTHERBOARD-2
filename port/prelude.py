"""Build tile banks, line scroll, palette keys and VDP sprites for the opening.

Only palettes and register values come from the offline PPU trace. All layer
pixels, including individual moving letters, are decoded from cartridge art.
No RGB frames enter the guest. All tables are big-endian except VDC VRAM.
"""
import csv
from pathlib import Path
import struct
import numpy as np
from opening import Opening, LETTER_START, LETTER_VEL, LETTER_END

def rgb(c):
    return (np.asarray(c,dtype=np.int32)[...,None]>>np.array([0,5,10]))&31

def color(c,gen=False):
    r,g,b=np.moveaxis((rgb(c)*7+15)//31,-1,0)
    return ((r<<1)|(g<<5)|(b<<9)) if gen else ((r<<3)|(g<<6)|b)

def tiles(a):
    return a.reshape(28,8,32,8).transpose(0,2,1,3).reshape(-1,64)

def pce_patterns(a):
    # HuC6270: alternating bytes for planes 0/1, then 2/3.
    bits=(a.reshape(-1,8,8,1)>>np.arange(4))&1
    rows=np.packbits(bits,axis=2).reshape(-1,8,2,2)
    return rows.transpose(0,2,1,3).tobytes()

def vdp_patterns(a):
    q=a.astype(np.uint8).reshape(-1,32,2)
    return ((q[:,:,0]<<4)|q[:,:,1]).tobytes()

def ramp(t, start, end, peak=255):
    """Inclusive black and full-scale anchors, evaluated on the guest clock."""
    n=end-start
    return (max(0,min(n,t-start))*peak+n//2)//n

def logo_layers(c):
    """Split the 0.3 logo shades between two synchronized 4bpp maps.

    Gains 116 and 242 are the pair found by searching all integer pairs
    that reproduce all eight old levels, including the 16/255 pedestal.
    MD pen zero is transparent, so the VCE alone supplies that pedestal.
    """
    pce=np.array([1,1,1,1,3,1,5,1])
    md=np.array([0,1,2,3,3,5,4,7])
    target=(np.arange(8)*255//7*59+255*4+31)//63
    actual=(pce*255//7*116+127)//255+(md*36*242+127)//255
    assert np.array_equal(actual,target)
    base=np.zeros(256,dtype='>u2')
    shade=(np.maximum(0,rgb(c[:16])[:,0]-2)*31//29*7+15)//31
    base[:16]=pce[shade]*0x49
    detail=(md[shade]*0x222).astype('>u2')
    assert detail[0]==0
    return base.tobytes()+detail.tobytes()

def arrange(indices,states,common):
    # Choose 16 banks with 15 independent colors each. A tile assignment
    # minimizes error over *all* lighting states, including both strobes.
    a=tiles(indices)
    pool,inv=np.unique(np.append(a,common),return_inverse=True)
    idx=inv[:-1].reshape(a.shape)
    shared=inv[-1]
    counts=np.array([np.bincount(t,minlength=len(pool)) for t in idx],np.int32)
    colors=rgb(states[:,pool]).transpose(1,0,2).reshape(len(pool),-1)
    dist=((colors[:,None,:]-colors[None,:,:])**2).sum(2,dtype=np.int32)
    dist+=1-np.eye(len(pool),dtype=np.int32)
    def choose(hist):
        selected=[shared]
        error=dist[shared].copy()
        for _ in range(min(len(pool)-1,15)):
            cost=np.minimum(error,dist)@hist
            cost[selected]=2**30
            best=int(cost.argmin())
            selected.append(best)
            error=np.minimum(error,dist[best])
        return selected+[shared]*(16-len(selected))
    banks=[choose(counts.sum(0).astype(np.int32))]
    def assign():
        scores=counts@dist[np.array(banks)].min(axis=1).T
        return scores.argmin(1),scores.min(1)
    for i in range(15):
        _,errors=assign()
        banks.append(choose(counts[errors.argmax()]))
    for _ in range(5):
        mapping,err=assign()
        for i in range(16):
            if np.any(mapping==i):
                new=choose(counts[mapping==i].sum(0).astype(np.int32))
                if (counts[mapping==i]@dist[new].min(0)).sum()<=err[mapping==i].sum():
                    banks[i]=new
    mapping,err=assign()
    banks=np.array(banks)
    lut=dist[banks].argmin(1)
    pens=lut[mapping[:,None],idx]
    art,where=np.unique(pens,axis=0,return_inverse=True)
    bat=np.zeros((28,64),'<u2')
    bat[:,:32]=((mapping<<12)|(256+where.reshape(-1))).reshape(28,32)
    return bat.tobytes()+bytes(8192-bat.nbytes)+pce_patterns(art),pool[banks].flatten()

def export(rom,trace,stage):
    o=Opening(rom)
    c=np.fromfile(trace/'cgram.bin','<u2').reshape(-1,256)[:3552]
    sc=np.fromfile(trace/'bg2x.bin','<u2').reshape(-1,224)
    assert np.all(sc[815:1550]==sc[999])
    with open(trace/'color.csv') as f:
        light=np.array([int(r['brightness']) for r in csv.DictReader(f)])[:3552]
    payload=bytearray()
    labels=['/* Generated cartridge indexes. */']
    def add(name,data,ctype='u16'):
        payload.extend(bytes((-len(payload))%4))
        labels.append(f'#define PRE_{name.upper()} ((const {ctype}*)0x{0x700000+len(payload):x}UL)')
        labels.append(f'#define LEN_{name.upper()} {len(data)}')
        payload.extend(data)
    def layer(k):return np.array(o.layers[k])[1:225]
    for k in ('nintendo','ape','halken'):
        # Small company marks use a sparse map. The top blank tile is shared.
        a,i=np.unique(tiles(layer(k)),axis=0,return_inverse=True)
        bat=np.zeros((28,64),'<u2')
        bat[:,:32]=i.reshape(28,32)+256
        add(k,bat.tobytes()+pce_patterns(a),'u32')
        # The paired image uses exactly the same tile indices and coverage.
        # Tile zero is transparent on the VDP and exposes the VCE pedestal.
        assert a[0].max()==0
        bat[:,:32]=i.reshape(28,32)
        add(k+'_md',bat.astype('>u2').tobytes()+vdp_patterns(a),'u32')
    gas,pg=arrange(layer('gas'),c[[1550,1678,2280]],61)
    title,pt=arrange(layer('title'),c[[2770,2856,2968,3120,3210,3350,3491]],0)
    add('gas',gas,'u32')
    add('title',title,'u32')
    # Duplicate the name table so a Genesis A-plane row wraps at 256 px.
    g,idx=np.unique(tiles(layer('giygas')),axis=0,return_inverse=True)
    assert g[0].max()==0
    add('noise',vdp_patterns(g),'u32')
    add('plane',np.tile(idx.reshape(28,32),(1,2)).astype('>u2').tobytes(),'u32')
    add('rows',np.stack([(-sc[999].astype(int))&511,np.zeros(224,int)],1).astype('>u2').tobytes(),'u32')
    slices=[]
    for im in o.letters:
        for half in np.split(np.array(im),2):
            slices.append(half.reshape(3,8,3,8).transpose(2,0,1,3))
    add('letters',vdp_patterns(np.array(slices)),'u32')
    # Keep the central B lit while the VDC reveals the title behind it.
    # Only this four-by-nine rectangle of Plane A needs to duplicate it.
    center=layer('title')
    b=np.where(center>=129,center&15,0)
    box=b[64:136,120:152]
    assert np.count_nonzero(box)==np.count_nonzero(b)
    add('center',vdp_patterns(box.reshape(9,8,4,8).transpose(0,2,1,3)),'u32')
    for k,ar in [('start',LETTER_START),('step',LETTER_VEL),('end',LETTER_END)]:
        add(k,struct.pack('>9h',*ar),'int16_t')
    # Deduplicate palette states. Short sequences share keys across holds.
    records,look=[],{}
    def key(data):
        offset=look.get(data)
        if offset is None:
            offset=len(records);records.append(data);look[data]=offset
        return offset
    black=np.zeros(256,np.uint16)
    table=bytearray()
    safe=bytearray()
    smooth=bytearray()
    bright=np.zeros(3552,dtype=np.int32)
    for i in range(3552):
        bright[i]=63-(int(light[i])*63+7)//15
        row=c[i];v=black;md=black[:16]
        if 63<=i<=657:
            # Match the dark 2/31 background level with the board's
            # white pedestal. Quantize the logo to the remaining range.
            shade=(rgb(row)*int(light[i])+7)//15
            lift=int(shade[0,0])
            shade=np.maximum(0,(shade-lift)*31//(31-lift))
            v=shade[:,0]|(shade[:,1]<<5)|(shade[:,2]<<10)
            bright[i]=128+(lift*63+15)//31
        if 815<=i<2497:
            v=row[pg]
            if i<1550:md=row[32:48]
        if i>=2600:
            v=row[pt];md=row[128:144]
        def entry(bg,fg,fade):
            record=color(bg).astype('>u2').tobytes()+color(fg,True).astype('>u2').tobytes()
            return struct.pack('>HBB',key(record),fade|(64 if 815<=i<1550 else 0),0)
        data=entry(v,md,bright[i]); table+=data
        # Optional lower-flash presentation. Suppress cycling in the noise,
        # remove the lightning and white title inversion, retain scene lengths.
        if 815<=i<1550:
            ratio=max(0,min(256,((1550-i)*256)//500))
            still=rgb(c[999,32:48])*ratio//512
            still=still[:,0]|(still[:,1]<<5)|(still[:,2]<<10)
            data=entry(v,still,bright[i])
        if 1671<=i<2177:data=entry(c[1550,pg],md,bright[i])
        if 2177<=i<2497:
            fade=63*max(0,i-2197)//300
            data=entry(c[1550,pg],md,fade)
        if 2856<=i<2890:data=entry(c[2900,pt],c[2900,128:144],0)
        safe+=data
        # Optional guest-controlled crossfades. Both full-brightness banks
        # stay resident. Two byte writes set their levels before publication.
        a=b=255
        if 63<=i<=657:
            first=63 if i<298 else 303 if i<478 else 483
            last=298 if i<298 else 478 if i<478 else 658
            data=struct.pack('>HBB',key(logo_layers(row)),64,0)
            a=min(ramp(i,first-1,first+27,116),ramp(last-i,0,29,116))
            b=min(ramp(i,first-1,first+27,242),ramp(last-i,0,29,242))
        if 815<=i<1550:
            still=rgb(c[999,32:48])//2
            still=still[:,0]|(still[:,1]<<5)|(still[:,2]<<10)
            data=entry(c[1550,pg],still,0)
            # The dissolve spans 500 ticks. Offset the two quantizers by
            # half a step so at least one DAC moves on each tick instead
            # of both changing together on alternate ticks.
            a=ramp(i,1050,1550)
            b=min(ramp(i,814,983),255-max(0,i-1050)*255//500)
        if 1550<=i<2497:
            data=entry(c[1550,pg],black[:16],0)
            a=255-ramp(i,2197,2497)
        if 2600<=i<2675:
            data=entry(c[2674,pt],c[2674,128:144],0)
            a=b=ramp(i,2614,2674)
        if 2960<=i<3162:
            # The foreground palette stays at full scale.
            data=entry(c[3162,pt],c[i,128:144],0)
            a=ramp(i,2960,3162)
        if i>=3492:
            data=entry(c[3491,pt],c[3491,128:144],0)
            a=b=255-ramp(i,3491,3548)
        smooth+=data+bytes([a,b])
    add('palettes',b''.join(records))
    add('timeline',table,'u8')
    add('steady',safe,'u8')
    add('smooth',smooth,'u8')
    assert len(payload)<=0x100000
    (stage/'prelude.bin').write_bytes(payload)
    (stage/'prelude_data.h').write_text('\n'.join(labels)+'\n')
    print('Intro cartridge bytes',len(payload),'palette records',len(records),flush=True)
