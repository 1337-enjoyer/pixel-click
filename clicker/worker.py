# -*- coding: utf-8 -*-
"""Фоновый поток, выполняющий очередь шагов."""

import random
import time

from .config import STEP_TYPE_MOVE_WINDOW
from .focus import FocusMonitor
from .keyboard import KeyboardMonitor
from .screen import click_at, grab_pixel, is_mouse_moving
from .sound import SoundPlayer
from .steps import color_match
from .windows import find_window_by_title, move_window_to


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
        # Задержка клика, пока пользователь печатает: сколько секунд простоя
        # клавиатуры нужно выждать перед кликом (0 — проверка выключена).
        keyboard_delay = float(cfg.get("keyboard_idle_delay", 0.0) or 0.0)
        # Не кликать, пока фокус ввода находится в поле ввода (веб-форма на
        # сайте или текстовое поле Windows-программы).
        block_in_input = bool(cfg.get("block_in_input_field", True))

        # Пока очередь работает, следим за активностью клавиатуры в фоне.
        keyboard = KeyboardMonitor()
        keyboard.start()

        # Отслеживание фокуса в поле ввода — в отдельном фоновом потоке.
        focus = FocusMonitor()
        if block_in_input:
            focus.start()
            self._emit(f"Проверка фокуса в поле ввода: включена ({focus.backend()}).")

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
                        if step.get("type") == STEP_TYPE_MOVE_WINDOW:
                            # Шаг «перемещение окна браузера»: вместо клика
                            # переносим нужное окно в заданные координаты.
                            self._move_browser_window(i, len(steps), step, (r, g, b), cfg)
                        else:
                            # Если пользователь печатает, откладываем клик, пока
                            # клавиатура не «успокоится» на заданное время.
                            if keyboard_delay > 0 and not self._wait_keyboard_idle(
                                keyboard, keyboard_delay, i, len(steps)
                            ):
                                break
                            # Если фокус в поле ввода — откладываем клик, пока
                            # пользователь не выйдет из поля (веб или Windows).
                            if block_in_input and not self._wait_input_free(
                                focus, i, len(steps)
                            ):
                                break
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
                        # Пауза после действия перед следующим шагом.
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

        keyboard.stop()
        focus.stop()

    def _wait_keyboard_idle(self, keyboard, delay, index, total):
        """Ждёт, пока клавиатура будет простаивать ``delay`` секунд.

        Возвращает ``True``, если можно кликать, и ``False``, если во время
        ожидания пришла команда остановки. Сообщение в журнал пишется один
        раз — только если ожидание действительно потребовалось.
        """
        idle = keyboard.seconds_since_last_activity()
        if idle is None or idle >= delay:
            return True
        self._emit(
            f"Шаг {index + 1}/{total}: клавиатура активна — клик отложен "
            f"до {delay:g} с простоя."
        )
        while not self.stop_event.is_set():
            idle = keyboard.seconds_since_last_activity()
            if idle is None or idle >= delay:
                return True
            remaining = delay - idle
            self.stop_event.wait(min(remaining, 0.05))
        return False

    def _wait_input_free(self, focus, index, total):
        """Ждёт, пока фокус ввода покинет поле ввода.

        Возвращает ``True``, если можно кликать, и ``False``, если во время
        ожидания пришла команда остановки. Сообщение в журнал пишется один
        раз — только если ожидание действительно потребовалось.
        """
        if not focus.is_input_focused():
            return True
        self._emit(
            f"Шаг {index + 1}/{total}: фокус в поле ввода — клик отложен "
            f"до выхода из поля."
        )
        while not self.stop_event.is_set():
            if not focus.is_input_focused():
                return True
            self.stop_event.wait(0.1)
        return False

    def _move_browser_window(self, i, total, step, rgb, cfg):
        """Перемещает окно браузера, найденное по заголовку активной вкладки.

        Заголовок берётся из шага; если он пуст — из общих настроек
        (``browser_tab_title``). Окно перемещается в заданные координаты и
        получает заданный размер (слишком маленькая ширина растягивается до
        минимально допустимой — как при стягивании окна мышью).
        """
        title = str(step.get("tab_title") or cfg.get("browser_tab_title") or "").strip()
        if not title:
            self._emit(
                f"Шаг {i + 1}/{total}: не задан заголовок вкладки браузера — окно не найдено."
            )
            return
        hwnd = find_window_by_title(title)
        if not hwnd:
            self._emit(
                f"Шаг {i + 1}/{total}: совпадение RGB{tuple(rgb)}, но окно с вкладкой "
                f"«{title}» не найдено."
            )
            return
        rect = move_window_to(
            hwnd, step["window_x"], step["window_y"],
            step["window_width"], step["window_height"],
        )
        if rect:
            width = rect[2] - rect[0]
            height = rect[3] - rect[1]
            self._emit(
                f"Шаг {i + 1}/{total}: совпадение RGB{tuple(rgb)} → окно «{title}» "
                f"перемещено в ({rect[0]}, {rect[1]}), размер {width}×{height}."
            )
        else:
            self._emit(
                f"Шаг {i + 1}/{total}: не удалось переместить окно «{title}» "
                f"(возможно, не установлен pywin32)."
            )
