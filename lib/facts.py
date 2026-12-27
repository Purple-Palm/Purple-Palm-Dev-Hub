"""What the screens tell about this laptop and its programs. Files are read and systemd is asked, all of it within a few
milliseconds; nothing is changed and no password is needed."""

import contextlib, datetime, glob, json, os, re, threading, time
import hub, report

RUN = os.environ.get("PURPLE_PALM_RUN", "/run")  # only for the tests, like the next two
PROC = os.environ.get("PURPLE_PALM_PROC", "/proc")
SYS = report.SYS
MINE = os.environ.get("XDG_STATE_HOME") or hub.HOME + "/.local/state"
UPDATES, JOURNALS = MINE + "/arch-update/last_updates_check", hub.HOME + "/.local/state/arch-update-auto/logs"
DESKTOPS = {
    "kde": "KDE Plasma", "x-cinnamon": "Cinnamon", "xfce": "Xfce", "sway": "Sway", "hyprland": "Hyprland", "budgie": "Budgie", "mate": "MATE",
    "niri": "niri", "river": "River", "cosmic": "COSMIC", "awesome": "awesome", "pantheon": "Pantheon",
}  # fmt: skip
MAKERS = {"hewlett-packard": "HP", "lenovo": "Lenovo", "asustek": "ASUS", "micro-star": "MSI", "acer": "Acer", "dell": "Dell", "huawei": "HUAWEI"}
NAMELESS = re.compile(r"(?i)^$|O\.?E\.?M|system (product|manufacturer|version)|default string|not (applicable|specified)|^(none|invalid|unknown)$")
PHASES = dict(charge="заряд", discharge="разряд", balance="балансировка", unplugged="питание отключено", cooling="охлаждение")
CAN = {  # what a program is for, in three lines
    "arch-update": ("Автоматические ответы на вопросы pacman", "Новости Arch Linux перед обновлением", "Проверка системы после обновления"),
    "battery-workout": ("Циклы разряда и заряда без отключения от сети", "Напряжение и заряд каждой ячейки", "Заключение о состоянии батареи по итогам циклов"),
    "fan-pilot": ("Все вентиляторы на одном экране", "Температура, нагрузка и скорость за 12 часов", "Управление кулером на HP 15-bw0xx"),
    "palm-monitor": ("Частота и загрузка каждого ядра", "Память, диски, сеть и процессы", "Профили скорости процессора"),
}  # fmt: skip


def many(n, one, few, lots):
    """1 ядро, 2 ядра, 5 ядер."""
    return one if n % 10 == 1 and n % 100 != 11 else few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else lots


def num(n):
    return f"{n:,.0f}".replace(",", " ")


def day(t):
    return time.strftime("%d.%m.%Y", time.localtime(t))


def size(n):
    """Bytes in words, counted as Palm Monitor does."""
    for unit, k in ("ГБ", 1e9), ("МБ", 1e6):
        if n >= 0.95 * k:
            return f"{n / k:.{int(n < 99.5 * k)}f}".replace(".", ",") + " " + unit
    return f"{max(1, n / 1e3):.0f} КБ"


# ── the laptop ──
def maker(name):
    short = re.sub(r"(?i)[ ,]+(inc|co|corp|corporation|ltd|limited|gmbh|computers?|international|electronics|technology)\b.*", "", name).strip()
    return MAKERS.get(short.lower(), short)


def model(d):
    """The name people know it by; `d` is what report.device() says."""
    who, name = maker(d.get("vendor", "")), d.get("model", "")
    if who == "Lenovo" and not NAMELESS.search(d.get("model_version", "")):
        name = d["model_version"]  # the other one is a number like 21CB000BUS
    if NAMELESS.search(name):  # a computer somebody has put together
        who, name = maker(d.get("board_vendor", "")), d.get("board", "")
    return name if name.lower().startswith(who.lower()) else f"{who} {name}".strip()


