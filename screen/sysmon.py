#!/usr/bin/env python3
"""Print one JSON line with hardware readings every 0.5 s. Reads /sys and /proc only."""
import glob, json, os, subprocess, sys, time

INTERVAL = 0.5
SLOW_EVERY = 4  # processes, mounts, network and slow sensors: every 4th sample
TICK = os.sysconf("SC_CLK_TCK")
PAGE = os.sysconf("SC_PAGE_SIZE")

def read(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default

def power_mode():
    try:
        out = subprocess.run(["gamemoded", "-s"], capture_output=True, text=True, timeout=2).stdout
    except (OSError, subprocess.TimeoutExpired):
        out = ""
    if "is active" in out:
        return "gry"
    cpu = "/sys/devices/system/cpu/cpu0/cpufreq/"
    preference = read(cpu + "energy_performance_preference")
    if preference == "performance" or (not preference and read(cpu + "scaling_governor") == "performance"):
        return "wydajność"
    return "oszczędny" if preference in ("power", "balance_power") else "zrównoważony"

def num(path, div=1):
    try:
        return int(read(path)) / div
    except ValueError:
        return None

def run(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=15).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""

def block_devices():
    return sorted(glob.glob("/sys/block/nvme*") + glob.glob("/sys/block/sd*"))

def find_hwmons():
    found = {}
    for path in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        found.setdefault(read(path + "/name"), []).append(path)
    return found

def find_gpu():
    """The card with the most video memory, i.e. the discrete one."""
    cards = [c for c in glob.glob("/sys/class/drm/card[0-9]/device") if os.path.exists(c + "/mem_info_vram_total")]
    card = max(cards, key=lambda c: num(c + "/mem_info_vram_total") or 0, default=None)
    hwmon = (glob.glob(card + "/hwmon/hwmon*") or [""])[0] if card else ""
    return card, hwmon

def cpu_times():
    """(total, idle) for the whole CPU followed by every thread."""
    rows = [[int(x) for x in line.split()[1:9]] for line in read("/proc/stat").splitlines() if line.startswith("cpu")]
    return [(sum(v), v[3] + v[4]) for v in rows]

def io_counters():
    """Bytes received, sent, read and written on physical devices."""
    rx = tx = rd = wr = 0
    for line in read("/proc/net/dev").splitlines()[2:]:
        name, data = line.split(":", 1)
        if os.path.exists(f"/sys/class/net/{name.strip()}/device"):
            values = data.split()
            rx += int(values[0])
            tx += int(values[8])
    for device in block_devices():
        values = read(device + "/stat").split()
        if values:
            rd += int(values[2]) * 512
            wr += int(values[6]) * 512
    return rx, tx, rd, wr

def processes():
    """pid -> (name, CPU ticks, resident MB)"""
    found = {}
    for pid in filter(str.isdigit, os.listdir("/proc")):
        raw = read(f"/proc/{pid}/stat")
        if raw:
            name = raw[raw.index("(") + 1:raw.rindex(")")]
            values = raw[raw.rindex(")") + 2:].split()
            found[pid] = (name, int(values[11]) + int(values[12]), int(values[21]) * PAGE / 1048576)
    return found

def mounts():
    seen, found = set(), []
    for line in read("/proc/mounts").splitlines():
        device, path = line.split()[:2]
        path = path.replace("\\040", " ")
        if not device.startswith("/dev/") or device in seen or path.startswith("/boot"):
            continue
        try:
            st = os.statvfs(path)
        except OSError:
            continue
        total = st.f_blocks * st.f_frsize / 1e9
        if total < 1:
            continue
        seen.add(device)
        label = "System" if path in ("/", "/sysroot", "/home", "/var") else os.path.basename(path)
        found.append((label, (st.f_blocks - st.f_bfree) * st.f_frsize / 1e9, total))
    return found

def network():
    """The first connected physical interface."""
    for address in json.loads(run("ip", "-j", "-4", "addr") or "[]"):
        name = address["ifname"]
        base = f"/sys/class/net/{name}"
        if os.path.exists(base + "/device") and address.get("operstate") == "UP" and address.get("addr_info"):
            speed = num(base + "/speed")
            return {"iface": name, "ip": address["addr_info"][0]["local"],
                    "link": speed if speed and speed > 0 else None,
                    "rxTotal": (num(base + "/statistics/rx_bytes") or 0) / 1e9,
                    "txTotal": (num(base + "/statistics/tx_bytes") or 0) / 1e9}
    return None

def batteries():
    """Batteries of peripherals (mouse, headset...)."""
    found = []
    for path in glob.glob("/sys/class/power_supply/*"):
        capacity = num(path + "/capacity")
        if capacity is not None and read(path + "/scope") == "Device":
            found.append((read(path + "/model_name") or os.path.basename(path), int(capacity)))
    return found

def temperatures(hwmons):
    """[kind, number, °C]; the widget translates the kind."""
    found = []
    for kind, driver in (("drive", "nvme"), ("ram", "spd5118")):
        for i, path in enumerate(hwmons.get(driver, []), 1):
            found.append((kind, i, num(path + "/temp1_input", 1000)))
    board = next((num(p + "/temp1_input", 1000) for name, paths in hwmons.items()
                  if name.startswith("nct") for p in paths), None)
    if board:
        found.append(("board", 0, board))
    return found

def fan_speeds(hwmons):
    """[driver label or "", number, rpm] for every spinning fan except the GPU one."""
    found = []
    for name, paths in hwmons.items():
        if name == "amdgpu":
            continue
        for path in paths:
            for sensor in sorted(glob.glob(path + "/fan*_input")):
                rpm = num(sensor)
                if rpm:
                    number = int(os.path.basename(sensor)[3:-6])
                    found.append((read(sensor.replace("_input", "_label")), number, int(rpm)))
    return found

def gpu_readings(card, hw):
    link = read(card + "/current_link_speed").replace(" PCIe", "")
    return {
        "load": num(card + "/gpu_busy_percent"),
        "temp": num(hw + "/temp1_input", 1000),
        "hot": num(hw + "/temp2_input", 1000),
        "memTemp": num(hw + "/temp3_input", 1000),
        "mhz": num(hw + "/freq1_input", 1e6),
        "memMhz": num(hw + "/freq2_input", 1e6),
        "watt": num(hw + "/power1_average", 1e6) or num(hw + "/power1_input", 1e6),
        "cap": num(hw + "/power1_cap", 1e6),
        "volt": num(hw + "/in0_input"),
        "fan": num(hw + "/fan1_input"),
        "pwm": num(hw + "/pwm1", 2.55),
        "pcie": f"{link} x{read(card + '/current_link_width', '?')}",
        "vram": (num(card + "/mem_info_vram_used") or 0) / 2**30,
        "vramTotal": (num(card + "/mem_info_vram_total") or 0) / 2**30,
    }

def gpu_model(card):
    if not card:
        return ""
    fields = run("lspci", "-mm", "-s", os.path.basename(os.path.realpath(card))).split('"')
    name = fields[5] if len(fields) > 5 else ""
    return name[name.index("[") + 1:name.rindex("]")] if "[" in name else name

def static_info(card):
    release = dict(line.split("=", 1) for line in read("/etc/os-release").splitlines() if "=" in line)
    return {
        "os": release.get("PRETTY_NAME", "").strip('"'),
        "session": os.environ.get("XDG_CURRENT_DESKTOP", ""),
        "gpuName": gpu_model(card),
        "bios": read("/sys/class/dmi/id/bios_version"),
        "l3": read("/sys/devices/system/cpu/cpu0/cache/index3/size"),
        "rpm": len(run("rpm", "-qa").splitlines()),
        "flatpak": len(run("flatpak", "list", "--app").splitlines()),
        "drives": [((read(d + "/device/model") or os.path.basename(d)).strip(), (num(d + "/size") or 0) * 512 / 1e9)
                   for d in block_devices()],
    }

def main():
    hwmons = find_hwmons()
    card, card_hw = find_gpu()
    igpu = next((p for p in hwmons.get("amdgpu", []) if p != card_hw), None)
    cpu_sensor = (hwmons.get("k10temp") or hwmons.get("coretemp") or [None])[0]
    info = static_info(card)
    cpu_name = next((line.split(":", 1)[1].strip() for line in read("/proc/cpuinfo").splitlines()
                     if line.startswith("model name")), "")
    board_name = read("/sys/class/dmi/id/board_name")

    prev_cpu, prev_io, prev_time = cpu_times(), io_counters(), time.monotonic()
    prev_procs, procs_time, tick = processes(), prev_time, 0
    time.sleep(INTERVAL)
    while True:
        cpu, io, now = cpu_times(), io_counters(), time.monotonic()
        load = [round(100 * (1 - (c[1] - p[1]) / max(1, c[0] - p[0]))) for c, p in zip(cpu, prev_cpu)]
        speed = [(a - b) / (now - prev_time) / 1e6 for a, b in zip(io, prev_io)]
        prev_cpu, prev_io, prev_time = cpu, io, now
        threads = len(cpu) - 1

        if tick % SLOW_EVERY == 0:
            procs = processes()
            usage, memory = {}, {}
            for pid, (name, ticks, mb) in procs.items():
                memory[name] = memory.get(name, 0) + mb
                if pid in prev_procs:
                    share = (ticks - prev_procs[pid][1]) / TICK / (now - procs_time) * 100 / threads
                    usage[name] = usage.get(name, 0) + share
            prev_procs, procs_time = procs, now
            mounted, net_info, powered = mounts(), network(), batteries()
            temps, fans = temperatures(hwmons), fan_speeds(hwmons)
            mode = power_mode()
        tick += 1

        ghz = [num(f"/sys/devices/system/cpu/cpu{i}/cpufreq/scaling_cur_freq", 1e6) for i in range(threads)]
        known = [f for f in ghz if f]
        mem = {line.split(":")[0]: int(line.split()[1]) / 1048576 for line in read("/proc/meminfo").splitlines()}
        home = os.statvfs("/var/home" if os.path.isdir("/var/home") else os.path.expanduser("~"))
        data = {
            "cpu": {"load": load[0], "cores": load[1:], "temp": num(cpu_sensor + "/temp1_input", 1000) if cpu_sensor else None,
                    "ghz": sum(known) / len(known) if known else None, "ghzMax": max(known, default=None)},
            "threadGhz": ghz,
            "gpu": gpu_readings(card, card_hw) if card else None,
            "igpuTemp": num(igpu + "/temp1_input", 1000) if igpu else None,
            "ram": {"used": mem["MemTotal"] - mem["MemAvailable"], "total": mem["MemTotal"],
                    "swap": mem["SwapTotal"] - mem["SwapFree"], "swapTotal": mem["SwapTotal"]},
            "disk": {"used": (home.f_blocks - home.f_bfree) * home.f_frsize / 1e9,
                     "total": home.f_blocks * home.f_frsize / 1e9, "read": speed[2], "write": speed[3]},
            "net": {"down": speed[0], "up": speed[1]},
            "netInfo": net_info,
            "temps": temps, "fans": fans, "mounts": mounted, "batteries": powered,
            "topCpu": sorted(usage.items(), key=lambda x: -x[1])[:6],
            "topMem": sorted(memory.items(), key=lambda x: -x[1])[:6],
            "info": info,
            "sys": {"cpuName": cpu_name, "board": board_name, "kernel": os.uname().release,
                    "uptime": float(read("/proc/uptime", "0").split()[0]), "loadavg": os.getloadavg(),
                    "processes": len(prev_procs), "cached": mem.get("Cached", 0),
                    "mode": mode},
        }
        try:
            print(json.dumps(data), flush=True)
        except BrokenPipeError:
            sys.exit(0)
        time.sleep(INTERVAL)

if __name__ == "__main__":
    main()
