"""Draws the pictures of the README and of the style guide: python3 tests/pictures.py [FOLDER], docs/ without one."""

import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + "/lib")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtWidgets import QApplication
from draw import *
import window

app = QApplication([])


def style():
    """docs/style.png: every part of a screen once."""
    c, t = Canvas(112, 34), 2.0
    x, w = 8, 96
    section(c, x, 2, w, "СПИСОК", t, note="проверено 5 мин назад")
    pill(c, x, 4, w, t)
    c.put(x + 2, 4, "▸ Выбранная строка", WHITE, bold=True)
    c.right(x + w, 4, "доступно обновление", WARN)
    c.put(x + 4, 5, "Обычная строка", TEXT)
    c.right(x + w, 5, "последняя версия", DIM)
    c.put(x + 4, 6, "Недоступная строка", MUTED)
    c.right(x + w, 6, "не установлена", MUTED)
    section(c, x, 9, w, "НАСТРОЙКИ", t)
    for i, (name, on) in enumerate((("Уведомления", True), ("Анимация фона", False))):
        c.put(x + 4, 11 + i, name, TEXT)
        switch(c, x + w, 11 + i, on)
    section(c, x, 15, w, "ХОД РАБОТЫ", t)
    steps(c, x, 17, w, ["Загрузка", "Проверка", "Установка", "Завершение"], 2, t)
    bar(c, x, 20, w, 0.587, t)
    c.put(x, 21, "осталось ≈ 5 мин", RUN(0.3))
    c.put(x + 19, 21, "прошло 7:46", DIM)
    c.right(x + w, 21, "58 %", TEXT, bold=True)
    a = c.badge(x, 24, "✓ Готово", GOOD) + 2
    a = c.badge(a, 24, "⚠ Требуется перезагрузка", WARN) + 2
    c.badge(a, 24, "✗ Ошибка", BAD)
    hints(c, 32, [("↑↓", "выбор", ""), ("Enter", "открыть", "enter"), ("Esc", "назад", "esc")])
    sky(c, t)
    return c


if __name__ == "__main__":
    folder = sys.argv[1] if len(sys.argv) > 1 else ROOT + "/docs"
    for name, make in dict(style=style).items():
        print(name, window.picture(make(), 2).save(f"{folder}/{name}.png"))
