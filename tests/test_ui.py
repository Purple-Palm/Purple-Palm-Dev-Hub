"""The screens over a pretended laptop, and the console with a real terminal: python3 tests/test_ui.py"""

import os, random, socket, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + "/lib")
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["HOME"] = tempfile.mkdtemp(prefix="hub-ui-")
from PyQt6.QtDBus import QDBusConnection
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QApplication
import art, facts, hub, icon, report, sample, tray, ui, window
from console import Console
from pixels import *

qt = QApplication([])
NOW = 1.7e9
bad = 0


def ok(what, yes, more=""):
    global bad
    bad += not yes
    print(("PASS " if yes else "FAIL ") + what + ("" if yes else f"  {more}"))


def text(c):
    return "\n".join("".join(row) for row in c.ch)


def seen(a, w=135, h=38, at=9):
    """What the screens show at last, and what can be clicked."""
    c = Canvas(w, h)
    a.draw(c, NOW)
    a.draw(c, NOW + at)
    return text(c), [key for *_, key in c.hits]


def start():
    """The palm, and what is found on the laptop."""
    page, keys = seen(sample.started(NOW, 0.5), at=0.5)
    ok("the hub starts with the palm", "Любая клавиша" in page and "ИНИЦИАЛИЗАЦИЯ" not in page and keys == ["skip"], page)
    a = sample.started(NOW, 2.0)
    page = seen(a, at=2.0)[0]
    ok("then it looks for the programs", "HP Laptop 15-bw0xx" in page and "ИНИЦИАЛИЗАЦИЯ СИСТЕМЫ" in page and "● установлена" in page and "Обновление системы" not in page, page)
    a = sample.started(NOW, 3.0)
    page, keys = seen(a)
    ok("and after three seconds the tiles are there", not a.start and "tile 3" in keys and "Вентиляторы и температура" in page, page)
    a = sample.started(NOW, 0.5)
    a.key("wheelup")
    ok("the mouse may be moved meanwhile", a.start)
    a.key("enter")
    ok("any key ends it and does nothing else", not a.start and a.screen == "menu" and not a.m.did, (a.screen, a.m.did))

    rows = sample.LAPTOP[:3]
    m = sample.Model(NOW)
    m.away, m.scan = True, lambda: rows
    a, c = sample.app(m), Canvas(135, 38)
    for i in range(100):
        a.draw(c, NOW + i / 20)
    ok("nothing is claimed that has not been found", a.start and "HP Laptop" in text(c) and "Процессор, память" not in text(c) and "● установлена" not in text(c), text(c))
    rows += [("Arch Update", "", "fine"), None]
    for i in range(100, 160):
        a.draw(c, NOW + i / 20)
    ok("and it goes on as soon as there is an answer", not a.start and "tile 0" in [key for *_, key in c.hits])
    m = sample.Model(NOW)
    m.away, m.conf["motion"] = True, False
    ok("without motion there is no start", not sample.app(m).start)
    a = sample.started(NOW, 0.5)
    a.key("show fan-pilot")
    ok("a notification leads past it to its program", not a.start and a.screen == "page" and a.rows[a.at].name == "fan-pilot")


