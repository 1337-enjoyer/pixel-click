# -*- coding: utf-8 -*-
"""Глобальные горячие клавиши (Windows) для запуска/остановки кликера.

Модуль умеет:
  * разбирать текстовое описание сочетания (``"Ctrl+Alt+F8"``) в коды
    виртуальных клавиш Windows;
  * форматировать набор кодов обратно в читаемую строку;
  * следить за нажатием сочетания в фоне (:class:`HotkeyListener`), причём
    сочетание срабатывает, даже когда окно программы не в фокусе;
  * предоставлять диалог записи сочетания (:class:`HotkeyCaptureDialog`).

В основе отслеживания — ``GetAsyncKeyState`` из WinAPI (опрос состояния
клавиш в отдельном потоке). Это не требует цикла оконных сообщений и надёжно
работает из tkinter-приложения.
"""

import ctypes
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk
from typing import Any

_IS_WINDOWS = sys.platform == "win32"

_user32: Any = None
if _IS_WINDOWS:
    _user32 = ctypes.windll.user32
    _user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    _user32.GetAsyncKeyState.restype = ctypes.c_short


# --- Таблица клавиш ------------------------------------------------------

# Модификаторы: в настройках храним в этом каноничном порядке.
MOD_ORDER = ("Ctrl", "Alt", "Shift", "Win")
_MOD_VK = {
    "Ctrl": 0x11,   # VK_CONTROL
    "Alt": 0x12,    # VK_MENU
    "Shift": 0x10,  # VK_SHIFT
    "Win": 0x5B,    # VK_LWIN
}

# Обычные клавиши: имя -> код виртуальной клавиши.
_KEY_VK = {
    "Backspace": 0x08,
    "Tab": 0x09,
    "Enter": 0x0D,
    "Pause": 0x13,
    "CapsLock": 0x14,
    "Esc": 0x1B,
    "Space": 0x20,
    "PageUp": 0x21,
    "PageDown": 0x22,
    "End": 0x23,
    "Home": 0x24,
    "Left": 0x25,
    "Up": 0x26,
    "Right": 0x27,
    "Down": 0x28,
    "PrintScreen": 0x2C,
    "Insert": 0x2D,
    "Delete": 0x2E,
    "NumLock": 0x90,
    "ScrollLock": 0x91,
}
for _digit in "0123456789":
    _KEY_VK[_digit] = ord(_digit)
for _letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    _KEY_VK[_letter] = ord(_letter)
for _i in range(1, 25):
    _KEY_VK[f"F{_i}"] = 0x6F + _i  # F1 = 0x70

_VK_TO_NAME = {vk: name for name, vk in _KEY_VK.items()}

# Псевдонимы (в нижнем регистре) для удобного ручного ввода.
_ALIASES = {
    "control": "Ctrl", "ctrl": "Ctrl",
    "alt": "Alt", "menu": "Alt",
    "shift": "Shift",
    "win": "Win", "super": "Win", "meta": "Win", "windows": "Win",
    "esc": "Esc", "escape": "Esc",
    "enter": "Enter", "return": "Enter",
    "space": "Space", "spacebar": "Space",
    "pgup": "PageUp", "pageup": "PageUp",
    "pgdn": "PageDown", "pagedown": "PageDown",
    "del": "Delete", "delete": "Delete",
    "ins": "Insert", "insert": "Insert",
    "prtsc": "PrintScreen", "printscreen": "PrintScreen",
}


def _canonical_token(token):
    """Приводит один токен к каноничному имени клавиши или ``None``."""
    text = token.strip()
    if not text:
        return None
    low = text.lower()
    if low in _ALIASES:
        return _ALIASES[low]
    for name in MOD_ORDER:
        if low == name.lower():
            return name
    for name in _KEY_VK:
        if low == name.lower():
            return name
    return None


def parse_hotkey(text):
    """Разбирает строку сочетания в список кодов клавиш.

    Возвращает список целых (модификаторы + основная клавиша) или ``None``,
    если строку разобрать нельзя. Пустая строка -> ``[]`` (нет сочетания).
    """
    if text is None:
        return []
    text = str(text).strip()
    if not text:
        return []
    tokens = [t for t in text.replace(" ", "").split("+") if t]
    keys = []
    main = None
    for token in tokens:
        name = _canonical_token(token)
        if name is None:
            return None
        if name in _MOD_VK:
            vk = _MOD_VK[name]
            if vk not in keys:
                keys.append(vk)
        else:
            main = _KEY_VK[name]
    if main is None:
        return None
    if main not in keys:
        keys.append(main)
    return keys


def format_hotkey(keys):
    """Собирает читаемую строку сочетания из списка кодов клавиш."""
    if not keys:
        return ""
    keys = list(keys)
    parts = []
    for name in MOD_ORDER:
        vk = _MOD_VK[name]
        if vk in keys:
            parts.append(name)
    for vk in keys:
        if vk in _MOD_VK.values():
            continue
        name = _VK_TO_NAME.get(vk)
        if name is None:
            name = f"0x{vk:02X}"
        parts.append(name)
    return "+".join(parts)


def _key_down(vk):
    """Нажата ли клавиша прямо сейчас (WinAPI ``GetAsyncKeyState``)."""
    if _user32 is None:
        return False
    try:
        return bool(_user32.GetAsyncKeyState(int(vk)) & 0x8000)
    except Exception:
        return False


def current_modifier_vks():
    """Список кодов зажатых сейчас модификаторов (Ctrl/Alt/Shift/Win)."""
    mods = []
    if _key_down(_MOD_VK["Ctrl"]):
        mods.append(_MOD_VK["Ctrl"])
    if _key_down(_MOD_VK["Alt"]):
        mods.append(_MOD_VK["Alt"])
    if _key_down(_MOD_VK["Shift"]):
        mods.append(_MOD_VK["Shift"])
    if _key_down(_MOD_VK["Win"]) or _key_down(0x5C):  # LWin или RWin
        mods.append(_MOD_VK["Win"])
    return mods


