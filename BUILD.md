# Building MOTHERBOARD 2 v1.2 on BootHush

This source package includes the Genesis and TurboGrafx-16 guest programs, a machine definition pinned to the BootHush v18 hardware lock, the offline SNES measurement tools and the tests. To play an assembled copy, see [the controls and scope of the port](port/README.md).

## Rebuild on Windows x64

Open PowerShell at the root of the clone. Allow several gigabytes for the measurement cache. The optional movie recording uses another 12 GB or more for raw frames and telemetry.

Use the following tools on PATH.

- Git for Windows with sparse checkout support
- Python 3.12 with NumPy and Pillow
- CMake 3.21 or later, Ninja and LLVM-MinGW with Clang for C11 and C++20
- A bare-metal 68000 GCC toolchain with libgcc, nm and objcopy. The default prefix is m68k-unknown-elf-. Set CROSS_COMPILE to a different prefix including the final dash if necessary.
- FFmpeg with libx264 and AAC for the optional recording

Use your own US English EarthBound cartridge image. The expected SHA-256 of the 3 MiB payload is a8fe2226728002786d68c27ddddf0b90a894db52e4dfe268fdf72a68cae5f02e. The repository omits the cartridge, generated guest images, raw captures and saves.

### Start a private build

The v0.9 tools expect the game, cache and checks beside the source. Export
the current commit to a fresh folder in the workspace's `Builds/` directory
outside Git. Set `$builds` to that directory if your workspace differs.
The default below supports both a sibling checkout and `Projects/MOTHERBOARD-2`.

~~~powershell
$workspace = (Get-Item .).Parent
if ($workspace.Name -eq 'Projects') { $workspace = $workspace.Parent }
$builds = Join-Path $workspace.FullName 'Builds'
$run = Join-Path $builds "org.segaboy.motherboard-2/$([guid]::NewGuid())"
New-Item -ItemType Directory -Path $run -ErrorAction Stop | Out-Null
$source = Join-Path $run 'source.zip'
git archive --format=zip --output=$source HEAD
if ($LASTEXITCODE) { throw 'Could not export the committed sources' }
Expand-Archive -LiteralPath $source -DestinationPath $run -ErrorAction Stop
Set-Location -LiteralPath $run
~~~

Run the remaining commands from this private copy. For work in progress,
copy any edited source files into the same relative paths here before
building. Keep the original ROM outside the checkout and leave it read-only.

### Build the emulator and verify the board

