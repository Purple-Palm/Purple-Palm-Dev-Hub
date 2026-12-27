"""The process of the hub: the icon in the tray, the hourly look for updates and the reports, the notifications, and the window
(ui.py) whenever it is wanted. What takes time is done by the hub's own command (hub.py) in a process of its own."""

import os, sys, threading, time
from PyQt6.QtCore import QFileSystemWatcher, QObject, QProcess, QRectF, Qt, QTimer, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QGuiApplication, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication
import facts, hub, report, ui, window
from console import Job
from icon import cells

HERE = os.path.dirname(os.path.realpath(__file__))
TOOL = next(p for p in (HERE + "/purple-palm-hub", HERE + "/../bin/purple-palm-hub") if os.path.exists(p))
SIZES = 22, 24, 32, 44, 48, 66
AWAY = 600  # seconds without a window, after which the hub starts with the palm again


def picture(what, n=0, part=1.0):
    """The palm with the state of the hub beside its trunk, see icon.py."""
    icon, dots = QIcon(), [(QRectF(x, y, 1, 1), QColor(*col)) for (x, y), col in cells(what, n, part).items()]
    for z in SIZES:
        px = QPixmap(z, z)
        px.fill(Qt.GlobalColor.transparent)
        q, k = QPainter(px), z // 22 if z % 22 < 5 else z / 22  # 24 and 48: a margin rather than uneven pixels
        q.translate(z / 2 - 11 * k, z / 2 - 11 * k)
        q.scale(k, k)
        for dot in dots:
            q.fillRect(*dot)
        q.end()
        icon.addPixmap(px)
    return icon


