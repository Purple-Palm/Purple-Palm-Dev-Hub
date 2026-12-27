"""A pretended laptop: for the pictures, the tests and the self-test of a new version."""

import math, os, sys, time
import facts, hub, ui
from draw import Canvas

DAY = 86400
LAPTOP = [
    ("Система", "Arch Linux, ядро 7.3.11", "fine"), ("Рабочий стол", "KDE Plasma, Wayland", "fine"),
    ("Ноутбук", "HP Laptop 15-bw0xx", "fine"), ("Процессор, память", "AMD A12-9720P, 4 ядра, 7,7 ГБ", "fine"),
]  # fmt: skip


class Program:
    """A program of the list, with an answer of our own to the question whether it is installed."""

    def __init__(self, p, here):
        self.p, self.here = p, p.name if here else ""

    def __getattr__(self, name):
        return getattr(self.p, name)


class Screen:
    """What a console draws, without a terminal."""

    code, secret, back, full, began, ended = None, False, 0, False, 0, 0
    w = h = 0

    def __init__(self, lines, code=None):
        self.lines, self.code, self.typed = lines, code, []

    def size(self, w, h):
        self.w, self.h = w, h

    def draw(self, c, x, y, bg):
        for i, s in enumerate(self.lines[-self.h :]):
            c.put(x, y + i, s[: self.w])

    def key(self, k):
        self.typed.append(k)

    def scroll(self, n):
        self.back = max(0, self.back + n)

    def stop(self):
        self.typed.append("stop")

    paste = key


class Job:
    def __init__(self, title, names, events, console, part=0.0):
        self.title, self.names, self.events, self.console = title, names, events, console
        self.args = ["install", *(p.name for p in names)]
        self.progress = facts.Progress([p.name for p in names], title == ui.REMOVAL, [])
        self.progress.shown = part

    def news(self):
        return self.events[-1] if self.events else {}

    code = property(lambda self: self.console.code)


class Watch:
    """What the programs would show right now."""

    def __init__(self, now):
        wave = lambda a, b: [0.45 + 0.24 * math.sin(i * 0.05 + a) + 0.14 * math.sin(i * 0.13 + b) + 0.05 * math.sin(i * 0.4) for i in range(facts.POINTS)]
        self.now = {
            "arch-update": facts.say("12", "обновлений", "последнее 24.12", "12 пакетов к обновлению", count=12, last=(now - 2 * DAY, "без ошибок")),
            "battery-workout": facts.say("82", "% заряд", "разряд, цикл 14", "82 %, разряд, цикл 14", cells=[0.80, 0.90, 0.76], way=-1),
            "fan-pilot": facts.say("57", "°C", "1 700 об/мин", "57 °C, 1 700 об/мин", rpm=1700, top=5700),
            "palm-monitor": facts.say("34", "% нагрузка", "профиль «Тихий»", "нагрузка 34 %, профиль «Тихий»", cores=[0.92, 0.41, 0.57, 0.24]),
        }
        steps = [0.1, 0.4, 0.55, 0.8, 0.25, 0.5, 0.75]
        self.past = {
            "arch-update": [v for v in steps for _ in range(22)], "battery-workout": wave(1, 5), "fan-pilot": wave(3, 0), "palm-monitor": wave(5, 2),
        }  # fmt: skip
        self.services = {name: ("runs", now - 3 * 3600) for name in ("battery-workout", "fan-pilot", "palm-monitor")}

    def on(self, yes):
        pass


