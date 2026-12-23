# -*- coding: utf-8 -*-
"""Временный тест полного пользовательского сценария (удаляется после проверки)."""

import ctypes
import os
import threading
import time
import tkinter as tk
from tkinter import ttk
import traceback

from clicker.app import ClickerApp
from clicker.screen import set_dpi_awareness


def watchdog():
    time.sleep(18)
    print("WATCHDOG: still running -> HANG", flush=True)
    os._exit(3)


threading.Thread(target=watchdog, daemon=True).start()

S = {}


def find_button(widget, text):
    for w in widget.winfo_children():
        try:
            if isinstance(w, ttk.Button) and str(w.cget("text")) == text:
                return w
        except Exception:
            pass
        r = find_button(w, text)
        if r:
            return r
    return None


def find_toplevel(root):
    for w in root.winfo_children():
        if isinstance(w, tk.Toplevel):
            return w
    return None


def step1():
    print(">> click 'Добавить'", flush=True)
    find_button(S["root"], "Добавить").invoke()


def step2():
    dlg = find_toplevel(S["root"])
    S["dlg"] = dlg
    print(">> dialog found:", dlg is not None, flush=True)
    if dlg is None:
        return
    dlg.type_combo.set("Перемещение окна браузера")
    dlg.type_combo.event_generate("<<ComboboxSelected>>")
    print(">> type now:", dlg._current_type(), flush=True)


def step3():
    dlg = S["dlg"]
    b = find_button(dlg, "Выбрать пиксель на экране")
    print(">> pick button:", b is not None, "-> invoke", flush=True)
    b.invoke()


def step4():
    print(">> real click", flush=True)
    u = ctypes.windll.user32
    u.SetCursorPos(300, 300)
    time.sleep(0.2)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.05)
    u.mouse_event(0x0004, 0, 0, 0, 0)


def step5():
    dlg = S["dlg"]
    print(">> dialog exists:", dlg.winfo_exists(), flush=True)
    print("   dialog state:", dlg.state() if dlg.winfo_exists() else "destroyed", flush=True)
    print("   root state:", S["root"].state(), flush=True)
    print("   x,y:", dlg.check_x_var.get(), dlg.check_y_var.get(), flush=True)
    try:
        dlg._on_cancel()
    except Exception:
        traceback.print_exc()


set_dpi_awareness()
root = tk.Tk()
app = ClickerApp(root)
S["root"] = root
root.after(300, step1)
root.after(1000, step2)
root.after(1700, step3)
root.after(2900, step4)
root.after(4200, step5)
root.after(5000, lambda: (print("DONE", flush=True), os._exit(0)))
root.mainloop()
