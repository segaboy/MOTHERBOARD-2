# SNES reference and live comparison

These programs measure a supplied US EarthBound cartridge with a software SNES model. They run separately from the custom BootHush mainboard. Only the test host needs the SNES core.

The unmodified C core in the local LakeSnes folder comes from [angelo-wf/LakeSnes at 9db90b8](https://github.com/angelo-wf/LakeSnes/tree/9db90b86e46a377609305e298dd92d71cd1d4c8a/snes). Its [MIT license](../licenses/LakeSnes.txt) is included. The frontend, SDL and ZIP code are omitted. The trace wrapper observes the PPU just before each visible line is rendered. All 22 selected upstream files were checked against their Git blob IDs.

## Build and run

First run `python -B tools/prepare.py` from the repository root to fetch the core. Use a little-endian host, Python 3 and Clang on PATH. The tested setup was LLVM-MinGW Clang 23.1.1 on Windows x64. Run these commands in this folder, replacing the first path with your own US cartridge file.

~~~powershell
$rom = 'D:\games\Earthbound.smc'
python -B build.py
.\ref.exe $rom no-input 3600
.\trace.exe $rom traced 3600 - 0 1 0
~~~

The `ref` and `trace` executables use the same arguments.

~~~text
ref ROM FRESH_DIRECTORY STOP [PAD.csv|-] [FIRST=0] [STRIDE=1] [DUMP_PERIOD=0]
~~~

Use a new directory name under an existing writable parent. The emulator always boots cold. Each call to runFrame advances one emulated display step. Step numbers are zero-based and STOP is exclusive. The first 60 seconds of video and audio need about 630 MB. Dump files use additional space. Neither executable writes to the supplied ROM.

The input file contains ascending pairs of decimal integers on separate lines. A space or comma separates the frame and the complete held controller bitmask. Events apply before stepping that frame and persist until replaced. Use 0 to release all buttons. A dash means no input.

| B | Y | Select | Start | Up | Down | Left | Right | A | X | L | R |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2 | 4 | 8 | 16 | 32 | 64 | 128 | 256 | 512 | 1024 | 2048 |

## Isolated music reference

The optional music helper renders a single US song to a new stereo WAV for
listening and measurement. The normal build omits it. From the game root,
use a prepared LakeSnes checkout and a private output folder outside Git.

~~~powershell
$out = '..\Builds\org.segaboy.motherboard-2\music-reference'
python -B snes/build.py --only music --core snes/LakeSnes --out $out
python -B snes/music.py $rom 0x2e "$out\onett.wav" 40 --library "$out\music.dll"
~~~

Use `music.so` on Linux. The command accepts a ROM, a song ID from 1 to
191 (decimal or prefixed with `0x`), a fresh WAV path and a duration from
1 to 600 whole seconds. It verifies the US payload hash before loading the
helper. An optional 512-byte copier header is ignored. Existing WAVs are
preserved.

The eight comparison cues are Onett `0x2e`, Twoson `0x80`, Saturn Valley
`0x30`, Fourside `0x2f`, Frank `0x64`, Runaway Dog `0x65`, Giygas `0x69`
and the staff roll `0x5f`.

After 130 cold-boot frames the cartridge's resident sound driver is ready.
The helper uploads the requested instrument and song packs to emulated APU
RAM, holds the song ID on port 0 and advances the SPC700 and DSP alone.
The WAV keeps the original lead-in, envelopes and echo at the nominal
32,000 Hz sample clock and 16-bit depth. The full-console comparison
instead uses LakeSnes's frame clock of 32,040 samples per second and
converts to 44,100 Hz. Isolated playback omits later game events such as
changes of music during a battle. Keep all WAVs private.

## Live comparison

`live` starts from power-on and sends reference frames directly to another
process at the fastest rate the emulator and reader support. It uses the
same core, RGB sampling and per-frame audio conversion as `ref` and `trace`.
It does not save video, audio, RAM dumps or a battery file. In a private
source export, run the following from the game root to build and check it.

~~~powershell
python -B snes/build.py --only live --core snes/LakeSnes --out native
python -B snes/test_live.py native/live.exe $rom checks/live
~~~

The test checks hashes for 3,600 no-input frames, 1,800 scripted frames,
and 40 selected packets from a cold run with a nonzero start and a stride
of 17. It also rejects invalid controller masks, event order and bounds.

~~~text
live ROM STOP [PAD.csv|-] [FIRST=0] [STRIDE=1]
~~~

Connect standard output to the comparison reader through a binary pipe.
Keep standard error separate for LakeSnes messages. Windows PowerShell
text pipelines can corrupt binary data. The stream has no header, padding
or trailer. Each packet is exactly 174,972 bytes.

| Offset | Bytes | Contents |
| ---: | ---: | --- |
| 0 | 172,032 | 256 by 224 RGB24, top row first |
| 172,032 | 2,940 | 735 stereo pairs of signed 16-bit little-endian samples |

Every frame is emulated. Packet `k` belongs to frame `FIRST + k * STRIDE`
while that frame is less than `STOP`. The live stride applies to **both**
RGB and audio. A skipped frame contributes no samples. Use a stride of one
for continuous audio. Check the packet count and process exit status.

The source pad uses the SNES bitmask table above. Give one complete mask
per line in strictly increasing frame order. Here is the scripted comparison
input for `STOP=1800`. It presses Start twice and A once.

~~~text
600,8
610,0
1000,8
1010,0
1700,256
1710,0
~~~

For the file-selection and meteor sequence, `write_input` in
[meteor.py](../port/meteor.py) writes the full reference controller file.
The source and port have different input layouts and scene timings.
Align comparisons at matching scenes. A source step is one LakeSnes
`runFrame` call, including the DMA timing behavior described below.

## Offline files

All streams begin at FIRST. Integer data are little-endian. Only the RGB stream honors STRIDE. Nonzero DUMP_PERIOD produces snapshots at FIRST and each corresponding interval.

| File | Layout |
|---|---|
| frames.rgb | 256 × 224 × 3 bytes of RGB24, row-major, active area, every STRIDE steps |
| audio.pcm | 735 stereo pairs of signed 16-bit samples per step, aligned to 44.1 kHz at nominal 60 fps |
| log.csv | Input, cycles, PC, scroll, layer and color state at the end of each step. VRAM addresses are words |
| ram-NNNNNN.bin, vram-…, cgram-…, oam-…, aram-… | Optional end-of-step dumps of WRAM, video memory, palette, sprite attributes including high table, and audio RAM |

The trace executable adds the following streams for every recorded step.

| File | Layout |
|---|---|
| cgram.bin | 256 × 16-bit BGR555 palette entries at first visible line |
| oam.bin | 512 low bytes and 32 high bytes at first visible line |
| bg1x.bin through bg4y.bin | One stream per layer and axis, 224 × 16-bit scroll values sampled by line |
| windows.bin | 224 × 4 bytes in window 1 left, right, window 2 left, right order |
| fixed.bin | 224 × 4 bytes in raw R, G, B, brightness order |
| color.csv | First-line flags, math including backdrop, fixed color and window settings, observed visible line count |

This reference covers the normal low-resolution non-interlaced opening. It cannot certify exact console timing. LakeSnes can cross a frame boundary during a long DMA transfer. Ten steps in the initial 3,600 had an unusual visible-line count, all during forced blank. Skip those steps when inferring line effects. The audio reader follows the core's per-frame sample resampling. No NTSC speed correction has been applied.

## Reproduction checks

For the supplied US payload with SHA-256 a8fe2226728002786d68c27ddddf0b90a894db52e4dfe268fdf72a68cae5f02e, the no-input reference produced the following SHA-256 values for steps 0 through 3599. Tracing and ordinary capture produced identical RGB and audio streams.

| Stream | SHA-256 |
|---|---|
| frames.rgb | 1081cbdefdfa885eabaf2e9b214b18e4f51341a79ea4770735e119fac6448e88 |
| audio.pcm | afd95f22791552d293c082839ae351d966d947b9c4c3f5b9df24f7f6d73b15de |
| bg2x.bin | 2927e6ac91310ba6e4a916a4113391eb873b397b9bc4456df598975c37a638cd |
| cgram.bin | d0ef9ca471d0eb0b9d9fa3d1afb9422e9b720eb1cace236c5f3bfc3eff4df886 |
| oam.bin | ea4fb3027cf8416e9c182c8ed8f0676b92889c3c570dcea2b33e36051e2d72ea |

## Timing probes

The following times are zero-based indices from the reference program. To reproduce an input, put the listed Start frame and the value 8 on a line, then the frame ten steps later and 0 on the next line. Use each row as an independent cold boot. In the last row, send all three presses in one run.

| Start frames | Observed result |
|---|---|
| None | Nonblack picture at 63–297, 303–477, 483–657, 815–2496, 2616–2873 and 2876–3547. The attract sequence follows. |
| 600, 1000 | HALKEN fades in seven visible steps at 602–608. The completed logo appears at 684 and reaches full brightness at 690. The second press starts a fade at 1002. Black begins at 1058, the file screen appears at 1079 and reaches full brightness at 1107. |
| 1200 | The invasion scene fades at 1203, 1204 and 1205 with brightness levels 11, 7 and 3. Black at 1206. The title appears at 1282 and reaches full brightness at 1288. |
| 2610, 2720, 2805 | The first press has no visible effect. The second blanks the picture at 2722. The completed title appears at 2748. The third starts a fade at 2807. The file screen appears at 2885 and reaches full brightness at 2913. |

For a direct example, run the following in PowerShell.

~~~powershell
@('600 8','610 0','1000 8','1010 0') | Set-Content -Encoding ascii start.csv
.\ref.exe $rom quick-start 1150 start.csv
~~~

The Nintendo splash ignored early presses. Single taps during the steady APE and HALKEN displays caused a skip at 328–447 and 508–627 respectively. The Giygas sequence began accepting taps around 802 and stopped after 2494. A pulse shorter than a polling interval can be missed. During title assembly, A, B and Start cut ahead at 2673–3320, then entered file selection at 3321–3489. On the shorter title path entered with Start at 600, the second press worked from 740 through 1445. These are measured reference intervals, not guarantees for a live host controller.

Keep all generated dumps, streams and test evidence private in `Builds/`. The LakeSnes checkout is a pinned local build dependency.
