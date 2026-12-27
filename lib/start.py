"""The start of the hub: the palm, then a look at the laptop and at the programs on it, about two and a half seconds in all. Nothing is
pretended: a line appears when its answer is there. GitHub may take longer than that, so nobody waits for it here."""

from art import *

BOOT, MOVE = 1.0, 0.3  # seconds: the palm alone, and on its way to the left
CYAN = rgb("#00d2ff")


def fit(text, room, end=False):
    """A value for a narrow window: its last parts are left out; with `end` only the last one stays."""
    parts = text.split(", ")
    if end and len(text) > room:
        return parts[-1][:room]
    while len(", ".join(parts)) > room and len(parts) > 1:
        parts.pop()
    return ", ".join(parts)[:room]


class Start:
    def __init__(self, rows, programs):
        self.rows, self.programs = rows, programs  # rows: from Model.scan(); more of them come while this is shown
        self.began = self.next = self.at = self.part = 0
        self.pace = 0.1
        self.shown = 0  # so many of the rows can be seen
        self.over = False

    def step(self, now):
        """Shows the next line if it is time for it and its answer is there."""
        if not self.began:
            self.began, self.next, self.at = now, now + BOOT + MOVE, now
        while not self.over and now >= self.next and self.shown < len(self.rows):
            if self.rows[self.shown] is None:
                self.over = True
                break
            self.shown += 1
            self.pace = 0.35 if self.done else 0.17 if self.shown > 3 else 0.08
            self.next = max(self.next, now - 0.05) + self.pace
        aim = 1 if self.done else self.shown / (5 + len(self.programs))
        self.part += (aim - self.part) * (1 - 0.5 ** ((now - self.at) * 16))
        self.at = now

    @property
    def done(self):
        return self.rows[self.shown : self.shown + 1] == [None]

    def draw(self, c, t, now, app):
        self.step(now)
        s = now - self.began
        c.clear()
        big = c.w >= 120 and c.h >= 34
        h = 28 if not big else 44 if c.h < 38 or c.w < 132 else 52
        top = max(1, (c.h - h // 2 - 9) // 2)
        if s < BOOT:
            self.boot(c, t, s / BOOT, 76 if big else 56, h, top)
        else:
            self.scan(c, t, now, s - BOOT, big, h, top, app)
        if s >= BOOT or top + h // 2 + 6 < c.h - 3:
            x = (c.w - 31) // 2
            c.put(x, c.h - 2, "Любая клавиша", TEXT)
            c.put(x + 14, c.h - 2, "открыть программы", DIM)
        c.hit(0, 0, c.w, "skip", c.h)
        sky(c, t, k=1.25 * min(1, s), waves=False)

    def boot(self, c, t, k, w, h, y):
        """The sun rises, the palm grows, the name comes together. k: 0..1"""
        c.pixels((c.w - w) // 2, y, scene(w, h, t, min(1, max(0, (k - 0.10) / 0.70)), min(1, k / 0.70)))
        y += h // 2 + 1
        if k > 0.3:
            letters(c, (c.w - wide("PURPLE PALM")) // 2, y, "PURPLE PALM", ARCH, t * 0.12, 80, (k - 0.3) / 0.6)
        c.sweep((c.w - 13) // 2, y + 5, "D E V   H U B", ARCH, 0.3, 40, k=ease((k - 0.65) / 0.3))

    def scan(self, c, t, now, s, big, h, top, app):
        """The palm moves to the side and makes room for what has been found."""
        w, move, titles = 30 if not big else 48 if h < 50 else 56, ease(s / MOVE), [p.title for p in self.programs]
        side, y = max(0, (c.w - 160) // 2), max(4, (c.h - 30) // 2)  # in the middle of a very large window
        app.header(c, t, None, move, "")
        c.pixels(round((c.w - w) // 2 * (1 - move) + (side + 2) * move), round(top + (y - top) * move), scene(w, h, t))
        if s < MOVE / 2:
            return
        x, tab = side + w + (4 if big else 5), 24 if big else 21
        W = c.w - side - 3 - x
        room = W // len(titles)
        tiles = big and room > max(map(len, titles))
        rows = self.rows[: self.shown]
        laptop, found = [r for r in rows if r[0] not in titles], [r for r in rows if r[0] in titles]
        ramp = FINE if self.done else RUN
        section(c, x, y, W, "ИНИЦИАЛИЗАЦИЯ СИСТЕМЫ", t, f"{s + BOOT:.1f} с".replace(".", ","), ramp)
        y += 2
        if big and (c.h >= 38 or not tiles):
            a = letters(c, x, y, str(round(self.part * 100)), ramp, t * 0.1)
            c.put(a + 1, y + 1, "%", WHITE, bold=True)
            c.put(a + 1, y + 2, "Готово" if self.done else "Поиск программ" if found or len(laptop) > 3 else "Проверка ноутбука", TEXT)
            y += 5
            bar(c, x, y, W, self.part, t, ramp)
        else:
            bar(c, x, y, W - 6, self.part, t, ramp)
            c.right(x + W, y, f"{round(self.part * 100)} %", WHITE, bold=True)
        y += 2
        if big:
            section(c, x, y, W, "НОУТБУК", t)
            y += 1
        for i, (what, value, _) in enumerate(laptop):
            c.put(x, y + i, "✓", GOOD, bold=True)
            c.put(x + 2, y + i, what, DIM)
            c.put(x + tab, y + i, fit(value, W - tab), TEXT)
        y += 5
        section(c, x, y, W, "ПРОГРАММЫ", t, f"найдено: {sum(bool(p.here) for p, _ in zip(self.programs, found))}")
        y += 1 + tiles
        for i, p in enumerate(self.programs):
            a, b = (x + i * room, y + 9) if tiles else (x, y + i)
            if i < len(found):
                sign, col, word, _ = app.state(p)
                k, word = 1, f"{sign} {word}"
            elif i == len(found) and (found or len(laptop) > 3):
                k, word, col = min(0.95, max(0, 1 - (self.next - now) / 0.17)), "поиск" + "." * (int(now * 8) % 4), CYAN
            else:
                k, word, col = 0, "ожидание", FAINT
            if tiles:
                self.search(c, a, y, p, k)
            c.put(a, b, p.title, WHITE if k == 1 and p.here else TEXT if k == 1 else MUTED, bold=k == 1 and bool(p.here))
            c.put(a if tiles else a + tab, b + tiles, word, col)
        y += 12 if tiles else len(titles) + 1
        if self.done and y < c.h - 3:
            word, col = app.versions()
            c.put(x, y, "✓" if col == GOOD else "○" if col == WARN else "⠋⠙⠹⠸⠼⠴⠦⠧"[int(now * 10) % 8], col, bold=True)
            c.put(x + 2, y, "GitHub", DIM)
            c.put(x + tab, y, word[: W - tab], TEXT)
        dissolve(c, ease((s - MOVE / 2) / 0.35), x - 1, 3, z=3)

    def search(self, c, x, y, p, k):
        """The picture of a program. A line of light runs down over it and leaves its colours behind if the program is there."""
        full, line = picture(p.name, 16, turn=0.05), round(k * 17)
        after, before = full if p.here else grey(full), grey(full, 0.22)
        if 0 < k < 1:
            light = [q and WHITE for q in full[min(line, 15)]]
            after = [after[j] if j < line else light if j == line else before[j] for j in range(16)]
        c.pixels(x, y, after if k else before)
