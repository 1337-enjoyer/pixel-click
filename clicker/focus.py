# -*- coding: utf-8 -*-
"""Определение фокуса ввода: находится ли пользователь в поле ввода.

Нужно, чтобы кликер не перехватывал управление, когда пользователь заполняет
форму — неважно, в браузере (веб-страница) или в обычной Windows-программе.

Основной механизм — UI Automation (необязательный пакет ``uiautomation``). Он
единообразно описывает сфокусированный элемент и в браузерах (Chromium отдаёт
наружу дерево доступности), и в нативных приложениях (Win32, WinForms, WPF,
UWP), поэтому одним кодом покрывает и веб, и десктоп.

Если UI Automation недоступен, используется запасная эвристика на
``GetGUIThreadInfo``: наличие каретки или «редактируемого» класса окна у окна
фокуса. Она хорошо работает для классических Windows-контролов и безопасно
возвращает ``False``, когда определить не удалось (чтобы не блокировать клики).

По аналогии с :mod:`clicker.keyboard` опрос идёт в отдельном фоновом потоке
(:class:`FocusMonitor`), а рабочий поток читает уже готовый результат — это
изолирует цикл кликера от возможных «зависаний» UI Automation на занятом
приложении.
"""

import ctypes
import importlib.util
import sys
import threading
from typing import Any, Optional

_IS_WINDOWS = sys.platform == "win32"

# Типы контролов UI Automation, которые считаем полем ввода.
# Осознанно НЕ включаем ``DocumentControl``: в браузере документ — это вся
# веб-область, и его фокус (например, клик по пустому месту страницы) давал бы
# ложные срабатывания. Стандартные поля формы (``<input>``, ``<textarea>``)
# и нативные текстовые поля отдаются как ``EditControl``.
EDITABLE_CONTROL_TYPES = {"EditControl", "ComboBoxControl"}

# Классы окон классических Win32-контролов ввода (запасная эвристика).
_EDIT_WINDOW_CLASSES = {
    "Edit", "RichEdit", "RichEdit20A", "RichEdit20W", "RichEdit50W",
    "RICHEDIT50W", "TextBox",
}


# --- UI Automation (основной механизм) -----------------------------------
# Модуль импортируется лениво и только внутри потока-монитора: библиотека
# инициализирует COM при импорте, поэтому важно, чтобы импорт произошёл в том
# же потоке, из которого затем идут вызовы.
_uia_module: Any = None
_uia_tried = False
_uia_lock = threading.Lock()


def _uia_installed() -> bool:
    """Установлен ли пакет ``uiautomation`` (без его выполнения)."""
    if not _IS_WINDOWS:
        return False
    try:
        return importlib.util.find_spec("uiautomation") is not None
    except Exception:
        return False


def _get_uia() -> Any:
    """Лениво импортирует ``uiautomation`` и кэширует результат."""
    global _uia_module, _uia_tried
    with _uia_lock:
        if not _uia_tried:
            _uia_tried = True
            if _IS_WINDOWS:
                try:
                    import uiautomation as mod  # type: ignore[import-not-found]
                    _uia_module = mod
                except Exception:
                    _uia_module = None
        return _uia_module


def _check_uia() -> Optional[bool]:
    """Проверка через UI Automation.

    Возвращает ``True``, если фокус в поле ввода, ``False`` — если точно нет,
    и ``None``, если UI Automation недоступен или не смог ответить (тогда
    вызывающий код откатится на запасную эвристику).
    """
    mod = _get_uia()
    if mod is None:
        return None
    try:
        control = mod.GetFocusedControl()
        if control is None:
            return None
        return control.ControlTypeName in EDITABLE_CONTROL_TYPES
    except Exception:
        return None


# --- Запасная эвристика через GetGUIThreadInfo ---------------------------


class _GUITHREADINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_uint32),
        ("flags", ctypes.c_uint32),
        ("hwndActive", ctypes.c_void_p),
        ("hwndFocus", ctypes.c_void_p),
        ("hwndCapture", ctypes.c_void_p),
        ("hwndMenuOwner", ctypes.c_void_p),
        ("hwndMoveSize", ctypes.c_void_p),
        ("hwndCaret", ctypes.c_void_p),
        ("rcCaret", ctypes.c_int * 4),  # RECT (left, top, right, bottom)
    ]


