**English** · [Polski](README.pl.md)

# Ryujin III screen and dark LED fix

## Screen
Four live pages on the ROG Ryujin III Extreme display: CPU, GPU, memory, disks and network. The labels on the screen are in Polish.

The screen refreshes 8 times per second (previously once per second), and the gauges ease to new values. This is the practical limit: one frame takes about 115 ms to upload.

Pages change every 7 s. The program uses hidraw, so it does not detach the `rog_ryujin` driver and CoolerControl still sees the cooler sensors.

| | |
|---|---|
| ![CPU](docs/page1.png) | ![GPU](docs/page2.png) |
| ![Memory](docs/page3.png) | ![Disks](docs/page4.png) |

*Network, partition and process data in the images are examples.*

Built on [ryujin-screen](https://github.com/whereareiam/ryujin-screen) by whereareiam (MIT), which talks to the cooler.
```sh
git clone https://github.com/whereareiam/ryujin-screen
python3 -m venv ~/.local/share/ryujin-screen
~/.local/share/ryujin-screen/bin/pip install ./ryujin-screen
./install.sh screen
```

## Dark LEDs
**Symptom:** after boot the colour service reports success, yet the motherboard and cooler LEDs stay dark (they work in Windows).

**Fix** (asks for your password):
```sh
./install.sh led
~/.config/rgb/fix-dark-leds.sh
```
It resets the Aura USB controller (`0b05:19af`), switches it to Gen1 and sets the colour with OpenRGB. The colour is in `~/.config/rgb/color` (RRGGBB). Set `LEDS_PER_HEADER` in `colors.py` to match your strips.

This sequence fixed it once on the machine below, done by hand. The script itself and the behaviour after a reboot are untested.

## Best suited for
The LED scripts are written for this exact setup: an ASUS ROG STRIX board with three ARGB headers. On other boards check the device names and zones in `colors.py` first.

Linux with systemd, a ROG Ryujin III Extreme and an ASUS board with an Aura USB controller.

## Tested on
- Fedora 45, Hyprland 0.57.2, quickshell-git 0.3.2, [end4-pC](https://github.com/pctrade/end4-pC)
- AMD Ryzen 7 9800X3D, Radeon RX 7900 XT/XTX, ASUS ROG STRIX X870-A GAMING WIFI
- ROG Ryujin III Extreme, OpenRGB 1.0rc2

## License
MIT.
