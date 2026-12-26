# -*- coding: utf-8 -*-
"""Загрузка и сохранение настроек в JSON-файл."""

import copy
import json
import os

from .config import DEFAULT_SETTINGS, SETTINGS_FILE
from .presets import find_preset, normalize_presets
from .steps import normalize_step


def load_settings(path=SETTINGS_FILE):
    """Читает настройки из файла. Если файла нет — возвращает значения по
    умолчанию. При ошибке разбора выбрасывает исключение (обрабатывает
    вызывающий код)."""
    data = copy.deepcopy(DEFAULT_SETTINGS)
    if not path or not os.path.exists(path):
        return data

    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    data["interval"] = raw.get("interval", data["interval"])
    data["cooldown"] = raw.get("cooldown", data["cooldown"])
    data["on_mismatch"] = raw.get("on_mismatch", data["on_mismatch"])
    data["play_sound"] = bool(raw.get("play_sound", data["play_sound"]))
    data["sound_enabled"] = bool(raw.get("sound_enabled", data["sound_enabled"]))
    data["restore_cursor"] = bool(raw.get("restore_cursor", data["restore_cursor"]))
    try:
        data["keyboard_idle_delay"] = float(
            raw.get("keyboard_idle_delay", data["keyboard_idle_delay"])
        )
    except (TypeError, ValueError):
        pass
    if data["keyboard_idle_delay"] < 0:
        data["keyboard_idle_delay"] = 0.0
    data["block_in_input_field"] = bool(
        raw.get("block_in_input_field", data["block_in_input_field"])
    )
    data["theme"] = str(raw.get("theme", data["theme"]))
    data["hotkey"] = str(raw.get("hotkey", data["hotkey"]))
    data["minimize_to_tray"] = bool(
        raw.get("minimize_to_tray", data["minimize_to_tray"])
    )
    data["browser_tab_title"] = str(
        raw.get("browser_tab_title", data["browser_tab_title"])
    )

    # Наборы шагов (пресеты) и активный набор.
    data["presets"] = normalize_presets(raw.get("presets", []))
    active = str(raw.get("active_preset", "")).strip()
    data["active_preset"] = active if find_preset(data["presets"], active) else ""

    steps = raw.get("steps")
    if steps is None:
        # Миграция старого формата (одна проверка + одна область).
        if "check_x" in raw or "x1" in raw:
            steps = [{
                "name": "",
                "check_x": raw.get("check_x", 0),
                "check_y": raw.get("check_y", 0),
                "color": raw.get("color", [0, 0, 0]),
                "tolerance": raw.get("tolerance", 10),
                "x1": raw.get("x1", 0),
                "y1": raw.get("y1", 0),
                "x2": raw.get("x2", 0),
                "y2": raw.get("y2", 0),
            }]
        else:
            steps = []
    data["steps"] = [normalize_step(s) for s in steps]
    return data


def save_settings(cfg, path=SETTINGS_FILE):
    """Сохраняет настройки в файл (UTF-8, с отступами)."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
