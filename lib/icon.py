"""The icon of the hub: a palm out of pixels, always in the colours of the program; the state is told by the sign beside its trunk.
The same rule, the same digits and the same signs as in the icon of Arch Update (its lib/tray.py).
python3 lib/icon.py > share/purplepalmhub.svg writes the one for menus and windows."""

from draw import lerp, pal

PALM = """
......................
...#####.....#####....
.#########.#########..
###...###########..##.
##...#############..#.
#..#######.########...
..####.##..##.######..
.###..###.####...###..
.##..###..##.##...##..
.#...##..###..##...#..
.....#...##....#......
.........##....#......
........###...........
........##............
........##............
........##............
.......###............
.......##.............
.......##.............
......###.............
......##..............
....######............""".split()  # on a grid of 22 by 22, as the icons of the other programs
DIGITS = {
    "1": "..##...###....##....##....##....##....##..######", "2": ".####.##..##....##...##...##...##...##....######",
    "3": ".####.##..##....##..###.....##....####..##.####.", "4": "...##...###..####.##.##.##.##.######...##....##.",
    "5": "########....##....#####.....##....####..##.####.", "6": ".####.##..####....#####.##..####..####..##.####.",
    "7": "######....##...##....##...##....##....##....##..", "8": ".####.##..####..##.####.##..####..####..##.####.",
    "9": ".####.##..####..##.#####....##....####..##.####.",
}  # fmt: skip
SIGNS = {"fresh": (8, "......##.....#####..###.#######..#####....###..."), "trouble": (2, "##########" "..####")}  # width, cells
FRESH, UPDATES, TROUBLE, GREY = pal("#3ddc84", "#3d8bff", "#ff5c7a", "#7c87a6")
LEAF = pal("#6a45ff", "#b45cff", "#ff5ca8")  # from the foot to the right end of the crown


def colour(x, y):
    t = min(1.999, max(0, (x + 0.8 * (21 - y) - 3) / 27 * 2))
    return lerp(LEAF[int(t)], LEAF[int(t) + 1], t % 1)


def cells(what, n=0, part=1.0):
    """{(x, y): (red, green, blue, alpha)}. what: "fresh", "updates" (n of them), "running" (the palm fills from below up to part),
    "trouble", "unknown"."""
    out = {}
    for y, row in enumerate(PALM):
        for x, ch in enumerate(row):
            if ch == "#":
                done = what != "running" or (21.5 - y) / 21 <= part
                out[x, y] = (*(GREY if what == "unknown" else colour(x, y)), 255 if done else 95)
    w, sign, col = 0, "", TROUBLE
    if what == "updates" and n:
        w, sign, col = 6, DIGITS[str(min(n, 9))], UPDATES
    elif what in SIGNS:
        (w, sign), col = SIGNS[what], FRESH if what == "fresh" else TROUBLE
    high = len(sign) // w if w else 0
    for i, ch in enumerate(sign):
        if ch == "#":
            out[17 - w // 2 + i % w, 21 - high + i // w] = (*col, 255)
    return out


def svg():
    """The icon of the program: the palm on a dark plate, one path for all of it."""
    path = ""
    for y, row in enumerate(PALM):
        x = 0
        while x < 22:
            if row[x] == "#":
                e = x
                while e < 22 and row[e] == "#":
                    e += 1
                path += f"M{x} {y}h{e - x}v1h-{e - x}z"
                x = e
            x += 1
    a, b, c = ("#%02x%02x%02x" % v for v in LEAF)
    k = 27 / (1 + 0.8 * 0.8)  # the same slope as in colour()
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">
 <linearGradient id="a" gradientUnits="userSpaceOnUse" x1="3.5" y1="21.5" x2="{3.5 + k:.2f}" y2="{21.5 - 0.8 * k:.2f}">
  <stop offset="0" stop-color="{a}"/><stop offset=".5" stop-color="{b}"/><stop offset="1" stop-color="{c}"/>
 </linearGradient>
 <rect x="12" y="12" width="232" height="232" rx="36" fill="#0b0e17"/>
 <path fill="url(#a)" shape-rendering="crispEdges" transform="translate(33.5 29) scale(9)" d="{path}"/>
</svg>
"""


if __name__ == "__main__":
    print(svg(), end="")
