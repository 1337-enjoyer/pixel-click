# -*- coding: utf-8 -*-
"""Цветовые схемы (темы) приложения и их применение к интерфейсу.

Модуль хранит несколько готовых палитр и умеет «раскрашивать» как ttk-виджеты
(через :class:`ttk.Style`), так и классические tk-виджеты (Text, Toplevel,
Listbox) — через базу опций Tk (``option_add``).

Чтобы произвольные цвета работали предсказуемо, принудительно включается
тема ttk ``clam``: она, в отличие от ``vista``/``xpnative``, уважает заданные
цвета фона, полей и заголовков.
"""

import tkinter as tk
from tkinter import ttk


# --- Палитры --------------------------------------------------------------
# Каждая тема — словарь цветов. Ключи одинаковы у всех тем.
THEMES = {
    "Светлая": {
        "window_bg": "#f3f4f6",
        "panel_bg": "#ffffff",
        "panel_border": "#d0d5dd",
        "text_fg": "#1f2937",
        "muted_fg": "#6b7280",
        "field_bg": "#ffffff",
        "field_fg": "#1f2937",
        "button_bg": "#eef1f5",
        "button_fg": "#1f2937",
        "accent": "#2563eb",
        "accent_hover": "#1d4ed8",
        "accent_fg": "#ffffff",
        "danger": "#dc2626",
        "danger_hover": "#b91c1c",
        "heading_bg": "#e5e7eb",
        "heading_fg": "#374151",
        "tree_bg": "#ffffff",
        "tree_fg": "#1f2937",
        "tree_sel_bg": "#2563eb",
        "tree_sel_fg": "#ffffff",
        "log_bg": "#ffffff",
        "log_fg": "#111827",
        "trough_bg": "#e5e7eb",
    },
    "Тёмная": {
        "window_bg": "#1e1f24",
        "panel_bg": "#2a2c33",
        "panel_border": "#3a3d45",
        "text_fg": "#e6e6e6",
        "muted_fg": "#9aa0aa",
        "field_bg": "#35373f",
        "field_fg": "#f0f0f0",
        "button_bg": "#3a3d45",
        "button_fg": "#e6e6e6",
        "accent": "#4f8cff",
        "accent_hover": "#3d78e0",
        "accent_fg": "#ffffff",
        "danger": "#e05353",
        "danger_hover": "#c53f3f",
        "heading_bg": "#33363d",
        "heading_fg": "#cfd3da",
        "tree_bg": "#2a2c33",
        "tree_fg": "#e6e6e6",
        "tree_sel_bg": "#4f8cff",
        "tree_sel_fg": "#ffffff",
        "log_bg": "#23242a",
        "log_fg": "#cfd3da",
        "trough_bg": "#23242a",
    },
    "Nord": {
        "window_bg": "#2e3440",
        "panel_bg": "#3b4252",
        "panel_border": "#4c566a",
        "text_fg": "#eceff4",
        "muted_fg": "#a3adc2",
        "field_bg": "#434c5e",
        "field_fg": "#eceff4",
        "button_bg": "#434c5e",
        "button_fg": "#eceff4",
        "accent": "#88c0d0",
        "accent_hover": "#8fbcbb",
        "accent_fg": "#2e3440",
        "danger": "#bf616a",
        "danger_hover": "#a54e57",
        "heading_bg": "#434c5e",
        "heading_fg": "#e5e9f0",
        "tree_bg": "#3b4252",
        "tree_fg": "#eceff4",
        "tree_sel_bg": "#88c0d0",
        "tree_sel_fg": "#2e3440",
        "log_bg": "#2e3440",
        "log_fg": "#d8dee9",
        "trough_bg": "#2e3440",
    },
    "Dracula": {
        "window_bg": "#21222c",
        "panel_bg": "#282a36",
        "panel_border": "#44475a",
        "text_fg": "#f8f8f2",
        "muted_fg": "#8b93b0",
        "field_bg": "#343746",
        "field_fg": "#f8f8f2",
        "button_bg": "#44475a",
        "button_fg": "#f8f8f2",
        "accent": "#bd93f9",
        "accent_hover": "#a679e0",
        "accent_fg": "#21222c",
        "danger": "#ff5555",
        "danger_hover": "#e04444",
        "heading_bg": "#44475a",
        "heading_fg": "#f8f8f2",
        "tree_bg": "#282a36",
        "tree_fg": "#f8f8f2",
        "tree_sel_bg": "#6272a4",
        "tree_sel_fg": "#f8f8f2",
        "log_bg": "#21222c",
        "log_fg": "#f8f8f2",
        "trough_bg": "#21222c",
    },
    "Изумруд": {
        "window_bg": "#0f1f1a",
        "panel_bg": "#143026",
        "panel_border": "#1f4a3a",
        "text_fg": "#d7f5e9",
        "muted_fg": "#7fae9b",
        "field_bg": "#1b3d30",
        "field_fg": "#e6fff5",
        "button_bg": "#1f4a3a",
        "button_fg": "#d7f5e9",
        "accent": "#2ee6a8",
        "accent_hover": "#21c98f",
        "accent_fg": "#062017",
        "danger": "#e66060",
        "danger_hover": "#c94a4a",
        "heading_bg": "#1b3d30",
        "heading_fg": "#a8e6cf",
        "tree_bg": "#143026",
        "tree_fg": "#d7f5e9",
        "tree_sel_bg": "#2ee6a8",
        "tree_sel_fg": "#062017",
        "log_bg": "#0f1f1a",
        "log_fg": "#bfe9d8",
        "trough_bg": "#0f1f1a",
    },
    "Розовое золото": {
        "window_bg": "#fdf6f3",
        "panel_bg": "#ffffff",
        "panel_border": "#f0d9d2",
        "text_fg": "#4a3b38",
        "muted_fg": "#9a8079",
        "field_bg": "#fffaf8",
        "field_fg": "#4a3b38",
        "button_bg": "#f7e7e2",
        "button_fg": "#6b4a42",
        "accent": "#e08e79",
        "accent_hover": "#cf7a64",
        "accent_fg": "#ffffff",
        "danger": "#c65d5d",
        "danger_hover": "#ad4a4a",
        "heading_bg": "#f7e7e2",
        "heading_fg": "#6b4a42",
        "tree_bg": "#ffffff",
        "tree_fg": "#4a3b38",
        "tree_sel_bg": "#e08e79",
        "tree_sel_fg": "#ffffff",
        "log_bg": "#fffaf8",
        "log_fg": "#4a3b38",
        "trough_bg": "#f0d9d2",
    },
}

