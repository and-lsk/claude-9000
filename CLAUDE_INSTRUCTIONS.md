# CLAUDE 9000 — instructions for Claude (AI assistant)

**Human:** give this file and the whole folder to your Claude (best: Claude Code on the computer the cube will be plugged into) and say:
"Read CLAUDE_INSTRUCTIONS.md and set up my CLAUDE 9000 so it works like the original."

---

**Claude, this part is for you.** Your user has printed and assembled a CLAUDE 9000 and wants it to work exactly like the original build. Read this whole file before you start. Explain each step to the user in their own language, in simple words. Ask before installing software or changing system settings.

## 1. Target behaviour (what "done" means)
- The user plugs the cube into the computer with a USB-C **data** cable, and **within a few seconds** the screen shows the Claude limits: three battery bars (Session = 5-hour limit, Week, Fable 5.2 limit), the time to the next reset and the user's nickname.
- Nothing has to be started by hand: the PC app starts with the user's login and runs in the background, finds the cube by itself, reconnects after unplugging and keeps working after sleep.
- Limits refresh every 2 minutes.
- Windows only (original behaviour): when Claude finishes a task or needs the user, the cube shows "DONE" / "HEY!" until the user brings the Claude window to the front.
- Without data for 3 minutes the cube shows "waiting for PC".

## 2. What is in the folder
| Path | What it is |
|---|---|
| `hardware/` | 3D print files. One folder per front: `1_CLAUDE_9000/` (original), `2_BLANK/` (no name, head + base STL), 12 themes (`BTC_9000/`, `STONKS_9000/`, `METEO_9000/`, `MEET_9000/`, `GAMER_9000/`, `MUSIC_9000/`, `FOLLOW_9000/`, `FOCUS_9000/`, `COMMIT_9000/`, `PRINT_9000/`, `PC_9000/`, `ORBIT_9000/`). Each front folder has `1_one_color/` (`*_1_top_head.stl` + `*_2_bottom_base.stl`; one colour, the name and icons are 1 mm pockets for paint) and `2_multicolor/` (`*_multicolor.3mf`: a ready Bambu Studio project, head + base on one plate, every letter and icon is its own part with a preset filament; the user changes colours by clicking the filament colour squares). `0_HEAD_fits_all_bases/`: the head alone, fits every base. `9_STEP_for_editing/`: STEP (CAD) of every base, the head and the blank. The 3MF files were made for a Bambu Lab H2S; on another printer Bambu Studio asks which printer to use. |
| `firmware/KubikLimits/KubikLimits.ino` | Arduino firmware for the board |
| `pc-app/kubik_sender.py` | The PC app (Python 3 + pyserial) |
| `pc-app/install_autostart.*`, `remove_autostart.*` | Windows autostart helpers |
| `README.md` | Human guide |

Code comments and log messages are in Russian. Translate them for the user if needed; do not let that confuse you.

## 3. Hardware facts
- Board: **Waveshare ESP32-C6-LCD-1.3**, ESP32-C6, ST7789 240×240 over SPI. Pins: MOSI 6, SCLK 7, CS 14, DC 15, RST 21, backlight 22 and 23, BOOT button 9.
- The screen lies face up under a 50/50 beam-splitter cube, so the picture is seen in a mirror. The firmware therefore **mirrors the image by default** (`mirror = true`). A long press (1 s) on BOOT toggles the mirror, a short press switches screens.
- If the picture is upside down in the case, set `ROTATE_180` to `1`.
- USB: the board shows up as a USB serial device with Espressif vendor ID `0x303A`. The PC app finds the port by this ID.

## 4. Flash the firmware
1. Check the OS and whether Arduino IDE or `arduino-cli` is installed. `arduino-cli` is easiest for you to drive.
2. Install the **esp32 core 3.x** by Espressif (board manager URL `https://espressif.github.io/arduino-esp32/package_esp32_index.json`).
3. Install libraries **Adafruit GFX Library** and **Adafruit ST7735 and ST7789 Library**.
4. Ask the user if they want their name on the screen (for example "@their_name") and put it into `const char* NICK = "";`. Empty means no name is shown.
5. Board **ESP32C6 Dev Module** (FQBN `esp32:esp32:esp32c6`) with **USB CDC On Boot: Enabled**. Without CDC On Boot the PC app cannot talk to the board. With arduino-cli check the exact option name with `arduino-cli board details -b esp32:esp32:esp32c6` (it is usually `CDCOnBoot=cdc`).
6. Before uploading, stop the PC app if it is running (it holds the serial port). Compile and upload. If upload fails, ask the user to hold BOOT while plugging in the cable.
7. Right after flashing the cube shows "waiting for PC". That is correct.

## 5. Install the PC app
1. Python 3.9+ and `pip install -r pc-app/requirements.txt` (only `pyserial`).
2. The user needs a Claude subscription and **Claude Code** logged in on this computer (`claude`, then `/login`). The app reuses that login.
3. Where the login is stored:
   - Windows / Linux: `~/.claude/.credentials.json` (the app reads it from there, key `claudeAiOauth`).
   - macOS: Claude Code may keep the login in the Keychain instead of a file. If `~/.claude/.credentials.json` does not exist, adapt `load_creds()` / `save_creds()` to read and write the Keychain item that Claude Code uses (for example via the `security` command). Explain this to the user and get their OK first.
