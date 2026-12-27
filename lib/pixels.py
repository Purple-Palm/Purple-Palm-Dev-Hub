"""Parts out of whole pixels, for the screens of all programs (docs/style.md): letters and digits, plates, buttons, small charts, the
bottom line, and the way things appear. A pixel is one column wide and half a row high, see Canvas.pixels().

A picture is a list of rows of colours, None is transparent. Each program has a copy of this file; its own pictures belong elsewhere.
"""

import functools
from draw import *

SIGNS = {  # eight pixels high
    "0": ".####. ##..## ##..## ##..## ##..## ##..## ##..## .####.", "1": "..##.. .###.. ..##.. ..##.. ..##.. ..##.. ..##.. ######",
    "2": ".####. ##..## ....## ...##. ..##.. .##... ##.... ######", "3": ".####. ##..## ....## ..###. ....## ....## ##..## .####.",
    "4": "...##. ..###. .####. ##.##. ##.##. ###### ...##. ...##.", "5": "###### ##.... ##.... #####. ....## ....## ##..## .####.",
    "6": ".####. ##..## ##.... #####. ##..## ##..## ##..## .####.", "7": "###### ....## ...##. ...##. ..##.. ..##.. ..##.. ..##..",
    "8": ".####. ##..## ##..## .####. ##..## ##..## ##..## .####.", "9": ".####. ##..## ##..## .##### ....## ....## ##..## .####.",
    "A": ".####. ##..## ##..## ###### ##..## ##..## ##..## ##..##", "B": "#####. ##..## ##..## #####. ##..## ##..## ##..## #####.",
    "C": ".####. ##..## ##.... ##.... ##.... ##.... ##..## .####.", "D": "#####. ##..## ##..## ##..## ##..## ##..## ##..## #####.",
    "E": "###### ##.... ##.... #####. ##.... ##.... ##.... ######", "F": "###### ##.... ##.... #####. ##.... ##.... ##.... ##....",
    "G": ".####. ##..## ##.... ##.### ##..## ##..## ##..## .####.", "H": "##..## ##..## ##..## ###### ##..## ##..## ##..## ##..##",
    "I": "#### .##. .##. .##. .##. .##. .##. ####", "J": "....## ....## ....## ....## ....## ....## ##..## .####.",
    "K": "##..## ##..## ##.##. ####.. ####.. ##.##. ##..## ##..##", "L": "##.... ##.... ##.... ##.... ##.... ##.... ##.... ######",
    "M": "##....## ###..### ######## ##.##.## ##.##.## ##....## ##....## ##....##", "N": "##...## ###..## ####.## ####### ##.#### ##..### ##...## ##...##",
    "O": ".####. ##..## ##..## ##..## ##..## ##..## ##..## .####.", "P": "#####. ##..## ##..## ##..## #####. ##.... ##.... ##....",
    "Q": ".####. ##..## ##..## ##..## ##..## ##..## ##.##. .##.##", "R": "#####. ##..## ##..## ##..## #####. ##.##. ##..## ##..##",
    "S": ".####. ##..## ##.... .###.. ...##. ....## ##..## .####.", "T": "###### ..##.. ..##.. ..##.. ..##.. ..##.. ..##.. ..##..",
    "U": "##..## ##..## ##..## ##..## ##..## ##..## ##..## .####.", "V": "##..## ##..## ##..## ##..## ##..## ##..## .####. ..##..",
    "W": "##....## ##....## ##....## ##.##.## ##.##.## ######## ###..### ##....##", "X": "##..## ##..## .####. ..##.. ..##.. .####. ##..## ##..##",
    "Y": "##..## ##..## ##..## .####. ..##.. ..##.. ..##.. ..##..", "Z": "###### ....## ...##. ..##.. .##... ##.... ##.... ######",
    ":": ".. .. ## ## .. ## ## ..", "-": ".... .... .... #### #### .... .... ....", " ": "... ... ... ... ... ... ... ...",
}  # fmt: skip
VIOLET = rgb("#8b5cff")
ASH = pal("#232b42", "#46506f")  # the darkest and the brightest pixel of a picture without its colours
DOT = ((1, 8), (2, 16), (4, 32), (64, 128))  # the points of a sign of braille, by row and column