def processor(name):
    s = re.sub(r"\((R|TM)\)", "", name, flags=re.I)
    s = re.sub(r"(?i)\b(\d+th gen|\d+-core|cpu|processor)\b|,? (with|w/) .*| radeon r\d.*| @ .*|, .*", "", s)
    return " ".join(s.split())


def cores():
    """(cores, threads)"""
    blocks = [dict(re.findall(r"^([^\t:]+?)\s*: (.*)$", b, re.M)) for b in report.one(PROC + "/cpuinfo", 1 << 20).split("\n\n") if b.strip()]
    threads = [b for b in blocks if "processor" in b]
    return len({(b.get("physical id"), b.get("core id", b["processor"])) for b in threads}) or os.cpu_count(), len(threads) or os.cpu_count()


def laptop():
    """[(what, its name)]: the lines of the start that are there at once. The parts of a name stand in the order in which a narrow
    window drops them, the last one first."""
    d = report.device()
    system = re.search(r'^PRETTY_NAME="?(.*?)"?$', report.one("/etc/os-release"), re.M)
    out = [("Система", f"{system[1] if system else 'Linux'}, ядро {d['kernel']}")]
    desktop = d.get("desktop", "").split(":")[-1]
    session = dict(wayland="Wayland", x11="X11").get(d.get("session", ""), "")
    if desktop:
        out.append(("Рабочий стол", ", ".join(filter(None, (DESKTOPS.get(desktop.lower(), desktop), session)))))
    if model(d):
        out.append(("Ноутбук" if glob.glob(SYS + "/class/power_supply/BAT*") else "Компьютер", model(d)))
    n, _ = cores()
    parts = [processor(d["cpu"]), f"{n} {many(n, 'ядро', 'ядра', 'ядер')}"] if d.get("cpu") else []
    if d.get("ram_gib"):
        parts.append(size(d["ram_gib"] * 2**30))
    if parts:
        out.append(("Процессор, память" if len(parts) == 3 else "Процессор" if d.get("cpu") else "Память", ", ".join(parts)))
    return out


# ── the programs ──
def services():
    """{name of a program: ("runs", "stopped" or "failed", since when)}, without those that have no service."""
    units = {f"{u}.service": (p.name, u == p.here) for p in hub.PROGRAMS if p.here and not p.own for u in (p.here, *p.units)}
    if not units:
        return {}
    out = {}
    show = "systemctl", "show", "--timestamp=unix", "--property=Id,LoadState,ActiveState,ActiveEnterTimestamp"
    for block in hub.run(*show, *units, timeout=5).stdout.split("\n\n"):
        d = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
        name, main = units.get(d.get("Id"), ("", False))
        if name and d.get("LoadState") != "not-found":
            if d.get("ActiveState") == "failed":
                out[name] = "failed", 0
            elif main and out.get(name, "")[:1] != ("failed",):
                since = d.get("ActiveEnterTimestamp", "")[1:]
                out[name] = "runs" if d.get("ActiveState") in ("active", "activating", "reloading") else "stopped", int(since) if since.isdigit() else 0
    return out


def fresh(path, seconds):
    """What a service has written down about itself, if it still does."""
    d = hub.read(path, {})
    return d if isinstance(d.get("t"), (int, float)) and time.time() - d["t"] < seconds else {}


def say(value, unit, more, line, **numbers):
    """What a program shows right now: a big number with its unit and a second line for the tile, one line for the page, and what its
    picture is made of."""
    return dict(value=value, unit=unit, more=more, line=line, **numbers)