class Model:
    checked, online, looking, size, away = 0, True, False, 15, False

    def __init__(self, now, here="arch-update battery-workout fan-pilot purple-palm-hub", new="fan-pilot", **more):
        self.conf = hub.USUAL | hub.PERMITS | dict(laptop=True, updates=True, asked=True)
        self.page = PAGE
        self.checked = now - 300
        self.job, self.did = None, []
        self.programs = {}
        for p in hub.ALL.values():
            k = dict(target="b" * 40, date=now - DAY, news=3 if p.name in new.split() else 0, trouble="", full=True, size=310_000)
            k["changes"] = NEWS if p.name == "fan-pilot" else []
            if p.name in here.split():
                k |= dict(commit="a" * 40, when=now - 6 * DAY)
            self.programs[p.name] = k | more.get(p.name.replace("-", "_"), {})
        self.here = here.split()
        self.watch = Watch(now)
        for name in {*self.watch.now} - {*self.here}:
            self.watch.now[name] = {}
            self.watch.services.pop(name, None)
        self.log = [
            dict(t=now - 3600 * 5, what="install", name="fan-pilot", commit="b" * 40, code=0, secs=14, update=True),
            dict(t=now - DAY, what="install", name="palm-monitor", commit="", code=2, secs=3),
            dict(t=now - DAY * 2, what="remove", name="palm-monitor", code=0, secs=4),
            dict(t=now - DAY * 6, what="install", name="battery-workout", commit="a" * 40, code=0, secs=31),
            dict(t=now - DAY * 6, what="install", name="fan-pilot", commit="a" * 40, code=0, secs=27),
        ]

    def reload(self):
        pass

    def scan(self):
        return [*LAPTOP, *((p.title, "", "fine") for p in hub.PROGRAMS), None]

    def known(self, p):
        return self.programs[p.name]

    def status(self, p):
        return hub.status(p, dict(programs=self.programs))

    def output(self, e):
        return "\n".join(f"строка {i}" for i in range(60))

    def __getattr__(self, name):
        if name in ("look", "open", "login", "invite", "work", "finish", "set", "letters", "closed", "permit", "show_reports", "web"):
            return lambda *a: self.did.append((name, *a))
        raise AttributeError(name)


def app(model, *keys):
    """The screens over that model, after these keys."""
    a = ui.App.__new__(ui.App)
    a.rows, a.me = [Program(p, p.name in model.here) for p in hub.PROGRAMS], Program(hub.HUB, hub.HUB.name in model.here)
    a.mouse, a.hover, a.front = (-1, -1), None, True
    ui.App.__init__(a, model)
    for k in keys:
        a.key(k)
    return a


NEWS = ["Лопасти на экране как у настоящей модели", "До 10 вентиляторов одновременно", "Температура и скорость за трое суток"]
PAGE = """ID ноутбука: 3f9a0c21

ДАННЫЕ НОУТБУКА
Отправляются один раз и повторно после обновления BIOS.

vendor: HP
model: HP Laptop 15-bw0xx
bios: F.52
sensors:
  hwmon2:
    name: k10temp
    temp1_input: 51500

ОШИБКИ ПРОГРАММ
За последние сутки ошибок не было."""
OUTPUT = """Загрузка: Fan Pilot
Проверка: Fan Pilot
Установка: Fan Pilot
[sudo] пароль для user:
разрешение зависимостей...
Пакеты (2): acpi_call-1.2.2-339  ttf-hack-3.003-7
:: Приступить к установке? [Y/n] Y
(1/2) установка acpi_call                       [######################] 100%
(2/2) установка ttf-hack                        [######################] 100%
Служба fan-pilot запущена.""".splitlines()


SIGN_IN = """Код для входа: WDJB-MJHT

1. Откройте страницу https://github.com/login/device
2. Войдите в свою учётную запись GitHub.
3. Введите код и подтвердите доступ.

Ожидание подтверждения.""".splitlines()


def started(now, seconds, w=135, h=38, **more):
    """The hub so many seconds after its start."""
    m = Model(now, **more)
    m.away = True
    a, c = app(m), Canvas(w, h)
    for i in range(int(seconds * 20) + 1):
        a.draw(c, now + i / 20)
    return a


