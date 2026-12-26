"""The passport of a laptop, read from laptops made of plain files: python3 tests/test_laptop.py"""

import json, os, shutil, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE + "/../lib", HERE]
import laptop

T = tempfile.mkdtemp(prefix="laptop-test-")
bad = 0

# Everything in here belongs to one person and one computer. Each value lies where a real laptop has it, and none may come out.
SECRETS = dict(
    product_serial="5CD7381XYZ", board_serial="PGXYZ0B8JAK0QE", chassis_serial="CHS0099881", product_uuid="35444335-3733-5a31-3130-3a5d5cd73810",
    asset="ASSET-004417", battery="41167-83920", disk="S4EWNX0R123456", wwid="eui.0025385b01405abc", stick="4C530001230987", phone="00008101-000A1D3C0E88001E",
    wifi_mac="3c:95:09:aa:bb:cc", lan_mac="98:e7:f4:11:22:33", mouse_mac="a4:5e:60:c1:d2:e3", pad_mac="a0:5a:5c:10:20:30", ip="192.168.1.77", ip6="fd12:3456:789a::17",
    host="alice-notebook", user="alicew", owner="Alice Walker", machine_id="0f3a9c5d7b1e4f6a8c2d4e6f8a0b1c2d", root_disk="1b2c3d4e-5f60-4718-92a3-b4c5d6e7f809",
    network="Walker Home 5G", windows="AAAAA-BBBBB-CCCCC-DDDDD-EEEEE", graphics="GPU-8f1c2d3e-4b5a-6978-8796-a5b4c3d2e1f0", screen="LGD04A7SN998",
)  # fmt: skip
WMI = "5FB7F034-2C63-45E9-BE91-3D44E2C707E4"


def ok(what, yes, more=""):
    global bad
    bad += not yes
    print(("PASS " if yes else "FAIL ") + what + ("" if yes else f"  {more}"))


def tree(name, files, links={}):
    """files: {path: contents}, links: {path: where to}"""
    root = f"{T}/{name}"
    for path, v in files.items():
        os.makedirs(os.path.dirname(f"{root}/{path}"), exist_ok=True)
        with open(f"{root}/{path}", "wb") as f:
            f.write(v if isinstance(v, bytes) else f"{v}\n".encode())
    for path, to in links.items():
        os.makedirs(os.path.dirname(f"{root}/{path}"), exist_ok=True)
        os.symlink(to, f"{root}/{path}")
    return root


def folder(at, **files):
    return {f"{at}/{k}": v for k, v in files.items()}


def person(s=SECRETS):
    """What tells whose computer it is, in the places where every laptop has it."""
    dmi, supply = "sys/class/dmi/id", "sys/class/power_supply"
    return (
        folder(dmi, product_serial=s["product_serial"], board_serial=s["board_serial"], chassis_serial=s["chassis_serial"], product_uuid=s["product_uuid"])
        | folder(dmi, board_asset_tag=s["asset"], chassis_asset_tag=s["asset"], modalias="dmi:bvnInsyde:sn" + s["product_serial"])
        | folder(f"{supply}/BAT0", serial_number=s["battery"], uevent=f"POWER_SUPPLY_NAME=BAT0\nPOWER_SUPPLY_SERIAL_NUMBER={s['battery']}")
        | folder(f"{supply}/hid-{s['mouse_mac']}-battery", type="Battery", scope="Device", capacity=80, model_name=s["owner"] + "'s mouse")
        | folder(f"{supply}/pad_battery_{s['pad_mac']}", type="Battery", capacity=60)  # one that does not say what it belongs to
        | folder("sys/class/net/wlan0", address=s["wifi_mac"]) | folder("sys/class/net/eth0", address=s["lan_mac"]) | folder("sys/class/net/lo", address="00:00:00:00:00:00")
        | folder("sys/bus/usb/devices/1-2", idVendor="05ac", idProduct="12a8", product=s["owner"] + "'s iPhone", serial=s["phone"])
        | folder("sys/bus/usb/devices/usb1", idVendor="1d6b", idProduct="0002", serial="0000:00:10.0")
        | folder("sys/firmware/acpi/tables", MSDM=s["windows"]) | folder("sys/class/drm/card0-eDP-1", edid=b"\0\xff\xff\xff" + s["screen"].encode())
        | folder("proc/driver/nvidia", version=f"NVRM version: 610.43 (root@{s['host']})") | folder("proc/driver/nvidia/gpus/0", information=s["graphics"])
        | folder("proc/sys/kernel", hostname=s["host"]) | folder("proc/net", fib_trie=s["ip"], if_inet6=s["ip6"])
        | {
            "etc/hostname": s["host"], "etc/machine-id": s["machine_id"], "etc/passwd": f"{s['user']}:x:1000:1000:{s['owner']}:/home/{s['user']}:/bin/bash",
            "etc/NetworkManager/system-connections/home.nmconnection": f"ssid={s['network']}", "proc/version": f"Linux version 7.3 ({s['user']}@{s['host']})",
            "proc/cmdline": f"BOOT_IMAGE=/vmlinuz-linux root=UUID={s['root_disk']} rw quiet amd_pstate=active mitigations=off hostname={s['host']}",
            "proc/1200/comm": "power-profiles-", "proc/1200/cmdline": f"/home/{s['user']}/x", "proc/1300/comm": s["user"],
        }
    )  # fmt: skip


