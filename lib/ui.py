"""The screens of the hub: the programs, the work under way, the settings, the journal. The window (window.py) shows them; what they
know and what they can do is the model, an object of tray.py (or a pretended one in the tests)."""

import time
import hub
from draw import *

LATIN = dict(zip("йцукенгшщзфывапролдячсмитьЙЦУКЕНГШЩЗФЫВАПРОЛДЯЧСМИТЬ", "qwertyuiopasdfghjklzxcvbnmqwertyuiopasdfghjklzxcvbnm"))
LETTERS = {
    "P": ["██████╗ ", "██╔══██╗", "██████╔╝", "██╔═══╝ ", "██║     ", "╚═╝     "],
    "U": ["██╗   ██╗", "██║   ██║", "██║   ██║", "██║   ██║", "╚██████╔╝", " ╚═════╝ "],
    "R": ["██████╗ ", "██╔══██╗", "██████╔╝", "██╔══██╗", "██║  ██║", "╚═╝  ╚═╝"],
    "L": ["██╗     ", "██║     ", "██║     ", "██║     ", "███████╗", "╚══════╝"],
    "E": ["███████╗", "██╔════╝", "█████╗  ", "██╔══╝  ", "███████╗", "╚══════╝"],
    "A": [" █████╗ ", "██╔══██╗", "███████║", "██╔══██║", "██║  ██║", "╚═╝  ╚═╝"],
    "M": ["███╗   ███╗", "████╗ ████║", "██╔████╔██║", "██║╚██╔╝██║", "██║ ╚═╝ ██║", "╚═╝     ╚═╝"],
    " ": ["   "] * 6,
}
NAME = "PURPLE PALM"
SHORT = {
    "arch-update": "Обновление системы", "battery-workout": "Тренировка и состояние батареи", "fan-pilot": "Вентиляторы и температура",
    "palm-monitor": "Монитор системы", "purple-palm-hub": "Центр программ",
}  # fmt: skip
KIND = dict(fine=("●", GOOD), new=("▲", WARN), absent=("○", DIM), unfit=("○", MUTED), closed=("○", WARN), unknown=("●", DIM))
AFTER = {  # what removing a program means for the laptop
    "arch-update": "Останутся сам arch-update и его значок в трее.",
    "battery-workout": "Циклы остановятся, батарея вернётся к обычному режиму.",
    "fan-pilot": "Вентилятором снова будет управлять прошивка.",
    "palm-monitor": "Мощностью процессора снова будет управлять система.",
    "purple-palm-hub": "Установленные программы продолжат работать без хаба.",
}
SENT = "отправляются", "не отправляются"
SETTINGS = [  # (heading, [(name, what it is, how it is called when it is on and off, explanation)])
    ("Обновления", [
        ("background", "Проверка в фоне", ("раз в час", "выключена"), "Хаб запускается после входа в систему. Пока окно закрыто, работает только значок в трее."),
        ("notify", "Уведомления", ("включены", "выключены"), "Сообщение без звука, когда для установленной программы доступно обновление."),
        ("early", "Ранние версии", ("устанавливаются", "нет"), "Программы устанавливаются из ветки dev, до переноса в основную версию. Предназначено для тестовых ноутбуков."),
    ]),
    ("Вид", [
        ("motion", "Анимация", ("включена", "выключена"), "Движение звёзд и волн. Без анимации окно почти не расходует заряд."),
        ("letters", "Размер текста", None, "Также изменяется сочетаниями Ctrl+Плюс и Ctrl+Минус. Ctrl+0 возвращает обычный размер."),
    ]),
    ("Отчёты разработчику", [
        ("laptop", "Данные ноутбука", SENT, "Модель, BIOS, процессор, датчики, батарея, таблицы ACPI. Один раз и после обновления BIOS. По ним добавляется поддержка новых моделей."),
        ("errors", "Ошибки программ", SENT, "Конец вывода, если программа не установилась, или журнала, если остановилась её служба."),
        ("daily", "Работа программ", SENT, "Раз в сутки: температура, вентиляторы, состояние батареи, результаты измерений."),
        ("updates", "Обновления системы", SENT, "Итог и журнал каждого обновления через Arch Update."),
        ("report", "Содержимое отчётов", "показать", "Данные, которые отправляются с этого ноутбука. Имена, пароли, сетевые адреса и серийные номера в них не входят."),
    ]),
]  # fmt: skip
QUESTION = """Программы Purple Palm проверены на небольшом числе ноутбуков. Чтобы они поддерживали и этот, хаб может отправлять разработчику \
данные о ноутбуке, ошибки программ, показатели их работы и итоги обновлений системы.

Имена, пароли, сетевые адреса и серийные номера не отправляются. Решение можно изменить в настройках."""
SIZES = 10, 11, 12, 13, 14, 15, 16, 17, 18, 20, 22, 24, 27, 30
DONE = dict(install="Установка", update="Обновление", renew="Обновление хаба", remove="Удаление", purge="Полное удаление")


