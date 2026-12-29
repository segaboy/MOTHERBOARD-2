# MOTHERBOARD 2 | Player guide


Windows x64 build 1.2 for a BootHush Genesis + TurboGrafx-16 mainboard (loose folder & `.bhc` cartridge).

**Start with Play.cmd for the whole campaign.** Choose an empty slot, finish
naming the party and confirm **Yep**. Use the arrows or WASD to move, hold
Space to run and press F to talk or use a door. After a scene, release F
before pressing it again. You can finish without R or **Go to objective**.

The chapter launchers below are optional starting points. Each has its own
save. If you started with Play.cmd, keep playing in that window and use
the same launcher to continue a saved game.

**Run Sprite-Viewer.cmd to compare 21 sprites.** Both sides use the
same enlarged tiles. The left shows the SNES palette and the right shows
the new shading, along with the live `#N/21  +X new shades` counter. Press
**Left / Right** to step sprites, **Up / Down** to jump ±5 sprites, **F** to
change the backdrop and **F3** twice to inspect the pixels without scanlines.
Sprite-Viewer.cmd and Battle-Viewer.cmd leave your game saves alone.

## Passing behind people and scenery

Walk north with the full party, then turn around. The nearest party member
now covers the others. The same rule uses each character's position on the
ground when passing a person, car or sign. When a character stands behind scenery,
only its solid pixels hide the character. This works in both sprite color modes.

## Switch sprite colors in the game

- **Play.cmd** uses 18-bit color. **Source-Colors.cmd** starts the same opening with 15-bit sprite colors. Both share the same save slots and smooth fades.
- In the field, press **E**, then **R** in the main menu. The menu shows the active setting. Close it with **E**. The choice lasts until you quit.
- In **Battle-Viewer.cmd**, press **Up** to show the enemy and switch colors. The moving background keeps its place. Watch the highlights on Starman Junior.

The SNES palette has 32 levels each for red, green and blue. BootHush
combines two palette entries to give each channel 64 levels. That expands
the range of possible colors from 32,768 to 262,144. A single sprite
palette still has 15 visible colors and one transparent entry. Each
visible color can appear in up to four shades, depending on the pixel.

The importer adds highlights and shadows to broad areas of similar
color, keeping thin strokes and dark outlines intact.
The shading moves with the artwork. Compare the daytime pose of Ness,
which uses 10 distinct colors in source mode and 26 in enhanced mode.
Starman Junior goes from 7 to 20 and Frank from 12 to 39. These counts
use fully lit sprite pixels before display filtering.

The new colors apply to naming portraits, characters in the meteor
sequence and the field, battle enemies and Sound Stone sprites. The
field also keeps local and nighttime palettes. Both settings retain the
original sprite shapes, background effects, text and window colors.
Use **Giant-Step.cmd** to try the first sanctuary, or continue from
an existing Town Map save.

## Compare the battle motion

