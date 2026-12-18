<p align="center">
  <img src="docs/assets/motherboard-2.png" width="820" alt="MOTHERBOARD 2">
</p>

<h2 align="center">Two consoles. One motherboard. No SNES.</h2>

<p align="center">
  <strong>An experimental EarthBound port by Stingfeld</strong><br>
  Sega Genesis × TurboGrafx-16 &nbsp;·&nbsp; Powered by <a href="https://github.com/segaboy/boothush">BootHush</a>
</p>

<p align="center">
  <a href="BUILD.md"><strong>Build it</strong></a> &nbsp; / &nbsp;
  <a href="port/README.md">Player guide</a> &nbsp; / &nbsp;
  <a href="machine/Phase-Distorter.bhm">Board file</a> &nbsp; / &nbsp;
  <a href="#under-the-hood">Hardware</a>
</p>

What if Sega and NEC had teamed up to bring *EarthBound* to their own hardware?

Watch the sun come up over Onett. The Genesis draws the town at night. The TurboGrafx-16 brings in the morning light. Halfway through the four-second fade, the Genesis quietly swaps in its daytime palette while its layer is invisible. For a few seconds, it takes two consoles to get Ness out of bed.

**v1.1 · Complete Playable EarthBound Campaign + Portable BootHush `.bhc` Cartridge · Windows x64**  
This is a work in progress. You’ll need your own US EarthBound cartridge image to [build the game](BUILD.md). The repository contains the port, board definition and tests (v18 paired video, display presentation and profiling are upstream in [BootHush](https://github.com/segaboy/boothush)). The ROM, extracted media, compiled game and saves stay on your machine.

## Take the tour

After building, open the launchers in `game`. The chapter shortcuts have separate saves, so you can jump ahead without touching your opening file.

| Start here | Try this |
| --- | --- |
| **Play.cmd** | Watch the gas station give way to the title. Wait for all eight attract scenes, or press **E** to start. |
| **Onett.cmd** | Open the menu with **E**. Teleport to any of 25 destinations or pick from 55 fights. |
| **Giant-Step.cmd** | Face Titanic Ant and record the first melody on the Sound Stone. |
| **Road-to-Twoson.cmd** | Get past Captain Strong and take the highway south. |
| **Twoson.cmd** | Borrow a bicycle at Punk-Sure, ring the bell with **F**, then help Apple Kid get his project off the ground. |
| **Happy-Happy.cmd** | Face Everdred, erase the Iron Pencil Statue, deflect Mr. Carpainter's lightning with the Franklin badge, and rescue Paula as a playable second party member. |
| **Lilliput-Steps.cmd** | Challenge Mondo Mole, record the second Sound Stone melody at Lilliput Steps, pay off the Runaway Five's debt at Chaos Theater, ride the tour bus through the Ghost Tunnel to Threed, and confront the Boogey Tent. |
| **Saturn-Valley.cmd** | Recruit Jeff at the crashed Sky Runner for a 3-hero party with triple rolling HP reels, learn the waterfall password from Mr. Saturn, feed Master Belch the Jar of Fly Honey, defeat Trillionage Sprout, and record the third Sound Stone melody at Milky Well. |
| **Fourside.cmd** | Clear the Guardian Digger in Dusty Dunes' Gold Mine for the Diamond, free the Runaway Five at Topolla Theater, survive the Fourside Dept. Store blackout with Ness & Jeff, shatter Evil Mani-Mani in neon Moonside, and rescue Paula atop the Monotoli Building. |
| **Dalaam.cmd** | Visit Dr. Andonuts' Lab in Winters, defeat Shrooom! for Rainy Circle Melody #4, fly the Sky Runner to Summers for the Magic Cake dream, pass Mu Training in Dalaam to recruit **Prince Poo** (4-hero conga line & quadruple rolling HP reels!), defeat Plague Rat of Doom in Fourside's Sewers, and record Magnet Hill Melody #5 (5/8 Sound Stone melodies!). |
| **Scaraba.cmd** | Sail from Summers through the **Kraken** (`128×64` dual-layer!), raid the Scaraba Pyramid past **Guardian General** for the Hawk Eye, brave the Deep Darkness past **Master Barf** (`128×64` dual-layer!), cure the Tenda tribe's shyness, and defeat **Thunder and Storm** for **Pink Cloud Melody #6** (6/8 glowing Sound Stone icons!). |
| **Lumine.cmd** | Consult the Talking Rock below Tenda Village, defeat **Electro Specter** for **Lumine Hall Melody #7**, cross the dinosaur-filled Lost Underworld, and defeat **Carbon Dog** for **Fire Spring Melody #8** — lighting up **ALL EIGHT (8/8) Sound Stone Sanctuary icons & melodies**! |
| **Finale.cmd** | Awaken solo in **Magicant**, receive Flying Man's courage and conquer **Ness's Nightmare** at the Sea of Eden (`+40` Max HP!), reunite all four chosen heroes at the **Cliff That Time Forgot**, board the **Phase Distorter Mark II**, shatter **Giygas** via **Paula's 4-Prayer Climax**, and return home to Mom in Onett for the ending & credits! |

The full story arc from Onett's meteor night through all eight Sanctuaries, Magicant and Giygas is now playable end-to-end on the BootHush Genesis + TurboGrafx-16 mainboard. Combat, collision, shops and optional side quests use the port's streamlined rules; the [player guide](port/README.md) covers progression, saves and scope.

> **Flashing imagery** — Play.cmd reduces flashes in the opening. Lightning, screen shake and moving battle patterns remain. Original-Flashes.cmd restores the intense strobe sequence.

## Same pixels, more shades

BootHush combines two three-bit values for each color channel. Some sprite palettes split the work across the two chips. Others store both halves on the TurboGrafx-16. The result is **six bits per channel**, giving the sprite mixer 262,144 possible RGB colors. The SNES source uses 32,768. Each sprite still has 15 visible palette entries and one transparent entry. A two-bit shade selector lets a painted area carry up to four tones while fine outlines stay intact.

![Fully lit sprite colors before filtering. Frank goes from 12 to 39, Pogo Punk from 12 to 36, Cranky Lady from 15 to 34, daytime Ness from 10 to 26, Captain Strong from 10 to 22 and Starman Junior from 7 to 20.](docs/assets/palette.svg)

These are [measured counts](port/test_sprite_depth.py) of distinct, fully lit sprite colors before scanlines. Open **Sprite-Viewer.cmd** to compare 21 sprites side by side. In the field, press **E**, then **R** to switch palettes in place.

### Put the battle backgrounds under a microscope

Open **Battle-Viewer.cmd** and find Starman Junior. Watch the red stripes as you tap **R**. The original schedule updates one distortion layer per tick, alternating between them. The enhanced schedule updates both on every 60 Hz tick. The waves, scroll speeds and palette timing stay the same. Press **Up** to compare sprite shading while the pattern keeps moving.

The viewer covers 55 encounters — from Onett's Starman Junior through all eight Sanctuary Guardians, Ness's Nightmare and the Giygas Devil's Machine finale — including dual-layer vertical waves on Everdred and Boogey Tent, dual-layer horizontal waves on Insane Cultist and Foppy, Mondo Mole's dual vertical + horizontal layers, Plane B interlaced horizontal waves on Master Belch and Slimy Little Pile, Trillionage Sprout, Robo-pump, Shrooom!, Plague Rat of Doom, Kraken and Master Barf's 128×64 dual-layer backdrops, Thunder and Storm, Electro Specter and Carbon Dog's dual-layer sanctuary boss backdrops, Ness's Nightmare and Giygas. Try Frankystein Mark II, Mondo Mole, Master Belch, Kraken, Electro Specter, Carbon Dog or Giygas and watch where the bands cross.

### Give the picture the whole left side

The original **256 × 224** picture fills a pixel-aspect-corrected **4:3** viewport. The right quarter of the **16:9** display shows the three processors and memory activity. **F2** toggles the dashboard, **Page Up / Page Down** switch pages and **F3** cycles between soft scanlines, strong scanlines and a clean picture.

CPU plots count modeled cycles outside known polling loops. Memory bars count unique bytes loaded or written since reset. Markers show recent reads and writes.

## Under the hood

The [BootHush machine file](machine/Phase-Distorter.bhm) selects both complete donor sets and a 9 MiB virtual cartridge. The guest boots on the 68000 and hands work to two other processors.

| Processor | Job on the board | Source |
| --- | --- | --- |
| **Motorola 68000** · Genesis | Game logic, battle commands and per-line distortion tables | [Game](port/game.c) · [Raster](port/raster.h) |
| **HuC6280** · TurboGrafx-16 | Scroll updates and wavetable music | [Workers](port/workers.py) |
| **Z80A** · Genesis | FM, sound effects and PCM through the YM2612 DAC | [Workers](port/workers.py) · [Audio](port/pcm.py) |

**Why does the opening sound so familiar?** The build records cues from your cartridge with an [offline SNES reference](snes/README.md), converts them to indexed 8-bit mono samples and packs them into the cartridge banks. At runtime the Z80 streams those cues at about 15.7 kHz. The SNES reference stays on the build machine.

The paired mixer and cross-console wiring are upstream in [BootHush](https://github.com/segaboy/boothush). Running this build requires that virtual board. Stock consoles lack those connections. The machine files retain the Phase Distorter names used by the launchers and verification tools.

## Build and verify

BootHush Desktop identifies this source project by its root [game.json](game.json).
Clone it in Desktop or use Git. To check the layout without a ROM, point
`BOOTHUSH_SDK` at the current BootHush SDK folder containing `project.py`.

```powershell
git clone https://github.com/segaboy/MOTHERBOARD-2.git
cd MOTHERBOARD-2
python -B "$env:BOOTHUSH_SDK/project.py" check .
```

For a playable copy, follow the [Windows build guide](BUILD.md). The
[setup script](tools/prepare.py) fetches the [pinned upstream revisions](project.lock.json)
of BootHush (`0db87e27d22bd08e5fbec53b0c2e938f9b2da10c`) and LakeSnes with no
out-of-tree patch required. The v1.1.0 [game CLI](tools/game.py) builds both the
private Windows game folder (with all 20 chapter/viewer `.cmd` launchers) and a
verified, self-contained private BootHush Cartridge (`.bhc`, `private_media: true`)
in `Builds/` outside Git.

## Credits

MOTHERBOARD 2 builds on [TheRunaway5’s Phase Distorter](https://github.com/TheRunaway5/Phase-Distorter/tree/d6b5802b4e6fec5c1f3c6781e31037d299870e24) · [MIT notice](port/LICENSE-Phase-Distorter.txt). Offline measurements use [angelo-wf’s LakeSnes](https://github.com/angelo-wf/LakeSnes) · [MIT notice](licenses/LakeSnes.txt).

An independent fan project by **Stingfeld**. EarthBound and the console names belong to their respective owners.
