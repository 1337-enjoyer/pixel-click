# -*- coding: utf-8 -*-
"""Главное окно приложения и связка всех модулей."""

import queue
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

from .config import (
    DEFAULT_BROWSER_TAB_TITLE,
    MISMATCH_OPTIONS,
    MISMATCH_REVERSE,
    SETTINGS_FILE,
    STEP_TYPE_MOVE_WINDOW,
)
from .hotkey import HotkeyCaptureDialog, HotkeyListener, parse_hotkey
from .presets import (
    delete_preset as delete_preset_data,
    find_preset,
    normalize_preset,
    normalize_presets,
    upsert_preset,
)
from .screen import ImageGrab, grab_pixel
from .screen_picker import ScreenPicker
from .settings import load_settings, save_settings
from .sound import SoundPlayer
from .step_dialog import StepDialog
from .steps import color_match, normalize_step
from .theme import DEFAULT_THEME, THEMES, apply_theme
from .worker import ClickerWorker


class ClickerApp:
    def __init__(self, root):
        self.root = root
        root.title("Автокликер по пикселю (очередь шагов)")
        root.minsize(820, 640)

        # Состояние работы
        self.running = False
        self.stop_event = threading.Event()
        self.worker_thread = None
        self.msg_queue = queue.Queue()

        # Очередь шагов: список словарей (см. normalize_step)
        self.steps = []

        # Именованные наборы шагов (пресеты) и имя активного набора.
        self.presets = []
        self.active_preset = ""
        self.preset_var = tk.StringVar(value="")

        # Переменные интерфейса
        self.interval_var = tk.StringVar(value="1.0")
        self.cooldown_var = tk.StringVar(value="1.0")
        self.on_mismatch_var = tk.StringVar(value=list(MISMATCH_OPTIONS.keys())[0])
        self.sound_enabled_var = tk.BooleanVar(value=True)
        self.play_sound_var = tk.BooleanVar(value=True)
        self.restore_cursor_var = tk.BooleanVar(value=True)
        # Сколько секунд клавиатура должна простоять, прежде чем кликать.
        self.keyboard_idle_var = tk.StringVar(value="1.5")
        # Не кликать, пока фокус в поле ввода (веб-форма или поле Windows).
        self.block_in_input_var = tk.BooleanVar(value=True)
        self.status_var = tk.StringVar(value="Остановлено")

        # Внешний вид и управление.
        self.theme_var = tk.StringVar(value=DEFAULT_THEME)
        self.hotkey_var = tk.StringVar(value="")
        # Заголовок вкладки браузера по умолчанию (для поиска окна).
        self.browser_tab_title_var = tk.StringVar(value=DEFAULT_BROWSER_TAB_TITLE)

        # Сворачивать окно в системный трей при нажатии крестика.
        self.minimize_to_tray_var = tk.BooleanVar(value=True)
        # Значок в трее (создаётся, если доступна библиотека pystray).
        self.tray_icon = None

        # Общие звуки программы (общий выключатель).
        self.sound_player = SoundPlayer(enabled=self.sound_enabled_var.get())

        # «Живые» флаги для рабочего потока: их можно менять без перезапуска
        # (общий выключатель звука шагов). Рабочий поток читает их на каждом
        # проходе, поэтому изменение действует сразу.
        self.runtime = {"play_sound": bool(self.play_sound_var.get())}
        self.play_sound_var.trace_add("write", self._on_play_sound_change)

        # Глобальная горячая клавиша старт/стоп. Срабатывание приходит через
        # очередь сообщений, чтобы обработка шла в главном потоке tkinter.
        self.hotkey_listener = HotkeyListener(
            lambda: self.msg_queue.put(("hotkey", ""))
        )

        # Выбор пикселя/области мышью.
        self.screen_picker = ScreenPicker(self.root, log=self._log)

        self._build_ui()
        self._load_settings()
        self._apply_theme()
        self._start_hotkey()
        self._create_tray()
        self._poll_queue()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # --- Построение интерфейса ---------------------------------------------

    def _build_ui(self):
        main = ttk.Frame(self.root, padding=10)
        main.pack(fill="both", expand=True)

        # --- Вкладки: очередь шагов, настройки, журнал ---
        self.notebook = ttk.Notebook(main)
        self.notebook.pack(fill="both", expand=True)

        steps_tab = ttk.Frame(self.notebook, padding=8)
        settings_tab = ttk.Frame(self.notebook, padding=8)
        log_tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(steps_tab, text="Очередь шагов")
        self.notebook.add(settings_tab, text="Настройки")
        self.notebook.add(log_tab, text="Журнал")

        # --- Вкладка «Очередь шагов» ---
        f1 = steps_tab

        # --- Панель наборов шагов (пресетов) ---
        preset_bar = ttk.Frame(f1)
        preset_bar.pack(side="top", fill="x", pady=(0, 6))

        ttk.Label(preset_bar, text="Набор шагов:").pack(side="left", padx=(0, 4))
        self.preset_combo = ttk.Combobox(
            preset_bar, textvariable=self.preset_var, state="readonly", width=30, values=[],
        )
        self.preset_combo.pack(side="left", padx=4)
        self.preset_combo.bind("<<ComboboxSelected>>", self._on_preset_selected)

        ttk.Button(preset_bar, text="Сохранить", command=self.save_preset).pack(side="left", padx=2)
        ttk.Button(preset_bar, text="Сохранить как…", command=self.save_preset_as).pack(side="left", padx=2)
        ttk.Button(preset_bar, text="Переименовать", command=self.rename_preset).pack(side="left", padx=2)
        ttk.Button(preset_bar, text="Удалить набор", command=self.delete_preset).pack(side="left", padx=2)

        tree_frame = ttk.Frame(f1)
        tree_frame.pack(side="left", fill="both", expand=True)

        columns = ("num", "type", "enabled", "pixel", "color", "tol", "sound", "action", "name")
        self.tree = ttk.Treeview(tree_frame, columns=columns, show="headings",
                                 height=8, selectmode="browse")
        self.tree.heading("num", text="№")
        self.tree.heading("type", text="Тип")
        self.tree.heading("enabled", text="Вкл")
        self.tree.heading("pixel", text="Пиксель (X, Y)")
        self.tree.heading("color", text="Цвет R,G,B")
        self.tree.heading("tol", text="Допуск")
        self.tree.heading("sound", text="Звук")
        self.tree.heading("action", text="Действие")
        self.tree.heading("name", text="Комментарий")
        self.tree.column("num", width=40, anchor="center")
        self.tree.column("type", width=80, anchor="center")
        self.tree.column("enabled", width=50, anchor="center")
        self.tree.column("pixel", width=140, anchor="center")
        self.tree.column("color", width=120, anchor="center")
        self.tree.column("tol", width=60, anchor="center")
        self.tree.column("sound", width=60, anchor="center")
        self.tree.column("action", width=220, anchor="center")
        self.tree.column("name", width=150, anchor="w")

        sb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        # Клик по колонкам «Вкл» и «Звук» переключает настройку шага;
        # двойной клик по строке (кроме этих колонок) открывает редактор.
        self.tree.bind("<Button-1>", self._on_tree_click)
        self.tree.bind("<Double-1>", self._on_tree_double_click)

        btns = ttk.Frame(f1)
        btns.pack(side="left", fill="y", padx=(8, 0))
        ttk.Button(btns, text="Добавить", command=self.add_step).pack(fill="x", pady=2)
        ttk.Button(btns, text="Изменить", command=self.edit_step).pack(fill="x", pady=2)
        ttk.Button(btns, text="Удалить", command=self.delete_step).pack(fill="x", pady=2)
        ttk.Separator(btns, orient="horizontal").pack(fill="x", pady=6)
        ttk.Button(btns, text="Вверх", command=lambda: self.move_step(-1)).pack(fill="x", pady=2)
        ttk.Button(btns, text="Вниз", command=lambda: self.move_step(1)).pack(fill="x", pady=2)
        ttk.Separator(btns, orient="horizontal").pack(fill="x", pady=6)
        ttk.Button(btns, text="Проверить сейчас", command=self.test_now).pack(fill="x", pady=2)

        # --- Вкладка «Настройки» ---
        # --- Общие настройки ---
        f0 = ttk.LabelFrame(settings_tab, text="Общие настройки", padding=8)
        f0.pack(fill="x", pady=4)

        ttk.Label(f0, text="Интервал между проходами, сек:")\
            .grid(row=0, column=0, sticky="w", padx=4, pady=3)
        ttk.Entry(f0, textvariable=self.interval_var, width=10)\
            .grid(row=0, column=1, sticky="w", padx=4, pady=3)

        ttk.Label(f0, text="Пауза после клика, сек:")\
            .grid(row=0, column=2, sticky="w", padx=4, pady=3)
        ttk.Entry(f0, textvariable=self.cooldown_var, width=10)\
            .grid(row=0, column=3, sticky="w", padx=4, pady=3)

        ttk.Label(f0, text="При несовпадении цвета:")\
            .grid(row=1, column=0, sticky="w", padx=4, pady=3)
        ttk.Combobox(
            f0, textvariable=self.on_mismatch_var, state="readonly", width=34,
            values=list(MISMATCH_OPTIONS.keys()),
        ).grid(row=1, column=1, columnspan=3, sticky="w", padx=4, pady=3)

        # Общий выключатель всех звуков программы.
        ttk.Checkbutton(
            f0, text="Воспроизводить звуки программы", variable=self.sound_enabled_var,
            command=self._on_sound_toggle,
        ).grid(row=2, column=0, columnspan=4, sticky="w", padx=4, pady=3)

        self.play_sound_check = ttk.Checkbutton(
            f0, text="Проигрывать звук при совпадении (общий выключатель для шагов)",
            variable=self.play_sound_var,
        )
        self.play_sound_check.grid(row=3, column=0, columnspan=4, sticky="w", padx=4, pady=3)

        ttk.Checkbutton(
            f0, text="Возвращать курсор в исходную позицию после клика",
            variable=self.restore_cursor_var,
        ).grid(row=4, column=0, columnspan=4, sticky="w", padx=4, pady=3)

        ttk.Label(f0, text="Задержка клика при наборе текста, сек:")\
            .grid(row=5, column=0, columnspan=2, sticky="w", padx=4, pady=3)
        ttk.Entry(f0, textvariable=self.keyboard_idle_var, width=10)\
            .grid(row=5, column=2, sticky="w", padx=4, pady=3)
        ttk.Label(
            f0, style="Muted.TLabel",
            text="Клик откладывается, пока клавиатура активна "
                 "(0 — без задержки).",
        ).grid(row=6, column=0, columnspan=4, sticky="w", padx=4)

        ttk.Checkbutton(
            f0,
            text="Не кликать, пока фокус в поле ввода (веб-форма или поле Windows)",
            variable=self.block_in_input_var,
        ).grid(row=7, column=0, columnspan=4, sticky="w", padx=4, pady=3)
        ttk.Label(
            f0, style="Muted.TLabel",
            text="Клик откладывается, пока курсор стоит в поле ввода. "
                 "Определяется через UI Automation (пакет uiautomation); "
                 "без него — запасной способ для Windows-программ.",
        ).grid(row=8, column=0, columnspan=4, sticky="w", padx=4)
        self._on_sound_toggle()

        # --- Внешний вид и горячие клавиши ---
        f0b = ttk.LabelFrame(settings_tab, text="Внешний вид и управление", padding=8)
        f0b.pack(fill="x", pady=4)

        ttk.Label(f0b, text="Цветовая схема:")\
            .grid(row=0, column=0, sticky="w", padx=4, pady=3)
        self.theme_combo = ttk.Combobox(
            f0b, textvariable=self.theme_var, state="readonly", width=22,
            values=list(THEMES.keys()),
        )
        self.theme_combo.grid(row=0, column=1, sticky="w", padx=4, pady=3)
        self.theme_combo.bind("<<ComboboxSelected>>", self._on_theme_change)

        ttk.Label(f0b, text="Горячая клавиша старт/стоп:")\
            .grid(row=1, column=0, sticky="w", padx=4, pady=3)
        self.hotkey_entry = ttk.Entry(
            f0b, textvariable=self.hotkey_var, width=22, state="readonly",
        )
        self.hotkey_entry.grid(row=1, column=1, sticky="w", padx=4, pady=3)
        ttk.Button(f0b, text="Задать…", command=self._configure_hotkey)\
            .grid(row=1, column=2, sticky="w", padx=4, pady=3)
        ttk.Button(f0b, text="Очистить", command=self._clear_hotkey)\
            .grid(row=1, column=3, sticky="w", padx=4, pady=3)
        ttk.Label(
            f0b, style="Muted.TLabel",
            text="Работает, даже когда окно кликера не в фокусе.",
        ).grid(row=2, column=0, columnspan=4, sticky="w", padx=4)

        ttk.Checkbutton(
            f0b, text="Сворачивать в трей при закрытии окна (крестиком)",
            variable=self.minimize_to_tray_var,
            command=self._on_tray_setting_change,
        ).grid(row=3, column=0, columnspan=4, sticky="w", padx=4, pady=3)
        ttk.Label(
            f0b, style="Muted.TLabel",
            text="Полностью закрыть программу можно через значок в трее "
                 "(правый клик → «Выход»).",
        ).grid(row=4, column=0, columnspan=4, sticky="w", padx=4)

        # --- Браузер ---
        f0c = ttk.LabelFrame(settings_tab, text="Браузер", padding=8)
        f0c.pack(fill="x", pady=4)

        ttk.Label(f0c, text="Заголовок вкладки браузера по умолчанию:")\
            .grid(row=0, column=0, sticky="w", padx=4, pady=3)
        self.browser_tab_title_entry = ttk.Entry(
            f0c, textvariable=self.browser_tab_title_var, width=30,
        )
        self.browser_tab_title_entry.grid(row=0, column=1, sticky="w", padx=4, pady=3)
        self.browser_tab_title_entry.bind(
            "<FocusOut>", lambda e: self._save_settings(self._collect_config())
        )
        ttk.Label(
            f0c, style="Muted.TLabel",
            text="Используется для поиска нужного окна браузера по названию активной вкладки.",
        ).grid(row=1, column=0, columnspan=2, sticky="w", padx=4)

        # --- Вкладка «Журнал» ---
        f4 = ttk.LabelFrame(log_tab, text="Журнал", padding=6)
        f4.pack(fill="both", expand=True, pady=4)
        self.log_text = tk.Text(f4, height=10, width=72, state="disabled", wrap="word")
        self.log_text.pack(side="left", fill="both", expand=True)
        lsb = ttk.Scrollbar(f4, command=self.log_text.yview)
        lsb.pack(side="right", fill="y")
        self.log_text.config(yscrollcommand=lsb.set)

        # --- Управление (всегда видно под вкладками) ---
        ctrl = ttk.Frame(main)
        ctrl.pack(fill="x", pady=(8, 0))
        self.start_btn = ttk.Button(
            ctrl, text="▶ Старт", command=self.start, style="Accent.TButton",
        )
        self.start_btn.pack(side="left", padx=4)
        self.stop_btn = ttk.Button(
            ctrl, text="■ Стоп", command=self.stop, state="disabled",
            style="Danger.TButton",
        )
        self.stop_btn.pack(side="left", padx=4)
        ttk.Label(ctrl, text="Статус:").pack(side="left", padx=(20, 4))
        ttk.Label(ctrl, textvariable=self.status_var).pack(side="left")

    # --- Утилиты интерфейса -------------------------------------------------

    def _log(self, message):
        ts = time.strftime("%H:%M:%S")
        self.log_text.config(state="normal")
        self.log_text.insert("end", f"[{ts}] {message}\n")
        self.log_text.see("end")
        self.log_text.config(state="disabled")

    def _error(self, title, text, silent=False):
        """Показывает ошибку или (в «тихом» режиме) пишет её в журнал."""
        if silent:
            self._log(f"{title}: {text}")
        else:
            messagebox.showerror(title, text)

    def _poll_queue(self):
        try:
            while True:
                kind, msg = self.msg_queue.get_nowait()
                if kind == "log":
                    self._log(msg)
                elif kind == "status":
                    self.status_var.set(msg)
                elif kind == "hotkey":
                    self.toggle()
                elif kind == "tray_show":
                    self.show_window()
                elif kind == "tray_toggle":
                    self.toggle()
                elif kind == "tray_quit":
                    self.quit_app()
        except Exception:
            pass
        self.root.after(120, self._poll_queue)

    def _on_sound_toggle(self):
        """Включает/выключает общий звук программы и подчинённый чекбокс."""
        enabled = bool(self.sound_enabled_var.get())
        self.sound_player.set_enabled(enabled)
        state = "normal" if enabled else "disabled"
        try:
            self.play_sound_check.config(state=state)
        except Exception:
            pass

    def _on_play_sound_change(self, *_args):
        """Обновляет общий флаг звука шагов для рабочего потока.

        Флаг лежит в ``self.runtime`` и читается рабочим потоком на каждом
        проходе, поэтому переключение действует без перезапуска очереди.
        """
        self.runtime["play_sound"] = bool(self.play_sound_var.get())

    # --- Внешний вид и горячие клавиши -------------------------------------

    def _apply_theme(self):
        """Применяет выбранную цветовую схему ко всему приложению."""
        theme = apply_theme(self.root, self.theme_var.get())
        try:
            self.log_text.config(
                bg=theme["log_bg"], fg=theme["log_fg"],
                insertbackground=theme["log_fg"],
                selectbackground=theme["tree_sel_bg"],
                selectforeground=theme["tree_sel_fg"],
            )
        except Exception:
            pass
        # Выключенные шаги показываем приглушённым цветом.
        try:
            self.tree.tag_configure("disabled", foreground=theme["muted_fg"])
        except Exception:
            pass

    def _on_theme_change(self, _event=None):
        self._apply_theme()
        self._save_settings(self._collect_config())
        self._log(f"Применена цветовая схема «{self.theme_var.get()}».")

    def _apply_hotkey(self):
        """Передаёт текущее сочетание слушателю горячих клавиш."""
        keys = parse_hotkey(self.hotkey_var.get()) or []
        self.hotkey_listener.set_hotkey(keys)

    def _start_hotkey(self):
        self._apply_hotkey()
        self.hotkey_listener.start()

    def _configure_hotkey(self):
        """Открывает диалог записи сочетания клавиш."""
        # На время записи отключаем текущую горячую клавишу, чтобы она не
        # срабатывала прямо в процессе ввода.
        self.hotkey_listener.set_hotkey([])
        dlg = HotkeyCaptureDialog(self.root, self.hotkey_var.get())
        self.root.wait_window(dlg)
        if dlg.result is None:
            self._apply_hotkey()  # отмена — вернуть прежнее сочетание
            return
        self.hotkey_var.set(dlg.result)
        self._apply_hotkey()
        self._save_settings(self._collect_config())
        if dlg.result:
            self._log(f"Горячая клавиша установлена: {dlg.result}.")
        else:
            self._log("Горячая клавиша очищена.")

    def _clear_hotkey(self):
        self.hotkey_var.set("")
        self._apply_hotkey()
        self._save_settings(self._collect_config())
        self._log("Горячая клавиша очищена.")

    def toggle(self):
        """Переключает работу кликера (старт/стоп) — в т. ч. по горячей клавише."""
        if self.running:
            self.stop()
        else:
            self.start(silent=True)

    # --- Наборы шагов (пресеты) ---------------------------------------------

    def _refresh_preset_combo(self):
        """Обновляет список наборов в выпадающем списке и активный выбор."""
        names = [p["name"] for p in self.presets]
        self.preset_combo.configure(values=names)
        self.preset_var.set(self.active_preset if self.active_preset in names else "")

    def _sync_active_preset(self):
        """Записывает текущие шаги в активный набор (если он выбран)."""
        if self.active_preset:
            upsert_preset(self.presets, self.active_preset, self.steps)

    def _on_preset_selected(self, _event=None):
        name = self.preset_var.get()
        if name == self.active_preset:
            return
        self._switch_preset(name)

    def _switch_preset(self, name):
        """Переключается на выбранный набор, сохраняя правки текущего."""
        # Автосохранение, чтобы не потерять несохранённые изменения.
        self._sync_active_preset()
        preset = find_preset(self.presets, name) if name else None
        if preset is None:
            self.active_preset = ""
            self.preset_var.set("")
            return
        self.active_preset = preset["name"]
        self.steps = [normalize_step(s) for s in preset["steps"]]
        self.preset_var.set(self.active_preset)
        self._refresh_tree()
        self._save_settings(self._collect_config())
        self._log(f"Переключено на набор «{self.active_preset}» (шагов: {len(self.steps)}).")

    def save_preset(self):
        """Сохраняет текущие шаги в активный набор (или предлагает создать)."""
        if not self.active_preset:
            self.save_preset_as()
            return
        self._sync_active_preset()
        self._save_settings(self._collect_config())
        self._log(f"Набор «{self.active_preset}» сохранён (шагов: {len(self.steps)}).")

    def save_preset_as(self):
        """Сохраняет текущие шаги как новый именованный набор."""
        name = simpledialog.askstring(
            "Сохранить набор", "Название набора шагов:", parent=self.root,
        )
        if not name:
            return
        name = name.strip()
        if not name:
            return
        if name != self.active_preset and find_preset(self.presets, name) is not None:
            if not messagebox.askyesno("Набор", f"Набор «{name}» уже существует. Перезаписать?"):
                return
        upsert_preset(self.presets, name, self.steps)
        self.active_preset = name
        self._refresh_preset_combo()
        self._save_settings(self._collect_config())
        self._log(f"Набор «{name}» сохранён (шагов: {len(self.steps)}).")

    def rename_preset(self):
        """Переименовывает активный набор."""
        if not self.active_preset:
            messagebox.showinfo("Набор", "Нет активного набора для переименования.")
            return
        new_name = simpledialog.askstring(
            "Переименовать набор", "Новое название набора:",
            initialvalue=self.active_preset, parent=self.root,
        )
        if not new_name:
            return
        new_name = new_name.strip()
        if not new_name or new_name == self.active_preset:
            return
        if find_preset(self.presets, new_name) is not None:
            messagebox.showerror("Набор", f"Набор «{new_name}» уже существует.")
            return
        self._sync_active_preset()
        preset = find_preset(self.presets, self.active_preset)
        if preset is not None:
            preset["name"] = new_name
        self.active_preset = new_name
        self._refresh_preset_combo()
        self._save_settings(self._collect_config())
        self._log(f"Набор переименован в «{new_name}».")

    def delete_preset(self):
        """Удаляет активный набор (шаги в таблице при этом остаются)."""
        if not self.active_preset:
            messagebox.showinfo("Набор", "Нет активного набора для удаления.")
            return
        if not messagebox.askyesno("Набор", f"Удалить набор «{self.active_preset}»?"):
            return
        removed = self.active_preset
        delete_preset_data(self.presets, removed)
        self.active_preset = ""
        self._refresh_preset_combo()
        self._save_settings(self._collect_config())
        self._log(f"Набор «{removed}» удалён.")

    # --- Работа с очередью шагов -------------------------------------------

    def _refresh_tree(self, select_index=None):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for i, step in enumerate(self.steps):
            col = step["color"]
            enabled = bool(step.get("enabled", True))
            is_window = step.get("type") == STEP_TYPE_MOVE_WINDOW
            if is_window:
                action = (f"окно ({step['window_x']},{step['window_y']}) "
                          f"{step['window_width']}×{step['window_height']}")
            else:
                action = f"({step['x1']},{step['y1']})-({step['x2']},{step['y2']})"
            self.tree.insert("", "end", iid=str(i), values=(
                i + 1,
                "Окно" if is_window else "Клик",
                "☑" if enabled else "☐",
                f"({step['check_x']}, {step['check_y']})",
                f"{col[0]}, {col[1]}, {col[2]}",
                step["tolerance"],
                "☑" if step.get("play_sound", True) else "☐",
                action,
                step.get("name", ""),
            ), tags=() if enabled else ("disabled",))
        if select_index is not None and 0 <= select_index < len(self.steps):
            iid = str(select_index)
            self.tree.selection_set(iid)
            self.tree.focus(iid)
            self.tree.see(iid)

    def _selected_index(self):
        sel = self.tree.selection()
        if not sel:
            return None
        try:
            return int(sel[0])
        except ValueError:
            return None

    def _on_tree_click(self, event):
        """Клик по колонкам «Вкл» (#3) и «Звук» (#7) переключает настройку."""
        if self.tree.identify("region", event.x, event.y) != "cell":
            return
        col = self.tree.identify_column(event.x)
        if col not in ("#3", "#7"):
            return
        iid = self.tree.identify_row(event.y)
        if not iid:
            return
        try:
            idx = int(iid)
        except ValueError:
            return
        if col == "#3":
            self._toggle_step_enabled(idx)
        else:
            self._toggle_step_sound(idx)

    def _on_tree_double_click(self, event):
        """Двойной клик по строке открывает редактор (кроме колонок-переключателей)."""
        if self.tree.identify_column(event.x) in ("#3", "#7"):
            return
        self.edit_step()

    def _toggle_step_enabled(self, idx):
        """Включает/выключает шаг. Действует и во время работы очереди."""
        if not (0 <= idx < len(self.steps)):
            return
        step = self.steps[idx]
        step["enabled"] = not bool(step.get("enabled", True))
        enabled = step["enabled"]
        iid = str(idx)
        self.tree.set(iid, "enabled", "☑" if enabled else "☐")
        self.tree.item(iid, tags=() if enabled else ("disabled",))
        self._log(f"Шаг {idx + 1} {'включён' if enabled else 'выключен'}.")
        self._save_settings(self._collect_config())

    def _toggle_step_sound(self, idx):
        """Включает/выключает звук при совпадении для шага.

        Значение читается рабочим потоком на каждой итерации, поэтому
        переключение действует без перезапуска очереди.
        """
        if not (0 <= idx < len(self.steps)):
            return
        step = self.steps[idx]
        step["play_sound"] = not bool(step.get("play_sound", True))
        on = step["play_sound"]
        self.tree.set(str(idx), "sound", "☑" if on else "☐")
        self._log(f"Шаг {idx + 1}: звук при совпадении {'включён' if on else 'выключен'}.")
        self._save_settings(self._collect_config())

    def _default_tab_title(self):
        """Заголовок вкладки браузера по умолчанию (из общих настроек)."""
        return self.browser_tab_title_var.get().strip() or DEFAULT_BROWSER_TAB_TITLE

    def add_step(self):
        dlg = StepDialog(
            self.root, self.screen_picker, None, "Добавить шаг",
            default_tab_title=self._default_tab_title(),
        )
        self.root.wait_window(dlg)
        if dlg.result is not None:
            self.steps.append(normalize_step(dlg.result))
            self._refresh_tree(select_index=len(self.steps) - 1)
            self._log("Добавлен новый шаг.")

    def edit_step(self):
        idx = self._selected_index()
        if idx is None:
            messagebox.showinfo("Шаг", "Выберите шаг в списке.")
            return
        dlg = StepDialog(
            self.root, self.screen_picker, self.steps[idx], "Изменить шаг",
            default_tab_title=self._default_tab_title(),
        )
        self.root.wait_window(dlg)
        if dlg.result is not None:
            self.steps[idx] = normalize_step(dlg.result)
            self._refresh_tree(select_index=idx)
            self._log(f"Шаг {idx + 1} изменён.")

    def delete_step(self):
        idx = self._selected_index()
        if idx is None:
            messagebox.showinfo("Шаг", "Выберите шаг в списке.")
            return
        del self.steps[idx]
        new_sel = min(idx, len(self.steps) - 1)
        self._refresh_tree(select_index=new_sel if new_sel >= 0 else None)
        self._log(f"Шаг {idx + 1} удалён.")

    def move_step(self, delta):
        idx = self._selected_index()
        if idx is None:
            return
        new = idx + delta
        if not (0 <= new < len(self.steps)):
            return
        self.steps[idx], self.steps[new] = self.steps[new], self.steps[idx]
        self._refresh_tree(select_index=new)

    def test_now(self):
        idx = self._selected_index()
        if idx is None:
            if not self.steps:
                messagebox.showinfo("Шаг", "Список шагов пуст. Добавьте хотя бы один шаг.")
                return
            idx = 0
        step = self.steps[idx]
        try:
            r, g, b = grab_pixel(step["check_x"], step["check_y"])
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось прочитать пиксель:\n{e}")
            return
        match = color_match((r, g, b), step["color"], step["tolerance"])
        self._log(
            f"Шаг {idx + 1}: пиксель ({step['check_x']}, {step['check_y']}) = RGB({r}, {g}, {b}); "
            f"ожидается RGB{tuple(step['color'])} ±{step['tolerance']} -> "
            f"{'СОВПАДЕНИЕ' if match else 'нет совпадения'}"
        )

    # --- Настройки ----------------------------------------------------------

    def _load_settings(self):
        try:
            data = load_settings(SETTINGS_FILE)
        except Exception as e:
            self._log(f"Не удалось загрузить настройки: {e}")
            data = {"steps": []}

        self.interval_var.set(str(data.get("interval", 1.0)))
        self.cooldown_var.set(str(data.get("cooldown", 1.0)))
        self.sound_enabled_var.set(bool(data.get("sound_enabled", True)))
        self.play_sound_var.set(bool(data.get("play_sound", True)))
        self.restore_cursor_var.set(bool(data.get("restore_cursor", True)))
        self.keyboard_idle_var.set(str(data.get("keyboard_idle_delay", 1.5)))
        self.block_in_input_var.set(bool(data.get("block_in_input_field", True)))
        om = str(data.get("on_mismatch", "restart"))
        self.on_mismatch_var.set(MISMATCH_REVERSE.get(om, list(MISMATCH_OPTIONS.keys())[0]))

        # Внешний вид и горячая клавиша.
        theme_name = str(data.get("theme", DEFAULT_THEME))
        if theme_name not in THEMES:
            theme_name = DEFAULT_THEME
        self.theme_var.set(theme_name)
        self.hotkey_var.set(str(data.get("hotkey", "")))
        self.minimize_to_tray_var.set(bool(data.get("minimize_to_tray", True)))
        self.browser_tab_title_var.set(
            str(data.get("browser_tab_title", DEFAULT_BROWSER_TAB_TITLE))
        )

        self.steps = [normalize_step(s) for s in data.get("steps", [])]

        # Наборы шагов (пресеты) и активный набор.
        self.presets = normalize_presets(data.get("presets", []))
        active = str(data.get("active_preset", ""))
        self.active_preset = active if find_preset(self.presets, active) else ""
        self._refresh_preset_combo()

        self._on_sound_toggle()
        self._refresh_tree()

    def _save_settings(self, cfg):
        try:
            save_settings(cfg, SETTINGS_FILE)
        except Exception as e:
            self._log(f"Не удалось сохранить настройки: {e}")

    def _collect_config(self):
        """Собирает словарь настроек без валидации (для сохранения в файл)."""
        self._sync_active_preset()
        try:
            interval = float(self.interval_var.get().replace(",", "."))
        except ValueError:
            interval = 1.0
        try:
            cooldown = float(self.cooldown_var.get().replace(",", "."))
        except ValueError:
            cooldown = 1.0
        try:
            keyboard_idle_delay = float(
                self.keyboard_idle_var.get().replace(",", ".")
            )
        except ValueError:
            keyboard_idle_delay = 1.5
        return {
            "interval": interval,
            "cooldown": cooldown,
            "on_mismatch": MISMATCH_OPTIONS.get(self.on_mismatch_var.get(), "restart"),
            "sound_enabled": bool(self.sound_enabled_var.get()),
            "play_sound": bool(self.play_sound_var.get()),
            "restore_cursor": bool(self.restore_cursor_var.get()),
            "keyboard_idle_delay": keyboard_idle_delay,
            "block_in_input_field": bool(self.block_in_input_var.get()),
            "theme": self.theme_var.get(),
            "hotkey": self.hotkey_var.get(),
            "minimize_to_tray": bool(self.minimize_to_tray_var.get()),
            "browser_tab_title": self.browser_tab_title_var.get().strip(),
            "steps": [normalize_step(s) for s in self.steps],
            "presets": [normalize_preset(p) for p in self.presets],
            "active_preset": self.active_preset,
        }

    def _read_config(self, silent=False):
        if not self.steps:
            self._error("Ошибка", "Добавьте хотя бы один шаг в очередь.", silent)
            return None
        try:
            interval = float(self.interval_var.get().replace(",", "."))
            cooldown = float(self.cooldown_var.get().replace(",", "."))
        except ValueError:
            self._error(
                "Ошибка", "Проверьте поля «Интервал» и «Пауза»: должны быть числа.", silent,
            )
            return None
        if interval <= 0:
            self._error("Ошибка", "Интервал между проходами должен быть больше 0.", silent)
            return None
        if cooldown < 0:
            self._error("Ошибка", "Пауза после клика не может быть отрицательной.", silent)
            return None
        try:
            keyboard_delay = float(self.keyboard_idle_var.get().replace(",", "."))
        except ValueError:
            self._error(
                "Ошибка",
                "Проверьте поле «Задержка клика при наборе текста»: "
                "должно быть число.",
                silent,
            )
            return None
        if keyboard_delay < 0:
            self._error(
                "Ошибка",
                "Задержка клика при наборе текста не может быть отрицательной.",
                silent,
            )
            return None
        return self._collect_config()

    # --- Запуск/остановка ---------------------------------------------------

    def start(self, silent=False):
        if self.running:
            return
        if ImageGrab is None:
            self._error(
                "Ошибка",
                "Не установлена библиотека Pillow.\nВыполните: pip install Pillow",
                silent,
            )
            return
        cfg = self._read_config(silent)
        if cfg is None:
            return

        self._save_settings(cfg)
        # Рабочий поток работает с «живым» списком шагов, чтобы включение и
        # выключение шага чекбоксом в очереди действовало без перезапуска.
        cfg["steps"] = self.steps
        # «Живые» флаги звука, изменяемые без перезапуска.
        cfg["runtime"] = self.runtime
        self.running = True
        self.stop_event.clear()
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.status_var.set(f"Работает (шагов: {len(cfg['steps'])}, интервал {cfg['interval']} сек)")

        sound_note = "вкл" if cfg["sound_enabled"] else "выкл"
        self._log(
            f"Старт. Шагов в очереди: {len(cfg['steps'])}, интервал {cfg['interval']} сек, "
            f"пауза после клика {cfg['cooldown']} сек, при несовпадении: "
            f"{MISMATCH_REVERSE.get(cfg['on_mismatch'], cfg['on_mismatch'])}; "
            f"звуки программы: {sound_note}."
        )

        self.sound_player.set_enabled(cfg["sound_enabled"])
        # Значок в трее: при работе оставляем прежний вид (синий фон).
        if self.tray_icon is not None:
            self.tray_icon.set_running(True)
        worker = ClickerWorker(self.stop_event, self.msg_queue, sound_player=self.sound_player)
        self.worker_thread = threading.Thread(target=worker.run, args=(cfg,), daemon=True)
        self.worker_thread.start()

    def stop(self):
        if not self.running:
            return
        self.stop_event.set()
        self.running = False
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.status_var.set("Остановлено")
        # Значок в трее: в остановленном состоянии стрелка на красном фоне.
        if self.tray_icon is not None:
            self.tray_icon.set_running(False)
        self._log("Стоп.")

    # --- Трей ---------------------------------------------------------------

    def _create_tray(self):
        """Создаёт значок в системном трее (если доступна библиотека pystray)."""
        try:
            from .tray import TrayIcon, is_available
        except Exception as e:  # noqa: BLE001
            self._log(f"Значок в трее недоступен: {e}")
            return
        if not is_available():
            self._log(
                "Сворачивание в трей недоступно: не установлена библиотека pystray "
                "(pip install pystray). Крестик будет закрывать программу."
            )
            return
        try:
            self.tray_icon = TrayIcon(
                on_show=lambda: self.msg_queue.put(("tray_show", "")),
                on_toggle=lambda: self.msg_queue.put(("tray_toggle", "")),
                on_quit=lambda: self.msg_queue.put(("tray_quit", "")),
                tooltip="Автокликер по пикселю",
            )
            self.tray_icon.start()
            self._log("Значок приложения добавлен в системный трей.")
        except Exception as e:  # noqa: BLE001
            self.tray_icon = None
            self._log(f"Не удалось создать значок в трее: {e}")

    def _on_tray_setting_change(self):
        """Сохраняет выбор «сворачивать в трей» и поясняет поведение крестика."""
        self._save_settings(self._collect_config())
        if self.minimize_to_tray_var.get():
            if self.tray_icon is not None:
                self._log("Окно будет сворачиваться в трей при закрытии крестиком.")
            else:
                self._log(
                    "Сворачивание в трей недоступно: установите библиотеку pystray "
                    "(pip install pystray)."
                )
        else:
            self._log("Закрытие крестиком будет полностью завершать программу.")

    def hide_to_tray(self):
        """Прячет главное окно в трей, не завершая программу."""
        try:
            self.root.withdraw()
        except Exception:  # noqa: BLE001
            pass
        self._log("Окно свёрнуто в трей. Выход — правый клик по значку → «Выход».")

    def show_window(self):
        """Возвращает окно из трея на передний план."""
        try:
            self.root.deiconify()
            self.root.state("normal")
            self.root.lift()
            self.root.focus_force()
        except Exception:  # noqa: BLE001
            pass

    # --- Закрытие -----------------------------------------------------------

    def _on_close(self):
        """Крестик: свернуть в трей либо полностью закрыть программу."""
        if self.minimize_to_tray_var.get() and self.tray_icon is not None:
            self.hide_to_tray()
        else:
            self.quit_app()

    def quit_app(self):
        """Полностью завершает программу (в т. ч. из меню трея)."""
        try:
            self.hotkey_listener.stop()
        except Exception:  # noqa: BLE001
            pass
        self.stop_event.set()
        self.running = False
        try:
            # Сохраняем всё состояние (в т. ч. наборы) даже при пустой очереди.
            self._save_settings(self._collect_config())
        except Exception:  # noqa: BLE001
            pass
        if self.tray_icon is not None:
            try:
                self.tray_icon.stop()
            except Exception:  # noqa: BLE001
                pass
            self.tray_icon = None
        try:
            self.root.destroy()
        except Exception:  # noqa: BLE001
            pass
