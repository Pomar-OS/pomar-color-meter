[🇧🇷 Português](README.md) · 🇺🇸 English

# Pomar Color Meter

The macOS Digital Color Meter: the colour of the pixels under the pointer, magnified, as RGB, percentage, hexadecimal or 16-bit.

Part of **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, which brings the Mac way of working to any computer running Ubuntu 24.04, especially old Macs. Development happens in `pomar-os`; this repository is a copy synced on every release, for anyone who wants to study or reuse just this program. The interface is in Brazilian Portuguese (in Pomar OS this app is called **Medidor de Cores**).

![Color Meter](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/medidor-cores.webp)

## What it does

- Small always-on-top window with a magnifier of the pixels under the pointer and the aperture box
- Aperture from 1 to 31 pixels: the colour is the average of the pixels inside it
- Show as Decimal (0–255), Percentage, Hexadecimal or 16-bit (0–65535); native values, sRGB or Display P3
- Lock Position, Lock X and Lock Y; while locked, the arrow keys move the point pixel by pixel
- Copy the colour as text (in the chosen format or #RRGGBB) or as an image; save the magnifier as PNG
- Light: reads only the small square under the pointer, and almost nothing while it is still; multiple monitors and HiDPI

## Shortcuts

| Shortcut | What it does |
|---|---|
| ⌘L | lock position |
| ⌘X / ⌘Y | lock X / lock Y |
| ← → ↑ ↓ | move the locked point (⇧: 10 px) |
| ⇧⌘C | copy colour as text |
| ⌥⌘C | copy colour as image |
| ⇧⌘H | show colour as hexadecimal |
| ⇧⌘S | save as image |

## Use

The easiest way is to install the whole of Pomar OS: see the [install guide](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALL.en.md).

To study or run just this program on Ubuntu 24.04 with KDE Plasma 5, the code is in `src/` (with `src/comum/`, the library shared by the apps). Dependencies for each app are listed in step `75-macos.sh` of pomar-os.

The names shown on screen come from the brand package (`src/comum/marca.py`).

## Tests

The `teste_*.py` files run headless (`QT_QPA_PLATFORM=offscreen`) with fake data and services.

## License and authors

GPL-3.0. Created by **Alan Grossi** and **Claude** (Anthropic), 2026.

