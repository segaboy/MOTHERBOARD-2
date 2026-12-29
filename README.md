<p align="center">
  <img src="docs/assets/motherboard-2.png" width="820" alt="MOTHERBOARD 2">
</p>

<h2 align="center">Two 16-bit consoles. One motherboard. Zero SNES silicon.</h2>

<p align="center">
  <strong>A complete playable <em>EarthBound</em> port running across a paired Sega Genesis × TurboGrafx-16 mainboard</strong><br>
  By Stingfeld &nbsp;·&nbsp; Powered by <a href="https://github.com/segaboy/boothush">BootHush</a>
</p>

<p align="center">
  <a href="BUILD.md"><strong>Build &amp; Package (.bhc)</strong></a> &nbsp; / &nbsp;
  <a href="port/README.md">Player Guide</a> &nbsp; / &nbsp;
  <a href="machine/Phase-Distorter.bhm">Board Spec</a> &nbsp; / &nbsp;
  <a href="#who-owns-what-genesis--turbografx-16">Hardware Split</a> &nbsp; / &nbsp;
  <a href="#the-complete-campaign">Full Campaign</a>
</p>

---

**What if Sega and NEC had joined forces in 1995 to bring *EarthBound* to a single hybrid console — and pushed it past the original 16-bit hardware?**

**MOTHERBOARD 2** boots an entire playable *EarthBound* campaign — from Ness's bedroom on meteor night through Onett's Sharks and Mayor Pirkle, all **eight Sound Stone Sanctuaries**, all **four playable Chosen Heroes**, Magicant, the Phase Distorter Mark II, and **Giygas's 4-Prayer Climax** — on a single virtual motherboard uniting a **Sega Genesis** (Motorola 68000, VDP, Z80A, YM2612) and a **TurboGrafx-16** (HuC6280, HuC6270 VDC, HuC6260 VCE, PSG) with **zero SNES emulation at runtime**.

> **v1.2.0 · Complete Playable Campaign + Portable BootHush `.bhc` Cartridge · Windows x64**  
> Bring your own US *EarthBound* cartridge image to [build the game](BUILD.md). This repository holds the guest code, board definition, cartridge packager, tests and verification scripts. All ROM data, derived builds, saves and `.bhc` cartridges stay private on your machine.

---

## Why this port is special

The opening gives **BootHush** and **Stingfeld** their own spots between
APE and HALKEN. The TurboGrafx-16 CPU handles the five logo fades and
packs colors for both video chips. Watch the reflection travel up and
back down the 18-bit lettering in 54 steps over 0.90 seconds. A softer
reflection follows as the rounded yellow halo settles into a slow pulse.

### 1. Two consoles, one sunrise — and buttery 60 Hz paired-gain fades
Watch the sun rise over Onett. The **Genesis VDP** draws the town at night while the **TurboGrafx-16 VDC/VCE** brings in warm morning light. At the exact midpoint of the four-second pan, the Genesis quietly swaps in its daytime palette while its layer is invisible — so it literally takes **two rival 16-bit consoles** to get Ness out of bed.

Across the entire playable game, every doorway, teleport, battle transition and escape uses **13-step 60 Hz paired-gain fades (200 ms each way)** instead of coarse stepped palette cuts. Both video chips scale cleanly at 60 Hz with zero mid-transition palette tearing, while **Classic-Fades.cmd** and **Original-Flashes.cmd** remain available for side-by-side historical comparison.

<p align="center">
  <img src="docs/assets/opening-marks.gif" width="760" alt="BootHush and Stingfeld opening marks driven by paired 60 Hz TurboGrafx-16 VCE and Genesis VDP gains">
</p>

### 2. Sprite shading with 8× the color space (**18-bit RGB666 · 262,144 colors**)
The SNES hardware palette offers 5 bits per channel (**32,768** colors). BootHush's paired mixer combines two 3-bit channels across the Genesis and TurboGrafx-16 to deliver **6 bits per channel (262,144 RGB colors)** while keeping every original SNES pixel silhouette untouched. A build-time 2-bit tone plane adds directional highlights and shadows to broad fills while keeping dark outlines razor-sharp:

![Fully lit sprite colors before filtering. Frank goes from 12 to 39, Pogo Punk from 12 to 36, Cranky Lady from 15 to 34, daytime Ness from 10 to 26, Captain Strong from 10 to 22 and Starman Junior from 7 to 20.](docs/assets/palette.svg)

