"""The pictures of the programs and the palm of the hub, out of whole pixels (pixels.py). Every picture is drawn for the size it is
asked for, so it fits a tile as well as a whole page; what a program shows right now is part of it."""

import random
from PyQt6.QtGui import QColor
import icon, models, rotor
from pixels import *

TEAL, CYAN, BLUE, VIOLET, LILAC, ROSE = pal("#00f5c4", "#00d2ff", "#4f7bff", "#8b5cff", "#d65cff", "#ff5ca8")
EDGE = pal("#1793d1", "#4f7bff", "#8b5cff", "#d65cff", "#ff5ca8")
GROOVE = lerp(TRACK, FAINT, 0.45)  # the empty part of an arc
SHELL = rgb("#6b78a5")


def blend(cs, t):
    t = min(0.9999, max(0, t)) * (len(cs) - 1)
    return lerp(cs[int(t)], cs[int(t) + 1], t % 1)


def picture(name, n, live={}, t=0.0, turn=0.0):
    """The picture of a program, n pixels high and wide: an even number, 14 or more. live: from facts.Watch; turn: how far the fan has
    turned."""
    if name == "arch-update":
        return arch(n)
    if name == "battery-workout":
        return battery(n, tuple(round(v, 2) for v in live.get("cells") or (0.73, 0.91, 0.69)))
    if name == "fan-pilot":
        return fan(n, turn, live.get("rpm", 1700) / live.get("top", 5700))
    if name == "palm-monitor":
        return chip(n, tuple(round(v, 2) for v in live.get("cores") or (0.92, 0.57, 0.71, 0.34)))
    return scene(n, n, t)


# ── Fan Pilot ──
FAN = "arctic-p12"


