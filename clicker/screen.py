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


# --- Быстрое чтение пикселя через GDI ------------------------------------
# ImageGrab.grab при all_screens=True снимает ВЕСЬ рабочий стол и только потом
# обрезает его до запрошенной области. Для чтения одного пикселя это очень
# дорого (десятки миллисекунд на каждый шаг). Вместо этого копируем через
# BitBlt только область 1×1 в память — это на порядки быстрее, а результат
# совпадает с ImageGrab (оба пути используют один и тот же BitBlt).

_SRCCOPY = 0x00CC0020

try:  # ctypes-обвязка доступна только в Windows.
    _user32 = ctypes.windll.user32
    _gdi32 = ctypes.windll.gdi32

    # Явные типы важны: без них ctypes вернёт handle'ы как 32-битные int,
    # и на 64-битном Python они будут обрезаны.
    _user32.GetDC.argtypes = [ctypes.c_void_p]
    _user32.GetDC.restype = ctypes.c_void_p
    _user32.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    _user32.ReleaseDC.restype = ctypes.c_int

    _gdi32.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
    _gdi32.CreateCompatibleDC.restype = ctypes.c_void_p
    _gdi32.CreateCompatibleBitmap.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    _gdi32.CreateCompatibleBitmap.restype = ctypes.c_void_p
    _gdi32.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    _gdi32.SelectObject.restype = ctypes.c_void_p
    _gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
    _gdi32.DeleteObject.restype = ctypes.c_int
    _gdi32.DeleteDC.argtypes = [ctypes.c_void_p]
    _gdi32.DeleteDC.restype = ctypes.c_int
    _gdi32.BitBlt.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
        ctypes.c_uint32,
    ]
    _gdi32.BitBlt.restype = ctypes.c_int
    _gdi32.GetPixel.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    _gdi32.GetPixel.restype = ctypes.c_uint32
    _HAS_GDI = True
except Exception:  # pragma: no cover - не Windows
    _HAS_GDI = False


def _grab_pixel_gdi(x, y):
    """RGB пикселя через GDI BitBlt области 1×1.

    Возвращает ``(r, g, b)`` либо ``None``, если прочитать не удалось
    (тогда вызывающий код откатится на ImageGrab).
    """
    if not _HAS_GDI:
        return None
    hdc_screen = hdc_mem = hbmp = old = None
    try:
        hdc_screen = _user32.GetDC(None)
        if not hdc_screen:
            return None
        hdc_mem = _gdi32.CreateCompatibleDC(hdc_screen)
        if not hdc_mem:
            return None
        hbmp = _gdi32.CreateCompatibleBitmap(hdc_screen, 1, 1)
        if not hbmp:
            return None
        old = _gdi32.SelectObject(hdc_mem, hbmp)
        # Копируем ровно один пиксель из экрана в память.
        if not _gdi32.BitBlt(
            hdc_mem, 0, 0, 1, 1, hdc_screen, int(x), int(y), _SRCCOPY
        ):
            return None
        color = _gdi32.GetPixel(hdc_mem, 0, 0)
        if color == 0xFFFFFFFF:  # CLR_INVALID
            return None
        # COLORREF упакован как 0x00BBGGRR.
        return color & 0xFF, (color >> 8) & 0xFF, (color >> 16) & 0xFF
    except Exception:
        return None
    finally:
        if hdc_mem and old:
            _gdi32.SelectObject(hdc_mem, old)
        if hbmp:
            _gdi32.DeleteObject(hbmp)
        if hdc_mem:
            _gdi32.DeleteDC(hdc_mem)
        if hdc_screen:
            _user32.ReleaseDC(None, hdc_screen)


def grab_pixel(x, y):
    """RGB-цвет пикселя по абсолютным координатам экрана (любой монитор).

    Сначала пробуем быстрый путь через GDI (BitBlt области 1×1); при любой
    ошибке откатываемся на прежний способ через ImageGrab.
    """
    rgb = _grab_pixel_gdi(x, y)
    if rgb is not None:
        return rgb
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
