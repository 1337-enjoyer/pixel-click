# -*- coding: utf-8 -*-
"""Фоновый поток, выполняющий очередь шагов."""

import random
import time

from .screen import click_at, grab_pixel, is_mouse_moving
from .sound import SoundPlayer
from .steps import color_match


# --- Защита от «вырывания» курсора ---------------------------------------
# Перед кликом проверяем, не двигает ли пользователь мышь прямо сейчас.
# Если двигает — клик пропускается, чтобы не выдернуть у него курсор.
# MOUSE_MOVE_THRESHOLD_MS — за сколько последних миллисекунд считаем
# движение «свежим»; MOUSE_MOVE_SAMPLE_MS — интервал между замерами позиции.
MOUSE_MOVE_THRESHOLD_MS = 100
MOUSE_MOVE_SAMPLE_MS = 15


class ClickerWorker:
    """Выполняет очередь шагов в отдельном потоке.

    Общается с интерфейсом через ``msg_queue``: кладёт кортежи
    ``("log", текст)`` и ``("status", текст)``. Останавливается по
    ``stop_event``.
    """

    def __init__(self, stop_event, msg_queue, sound_player=None):
        self.stop_event = stop_event
        self.msg_queue = msg_queue
        self.sound = sound_player if sound_player is not None else SoundPlayer()

    def _emit(self, text):
        self.msg_queue.put(("log", text))

    def run(self, cfg):
        """Основной цикл. ``cfg`` — словарь настроек (см. app._read_config)."""
        steps = cfg["steps"]
        interval = cfg["interval"]
        cooldown = cfg["cooldown"]
        on_mismatch = cfg["on_mismatch"]
        restore_cursor = cfg.get("restore_cursor", True)
        # «Живой» общий флаг звука шагов: читается на каждом проходе, поэтому
        # переключение действует без перезапуска. Резерв — значение из cfg.
        runtime = cfg.get("runtime") or {}
        fallback_play_sound = bool(cfg.get("play_sound", True))

        while not self.stop_event.is_set():
            t0 = time.time()
            try:
                for i, step in enumerate(steps):
                    if self.stop_event.is_set():
                        break

                    # Выключенный чекбоксом шаг полностью пропускается.
                    # Значение читается на каждой итерации, поэтому включение
                    # и выключение действует без перезапуска очереди.
                    if not step.get("enabled", True):
                        continue

                    r, g, b = grab_pixel(step["check_x"], step["check_y"])
                    if color_match((r, g, b), step["color"], step["tolerance"]):
                        # Защита от вырывания курсора: если пользователь
                        # двигает мышь прямо сейчас — не кликаем в этом цикле,
                        # а просто пропускаем шаг (пиксель перепроверится позже).
                        if is_mouse_moving(MOUSE_MOVE_THRESHOLD_MS, MOUSE_MOVE_SAMPLE_MS):
                            self._emit(
                                f"Шаг {i + 1}/{len(steps)}: мышь в движении — клик пропущен."
                            )
                            continue
                        x = random.randint(step["x1"], step["x2"])
                        y = random.randint(step["y1"], step["y2"])
                        self._emit(
                            f"Шаг {i + 1}/{len(steps)}: совпадение RGB({r}, {g}, {b}) "
                            f"→ клик в ({x}, {y})"
                        )
                        # Клик с возвратом курсора в исходную позицию.
                        click_at(x, y, restore_cursor=restore_cursor)
                        # Звук: общий выключатель и персональная настройка шага.
                        # Оба читаются на каждой итерации — меняются без перезапуска.
                        if runtime.get("play_sound", fallback_play_sound) \
                                and step.get("play_sound", True):
                            self.sound.alert()
                        # Пауза после клика перед следующим шагом.
                        self.stop_event.wait(cooldown)
                    else:
                        self._emit(
                            f"Шаг {i + 1}/{len(steps)}: пиксель ({step['check_x']}, {step['check_y']}) "
                            f"= RGB({r}, {g}, {b}), ожидался RGB{tuple(step['color'])} "
                            f"±{step['tolerance']} — нет совпадения."
                        )
                        if on_mismatch == "restart":
                            # Прерываем проход, начнём очередь заново после паузы.
                            break
                        # on_mismatch == "skip": просто идём к следующему шагу.
            except Exception as e:
                self._emit(f"Ошибка в цикле: {e}")
                time.sleep(0.5)

            elapsed = time.time() - t0
            wait = interval - elapsed
            self.stop_event.wait(wait if wait > 0 else 0.01)