class Live:
    def __init__(self):
        self.ticks = {}
        self.load()

    def load(self):
        """How busy every core has been since the last call, from 0 to 1."""
        out = []
        for name, *v in re.findall(r"^(cpu\d+) (\d+) (\d+) (\d+) (\d+) (\d+)", report.one(PROC + "/stat", 1 << 20), re.M):
            v = list(map(int, v))
            total, idle = sum(v), v[3] + v[4]
            t, i = self.ticks.get(name, (total, idle))
            self.ticks[name] = total, idle
            out.append(max(0.0, 1 - (idle - i) / (total - t)) if total > t else 0.0)
        return out

    def look(self, p):
        """See say(); {} if there is nothing to tell."""
        return getattr(self, p.name.replace("-", "_"))() if p.here else {}

    def fan_pilot(self):
        d = fresh(RUN + "/fan-pilot/state.json", 10)
        temp, rpm = d.get("temp"), d.get("rpm")
        speed = f"{num(rpm)} об/мин" if rpm else "кулер остановлен" if d.get("steers") and rpm == 0 else ""
        numbers = dict(rpm=rpm or 0, top=max([f["top"] for f in d.get("fans") or [] if f.get("top")], default=0) or 5700)
        if temp is not None:
            return say(f"{temp:.0f}", "°C", speed, ", ".join(filter(None, (f"{temp:.0f} °C", speed))), **numbers)
        return say(num(rpm), "об/мин", "", speed, **numbers) if rpm else {}

    def palm_monitor(self):
        d = fresh(RUN + "/palm-monitor/state.json", 5) or fresh(RUN + "/overdrive/state.json", 5)
        load = self.load()
        if not load:
            return {}
        n, title = round(100 * sum(load) / len(load)), str(d.get("title") or "")
        more = f"профиль {title}" if title else f"{len(load)} {many(len(load), 'поток', 'потока', 'потоков')}"
        return say(str(n), "% нагрузка", more, f"нагрузка {n} %" + (", " + more if title else ""), cores=load)

    def battery_workout(self):
        d = fresh(RUN + "/battery-workout/state.json", 60)
        for folder in sorted(glob.glob(SYS + "/class/power_supply/BAT*"))[:1]:
            share, status = report.one(folder + "/capacity").strip(), report.one(folder + "/status").strip()
            if not share.isdigit():
                break
            part = int(share) / 100
            more = PHASES.get(d.get("phase"), "выдержка") if d else dict(Charging="заряд", Discharging="работа от батареи").get(status, "питание от сети")
            if d.get("cycle"):
                more += f", цикл {d['cycle']}"
            mv = [v for v in d.get("cells") or [] if isinstance(v, (int, float)) and v]
            mean = sum(mv) / len(mv) if mv else 0
            cells = [min(1, max(0, part + (v - mean) / 900)) for v in mv] or [part] * 3  # the voltages tell which cell is ahead
            return say(share, "% заряд", more, f"{share} %, {more}", cells=cells, way=(status == "Charging") - (status == "Discharging"))
        return {}

    def arch_update(self):
        if not os.path.exists(UPDATES):
            return {}
        last = update()
        n = sum(bool(line.strip()) for line in report.one(UPDATES, 1 << 20).splitlines())
        line = f"{n} {many(n, 'пакет', 'пакета', 'пакетов')} к обновлению" if n else "все пакеты обновлены"
        return say(str(n), many(n, "обновление", "обновления", "обновлений"), f"последнее {day(last[0])[:5]}" if last else "", line, count=n, last=last)


def update():
    """(when, how it ended) of the last update of the system; None before the first one."""
    for path in sorted(glob.glob(JOURNALS + "/20*.json"), reverse=True):
        d = hub.read(path, {})
        try:
            when = datetime.datetime.fromisoformat(d.get("ended") or d.get("began") or "").timestamp()
        except (ValueError, TypeError):
            continue
        if d.get("started", True):
            return when, {0: "без ошибок", 1: "с предупреждениями", 2: "с ошибками"}.get(d.get("verdict"), "без итога")
    return None


# ── the last while, for the small charts ──
POINTS = 160


def column(path, i):
    """The last numbers in column i of a file to which a service adds lines."""
    try:
        with open(path, "rb") as f:
            start = max(0, os.path.getsize(path) - POINTS * 100)
            f.seek(start)
            rows = f.read().decode(errors="replace").split("\n")[start > 0 : -1]  # without a line that is being written
    except OSError:
        return []
    out = []
    for row in rows[-POINTS:]:
        with contextlib.suppress(ValueError, IndexError):
            out.append(float(row.split(",")[i]))
    return out


