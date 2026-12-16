"""Compile the eight idle demos to VDC map changes and a VDP iris animation.

The reference is an offline export of the owner's ROM with no input. Native
camera positions define the tile grid, so a moving camera usually requires
only a few updates along the edge and around the cast. No pixels are read
from the host during playback.
"""
from pathlib import Path
import struct

import numpy as np

FIRST, END = 3552, 7925
# Inclusive first visible and exclusive first dark frame in the no-input run.
SCENES = [(3629,3973), (4053,4445), (4509,4898), (4972,5425),
          (5500,6109), (6172,6749), (6823,7385), (7460,7923)]
CREDITS = {0:45, 7:51}

def calibration(seq):
    """Use the mixer's 6-bit attenuation to place the 8 VCE levels where
    they best represent the original scene. A constant gain for each map
    avoids shimmer when the camera pans over differently coloured areas."""
    hist = np.bincount(seq[40:-40:17].ravel(),minlength=256).astype('i8')
    vce = np.arange(8)*255//7
    gains = np.arange(52,64)
    levels = (gains[:,None]*vce+31)//63
    err = ((levels[:,:,None]-np.arange(256))**2).min(axis=1)
    gain = int(gains[(err @ hist).argmin()])
    light = (np.arange(16)*gain+7)//15
    def lut(values,target):
        levels = (light[:,None]*values+31)//63
        return np.abs(levels[:,:,None]-target).argmin(1).astype('u2')
    # VDC samples are already shaded in the source. The MD lettering is
    # extracted at full brightness and must follow the same fade curve.
    shaded = (np.arange(16)[:,None,None]*np.arange(256)+7)//15
    return 63-light,lut(vce,np.arange(256)),lut(np.arange(8)*36,shaded)

def source(reference_dir):
    data = Path(reference_dir)
    log = np.loadtxt(data/'log.csv', skiprows=1, delimiter=',', dtype=np.int64)
    start = int(log[0,0])
    assert start <= FIRST and log[-1,0] >= END-1
    assert np.all(np.diff(log[:,0]) == 1), 'Capture every frame for the attract sequence'
    rgb = np.memmap(data/'frames.rgb',dtype='u1',mode='r',shape=(len(log),224,256,3))
    return rgb,log,start

def lenses(rgb,start):
    # Build a nested set of iris apertures using the scenes with no
    # transparent foreground. Reverse map each point to the first aperture
    # that exposes it. This also works when a scene has a black background.
    shapes = {0:np.zeros((224,256),bool)}
    for j in (1,2,4,5,6):
        a,b = SCENES[j]
        for f in [*range(a,a+66), *range(b-114,b)]:
            shape = rgb[f-start].any(-1)
            n = int(shape.sum())
            shapes[n] = shape
    masks = np.maximum.accumulate(np.array([shapes[n] for n in sorted(shapes)]))
    assert masks[-1].sum()==16907
    rank = np.argmax(masks,axis=0)
    return masks,rank

def title(j,seq,md_levels):
    # Recover the static credits including their black outline. The dot at
    # the centre of the closed iris is the last visible part of the scene.
    ink = np.zeros((224,256),'u1')
    cram = np.zeros((16,16),'>u2')
    if j in CREDITS:
        letters = seq[-29].copy()
        letters[106:118] = 0
        area = letters.any(-1)
        border = np.logical_or.reduce([np.roll(area,(dy,dx),(0,1))
                                       for dy in (-1,0,1) for dx in (-1,0,1)])
        same = np.all(seq[64:-32:5] == letters,axis=(0,3))
        ink[border & same] = 1
        colors,ind = np.unique(letters[area],axis=0,return_inverse=True)
        ink[area] = ind.ravel()+2
        r,g,b = md_levels[:,colors].transpose(2,0,1)
        cram[:,2:2+len(colors)] = (r<<1)|(g<<5)|(b<<9)
    return ink,cram

