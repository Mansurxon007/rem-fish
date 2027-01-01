# -*- coding: utf-8 -*-
"""Rem Fish UI theme tokens: dark ocean and light (white) modes."""

import json
import os
import tkinter as tk
from tkinter import ttk


THEMES = {
    'dark': {
        'bg_primary': '#161616',
        'bg_secondary': '#202020',
        'bg_tertiary': '#2a2a2a',
        'accent_blue': '#2196F3',
        'takeaway': '#1565C0',
        'accent_purple': '#AB47BC',
        'success': '#4CAF50',
        'warning': '#FF9800',
        'danger': '#E53935',
        'text_primary': '#FFFFFF',
        'text_secondary': '#B0BEC5',
        'card_bg': '#202020',
        'hover': '#2a2a2a',
        'border': '#303030',
        'on_accent': '#FFFFFF',
        'input_bg': '#2a2a2a',
        'sidebar': '#1e1e1e',
        'topbar': '#1c1c1c',
        'price': '#FFB300',
        'muted': '#757575',
        'keypad_key': '#3a3a3a',
        'keypad_key_press': '#4f4f4f',
    },
    'light': {
        'bg_primary': '#EEF2F8',
        'bg_secondary': '#FFFFFF',
        'bg_tertiary': '#DDE4EF',
        'accent_blue': '#EA580C',
        'takeaway': '#1565C0',
        'accent_purple': '#7C3AED',
        'success': '#059669',
        'warning': '#D97706',
        'danger': '#E11D48',
        'text_primary': '#0D1528',
        'text_secondary': '#4B6280',
        'card_bg': '#FFFFFF',
        'hover': '#DDE4EF',
        'border': '#C5D0E0',
        'on_accent': '#FFFFFF',
        'input_bg': '#F4F7FC',
        'sidebar': '#FFFFFF',
        'topbar': '#FFFFFF',
        'price': '#B45309',
        'muted': '#8899B4',
        'keypad_key': '#FFFFFF',
        'keypad_key_press': '#DDE4EF',
    },
}

_COLOR_KEYS = (
    'bg', 'fg', 'highlightbackground', 'highlightcolor', 'activebackground',
    'activeforeground', 'insertbackground', 'selectbackground', 'selectforeground',
    'troughcolor', 'disabledforeground'
)

# Mahsulot kategoriyalari sarlavhasi (asosiy POS va ofitsiant ilovasida bir xil)
MAIN_CATEGORIES = {
    'baliq', 'fish', 'taom', 'asosiy', 'main', 'ovqat', "go'sht", 'meat',
    'ichimlik', 'drink', 'saladlar', 'salad', 'shirinliklar', 'desert'
}
HEADER_MAIN_BG = '#1d3a35'
HEADER_MAIN_FG = '#6ee7b7'
HEADER_OTHER_BG = '#3a1d1d'
HEADER_OTHER_FG = '#f87171'


def theme_palette(mode):
    return dict(THEMES['light' if mode == 'light' else 'dark'])


def ui_font(size=11, weight='normal'):
    for family in ('Ubuntu', 'Segoe UI', 'DejaVu Sans', 'Helvetica', 'Arial'):
        try:
            import tkinter as _tk
            _tk.font.Font(family=family)
            break
        except Exception:
            continue
    if weight in ('bold', 'bold italic'):
        return (family, size, weight)
    return (family, size)


def load_ui_config(path):
    try:
        with open(path, 'r', encoding='utf-8') as handle:
            data = json.load(handle)
            if isinstance(data, dict):
                return data
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def save_ui_config(path, data):
    try:
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        with open(path, 'w', encoding='utf-8') as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
    except OSError as exc:
        print(f"[theme] config yozilmadi: {exc}")


def build_color_map(old_colors, new_colors):
    mapping = {}
    for key, old_value in old_colors.items():
        new_value = new_colors.get(key)
        if old_value and new_value and str(old_value).lower() != str(new_value).lower():
            mapping[str(old_value).lower()] = new_value
    return mapping


def apply_palette_to_widget(widget, color_map):
    if not color_map:
        return
    for option in _COLOR_KEYS:
        try:
            current = str(widget.cget(option)).lower()
        except tk.TclError:
            continue
        if current in color_map:
            try:
                widget.configure({option: color_map[current]})
            except tk.TclError:
                pass
    for child in widget.winfo_children():
        apply_palette_to_widget(child, color_map)


def configure_ttk(colors):
    style = ttk.Style()
    try:
        style.theme_use('clam')
    except tk.TclError:
        pass
    style.configure(
        'Treeview',
        background=colors['bg_secondary'],
        fieldbackground=colors['bg_secondary'],
        foreground=colors['text_primary'],
        rowheight=44,
        borderwidth=0,
        font=ui_font(10),
    )
    style.configure(
        'Treeview.Heading',
        background=colors['bg_tertiary'],
        foreground=colors['text_primary'],
        relief='flat',
        font=ui_font(10, 'bold'),
        padding=(10, 10),
    )
    style.map(
        'Treeview',
        background=[('selected', colors['accent_blue'])],
        foreground=[('selected', colors['on_accent'])],
    )
    style.configure(
        'TNotebook',
        background=colors['bg_primary'],
        borderwidth=0,
        tabmargins=0,
    )
    style.configure(
        'TNotebook.Tab',
        background=colors['bg_tertiary'],
        foreground=colors['text_secondary'],
        font=ui_font(10, 'bold'),
        padding=(16, 10),
        borderwidth=0,
    )
    style.map(
        'TNotebook.Tab',
        background=[('selected', colors['accent_blue'])],
        foreground=[('selected', colors['on_accent'])],
    )
    style.configure(
        'TCombobox',
        fieldbackground=colors['input_bg'],
        background=colors['bg_tertiary'],
        foreground=colors['text_primary'],
        arrowcolor=colors['text_primary'],
    )
    style.map(
        'TCombobox',
        fieldbackground=[('readonly', colors['input_bg'])],
        foreground=[('readonly', colors['text_primary'])],
    )
    style.configure(
        'Horizontal.TProgressbar',
        troughcolor=colors['bg_tertiary'],
        background=colors['accent_blue'],
        borderwidth=0,
        lightcolor=colors['accent_blue'],
        darkcolor=colors['accent_blue'],
    )
    style.configure('Vertical.TScrollbar', troughcolor=colors['bg_tertiary'], background=colors['border'], arrowsize=24, width=26)
    style.configure('Horizontal.TScrollbar', troughcolor=colors['bg_tertiary'], background=colors['border'], arrowsize=24, width=26)
    return style