The development pin `e957fdce270384a8be6e9131e5b161306569390b` matches upstream BootHush `main`
(including foreground stencils, uploaded waveforms, fast headless `--verify-suite` matchers including `$type`/`$glob`/`$not_glob`/`$casefold_eq`/`$casefold_prefix`/`$casefold_suffix`/`$casefold_contains`/`$casefold_in`/`$casefold_not_in`/`$not_prefix`/`$not_suffix`/`$starts_with_any`/`$ends_with_any`/`$contains_any`/`$divisible_by`/`$unique`/`$sorted`/`$sum`/`$mean`/`$median`/`$stddev`/`$variance`/`$p10`/`$p25`/`$p75`/`$p90`/`$p95`/`$min`/`$max`/`$span`/`$keys_len`/`$len_between`/`$is_empty`/`$hex_len`/`$hex_prefix`/`$hex_not_prefix`/`$hex_suffix`/`$hex_not_suffix`/`$hex_slice`/`$hex_popcount`/`$hex_sum_u8`/`$hex_xor_u8`/`$hex_count`/`$none`/`$has_keys`/`$not_has_keys`/`$count`/`$not`/`$any`/`$all`/`$contains_all`/`$hex_eq`/`$hex_ne`/`$hex_any`/`$hex_not_any`/`$hex_contains`/`$hex_contains_any`/`$hex_not_contains`/`$hex_not_contains_any`/`$hex_u8`/`$hex_mask`/`$hex_bits_set`/`$hex_bits_clear`/`$hex_u16_be`/`$hex_u16_le`/`$hex_i16_be`/`$hex_i16_le`/`$hex_u32_be`/`$hex_u32_le`/`$hex_i32_be`/`$hex_i32_le`/`$hex_ascii`/`$approx`/`$exists`/`$every`/`$some`/`$not_in`/`$not_contains`/`$min_len`/`$max_len`/filters/`--name-glob`/`--exclude`/`--exclude-glob`/`--tag`/`--tag-any`/`--exclude-tag`/`--only-failed`/`--sort-cases` (`name`/`reverse`/`baseline-slowest` LPT/`baseline-fastest` SPT)/`--shuffle`/`--shard`/`--offset`/`--limit`/`--repeat`/`--retries` + `--fail-on-flaky`/`--max-flaky`/`--max-failures`/`--min-passed`/`--min-pass-rate`/`--min-executed`/`--max-skipped`/`--max-elapsed-ms`/`--max-total-case-ms`/`--max-case-p95-ms`/`--max-mean-case-ms`/`--max-case-median-ms`/`--max-case-stddev-ms`/`--max-case-iqr-ms`/`--min-speedup`/`--case-max-ms`/`--slowest`/`--list` (`tags_count`)/`--baseline` + `--max-slowdown` + `--max-baseline-slowdowns` + `--max-baseline-elapsed-ratio` + `--max-baseline-elapsed-delta-ms` + `--fail-on-regressions`/summary (`mean_ms`/`stddev_ms`/`p25_ms`/`p75_ms`/`iqr_ms`/`p95_ms`/`pass_rate`) + `by_tag`/JUnit XML (`classname` + `--junit-suite-name`)/`--summary-md` (`## Slowest Cases` + `Pass Rate` + `Case Stddev Budget` + `Case IQR Budget`)/`--csv`,
`exact_frames`/`exact_frame_fraction`/`port_nonblack_frames`/`mean_rmse`/`black_frame_delta`/`max_channel_err_port_frame`/`peak_levels_delta`/`worst_frame_q3_frac` + `best_port_frame`/`min_frame_mae` + `worst_frame_psnr_db`/`p01_frame_psnr_db`/`p05_frame_psnr_db`/`p10_frame_psnr_db`/`p25_frame_psnr_db`/`p50_frame_psnr_db`/`p75_frame_psnr_db`/`p90_frame_psnr_db` + `worst_diff_bbox`/`worst_diff_bbox_area_frac`/`diff_bbox` + `diff_frames` + `port_black_frames`/`snes_black_frames` + `top_worst_frames` + `p25/p50/p75/p90/p95/p99_frame_mae` + `channel_mae_rgb`/`max_channel_mae`/`channel_mae_spread`/`channel_psnr_rgb`/`min_channel_psnr_db`/`channel_psnr_spread_db` + `mean_channel_bias_rgb`/`max_channel_bias_abs` + `port_mean_luma`/`snes_mean_luma`/`mean_luma_diff`/`p50_frame_luma_diff`/`p95_frame_luma_diff`/`max_frame_luma_diff`/`worst_luma_port_frame`/`port_luma_std`/`snes_luma_std`/`luma_std_diff`/`max_luma_step_delta` + temporal `luma_correlation`/`best_luma_lag_frames` + audio windowing (`--snes-audio-first`/`--snes-audio-count`) & RMS/p10/p10-ratio/p25/p25-ratio/p50/p50-ratio/p95/p95-ratio/max/max-ratio/active-mean/active-median/active-fraction/silence-delta/peak/peak-ratio/clipping/lag/silent-frame/mean-diff/p50-diff/p95-diff/peak-diff diagnostics + `--snes-audio-csv` + `--snes-roi` crop parity + `--snes-scenes` JSON matrix + `--snes-baseline`/`--max-psnr-drop`/`--max-channel-psnr-drop`/`--max-channel-psnr-spread-increase`/`--max-channel-mae-spread-increase`/`--max-p01-psnr-drop`/`--max-p05-psnr-drop`/`--max-p10-psnr-drop`/`--max-p25-psnr-drop`/`--max-p50-psnr-drop`/`--max-p75-psnr-drop`/`--max-p90-psnr-drop`/`--max-worst-psnr-drop`/`--max-mae-increase`/`--max-p25-mae-increase`/`--max-p75-mae-increase`/`--max-p90-mae-increase`/`--max-p95-mae-increase`/`--max-p50-luma-diff-increase`/`--max-p95-luma-diff-increase`/`--max-rmse-increase`/`--max-exact-frac-drop`/`--max-q3-frac-drop`/`--max-luma-corr-drop`/`--max-audio-corr-drop`/`--max-rms-ratio-drift`/`--max-rms-p50-ratio-drift`/`--max-rms-p95-ratio-drift`/`--max-rms-max-ratio-drift`/`--max-peak-ratio-drift`/`--max-active-rms-ratio-drift`/`--max-audio-mean-rms-diff-increase`/`--max-audio-p50-rms-diff-increase`/`--max-audio-p95-rms-diff-increase` regression gating + native `--min-psnr`/`--min-channel-psnr`/`--max-channel-psnr-spread`/`--min-p01-psnr`/`--min-p05-psnr`/`--min-p10-psnr`/`--min-p25-psnr`/`--min-p50-psnr`/`--min-p75-psnr`/`--min-p90-psnr`/`--max-mae`/`--max-channel-mae`/`--max-channel-mae-spread`/`--max-mean-rmse`/`--max-p25-mae`/`--max-p50-mae`/`--max-p75-mae`/`--max-p90-mae`/`--max-p95-mae`/`--max-p99-mae`/`--max-diff-frames`/`--min-exact-frames`/`--min-exact-frame-frac`/`--min-nonblack-frames`/`--max-black-frame-delta`/`--max-channel-err`/`--min-peak-levels`/`--max-channel-bias`/`--max-luma-diff`/`--max-p50-luma-diff`/`--max-p95-luma-diff`/`--max-frame-luma-diff`/`--max-luma-std-diff`/`--min-luma-corr`/`--max-luma-step-delta`/`--max-video-lag`/`--min-worst-psnr`/`--max-worst-mae`/`--max-worst-bbox-frac`/`--min-exact-frac`/`--min-q3-frac`/`--min-worst-q3-frac`/`--min-audio-corr`/`--min-rms-ratio`/`--max-rms-ratio`/`--min-rms-p10-ratio`/`--max-rms-p10-ratio`/`--min-rms-p25-ratio`/`--max-rms-p25-ratio`/`--min-rms-p50-ratio`/`--max-rms-p50-ratio`/`--min-rms-p95-ratio`/`--max-rms-p95-ratio`/`--min-rms-max-ratio`/`--max-rms-max-ratio`/`--min-peak-ratio`/`--max-peak-ratio`/`--min-active-rms-ratio`/`--max-active-rms-ratio`/`--max-audio-mean-rms-diff`/`--max-audio-p50-rms-diff`/`--max-audio-p95-rms-diff`/`--max-audio-max-rms-diff`/`--max-audio-lag`/`--max-audio-clip`/`--min-audio-peak`/`--max-audio-peak`/`--max-audio-silent-frames`/`--max-audio-silence-delta`/`--min-active-audio-frac` parity gates + offline `--snes-stride` + `--snes-diff-dir`/`--snes-top-diffs`/`--snes-diff-scale` + `--snes-csv` + `--snes-summary-md`, and Python SDK `overlays`/`capture_seconds`/`coalesce_polls`). [prepare.py](tools/prepare.py)
reads both revisions from [project.lock.json](project.lock.json), prepares
BootHush and LakeSnes inside the private export and leaves existing checkouts
untouched. Use `--lakesnes-source` for a local LakeSnes mirror if needed.

