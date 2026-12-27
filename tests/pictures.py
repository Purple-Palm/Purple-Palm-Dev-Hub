"""Draws the screens: python3 tests/pictures.py FOLDER [WxH [NAME...]]; without a folder those of the README and of the style guide,
into docs/."""

import os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + "/lib")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtWidgets import QApplication
from pixels import *
import sample, window

qt = QApplication([])


def style():
    """docs/style.png: every part of a screen once."""
    c, t = Canvas(128, 56), 2.0
    x, w = 5, 118
    section(c, x, 2, w, "БУКВЫ И ЦИФРЫ", t)
    letters(c, x, 4, "FAN PILOT", ARCH, t * 0.05)
    a = letters(c, x + 70, 4, "57", FINE, t * 0.05)
    c.put(a + 1, 5, "°C", WHITE, bold=True)
    c.put(a + 1, 6, "1 700 об/мин", DIM)

    section(c, x, 10, w, "ПЛИТКИ", t)
    for i, (look, name, note, col) in enumerate((
        ("", "Обычная", "● установлена", GOOD), ("over", "Под мышью", "● установлена", GOOD), ("on", "Выбранная", "▲ обновление", WARN), ("empty", "Пустое место", "○ не установлена", DIM),
    )):  # fmt: skip
        a = x + i * 30
        plate(c, a, 12, 28, 6, t, look, lerp(PANEL, PANEL2, 0.35) if look == "on" else PANEL)
        c.put(a + 3, 14, name, TEXT if look == "empty" else WHITE, bold=True)
        c.put(a + 3, 15, note, col)

    section(c, x, 20, w, "КНОПКИ И РЕЖИМЫ", t)
    a = button(c, x, 22, "Обновить", True, t, "a") + 2
    a = button(c, a, 22, "Открыть", False, t, "b", True) + 2
    button(c, a, 22, "Удалить", False, t, "c")
    a = x + 70
    for i, name in enumerate(("Тихий", "Обычный", "Полный")):
        a = button(c, a, 22, name, i == 1, t, name) + 1

    section(c, x, 26, w, "СПИСОК", t, "записей: 3")
    pill(c, x, 28, w)
    c.put(x + 2, 28, "Выбранная строка", WHITE, bold=True)
    c.right(x + w - 1, 28, "доступно обновление", WARN)
    c.put(x + 2, 29, "Обычная строка", TEXT)
    c.right(x + w - 1, 29, "последняя версия", DIM)
    c.put(x + 2, 30, "Недоступная строка", MUTED)
    c.right(x + w - 1, 30, "не установлена", MUTED)

    lines = [
        ("Размер текста", (5, 14), "15 px", "Пояснение выбранной строки: одно или два предложения."),
        ("Уведомления", True, "включены", ""), ("Ранние версии", False, "нет", ""),
    ]  # fmt: skip
    options(c, x, 33, w, [("НАСТРОЙКИ", lines)], 0)

    section(c, x, 42, w, "ХОД РАБОТЫ", t)
    steps(c, x, 44, 70, ["Загрузка", "Проверка", "Установка"], 2, t)
    bar(c, x, 47, 64, 0.587, t)
    c.right(x + 70, 47, "59 %", WHITE, bold=True)
    dots(c, x + 76, 44, 42, 4, sample.Watch(0).past["fan-pilot"], FINE)

    a = c.badge(x, 50, "✓ Готово", GOOD) + 2
    a = c.badge(a, 50, "⚠ Требуется перезагрузка", WARN) + 2
    c.badge(a, 50, "✗ Ошибка", BAD)
    footer(c, t, ("▲ Обновить", WARN, "space"), [("↑↓", "выбор", ""), ("Enter", "открыть", "enter"), ("Esc", "назад", "esc")], "● Состояние программы")
    sky(c, t, waves=False)
    return c


if __name__ == "__main__":
    folder = sys.argv[1] if len(sys.argv) > 1 else ROOT + "/docs"
    size = [int(v) for v in sys.argv[2].split("x")] if len(sys.argv) > 2 else window.USUAL
    only = sys.argv[3:] if len(sys.argv) > 1 else ("style", "menu", "page", "scan")
    now = time.mktime((2026, 12, 26, 14, 5, 0, 0, 0, 0))
    os.makedirs(folder, exist_ok=True)
    todo = [("style", None), *sample.scenes(now)]
    for name, app in todo:
        if only and name not in only:
            continue
        c = Canvas(*size)
        if app:
            app.draw(c, now)
            app.draw(c, now + (0 if app.start else 1))  # everything has come together by then
        print(name, window.picture(c if app else style(), 2).save(f"{folder}/{name}.png"))
