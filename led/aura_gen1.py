#!/usr/bin/env python3
"""Switch the ASUS Aura USB controller (0b05:19af) to Gen1 so OpenRGB can drive the ARGB headers."""
import glob, os, time

nodes = [p for p in glob.glob("/sys/class/hidraw/hidraw*") if "0B05:000019AF" in open(p + "/device/uevent").read()]
if len(nodes) != 1:
    raise SystemExit(f"expected one Aura controller, found {len(nodes)}")
fd = os.open("/dev/" + os.path.basename(nodes[0]), os.O_RDWR)
try:
    for packet in ([0xEC, 0x3F, 0xAA], [0xEC, 0x3E, 0x52, 0x53, 0x00], [0xEC, 0x3F, 0x55]):
        os.write(fd, bytes(packet).ljust(65, b"\0"))
        time.sleep(0.02)
    time.sleep(0.2)
    print("sent to", os.path.basename(nodes[0]))
finally:
    os.close(fd)