def ago(t, now):
    s = max(0, now - t)
    if s < 90:
        return "только что"
    if s < 5400:
        return f"{round(s / 60)} мин назад"
    if s < 129600:
        return f"{round(s / 3600)} ч назад"
    return f"{round(s / 86400)} дн. назад"


def day(t):
    return time.strftime("%d.%m.%Y", time.localtime(t))


def near(size):
    """The place of a size of the letters on its slider."""
    return min(range(len(SIZES)), key=lambda i: abs(SIZES[i] - size))


def lasted(s):
    return f"{int(s) // 60}:{int(s) % 60:02d}"


class App:
    def __init__(self, model):
        self.m = model
        self.screen = "work" if model.job else "list"
        self.at = self.button = self.line = self.first = 0  # the program, its button, the line of settings and of the journal
        self.ask = None  # (title, text, [(choice, what it does)])
        self.choice = 0
        self.text = None  # what came out of an earlier installation
        self.code = ""  # with which GitHub is told who is there
        self.quit = False
        busy = [p.name for p in model.job.names] if model.job else []
        first = [i for i, p in enumerate(self.rows) if p.name in busy or not busy and model.status(p)[1] == "new"]
        self.at = first[0] if first else 0
        if not model.conf["asked"] and not model.job:
            self.ask_reports()

    rows = [*hub.PROGRAMS, hub.HUB]

    def ask_reports(self):
        """Once: may reports be sent?"""
        self.ask = "Отчёты разработчику", QUESTION, [
            ("Не отправлять", lambda: self.m.permit(False)), ("Отправлять", lambda: self.m.permit(True)), ("Показать содержимое отчётов", self.show_reports),
        ]  # fmt: skip
        self.choice = 0

    def show_reports(self):
        self.m.show_reports()
        self.screen, self.first = "reports", 0

    @property
    def fps(self):
        return 15 if self.m.job else 8 if self.m.conf["motion"] or self.m.looking else 2

    # ── what can be done with a program ──
    def buttons(self, p):
        kind = self.m.status(p)[1]
        out = [("Войти в GitHub", "login")] if kind == "closed" else [("Обновить", "install")] if kind == "new" else []
        if not p.here:
            return out if kind in ("closed", "unfit") else [("Установить", "install")]
        return out + ([("Открыть", "open")] if p is not hub.HUB else []) + [("Удалить", "remove")]

    def do(self, what):
        p = self.rows[self.at]
        if what == "install":
            self.work("Обновление" if p.here else "Установка", ["install", p.name], [p])
        elif what == "open":
            self.m.open(p)
        elif what == "login":
            self.m.login()
            self.screen = "work"
        elif what == "remove" and p is hub.HUB:
            self.ask = "Удаление хаба", AFTER[p.name] + " Их также можно удалить вместе с хабом.", [
                ("Отмена", None), ("Удалить только хаб", ["remove", p.name]), ("Удалить хаб и все программы", ["remove", "all"]),
                ("Удалить всё вместе с настройками и журналами", ["remove", "all", "--purge"]),
            ]  # fmt: skip
        elif what == "remove":
            self.ask = "Удаление: " + p.title, AFTER[p.name], [
                ("Отмена", None), ("Удалить, настройки и журналы оставить", ["remove", p.name]),
                ("Удалить вместе с настройками и журналами", ["remove", p.name, "--purge"]),
            ]  # fmt: skip
        self.choice = 0

    def work(self, title, args, programs):
        self.m.work(title, args, programs)
        self.screen = "work"

    def renew(self):
        """Everything that has something new, or a look whether there is anything."""
        todo = [p for p in self.rows if self.m.status(p)[1] == "new"]
        if todo:
            self.work("Обновление", ["update"], todo)
        else:
            self.m.look()

    # ── keys and clicks ──
    def key(self, k):
        k = k.split("#")[0]
        if self.ask:
            return self.key_ask(k)
        if self.screen == "work":
            return self.key_work(k)
        k = LATIN.get(k, k)
        if k in ("settings", "s") and self.screen == "list":
            self.m.reload()  # the command in a terminal may have changed them
            self.screen, self.line = "settings", 0
        elif k in ("journal", "j") and self.screen == "list":
            self.screen, self.line, self.first = "journal", 0, 0
        elif k in ("esc", "q", "back") and self.screen != "list":
            if self.text:
                self.text = None
            elif self.screen == "reports" and self.m.conf["asked"]:
                self.screen = "settings"
            else:
                self.screen = "list"
                if not self.m.conf["asked"]:
                    self.ask_reports()
        elif k == "q":
            self.quit = True
        else:
            getattr(self, "key_" + self.screen)(k)

    def key_list(self, k):
        n = len(self.buttons(self.rows[self.at]))
        if k in ("up", "down", "wheelup", "wheeldown"):
            self.at = (self.at + (1 if k.endswith("down") else -1)) % len(self.rows)
            self.button = 0
        elif k in ("left", "right") and n:
            self.button = (self.button + (1 if k == "right" else -1)) % n
        elif k == "enter" and n:
            self.do(self.buttons(self.rows[self.at])[min(self.button, n - 1)][1])
        elif k in ("space", "renew"):
            self.renew()
        elif k.startswith("row "):
            if self.at != int(k[4:]):
                self.at, self.button = int(k[4:]), 0
        elif k.startswith("do "):
            self.do(k[3:])

    def key_ask(self, k):
        n = len(self.ask[2])
        if k in ("up", "down", "wheelup", "wheeldown"):
            self.choice = (self.choice + (1 if k.endswith("down") else -1)) % n
        elif k in ("esc", "enter") or k.startswith("choice "):  # the first one changes nothing
            i = 0 if k == "esc" else self.choice if k == "enter" else int(k[7:])
            args, self.ask = self.ask[2][i][1], None
            if callable(args):
                args()
            elif args:
                rows = {p.name: p for p in self.rows}
                self.work("Удаление", args, [rows[p.name] for p in hub.LEAVING if rows[p.name].here and args[1] in ("all", p.name)])

    def key_work(self, k):
        console = self.m.job.console
        if k in ("wheelup", "wheeldown"):
            console.scroll(3 if k == "wheelup" else -3)
        elif console.code is None:
            if k == "stop":
                console.stop()
            elif k == "enter" and self.code:
                self.m.invite(self.code)
            elif k not in ("drag", "drop"):
                console.key(k)
        elif k in ("enter", "esc", "back", "space", "q", "й"):
            self.m.finish()
            self.screen, self.button, self.code = "list", 0, ""

    @property
    def settings(self):
        """The groups of the page; what Arch Update reports is there only together with Arch Update."""
        return [(heading, [a for a in lines if a[0] != "updates" or self.rows[0].here]) for heading, lines in SETTINGS]

    def key_settings(self, k):
        names = [a[0] for _, lines in self.settings for a in lines]
        if k in ("up", "down", "wheelup", "wheeldown"):
            self.line = (self.line + (1 if k.endswith("down") else -1)) % len(names)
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
        elif k in ("enter", "space", "left", "right", "flip"):
            if name == "report":
                self.show_reports()
            else:
                self.m.set(name, not self.m.conf[name])

    STEPS = dict(up=-1, down=1, wheelup=-3, wheeldown=3, pgup=-15, pgdn=15, home=-9999, end=9999)

    def key_reports(self, k):
        self.first = max(0, self.first + self.STEPS.get(k, 0))

    def key_journal(self, k):
        step = self.STEPS.get(k, 0)
        if self.text:
            self.first = max(0, self.first + step)
        elif k.startswith("line "):
            self.line = int(k[5:])
            k = "enter"
        else:
            self.line = max(0, min(len(self.m.log) - 1, self.line + step))
        if k == "enter" and self.m.log and not self.text:
            self.text, self.first = self.m.output(self.m.log[self.line]), 0

    def close(self):
        self.m.closed()

    def paste(self, text):
        if self.screen == "work":
            self.m.job.console.paste(text)

    # ── drawing ──
    def draw(self, c, now):
        t = now % 86400 if self.m.conf["motion"] else 40.0
        c.clear()
        if self.m.job and self.screen != "work" and not self.ask:
            self.screen = "work"
        getattr(self, "draw_" + self.screen)(c, t, now)
        if self.ask:
            self.draw_ask(c, t)
        ramp = ARCH
        if self.m.job:
            ramp = RUN if self.m.job.code is None else FINE if not self.m.job.code else WRONG
        sky(c, t, ramp)

    def title(self, c, t):
        """PURPLE PALM; returns the row below it."""
        if c.w < 96 or c.h < 36:
            text = " ".join(NAME)
            c.sweep((c.w - len(text)) // 2, 1, text, ARCH, t * 0.12, 32)
            return 3
        wide = sum(len(LETTERS[ch][0]) for ch in NAME)
        x = (c.w - wide) // 2
        left = x
        for ch in NAME:
            for j, row in enumerate(LETTERS[ch]):
                for i, sign in enumerate(row):
                    if sign != " ":
                        col = ARCH((x + i - left) / wide * 0.85 + j * 0.035 - t * 0.12)
                        c.put(x + i, 2 + j, sign, col if sign == "█" else shade(col, 0.45), bold=sign == "█")
            x += len(LETTERS[ch][0])
        c.sweep((c.w - 9) // 2, 8, "by Cactus", ARCH, t * 0.12, 24, bold=False)
        return 11

    def draw_list(self, c, t, now):
        W = min(c.w - 8, 96)
        x, y = (c.w - W) // 2, self.title(c, t)
        new = sum(self.m.status(p)[1] == "new" for p in self.rows)
        note = "проверка обновлений" + "." * (int(now * 3) % 4) if self.m.looking else "нет связи с GitHub" if not self.m.online else ""
        note = note or ("проверено " + ago(self.m.checked, now) if self.m.checked else "проверка ещё не выполнялась")
        section(c, x, y, W, "ПРОГРАММЫ", t, note)
        step = 2 if c.h >= 36 else 1
        y += 2
        for i, p in enumerate(self.rows):
            word, kind = self.m.status(p)
            sign, col = KIND[kind]
            if kind == "closed" and p.here:
                sign = "●"
            here = i == self.at
            if here:
                pill(c, x, y, W, t)
            elif self.hover == f"row {i}":
                c.put(x, y, " " * W, bg=PANEL)
            c.put(x + 2, y, ("▸ " if here else "  ") + p.title, WHITE if here else TEXT if p.here else DIM, bold=here)
            if W >= 90:
                c.put(x + 28, y, SHORT[p.name], TEXT if here else DIM if p.here else MUTED)
            c.right(x + W - 1, y, f"{sign} {word}", TEXT if here and col in (DIM, MUTED) else col)
            c.hit(x, y, W, f"row {i}")
            y += step
        self.details(c, x, y + 1, W, t)
        first = ("Пробел", f"обновить всё ({new})" if new > 1 else "обновить" if new else "проверить", "space")
        hints(c, c.h - 2, [("↑↓", "программа", ""), ("Enter", "выполнить", "enter"), first, ("S", "настройки", "settings"), ("J", "журнал", "journal")], self.hover)

    def details(self, c, x, y, W, t):
        p = self.rows[self.at]
        k = self.m.known(p)
        kind = self.m.status(p)[1]
        section(c, x, y, W, p.title.upper(), t)
        lines = [(s, TEXT) for s in wrap(p.what, W - 4)]
        if p.here:
            s = "Установлено." if not k.get("when") else f"Установлено {day(k['when'])}."
            if kind == "new":
                n = k["news"]
                s += f" Доступна версия от {day(k['date'])}" + (f", изменений: {n}." if n > 0 else ".")
            elif k.get("date"):
                s += f" Версия от {day(k['date'])}."
            lines.append((s, WARN if kind == "new" else DIM))
            if kind == "closed":
                lines.append(("Репозиторий закрыт. Для проверки обновлений требуется вход в GitHub.", WARN))
            if p.here != p.name:
                lines.append((f"Установлена прежняя версия, {p.here.capitalize()}. Обновление сохранит её настройки.", DIM))
            if p is hub.HUB:
                lines.append(("Хаб обновляется самостоятельно, когда окно закрыто.", DIM))
            elif p.own:
                lines.append(("Программа обновляется самостоятельно.", DIM))
        elif kind == "unfit":
            lines += [(s, WARN) for s in wrap(k.get("why") or "Программа не поддерживает этот ноутбук.", W - 4)]
        elif kind == "closed":
            lines.append(("Репозиторий закрыт. Для установки требуется вход в GitHub.", WARN))
        elif k.get("date"):
            lines.append((f"Версия от {day(k['date'])}.", DIM))
        for i, (s, col) in enumerate(lines[: max(1, c.h - 6 - y)]):
            c.put(x + 2, y + 2 + i, s, col)
        y = min(y + 3 + len(lines), c.h - 4)
        a = x + 2
        for i, (name, what) in enumerate(self.buttons(p)):
            a = self.chip(c, a, y, name, "do " + what, i == min(self.button, len(self.buttons(p)) - 1), t) + 2

    def chip(self, c, x, y, text, act, chosen, t):
        """A button; returns the column after it."""
        n = len(text) + 4
        hot = self.hover == act
        for i in range(n):
            tint = shade(ARCH(i / 40 - t * 0.1), 0.62 if hot else 0.5) if chosen else TRACK if hot else PANEL2
            c.put(x + i, y, " ", bg=tint)
        c.put(x + 2, y, text, WHITE if chosen or hot else TEXT, bold=chosen)
        c.hit(x, y, n, act)
        return x + n

    def draw_ask(self, c, t):
        title, text, choices = self.ask
        w = min(c.w - 8, 64)
        lines = [s for part in text.split("\n") for s in wrap(part, w - 6) or [""]]
        x, y = popup(c, w, len(lines) + len(choices) + 5, title, t)
        for i, s in enumerate(lines):
            c.put(x + 3, y + 2 + i, s, TEXT)
        y += len(lines) + 3
        for i, (name, args) in enumerate(choices):
            here = i == self.choice
            if here:
                for j in range(w - 4):
                    c.put(x + 2 + j, y + i, " ", bg=lerp(POPUP, shade((WRONG if type(args) is list else ARCH)(j / 60 - t * 0.1), 0.5), min(1, (w - 4 - j) / 10)))
            col = WHITE if here or self.hover == f"choice {i}" else TEXT
            c.put(x + 3, y + i, ("▸ " if here else "  ") + name, col, bold=here)
            c.hit(x + 2, y + i, w - 4, f"choice {i}")

    def draw_work(self, c, t, now):
        job = self.m.job
        if not job:
            self.screen = "list"
            return self.draw_list(c, t, now)
        con, last = job.console, job.news()
        W = min(c.w - 6, 120)
        x = (c.w - W) // 2
        names = " · ".join(p.title for p in job.names)
        head = job.title.upper() + (f": {names}" if 0 < len(names) < W - 30 else "")
        if last.get("code") and not self.code:
            self.code = last["code"]
            self.m.invite(self.code)
        ramp = RUN if con.code is None else FINE if not con.code else WRONG
        y = 1 if c.h < 32 else 2
        section(c, x, y, W, head, t, lasted((con.ended or now) - con.began), ramp)
        y += 2
        if c.h >= 28 and job.names:
            self.stages(c, x, y, W, job, last, t)
            y += 3
        h = c.h - y - 7
        under = BG if con.full else PANEL  # a program that fills the terminal brings its own background
        if not con.full:
            c.panel(x, y, W, h + 2, under)
        if (con.w, con.h) != (W - 4, h):
            con.size(W - 4, h)
        con.draw(c, x + 2, y + 1, under)
        y = c.h - 4
        if con.code is None:
            if con.secret:
                c.put(x + 2, y, "Требуется пароль пользователя. Введённые знаки не отображаются.", WARN)
            elif con.back:
                c.put(x + 2, y, "Просмотр предыдущего вывода. Прокрутите вниз, чтобы вернуться.", DIM)
            elif self.code:
                c.put(x + 2, y, "Код скопирован. Вставьте его на странице GitHub, которая открылась в браузере."[: W - 2], WARN)
            page = [("Enter", "открыть страницу ещё раз", "enter")] if self.code else []
            hints(c, c.h - 2, [*page, ("Ctrl+C", "прервать", "stop"), ("Колесо", "прокрутка", "")], self.hover)
        else:
            a = c.badge(x + 1, y, "✓ Выполнено" if not con.code else "✗ Не выполнено", GOOD if not con.code else BAD)
            c.put(a + 1, y, self.result(job)[: x + W - a - 1], TEXT)
            gone = job.title == "Удаление" and not con.code and job.names[-1].name == hub.HUB.name
            hints(c, c.h - 2, [("Enter", "закрыть" if gone else "вернуться к списку", "back"), ("Колесо", "прокрутка", "")], self.hover)

    def result(self, job):
        code = job.code
        if not job.names:
            return "Вход в GitHub не выполнен." if code else "Программы из закрытых репозиториев теперь можно установить."
        if not code:
            if job.title == "Удаление":
                return "Программа удалена." if len(job.names) == 1 else "Программы удалены."
            return "Установлена последняя версия." if len(job.names) == 1 else "Установлены последние версии."
        why = {2: "Не удалось загрузить программу.", 3: "Программа не поддерживает этот ноутбук.", 130: "Операция прервана."}
        return why.get(code, f"Код завершения {code}.") + " Вывод сохранён в журнале."

    def stages(self, c, x, y, W, job, last, t):
        over = job.code is not None
        if len(job.names) == 1 and job.title != "Удаление":
            words = ["Загрузка", "Проверка", "Установка"]
            now = dict(download=0, check=1, install=2, done=3).get(last.get("stage"), 0)
            if last.get("stage") == "failed" and len(job.events) > 1:
                now = dict(download=0, check=1, install=2).get(job.events[-2]["stage"], 0)
        else:
            words = [p.title for p in job.names]
            ended = [e["name"] for e in job.events if e["stage"] in ("done", "failed")]
            now = len(set(ended))
        if len(words) * 12 <= W:
            steps(c, x, y, W, words, len(words) if over and not job.code else now, t)
            if over and job.code and now < len(words):  # the step that did not work out
                at = x + now * (W // len(words)) + W // len(words) // 2
                c.put(at, y, "✗", BAD, bold=True)
                c.put(at - len(words[now]) // 2, y + 1, words[now], BAD, bold=True)

    def draw_settings(self, c, t, now):
        W = min(c.w - 6, 124)
        x, y = (c.w - W) // 2, 2 if c.h < 32 else 4
        c.sweep((c.w - 9) // 2, y, "НАСТРОЙКИ", ARCH, t * 0.1, 30)

        def line(name, title, words, why):
            if name == "letters":
                return title, (near(self.m.size), len(SIZES)), f"{self.m.size} px", why
            if name == "report":
                return title, "", words, why
            return title, bool(self.m.conf[name]), words[not self.m.conf[name]], why

        options(c, x, y + 3, W, [(heading, [line(*a) for a in lines]) for heading, lines in self.settings], self.line, self.hover)
        hints(c, c.h - 2, [("↑↓", "выбор", ""), ("Enter", "изменить", "enter"), ("Esc", "назад", "back")], self.hover)

    def draw_text(self, c, t, title, text):
        """A long text to scroll through. In a report the headings are in capitals, and what a value is called stands before a colon."""
        W, y = min(c.w - 8, 110), 2
        x, room = (c.w - W) // 2, c.h - y - 6
        lines = [s[i : i + W] for s in text.expandtabs().splitlines() for i in range(0, max(1, len(s)), W)]
        self.first = max(0, min(self.first, len(lines) - room))
        section(c, x, y, W, title, t, f"{min(len(lines), self.first + room)} из {len(lines)}")
        for i, s in enumerate(lines[self.first : self.first + room]):
            name, colon, value = s.partition(": ")
            if self.screen == "reports" and s.isupper() and s[0].isalpha():
                c.sweep(x, y + 2 + i, s, ARCH, 0, 50)
            elif self.screen == "reports" and (colon or s.endswith(":")):
                c.put(x, y + 2 + i, name + colon, DIM)
                c.put(x + len(name + colon), y + 2 + i, value, TEXT)
            else:
                c.put(x, y + 2 + i, s, TEXT)
        hints(c, c.h - 2, [("↑↓", "прокрутка", ""), ("Esc", "назад", "back")], self.hover)

    def draw_reports(self, c, t, now):
        if self.m.page is None:
            c.center(c.h // 2, "Сбор данных о ноутбуке" + "." * (int(now * 3) % 4), DIM)
            hints(c, c.h - 2, [("Esc", "назад", "back")], self.hover)
        else:
            self.draw_text(c, t, "СОДЕРЖИМОЕ ОТЧЁТОВ", self.m.page)

    def draw_journal(self, c, t, now):
        if self.text:
            return self.draw_text(c, t, "СОХРАНЁННЫЙ ВЫВОД", self.text)
        W = min(c.w - 8, 96)
        x, y = (c.w - W) // 2, 2
        room = c.h - y - 6
        log = self.m.log
        section(c, x, y, W, "ЖУРНАЛ", t, f"записей: {len(log)}")
        if not log:
            c.center(c.h // 2, "Операций с программами ещё не было.", DIM)
        self.first = max(min(self.first, self.line), self.line - room + 1, 0)
        for i, e in enumerate(log[self.first : self.first + room], self.first):
            yy = y + 2 + i - self.first
            here = i == self.line
            if here:
                pill(c, x, yy, W, t)
            c.put(x + 2, yy, time.strftime("%d.%m.%Y  %H:%M", time.localtime(e["t"])), TEXT if here else DIM)
            c.put(x + 22, yy, DONE.get("update" if e.get("update") else e["what"], e["what"]), WHITE if here else TEXT, bold=here)
            c.put(x + 42, yy, hub.ALL[e["name"]].title if e["name"] in hub.ALL else e["name"], WHITE if here else TEXT, bold=here)
            ok = not e.get("code")
            word = "✓ выполнено" if ok else "✗ прервано" if e["code"] == 130 else "✗ ошибка"
            c.put(x + W - 12, yy, word, BAD if not ok else TEXT if here else DIM)
            c.right(x + W - 15, yy, lasted(e["secs"]) if e.get("secs") else "", TEXT if here else DIM)
            c.hit(x, yy, W, f"line {i}")
        hints(c, c.h - 2, [("↑↓", "выбор", ""), ("Enter", "вывод операции", "enter"), ("Esc", "назад", "back")], self.hover)
