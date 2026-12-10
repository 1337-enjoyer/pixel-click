# -*- coding: utf-8 -*-
"""
Автокликер по пикселю с очередью шагов (оконная программа на Python).

Точка входа. Вся логика вынесена в пакет :mod:`clicker`:

  * ``clicker.config``        — константы и настройки по умолчанию;
  * ``clicker.screen``        — снимок экрана, чтение пикселя, клик мышью;
  * ``clicker.sound``         — звуковые уведомления программы;
  * ``clicker.steps``         — модель шага и сравнение цвета;
  * ``clicker.settings``      — загрузка/сохранение настроек;
  * ``clicker.theme``         — цветовые схемы (темы) интерфейса;
  * ``clicker.hotkey``        — глобальные горячие клавиши старт/стоп;
  * ``clicker.screen_picker`` — выбор пикселя/области мышью (оверлей);
  * ``clicker.step_dialog``   — диалог редактирования шага;
  * ``clicker.worker``        — фоновый поток выполнения очереди;
  * ``clicker.app``           — главное окно приложения.

Логика работы:
  Программа работает с ОЧЕРЕДЬЮ ШАГОВ. Каждый шаг состоит из:
    * проверки цвета одного пикселя;
    * при совпадении цвета (с учётом допуска) — клика мышью в СЛУЧАЙНУЮ
      точку заданной прямоугольной области (кнопки).
  Шаги выполняются по порядку сверху вниз. Пройдя всю очередь, программа
  повторяет её снова.

Зависимости:
  pip install Pillow
(tkinter и winsound входят в стандартную поставку Python для Windows)
"""

import tkinter as tk

from clicker.app import ClickerApp
from clicker.screen import set_dpi_awareness


def main():
    set_dpi_awareness()
    root = tk.Tk()
    # Небольшой отступ, чтобы окно не прилипало к углу
    try:
        root.geometry("+60+60")
    except Exception:
        pass
    ClickerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