Every single one of the **55 encounters** is pixel-verified in both 15-bit and 18-bit modes — **Frank** jumps from 12 to **39** colors, **Kraken** from 13 to **41**, and **Giygas (`128×128`)** from 13 to **43 distinct 18-bit shades**. Toggle **15-bit ↔ 18-bit** live in the field (`E → R`), in **Battle-Viewer.cmd** (`Up`), or side-by-side across 21 enlarged sprites in **Sprite-Viewer.cmd**.

### 3. Psychedelic battle backgrounds at 60 Hz
The **TurboGrafx-16 HuC6280** streams 224 row positions to the VDC while the **Genesis 68000** computes Plane B. Both finish before the board shows the frame. Between palette changes the game fills in the intermediate colors. Watch **Starman** in Battle Viewer. Its 28 color steps now span 112 smoothly changing frames in the same 1.87 seconds.

Press **R** during battle or in Battle Viewer to compare the original color steps with the smoother transitions. On two-layer scenes such as **Kraken** and **Starman Junior**, Original also alternates the distortion updates. Switching modes keeps the animation at the same point in its cycle.

### 4. Four playable heroes, 8-direction conga line, quadruple rolling HP reels & `SMAAAASH!!` crits
Recruit **Paula** in Happy-Happy Village, **Jeff** at the crashed Sky Runner, and **Prince Poo** after Mu Training in Dalaam. All four march in an 8-direction overworld conga line and fight together with **four simultaneous real-time rolling HP odometers** — turning amber on mortal damage so you can eat a snack (with **4-hero smart triage** in both field and battle!), rescue yourself with **PSI Lifeup** (Ness & Poo), halve incoming hits with Paula's **PSI Shield** or Jeff's **Defense Shower** (`Guard`, displaying a live **`[SHD]`** badge), let a **Teddy bear** (`80 HP`) or **Super plush bear** (`200 HP`, **`[TED]`** badge) physically absorb enemy attacks for zero damage until torn apart, inspect real ROM enemy stats & boss weaknesses with Jeff's **Spy**, or land a winning **`SMAAAASH!!`** critical hit, **PSI Starstorm**, or **Pray** before the counter hits zero. All **55 encounters** announce unique signature counterattacks (from *"Runaway Dog bit fiercely!"* and *"Frank swung a switchblade!"* to *"Kraken breathed hot fire!"* and *"You cannot grasp the attack!"*), battle menus dynamically switch to **`Lifeup` / `Shield` / `Guard`** when snacks run dry, and your custom File Select names carry through every hero prompt, level-up readout, **`PSI <Favorite Thing>!`**, and Mom's full-party home-cooked **`<Favorite Food>`** heal.

Walk north in Summers and watch the party turn around. Each character's
feet determine who stands in front. A car or a sign keeps all its pieces
together, and the TurboGrafx-16 map supplies the silhouettes that hide
characters behind trees and other foreground details. In Onett and Twoson,
the tops of tall signs come into view before their bases reach the screen.

Stand still on an Onett lawn and watch a breeze cross the grass. The tips
bend, spring back and settle as a smaller ripple follows. Each tuft keeps
its place in the wave as you walk. Look for it in Twoson, Happy Happy
Village, Threed, Saturn Valley and Magicant, too.

### 5. Music that follows the party

Listen for the pitched drums in Onett, the softer rolls in Twoson and the
sliding notes in the Runaway Dog fight. About five seconds into that fight,
listen for the low note that answers the lead. The build reads the US cartridge's
notes and instruments. It fits each sustained sound to Genesis FM operators
and a 32-sample TurboGrafx-16 waveform. The Z80 mixes two sampled hits at a
time, so a drum can ring through the next attack. Scrolling the battle
background leaves that drum running. The arrangement follows each sample's
attack and decay, and the quiet part under the staff-roll melody now fades
in on a single held note.

Seven sets of story flags select music by
map sector. The 55 encounters use 12 battle themes. With the result cues,
silence and staff roll, the score bank holds 83 song IDs. All eight Sound
Stone melodies have their own playback screen and can be replayed from
**Keepsakes**.

