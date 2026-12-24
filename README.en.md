# LotusLamp X

[Русский](README.md) | English

A simple Windows app for controlling Bluetooth RGB/ARGB LED strips directly from your PC — pick colors, run built-in effects, sync lighting to your screen (Ambilight), or react to music.

## Installation

Open the [latest release page](https://github.com/skaywhay/LotusLamp-PC/releases/latest) and download one of the two options:

- **LotusLampX-Setup.exe** — standard Windows installer. Creates shortcuts and does not require administrator privileges.
- **LotusLampX-Portable.zip** — portable version with no installation required. Extract the archive to any folder and run `LotusLampX.exe`.

Requires Windows 10 or Windows 11 and Bluetooth on your PC (built-in or USB adapter).

## Quick Start

1. Fully close your LED strip's mobile app on your phone (Bluetooth strips only accept one active connection at a time).
2. Make sure Bluetooth is turned on in Windows and launch **LotusLamp X**.
3. In the bottom-left panel, click **Scan**, pick your strip from the list, and click **Connect**.

On future launches, the app will reconnect to your strip automatically.

## Features

- **Color & Brightness** — one-click color presets, full color picker, individual Red/Green/Blue sliders, and master brightness.
- **Built-in Effects** — dynamic controller modes with animation speed control.
- **Screen Sync (Ambilight)** — matches your strip color to your monitor in real time. Choose which monitor and capture area to track (screen edges, full screen, or center for movies and games), plus smoothing, saturation, and brightness.
- **Music Sync** — reacts to audio on your PC. Capture sound from a **specific window or app** (such as just your browser or music player) or from the entire system. Includes 5 reactive modes, sensitivity, reactivity, brightness, and a fixed-brightness option.
- **Everyday Comfort** — minimize to system tray, launch with Windows, automatic update checks, and live language switching (Русский / English) in Settings.

## Global Hotkeys

Work even when the app is minimized to the system tray:

| Shortcut | Action |
| --- | --- |
| `Ctrl+Alt+L` | Turn strip on or off |
| `Ctrl+Alt+A` | Start or stop Ambilight |
| `Ctrl+Alt+M` | Start or stop Music Sync |

## Supported Strips

The app works with common Bluetooth LED controllers and detects the strip type automatically:

- **LotusLamp X** (usually appears as `ELK-BLEDOM` or `MELK-...`)
- **MR. Star** (usually appears as `GATT--DEMO` or `MR-...`)

## Troubleshooting

- **Strip is not found or fails to connect** — make sure the mobile app on your phone is completely closed (not just minimized) and the strip is powered on.
- **Colors do not match what you select** (for example, red shows up as green or blue) — go to **Settings → Color Order**, choose the matching order (`GRB`, `BRG`, etc.), and verify using the `R`, `G`, `B` test buttons right next to it.
- **Installer fails to launch** — download **LotusLampX-Portable.zip** from the release page, extract it, and run `LotusLampX.exe` directly.