_user32: Any = None
if _IS_WINDOWS:
    _user32 = ctypes.windll.user32
    # Явные типы важны на 64-битной системе: иначе дескрипторы окон
    # (указатели) могут быть обрезаны до 32 бит.
    _user32.GetForegroundWindow.restype = ctypes.c_void_p
    _user32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    _user32.GetWindowThreadProcessId.restype = ctypes.c_uint32
    _user32.GetGUIThreadInfo.argtypes = [ctypes.c_uint32, ctypes.POINTER(_GUITHREADINFO)]
    _user32.GetGUIThreadInfo.restype = ctypes.c_int
    _user32.GetClassNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
    _user32.GetClassNameW.restype = ctypes.c_int


def _check_caret() -> bool:
    """Запасная эвристика: каретка или класс Edit/RichEdit у окна фокуса.

    Наличие каретки (``hwndCaret``) почти всегда означает активное поле ввода.
    Для браузеров ненадёжна (Chromium рисует каретку сам), но для классических
    Windows-программ работает хорошо.
    """
    if _user32 is None:
        return False
    try:
        fg = _user32.GetForegroundWindow()
        if not fg:
            return False
        tid = _user32.GetWindowThreadProcessId(fg, None)
        if not tid:
            return False
        info = _GUITHREADINFO()
        info.cbSize = ctypes.sizeof(_GUITHREADINFO)
        if not _user32.GetGUIThreadInfo(tid, ctypes.byref(info)):
            return False
        # Каретка присутствует → почти наверняка активное поле ввода.
        if info.hwndCaret:
            return True
        # Либо окно фокуса — известный редактируемый контрол.
        if info.hwndFocus:
            buf = ctypes.create_unicode_buffer(256)
            _user32.GetClassNameW(info.hwndFocus, buf, 256)
            if buf.value in _EDIT_WINDOW_CLASSES:
                return True
    except Exception:
        return False
    return False


def focused_is_input() -> bool:
    """Находится ли фокус ввода в редактируемом поле (веб или Windows-программа).

    Сначала пробует UI Automation (единый путь для веба и десктопа); если он
    недоступен — запасную эвристику. При любой неопределённости возвращает
    ``False``, чтобы не блокировать клики.
    """
    result = _check_uia()
    if result is not None:
        return result
    return _check_caret()


def backend() -> str:
    """Человекочитаемое имя активного механизма (для журнала)."""
    if not _IS_WINDOWS:
        return "недоступно (не Windows)"
    if _uia_installed():
        return "UI Automation"
    return "GetGUIThreadInfo (запасной, без uiautomation)"


class FocusMonitor:
    """Фоновый поток, отслеживающий, находится ли фокус в поле ввода.

    Хранит последний результат опроса и отдаёт его мгновенно через
    :meth:`is_input_focused`. Так рабочий поток не ждёт вызовов UI Automation
    (они могут быть небыстрыми и в редких случаях «зависать» на занятом
    приложении — фоновый поток изолирует это от цикла кликера).
    """

    def __init__(self, interval: float = 0.15):
        self._interval = interval
        self._input_focused = False
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._backend = backend()

    def start(self):
        """Запускает фоновый поток опроса фокуса (идемпотентно)."""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, name="focus-monitor", daemon=True
        )
        self._thread.start()

    def stop(self):
        """Останавливает фоновый поток."""
        self._stop.set()

    def _run(self):
        while not self._stop.is_set():
            try:
                value = focused_is_input()
            except Exception:
                value = False
            with self._lock:
                self._input_focused = value
            self._stop.wait(self._interval)

    def is_input_focused(self) -> bool:
        """Находится ли фокус в поле ввода (по последнему опросу)."""
        with self._lock:
            return self._input_focused

    def backend(self) -> str:
        """Имя активного механизма определения фокуса."""
        return self._backend


__all__ = ["FocusMonitor", "focused_is_input", "backend"]
