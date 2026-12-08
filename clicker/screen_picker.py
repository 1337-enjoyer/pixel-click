# -*- coding: utf-8 -*-
"""Выбор пикселя и прямоугольной области мышью через полноэкранный оверлей."""

import os
import tempfile
import tkinter as tk
from tkinter import messagebox

from .screen import ImageGrab, get_virtual_screen_bounds, grab_full_screen


class ScreenPicker:
    """Показывает снимок экрана и позволяет выбрать пиксель или область.

    Результат выбора записывается в переданные :class:`tkinter.StringVar`.
    """

    def __init__(self, root, log=None):
        self.root = root
        self._log = log if log is not None else (lambda _msg: None)
        self._overlay_photo = None  # держим ссылку на картинку оверлея

    # --- Общий оверлей ------------------------------------------------------

    def _show_overlay(self, cursor="crosshair"):
        """Делает снимок всех мониторов и показывает оверлей поверх всего
        виртуального рабочего стола.

        Возвращает ``(toplevel, canvas, image, tmp_path, (vx, vy))`` либо
        ``None`` при ошибке. ``vx``/``vy`` — смещение левого верхнего угла
        виртуального стола; оно нужно, чтобы перевести координаты оверлея в
        абсолютные координаты экрана (могут быть отрицательными)."""
        try:
            img = grab_full_screen()
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сделать снимок экрана:\n{e}")
            return None

        tmp = os.path.join(tempfile.gettempdir(), "clicker_overlay.png")
        try:
            img.save(tmp, "PNG")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить снимок:\n{e}")
            return None

        w, h = img.size
        # Смещение виртуального рабочего стола. Обычно (0, 0), но если
        # дополнительные мониторы слева/сверху — координаты отрицательные.
        vx, vy, vw, vh = get_virtual_screen_bounds()
        if (vw, vh) != (w, h):
            # Снимок не покрывает весь виртуальный стол (например, старая
            # версия Pillow без all_screens) — считаем от левого верхнего угла.
            vx, vy = 0, 0

        top = tk.Toplevel(self.root)
        top.overrideredirect(True)
        top.attributes("-topmost", True)
        # Формат "WxH+vx+vy"; при отрицательных vx/vy получится, например,
        # "3840x1137+-1920+0" — Tk корректно размещает окно на втором мониторе.
        top.geometry(f"{w}x{h}+{vx}+{vy}")
        top.config(cursor=cursor)

        canvas = tk.Canvas(top, width=w, height=h, highlightthickness=0, bd=0)
        canvas.pack(fill="both", expand=True)

        try:
            photo = tk.PhotoImage(file=tmp)
        except Exception as e:
            top.destroy()
            messagebox.showerror("Ошибка", f"Не удалось отобразить снимок:\n{e}")
            return None
        canvas.create_image(0, 0, anchor="nw", image=photo)
        self._overlay_photo = photo  # держим ссылку, иначе сборщик удалит

        top.focus_force()
        try:
            top.grab_set()
        except Exception:
            pass
        return top, canvas, img, tmp, (vx, vy)

    def _close_overlay(self, top, tmp):
        try:
            top.grab_release()
        except Exception:
            pass
        top.destroy()
        try:
            os.remove(tmp)
        except Exception:
            pass

    def _restore_after_pick(self, hide_window):
        self.root.deiconify()
        self.root.lift()
        if hide_window is not None:
            try:
                hide_window.deiconify()
                hide_window.lift()
                hide_window.grab_set()
            except Exception:
                pass

    def _begin_pick(self, hide_window):
        """Скрывает окна перед показом оверлея. Возвращает False, если нет Pillow."""
        if ImageGrab is None:
            messagebox.showerror("Ошибка", "Не установлена библиотека Pillow.\nВыполните: pip install Pillow")
            return False
        self.root.withdraw()
        if hide_window is not None:
            try:
                hide_window.grab_release()
            except Exception:
                pass
            hide_window.withdraw()
        return True

    # --- Выбор пикселя ------------------------------------------------------

    def pick_pixel_into(self, x_var, y_var, r_var, g_var, b_var, preview=None, hide_window=None):
        """Позволяет кликнуть по пикселю; координаты и цвет пишутся в переданные
        переменные. Опционально скрывает окно-источник (hide_window) на время выбора."""
        if not self._begin_pick(hide_window):
            return
        self.root.after(200, lambda: self._pick_pixel_overlay_into(
            x_var, y_var, r_var, g_var, b_var, preview, hide_window))

    def _pick_pixel_overlay_into(self, x_var, y_var, r_var, g_var, b_var, preview, hide_window):
        res = self._show_overlay()
        if res is None:
            self._restore_after_pick(hide_window)
            return
        top, canvas, img, tmp, (vx, vy) = res

        canvas.create_text(
            24, 24, anchor="nw", fill="#ffff00",
            text="Кликните по нужному пикселю. Esc — отмена.",
            font=("Segoe UI", 16, "bold"),
        )

        def finish():
            self._close_overlay(top, tmp)
            self._restore_after_pick(hide_window)

        def on_click(event):
            # Координаты канвы -> абсолютные координаты экрана (с учётом
            # смещения виртуального рабочего стола, т.е. любого монитора).
            ax, ay = event.x + vx, event.y + vy
            r, g, b = img.getpixel((event.x, event.y))[:3]  # type: ignore
            x_var.set(str(ax))
            y_var.set(str(ay))
            r_var.set(str(r))
            g_var.set(str(g))
            b_var.set(str(b))
            if preview is not None:
                preview()
            self._log(f"Выбран пиксель ({ax}, {ay}), цвет RGB({r}, {g}, {b})")
            finish()

        canvas.bind("<Button-1>", on_click)
        top.bind("<Escape>", lambda e: finish())

    # --- Выбор области ------------------------------------------------------

    def pick_region_into(self, x1_var, y1_var, x2_var, y2_var, hide_window=None):
        """Позволяет растянуть рамку; координаты углов пишутся в переданные переменные."""
        if not self._begin_pick(hide_window):
            return
        self.root.after(200, lambda: self._pick_region_overlay_into(
            x1_var, y1_var, x2_var, y2_var, hide_window))

    def _pick_region_overlay_into(self, x1_var, y1_var, x2_var, y2_var, hide_window):
        res = self._show_overlay()
        if res is None:
            self._restore_after_pick(hide_window)
            return
        top, canvas, img, tmp, (vx, vy) = res

        canvas.create_text(
            24, 24, anchor="nw", fill="#ffff00",
            text="Зажмите ЛКМ и растяните рамку вокруг кнопки. Esc — отмена.",
            font=("Segoe UI", 16, "bold"),
        )

        start = {"x": 0, "y": 0}
        rect_ids = []

        def finish():
            self._close_overlay(top, tmp)
            self._restore_after_pick(hide_window)

        def on_press(event):
            start["x"], start["y"] = event.x, event.y
            if rect_ids:
                canvas.delete(rect_ids[0])
                rect_ids.clear()
            rect_ids.append(canvas.create_rectangle(
                event.x, event.y, event.x, event.y, outline="#ff0000", width=3
            ))

        def on_motion(event):
            if rect_ids:
                canvas.coords(rect_ids[0], start["x"], start["y"], event.x, event.y)

        def on_release(event):
            rx1, rx2 = sorted((start["x"], event.x))
            ry1, ry2 = sorted((start["y"], event.y))
            # Координаты канвы -> абсолютные координаты экрана (любой монитор).
            ax1, ay1 = rx1 + vx, ry1 + vy
            ax2, ay2 = rx2 + vx, ry2 + vy
            x1_var.set(str(ax1))
            y1_var.set(str(ay1))
            x2_var.set(str(ax2))
            y2_var.set(str(ay2))
            self._log(f"Выбрана область клика: ({ax1}, {ay1}) - ({ax2}, {ay2})")
            finish()

        canvas.bind("<ButtonPress-1>", on_press)
        canvas.bind("<B1-Motion>", on_motion)
        canvas.bind("<ButtonRelease-1>", on_release)
        top.bind("<Escape>", lambda e: finish())
