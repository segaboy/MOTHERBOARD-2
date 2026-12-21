"""Build tile banks, line scroll, palette keys and VDP sprites for the opening.

Only palettes and register values come from the offline PPU trace. Decode
the original layers and moving letters from cartridge art and the two new
marks from indexed sprites. No RGB frames enter the guest. All tables are
big-endian except VDC VRAM.
"""
import csv
from pathlib import Path
import struct
import numpy as np
import marks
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

# Each sprite band reserves pens 0 and 1 for transparency and the gold
# edge. Map the remaining pens to absolute rows, including the parts of
# the B above and below its neighbors. Avoid seams at tile boundaries.
_METAL_ROWS = np.array([
    [75,76.5,78.5,80,81,82,83,84,85,86,87,88,89,90],
    [91,92,93,94.5,96,97,98,99,100,101,102,103.5,105,106],
    [107,108,109,110,111,112,113,114,115,116,117,118,120,122],
    [67,68,69.5,71,72,73,74,123,124,125,126.5,128,129.5,131.5]
])

def metal_colors(o):
    """Sample the authored plum/copper gradient at each new pen center."""
    old=rgb(o.sweep[-1])
    # The original middle stops repeat their neighbors. Interpolate
    # through them to give the wide strokes a continuous vertical grade.
    stops=[2,3,4,5,7,8,9,10,12,13,14,15]
    y=[67,77,83,89.5,95,98,101,104,110,116,121,132]
    return np.stack([np.interp(_METAL_ROWS,y,c) for c in old[stops].T],axis=-1)*63/31

def reflection(base,t,span,strength):
    """One pass up and back down. The returning light is wider and softer."""
    u=t/span
    if u<=0 or u>=1:
        return base
    # Move the crest in pixel space. The warm shoulder is broader than
    # the white reflection and picks up the underlying copper tone.
    up=u<.46
    phase=u/.46 if up else (1-u)/.54
    center=139-78*phase
    d=(_METAL_ROWS-center)[...,None]
    peak=np.exp(-.5*(d/(3.9 if up else 5.0))**2)
    skirt=np.exp(-.5*(d/8.5)**2)
    amplitude=strength*(1 if up else .81)*min(1.,u*10,(1-u)*10)
    glass=base+amplitude*.38*skirt*(np.array([63,54,35])-base)
    return glass+amplitude*peak*(np.array([63,63,61])-glass)

