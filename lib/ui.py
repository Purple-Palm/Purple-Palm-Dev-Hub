"""The screens of the hub: tiles with the programs, a page for each of them, the work under way, the journal and the settings. The window
(window.py) shows them; what they know and what they can do is the model, an object of tray.py (or a pretended one, see sample.py)."""

import time
import facts, hub
from art import *
from facts import day
from start import CYAN, Start, fit

LATIN = dict(zip("йцукенгшщзфывапролдячсмитьЙЦУКЕНГШЩЗФЫВАПРОЛДЯЧСМИТЬ", "qwertyuiopasdfghjklzxcvbnmqwertyuiopasdfghjklzxcvbnm"))
TABS = [("menu", "Программы"), ("journal", "Журнал"), ("settings", "Настройки")]
WITHIN = dict(page="menu", output="journal", reports="settings")  # under which of them the other screens are
SLOW, GREEN = Ramp("#4f7bff", "#00d2ff", "#8b5cff", "#4f7bff"), Ramp("#00f5c4", "#3ddc84", "#7cffb2", "#00d2ff")
ASHES = Ramp("#56617f", "#7c87a6", "#56617f")
LOOK = {  # what a program is about, in a few words, and the colours of its numbers
    "arch-update": ("Обновление системы", ARCH), "battery-workout": ("Состояние батареи", SLOW),
    "fan-pilot": ("Вентиляторы и температура", GREEN), "palm-monitor": ("Процессор и процессы", ARCH),
}  # fmt: skip
KIND = {  # the answers of hub.status(): a sign, its colour, the words on a tile and those on a page
    "fine": ("●", GOOD, "установлена", "установлена"), "new": ("▲", WARN, "обновление", "доступно обновление"),
    "absent": ("○", DIM, "не установлена", "не установлена"), "unfit": ("○", DIM, "не подходит", "не поддерживается"),
    "closed": ("▲", WARN, "требуется вход", "требуется вход в GitHub"), "unknown": ("●", GOOD, "установлена", "версия не проверена"),
    "failed": ("✗", BAD, "ошибка службы", "служба остановлена"),
}  # fmt: skip
AFTER = {  # what removing a program means for the laptop
    "arch-update": "Останутся сам arch-update и его значок в трее.",
    "battery-workout": "Циклы остановятся, батарея вернётся к обычному режиму.",
    "fan-pilot": "Вентилятором снова будет управлять прошивка.",
    "palm-monitor": "Мощностью процессора снова будет управлять система.",
    "purple-palm-hub": "Установленные программы продолжат работать без хаба.",
}
SENT = "отправляются", "не отправляются"
SETTINGS = [  # (heading, [(name, what it is, how it is called when it is on and off, explanation)])
    ("ОБНОВЛЕНИЯ", [
        ("background", "Проверка в фоне", ("раз в час", "выключена"), "Хаб запускается после входа в систему. Пока окно закрыто, работает только значок в трее."),
        ("notify", "Уведомления", ("включены", "выключены"), "Сообщение без звука, когда для установленной программы доступно обновление."),
        ("early", "Ранние версии", ("устанавливаются", "нет"), "Программы устанавливаются из ветки dev, до переноса в основную версию. Предназначено для тестовых ноутбуков."),
    ]),
    ("ОТЧЁТЫ РАЗРАБОТЧИКУ", [
        ("laptop", "Данные ноутбука", SENT, "Модель, BIOS, процессор, датчики, батарея, таблицы ACPI. Один раз и после обновления BIOS. По ним добавляется поддержка новых моделей."),
        ("errors", "Ошибки программ", SENT, "Конец вывода, если программа не установилась, или журнала, если остановилась её служба."),
        ("daily", "Работа программ", SENT, "Раз в сутки: температура, вентиляторы, состояние батареи, результаты измерений."),
        ("updates", "Обновления системы", SENT, "Итог и журнал каждого обновления через Arch Update."),
        ("report", "Содержимое отчётов", "показать", "Данные, которые отправляются с этого ноутбука. Имена, пароли, сетевые адреса и серийные номера в них не входят."),
    ]),
    ("ХАБ", [
        ("motion", "Анимация", ("включена", "выключена"), "Загрузка с проверкой системы, вращение вентилятора, движение звёзд. Без анимации окно почти не расходует заряд."),
        ("letters", "Размер текста", None, "Также изменяется сочетаниями Ctrl+Плюс и Ctrl+Минус. Ctrl+0 возвращает обычный размер."),
        ("version", "Версия", None, "Хаб обновляется самостоятельно, когда окно закрыто. Проверить обновления можно сразу."),
        ("leave", "Удаление", "открыть", "Удаление хаба, отдельно или вместе с установленными программами."),
    ]),
]  # fmt: skip
QUESTION = """Программы Purple Palm проверены на небольшом числе ноутбуков. Чтобы они поддерживали и этот, хаб может отправлять разработчику \
данные о ноутбуке, ошибки программ, показатели их работы и итоги обновлений системы.

Имена, пароли, сетевые адреса и серийные номера не отправляются. Решение можно изменить в настройках."""
SIZES = 10, 11, 12, 13, 14, 15, 16, 17, 18, 20, 22, 24, 27, 30
DONE = dict(install="Установка", update="Обновление", renew="Обновление хаба", remove="Удаление", purge="Полное удаление")
STAGES = dict(download="Загрузка", check="Проверка ноутбука", install="Установка", remove="Удаление")
REMOVAL = "Удаление"  # the title of a job that takes programs away


def ago(t, now):
    s = max(0, now - t)
    if s < 90:
        return "только что"
    if s < 5400:
        return f"{round(s / 60)} мин назад"
    if s < 129600:
        return f"{round(s / 3600)} ч назад"
    return f"{round(s / 86400)} дн. назад"


def near(size):
    """The place of a size of the letters on its slider."""
    return min(range(len(SIZES)), key=lambda i: abs(SIZES[i] - size))


