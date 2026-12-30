#!/usr/bin/env python3
"""One colour on every LED. Gen1 mode first, then OpenRGB. Colour (RRGGBB) is read from ./color."""
import re, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent

def openrgb(*args):
    return subprocess.run(["openrgb", "--noautoconnect", *args], capture_output=True, text=True, timeout=90)

def enable_gen1():
    """Retry: the USB controller may not be ready right after login."""
    for _ in range(30):
        if subprocess.run([sys.executable, "-I", str(HERE / "aura_gen1.py")]).returncode == 0:
            return
        time.sleep(1)
    sys.exit("could not switch to Gen1")

def main():
    try:
        color = (HERE / "color").read_text().strip()
    except OSError:
        color = "00FF00"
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
            continue  # the board is set last, by aura_static.py
        args += ["-d", number, "-m", "direct", "-c", color]
    result = openrgb(*args)
    if result.returncode:
        sys.exit("OpenRGB: " + (result.stderr or result.stdout)[-500:])
    if subprocess.run([sys.executable, "-I", str(HERE / "aura_static.py"), color]).returncode:
        sys.exit("could not set the motherboard")
    print("set", color, "on:", ", ".join(name for _, name in devices))

if __name__ == "__main__":
    main()
