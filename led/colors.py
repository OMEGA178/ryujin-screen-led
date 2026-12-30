#!/usr/bin/env python3
"""One colour on every LED. Gen1 mode first, then OpenRGB. Colour (RRGGBB) is read from ./color."""
import re, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEDS_PER_HEADER = 60  # LEDs on each of the board's three ARGB headers

def openrgb(*args):
    return subprocess.run(["openrgb", "--noautoconnect", *args], capture_output=True, text=True, timeout=90)

def enable_gen1():
    """Retry: the USB controller may not be ready right after login."""
    for _ in range(30):
        if subprocess.run([sys.executable, "-I", str(HERE / "aura_gen1.py")]).returncode == 0:
            return
        time.sleep(1)
    sys.exit("could not switch to Gen1")

def reset_aura():
    """Software re-plug of the board controller; without it the LEDs can stay dark after boot.
    Write access comes from system/72-aura-reset.rules."""
    for device in Path("/sys/bus/usb/devices").iterdir():
        try:
            ids = (device / "idVendor").read_text().strip() + ":" + (device / "idProduct").read_text().strip()
        except OSError:
            continue
        if ids != "0b05:19af":
            continue
        switch = device / "authorized"
        try:
            switch.write_text("0")
            time.sleep(2)
        except OSError as error:
            print("Aura controller not reset:", error)
            return
        switch.write_text("1")
        time.sleep(3)
        print("Aura controller reset")

def main():
    try:
        color = (HERE / "color").read_text().strip()
    except OSError:
        color = "00FF00"
    reset_aura()
    enable_gen1()
    time.sleep(5)

    devices = re.findall(r"^(\d+): (.+)$", openrgb("--list-devices").stdout, re.M)
    if not devices:
        sys.exit("OpenRGB found no devices")
    args = []  # a single call: every openrgb start rescans the hardware
    for number, name in devices:
        if name == "ENE DRAM" or "Radeon" in name:
            args += ["-d", number, "-m", "static", "-c", color]
            continue
        if "ROG STRIX" in name:
            for zone in "123":
                args += ["-d", number, "-z", zone, "-sz", str(LEDS_PER_HEADER), "-m", "direct", "-c", color]
        args += ["-d", number, "-m", "direct", "-c", color]
    result = openrgb(*args)
    if result.returncode:
        sys.exit("OpenRGB: " + (result.stderr or result.stdout)[-500:])
    print("set", color, "on:", ", ".join(name for _, name in devices))

if __name__ == "__main__":
    main()
