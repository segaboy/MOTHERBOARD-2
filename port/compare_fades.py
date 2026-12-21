"""Compare the 60 Hz captures from test_fades.py at their original speed.

python -B port/compare_fades.py game/boothush.exe checks/fades fades.mp4

Use one BootHush presenter for both tracks. The chart measures the highest
RGB channel in each raw game frame, before scaling, scanlines or encoding.
The count is the number of distinct peaks in the whole displayed excerpt.
If test_fades.py ran with --five-cards, the first chapter covers the
entire publisher sequence so all five marks are visible on their own clock.
Use --intro for just the publisher cards and title. The title chart counts
distinct RGB triplets in each unfiltered game frame.
"""
import argparse
from contextlib import contextmanager
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont


# Half-open sample ranges. The two capture origins come from test_fades.py.
TITLE = ('opening', 2600, 3459, 'EarthBound title')
CLIPS = [
    ('opening', 437, 545, 'Publisher logos'),
    ('opening', 805, 1030, 'Giygas appears'),
    ('opening', 1030, 1565, 'Dissolve to the gas station'),
    ('opening', 2184, 2504, 'Gas station fade-out'),
    ('opening', 2600, 2710, 'The central B appears'),
    ('opening', 3350, 3532, 'Title to file selection'),
    ('onett', 401, 656, 'Onett to the first title card'),
]
FPS, RATE = 60, 44100
SAMPLES = RATE // FPS
W, H, TOP, FOOT = 960, 720, 160, 200
CANVAS = '#0a101b'
INK, SUB, LINE = '#f6f9ff', '#acbfd4', '#243449'
COLORS = ('#ffb269', '#58ead5')
HEADER = b'P6\n320 240\n255\n'


def load_capture(root, kind):
    folder = root / kind
    doc = json.loads((folder / 'run_manifest.json').read_bytes())
    vid = doc['video']
    mode = b'\x01' if kind == 'opening' else b'\x08'
    if (vid['capture_fps'] != FPS or vid['dropped_frames'] or
            vid['source_format'] != 'PCE_VDC_GENESIS_VDP' or
            doc['applied_overlays'][0]['sha256'] != sha256(mode).hexdigest() or
            len(vid['samples']) != vid['captured_frames']):
        raise ValueError(f'Expected the reduced-flash 60 Hz capture from test_fades.py in {folder}')
    return folder, vid


def subset(root, target, clips):
    """Build one sequential manifest in scratch, leaving original evidence untouched."""
    dst = target / 'frames'
    dst.mkdir(parents=True)
    captures = {kind: load_capture(root, kind) for kind in {c[0] for c in clips}}
    samples, curves = [], []
    for clip in clips:
        kind, first, stop, _ = clip
        folder, video = captures[kind]
        peaks = []
        for index in range(first, stop):
            info = video['samples'][index]
            path = folder / 'frames' / f'frame_{index:04d}.ppm'
            data = path.read_bytes()
            if (not data.startswith(HEADER) or len(data) != len(HEADER) + 320*240*3
                    or sha256(data).hexdigest() != info['sha256']):
                raise ValueError(f'Invalid frame {path}')
            # The 320x240 publication only duplicates rows and columns.
            # Its maximum is identical to that of the 256x224 source.
            rgb = np.frombuffer(data, 'u1', offset=len(HEADER))
            if clip == TITLE:
                r,g,b = rgb.reshape(-1,3).astype(np.uint32).T
                peaks.append(len(np.unique((r << 16) | (g << 8) | b)))
            else:
                peaks.append(int(rgb.max()))
            name = f'frame_{len(samples):04d}.ppm'
            (dst / name).write_bytes(data)
            samples.append(dict(file=name, sha256=info['sha256']))
        curves.append(peaks)
    meta = dict(width=320, height=240, source_format='PCE_VDC_GENESIS_VDP',
                captured_frames=len(samples), samples=samples, capture_fps=FPS)
    (target/'run_manifest.json').write_text(json.dumps(
        dict(schema_version='boothush.custom_run.v1', video=meta)), encoding='utf8')
    return curves