def charge():
    """How full the battery was during the last twelve hours, from 0 to 1, as UPower remembers it."""
    for folder in sorted(glob.glob(SYS + "/class/power_supply/BAT*"))[:1]:
        device = "/org/freedesktop/UPower/devices/battery_" + os.path.basename(folder)
        ask = "org.freedesktop.UPower", device, "org.freedesktop.UPower.Device", "GetHistory", "suu", "charge", "43200", str(POINTS)
        with contextlib.suppress(ValueError, KeyError, TypeError, IndexError):
            rows = json.loads(hub.run("busctl", "--json=short", "--timeout=2", "call", *ask, timeout=5).stdout)["data"][0]
            return [v / 100 for t, v, _ in sorted(rows) if v > 0]
    return []


def updates():
    """How many packages the last updates changed, as steps: the largest one is 1."""
    n = [len(hub.read(path, {}).get("changed") or []) for path in sorted(glob.glob(JOURNALS + "/20*.json"))[-20:]]
    n = [v for v in n if v]
    return [v / max(n) for v in n for _ in range(POINTS // len(n))]


class Watch:
    """Looks at the programs once a second beside the window, as long as there is somebody to show it to. now: what Live.look() says about
    each of them; past: how that number was before, as points from 0 to 1; services: see services()."""

    def __init__(self):
        self.now, self.past, self.services, self.end = {}, {}, {}, None

    def on(self, yes):
        if yes and not self.end:
            self.end = threading.Event()
            threading.Thread(target=self.run, args=(self.end,), daemon=True).start()
        elif not yes and self.end:
            self.end.set()
            self.end = None

    def run(self, end):
        live, n = Live(), 0
        loads = column(RUN + "/palm-monitor/samples.csv", 3) or column(RUN + "/overdrive/samples.csv", 3)
        end.wait(0.2)  # so that there is a load to speak of
        while not end.is_set():
            self.now = now = {p.name: live.look(p) for p in hub.PROGRAMS}
            loads = (loads + [sum(cores) / len(cores) for cores in [now["palm-monitor"].get("cores")] if cores])[-POINTS:]
            past = {"palm-monitor": loads}
            if n % 5 == 0:
                past["fan-pilot"] = [min(1, max(0, (v - 30) / 65)) for v in column(RUN + "/fan-pilot/history.csv", 1)]
            if n % 300 == 0:
                past |= {"battery-workout": charge(), "arch-update": updates()}
            self.past = self.past | past
            if n % 10 == 0:
                self.services = services()
            n += 1
            end.wait(1)


# ── the page of a program ──
def moment(t, now):
    return time.strftime("%H:%M" if day(t) == day(now) else "%d.%m, %H:%M", time.localtime(t))


def arrived(p, known, log):
    """When it was installed: the journal knows it, unless somebody did it without the hub; then the time of the last change has to do."""
    for e in log:
        if e["name"] == p.name and not e.get("code"):
            if e["what"] in ("remove", "purge"):
                break
            if e["what"] == "install" and not e.get("update"):
                return e["t"]
    return known.get("when", 0)


def about(p, kind, known, live, service, name, now, log=()):
    """The lines of its page: [(what, the words, "fine", "care", "wrong" or "")]. kind: as in hub.status(); known: from state.json; live
    and service: from Watch; name: of the laptop; log: hub.log()."""
    list_ = lambda *parts: ", ".join(filter(None, parts))
    out = []
    if live.get("line"):
        out.append(("Сейчас", live["line"], "care" if live.get("count") else "fine"))
    if service:
        how, t = service
        words = dict(runs=f"работает с {moment(t, now)}" if t else "работает", stopped="остановлена", failed="остановлена из-за ошибки")
        out.append(("Служба", words[how], dict(runs="fine", stopped="care", failed="wrong")[how]))
    if live.get("last"):
        t, how = live["last"]
        out.append(("Последнее обновление", list_(day(t), how), "" if how == "без ошибок" else "care"))
    support = "не поддерживается" if kind == "unfit" else {True: "полная поддержка", False: p.part}.get(known.get("full"))
    if support:
        out.append(("Этот ноутбук", support if kind == "unfit" else list_(name, support), "care" if kind == "unfit" else ""))
    date = f"от {day(known['date'])}" if known.get("date") else ""
    if kind == "new":
        n = known["news"]
        out.append(("Новая версия", list_(date, f"изменений: {n}" if n > 0 else "") or "доступна", "care"))
    elif kind == "closed":
        out.append(("Версия", "требуется вход в GitHub", "care"))
    elif p.here or date:
        out.append(("Версия", "не проверена" if kind == "unknown" else list_(date, p.here and "последняя"), ""))
    bytes_ = known.get("size") and size(known["size"])
    if p.here:
        t = arrived(p, known, log)
        out.append(("Установлена", list_(t and day(t), bytes_) or "без хаба", ""))
    elif kind == "absent":
        out += [("Размер", bytes_, "")] if bytes_ else []
        out.append(("Будет добавлено", "значок в трее" if p.own else "служба, значок в трее", ""))
    return out


# ── how far the work is ──
SHARES = dict(download=(0.0, 0.15), check=(0.15, 0.25), install=(0.25, 1.0), remove=(0.0, 1.0))


class Progress:
    """How far the work is, from 0 to 1: an estimate, made from how long the same took the last time. It stands still while a password
    is asked for, never goes back, and only the end is 1."""

    USUAL = dict(install=40, remove=4)  # seconds, before there has been a first time

    def __init__(self, names, removes, log):
        self.names, self.usual = names, self.USUAL["remove" if removes else "install"]
        done = [e for e in reversed(log) if not e.get("code") and e.get("secs") and (e["what"] in ("remove", "purge")) == removes]
        self.secs = {e["name"]: max(2, e["secs"]) for e in done}
        self.clock = self.began = self.seen = self.at = self.shown = 0
        self.stage = ""

    def __call__(self, events, now, asks=False, code=None):
        """events: what the command has said so far; asks: is it waiting for a password? code: its exit code, None as long as it runs."""
        dt, self.at = min(1.0, max(0.0, now - self.at)) if self.at else 0.0, now
        if code is not None:
            self.shown = 1.0 if code == 0 else self.shown
            return self.shown
        if len(events) != self.seen:
            self.seen, self.stage, self.began = len(events), events[-1]["stage"], self.clock
        if not asks:
            self.clock += dt
        over, part = sum(e["stage"] in ("done", "failed") for e in events), 0.0
        if self.stage in SHARES:
            lo, hi = SHARES[self.stage]
            x = (self.clock - self.began) / (self.secs.get(events[-1]["name"], self.usual) * (hi - lo))
            part = lo + (hi - lo) * (0.92 * x if x < 1 else 0.92 + 0.07 * (1 - 2 ** (1 - x)))
        aim = min(0.99, (over + part) / max(1, len(self.names)))
        self.shown = max(self.shown, min(aim, self.shown + 0.8 * dt))
        return self.shown


# ── the start ──
def start():
    """Looks through the laptop and gives [(what, result, kind)] one by one; the kinds are those of hub.status()."""
    for what, name in laptop():
        yield what, name, "fine"
    known = services()
    words = dict(runs=", служба работает", failed=", служба остановлена из-за ошибки", stopped=", служба остановлена")
    for p in hub.PROGRAMS:
        state = known.get(p.name, ("",))[0]
        if p.here:
            yield p.title, "установлена" + words.get(state, ""), "wrong" if state == "failed" else "fine"
        else:
            yield p.title, "не установлена", "absent"


if __name__ == "__main__":
    for row in start():
        print(*row, sep=" | ")
    live = Live()
    time.sleep(0.3)
    print(json.dumps({p.name: live.look(p) for p in hub.PROGRAMS}, ensure_ascii=False))