~~~powershell
$engine = Join-Path $workspace.FullName 'boothush'
python -B tools/prepare.py --boothush-source $engine
cmake -S boothush -B native -G Ninja -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ -DCMAKE_BUILD_TYPE=Release -DBOOTHUSH_GUEST_ONLY=ON -DBUILD_TESTING=ON
cmake --build native --target boothush boothush_board_api
$env:BOOTHUSH_BUILDS = $builds
$env:BOOTHUSH_EXE = (Resolve-Path native/boothush.exe).Path
$env:BOOTHUSH_BOARD_LIBRARY = (Resolve-Path native/boothush_board.dll).Path
$env:BOOTHUSH_SDK = (Resolve-Path boothush/sdk).Path
python -B "$env:BOOTHUSH_SDK/project.py" check .
python -B boothush/scripts/generate_idea0002_v18.py --boothush native/boothush.exe --check
.\native\boothush.exe --board-validate machine/Phase-Distorter.bhm
~~~

The [machine definition](machine/Phase-Distorter.bhm) references the v18 lock beside it. It selects both complete donors, expands the read-only cartridge to 9 MiB, maps banks for Z80 audio and uses the paired video mode. The display filter runs on the host and leaves the hardware description unchanged.

### Generate the game and its opening

Replace the example path with your local cartridge path.

~~~powershell
$rom = 'D:\games\Earthbound.smc'
python -B snes/build.py
python -B port/build.py $rom game --cache measurements
~~~

The first command builds ref.exe and trace.exe from the [pinned LakeSnes core and wrappers](snes/README.md). The second runs those tools offline, compiles the 68000 program, builds the coprocessor images and writes the playable folder. Keep measurements private. Use a fresh cache after changing the reference tools or their input sequence.

The SDK resolves the board and hashes all five images. The build also recalculates idle loop addresses for the dashboard. Keep the newly built images.json and dashboard.json with their matching binaries. The machine folder in this repository contains the release manifests for comparison. A compiler change can alter the binary hashes and symbol addresses.

Launch game\Play.cmd for the reduced-flash opening. Press F3 to cycle the display filter. The optional Original-Flashes.cmd launcher contains intense flicker and repeated flashes. Quit with Esc to flush the battery save.

Use game\Source-Colors.cmd for the same opening and save slots with
15-bit sprites. Use game\Sprite-Viewer.cmd for a simultaneous comparison.
Left and Right change the sprite, F changes the backdrop and F3 cycles
the scanlines. In game\Battle-Viewer.cmd, use Up for a live comparison
against a moving background. In the field, open the main menu with E and
press R to switch sprite colors for this session.

### Package as a BootHush Cartridge (`.bhc`)

Use [tools/game.py](tools/game.py) to check pins, build and pack a self-contained
private `.bhc` cartridge (`private_media: true`) in `Builds/` outside Git, then
verify and test that closed archive headlessly:

~~~powershell
python -B tools/game.py doctor
$cart = Join-Path $run 'motherboard-2-1.2.0-dev.62.bhc'
python -B tools/game.py pack game --output $cart --build 62 --channel dev
python -B tools/game.py verify $cart
python -B tools/game.py test $cart
~~~

## Run the tests

Use new evidence folders for each run. These checks use generated fixtures, scheduled input or offline measurements and leave your normal game saves alone.

~~~powershell
cmake --build native --target boothush_board_api boothush_board_api_test boothush_pce_test boothush_board_activity_test boothush_board_scheduler_test boothush_board_look_test boothush_board_window_test
ctest --test-dir native -R '^(board_present|board_public_api|board_activity|board_scheduler|board_look.*|machine_.*|pce_video)$' --output-on-failure
python -B port/verify_title.py $rom measurements/snes/trace
python -B port/test_title_motion.py game checks/title-motion
python -B port/test_pcm.py game checks/pcm
python -B port/test_score.py $rom
python -B port/test_soundtrack.py game $rom checks/soundtrack
python -B port/test_expression.py $rom checks/soundtrack/credits/trace.jsonl
python -B port/test_audio_handoff.py game checks/audio-handoff
python -B port/test_stone_menu.py game checks/stone-menu
python -B port/test_display.py game --hidden-test native/boothush_board_window_test.exe
python -B port/test_walk.py game checks/walk
python -B port/test_field_fades.py game checks/field
python -B port/verify.py game checks/gameplay
python -B port/test_destinations.py game checks/places
python -B port/test_night.py game checks/night
python -B port/test_route.py game checks/route
python -B port/test_homecoming.py game checks/homecoming
python -B port/test_choices.py game checks/choices
python -B port/test_sunrise.py game $rom checks/sunrise
python -B port/test_atlas.py $rom --cc clang
python -B port/test_grass.py game checks/grass
python -B port/test_sprite_order.py game checks/sprite-order
python -B port/test_foreground.py game $rom checks/foreground
python -B port/test_sprite_depth.py game $rom checks/sprites
python -B port/test_sprite_opening.py game $rom measurements checks/sprite-opening
python -B port/test_gallery.py game $rom checks/gallery
python -B port/test_raster.py game checks/raster
python -B port/test_battle_motion.py game checks/battle-motion
python -B port/test_giant.py game checks/giant
python -B port/test_station.py game checks/station
python -B port/test_highway.py game checks/highway
python -B port/test_twoson.py game checks/twoson
python -B port/test_townmap.py game checks/townmap
python -B port/test_bike.py game checks/bike
python -B port/test_road_raster.py game checks/road-raster
python -B port/test_melody.py game checks/melody
python -B port/test_paula_raster.py game $rom checks/paula-raster
python -B port/test_paula.py game checks/paula
python -B port/test_threed_raster.py game $rom checks/threed-raster
python -B port/test_threed.py game checks/threed
python -B port/test_saturn_raster.py game $rom checks/saturn-raster
python -B port/test_saturn.py game checks/saturn
python -B port/test_fourside_raster.py game $rom checks/fourside-raster
python -B port/test_fourside.py game checks/fourside
python -B port/test_dalaam_raster.py game $rom checks/dalaam-raster
python -B port/test_dalaam.py game checks/dalaam
python -B port/test_scaraba_raster.py game $rom checks/scaraba-raster
python -B port/test_scaraba.py game checks/scaraba
python -B port/test_lumine_raster.py game $rom checks/lumine-raster
python -B port/test_lumine.py game checks/lumine
python -B port/test_finale_raster.py game $rom checks/finale-raster
python -B port/test_finale.py game checks/finale
python -B port/test_sharks.py game checks/sharks
python -B port/test_launchers.py game checks/launchers
python -B port/test_cartridge.py game checks/cartridge
python -B port/test_checkpoints.py game checks/checkpoints
python -B port/test_file_style.py game checks/file-style
python -B port/test_shops_and_flavors.py game checks/shops
python -B port/test_fast_suite.py game $cart measurements/snes/trace checks/fast-suite
python -B port/test_world_services.py game $cart checks/world-services
~~~

