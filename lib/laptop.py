#!/usr/bin/env python3
"""The passport of a laptop: what has to be known about a model before programs can support it.

    passport()            a dictionary for JSON: at most 48 KB, after five seconds at most
    python3 laptop.py     prints it

It reads what every user may read, needs no special rights, starts no program and writes nothing. It is about the model, not about
the person: serial numbers, UUIDs, addresses, the licence of Windows and the names of the computer, its users and its networks are
not read, and what looks like one of them is cut out at the end.

    model        maker, name, board and firmware
    system       kernel, distribution, desktop, how it was started, programs that manage power or fans
    cpu          the processor; `threads` says for each of them what the `columns` name
    limits       power limits (powercap)
    profiles     platform profiles, and attributes of the firmware that are about power
    sensors      every chip of hwmon with its files; null: the file is there but gives no answer
    controller   the ways to the embedded controller
    thermal      zones with their trip points, and what can cool: "kind highest state": how many
    graphics, screens, power, memory, disks
    wmi          GUID: "object instances driver"
    acpi         hardware ID: ["path status", ...], or only how many there are of the dull ones
    platform     device: "driver, then its files": the switches the driver of the maker offers
    pci, usb, modules

What a laptop does not have is not in the passport. `unfinished` names the parts that were still being read when the time was over,
`errors` those that came upon something unexpected, `left_out` those that would have made it too long.
"""

import json, os, re, threading, time

TIME, SIZE = 4.5, 48_000  # s, bytes of JSON
CPU = "/sys/devices/system/cpu"

FLAGS = "hypervisor aperfmperf arat dtherm ida pln pts epb hwp hwp_epp hfi cpb cppc constant_tsc avx2 avx512f avx_vnni fma aes sha_ni".split()
THREAD = dict(
    package="topology/physical_package_id", die="topology/die_id", cluster="topology/cluster_id", core="topology/core_id",
    siblings="topology/thread_siblings_list", l2="cache/index2/shared_cpu_list", l3="cache/index3/shared_cpu_list",
    highest_khz="cpufreq/cpuinfo_max_freq", capacity="cpu_capacity", highest_perf="acpi_cppc/highest_perf", nominal_mhz="acpi_cppc/nominal_freq",
)  # fmt: skip
POLICY = """scaling_driver scaling_governor scaling_available_governors energy_performance_preference
    energy_performance_available_preferences cpuinfo_min_freq cpuinfo_max_freq base_frequency scaling_min_freq scaling_max_freq
    scaling_available_frequencies scaling_boost_frequencies boost cpb bios_limit amd_pstate_max_freq
    amd_pstate_lowest_nonlinear_freq amd_pstate_highest_perf""".split()
OPTIONS = """acpi acpi_backlight acpi_enforce_resources acpi_osi amd_pstate amd_iommu intel_iommu intel_idle.max_cstate intel_pstate
    iommu lockdown mitigations nosmt pcie_aspm preempt processor.max_cstate threadirqs""".split()
# Two programs that manage the power are the usual reason why a profile does not stay
MANAGERS = """power-profiles-daemon tuned tuned-ppd tlp tlp-pd thermald auto-cpufreq laptop-mode system76-power throttled asusd
    supergfxd nbfc_service fancontrol thinkfan fan-pilot palm-monitor battery-workout""".split()