### 6. ROM-backed shops, town services, equipment, presents & all five window flavors
Walk into Onett's Drugstore, Burger Shop, Bakery (including **Skip sandwich** & **Skip sandwich DX** for real **2× automatic field dash** with live shop-header `Skp` countdown!), **Mach Pizza** (Twoson & Threed), Happy-Happy Village's self-service stand, Summers' Magic Tart cart, Magicant's pudding shop, or any of the **58 shopkeepers** across all **67 US cartridge shop inventories** to browse real items with authentic names, prices, smart **+Delta** upgrade previews, per-hero equip tags, custom Jeff rocket tags, live shop-header `Ted`/`Rk`/`Skp`/`HP`/`PP` indicators, and authentic ROM **HP heal previews & 4-hero smart-triage counter healing** across all food, drink, and medicine counters. Weapons and armor bought in shops, found in the **177 world presents** (tracked live as **`Gifts N/177`** in **Keepsakes**!), or dropped by enemies equip automatically onto eligible party members and boost real **Offense** and **Defense** in combat across all four heroes — and when **Jeff** is in the party, finding any of the **13 authentic ROM Broken Gadgets** (like *Broken laser*, *Broken harmonica* or *Broken bazooka*) repairs them on the spot into real weapons (*Laser gun*, *Baddest beam* `+98 Off`, *Gaia beam* `+125 Off`) or bonus Bottle Rockets, while **Bombs**, **Bazooka**, **Bag of Dragonite**, **Rust promoters**, **Sudden guts pills**, **Defense spray**, **HP-sucker**, **Piggy nose**, **Toothbrush**, **Stag beetle**, **Pharaoh's curse**, **Meteornium** (`+$2000` rare ore!), and **Teddy Bears** stock authentic ordnance, PP recovery, and party heals!

<p align="center">
  <img src="docs/assets/gadgets-and-tactics.gif" width="760" alt="Smart shop upgrade deltas, Jeff ROM broken-gadget repairs, 4-hero boss tactical weaknesses, and 177-present completion tracker">
</p>