def screens():
    fresh = lambda name: dict(sample.scenes(NOW))[name]
    a = fresh("menu")
    ok("the program with something new is chosen", a.rows[a.at].name == "fan-pilot")
    page, keys = seen(a)
    ok("a tile shows what its program shows", all(s in page for s in ("Arch Update", "последнее 24.12", "% заряд", "1 700 об/мин", "○ не установлена", "▲ обновление")), page)
    ok("and offers to install one that is not there", "do install palm-monitor" in keys and "do install fan-pilot" not in keys, keys)
    places = []
    for k in "up", "right", "down", "down", "left", "left":
        a.key(k)
        places.append(a.at)
    ok("the arrows go from tile to tile", places == [0, 1, 3, 3, 2, 1], places)
    a.key("tile 2")
    ok("a click opens the page of a program", a.screen == "page" and a.rows[a.at].name == "fan-pilot")
    page, keys = seen(a)
    ok("with everything about it", all(s in page for s in ("57 °C, 1 700 об/мин", "работает с", "полная поддержка", "изменений: 3", "310 КБ", "Лопасти на экране", "Обновление")), page)
    ok("in a narrow window whether the laptop is supported", "Этот ноутбук" in seen(a, 84, 24)[0] and "полная поддержка" in seen(a, 84, 24)[0], seen(a, 84, 24)[0])
    a.key("web")
    a.key("enter")
    ok("Enter updates it", a.m.did == [("web", a.rows[2]), ("work", "Обновление", ["install", "fan-pilot"], [a.rows[2]])], a.m.did)
    a = fresh("page")
    a.key("right")
    a.key("enter")
    ok("the arrows choose what is done", a.m.did == [("open", a.rows[2])], a.m.did)
    a.key("down")
    ok("and the next program", a.at == 3 and a.button == 0 and "Установить" in seen(a)[0] and "Будет добавлено" in seen(a)[0], seen(a)[0])
    a.key("enter")
    ok("which is installed", a.m.did[-1][:3] == ("work", "Установка", ["install", "palm-monitor"]), a.m.did)

    a = sample.app(sample.Model(NOW, new="fan-pilot battery-workout"))
    a.key("space")
    ok("the space bar updates everything that has something new", a.m.did[0][:3] == ("work", "Обновление", ["update"]), a.m.did)
    a = sample.app(sample.Model(NOW, new=""))
    a.key("space")
    ok("or looks for something new", a.m.did == [("look",)], a.m.did)
    a.key("ы")
    ok("the letters work in the Russian layout", a.screen == "settings", a.screen)
    a.key("down")
    a.key("space")
    ok("a setting changes", a.m.did[-1] == ("set", "notify", False), a.m.did)
    a.key("pick 9 13")
    ok("the slider jumps to a click", a.m.did[-1] == ("letters", ui.SIZES[13]), a.m.did)
    a.key("less 9")
    ok("and goes back by one", a.m.did[-1] == ("letters", 14), a.m.did)
    a.key("esc")
    ok("Esc leads back", a.screen == "menu")
    a.key("backtab")
    a.key("tab")
    a.key("tab")
    ok("Tab goes round", a.screen == "journal", a.screen)

    a = fresh("trouble")
    page, keys = seen(a)
    ok("a service that has failed is told on its tile", "✗ ошибка службы" in page and "Служба завершилась с ошибкой." in page and "57" not in page, page)
    ok("and a new version of the hub in the corner", "show purple-palm-hub" in keys and "доступна новая версия хаба" in seen(a, 84, 24)[0], keys)
    a.key("show purple-palm-hub")
    a.key("enter")
    ok("where a click leads to its update", a.screen == "work" and a.m.did == [("work", "Обновление", ["install", "purple-palm-hub"], [a.me])], a.m.did)

    a = fresh("question")
    ok("at first there is a question about the reports", a.choice == 0 and "Не отправлять" in seen(a)[0] and "Показать содержимое отчётов" in seen(a, 84, 24)[0])
    a.key("esc")
    ok("Esc means no", a.m.did == [("permit", False)] and not a.ask, a.m.did)
    a = fresh("question")
    a.key("choice 1")
    ok("the second answer is yes", a.m.did == [("permit", True)], a.m.did)
    a = fresh("question")
    a.key("choice 2")
    ok("the third shows what is in them", a.m.did == [("show_reports",)] and a.screen == "reports" and "k10temp" in seen(a)[0], a.m.did)
    a.key("esc")
    ok("and then the question is still there", a.screen == "menu" and a.ask and a.ask[0] == "Отчёты разработчику", a.screen)
    a = fresh("settings")
    lines = [line[1] for _, lines in a.settings for line in lines]
    ok("every setting fits in the smallest window", not [s for s in lines if s not in seen(a, 84, 24)[0]] and "Обновления системы" in lines, seen(a, 84, 24)[0])
    a.key("flip 3")
    ok("a kind of report is switched there", a.m.did == [("set", "laptop", False)], a.m.did)
    a = sample.app(sample.Model(NOW, here="fan-pilot"))
    a.key("s")
    ok("those of Arch Update only if it is installed", "Обновления системы" not in seen(a)[0])
    a.key("flip 6")
    ok("a line shows the reports", a.m.did == [("show_reports",)] and a.screen == "reports", a.m.did)
    a.key("esc")
    ok("and leads back to the settings", a.screen == "settings" and not a.ask, a.screen)

    a = fresh("remove")
    ok("nothing is chosen in a hurry: the first answer is to cancel", a.choice == 0 and a.ask[2][0][1] is None)
    a.key("enter")
    ok("and changes nothing", a.ask is None and not a.m.did, a.m.did)
    a.key("do remove battery-workout")
    a.key("choice 2")
    ok("the last one removes the settings too", a.m.did[-1][1:] == ("Удаление", ["remove", "battery-workout", "--purge"], [a.rows[1]]), a.m.did)
    a = fresh("leave")
    ok("the hub asks before it goes", "Установленные программы продолжат работать" in seen(a)[0] and a.choice == 0)
    a.key("choice 2")
    names = [p.name for p in a.m.did[-1][3]]
    ok("and can take the programs with it", a.m.did[-1][2] == ["remove", "all"] and names == ["battery-workout", "fan-pilot", "arch-update", "purple-palm-hub"], a.m.did)

    a = fresh("unfit")
    page, keys = seen(a)
    ok("a program that does not fit says why and cannot be installed", "Поддерживаются только" in page and "do install palm-monitor" not in keys, page)
    a = fresh("closed")
    page, keys = seen(a, 84, 24)
    ok("a closed repository offers to sign in", all(f"do {what} palm-monitor" in keys for what in ("login", "open", "remove")) and "требуется вход в GitHub" in page, page)
    ok("the old name of a program is told", "прежняя версия, Overdrive" in page, page)
    a = fresh("login")
    page, keys = seen(a)
    ok("the code for GitHub is ready to be pasted", a.m.did == [("invite", "WDJB-MJHT")] and "ВХОД В GITHUB ─" in page and "Код скопирован" in page, (a.m.did, page))
    seen(a), a.key("enter")
    ok("Enter opens the page once more", a.m.did == [("invite", "WDJB-MJHT")] * 2 and "enter#hint" in keys, a.m.did)
    a = fresh("work")
    a.key("q")
    ok("while something is done the keys belong to it", a.m.job.console.typed == ["q"] and not a.quit)
    ok("it says how far it is", "Установка" in seen(a)[0] and " 6" in seen(a, 84, 24)[0] and "Не выключайте компьютер" in seen(a)[0], seen(a, 84, 24)[0])
    ok("the others are named one after the other", "ОБНОВЛЕНИЕ: FAN PILOT, 2 ИЗ 3" in seen(fresh("several"))[0])
    a = fresh("done")
    page = seen(a)[0]
    ok("the end is told in words", "Программа обновлена" in page and "Открыть" in page and "К программам" in page, page)
    a.key("enter")
    ok("afterwards Enter opens the program", a.m.did == [("open", a.rows[2].p), ("finish",)] and a.screen == "menu" and a.rows[a.at].name == "fan-pilot", a.m.did)
    a = fresh("done")
    a.key("esc")
    ok("and Esc leads back", a.m.did == [("finish",)] and a.screen == "menu", a.m.did)
    a = fresh("failed")
    page = seen(a)[0]
    a.key("enter")
    ok("what did not work can be repeated", "Не удалось загрузить программу" in page and a.m.did == [("finish",), ("work", "Обновление", ["install", "fan-pilot"], [a.rows[2].p])], (a.m.did, page))
    a = fresh("journal")
    a.key("down")
    a.key("enter")
    ok("the journal shows what came out", a.m.did == [] and a.screen == "output" and "строка 0" in seen(a)[0])
    a.key("end")
    ok("up to its end", "строка 59" in seen(a, 84, 24)[0], seen(a, 84, 24)[0])