CHIP = re.compile(
    r"fan\d+_\w+|pwm\d+(_(?!auto_point)\w+)?|(temp|power|freq)\d+_(input|average|label|min|max|crit|cap|cap_min|cap_max|cap_default)"
    r"|(in|curr)\d+_(input|label)"
)
# On every laptop, many of them, and nobody can learn anything from them: processors, interrupt links, memory slots, containers
DULL = {"LNXCPU", "ACPI0007", "PNP0C0F", "PNP0C02", "PNP0C01", "PNP0A05", "PNP0A06", "PNP0C80"}
USUAL = {
    "driver", "driver_override", "modalias", "power", "subsystem", "uevent", "firmware_node", "of_node", "physical_node", "iommu",
    "iommu_group", "msi_irqs", "waiting_for_supplier",
}  # fmt: skip
ADDRESS = re.compile(r"(?<![0-9a-f])[0-9a-f]{2}(?:[:_-][0-9a-f]{2}){5}(?![0-9a-f])", re.I)
UUID = re.compile(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", re.I)


class Files:
    """The files of this computer, or of a folder that looks like one. What cannot be read is None."""

    def __init__(self, root="/"):
        self.root = root.rstrip("/")

    def data(self, path, most=4096):
        try:
            fd = os.open(self.root + path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        except (OSError, ValueError):
            return None
        try:
            out = b""
            while len(out) < most:
                more = os.read(fd, most - len(out))
                if not more:
                    break
                out += more
            return out
        except OSError:
            return None
        finally:
            os.close(fd)

    def lines(self, path, most=4096):
        return [" ".join(l.split()) for l in (self.data(path, most) or b"").decode(errors="replace").replace("\0", " ").split("\n")]

    def text(self, path):
        """Everything in one line; None also for an empty file."""
        return " ".join(filter(None, self.lines(path)))[:300] or None

    def value(self, path):
        t = self.text(path)
        return int(t) if t and re.fullmatch(r"-?[0-9]{1,18}", t) else t

    def names(self, path):
        try:
            return sorted(os.listdir(self.root + path), key=lambda n: [int(p) if p.isdecimal() else p for p in re.split("([0-9]+)", n)])
        except OSError:
            return []

    def link(self, path):
        """Where a link leads to, only the last name of it: for `driver` that is the driver."""
        try:
            return os.path.basename(os.readlink(self.root + path))
        except OSError:
            return None

    def there(self, path):
        return os.path.exists(self.root + path)

    def some(self, folder, names, take=None):
        """Those of the files that say something."""
        return known(**{k: (take or self.value)(f"{folder}/{k}") for k in names})


def known(**d):
    return {k: v for k, v in d.items() if v not in (None, "", [], {})}


def spread(numbers):
    """0, 1, 2 and 5 are '0-2,5'."""
    out = []
    for n in sorted(numbers):
        if out and out[-1][1] == n - 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ",".join(f"{a}-{b}" if b > a else str(a) for a, b in out)


# ── the parts: each fills `out` as it goes, so that a slow one is not lost ──
def model(f, out):
    dmi = "/sys/class/dmi/id"
    names = "sys_vendor product_name product_version product_family board_vendor board_name board_version bios_vendor bios_version bios_date bios_release"
    out.update(f.some(dmi, [*names.split(), "ec_firmware_release"], f.text) | f.some(dmi, ["chassis_type"]))


def system(f, out):
    out.update(f.some("/proc/sys/kernel", ("osrelease", "arch"), f.text))
    release = {}
    for l in f.lines("/etc/os-release") if f.there("/etc/os-release") else f.lines("/usr/lib/os-release"):
        k, _, v = l.partition("=")
        release[k] = v.strip("\"'")
    out.update(known(**{k.lower(): release.get(k) for k in ("NAME", "ID", "VERSION_ID", "BUILD_ID")}))
    say = lambda k: re.sub(r"[^\w:;. +-]", "", os.environ.get(k, ""))[:60]
    out.update(known(desktop=say("XDG_CURRENT_DESKTOP"), session=say("XDG_SESSION_TYPE")))
    if f.there("/sys/firmware"):
        out["boot"] = "uefi" if f.there("/sys/firmware/efi") else "bios"
    flag = f.data("/sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c")
    if flag and len(flag) > 4:
        out["secure_boot"] = flag[4] == 1
    said = (f.text("/proc/cmdline") or "").split()  # only these: the rest of the line names the disk
    out.update(known(options=[re.sub(r"[^\w=.,:!*+-]", "", w)[:60] for w in said if w.partition("=")[0] in OPTIONS]))
    running = {f.text(f"/proc/{p}/comm") for p in f.names("/proc") if p.isdecimal()}
    there = {m for m in MANAGERS if any(f.there(f"{d}/systemd/system/{m}.service") for d in ("/usr/lib", "/etc"))}
    out.update(known(managers={m: "running" if m[:15] in running else "installed" for m in MANAGERS if m[:15] in running or m in there}))


def cpu(f, out):
    for l in f.lines("/proc/cpuinfo", 16384):
        k, _, v = map(str.strip, l.partition(":"))
        if not k and out:
            break  # the other threads say the same
        if k in ("vendor_id", "cpu family", "model", "model name", "stepping", "microcode") or k.startswith("CPU "):
            out[k] = int(v) if v.isdecimal() else v
        elif k == "flags":
            out[k] = " ".join(w for w in FLAGS if w in v.split())
    out.update(f.some(CPU, ("present", "online"), f.text))
    out.update({k: f.text(f"/sys/devices/{k}/cpus") for k in ("cpu_core", "cpu_atom", "cpu_lowpower") if f.there(f"/sys/devices/{k}/cpus")})
    out.update(known(boost=f.value(CPU + "/cpufreq/boost"), smt=f.text(CPU + "/smt/control"), idle=f.text(CPU + "/cpuidle/current_driver")))
    for k in ("amd_pstate", "intel_pstate"):
        out.update(known(**{k: f.some(f"{CPU}/{k}", f.names(f"{CPU}/{k}"))}))
    alike = {}
    for p in f.names(CPU + "/cpufreq"):
        if p.startswith("policy"):
            d = f.some(f"{CPU}/cpufreq/{p}", POLICY)
            mine = [int(n) for n in (f.text(f"{CPU}/cpufreq/{p}/affected_cpus") or p[6:]).split() if n.isdecimal()]
            alike.setdefault(json.dumps(d), (d, []))[1].extend(mine)
    out.update(known(cpufreq=[dict(cpus=spread(set(n)), **d) for d, n in alike.values() if d]))
    threads = [n for n in f.names(CPU) if re.fullmatch("cpu[0-9]+", n) and f.there(f"{CPU}/{n}/topology")]
    if threads:
        out["columns"], rows = " ".join(THREAD), {}
        out["threads"] = rows
        for n in threads:
            rows[n[3:]] = " ".join((f.text(f"{CPU}/{n}/{p}") or "-").replace(" ", ",") for p in THREAD.values())


def limits(f, out):
    for z in f.names("/sys/class/powercap"):
        at = f"/sys/class/powercap/{z}"
        want = r"name|enabled|max_power_range_uw|constraint_[0-9]+_(name|power_limit_uw|max_power_uw|time_window_us)"
        out.update(known(**{z: f.some(at, [k for k in f.names(at) if re.fullmatch(want, k)])}))


def profiles(f, out):
    out.update(f.some("/sys/firmware/acpi", ("platform_profile_choices", "platform_profile"), f.text))
    for p in f.names("/sys/class/platform-profile"):
        out.update(known(**{p: f.some(f"/sys/class/platform-profile/{p}", ("name", "choices", "profile"), f.text)}))
    for d in f.names("/sys/class/firmware-attributes"):
        at = f"/sys/class/firmware-attributes/{d}/attributes"
        names = [n for n in f.names(at) if f.there(f"{at}/{n}/current_value")]
        about = out[d] = {"attributes": len(names)}  # the others are settings of the BIOS, and those are private
        for n in names:
            if re.match("ppt_|nv_|gpu_|dgpu_", n):
                about[n] = f.some(f"{at}/{n}", ("current_value", "default_value", "min_value", "max_value", "possible_values"))


def sensors(f, out):
    for h in f.names("/sys/class/hwmon"):
        at = f"/sys/class/hwmon/{h}"
        d = out[h] = known(name=f.text(at + "/name"), device=f.link(at + "/device"), driver=f.link(at + "/device/driver"))
        files = f.names(at)
        points = sum("_auto_point" in k for k in files)
        if points:
            d["auto_points"] = points
        files = [k for k in files if CHIP.fullmatch(k)][:120]
        if f.text(at + "/device/power/runtime_status") == "suspended":
            d["asleep"] = " ".join(files)  # a question would wake it up
            continue
        for k in files:
            d[k] = f.value(f"{at}/{k}")


def controller(f, out):
    out.update(known(ibm_fan=[l for l in f.lines("/proc/acpi/ibm/fan") if l]))
    mode = re.search(r"\[(\w+)\]", f.text("/sys/kernel/security/lockdown") or "")
    if mode:
        out["lockdown"] = mode[1]
    kernel = f.text("/proc/sys/kernel/osrelease")
    if not kernel:
        return
    loaded = set(modules(f, []))
    at = next((d for d in ("/usr/lib/modules/", "/lib/modules/") if f.there(d + kernel)), "") + kernel
    can, built = (f.data(f"{at}/modules.{k}", 4_000_000) or b"" for k in ("dep", "builtin"))
    for m in ("ec_sys", "acpi_call", "msr"):
        file = f"/{m}.ko".encode()
        if m in loaded:
            out[m] = "loaded"
        elif file in built:
            out[m] = "built in"
        elif can:  # after an update of the kernel the list is gone until the next start
            out[m] = "available" if re.search(rb"(^|\n)[^:\n]*" + file + rb"[.\w]*:", can) else "missing"


def thermal(f, out):
    coolers = {}
    for z in f.names("/sys/class/thermal"):
        at = f"/sys/class/thermal/{z}"
        if z.startswith("thermal_zone"):
            d = out[z] = f.some(at, ("type", "temp", "policy"))
            trips = [k for k in f.names(at) if re.fullmatch("trip_point_[0-9]+_type", k)]
            d.update(known(trips=[f"{f.text(f'{at}/{k}')} {f.text(f'{at}/{k[:-4]}temp')}" for k in trips]))
        elif z.startswith("cooling_device"):
            k = f"{f.text(at + '/type')} {f.text(at + '/max_state')}"
            coolers[k] = coolers.get(k, 0) + 1
    out.update(known(coolers=coolers))


def graphics(f, out):
    for card in f.names("/sys/class/drm"):
        if not re.fullmatch("card[0-9]+", card):
            continue
        at, dev = f"/sys/class/drm/{card}", f"/sys/class/drm/{card}/device"
        d = out[card] = f.some(dev, ("vendor", "device", "subsystem_vendor", "subsystem_device", "boot_vga"))
        state = f.text(dev + "/power/runtime_status")
        d.update(known(driver=f.link(dev + "/driver"), state=state))
        places = {dev: "power_dpm_force_performance_level pp_dpm_sclk pp_dpm_mclk mem_info_vram_total gpu_busy_percent pp_power_profile_mode pp_od_clk_voltage"}
        places[at] = "gt_min_freq_mhz gt_max_freq_mhz gt_boost_freq_mhz gt_RPn_freq_mhz gt_RP1_freq_mhz gt_RP0_freq_mhz"
        places[dev + "/tile0/gt0/freq0"] = "min_freq max_freq rpn_freq rpe_freq rp0_freq"
        for folder, names in places.items():
            there = [n for n in names.split() if f.there(f"{folder}/{n}")]
            if state != "suspended":  # a question would wake it up
                d.update(f.some(folder, there))
            elif there:
                d.setdefault("asleep", []).extend(there)
    driver = f.text("/sys/module/nvidia/version")
    if driver:
        out["nvidia"] = driver


def screens(f, out):
    for s in f.names("/sys/class/drm"):
        state = f.text(f"/sys/class/drm/{s}/status") if re.fullmatch("card[0-9]+-.+", s) else None
        if state:
            out[s] = f"{state} {f.lines(f'/sys/class/drm/{s}/modes')[0]}".strip()


def power(f, out):
    for s in f.names("/sys/class/power_supply"):
        at = f"/sys/class/power_supply/{s}"
        if f.text(at + "/scope") == "Device":
            continue  # a mouse, a phone; some of them are even called by their address
        d = out[s] = known(driver=f.link(at + "/device/driver"), extensions=f.names(at + "/extensions"))
        for k in f.names(at):
            if k != "uevent" and "serial" not in k and os.path.isfile(f"{f.root}{at}/{k}"):
                d[k] = f.value(f"{at}/{k}")


def memory(f, out):
    for l in f.lines("/proc/meminfo"):
        k, _, v = l.partition(":")
        if k in ("MemTotal", "SwapTotal"):
            out[k] = int(v.split()[0]) * 1024


def disks(f, out):
    for b in f.names("/sys/block"):
        at = f"/sys/block/{b}"
        if not f.there(at + "/device"):
            continue  # not a real one
        try:
            way = os.readlink(f.root + at)
        except OSError:
            way = ""
        kind = next((k for k in ("usb", "ata", "nvme", "mmc", "virtio") if re.search(rf"/{k}[0-9]", way)), b.rstrip("0123456789np"))
        size = f.value(at + "/size")
        out[b] = known(
            model=f.text(at + "/device/model") or f.text(at + "/device/name"), kind=kind, size=size * 512 if isinstance(size, int) else None,
            rotational=f.value(at + "/queue/rotational"), removable=f.value(at + "/removable"),
        )  # fmt: skip


def wmi(f, out):
    for g in f.names("/sys/bus/wmi/devices"):
        at = f"/sys/bus/wmi/devices/{g}"
        words = f.text(at + "/object_id") or f.text(at + "/notify_id"), f.text(at + "/instance_count"), f.link(at + "/driver")
        out[g] = " ".join(w or "-" for w in words)


def acpi(f, out):
    for n in f.names("/sys/bus/acpi/devices"):
        at = f"/sys/bus/acpi/devices/{n}"
        k = f.text(at + "/hid")
        if k in DULL:
            out[k] = out.get(k, 0) + 1
        elif k:
            path = (f.text(at + "/path") or "-").lstrip("\\") or "root"
            out.setdefault(k, []).append(f"{path} {f.text(at + '/status') or '-'}")


def platform(f, out):
    for n in f.names("/sys/bus/platform/devices"):
        at = f"/sys/bus/platform/devices/{n}"
        driver = f.link(at + "/driver")
        if driver:
            own = [k for k in f.names(at) if k not in USUAL and not re.match("(supplier|consumer):|wakeup[0-9]*$", k)]
            out[n] = " ".join([driver, *own[:60]])


def pci(f, out):
    for n in f.names("/sys/bus/pci/devices"):
        at = f"/sys/bus/pci/devices/{n}"
        v = [(f.text(f"{at}/{k}") or "-").removeprefix("0x") for k in ("vendor", "device", "subsystem_vendor", "subsystem_device", "class")]
        out[n] = " ".join([":".join(v[:2]), ":".join(v[2:4]), v[4], f.link(at + "/driver") or "-"])


def usb(f, out):
    for n in f.names("/sys/bus/usb/devices"):
        v = [f.text(f"/sys/bus/usb/devices/{n}/{k}") for k in ("idVendor", "idProduct")]
        if all(v):
            out.append(":".join(v))


def modules(f, out):
    out.extend(sorted(l.split()[0] for l in f.lines("/proc/modules", 200_000) if l))
    return out


PARTS = (model, system, cpu, limits, profiles, sensors, controller, thermal, graphics, screens, power, memory, disks, wmi, acpi, platform, pci, usb, modules)
NEEDED = "model system cpu power sensors controller profiles limits graphics wmi platform acpi thermal disks memory screens pci modules usb".split()


# ── nothing about the person ──
def private(f, out):
    """Numbers that belong to this very computer. They are read only to be cut out wherever a maker has written them once more."""
    places = [f"/sys/class/dmi/id/{k}" for k in ("product_serial", "board_serial", "chassis_serial", "product_uuid", "board_asset_tag", "chassis_asset_tag")]
    for folder, names in dict(power_supply=["serial_number"], net=["address"], block=["device/serial", "device/wwid", "wwid"]).items():
        at = "/sys/block" if folder == "block" else f"/sys/class/{folder}"
        places += [f"{at}/{n}/{k}" for n in f.names(at) for k in names]
    at = "/sys/bus/usb/devices"  # the root of a bus is called like its controller, and that is no secret
    places += [f"{at}/{n}/serial" for n in f.names(at) if not n.startswith("usb")]
    for p in [*places, "/etc/machine-id"]:
        t = f.text(p)
        if t and len(t) > 5 and re.search("[0-9]", t) and len(set(t)) > 3:
            out.append(t)


def clean(v, secrets, uuids=False):
    if isinstance(v, dict):
        return {clean(k, secrets, uuids or k == "wmi"): clean(w, secrets, uuids or k == "wmi") for k, w in v.items()}
    if isinstance(v, list):
        return [clean(w, secrets, uuids) for w in v]
    if isinstance(v, str):
        for s in secrets:
            v = v.replace(s, "…")
        v = ADDRESS.sub("…", v)
        return v if uuids else UUID.sub("…", v)  # the GUIDs of WMI are the same in every laptop of a model
    return v


def frozen(part):
    """A copy, also while its thread is still writing."""
    for _ in range(100):
        try:
            return json.loads(json.dumps(part))
        except RuntimeError:
            time.sleep(0.01)
    return type(part)()


def passport(root="/"):
    end = time.monotonic() + TIME
    f, errors, crew = Files(root), {}, {}

    def go(part, out):
        try:
            part(f, out)
        except Exception as e:
            at = e.__traceback__
            while at.tb_next:
                at = at.tb_next
            errors[part.__name__] = f"{type(e).__name__} in line {at.tb_lineno}"

    for part in (private, *PARTS):
        out = [] if part in (private, usb, modules) else {}
        t = threading.Thread(target=go, args=(part, out), daemon=True)
        t.start()
        crew[part.__name__] = t, out
    for t, _ in crew.values():
        t.join(max(0, end - time.monotonic()))
    late = [k for k, (t, _) in crew.items() if t.is_alive()]
    secrets = sorted(frozen(crew.pop("private")[1]), key=len, reverse=True)
    d = dict(passport=1) | known(**{k: frozen(out) for k, (_, out) in crew.items()}) | known(unfinished=late, errors=dict(errors))
    return fit(clean(d, secrets))


def fit(d):
    for k in reversed(NEEDED):
        if len(json.dumps(d)) <= SIZE:
            break
        if d.pop(k, None):
            d.setdefault("left_out", []).append(k)
    return d


if __name__ == "__main__":
    print(json.dumps(passport(), ensure_ascii=False, indent=1))