The title test compares decoded art and palettes with the reference before display conversion. The PCM test checks guest DAC writes against the cartridge and verifies their timing across a Z80 bank boundary. The walking test navigates to Mom from the first-night shortcut. The atlas test checks map and door data.

### Play the source and port together

Use the same US ROM, development cartridge and host as above. The live
runner builds with `snes/build.py`. You can also build just the adapter
using `python -B snes/build.py --only live`. For an existing checkout use
`--core PATH_TO_LAKESNES --out PRIVATE_DIRECTORY` to keep binaries outside
Git. The runner never becomes part of the cartridge.

~~~powershell
$pair = Join-Path (Split-Path $run) "dual-$([guid]::NewGuid())"
python -B port/test_dual.py $cart $rom snes/live.exe "$pair/opening" --opening
python -B port/test_dual.py $cart $rom snes/live.exe "$pair/night"
python -B port/test_dual.py $cart $rom snes/live.exe "$pair/sampled" --stride 6
python -B snes/test_live.py snes/live.exe $rom "$pair/source-check"
~~~

The first test compares all 3,552 frames of the no-input opening. The
second drives both guests from a cold boot through naming, the Onett pans,
the meteor and the first steps in the bedroom. `source.csv` and `port.json`
translate the same presses into the two controller formats. The source
sends video and audio directly to BootHush. Original lighting keeps the
comparison reproducible. No window opens. `--stride 6` checks every sixth
picture, executes all intervening instructions and skips audio analysis.
Each scene has its own error limit. Fixed frame ranges cover the last
confirmation fade, all three pans and the moment of impact. The runner
never searches for a better alignment. A failed picture check identifies
the scene, its mean error and the worst port frame in that scene.

Inspect `summary.json` for speed, digests and agreement. `manifest.json`
has every segment, worst frame and final position. The RMS metric compares
audio levels per frame. A correlation near one alone cannot prove that
two tracks sound the same. The source and the custom board diverge in
later gameplay. The separate test below covers the complete port campaign.

### Verify a continuous New Game

Use the new game folder and the cartridge made from those exact images.
Keep the board library, executable, SDK and dashboard labels from one build.
The test uses a fresh private evidence folder outside the source directories.
The native opening comparison keeps the audio mix in memory and writes
its measurements without a PPM sequence. The previous capture mode required
roughly 800 MiB for the same opening.

~~~powershell
$evidence = Join-Path (Split-Path $run) "campaign-$([guid]::NewGuid())"
python -B port/test_playthrough.py game $cart measurements/snes/trace $evidence --jobs 4
Get-Content (Join-Path $evidence 'summary.json')
~~~

1. The controller uses the board API to start the same reduced-flash opening
   as Play.cmd. It reads the atlas and guest state to plan movement. It uses
   only controller input after selecting the launch mode. The test checks
   all 83 story stages in order, four prayers, the last page indicator and
   the actual text tiles in Genesis VRAM. No save, chapter start or R button
   is used. E is permitted only during the opening and file setup.
2. The SDK verifies the private archive and resolves its hardware. The
   separate headless comparison uses original lighting and `--compare-snes`
   with `--snes-audio` for the first 3,552 frames. It checks the opening,
   publisher screens, dissolve, station, letters and title against the
   offline trace. The audio statistic compares frame RMS envelopes. These
   measurements cover the opening only.
3. The native `--verify-suite` run replays the entire controller recording
   from power-on with `--warp-idle --idle-labels ... --skip-media`, alongside
   14 independent chapter launches. The game must consume all scheduled
   inputs and reproduce the ending in RAM, the save bank and video memory.
   The replay has a 600-second host limit. Each chapter check has 30 seconds.

`recording.json` contains controller timings and milestones. `buttons.json`
contains the replay input. `suite.json` uses paths relative to the mounted
cartridge. `suite-report.json`, `comparison.json` and `summary.json` retain
the results. To repeat the replay without planning the walk again, choose a
new evidence directory and append `--recording PATH_TO_PREVIOUS_RECORDING`.
The images and board library must match. The controller time in this mode
comes from the original recording.

### Field priority

The 68000 sorts field poses by ground Y when publishing the Genesis sprite
table. Equal depths keep submission order. Every piece of a pose uses its
owner's anchor, so a change in facing, animation or top padding cannot split
a car or change the order of two actors. Cache slots stay in draw submission
order. Shadows sit below the cast. Menu and battle sprite lists stay separate.

