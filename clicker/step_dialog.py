# -*- coding: utf-8 -*-
"""Диалог создания/редактирования одного шага очереди."""

import tkinter as tk
from tkinter import ttk, messagebox

from .config import (
    DEFAULT_BROWSER_TAB_TITLE,
    STEP_TYPE_CLICK,
    STEP_TYPE_MOVE_WINDOW,
    STEP_TYPE_OPTIONS,
    STEP_TYPE_REVERSE,
)
from .windows import default_window_target


class StepDialog(tk.Toplevel):
    """Модальное окно для создания/редактирования одного шага очереди.

    Шаг бывает двух типов:

    * «Клик по области» — при совпадении цвета пикселя выполняется клик в
      случайную точку заданной прямоугольной области;
    * «Перемещение окна браузера» — при совпадении цвета пикселя окно
      браузера (ищется по названию вкладки) перемещается в заданные
      координаты и получает заданный размер.
    """

    def __init__(self, master, picker, step=None, title="Шаг",
                 default_tab_title=DEFAULT_BROWSER_TAB_TITLE):
        super().__init__(master)
        self.picker = picker
        self.result = None
        self.title(title)
        self.resizable(False, False)
        self.transient(master)

        step = step or {}
        # Состояние «включён/выключен» задаётся чекбоксом в очереди шагов,
        # в диалоге оно не редактируется, но должно сохраняться при изменении.
        self._enabled = bool(step.get("enabled", True))

        # Тип шага.
        step_type = str(step.get("type", STEP_TYPE_CLICK))
        if step_type not in STEP_TYPE_REVERSE:
            step_type = STEP_TYPE_CLICK
        self.type_var = tk.StringVar(value=STEP_TYPE_REVERSE[step_type])

        self.name_var = tk.StringVar(value=str(step.get("name", "")))
        self.check_x_var = tk.StringVar(value=str(step.get("check_x", 0)))
        self.check_y_var = tk.StringVar(value=str(step.get("check_y", 0)))
        col = step.get("color", [0, 0, 0])
        self.color_r_var = tk.StringVar(value=str(col[0]))
        self.color_g_var = tk.StringVar(value=str(col[1]))
        self.color_b_var = tk.StringVar(value=str(col[2]))
        self.tolerance_var = tk.StringVar(value=str(step.get("tolerance", 10)))
        self.play_sound_var = tk.BooleanVar(value=bool(step.get("play_sound", True)))
        self.region_x1_var = tk.StringVar(value=str(step.get("x1", 0)))
        self.region_y1_var = tk.StringVar(value=str(step.get("y1", 0)))
        self.region_x2_var = tk.StringVar(value=str(step.get("x2", 0)))
        self.region_y2_var = tk.StringVar(value=str(step.get("y2", 0)))

        # Поля перемещения окна. Для нового шага (или шага типа «клик»)
        # подставляем значения по умолчанию: левый край самого левого
        # монитора и минимально возможная ширина.
        dx, dy, dw, dh = default_window_target()
        if step_type == STEP_TYPE_MOVE_WINDOW:
            win_x = int(step.get("window_x", dx))
            win_y = int(step.get("window_y", dy))
            win_w = int(step.get("window_width", dw))
            win_h = int(step.get("window_height", dh))
        else:
            win_x, win_y, win_w, win_h = dx, dy, dw, dh
        self.window_x_var = tk.StringVar(value=str(win_x))
        self.window_y_var = tk.StringVar(value=str(win_y))
        self.window_width_var = tk.StringVar(value=str(win_w))
        self.window_height_var = tk.StringVar(value=str(win_h))
        self.tab_title_var = tk.StringVar(
            value=str(step.get("tab_title", "") or default_tab_title
                      or DEFAULT_BROWSER_TAB_TITLE)
        )

        self._build()

        for v in (self.color_r_var, self.color_g_var, self.color_b_var):
            v.trace_add("write", lambda *_: self._update_color_preview())
        self._update_color_preview()
        self._update_type_panels()

        self.protocol("WM_DELETE_WINDOW", self._on_cancel)
        self.bind("<Escape>", lambda e: self._on_cancel())
        self.grab_set()
        self.focus_force()

    # --- Построение ---

    def _build(self):
        main = ttk.Frame(self, padding=10)
        main.pack(fill="both", expand=True)

        ttk.Label(main, text="Комментарий:").grid(row=0, column=0, sticky="w", padx=4, pady=3)
        ttk.Entry(main, textvariable=self.name_var, width=42)\
            .grid(row=0, column=1, columnspan=5, sticky="we", padx=4, pady=3)

        # --- Тип шага ---
        ftype = ttk.Frame(main)
        ftype.grid(row=1, column=0, columnspan=6, sticky="we", pady=(0, 2))
        ttk.Label(ftype, text="Тип шага:").pack(side="left", padx=(4, 4))
        self.type_combo = ttk.Combobox(
            ftype, textvariable=self.type_var, state="readonly", width=34,
            values=list(STEP_TYPE_OPTIONS.keys()),
        )
        self.type_combo.pack(side="left")
        self.type_combo.bind("<<ComboboxSelected>>", lambda e: self._update_type_panels())

        # --- Проверка пикселя (условие срабатывания для обоих типов) ---
        self.f1 = ttk.LabelFrame(main, text="Проверка пикселя (условие)", padding=8)
        self.f1.grid(row=2, column=0, columnspan=6, sticky="we", pady=6)

        ttk.Label(self.f1, text="X:").grid(row=0, column=0, sticky="w", padx=4, pady=3)
        ttk.Entry(self.f1, textvariable=self.check_x_var, width=8).grid(row=0, column=1, sticky="w", padx=4, pady=3)
        ttk.Label(self.f1, text="Y:").grid(row=0, column=2, sticky="e", padx=4, pady=3)
        ttk.Entry(self.f1, textvariable=self.check_y_var, width=8).grid(row=0, column=3, sticky="w", padx=4, pady=3)
        ttk.Button(self.f1, text="Выбрать пиксель на экране", command=self._pick_pixel)\
            .grid(row=0, column=4, columnspan=3, sticky="w", padx=8, pady=3)

        ttk.Label(self.f1, text="Цвет R:").grid(row=1, column=0, sticky="w", padx=4, pady=3)
        ttk.Entry(self.f1, textvariable=self.color_r_var, width=6).grid(row=1, column=1, sticky="w", padx=4, pady=3)
        ttk.Label(self.f1, text="G:").grid(row=1, column=2, sticky="e", padx=4, pady=3)
        ttk.Entry(self.f1, textvariable=self.color_g_var, width=6).grid(row=1, column=3, sticky="w", padx=4, pady=3)
        ttk.Label(self.f1, text="B:").grid(row=1, column=4, sticky="e", padx=4, pady=3)
        ttk.Entry(self.f1, textvariable=self.color_b_var, width=6).grid(row=1, column=5, sticky="w", padx=4, pady=3)
        self.color_preview = tk.Label(self.f1, text="     ", bg="#000000", relief="solid", borderwidth=1)
        self.color_preview.grid(row=1, column=6, padx=8, pady=3)

        ttk.Label(self.f1, text="Допуск (± каждый канал):")\
            .grid(row=2, column=0, columnspan=2, sticky="w", padx=4, pady=3)
        ttk.Entry(self.f1, textvariable=self.tolerance_var, width=6).grid(row=2, column=2, sticky="w", padx=4, pady=3)

        ttk.Checkbutton(
            self.f1, text="Проигрывать звук при совпадении цвета этого пикселя",
            variable=self.play_sound_var,
        ).grid(row=3, column=0, columnspan=7, sticky="w", padx=4, pady=3)

        # --- Область клика (тип «Клик по области») ---
        self.f2 = ttk.LabelFrame(main, text="Область клика (клик в случайную точку внутри)", padding=8)
        self.f2.grid(row=3, column=0, columnspan=6, sticky="we", pady=6)

        ttk.Label(self.f2, text="X1:").grid(row=0, column=0, sticky="w", padx=4, pady=3)
        ttk.Entry(self.f2, textvariable=self.region_x1_var, width=8).grid(row=0, column=1, sticky="w", padx=4, pady=3)
        ttk.Label(self.f2, text="Y1:").grid(row=0, column=2, sticky="e", padx=4, pady=3)
        ttk.Entry(self.f2, textvariable=self.region_y1_var, width=8).grid(row=0, column=3, sticky="w", padx=4, pady=3)
        ttk.Label(self.f2, text="X2:").grid(row=0, column=4, sticky="e", padx=4, pady=3)
        ttk.Entry(self.f2, textvariable=self.region_x2_var, width=8).grid(row=0, column=5, sticky="w", padx=4, pady=3)
        ttk.Label(self.f2, text="Y2:").grid(row=0, column=6, sticky="e", padx=4, pady=3)
        ttk.Entry(self.f2, textvariable=self.region_y2_var, width=8).grid(row=0, column=7, sticky="w", padx=4, pady=3)
        ttk.Button(self.f2, text="Выбрать область мышью", command=self._pick_region)\
            .grid(row=1, column=0, columnspan=4, sticky="w", padx=4, pady=3)

        # --- Перемещение окна браузера (тип «Перемещение окна браузера») ---
        self.f3 = ttk.LabelFrame(main, text="Перемещение окна браузера", padding=8)
        self.f3.grid(row=3, column=0, columnspan=6, sticky="we", pady=6)

        ttk.Label(self.f3, text="Заголовок вкладки:").grid(row=0, column=0, sticky="w", padx=4, pady=3)
        ttk.Entry(self.f3, textvariable=self.tab_title_var, width=30)\
            .grid(row=0, column=1, columnspan=3, sticky="we", padx=4, pady=3)
        ttk.Label(
            self.f3, style="Muted.TLabel",
            text="Окно браузера ищется по названию активной вкладки (например, «Яндекс задания»).",
        ).grid(row=1, column=0, columnspan=4, sticky="w", padx=4)

        ttk.Label(self.f3, text="X:").grid(row=2, column=0, sticky="w", padx=4, pady=3)
        ttk.Entry(self.f3, textvariable=self.window_x_var, width=8).grid(row=2, column=1, sticky="w", padx=4, pady=3)
        ttk.Label(self.f3, text="Y:").grid(row=2, column=2, sticky="e", padx=4, pady=3)
        ttk.Entry(self.f3, textvariable=self.window_y_var, width=8).grid(row=2, column=3, sticky="w", padx=4, pady=3)

        ttk.Label(self.f3, text="Ширина:").grid(row=3, column=0, sticky="w", padx=4, pady=3)
        ttk.Entry(self.f3, textvariable=self.window_width_var, width=8)\
            .grid(row=3, column=1, sticky="w", padx=4, pady=3)
        ttk.Label(self.f3, text="Высота:").grid(row=3, column=2, sticky="e", padx=4, pady=3)
        ttk.Entry(self.f3, textvariable=self.window_height_var, width=8)\
            .grid(row=3, column=3, sticky="w", padx=4, pady=3)

        ttk.Button(self.f3, text="Левый край (по умолчанию)", command=self._apply_window_defaults)\
            .grid(row=4, column=0, columnspan=4, sticky="w", padx=4, pady=3)
        ttk.Label(
            self.f3, style="Muted.TLabel",
            text="Слишком маленькая ширина автоматически растянется до минимума,\nкак при стягивании окна мышью влево.",
            justify="left",
        ).grid(row=5, column=0, columnspan=4, sticky="w", padx=4)

        # --- Кнопки ---
        btns = ttk.Frame(main)
        btns.grid(row=4, column=0, columnspan=6, sticky="e", pady=(6, 0))
        ttk.Button(btns, text="OK", command=self._on_ok).pack(side="left", padx=4)
        ttk.Button(btns, text="Отмена", command=self._on_cancel).pack(side="left", padx=4)

    # --- Внутреннее ---

    def _current_type(self):
        """Внутренний код выбранного типа шага."""
        return STEP_TYPE_OPTIONS.get(self.type_var.get(), STEP_TYPE_CLICK)

    def _update_type_panels(self):
        """Показывает панель, соответствующую выбранному типу шага."""
        if self._current_type() == STEP_TYPE_MOVE_WINDOW:
            self.f2.grid_remove()
            self.f3.grid()
        else:
            self.f3.grid_remove()
            self.f2.grid()
        # Панели разной высоты — подгоняем размер окна под содержимое.
        self.update_idletasks()
        self.geometry("")

    def _apply_window_defaults(self):
        """Заполняет поля окна значениями по умолчанию (левый монитор)."""
        x, y, w, h = default_window_target()
        self.window_x_var.set(str(x))
        self.window_y_var.set(str(y))
        self.window_width_var.set(str(w))
        self.window_height_var.set(str(h))

    def _update_color_preview(self):
        try:
            r = max(0, min(255, int(self.color_r_var.get())))
            g = max(0, min(255, int(self.color_g_var.get())))
            b = max(0, min(255, int(self.color_b_var.get())))
            self.color_preview.config(bg=f"#{r:02x}{g:02x}{b:02x}")
        except (ValueError, tk.TclError):
            self.color_preview.config(bg="#888888")

    def _pick_pixel(self):
        self.picker.pick_pixel_into(
            self.check_x_var, self.check_y_var,
            self.color_r_var, self.color_g_var, self.color_b_var,
            preview=self._update_color_preview,
            hide_window=self,
        )

    def _pick_region(self):
        self.picker.pick_region_into(
            self.region_x1_var, self.region_y1_var,
            self.region_x2_var, self.region_y2_var,
            hide_window=self,
        )

    def _on_ok(self):
        try:
            check_x = int(self.check_x_var.get())
            check_y = int(self.check_y_var.get())
            r = int(self.color_r_var.get())
            g = int(self.color_g_var.get())
            b = int(self.color_b_var.get())
            tolerance = int(self.tolerance_var.get())
        except ValueError:
            messagebox.showerror("Ошибка", "Поля проверки пикселя должны содержать целые числа.", parent=self)
            return

        if not (0 <= r <= 255 and 0 <= g <= 255 and 0 <= b <= 255):
            messagebox.showerror("Ошибка", "Значения цвета R/G/B должны быть в диапазоне 0..255.", parent=self)
            return
        if not (0 <= tolerance <= 255):
            messagebox.showerror("Ошибка", "Допуск должен быть в диапазоне 0..255.", parent=self)
            return

        result = {
            "type": self._current_type(),
            "name": self.name_var.get().strip(),
            "check_x": check_x,
            "check_y": check_y,
            "color": [r, g, b],
            "tolerance": tolerance,
            "play_sound": bool(self.play_sound_var.get()),
            "enabled": self._enabled,
        }

        if result["type"] == STEP_TYPE_MOVE_WINDOW:
            try:
                win_x = int(self.window_x_var.get())
                win_y = int(self.window_y_var.get())
                win_w = int(self.window_width_var.get())
                win_h = int(self.window_height_var.get())
            except ValueError:
                messagebox.showerror(
                    "Ошибка", "Координаты и размеры окна должны быть целыми числами.", parent=self,
                )
                return
            if win_w < 0 or win_h < 0:
                messagebox.showerror(
                    "Ошибка", "Ширина и высота окна не могут быть отрицательными.", parent=self,
                )
                return
            tab_title = self.tab_title_var.get().strip()
            if not tab_title:
                messagebox.showerror("Ошибка", "Укажите заголовок вкладки браузера.", parent=self)
                return
            result.update({
                "window_x": win_x,
                "window_y": win_y,
                "window_width": win_w,
                "window_height": win_h,
                "tab_title": tab_title,
            })
        else:
            try:
                x1 = int(self.region_x1_var.get())
                y1 = int(self.region_y1_var.get())
                x2 = int(self.region_x2_var.get())
                y2 = int(self.region_y2_var.get())
            except ValueError:
                messagebox.showerror(
                    "Ошибка", "Координаты области клика должны быть целыми числами.", parent=self,
                )
                return
            x1, x2 = sorted((x1, x2))
            y1, y2 = sorted((y1, y2))
            result.update({"x1": x1, "y1": y1, "x2": x2, "y2": y2})

        self.result = result
        self.destroy()

    def _on_cancel(self):
        self.result = None
        self.destroy()
