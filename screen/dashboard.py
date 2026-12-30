#!/usr/bin/env python3
"""Four live pages for the ROG Ryujin III Extreme screen (640x480), 7 s each.
Preview without the cooler:  dashboard.py --preview DIRECTORY"""
import functools, json, math, signal, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
PAGE_SECONDS = 7
FRAME_SECONDS = 1 / 8  # one frame takes ~115 ms to upload, the screen accepts no more
SAMPLE_SECONDS = 0.5   # sysmon.py period
EASE_SECONDS = 0.18    # easing time of gauges
HISTORY = 240          # chart samples (2 minutes)
EASED = ("cpu", "gpu", "ram", "disk", "net", "temps", "fans", "threadGhz", "igpuTemp")
W, H = 640, 480
S = 2  # draw at 2x and downscale for smooth edges
DAYS = ["pon.", "wt.", "śr.", "czw.", "pt.", "sob.", "niedz."]

# fixed high-contrast colours, readable on a small screen
BG = (0, 0, 0)
CARD = (22, 24, 30)
ROW = (34, 37, 45)     # every other table row
FG = (255, 255, 255)
SUB = (178, 188, 204)
TRACK = (52, 57, 68)
# one accent per page
ACCENTS = [(0, 200, 255), (80, 230, 120), (190, 140, 255), (255, 205, 60)]
SECOND = (255, 130, 80)  # temperatures and the second chart series

FONT = subprocess.run(["fc-match", "-f", "%{file}", "Google Sans Flex"], capture_output=True, text=True).stdout
fonts = {}

def font(size, weight):
    if (size, weight) not in fonts:
        f = ImageFont.truetype(FONT, size * S)
        try:
            f.set_variation_by_name(weight)
        except (OSError, ValueError):
            pass
        fonts[size, weight] = f
    return fonts[size, weight]

def fmt(v, unit="", digits=0):
    return "--" if v is None else f"{v:.{digits}f}{unit}"

@functools.lru_cache(maxsize=2048)
def text_mask(s, size, weight, anchor):
    f = font(size, weight)
    left, top, right, bottom = f.getbbox(s, anchor=anchor)
    mask = Image.new("L", (max(1, right - left), max(1, bottom - top)), 0)
    ImageDraw.Draw(mask).text((-left, -top), s, font=f, fill=255, anchor=anchor)
    return mask, left, top

