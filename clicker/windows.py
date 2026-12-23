# -*- coding: utf-8 -*-
"""Управление окнами браузера: поиск нужного окна и его перемещение.

Модуль построен на pywin32 (``win32gui``/``win32con``). Окно браузера
ищется по названию активной вкладки: Chrome формирует заголовок окна как
«Название вкладки — Google Chrome», поэтому даже при нескольких открытых
браузерах можно выбрать нужный по заголовку вкладки.

Если pywin32 не установлен, функции безопасно возвращают ``None``/``False``:
приложение продолжает работать, а шаги перемещения окна просто пишут
предупреждение в журнал.
"""

import ctypes
from typing import Any, Optional, Tuple, cast

from .config import DEFAULT_BROWSER_TAB_TITLE

# Классы окон Chromium-браузеров (Chrome, Edge, Brave и т. п.).
CHROMIUM_WINDOW_CLASSES = ("Chrome_WidgetWin_1",)

# Заголовок вкладки по умолчанию (используется для поиска окна браузера).
DEFAULT_TAB_TITLE = DEFAULT_BROWSER_TAB_TITLE

# Целевые координаты и размер окна браузера по умолчанию ``(x, y, width, height)``.
# Значения сняты с реального окна браузера и задают точное положение, в которое
# окно всегда возвращается при выполнении шага «перемещение окна браузера».
DEFAULT_WINDOW_TARGET = (-1927, 57, 516, 1039)


class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class _MINMAXINFO(ctypes.Structure):
    _fields_ = [
        ("ptReserved", _POINT),
        ("ptMaxSize", _POINT),
        ("ptMaxPosition", _POINT),
        ("ptMinTrackSize", _POINT),
        ("ptMaxTrackSize", _POINT),
    ]


def _win32_modules() -> Optional[Tuple[Any, Any]]:
    """Лениво загружает модули ``win32gui``/``win32con``.

    Возвращает пару ``(win32gui, win32con)`` или ``None``, если pywin32 не
    установлен. Импорт внутри функции, чтобы приложение запускалось и без
    pywin32 (тогда доступны все функции, кроме перемещения окна).
    """
    try:
        import win32gui  # type: ignore[import-not-found,import-untyped]
        import win32con  # type: ignore[import-not-found,import-untyped]
    except ImportError:  # pragma: no cover
        return None
    return win32gui, win32con


def available() -> bool:
    """Доступно ли управление окнами (установлен ли pywin32)."""
    return _win32_modules() is not None


def find_window_by_title(substring: str) -> Optional[int]:
    """Handle первого видимого окна, в заголовке которого есть ``substring``.

    Предпочтение отдаётся окнам Chromium-браузеров. Поиск не зависит от
    регистра. Возвращает ``None``, если окно не найдено.
    """
    mods = _win32_modules()
    if mods is None or not substring:
        return None
    win32gui, _ = mods
    needle = str(substring).strip().lower()
    if not needle:
        return None

    matches = []

    def _cb(hwnd, _extra):
        try:
            if not win32gui.IsWindowVisible(hwnd):
                return True
            title = win32gui.GetWindowText(hwnd)
            if not title or needle not in title.lower():
                return True
            matches.append((hwnd, win32gui.GetClassName(hwnd)))
        except Exception:
            pass
        return True

    try:
        win32gui.EnumWindows(_cb, None)
    except Exception:
        return None

    for hwnd, cls in matches:
        if cls in CHROMIUM_WINDOW_CLASSES:
            return hwnd
    return matches[0][0] if matches else None