def processor(threads, core, policy, **info):
    """core: number of a thread -> its files; policy: what cpufreq says about each."""
    at, files = "sys/devices/system/cpu", {}
    for n in range(threads):
        files |= {f"{at}/cpu{n}/{k}": v for k, v in core(n).items()}
        files |= folder(f"{at}/cpufreq/policy{n}", affected_cpus=n, **policy)
    text = "".join(f"processor\t: {n}\n" + "".join(f"{k}\t: {v}\n" for k, v in info.items()) + "\n" for n in range(threads))
    return files | {"proc/cpuinfo": text, f"{at}/online": f"0-{threads - 1}", f"{at}/present": f"0-{threads - 1}", f"{at}/cpufreq/boost": 1}


def common(kernel):
    return {
        "etc/os-release": 'NAME="Arch Linux"\nPRETTY_NAME="Arch Linux"\nID=arch\nBUILD_ID=rolling\n', "proc/sys/kernel/osrelease": kernel, "proc/sys/kernel/arch": "x86_64",
        "proc/meminfo": "MemTotal:        7650432 kB\nMemFree:  100 kB\nSwapTotal:       4194300 kB\n", "sys/kernel/security/lockdown": "[none] integrity confidentiality",
        f"usr/lib/modules/{kernel}/modules.dep": "kernel/drivers/acpi/ec_sys.ko.zst:\nkernel/x/y.ko.zst: kernel/arch/x86/kernel/msr.ko.zst\n",
        f"usr/lib/modules/{kernel}/modules.builtin": "kernel/drivers/acpi/ac.ko\n", "usr/lib/systemd/system/power-profiles-daemon.service": "", "usr/lib/systemd/system/tlp.service": "",
        "sys/bus/platform/devices/serial8250/uevent": "",
    }  # fmt: skip


