"""What the hub finds out about laptops and programs made of plain files: python3 tests/test_facts.py"""

import datetime, json, os, re, shutil, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="hub-facts-")
os.environ |= dict(HOME=T + "/home", PURPLE_PALM_LOCAL=T + "/local", PURPLE_PALM_SYS=T + "/sys", PURPLE_PALM_RUN=T + "/run", PURPLE_PALM_PROC=T + "/proc")
os.environ |= dict(PATH=f"{T}/bin:{os.environ['PATH']}", XDG_CURRENT_DESKTOP="KDE", XDG_SESSION_TYPE="wayland")
os.environ.pop("XDG_STATE_HOME", None)
sys.path.insert(0, ROOT + "/lib")
import facts, hub

bad = 0


def ok(what, yes, more=""):
    global bad
    bad += not yes
    print(("PASS " if yes else "FAIL ") + what + ("" if yes else f"  {more}"))


def put(path, text, mode=0o644):
    os.makedirs(os.path.dirname(f"{T}/{path}"), exist_ok=True)
    with open(f"{T}/{path}", "w") as f:
        f.write(text)
    os.chmod(f"{T}/{path}", mode)


def names():
    hp = dict(vendor="HP", model="HP Laptop 15-bw0xx", model_version="Type1ProductConfigId")
    for d, name in (
        (hp, "HP Laptop 15-bw0xx"),
        (dict(vendor="LENOVO", model="21CB000BUS", model_version="ThinkPad X1 Carbon Gen 10"), "Lenovo ThinkPad X1 Carbon Gen 10"),
        (dict(vendor="ASUSTeK COMPUTER INC.", model="ROG Zephyrus G14 GA401QM_GA401QM"), "ASUS ROG Zephyrus G14 GA401QM_GA401QM"),
        (dict(vendor="Micro-Star International Co., Ltd.", model="GF63 Thin 11UC"), "MSI GF63 Thin 11UC"),
        (dict(vendor="Dell Inc.", model="XPS 13 9310"), "Dell XPS 13 9310"),
        (dict(vendor="Acer", model="Aspire A515-45"), "Acer Aspire A515-45"),
        (dict(vendor="System manufacturer", model="System Product Name", board_vendor="ASUSTeK COMPUTER INC.", board="PRIME B450M-A"), "ASUS PRIME B450M-A"),
        (dict(vendor="To Be Filled By O.E.M.", model="To Be Filled By O.E.M.", board_vendor="ASRock", board="B550M Pro4"), "ASRock B550M Pro4"),
        ({}, ""),
    ):  # fmt: skip
        ok("the name " + (name or "of nothing"), facts.model(d) == name, facts.model(d))
    for full, name in (
        ("AMD A6-9220 RADEON R4, 5 COMPUTE CORES 2C+3G", "AMD A6-9220"), ("AMD Ryzen 7 5800H with Radeon Graphics", "AMD Ryzen 7 5800H"),
        ("AMD Ryzen 9 8945HS w/ Radeon 780M Graphics", "AMD Ryzen 9 8945HS"), ("AMD Ryzen 9 7950X 16-Core Processor", "AMD Ryzen 9 7950X"),
        ("Intel(R) Core(TM) i7-8550U CPU @ 1.80GHz", "Intel Core i7-8550U"), ("11th Gen Intel(R) Core(TM) i7-1165G7 @ 2.80GHz", "Intel Core i7-1165G7"),
        ("Intel(R) Core(TM) Ultra 7 155H", "Intel Core Ultra 7 155H"),
    ):  # fmt: skip
        ok("the processor " + name, facts.processor(full) == name, facts.processor(full))
    ok("sizes", [facts.size(n) for n in (300, 412_000, 951_000, 7.7e9)] == ["1 КБ", "412 КБ", "1,0 МБ", "7,7 ГБ"])
    ok("words for numbers", [facts.many(n, "ядро", "ядра", "ядер") for n in (1, 2, 5, 11, 12, 21, 104)] == ["ядро", "ядра", "ядер", "ядер", "ядер", "ядро", "ядра"])


