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

# Типы шагов очереди: обычный клик по области или перемещение окна браузера.
STEP_TYPE_CLICK = "click"
STEP_TYPE_MOVE_WINDOW = "move_window"
STEP_TYPE_OPTIONS = {
    "Клик по области": STEP_TYPE_CLICK,
    "Перемещение окна браузера": STEP_TYPE_MOVE_WINDOW,
}
STEP_TYPE_REVERSE = {v: k for k, v in STEP_TYPE_OPTIONS.items()}

# Заголовок вкладки браузера по умолчанию: по нему ищется нужное окно
# браузера, если их открыто несколько.
DEFAULT_BROWSER_TAB_TITLE = "Яндекс задания"

# Настройки по умолчанию.
DEFAULT_SETTINGS = {
    "interval": 1.0,
    "cooldown": 1.0,
    "on_mismatch": "restart",
    "play_sound": True,
    "sound_enabled": True,
    "restore_cursor": True,
    # Сколько секунд клавиатура должна простаивать после нажатия клавиши,
    # прежде чем разрешить клик (чтобы не мешать пользователю печатать).
    # 0 — проверка активности клавиатуры выключена.
    "keyboard_idle_delay": 1.5,
    # Не кликать, пока фокус ввода находится в поле ввода (веб-форма на
    # сайте или текстовое поле Windows-программы). Определяется через UI
    # Automation с запасной эвристикой (см. clicker/focus.py).
    "block_in_input_field": True,
    # Внешний вид и управление.
    "theme": DEFAULT_THEME,
    "hotkey": "",
    # Сворачивать окно в системный трей при нажатии крестика.
    # Полное завершение программы — через значок в трее (меню «Выход»).
    "minimize_to_tray": True,
    # Заголовок вкладки браузера по умолчанию (для поиска окна).
    "browser_tab_title": DEFAULT_BROWSER_TAB_TITLE,
    "steps": [],
    # Именованные наборы шагов (пресеты) и имя активного набора.
    "presets": [],
    "active_preset": "",
}
