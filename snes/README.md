# Offline opening reference

These programs measure a supplied US EarthBound cartridge against a software SNES model. They are build and test tools. The custom BootHush mainboard does not link or run either program.

The unmodified C core in the local LakeSnes folder comes from [angelo-wf/LakeSnes at 9db90b8](https://github.com/angelo-wf/LakeSnes/tree/9db90b86e46a377609305e298dd92d71cd1d4c8a/snes). Its [MIT license](../licenses/LakeSnes.txt) is included. The frontend, SDL and ZIP code are omitted. The trace wrapper observes the PPU just before each visible line is rendered. All 22 selected upstream files were checked against their Git blob IDs.

## Build and run

First run `python -B tools/prepare.py` from the repository root to fetch the core. Use a little-endian host, Python 3 and Clang on PATH. The tested setup was LLVM-MinGW Clang 23.1.1 on Windows x64. Run these commands in this folder, replacing the first path with your own US cartridge file.

~~~powershell
$rom = 'D:\games\Earthbound.smc'
python -B build.py
.\ref.exe $rom no-input 3600
.\trace.exe $rom traced 3600 - 0 1 0
~~~

Both executables use the same arguments.

~~~text
ref ROM FRESH_DIRECTORY STOP [PAD.csv|-] [FIRST=0] [STRIDE=1] [DUMP_PERIOD=0]
~~~

Use a new directory name under an existing writable parent. The emulator always boots cold. Each call to runFrame advances one emulated display step. Step numbers are zero-based and STOP is exclusive. The first 60 seconds of video and audio need about 630 MB. Dump files use additional space. Neither executable writes to the supplied ROM.

The input file contains ascending pairs of decimal integers on separate lines. A space or comma separates the frame and the complete held controller bitmask. Events apply before stepping that frame and persist until replaced. Use 0 to release all buttons. A dash means no input.

| B | Y | Select | Start | Up | Down | Left | Right | A | X | L | R |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2 | 4 | 8 | 16 | 32 | 64 | 128 | 256 | 512 | 1024 | 2048 |

## Files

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

Keep all generated dumps and streams private. Only this guide, the three local source files and the LakeSnes subdirectory belong in the reference source package.