def fan(n, turn=0.0, part=0.3):
    """The fan of Fan Pilot, drawn by its own code (rotor.py, models.py): with the dial for the speed if there is room for one."""
    side, thick, radius = models.sizes(n // 2, 1, n >= 20)
    steps = models.steps(FAN, radius)
    moving = _blades(side, radius, int(turn * models.model(FAN)[2] * steps) % steps, steps)
    fixed = _still(side, radius, thick, round(min(1, part) * 40) / 40 if n >= 20 else 0)
    return [[a or b for a, b in zip(r, s)] for r, s in zip(fixed, moving)]


@functools.lru_cache(96)
def _blades(side, radius, step, steps):
    img, hues = rotor.blades(FAN, side, radius, step, steps), [None] + [QColor(v).getRgb()[:3] for v in rotor.tones(TEAL)[1:]]
    return [[hues[img.pixelIndex(x, y)] for x in range(side)] for y in range(side)]


@functools.lru_cache(96)
def _still(side, radius, thick, part):
    img = rotor.still(FAN, side, radius, thick, TEAL, part, None, lambda v: blend(EDGE, v * 2))
    look = lambda p: None if not p.alpha() else GROOVE if p.getRgb()[:3] == TRACK else p.getRgb()[:3]
    return [[look(QColor.fromRgba(img.pixel(x, y))) for x in range(side)] for y in range(side)]


# ── Palm Monitor ──
def shares(loads, most):
    """So many cores that every column still has room: neighbours go together."""
    k = len(loads)
    n = next((n for n in range(min(k, most), 2, -1) if k % n == 0), min(k, most, 4))
    parts = [loads[i * k // n : (i + 1) * k // n] for i in range(n)]
    return [sum(p) / len(p) for p in parts]


@functools.lru_cache(64)
def chip(n, loads):
    """A processor: a frame with contacts, inside a column for every core."""
    m, edge = blank(n, n), lambda x, y: blend(EDGE, (x + y) / 2 / n)
    line, gap = 1 if n < 20 else 2 if n < 36 else 3, 1 if n < 36 else 2
    legs = 1 if n < 18 else 2 if n < 24 else 3 if n < 36 else 4
    pin, pitch = (1, 2) if n < 24 else (1, 3) if n < 36 else (2, 5)
    count = (n - 2 * line - 1) // pitch
    a = (n - (count - 1) * pitch - pin) // 2
    for i in range(count):
        for y in 0, n - legs:
            rect(m, a + i * pitch, y, pin, legs, edge)
    top, high, inside = legs + line, n - 2 * legs - 2 * line, n - 2 * line - 2 * gap
    rect(m, 0, legs, n, n - 2 * legs, edge)
    rect(m, line, top, n - 2 * line, high, None)
    loads = shares(loads, (inside + gap) // (2 + gap - (n < 20)))
    k = len(loads)
    wide = (inside - (k - 1) * gap) // k
    left = line + gap + (inside - k * wide - (k - 1) * gap) // 2
    seg = 1 if n < 20 else 2 if n < 36 else 3
    rows = (high - 2 * gap + 1) // (seg + 1)
    base = top + high - gap - (high - 2 * gap + 1 - rows * (seg + 1)) // 2
    for i, load in enumerate(loads):
        col, on = (TEAL, BLUE, VIOLET, ROSE)[i % 4], max(1, round(load * rows))
        for s in range(rows):
            hue = lerp(col, WHITE, 0.35) if s == on - 1 else col if s < on else lerp(BG, col, 0.24)
            rect(m, left + i * (wide + gap), base - s * (seg + 1) - seg, wide, seg, hue)
    return m


# ── Battery Workout ──
@functools.lru_cache(64)
def battery(n, cells):
    """A battery that lies: an outline, a gap, a plain bar for every cell."""
    m, k = blank(n, n), len(cells)
    nub, high = 1 if n < 20 else 2, {14: 2, 16: 2, 22: 3, 26: 4, 44: 8}.get(n, max(1, round(n * 0.17)))
    high = max(1, min(high, (n - k - 3) // k))
    w, h = n - nub, k * high + k + 3
    top = (n - h) // 2
    rect(m, 1, top, w - 2, h, SHELL)
    rect(m, 0, top + 1, w, h - 2, SHELL)
    rect(m, 1, top + 1, w - 2, h - 2, None)
    knob = max(2, round(h * 0.36))
    knob += (h - knob) % 2
    rect(m, w, top + (h - knob) // 2, nub, knob, SHELL)
    for i, level in enumerate(cells):
        y, room, col = top + 2 + i * (high + 1), w - 4, (TEAL, BLUE, ROSE)[i % 3]
        full, tip = round(min(1, max(0, level)) * room), 1 if n < 36 else 2
        rect(m, 2, y, room, high, lerp(BG, col, 0.18))
        rect(m, 2, y, full, high, lerp(BG, col, 0.76))
        rect(m, 2 + max(0, full - tip), y, min(tip, full), high, lerp(col, WHITE, 0.45))
    return m


# ── Arch Update ──
LOGO = {  # its left half, row by row: the first pixel and the one after the last; the right half is the same
    14: "0-0 6-7 6-7 5-7 5-7 4-7 4-7 3-7 3-6 2-6 2-5 1-4 1-3 0-0",
    18: "0-0 8-9 8-9 7-9 7-9 6-9 6-9 5-9 5-9 4-9 4-8 3-7 3-7 2-6 2-5 1-4 1-2 0-0",
    22: "0-0 10-11 10-11 9-11 9-11 8-11 8-11 7-11 7-11 6-11 6-11 5-11 5-10 4-9 4-8 3-8 3-8 2-8 2-6 1-4 1-2 0-0",
    26: "0-0 12-13 12-13 11-13 11-13 10-13 10-13 9-13 9-13 8-13 8-13 7-13 7-13 6-13 6-12 5-11 5-10 4-10 4-10 3-10 3-10 2-8 2-6 1-4 1-2 0-0",
    36: "0-0 17-18 17-18 16-18 16-18 15-18 15-18 14-18 14-18 13-18 13-18 12-18 12-18 11-18 11-18 10-18 10-18 9-18 9-18 8-18 8-18 7-17 7-16 6-15 6-15 5-14 5-14 4-14 4-14 3-14 3-13 2-10 2-7 1-4 1-2 0-0",
    44: "0-0 0-0 21-22 21-22 20-22 20-22 19-22 19-22 18-22 18-22 17-22 17-22 16-22 16-22 15-22 15-22 14-22 14-22 13-22 13-22 12-22 12-22 11-22 11-22 10-20 10-19 9-19 9-18 8-18 8-18 7-18 7-18 6-18 6-18 5-18 5-17 4-14 4-12 3-9 3-7 2-5 2-3 0-0 0-0",
}  # fmt: skip


@functools.lru_cache(8)
def arch(n):
    """The logo of Arch Linux."""
    size = max(k for k in LOGO if k <= n)
    m, a = blank(n, n), (n - size) // 2
    for y, row in enumerate(LOGO[size].split()):
        lo, hi = map(int, row.split("-"))
        for x in (*range(lo, hi), *range(size - hi, size - lo)):
            m[y + a][x + a] = blend((EDGE[0], VIOLET, ROSE), (x + 1.15 * (size - 1 - y) - 1) / (1.55 * size))
    return m


# ── Purple Palm ──
LEAVES = (  # the bend and the tip of every leaf, as parts of its reach; the first two hang behind the trunk
    (-0.20, 0.02, -0.36, 0.74), (0.22, 0.02, 0.40, 0.72), (-0.46, -0.16, -0.76, 0.62), (0.48, -0.16, 0.80, 0.58),
    (-0.56, -0.62, -1.06, 0.26), (0.58, -0.62, 1.08, 0.22), (-0.08, -0.84, -0.52, -0.60), (0.12, -0.84, 0.58, -0.56),
    (-0.34, -0.86, -0.96, -0.20), (0.36, -0.86, 1.00, -0.18),
)  # fmt: skip
WOOD, NUTS = (201, 165, 255), ((150, 96, 190), (188, 134, 226))
FROND, DUSK = pal("#6f4dff", "#9a5cff", "#d65cff", "#ff5ca8", "#ff86bd"), pal("#ff7ab8", "#ff5ca8", "#d65cff", "#8b5cff", "#4f7bff")


@functools.lru_cache(64)
def palm(w, h, grow, sway):
    """The purple palm: a trunk with rings and leaves that hang. grow: 0..1, the trunk comes first, then the leaves."""
    m = blank(w, h)
    far = min(w * 0.47, h * 0.54)
    top, foot, girth = (w * 0.50, far * 0.86), w * 0.40, max(0.8, w / 26)
    ring = 3 if h > 24 else 2
    for y in range(h - 1, round(top[1]) - 1, -1):
        s = (h - 1 - y) / max(1, h - 1 - top[1])
        if s > min(1, grow / 0.45):
            break
        x, g = foot + (top[0] - foot + sway * 0.5) * math.sin(s * math.pi / 2), girth * (1.5 - 0.6 * min(1, s * 1.6))
        a, b = round(x - g), round(x + g)
        for q in range(max(0, a), min(w, b + 1)):
            m[y][q] = shade(WOOD, 0.50 if (h - 1 - y) % ring == ring - 1 else 1.0 if q <= a + (b - a) // 3 else 0.72)
    out = min(1, (grow - 0.4) / 0.6)
    if out <= 0:
        return m
    for z, (bx, by, tx, ty) in enumerate(LEAVES):
        behind, steps, last = z < 2, max(4, int(far * 2.6)), None
        for i in range(round(steps * ease(out * 1.6 - z * 0.06)) + 1):
            s = i / steps
            x = top[0] + far * (2 * s * (1 - s) * bx + s * s * tx) + sway * (0.5 + s * 1.2)
            y, q = round(top[1] + far * (2 * s * (1 - s) * by + s * s * ty)), round(x)
            if q == last or not 0 <= q < w:
                continue
            last, hue = q, shade(blend(FROND, 0.5 + (x - w * 0.5) / (2 * far)), 0.55 if behind else 1)
            hang = round(max(0, math.sin(math.pi * min(1, 0.10 + s * 0.88))) * far * (0.13 if behind else 0.21))
            hang -= hang > 1 and q % 3 == 0
            for d in range(hang + 1):
                if 0 <= y + d < h:
                    m[y + d][q] = lerp(hue, WHITE, 0.34) if d == 0 and not behind else hue if d <= hang * 0.45 else shade(hue, 0.64)
    if w >= 30 and out > 0.8:
        for dx, dy in (-2, 1), (1, 2):
            rect(m, round(top[0]) + dx, round(top[1]) + dy, 2, 2, lambda x, y: NUTS[1 - y % 2])
    return m


def sun(m, cx, cy, r, k, t):
    """A disc that goes down in stripes."""
    step = max(2, r * 0.26)
    for y in range(max(0, math.floor(cy - r)), min(len(m), math.ceil(cy + r) + 1)):
        v = (y - cy) / r
        if abs(v) > 1 or v > -0.05 and (y - cy + t) % step < (0.10 + 0.62 * max(0, v)) * step:
            continue
        half, col = math.sqrt(r * r - (y - cy) ** 2), lerp(BG, blend(DUSK, (v + 1) / 2), k * (0.82 + 0.18 * v))
        for x in range(max(0, math.ceil(cx - half)), min(len(m[0]), math.floor(cx + half) + 1)):
            m[y][x] = col


def sea(m, y0, cx, wide, k, t):
    """Water below row y0: short lines that drift, brighter under the sun."""
    w = len(m[0])
    for y in range(y0, len(m)):
        d, g = y - y0, random.Random(y * 7 + 3)
        x = (g.random() * 12 + t * (1.2 + d * 0.5) * (1 if y % 2 else -1)) % 14 - 14
        while x < w:
            n = 2 + int(g.random() * (4 + d))
            for i in range(max(0, round(x)), min(w, round(x) + n)):
                near, out = max(0, 1 - abs(i - cx) / (wide * (0.55 + d * 0.07))), min(1, 1.6 - 3.2 * abs(i - cx) / w)
                if out > 0:
                    m[y][i] = lerp(BG, lerp(blend(EDGE, i / w), ROSE, near), (0.10 + 0.62 * near) * out * k)
            x += n + 2 + int(g.random() * 6)


LITTLE = """
..###...###...
.#####.#####..
##..#####..##.
#..#######..##
..##.###.##..#
.##..##...##..
.#...##....#..
....##........
....##........
....##........
...##.........
...##.........
...##.........
.######.......""".split()


@functools.lru_cache(4)
def little(w, h):
    """The palm of the icon, for places where the leaves of the big one would run together."""
    grid, m = icon.PALM if min(w, h) >= 22 else LITTLE, blank(w, h)
    n = len(grid)
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            a, b = x + (w - n) // 2, y + (h - n) // 2
            if ch == "#" and 0 <= a < w and 0 <= b < h:
                hue = icon.colour(x * 21 / (n - 1), y * 21 / (n - 1))
                m[b][a] = lerp(hue, WHITE, 0.34) if y < n / 2 and (y == 0 or grid[y - 1][x] != "#") else hue
    return m


def scene(w, h, t, grow=1.0, rise=1.0):
    """The palm before the sun, above the water. rise and grow, 0..1: the sun comes up, the palm grows."""
    if h < 24:
        return little(w, h)
    t, large = math.floor(t * 8) / 8, h > 32
    return _scene(w, h, t % 1024, round(grow * 48) / 48, round(rise * 32) / 32, large)


@functools.lru_cache(4)
def _scene(w, h, t, grow, rise, large):
    m, horizon, r = blank(w, h), round(h * 0.82), h * (0.40 if large else 0.36)
    sun(m, w * 0.5, h * 0.43 + (1 - ease(rise)) * h * 0.75, r, 0.62 if large else 0.36, t * 2)
    rect(m, 0, horizon, w, h, None)
    if rise > 0.05:
        sea(m, horizon, w * 0.5, r, min(1, rise * 1.6), t)
    a, sway = round(h * 0.94), round(0.35 * math.sin(math.floor(t * 4) / 4 * 1.3), 2)
    stamp(m, palm(a, round(h * 0.88), grow, sway), round(w * 0.52 - a / 2), 0)
    return m