def apertures(j,seq,masks,rank,md_levels):
    ink,cram = title(j,seq,md_levels)
    exposed = []
    shapes = {}
    # Geometry of the opaque VDP overlay. Only changed names are
    # transmitted. Transparent pen 0 exposes the VDC plane, black pen 1 masks it.
    for i,frame in enumerate(seq):
        text = CREDITS.get(j,len(seq)) <= i
        valid = frame.any(-1)
        if text:
            valid[ink!=0] = False
        key = int(rank[valid].max(initial=0)),text
        if key not in shapes:
            iris = masks[key[0]]
            md = (~iris).astype('u1')
            if text:
                md[ink!=0] = ink[ink!=0]
            y,x = np.nonzero(md==0)
            shapes[key] = (md,y.astype('i4'),x.astype('i4'))
        exposed.append(shapes[key])
    return exposed,cram

def patterns(j,seq,log,masks,rank):
    fade,vce,md_levels = calibration(seq)
    exposed,cram = apertures(j,seq,masks,rank,md_levels)
    world = np.zeros((512,512),'u2')
    tilemap = world.reshape(64,8,64,8).transpose(0,2,1,3)
    def field(i):
        _,y,x = exposed[i]
        r,g,b = vce[log[i,6],seq[i,y,x]].T
        cx,cy = map(int,log[i,7:9])
        return ((y+cy)&511, (x+cx)&511, (g<<6)|(r<<3)|b)
    # Prefill unexposed corners of a cell with the first future values.
    # A foreground occluder such as a letter then causes no tile churn.
    for i in reversed(range(len(seq))):
        y,x,p = field(i)
        world[y,x] = p
    raw = {}
    changes = []
    tags = np.full(1024,-1,'i4')
    dirty = np.ones(4096,bool)
    for i in range(len(seq)):
        y,x,p = field(i)
        diff = world[y,x]!=p
        if diff.any():
            world[y[diff],x[diff]] = p[diff]
            dirty[(y[diff]>>3)*64+(x[diff]>>3)] = True
        touched = np.unique((y>>3)*64+(x>>3))
        # The iris is smaller than a 32x32 cell window. Its visible BAT
        # entries can safely share VRAM slots with cells 256 pixels away.
        slots = (touched&31)|((touched>>1)&992)
        upload = dirty[touched] | (tags[slots]!=touched)
        rows = []
        for cell,slot in zip(touched[upload].tolist(),slots[upload].tolist()):
            tile = tilemap[cell>>6,cell&63].tobytes()
            rows.append((cell,slot,raw.setdefault(tile,len(raw))))
        tags[slots] = touched
        dirty[touched] = False
        changes.append(rows)
    tiles = np.frombuffer(b''.join(raw),dtype='u2').reshape(-1,64)
    return tiles,changes,exposed,cram,fade

def palettize(tiles,changes):
    """Cluster tile colour histograms into the VCE's 16 subpalettes."""
    colors,index = np.unique(tiles,return_inverse=True)
    index = index.reshape(tiles.shape)
    assert colors[0]==0
    rgb = (colors.astype('i4')[:,None] >> [3,6,0]) & 7
    distance = ((rgb[:,None]-rgb)**2).sum(-1).astype('i4')
    hist = np.zeros((len(tiles),len(colors)),dtype='i4')
    np.add.at(hist,(np.arange(len(tiles))[:,None],index),1)
    weight = np.bincount([n for rows in changes for _,_,n in rows],minlength=len(tiles)).astype('i8')
    popular = weight @ hist
    # Greedily add colours that eliminate the largest remaining error.
    # Black is always represented by pen zero, shared by all banks.
    def medoids(weights):
        d = distance[0]
        palette = [0]
        for _ in range(15):
            cost = np.minimum(distance,d) @ weights
            n = int(cost.argmin())
            palette.append(n)
            d = np.minimum(d,distance[n])
        return palette
    def score(pal):
        return hist @ distance[:,pal].min(1)
    banks = [medoids(popular)]
    error = score(banks[0])
    for _ in range(15):
        worst = (error*weight).argmax()
        bank = medoids(hist[worst]*popular.sum()+popular)
        banks.append(bank)
        error = np.minimum(error,score(bank))
    # Refine the shared palettes around groups with similar needs.
    for _ in range(4):
        output = np.stack([score(p) for p in banks]).argmin(0)
        for k in range(16):
            rows = output==k
            if rows.any():
                counts = weight[rows] @ hist[rows]
                trial = medoids(counts)
                if counts @ distance[:,trial].min(1) < counts @ distance[:,banks[k]].min(1):
                    banks[k] = trial
    output = np.stack([score(p) for p in banks]).argmin(0)
    nearest = distance[:,banks].argmin(2).astype('u1')
    pens = nearest[index,output[:,None]]
    planes = (pens[:,None,:] >> np.arange(4,dtype='u1')[None,:,None]) & 1
    packed = np.packbits(planes.reshape(-1,2,2,8,8),axis=-1).transpose(0,1,3,2,4)
    return colors[banks].astype('>u2'),output,packed.tobytes()

