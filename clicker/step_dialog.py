# -*- coding: utf-8 -*-
"""Диалог создания/редактирования одного шага очереди."""

import tkinter as tk
from tkinter import ttk, messagebox


class StepDialog(tk.Toplevel):
    """Модальное окно для создания/редактирования одного шага очереди."""

    def __init__(self, master, picker, step=None, title="Шаг"):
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

        self._build()

        for v in (self.color_r_var, self.color_g_var, self.color_b_var):
            v.trace_add("write", lambda *_: self._update_color_preview())
        self._update_color_preview()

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

        # --- Проверка пикселя ---
        f1 = ttk.LabelFrame(main, text="Проверка пикселя", padding=8)
        f1.grid(row=1, column=0, columnspan=6, sticky="we", pady=6)

        ttk.Label(f1, text="X:").grid(row=0, column=0, sticky="w", padx=4, pady=3)
        ttk.Entry(f1, textvariable=self.check_x_var, width=8).grid(row=0, column=1, sticky="w", padx=4, pady=3)
        ttk.Label(f1, text="Y:").grid(row=0, column=2, sticky="e", padx=4, pady=3)
        ttk.Entry(f1, textvariable=self.check_y_var, width=8).grid(row=0, column=3, sticky="w", padx=4, pady=3)
        ttk.Button(f1, text="Выбрать пиксель на экране", command=self._pick_pixel)\
            .grid(row=0, column=4, columnspan=3, sticky="w", padx=8, pady=3)

        ttk.Label(f1, text="Цвет R:").grid(row=1, column=0, sticky="w", padx=4, pady=3)
        ttk.Entry(f1, textvariable=self.color_r_var, width=6).grid(row=1, column=1, sticky="w", padx=4, pady=3)
        ttk.Label(f1, text="G:").grid(row=1, column=2, sticky="e", padx=4, pady=3)
        ttk.Entry(f1, textvariable=self.color_g_var, width=6).grid(row=1, column=3, sticky="w", padx=4, pady=3)
        ttk.Label(f1, text="B:").grid(row=1, column=4, sticky="e", padx=4, pady=3)
        ttk.Entry(f1, textvariable=self.color_b_var, width=6).grid(row=1, column=5, sticky="w", padx=4, pady=3)
        self.color_preview = tk.Label(f1, text="     ", bg="#000000", relief="solid", borderwidth=1)
        self.color_preview.grid(row=1, column=6, padx=8, pady=3)

        ttk.Label(f1, text="Допуск (± каждый канал):")\
            .grid(row=2, column=0, columnspan=2, sticky="w", padx=4, pady=3)
        ttk.Entry(f1, textvariable=self.tolerance_var, width=6).grid(row=2, column=2, sticky="w", padx=4, pady=3)

        ttk.Checkbutton(
            f1, text="Проигрывать звук при совпадении цвета этого пикселя",
            variable=self.play_sound_var,
        ).grid(row=3, column=0, columnspan=7, sticky="w", padx=4, pady=3)

        # --- Область клика ---
        f2 = ttk.LabelFrame(main, text="Область клика (клик в случайную точку внутри)", padding=8)
        f2.grid(row=2, column=0, columnspan=6, sticky="we", pady=6)

        ttk.Label(f2, text="X1:").grid(row=0, column=0, sticky="w", padx=4, pady=3)
        ttk.Entry(f2, textvariable=self.region_x1_var, width=8).grid(row=0, column=1, sticky="w", padx=4, pady=3)
        ttk.Label(f2, text="Y1:").grid(row=0, column=2, sticky="e", padx=4, pady=3)
        ttk.Entry(f2, textvariable=self.region_y1_var, width=8).grid(row=0, column=3, sticky="w", padx=4, pady=3)
        ttk.Label(f2, text="X2:").grid(row=0, column=4, sticky="e", padx=4, pady=3)
        ttk.Entry(f2, textvariable=self.region_x2_var, width=8).grid(row=0, column=5, sticky="w", padx=4, pady=3)
        ttk.Label(f2, text="Y2:").grid(row=0, column=6, sticky="e", padx=4, pady=3)
        ttk.Entry(f2, textvariable=self.region_y2_var, width=8).grid(row=0, column=7, sticky="w", padx=4, pady=3)
        ttk.Button(f2, text="Выбрать область мышью", command=self._pick_region)\
            .grid(row=1, column=0, columnspan=4, sticky="w", padx=4, pady=3)

        # --- Кнопки ---
        btns = ttk.Frame(main)
        btns.grid(row=3, column=0, columnspan=6, sticky="e", pady=(6, 0))
        ttk.Button(btns, text="OK", command=self._on_ok).pack(side="left", padx=4)
        ttk.Button(btns, text="Отмена", command=self._on_cancel).pack(side="left", padx=4)

    # --- Внутреннее ---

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
            x1 = int(self.region_x1_var.get())
            y1 = int(self.region_y1_var.get())
            x2 = int(self.region_x2_var.get())
            y2 = int(self.region_y2_var.get())
        except ValueError:
            messagebox.showerror("Ошибка", "Поля должны содержать целые числа.", parent=self)
            return

        if not (0 <= r <= 255 and 0 <= g <= 255 and 0 <= b <= 255):
            messagebox.showerror("Ошибка", "Значения цвета R/G/B должны быть в диапазоне 0..255.", parent=self)
            return
        if not (0 <= tolerance <= 255):
            messagebox.showerror("Ошибка", "Допуск должен быть в диапазоне 0..255.", parent=self)
            return

        x1, x2 = sorted((x1, x2))
        y1, y2 = sorted((y1, y2))
        self.result = {
            "name": self.name_var.get().strip(),
            "check_x": check_x,
            "check_y": check_y,
            "color": [r, g, b],
            "tolerance": tolerance,
            "x1": x1,
            "y1": y1,
            "x2": x2,
            "y2": y2,
            "play_sound": bool(self.play_sound_var.get()),
            "enabled": self._enabled,
        }
        self.destroy()

    def _on_cancel(self):
        self.result = None
        self.destroy()
