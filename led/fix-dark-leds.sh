#!/usr/bin/env bash
# Dark LEDs on the motherboard / cooler: re-plug the Aura controller in software, then set colours again.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)

for device in /sys/bus/usb/devices/*; do
    [[ $(cat "$device/idVendor" 2>/dev/null):$(cat "$device/idProduct" 2>/dev/null) == 0b05:19af ]] || continue
    echo "Resetting the Aura controller (sudo asks for your password)"
    echo 0 | sudo tee "$device/authorized" >/dev/null
    sleep 2
    echo 1 | sudo tee "$device/authorized" >/dev/null
    sleep 3
    exec python3 -I "$here/colors.py"
done
echo "No Aura controller 0b05:19af found" >&2
exit 1