def drawings():
    """The pictures of the programs at any size, with any numbers."""
    r, wrong = random.Random(2), []
    for n in range(14, 65, 2):
        for name, live in (
            ("arch-update", {}), ("battery-workout", dict(cells=[r.random() for _ in range(r.randint(1, 6))])), ("purple-palm-hub", {}),
            ("palm-monitor", dict(cores=[r.random() for _ in range(r.choice((1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 128)))])),
            ("fan-pilot", dict(rpm=r.randint(0, 9000), top=r.choice((3000, 5700)))),
        ):  # fmt: skip
            m = art.picture(name, n, live, 1.5, r.random())
            if len(m) != n or {len(row) for row in m} != {n} or not any(any(row) for row in m):
                wrong.append((name, n, live))
    ok("every picture fills its square", not wrong, wrong[:3])
    points = lambda n: ["".join(".#"[p is not None] for p in row) for row in art.scene(n, n, 0)]
    ok("a small palm is the one of the icon", points(22) == list(art.icon.PALM) and points(14) == art.LITTLE, points(14))
    loud = lambda m: max(max(p) - min(p) for row in m for p in row if p)
    ok("and is grey while its program is not there", loud(ui.pale("fan-pilot", 26)) < 60 < 200 < loud(art.picture("fan-pilot", 26)), loud(ui.pale("fan-pilot", 26)))


