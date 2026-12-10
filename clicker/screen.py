# -*- coding: utf-8 -*-
"""Работа с экраном: снимки, чтение цвета пикселя и клики мышью."""

import ctypes
import sys
import time

from .config import MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP

try:
    from PIL import ImageGrab
except ImportError:  # pragma: no cover
    ImageGrab = None  # type: ignore[assignment]


# Индексы GetSystemMetrics для границ виртуального рабочего стола (все мониторы).
_SM_XVIRTUALSCREEN = 76
_SM_YVIRTUALSCREEN = 77
_SM_CXVIRTUALSCREEN = 78
_SM_CYVIRTUALSCREEN = 79


def set_dpi_awareness():
    """Делаем процесс DPI-осведомлённым, чтобы координаты экрана, скриншота
    и клика совпадали (иначе при масштабировании 125%/150% всё «поедет»)."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PER_MONITOR_AWARE
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def get_virtual_screen_bounds():
    """Границы объединённого рабочего стола со ВСЕХ мониторов.

    Возвращает ``(x, y, width, height)``. Координаты ``x``/``y`` могут быть
    отрицательными, если дополнительный монитор расположен слева или сверху
    от основного. Если определить не удалось — ``(0, 0, 0, 0)``.
    """
    if sys.platform != "win32":
        return 0, 0, 0, 0
    try:
        user32 = ctypes.windll.user32
        x = user32.GetSystemMetrics(_SM_XVIRTUALSCREEN)
        y = user32.GetSystemMetrics(_SM_YVIRTUALSCREEN)
        w = user32.GetSystemMetrics(_SM_CXVIRTUALSCREEN)
        h = user32.GetSystemMetrics(_SM_CYVIRTUALSCREEN)
        if w > 0 and h > 0:
            return int(x), int(y), int(w), int(h)
    except Exception:
        pass
    return 0, 0, 0, 0


def _grab(bbox=None):
    """Снимок всех мониторов (или области ``bbox`` в абсолютных координатах).

    ``all_screens=True`` захватывает виртуальный рабочий стол целиком, а
    ``bbox`` задаётся в абсолютных координатах экрана (могут быть
    отрицательными). Для старых версий Pillow — запасной вариант без
    ``all_screens`` (тогда доступен только основной монитор).
    """
    if ImageGrab is None:
        raise RuntimeError("Не установлена библиотека Pillow (pip install Pillow)")
    try:
        return ImageGrab.grab(bbox=bbox, all_screens=True)
    except TypeError:
        return ImageGrab.grab(bbox=bbox)


def grab_pixel(x, y):
    """RGB-цвет пикселя по абсолютным координатам экрана (любой монитор)."""
    im = _grab((int(x), int(y), int(x) + 1, int(y) + 1))
    return im.getpixel((0, 0))[:3]  # type: ignore


def grab_full_screen():
    """Снимок ВСЕХ мониторов (PIL.Image).

    Левый верхний угол снимка соответствует левому верхнему углу
    виртуального рабочего стола (см. :func:`get_virtual_screen_bounds`).
    """
    return _grab()


def get_cursor_pos():
    """Текущая позиция курсора мыши в абсолютных координатах экрана.

    Возвращает ``(x, y)`` или ``None``, если определить не удалось.
    """
    if sys.platform == "win32":
        class _POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

        pt = _POINT()
        try:
            ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
            return int(pt.x), int(pt.y)
        except Exception:
            return None
    try:
        import pyautogui
        pos = pyautogui.position()
        return int(pos[0]), int(pos[1])
    except Exception:
        return None


# --- Защита от «вырывания» курсора ---------------------------------------
# Функция ниже нужна кликеру, чтобы не перехватывать управление у
# пользователя: если он прямо сейчас двигает мышью, клик лучше пропустить,
# а не дёргать курсор в сторону. Опрос делается через get_cursor_pos().
def is_mouse_moving(threshold_ms, sample_delay_ms):
    """Проверяет, двигает ли пользователь мышь прямо сейчас.

    Опрашивает позицию курсора в течение ``threshold_ms`` миллисекунд с
    интервалом ``sample_delay_ms``. Если хотя бы между двумя соседними
    замерами позиция изменилась — считаем, что мышь в движении.

    Возвращает ``True``, если мышь двигается, иначе ``False``. Если
    позицию курсора определить не удалось — возвращает ``False``, чтобы
    не блокировать клики.
    """
    if threshold_ms <= 0:
        return False
    delay = max(sample_delay_ms, 1) / 1000.0
    deadline = time.time() + threshold_ms / 1000.0
    prev = get_cursor_pos()
    while time.time() < deadline:
        time.sleep(delay)
        cur = get_cursor_pos()
        if prev is not None and cur is not None and cur != prev:
            return True
        prev = cur
    return False


def set_cursor_pos(x, y):
    """Перемещает курсор в абсолютные координаты экрана."""
    x, y = int(x), int(y)
    if sys.platform == "win32":
        try:
            ctypes.windll.user32.SetCursorPos(x, y)
        except Exception:
            pass
        return
    try:
        import pyautogui
        pyautogui.moveTo(x, y)
    except ImportError:
        pass


def click_at(x, y, restore_cursor=False):
    """Клик левой кнопкой мыши в абсолютных координатах экрана.

    Если ``restore_cursor`` истинно, позиция курсора запоминается до клика и
    возвращается обратно после него.
    """
    x, y = int(x), int(y)
    saved_pos = get_cursor_pos() if restore_cursor else None
    if sys.platform == "win32":
        user32 = ctypes.windll.user32
        user32.SetCursorPos(x, y)
        time.sleep(0.01)
        user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
        time.sleep(0.01)
        user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    else:  # запасной вариант для не-Windows
        try:
            import pyautogui
            pyautogui.click(x, y)
        except ImportError:
            raise RuntimeError("Клик поддерживается только в Windows (или установите pyautogui)")
    if saved_pos is not None:
        set_cursor_pos(*saved_pos)
