# LotusLamp X

[Русский](README.md) | English

A Windows desktop application for controlling Bluetooth LE (BLE) RGB/ARGB LED strips from your PC.

## Supported Controllers

- **LotusLamp X / ELK-BLEDOM** (`7E ... EF` protocol)
- **MR. Star / GATT--DEMO** (`BC ... 55` protocol)

The protocol is detected automatically on connection (and can also be selected manually in Settings). For LED strips with non-standard channel wiring, RGB channel order calibration (`RGB`, `GRB`, `RBG`, `GBR`, `BRG`, `BGR`) is available along with `R / G / B` test buttons.

## Features

- **Color**: quick presets, system color picker, individual R/G/B channel sliders, and master brightness.
- **Effects**: built-in dynamic controller modes with animation speed control.
- **Screen (Ambilight)**: real-time monitor color sync with monitor selection, capture zones (edges, full screen, center), FPS, smoothing, saturation, brightness, and minimum brightness controls.
- **Music**: audio visualizer supporting per-window / per-app audio capture (Windows WASAPI Process Loopback) as well as system-wide loopback; 5 reactive modes (Beat Flash, Beat Color Switch, Smooth Bass, RGB Spectrum, Club Drive); sensitivity, reactivity, brightness, and fixed-brightness controls; 3-band analyzer and beat indicator.
- **Windows Integration**: system tray support, launch at Windows startup, auto-connect to the last strip, live RU/EN interface language switcher, and automatic update checks via GitHub Releases.

## Global Hotkeys

| Shortcut | Action |
| --- | --- |
| `Ctrl+Alt+L` | Turn strip on or off |
| `Ctrl+Alt+A` | Start or stop Ambilight |
| `Ctrl+Alt+M` | Start or stop Music Sync |

## Installation

Prebuilt binaries are published on [GitHub Releases](https://github.com/skaywhay/LotusLamp-PC/releases):

- `LotusLampX-Setup-<version>.exe` — Windows installer (installs per-user, no administrator privileges required).
- `LotusLampX-Portable-<version>.zip` — portable build: extract the archive and run `LotusLampX.exe`.

## Running from Source

Requirements: Windows 10/11, Bluetooth adapter with BLE support, Python 3.12+.

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python main.py
```

## Building a Release Locally

To build the portable ZIP archive and Windows installer (requires Inno Setup 6 for the `.exe` installer), run in PowerShell:

```powershell
.\build_release.ps1
```

The resulting `LotusLampX-Portable-<version>.zip` and `LotusLampX-Setup-<version>.exe` files will be placed in the `release/` folder.

## Bluetooth Note

BLE LED controllers only accept a single active connection at a time. Make sure to close the strip's mobile app on your phone before connecting from your PC.