class Canvas:
    def __init__(self):
        self.image = Image.new("RGB", (W * S, H * S), BG)
        self.d = ImageDraw.Draw(self.image)

    def box(self, x, y, w, h, r=22, fill=CARD):
        self.d.rounded_rectangle((x * S, y * S, (x + w) * S, (y + h) * S), radius=r * S, fill=fill)

    def text(self, x, y, s, size, fill=FG, anchor="mm", weight="Medium"):
        # napisy rzadko sie zmieniaja miedzy klatkami, wiec ich obrazki sa zapamietywane
        mask, dx, dy = text_mask(s, size, weight, anchor)
        self.image.paste(fill, (round(x * S) + dx, round(y * S) + dy), mask)

    def dot(self, x, y, r, fill):
        self.d.ellipse(((x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S), fill=fill)

    def arc(self, cx, cy, r, width, share, colour):
        bbox = ((cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S)
        mid = r - width / 2
        for end, fill in ((405, TRACK), (135 + 270 * max(0.01, min(1.0, share)), colour)):
            self.d.arc(bbox, 135, end, fill=fill, width=width * S)
            for angle in (135, end):  # round caps
                rad = math.radians(angle)
                self.dot(cx + mid * math.cos(rad), cy + mid * math.sin(rad), width / 2, fill)

    def chart(self, x, y, w, h, series, top, phase):
        """Scrolls smoothly: phase 0-1 is the time since the last sample."""
        size = (w * S, (h + 4) * S)
        step = w * S / (HISTORY - 2)
        for values, colour in reversed(series):
            if len(values) < 2:
                continue
            pts = [(size[0] + (1 - phase - (len(values) - 1 - i)) * step, (h + 2 - min(1, v / top) * h) * S)
                   for i, v in enumerate(values)]
            fill = Image.new("L", size, 0)
            ImageDraw.Draw(fill).polygon(pts + [(pts[-1][0], size[1]), (pts[0][0], size[1])], fill=46)
            line = Image.new("L", size, 0)
            ImageDraw.Draw(line).line(pts, fill=255, width=3 * S, joint="curve")
            for mask in (fill, line):
                self.image.paste(colour, (x * S, (y - 2) * S, x * S + size[0], (y - 2) * S + size[1]), mask)
        self.d = ImageDraw.Draw(self.image)

def t(v):
    return fmt(v, "°")

def gb(v, digits=1):
    return fmt(v, " GB", digits)

def used_share(value, top):
    return (value or 0) / top

def vram_percent(gpu):
    return 100 * gpu["vram"] / gpu["vramTotal"] if gpu.get("vramTotal") else None

def temps_of(stats, kind):
    return [value for k, _, value in stats["temps"] if k == kind]

def pick(values, i):
    return values[i] if i < len(values) else None

# Each page returns: title, 3 gauges (share 0-1, value, label), 12 tiles, bottom panel.
def cpu_page(s):
    cpu, system = s["cpu"], s["sys"]
    cores = cpu["cores"]
    busiest = max(range(len(cores)), key=cores.__getitem__)
    top = s["topCpu"][0] if s["topCpu"] else ("--", 0)
    slowest = min(filter(None, s["threadGhz"]), default=None)
    up = system["uptime"]
    l3 = int(s["info"]["l3"].rstrip("K") or 0) // 1024
    gauges = [(used_share(cpu["load"], 100), fmt(cpu["load"], "%"), "zużycie"),
              (used_share(cpu["temp"], 95), t(cpu["temp"]), "temp."),
              (used_share(cpu["ghz"], 5.3), fmt(cpu["ghz"], "", 2), "GHz śr.")]
    tiles = [("Maks. zegar", fmt(cpu["ghzMax"], " GHz", 2)), ("Min. zegar", fmt(slowest, " GHz", 2)),
             ("Obc. 1 min", fmt(system["loadavg"][0], "", 2)), ("Obc. 15 min", fmt(system["loadavg"][2], "", 2)),
             ("Procesy", str(system["processes"])), ("Działa", f"{int(up // 3600)} h {int(up % 3600 // 60)} min"),
             ("Najb. wątek", f"#{busiest + 1}  {cores[busiest]:.0f}%"), ("Tryb", system["mode"]),
             ("Płyta", t(pick(temps_of(s, "board"), 0))), ("Układ GPU", t(s.get("igpuTemp"))),
             (top[0][:14], fmt(top[1], "%", 1)), ("Cache L3", f"{l3} MB")]
    return "Procesor", gauges, tiles, "threads"

def gpu_page(s):
    gpu = s["gpu"] or {}
    gauges = [(used_share(gpu.get("load"), 100), fmt(gpu.get("load"), "%"), "zużycie"),
              (used_share(gpu.get("temp"), 100), t(gpu.get("temp")), "temp."),
              (used_share(gpu.get("watt"), gpu.get("cap") or 300), fmt(gpu.get("watt")), "waty")]
    tiles = [("Hotspot", t(gpu.get("hot"))), ("Temp. pamięci", t(gpu.get("memTemp"))),
             ("Zegar rdzenia", fmt(gpu.get("mhz"), " MHz")), ("Zegar pamięci", fmt(gpu.get("memMhz"), " MHz")),
             ("VRAM", gb(gpu.get("vram"))), ("VRAM %", fmt(vram_percent(gpu), "%")),
             ("Wentylator", fmt(gpu.get("fan"), " rpm")), ("Wentylator %", fmt(gpu.get("pwm"), "%")),
             ("Napięcie", fmt(gpu.get("volt"), " mV")), ("Limit mocy", fmt(gpu.get("cap"), " W")),
             ("PCIe", gpu.get("pcie", "--").replace(".0 GT/s", " GT")), ("Układ w CPU", t(s.get("igpuTemp")))]
    return "Karta graficzna", gauges, tiles, (("Zużycie %", "gpu", 0), ("Hotspot °C", "gpuTemp", 0), 100)

def memory_page(s):
    ram, gpu = s["ram"], s["gpu"] or {}
    percent, vram = 100 * ram["used"] / ram["total"], vram_percent(gpu)
    swap = used_share(ram["swap"], ram["swapTotal"] or 1)
    sticks = temps_of(s, "ram")
    top = s["topMem"][:4] + [("--", 0)] * 4
    gauges = [(percent / 100, fmt(percent, "%"), "RAM"), (used_share(vram, 100), fmt(vram, "%"), "VRAM"),
              (swap, fmt(swap * 100, "%"), "swap")]
    tiles = [("Zajęte", gb(ram["used"])), ("Wolne", gb(ram["total"] - ram["used"])),
             ("Razem", gb(ram["total"])), ("Cache", gb(s["sys"]["cached"])),
             ("Swap", gb(ram["swap"])), ("VRAM", gb(gpu.get("vram"))),
             ("Kość 1", t(pick(sticks, 0))), ("Kość 2", t(pick(sticks, 1)))]
    tiles += [(name[:14], gb(mb / 1024, 2)) for name, mb in top[:4]]
    return "Pamięć", gauges, tiles, (("RAM %", "ram", 0), ("VRAM %", "vram", 0), 100)

def storage_page(s):
    disk, net, info = s["disk"], s["net"], s.get("netInfo") or {}
    used = 100 * disk["used"] / disk["total"]
    drives = temps_of(s, "drive")
    hottest = max(filter(None, drives), default=None)
    others = sorted((m for m in s["mounts"] if m[0] != "System"), key=lambda m: -m[2])[:2]
    others += [("--", 0, 0)] * (2 - len(others))
    fans = [(f"Went. {number}", f"{rpm} rpm") for _, number, rpm in s["fans"][:4]]
    fans += [("Went.", "--")] * (4 - len(fans))
    gauges = [(used / 100, fmt(used, "%"), "system"), (used_share(hottest, 85), t(hottest), "SSD"),
              (used_share(net["down"], (info.get("link") or 1000) / 8), fmt(net["down"], "", 1), "MB/s")]
    tiles = [("Odczyt", fmt(disk["read"], " MB/s", 1)), ("Zapis", fmt(disk["write"], " MB/s", 1)),
             ("Pobieranie", fmt(net["down"], " MB/s", 1)), ("Wysyłanie", fmt(net["up"], " MB/s", 1)),
             ("Dysk 1 / 2", " / ".join(t(v) for v in drives[:2]) or "--"), ("Adres IP", info.get("ip", "--"))]
    tiles += [(name[:14], f"{filled:.0f}/{total:.0f} GB") for name, filled, total in others] + fans
    return "Dyski i sieć", gauges, tiles, (("Pobieranie MB/s", "down", 1), ("Wysyłanie MB/s", "up", 1), 0)

PAGES = (cpu_page, gpu_page, memory_page, storage_page)

def samples(s):
    g = s["gpu"] or {}
    return {"gpu": g.get("load"), "gpuTemp": g.get("hot"),
            "ram": 100 * s["ram"]["used"] / s["ram"]["total"],
            "vram": 100 * g["vram"] / g["vramTotal"] if g.get("vramTotal") else 0,
            "down": s["net"]["down"], "up": s["net"]["up"]}


def fitted(c, x, y, s, size, width, fill=FG, anchor="mm", weight="Bold"):
    """Text shrunk until it fits its tile."""
    while size > 11 and font(size, weight).getlength(s) / S > width:
        size -= 1
    c.text(x, y, s, size, fill, anchor, weight)

def render(index, stats, history, phase=1.0):
    c = Canvas()
    now = datetime.now()
    c.text(630, 26, now.strftime("%H:%M"), 34, anchor="rm", weight="Bold")
    c.text(530, 26, f"{DAYS[now.weekday()]} {now:%d.%m}", 20, SUB, "rm")
    if not stats:
        c.text(W / 2, H / 2, "Wczytywanie…", 34)
    else:
        title, gauges, tiles, bottom = PAGES[index](stats)
        C1, C2 = ACCENTS[index], SECOND
        c.box(8, 10, 8, 32, 4, C1)
        c.text(28, 26, title, 28, anchor="lm", weight="Bold")

        for i, (share, value, label) in enumerate(gauges):
            x = 8 + i * 210
            colour = C2 if label in ("temp.", "SSD") else C1
            c.box(x, 50, 204, 130, 16)
            c.arc(x + 102, 111, 56, 12, share, colour)
            fitted(c, x + 102, 108, value, 36, 86)
            c.text(x + 102, 167, label, 19, colour, weight="Bold")

        # 2 x 6 table, read by columns
        for i, (name, value) in enumerate(tiles):
            column, row = divmod(i, 6)
            x, y = 8 + column * 314, 186 + row * 29
            c.box(x, y, 310, 28, 7, ROW if row % 2 else CARD)
            used = font(21, "Bold").getlength(value) / S
            fitted(c, x + 10, y + 14, name, 19, 280 - used, SUB, "lm", "Medium")
            c.text(x + 300, y + 14, value, 21, FG, "rm", "Bold")

        c.box(8, 364, 624, 96, 14)
        if bottom == "threads":
            cores, ghz = stats["cpu"]["cores"], stats["threadGhz"]
            step = 608 / max(1, len(cores))
            for i, load in enumerate(cores):
                x = 16 + i * step
                c.box(x + 2, 370, step - 4, 48, 6, TRACK)
                fill = max(5, 48 * load / 100)
                c.box(x + 2, 418 - fill, step - 4, fill, min(6, fill / 2), C1)
                c.text(x + step / 2, 433, fmt(ghz[i], "", 1), 16, FG, weight="Bold")
                c.text(x + step / 2, 451, f"{load:.0f}%", 14, SUB)
        else:
            a, b, top = bottom
            x = 20
            for (name, key, digits), colour in ((a, C1), (b, C2)):
                values = history.get(key, [])
                caption = f"{name}  {fmt(values[-1] if values else None, '', digits)}"
                c.dot(x + 5, 380, 5, colour)
                c.text(x + 17, 380, caption, 18, colour, "lm", "Bold")
                x += 40 + font(18, "Bold").getlength(caption) / S
            limit = top or max(0.1, *history.get(a[1], [0]), *history.get(b[1], [0]))
            c.chart(20, 396, 600, 56, [(history.get(a[1], []), C1), (history.get(b[1], []), C2)], limit, phase)
    for i in range(len(PAGES)):
        x = W / 2 + (i - 1.5) * 20
        c.dot(x, 470, 5 if i == index else 4, ACCENTS[i] if i == index else TRACK)
    return c.image.reduce(S)

def ease(shown, target, k):
    """Move the shown numbers towards the new readings by a fraction k."""
    if isinstance(target, dict):
        old = shown if isinstance(shown, dict) else {}
        return {key: ease(old.get(key), v, k) for key, v in target.items()}
    if isinstance(target, (list, tuple)):
        old = shown if isinstance(shown, (list, tuple)) and len(shown) == len(target) else [None] * len(target)
        return [ease(o, v, k) for o, v in zip(old, target)]
    if isinstance(target, (int, float)) and isinstance(shown, (int, float)):
        return shown + (target - shown) * k
    return target

def main():
    sensors = subprocess.Popen([sys.executable, "-I", str(HERE / "sysmon.py")], stdout=subprocess.PIPE, text=True)
    latest = [None, 0.0]  # readings and their arrival time
    history = {}

    def read():
        for line in sensors.stdout:
            data = json.loads(line)
            for key, value in samples(data).items():
                history[key] = (history.get(key, []) + [value or 0])[-HISTORY:]
            latest[:] = data, time.monotonic()

    threading.Thread(target=read, daemon=True).start()
    try:
        if len(sys.argv) > 2 and sys.argv[1] == "--preview":
            while len(history.get("gpu", [])) < 8:
                time.sleep(0.2)
            for i in range(len(PAGES)):
                render(i, latest[0], history).save(Path(sys.argv[2]) / f"page{i + 1}.png")
            return
        # hidraw, not the default libusb "hid": libusb detaches the rog_ryujin kernel
        # driver, the coolant sensor vanishes and CoolerControl shows 100 °C
        import hidraw
        sys.modules["hid"] = hidraw
        from ryujin_screen.cooler.cooler import Cooler
        from ryujin_screen.media.frame import encode
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
        with Cooler.open() as cooler:
            start = previous = time.monotonic()
            shown = None

            def frame():
                nonlocal shown, previous
                now = time.monotonic()
                data, arrived = latest
                if data:
                    k = 1 - math.exp((previous - now) / EASE_SECONDS)
                    shown = {key: ease(shown.get(key), v, k) if shown and key in EASED else v for key, v in data.items()}
                previous = now
                phase = min(1.0, (now - arrived) / SAMPLE_SECONDS)
                page = int((now - start) // PAGE_SECONDS) % len(PAGES)
                return encode(render(page, shown, dict(history), phase))

            # paint the next frame while this one uploads
            with ThreadPoolExecutor(1) as painter:
                pending = painter.submit(frame)
                while True:
                    tick = time.monotonic()
                    if sensors.poll() is not None:
                        raise RuntimeError("odczyt czujników przestał działać")
                    ready = pending.result()
                    pending = painter.submit(frame)
                    cooler.show(ready)
                    time.sleep(max(0.0, FRAME_SECONDS - (time.monotonic() - tick)))
    finally:
        sensors.kill()

if __name__ == "__main__":
    main()
