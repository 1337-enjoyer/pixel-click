# -*- coding: utf-8 -*-
"""Общие константы и значения настроек по умолчанию."""

import os

from .theme import DEFAULT_THEME

# Файл настроек лежит рядом с точкой входа (main.py), т. е. в корне проекта.
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTINGS_FILE = os.path.join(_PROJECT_ROOT, "clicker_settings.json")

# Константы mouse_event для WinAPI.
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004

# Варианты поведения при несовпадении цвета пикселя.
# Ключ — то, что видит пользователь; значение — внутренний код.
MISMATCH_OPTIONS = {
    "Начать очередь сначала (ждать совпадения)": "restart",
    "Пропустить шаг и идти дальше": "skip",
}
MISMATCH_REVERSE = {v: k for k, v in MISMATCH_OPTIONS.items()}

# Настройки по умолчанию.
DEFAULT_SETTINGS = {
    "interval": 1.0,
    "cooldown": 1.0,
    "on_mismatch": "restart",
    "play_sound": True,
    "sound_enabled": True,
    "restore_cursor": True,
    # Внешний вид и управление.
    "theme": DEFAULT_THEME,
    "hotkey": "",
    "steps": [],
    # Именованные наборы шагов (пресеты) и имя активного набора.
    "presets": [],
    "active_preset": "",
}