def hp():
    """HP Laptop 15-bw0xx: no sensor for the fan, the firmware is reached over acpi_call."""
    core = lambda n: {
        "topology/physical_package_id": 0, "topology/die_id": 0, "topology/cluster_id": 65535, "topology/core_id": n // 2, "topology/thread_siblings_list": f"{n // 2 * 2}-{n // 2 * 2 + 1}",
        "cache/index2/shared_cpu_list": f"{n // 2 * 2}-{n // 2 * 2 + 1}", "cpufreq/cpuinfo_max_freq": 2700000,
    }  # fmt: skip
    policy = dict(scaling_driver="acpi-cpufreq", scaling_governor="schedutil", scaling_available_governors="performance schedutil", cpuinfo_min_freq=1400000, cpuinfo_max_freq=2700000,
        scaling_available_frequencies="2700000 2300000 1800000 1400000", cpb=1)  # fmt: skip
    card, supply, acpi = "sys/class/drm/card0/device", "sys/class/power_supply", "sys/bus/acpi/devices"
    files = (
        person() | common("7.3.11-arch1-2")
        | folder("sys/class/dmi/id", sys_vendor="HP", product_name="HP Laptop 15-bw0xx", product_version="Type1ProductConfigId", product_family="103C_5335KV HP Notebook",
            board_vendor="HP", board_name="8332", board_version="17.26 " + SECRETS["board_serial"], bios_vendor="Insyde", bios_version="F.52", bios_date="11/12/2019", chassis_type=10)
        | processor(4, core, policy, **{"vendor_id": "AuthenticAMD", "cpu family": 21, "model": 101, "model name": "AMD A12-9720P RADEON R7, 12 COMPUTE CORES 4C+8G", "stepping": 1,
            "microcode": "0x6006705", "flags": "fpu aperfmperf arat cpb avx2 fma aes unheard_of"})
        | folder("sys/class/hwmon/hwmon0", name="acpitz", temp1_input=20000) | folder("sys/class/hwmon/hwmon1", name="k10temp", temp1_input=61500, temp1_max=70000)
        | folder(card, vendor="0x1002", device="0x9874", subsystem_vendor="0x103c", subsystem_device="0x8332", boot_vga=1, pp_dpm_sclk="0: 200Mhz\n1: 300Mhz *", power_dpm_force_performance_level="auto")
        | folder(card + "/power", runtime_status="active") | folder("sys/class/drm/card0-eDP-1", status="connected", modes="1366x768\n1280x720") | folder("sys/class/drm/card0-HDMI-A-1", status="disconnected", modes="")
        | folder(f"{supply}/BAT0", type="Battery", status="Charging", capacity=96, charge_full_design=2850000, charge_full=2771000, cycle_count=0, technology="Li-ion", manufacturer="Hewlett-Packard", model_name="PABAS0241231")
        | folder(f"{supply}/ACAD", type="Mains", online=1) | folder("sys/class/thermal/thermal_zone0", type="acpitz", temp=20000, trip_point_0_type="critical", trip_point_0_temp=128000)
        | {k: v for n in range(4) for k, v in folder(f"sys/class/thermal/cooling_device{n}", type="Processor", max_state=10).items()}
        | folder(f"{acpi}/PNP0C09:00", hid="PNP0C09", path="\\_SB_.PCI0.LPC0.EC0_", status=15) | folder(f"{acpi}/PNP0C14:00", hid="PNP0C14", path="\\_SB_.WMID", status=15)
        | folder(f"{acpi}/PNP0C0F:00", hid="PNP0C0F", path="\\_SB_.LNKA", status=9) | folder(f"{acpi}/PNP0C0F:01", hid="PNP0C0F", path="\\_SB_.LNKB", status=9)
        | folder(f"{acpi}/device:00", path="\\_SB_.PCI0.GFX0", adr="0x00010000") | folder(f"{acpi}/LNXSYSTM:00", hid="LNXSYSTM", path="\\")
        | folder(f"sys/bus/wmi/devices/{WMI}", guid=WMI, object_id="BD", instance_count=1, expensive=0) | folder("sys/bus/platform/devices/hp-wmi", display=0, tablet=0, uevent="", modalias="x")
        | folder("sys/bus/pci/devices/0000:00:01.0", vendor="0x1002", device="0x9874", subsystem_vendor="0x103c", subsystem_device="0x8332", **{"class": "0x030000"})
        | folder("sys/bus/pci/devices/0000:00:10.0", vendor="0x1022", device="0x7914", subsystem_vendor="0x103c", subsystem_device="0x8332", **{"class": "0x0c0330"})
        | folder("sys/block/sda", size=1953525168, removable=0) | folder("sys/block/sda/device", model="ST1000LM035-1RK1", serial=SECRETS["disk"], wwid=SECRETS["wwid"]) | folder("sys/block/sda/queue", rotational=1)
        | folder("sys/block/sdb", size=60062500, removable=1) | folder("sys/block/sdb/device", model="Ultra Fit", serial=SECRETS["stick"]) | {"sys/block/loop0/size": 8}
        | {"proc/modules": "acpi_call 16384 0 - Live 0x0 (OE)\nk10temp 16384 0 - Live 0x0\n", "sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c": b"\6\0\0\0\0"}
    )  # fmt: skip
    drivers = {"sys/class/hwmon/hwmon1/device": "../../../0000:00:18.3", f"{card}/driver": "../../../bus/pci/drivers/amdgpu", "sys/bus/platform/devices/hp-wmi/driver": "../../drivers/hp-wmi",
        f"sys/bus/wmi/devices/{WMI}/driver": "../../drivers/hp-wmi", "sys/bus/pci/devices/0000:00:01.0/driver": "../../drivers/amdgpu", "sys/bus/platform/devices/hp-wmi/subsystem": "../../bus/platform",
        "sys/bus/platform/devices/serial8250/driver": "../../drivers/serial8250"}  # fmt: skip
    return tree("hp", files, drivers)


