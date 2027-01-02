# APD — Awing Personal Developer

[**Bahasa Indonesia**](README.md) · **English**

<div align="center">
  <img src="assets/apd-128.png" alt="APD official logo" width="112">
  <p><strong>A lightweight IDE for Arduino, ESP32 and ESP-IDF.</strong></p>
</div>

APD is a lightweight development environment for editing projects, compiling and uploading firmware, and monitoring serial communication through a single interface. It is built with Python and Tkinter, focusing on a practical workflow for embedded development.

## Main features

- Code editor and project file management.
- Arduino CLI integration for compiling and uploading.
- ESP-IDF workflow support.
- Board and serial-port selection.
- Serial Monitor and Output panel.
- Bahasa Indonesia and English interface.

## Downloads

Download available packages from [GitHub Releases](https://github.com/khondak45-cloud/APD/releases).

## Windows installation

The Windows package prepared for version 0.7.0 is **apd-windows-installer.zip**, which contains **apd-0.7.0-setup.exe**.

1. Open [GitHub Releases](https://github.com/khondak45-cloud/APD/releases).
2. Download `apd-windows-installer.zip`.
3. Extract the ZIP archive to a folder of your choice.
4. Run `apd-0.7.0-setup.exe`.
5. Follow the installer instructions until setup is complete, then launch APD from its shortcut or installation location.

**Important:** the correct Windows package contains the `.exe` installer, not the project source code. The previously uploaded ZIP archive was incorrect because it contained source code. That upload has been corrected with the proper installer ZIP package.

### Toolchain requirements for compiling and uploading

APD provides the development interface; the relevant toolchain must still be available for the project type:

- Arduino: Arduino CLI and the appropriate board core.
- ESP32: the ESP32 board package matching your board.
- ESP-IDF: an ESP-IDF installation; Git may be required by your setup.
- A USB-to-serial driver matching the board's USB interface chip may need to be installed on Windows.

The board's serial port is usually listed as a COM port, such as `COM3` or `COM4`.

## Why is Windows 0.7.0 available before Linux 0.6.0?

The Windows 0.7.0 package could be prepared earlier because of a few small changes and optimizations to the Windows development and packaging process. These changes made it possible to prepare the Windows package without waiting for the complete Linux update.

Version numbers reflect package readiness on each platform, so Windows and Linux releases do not necessarily have to happen at the same time.

## Linux installation

Download the appropriate Linux package from [GitHub Releases](https://github.com/khondak45-cloud/APD/releases). For a universal `.run` package, run:

```bash
sh ./your-apd-package.run
```

For a Debian `.deb` package:

```bash
sudo apt install ./your-apd-package.deb
```

Replace the example filename with the actual package you downloaded.

## Basic usage

1. Create or open a sketch/project.
2. Select the appropriate board and port.
3. Edit code in the editor.
4. Run Compile to build the program.
5. Run Upload to flash the program to the board.
6. Use the Serial Monitor to view serial output.

## Keyboard shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl+N` / `Ctrl+O` / `Ctrl+S` | New sketch / Open / Save all |
| `Ctrl+Shift+N` | New file in project |
| `Ctrl+R` / `Ctrl+U` / `Ctrl+Shift+U` | Compile / Upload / Upload + Monitor |
| `Ctrl+Space` | Word suggestions |
| `Ctrl+D`, `Alt+Up/Down`, `Ctrl+/` | Duplicate line, move line, comment |
| `Ctrl+F`, `Ctrl+W` | Find, close tab |

Double-click an `error` line in the Output tab to jump to the related line.

## Language

APD supports Bahasa Indonesia and English. The language setting is available under **Settings > Bahasa / Language** and takes effect after restarting the application.

## Contributions

Bug reports, feature suggestions, documentation improvements and pull requests are welcome.

- [Repository](https://github.com/khondak45-cloud/APD)
- [Issues](https://github.com/khondak45-cloud/APD/issues)
- [Releases](https://github.com/khondak45-cloud/APD/releases)

When reporting an issue, include the APD version, operating system, board, error message and reproduction steps. Do not include credentials or personal information.

## License

GNU GPL v3 or later (GPL-3.0-or-later). See [LICENSE](LICENSE) for the full terms.