def _rounded_rect(canvas, x1, y1, x2, y2, radius, **kwargs):
    r = max(1, min(radius, (x2 - x1) / 2, (y2 - y1) / 2))
    points = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


class NumericKeypad(tk.Frame):
    """POS raqamli klaviatura: 7-8-9 / 4-5-6 / 1-2-3 / 0 , o'chirish.

    time_key=True bo'lsa pastiga ':' tugmasi qo'shiladi va soat maydoni
    (time_mode) uchun raqamlar HH:MM ko'rinishida teriladi.
    """

    KEYS = (
        (('7', '7'), ('8', '8'), ('9', '9')),
        (('4', '4'), ('5', '5'), ('6', '6')),
        (('1', '1'), ('2', '2'), ('3', '3')),
        (('0', '0'), (',', ','), ('del', '⌫')),
    )

    def __init__(self, parent, colors, variable=None, allow_decimal=True, key_size=72, gap=6,
                 time_key=False):
        super().__init__(parent, bg=colors['bg_primary'])
        self.colors = colors
        self._variable = variable
        self._allow_decimal = allow_decimal
        self._time_mode = False
        self._fresh = True
        self._key_size = key_size
        self._gap = gap
        self._key_bg = colors.get('keypad_key', '#3a3a3a')
        self._key_press = colors.get('keypad_key_press', '#4f4f4f')
        self._fg = colors['text_primary']
        self._panel = colors['bg_primary']
        for row, keys in enumerate(self.KEYS):
            for col, (value, label) in enumerate(keys):
                self._make_key(row, col, value, label)
        if time_key:
            self._make_key(len(self.KEYS), 0, ':', ':', columnspan=3)

    def set_target(self, variable, allow_decimal=True, time_mode=False):
        self._variable = variable
        self._allow_decimal = allow_decimal
        self._time_mode = time_mode
        self._fresh = True

    def mark_fresh(self):
        self._fresh = True

    def bind_entry(self, entry, variable, allow_decimal=True, time_mode=False):
        def on_focus(_event=None):
            self.set_target(variable, allow_decimal=allow_decimal, time_mode=time_mode)

        entry.bind('<FocusIn>', on_focus)
        if self._variable is None:
            self.set_target(variable, allow_decimal=allow_decimal, time_mode=time_mode)

    def _make_key(self, row, col, value, label, columnspan=1):
        pad = max(2, self._gap // 2)
        btn = tk.Button(
            self, text=label, font=ui_font(18, 'bold'),
            bg=self._key_bg, fg=self._fg,
            activebackground=self.colors.get('accent_blue', '#2196F3'),
            activeforeground=self.colors.get('on_accent', '#FFFFFF'),
            bd=0, relief='flat', cursor='hand2', width=4, height=1 if columnspan > 1 else 2
        )
        btn.grid(
            row=row, column=col, columnspan=columnspan,
            padx=pad, pady=pad, sticky='nsew'
        )
        btn.config(command=lambda: self._press(value))

    @staticmethod
    def _format_time(digits):
        """'2314' -> '23:14', '231' -> '23:1', '23' -> '23'."""
        if len(digits) <= 2:
            return digits
        return f'{digits[:2]}:{digits[2:]}'

    def _press_time(self, key):
        """Soat maydoni: raqamlar HH:MM ko'rinishida avtomatik teriladi."""
        digits = ''.join(ch for ch in str(self._variable.get() or '') if ch.isdigit())[:4]
        if key.isdigit():
            if self._fresh:
                digits = ''
            if len(digits) >= 4:
                return
            digits += key
        elif key == 'del':
            digits = digits[:-1]
        elif key == ':':
            if not digits:
                return
            if len(digits) == 1:
                digits = '0' + digits
        else:
            return
        self._fresh = False
        self._variable.set(self._format_time(digits))

    def _press(self, key):
        if self._variable is None:
            return
        if self._time_mode:
            self._press_time(key)
            return
        if key == ':':
            return
        current = str(self._variable.get() or '')
        if key == 'del':
            if self._fresh:
                self._variable.set('')
                self._fresh = False
                return
            self._variable.set(current[:-1])
            return
        if key == ',':
            if not self._allow_decimal:
                return
            text = current.replace('.', ',')
            if ',' in text:
                return
            if self._fresh or not text:
                self._variable.set('0,')
            else:
                self._variable.set(text + ',')
            self._fresh = False
            return
        if len(current) >= 12 and not self._fresh:
            return
        if self._fresh or current in ('0', ''):
            self._variable.set(key)
        else:
            self._variable.set(current + key)
        self._fresh = False
