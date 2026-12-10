# CLAUDE 9000 — your Claude limits, floating in glass

![CLAUDE 9000](images/hero.png)

A tiny retro desk computer that shows your **Claude usage limits** — 5‑hour session, weekly limit and Fable 5.2 limit, plus the reset timer — floating inside a 30 mm glass cube.
Plug it into your PC over USB and the limits appear instantly. No more typing `/usage` mid‑prompt.

> Works with Claude. **Not affiliated with or endorsed by Anthropic.**
> The PC app reads your usage from an unofficial Claude endpoint. Anthropic can change it at any time, and then the app may stop working until it's updated.

## What's in this folder
| Folder | What it is |
|---|---|
| `hardware/` | 3D print files: 14 fronts (CLAUDE 9000, blank, 12 themes). In every front folder: `1_one_color` (STL, any printer) and `2_multicolor` (ready 3MF). STEP files for editing. |
| `firmware/` | Code for the board (Arduino) |
| `pc-app/` | Small Windows app that sends your Claude limits to the cube over USB |
| `images/` | Photo of the finished build |

**Quick start:** buy the parts → print the case → assemble → flash the firmware → run the PC app. Every step is below.

**Download everything** (build guide PDF + 3D files + code): https://drive.google.com/drive/folders/1OUDnJUovWHXpOkIKiLqVpFhWxePeb2lr

## Easiest way: let Claude do it
You use Claude anyway, so let it do the software part. Give this folder to your Claude, best **Claude Code** on your computer. [`CLAUDE_INSTRUCTIONS.md`](CLAUDE_INSTRUCTIONS.md) is a step-by-step guide written for Claude (flashing, PC app, autostart on Windows / Mac / Linux, data protocol, how to add your own screens). Write:

> Read CLAUDE_INSTRUCTIONS.md and set up my CLAUDE 9000 so it works like the original: I plug in USB and the limits appear.

Claude will check your system, install what is missing, flash the board and adapt the PC app if needed. Or do it yourself, everything is below.

## How it works
- A 240×240 screen lies face‑up under a **50/50 beam‑splitter cube**. The cube's diagonal half‑mirror reflects the screen, so the image looks like it floats inside the glass.
- A small Python app on your PC reads your Claude limits (the same login Claude Code uses) and sends them to the board over USB every 2 minutes.
- The firmware draws three battery bars: **Session**, **Week**, **Fable 5.2**, and the time to the next reset.

