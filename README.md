# APD - Awing Personal Developer

![logo](assets/apd-128.png)

A lightweight IDE for **Arduino** (through arduino-cli) and **ESP-IDF**, built with Python + Tkinter.

## Installation (All Linux Distributions)

Download `apd-0.4.0-linux.run`, then run:

```bash
sh apd-0.4.0-linux.run
```

The installer detects your Linux distribution (apt, dnf, pacman, zypper, apk, xbps) and offers to install missing system packages such as Tkinter, zenity, and pyserial. APD itself is installed in your user directory, **without requiring root privileges**.

Options: `--ya` (accept everything), `--tanpa-dep` (do not install system packages), `--ekstrak` (extract only).

Alternative for Debian/Ubuntu/Mint-based distributions:

```bash
sudo apt install ./apd_0.4.0_all.deb
```

Uninstall:

```bash
sh packaging/uninstall.sh
```

Add `--bersih` to also remove application data and settings.

## Automatic Setup (One-Time)

When APD is launched for the first time, it detects your system (OS, architecture, and distribution), then offers to:

1. Install the appropriate official **arduino-cli** build (Linux 64-bit / ARM64 / ARMv7 / ARMv6 / 32-bit), verified using SHA-256 and stored in `~/.local/share/apd/bin` without root privileges.
2. Create the arduino-cli directories and configuration (`~/Arduino`, `~/.arduino15`).
3. Optionally install ESP32 board support (a large download).
4. Optionally configure serial port permissions (the `dialout`/`uucp` groups, requesting your password through pkexec).

Simply approve the setup. Once completed or skipped, the setup wizard will not appear again.

Existing users with a complete arduino-cli installation will not be prompted.

If a step fails (for example, due to no internet connection), APD will ask again on the next launch until setup succeeds or you choose to skip it.

You can run it manually through **Settings > Run Initial Setup Again**.

Windows support is planned.

## Requirements

| Requirement | Instructions |
|---|---|
| Arduino sketches | `arduino-cli` + board core (e.g. `arduino-cli core install esp32:esp32`) |
| ESP-IDF projects | ESP-IDF installed (run `./install.sh` in the ESP-IDF directory, e.g. `~/esp/esp-idf`) |
| Serial port permissions | `sudo usermod -aG dialout $USER`, then log out and log back in |

Not sure what is missing? Open **Settings > Diagnostics**.

## Using ESP-IDF

1. Open the **ESP-IDF** side panel. If ESP-IDF is not detected automatically, select its directory (the one containing `export.sh`).
2. **New ESP-IDF Project...** creates a project template (`CMakeLists.txt` + `main/main.c`), or choose **Open ESP-IDF Project...**. Opening any file inside an ESP-IDF project also automatically activates ESP-IDF mode.
3. Select your chip, then click **Set Target**. **Configuration (menuconfig)** opens in a terminal window.
4. Toolbar buttons:
   - **Compile** = build
   - **Upload** = flash
   - **Run** = flash and open the Serial Monitor
5. New `.c`/`.cpp` files inside `main/` are automatically registered in `main/CMakeLists.txt`.

## Keyboard Shortcuts

| Shortcut | Action |
|---|---|
| Ctrl+N / Ctrl+O / Ctrl+S | New sketch / Open / Save all |
| Ctrl+Shift+N | New file in project |
| Ctrl+R / Ctrl+U / Ctrl+Shift+U | Compile / Upload / Upload + Monitor |
| Ctrl+Space | Code completion suggestions |
| Ctrl+D, Alt+Up/Down, Ctrl+/ | Duplicate line, move line, comment |
| Ctrl+F, Ctrl+W | Find, close tab (middle-click on a tab also works) |

Double-click an `error` line in the Output tab to jump to its location.

## Code Structure

```text
apd_engine.py   Core engine: config, processes, arduino-cli, ESP-IDF, serial (no Tkinter, includes unit tests)
apd_setup.py    Initial setup: system detection, verified arduino-cli download, setup (includes unit tests)
apd_app.py      Tkinter interface
assets/         Logo (SVG, PNG, ICO)
packaging/      .desktop, install.sh (universal), buat_run.sh, buat_deb.sh
tests/          python3 tests/test_engine.py and tests/test_setup.py
buat_ikon.py    Logo generator
```

Settings are stored in `~/.config/apd/config.json`.

## Roadmap

- Windows version (the core is already prepared for cross-platform use; Windows ESP-IDF support is planned).
- The current logo is temporary; replace the files in `assets/` and run `sh packaging/buat_deb.sh`.
- AppImage / Flatpak / RPM packages.

## License

MIT. See the [LICENSE](LICENSE) file.

Copyright (c) 2026 Alkha.
