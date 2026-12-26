"""The screens over a pretended laptop, and the console with a real terminal: python3 tests/test_ui.py"""

import os, random, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + "/lib")
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["HOME"] = tempfile.mkdtemp(prefix="hub-ui-")
from PyQt6.QtWidgets import QApplication
import hub, sample, tray, ui
from console import Console
from draw import Canvas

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
    a = scene["work"]
    a.key("q")
    ok("while something is done the keys belong to it", a.m.job.console.typed == ["q"] and not a.quit)
    a = scene["done"]
    a.key("enter")
    ok("afterwards Enter leads back to the program", a.m.did == [("finish",)] and a.screen == "list" and a.rows[a.at].name == "fan-pilot", a.m.did)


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
    asked[0][1](0)
    ok("after a look for updates another one can be asked for", entry().isEnabled() and not m.looking)
    entry().trigger()
    ok("and the window shows it", [what for what, _ in asked] == ["look", "look"] and m.desk.window.isVisible(), asked)


if __name__ == "__main__":
    screens()
    monkey()
    console()
    icon()
    print("не прошло: " + str(bad) if bad else "всё прошло")
    sys.stdout.flush()
    os._exit(bool(bad))
