# -*- coding: utf-8 -*-
"""Значок приложения в системном трее (область уведомлений Windows).

Модуль инкапсулирует библиотеку ``pystray``: рисует простой значок
программы, строит контекстное меню («Показать окно», «Старт / Стоп»,
«Выход») и запускает цикл обработки сообщений трея в отдельном потоке,
чтобы не блокировать главный цикл tkinter.

Важно: обработчики меню выполняются в потоке ``pystray``, поэтому они не
должны напрямую трогать виджеты tkinter. Вместо этого они лишь кладут
сообщения в очередь приложения (см. ``ClickerApp._poll_queue``), а действия
над окном выполняются уже в главном потоке.
"""

import threading

try:  # pragma: no cover - зависит от окружения
    import pystray
    from PIL import Image, ImageDraw
except Exception:  # noqa: BLE001 - библиотека может отсутствовать
    pystray = None
    Image = None
    ImageDraw = None


def is_available():
    """Возвращает True, если библиотека pystray доступна."""
    return pystray is not None


def _build_image(running=False):
    """Рисует значок программы (стрелку-курсор на круге) без внешних файлов.

    Значок создаётся программно, чтобы не хранить отдельный файл .ico и
    корректно масштабироваться в трее.

    ``running`` задаёт цвет фонового круга: синий, когда кликер работает,
    и красный, когда он остановлен.
    """
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Фоновый круг: синий при работе, красный в остановленном состоянии.
    bg = (33, 150, 243, 255) if running else (229, 57, 53, 255)
    draw.ellipse((2, 2, size - 2, size - 2), fill=bg)
    # Стрелка-курсор мыши.
    draw.polygon(
        [
            (18, 10),
            (18, 52),
            (30, 40),
            (38, 56),
            (46, 52),
            (38, 37),
            (50, 37),
        ],
        fill=(255, 255, 255, 255),
    )
    return img


class TrayIcon:
    """Значок в системном трее с контекстным меню.

    Колбэки ``on_show``, ``on_toggle`` и ``on_quit`` вызываются в потоке
    ``pystray`` и должны быть потокобезопасными (обычно это лишь помещение
    сообщения в очередь приложения).
    """

    def __init__(self, on_show, on_toggle, on_quit, tooltip="Автокликер"):
        self._on_show = on_show
        self._on_toggle = on_toggle
        self._on_quit = on_quit
        self._tooltip = tooltip
        self._icon = None
        self._thread = None
        # Текущее состояние кликера (влияет на цвет значка).
        self._running = False

    def start(self):
        """Создаёт значок и запускает цикл трея в фоновом потоке."""
        if pystray is None:
            raise RuntimeError(
                "Библиотека pystray не установлена (pip install pystray)"
            )
        menu = pystray.Menu(
            pystray.MenuItem("Показать окно", self._show, default=True),
            pystray.MenuItem("Старт / Стоп", self._toggle),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Выход", self._quit),
        )
        self._icon = pystray.Icon(
            "toloka_clicker", _build_image(self._running), self._tooltip, menu,
        )
        self._thread = threading.Thread(target=self._icon.run, daemon=True)
        self._thread.start()

    def set_running(self, running):
        """Меняет вид значка: стрелка на синем фоне (работа) или красном (стоп).

        Когда кликер запущен, значок остаётся прежним (синий фон). В
        остановленном состоянии стрелка рисуется на красном фоне, чтобы
        состояние было видно прямо из трея.
        """
        self._running = bool(running)
        if self._icon is None:
            return
        try:
            self._icon.icon = _build_image(self._running)
        except Exception:  # noqa: BLE001
            pass

    def set_tooltip(self, text):
        """Обновляет всплывающую подсказку значка (если он создан)."""
        if self._icon is None:
            return
        try:
            self._icon.title = text
        except Exception:  # noqa: BLE001
            pass

    def stop(self):
        """Останавливает цикл трея и убирает значок."""
        if self._icon is None:
            return
        try:
            self._icon.stop()
        except Exception:  # noqa: BLE001
            pass
        self._icon = None

    # --- Обработчики меню (поток pystray) -----------------------------------

    def _show(self, _icon=None, _item=None):
        self._on_show()

    def _toggle(self, _icon=None, _item=None):
        self._on_toggle()

    def _quit(self, _icon=None, _item=None):
        self._on_quit()