def scenes(now):
    """(name, what is on the screen): every screen in every state worth looking at."""
    fan = hub.ALL["fan-pilot"]
    everything = " ".join(hub.ALL)
    for name, seconds in ("palm", 0.75), ("scan", 1.9), ("found", 2.45):
        yield name, started(now - seconds, seconds)
    yield "menu", app(Model(now))
    yield "all", app(Model(now, here=everything, new=""), "down")
    yield "fresh", app(Model(now, here="purple-palm-hub", new=""))
    a = app(Model(now, new="purple-palm-hub", palm_monitor=dict(fits=False, why="Поддерживаются только ноутбуки с процессором Intel.")), "tile 3", "esc")
    a.m.watch.services["fan-pilot"] = "failed", 0
    a.m.watch.now["fan-pilot"] = {}
    yield "trouble", a
    yield "page", app(Model(now), "enter")
    yield "absent", app(Model(now), "tile 3")
    yield "unfit", app(Model(now, palm_monitor=dict(fits=False, why="Поддерживаются только ноутбуки с процессором Intel."), new=""), "tile 3")
    a = app(Model(now, here=everything, new="", palm_monitor=dict(trouble="closed")), "tile 3")
    a.rows[3].here = "overdrive"
    yield "closed", a
    yield "remove", app(Model(now), "tile 1", "do remove battery-workout")
    for name, code, stage in ("work", None, "install"), ("done", 0, "done"), ("failed", 2, "failed"):
        m = Model(now)
        console = Screen(OUTPUT, code)
        console.began, console.ended, console.secret = now - 14, now if code is not None else 0, False
        events = [dict(name="fan-pilot", stage=s) for s in ("download", "check", "install")] + ([dict(name="fan-pilot", stage=stage)] if code is not None else [])
        m.job = Job("Обновление", [fan], events, console, 0.62)
        yield name, app(m)
    m = Model(now, here=everything)
    console = Screen(OUTPUT)
    console.began, console.secret = now - 31, True
    three = [hub.ALL[n] for n in ("arch-update", "fan-pilot", "palm-monitor")]
    m.job = Job("Обновление", three, [dict(name="arch-update", stage=s) for s in ("download", "check", "install", "done")] + [dict(name="fan-pilot", stage="install")], console)
    yield "several", app(m)
    m = Model(now)
    console = Screen(["Удаление: Fan Pilot", "Служба fan-pilot остановлена."])
    console.began = now - 2
    m.job = Job("Удаление", [fan], [dict(name="fan-pilot", stage="remove")], console, 0.5)
    yield "removal", app(m)
    m = Model(now)
    console = Screen(SIGN_IN)
    console.began = now - 9
    m.job = Job("Вход в GitHub", [], [dict(name="", stage="code", code="WDJB-MJHT")], console)
    yield "login", app(m)
    yield "settings", app(Model(now), "s")
    yield "leave", app(Model(now), "s", "end", "enter")
    m = Model(now, new="")
    m.conf["asked"] = False
    yield "question", app(m)
    yield "reports", app(Model(now), "s", "flip 7")
    yield "journal", app(Model(now), "j")
    m = Model(now)
    m.log = []
    yield "nothing", app(m, "j")
    yield "output", app(Model(now), "j", "enter")


def test():
    """The self-test: a new version that fails here is not installed. Returns 0 if nothing went wrong."""
    screens()
    window()
    print("подходит")
    return 0


def window():
    """The real window with what is known about this laptop, painted without a screen, and a command in the console."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PyQt6.QtWidgets import QApplication
    import laptop, tray, window  # noqa: F401
    from console import Console

    global q, m, w, k  # Python must not take them apart: Qt minds the order
    known = hub.settings() | dict(asked=True)
    hub.settings = lambda **new: known  # nothing is written: whether reports may be sent is for the user to answer, not for the keys below
    q = QApplication([])
    m = tray.Model()
    w = m.desk.window = window.Window(m.desk, ui.App(m))
    w.resize(1000, 600)
    for key in "skip", "enter", "esc", "s", "j", "tab":
        w.app.key(key)
        assert not w.grab().isNull()
    k, end = Console([sys.executable, tray.TOOL, "help"], 100, 30), time.time() + 20
    while k.code is None and time.time() < end:
        q.processEvents()
        time.sleep(0.01)
    assert k.code == 0 and "purple-palm-hub" in k.text(), "the console does not work: " + k.text()


def screens():
    """Everything at every size a window can have."""
    now = 1.7e9
    for w, h in (84, 24), (100, 30), (135, 38), (200, 60):
        for name, a in scenes(now):
            c = Canvas(w, h)
            a.draw(c, now)
            a.draw(c, now + 0.9)
            assert any(ch != " " for row in c.ch for ch in row), name
            assert not any(ch.strip() for ch in c.ch[0][w - 12 :]), f"{name}: something lies under the buttons of the window"
            for x, y, n, high, key in c.hits:
                assert 0 <= x and x + n <= w and 0 <= y and y + high <= h, f"{name} {w}×{h}: {key} outside of the window"