def laptop():
    for name, text in dict(sys_vendor="HP", product_name="HP Laptop 15-bw0xx", board_vendor="HP", board_name="8332").items():
        put("sys/class/dmi/id/" + name, text + "\n")
    put("sys/class/power_supply/BAT0/capacity", "82\n")
    put("sys/class/power_supply/BAT0/status", "Discharging\n")
    core = "processor\t: {}\nmodel name\t: AMD Test\nphysical id\t: 0\ncore id\t\t: {}\n\n"
    put("proc/cpuinfo", "".join(core.format(i, i // 2) for i in range(8)))
    rows = dict(facts.laptop())
    ok("the laptop has a name", rows.get("Ноутбук") == "HP Laptop 15-bw0xx", rows)
    ok("so has the desktop", rows.get("Рабочий стол") == "KDE Plasma, Wayland", rows)
    ok("the system and its kernel", rows["Система"].endswith("ядро " + os.uname().release), rows)
    name = next(k for k in rows if k.endswith("амять"))
    ok("the processor and the memory in one line", re.fullmatch(r"(.+, 4 ядра, )?[\d,]+ ГБ", rows[name]), rows)
    ok("cores and threads", facts.cores() == (4, 8), facts.cores())
    put("proc/cpuinfo", "processor\t: 0\n\nprocessor\t: 1\n\n")
    ok("also where a core has no number", facts.cores() == (2, 2), facts.cores())


def programs():
    rows = [r for r in facts.start() if r[0] in [p.title for p in hub.PROGRAMS]]
    ok("nothing is installed", len(rows) == 4 and {r[2] for r in rows} == {"absent"}, rows)
    ok("and says nothing", all(facts.Live().look(p) == {} for p in hub.PROGRAMS))

    for name in "fan-pilot", "battery-workout", "overdrive":
        put(f"local/lib/{name}/uninstall.sh", "")
    put("bin/systemctl", """#!/bin/sh
printf 'Id=fan-pilot.service\\nLoadState=loaded\\nActiveState=active\\nActiveEnterTimestamp=@1700000000\\n\\n'
printf 'Id=battery-workout.service\\nLoadState=loaded\\nActiveState=inactive\\nActiveEnterTimestamp=\\n\\n'
printf 'Id=battery-normal-mode.service\\nLoadState=loaded\\nActiveState=failed\\n\\n'
printf 'Id=overdrive.service\\nLoadState=not-found\\nActiveState=inactive\\n'
""", 0o755)  # fmt: skip
    ok("the services", facts.services() == {"fan-pilot": ("runs", 1700000000), "battery-workout": ("failed", 0)}, facts.services())
    rows = {what: (text, kind) for what, text, kind in facts.start()}
    ok("the start tells about them", rows["Fan Pilot"] == ("установлена, служба работает", "fine") and rows["Battery Workout"][1] == "wrong", rows)
    ok("a program without a service is only installed", rows["Palm Monitor"] == ("установлена", "fine"), rows)
    ok("and what is not there is told too", rows["Arch Update"] == ("не установлена", "absent"), rows)

    live, now = facts.Live(), time.time()
    fan, battery, monitor = (hub.ALL[n] for n in ("fan-pilot", "battery-workout", "palm-monitor"))
    words = lambda p: [live.look(p).get(k) for k in ("value", "unit", "more", "line")]
    ok("a service that is silent", live.look(fan) == {}, live.look(fan))
    put("run/fan-pilot/state.json", json.dumps(dict(t=now, temp=57.3, rpm=1700, steers=True, fans=[dict(rpm=1700, top=5700), dict(rpm=900, top=None)])))
    ok("the fan", words(fan) == ["57", "°C", "1 700 об/мин", "57 °C, 1 700 об/мин"] and live.look(fan)["top"] == 5700, live.look(fan))
    put("run/fan-pilot/state.json", json.dumps(dict(t=now, temp=None, rpm=900, steers=False)))
    ok("a laptop without a thermometer", words(fan) == ["900", "об/мин", "", "900 об/мин"], live.look(fan))
    put("run/fan-pilot/state.json", json.dumps(dict(t=now, temp=41.0, rpm=0, steers=False, fans=[])))
    ok("one that does not tell the speed", words(fan) == ["41", "°C", "", "41 °C"], live.look(fan))
    put("run/fan-pilot/state.json", json.dumps(dict(t=now, temp=41.0, rpm=0, steers=True, fans=[])))
    ok("one that stands still", words(fan)[2:] == ["кулер остановлен", "41 °C, кулер остановлен"], live.look(fan))
    put("run/fan-pilot/state.json", json.dumps(dict(t=now - 60, temp=57.3, rpm=1700)))
    ok("old news are none", live.look(fan) == {}, live.look(fan))
    put("run/fan-pilot/state.json", "[1, ")
    ok("nor are broken ones", live.look(fan) == {}, live.look(fan))

    ok("the battery by itself", words(battery) == ["82", "% заряд", "работа от батареи", "82 %, работа от батареи"] and live.look(battery)["way"] == -1, live.look(battery))
    put("run/battery-workout/state.json", json.dumps(dict(t=now, phase="discharge", cycle=14, cells=[3900, 3990, 3810])))
    ok("in a cycle", words(battery)[2:] == ["разряд, цикл 14", "82 %, разряд, цикл 14"], live.look(battery))
    ok("its cells", [round(v, 2) for v in live.look(battery)["cells"]] == [0.82, 0.92, 0.72], live.look(battery))
    put("run/battery-workout/state.json", json.dumps(dict(t=now, phase="rest_empty", cycle=14)))
    ok("at rest", words(battery)[2] == "выдержка, цикл 14", live.look(battery))

    put("proc/stat", "cpu  0 0 0 0 0\ncpu0 100 0 100 800 0 0\ncpu1 0 0 0 1000 0 0\n")
    live.look(monitor)
    put("proc/stat", "cpu  0 0 0 0 0\ncpu0 150 0 150 800 0 0\ncpu1 0 0 0 1100 0 0\n")
    d = live.look(monitor)
    ok("the cores", [d["value"], d["unit"], d["more"], d["cores"]] == ["50", "% нагрузка", "2 потока", [1.0, 0.0]], d)
    put("run/overdrive/state.json", json.dumps(dict(t=time.time(), title="«Тихий»")))
    ok("the profile", words(monitor)[2:] == ["профиль «Тихий»", "нагрузка 0 %, профиль «Тихий»"], live.look(monitor))

    os.makedirs(T + "/home/.local/share/arch-update-cactus/.git")
    put("home/.local/bin/arch-update-launcher", "")
    arch = hub.ALL["arch-update"]
    ok("Arch Update before its first check", live.look(arch) == {}, live.look(arch))
    put("home/.local/state/arch-update/last_updates_check", "a 1 -> 2\nb 1 -> 2\n")
    ok("packages that wait", words(arch) == ["2", "обновления", "", "2 пакета к обновлению"], live.look(arch))
    logs = "home/.local/state/arch-update-auto/logs/"
    put(logs + "2026-12-20_10-00-00.json", json.dumps(dict(verdict=0, ended="2026-12-20T10:05:00")))
    put(logs + "2026-12-24_10-00-00.json", json.dumps(dict(verdict=1, began="2026-12-24T10:00:00")))
    put(logs + "2026-12-25_10-00-00.json", json.dumps(dict(verdict=2, started=False, ended="2026-12-25T10:00:00")))
    put(logs + "2026-12-26_10-00-00.json", "{")
    ok("the last update of the system", facts.update() == (datetime.datetime(2026, 12, 24, 10).timestamp(), "с предупреждениями"), facts.update())
    put("home/.local/state/arch-update/last_updates_check", "\n")
    ok("no packages wait", words(arch) == ["0", "обновлений", "последнее 24.12", "все пакеты обновлены"], live.look(arch))

    w = facts.Watch()
    w.on(True), w.on(True)
    end = time.time() + 5
    while not w.services and time.time() < end:
        time.sleep(0.01)
    ok("somebody watches beside the window", set(w.now) == {p.name for p in hub.PROGRAMS} and w.services["fan-pilot"][0] == "runs", (w.now, w.services))
    w.on(False)
    ok("until the window goes", w.end is None)


def charts():
    ok("nothing to draw", facts.column(T + "/run/fan-pilot/history.csv", 1) == [] == facts.charge() == facts.updates())
    put("run/fan-pilot/history.csv", "t,temp,rpm,target,load,mode\n" + "".join(f"{1700000000 + 5 * i},{40 + i % 50}.0,1700,0,0.1,auto\n" for i in range(3000)) + "17")
    rows = facts.column(T + "/run/fan-pilot/history.csv", 1)
    ok("the last numbers of a long file", len(rows) == facts.POINTS and rows[-1] == 89.0 and rows[-50] == 40.0, (len(rows), rows[-3:]))
    put("run/palm-monitor/samples.csv", "t,ghz,watt,load\n1,2.0,5.1,0.25\n2,2.0,,x\n3,2.0,5.0,0.50\n")
    ok("what is no number is left out", facts.column(T + "/run/palm-monitor/samples.csv", 3) == [0.25, 0.5], facts.column(T + "/run/palm-monitor/samples.csv", 3))
    put("bin/busctl", """#!/bin/sh
[ "$*" = "--json=short --timeout=2 call org.freedesktop.UPower /org/freedesktop/UPower/devices/battery_BAT0 org.freedesktop.UPower.Device GetHistory suu charge 43200 160" ] || exit 1
echo '{"type":"a(udu)","data":[[[1700000300,81.0,2],[1700000200,0.0,0],[1700000100,82.0,2],[1700000000,84.0,2]]]}'
""", 0o755)  # fmt: skip
    ok("the battery as UPower remembers it", facts.charge() == [0.84, 0.82, 0.81], facts.charge())
    put("bin/busctl", "#!/bin/sh\necho 'Call failed: The name is not activatable' >&2\nexit 1\n", 0o755)
    ok("or nothing without UPower", facts.charge() == [], facts.charge())
    logs = "home/.local/state/arch-update-auto/logs/"
    put(logs + "2026-12-20_10-00-00.json", json.dumps(dict(verdict=0, changed=["a"] * 10)))
    put(logs + "2026-12-24_10-00-00.json", json.dumps(dict(verdict=1, changed=["a"] * 40)))
    steps = facts.updates()
    ok("the sizes of the last updates as steps", steps == [0.25] * 80 + [1.0] * 80, (len(steps), sorted(set(steps))))

    w = facts.Watch()
    w.on(True)
    end = time.time() + 5
    while len(w.past) < 4 and time.time() < end:
        time.sleep(0.01)
    w.on(False)
    ok("every chart has points between 0 and 1", set(w.past) == {p.name for p in hub.PROGRAMS} and all(0 <= v <= 1 for past in w.past.values() for v in past), w.past.keys())
    ok("and that of the temperature the right ones", len(w.past["fan-pilot"]) > 100 and w.past["fan-pilot"][-1] == (89 - 30) / 65, w.past["fan-pilot"][-3:])


def pages():
    now = datetime.datetime(2026, 12, 26, 15).timestamp()
    fan, arch = hub.ALL["fan-pilot"], hub.ALL["arch-update"]
    k = dict(date=now - 86400, when=now - 6 * 86400, size=412_000, news=0, full=True)
    say = facts.say("57", "°C", "1 700 об/мин", "57 °C, 1 700 об/мин")
    page = lambda *a, **new: {what: (text, kind) for what, text, kind in facts.about(*a[:2], k | new, *a[2:], "HP 15-bw0xx", now)}
    d = page(fan, "fine", say, ("runs", now - 1800))
    ok("the page of a program", d == {
        "Сейчас": ("57 °C, 1 700 об/мин", "fine"), "Служба": ("работает с 14:30", "fine"), "Этот ноутбук": ("HP 15-bw0xx, полная поддержка", ""),
        "Версия": ("от 25.12.2026, последняя", ""), "Установлена": ("20.12.2026, 412 КБ", ""),
    }, d)  # fmt: skip
    log = [dict(t=now - 86400 * n, what=what, name=name, code=code, **more) for n, what, name, code, more in (
        (0, "install", "fan-pilot", 0, dict(update=True)), (1, "install", "arch-update", 0, {}), (2, "install", "fan-pilot", 2, {}),
        (3, "install", "fan-pilot", 0, {}), (4, "remove", "fan-pilot", 0, {}), (5, "install", "fan-pilot", 0, {}),
    )]  # fmt: skip
    ok("the day it came, not that of an update", facts.arrived(fan, k, log) == now - 3 * 86400, facts.arrived(fan, k, log))
    ok("nobody knows the day", facts.arrived(fan, k, log[:3]) == facts.arrived(fan, k, log[4:]) == k["when"])
    d = page(fan, "new", {}, ("failed", 0), news=3, full=False)
    ok("with something new", d["Новая версия"] == ("от 25.12.2026, изменений: 3", "care") and "Версия" not in d and "Сейчас" not in d, d)
    ok("a service in trouble", d["Служба"] == ("остановлена из-за ошибки", "wrong"), d)
    ok("a laptop it was not tried on", d["Этот ноутбук"][0] == "HP 15-bw0xx, доступно наблюдение", d)
    ok("a service since the day before", page(fan, "fine", {}, ("runs", now - 86400))["Служба"][0] == "работает с 25.12, 15:00")
    d = page(fan, "unknown", {}, None, date=0, when=0, size=0, full=None)
    ok("hardly anything is known", d == {"Версия": ("не проверена", ""), "Установлена": ("без хаба", "")}, d)
    ok("a closed repository", page(fan, "closed", {}, None)["Версия"] == ("требуется вход в GitHub", "care"))
    d = page(arch, "new", facts.say("12", "", "", "12 пакетов к обновлению", count=12, last=(now - 2 * 86400, "без ошибок")), None, news=-1)
    ok("the updates of the system", d["Сейчас"][1] == "care" and d["Последнее обновление"] == ("24.12.2026, без ошибок", ""), d)
    ok("news nobody can count", d["Новая версия"][0] == "от 25.12.2026", d)
    shutil.rmtree(T + "/local")
    d = page(fan, "absent", {}, None)
    ok("a program that is not there", list(d.items()) == [
        ("Этот ноутбук", ("HP 15-bw0xx, полная поддержка", "")), ("Версия", ("от 25.12.2026", "")), ("Размер", ("412 КБ", "")),
        ("Будет добавлено", ("служба, значок в трее", "")),
    ], d)  # fmt: skip
    ok("one that does not fit", page(fan, "unfit", {}, None) == {"Этот ноутбук": ("не поддерживается", "care"), "Версия": ("от 25.12.2026", "")}, page(fan, "unfit", {}, None))


def progress():
    log = [dict(what="install", name="a", code=0, secs=20), dict(what="install", name="a", code=0, secs=90), dict(what="install", name="b", code=2, secs=5), dict(what="remove", name="a", code=0, secs=3)]
    p = facts.Progress(["a", "b"], False, log)
    ok("the last time counts, failures do not", p.secs == {"a": 20}, p.secs)
    events, seen, t = [], [], 1000.0

    def go(seconds, asks=False, code=None):
        nonlocal t
        for _ in range(round(seconds * 10)):
            t += 0.1
            seen.append(p(events, t, asks, code))
        return seen[-1]

    say = lambda name, stage: events.append(dict(t=t, name=name, stage=stage))
    ok("nothing has been said yet", go(1) == 0)
    say("a", "download")
    ok("the first stage", 0.05 < go(3) <= 0.075, seen[-1])
    ok("takes longer than the last time", 0.06 < go(60) <= 0.075, seen[-1])
    say("a", "check"), go(1), say("a", "install"), go(1)
    before = seen[-1]
    ok("a password is asked for", go(30, asks=True) == before, (before, seen[-1]))
    ok("then it goes on", before < go(5) < 0.5, seen[-1])
    say("a", "done"), go(1), say("b", "download")
    ok("half of it is done", 0.5 <= go(1) < 0.6, seen[-1])
    say("b", "check"), go(1), say("b", "install")
    ok("only the end is the end", go(500) == 0.99, seen[-1])
    say("b", "done")
    ok("this is the end", go(1, code=0) == 1.0)
    ok("it never goes back", seen == sorted(seen))
    p = facts.Progress(["a"], True, log)
    events[:] = [dict(name="a", stage="remove")]
    p(events, 1.0)
    ok("a removal that breaks off stays where it is", p.secs == {"a": 3} and 0.2 < max(p(events, 1 + i / 10) for i in range(15)) == p(events, 9.0, code=1) < 0.6, p.shown)


if __name__ == "__main__":
    try:
        names()
        laptop()
        programs()
        charts()
        pages()
        progress()
    finally:
        shutil.rmtree(T, ignore_errors=True)
    print("не прошло: " + str(bad) if bad else "всё прошло")
    sys.exit(bool(bad))