class Model(QObject):
    """What the window shows and what it can do."""

    def __init__(self):
        super().__init__()
        self.job, self.looking, self.state, self.log = None, False, {}, []
        self.reported, self.page = 0, None  # when the reports were seen to, and what they hold, as a text
        self.left, self.drawn = 0, None  # when the window was closed; what the icon shows
        self.watch = facts.Watch()
        self.conf = hub.settings()
        self.desk = window.Desk(
            "purple-palm-hub", "Purple Palm Dev Hub", "org.cactus.PurplePalmHub", self.make, "purplepalmhub", TOOL, stay=self.conf["background"]
        )
        self.beat = QTimer(self)
        self.beat.timeout.connect(self.sign)
        self.reload()

    def start(self):
        """This is the process that stays."""
        if HERE == hub.HUB.home:
            self.desk.autostart(self.conf["background"])
        os.makedirs(hub.STATE, exist_ok=True)
        self.files = QFileSystemWatcher([hub.STATE])  # the command in a terminal may change things too
        self.files.directoryChanged.connect(self.reload)
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.tick)
        self.clock.start(60000)
        QTimer.singleShot(15000 if "--tray" in sys.argv else 500, self.tick)
        self.desk.run()

    def make(self):
        if time.time() - self.checked > 600:
            QTimer.singleShot(0, self.look)
        return ui.App(self)

    # ── what is known ──
    def reload(self, *_):
        self.conf = hub.settings() | report.allowed()
        d, self.log = hub.state(), hub.log()
        if d != self.state:
            self.state = d
            self.dress()

    @property
    def checked(self):
        return self.state["checked"]

    @property
    def online(self):
        return self.state["online"]

    def known(self, p):
        return self.state["programs"].get(p.name, {})

    def status(self, p):
        return hub.status(p, self.state)

    @property
    def away(self):
        """Has nobody looked at the hub for a while?"""
        return time.time() - self.left > AWAY

    def scan(self):
        """What the start shows: a list that grows while the laptop is looked through, see facts.start(); its end is None."""
        rows = []

        def run():
            try:
                for row in facts.start():
                    rows.append(row)
            finally:
                rows.append(None)

        threading.Thread(target=run, daemon=True).start()
        return rows

    def sign(self):
        """The icon and what it says: the work under way fills the palm from below."""
        job, new, now = self.job, hub.waiting(self.state), ("fresh" if self.checked else "unknown", 0, 1)
        words = "Обновлений нет" if self.checked else "Обновления ещё не проверялись"
        if job and job.code is None:
            job.news()
            part = job.progress(job.events, time.time(), job.console.secret)
            now, words = ("running", 0, round(part * 21) / 21), job.title + (f": {round(part * 100)} %" if job.names else "")
        elif job and job.code:
            now, words = ("trouble", 0, 1), job.title + ": ошибка"
        elif new:
            now, words = ("updates", len(new), 1), "Доступны обновления: " + ", ".join(p.title for p in new)
        if now != self.drawn:
            self.drawn = now
            self.desk.icon.setIcon(picture(*now))
        self.desk.icon.setToolTip("Purple Palm Dev Hub\n" + words)

    def dress(self):
        """The icon and its menu."""
        self.sign()
        m = self.desk.menu
        m.clear()
        m.addAction("Открыть", self.desk.show)
        m.addAction("Проверить обновления", self.check).setEnabled(not self.job)
        m.addSeparator()
        for p in hub.PROGRAMS:
            if p.here:
                m.addAction(p.title, lambda p=p: self.open(p))
        m.addSeparator()
        m.addAction("Выход", self.desk.quit)

    # ── looking for updates ──
    def tick(self):
        """Once a minute: the clock may have stood still while the laptop slept, and the command may have changed a setting."""
        self.reload()
        if self.conf["background"] and not self.job and time.time() - self.checked > 3600:
            self.look()
        if time.time() - self.reported > 3600 and not (self.job and self.job.code is None):
            self.report()

    def command(self, what, then):
        """The hub's own command, in the background; `then` gets its exit code and what it printed."""
        p = QProcess(self)
        p.setStandardErrorFile(QProcess.nullDevice())
        p.finished.connect(lambda code, *_: (p.deleteLater(), then(code, bytes(p.readAllStandardOutput()).decode(errors="replace"))))
        p.start(sys.executable, [TOOL, *what.split()])

    def check(self):
        """Chosen in the menu of the icon: the window shows what comes out."""
        self.look()
        self.desk.show()

    def look(self):
        if not self.looking:
            self.looking = True
            self.command("look", self.looked)

    def looked(self, code, _):
        self.looking = False
        self.reload()
        new = [p for p in hub.waiting(self.state) if not p.own and self.known(p).get("told") != self.known(p).get("target")]
        if new and self.conf["notify"] and not (self.desk.window and self.desk.window.isActiveWindow()):
            names, one = ", ".join(p.title for p in new), len(new) == 1
            self.desk.say("Доступно обновление" if one else "Доступны обновления", names + ".", "Открыть", "show " + new[0].name if one else "")
        for p in new:
            hub.learn(p.name, told=self.known(p)["target"])
        self.renew()

    def renew(self):
        """The hub renews itself while nobody looks at it."""
        if HERE == hub.HUB.home and hub.HUB in hub.waiting(self.state) and not self.desk.window and not self.job:
            self.command("renew", self.renewed)

    def renewed(self, code, _):
        self.reload()
        if code == 10 and not self.desk.window and not self.job:
            self.restart()
        elif code == 1 and self.known(hub.HUB).get("why") == "packages" and self.conf["notify"]:
            self.desk.say("Доступно обновление", "Для установки требуется пароль: " + hub.HUB.title + ".", "Открыть", "show " + hub.HUB.name)

    def closed(self):
        """The window has been closed; a second later there is no process any more if that was the end of the program."""
        self.left = time.time()
        QTimer.singleShot(1000, self.renew)

    def restart(self):
        window.bus.unregisterService(self.desk.address)
        os.execv(sys.executable, [sys.executable, TOOL, *([] if self.desk.window else ["--tray"])])

    # ── the work ──
    def work(self, title, args, programs):
        self.job = Job(title, args, programs, 100, 24)
        self.job.progress = facts.Progress([p.name for p in programs], title == ui.REMOVAL, self.log)
        self.job.console.done = self.worked
        self.desk.stay = True  # even without a tray, until the result has been read
        self.beat.start(1000)
        self.dress()

    def worked(self):
        """The command has ended: what it printed is kept for the journal."""
        job = self.job
        self.beat.stop()
        job.news()
        os.remove(job.path)
        self.reload()
        self.dress()
        os.makedirs(hub.OUTPUT, mode=0o700, exist_ok=True)  # what was typed too early for the password stands in the output
        text = job.console.text()
        for e in self.log:
            if e["t"] >= int(job.console.began):
                with open(hub.saved(e), "w") as f:
                    f.write(text)
        for old in sorted(os.listdir(hub.OUTPUT))[:-40]:
            os.remove(f"{hub.OUTPUT}/{old}")
        if job.code or report.waiting():  # a failure, or the tables that could be read with the password
            self.report()
        if not job.names and not job.code:  # signed in to GitHub: there may be more to see now
            self.look()
        w = self.desk.window
        if not (w and w.isVisible() and w.isActiveWindow()):
            names = ", ".join(p.title for p in job.names)
            text = names + "." if names else "Подробности в окне программы." if job.code else "Закрытые репозитории теперь доступны."
            self.desk.say(f"{job.title}: выполнено" if not job.code else f"{job.title}: ошибка", text, "Открыть")

    def finish(self):
        """The result has been read."""
        job, self.job = self.job, None
        self.desk.stay = self.conf["background"]
        gone = not hub.HUB.here and HERE == hub.HUB.home
        if gone:
            self.desk.quit()
            if not os.path.isdir(hub.STATE) and os.path.exists(self.desk.memory):  # it has gone with everything it knew
                os.remove(self.desk.memory)
            return
        if hub.HUB in job.names and not job.code and job.title != ui.REMOVAL and HERE == hub.HUB.home:
            return self.restart()
        self.dress()

    def login(self):
        self.work("Вход в GitHub", ["login"], [])

    def invite(self, code):
        """The page of GitHub where the one-time code of the sign-in belongs, with the code ready to be pasted there."""
        QGuiApplication.clipboard().setText(code)
        QDesktopServices.openUrl(QUrl(hub.DEVICE))

    def open(self, p):
        QProcess.startDetached(p.window[0], p.window[1:])

    def web(self, p):
        """The page of a program on GitHub."""
        QDesktopServices.openUrl(QUrl("https://github.com/Purple-Palm/" + p.repo))

    def output(self, e):
        try:
            with open(hub.saved(e)) as f:
                return f.read()
        except OSError:
            return e.get("why") or "Вывод этой операции не сохранён."

    # ── reports ──
    def report(self):
        """Sends what is due, if anything may be sent: once an hour, after an installation, and as soon as it is allowed."""
        self.reported = time.time()
        if any(self.conf.get(k) for k in report.KINDS):
            self.command("report --send", lambda *_: None)

    def show_reports(self):
        """Puts together what the reports hold; the window shows self.page as soon as it is there."""
        self.page = None
        self.command("report", lambda code, text: setattr(self, "page", text.strip() or "Не удалось составить отчёт."))

    def permit(self, yes):
        """The answer to the question whether reports may be sent."""
        hub.settings(asked=True)
        for name in hub.PERMITS:
            report.allow(name, yes)
        self.reload()
        self.report()

    # ── settings ──
    def set(self, name, value):
        if name in hub.PERMITS:
            report.allow(name, value)
            self.reload()
            return self.report() if value else None
        hub.settings(**{name: value})
        self.reload()
        if name == "background":
            self.desk.stay = value
            self.desk.autostart(value)
        if name == "early":
            self.look()

    @property
    def size(self):
        return self.desk.window.size_ if self.desk.window else window.LETTERS

    def letters(self, size):
        self.desk.window.letters(size)
        self.desk.remember(letters=size)


def main():
    if not window.screen():
        sys.exit("Окно открывается только в графическом сеансе. Команды для терминала: purple-palm-hub help")
    app = QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(False)
    m = Model()
    if m.desk.first():
        m.start()