def lasted(s):
    return f"{int(s) // 60}:{int(s) % 60:02d}"


@functools.lru_cache(32)
def pale(name, n):
    """The picture of a program that is not there."""
    return grey(picture(name, n, turn=0.05))


class App:
    rows, me = hub.PROGRAMS, hub.HUB

    def __init__(self, model):
        self.m = model
        self.at = self.button = self.line = self.first = 0  # the program, its button, the line of a list, the first one that is seen
        self.ask = None  # (title, text, [(choice, what it does)], program)
        self.choice = 0
        self.text = ""  # what came out of an earlier installation
        self.code = ""  # with which GitHub is told who is there
        self.quit = False
        self.since = self.seen = self.age = self.turn = 0.0  # when this screen came; the last picture; how old the screen is; the fan
        self.found = model.scan()
        busy = [p.name for p in model.job.names] if model.job else []
        self.at = next((i for i, p in enumerate(self.rows) if p.name in busy or not busy and model.status(p)[1] == "new"), 0)
        self.start = Start(self.found, self.rows) if model.conf["motion"] and model.away and not model.job else None
        self.go("work" if model.job else "menu")

    def go(self, screen):
        self.screen, self.since, self.button, self.first = screen, 0.0, 0, 0
        if not self.m.conf["asked"] and screen not in ("work", "reports"):
            self.ask_reports()

    def ask_reports(self):
        """Once: may reports be sent?"""
        self.choice, self.ask = 0, ("Отчёты разработчику", QUESTION, [
            ("Не отправлять", lambda: self.m.permit(False)), ("Отправлять", lambda: self.m.permit(True)), ("Показать содержимое отчётов", self.show_reports),
        ], None)  # fmt: skip

    def show_reports(self):
        self.m.show_reports()
        self.go("reports")

    def shown(self, yes):
        """The window has come or gone: what the programs show right now is only looked up for somebody who sees it."""
        self.m.watch.on(yes)

    @property
    def fps(self):
        if self.start or self.m.conf["motion"] and self.age < 0.8:
            return 30
        return 15 if self.m.job else 10 if self.m.conf["motion"] else 4 if self.m.looking else 2

    # ── what is known ──
    def kind(self, p):
        return "failed" if p.here and self.m.watch.services.get(p.name, "")[:1] == ("failed",) else self.m.status(p)[1]

    def state(self, p):
        return KIND[self.kind(p)]

    @property
    def new(self):
        return [p for p in (*self.rows, self.me) if self.m.status(p)[1] == "new"]

    def versions(self):
        """What GitHub says, for the start."""
        if self.m.looking or not self.m.checked:
            return "проверка новых версий", CYAN
        n = len(self.new)
        return ("нет связи", WARN) if not self.m.online else (f"новых версий: {n}" if n else "новых версий нет", GOOD)

    def note(self):
        """The right corner: the state of the hub itself."""
        kind = self.m.status(self.me)[1]
        if self.m.looking:
            return "↻ проверка обновлений", CYAN
        if not self.m.online:
            return "○ нет связи с GitHub", WARN
        return ("▲ доступна новая версия хаба", WARN) if kind == "new" else ("● Хаб обновлён", GOOD) if kind == "fine" else ("", GOOD)

    # ── what can be done ──
    def buttons(self, p):
        kind = self.m.status(p)[1]
        out = [("Войти в GitHub", "login")] if kind == "closed" else [("Обновить", "install")] if kind == "new" else []
        if p.here:
            return out + [("Открыть", "open"), ("Удалить", "remove")]
        return out if kind in ("closed", "unfit") else [("Установить", "install")]

    def do(self, what, p):
        if what == "install":
            self.work("Обновление" if p.here else "Установка", ["install", p.name], [p])
        elif what == "open":
            self.m.open(p)
        elif what == "login":
            self.m.login()
            self.go("work")
        elif what == "remove":
            self.choice = 0
            self.ask = "Удаление: " + p.title, AFTER[p.name], [
                ("Отмена", None), ("Удалить, настройки и журналы оставить", ["remove", p.name]),
                ("Удалить вместе с настройками и журналами", ["remove", p.name, "--purge"]),
            ], p  # fmt: skip

    def leave(self):
        """The hub itself is to go."""
        self.choice = 0
        self.ask = "Удаление хаба", AFTER[self.me.name] + " Их также можно удалить вместе с хабом.", [
            ("Отмена", None), ("Удалить только хаб", ["remove", self.me.name]), ("Удалить хаб и все программы", ["remove", "all"]),
            ("Удалить всё вместе с настройками и журналами", ["remove", "all", "--purge"]),
        ], self.me  # fmt: skip

    def work(self, title, args, programs):
        self.m.work(title, args, programs)
        self.go("work")

    def renew(self):
        """Everything that has something new, or a look whether there is anything."""
        if self.new:
            self.work("Обновление", ["update"], self.new)
        else:
            self.m.look()

    # ── keys and clicks ──
    def key(self, k):
        k = k.split("#")[0]
        if self.start:
            if k not in ("drag", "drop", "wheelup", "wheeldown"):
                self.start, self.since = None, 0.0
            if not k.startswith("show "):
                return
        if self.ask:
            return self.key_ask(k)
        if self.screen == "work":
            return self.key_work(k)
        k = LATIN.get(k, k)
        tab = [name for name, _ in TABS].index(WITHIN.get(self.screen, self.screen))
        if k in ("tab", "backtab"):
            self.visit(TABS[(tab + (1 if k == "tab" else -1)) % 3][0])
        elif k.startswith("tab "):
            self.visit(k[4:])
        elif k in ("s", "j"):
            self.visit("settings" if k == "s" else "journal")
        elif k.startswith("show "):  # from a notification, or a click on what is said about the hub
            self.show(k[5:])
        elif k == "q":
            self.quit = True
        elif k in ("esc", "back"):
            if self.screen != "menu":
                self.visit(WITHIN.get(self.screen, "menu") if self.m.conf["asked"] else "menu", keep=True)
        else:
            getattr(self, "key_" + self.screen)(k)

    def visit(self, screen, keep=False):
        """Another section. keep: the way back, to the line that was chosen before."""
        if screen == "settings":
            self.m.reload()  # the command in a terminal may have changed them
        self.line = self.line if keep else 0
        self.go(screen)

    def show(self, name):
        """The page of a program; for the hub itself its line in the settings."""
        if name == self.me.name:
            self.visit("settings")
            self.line = [a[0] for _, lines in self.settings for a in lines].index("version")
        else:
            self.at = [p.name for p in self.rows].index(name)
            self.go("page")

    STEPS = dict(up=-1, down=1, wheelup=-1, wheeldown=1, pgup=-10, pgdn=10, home=-9999, end=9999)

    def key_menu(self, k):
        n = len(self.rows)
        if k in ("left", "right"):
            self.at = min(n - 1, max(0, self.at + (1 if k == "right" else -1)))
        elif k in self.STEPS:
            step = 2 * self.STEPS[k]
            self.at = min(n - 1, max(0, self.at + step)) if abs(step) > 2 else self.at + step if 0 <= self.at + step < n else self.at
        elif k in ("space", "renew"):
            self.renew()
        elif k == "enter" or k.startswith("tile "):
            self.at = int(k[5:]) if k != "enter" else self.at
            self.go("page")
        elif k.startswith("do "):
            _, what, name = k.split()
            self.at = [p.name for p in self.rows].index(name)
            self.do(what, self.rows[self.at])

    def key_page(self, k):
        p = self.rows[self.at]
        todo = self.buttons(p)
        if k in ("left", "right") and todo:
            self.button = (min(self.button, len(todo) - 1) + (1 if k == "right" else -1)) % len(todo)
        elif k in ("up", "down", "wheelup", "wheeldown", "pgup", "pgdn"):
            self.at = (self.at + (1 if self.STEPS[k] > 0 else -1)) % len(self.rows)
            self.go("page")
        elif k in ("enter", "space") and todo:
            self.do(todo[min(self.button, len(todo) - 1)][1], p)
        elif k.startswith("do "):
            self.do(k.split()[1], p)
        elif k == "web":
            self.m.web(p)

    def key_ask(self, k):
        n = len(self.ask[2])
        if k in ("up", "down", "wheelup", "wheeldown", "tab", "backtab"):
            self.choice = (self.choice + (1 if k in ("down", "wheeldown", "tab") else -1)) % n
        elif k in ("esc", "enter", "space") or k.startswith("choice "):  # the first one changes nothing
            i = 0 if k == "esc" else self.choice if k in ("enter", "space") else int(k[7:])
            args, self.ask = self.ask[2][i][1], None
            if callable(args):
                args()
            elif args:
                rows = {p.name: p for p in (*self.rows, self.me)}
                self.work(REMOVAL, args, [rows[p.name] for p in hub.LEAVING if rows[p.name].here and args[1] in ("all", p.name)])

    def ends(self):
        """What can be done when the work is over: [(words, what)]."""
        job = self.m.job
        if self.gone:
            return [("Закрыть", "back")]
        if job.code:
            return [("Повторить", "again"), ("К программам", "back")]
        one = len(job.names) == 1 and job.title != REMOVAL and job.names[0].name != self.me.name
        return [("Открыть", "open")] * one + [("К программам", "back")]

    @property
    def gone(self):
        """Has the hub been removed? Then there is nothing to go back to."""
        job = self.m.job
        return job.code == 0 and job.title == REMOVAL and job.names[-1].name == self.me.name

    def key_work(self, k):
        job = self.m.job
        console = job.console
        if k in ("wheelup", "wheeldown"):
            console.scroll(3 if k == "wheelup" else -3)
        elif console.code is None:
            if k == "stop":
                console.stop()
            elif k == "enter" and self.code:
                self.m.invite(self.code)
            elif k not in ("drag", "drop"):
                console.key(k)
        else:
            k, todo = LATIN.get(k, k), self.ends()
            if k in ("left", "right", "tab", "backtab"):
                self.button = (self.button + (1 if k in ("right", "tab") else -1)) % len(todo)
                return
            what = todo[min(self.button, len(todo) - 1)][1] if k == "enter" else "back" if k in ("esc", "space", "q") else k
            if what not in ("back", "open", "again"):
                return
            if what == "open":
                self.m.open(job.names[0])
            self.code = ""
            self.m.finish()
            if what != "again":
                self.go("menu")
            elif job.names:
                self.work(job.title, job.args, job.names)
            else:
                self.do("login", self.rows[self.at])

    @property
    def settings(self):
        """The groups of the page; what Arch Update reports is there only together with Arch Update."""
        return [(heading, [a for a in lines if a[0] != "updates" or self.rows[0].here]) for heading, lines in SETTINGS]

    def key_settings(self, k):
        names = [a[0] for _, lines in self.settings for a in lines]
        if k in self.STEPS:
            step = self.STEPS[k]
            self.line = (self.line + step) % len(names) if abs(step) == 1 else 0 if step < 0 else len(names) - 1
            return
        k, *n = k.split()
        if n:
            self.line = int(n[0])
        name = names[self.line]
        if name == "letters":
            step = dict(left=-1, less=-1, right=1, more=1).get(k, 0)
            if k == "pick" or step:
                at = int(n[1]) if k == "pick" else max(0, min(len(SIZES) - 1, near(self.m.size) + step))
                self.m.letters(SIZES[at])
        elif k in ("enter", "space", "flip") or k in ("left", "right") and name in self.m.conf:
            if name == "report":
                self.show_reports()
            elif name == "leave":
                self.leave()
            elif name == "version":
                self.work("Обновление", ["install", self.me.name], [self.me]) if self.me in self.new else self.m.look()
            else:
                self.m.set(name, not self.m.conf[name])

    def key_reports(self, k):
        self.first = max(0, self.first + self.STEPS.get(k, 0) * (3 if "wheel" in k else 1))

    key_output = key_reports

    def key_journal(self, k):
        log = self.m.log
        if k.startswith("line ") or k == "enter" and log:
            self.line = int(k[5:]) if k != "enter" else self.line
            self.text = self.m.output(log[self.line])
            self.go("output")
        else:
            self.line = max(0, min(len(log) - 1, self.line + self.STEPS.get(k, 0)))

    def close(self):
        self.m.closed()

    def paste(self, text):
        if self.screen == "work" and self.m.job:
            self.m.job.console.paste(text)

    # ── the frame of every screen ──
    def draw(self, c, now):
        moving = self.m.conf["motion"]
        t = (now % 86400 if self.start or self.m.job else math.floor(now % 86400 * 5) / 5) if moving else 40.0  # colours need no more
        if self.start and not self.start.over:
            return self.start.draw(c, t, now, self)
        self.start = None
        if self.m.job and self.screen != "work" and not self.ask:
            self.go("work")
        self.since = self.since or now
        self.age = now - self.since if moving else 99.0
        fan = self.m.watch.now.get("fan-pilot", {})
        self.turn = (self.turn + min(0.5, max(0, now - self.seen)) * (0.1 + 0.4 * fan["rpm"] / fan["top"])) % 1 if moving and fan.get("rpm") else 0.05
        self.seen = now
        c.clear()
        getattr(self, "draw_" + self.screen)(c, t, now)
        if self.ask:
            self.draw_ask(c, t)
        code = self.m.job.code if self.m.job else 1
        sky(c, t, ARCH if not self.m.job else RUN if code is None else WRONG if code else FINE, 1.25, waves=False)

    def header(self, c, t, tab=0, k=1.0, note=None):
        """The name of the hub, how many of the programs are there, and the sections; tab None: without them. k: how much of the line."""
        n, here = len(self.rows), sum(bool(p.here) for p in self.rows)
        for i in range(n):
            c.put(3 + i, 1, "▰" if i < here else "▱", lerp(BLUE, WHITE, 0.25 * i / n) if i < here else MUTED)
        c.sweep(4 + n, 1, "PURPLE PALM DEV HUB", ARCH, t * 0.05, 50)
        if c.w >= 110:
            c.put(26 + n, 1, f"установлено {here} из {n}" if note is None else note, DIM)
        for i in range(round((c.w - 6) * k)):
            c.put(3 + i, 2, "─", lerp(BG, ARCH(i / c.w - t * 0.02), 0.30))
        x = c.w + 1 - sum(len(s) + 4 for _, s in TABS)
        for i, (name, s) in enumerate(TABS if tab is not None else ()):
            c.put(x, 1, s, WHITE if i == tab or self.hover == "tab " + name else DIM, bold=i == tab)
            c.hit(x - 2, 1, len(s) + 4, "tab " + name, 2)
            if i == tab:
                for q in range(x - 1, x + len(s) + 1):
                    c.put(q, 2, "━", ARCH(q / c.w - t * 0.02), bold=True)
            x += len(s) + 4

    def footer(self, c, t, keys, act=None):
        note, sign = self.note()
        if sign not in (GOOD, CYAN) and c.w < 120:
            keys = [k for k in keys if k[2]][:1]  # this one has to be seen in a narrow window too
        footer(c, t, act, keys, note, sign, self.hover)
        if self.me in self.new:
            c.hit(c.w - 3 - len(note), c.h - 3, len(note), "show " + self.me.name, 3)

    # ── the tiles ──
    def draw_menu(self, c, t, now):
        self.header(c, t, 0)
        roomy, y = c.h >= 36, 4
        if roomy:
            note = "" if self.m.looking or not self.m.online else "проверено " + ago(self.m.checked, now) if self.m.checked else "проверка ещё не выполнялась"
            section(c, 3, y, c.w - 6, "ПРОГРАММЫ", t, note)
            y = 6
        gap = 3 if c.w >= 120 else 2
        w, room = (c.w - 6 - gap) // 2, c.h - (5 if roomy else 3) - y
        rows = (len(self.rows) + 1) // 2
        fits = max(1, min(rows, (room + 1) // 9))
        h = min(24, (room + 1) // fits - 1)
        self.first = max(0, self.at // 2 - fits + 1, min(self.first, self.at // 2, rows - fits))
        for i, p in enumerate(self.rows[self.first * 2 : (self.first + fits) * 2], self.first * 2):
            a, b = 3 + i % 2 * (w + gap), y + (i // 2 - self.first) * (h + 1)
            c.hit(a, b, w, f"tile {i}", h)
            self.tile(c, a, b, w, h, i, p, t)
            dissolve(c, ease((self.age - (i - self.first * 2) * 0.08) / 0.35), a, b, w, h, i + 11)
        if fits < rows:  # where these are among all of them
            long = fits * (h + 1) - 1
            for j in range(long):
                c.put(c.w - 2, y + j, "▐", BLUE if self.first <= j * rows / long < self.first + fits else FAINT)
        if roomy:
            d = {what: name for what, name, _ in (row for row in self.found if row)}
            name = d.get("Ноутбук") or d.get("Компьютер") or ""
            c.put(3, c.h - 4, name, TEXT)
            about = " · ".join(d[k].split(",")[0] for k in ("Система", "Рабочий стол") if k in d)
            c.put(3 + (len(name) + 3) * bool(name), c.h - 4, about, DIM)
        n = len(self.new)
        act = ("▲ Обновить всё" if n > 1 else "▲ Обновить", WARN, "space") if n else ("↻ Проверить", BLUE, "space")
        self.footer(c, t, [("↑↓←→", "программа", ""), ("Enter", "подробности", "enter"), ("Tab", "раздел", "tab"), ("Q", "закрыть", "q")], act)

    def live(self, p):
        """What a program shows right now; one that is there and says nothing stands still."""
        return self.m.watch.now.get(p.name) or dict(rpm=0, cores=(0, 0, 0, 0), cells=(0, 0, 0))

    def image(self, p, n, t):
        return picture(p.name, n, self.live(p), t, self.turn) if p.here else pale(p.name, n)

    def tile(self, c, x, y, w, h, i, p, t):
        """The picture on the left; on the right what the program shows now, or what it is for."""
        on, over = i == self.at, self.hover in (f"tile {i}", "do install " + p.name, "do login " + p.name)
        plate(c, x, y, w, h, t, "on" if on else "over" if over else "" if p.here else "empty", lerp(PANEL, PANEL2, 0.35) if on else PANEL)
        n = next(n for n in (44, 36, 26, 22, 18, 14) if n <= 2 * h - 2 and n <= w / 2 or n == 14)
        c.pixels(x + 2 + (h > 12), y + (2 * h - n) // 4, self.image(p, n, t), (2 * h - n) // 2 % 2)
        a = x + n + 4 + (h > 12)
        room = x + w - 2 - a
        sign, col, word, _ = self.state(p)
        about, ramp = LOOK[p.name]
        live = self.m.watch.now.get(p.name) if p.here else None
        c.put(a, y + 1, p.title, WHITE if p.here else TEXT, bold=True)
        if h < 11:  # a low one: words only
            if live:
                c.put(a, y + 3, f"{live['value']} {live['unit']}"[:room], TEXT)
                c.put(a, y + 4, fit(live["more"], room), DIM)
            else:
                for j, s in enumerate(wrap(about, room)[:2]):
                    c.put(a, y + 3 + j, s, DIM if p.here else MUTED)
            c.put(a, y + h - 2, f"{sign} {word}", col)
            return
        if room >= 34:
            c.right(x + w - 2, y + 1, f"{sign} {word}", col)
            c.put(a, y + 2, about, DIM if p.here else MUTED)
        else:
            c.put(a, y + 2, f"{sign} {word}", col)
        if live:
            b = letters(c, a, y + 4, live["value"].replace(" ", ""), ramp, t * 0.05) + 1
            unit, more, free = live["unit"], fit(live["more"], room), x + w - 2 - b  # free: the room beside the number
            beside = len(unit) <= free and len(more) <= free
            c.put(b if len(unit) <= free else a, y + (5 if len(unit) <= free else 8), unit[:room], WHITE, bold=True)
            if beside or h == 11 or len(unit) <= free:
                c.put(b if beside else a, y + (6 if beside else 8 if h > 11 else 9), more, DIM)
            top = 9 if beside else 10
            if h > top + 2:
                dots(c, a, y + top, room - 1, min(12, h - 1 - top), self.m.watch.past.get(p.name) or [], ramp)
            return
        kind, service = self.m.status(p)[1], self.m.watch.services.get(p.name, ("",))[0]
        text = self.m.known(p).get("why") or p.what if kind == "unfit" else p.what
        if p.here and service in ("failed", "stopped"):
            text = "Служба завершилась с ошибкой." if service == "failed" else "Служба остановлена."
        lines, high = wrap(text, room), h - 9 if kind in ("absent", "closed") else h - 6
        for j, s in enumerate(lines if len(lines) <= high else wrap(about, room)):
            c.put(a, y + 4 + j, s, DIM)
        if not p.here and kind in ("absent", "closed"):
            words, what = self.buttons(p)[0]
            key = f"do {what} {p.name}"
            button(c, a, y + h - 4, words, on, t, key, self.hover == key)

    # ── the page of a program ──
    def draw_page(self, c, t, now):
        p = self.rows[self.at]
        k, (sign, col, _, word) = self.m.known(p), self.state(p)
        about, ramp = LOOK[p.name]
        ramp = ramp if p.here else ASHES
        self.header(c, t, 0)
        big, state = c.w >= 120 and c.h >= 34, f"{sign} {word}"
        y = 10 if big else 6
        n = next((n for n in (44, 36, 26) if y + n // 2 <= c.h - 4 + big and c.w - n - 9 >= 49), 26)
        x = n + (10 if big else 6)
        W, low = c.w - x - 3, c.h - 7 - big  # the column of the words, and its last row above the buttons
        if big:
            a = letters(c, 3, 4, p.title.upper(), ramp, t * 0.05, k=self.age / 0.35) + 3
            if a + max(len(state), len(about)) < c.w - 2:
                c.put(a, 5, state, col, bold=True)
                c.put(a, 6, about, DIM)
            else:
                c.put(x, y, state, col, bold=True)
                y += 1
        else:
            c.sweep(3, 4, p.title.upper(), ramp, t * 0.05)
            c.right(c.w - 3, 4, state, col)
        c.pixels(4 if big else 3, 10 if big else 6, self.image(p, n, t))
        for s in wrap(p.what, W) if big else ():
            c.put(x, y, s, TEXT)
            y += 1
        y += big
        if big:
            section(c, x, y, W, "СОСТОЯНИЕ", t)
            y += 1
        kind, tab = self.m.status(p)[1], 24 if big else 21
        name = next((name for what, name, _ in (row for row in self.found if row) if what in ("Ноутбук", "Компьютер")), "")
        live = self.m.watch.now.get(p.name) or {}
        for what, words, look in facts.about(p, kind, k, live, self.m.watch.services.get(p.name), name, now, self.m.log):
            hue = dict(fine=GOOD, care=WARN, wrong=BAD).get(look, TEXT)
            words = fit(words, W - tab - 2 * bool(look), what == "Этот ноутбук")  # is it supported? that is what matters
            c.put(x, y, what, DIM)
            c.put(x + tab, y, dict(fine="● ", care="▲ ", wrong="✗ ").get(look, "") + words, hue)
            y += 1
        if big:
            url = "github.com/Purple-Palm/" + p.repo
            c.put(x, y, "Репозиторий", DIM)
            c.put(x + tab, y, url, WHITE if self.hover == "web" else TEXT)
            c.hit(x + tab, y, len(url), "web")
            y += 1
        date = f"версия от {day(k['date'])}" if k.get("date") and big else ""
        for heading, note, lines in (("ВНИМАНИЕ", "", self.trouble(p)), ("ЧТО НОВОГО", date, k.get("changes")), ("ВОЗМОЖНОСТИ", "", facts.CAN[p.name])):
            can = heading == "ВОЗМОЖНОСТИ"
            if not lines or can and k.get("changes") and p.here or heading == "ЧТО НОВОГО" and not p.here or y + (4 if can else 2) > low:
                continue
            y += 1
            section(c, x, y, W, heading, t, note, CARE if heading == "ВНИМАНИЕ" else ARCH)
            for s in lines:
                for j, part in enumerate(wrap(s, W - 2)):
                    if y + 1 <= low:
                        y += 1
                        c.put(x, y, "› "[j > 0], ramp(0) if p.here else DIM)
                        c.put(x + 2, y, part, TEXT)
            y += 1
        log = [e for e in self.m.log if e["name"] == p.name]
        if log and y + 2 <= low and big:
            y += 1
            section(c, x, y, W, "ОПЕРАЦИИ", t)
            for e in log[: low - y]:
                y += 1
                self.entry(c, x, y, W, e, False)
            y += 1
        b, y = x, c.h - 6 if not big else min(c.h - 6, max(y + 1, 10 + n // 2 - 3))
        todo = self.buttons(p)
        for i, (words, what) in enumerate(todo):
            key = f"do {what} {p.name}"
            b = button(c, b, y, words, i == min(self.button, len(todo) - 1), t, key, self.hover == key) + 1 + big
        dissolve(c, ease(self.age / 0.4), 0, 9 if big else 5, h=c.h - 12 if big else c.h - 8, z=self.at)
        self.footer(c, t, [("↑↓", "программа", ""), ("←→", "действие", ""), ("Enter", "выполнить", "enter"), ("Esc", "к программам", "back")])

    def trouble(self, p):
        """What has to be said about a program besides its state."""
        kind, k = self.m.status(p)[1], self.m.known(p)
        out = []
        if kind == "unfit":
            out.append(k.get("why") or "Программа не поддерживает этот ноутбук.")
        if kind == "closed":
            out.append("Репозиторий закрыт. Для " + ("проверки обновлений" if p.here else "установки") + " требуется вход в GitHub.")
        if p.here not in ("", p.name):
            out.append(f"Установлена прежняя версия, {p.here.capitalize()}. Обновление сохранит её настройки.")
        return out

    # ── the work ──
    def says(self, job, last):
        """What goes on, in two lines and a colour."""
        con = job.console
        if con.code is not None:
            return self.result(job)
        if con.secret:
            return "Требуется пароль пользователя", "Введённые знаки не отображаются.", WARN
        if con.back:
            return "Просмотр предыдущего вывода", "Прокрутите вниз, чтобы вернуться.", TEXT
        if not job.names:
            if not self.code:
                return "Получение кода", "", TEXT
            return "Подтвердите вход в браузере", "Код скопирован, вставьте его на странице GitHub.", TEXT
        return STAGES.get(last.get("stage"), "Подготовка"), "", TEXT

    def result(self, job):
        if not job.names:
            if job.code:
                return "Вход в GitHub не выполнен", "", BAD
            return "Вход выполнен", "Программы из закрытых репозиториев теперь можно установить.", GOOD
        if not job.code:
            many = len(job.names) > 1
            verb = dict(Установка="установлен", Обновление="обновлен").get(job.title, "удален")
            return ("Программы " + verb + "ы" if many else "Программа " + verb + "а"), "", GOOD
        why = {2: "Не удалось загрузить программу", 3: "Программа не поддерживает этот ноутбук", 130: "Операция прервана"}
        return why.get(job.code, f"Ошибка, код завершения {job.code}"), "Вывод сохранён в журнале.", BAD

    def draw_work(self, c, t, now):
        job = self.m.job
        if not job:
            self.go("menu")
            return self.draw_menu(c, t, now)
        con, last = job.console, job.news()
        if last.get("code") and not self.code:
            self.code = last["code"]
            self.m.invite(self.code)
        part = job.progress(job.events, now, con.secret, con.code)
        ramp = RUN if con.code is None else FINE if not con.code else WRONG
        self.header(c, t, None)
        if con.full:  # a program that wants the whole terminal
            return self.terminal(c, 3, 4, c.w - 6, c.h - 8, con)
        big, names = c.w >= 120 and c.h >= 34, [p.name for p in job.names]
        i = names.index(last["name"]) if last.get("name") in names else 0
        n, words, more, hue = 36 if big else 14, *self.says(job, last)
        p = job.names[i] if names else self.me
        x = (44 if big else 20) if big or names else 3
        W = c.w - x - 3
        if x > 3:
            share = min(1, max(0, part * len(names) - i)) if names else 1
            self.build(c, 4 if big else 3, 5 if big else 4, p, n, t, 1 - share if job.title == REMOVAL else share, job)
        if big and names:
            under = {None: ("▸ " + STAGES.get(last.get("stage"), "Подготовка").lower(), RUN(0.3)), 0: ("● " + words.split()[-1], GOOD)}.get(con.code, ("✗ не выполнено", BAD))
            c.center(24, p.title, WHITE, 4, n, bold=True)
            c.center(25, *(("○ удалена", DIM) if not con.code and con.code is not None and job.title == REMOVAL else under), 4, n)
        head = job.title.upper() + (f": {p.title.upper()}" if names else "") + (f", {i + 1} ИЗ {len(names)}" if len(names) > 1 else "")
        section(c, x, 4, W, head if len(head) < W - 10 else job.title.upper(), t, lasted((con.ended or now) - con.began), ramp)
        y = 6
        if not names:
            y = self.sign(c, x, y, t, words, more, hue)
        elif big:
            a = letters(c, x, y, str(round(part * 100)), ramp, t * 0.1)
            c.put(a + 1, y + 1, "%", WHITE, bold=True)
            c.put(a + 1, y + 2, words, hue, bold=hue != TEXT)
            c.put(a + 1, y + 3, more, DIM)
            bar(c, x, y + 5, W, part, t, ramp)
            y += 7
        else:
            bar(c, x, y, W - 6, part, t, ramp)
            c.right(x + W, y, f"{round(part * 100)} %", WHITE, bold=True)
            y += 2
        if names and (len(names) > 1 or job.title != REMOVAL):
            self.stages(c, x, y, W, job, last, t, ramp)
        y = y + 3 if names else y
        left = x if big else 3
        self.terminal(c, left, y, c.w - left - 3, c.h - y - (7 if big else 5), con)
        self.below(c, left, t, con, words, more, hue, big)

    def build(self, c, x, y, p, n, t, share, job):
        """The picture of a program that comes together as far as its installation is, or falls apart again."""
        live = self.live(p) if share >= 1 and p.here else {}
        full = picture(p.name, n, live, t if share >= 1 else 0, self.turn if share >= 1 else 0.05)
        c.pixels(x, y, assemble(full, share))

    def sign(self, c, x, y, t, words, more, hue):
        """The code of a sign-in, as large as it can be; returns the row after it."""
        if self.code and all(ch in SIGNS for ch in self.code):
            letters(c, x, y, self.code, ARCH, t * 0.08, k=self.age / 0.4)
        elif self.code:
            c.put(x, y + 1, self.code, WHITE, bold=True)
        if c.h >= 34:
            c.put(x, y + 5, words, hue, bold=True)
            c.put(x, y + 6, more, DIM)
            return y + 8
        return y + 5

    def stages(self, c, x, y, W, job, last, t, ramp):
        """The steps of one installation, or the programs one after the other."""
        code, stage = job.code, last.get("stage")
        if len(job.names) == 1:
            order = dict(download=0, check=1, install=2, done=3)
            words, now = ["Загрузка", "Проверка", "Установка"], order.get(stage, 0)
            if stage == "failed" and len(job.events) > 1:
                now = order.get(job.events[-2]["stage"], 0)
        else:
            words = [p.title for p in job.names]
            now = len({e["name"] for e in job.events if e["stage"] in ("done", "failed")})
        room = W // len(words)
        if room >= max(map(len, words)) + 2:
            steps(c, x, y, W, words, len(words) if code == 0 else now, t, ramp)
            if code and now < len(words):  # the step that did not work out
                at = x + now * room + room // 2
                c.put(at, y, "✗", BAD, bold=True)
                c.put(at - len(words[now]) // 2, y + 1, words[now], BAD, bold=True)

    def terminal(self, c, x, y, W, h, con):
        """The console, W cells wide and h high with its plate."""
        under = BG if con.full else PANEL
        if not con.full:
            plate(c, x, y, W, h, tint=under)
        if (con.w, con.h) != (W - 4, h - 2):
            con.size(W - 4, h - 2)
        con.draw(c, x + 2, y + 1, under)

    def below(self, c, x, t, con, words, more, hue, big):
        """Under the terminal: in a small window what goes on, and at the end what can be done next."""
        y, right = c.h - 4, c.w - 3
        if con.code is None:
            if not big:
                c.put(x, y, f"{words}. {more}"[: right - x] if more else words, hue)
            page = [("Enter", "открыть страницу ещё раз", "enter")] if self.code else []
            note = "● Не выключайте компьютер" if self.m.job.names and c.w >= 110 else ""
            return footer(c, t, None, [*page, ("Ctrl+C", "прервать", "stop"), ("Колесо", "прокрутка", "")], note, WARN, self.hover)
        todo = self.ends()
        at = min(self.button, len(todo) - 1)
        if big:
            for i, (name, what) in enumerate(todo):
                x = button(c, x, y - 2, name, i == at, t, what, self.hover == what) + 2
        else:
            for i, (name, what) in reversed(list(enumerate(todo))):
                right -= len(name) + 4
                tint = [shade(ARCH(q / 40 - t * 0.1), 0.62) for q in range(len(name) + 4)] if i == at else [FAINT if self.hover == what else PANEL2] * (len(name) + 4)
                for q, bg in enumerate(tint):
                    c.put(right + q, y, " ", bg=bg)
                c.put(right + 2, y, name, WHITE if i == at else TEXT, bold=i == at)
                c.hit(right, y, len(name) + 4, what)
                right -= 1
            c.put(x, y, ("✓ " if not con.code else "✗ ") + words[: right - x - 3], hue, bold=True)
        first = todo[at][0].lower()
        back = [("Esc", "к программам", "back")] if len(todo) > 1 else []
        footer(c, t, None, [("Enter", first, todo[at][1]), *back, ("Колесо", "прокрутка", "")], "", GOOD, self.hover)

    # ── a question over the rest ──
    def draw_ask(self, c, t):
        title, text, choices, p = self.ask
        w, n = min(c.w - 8, 78 if p else 72), (22 if c.h >= 30 else 14) if p else 0
        room = w - 6 - (n + 2 if p else 0)
        lines = wrap(text, room)
        h = max(len(lines) + len(choices) + 5, n // 2 + 3)
        x, y = (c.w - w) // 2, (c.h - h) // 2
        c.dim(0.35)
        c.hits.clear()
        plate(c, x, y, w, h, t, "on", POPUP)
        if p:
            c.pixels(x + 3, y + (h - n // 2) // 2, picture(p.name, n, self.live(p) if p.here else {}, t, self.turn))
            x += n + 2
        c.put(x + 3, y + 1, title, WHITE, bold=True)
        for i, s in enumerate(lines):
            c.put(x + 3, y + 3 + i, s, TEXT)
        y += h - 1 - len(choices)
        for i, (name, args) in enumerate(choices):
            here = i == self.choice
            if here or self.hover == f"choice {i}":
                c.fill(x + 2, y + i, room + 2, 1, PANEL2 if here else PANEL)
            if here:
                c.put(x + 2, y + i, "▌", BAD if type(args) is list else PINK)
            c.put(x + 4, y + i, name, WHITE if here else TEXT, bold=here)
            c.hit(x + 2, y + i, room + 2, f"choice {i}")

    # ── the journal, the settings, long texts ──
    def entry(self, c, x, y, W, e, here, whole=False):
        """A line of the journal; whole: with the name of the program."""
        ok, gap = not e.get("code"), 24 if W >= 80 or not whole else 20
        word = "✓ выполнено" if ok else "✗ прервано" if e["code"] == 130 else "✗ ошибка"
        what = DONE.get("update" if e.get("update") else e["what"], e["what"])
        c.put(x, y, time.strftime("%d.%m.%Y  %H:%M", time.localtime(e["t"])), TEXT if here else DIM)
        c.put(x + gap, y, what, WHITE if here else TEXT, bold=here)
        if whole:
            c.put(x + gap + 16, y, hub.ALL[e["name"]].title if e["name"] in hub.ALL else e["name"], WHITE if here else TEXT, bold=here)
        c.right(x + W, y, lasted(e["secs"]) if e.get("secs") else "", TEXT if here else DIM)
        c.put(x + W - 18, y, word, GOOD if ok else BAD)

    def draw_journal(self, c, t, now):
        self.header(c, t, 1)
        log, W = self.m.log, c.w - 6
        section(c, 3, 4, W, "ЖУРНАЛ", t, f"записей: {len(log)}")
        step = 2 if c.h >= 34 else 1
        room = (c.h - 9) // step
        if not log:
            high = min(28, 2 * (c.h - 12))
            c.pixels((c.w - 30) // 2, 6, scene(30, high, t))
            c.center(7 + high // 2, "Операций с программами ещё не было.", DIM)
        self.line = min(self.line, max(0, len(log) - 1))
        self.first = max(min(self.first, self.line), self.line - room + 1, 0)
        for i, e in enumerate(log[self.first : self.first + room], self.first):
            y, here = 6 + (i - self.first) * step, i == self.line
            if here:
                pill(c, 3, y, W)
            elif self.hover == f"line {i}":
                c.fill(3, y, W, 1, PANEL)
            self.entry(c, 5, y, W - 4, e, here, True)
            c.hit(3, y, W, f"line {i}")
        self.footer(c, t, [("↑↓", "выбор", ""), ("Enter", "вывод операции", "enter"), ("Tab", "раздел", "tab"), ("Q", "закрыть", "q")])

    def draw_settings(self, c, t, now):
        self.header(c, t, 2)

        def line(name, title, words, why):
            if name == "letters":
                return title, (near(self.m.size), len(SIZES)), f"{self.m.size} px", why
            if name == "version":
                k, kind = self.m.known(self.me), self.m.status(self.me)[1]
                state = "проверка" if self.m.looking else dict(new="доступна новая", fine="последняя").get(kind, "не проверена")
                return title, "", state, (f"Версия от {day(k['date'])}. " if k.get("date") and kind == "fine" else "") + why
            if name not in self.m.conf:
                return title, "", words, why
            return title, bool(self.m.conf[name]), words[not self.m.conf[name]], why

        options(c, 3, 4 if c.h > 25 else 3, c.w - 6, [(heading, [line(*a) for a in lines]) for heading, lines in self.settings], self.line, self.hover)
        self.footer(c, t, [("↑↓", "выбор", ""), ("Enter", "изменить", "enter"), ("Tab", "раздел", "tab"), ("Q", "закрыть", "q")])

    def draw_text(self, c, t, title, text):
        """A long text to scroll through. In a report the headings are in capitals, and what a value is called stands before a colon."""
        W, y, reports = min(c.w - 6, 120), 6, self.screen == "reports"
        room = c.h - y - 3
        lines = [s[i : i + W] for s in text.expandtabs().splitlines() for i in range(0, max(1, len(s)), W)]
        self.first = max(0, min(self.first, len(lines) - room))
        section(c, 3, 4, c.w - 6, title, t, f"{min(len(lines), self.first + room)} из {len(lines)}")
        for i, s in enumerate(lines[self.first : self.first + room]):
            name, colon, value = s.partition(": ")
            if reports and s.isupper() and s[0].isalpha():
                c.sweep(3, y + i, s, ARCH, 0, 50)
            elif reports and (colon or s.endswith(":")):
                c.put(3, y + i, name + colon, DIM)
                c.put(3 + len(name + colon), y + i, value, TEXT)
            else:
                c.put(3, y + i, s, TEXT)
        self.footer(c, t, [("↑↓", "прокрутка", ""), ("Esc", "назад", "back"), ("Tab", "раздел", "tab")])

    def draw_reports(self, c, t, now):
        self.header(c, t, 2)
        if self.m.page is None:
            c.center(c.h // 2, "Сбор данных о ноутбуке" + "." * (int(now * 3) % 4), DIM)
            self.footer(c, t, [("Esc", "назад", "back")])
        else:
            self.draw_text(c, t, "СОДЕРЖИМОЕ ОТЧЁТОВ", self.m.page)

    def draw_output(self, c, t, now):
        self.header(c, t, 1)
        self.draw_text(c, t, "СОХРАНЁННЫЙ ВЫВОД", self.text)