The last 3 KiB of each 32 KiB tileset hold a tile index and a dictionary
of 8-row foreground masks. These use the source upper layer's nonzero
pixels, including both axes of reflection. The low bit of the source
collision cell beneath a pose determines which side of scenery it is on.
Only a pose on the far side sets bit 12 of the paired Y word to request
occlusion. This keeps the top of a hat visible on the near side of a fence. The mixer reads
the masks at VDC byte offsets `0x9400` and `0x9800`. This requires the
BootHush revision in the lock. The board definition and RAM sizes are unchanged.

The field renderer uses the tallest imported pose to decide how far below
the screen to search. This lets the renderer find a sign even when
only its top row is on screen.
`test_sprite_order.py` compares the same five rows of two signs as the
camera moves, including a Twoson sign across a 256-pixel map cell boundary.
It also identifies the winning sprite at each distinguishable overlap.
`test_foreground.py` verifies
the mask table and compares actual pixels with the field and pose from
the supplied image. Both tests exercise RGB555 and RGB666.

### Check the grass animation

`atlas.py` builds the poses from pairs of 8-pixel tiles in five outdoor
tilesets. The tips move up to three pixels and the roots stay on the
original row. Slots 800 through 927 hold 32 phases, each with a normal
and a reflected pair. The builder checks for overlap with reflected
art and the foreground masks. The 68000 chooses a phase by world
position and updates only the VDC patterns that change every tenth
of a second. A tree or fence that cuts a tuft in half leaves it still.

`test_grass.py` checks the name table, pattern bytes and rendered pixels
in six outdoor scenes and a bedroom. It also opens and closes the menu
in Onett to confirm the wind pauses and resumes.

### Verify sprite color depth

The updated BootHush mixer implements paired sprite colors in local `boothush/docs/machine-player.md#paired-sprite-colors`.
The v18 board definition and donor memory sizes stay the same. A standalone machine
file describes the wiring and requires the matching inventory lock, guest images
and mixer implementation to run the game.

| Cartridge offset | 68000 address | Contents |
| --- | --- | --- |
| `0x0b8000` | `0x6d8000` | Jeff, Sky Runner, Saturn Valley, Belch's Base and Milky Well poses & scripts (`saturn.bin`) |
| `0x0c0000` | `0x6e0000` | Dusty Dunes, Fourside, Moonside and Monotoli Building poses & scripts (`fourside.bin`) |
| `0x0c4000` | `0x6e4000` | ROM items, 66 shops, 54 clerks, 8 hotels, 17 phones, 21 ATMs, 19 medics, 6 hint shops & 5 window flavors (`shops.bin`) |
| `0x0c8000` | `0x6e8000` | Winters, Summers, Dalaam, Prince Poo and Fourside Sewers poses & scripts (`dalaam.bin`) |
| `0x0d0000` | `0x6f0000` | 68000 read-only tables and strings split from boot ROM (`rodata.bin`) |
| `0x140000` | `0x760000` | Day and night field palettes by sector, followed by tone data for the two sets of actor tiles |
| `0x180000` | `0x7a0000` | Enlarged tiles and corresponding tones for the sprite viewer |
| `0x1b8000` | `0x7d8000` | Officer and roadside actors with paired tones, plus road/Twoson dialogue strings |
| `0x1c0000` | `0x7e0000` | Bicycle cels, paired colors, shop text and bell tables |
| `0x1c4000` | `0x7e4000` | Overlay 5×7 font tiles (`font.bin`) |
| `0x1c5000` | `0x7e5000` | Giant Step climbing and patrol sprites with paired tones (`giant.bin`) |
| `0x1c8000` | `0x7e8000` | Lilliput Steps / Chaos Theater / Threed poses, all 8 Sound Stone melodies and scripts (`threed.bin`) |
| `0x1d4000` | `0x7f4000` | Scaraba, Pyramid, Deep Darkness, Tenda Village and Pink Cloud #6 poses & scripts (`scaraba.bin`) |
| `0x1d8000` | `0x7f8000` | Lumine Hall #7, Lost Underworld and Fire Spring #8 poses & scripts (`lumine.bin`) |
| `0x1dc000` | `0x7fc000` | Magicant, Cave of the Past, Phase Distorter and Giygas finale poses & scripts (`finale.bin`) |
| `0x620000` | `0xf20000` | Fifty-five encounter battle table, sprites, tones, tile maps, palettes and waveforms (`battle.bin`) |

The field importer keeps the original four-bit palette indices. Two
source rows differ only at transparent index zero, so seven sprite slots
cover the field cast. The guest converts and uploads each palette row
when it is first needed, then reuses it until the local lighting
changes or another scene writes to that slot. The Genesis supplies the upper three bits per
channel for slots 0 through 2. The VCE supplies the lower three bits and
both halves for slots 4 through 7. Genesis palette 3 remains available for
the interface.

For each five-bit source channel `c`, the guest writes `(c << 1) | (c >> 4)`.
The upper five bits recover the source value exactly. A separate two-bit
tone map costs 16 bytes per 8 by 8 tile in TurboGrafx-16 VRAM. The importer
measures runs of similar colors in the artwork and assigns each pixel a
change of 0, -3, -1 or +2. The mixer adds the change to each channel,
clamps at 0 and 63 and applies the scene gain. The added shading stays
fixed to each pose. A palette has up to 15 opaque indices with four tone
choices each. The 262,144 possible RGB666 values describe the full color
space. The importer generates the extra shades from the original art.

Work RAM byte 50 selects initial sprite precision. A value of 1 sets
VCE register 7 to `0xb1` for RGB555. The default uses `0xb2` for RGB666.
Work RAM byte 48 set to 5 launches the sprite viewer. It displays the
same enlarged tiles on each side and sets bit 14 in the left sprites'
marked Y words to bypass tone reads and select RGB555. The palette
selection and tile indices agree across both views.