def title_keys(o):
    """Interpolate the original sweep and the halo separately at 60 Hz."""
    def six(p):
        channels=rgb(p)
        return (channels<<1)|(channels>>4)

    def mix(a,b,t,n):
        u=max(0,min(n,t))
        return (a*(n-u)+b*u+n//2)//n

    def between(keys,t,n):
        i,f=divmod(max(0,min(t,n*(len(keys)-1))),n)
        return mix(keys[i],keys[min(i+1,len(keys)-1)],f,n)

    metal=metal_colors(o)
    final=np.zeros((4,16,3))
    final[:,1]=six(o.sweep[-1])[1]
    final[:,2:]=metal
    white=np.full_like(final,61)
    white[:,0]=0
    glow=rgb(o.glow)
    credits=six(o.palettes['title'][:16])
    rows,lookup=bytearray(),{}
    for frame in range(2600,3552):
        letters=white+(final-white)*np.clip((frame-2825)/31,0.,1.)
        if 2856<=frame<2910:
            letters[:,2:]=reflection(metal,frame-2856,54,1.)
        halo=between(glow,frame-3154,8)
        if 3306<=frame<3492:
            # One seamless breath in 186 display ticks. Stagger the
            # thresholds from ring to ring, leaving the purple field still.
            n=frame-3306
            gain=np.sin(np.pi*n/185)**2
            response=np.linspace(.56,1.4,12)[:,None]*[1.,1.,.58]
            halo[4:]+=np.rint(gain*response).astype(int)
            if 12<=n<139:
                letters[:,2:]=reflection(metal,n-12,127,.42)
        halo[1]=halo[0]
        text=mix(np.zeros_like(credits),credits,frame-2960,202)
        # HuC6280 splits the raw RGB triples into each chip's DAC format.
        for ink in (halo,letters[0],text,letters[1],letters[2],letters[3]):
            data=np.rint(ink).astype('u1').tobytes()
            rows.extend(struct.pack('>H',lookup.setdefault(data,len(lookup))))
    return bytes(rows),b''.join(lookup)

def title_art(o,layer,add):
    """Keep the central B and the credit lines independent of the halo."""
    from sprites import shades,tone_tiles
    # Raster pen 0 is black. Fold the outermost ring into the violet
    # backdrop so all fourteen visible inner rings have their own inks.
    from halo import soften
    aura=soften(layer)
    pixels,mapping=np.unique(tiles(aura),axis=0,return_inverse=True)
    bat=(mapping+56).astype('<u2').tobytes()
    assert len(bat)==56*32
    add('aura',bat+pce_patterns(pixels),'u32')
    b=np.where(layer>=129,layer&15,0)
    center=b[59:139,126:150]
    fine=np.where(layer<16,layer,0)
    credits=fine[180:204,48:208]
    assert np.count_nonzero(center)==np.count_nonzero(b)
    assert np.count_nonzero(credits)==np.count_nonzero(fine)

    tone=bytearray()
    art=bytearray()
    for im in [*o.letters,center]:
        glyph=np.asarray(im)
        height,width=glyph.shape
        depth=shades(glyph.tobytes(),o.sweep[-1],width,height)
        start=59 if im is center else 75
        for y in range(0,height,16):
            tone.extend(tone_tiles(depth[y*width:(y+16)*width],width,16))
            rows=_METAL_ROWS[{59:3,75:0,91:1,107:2,123:3}[start+y]]
            pens=np.abs(rows-(start+y+np.arange(16)[:,None])).argmin(1)+2
            band=glyph[y:y+16]
            band=np.where(band>1,pens[:,None],band)
            art.extend(vdp_patterns(band.reshape(2,8,3,8).transpose(2,0,1,3)))
    for x in range(0,160,32):
        art.extend(vdp_patterns(credits[:,x:x+32].reshape(3,8,4,8).transpose(2,0,1,3)))
        tone.extend(bytes(12*16))
    add('title_extra',art,'u32')
    add('title_tones',tone,'u32')
    # Ease the last part of the approach without changing the first or
    # last frame. All nine objects reach their exact published centers.
    poses=[]
    for t in range(151):
        u=t/150
        phase=u+0.8*(1-u)*u**6
        poses.extend(round(a+(b-a)*phase) for a,b in zip(LETTER_START,LETTER_END))
    add('glide',np.array(poses,'>i2').tobytes(),'int16_t')
    keys,inks=title_keys(o)
    add('title_keys',keys)
    add('title_inks',inks,'u8')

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
    def logo(page):
        # Small company marks use a sparse map. The top blank tile is shared.
        a,i=np.unique(tiles(page),axis=0,return_inverse=True)
        bat=np.zeros((28,64),'<u2')
        bat[:,:32]=i.reshape(28,32)+256
        pce=bat.tobytes()+pce_patterns(a)
        # The paired image uses exactly the same tile indices and coverage.
        # Tile zero is transparent on the VDP and exposes the VCE pedestal.
        assert a[0].max()==0
        bat[:,:32]=i.reshape(28,32)
        return pce,bat.astype('>u2').tobytes()+vdp_patterns(a)
    for k in ('nintendo','ape','halken'):
        pce,md=logo(layer(k))
        add(k,pce,'u32')
        add(k+'_md',md,'u32')
    # The 64 KiB between town map and setup holds the two new pairs.
    # Keep the source opening's three art banks and timing independent.
    bank=bytearray()
    inks={}
    for k in ('BootHush','Stingfeld'):
        page,colors=marks.load(k)
        inks[k]=marks.layers(colors)
        pce,md=logo(page)
        name=k.upper()
        labels.append(f'#define PRE_{name} ((const u32*)0x{0x670000+len(bank):x}UL)')
        labels.append(f'#define LEN_{name} {len(pce)}')
        labels.append(f'#define PRE_{name}_MD (PRE_{name}+LEN_{name}/4)')
        bank.extend(pce+md)
    if len(bank)>65536:
        raise ValueError('Publisher art overlaps file setup')
    (stage/'marks.bin').write_bytes(bank)
    cards=[(0,(logo_layers(c[150]),116,242)), (1,(logo_layers(c[391]),116,242)),
           (5,inks['BootHush']), (6,inks['Stingfeld']), (2,(logo_layers(c[571]),116,242))]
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
    title_art(o,layer('title'),add)
    for k,ar in [('start',LETTER_START),('step',LETTER_VEL),('end',LETTER_END)]:
        add(k,struct.pack('>9h',*ar),'int16_t')
    # Deduplicate palette states. Short sequences share keys across holds.
    records,look=[],{}
    vce,cram={},{}
    def key(data):
        offset=look.get(data)
        if offset is None:
            offset=len(records)
            # A long stretch of the dissolve only changes Genesis CRAM.
            # Share the unchanged 256-word VCE keys across all its frames.
            assert len(data)==544
            records.append(struct.pack('>HH',vce.setdefault(data[:512],len(vce)),
                                       cram.setdefault(data[512:],len(cram))))
            look[data]=offset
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
        if i<658:
            scene,record,a,b=marks.card(i,cards)
            data=struct.pack('>HBB',key(record),64,scene)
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
        if i>=2600:
            # Keep the halo dark until the letters have landed. The
            # foreground includes the copyright lines on their own ramp.
            data=bytes(4)
            a=ramp(i,2960,3162)
            b=ramp(i,2614,2674)
            if i>=3492:a=b=255-ramp(i,3491,3548)
        smooth+=data+bytes([a,b])
    add('palettes',b''.join(records))
    add('vce',b''.join(vce))
    add('cram',b''.join(cram))
    add('timeline',table,'u8')
    add('steady',safe,'u8')
    add('smooth',smooth,'u8')
    if len(payload)>0x60000:
        raise ValueError('Opening exceeds its 384 KiB cartridge bank')
    (stage/'prelude.bin').write_bytes(payload)
    (stage/'prelude_data.h').write_text('\n'.join(labels)+'\n')
    print('Intro cartridge bytes',len(payload),'palette records',len(records),flush=True)