def ryzen():
    """ThinkPad E15 Gen 4: eight cores with two threads each, two fans of which one gives no answer, a second graphics card that sleeps."""
    core = lambda n: {
        "topology/physical_package_id": 0, "topology/die_id": 0, "topology/cluster_id": 65535, "topology/core_id": n // 2, "topology/thread_siblings_list": f"{n // 2 * 2}-{n // 2 * 2 + 1}",
        "cache/index2/shared_cpu_list": f"{n // 2 * 2}-{n // 2 * 2 + 1}", "cache/index3/shared_cpu_list": "0-15", "cpufreq/cpuinfo_max_freq": 4546000, "cpu_capacity": 1024,
        "acpi_cppc/highest_perf": 166 - n // 2 * 5, "acpi_cppc/nominal_freq": 2000,
    }  # fmt: skip
    policy = dict(scaling_driver="amd-pstate-epp", scaling_governor="powersave", energy_performance_preference="balance_performance", cpuinfo_min_freq=400000,
        energy_performance_available_preferences="default performance balance_performance balance_power power", cpuinfo_max_freq=4546000)  # fmt: skip
    supply, fan, cap = "sys/class/power_supply", "sys/class/hwmon/hwmon3", "sys/class/powercap/intel-rapl:0"
    files = (
        person() | common("7.3.11-arch1-2")
        | folder("sys/class/dmi/id", sys_vendor="LENOVO", product_name="21EB001QRT", product_version="ThinkPad E15 Gen 4", product_family="ThinkPad E15 Gen 4", board_name="21EB001QRT", chassis_type=10,
            bios_version="R1WET53W (1.33 )", ec_firmware_release="1.33")
        | processor(16, core, policy, **{"vendor_id": "AuthenticAMD", "cpu family": 25, "model": 80, "model name": "AMD Ryzen 7 5825U with Radeon Graphics", "flags": "aperfmperf cppc hwp avx2"})
        | folder("sys/devices/system/cpu/amd_pstate", status="active", prefcore="enabled") | folder("sys/firmware/acpi", platform_profile="balanced", platform_profile_choices="low-power balanced performance")
        | folder("sys/class/platform-profile/platform-profile-0", name="thinkpad-acpi", choices="low-power balanced performance", profile="balanced")
        | folder("sys/class/firmware-attributes/thinklmi/attributes/WakeOnLAN", current_value="Disable") | folder("sys/class/firmware-attributes/thinklmi/attributes/ppt_pl1_spl", current_value=15, min_value=5, max_value=30)
        | folder(cap, name="package-0", enabled=1, constraint_0_name="long_term", constraint_0_power_limit_uw=15000000, constraint_0_max_power_uw=25000000, energy_uj=123456789)
        | folder(fan, name="thinkpad", fan1_input=2900, fan2_input="", pwm1=128, pwm1_enable=2, temp1_input=48000, temp1_label="CPU", temp2_input="", fan1_alarm=0, pwm1_auto_point1_pwm=0, in0_input=100, uevent="")
        | {"proc/acpi/ibm/fan": "status:\t\tenabled\nspeed:\t\t2900\nlevel:\t\tauto\n", "proc/modules": "thinkpad_acpi 196608 0 - Live 0x0\nec_sys 12288 0 - Live 0x0\n"}
        | folder(f"{supply}/BAT0", type="Battery", status="Not charging", capacity=80, energy_full_design=57000000, energy_full=54720000, cycle_count=212, charge_control_end_threshold=80,
            charge_behaviour="[auto] inhibit-charge force-discharge", charge_types="Fast [Standard] Long_Life", present=1)
        | folder("sys/class/drm/card1/device", vendor="0x10de", device="0x1f9c") | folder("sys/class/drm/card1/device/power", runtime_status="suspended")
        | folder("sys/class/drm/card1/device", pp_dpm_sclk="never read") | folder("sys/block/nvme0n1", size=1000215216, removable=0, wwid=SECRETS["wwid"])
        | folder("sys/block/nvme0n1/device", model="SAMSUNG MZVL2512HCJQ-00BL7", serial=SECRETS["disk"]) | folder("sys/block/nvme0n1/queue", rotational=0)
        | {"sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c": b"\6\0\0\0\1"}
    )  # fmt: skip
    return tree("ryzen", files, {f"{fan}/device": "../../../thinkpad_hwmon"})


