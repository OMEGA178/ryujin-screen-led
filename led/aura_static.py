#!/usr/bin/env python3
"""Enables the outputs of the ASUS Aura controller (0b05:19af) and sets a static colour (RRGGBB).
Same packets as liquidctl's aura_led driver: reset_all_channels + set_color sync static."""
import glob, os, sys, time

color = bytes.fromhex(sys.argv[1])
nodes = [p for p in glob.glob("/sys/class/hidraw/hidraw*") if "0B05:000019AF" in open(p + "/device/uevent").read()]
if len(color) != 3 or len(nodes) != 1:
    raise SystemExit(f"bad colour, or Aura controllers found: {len(nodes)}")
fd = os.open("/dev/" + os.path.basename(nodes[0]), os.O_RDWR)

def send(*data):
    os.write(fd, bytes(data).ljust(65, b"\0"))
    time.sleep(0.02)

try:
    for _ in range(5):  # enable the outputs; without this the headers can stay dark
        send(0xEC, 0x38, 0x01, 0x01)
        send(0xEC, 0x38, 0x00, 0x01)
    # (type: 0 = RGB, 1 = ARGB; channel mask; colour position in the packet)
    for kind, channel, offset in ((0, 0x01, 0), (1, 0x02, 1), (1, 0x04, 2), (1, 0x08, 3)):
        send(0xEC, 0x35, kind, 0x00, 0x00, 0x01)  # effect: static
        send(0xEC, 0x36, channel, 0x00, *bytes(3 * offset), *color)
        send(0xEC, 0x3F, 0x55)
    send(0xEC, 0x35, 0x00, 0x00, 0x01, 0x05)
    send(0xEC, 0x3F, 0x55)
    print("motherboard: static", sys.argv[1])
finally:
    os.close(fd)
