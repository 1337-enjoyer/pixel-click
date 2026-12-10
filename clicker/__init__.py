# -*- coding: utf-8 -*-
"""Пакет автокликера по пикселю с очередью шагов.

Модули:
  * :mod:`clicker.config`        — общие константы и значения по умолчанию;
  * :mod:`clicker.screen`        — снимок экрана, чтение пикселя, клик мышью;
  * :mod:`clicker.sound`         — звуковые уведомления программы;
  * :mod:`clicker.steps`         — модель шага очереди и сравнение цвета;
  * :mod:`clicker.settings`      — загрузка/сохранение настроек;
  * :mod:`clicker.theme`         — цветовые схемы (темы) интерфейса;
  * :mod:`clicker.hotkey`        — глобальные горячие клавиши старт/стоп;
  * :mod:`clicker.screen_picker` — выбор пикселя/области мышью (оверлей);
  * :mod:`clicker.step_dialog`   — диалог редактирования шага;
  * :mod:`clicker.worker`        — фоновый поток выполнения очереди;
  * :mod:`clicker.app`           — главное окно приложения.
"""

from .app import ClickerApp

__all__ = ["ClickerApp"]