# ── what the passports say ──
os.environ.update(XDG_CURRENT_DESKTOP="KDE", XDG_SESSION_TYPE="wayland", USER=SECRETS["user"], LOGNAME=SECRETS["user"], HOME="/home/" + SECRETS["user"])
events = []
sys.addaudithook(lambda name, args: events.append((name, args)) if events is not None else None)
root = {"hp": hp(), "ryzen": ryzen()}
before = {p: os.stat(p).st_mtime_ns for r in root.values() for d, _, names in os.walk(r) for p in [d, *(f"{d}/{n}" for n in names)] if not os.path.islink(p)}
events.clear()
start = time.monotonic()
h, r = laptop.passport(root["hp"]), laptop.passport(root["ryzen"] + "/")
took, seen = time.monotonic() - start, events[:]
ok("nothing went wrong in any part", not any(k in d for d in (h, r) for k in ("errors", "unfinished", "left_out")), {k: d.get(k) for d in (h, r) for k in ("errors", "unfinished", "left_out")})
ok("the model", h["model"]["product_name"] == "HP Laptop 15-bw0xx" and h["model"]["board_name"] == "8332" and h["model"]["chassis_type"] == 10, h["model"])
ok("… also a Lenovo with its controller", (r["model"]["product_version"], r["model"]["ec_firmware_release"]) == ("ThinkPad E15 Gen 4", "1.33"), r["model"])
s = h["system"]
ok("the system", (s["osrelease"], s["id"], s["desktop"], s["session"], s["boot"], s["secure_boot"]) == ("7.3.11-arch1-2", "arch", "KDE", "wayland", "uefi", False), s)
ok("Secure Boot is noticed", r["system"]["secure_boot"] is True)
ok("of the start options only those about power", s["options"] == ["amd_pstate=active", "mitigations=off"], s)
ok("who manages the power", s["managers"] == {"power-profiles-daemon": "running", "tlp": "installed"}, s)
c = h["cpu"]
ok("the processor", (c["cpu family"], c["model"], c["microcode"], c["boost"], c["flags"]) == (21, 101, "0x6006705", 1, "aperfmperf arat cpb avx2 fma aes"), c)
ok("threads are told in columns", dict(zip(c["columns"].split(), c["threads"]["3"].split())) | dict(core="1", siblings="2-3", l3="-") == dict(zip(c["columns"].split(), c["threads"]["3"].split())), c)
ok("equal cores are said once", len(c["cpufreq"]) == 1 and c["cpufreq"][0]["cpus"] == "0-3" and c["cpufreq"][0]["scaling_driver"] == "acpi-cpufreq", c["cpufreq"])
ok("sixteen threads of a Ryzen", len(r["cpu"]["threads"]) == 16 and r["cpu"]["amd_pstate"]["status"] == "active" and r["cpu"]["cpufreq"][0]["cpus"] == "0-15", r["cpu"])
ok("power limits", r["limits"]["intel-rapl:0"]["constraint_0_max_power_uw"] == 25000000 and "energy_uj" not in r["limits"]["intel-rapl:0"], r.get("limits"))
p = r["profiles"]
ok("platform profiles", p["platform_profile_choices"] == p["platform-profile-0"]["choices"] == "low-power balanced performance", p)
ok("settings of the BIOS are only counted, those about power are told", p["thinklmi"] == dict(attributes=2, ppt_pl1_spl=dict(current_value=15, min_value=5, max_value=30)), p)
ok("a thermometer and where it sits", h["sensors"]["hwmon1"] == dict(name="k10temp", device="0000:00:18.3", temp1_input=61500, temp1_max=70000), h["sensors"])
f = r["sensors"]["hwmon3"]
ok("fans, also one that gives no answer", (f["fan1_input"], f["fan2_input"], f["pwm1"], f["pwm1_enable"], f["fan1_alarm"], f["auto_points"]) == (2900, None, 128, 2, 0, 1), f)
ok("the ways to the controller; a module that only others name is missing", h["controller"] == dict(lockdown="none", ec_sys="available", acpi_call="loaded", msr="missing"), h["controller"])
ok("… and the one of a ThinkPad", r["controller"]["ibm_fan"] == ["status: enabled", "speed: 2900", "level: auto"] and r["controller"]["ec_sys"] == "loaded", r["controller"])
ok("thermal zones and what cools", h["thermal"] == dict(thermal_zone0=dict(type="acpitz", temp=20000, trips=["critical 128000"]), coolers={"Processor 10": 4}), h["thermal"])
g = h["graphics"]["card0"]
ok("the graphics", (g["driver"], g["power_dpm_force_performance_level"], g["pp_dpm_sclk"]) == ("amdgpu", "auto", "0: 200Mhz 1: 300Mhz *"), g)
ok("a card that sleeps is not woken up", r["graphics"]["card1"].get("asleep") == ["pp_dpm_sclk"] and "never read" not in json.dumps(r), r["graphics"])
ok("screens", h["screens"] == {"card0-HDMI-A-1": "disconnected", "card0-eDP-1": "connected 1366x768"}, h["screens"])
b = r["power"]["BAT0"]
ok("the battery with everything it can", (b["cycle_count"], b["charge_types"], b["charge_behaviour"]) == (212, "Fast [Standard] Long_Life", "[auto] inhibit-charge force-discharge"), b)
ok("… but no mouse", not any("hid-" in k for d in (h, r) for k in d["power"]), list(h["power"]))
ok("memory in bytes", h["memory"] == dict(MemTotal=7650432 * 1024, SwapTotal=4194300 * 1024), h["memory"])
ok("disks that are real", h["disks"]["sda"] == dict(model="ST1000LM035-1RK1", kind="sda", size=1000204886016, rotational=1, removable=0) and "loop0" not in h["disks"], h["disks"])
ok("WMI with its GUIDs", h["wmi"] == {WMI: "BD 1 hp-wmi"}, h["wmi"])
ok("ACPI: where the controller is, dull things only counted", h["acpi"] == dict(LNXSYSTM=["root -"], PNP0C09=["_SB_.PCI0.LPC0.EC0_ 15"], PNP0C14=["_SB_.WMID 15"], PNP0C0F=2), h["acpi"])
ok("the switches of the maker's driver", h["platform"] == {"hp-wmi": "hp-wmi display tablet", "serial8250": "serial8250"}, h["platform"])
ok("PCI and USB by their numbers", h["pci"]["0000:00:01.0"] == "1002:9874 103c:8332 030000 amdgpu" and "0000:00:10.0" in h["pci"] and h["usb"] == ["05ac:12a8", "1d6b:0002"], (h["pci"], h["usb"]))
ok("modules", h["modules"] == ["acpi_call", "k10temp"], h["modules"])