Every classic *EarthBound* town service is live across the world: **14 town hotels, free regional inns, Hot Springs and Magicant rest spots** (from Hotel Onett through Saturn Valley & Tenda Hot Springs, Winters, Tenda Village, Magicant's Dream House & Mom) restore HP and PP with personalized morning greetings and **Jeff's Overnight Workshop** (`+1` tinkered Bottle Rocket when resting with Jeff!), **31 telephones** (wall phones, resort desk phones, Dalaam's Talking Rock & Magicant's phone) call Dad to save immediately, report exact EXP to next level, and deposit Dad's battle allowance alongside your updated total ATM balance, **22 ATMs** show live action dollar previews as you browse Withdraw/Deposit options between your wallet and Dad's bank account, **19 hospital doctors and healers** patch up the party, **6 Hint Shops** offer live contextual guidance (including Sound Stone `N/8` & `Gifts M/177` progress) — and every paid or free Hotel, Hospital, and Hint Shop displays a classic EarthBound **Service Fee & Cash window** (`$20 ($80)`, `Free ($80)`) right beside `>Yes   No` before you confirm! **19 world Stat Capsules & Rock Candy** grant a `+50 EXP` power surge & full party restore, **Tracy** restocks snacks via Escargo Express in daytime (and reports your live `Gifts N/177` & `Bank` status once stocked!), and when your snack bag runs dry, the field menu and battle commands dynamically switch to **PSI Lifeup** (Ness), **PSI Shield** (Paula & Poo), or **Guard / Defense Shower** (Jeff).

Your chosen EarthBound **window flavor** (**Plain**, **Mint**, **Strawberry**, **Banana**, or **Peanut**) is extracted from the cartridge and carries directly from File Select into every overworld dialogue box, menu, shop (`R` live flavor cycle + `"Flavor: ...!"` toast, `R Flv` footer, live `"Need $..."` shortfall hints, live `F Buy -> $<cash-cost>` post-purchase cash preview, live `(Have +N)` vs `(Owned)` equipment comparison, Broken-gadget fix stat previews, live `Sell 1/N snacks` counts + `F Sell -> $<cash+10>` post-sale prompt, and dynamic party-member shop headers showing the target teammate's name & stats), ATM (`<Hero> ATM` header, live `Total $<cash+bank>` combined net worth, live dollar previews + `-> Cash $<nc> Bank $<nb>` post-transaction balances, `R` live flavor cycle + toast & `R Flv` footer), **Party Status & Equipment screen** (`E → Status` or `E → Keepsakes → E`, displaying **all 7/7 custom File Select names** including custom Pet `Pet <King>`, live `Snk`/`Win` counts, Skip dash `Skp` countdown, `Bike!` indicator, Teddy Bear `Ted` guard HP or `Gft` present count, Sound Stone `N/8` progress, `PSI <Favorite Thing>`, `Fav <Favorite Food>`, and **`R` live Text Speed cycling** `Fast`/`Med`/`Slow`), **Keepsakes** (live Sound Stone `N/8` stars & fraction counter, live `ATM Card $B` balance & `Gifts M/177` tracker), interactive **55-enemy bestiary** (`E → Battle` with universal live ROM HP/Off/Def/EXP/**LV/Spd across all 55/55 enemies & bosses**, item-drop preview & exact ROM drop odds `1/128`–`100%`, boss `*` markers + custom-name tactical tips across **all 25/25 EarthBound bosses** including simultaneous drop odds + boss tips on Captain Strong & Master Barf, and `R` Boss quick-jump), **25-destination Teleport menu** (`Onett Area`/`World Town` live Region badge, live per-destination **landmark & service guides**, live **Sanctuary `[OK]`/`[  ]` & `Stone m/8  Gifts g/177`** atlas tracker, and `R` Regional Town quick-jump across all 13 world regions), **Sprite Gallery** (live `F Slate`/`F Light`/`F Black` backdrop indicator across all 21 dual-precision sprites), and battle / Battle Viewer (live **16-action Battle Command Cost, PP-Shortfall & Tactical Previews** as you browse commands across all four Chosen Heroes — showing weapon `Off+N`, `4 PP -> PSI <Fav>`, `Need 4 PP (2)` / `Need 8 PP (6)` low-PP warnings, `Pray (n/4) Giygas!`, `Rocket (N left)`, `8 PP -> Starstorm`, `5 PP -> Party +32`, `Free -> Halve hit` & `Boss: No escape!`, live **Turn Counter** `T1`/`T2`..., `E` live **Enemy Dossier** with ROM `EXP`/`$`/`LV`/`Spd`, boss tips, `Boss encounter (*)` badge, live `Dual-layer (VDP+VDC)` / `Single-layer (VDC)` hardware layer readout & drops with exact ROM drop odds `1/128`–`100%`, `Space` live flavor readout + boss `*`, combined **`[S+T]`** Shield + Teddy HUD badge, **`Wallet $<cash>  Wins <N>`** + winning turn `T<N>` + **`Next LV in N EXP`** post-battle summary, and **`SMAAAASH!! YOU WON!`** critical-finish victory banner), plus live **Field Menu** location & Sound Stone `Stone m/8` readouts in both Story Campaign and Free-Explore modes (with per-destination service guides in Free-Explore) — or cycle all five flavors live with **Left / Right**. Choosing **Slow** text speed in File Select — or toggling `R:Slow` live in **Party Status** — streams dialogue live with progressive typewriter pacing (`F` / `Space` finishes a page on demand), and all **7/7 custom File Select names** (Chosen Four, King the loyal pet dog, Favorite Food & Favorite Thing) carry through presents, Mom's home-cooked heal and King's greeting (in both Free Explore & daylight Story mode!), hotel mornings, Frank's full-party free rest, Hospital doctors & healers, field healing, combat, and the final **Chosen Four** credits roll.

<p align="center">
  <img src="docs/assets/window-flavors-and-reels.gif" width="760" alt="All five window flavor themes, Party Status equipment summary, rolling HP odometer in lethal amber, PSI Lifeup rescue and SMAAAASH critical hit">
</p>

### 7. Three real processors working in lockstep + live hardware telemetry
The original **256 × 224** picture fills a pixel-aspect-corrected **4:3** viewport on the left; the right quarter of the **16:9** frame renders a live **BootHush telemetry dashboard** charting non-idle cycle load on all three CPUs and unique bytes read/written across all 11 memory banks in real time (`F2` toggles the panel, `Page Up / Page Down` cycles pages, `F3` cycles soft / strong / off scanlines).

---

## Who owns what: Genesis × TurboGrafx-16

<p align="center">
  <img src="docs/assets/hardware-split-live.gif" width="780" alt="Live animated hardware split showing Sega Genesis 68000/Z80A/VDP and TurboGrafx-16 HuC6280/VDC/VCE feeding the 18-bit RGB666 paired mixer">
</p>

| Subsystem | Sega Genesis (`68000` / `VDP` / `Z80A` / `YM2612`) | TurboGrafx-16 (`HuC6280` / `VDC` / `VCE` / `PSG`) |
| --- | --- | --- |
| **CPUs** | **Motorola 68000 (7.67 MHz)**: Game engine, quests, 4-hero combat, rolling HP reels, Plane B distortion and palette timing<br>**Z80A (3.58 MHz)**: YM2612 FM music, SFX & banked DAC PCM | **HuC6280 (7.16 MHz)**: VDC distortion, field scroll, title colors & 6-channel wavetable PSG accompaniment |
| **Overworld & Fades** | All field sprites (heroes, 4-hero conga, NPCs, patrols), dialogue/menu windows, independent VDP gain ramp | Full 256×224 tiled world (`2 MiB` Arcade RAM), 18-bit sprite tone plane, independent VCE gain ramp |
| **Onett Sunrise** | Renders night Onett tiles → silently swaps daytime palette while invisible at the 2 s midpoint | Fades warm morning light layer in & out across the 4-second camera pan |
| **Battle Video** | Secondary distortion backdrop (Plane B), 18-bit enemy sprites (up to `128×128`), rolling HP UI & battle windows | Primary distortion backdrop (224 scanlines @ 60 Hz), paired RGB555 half-add precision & 2-bit sprite tone maps |
| **Audio** | **YM2612** plays three FM parts, Sound Stone leads and banked opening audio at 15.7 or 9.94 kHz. **SN76489** adds percussion. | **HuC6280 PSG** plays five wavetable parts, Sound Stone replies, sunrise harmony and effects. |
| **Storage & Saves** | **9 MiB virtual cartridge ROM** (`128 KiB` `.text` + `64 KiB` `.rodata` + chapter banks + `55`-encounter `battle.bin` + banked PCM) | **2 MiB World RAM**, **192 KiB Battle RAM**, **64 KiB battery-backed Save RAM** (`256 B` chapter saves / `2 KiB` 3-slot `Opening.bhs`) |

---

## The complete campaign

<p align="center">
  <img src="docs/assets/campaign-sanctuaries.gif" width="760" alt="Complete 83-stage EarthBound campaign across all eight Sound Stone Sanctuaries, Magicant, the Phase Distorter Mark II, and Giygas 4-Prayer Climax">
</p>

Start **Play.cmd**, select an empty file and choose **Yep** to begin. The [player guide](port/README.md) explains where to go between chapters. You can reach the last page of the credits by walking, riding lifts and vehicles, talking to people and fighting. The objective shortcut is optional. The chapter launchers keep separate saves.

The [dual playthrough](BUILD.md#play-the-source-and-port-together) runs the US cartridge and the port concurrently, using the same controller actions through the first walk in Onett. The comparison records scene-level error and the worst frame without saving raw video.

The [campaign test](port/test_playthrough.py) drives New Game through all 83 story stages, then replays the controller input against the packaged cartridge. It checks all four prayers and the actual **THE END ... ?** tiles in Genesis video memory. The [build guide](BUILD.md#verify-a-continuous-new-game) explains how to repeat it with a private copy of the game.

| Launcher | Chapter / Highlight |
| --- | --- |
| **Play.cmd** | Reduced-flash opening (publisher logos, gas station, moving title, 8 attract scenes, file select, Onett flyovers, meteor night). *Original-Flashes.cmd*, *Classic-Fades.cmd* & *Source-Colors.cmd* included. |
| **First-Night.cmd** | Wake up in Ness's bedroom, explore Onett at night with Pokey & King, meet Buzz Buzz and defeat Starman Junior. |
| **Homecoming.cmd** | Return Pokey & Picky, receive the **Sound Stone**, watch the **two-console Onett Sunrise**, snap the Fuzzy Pickles photo, and borrow the Town Map. |
| **Onett-Arcade.cmd** | Clear the Sharks (**Pogo Punk**) at the arcade, defeat **Frank Fly** and **Frankystein Mark II** back-to-back, visit **Mayor B.H. Pirkle** at City Hall for the **Key to the Shack**, and unlock Giant Step. |
| **Giant-Step.cmd** | Climb all four ropes, defeat **Titanic Ant** and record **Melody #1** on the Sound Stone. |
| **Road-to-Twoson.cmd** | Clear the 5-officer police gauntlet & **Captain Strong** with live rolling HP reels, then take the highway south. |
| **Twoson.cmd** | Rent the **Bicycle** (ring the bell with **F**!), invest in Apple Kid and collect the Receiver phone. |
| **Happy-Happy.cmd** | Face **Everdred**, erase the Iron Pencil Statue, deflect **Mr. Carpainter**'s lightning with the **Franklin badge**, and recruit **Paula** (2-hero party!). |
| **Lilliput-Steps.cmd** | Defeat **Mondo Mole** for **Melody #2**, free the Runaway Five at Chaos Theater, ride the tour bus through the Ghost Tunnel to Threed, and defeat **Boogey Tent** for the Jar of Fly Honey. |
| **Saturn-Valley.cmd** | Recruit **Jeff** at the Sky Runner (**3-hero party & triple rolling HP reels!**), feed **Master Belch** (`128×64` interlaced bubbling slime!) Fly Honey, defeat **Trillionage Sprout** and record **Melody #3** at Milky Well. |
| **Fourside.cmd** | Clear the Dusty Dunes Gold Mine (**Guardian Digger**), survive the Dept. Store blackout (Paula abducted!), shatter **Evil Mani-Mani** in neon **Moonside**, and rescue Paula atop the Monotoli Building (**Clumsy Robot**). |
| **Dalaam.cmd** | Defeat **Shrooom!** for **Rainy Circle Melody #4**, fly the Sky Runner to Summers, pass **Mu Training** to recruit **Prince Poo** (**full 4-hero conga line & quadruple rolling HP reels!**), defeat **Plague Rat of Doom** and record **Magnet Hill Melody #5**. |
| **Scaraba.cmd** | Sail past **Kraken** (`128×64` dual-layer!), raid the Pyramid (**Guardian General**), blast **Master Barf** (`128×64` dual-layer!) with **PSI Starstorm**, cure the Tenda tribe and defeat **Thunder and Storm** for **Pink Cloud Melody #6**. |
| **Lumine.cmd** | Defeat **Electro Specter** (`3,092 HP`) for **Lumine Hall Melody #7**, cross the Lost Underworld and defeat **Carbon Dog** for **Fire Spring Melody #8** — lighting up **all 8/8 Sound Stone Sanctuary icons & melodies**! |
| **Finale.cmd** | Awaken solo in **Magicant**, earn Flying Man's courage, defeat **Ness's Nightmare** (`+40` Max HP -> `184 HP`!), reunite all four heroes at the **Cliff That Time Forgot**, board the **Phase Distorter Mark II**, shatter **Giygas** (`128×128`, `9,999 HP`) via **Paula's 4-Prayer Climax**, and return home to Mom in Onett for the ending & credits! |
| **Battle-Viewer.cmd** / **Sprite-Viewer.cmd** / **Onett.cmd** | Inspect all **55 battle backgrounds** (`R` = 30/60 Hz cadence, `Up` = 15/18-bit sprites), compare **21 sprites** side-by-side at 15-bit vs 18-bit, or free-roam **25 teleport destinations**. |

> **Flashing imagery** — `Play.cmd` reduces strobe flashes in the opening while keeping lightning, camera shake and battle waves. `Original-Flashes.cmd` restores the original strobe sequence.

---

## Build, package (`.bhc`) & verify

<p align="center">
  <img src="docs/assets/snes-parity-and-tests.gif" width="760" alt="BootHush parallel headless verification suite (--repeat 2 determinism, 55/55 encounters, 8/8 town hotels) and 3,552-frame SNES video/audio parity curve">
</p>

BootHush Desktop recognizes [game.json](game.json) and [project.lock.json](project.lock.json). This development build uses BootHush commit `e957fdce270384a8be6e9131e5b161306569390b` (with foreground masks, uploaded waveforms, fast headless `--verify-suite` matchers including `$type`/`$glob`/`$not_glob`/`$casefold_eq`/`$casefold_prefix`/`$casefold_suffix`/`$casefold_contains`/`$casefold_in`/`$casefold_not_in`/`$not_prefix`/`$not_suffix`/`$starts_with_any`/`$ends_with_any`/`$contains_any`/`$divisible_by`/`$unique`/`$sorted`/`$sum`/`$mean`/`$median`/`$stddev`/`$variance`/`$p10`/`$p25`/`$p75`/`$p90`/`$p95`/`$min`/`$max`/`$span`/`$keys_len`/`$len_between`/`$is_empty`/`$hex_len`/`$hex_prefix`/`$hex_not_prefix`/`$hex_suffix`/`$hex_not_suffix`/`$hex_slice`/`$hex_popcount`/`$hex_sum_u8`/`$hex_xor_u8`/`$hex_count`/`$none`/`$has_keys`/`$not_has_keys`/`$count`/`$not`/`$any`/`$all`/`$contains_all`/`$hex_eq`/`$hex_ne`/`$hex_any`/`$hex_not_any`/`$hex_contains`/`$hex_contains_any`/`$hex_not_contains`/`$hex_not_contains_any`/`$hex_u8`/`$hex_mask`/`$hex_bits_set`/`$hex_bits_clear`/`$hex_u16_be`/`$hex_u16_le`/`$hex_i16_be`/`$hex_i16_le`/`$hex_u32_be`/`$hex_u32_le`/`$hex_i32_be`/`$hex_i32_le`/`$hex_ascii`/`$approx`/`$exists`/`$every`/`$some`/`$not_in`/`$not_contains`/`$min_len`/`$max_len`/filters/`--name-glob`/`--exclude`/`--exclude-glob`/`--tag`/`--tag-any`/`--exclude-tag`/`--only-failed`/`--sort-cases` (`name`/`reverse`/`baseline-slowest` LPT/`baseline-fastest` SPT)/`--shuffle`/`--shard`/`--offset`/`--limit`/`--repeat`/`--retries` + `--fail-on-flaky`/`--max-flaky`/`--max-failures`/`--min-passed`/`--min-pass-rate`/`--min-executed`/`--max-skipped`/`--max-elapsed-ms`/`--max-total-case-ms`/`--max-case-p95-ms`/`--max-mean-case-ms`/`--max-case-median-ms`/`--max-case-stddev-ms`/`--max-case-iqr-ms`/`--min-speedup`/`--case-max-ms`/`--slowest`/`--list` (`tags_count`)/`--baseline` + `--max-slowdown` + `--max-baseline-slowdowns` + `--max-baseline-elapsed-ratio` + `--max-baseline-elapsed-delta-ms` + `--fail-on-regressions`/timing (`mean_ms`/`stddev_ms`/`p25_ms`/`p75_ms`/`iqr_ms`/`p95_ms`/`pass_rate`) + per-tag `by_tag` summary/JUnit XML (`classname` + `--junit-suite-name`)/`--summary-md` (`## Slowest Cases` + `Pass Rate` + `Case Stddev Budget` + `Case IQR Budget`)/`--csv`, `exact_frames`/`exact_frame_fraction`/`port_nonblack_frames`/`mean_rmse`/`black_frame_delta`/`max_channel_err_port_frame`/`peak_levels_delta`/`worst_frame_q3_frac` + `best_port_frame`/`min_frame_mae` + `worst_frame_psnr_db`/`p01_frame_psnr_db`/`p05_frame_psnr_db`/`p10_frame_psnr_db`/`p25_frame_psnr_db`/`p50_frame_psnr_db`/`p75_frame_psnr_db`/`p90_frame_psnr_db` + `worst_diff_bbox`/`worst_diff_bbox_area_frac`/`diff_bbox` + `diff_frames` + `port_black_frames`/`snes_black_frames` + `top_worst_frames` + `p25/p50/p75/p90/p95/p99_frame_mae` + `channel_mae_rgb`/`max_channel_mae`/`channel_mae_spread`/`channel_psnr_rgb`/`min_channel_psnr_db`/`channel_psnr_spread_db` + `mean_channel_bias_rgb`/`max_channel_bias_abs` + `port_mean_luma`/`snes_mean_luma`/`mean_luma_diff`/`p50_frame_luma_diff`/`p95_frame_luma_diff`/`max_frame_luma_diff`/`worst_luma_port_frame`/`port_luma_std`/`snes_luma_std`/`luma_std_diff`/`max_luma_step_delta` + temporal `luma_correlation`/`best_luma_lag_frames` + audio windowing (`--snes-audio-first`/`--snes-audio-count`) & RMS/p10/p10-ratio/p25/p25-ratio/p50/p50-ratio/p95/p95-ratio/max/max-ratio/active-mean/active-median/active-fraction/silence-delta/peak/peak-ratio/clipping/lag/silent-frame/mean-diff/p50-diff/p95-diff/peak-diff diagnostics + `--snes-audio-csv` + `--snes-roi` crop parity + `--snes-scenes` JSON matrix + `--snes-baseline`/`--max-psnr-drop`/`--max-channel-psnr-drop`/`--max-channel-psnr-spread-increase`/`--max-channel-mae-spread-increase`/`--max-p01-psnr-drop`/`--max-p05-psnr-drop`/`--max-p10-psnr-drop`/`--max-p25-psnr-drop`/`--max-p50-psnr-drop`/`--max-p75-psnr-drop`/`--max-p90-psnr-drop`/`--max-worst-psnr-drop`/`--max-mae-increase`/`--max-p25-mae-increase`/`--max-p75-mae-increase`/`--max-p90-mae-increase`/`--max-p95-mae-increase`/`--max-p50-luma-diff-increase`/`--max-p95-luma-diff-increase`/`--max-rmse-increase`/`--max-exact-frac-drop`/`--max-q3-frac-drop`/`--max-luma-corr-drop`/`--max-audio-corr-drop`/`--max-rms-ratio-drift`/`--max-rms-p50-ratio-drift`/`--max-rms-p95-ratio-drift`/`--max-rms-max-ratio-drift`/`--max-peak-ratio-drift`/`--max-active-rms-ratio-drift`/`--max-audio-mean-rms-diff-increase`/`--max-audio-p50-rms-diff-increase`/`--max-audio-p95-rms-diff-increase` regression gating + native `--min-psnr`/`--min-channel-psnr`/`--max-channel-psnr-spread`/`--min-p01-psnr`/`--min-p05-psnr`/`--min-p10-psnr`/`--min-p25-psnr`/`--min-p50-psnr`/`--min-p75-psnr`/`--min-p90-psnr`/`--max-mae`/`--max-channel-mae`/`--max-channel-mae-spread`/`--max-mean-rmse`/`--max-p25-mae`/`--max-p50-mae`/`--max-p75-mae`/`--max-p90-mae`/`--max-p95-mae`/`--max-p99-mae`/`--max-diff-frames`/`--min-exact-frames`/`--min-exact-frame-frac`/`--min-nonblack-frames`/`--max-black-frame-delta`/`--max-channel-err`/`--min-peak-levels`/`--max-channel-bias`/`--max-luma-diff`/`--max-p50-luma-diff`/`--max-p95-luma-diff`/`--max-frame-luma-diff`/`--max-luma-std-diff`/`--min-luma-corr`/`--max-luma-step-delta`/`--max-video-lag`/`--min-worst-psnr`/`--max-worst-mae`/`--max-worst-bbox-frac`/`--min-exact-frac`/`--min-q3-frac`/`--min-worst-q3-frac`/`--min-audio-corr`/`--min-rms-ratio`/`--max-rms-ratio`/`--min-rms-p10-ratio`/`--max-rms-p10-ratio`/`--min-rms-p25-ratio`/`--max-rms-p25-ratio`/`--min-rms-p50-ratio`/`--max-rms-p50-ratio`/`--min-rms-p95-ratio`/`--max-rms-p95-ratio`/`--min-rms-max-ratio`/`--max-rms-max-ratio`/`--min-peak-ratio`/`--max-peak-ratio`/`--min-active-rms-ratio`/`--max-active-rms-ratio`/`--max-audio-mean-rms-diff`/`--max-audio-p50-rms-diff`/`--max-audio-p95-rms-diff`/`--max-audio-max-rms-diff`/`--max-audio-lag`/`--max-audio-clip`/`--min-audio-peak`/`--max-audio-peak`/`--max-audio-silent-frames`/`--max-audio-silence-delta`/`--min-active-audio-frac` parity gates + offline `--snes-stride` + `--snes-diff-dir`/`--snes-top-diffs`/`--snes-diff-scale` + `--snes-csv` + `--snes-summary-md`, and Python SDK overlays/capture). Use the matching checkout for the executable, board library and SDK. The v18 machine lock is unchanged.

From the game checkout with the [build environment](BUILD.md) configured, check the pins and build a private cartridge under a fresh output directory.

```powershell
python -B "$env:BOOTHUSH_SDK/project.py" check .
python -B tools/game.py doctor
$run = Join-Path $env:BOOTHUSH_BUILDS "org.segaboy.motherboard-2/$([guid]::NewGuid())"
$cart = Join-Path $run 'motherboard-2-1.2.0-dev.62.bhc'
python -B tools/game.py build --rom "D:\games\Earthbound.smc" --cache "..\Builds\measurements" --out-dir $run --output $cart --channel dev --build 62
python -B tools/game.py verify $cart
python -B tools/game.py test $cart
```

---

## Credits

MOTHERBOARD 2 builds on [TheRunaway5's Phase Distorter](https://github.com/TheRunaway5/Phase-Distorter/tree/d6b5802b4e6fec5c1f3c6781e31037d299870e24) · [MIT notice](port/LICENSE-Phase-Distorter.txt). Offline SNES opening measurements use [angelo-wf's LakeSnes](https://github.com/angelo-wf/LakeSnes) · [MIT notice](licenses/LakeSnes.txt).

An independent fan project by **Stingfeld**. *EarthBound*, Sega Genesis and TurboGrafx-16 belong to their respective owners.
