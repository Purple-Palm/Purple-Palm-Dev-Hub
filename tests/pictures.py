"""Draws the screens: python3 tests/pictures.py FOLDER [WxH [NAME...]]; without a folder those of the README and of the style guide,
into docs/."""

import os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + "/lib")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtWidgets import QApplication
from draw import *
import sample, window

qt = QApplication([])


def style():
    """docs/style.png: every part of a screen once."""
    c, t = Canvas(128, 36), 2.0
    x, w = 8, 112
    section(c, x, 2, w, "СПИСОК", t, note="проверено 5 мин назад")
    pill(c, x, 4, w, t)
    c.put(x + 2, 4, "▸ Выбранная строка", WHITE, bold=True)
    c.right(x + w, 4, "доступно обновление", WARN)
    c.put(x + 4, 5, "Обычная строка", TEXT)
    c.right(x + w, 5, "последняя версия", DIM)
    c.put(x + 4, 6, "Недоступная строка", MUTED)
    c.right(x + w, 6, "не установлена", MUTED)
    lines = [
        ("Размер текста", (5, 14), "15 px", "Пояснение выбранной строки: одно или два предложения."),
        ("Уведомления", True, "включены", ""), ("Ранние версии", False, "нет", ""),
    ]  # fmt: skip
    options(c, x, 9, w, [("Настройки", lines)], 0)
    section(c, x, 18, w, "ХОД РАБОТЫ", t)
    steps(c, x, 20, w, ["Загрузка", "Проверка", "Установка", "Завершение"], 2, t)
    bar(c, x, 23, w, 0.587, t)
    c.put(x, 24, "осталось ≈ 5 мин", RUN(0.3))
    c.put(x + 19, 24, "прошло 7:46", DIM)
    c.right(x + w, 24, "58 %", TEXT, bold=True)
    a = c.badge(x, 27, "✓ Готово", GOOD) + 2
    a = c.badge(a, 27, "⚠ Требуется перезагрузка", WARN) + 2
    c.badge(a, 27, "✗ Ошибка", BAD)
    hints(c, 34, [("↑↓", "выбор", ""), ("Enter", "открыть", "enter"), ("Esc", "назад", "esc")])
    sky(c, t)
    return c


if __name__ == "__main__":
    folder = sys.argv[1] if len(sys.argv) > 1 else ROOT + "/docs"
    size = [int(v) for v in sys.argv[2].split("x")] if len(sys.argv) > 2 else (120, 38)
    only = sys.argv[3:] if len(sys.argv) > 1 else ("style", "list", "work")
    now = time.mktime((2026, 12, 26, 14, 5, 0, 0, 0, 0))
    os.makedirs(folder, exist_ok=True)
    todo = [("style", None), *sample.scenes(now)]
    for name, app in todo:
        if only and name not in only:
            continue
        c = Canvas(*size)
        if app:
            app.draw(c, now)
        print(name, window.picture(c if app else style(), 2).save(f"{folder}/{name}.png"))