## Parts
| Part | Qty | Notes |
|---|---|---|
| Waveshare **ESP32‑C6‑LCD‑1.3** (1.3" 240×240 ST7789) | 1 | the board with screen, about $10 |
| **30 mm beam‑splitter cube** (50/50, "half‑mirror prism") | 1 | **must be 30 × 30 × 30 mm**, other sizes won't fit |
| PLA filament | ~40 g | one colour on any printer, or several colours with AMS (then 80–130 g, see Print) |
| M2 brass heat‑set inserts | 4 | for the head |
| M2×4 screws | 4 | board to base |
| M2×8 screws | 4 | head to base |
| Rubber feet Ø6 mm | 4 | optional |
| USB‑C **data** cable | 1 | charge‑only cables won't work |

### Where to buy
- **Board:** official Waveshare page: https://www.waveshare.com/esp32-c6-lcd-1.3.htm (take the **standard version**, without pin headers). The one I used (AliExpress, Diymore store): https://www.aliexpress.com/item/1005011657630122.html. That listing says it has a QMI8658 motion sensor; it does not, and the project does not need it.
- **Glass cube:** the one I used (AliExpress, LDOPTIC store): https://www.aliexpress.com/item/1005007328666709.html. **Choose the 30mm option!** The case only fits a 30 × 30 × 30 mm cube. Any other 30 mm 50/50 beam splitter cube works too.
- **Screws:** https://www.aliexpress.com/item/4000784829771.html (M2 × 4 mm and M2 × 8 mm, 4 of each)
- **Inserts:** https://www.aliexpress.com/item/1005006967339727.html (M2)

### No screws? Use glue
Don't want to buy screws and inserts? Glue the board into the base and the head onto the base with superglue. Then you only need the print, the board, the cube and a USB cable. **But first** check that the cube sits straight on the screen and the picture looks right: once glued, it will be hard to take apart.

## Print
Every CLAUDE 9000 = **head** (top part, the same for every front) + **base** (bottom part with the front you like).

![All fronts](images/ALL_FRONTS.png)

**Open the folder of the front you like.** Inside are 2 folders:

| Folder | What's inside | How to print |
|---|---|---|
| `1_one_color/` | `..._1_top_head.stl` + `..._2_bottom_base.stl` | **Any printer, one colour.** Print both files. The name and the icons are 1 mm deep pockets: fill them with paint (an acrylic paint marker works well) or leave them plain. |
| `2_multicolor/` | `..._multicolor.3mf` | **Printer with several colours** (Bambu AMS and similar). Open the 3MF in Bambu Studio or OrcaSlicer. Head and base are already on the plate and every part already has its colour. Press Slice, then Print. |

**Other colours?** In the 3MF, click a colour square in the filament list and pick your colour. Everything with that number changes. Every letter and every icon is its own part, so you can even give each letter its own colour: click the letter in the object list and change its filament number.

Fronts: `1_CLAUDE_9000/` (the original), `2_BLANK/` (no name, one colour: head + base) and 12 themes: `BTC_9000/`, `STONKS_9000/`, `METEO_9000/`, `MEET_9000/`, `GAMER_9000/`, `MUSIC_9000/`, `FOLLOW_9000/`, `FOCUS_9000/`, `COMMIT_9000/`, `PRINT_9000/`, `PC_9000/`, `ORBIT_9000/`.
Extra: `0_HEAD_fits_all_bases/` is the head alone (for a second front). `9_STEP_for_editing/` has the STEP files (CAD) of every part: change the name, the icons or anything else in Fusion, Onshape, FreeCAD or SolidWorks.

Good to know about the 3MF files:
- I made and tested them in Bambu Studio on a Bambu Lab H2S. If you have another printer, Bambu Studio asks about the printer: choose yours. The parts also fit an A1 mini plate.
- Multicolour takes about 4–7 hours and 80–130 g of filament. Only about 35 g is the print itself, the rest is waste from the colour changes.
- PrusaSlicer, Cura or another slicer: use `1_one_color/` or the STEP files.

Settings (already set in the 3MF): 0.4 mm nozzle, 0.16 mm layers, 3 walls, 15 % infill, no supports, seam **Back**. For the one-colour STL the same; the head is fine with 0.20 mm layers.

The themes are only fronts; the firmware shows your Claude limits. Want the screen to show weather, Bitcoin and so on? Ask your Claude (see "Make it yours").

## Assemble
1. Melt the 4 M2 inserts into the head.
2. Put the board into the base (the side buttons slide into the slots), screw it from below with 4× M2×4.
3. Place the glass cube on the screen.
4. Put the head on and screw it from below with 4× M2×8.

## Flash the firmware
1. Arduino IDE + **esp32 core 3.x** (Espressif).
2. Libraries: **Adafruit GFX**, **Adafruit ST7735 and ST7789**.
3. Board: **ESP32C6 Dev Module**, **USB CDC On Boot: Enabled** (important — otherwise the PC can't talk to it).
4. Open `firmware/KubikLimits/KubikLimits.ino`, optionally put your name into `NICK` (empty = no name on the screen), upload.
5. If the image is upside down in your case, set `ROTATE_180` to `1`.

## PC app (Windows)
Needs a Claude subscription and **Claude Code** installed on the same PC.

**Tested only on Windows 11.** On Mac or Linux the limits part may need small changes (for example, on a Mac Claude Code may keep the login in the Keychain instead of a file), and the "task done" notifications work only on Windows. Easiest: ask your Claude to adapt `kubik_sender.py` for your system.


1. Install Python 3 and run `pip install -r pc-app/requirements.txt`.
2. Make sure you're logged in to **Claude Code** on this PC (`claude` → `/login`). The app reads that login from `~/.claude/.credentials.json`; it never sends it anywhere except Anthropic.
3. Run `python pc-app/kubik_sender.py` — the cube shows your limits.
4. Start it automatically with Windows: run `pc-app/install_autostart.bat` (undo with `remove_autostart.bat`).

## Make it yours
The cube is just a tiny screen that shows whatever your computer sends it. Ask your Claude to help you build your own design, other data (weather, Bitcoin, a clock, a focus timer, follower count, printer progress, music), a Wi-Fi mode without a PC, or your own front panel from the STEP files. `CLAUDE_INSTRUCTIONS.md` explains how everything works, so you can just say: "Add a weather screen to my CLAUDE 9000."

## Need help?
If something doesn't work or you need more help, message me on Instagram: [@and_lsk](https://www.instagram.com/and_lsk/). I'm happy to help when I find a free minute.

## License
- Code (firmware + PC app): MIT — see [`LICENSE`](LICENSE).
- 3D files: CC BY 4.0 — use and remix, please credit **@and_lsk**.

Made by [@and_lsk](https://www.instagram.com/and_lsk/) in Bremen.