# ── pictures ──
def blank(w, h):
    return [[None] * w for _ in range(h)]


def rect(m, x, y, w, h, col):
    """A filled rectangle; col: a colour or colour(x, y)."""
    for j in range(max(0, y), min(len(m), y + h)):
        for i in range(max(0, x), min(len(m[0]), x + w)):
            m[j][i] = col(i, j) if callable(col) else col


def stamp(m, s, x, y):
    """One picture into another."""
    for j, r in enumerate(s):
        if 0 <= y + j < len(m):
            for i, p in enumerate(r):
                if p is not None and 0 <= x + i < len(m[0]):
                    m[y + j][x + i] = p


def grey(m, k=1.0):
    """The same picture without its colours; k below 1: nearly gone."""
    ash = lambda p: lerp(*ASH, min(1, max(p) / 255 * 0.55 + sum(p) / 765 * 0.45))
    return [[None if p is None else lerp(BG, ash(p), k) for p in r] for r in m]


def noise(x, y, z=0):
    """For the same place the same number from 0 to 1, every time."""
    n = (x * 374761393 + y * 668265263 + z * 2147483647) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65536


# ── letters ──
def wide(text):
    """How many columns letters() takes for it."""
    return sum(len(SIGNS[ch].split()[0]) + 1 for ch in text) - 1


def letters(c, x, y, text, ramp=ARCH, t=0, span=70, k=1.0):
    """Letters and digits four rows high. k below 1: they come together out of single pixels. Returns the column after them."""
    x0 = x
    for ch in text:
        rows = SIGNS[ch].split()
        img = blank(len(rows[0]), 8)
        for j, r in enumerate(rows):
            for i, p in enumerate(r, x):
                n = noise(i, j, 5) * 0.55 + 0.25 * min(1, (i - x0) / span)
                if p == "#" and n <= k:
                    col = lerp(ramp(i / span - t), WHITE, 0.34 - 0.06 * j)
                    img[j][i - x] = col if k >= 1 else lerp(WHITE, col, (k - n) * 5)
        c.pixels(x, y, img)
        x += len(rows[0]) + 1
    return x


# ── plates, buttons, charts ──
def plate(c, x, y, w, h, t=0, look="", tint=PANEL, ramp=ARCH):
    """A plate with cut corners. look: "on" is chosen, "over" lies under the mouse, "empty" is a place where nothing is yet."""
    n = h * 2
    if look == "empty":
        tint = lerp(BG, PANEL, 0.45)
        edge = lambda i, j, along: FAINT if along % 4 < 2 else None
    elif look == "on":
        edge = lambda i, j, along: ramp(i / 120 + j / 160 - t * 0.12)
    else:
        edge = lambda i, j, along: FAINT if look else tint
    c.fill(x + 1, y + 1, w - 2, h - 2, tint)
    c.pixels(x + 1, y, [[edge(i, 0, i) for i in range(1, w - 1)], [tint] * (w - 2)])
    c.pixels(x + 1, y + h - 1, [[tint] * (w - 2), [edge(i, n - 1, w - 1 - i) for i in range(1, w - 1)]])
    c.pixels(x, y, [[None]] + [[edge(0, j, n - 1 - j)] for j in range(1, n - 1)] + [[None]])
    c.pixels(x + w - 1, y, [[None]] + [[edge(w - 1, j, j)] for j in range(1, n - 1)] + [[None]])


def button(c, x, y, text, on, t, key, hot=False):
    """A button of three rows with cut corners; `on`: the chosen one, `hot`: under the mouse. Returns the column after it."""
    w, m = len(text) + 6, blank(len(text) + 6, 6)
    tint = (lambda i, j: shade(ARCH(i / 60 - t * 0.1), 0.75 if hot else 0.62)) if on else FAINT if hot else PANEL2
    rect(m, 0, 2, w, 2, tint)
    rect(m, 1, 1, w - 2, 4, tint)
    c.pixels(x, y, m)
    c.put(x + 3, y + 1, text, WHITE if on or hot else TEXT, bold=on)
    c.hit(x, y, w, key, 3)
    return x + w


