# APD - Awing Personal Developer

[Bahasa Indonesia](README.md) · **English**

![logo](assets/apd-128.png)

**A lightweight IDE for Arduino and ESP32** on Linux (Windows: experimental). Compile and upload sketches with
**arduino-cli**, build **ESP-IDF** projects, and watch your board in the **Serial Monitor**. A lightweight Arduino IDE
alternative for older laptops, written in Python + Tkinter. Supports ESP32, ESP32-S3, ESP32-C3 and Arduino boards.

![APD screenshot](docs/tampilan.png)

## An apology

I misunderstood the Windows version: `apd-*-windows.zip` is still raw source code, not a ready-to-use app. Install Python first, then run `packaging\pasang_windows.bat`. Sorry for the confusion. An `.exe` installer is in progress and not yet tested. — Alkha

## New in 0.7.0

- OTA: 10 s board discovery, failure hints, password masked in Output.
- Example programs (**Files panel > Example programs...**).
- Windows installer built by GitHub Actions (experimental).

## OTA upload

Upload a sketch with ArduinoOTA over USB once. Then type the board IP in the port box, click Upload and enter the OTA password.

## Updating

Install the new version over the old one: `sudo apt install ./apd_0.7.0_all.deb` or `sh apd-0.7.0-linux.run`, the same way you first installed it.

## Building the Windows installer

Push to GitHub, open **Actions > windows**, then download the `apd-windows-installer` artifact.

## Installing (every Linux distro)

Download `apd-0.6.2-linux.run`, then:

```
sh apd-0.6.2-linux.run
```

The installer recognizes your distro (apt, dnf, pacman, zypper, apk, xbps) and offers to install missing system
packages (Tkinter, zenity, pyserial). APD itself is installed in your own folder, **without root**.
Options: `--yes` (agree to everything), `--no-deps` (do not touch system packages), `--extract`.

Alternative for the Debian/Ubuntu/Mint family: `sudo apt install ./apd_0.6.2_all.deb`.
Uninstall: `sh packaging/uninstall.sh` (add `--purge` to also remove data and settings).

## Automatic first-run setup (once only)

The first time APD opens, it recognizes your system (OS, architecture, distro) and offers to:

1. install the matching official **arduino-cli** build (Linux 64bit / ARM64 / ARMv7 / ARMv6 / 32bit), verified with
   SHA-256, stored in `~/.local/share/apd/bin`, no root needed
2. create the folders and the arduino-cli configuration (`~/Arduino`, `~/.arduino15`)
3. (optional) install the ESP32 board package (large download)
4. (optional) install ESP-IDF (several GB, unchecked by default; also available from the **ESP-IDF** panel)
5. (optional) serial port permission (group `dialout`/`uucp`, asks for your password via pkexec)

You only approve. Once it finishes or you skip it, the setup **never appears again**. Existing users whose
arduino-cli is already complete are not asked anything. If a step fails (e.g. no internet), APD asks again at the
next launch until it succeeds or you choose Skip. Run it manually from **Settings > Run the initial setup again**.

## Serial ports

Boards are detected automatically when plugged in or removed. The list shows only real port names
(e.g. `/dev/ttyUSB0`, `COM3`) and stays empty when no board is connected.

## Windows (experimental)

Not yet tested on real Windows. To install: install Python 3 (with tcl/tk), extract `apd-0.6.2-windows.zip`, then run `packaging\pasang_windows.bat`. ESP-IDF also needs Git.

## Language

APD is available in **Bahasa Indonesia** and **English**. By default it follows the system language; change it in
**Settings > Bahasa / Language** (applies after restarting APD). To add another language, copy `locale/en.json` to
`locale/<code>.json`, translate the values, then run `python3 tests/cek_terjemahan.py`.
Existing users stay on Indonesian until they choose otherwise.

## Requirements

| Need | How |
|---|---|
| Arduino sketches | `arduino-cli` + a board core (e.g. `arduino-cli core install esp32:esp32`) |
| ESP-IDF projects | ESP-IDF installed (`./install.sh` in the ESP-IDF folder, e.g. `~/esp/esp-idf`) |
| Serial port permission | `sudo usermod -aG dialout $USER`, then log out and in |

Not sure what is missing? Open **Settings > Diagnostics**.

## Using ESP-IDF

1. Open the **ESP-IDF** panel on the side. If ESP-IDF is not found automatically, choose its folder (the one with `export.sh`).
2. **New ESP-IDF project...** creates a project skeleton (CMakeLists.txt + main/main.c), or use **Open ESP-IDF project...**.
   Opening any file inside an ESP-IDF project also switches on ESP-IDF mode automatically.
3. Pick the chip and click **Set target**. **Configuration (menuconfig)** opens in a terminal window.
4. Toolbar buttons: **Compile** = build, **Upload** = flash, **Run** = flash then open the Serial Monitor.
5. New `.c`/`.cpp` files in `main/` are registered in `main/CMakeLists.txt` automatically.

## Keys and shortcuts

| | |
|---|---|
| Ctrl+N / Ctrl+O / Ctrl+S | New sketch / Open / Save all |
| Ctrl+Shift+N | New file in the project |
| Ctrl+R / Ctrl+U / Ctrl+Shift+U | Compile / Upload / Upload + Monitor |
| Ctrl+Space | Word suggestions |
| Ctrl+D, Alt+Up/Down, Ctrl+/ | Duplicate line, move line, comment |
| Ctrl+F, Ctrl+W | Find, close tab (middle-click on a tab works too) |

Double-click an `error` line in the Output tab to jump to that line.

## Code layout

```
apd_engine.py   engine: config, processes, arduino-cli, ESP-IDF, serial (no Tkinter, unit-tested)
apd_setup.py    first-run setup: system detection, verified arduino-cli download (unit-tested)
apd_i18n.py     interface translation (catalogs in locale/*.json)
apd_app.py      main Tkinter window
apd_ui/         editor, panels, setup window, icons, theme, widgets
assets/         logo (SVG, PNG, ICO)
packaging/      .desktop, install.sh (universal), buat_run.sh, buat_deb.sh
tests/          test_engine.py, test_setup.py, test_i18n.py, cek_terjemahan.py, cek_nama.py
tools/          helper that wraps text for translation
buat_ikon.py    logo generator
```

Settings are stored in `~/.config/apd/config.json`.

## Roadmap

- Test and polish Windows support
- The logo is temporary; replace the files in `assets/` and run `sh packaging/buat_deb.sh`
- AppImage / Flatpak / RPM packages

## License

GNU GPL v3 or later (GPL-3.0-or-later). See [LICENSE](LICENSE). Copyright (c) 2026 Alkha.
Versions 0.5.0 and earlier released under MIT remain under MIT.
