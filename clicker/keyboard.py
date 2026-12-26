# -*- coding: utf-8 -*-
"""Отслеживание активности клавиатуры.

Нужно, чтобы кликер не перехватывал управление, когда пользователь печатает:
если с последнего нажатия клавиши прошло меньше заданного времени, клик
откладывается до тех пор, пока клавиатура не «успокоится».

В основе — опрос состояния клавиш через WinAPI ``GetAsyncKeyState`` в
отдельном фоновом потоке (по аналогии с :mod:`clicker.hotkey`). Такой способ
не требует цикла оконных сообщений и надёжно работает из tkinter-приложения.
"""

import ctypes
import sys
import threading
import time
from typing import Any, Optional

_IS_WINDOWS = sys.platform == "win32"

_user32: Any = None
if _IS_WINDOWS:
    _user32 = ctypes.windll.user32
    _user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    _user32.GetAsyncKeyState.restype = ctypes.c_short

# Диапазон виртуальных кодов клавиш. Начинаем с 0x08 (VK_BACK), чтобы не
# учитывать кнопки мыши (0x01–0x06) — нас интересует только клавиатура.
_VK_FIRST = 0x08
_VK_LAST = 0xFE


def _any_key_down() -> bool:
    """Нажата ли сейчас хотя бы одна клавиша клавиатуры.

    Перебирает коды виртуальных клавиш и проверяет старший бит состояния
    (0x8000 — клавиша удерживается). На не-Windows всегда ``False``.
    """
    if _user32 is None:
        return False
    try:
        for vk in range(_VK_FIRST, _VK_LAST + 1):
            if _user32.GetAsyncKeyState(vk) & 0x8000:
                return True
    except Exception:
        return False
    return False


class KeyboardMonitor:
    """Фоновый поток, отслеживающий активность клавиатуры.

    Хранит монотонную метку времени последнего обнаруженного нажатия.
    Метод :meth:`seconds_since_last_activity` возвращает, сколько секунд
    прошло с последнего нажатия (или ``None``, если клавиатуру ещё не
    трогали с момента запуска монитора).
    """

    def __init__(self, interval=0.03):
        self._interval = interval
        self._last_activity = 0.0
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self):
        """Запускает фоновый поток опроса клавиатуры (идемпотентно)."""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, name="keyboard-monitor", daemon=True
        )
        self._thread.start()

    def stop(self):
        """Останавливает фоновый поток."""
        self._stop.set()

    def _run(self):
        while not self._stop.is_set():
            if _any_key_down():
                with self._lock:
                    self._last_activity = time.monotonic()
            self._stop.wait(self._interval)

    def seconds_since_last_activity(self) -> Optional[float]:
        """Секунд с последнего нажатия клавиши или ``None``.

        ``None`` означает, что активность клавиатуры ещё не зафиксирована —
        трактуется вызывающим кодом как «клавиатура не занята».
        """
        with self._lock:
            last = self._last_activity
        if last <= 0.0:
            return None
        return time.monotonic() - last


__all__ = ["KeyboardMonitor"]