`test_gallery.py` checks both halves of all 21 comparisons,
including the per-sprite precision override, navigation, backdrop
changes and both directions of the field menu switch.
`test_sprite_opening.py` replays the opening twice with the same inputs.
It checks the naming previews, confirmation, flyovers, bedroom and
four samples from the exit fade against the build references. The
two runs must agree on save data, game state and audio.

`test_sprite_depth.py` compares board output with independently calculated
colors for Ness by day and night, five NPCs and all fifty-five encounters. It
checks every visible sprite pixel at full brightness, compares uncovered
battle pixels with a background-only capture, and tests the Up switch
on Starman Junior. The file `checks/sprites/sprite-depth.json` reports
opaque pixels, distinct colors in each mode, pixels with a nonzero tone
and pixels outside the expanded RGB555 levels. The last two counts can
differ because expanding six bits to eight can also change rounding.

### Verify the battle renderer and Giant Step

Use the BootHush tree prepared above. The machine and inventory are unchanged. This release
uses the new paired raster tables in local `boothush/docs/machine-player.md#paired-raster-tables`.
The two maps and row tables live in donor VRAM. Only the guest knows
about the game-specific effect definitions. The Genesis handles sprite
positions, priority and the command plane. Marked sprites also use the
paired color path described above.

The importer translates 55 encounters into the two tile formats. The 68000
runs the velocity and acceleration tracks in wrapping 8.8 arithmetic. It sends
the primary wave to HuC6280 RAM at `$1000` once per scene. Each tick, video
job 6 streams 224 pairs to the VDC at word address `$7C00` while the 68000
writes the Genesis table. Both use 8.8 row phase, including fractional
frequencies. The guest waits for both tables before publication.

Each animated pen indexes a shared ramp of paired VCE and CRAM words.
The importer rounds each RGB555 channel once before splitting it between
chips. Subticks sample between successive keys, including wraparound, and
the original key times never move. Original mode holds each key and
alternates the distorted axis in two-layer scenes. Sound Stone retains its
original palette steps. Work RAM byte 56 set to 1 forces stepped colors
independently of distortion for the frozen source comparisons.

The raster regression uses independent SHA-256 sequences from the pinned
Phase Distorter C++ layer sampler. It compares 180 consecutive 320 by 240
diagnostic frames in each of 10 enhanced and 4 alternating scenes. The
enhanced reference disables only the alternating offset publication gate.
The native 256 by 224 sampling domain, RGB5 blend and source letterbox
remain intact. These are isolated background tests, excluding game
windows, enemy sprites, scanlines and video compression. A diagnostic
value of 10 through 19 at work RAM byte 48 selects a clean viewer scene.
Add 10 to select alternating mode. Normal launcher values are 3 for Giant
Step, 4 for the battle viewer, 5 for the sprite viewer, 6 for the road
and 7 for Twoson, 8 for Happy-Happy, 9 for Lilliput Steps & Threed and 30 for Saturn Valley & Master Belch. For indices 0 through 39 use 80 + index for Enhanced or
120 + index for Original. For indices 40 through 54 use 160 or 200 plus
the index minus 40, respectively. The older 10..29 and 40..79 ranges remain unchanged.

### Onett police station and Twoson

The 68000 handles the escort and encounter scripts. Its station checkpoint
is the next round. Work RAM bytes 24 and 25 report the visible HP counter
and the damage target in combat. Plane A uses font slots 10 to 12 for the
rolling digits. The target can reach zero before the visible counter.
Winning stops the countdown. Losing restarts the current station round.
The optional checkpoint launchers start with estimated levels and supplies.

The US script and movement tables supply the dialogue and path anchors.
Walk timing, retry checkpoints and the command menu are adaptations.
The southern gate checks the same story state as the roadblock actors.
Twoson has an independent map bank. Save byte 230 tracks the bicycle.
Byte 231 tracks visits, dreams, Apple Kid and the Receiver phone.
The prior 230 bytes and the opening names at 240 retain their layout.

The 192 KiB Super System RAM holds the Happy-Happy / Paula chapter bank
(`paula.bin`: 80 actor poses with paired tones plus 33 decoded US ROM scripts)
through offset 0x1efff, night palettes at 0x1f000 and the zone table at 0x2b000.
Battle metadata, raster and sprite data (`battle.bin`, 55 encounters) live in cartridge
ROM at `0x620000` (68000 `0xf20000`), below the soundtrack at `0x6c0000`. The Lilliput Steps, Chaos Theater and Threed bank
(`threed.bin`, including decoded Sound Stone melodies #1–#3, linked multi-piece Tour Bus
poses, patrols, Boogey Tent actors and 20 US ROM scripts) lives at `0x1c8000` (68000 `0x7e8000`),
and the Jeff / Saturn Valley / Belch's Base / Milky Well bank (`saturn.bin`) lives at `0x0b8000` (`0x6d8000`).
Save bytes 232 through 239 (`0x5f00e8..ef`) record Paula, Threed and Saturn chapter state,
and unused low bytes `0x5f0020..23` (below the lowest EarthBound present NPC 1407 at `0x5f00cf`)
record Jeff's HP, Bottle Rockets and EXP while keeping all chapter saves within 256 bytes.
Work RAM bytes 24..27 and 31..32 report Ness, Paula and Jeff's triple rolling HP reels
using Genesis Plane A font slots 10..12, 13..15 and 16..18; bytes 28..30 and 33 expose Threed flags,
active Sound Stone melody, Saturn flags and Master Belch's Fly Honey state.

The station background restarts its waveform every 480 ticks. The raster tests
verify the restart, continuous scrolling, dual-layer vertical/horizontal waves
and Carpainter's 8.8 fractional vertical wave directly against the US ROM.
Work RAM byte 48 set to 8 launches **Happy-Happy.cmd** in Burglin Park; value 9 launches **Lilliput-Steps.cmd** outside Lilliput Steps Cave; value 30 (`0x1e`) launches **Saturn-Valley.cmd** beside Jeff's crashed Sky Runner.

