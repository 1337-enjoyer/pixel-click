# -*- coding: utf-8 -*-
"""Наборы шагов (пресеты): хранение, поиск и переключение между ними.

Набор — это именованный список шагов очереди (проверка пикселя + область
клика). Позволяет быстро переключаться между разными сценариями работы,
не перенастраивая очередь вручную.
"""

from .steps import normalize_step


def normalize_preset(preset):
    """Приводит словарь набора к полному виду: имя + список нормализованных шагов."""
    steps = preset.get("steps", [])
    if not isinstance(steps, list):
        steps = []
    return {
        "name": str(preset.get("name", "")).strip(),
        "steps": [normalize_step(s) for s in steps],
    }


def normalize_presets(presets):
    """Нормализует список наборов, отбрасывая пустые имена и дубликаты."""
    result = []
    seen = set()
    if not isinstance(presets, list):
        return result
    for preset in presets:
        if not isinstance(preset, dict):
            continue
        normalized = normalize_preset(preset)
        if not normalized["name"] or normalized["name"] in seen:
            continue
        seen.add(normalized["name"])
        result.append(normalized)
    return result


def find_preset(presets, name):
    """Возвращает набор по имени или ``None``."""
    for preset in presets:
        if preset.get("name") == name:
            return preset
    return None


def upsert_preset(presets, name, steps):
    """Создаёт набор ``name`` или перезаписывает его шаги. Возвращает набор."""
    preset = find_preset(presets, name)
    if preset is None:
        preset = {"name": name, "steps": []}
        presets.append(preset)
    preset["steps"] = [normalize_step(s) for s in steps]
    return preset


def delete_preset(presets, name):
    """Удаляет набор по имени. Возвращает ``True``, если набор был удалён."""
    for i, preset in enumerate(presets):
        if preset.get("name") == name:
            del presets[i]
            return True
    return False