def parts():
    """The parts out of pixels, which all programs share."""
    red, blue = (255, 0, 0), (0, 0, 255)
    c = Canvas(84, 24)
    c.pixels(2, 2, [[red], [None]])
    c.pixels(2, 2, [[None], [blue]])
    c.pixels(3, 2, [[blue]], half=1)
    c.pixels(3, 2, [[red]])
    ok("what is transparent keeps the other half of a cell", [(c.ch[2][x], c.fg[2][x], c.bg[2][x]) for x in (2, 3)] == [("▀", red, blue)] * 2, c.fg[2][2:4])
    ok("the letters of every code from GitHub are there", all(len({len(r) for r in SIGNS[ch].split()}) == 1 and len(SIGNS[ch].split()) == 8 for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789:- "))
    whole, half = Canvas(84, 24), Canvas(84, 24)
    end = letters(whole, 1, 1, "WDJB-MJHT"), letters(half, 1, 1, "WDJB-MJHT", k=0.5)
    n = [sum(ch != " " or bg is not BG for r, b in zip(c.ch, c.bg) for ch, bg in zip(r, b)) for c in (whole, half)]
    ok("they come together out of pixels", end == (2 + wide("WDJB-MJHT"),) * 2 and 0.2 * n[0] < n[1] < 0.95 * n[0], (end, n))
    m = [[red if x % 5 else None for x in range(20)] for _ in range(20)]
    count = lambda k: sum(p == red for r in assemble(m, k) for p in r)
    ok("so do pictures", assemble(m, 1) is m and count(0) == 0 and count(0.2) < count(0.7) < count(1) == 320, (count(0), count(0.2), count(0.7)))
    for values in [], [0.5], [None] * 5, [0.1, None, 0.9, None, None, 0.3], [1.0] * 140 + [i / 60 for i in range(60)]:
        dots(c, 1, 5, 30, 3, values, ARCH)
    ok("a chart draws its last points", c.ch[5][30] != " " and c.ch[5][1] == " " != c.ch[7][1], text(c))


def monkey(rounds=4000):
    """Any key and any click in any order, in windows of any size: nothing may break."""
    r = random.Random(5)
    keys = "up down left right enter space esc s j q ы о й home end pgup pgdn wheelup wheeldown drag drop ctrl-c f5 back tab backtab x".split()
    keys += ["show fan-pilot", "show purple-palm-hub"]
    n = 0
    while n < rounds:
        for name, a in sample.scenes(NOW):
            for _ in range(30):
                c = Canvas(r.randint(84, 200), r.randint(24, 60))
                a.draw(c, NOW + n)
                key = r.choice(c.hits)[4] if c.hits and r.random() < 0.6 else r.choice(keys)
                try:
                    a.key(key)
                    a.hover = r.choice(c.hits)[4] if c.hits else None
                    a.draw(c, NOW + n)
                except Exception as e:
                    return ok("any key at any time", False, f"{name}, {key}: {e!r}")
                n += 1
    ok("any key at any time", True)


def wait(until, seconds=6):
    end = time.time() + seconds
    while time.time() < end and not until():
        qt.processEvents()
        time.sleep(0.01)
    return until()


def console():
    script = """printf '\\e[31mred\\e[0m\\n'; read -rsp 'password: ' p; echo; read -rp 'sure? ' a; echo "$p/$a"; tput cols; exit 5"""
    done = []
    k = Console(["bash", "-c", script], 60, 12)
    k.done = lambda: done.append(1)
    ok("it notices that a password is wanted", wait(lambda: "password" in k.text() and k.secret))
    for ch in "geheim":
        k.key(ch)
    k.key("enter")
    ok("and when it is over", wait(lambda: "sure" in k.text() and not k.secret))
    c = Canvas(60, 12)
    k.draw(c, 0, 0)
    ok("colours arrive", "red" in text(c) and c.fg[0][0] == (255, 92, 122), c.fg[0][0])
    k.size(50, 12)
    k.paste("ja\n")
    ok("the end is reported", wait(lambda: done) and k.code == 5, k.code)
    ok("what was typed arrives, the password is not shown", "geheim/ja" in k.text() and k.text().count("geheim") == 1, k.text())
    ok("so does a new size", "\n50" in k.text(), k.text())
    k = Console(["bash", "-c", "echo one; tput smcup; tput cup 5 0; echo page; read -rs; tput rmcup; echo two"], 60, 12)
    ok("a program can take the whole terminal", wait(lambda: "page" in k.text()) and k.full and "one" not in k.text(), k.text())
    k.key("enter")
    ok("and gives it back", wait(lambda: k.code is not None) and not k.full and k.text() == "one\ntwo\n", k.text())
    k = Console(["printf", r"one\n\e7two\e8\e[Kthree\e8\e[Kfour"], 60, 12)
    ok("the kept place of the cursor can be used twice", wait(lambda: k.code is not None) and k.text() == "one\nfour\n", k.text())
    k = Console(["sleep", "50"], 60, 12)
    wait(lambda: False, 0.3)
    k.stop()
    ok("Ctrl+C ends it", wait(lambda: k.code is not None) and k.code == -2, k.code)


def sign():
    """The icon in the tray, what it says and its menu."""
    palm = icon.cells("unknown")
    signs = {(what, n): {k: v for k, v in icon.cells(what, n).items() if k not in palm} for what, n in (("fresh", 0), ("trouble", 0), *(("updates", n) for n in range(1, 40)))}
    ok("a sign stands beside the palm", all(signs.values()) and all(palm.keys() <= icon.cells(*a).keys() for a in signs) and signs["updates", 9] == signs["updates", 39] != signs["updates", 8])
    ok("and within the icon", all(0 <= x < 22 and 0 <= y < 22 for a in signs for x, y in icon.cells(*a)))
    full = lambda part: sum(v[3] == 255 for v in icon.cells("running", 0, part).values())
    ok("the palm fills while something is done", 0 == full(0) < full(0.3) < full(0.6) < full(1) == len(palm), (full(0), full(0.3), full(0.6), full(1)))
    with open(ROOT + "/share/purplepalmhub.svg") as f:
        ok("the icon for menus is the same palm", f.read() == icon.svg())

    m, asked = tray.Model(), []
    m.command = lambda what, then: asked.append((what, then))
    entry = lambda: next(a for a in m.desk.menu.actions() if a.text() == "Проверить обновления")
    ok("before the first look the palm is grey", m.drawn[0] == "unknown" and "не проверялись" in m.desk.icon.toolTip(), m.desk.icon.toolTip())
    m.look()
    hub.learn("fan-pilot", target="new")
    hub.write(hub.STATE + "/state.json", hub.state() | dict(checked=int(time.time()), online=True))
    m.reload()  # the command writes down what it found before it ends
    asked[0][1](0, "")
    ok("after a look for updates another one can be asked for", entry().isEnabled() and not m.looking and m.drawn[0] == "fresh", m.drawn)
    entry().trigger()
    ok("and the window shows it", [what for what, _ in asked] == ["look", "look"] and m.desk.window.isVisible(), asked)
    ok("which begins with the palm", m.desk.window.app.start)
    rows = m.scan()
    ok("and with what there is on this computer", wait(lambda: rows and rows[-1] is None) and [r[0] for r in rows[-5:-1]] == [p.title for p in hub.PROGRAMS], rows)
    m.desk.window.close()
    ok("another window soon after it does not", wait(lambda: not m.desk.window) and not m.away and not m.make().start)
    m.work("Установка", ["list"], hub.PROGRAMS[:1])
    ok("the icon shows that something is done", m.drawn[0] == "running" and m.desk.icon.toolTip().endswith("Установка: 0 %"), (m.drawn, m.desk.icon.toolTip()))
    wait(lambda: m.job.code is not None)
    ok("and when it is over", m.drawn[0] == "fresh" and not m.beat.isActive(), m.drawn)
    m.finish()
    m.work("Установка", ["install", "nothing"], hub.PROGRAMS[:1])
    wait(lambda: m.job.code is not None)
    ok("or did not work out", m.job.code and m.drawn[0] == "trouble", (m.job.code, m.drawn))
    m.finish()
    ok("until that has been read", m.drawn[0] == "fresh", m.drawn)


def reports():
    """What becomes of an answer, with the settings of a real file."""
    m, asked = tray.Model(), []
    m.command = lambda what, then: asked.append(what)
    m.tick()
    ok("nothing is reported before there is an answer", not [a for a in asked if a.startswith("report")] and not m.conf["asked"], asked)
    m.permit(False)
    ok("nor after a no", not [a for a in asked if a.startswith("report")] and m.conf["asked"] and hub.settings()["laptop"] is False, asked)
    m.set("errors", True)
    ok("one kind can be allowed later", asked[-1] == "report --send" and [k for k in hub.PERMITS if m.conf[k]] == ["errors"], (asked, m.conf))
    m.permit(True)
    ok("a yes is for every kind", all(hub.settings()[k] is True for k in hub.PERMITS) and asked[-1] == "report --send", hub.settings())
    m.reported = 0
    n = len(asked)
    m.tick()
    m.tick()
    ok("then it is done once an hour", asked[n:].count("report --send") == 1, asked[n:])
    for name, sent in ("nothing has to be sent after an installation", 0), ("but the tables it has read are sent at once", 1):
        n = len(asked)
        if sent:
            hub.write(report.OUTBOX + "/1-laptop-purple-palm-hub.json", {})
        m.work("Установка", ["list"], [])
        ended = wait(lambda: m.job.code is not None)
        ok(name, ended and m.job.code == 0 and asked[n:].count("report --send") == sent, (m.job.code, asked[n:]))
        m.finish()
    m.left = time.time()
    a = ui.App(m)
    report.allow("daily", False)  # in a terminal
    a.key("s")
    ok("the settings are read when their screen is opened", a.screen == "settings" and not m.conf["daily"] and m.conf["errors"], m.conf)


class Painter:
    """A program that paints one picture itself."""

    fps, quit, what, fast = 5, False, 1, 0

    def __init__(self):
        self.times = 0

    def draw(self, c, now):
        c.clear()
        c.paint(2, 4, 10, 5, self.red, self.what, self.fast)
        c.put(3, 5, "█", (0, 255, 0))
        c.fill(8, 4, 2, 5, (0, 0, 255))

    def red(self, q, w, h, now):
        self.times += 1
        q.fillRect(0, 0, w, h, QColor(255, 0, 0))


def pictures():
    """A smooth picture lies between the background and the letters, and is painted only when it has to be."""
    c, p = Canvas(84, 24), Painter()
    colour = lambda im, x, y, b: im.pixelColor(int((x + 0.5) * b.w), int((y + 0.5) * b.h)).getRgb()[:3]
    see = lambda: [colour(window.picture(c, 1, 0).toImage(), x, 5, window.Brush(window.LETTERS)) for x in (1, 2, 3, 8, 12)]
    p.draw(c, NOW)
    red, blue = (255, 0, 0), (0, 0, 255)
    ok("a picture lies under the letters and the plates", see() == [BG, red, (0, 255, 0), blue, BG], see())
    kept = c.snap()
    c.dim(0.5)
    half = see()[1]
    ok("it gets darker with the rest", 125 < half[0] < 140, half)
    c.clear()
    ok("and goes with it", see()[1] == BG)
    c.restore(kept)
    ok("and comes back", see()[1] == red)

    p = Painter()
    w = window.Window(tray.Model().desk, p)
    w.timer.timeout.disconnect()  # the frames come from here
    w.show()
    wait(lambda: w.windowHandle().isExposed())
    w.frame()
    n = p.times
    w.frame()
    ok("the same picture is not painted again", p.times == n > 0, (n, p.times))
    p.what = 2
    w.frame()
    ok("a changed one is", p.times == n + 1, (n, p.times))
    p.fast = 50
    w.app.front = True
    w.frame()
    ok("one that moves goes on without a frame", wait(lambda: p.times > n + 8), (n, p.times))
    w.hide()
    n = p.times
    ok("and stands still when nobody sees it", not wait(lambda: p.times > n, 0.3), (n, p.times))


class Tray(window.Desk):
    """A desktop with a tray."""

    tray = True


def around():
    """The window on screens of any scale, closed while something is done in it, and where there is no desktop at all."""
    p = Painter()
    d = Tray("test", "Test", "org.cactus.Test", lambda: p, "", "true")
    d.show()
    w, small = d.window, []
    for k in 1, 1.1, 1.25, 1.5, 1.75, 2, 2.5:
        for size in 10, 15, 21, 30:
            w.devicePixelRatioF = lambda: k
            w.letters(size)
            w.resize(w.minimumSize())
            w.fit()
            if (w.canvas.w, w.canvas.h) != window.SMALLEST:
                small.append((k, size, w.canvas.w, w.canvas.h))
    ok("the smallest window has 84×24 cells on every screen", not small, small)

    del w.devicePixelRatioF
    w.letters(15)
    w.width, w.height = (lambda: 683), (lambda: 740)
    w.fit()
    ok("in a tile half a screen wide the letters get smaller", w.canvas.w >= 84 and w.brush.w == 7 and w.size_ == 15, (w.canvas.w, w.brush.w))
    del w.width, w.height

    p.closing = lambda: True
    w.close()
    ok("while something is done it only hides", d.window is w and not w.isVisible())
    p.closing = lambda: False
    p.quit = True
    d.wake()
    ok("a hidden window goes when the program ends", wait(lambda: d.window is None))
    bus, window.bus = window.bus, QDBusConnection("nowhere")
    ok("without a session bus the window still opens", d.first())
    window.bus = bus

    old = {k: os.environ.pop(k, None) for k in ("QT_QPA_PLATFORM", "WAYLAND_DISPLAY", "DISPLAY", "XDG_RUNTIME_DIR")}
    nothing = window.screen()
    os.environ |= dict(DISPLAY=":7707", WAYLAND_DISPLAY="wayland-7", XDG_RUNTIME_DIR=os.environ["HOME"])
    ok("no screen, or only the name of one", not nothing and not window.screen())
    s = socket.socket(socket.AF_UNIX)
    s.bind(os.environ["HOME"] + "/wayland-7")
    s.listen()
    ok("a screen", window.screen())
    for k, v in old.items():
        os.environ.pop(k, None)
        os.environ |= {k: v} if v else {}


if __name__ == "__main__":
    parts()
    start()
    screens()
    drawings()
    monkey()
    console()
    sign()
    reports()
    pictures()
    around()
    print("не прошло: " + str(bad) if bad else "всё прошло")
    sys.stdout.flush()
    os._exit(bool(bad))