# keysym (Tk) -> VK — запасной вариант, если ``event.keycode`` недоступен.
_KEYSYM_TO_VK = {
    "Return": 0x0D, "KP_Enter": 0x0D,
    "Tab": 0x09, "BackSpace": 0x08, "Delete": 0x2E, "Insert": 0x2D,
    "Home": 0x24, "End": 0x23, "Prior": 0x21, "Next": 0x22,
    "Left": 0x25, "Up": 0x26, "Right": 0x27, "Down": 0x28,
    "space": 0x20, "Escape": 0x1B, "Pause": 0x13, "Print": 0x2C,
    "Caps_Lock": 0x14, "Num_Lock": 0x90, "Scroll_Lock": 0x91,
}


def keysym_to_vk(keysym):
    """Переводит Tk-keysym в код виртуальной клавиши (или ``None``)."""
    if keysym in _KEYSYM_TO_VK:
        return _KEYSYM_TO_VK[keysym]
    if len(keysym) == 1 and keysym.isalpha():
        return ord(keysym.upper())
    if len(keysym) == 1 and keysym.isdigit():
        return ord(keysym)
    if keysym.startswith("F") and keysym[1:].isdigit():
        n = int(keysym[1:])
        if 1 <= n <= 24:
            return 0x6F + n
    return None


# --- Фоновое отслеживание ------------------------------------------------

class HotkeyListener:
    """Следит за нажатием сочетания в отдельном потоке.

    При срабатывании вызывает ``callback`` без аргументов. Срабатывание
    происходит один раз на нажатие (по фронту): удержание клавиш не приводит
    к автоповтору. ``set_hotkey([])`` временно отключает отслеживание.
    """

    def __init__(self, callback, interval=0.03):
        self._callback = callback
        self._interval = interval
        self._keys = []
        self._prev = False
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None

    def set_hotkey(self, keys):
        """Задаёт отслеживаемое сочетание (список кодов клавиш)."""
        with self._lock:
            self._keys = list(keys or [])
            self._prev = False

    def start(self):
        """Запускает фоновый поток опроса клавиш."""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="hotkey-listener", daemon=True)
        self._thread.start()

    def stop(self):
        """Останавливает фоновый поток."""
        self._stop.set()

    def _run(self):
        while not self._stop.is_set():
            with self._lock:
                keys = list(self._keys)
            pressed = bool(keys) and all(_key_down(vk) for vk in keys)
            if pressed and not self._prev:
                try:
                    self._callback()
                except Exception:
                    pass
            self._prev = pressed
            time.sleep(self._interval)


# --- Диалог записи сочетания ---------------------------------------------

_MODIFIER_KEYSYMS = {
    "Control_L", "Control_R", "Alt_L", "Alt_R", "Shift_L", "Shift_R",
    "Super_L", "Super_R", "Meta_L", "Meta_R", "Win_L", "Win_R",
    "Caps_Lock", "Num_Lock", "Scroll_Lock", "ISO_Level3_Shift",
}


class HotkeyCaptureDialog(tk.Toplevel):
    """Модальное окно записи сочетания клавиш.

    Результат в :attr:`result`:
      * строка сочетания (например ``"Ctrl+Alt+F8"``) — пользователь задал;
      * ``""`` — пользователь очистил сочетание;
      * ``None`` — отмена.
    """

    def __init__(self, master, initial=""):
        super().__init__(master)
        self.result = None
        self.title("Запись горячей клавиши")
        self.resizable(False, False)
        self.transient(master)
        self._build(initial)
        self.bind("<KeyPress>", self._on_key_press)
        self.protocol("WM_DELETE_WINDOW", self._on_cancel)
        self.grab_set()
        self.focus_force()

    def _build(self, initial):
        main = ttk.Frame(self, padding=16)
        main.pack(fill="both", expand=True)
        ttk.Label(
            main, justify="center",
            text="Нажмите сочетание клавиш,\nкоторое будет запускать и останавливать кликер:",
        ).pack(pady=(0, 8))
        self._display_var = tk.StringVar(value=initial or "…")
        tk.Label(
            main, textvariable=self._display_var, font=("Segoe UI", 14, "bold"),
            relief="solid", borderwidth=1, padx=16, pady=10, width=20,
        ).pack(pady=6)
        ttk.Label(
            main, style="Muted.TLabel",
            text="Esc — отмена   •   Backspace — очистить",
        ).pack(pady=(4, 10))
        ttk.Button(main, text="Отмена", command=self._on_cancel).pack()

    def _on_key_press(self, event):
        keysym = event.keysym
        if keysym == "Escape":
            self._on_cancel()
            return
        if keysym in ("BackSpace", "Delete"):
            self.result = ""
            self.destroy()
            return
        if keysym in _MODIFIER_KEYSYMS:
            self._show_pending()
            return
        vk = int(getattr(event, "keycode", 0) or 0)
        if not vk:
            vk = keysym_to_vk(keysym)
        if not vk:
            return
        keys = current_modifier_vks() + [vk]
        self.result = format_hotkey(keys)
        self.destroy()

    def _show_pending(self):
        mods = current_modifier_vks()
        if mods:
            self._display_var.set(format_hotkey(mods) + "+…")
        else:
            self._display_var.set("…")

    def _on_cancel(self):
        self.result = None
        self.destroy()


__all__ = [
    "HotkeyListener",
    "HotkeyCaptureDialog",
    "parse_hotkey",
    "format_hotkey",
    "current_modifier_vks",
    "keysym_to_vk",
]