def get_leftmost_monitor_bounds() -> Optional[Tuple[int, int, int, int]]:
    """Границы ``(left, top, right, bottom)`` самого левого монитора.

    «Самый левый» — монитор с наименьшей координатой X. Возвращает ``None``,
    если определить не удалось.
    """
    try:
        import win32api  # type: ignore[import-not-found,import-untyped]
    except ImportError:  # pragma: no cover
        return None

    monitors = []
    try:
        # В pywin32 EnumDisplayMonitors возвращает список мониторов
        # (в отличие от «сырого» WinAPI с callback).
        for hmon, _hdc, _rect in win32api.EnumDisplayMonitors(None, None):
            try:
                info = win32api.GetMonitorInfo(cast(int, hmon))
                monitors.append(info["Monitor"])
            except Exception:
                pass
    except Exception:
        return None
    if not monitors:
        return None
    left, top, right, bottom = min(monitors, key=lambda r: (r[0], r[1]))
    return int(left), int(top), int(right), int(bottom)


def get_min_track_size(hwnd: int) -> Optional[Tuple[int, int]]:
    """Минимально допустимый размер окна ``(width, height)``.

    Запрашивается у самого окна через ``WM_GETMINMAXINFO`` — именно этот
    размер окно удерживает при «стягивании» мышью. Возвращает ``None``,
    если получить не удалось.
    """
    mods = _win32_modules()
    if mods is None or not hwnd:
        return None
    _, win32con = mods
    try:
        user32 = ctypes.windll.user32
        send_message = user32.SendMessageW
        # Явные типы аргументов важны на 64-битной системе: иначе дескриптор
        # окна (указатель) может быть обрезан до 32 бит.
        send_message.argtypes = [
            ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_void_p,
        ]
        send_message.restype = ctypes.c_ssize_t
        info = _MINMAXINFO()
        send_message(int(hwnd), win32con.WM_GETMINMAXINFO, 0, ctypes.byref(info))
        width = int(info.ptMinTrackSize.x)
        height = int(info.ptMinTrackSize.y)
        if width > 0 and height > 0:
            return width, height
    except Exception:
        pass
    return None


def default_window_target() -> Tuple[int, int, int, int]:
    """Целевые ``(x, y, width, height)`` для перемещения окна по умолчанию.

    Возвращает координаты и размер из :data:`DEFAULT_WINDOW_TARGET` — точное
    положение окна браузера, в которое оно всегда возвращается.
    """
    return DEFAULT_WINDOW_TARGET


def _is_zoomed(hwnd: int) -> bool:
    """Развёрнуто ли окно на весь экран (максимизировано).

    Вызываем ``IsZoomed`` напрямую из ``user32`` через ctypes: в некоторых
    сборках pywin32 обёртки ``win32gui.IsZoomed`` нет, из-за чего вызов падал
    с ``AttributeError`` (исключение глушилось) и окно «не двигалось».
    """
    try:
        user32 = ctypes.windll.user32
        is_zoomed = user32.IsZoomed
        # Явные типы важны на 64-битной системе, иначе дескриптор окна
        # (указатель) может быть обрезан до 32 бит.
        is_zoomed.argtypes = [ctypes.c_void_p]
        is_zoomed.restype = ctypes.c_int
        return bool(is_zoomed(int(hwnd)))
    except Exception:
        return False


def move_window_to(hwnd: int, x: int, y: int, width: int, height: int) -> Optional[Tuple[int, int, int, int]]:
    """Перемещает окно в ``(x, y)`` и задаёт размер ``width × height``.

    Окно предварительно восстанавливается, если свёрнуто или развёрнуто.
    Слишком маленькие ширина и высота «подтягиваются» до минимально
    допустимых для этого окна (как при стягивании мышью). Возвращает
    фактический прямоугольник ``(left, top, right, bottom)`` или ``None``
    при ошибке.
    """
    mods = _win32_modules()
    if mods is None or not hwnd:
        return None
    win32gui, win32con = mods
    try:
        if win32gui.IsIconic(hwnd) or _is_zoomed(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        width, height = int(width), int(height)
        min_size = get_min_track_size(hwnd)
        if min_size is not None:
            width = max(width, min_size[0])
            height = max(height, min_size[1])
        win32gui.MoveWindow(hwnd, int(x), int(y), width, height, True)
        return win32gui.GetWindowRect(hwnd)
    except Exception:
        return None