# Имя темы по умолчанию.
DEFAULT_THEME = "Светлая"


def theme_names():
    """Список имён доступных цветовых схем (в порядке объявления)."""
    return list(THEMES.keys())


def apply_theme(root, name):
    """Применяет цветовую схему ``name`` к приложению.

    Возвращает словарь применённой палитры. Если ``name`` неизвестно,
    используется тема по умолчанию (:data:`DEFAULT_THEME`).
    """
    theme = THEMES.get(name) or THEMES[DEFAULT_THEME]
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    # Базовые значения для всех ttk-виджетов.
    style.configure(
        ".",
        background=theme["panel_bg"],
        foreground=theme["text_fg"],
        fieldbackground=theme["field_bg"],
        bordercolor=theme["panel_border"],
        troughcolor=theme["trough_bg"],
        focuscolor=theme["accent"],
    )

    style.configure("TFrame", background=theme["panel_bg"])
    style.configure("TLabel", background=theme["panel_bg"], foreground=theme["text_fg"])
    style.configure("Muted.TLabel", background=theme["panel_bg"], foreground=theme["muted_fg"])
    style.configure(
        "TLabelframe",
        background=theme["panel_bg"],
        bordercolor=theme["panel_border"],
        relief="solid",
        borderwidth=1,
    )
    style.configure("TLabelframe.Label", background=theme["panel_bg"], foreground=theme["accent"])
    style.configure("TSeparator", background=theme["panel_border"])

    # Обычные кнопки.
    style.configure(
        "TButton",
        background=theme["button_bg"],
        foreground=theme["button_fg"],
        bordercolor=theme["panel_border"],
        lightcolor=theme["button_bg"],
        darkcolor=theme["button_bg"],
        focuscolor=theme["accent"],
        relief="flat",
        padding=(8, 4),
    )
    style.map(
        "TButton",
        background=[("pressed", theme["accent"]), ("active", theme["accent_hover"])],
        foreground=[
            ("pressed", theme["accent_fg"]),
            ("active", theme["accent_fg"]),
            ("disabled", theme["muted_fg"]),
        ],
    )

    # Акцентная кнопка (Старт).
    style.configure(
        "Accent.TButton",
        background=theme["accent"],
        foreground=theme["accent_fg"],
        bordercolor=theme["accent"],
        lightcolor=theme["accent"],
        darkcolor=theme["accent"],
    )
    style.map(
        "Accent.TButton",
        background=[
            ("disabled", theme["button_bg"]),
            ("pressed", theme["accent_hover"]),
            ("active", theme["accent_hover"]),
        ],
        foreground=[("disabled", theme["muted_fg"])],
    )

    # Кнопка «опасного» действия (Стоп).
    style.configure(
        "Danger.TButton",
        background=theme["danger"],
        foreground="#ffffff",
        bordercolor=theme["danger"],
        lightcolor=theme["danger"],
        darkcolor=theme["danger"],
    )
    style.map(
        "Danger.TButton",
        background=[
            ("disabled", theme["button_bg"]),
            ("pressed", theme["danger_hover"]),
            ("active", theme["danger_hover"]),
        ],
        foreground=[("disabled", theme["muted_fg"])],
    )

    # Флажки.
    style.configure(
        "TCheckbutton",
        background=theme["panel_bg"],
        foreground=theme["text_fg"],
        focuscolor=theme["accent"],
    )
    style.map(
        "TCheckbutton",
        background=[("active", theme["panel_bg"])],
        foreground=[("disabled", theme["muted_fg"])],
        indicatorbackground=[("selected", theme["accent"]), ("pressed", theme["accent_hover"])],
        indicatorforeground=[("selected", theme["accent_fg"])],
    )

    # Поля ввода.
    style.configure(
        "TEntry",
        fieldbackground=theme["field_bg"],
        foreground=theme["field_fg"],
        insertcolor=theme["text_fg"],
        bordercolor=theme["panel_border"],
        lightcolor=theme["panel_border"],
        darkcolor=theme["panel_border"],
    )
    style.map(
        "TEntry",
        fieldbackground=[("disabled", theme["panel_bg"]), ("readonly", theme["field_bg"])],
        foreground=[("disabled", theme["muted_fg"]), ("readonly", theme["field_fg"])],
    )

    # Выпадающие списки.
    style.configure(
        "TCombobox",
        fieldbackground=theme["field_bg"],
        background=theme["button_bg"],
        foreground=theme["field_fg"],
        arrowcolor=theme["text_fg"],
        bordercolor=theme["panel_border"],
        lightcolor=theme["panel_border"],
        darkcolor=theme["panel_border"],
        selectbackground=theme["field_bg"],
        selectforeground=theme["field_fg"],
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", theme["field_bg"])],
        background=[("readonly", theme["button_bg"]), ("active", theme["accent_hover"])],
        foreground=[("readonly", theme["field_fg"])],
        selectbackground=[("readonly", theme["field_bg"])],
        selectforeground=[("readonly", theme["field_fg"])],
        arrowcolor=[("active", theme["accent_fg"])],
    )

    # Таблица шагов.
    style.configure(
        "Treeview",
        background=theme["tree_bg"],
        fieldbackground=theme["tree_bg"],
        foreground=theme["tree_fg"],
        bordercolor=theme["panel_border"],
        lightcolor=theme["tree_bg"],
        darkcolor=theme["tree_bg"],
        rowheight=24,
    )
    style.map(
        "Treeview",
        background=[("selected", theme["tree_sel_bg"])],
        foreground=[("selected", theme["tree_sel_fg"])],
    )
    style.configure(
        "Treeview.Heading",
        background=theme["heading_bg"],
        foreground=theme["heading_fg"],
        relief="flat",
        padding=(6, 4),
    )
    style.map(
        "Treeview.Heading",
        background=[("active", theme["accent_hover"])],
        foreground=[("active", theme["accent_fg"])],
    )

    # Вкладки.
    style.configure(
        "TNotebook",
        background=theme["window_bg"],
        bordercolor=theme["panel_border"],
        tabmargins=(2, 4, 2, 0),
    )
    style.configure(
        "TNotebook.Tab",
        background=theme["button_bg"],
        foreground=theme["button_fg"],
        bordercolor=theme["panel_border"],
        lightcolor=theme["button_bg"],
        darkcolor=theme["button_bg"],
        padding=(14, 6),
    )
    style.map(
        "TNotebook.Tab",
        background=[
            ("selected", theme["panel_bg"]),
            ("active", theme["accent_hover"]),
        ],
        foreground=[
            ("selected", theme["accent"]),
            ("active", theme["accent_fg"]),
        ],
        lightcolor=[("selected", theme["panel_bg"])],
        darkcolor=[("selected", theme["panel_bg"])],
    )

    # Полосы прокрутки.
    for orient in ("Vertical", "Horizontal"):
        style.configure(
            f"{orient}.TScrollbar",
            background=theme["button_bg"],
            troughcolor=theme["trough_bg"],
            bordercolor=theme["panel_border"],
            arrowcolor=theme["text_fg"],
            lightcolor=theme["button_bg"],
            darkcolor=theme["button_bg"],
        )
        style.map(f"{orient}.TScrollbar", background=[("active", theme["accent_hover"])])

    # Классические tk-виджеты (Text, Toplevel, Listbox) — через базу опций.
    root.configure(bg=theme["window_bg"])
    root.option_add("*Background", theme["panel_bg"])
    root.option_add("*Foreground", theme["text_fg"])
    root.option_add("*selectBackground", theme["tree_sel_bg"])
    root.option_add("*selectForeground", theme["tree_sel_fg"])
    root.option_add("*TCombobox*Listbox.background", theme["field_bg"])
    root.option_add("*TCombobox*Listbox.foreground", theme["field_fg"])
    root.option_add("*TCombobox*Listbox.selectBackground", theme["accent"])
    root.option_add("*TCombobox*Listbox.selectForeground", theme["accent_fg"])
    return theme
