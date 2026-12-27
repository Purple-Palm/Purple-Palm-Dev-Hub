"""The screens over a pretended laptop, and the console with a real terminal: python3 tests/test_ui.py"""

import os, random, socket, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + "/lib")
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["HOME"] = tempfile.mkdtemp(prefix="hub-ui-")
from PyQt6.QtDBus import QDBusConnection
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QApplication
import hub, report, sample, tray, ui, window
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


def seen(a, w=135, h=38):
    c = Canvas(w, h)
    a.draw(c, NOW)
    return text(c), [key for *_, key in c.hits]


def screens():
    scene = dict(sample.scenes(NOW))
    a = scene["list"]
    ok("the program with something new is chosen", a.rows[a.at].name == "fan-pilot")
    a.key("enter")
    ok("Enter updates it", a.m.did == [("work", "Обновление", ["install", "fan-pilot"], [a.rows[a.at]])], a.m.did)

    a = sample.app(sample.Model(NOW, new="fan-pilot battery-workout"))
    a.key("space")
    ok("the space bar updates everything that has something new", a.m.did[0][:3] == ("work", "Обновление", ["update"]), a.m.did)
    a = sample.app(sample.Model(NOW, new=""))
    a.key("space")
    ok("or looks for something new", a.m.did == [("look",)], a.m.did)

    a.key("row 3")
    ok("a click chooses a program that is not installed", "do install" in seen(a)[1] and "do remove" not in seen(a)[1])
    a.key("row 0")
    a.key("ы")
    ok("the letters work in the Russian layout", a.screen == "settings", a.screen)
    a.key("down")
    a.key("space")
    ok("a setting changes", a.m.did[-1] == ("set", "notify", False), a.m.did)
    a.key("pick 4 13")
    ok("the slider jumps to a click", a.m.did[-1] == ("letters", ui.SIZES[13]), a.m.did)
    a.key("less 4")
    ok("and goes back by one", a.m.did[-1] == ("letters", 14), a.m.did)
    a.key("esc")
    ok("Esc leads back", a.screen == "list")

    fresh = lambda name: dict(sample.scenes(NOW))[name]
    a = scene["question"]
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
    ok("and then the question is still there", a.screen == "list" and a.ask and a.ask[0] == "Отчёты разработчику", a.screen)
    a = scene["settings"]
    lines = [line[1] for _, lines in a.settings for line in lines]
    ok("every setting fits in the smallest window", not [s for s in lines if s not in seen(a, 84, 24)[0]] and "Обновления системы" in lines, seen(a, 84, 24)[0])
    a.key("flip 5")
    ok("a kind of report is switched there", a.m.did == [("set", "laptop", False)], a.m.did)
    a = sample.app(sample.Model(NOW, here="fan-pilot"))
    a.key("s")
    ok("those of Arch Update only if it is installed", "Обновления системы" not in seen(a)[0])
    a.key("up")
    a.key("enter")
    ok("the last line shows the reports", a.m.did == [("show_reports",)] and a.screen == "reports", a.m.did)
    a.key("esc")
    ok("and leads back to the settings", a.screen == "settings" and not a.ask, a.screen)

    a = scene["remove"]
    ok("nothing is chosen in a hurry: the first answer is to cancel", a.choice == 0 and a.ask[2][0][1] is None)
    a.key("enter")
    ok("and changes nothing", a.ask is None and not a.m.did, a.m.did)
    a.key("do remove")
    a.key("choice 2")
    ok("the last one removes the settings too", a.m.did[-1][2] == ["remove", a.rows[a.at].name, "--purge"], a.m.did)

    a = scene["unfit"]
    ok("a program that does not fit says why and cannot be installed", "Поддерживаются только" in seen(a)[0] and "do install" not in seen(a)[1])
    a = scene["closed"]
    ok("a closed repository offers to sign in", "do login" in seen(a)[1])
    a = sample.app(sample.Model(NOW, here="palm-monitor", new="", palm_monitor=dict(trouble="closed")))
    a.key("row 3")
    a.rows[a.at].here = "overdrive"
    page, keys = seen(a, 84, 24)
    ok("also for an installed program, whose old name is told", "do login" in keys and "do open" in keys and "do remove" in keys and "Overdrive" in page, page)
    a = scene["login"]
    page, keys = seen(a)
    ok("the code for GitHub is ready to be pasted", a.m.did == [("invite", "WDJB-MJHT")] and "ВХОД В GITHUB ─" in page and "Код скопирован" in page, (a.m.did, page))
    seen(a), a.key("enter")
    ok("Enter opens the page once more", a.m.did == [("invite", "WDJB-MJHT")] * 2 and "enter#hint" in keys, a.m.did)
    a = scene["work"]
    a.key("q")
    ok("while something is done the keys belong to it", a.m.job.console.typed == ["q"] and not a.quit)
    a = scene["done"]
    a.key("enter")
    ok("afterwards Enter leads back to the program", a.m.did == [("finish",)] and a.screen == "list" and a.rows[a.at].name == "fan-pilot", a.m.did)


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
    for values in [], [0.5], [1.0] * 140 + [i / 60 for i in range(60)]:
        dots(c, 1, 5, 30, 3, values, ARCH)
    ok("a chart draws its last points", c.ch[5][30] != " " and c.ch[5][1] == " " != c.ch[7][1], text(c))


def monkey(rounds=4000):
    """Any key and any click in any order, in windows of any size: nothing may break."""
    r = random.Random(5)
    keys = "up down left right enter space esc s j q ы о й home end pgup pgdn wheelup wheeldown drag drop ctrl-c f5 back x".split()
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


def icon():
    """The menu of the icon in the tray."""
    m, asked = tray.Model(), []
    m.command = lambda what, then: asked.append((what, then))
    entry = lambda: next(a for a in m.desk.menu.actions() if a.text() == "Проверить обновления")
    m.look()
    hub.learn("fan-pilot", target="new")
    m.reload()  # the command writes down what it found before it ends
    asked[0][1](0, "")
    ok("after a look for updates another one can be asked for", entry().isEnabled() and not m.looking)
    entry().trigger()
    ok("and the window shows it", [what for what, _ in asked] == ["look", "look"] and m.desk.window.isVisible(), asked)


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
    screens()
    monkey()
    console()
    icon()
    reports()
    pictures()
    around()
    print("не прошло: " + str(bad) if bad else "всё прошло")
    sys.stdout.flush()
    os._exit(bool(bad))