# ── what they do not say ──
def told(d):
    """Which of the secrets are in there, also written without colons and dashes."""
    bare = lambda t: t.replace(":", "").replace("-", "").lower()
    text = bare(json.dumps(d, ensure_ascii=False))
    return {k for k, v in SECRETS.items() if bare(v) in text}


for name, d in (("HP", h), ("Ryzen", r)):
    ok(f"{name}: no serial number, address or name comes out", not told(d), told(d))
usual, laptop.clean = laptop.clean, lambda d, secrets: d
ok("they are not even read; what is cut out at the end are those in places where nobody expects them", (told(laptop.passport(root["hp"])), told(laptop.passport(root["ryzen"]))) == ({"board_serial", "pad_mac"}, {"pad_mac"}))
laptop.clean = usual
ok("a serial number the maker has put elsewhere is cut out", h["model"]["board_version"] == "17.26 …", h["model"])
ok("… and an address in the name of a battery", "pad_battery_…" in h["power"], list(h["power"]))
ok("a text without secrets stays as it is", laptop.clean({"a": ["10-11-12", "0000:00:18.3", "2026-12-26"]}, ["zzzzzz"]) == {"a": ["10-11-12", "0000:00:18.3", "2026-12-26"]})

# ── what they do not do ──
writes = [a for n, a in seen if n == "open" and (isinstance(a[1], str) and set(a[1]) & set("wax+") or (a[2] or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT))]
ok("nothing is opened for writing", any(n == "open" for n, _ in seen) and not writes, writes[:3])
ok("no program is started, no connection is made", not [n for n, _ in seen if n.split(".")[0] in ("subprocess", "socket", "ctypes") or n in ("os.system", "os.exec", "os.fork", "os.posix_spawn", "pty.spawn")])
ok("the files are as before", before == {p: os.stat(p).st_mtime_ns for p in before})
ok("it does not take long", took < 3, took)