def dots(c, x, y, w, h, values, ramp):
    """A small chart: numbers from 0 to 1, two to a column, the newest on the right, as a line of dots over a soft fill. None leaves a gap."""
    values = values[-2 * w :]
    ys = [None] * (2 * w - len(values)) + [None if v is None else min(h * 4 - 1, max(0, round((1 - v) * (h * 4 - 1)))) for v in values]
    for i in range(w):
        pair, col = ys[i * 2 : i * 2 + 2], ramp(i / 90)
        if pair == [None, None]:
            continue
        top = min(v for v in pair if v is not None) // 4
        for j in range(top, h):
            sign = sum(DOT[v % 4][s] for s, v in enumerate(pair) if v is not None and v // 4 == j)
            c.put(x + i, y + j, chr(0x2800 + sign) if sign else " ", col, lerp(c.bg[y + j][x + i], col, max(0.05, 0.20 - 0.05 * (j - top))))


def footer(c, t, act, keys, note="", sign=GOOD, hover=None):
    """The bottom line. act: what the space bar does, (words, colour, key); keys: [("Enter", "открыть", "enter"), ...], a click does the
    third; note: a state for the right corner, its first letter is a sign in the colour `sign`."""
    y, x = c.h - 2, 3
    if act:
        text, col, key = act
        x = c.badge(3, y, text, col, k=0.36 if hover == key + "#hint" else 0.24)
        c.put(x + 1, y, "Пробел", DIM)
        x += 7
        c.hit(3, y - 1, x - 3, key + "#hint", 3)
    size = lambda: sum(len(k) + len(s) + 4 for k, s, _ in keys) - 3
    room = c.w - 3 - (len(note) + 3 if note else 0)
    while keys and x + 3 * bool(act) + size() > room:  # what cannot be clicked goes first, then the state
        idle = next((k for k in keys if not k[2]), None)
        if idle:
            keys = [k for k in keys if k is not idle]
        elif note:
            note, room = "", c.w - 3
        else:
            keys = keys[1:]
    x = max(x + 3 * bool(act), min((c.w - size()) // 2, room - size()))
    for k, s, key in keys:
        hot = key and hover == key + "#hint"
        c.put(x, y, k, WHITE if hot else TEXT)
        c.put(x + len(k) + 1, y, s, TEXT if hot else DIM)
        if key:
            c.hit(x - 1, y - 1, len(k) + len(s) + 3, key + "#hint", 3)
        x += len(k) + len(s) + 4
    c.right(c.w - 3, y, note, DIM)
    c.put(c.w - 3 - len(note), y, note[:1], sign)


# ── how things appear ──
def dissolve(c, k, x=0, y=0, w=None, h=None, z=0):
    """A part of the screen comes together out of single cells, k: 0..1; what has just come is bright. z: another order."""
    if k >= 1:
        return
    for j in range(max(0, y), min(c.h, c.h if h is None else y + h)):
        for i in range(max(0, x), min(c.w, c.w if w is None else x + w)):
            n = noise(i // 2, j, z)
            if n > k:
                c.ch[j][i], c.bg[j][i] = " ", BG
            elif k - n < 0.13:
                g = 0.32 * (1 - (k - n) / 0.13)
                c.fg[j][i] = lerp(c.fg[j][i], WHITE, g)
                if c.bg[j][i] is not BG:
                    c.bg[j][i] = lerp(c.bg[j][i], VIOLET, g)


@functools.lru_cache(16)
def _order(m):
    """The pixels of a picture in the order in which they come, and the picture before the first one is there."""
    return sorted((-y + 6 * noise(x, y, 9), x, y) for y, r in enumerate(m) for x, p in enumerate(r) if p is not None), grey(m, 0.42)


def assemble(full, part):
    """A picture that is put together as far as `part` of 0..1: its pixels fall into their places, the lowest first."""
    if part >= 1:
        return full
    order, pale = _order(tuple(map(tuple, full)))
    m, h = [r[:] for r in pale], len(full)
    done = part * len(order)
    fall = max(10, len(order) * 0.05)
    for i, (_, x, y) in enumerate(order[: math.ceil(done)]):
        k = min(1, (done - i) / fall)
        if k >= 1:
            m[y][x] = full[y][x]
        else:
            yy = round(y * k * k + (y - h * 0.8) * (1 - k * k))
            if 0 <= yy < h:
                m[yy][x] = lerp(WHITE, full[y][x], 0.35 + 0.4 * k)
    return m
