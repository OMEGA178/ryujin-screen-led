**English** · [Polski](README.pl.md)

# Ryujin III screen and dark LED fix

## Screen
Four live pages on the ROG Ryujin III Extreme display: CPU, GPU, memory, disks and network. The labels on the screen are in Polish.

The screen refreshes 8 times per second (previously once per second), and the gauges ease to new values. This is the practical limit: one frame takes about 115 ms to upload.

The "Tryb" (mode) tile on the CPU page shows `gry` (GameMode is active), `wydajność` (performance), `zrównoważony` (balanced) or `oszczędny` (power saver), instead of the raw governor name: with `amd-pstate-epp`, `powersave` does not mean a slowed-down CPU.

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
**Symptom:** the motherboard and cooler LEDs stay dark under Linux although the colour commands report success (they work in Windows). RAM, GPU and NZXT LEDs keep working.

**Fix:**
```sh
./install.sh led
systemctl --user start rgb-colors
```
The service switches the Aura controller (`0b05:19af`) to Gen1, sets the other devices with OpenRGB and finally enables the controller outputs and sets a static colour on the board headers (`aura_static.py`, packets as in [liquidctl](https://github.com/liquidctl/liquidctl)). No password or udev rule is needed beyond the access OpenRGB already has. The colour is in `~/.config/rgb/color` (RRGGBB).

The LEDs lit up on the machine below after enabling the outputs and setting the static colour. Behaviour after a reboot is not confirmed yet. An earlier version of this repository reset the controller over USB; that did not solve the problem and was removed. If you installed it, delete `/etc/udev/rules.d/72-aura-reset.rules`.

## Best suited for
The LED scripts are written for this exact setup: an ASUS ROG STRIX board with three ARGB headers. On other boards check the device names and zones in `colors.py` first.

Linux with systemd, a ROG Ryujin III Extreme and an ASUS board with an Aura USB controller.

## Tested on
- Fedora 45, Hyprland 0.57.2, quickshell-git 0.3.2, [end4-pC](https://github.com/pctrade/end4-pC)
- AMD Ryzen 7 9800X3D, Radeon RX 7900 XT/XTX, ASUS ROG STRIX X870-A GAMING WIFI
- ROG Ryujin III Extreme, OpenRGB 1.0rc2

## License
MIT.