# ── laptops that behave badly ──
ok("nothing there, nothing said", set(laptop.passport(tree("empty", {"proc/x": ""}))) <= {"passport", "system"}, laptop.passport(T + "/empty"))
usual = laptop.Files.data
laptop.TIME = 1


def slow(self, path, most=4096):
    if path.endswith("hwmon1/temp1_input"):
        time.sleep(4)
    return usual(self, path, most)


laptop.Files.data = slow
start = time.monotonic()
d = laptop.passport(root["hp"])
ok("a sensor that keeps everybody waiting is left behind", time.monotonic() - start < 2 and d["unfinished"] == ["sensors"], d.get("unfinished"))
ok("… what was read before it stays, and all the rest", d["sensors"]["hwmon0"]["temp1_input"] == 20000 and {k for k in h if k != "sensors"} <= set(d), d.get("sensors"))


def broken(self, path, most=4096):
    if "/thermal/" in path:
        raise RuntimeError(SECRETS["user"])
    return usual(self, path, most)


laptop.Files.data, laptop.TIME = broken, 4.5
d = laptop.passport(root["hp"])
ok("a mistake in one part does not take the others down, and is told without details", d["errors"]["thermal"].startswith("RuntimeError in line ") and set(h) - {"thermal"} <= set(d) and SECRETS["user"] not in json.dumps(d), d.get("errors"))


def garbage(self, path, most=4096):
    d = usual(self, path, most)
    return d and (b"\xff\0\n:= " + d[::-1])[: (len(path) * 7) % 40]


laptop.Files.data = garbage
d = laptop.passport(root["ryzen"])
ok("files with nonsense in them", "unfinished" not in d and json.loads(json.dumps(d)) == d, d.get("errors"))
laptop.Files.data = usual
big = {}
for n in range(3000):
    big |= folder(f"sys/bus/acpi/devices/ABCD{n:04}:00", hid=f"ABCD{n:04}", path=f"\\_SB_.PCI0.X{n:03}", status=15)
for n in range(256):
    big |= {f"sys/devices/system/cpu/cpu{n}/topology/core_id": n // 2}
d = laptop.passport(tree("big", big | folder("sys/class/dmi/id", sys_vendor="Big")))
ok("never too long, and the least needed goes first", len(json.dumps(d)) <= 48_000 and d["left_out"] == ["acpi"] and len(d["cpu"]["threads"]) == 256 and d["model"], (len(json.dumps(d)), d.get("left_out")))
ok("every part has its place in the order", sorted(laptop.NEEDED) == sorted(p.__name__ for p in laptop.PARTS))
d = laptop.passport()
ok("this very computer", d["passport"] == 1 and "errors" not in d and len(json.dumps(d)) <= 48_000, d.get("errors"))
events = None
shutil.rmtree(T)
sys.exit(bad > 0)
