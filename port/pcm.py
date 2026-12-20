"""Prepare the US opening's sample cues offline for the Z80 and YM2612 DAC.

Reference dumps are S16LE stereo at 735 samples per nominal 60 Hz frame.
The cartridge holds 8-bit mono, accessed via the Z80 bank-select register.
No SPC700, host file player, or reference emulator participates during play.
"""
from pathlib import Path
import subprocess
import tempfile
import numpy as np

CLOCK = 3579545
SAMPLE_T = 228
CUE_SLOW_T = 360
RATE = CLOCK / SAMPLE_T
SLOW_RATE = CLOCK / CUE_SLOW_T
SAMPLE_FRAMES = RATE / 60
PAGE = 0x8000

# Offsets and periods in 44.1 kHz stereo sample pairs, relative to the
# transition button. The menu has a long introduction before its repeat.
# Locate each splice within a matching 100 ms phrase of the clean capture.
MENU_LOOP = (1034063, 895725)
NAME_LOOP = (51295, 4000800)


def _matches(folder,first,last,buttons):
    """Reject a short, misaligned or interactive capture before baking it."""
    audio=folder/'audio.pcm'
    log=folder/'log.csv'
    if not (audio.is_file() and log.is_file()):
        return False
    size=audio.stat().st_size
    if size < (last-first)*2940 or size%2940:
        return False
    pressed={i:mask for t,mask in buttons for i in range(t,t+10)}
    with log.open(encoding='ascii') as f:
        next(f,None)
        for t in range(first,last):
            row=next(f,'').split(',',2)
            if len(row)!=3 or row[:2]!=[str(t),str(pressed.get(t,0))]:
                return False
    return True


def _capture(rom,cache,ref,name,first,last,buttons=(),alias=None):
    """Use a matching cached capture if supplied, otherwise render privately."""
    for dirname in (name,alias):
        if not dirname:
            continue
        folder=cache/dirname
        if _matches(folder,first,last,buttons):
            return folder/'audio.pcm'
    dst=cache/name
    if dst.exists():
        raise ValueError(f'Incomplete capture in {dst}. Supply a clean cache directory.')
    dst.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=dst.parent) as work:
        inp=Path(work)/'input.csv'
        inp.write_text(''.join(f'{t} {mask}\n{t+10} 0\n' for t,mask in buttons))
        subprocess.run([ref,rom,dst,str(last),inp,str(first),'600','0'],check=True)
    if not _matches(dst,first,last,buttons):
        raise ValueError(f'Invalid audio capture in {dst}')
    return dst/'audio.pcm'


def _convert(pcm,first,last,origin,*,rate=RATE,loop=None):
    """Windowed-sinc low pass, fractional resampling, crossfades, quantization."""
    raw=np.fromfile(pcm,dtype='<i2',offset=(first-origin)*2940,count=(last-first)*1470)
    if len(raw)!=(last-first)*1470:
        raise ValueError(f'Incomplete audio in {pcm}')
    mono=raw.reshape(-1,2).mean(axis=1)
    radius=round(47*RATE/rate)
    n=np.arange(-radius,radius+1)
    f=0.90*rate / 44100
    taps=np.sinc(n*f)*np.blackman(len(n))
    mono=np.convolve(mono,taps/taps.sum(),mode='same')
    if loop:
        # Round the period independently. A whole-frame cut introduces
        # an audible timing error each time a phrase comes around.
        start=round(loop[0]*rate/44100)
        nout=start+round(loop[1]*rate/44100)
        if sum(loop)>len(mono):
            raise ValueError(f'Loop exceeds the source in {pcm}')
    else:
        nout=round((last-first)*(rate/60))
    mix=np.interp(np.arange(nout)*(44100/rate),np.arange(len(mono)),mono)
    # Different source cuts may begin partway through a note.
    ramp=np.linspace(0.,1.,int(0.018*rate))
    mix[:len(ramp)]*=ramp
    if loop:
        # Blend the phrase boundary into the beginning of the next measure.
        window=np.linspace(0.,1.,int(0.10*rate))
        assert len(window)<start<len(mix)-len(window)
        mix[-len(window):]*=1-window
        mix[-len(window):]+=window*mix[start-len(window):start]
    else:
        mix[-len(ramp):]*=ramp[::-1]
    # Keep quiet environmental sounds audible without hard clipping the
    # meteor crash. Exact silence is represented by DAC value 128.
    return (128+np.rint(126*np.tanh(mix/11300))).astype('uint8').tobytes()