def soundtrack(root, clips, dest):
    """Retain every sample interval, taper only hard cuts to prevent clicks."""
    with wave.open(str(dest), 'wb') as out:
        out.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        ramp = np.linspace(0, 1, int(RATE*.012))
        for i, (kind, first, stop, _) in enumerate(clips):
            path = root / kind / 'mix.wav'
            with wave.open(str(path), 'rb') as source:
                if source.getparams()[:3] != (1, 2, RATE):
                    raise ValueError(f'Expected 44.1 kHz 16-bit mono at {path}')
                source.setpos(first*SAMPLES)
                data = np.frombuffer(source.readframes((stop-first)*SAMPLES), '<i2').astype(float)
            if data.size != (stop-first)*SAMPLES:
                raise ValueError(f'Truncated audio at {path}')
            if not i or (clips[i-1][0], clips[i-1][2]) != (kind, first):
                data[:len(ramp)] *= ramp
            if i+1 == len(clips) or clips[i+1][:2] != (kind, stop):
                data[-len(ramp):] *= ramp[::-1]
            out.writeframes(np.rint(data).astype('<i2').tobytes())


@lru_cache(None)
def font(size, style='bold'):
    win = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
    candidates = {
        'bold': [str(win/'segoeuib.ttf'), 'DejaVuSans-Bold.ttf'],
        'mono': [str(win/'consolab.ttf'), 'DejaVuSansMono-Bold.ttf'],
        'regular': [str(win/'segoeui.ttf'), 'DejaVuSans.ttf'],
    }
    for name in candidates[style]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    raise ValueError('Install Segoe UI and Consolas or DejaVu Sans and DejaVu Sans Mono')


def label(draw, x, y, title, size, color=INK, style='bold', anchor='lm'):
    draw.text((x,y), title, fill=color, font=font(size,style), anchor=anchor)


def heading(clip, curves):
    image = Image.new('RGB', (2*W, TOP), CANVAS)
    d = ImageDraw.Draw(image)
    for i, fill in enumerate(('#18484c','#25736e','#36a99c',COLORS[1])):
        x = 40+i*13
        d.rectangle((x, 55-i*7, x+8, 66), fill=fill)
    label(d, 112, 46, 'MOTHERBOARD 2', 25)
    label(d, W, 44, clip[3], 40, anchor='mm')
    label(d, 1880, 46, 'BOOTHUSH   /   60 FPS', 25, SUB, 'mono', 'rm')
    d.line((0,91,2*W,91), fill=LINE, width=2)
    for side, (version, color, peak) in enumerate(zip(('Before', 'After'), COLORS, curves)):
        x = side*W
        d.rectangle((x+40,114,x+46,137), fill=color)
        label(d, x+63, 123, version, 31)
        metric = (f'{max(peak)} colors at peak' if clip == TITLE
                  else f'{len(set(peak))} distinct peak levels')
        label(d, x+W-40, 124, metric, 27, color, 'bold','rm')
        d.rectangle((x, TOP-4, x+W-1, TOP-1), fill=color)
    d.line((W,92,W,TOP-5), fill=LINE,width=2)
    return image.tobytes('raw','BGRX')


def plot_xy(side, i, peaks, maximum):
    return side*W + 309 + round(610*i/(len(peaks)-1)), 158 - round(121*peaks[i]/maximum)


def graph(curves, unit, maximum):
    image = Image.new('RGB', (2*W, FOOT), CANVAS)
    d = ImageDraw.Draw(image)
    d.line((W,0,W,FOOT), fill=LINE, width=2)
    for side, (peaks, color) in enumerate(zip(curves, COLORS)):
        x = side*W
        label(d,x+40,56,unit,23,SUB,'mono')
        for y, value in ((37, str(maximum)), (98, ''), (158, '0')):
            label(d,x+293,y,value,22,SUB,'mono','rm')
            d.line((x+309,y,x+919,y),width=2,fill=LINE)
        # Hold each actual sample until its successor. No interpolation of
        # measured levels, even when only two columns separate the ticks.
        path = [plot_xy(side,0,peaks,maximum)]
        for i in range(1,len(peaks)):
            a,b = plot_xy(side,i,peaks,maximum)
            path.extend(((a,path[-1][1]),(a,b)))
        d.line(path, fill=color,width=3,joint='curve')
    return image


def footer(static, curves, frame, maximum):
    image = static.copy()
    d = ImageDraw.Draw(image)
    for side, (peaks, color) in enumerate(zip(curves, COLORS)):
        label(d,side*W+38,118,str(peaks[frame]),66,color,'mono')
        x,y = plot_xy(side,frame,peaks,maximum)
        d.line((x,25,x,169),fill=SUB,width=2)
        d.ellipse((x-9,y-9,x+9,y+9),fill=color,outline=CANVAS,width=3)
        d.ellipse((x-3,y-3,x+3,y+3),fill=INK)
    return image.tobytes('raw','BGRX')


