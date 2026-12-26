"""A pretended laptop: for the pictures, the tests and the self-test of a new version."""

import os, sys, time
import hub, ui
from draw import Canvas

DAY = 86400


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
    def __init__(self, title, names, events, console):
        self.title, self.names, self.events, self.console = title, names, events, console

    def news(self):
        return self.events[-1] if self.events else {}

    code = property(lambda self: self.console.code)


class Model:
    checked, online, looking, size = 0, True, False, 15

    def __init__(self, now, here="arch-update battery-workout fan-pilot purple-palm-hub", new="fan-pilot", **more):
        self.conf = hub.USUAL | hub.PERMITS | dict(laptop=True, updates=True, asked=True)
        self.page = PAGE
        self.checked = now - 300
        self.job, self.did = None, []
        self.programs = {}
        for p in hub.ALL.values():
            k = dict(target="b" * 40, date=now - DAY, news=3 if p.name in new.split() else 0, trouble="")
            if p.name in here.split():
                k |= dict(commit="a" * 40, when=now - 6 * DAY)
            self.programs[p.name] = k | more.get(p.name.replace("-", "_"), {})
        self.here = here.split()
        self.log = [
            dict(t=now - 3600 * 5, what="install", name="fan-pilot", commit="b" * 40, code=0, secs=14, update=True),
            dict(t=now - DAY, what="install", name="palm-monitor", commit="", code=2, secs=3),
            dict(t=now - DAY * 2, what="remove", name="palm-monitor", code=0, secs=4),
            dict(t=now - DAY * 6, what="install", name="battery-workout", commit="a" * 40, code=0, secs=31),
            dict(t=now - DAY * 6, what="install", name="fan-pilot", commit="a" * 40, code=0, secs=27),
        ]

    def reload(self):
        pass

    def known(self, p):
        return self.programs[p.name]

    def status(self, p):
        return hub.status(p, dict(programs=self.programs))

    def output(self, e):
        return "\n".join(f"строка {i}" for i in range(60))

    def __getattr__(self, name):
        if name in ("look", "open", "login", "invite", "work", "finish", "set", "letters", "closed", "permit", "show_reports"):
            return lambda *a: self.did.append((name, *a))
        raise AttributeError(name)


def app(model):
    """The screens over that model."""
    a = ui.App.__new__(ui.App)
    a.rows = [Program(p, p.name in model.here) for p in ui.App.rows]
    ui.App.__init__(a, model)
    a.mouse, a.hover, a.front = (-1, -1), None, True
    return a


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


def scenes(now):
    """(name, what is on the screen): every screen in every state worth looking at."""
    fan = hub.ALL["fan-pilot"]
    yield "list", app(Model(now))
    yield "fresh", app(Model(now, here="purple-palm-hub", new=""))
    a = app(Model(now, palm_monitor=dict(fits=False, why="Поддерживаются только ноутбуки с процессором Intel."), new=""))
    a.at = 3
    yield "unfit", a
    a = app(Model(now, palm_monitor=dict(trouble="closed"), new="fan-pilot battery-workout purple-palm-hub"))
    a.at = 3
    yield "closed", a
    a = app(Model(now))
    a.key("up"), a.key("do remove")
    yield "remove", a
    for name, code, stage in ("work", None, "install"), ("done", 0, "done"), ("failed", 2, "failed"):
        m = Model(now)
        console = Screen(OUTPUT, code)
        console.began, console.ended, console.secret = now - 14, now if code is not None else 0, False
        events = [dict(name="fan-pilot", stage=s) for s in ("download", "check", "install")] + ([dict(name="fan-pilot", stage=stage)] if code is not None else [])
        m.job = Job("Обновление", [fan], events, console)
        yield name, app(m)
    m = Model(now)
    console = Screen(SIGN_IN)
    console.began = now - 9
    m.job = Job("Вход в GitHub", [], [dict(name="", stage="code", code="WDJB-MJHT")], console)
    yield "login", app(m)
    a = app(Model(now))
    a.key("s")
    yield "settings", a
    a = app(Model(now, new=""))
    a.m.conf["asked"] = False
    a.ask_reports()
    yield "question", a
    a = app(Model(now))
    a.key("s"), a.key("down"), a.show_reports()
    yield "reports", a
    a = app(Model(now))
    a.key("j")
    yield "journal", a
    a = app(Model(now))
    a.key("j"), a.key("enter")
    yield "output", a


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
    for key in "s", "esc", "j", "esc":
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
            assert any(ch != " " for row in c.ch for ch in row), name
            assert not any(ch.strip() for ch in c.ch[0][w - 12 :]), f"{name}: something lies under the buttons of the window"
            for x, y, n, high, key in c.hits:
                assert 0 <= x and x + n <= w and 0 <= y and y + high <= h, f"{name} {w}×{h}: {key} outside of the window"