def _menu_track(bank,rom,cache,ref,name,buttons,loop):
    # Stop sending input once the screen opens. The HuC6280 supplies
    # navigation sounds in response to the player's actual choices.
    first=buttons[-1][0]
    last=first+(sum(loop)+734)//735
    pcm=_capture(rom,cache,ref,name,first,last,buttons)
    samples=_convert(pcm,first,last,first,rate=SLOW_RATE,loop=loop)
    return bank.add(samples,round(loop[0]*SLOW_RATE/44100))


class _Bank:
    """Align ends to 256 bytes so only the low-byte wrap needs an end check."""
    def __init__(self,first_page):
        self.base=first_page*PAGE
        self.data=bytearray()

    def add(self,samples,loop=0):
        self.data.extend(b'\x80'*(-len(samples)%256))
        start=self.base+len(self.data)
        self.data.extend(samples)
        if not loop:
            self.data.extend(b'\x80'*256)
        end=self.base+len(self.data)
        if len(self.data)>=64*PAGE:
            raise ValueError('Sample bank exceeds its aperture')
        return start,start+loop if loop else end-256,end


def _addr(a):
    return [a//PAGE,0x80+((a>>8)&127),a&255]


def _write(stage,banks,cues):
    (stage/'pcm.bin').write_bytes(banks[0].data)
    (stage/'pcm_attract.bin').write_bytes(banks[1].data)
    text=['/* start page / high / low, loop page / high / low, end page / high */',
          'static const unsigned char pcm_tracks[][8]={']
    for number in range(len(cues)):
        start,loop,end=cues[number]
        assert end%256==0 and start<end and loop<end
        desc=_addr(start)+_addr(loop)+_addr(end)[:2]
        text.append('    {'+', '.join(f'0x{b:02x}' for b in desc)+'},')
    text.append('};')
    (stage/'pcm_data.h').write_text('\n'.join(text)+'\n',encoding='ascii')
    print('Opening DAC:',len(cues),'cues at',round(RATE,3),'and',round(SLOW_RATE,3),'Hz, bytes',
          len(banks[0].data),'+',len(banks[1].data))


def export(rompath,stage,cache,ref):
    """Generate the Z80 sample banks, reusing this build's reference runs."""
    cache=Path(cache)
    keys=[(600,8),(1000,8),(1700,256),(1900,256),(2100,256),(2300,256)]
    opening=_capture(rompath,cache,ref,'snes/clean',0,3552,alias='snes/trace')
    # If graphics captures are absent, keep our sparse audio-only runs in
    # a separate directory so the frame exporter never sees truncated reels.
    reel=_capture(rompath,cache,ref,'audio/reel',3552,7925,alias='attract/reel')
    keys.append((2700,256))
    for t in range(3100,7901,800):
        keys.extend(((t,16),(t+100,256),(t+200,8)))
        if t<7900:
            keys.append((t+400,256))
    keys.append((8300,256))
    start=_capture(rompath,cache,ref,'audio/room',8300,13020,keys,alias='meteor/ref')
    a,b=_Bank(0),_Bank(160)
    cues={}
    cues[0]=a.add(b'')
    cues[1]=a.add(_convert(opening,720,3552,0))
    # The skip path begins its fanfare 63 ticks after the press.
    offset=round((2578-63-720)*SAMPLE_FRAMES)
    cues[2]=(cues[1][0]+offset,*cues[1][1:])
    cues[3]=_menu_track(b,rompath,cache,ref,'audio/loop-menu',keys[:2],MENU_LOOP)
    cues[4]=a.add(_convert(start,8507,11370,8300))
    cues[5]=a.add(_convert(start,11370,13020,8300))
    cues[6]=_menu_track(b,rompath,cache,ref,'audio/loop-name',keys[:6],NAME_LOOP)
    cues[7]=a.add(_convert(start,8300,8507,8300))
    cues[8]=b.add(_convert(reel,3552,7925,3552,rate=SLOW_RATE))
    _write(Path(stage),(a,b),cues)
