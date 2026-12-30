#!/usr/bin/env bash
# Usage: ./install.sh screen|led
# screen needs ryujin-screen (https://github.com/whereareiam/ryujin-screen) in ~/.local/share/ryujin-screen
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
units=$HOME/.config/systemd/user

case ${1:-} in
screen)
    venv=$HOME/.local/share/ryujin-screen
    [[ -x $venv/bin/python ]] || { echo "Install ryujin-screen into $venv first (see README)" >&2; exit 1; }
    "$venv/bin/pip" install hidapi pillow
    mkdir -p "$HOME/.config/ryujin-screen" "$units"
    cp "$here"/screen/*.py "$HOME/.config/ryujin-screen/"
    cp "$here/system/ryujin-screen.service" "$units/"
    sudo cp "$here/system/71-ryujin-screen.rules" /etc/udev/rules.d/
    sudo udevadm control --reload
    sudo udevadm trigger
    systemctl --user daemon-reload
    systemctl --user enable --now ryujin-screen
    ;;
led)
    command -v openrgb >/dev/null || { echo "Install OpenRGB first" >&2; exit 1; }
    mkdir -p "$HOME/.config/rgb" "$units"
    cp "$here"/led/{aura_gen1.py,colors.py,fix-dark-leds.sh} "$HOME/.config/rgb/"
    [[ -f $HOME/.config/rgb/color ]] || cp "$here/led/color" "$HOME/.config/rgb/"
    cp "$here/system/rgb-colors.service" "$units/"
    # lets the service reset the Aura controller at every login (sudo asks once)
    sed "s/@GROUP@/$(id -gn)/g" "$here/system/72-aura-reset.rules" | sudo tee /etc/udev/rules.d/72-aura-reset.rules >/dev/null
    sudo udevadm control --reload
    sudo udevadm trigger --action=add --subsystem-match=usb --attr-match=idVendor=0b05 --attr-match=idProduct=19af
    systemctl --user daemon-reload
    systemctl --user enable rgb-colors
    ;;
*)
    echo "Usage: $0 screen|led" >&2
    exit 1
    ;;
esac
