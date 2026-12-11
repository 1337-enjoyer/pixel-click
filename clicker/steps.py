# -*- coding: utf-8 -*-
"""Модель шага очереди и сравнение цвета пикселя."""


def color_match(pixel, target, tolerance):
    """Совпадает ли цвет пикселя с целевым в пределах допуска по каждому каналу."""
    return all(abs(int(pixel[i]) - int(target[i])) <= tolerance for i in range(3))


def normalize_step(step):
    """Приводит словарь шага к полному набору полей и корректным типам."""
    col = step.get("color", [0, 0, 0])
    if not isinstance(col, (list, tuple)) or len(col) < 3:
        col = [0, 0, 0]
    x1, x2 = sorted((int(step.get("x1", 0)), int(step.get("x2", 0))))
    y1, y2 = sorted((int(step.get("y1", 0)), int(step.get("y2", 0))))
    return {
        "name": str(step.get("name", "")),
        "check_x": int(step.get("check_x", 0)),
        "check_y": int(step.get("check_y", 0)),
        "color": [int(col[0]), int(col[1]), int(col[2])],
        "tolerance": int(step.get("tolerance", 10)),
        "x1": x1,
        "y1": y1,
        "x2": x2,
        "y2": y2,
        "play_sound": bool(step.get("play_sound", True)),
        "enabled": bool(step.get("enabled", True)),
    }
