"""Capture the guest and BootHush's own live counters together on Windows."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

SHARE_LIMIT = 19_800_000


def present(exe, evidence, command, height):
    """Keep BootHush's raw BGR0 stream out of the filesystem and Python heap."""
    producer = [exe, '--board-present', evidence, '--height', str(height),
                '--scanlines', 'soft']
    with subprocess.Popen(producer, stdout=subprocess.PIPE) as renderer:
        try:
            subprocess.run(command, stdin=renderer.stdout, check=True)
            renderer.stdout.close()
            if renderer.wait(timeout=15):
                raise subprocess.CalledProcessError(renderer.returncode, producer)
        finally:
            if renderer.poll() is None:
                renderer.kill()


def verify_movie(path, height, frames, fps=30):
    data = subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_entries',
        'stream=codec_type,width,height,nb_frames,sample_aspect_ratio,r_frame_rate,duration',
        '-of', 'json', path])
    streams = json.loads(data)['streams']
    video, = (s for s in streams if s['codec_type'] == 'video')
    audio, = (s for s in streams if s['codec_type'] == 'audio')
    if ((video['width'], video['height']) != (height*16//9, height)
            or video['sample_aspect_ratio'] != '1:1' or video['r_frame_rate'] != f'{fps}/1'
            or int(video['nb_frames']) != frames or abs(float(audio['duration']) - frames/fps) > .1):
        raise ValueError(f'Unexpected stream geometry, frame count or audio duration in {path}: {streams}')
    print(f'Checked {path.name}: {frames} frames, {height}p, {path.stat().st_size:,} bytes', flush=True)


def render_movie(exe, evidence, panels, path, *, share=False):
    video = json.loads((evidence/'run_manifest.json').read_bytes())['video']
    frames = video['captured_frames']
    fps = video['capture_fps']
    if (fps not in (30,60) or video['dropped_frames'] or not frames
            or frames != len(video['samples']) or frames != len(list(panels.glob('*.bmp')))):
        raise ValueError(f'Expected one telemetry panel per 30 or 60 Hz sample in {evidence}')
    height = 720 if share else 1080
    # Re-render at each final pixel grid. Only the telemetry needs resizing.
    panel = 'scale=320:720:flags=lanczos,' if share else ''
    filters = ('[0:v]setsar=1[game];[1:v]' + panel + 'format=bgr0,setsar=1[panel];'
               '[game][panel]hstack=inputs=2:shortest=1,'
               'scale=iw:ih:out_color_matrix=bt709,format=yuv420p[v]')
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-y', '-filter_complex_threads', '3',
           '-f', 'rawvideo', '-pixel_format', 'bgr0', '-video_size', f'{height*4//3}x{height}',
           '-framerate', str(fps), '-i', 'pipe:0', '-framerate', str(fps), '-start_number', '1',
           '-i', panels/'%06d.bmp', '-i', evidence/'mix.wav', '-filter_complex', filters,
           '-map', '[v]', '-c:v', 'libx264', '-preset', 'veryfast', '-threads', '6',
           '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709']
    audio = ['-map', '2:a', '-af', 'volume=4dB', '-c:a', 'aac', '-b:a', '112k' if share else '160k',
             '-shortest', '-movflags', '+faststart', path]
    if share:
        # Reserve 3% for AAC rate variability, muxing and two-pass drift.
        budget = int(SHARE_LIMIT * .97 * 8 * fps / (frames * 1000)) - 112
        if budget <= 0:
            raise ValueError('Recording too long for the share bitrate budget')
        with TemporaryDirectory(prefix='crt-pass-', dir=path.parent) as scratch:
            for n in (1, 2):
                print(f'Rendering {height}p pass {n}/2 at {budget} kb/s', flush=True)
                args = cmd + ['-b:v', f'{budget}k', '-pass', str(n), '-passlogfile', Path(scratch)/'video']
                args += ['-an', '-f', 'null', '-'] if n == 1 else audio
                present(exe, evidence, args, height)
        if path.stat().st_size > SHARE_LIMIT:
            raise ValueError(f'{path} exceeds {SHARE_LIMIT:,} bytes')
    else:
        print(f'Rendering {height}p from {evidence}', flush=True)
        present(exe, evidence, cmd + ['-crf', '16'] + audio, height)
    verify_movie(path, height, frames, fps)


def verify_capture(exe, evidence, dashboard, panels):
    root = Path(__file__).resolve().parents[1]
    candidates = [root/'boothush/tests/verify_dashboard.py',
                  root.parent/'boothush/tests/verify_dashboard.py']
    checker = next((p for p in candidates if p.is_file()), candidates[0])
    subprocess.run([sys.executable, checker, evidence, dashboard, panels, '--boothush', exe], check=True)

def shots():
    from verify import controls
    from test_walk import ROUTE
    # Each segment is an independent recording. The final one begins at a checkpoint.
    yield 'onett',11200,controls((1350,6,420),(1850,2,1310),(3250,8,870),
            (4410,256),(5800,128),(6840,8),(7500,128),(9000,128),(9580,64)),{}
    yield 'night',11600,controls(*ROUTE[:4]),dict(start_night=True)
    # The saved state is the return from the meteor, before the scripted encounter.
    from struct import pack
    save=pack('>15H',0x5044,2552,458,4,30,10,3,0,50,0,2,0,9,0,0)
    yield 'visitor',9600,controls((600,2,850),(3040,512),(4500,8),(5080,128),(6380,128),
                       (7380,4),(7970,128)),dict(overlay=save.hex())

def capture(root,work,name,ms,keys,kwargs):
    from verify import run
    mode,x,y,save,res=run(root,root/'boothush.exe',work,name,ms,keys,video=30,**kwargs)
    dst=work/name
    verify_capture(root/'boothush.exe', dst/'run', dst/'view.bmp', dst/'panel')
    assert all(not s['dropped_samples'] and not s['padded_samples'] for s in res['audio']['stems'].values())
    print('end',name,'mode',mode,'plot',int.from_bytes(save[24:26],'big'),flush=True)

def combine(work,out):
    listing=work/'shots.txt'
    listing.write_text(''.join("file '"+s[0]+".mp4'\n" for s in shots()))
    subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-f','concat','-safe','0','-i',listing,
            '-c','copy','-movflags','+faststart',out],check=True)
if __name__=='__main__':
    root,work,out=[Path(a).resolve() for a in sys.argv[1:4]]
    for s in shots():
        capture(root,work,*s)
        dst=work/s[0]
        render_movie(root/'boothush.exe',dst/'run',dst/'panel',work/(s[0]+'.mp4'))
    combine(work,out)