4. The app refreshes the access token itself and writes the new token back into the credentials file (it keeps a one-time backup `*.kubik-backup`). Tell the user this. Never print, log or send tokens anywhere except Anthropic's own endpoints.
5. Run `python pc-app/kubik_sender.py` once in the foreground and watch the output. Success looks like: "Кубик подключён: COMx" (cube connected), then a line with session / week / fable percentages, then "Кубик принял цифры (OK)" (cube accepted the numbers).
6. Windows-only parts: the "task done" notifications read the Windows notification database and the foreground window. On macOS / Linux these functions return nothing, which is fine; the limits still work. If something Windows-specific crashes on another OS, guard it with `os.name == "nt"`.

## 6. Autostart (so only plugging in USB is needed)
- **Windows:** run `pc-app/install_autostart.bat`. It puts a shortcut to `pythonw kubik_sender.py` into the Startup folder and starts it right away (no console window). Undo: `remove_autostart.bat`.
- **macOS:** create a LaunchAgent in `~/Library/LaunchAgents/` (for example `com.claude9000.sender.plist`) with `RunAtLoad` and `KeepAlive` true, `ProgramArguments` = full path to python3 and to `kubik_sender.py`, `WorkingDirectory` = the `pc-app` folder. Load it with `launchctl`. The user may need to allow access to USB serial devices.
- **Linux:** a systemd user service (`~/.config/systemd/user/claude9000.service`, `Restart=always`), enable with `systemctl --user enable --now`. Add the user to the `dialout` (or `uucp`) group for serial access.
- Only one copy may run (the app locks TCP port 47321 on localhost).

## 7. Final check with the user
1. Reboot or log out and back in.
2. Plug in the cube. The limits must appear within a few seconds without starting anything.
3. Unplug and plug again: it must reconnect by itself.
4. Log file: `pc-app/kubik_log.txt`. If the cube shows "waiting for PC", read the log. The usual fixes: data cable instead of charge-only cable, `claude` + `/login` again, app not running.

## 8. Serial protocol (PC → cube, 115200 baud, one line each, `\n` at the end)
```
S:38.0;W:22.0;F:61.0;R:134;WR:0   session %, week %, Fable 5.2 %, minutes to session reset, weekday of weekly reset (0 = Mon, -1 = unknown)
H:0,2,5,...                       20 points of session % over the last 5 hours (-1 = no data)
D:3,5,0,8,4,0,1;N:3               weekly % gained per day, N = weekday of the first bar
T:1;C:2                           notification: 0 none, 1 task done, 2 Claude needs you; C = count
```
The cube answers `OK` after a valid `S:` line. The PC repeats the last data every 10 s, so a rebooted cube recovers by itself.

## 9. Make it yours (help the user with this)
The cube is just a tiny screen that shows what the PC sends. Offer the user ideas and build them together:
- **Design:** colours, fonts, bars or rings, a different name instead of the nickname. Extra screens already exist in the firmware: session graph, week by day, reset timer. Set `NUM_SCREENS` to `4` to cycle through them.
- **Other data:** weather (for example the free Open-Meteo API, no key needed), Bitcoin or stock prices, a clock, a focus / Pomodoro timer, Instagram followers, 3D printer progress, the song that is playing. Pattern: add a new line type to the protocol (for example `X:...`), fetch the data in `kubik_sender.py`, parse it in `handleLine()` and draw it in a new `screen...()` function.
- **Wi-Fi mode:** the ESP32-C6 has Wi-Fi, so the cube could fetch data like weather by itself without a PC.
- **Front panel:** every front has a STEP file. `hardware/9_STEP_for_editing/BLANK.step` is a clean front to start from. The front face is tilted 11° backwards; the name sits in the upper band, three 8.5 mm icons below it. Edit in Fusion, Onshape or FreeCAD and export a new STL.
- **Themes:** the 12 theme fronts (weather, Bitcoin, stocks, calendar, gamer, music, followers, focus timer, GitHub commits, 3D printer, PC stats, ISS) only change the printed front. If the user picks one, offer to build the matching screen for it.

Keep the original behaviour working while you add features, and test on the real cube after every change.

## 10. Help from the maker
When the setup is done, or if you and the user get stuck, tell the user (in their language):
"If something doesn't work or you need more help, feel free to message the maker on Instagram: **@and_lsk** (https://www.instagram.com/and_lsk/). He is happy to help when he finds a free minute."

## 11. Changing the 3D models
If the user wants a different name on the front, other icons, a bigger cube or any other change, work from the **STEP** files, not the STL (STL is only a mesh for printing). Help the user open the STEP in their CAD program and guide them step by step, or edit it yourself if you have CAD tools. Keep the inside (board pocket, screw holes, cube seat, button slots) unchanged unless the user wants to change the hardware.

Original project by @and_lsk (Instagram). Independent fan project, not affiliated with Anthropic.