The Giant Step test starts at the shack, walks the route, fights the boss,
plays back the first melody, reloads a save, returns to Onett and tests the
two patrols. The separate audio test measures all nine notes and replies.
The melody importer reads the score before generating the two CPU images.

To reproduce the demonstrations in a fresh capture directory, use the
commands below. Budget approximately 12 GB for each set of intermediate
frames. Large MP4s automatically receive a separate share copy.

~~~powershell
python -B port/record_sprites.py game checks/movies sprites.mp4
python -B port/record_road.py game checks/road-movie twoson.mp4
python -B port/record_paula.py game checks/paula-movie paula.mp4
python -B port/record_threed.py game checks/threed-movie threed.mp4
python -B port/record_saturn.py game checks/saturn-movie saturn.mp4
python -B port/record_raster.py game checks/movies battles.mp4 viewer
python -B port/record_raster.py game checks/movies giant-step.mp4 giant
python -B port/record_rpg_features.py game checks/rpg-movie rpg-features.mp4
python -B port/record_tactical_combat.py game checks/combat-movie tactical-combat.mp4
~~~

To regenerate the public-safe synthetic animated GIFs shown in [README.md](README.md) (`docs/assets/opening-marks.gif`, `window-flavors-and-reels.gif`, `hardware-split-live.gif`) using only owner-authored marks and the MIT font (zero ROM assets), run:

~~~powershell
python -B tools/render_readme_demos.py
~~~

### Gameplay transitions

Use the shared scene_change() in port/transition.h before replacing either
chip's visible data. Both land() and fight() already do this. The main loop
reveals the destination after the map, sprites and UI are complete. Further
transfers within that update stay at black until the final scene is ready.
Hold normal controls and game logic steady during the 12 ticks on each
side. The mixer presents at 60 Hz and the audio workers receive 30 tags per
second. The time spent loading at black depends on the scene.

The field fade test checks all RGB channels of the captured frames against
the nearest fully lit frame. It also checks that opening and closing the
menu leaves the field at full brightness. To record a 60 Hz demonstration
with the dashboard, run the following command in a new output folder.

~~~powershell
python -B port/record_field.py game checks/field-movie field.mp4
~~~

### Reproduce the morning chapter

The chapter starts with the normal controller overlay at work RAM byte 48
set to 2. Existing files with story value 10 resume on the same route.
Values 11 through 15 track the farewell, Sound Stone, morning, photo and
map. Save word 15 also tracks borrowing the map before the photograph.

The 68000 builds both tile maps from the atlas. The new cartridge ranges
start at guest addresses 0x650000 for the dawn tiles, palette and camera
and 0x660000 for the map and navigation strips. Both fit inside the same
9 MiB guest image. The 240-tick pan alternates audio updates and scroll
updates. Selector 3 updates both acknowledgments and the scroll without
advancing either music sequence. The sunrise test independently computes
all 240 expected images from the cartridge and compares each captured pixel.

To record a continuous walk from the post-battle checkpoint to the library
at 60 Hz, allow about 13 GB for intermediate files and run the command below.
It uses ordinary movement and conversation controls. It also produces a
smaller video if the first file exceeds 19.8 MB.

~~~powershell
python -B port/record_homecoming.py game checks/morning morning.mp4
~~~

### Compare the fade curves

Use a three-card build such as dev.9 in `previous` to check the new
five-card opening. Each build runs the opening and Onett at 60 Hz.
Allow 6 GB for captures and video export. The check compares each
returning logo with its original artwork at full brightness, verifies
the new marks against the indexed sources and measures the title colors.

~~~powershell
python -B port/test_fades.py previous game checks/fades --five-cards
python -B port/compare_fades.py game/boothush.exe checks/fades comparison.mp4 --intro
~~~

For historical three-card comparisons, omit `--five-cards`. Add
`--render-reference released` to check every frame against a separate
reference build with matching artwork.

The comparison movie plots the brightest channel during the logos and
counts distinct RGB colors per frame during the title. Omit `--intro`
for the longer sequence of fade comparisons, including the Onett flyover.

The test compares fixed time windows. It counts distinct values of the
brightest R, G or B channel in each frame and measures the largest change
in frame-average luma. The report includes both curves. The measurements
use published pixels before scanlines and compression. The comparison
movie shows selected real-time excerpts and uses the new build's audio.

The publisher cards share the original 658-tick window. Each card comes
up over 28 ticks and fades out over 29. The next pair of tile maps loads
during five black ticks. The VCE and VDP gains reach 116 and 242 on the
three original marks, preserving the gray pedestal. The two new marks
use 227 and 28 to resolve the finer color steps against black.
`port/marks/` holds the [indexed artwork and its provenance](port/marks/README.md).
`marks.bin` starts at cartridge offset `0x050000` (68000 address `0x670000`).

The HuC6280 scales each logo's two gains and calculates the station and
Giygas ramps, staggering the dissolve thresholds by half a step. At the
title, the 68000 sends 96 RGB colors per tick and positions the sprites.
The HuC6280 packs them into 192 palette words for the 68000 to upload.
The letters use four RGB666 banks for 56 interior shades. The main
reflection runs from tick 2856 to 2910, one new step per 60 Hz tick.
The RGB555 background softens the corners of the halo by up to two
palette steps. Its 186-tick pulse starts at tick 3306 and repeats on
the quick title. The classic modes retain their original title frames.

### Record the opening

~~~powershell
python -B port/record_intro.py game checks/intro intro.mp4
~~~