def overlay(exposed):
    # Opaque tile zero remains resident between scenes. The complete VDP
    # pattern set is uploaded under black, leaving only name table writes.
    prev = np.ones((224,256),'u1')
    bank = {bytes([0x11])*32:0}
    changes = []
    for md,_,_ in exposed:
        rows = []
        if md is not prev:
            diff = (md!=prev).reshape(28,8,32,8).any((1,3))
            active = md.reshape(28,8,32,8).transpose(0,2,1,3)[diff]
            tiles = (active[:,:,::2]<<4)|active[:,:,1::2]
            y,x = np.nonzero(diff)
            for pos,tile in zip((128*y+2*x).tolist(),tiles):
                rows.append((pos,bank.setdefault(tile.tobytes(),len(bank))))
        changes.append(rows)
        prev = md
    assert len(bank)<=1536
    return b''.join(bank),changes

def export(reference_dir,stage):
    rgb,log,start = source(reference_dir)
    masks,rank = lenses(rgb,start)
    data = bytearray()
    last = FIRST
    for j,(a,b) in enumerate(SCENES):
        seq = rgb[a-start:b-start]
        regs = log[a-start:b-start]
        tiles,changes,exposed,cram,fade = patterns(j,seq,regs,masks,rank)
        palette,banks,vdc = palettize(tiles,changes)
        vdp,md = overlay(exposed)
        assert a-last >= 4+(len(vdp)//32+31)//32
        data.extend(struct.pack('>4H',a-last,b-a,len(vdp)//32,len(tiles)))
        data.extend(palette.tobytes())
        data.extend(cram.tobytes())
        data.extend(vdp)
        data.extend(vdc)
        for row,pce,gen in zip(regs,changes,md):
            # Retain the calibration of the fully exposed scene in the
            # top six bits for per-tick fades. Low ten bits are the original.
            level = (fade[15]<<10)|(fade[row[6]]<<4)|row[6]
            data.extend(struct.pack('>5H',row[7]&511,row[8]&511,level,len(pce),len(gen)))
            for cell,slot,pattern in pce:
                # Pre-swap the little-endian BAT word for the 68000 bus.
                attr = (int(banks[pattern])<<12)|(256+slot)
                swap = (attr>>8)|((attr&255)<<8)
                data.extend(struct.pack('>4H',cell*2,swap,(256+slot)*32,pattern))
            for offset,pattern in gen:
                data.extend(struct.pack('>2H',offset,pattern))
        print('Attract',j+1,'VDC',len(tiles),'VDP',len(vdp)//32,'cart',len(data),flush=True)
        last = b
    assert len(data)<=0x300000
    stage = Path(stage)
    (stage/'attract.bin').write_bytes(data)
    (stage/'attract_data.h').write_text(
        f'#define ATTRACT_SCENES {len(SCENES)}\n#define ATTRACT_TAIL {END-last}\n')