@contextmanager
def presenter(exe, folder):
    args = [exe, '--board-present', folder, '--height', str(H), '--scanlines', 'soft']
    with subprocess.Popen(args, stdout=subprocess.PIPE) as process:
        try:
            yield process.stdout
            if process.stdout.read(1) or process.wait(timeout=10):
                raise RuntimeError(f'Presentation failed in {folder}')
        finally:
            process.stdout.close()
            if process.poll() is None:
                process.kill()


def encode(exe, root, candidate, dest, clips):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='fade-comparison-',dir=dest.parent) as temp:
        scratch = Path(temp)
        left = subset(root/'before',scratch/'left',clips)
        right = subset(root/candidate,scratch/'right',clips)
        soundtrack(root/candidate,clips,scratch/'cuts.wav')
        cmd = ['ffmpeg','-nostdin','-v','error','-xerror','-n','-f','rawvideo',
               '-pixel_format','bgr0','-video_size','1920x1080','-framerate',str(FPS),
               '-i','pipe:0','-i',scratch/'cuts.wav','-map','0:v','-map','1:a',
               '-vf','scale=iw:ih:out_color_matrix=bt709,format=yuv420p,setsar=1',
               '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
               '-c:v','libx264','-preset','veryfast','-crf','16','-maxrate','4700k',
               '-bufsize','4700k','-threads','6','-c:a','aac','-b:a','128k','-af','volume=4dB',
               '-movflags','+faststart',scratch/'test.mp4']
        if dest.exists():
            raise FileExistsError(dest)
        pair = np.empty((H,2*W,4),dtype='u1')
        buffer = bytearray(H*W*4)
        raster = np.frombuffer(buffer,dtype='u1').reshape(H,W,4)
        with presenter(exe,scratch/'left') as before, presenter(exe,scratch/'right') as after:
            with subprocess.Popen(cmd,stdin=subprocess.PIPE) as writer:
                try:
                    for clip,a,b in zip(clips,left,right):
                        unit, maximum = 'PEAK RGB', 255
                        if clip == TITLE:
                            unit, maximum = 'COLORS', 10*((max(max(a),max(b))+9)//10)
                        print(clip[3],len(a),'frames',unit,max(a),max(b),flush=True)
                        header = heading(clip,(a,b))
                        chart = graph((a,b),unit,maximum)
                        for i in range(len(a)):
                            for side,source in enumerate((before,after)):
                                if source.readinto(buffer) != len(buffer):
                                    raise RuntimeError('Short game frame')
                                pair[:,side*W:(side+1)*W] = raster
                            writer.stdin.write(header)
                            writer.stdin.write(pair)
                            writer.stdin.write(footer(chart,(a,b),i,maximum))
                finally:
                    writer.stdin.close()
                if writer.wait(timeout=60):
                    raise RuntimeError('Comparison encoding failed')
        path = scratch/'test.mp4'
        fields = 'stream=codec_type,width,height,nb_frames,r_frame_rate,duration'
        streams = json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
                    fields,'-of','json',path]))['streams']
        video, = [s for s in streams if s['codec_type']=='video']
        audio, = [s for s in streams if s['codec_type']=='audio']
        count = sum(stop-start for _,start,stop,_ in clips)
        if ((video['width'],video['height'],video['r_frame_rate']) != (1920,1080,'60/1') or
                int(video['nb_frames']) != count or abs(float(audio['duration']) - count/FPS) > .05):
            raise ValueError(streams)
        path.rename(dest)
        print(f'Checked {dest.name}, {count/FPS:.3f} s, {count} frames, {dest.stat().st_size:,} bytes')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('exe',type=Path)
    cli.add_argument('evidence',type=Path)
    cli.add_argument('output',type=Path)
    cli.add_argument('--candidate',default='after')
    selection = cli.add_mutually_exclusive_group()
    selection.add_argument('--chapter',type=int,choices=range(1,len(CLIPS)+1))
    selection.add_argument('--intro',action='store_true')
    args = cli.parse_args()
    if not args.candidate.replace('-', '').replace('_', '').isalnum():
        cli.error('choose a comparison folder by name')
    clips = CLIPS.copy()
    report = args.evidence/(args.candidate+'-fades.json')
    if report.exists() and 'publishers' in json.loads(report.read_bytes())['cases']['opening']:
        clips[0] = ('opening', 62, 659, 'Publisher logos')
    if args.intro:
        clips = [('opening', 62, 659, 'Publisher logos'), TITLE]
    elif args.chapter:
        clips = [clips[args.chapter-1]]
    encode(args.exe.resolve(),args.evidence.resolve(),args.candidate,args.output.resolve(),clips)