- **Battle-Viewer.cmd** starts with Starman Junior, displays live ROM stats (`#N/55 HP / O / D`) on the header bar, and runs the same background code as combat. **Left / Right** cycle fifty-five encounters (through Ness's Nightmare and Giygas!), **Down** jumps +8 scenes at a time, **F** adds or removes the enemies, and **Space** cycles all 5 EarthBound window flavors live.
- **R** compares Enhanced and Original in combat or the viewer. Try **Starman** to see the contrast between smooth and stepped colors. Each cycle lasts 112 ticks. **Starman Junior** and **Kraken** also show the difference between simultaneous and alternating distortion updates.
- **E** shows or hides help in the viewer. In a fight, **E** hides the command windows until the next button press.
- The scroll and palette clocks keep running when you switch. Uniform stretches, including the solid field in **Skelpion**, can look still while the wave continues.
- These scenes contain moving stripes, spinning shapes and changing colors. The reduced-flash opening option does not suppress battle motion.

## Play

Open the game folder created by the build. Leave the two lock files, images and dashboard labels beside the executable. Run **Play.cmd** for the opening. No installation or original cartridge file is needed to play the assembled build.

**Flashing imagery.** Play.cmd and Source-Colors.cmd use a reduced-flash opening. They retain light changes and screen shaking. Original-Flashes.cmd restores the intense flicker, repeated lightning and white title flash. Choose Play.cmd to avoid the original strobe sequence.

* **Play.cmd** opens with Nintendo, APE, BootHush, Stingfeld and HALKEN. Press E from the APE reveal through the HALKEN hold to skip to the title. Let it settle for one second, then press E or F to enter file selection. During the moving letters the first press finishes assembly and the next opens the file screen. Wait at the title to see all eight attract scenes.
* **Classic-Fades.cmd** keeps the original three marks and the earlier title animation with reduced flashes.
* **Original-Flashes.cmd** uses the same controls and saves. It waits for a key before starting.
* Choose an empty slot, text speed, sound and window flavor. F advances each question. For the default names, press F to bring up the keyboard, Up to highlight Don't Care, F to pick a suggestion, then E to accept. R accepts one suggested name immediately. Let each character walk off before starting the next name. Confirm Yep to begin the Onett flyovers. After the meteor, movement becomes available automatically.

* **First-Night.cmd** starts in Ness's bedroom. Walk left to leave, keep going left through the hall, then release when you get downstairs. Walk a little south and head right to Mom. Press F. Check the objective in the menu at any time. R positions Ness near the current objective. Let him settle for a moment before pressing F.
* **Onett.cmd** opens daytime exploration. Use E and choose Teleport for 25 destinations, or Battle for fifty-five opponents. R goes straight into a fight.
* **Homecoming.cmd** starts at the hill with a separate save. To reach the next conversation quickly, press R, wait for Ness to stop, then press F. Use the arrows to choose Yes or No and F to confirm. Space skips ahead to a question and waits for your answer.

| Action | Keyboard | XInput |
|---|---|---|
| Move or choose | WASD or arrows | D-pad |
| Talk, check, confirm or turn the page | F or left Ctrl | A |
| Run while moving, skip current speech or back out | Space | B |
| Open or close menu | E | Start |
| Switch sprite colors in the main field menu | R | Back |
| Open Party Status & Equipment screen | E → Status (or Keepsakes → E) | Start |
| Cycle window flavor (Plain / Mint / Strawberry / Banana / Peanut) in main field menu or Status | Left / Right | D-pad Left / Right |
| Jump to objective, open a borrowed map or fight in free play | R | Back |
| Change telemetry page | Page Up / Page Down | |
| Toggle panel or compact window | F2 / F11 | |
| Cycle scanlines | F3 | |
| Save and quit | Esc | |

The first night follows a shortened route through Mom, Pokey, the knock at the door, a telephone call, Picky, Buzz Buzz and Starman Junior. You can recruit King and find the Cracked bat. At the meteor and on the walk downhill, events can start automatically. Try PSI and Bash with Buzz Buzz's help.

## A morning in Onett

1. Take the boys to the large house west of Ness's. Inside, walk left and speak to Aloysius on the sofa. After the family scene, face the little insect on the rug and press F. Buzz Buzz will repeat the important parts if asked.
2. Once Ness has the Sound Stone, walk right through the front door. The sunrise follows the road between the houses. The way south into town opens.
3. Walk east toward home and step into the yard just south of the mailbox. The photographer will drop in. Open E, select Keepsakes, then press F to see your picture again. Space returns you to the field.
4. Head south and west to the library. Ask the librarian at the front desk for the Town Map. R now opens the map. Left and Right browse twelve landmarks, including Giant Step. F closes the map. The E menu still has Go to objective.

## Onett Arcade, Frank and Mayor Pirkle

1. **Onett-Arcade.cmd** starts outside the Onett Arcade Yard (`Onett-Arcade.bhs`) with the Town Map borrowed and the Traveling Entertainer's Shack locked by City Hall.
2. Beat the Shark guarding the arcade yard (**Pogo Punk**), then confront **Frank Fly** and **Frankystein Mark II** back-to-back behind the arcade. After winning, Frank points you to City Hall and offers a free rest whenever you return.
3. Enter **Onett City Hall** (1F -> Reception -> 2F) and speak to **Mayor B.H. Pirkle** to receive the **Key to the Shack** (shown in **E → Keepsakes**), then unlock the shack north of the library to enter Giant Step.

## Giant Step

1. **Giant-Step.cmd** starts with a separate level-six save directly outside the unlocked shack. From **Onett-Arcade.cmd** or a regular daytime save, you can also complete the full Shark Gang, Frank, Frankystein Mark II and Mayor Pirkle sequence first to unlock the shack with the **Key to the Shack**.
2. Face north and press F to enter the shack. Exit left, go north into the cave, run west, climb a rope and head east to the second rope. Rowdy Mouse and Black Antoid roam the lower floors. They can be avoided.
3. Cross the outdoor ledge to the west. Go through the tunnel and climb the last two ropes. Use the arrows or WASD to climb. **E → Go to objective** jumps along the route. R remains the map key.
4. Approach the star and challenge Titanic Ant. PSI can clear both Antoids. Use Bash to finish the fight. The battle uses the port's simplified damage, companion and reward rules.
5. Go through the door and approach the giant footprint. The first melody plays and stays in your save. Choose **E → Keepsakes → Left** to hear it again on the Sound Stone screen. Allow about six seconds for playback and the return to Keepsakes. All eight Sanctuaries unlock in sequence through Fire Spring. Return through the shack or use Go to objective to return to town.

## The road to Twoson

1. After recording the melody, walk back to the officer outside the cave. Both answers lead to the police station. Captain Strong is on the public side of the counter. Say Yes to follow him into the training room.
2. Four officers fight. The fifth calls for Strong. In this port each victory is a checkpoint. A defeat gives you another chance at that round. The HP reels move in real time. When they turn amber you can still eat a snack or land a winning blow before the counter reaches zero. Hiding the windows keeps the clock running.
3. After the radio call, head right through three rooms. Take the road south past the roadblock and follow the highway west into Twoson. The mushroom and Cranky Lady can be avoided. The shortcut in the E menu advances you between these stops.
4. In Twoson, use R to open the local map. The guide, hotel and cycle shop are optional. Visit Apple Kid to continue. The objective menu leads you to them. Staying at the hotel costs $50 and restores HP and PP. The first two nights have different messages from Paula.
5. Accept both rental questions at Punk-Sure. Outside, open E and select Ride bicycle. Press F to ring the bell. Park from the same menu to talk. Entering a building or a fight parks the bike automatically. The loan is free. You can return it to the clerk even when traveling alone.
6. Give Apple Kid one snack and invest $200. The mouse offers the Receiver phone. A banana or fresh egg from Burglin Park goes into the same snack supply. Check Keepsakes for the phone, bicycle and Broken machine. Take a few steps outside with the Receiver, then head to Everdred's hideout in Burglin Park. If you already beat Everdred, collect the phone to continue without repeating the fight.

## Peaceful Rest Valley, Happy-Happy Village and Paula

1. **Happy-Happy.cmd** starts in Burglin Park with a separate save (`Happy-Happy.bhs`) and the Receiver phone already collected. Face **Everdred** inside his Burglin Park hideout to learn where Paula was taken.
2. Step back out into Burglin Park for Apple Kid's Receiver phone call, then talk to Apple Kid in the park to receive the **Pencil eraser**.
3. Take the eastern cave into **Peaceful Rest Valley**. Territorial Oak and Spinning Robo patrol the valley and can be avoided or fought. Use the **Pencil eraser** on the **Iron Pencil Statue** blocking the northern path to open the way to **Happy-Happy Village**.
4. Take the northeast mountain cave past Happy-Happy Village to **Paula's cabin**. Speak to Paula through the bars to receive the **Franklin badge**. Leaving the cabin triggers Pokey's ambush outside.
5. Enter **Happy-Happy Cult HQ** and confront **Mr. Carpainter**. While wearing the **Franklin badge**, his Crash Boom Bang lightning reflects straight back at him. Defeating him awards the **Key to the cabin** and wakes Happy-Happy Village up.
6. Unlock Paula's cabin to recruit **Paula**. Paula follows Ness in eight directions on the overworld (you cannot ride the bicycle with two people) and fights alongside Ness in two-character battles with her own rolling HP reel, **PSI Freeze**, **Pray**, **Bash** and **Snack**.
7. Bring Paula back to her father at **Polestar Preschool** for a free full-party rest, then revisit Everdred in Burglin Park for his $10,000 **Wad of bills**. Return to Happy-Happy Village and walk into the eastern tunnel to reach Lilliput Steps.

## Lilliput Steps, Chaos Theater and Threed

1. **Lilliput-Steps.cmd** starts outside the eastern cave of Happy-Happy Village with a separate save (`Lilliput-Steps.bhs`). Enter **Lilliput Steps Cave**, weave past Mole Playing Rough and Mighty Bear patrols, and confront **Mondo Mole**. Paula's **PSI Freeze** hits Mondo Mole's weakness for extra damage.
2. Step into **Lilliput Steps** behind Mondo Mole to record the **second Sound Stone melody**. Open **E → Keepsakes** to see both glowing Sanctuary icons (`Left` replays 01 Giant Step; `Right` replays 02 Lilliput Steps).
3. Record the second melody before paying the debt at Twoson's **Chaos Theater**. Visit **Lucky** and **Gorgeous** backstage, then speak to manager **Mr. Poochyfud** to pay off the Runaway Five's $10,000 debt with Everdred's **Wad of bills**.
4. Step outside Chaos Theater and talk to **Lucky** beside the **Runaway Five Tour Bus** to ride through the **Ghost Tunnel** into **Threed**.
5. In **Threed**, rest at the **Threed Sunset Hotel** ($60 for a full party heal), watch out for **Trick or Trick Kid** and **Zombie Dog** patrols, and confront the haunted **Boogey Tent** in southern Threed. After defeating it, check the trash can behind it for the **Jar of Fly Honey**. Walk to the crashed Sky Runner in the graveyard and talk to Jeff.

## Jeff, Saturn Valley, Master Belch and Milky Well

1. **Saturn-Valley.cmd** starts in Threed Graveyard beside the crashed **Sky Runner** with a separate save (`Saturn-Valley.bhs`). Talk to **Jeff** to recruit him as your third playable party member — he follows behind Ness and Paula in an 8-direction 3-hero conga line and fights with **Shoot**, **Bottle Rockets**, **Spy** and **Snack** on a third live rolling HP reel.
2. Travel to **Saturn Valley** to visit **Dr. Saturn** (free full 3-party heal and Bottle Rocket refill) and learn the secret password behind Grapefruit Falls (*"Wait three minutes"*) from Mr. Saturn inside the west cave.
3. Visit the hidden alcove behind **Grapefruit Falls**, wait patiently when asked for the password, and enter **Master Belch's Base**. Foppy and Slimy Little Pile patrol the factory.
4. Confront **Master Belch** (`128×64` boss sprite over dual-layer interlaced bubbling slime!). Toss the **Jar of Fly Honey** (`Fly Honey` on Ness's turn) to entrance Master Belch so he gobbles it instead of burping slime and healing himself!
5. Emerge onto Saturn Valley's upper ledge, rest in the free **Hot Springs**, enter **Milky Well Cave**, defeat **Trillionage Sprout** (weak to Paula's **PSI Freeze**!), and step up to the **Milky Well** spring to record the **third Sound Stone melody**. Open **E → Keepsakes** (`Left` = 01 Giant Step, `Right` = 02 Lilliput Steps, `Down` = 03 Milky Well) to view all three glowing Sanctuary icons. Leave the spring through its doorway to reach Dusty Dunes.

## Dusty Dunes, Fourside and Moonside

1. **Fourside.cmd** starts in **Dusty Dunes Desert** (`Fourside.bhs`). Enter the Gold Mine and defeat **Guardian Digger** for the **Diamond**, then pay off the Runaway Five's debt at **Topolla Theater** in **Fourside**.
2. Speak to the lift operator on the ground floor of the **Fourside Dept. Store**. Check the upstairs door. After Paula disappears, defeat **Dept. Store Spook** and leave the office to return to the street.
3. Investigate behind Jackie's Cafe to enter neon **Moonside**, shatter **Evil Mani-Mani**, and take the left lift in the **Monotoli Building** by speaking to its operator. Defeat **Clumsy Robot** on the 48th floor, talk to **Paula**, then leave the office to reach Winters.

## Winters, Summers, Dalaam, Prince Poo and Magnet Hill

1. **Dalaam.cmd** starts at **Dr. Andonuts' Lab** in **Winters** (`Dalaam.bhs`). Defeat **Shrooom!** in **Rainy Circle** for **Melody #4**, fly the Sky Runner to **Summers**, and eat the **Magic Cake**.
2. Pass **Mu Training** in **Dalaam** to recruit **Prince Poo** as your fourth playable party member (4-hero conga line & quadruple rolling HP reels with **PSI Starstorm**, **PSI Lifeup**, **Bash** and **Snack**!).
3. Leave the palace through the hall after recruiting Poo. Descend into the **Fourside Sewers**, defeat **Plague Rat of Doom**, and record **Magnet Hill Melody #5**. Return to the manhole to reach Summers Harbor. Speak to the sailor to cross the sea.

## Scaraba, Deep Darkness, Tenda Village and Pink Cloud

1. **Scaraba.cmd** starts at the **Summers Harbor** (`Scaraba.bhs`). Sail across the sea past the **Kraken** (`128×64` dual-layer!), raid the **Scaraba Pyramid** past **Guardian General** for the **Hawk Eye**, and cross the **Deep Darkness** past **Master Barf** (`128×64` dual-layer!).
2. Cure the **Tenda tribe's shyness**, leave by the east exit and climb **Dalaam's Pink Cloud** to defeat **Thunder and Storm** for **Melody #6** (6/8 glowing icons!). Leave the sanctuary to reach the Talking Rock.

## Lumine Hall, Lost Underworld and Fire Spring

1. **Lumine.cmd** starts at the **Talking Rock** below Tenda Village (`Lumine.bhs`). Defeat **Electro Specter** for **Lumine Hall Melody #7**, leave through the west exit, cross the dinosaur-filled **Lost Underworld**, and defeat **Carbon Dog** for **Fire Spring Melody #8** — lighting up **all eight (8/8) Sound Stone Sanctuary icons & melodies**! Leave Fire Spring to enter Magicant.

## Magicant, Phase Distorter and Giygas Finale

1. **Finale.cmd** awakens **Ness solo in Magicant** (`Finale.bhs`). Visit **Flying Man's House** for courage, conquer **Ness's Nightmare** at the **Sea of Eden** for the **Eight Sanctuaries Awakening (`+40` Max HP -> `184 HP`!)**, and reunite all four chosen heroes at the **Cliff That Time Forgot**.
2. Speak with **Dr. Andonuts** beside the silver spire and board the **Phase Distorter Mark II** to confront **Giygas** (`128×128` Devil's Machine, `9,999 HP`!). Ordinary attacks bounce off (`"You can't grasp its form!"`), Jeff's **Spy** hints to call for help, and **Paula's 4-Prayer Climax** rallies Mom & Tracy, the Runaway Five, Saturn Valley, and the player to shatter Giygas!
3. Select **Pray** on four of Paula's turns. Back in Onett, talk to Mom and use F to read each page of the credits through **THE END ... ?**.

## Saves

Continue restores the chosen window color. A victory saved before the
result screen closes carries its pending story event into the next launch.
The game applies that event once, including the cabin key after Carpainter.
This uses two previously reserved bytes in each record. File sizes are
unchanged. If Jeff finishes the department store fight alone, Ness returns
to the field with at least 1 HP.

The opening launchers share three slots inside the 2 KiB save Opening.bhs. Select a used slot for Continue, Copy, Delete or settings. The fifteen chapter shortcuts keep separate 256-byte saves named Onett.bhs, First-Night.bhs, Homecoming.bhs, Onett-Arcade.bhs, Giant-Step.bhs, Road-to-Twoson.bhs, Twoson.bhs, Happy-Happy.bhs, Lilliput-Steps.bhs, Saturn-Valley.bhs, Fourside.bhs, Dalaam.bhs, Scaraba.bhs, Lumine.bhs and Finale.bhs. Use Esc to save before closing the console. A session ends after 55 minutes of guest time or a one-hour host timeout. In-progress battles and dialogue resume in the field. SNES saves are incompatible. Extract this build to its own folder. To resume a 0.5 through 0.16 game, copy the matching .bhs file after closing the old game. Keep the original as a backup.

## Picture

**Play.cmd**, **Source-Colors.cmd** and all chapter shortcuts use
smooth fades throughout the playable game. Doors, teleports, objective jumps, scripted relocations,
Continue, battles and returns to the field all use the same transition.
Each side takes 200 ms. Loading happens at black. Hold a direction to keep
walking through a door. Release and press F again to act in the next scene.
Menus and dialogue stay responsive without a fade on each button press.

**Classic-Fades.cmd** uses the earlier stepped opening and immediate field
cuts with reduced-flash lighting. It shares Opening.bhs with Play.cmd.
Original-Flashes.cmd retains the original flash sequence and field cuts.
Both of these older presentation modes skip the new sunrise pan.

During sunrise, the Genesis draws the night tiles while the TurboGrafx-16
introduces warm morning light. At the midpoint, the Genesis loads the day
colors while its layer is invisible. Both chips scroll together over four
seconds. The Z80 and HuC6280 play an original four-second phrase. A quieter
loop accompanies Buzz Buzz's farewell. The photo uses an instant-print
frame in place of a bright flash.

The HuC6280 calculates the opening fades and the 68000 applies a separate
brightness level to each video input. The publisher marks use two aligned copies of the same tiles.
The gas station and Giygas use different images and fade in opposite
directions. At the title, the letters ease into place around the B.
The two chips combine their nine-bit palettes for 18-bit lettering and
a 15-bit glow. The reflection sweeps up and down in 54 steps over 0.90
seconds. Look for the soft pulse around the corners once the halo settles.
The opening music and Onett camera keep their original timing.

Use the bundled BootHush executable. Its virtual board supports paired
sprite colors and two gain controls. The machine description and RAM
sizes are unchanged.

All launchers start with soft scanlines. Press F3 for stronger lines, again for a clean image, and once more to return to soft. The title bar shows the current setting. The scaling fix stays active in all three modes. For a different default, change `--scanlines soft` to `--scanlines off` or `--scanlines strong` in a launcher.

The picture uses all 256 columns and 224 lines of the game. BootHush maps them directly into the 4:3 viewport, correcting the pixel shape and smoothing the edges of fractional pixels. Each scanline follows one original row. Small windows automatically reduce the line contrast. The dashboard has its own unfiltered area.

## Two video chips in battle

The TurboGrafx-16 draws the main background. The Genesis draws the second
one on Plane B and keeps the enemies and windows separate. On each 60 Hz
tick the HuC6280 writes 224 row positions to the VDC while the 68000
builds the second table for the Genesis. Enhanced mode fills in colors
between palette keys and publishes both tables every tick. Original mode
holds each key and alternates the distortion updates on two-layer scenes.
Both modes preserve the scroll speeds, palette clocks and RGB555 half-add rule.

The custom BootHush mixer combines three high bits from one chip's palette
with two low bits from the other for each background channel. That restores
the original five-bit color precision without softening the pixel edges.
The physical consoles alone do not have this connection. Use the included
BootHush executable. The .bhm describes the board. The guest images and
the paired mixer in the emulator implement this release.

## Music

Listen for the change from nighttime to daytime in Onett. The game uses
the US cartridge's map sectors and your progress to choose the music.
Try **Onett.cmd** and use **E**, then **Teleport** or **Battle** to sample
different arrangements. The Genesis plays FM parts and mixes two sampled
hits on its DAC. The TurboGrafx-16 plays five parts using waveforms built
from the cartridge instruments. Listen for the pitched drums in Onett,
the softer rolls in Twoson and the sliding notes in the Runaway Dog fight.

Drum hits continue while the battle backgrounds scroll. During the staff
roll, listen for a sustained part that fades up underneath the melody.

Use the included BootHush executable for foreground tiles and uploaded waveforms. The board
plays in mono. Pitch bends, echo and scripted transitions can differ from
the SNES.

Open **E**, then **Keepsakes**. Left, Right and Down play the first three
recorded melodies respectively. Press Up again after each replay to work
backward through unlocked melodies 8 to 4.

All eight Sound Stone melodies use the US cartridge's note, vibrato and pitch data. The Genesis FM
lead is answered by a TurboGrafx wavetable echo, while the 68000 dynamically loads the chosen
melody's six score pages into HuC6280 and Z80 RAM on demand. The breath sound is an
approximation. The playback screen uses layers 228 and 229 and the original
Sanctuary graphics, lighting up every recorded icon as you progress.

## Inside the panel

The left three quarters show the 4:3 game. The remaining quarter shows the 16:9 display's instruments. The 68000 runs the game, the HuC6280 applies scroll updates and plays wavetable music, and the Z80A drives FM and effects. The panel checks both coprocessor acknowledgments. CPU percentages measure modeled cycles outside the linked polling loops. The plots cover three seconds. Memory bars count the unique bytes loaded or written since reset, including program and asset data. Read and write markers show recent access. Host CPU use and heap allocation are separate measurements.

## Scope

This is a playable adaptation of [Phase Distorter](https://github.com/TheRunaway5/Phase-Distorter/tree/d6b5802b4e6fec5c1f3c6781e31037d299870e24) using the supplied US cartridge data. The field atlas includes 20 tilesets and 1,072 normal door cells. **58 shopkeepers** (all 67 ROM shop inventories & 254 items, including Twoson & Threed **Mach Pizza**, Happy-Happy Village's self-service stand, Magicant's pudding shop, and smart gear upgrade-delta / absent-hero previews), **14 town hotels, free regional inns, Hot Springs and Magicant rest spots** (from Hotel Onett through Saturn Valley & Tenda Hot Springs, Winters, Tenda Village, Magicant's Dream House & Mom), **31 telephones** (wall phones, payphones, Dalaam's Talking Rock & Dad's instant save, exact EXP to next level, and battle allowance), **22 interactive ATMs** (including Scaraba Hotel), **19 hospital doctors and healers**, **6 contextual Hint Shops**, real **presents** (all **177 world presents** tracked live as `Gifts N/177` in **Keepsakes**, awarding weapons, armor, food, PP items, rockets, Bombs, Bazooka, Bag of Dragonite, Sudden guts pills, HP-sucker, Defense spray, Teddy Bears, cash, and **13 Jeff Broken Gadgets** that Jeff repairs on the spot into real ROM weapons up to the `+125 Off` Gaia beam or bonus Bottle Rockets), per-hero **Offense/Defense equipment** (including Poo's authentic `+30` Offense Sword of kings), auto-equipped equipment battle drops, **Tracy's daytime Escargo Express** restock, Magicant **Younger Ness's cap blessing**, **all-55 encounter counterattack messages**, **multi-hero simultaneous level-up** readouts, Jeff's live ROM-stats **Spy** & **Defense Shower** (`Guard`), and dynamic **PSI Lifeup** (Ness field/battle) plus **PSI Shield** (Paula & Poo battle) fallbacks when snacks run dry are all backed directly by the supplied US cartridge tables. Some scripted side exits, special object priorities, collision edge cases and NPC schedules remain incomplete. Daytime is an exploration mode. Some paths may block or overlap. Use the teleport or objective command if stuck.

The opening uses original cartridge art, a measured camera track and 8-bit mono audio. The Z80 streams the opening through the Genesis YM2612 DAC at about 15.7 kHz. The attract reel, file screen and naming use 9.94 kHz to fit longer musical phrases. The HuC6280 recreates button sounds. Custom names (Ness, Paula, Jeff, Poo, King, Favorite Food, and Favorite Thing) apply across overworld dialogue, presents, field snacks & PSI Lifeup, Mom's full-party meal, the **Field Menu** and **3/4-hero Battle HUD**, battle prompts & actions, Jeff's Giygas **Spy** hint, level-up and defeat screens, **PSI \<Favorite Thing\>!**, the **Party Status & Equipment** screen (with Sound Stone `N/8` progress, custom Pet name & `R` live Text Speed cycling), and the ending **Chosen Four** credits roll. Every paid or free Hotel, Hospital and Hint Shop displays a live **Service Fee & Cash window** (`$20 ($80)`, `Free ($80)`) beside `>Yes   No`, shops display smart `(Have +N)` / `Need $...` / `F Sell -> $...` hints, Frank's post-victory free rest heals all four Chosen Heroes, and **Keepsakes** displays your live `ATM Card $...` balance, Sound Stone `N/8` fraction and `Gifts M/177` count. The `E → Battle` picker shows live ROM **HP / Off / Def / EXP / LV / Spd**, item drops with exact ROM drop odds, and `$` rewards across all 55 encounters (with `L/R` ±8 page jumps and `R` Boss quick-jump), `E → Teleport` shows `#/25`, live per-place landmark/service guides and live Sanctuary `[OK]` / `[  ]` status across all 8 hubs (with `L/R` ±8 page jumps and `R` Regional Town jump), `Battle-Viewer.cmd` shows `#N/55 HP / O / D` with `Down` (+8 jump) and `E` live **Enemy Dossier** (ROM `EXP`/`$`/`LV`/`Spd`, exact drop odds, `Boss encounter (*)` badge & live `Dual-layer (VDP+VDC)` / `Single-layer (VDC)` hardware layer readout), and `Sprite-Viewer.cmd` shows `#N/21 +X new shades` with `Up/Down` (±5 jump) and live backdrop labels. In free exploration, the `E` field menu displays your current location, Sound Stone `m/8` progress, and local services guide. In combat, all four heroes display live **16-action Battle Command Cost, PP-Shortfall & Tactical Previews** plus a live **Turn Counter** (`T1`, `T2`...), and victory banners show the winning turn (`T<N>`), **`Wallet $<cash>  Wins <N>`**, `Next LV in <N> EXP`, and **`SMAAAASH!! YOU WON!`** on critical finishes (`2×` damage). Text speed and sound choices persist; **Slow** text speed streams dialogue progressively (`F` / `Space` completes a page immediately), while stereo output remains mono. All five cartridge **window flavors** (**Plain**, **Mint**, **Strawberry**, **Banana**, **Peanut**) apply across file setup, overworld dialogue, menus, Status, shops, ATMs and battles (and can be cycled live with **Left / Right** or **R**).

The first night follows a shortened path. The homecoming includes choices during the farewell and map loan. Some lines are shortened, and combat retains a streamlined action set alongside per-hero weapon offense and armor defense upgrades. The paired-board palettes, scene staging, display timing and menu animation can differ from a physical SNES.

The board selects both entire donor sets in BootHush v18, including optional memory expansions and the SVP. Its read-only cartridge is enlarged to 9 MiB for the new tile, camera and audio banks. This leaves all RAM capacities unchanged. The VDC, VCE, VDP and CPU models implement a subset of hardware behavior. The combined display uses a BootHush mixer and fixed layer order. This build runs on the virtual board and cannot be plugged into a stock console.

The MIT notice for TheRunaway5's source and the bundled emulator dependency notices accompany this build. The build reads your own cartridge image. Keep the generated game and its assets private. The public source repository omits the cartridge and generated game data.