The script schedules a continuous playthrough from power-on, pairs game samples with the matching dashboard frames and encodes the result. The game occupies the left 4:3 region of the 16:9 image. Scanlines apply only to the game. The panel shows emulator activity, including the number of distinct memory addresses loaded or written. Live paint rates are unavailable during a headless capture.

The custom board player and dashboard screenshot accept --scanlines off, --scanlines soft or --scanlines strong. The offline --board-present command also accepts the filter. It emits binary BGR0 frames on stdout. Use the recording script or a binary pipe when saving them.

## Inside the port

| Device | Work |
|---|---|
| Genesis 68000 | Game logic, naming, scene timing, sprites and input |
| Genesis VDP, VRAM and CRAM | Actors, text, windows, overlays and colors |
| Genesis Z80A, SRAM and YM2612 | Banked opening samples and later FM sequencing |
| Genesis SVP and DRAM | Rotated interaction point and sprite cache |
| Genesis cartridge and work RAM | Program, opening assets, live state and mailboxes |
| HuC6280 and local RAM | Opening fades and title palette packing, camera scroll, button sounds, wavetable music and acknowledgments |
| HuC6270, HuC6260 and VRAM | Scrolling background, battle tiles, paired palettes and sprite tones |
| Arcade RAM, Super System RAM and CD work RAM | Field, actors, dialogue, encounters, nighttime colors and saves |

## Music and audio checks

The opening importer filters the original audio and folds it to 8-bit
mono. The Z80 writes a sample to the YM2612 DAC every 228 cycles for most
cues (15.7 kHz), or every 360 cycles for file selection, naming and the
attract reel (9.94 kHz). This fits a 23.45-second file menu introduction
and 20.31-second repeat, plus a 90.72-second naming loop. Build with a
fresh measurement cache if an earlier run has incomplete audio or different
inputs. The menu captures stop sending buttons after the transition.

`score.py` decodes the original music packs. `arrange.py` writes the map,
battle and result tables and note sequences into the 256 KiB window at
cartridge offset `0x6c0000`. The 68000 dispatches rows at 30 Hz. The Z80
drives three YM2612 FM channels, the DAC and SN76489 noise. The HuC6280
supplies five wavetable parts and a channel for effects. Use the BootHush
revision in `project.lock.json` or newer for HuC6280 waveform uploads.

`timbre.py` decodes the source instruments' BRR data. `patches.py` measures
the attack and sustained sound separately, fits the FM operator ratios and
modulation, and generates 32-step waves for the HuC6280. The guest changes
level, pitch and FM tone as each note plays. Five 32 KiB pages hold short
samples for percussion and other sounds without a loop. The Z80 mixes two
variable-rate samples through one DAC at about 8 kHz. When more hits start
on the same tick, the two loudest take priority and the SN76489 supplies a
noise accent. The soundtrack stays inside the existing 9 MiB cartridge.

The exporter measures how a recorded attack settles into its loop at the
median written pitch for that instrument. It checks the first four audio
updates for a pitched attack that differs consistently from a stable loop.
When present, the difference is added to the written pitch curve on both
sound chips. Held notes follow source gain
changes on the 30 Hz clock. A zero-gate row changes gain without resetting
the phase, patch or pitch curve. `test_expression.py` checks silent starts,
ties and a staff-roll fade. Scroll-only battle tags acknowledge the frame
inside the Z80 sample loop. `test_soundtrack.py` checks the longest gap
during active sample playback in both Runaway Dog and Frank.

Some high notes in the Runaway Dog fill exceed the source DSP's 14-bit
pitch range. For looped notes without scripted bends or vibrato, the
exporter applies the cartridge driver's pitch table and register wrap.
The test reads back both chips' pitch writes and checks that the low
answer reaches 110 Hz and continues into the following rest. Very low
rates are limited by the hardware. The lowest HuC6280 tone is about 27 Hz.

The mix is mono. FM tone, pitch motion, sample tails and volume envelopes
approximate the source. The board does not reproduce the SNES DSP's stereo
echo or every scripted change during battle.

`test_score.py` reads all 191 source slots and compares Sound Stone notes
with the dedicated melody importer. `test_soundtrack.py` reads the current
song from work RAM byte 55, checks both chips' stems, measures pitch and
timing at YM2612 key-on, and checks victory, defeat, retry and menu timing.
`test_audio_handoff.py` checks the return from PCM to sequenced music.
`test_stone_menu.py` inspects the six score pages on both sound CPUs while
cycling through complete and partial saves. The campaign replay also checks
that the staff roll is playing on the credits screen.

### Compare arrangements with the original audio driver

After `test_soundtrack.py`, use the same private captures and the optional
[isolated music helper](snes/README.md#isolated-music-reference). From the
private source export, run the following with fresh output directories.

~~~powershell
python -B snes/build.py --only music --core snes/LakeSnes --out checks/music-driver
python -B port/test_arrangements.py $rom checks/music-driver/music.dll checks/soundtrack checks/arrangements
~~~

On Linux use `music.so`. The test aligns the first audible attack once per
excerpt, without stretching time. It measures 12 seconds from each of eight
songs in 28 one-third-octave bands using 160 ms windows every 40 ms. It
compares the overall frequency balance and how it changes over time after
normalizing total energy. It also checks two guest traces for waveform
uploads and DAC timing. The isolated reference omits in-game sound effects.
These measurements catch regressions and leave the WAV files for listening.
The game uses neither the reference library nor the recordings.

The SNES tools are only needed for building and comparison. See paired video in local `boothush/docs/machine-player.md#paired-video` and CPU profiling in local `boothush/docs/idle-profile.md` for the emulator contracts.

The source adapts [TheRunaway5's Phase Distorter](https://github.com/TheRunaway5/Phase-Distorter/tree/d6b5802b4e6fec5c1f3c6781e31037d299870e24). The setup script uses the BootHush and LakeSnes revisions in `project.lock.json`. Keep the bundled license notices with the code.
