# -*- coding: utf-8 -*-
"""Rem Fish ofitsiant ilovasi — Ethernet orqali asosiy POSdan avtomatik ma'lumot oladi."""

import os
import sys
import base64
import traceback
import uuid
from datetime import datetime, timedelta
import tkinter as tk
from tkinter import ttk, messagebox

from PIL import Image, ImageTk

try:
    import win32print
except ImportError:
    win32print = None

from ethernet_sync import EthernetClient
from theme import (
    HEADER_MAIN_BG, HEADER_MAIN_FG, HEADER_OTHER_BG, HEADER_OTHER_FG, MAIN_CATEGORIES,
    NumericKeypad, apply_palette_to_widget, build_color_map, configure_ttk,
    load_ui_config, save_ui_config, theme_palette, ui_font
)
from printer_utils import list_windows_printers, print_raw_text
from receipts import (
    PHONE_NAME, TAKEAWAY_NAME,
    build_customer_receipt, build_kitchen_receipt, build_phone_kitchen_receipt,
    build_takeaway_customer_ticket, ensure_takeaway_room, is_dine_in_room,
    is_phone_order, is_takeaway,
)

SCROLLBAR_WIDTH = 26
# Bitta mahsulot kartochkasi egallaydigan joy (148px kartochka + chetlari)
CARD_SLOT_WIDTH = 158
# Savat paneli kengligi (asosiy POS dagi kabi)
CART_PANEL_WIDTH = 380


def get_writable_data_dir():
    if os.name == 'nt':
        base = os.environ.get('APPDATA') or os.environ.get('LOCALAPPDATA') or os.path.expanduser('~')
        preferred = os.path.join(base, 'RemFish')
    else:
        preferred = os.path.join(os.path.expanduser('~'), '.RemFish')
    try:
        os.makedirs(preferred, exist_ok=True)
        return preferred
    except OSError:
        fallback = os.path.join(os.path.expanduser('~'), 'RemFish')
        os.makedirs(fallback, exist_ok=True)
        return fallback


class WaiterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Rem Fish — Ofitsiant")
        # Kichik monobloklarda oyna ekrandan chiqib ketmasligi uchun
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        win_w = max(820, min(1180, screen_w - 60))
        win_h = max(560, min(740, screen_h - 90))
        self.root.geometry(f"{win_w}x{win_h}")
        self.root.minsize(min(820, win_w), min(560, win_h))
        self.app_dir = get_writable_data_dir()
        self.config_file = os.path.join(self.app_dir, 'waiter_ui.json')
        cfg = load_ui_config(self.config_file)
        self.theme_mode = 'light' if cfg.get('theme_mode') == 'light' else 'dark'
        self.printer_name = cfg.get('printer_name', '')
        self.colors = theme_palette(self.theme_mode)
        self.root.configure(bg=self.colors['bg_primary'])
        configure_ttk(self.colors)
        base_path = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
        icon_path = os.path.join(base_path, 'my_icon.ico')
        if os.path.exists(icon_path):
            try:
                self.root.iconbitmap(icon_path)
            except tk.TclError:
                pass
        self.data = {}
        self.products = {}
        self.product_images = {}
        self._photo_cache = {}
        self.cart = []
        self._phone_numbers = {}
        self.username = ''
        self.password = ''
        self.status_var = tk.StringVar(value="Asosiy POS qidirilmoqda...")
        self.ready = False
        self._bar_mode = 'rooms'
        self._counter_kind = None
        self.client = EthernetClient(
            on_data_fn=self._network_data,
            on_connect_fn=self._on_connected,
            on_disconnect_fn=self._on_disconnected
        )
        self.show_login()
        self.client.start()
        self.root.after(2000, self._keep_requesting_data)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def C(self, key):
        return self.colors[key]

    def save_theme(self):
        self._save_ui()

    def _save_ui(self):
        save_ui_config(self.config_file, {
            'theme_mode': self.theme_mode,
            'printer_name': getattr(self, 'printer_name', ''),
        })

    def toggle_theme(self):
        old = dict(self.colors)
        self.theme_mode = 'light' if self.theme_mode != 'light' else 'dark'
        self.colors = theme_palette(self.theme_mode)
        self.root.configure(bg=self.colors['bg_primary'])
        configure_ttk(self.colors)
        apply_palette_to_widget(self.root, build_color_map(old, self.colors))
        if hasattr(self, 'theme_button') and self.theme_button.winfo_exists():
            self.theme_button.config(text=self._theme_label())
        self._update_room_card_colors()
        self.save_theme()

    def _theme_label(self):
        return "Oq rejim" if self.theme_mode != 'light' else "Tungi rejim"

    def clear_root(self):
        for child in self.root.winfo_children():
            child.destroy()

    def _card(self, parent, **pack):
        frame = tk.Frame(
            parent, bg=self.C('bg_secondary'),
            highlightbackground=self.C('border'), highlightthickness=1
        )
        if pack:
            frame.pack(**pack)
        return frame

    def _scroll_area(self, parent, bg=None):
        bg = bg or self.C('bg_secondary')
        wrap = tk.Frame(parent, bg=bg)
        canvas = tk.Canvas(wrap, bg=bg, highlightthickness=0, bd=0)
        vbar = tk.Scrollbar(wrap, orient='vertical', command=canvas.yview, width=SCROLLBAR_WIDTH)
        inner = tk.Frame(canvas, bg=bg)
        window_id = canvas.create_window((0, 0), window=inner, anchor='nw')

        def _inner_cfg(_event=None):
            bbox = canvas.bbox('all')
            canvas.configure(scrollregion=bbox if bbox else (0, 0, 0, 0))

        def _canvas_cfg(event):
            canvas.itemconfigure(window_id, width=max(int(event.width), 1))

        inner.bind('<Configure>', _inner_cfg)
        canvas.bind('<Configure>', _canvas_cfg)
        canvas.configure(yscrollcommand=vbar.set)
        canvas.pack(side='left', fill='both', expand=True)
        vbar.pack(side='right', fill='y')
        wrap._scroll_canvas = canvas
        wrap._scroll_inner = inner
        self._ensure_global_wheel()
        return wrap, inner, canvas

    def _safe_bind_all(self, sequence, handler):
        """Tk versiyasi qo'llamaydigan hodisalar ilovani to'xtatib qo'ymasin."""
        try:
            self.root.bind_all(sequence, handler, add='+')
        except tk.TclError:
            pass

    def _ensure_global_wheel(self):
        if getattr(self, '_wheel_bound', False):
            return
        self._wheel_bound = True
        self._touch_start = {}
        self._safe_bind_all('<MouseWheel>', self._on_mousewheel)
        self._safe_bind_all('<Button-4>', self._on_mousewheel)
        self._safe_bind_all('<Button-5>', self._on_mousewheel)
        # Touch/trackpad ikki barmoq scroll (faqat Tk 8.7+ da mavjud)
        self._safe_bind_all('<TouchpadScroll>', self._on_mousewheel)
        self._safe_bind_all('<ButtonPress-1>', self._on_touch_press)
        self._safe_bind_all('<B1-Motion>', self._on_touch_drag)

    def _on_mousewheel(self, event):
        widget = getattr(event, 'widget', None)
        if isinstance(widget, str):
            try:
                widget = self.root.nametowidget(widget)
            except Exception:
                return
        step = -1 if event.num == 4 or getattr(event, 'delta', 0) > 0 else 1
        self._scroll_widget_at(widget, step, shift=bool(getattr(event, 'state', 0) & 0x0001))

    def _on_touch_press(self, event):
        widget = event.widget
        try:
            if str(widget.winfo_class()) in (
                'Button', 'Entry', 'TCombobox', 'TButton', 'TEntry'
            ):
                self._touch_start = {}
                return
        except tk.TclError:
            pass
        self._touch_start = {'x': event.x_root, 'y': event.y_root, 'widget': widget}

    def _on_touch_drag(self, event):
        start = getattr(self, '_touch_start', {})
        if not start:
            return
        dx = start.get('x', event.x_root) - event.x_root
        dy = start.get('y', event.y_root) - event.y_root
        self._touch_start['x'] = event.x_root
        self._touch_start['y'] = event.y_root
        if abs(dy) > abs(dx):
            step = 1 if dy > 2 else (-1 if dy < -2 else 0)
        else:
            step = 1 if dx > 2 else (-1 if dx < -2 else 0)
        if step:
            self._scroll_widget_at(event.widget, step, shift=(abs(dx) > abs(dy)))

    def _scroll_widget_at(self, widget, step, shift=False):
        current = widget
        while current is not None:
            try:
                cls = current.winfo_class()
            except tk.TclError:
                break
            if cls in ('Treeview', 'Listbox', 'Text'):
                try:
                    if shift:
                        current.xview_scroll(step, 'units')
                    else:
                        current.yview_scroll(step, 'units')
                    return 'break'
                except tk.TclError:
                    return
            canvas = getattr(current, '_scroll_canvas', None)
            inner = getattr(current, '_scroll_inner', None)
            if canvas is not None and inner is not None:
                can_y = inner.winfo_reqheight() > canvas.winfo_height() + 2
                can_x = inner.winfo_reqwidth() > canvas.winfo_width() + 2
                if not can_y and not can_x:
                    current = getattr(current, 'master', None)
                    continue
                if shift or (can_x and not can_y):
                    canvas.xview_scroll(step, 'units')
                else:
                    canvas.yview_scroll(step, 'units')
                return 'break'
            current = getattr(current, 'master', None)

    def _tree_host(self, parent, **pack):
        try:
            bg = parent.cget('bg')
        except tk.TclError:
            bg = self.C('bg_secondary')
        box = tk.Frame(parent, bg=bg)
        box.pack(fill='both', expand=True, **pack)
        return box

    def _attach_tree_scroll(self, tree):
        box = tree.master
        vsb = tk.Scrollbar(box, orient='vertical', command=tree.yview, width=SCROLLBAR_WIDTH)
        hsb = tk.Scrollbar(box, orient='horizontal', command=tree.xview, width=SCROLLBAR_WIDTH)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tree.grid(row=0, column=0, sticky='nsew')
        vsb.grid(row=0, column=1, sticky='ns')
        hsb.grid(row=1, column=0, sticky='ew')
        box.grid_rowconfigure(0, weight=1)
        box.grid_columnconfigure(0, weight=1)
        return box

    def _rebuild_room_cards(self):
        if not hasattr(self, 'rooms_frame') or not self.rooms_frame.winfo_exists():
            return
        for child in self.rooms_frame.winfo_children():
            child.destroy()
        pinned = getattr(self, 'rooms_pinned_frame', None)
        if pinned is not None:
            try:
                if pinned.winfo_exists():
                    for child in pinned.winfo_children():
                        child.destroy()
            except tk.TclError:
                pass
        self.room_cards = {}
        self.category_cards = {}
        rooms = ensure_takeaway_room(
            [str(name).strip() for name in (self.data.get('rooms') or []) if str(name).strip()]
        )
        if not rooms:
            return
        takeaways = [name for name in rooms if is_takeaway(name) and not is_phone_order(name)]
        phones = [name for name in rooms if is_phone_order(name)]
        dine_in = [name for name in rooms if is_dine_in_room(name)]
        if pinned is not None:
            self._make_waiter_category_card(pinned, TAKEAWAY_NAME, 'takeaway')
            self._make_waiter_category_card(pinned, PHONE_NAME, 'phone')
        mode = getattr(self, '_bar_mode', 'rooms')
        if mode == 'counters':
            row1 = tk.Frame(self.rooms_frame, bg=self.C('bg_primary'))
            row2 = tk.Frame(self.rooms_frame, bg=self.C('bg_primary'))
            row1.pack(side='top', fill='x', anchor='w')
            row2.pack(side='top', fill='x', anchor='w')
            for name in takeaways:
                self._make_waiter_room_card(row1, name)
            for name in phones:
                self._make_waiter_room_card(row2, name)
            if hasattr(self, 'rooms_holder') and self.rooms_holder.winfo_exists():
                self.rooms_holder.configure(height=168)
            if self.room_var.get() not in takeaways + phones:
                first = (takeaways + phones)[0] if (takeaways or phones) else ''
                if first:
                    self.room_var.set(first)
        else:
            if dine_in:
                if self.room_var.get() not in dine_in:
                    self.room_var.set(dine_in[0])
                for name in dine_in:
                    self._make_waiter_room_card(self.rooms_frame, name)
            if hasattr(self, 'rooms_holder') and self.rooms_holder.winfo_exists():
                self.rooms_holder.configure(height=98)
        self._update_room_card_colors()
        if hasattr(self, 'selected_room_label') and self.selected_room_label.winfo_exists():
            self.selected_room_label.config(text=self.room_var.get() or "Xona tanlang")
        sync = getattr(self, '_sync_rooms_scroll', None)
        if callable(sync):
            self.root.after_idle(sync)

    def _make_waiter_category_card(self, parent, name, kind):
        selected = (
            getattr(self, '_bar_mode', 'rooms') == 'counters'
            and getattr(self, '_counter_kind', None) == kind
        )
        bg = self._room_chip_color(name)
        card = tk.Frame(
            parent, bg=bg, cursor='hand2',
            padx=10, pady=5, highlightbackground=self.C('on_accent') if selected else bg,
            highlightthickness=3 if selected else 1
        )
        card.pack(side='top', fill='x', padx=4, pady=3)
        lbl = tk.Label(
            card, text=name, font=ui_font(11, 'bold'),
            bg=bg, fg=self.C('on_accent')
        )
        lbl.pack(expand=True)
        for widget in (card, lbl):
            widget.bind('<Button-1>', lambda _e, k=kind: self._open_counter_bar(k))
        self.category_cards[kind] = (card, lbl)

    def _make_waiter_room_card(self, parent, name):
        bg = self._room_chip_color(name)
        card = tk.Frame(
            parent, bg=bg, cursor='hand2',
            padx=12, pady=6, highlightbackground=bg, highlightthickness=1
        )
        card.pack(side='left', fill='both', expand=True, padx=4, pady=6)
        lbl = tk.Label(
            card, text=name, font=ui_font(12, 'bold'),
            bg=bg, fg=self.C('on_accent')
        )
        lbl.pack(expand=True)
        card.bind('<Button-1>', lambda _e, n=name: self._select_room(n))
        lbl.bind('<Button-1>', lambda _e, n=name: self._select_room(n))
        self.room_cards[name] = (card, lbl)

    def _open_counter_bar(self, kind):
        current = getattr(self, '_bar_mode', 'rooms')
        rooms = ensure_takeaway_room(
            [str(name).strip() for name in (self.data.get('rooms') or []) if str(name).strip()]
        )
        if current == 'counters' and getattr(self, '_counter_kind', None) == kind:
            self._bar_mode = 'rooms'
            self._counter_kind = None
            dine_in = [name for name in rooms if is_dine_in_room(name)]
            target = dine_in[0] if dine_in else None
        else:
            self._bar_mode = 'counters'
            self._counter_kind = kind
            wanted = []
            for name in rooms:
                if kind == 'phone' and is_phone_order(name):
                    wanted.append(name)
                elif kind == 'takeaway' and is_takeaway(name) and not is_phone_order(name):
                    wanted.append(name)
            target = None
            for name in wanted:
                if not self._room_occupied(name):
                    target = name
                    break
            if target is None and wanted:
                target = wanted[0]

        def apply():
            self._rebuild_room_cards()
            if target:
                self._select_room(target)

        self.root.after_idle(apply)

    def _select_room(self, name):
        self.room_var.set(name)
        if is_dine_in_room(name):
            if getattr(self, '_bar_mode', 'rooms') != 'rooms':
                self._bar_mode = 'rooms'
                self._counter_kind = None
                self.root.after_idle(self._rebuild_room_cards)
        else:
            new_kind = 'phone' if is_phone_order(name) else 'takeaway'
            if (
                getattr(self, '_bar_mode', 'rooms') != 'counters'
                or getattr(self, '_counter_kind', None) != new_kind
            ):
                self._bar_mode = 'counters'
                self._counter_kind = new_kind
                self.root.after_idle(self._rebuild_room_cards)
        if hasattr(self, 'selected_room_label') and self.selected_room_label.winfo_exists():
            self.selected_room_label.config(text=name)
        self._update_room_card_colors()
        self._load_room_order(name)

    def _load_room_order(self, room_name):
        """POS dagi ochiq buyurtmani ushbu xona uchun cartga yuklaydi."""
        order = (self.data.get('open_orders') or {}).get(room_name, {})
        existing_items = order.get('items', [])
        if not existing_items:
            # Agar bu xonada buyurtma yo'q bo'lsa cartni o'zgartirishga majbur emasmiz
            # lekin agar cart boshqa xonadagi edi, tozalaymiz
            self.cart.clear()
            self.refresh_cart(sync=False)
            return
        # POS buyurtmasini cartga yuklaymiz (mavjud cartni tozalab)
        self.cart.clear()
        for item in existing_items:
            sku = str(item.get('sku', ''))
            name = item.get('name', sku)
            price = float(item.get('price', 0) or 0)
            qty = float(item.get('qty', 1) or 1)
            unit = item.get('unit', 'dona')
            total = qty * price
            self.cart.append({
                'sku': sku, 'name': name, 'price': price,
                'qty': qty, 'total': total, 'unit': unit,
                'line_id': item.get('line_id') or self._new_line_id(),
                'weighed': bool(item.get('weighed')),
            })
        self.refresh_cart(sync=False)

    def _room_occupied(self, name):
        if name and name == (self.room_var.get() if hasattr(self, 'room_var') else '') and self.cart:
            return True
        order = (self.data.get('open_orders') or {}).get(name) or {}
        return bool(order.get('items'))

    def _room_chip_color(self, name, occupied=False):
        if is_phone_order(name):
            return self.C('accent_blue')
        if is_takeaway(name):
            return self.C('takeaway')
        return self.C('danger') if occupied else self.C('success')

    def _update_room_card_colors(self):
        if not getattr(self, 'room_cards', None):
            room_cards = {}
        else:
            room_cards = self.room_cards
        selected = self.room_var.get() if hasattr(self, 'room_var') else ''
        for name, (card, lbl) in room_cards.items():
            if not card.winfo_exists():
                continue
            occupied = self._room_occupied(name)
            bg = self._room_chip_color(name, occupied)
            is_selected = name == selected
            card.config(
                bg=bg,
                highlightbackground=self.C('on_accent') if is_selected else bg,
                highlightthickness=3 if is_selected else 1,
            )
            lbl.config(bg=bg, fg=self.C('on_accent'))
        for kind, pair in getattr(self, 'category_cards', {}).items():
            card, lbl = pair
            try:
                if not card.winfo_exists():
                    continue
            except tk.TclError:
                continue
            name = PHONE_NAME if kind == 'phone' else TAKEAWAY_NAME
            bg = self._room_chip_color(name)
            is_selected = (
                getattr(self, '_bar_mode', 'rooms') == 'counters'
                and getattr(self, '_counter_kind', None) == kind
            )
            card.config(
                bg=bg,
                highlightbackground=self.C('on_accent') if is_selected else bg,
                highlightthickness=3 if is_selected else 1,
            )
            lbl.config(bg=bg, fg=self.C('on_accent'))

    def _scale_button(self, parent, command):
        holder = tk.Frame(parent, bg=self.C('accent_blue'), cursor='hand2', width=34, height=34)
        holder.pack_propagate(False)
        canvas = tk.Canvas(
            holder, width=34, height=34, bg=self.C('accent_blue'),
            highlightthickness=0, cursor='hand2'
        )
        canvas.pack()
        fg = self.C('on_accent')
        canvas.create_line(8, 13, 26, 13, fill=fg, width=2)
        canvas.create_line(17, 7, 17, 22, fill=fg, width=2)
        canvas.create_arc(6, 12, 14, 22, start=0, extent=180, style='arc', outline=fg, width=2)
        canvas.create_arc(20, 12, 28, 22, start=0, extent=180, style='arc', outline=fg, width=2)
        canvas.create_line(11, 26, 23, 26, fill=fg, width=2)
        canvas.create_line(17, 22, 17, 26, fill=fg, width=2)

        def run(_event=None):
            command()

        for widget in (holder, canvas):
            widget.bind('<Button-1>', run)
        return holder

    def _qty_step(self, unit):
        unit = str(unit or 'dona').strip().lower()
        if unit in ('kg', 'litr', 'l', 'lt', 'gr', 'g'):
            return 0.1
        return 1.0

    def _is_weigh_unit(self, unit):
        return str(unit or '').strip().lower() in ('kg', 'gr', 'g', 'litr', 'l', 'lt')

    @staticmethod
    def _new_line_id():
        return uuid.uuid4().hex[:12]

    @staticmethod
    def _cart_line_key(item):
        return str(item.get('line_id') or item.get('sku') or '')

    def _find_cart_line(self, line_key):
        """Savat qatorini line_id bo'yicha topadi, topilmasa sku bo'yicha."""
        line_key = str(line_key)
        for row in self.cart:
            if str(row.get('line_id') or '') == line_key:
                return row
        for row in self.cart:
            if str(row.get('sku')) == line_key:
                return row
        return None

    @staticmethod
    def _number(value, default=0.0):
        try:
            if isinstance(value, str):
                value = value.strip().replace(' ', '').replace(',', '.')
            return float(value or 0)
        except (TypeError, ValueError):
            return float(default)

    def _soft_entry(self, parent, textvariable=None, width=12, **pack):
        entry = tk.Entry(
            parent, textvariable=textvariable, font=ui_font(11), width=width,
            bg=self.C('input_bg'), fg=self.C('text_primary'),
            insertbackground=self.C('text_primary'), bd=0, insertwidth=0,
            highlightthickness=1, highlightbackground=self.C('border'),
            highlightcolor=self.C('accent_blue'), relief='flat'
        )
        if pack:
            entry.pack(**pack)
        return entry

    def _qty_button(self, parent, text, command, accent=False):
        bg = self.C('success') if accent else self.C('bg_tertiary')
        fg = self.C('on_accent') if accent else self.C('text_primary')
        return tk.Button(
            parent, text=text, command=command, font=ui_font(13, 'bold'),
            bg=bg, fg=fg, activebackground=bg, activeforeground=fg,
            bd=0, cursor='hand2', width=3, pady=2
        )

    def show_login(self):
        self.clear_root()
        self.root.configure(bg=self.C('bg_primary'))
        wrap = tk.Frame(self.root, bg=self.C('bg_primary'))
        wrap.place(relx=0.5, rely=0.5, anchor='center')
        box = self._card(wrap)
        box.configure(padx=44, pady=36)
        box.pack()
        tk.Label(
            box, text="RF", font=ui_font(14, 'bold'),
            bg=self.C('accent_blue'), fg=self.C('on_accent'), padx=10, pady=5
        ).pack(pady=(0, 12))
        tk.Label(box, text="Rem Fish", font=ui_font(24, 'bold'),
                 bg=self.C('bg_secondary'), fg=self.C('text_primary')).pack()
        tk.Label(box, text="Ofitsiant. Kabel ulansa, ma'lumot o'zi keladi.",
                 font=ui_font(11), bg=self.C('bg_secondary'),
                 fg=self.C('text_secondary')).pack(pady=(4, 22))
        self.user_var = tk.StringVar(value='ofitsiant')
        self.pass_var = tk.StringVar()
        for title, variable, secret in (
            ("Login", self.user_var, False), ("Parol", self.pass_var, True)
        ):
            tk.Label(box, text=title, anchor='w', bg=self.C('bg_secondary'),
                     fg=self.C('text_secondary'), font=ui_font(10)).pack(fill='x')
            entry = tk.Entry(
                box, textvariable=variable, show='*' if secret else '',
                font=ui_font(13), bg=self.C('input_bg'), fg=self.C('text_primary'),
                insertbackground=self.C('text_primary'), bd=0,
                highlightthickness=1, highlightbackground=self.C('border'),
                highlightcolor=self.C('accent_blue')
            )
            entry.pack(fill='x', pady=(4, 12), ipady=8)
            if secret:
                entry.bind('<Return>', lambda _e: self.login())
        tk.Button(
            box, text="Kirish", command=self.login, font=ui_font(12, 'bold'),
            bg=self.C('accent_blue'), fg=self.C('on_accent'), bd=0, pady=10, cursor='hand2'
        ).pack(fill='x', pady=(4, 10))
        self.theme_button = tk.Button(
            box, text=self._theme_label(), command=self.toggle_theme, font=ui_font(10),
            bg=self.C('bg_tertiary'), fg=self.C('text_primary'), bd=0, pady=7, cursor='hand2'
        )
        self.theme_button.pack(fill='x')
        tk.Label(box, textvariable=self.status_var, bg=self.C('bg_secondary'),
                 fg=self.C('warning'), font=ui_font(10)).pack(pady=(14, 0))

    def login(self):
        username = self.user_var.get().strip()
        password = self.pass_var.get()
        if not self.client.connected:
            messagebox.showwarning("Aloqa", "Asosiy POS hali topilmadi. Ethernet kabelini tekshiring.")
            return
        if not self.data:
            self.client.request_refresh()
            messagebox.showwarning("Ma'lumot", "POS ulandi, menyu hali kelmadi. 2 soniyadan keyin qayta urinib ko'ring.")
            return
        account = self.data.get('waiters', {}).get(username)
        if not account or account.get('password') != password:
            messagebox.showerror("Xato", "Login yoki parol noto'g'ri.")
            return
        self.username, self.password = username, password
        try:
            self.show_pos()
        except Exception as exc:
            # Oyna yarim qurilib qolsa, sababi ko'rinmay qolmasin
            messagebox.showerror(
                "Xato", f"Buyurtma oynasi to'liq ochilmadi:\n\n{traceback.format_exc()}"
            )
            raise exc

    def show_pos(self):
        self.clear_root()
        self.root.configure(bg=self.C('bg_primary'))
        top = tk.Frame(self.root, bg=self.C('topbar'), height=62,
                       highlightbackground=self.C('border'), highlightthickness=1)
        top.pack(fill='x')
        top.pack_propagate(False)
        tk.Label(
            top, text="RF", font=ui_font(11, 'bold'),
            bg=self.C('accent_blue'), fg=self.C('on_accent'), padx=8, pady=4
        ).pack(side='left', padx=(14, 8))
        kitchen = self.data.get('restaurant_name', 'Rem Fish')
        self.title_label = tk.Label(
            top, text=f"{kitchen}   {self.username}", font=ui_font(13, 'bold'),
            bg=self.C('topbar'), fg=self.C('text_primary')
        )
        self.title_label.pack(side='left')
        # Sozlamalar tugmasi
        tk.Button(
            top, text="⚙ Sozlamalar", command=self.show_settings,
            font=ui_font(10, 'bold'), bg=self.C('bg_tertiary'), fg=self.C('text_primary'),
            bd=0, padx=12, pady=6, cursor='hand2'
        ).pack(side='right', padx=4)
        self.theme_button = tk.Button(
            top, text=self._theme_label(), command=self.toggle_theme, font=ui_font(10, 'bold'),
            bg=self.C('bg_tertiary'), fg=self.C('text_primary'), bd=0, padx=12, pady=6, cursor='hand2'
        )
        self.theme_button.pack(side='right', padx=4)
        tk.Label(top, textvariable=self.status_var, bg=self.C('topbar'),
                 fg=self.C('success'), font=ui_font(10, 'bold')).pack(side='right', padx=10)

        body = tk.Frame(self.root, bg=self.C('bg_primary'))
        body.pack(fill='both', expand=True, padx=12, pady=12)

        self.room_var = tk.StringVar()
        self.room_cards = {}
        self.category_cards = {}
        rooms_holder = tk.Frame(body, bg=self.C('bg_primary'), height=98)
        rooms_holder.pack(side='top', fill='x', pady=(0, 8))
        rooms_holder.pack_propagate(False)
        self.rooms_holder = rooms_holder

        left_scroll_btn = tk.Button(
            rooms_holder, text="◀", font=ui_font(11, 'bold'),
            bg=self.C('bg_tertiary'), fg=self.C('text_primary'),
            bd=0, cursor='hand2', width=3
        )
        left_scroll_btn.pack(side='left', fill='y', padx=(0, 2))

        pinned = tk.Frame(rooms_holder, bg=self.C('bg_primary'), width=126)
        pinned.pack(side='left', fill='y')
        pinned.pack_propagate(False)
        self.rooms_pinned_frame = pinned

        rooms_canvas = tk.Canvas(rooms_holder, bg=self.C('bg_primary'), highlightthickness=0, bd=0)
        rooms_canvas.pack(side='left', fill='both', expand=True)

        right_scroll_btn = tk.Button(
            rooms_holder, text="▶", font=ui_font(11, 'bold'),
            bg=self.C('bg_tertiary'), fg=self.C('text_primary'),
            bd=0, cursor='hand2', width=3
        )
        right_scroll_btn.pack(side='right', fill='y', padx=(2, 0))

        self.rooms_frame = tk.Frame(rooms_canvas, bg=self.C('bg_primary'))
        rooms_win_id = rooms_canvas.create_window((0, 0), window=self.rooms_frame, anchor='nw')

        def _sync_rooms_scroll(_event=None):
            rooms_canvas.update_idletasks()
            cw = max(int(rooms_canvas.winfo_width()), 1)
            ch = max(int(rooms_canvas.winfo_height()), 1)
            iw = max(int(self.rooms_frame.winfo_reqwidth()), 1)
            ih = max(int(self.rooms_frame.winfo_reqheight()), 1)
            rooms_canvas.itemconfigure(rooms_win_id, width=max(cw, iw), height=max(ch, ih))
            rooms_canvas.configure(scrollregion=(0, 0, max(cw, iw), max(ch, ih)))

        self.rooms_frame.bind('<Configure>', _sync_rooms_scroll)
        rooms_canvas.bind('<Configure>', _sync_rooms_scroll)
        self._sync_rooms_scroll = _sync_rooms_scroll

        left_scroll_btn.config(command=lambda: rooms_canvas.xview_scroll(-3, 'units'))
        right_scroll_btn.config(command=lambda: rooms_canvas.xview_scroll(3, 'units'))
        self.rooms_canvas = rooms_canvas

        self._rebuild_room_cards()

        panels = tk.Frame(body, bg=self.C('bg_primary'))
        panels.pack(side='top', fill='both', expand=True)

        # O'ng panel kengligi qat'iy, chap panel qolgan joyni to'liq egallaydi
        right = self._card(panels)
        right.configure(width=CART_PANEL_WIDTH)
        right.pack(side='right', fill='y', padx=(8, 0))
        right.pack_propagate(False)

        left = self._card(panels)
        left.pack(side='left', fill='both', expand=True)

        # ── Chap panel: Mahsulotlar (asosiy POS bilan bir xil) ───────────
        head = tk.Frame(left, bg=self.C('bg_secondary'))
        head.pack(side='top', fill='x', padx=16, pady=(14, 8))
        tk.Label(
            head, text="Mahsulotlar", font=ui_font(16, 'bold'),
            bg=self.C('bg_secondary'), fg=self.C('text_primary')
        ).pack(side='left')

        self.search_var = tk.StringVar()
        search_entry = self._soft_entry(left, textvariable=self.search_var)
        search_entry.pack(fill='x', padx=16, pady=(0, 10), ipady=8)
        search_entry.bind('<KeyRelease>', lambda _e: self.refresh_products())

        grid_wrap, grid_inner, grid_canvas = self._scroll_area(left, self.C('bg_secondary'))
        grid_canvas.configure(width=260, height=160)
        grid_wrap.pack(fill='both', expand=True, padx=10, pady=(0, 12))
        self.products_inner = grid_inner
        self.products_canvas = grid_canvas
        self.products_tree = None
        grid_canvas.bind('<Configure>', self._on_products_resize, add='+')

        # ── O'ng panel: Savat va Tugmalar ────────────────────────────────
        tk.Label(
            right, text="BUYURTMA TAFSILOTLARI", font=ui_font(12, 'bold'),
            bg=self.C('bg_secondary'), fg=self.C('text_primary')
        ).pack(side='top', anchor='w', padx=14, pady=(14, 0))
        self.selected_room_label = tk.Label(
            right, text=self.room_var.get() or "Xona tanlang", font=ui_font(11, 'bold'),
            bg=self.C('bg_secondary'), fg=self.C('text_secondary')
        )
        self.selected_room_label.pack(side='top', anchor='w', padx=14, pady=(4, 10))

        # Pastki amallar panelini pastga mahkamlaymiz (side='bottom')
        printer_bar = tk.Frame(right, bg=self.C('bg_secondary'))
        printer_bar.pack(side='bottom', fill='x', padx=14, pady=(2, 12))
        tk.Label(printer_bar, text="🖨 Printer:", font=ui_font(9, 'bold'),
                 bg=self.C('bg_secondary'), fg=self.C('text_secondary')).pack(side='left', padx=(0, 4))
        self.printer_var = tk.StringVar(value=self.printer_name)
        printers = self.get_printer_list()
        self.printer_combo = ttk.Combobox(printer_bar, textvariable=self.printer_var,
                                          values=printers, state='readonly', font=ui_font(9))
        self.printer_combo.pack(side='left', fill='x', expand=True, padx=4)
        tk.Button(printer_bar, text="💾", command=self.save_printer_choice,
                  bg=self.C('bg_tertiary'), fg=self.C('text_primary'), font=ui_font(9, 'bold'),
                  bd=0, cursor='hand2', padx=6).pack(side='left')

        # Tugmalar bir qatorda (Oshxonaga yuborish + Hisob chiqarish)
        action_btn_row = tk.Frame(right, bg=self.C('bg_secondary'))
        action_btn_row.pack(side='bottom', fill='x', padx=14, pady=(0, 6))

        self.send_button = tk.Button(
            action_btn_row, text="Oshxonaga yuborish", command=self.send_order,
            font=ui_font(11, 'bold'), bg=self.C('success'), fg=self.C('on_accent'),
            bd=0, pady=10, cursor='hand2'
        )
        self.send_button.pack(side='left', fill='x', expand=True, padx=(0, 3))

        self.bill_button = tk.Button(
            action_btn_row, text="Hisob chiqarish", command=self.request_bill,
            font=ui_font(11, 'bold'), bg=self.C('warning'), fg=self.C('on_accent'),
            bd=0, pady=10, cursor='hand2'
        )
        self.bill_button.pack(side='left', fill='x', expand=True, padx=(3, 0))

        self.total_var = tk.StringVar(value="0 so'm")
        self.count_var = tk.StringVar(value="0 ta mahsulot")
        self.fee_var = tk.StringVar(value="")
        summary = tk.Frame(right, bg=self.C('bg_secondary'))
        summary.pack(side='bottom', fill='x', padx=14, pady=(4, 6))
        tk.Label(summary, textvariable=self.count_var, font=ui_font(10),
                 bg=self.C('bg_secondary'), fg=self.C('text_secondary')).pack(anchor='w')
        total_row = tk.Frame(summary, bg=self.C('bg_secondary'))
        total_row.pack(fill='x', pady=(6, 0))
        tk.Label(total_row, text="JAMI", font=ui_font(11, 'bold'),
                 bg=self.C('bg_secondary'), fg=self.C('text_secondary')).pack(side='left')
        tk.Label(total_row, textvariable=self.total_var, font=ui_font(14, 'bold'),
                 bg=self.C('bg_secondary'), fg=self.C('text_primary'),
                 wraplength=220, justify='right').pack(side='right')
        tk.Label(
            summary, textvariable=self.fee_var, font=ui_font(9),
            bg=self.C('bg_secondary'), fg=self.C('text_secondary'),
            wraplength=320, justify='left', anchor='w'
        ).pack(fill='x', pady=(2, 0))

        cart_wrap, cart_inner, cart_canvas = self._scroll_area(right, self.C('bg_secondary'))
        cart_canvas.configure(width=260, height=140)
        cart_wrap.pack(side='top', fill='both', expand=True, padx=10, pady=(0, 6))
        self.cart_list = cart_inner
        self.cart_tree = None

        self.refresh_products()
        self.refresh_cart(sync=False)
        self.root.after(150, self.refresh_products)
        self.root.after(150, lambda: self._load_room_order(self.room_var.get()) if hasattr(self, 'room_var') else None)
        # Serverga o'zimizni tanishtirish (printer yo'naltirish uchun)
        self._register_with_server()

    def _register_with_server(self):
        """Serverga login va printer ma'lumotini yuboramiz."""
        printer = getattr(self, 'printer_name', '')
        # Agar sozlamalarda boshqa printer tanlangan bo'lsa
        routing = getattr(self, '_kitchen_printer_route', None)
        if routing:
            printer = routing
        self.client.send_message({
            'action': 'register_client',
            'username': self.username,
            'printer_name': printer,
        })

    def show_settings(self):
        """Sozlamalar oynasi: ulangan loginlar, printer yo'naltirish."""
        win = tk.Toplevel(self.root)
        win.title("Sozlamalar")
        win.geometry("680x520")
        win.minsize(580, 420)
        win.configure(bg=self.C('bg_primary'))
        win.transient(self.root)
        win.grab_set()

        tk.Label(
            win, text="⚙  Ofitsiant Sozlamalari", font=ui_font(16, 'bold'),
            bg=self.C('bg_primary'), fg=self.C('text_primary')
        ).pack(anchor='w', padx=20, pady=(18, 6))
        tk.Frame(win, bg=self.C('border'), height=1).pack(fill='x', padx=20, pady=(0, 14))

        # ── Ulangan qurilmalar bo'limi ──────────────────────────────────
        tk.Label(
            win, text="📶  LAN orqali ulangan qurilmalar",
            font=ui_font(12, 'bold'), bg=self.C('bg_primary'), fg=self.C('text_primary')
        ).pack(anchor='w', padx=20, pady=(0, 8))

        clients_frame = tk.Frame(
            win, bg=self.C('bg_secondary'),
            highlightbackground=self.C('border'), highlightthickness=1
        )
        clients_frame.pack(fill='x', padx=20, pady=(0, 16))

        connected = self.data.get('connected_clients', [])
        if not connected:
            tk.Label(
                clients_frame, text="Hozircha hech kim ulangan emas",
                font=ui_font(10), bg=self.C('bg_secondary'), fg=self.C('text_secondary')
            ).pack(padx=14, pady=12)
        else:
            header = tk.Frame(clients_frame, bg=self.C('bg_tertiary'))
            header.pack(fill='x')
            for col_text, col_w in [("Login", 18), ("IP manzil", 18), ("Printer", 22)]:
                tk.Label(
                    header, text=col_text, font=ui_font(9, 'bold'),
                    bg=self.C('bg_tertiary'), fg=self.C('text_secondary'),
                    width=col_w, anchor='w', padx=8, pady=6
                ).pack(side='left')

            for client in connected:
                uname = client.get('username', '—') or '—'
                ip    = client.get('ip', '—')
                pname = client.get('printer_name', '') or 'Standart'
                is_me = uname == self.username

                row_bg = self.C('accent_blue') if is_me else self.C('bg_secondary')
                row_fg = self.C('on_accent') if is_me else self.C('text_primary')
                row = tk.Frame(clients_frame, bg=row_bg)
                row.pack(fill='x')
                for val, col_w in [(uname + (' ← Men' if is_me else ''), 18), (ip, 18), (pname, 22)]:
                    tk.Label(
                        row, text=val, font=ui_font(10, 'bold' if is_me else 'normal'),
                        bg=row_bg, fg=row_fg, width=col_w, anchor='w', padx=8, pady=7
                    ).pack(side='left')

        # ── Oshxona cheki printer yo'naltirish ─────────────────────────
        tk.Label(
            win, text="🖨  Oshxona cheki qaysi printerga bosin?",
            font=ui_font(12, 'bold'), bg=self.C('bg_primary'), fg=self.C('text_primary')
        ).pack(anchor='w', padx=20, pady=(0, 6))
        tk.Label(
            win,
            text="(Standart: bu qurilmaning printeriga. Boshqa loginni tanlasangiz,\n"
                 " buyurtma o'sha qurilmaning printeriga yuboriladi)",
            font=ui_font(9), bg=self.C('bg_primary'), fg=self.C('text_secondary'),
            justify='left'
        ).pack(anchor='w', padx=20, pady=(0, 8))

        route_card = tk.Frame(
            win, bg=self.C('bg_secondary'),
            highlightbackground=self.C('border'), highlightthickness=1
        )
        route_card.pack(fill='x', padx=20, pady=(0, 14))

        current_route = getattr(self, '_kitchen_printer_route', None) or ''
        route_var = tk.StringVar(value=current_route)

        # "Bu qurilma" radiobutton
        tk.Radiobutton(
            route_card, text="💻 Bu qurilma (o'z printeriga)",
            variable=route_var, value='',
            font=ui_font(11), bg=self.C('bg_secondary'), fg=self.C('text_primary'),
            activebackground=self.C('bg_secondary'), selectcolor=self.C('accent_blue'),
            anchor='w', padx=14, pady=8
        ).pack(fill='x')

        for client in connected:
            uname = client.get('username', '') or ''
            pname = client.get('printer_name', '') or ''
            if not uname or uname == self.username:
                continue
            lbl = f"🖨 {uname}  →  {pname or 'Standart'}"
            tk.Radiobutton(
                route_card, text=lbl,
                variable=route_var, value=pname,
                font=ui_font(11), bg=self.C('bg_secondary'), fg=self.C('text_primary'),
                activebackground=self.C('bg_secondary'), selectcolor=self.C('success'),
                anchor='w', padx=14, pady=6
            ).pack(fill='x')

        def apply_settings():
            self._kitchen_printer_route = route_var.get()
            self._register_with_server()
            self._save_ui()
            messagebox.showinfo("Sozlamalar", "Sozlamalar saqlandi!", parent=win)
            win.destroy()

        btn_row = tk.Frame(win, bg=self.C('bg_primary'))
        btn_row.pack(fill='x', padx=20, pady=(8, 16))
        tk.Button(
            btn_row, text="✓ Saqlash", command=apply_settings,
            font=ui_font(12, 'bold'), bg=self.C('success'), fg=self.C('on_accent'),
            bd=0, pady=10, cursor='hand2'
        ).pack(side='left', fill='x', expand=True, padx=(0, 8))
        tk.Button(
            btn_row, text="Yopish", command=win.destroy,
            font=ui_font(11), bg=self.C('bg_tertiary'), fg=self.C('text_primary'),
            bd=0, pady=10, cursor='hand2'
        ).pack(side='left', fill='x', expand=True)

    def _on_connected(self, host, port):
        self.root.after(0, lambda: self.status_var.set(f"Ulandi {host}. Ma'lumot olinmoqda..."))
        self.client.request_refresh()

    def _on_disconnected(self):
        self.ready = False
        self.root.after(0, lambda: self.status_var.set("Aloqa uzildi. Qayta ulanmoqda..."))

    def _keep_requesting_data(self):
        if self.client.connected and not self.data:
            self.client.request_refresh()
        if self.root.winfo_exists():
            self.root.after(2000, self._keep_requesting_data)

    def _network_data(self, message):
        self.root.after(0, lambda m=message: self.apply_network_data(m))

    def apply_network_data(self, message):
        if not isinstance(message, dict):
            return
        action = message.get('action')
        payload = message.get('data', message)
        is_sync = action == 'full_sync' or any(
            key in payload for key in ('inventory', 'products', 'waiters', 'rooms')
        )
        if is_sync and isinstance(payload, dict):
            self.data = payload
            self.build_products()
            self._store_synced_images(self.data.get('product_images') or {})
            self.ready = True
            count = len(self.products)
            self.status_var.set(f"POS dan {count} ta taom olindi")
            if hasattr(self, 'title_label'):
                kitchen = self.data.get('restaurant_name', 'Rem Fish')
                self.title_label.config(text=f"{kitchen}   {self.username}")
            if hasattr(self, 'products_tree') or hasattr(self, 'products_inner'):
                self._rebuild_room_cards()
                self.refresh_products()
            self._refresh_cart_totals()
            return
        if action == 'order_accepted' and hasattr(self, 'send_button'):
            self.send_button.config(state='normal')
            if message.get('status') == 'ok':
                self._update_room_card_colors()
                self.status_var.set("Oshpaz cheki chiqarildi")
                messagebox.showinfo("Oshxona", "Oshpaz cheki chiqarildi. Buyurtma asosiy POS da ko'rinadi.")
            else:
                messagebox.showerror("Rad etildi", "Login/parol yoki buyurtma noto'g'ri.")
            return
        if action == 'cart_synced':
            if message.get('status') == 'ok':
                self._update_room_card_colors()
            return
        if action == 'bill_accepted' and hasattr(self, 'bill_button'):
            self.bill_button.config(state='normal')
            if message.get('status') == 'ok':
                self.status_var.set("Hisob kassaga yuborildi")
                messagebox.showinfo("Hisob", "Hisob chiqarildi. Asosiy POS dagi Hisoblar bo'limida ko'rinadi.")
            else:
                messagebox.showerror("Rad etildi", "Hisob yuborilmadi. Xona yoki buyurtmani tekshiring.")

    def build_products(self):
        self.products = {}
        for sku, item in self.data.get('inventory', {}).items():
            self.products[str(sku)] = {
                'sku': str(sku), 'name': item.get('name', str(sku)),
                'price': float(item.get('selling_price', item.get('price', 0)) or 0),
                'unit': item.get('unit', 'dona'),
                'category': item.get('category') or 'Ombor',
            }
        for category, items in self.data.get('products', {}).items():
            for item in items:
                sku = str(item.get('sku', ''))
                if sku and sku not in self.products:
                    self.products[sku] = {
                        'sku': sku, 'name': item.get('name', sku),
                        'price': float(item.get('price', 0) or 0),
                        'unit': item.get('unit', 'dona'),
                        'category': category or 'Menyu',
                    }

    def _images_dir(self):
        path = os.path.join(self.app_dir, 'product_images')
        os.makedirs(path, exist_ok=True)
        return path

    def _store_synced_images(self, images_b64):
        self.product_images = {}
        self._photo_cache = {}
        keep = set()
        if isinstance(images_b64, dict):
            for sku, payload in images_b64.items():
                if not payload:
                    continue
                try:
                    raw = base64.b64decode(payload)
                except Exception:
                    continue
                dest = os.path.join(self._images_dir(), f'{sku}.jpg')
                try:
                    with open(dest, 'wb') as handle:
                        handle.write(raw)
                    self.product_images[str(sku)] = dest
                    keep.add(os.path.abspath(dest))
                except OSError:
                    pass
        try:
            folder = self._images_dir()
            for name in os.listdir(folder):
                full = os.path.abspath(os.path.join(folder, name))
                if full in keep or not os.path.isfile(full):
                    continue
                os.remove(full)
        except OSError:
            pass

    def _load_product_photo(self, sku, size=72):
        path = (self.product_images or {}).get(str(sku))
        if not path or not os.path.exists(path):
            fallback = os.path.join(self._images_dir(), f'{sku}.jpg')
            path = fallback if os.path.exists(fallback) else ''
        if not path:
            return None
        try:
            stamp = os.path.getmtime(path)
        except OSError:
            return None
        key = (str(sku), int(size), stamp)
        cache = getattr(self, '_photo_cache', None)
        if cache is None:
            self._photo_cache = cache = {}
        if key in cache:
            return cache[key]
        try:
            resample = getattr(getattr(Image, 'Resampling', Image), 'LANCZOS', Image.LANCZOS)
            image = Image.open(path).convert('RGB')
            image.thumbnail((size, size), resample)
            canvas = Image.new('RGB', (size, size), (40, 40, 40))
            canvas.paste(image, ((size - image.width) // 2, (size - image.height) // 2))
            photo = ImageTk.PhotoImage(canvas)
        except Exception:
            return None
        cache[key] = photo
        return photo

    def _iter_sellable_products(self, needle=''):
        needle = (needle or '').strip().lower()
        for sku, item in self.products.items():
            name = item.get('name', "Noma'lum")
            if needle and needle not in name.lower() and needle not in str(sku).lower():
                continue
            yield (
                str(sku), name, float(item.get('price', 0) or 0),
                item.get('unit', 'dona'), item.get('category') or 'Boshqa',
            )

    def _cards_per_row(self):
        canvas = getattr(self, 'products_canvas', None)
        width = 0
        if canvas is not None and canvas.winfo_exists():
            width = int(canvas.winfo_width())
        if width < 80:
            return 3
        return max(1, min(4, width // CARD_SLOT_WIDTH))

    def _on_products_resize(self, event):
        columns = max(1, min(4, int(event.width) // CARD_SLOT_WIDTH))
        if columns != getattr(self, '_product_columns', None):
            self._product_columns = columns
            self.refresh_products()

    def refresh_products(self):
        inner = getattr(self, 'products_inner', None)
        if inner is None or not inner.winfo_exists():
            return
        for child in inner.winfo_children():
            child.destroy()
        needle = self.search_var.get() if hasattr(self, 'search_var') else ''
        grouped = {}
        for sku, name, price, unit, category in self._iter_sellable_products(needle):
            grouped.setdefault(category or 'Boshqa', []).append((sku, name, price, unit))
        if not grouped:
            tk.Label(
                inner, text="Mahsulot topilmadi. Asosiy POS bilan ma'lumot almashinmoqda.",
                font=ui_font(12), bg=self.C('bg_secondary'), fg=self.C('text_secondary')
            ).pack(pady=40)
            return

        def _is_main_category(cat):
            return any(key in cat.lower() for key in MAIN_CATEGORIES)

        def _cat_priority(cat_tuple):
            cat_name = cat_tuple[0]
            c_lower = cat_name.lower()
            if 'asosiy taom' in c_lower or c_lower == 'asosiy taom':
                return (0, c_lower)
            elif _is_main_category(cat_name):
                return (1, c_lower)
            return (2, c_lower)

        sorted_grouped = sorted(grouped.items(), key=_cat_priority)

        inner.grid_columnconfigure(0, weight=1)
        cards_per_row = self._cards_per_row()
        self._product_columns = cards_per_row
        current_row = 0
        for category, items in sorted_grouped:
            is_main = _is_main_category(category)
            hdr_bg = HEADER_MAIN_BG if is_main else HEADER_OTHER_BG
            hdr_fg = HEADER_MAIN_FG if is_main else HEADER_OTHER_FG

            hdr_frame = tk.Frame(inner, bg=hdr_bg)
            hdr_frame.grid(row=current_row, column=0, sticky='ew', padx=4, pady=(8, 2))
            hdr_frame.grid_columnconfigure(0, weight=1)
            tk.Label(
                hdr_frame, text=(' ★ ' if is_main else ' · ') + category,
                font=ui_font(10, 'bold'), bg=hdr_bg, fg=hdr_fg,
                anchor='w', padx=8, pady=4
            ).pack(fill='x')
            current_row += 1

            prod_row_frame = tk.Frame(inner, bg=self.C('bg_secondary'))
            prod_row_frame.grid(row=current_row, column=0, sticky='ew', padx=4, pady=(0, 4))
            for col_idx in range(cards_per_row):
                prod_row_frame.grid_columnconfigure(col_idx, weight=1, uniform='pcard')

            for card_idx, (sku, name, price, unit) in enumerate(items):
                card_row = card_idx // cards_per_row
                card_col = card_idx % cards_per_row
                if card_idx > 0 and card_col == 0:
                    prod_row_frame = tk.Frame(inner, bg=self.C('bg_secondary'))
                    prod_row_frame.grid(row=current_row + card_row, column=0,
                                        sticky='ew', padx=4, pady=(0, 4))
                    for col_idx in range(cards_per_row):
                        prod_row_frame.grid_columnconfigure(col_idx, weight=1, uniform='pcard')
                self._make_product_card(prod_row_frame, sku, name, price, unit, 0, card_col)

            current_row += max(1, (len(items) + cards_per_row - 1) // cards_per_row)

    def _make_product_card(self, parent, sku, name, price, unit, row, col):
        card = tk.Frame(
            parent, bg=self.C('card_bg'), cursor='hand2', width=128, height=148,
            highlightbackground=self.C('border'), highlightthickness=1, padx=6, pady=6
        )
        card.grid(row=row, column=col, sticky='nsew', padx=4, pady=4)
        card.grid_propagate(False)
        card.pack_propagate(False)
        photo = self._load_product_photo(sku, 72)
        if photo:
            img_lbl = tk.Label(card, image=photo, bg=self.C('card_bg'))
            img_lbl.image = photo
            img_lbl.pack(pady=(0, 2))
        tk.Label(
            card, text=name, font=ui_font(10, 'bold'), bg=self.C('card_bg'),
            fg=self.C('text_primary'), wraplength=114, justify='center'
        ).pack(fill='x')
        tk.Label(
            card, text=f"{price:,.0f} so'm", font=ui_font(10, 'bold'),
            bg=self.C('card_bg'), fg=self.C('price')
        ).pack()
        add_btn = tk.Button(
            card, text="Qo'shish", font=ui_font(9, 'bold'),
            bg=self.C('success'), fg=self.C('on_accent'),
            activebackground=self.C('success'), bd=0, cursor='hand2', pady=3
        )
        add_btn.pack(fill='x', side='bottom')

        def add_item(_event=None, s=sku, u=unit):
            self.add_sku_to_cart(s, self._qty_step(u))

        add_btn.config(command=add_item)
        for widget in (card, *card.winfo_children()):
            if widget is not add_btn:
                widget.bind('<Button-1>', add_item)

    def add_to_cart_by_sku(self):
        sku = self.sku_var.get().strip() if hasattr(self, 'sku_var') else ''
        if not sku:
            return
        self.add_sku_to_cart(sku)

    def add_selected_product(self):
        self.add_to_cart_by_sku()

    def add_product(self):
        self.add_selected_product()

    def add_sku_to_cart(self, sku, qty=None):
        if not (hasattr(self, 'room_var') and str(self.room_var.get() or '').strip()):
            messagebox.showwarning("Xona", "Avval xona tanlang.")
            return
        product = self.products.get(str(sku).strip())
        if not product:
            messagebox.showerror('Xato', f"SKU '{sku}' topilmadi!")
            return
        if qty is None:
            qty = self._number(
                self.qty_var.get() if hasattr(self, 'qty_var') else 1,
                self._qty_step(product.get('unit'))
            )
        qty = self._number(qty, self._qty_step(product.get('unit')))
        if qty <= 0:
            return
        # Tarozida tasdiqlangan qator yopiq: keyingi mahsulot yangi qatorga tushadi
        existing = next(
            (row for row in self.cart
             if row['sku'] == product['sku'] and not row.get('weighed')),
            None
        )
        if existing:
            existing['qty'] = round(existing['qty'] + qty, 3)
            existing['total'] = existing['qty'] * existing['price']
        else:
            self.cart.append({
                **product, 'line_id': self._new_line_id(),
                'qty': qty, 'total': qty * product['price']
            })
        if hasattr(self, 'sku_var'):
            self.sku_var.set('')
        self.refresh_cart()

    def _item_cat_priority(self, item):
        cat = str(item.get('category') or '').strip()
        if not cat:
            prod = self.products.get(str(item.get('sku', '')).strip()) or {}
            cat = str(prod.get('category') or '').strip()
        c_lower = cat.lower()
        if 'asosiy taom' in c_lower or c_lower == 'asosiy taom':
            return (0, item.get('name', ''))
        elif any(key in c_lower for key in MAIN_CATEGORIES):
            return (1, item.get('name', ''))
        return (2, item.get('name', ''))

    def refresh_cart(self, sync=True):
        if not hasattr(self, 'cart_list'):
            return
        for child in self.cart_list.winfo_children():
            child.destroy()
        if not self.cart:
            tk.Label(
                self.cart_list, text="Savat bo'sh", font=ui_font(12),
                bg=self.C('bg_secondary'), fg=self.C('text_secondary')
            ).pack(pady=24)
        else:
            for row in self.cart:
                if not row.get('line_id'):
                    row['line_id'] = self._new_line_id()
            self.cart.sort(key=self._item_cat_priority)
            for item in self.cart:
                self._cart_row(item)
        items_total = sum(row['total'] for row in self.cart)
        room = self.room_var.get() if hasattr(self, 'room_var') else ''
        fee, pct = self._service_fee_for_room(room, items_total)
        grand = items_total + fee
        self._set_cart_totals(grand, fee, pct)
        self._update_room_card_colors()
        if sync:
            self._sync_cart_to_pos()

    def _set_cart_totals(self, grand, fee=0.0, pct=0.0):
        self.total_var.set(f"{grand:,.0f} so'm")
        if hasattr(self, 'count_var'):
            self.count_var.set(f"{len(self.cart)} ta mahsulot")
        if hasattr(self, 'fee_var'):
            if fee > 0:
                self.fee_var.set(f"Xizmat haqi {pct:g}%: {fee:,.0f} so'm")
            else:
                self.fee_var.set('')

    def _refresh_cart_totals(self):
        if not hasattr(self, 'total_var'):
            return
        items_total = sum(row.get('total', 0) for row in self.cart)
        room = self.room_var.get() if hasattr(self, 'room_var') else ''
        fee, pct = self._service_fee_for_room(room, items_total)
        self._set_cart_totals(items_total + fee, fee, pct)

    def _sync_cart_to_pos(self):
        """Savatdagi taomlarni oshxona chekisiz asosiy POS ga yuboradi."""
        room = self.room_var.get() if hasattr(self, 'room_var') else ''
        if not room or not self.username:
            return
        job = getattr(self, '_sync_job', None)
        if job is not None:
            try:
                self.root.after_cancel(job)
            except Exception:
                pass
        self._sync_job = self.root.after(280, self._flush_cart_sync)

    def _flush_cart_sync(self):
        self._sync_job = None
        room = self.room_var.get() if hasattr(self, 'room_var') else ''
        if not room or not self.username:
            return
        if not getattr(self, 'client', None) or not getattr(self.client, 'connected', False):
            return
        payload = {
            'action': 'sync_cart',
            'data': {
                'room': room,
                'waiter': self.username,
                'password': self.password,
                'items': [dict(item) for item in self.cart],
            }
        }
        self.client.send_message(payload)

    def _cart_row(self, item):
        sku = str(item['sku'])
        line_key = self._cart_line_key(item)
        unit = item.get('unit', 'dona')
        step = self._qty_step(unit)
        qty = self._number(item.get('qty'))
        price = self._number(item.get('price'))
        total = self._number(item.get('total', qty * price))
        prep = str(item.get('prep_type') or '').strip()
        row = tk.Frame(
            self.cart_list, bg=self.C('card_bg'),
            highlightbackground=self.C('border'), highlightthickness=1
        )
        row.pack(fill='x', padx=6, pady=4)

        qty_box = tk.Frame(row, bg=self.C('card_bg'))
        qty_box.pack(side='right', padx=6, pady=6)

        info = tk.Frame(row, bg=self.C('card_bg'))
        info.pack(side='left', fill='both', expand=True, padx=8, pady=6)
        name = item.get('name', sku)
        tk.Label(
            info, text=name, font=ui_font(11, 'bold'),
            bg=self.C('card_bg'), fg=self.C('text_primary'), anchor='w'
        ).pack(fill='x')
        if prep:
            tk.Label(
                info, text=prep, font=ui_font(9),
                bg=self.C('card_bg'), fg=self.C('text_secondary'), anchor='w'
            ).pack(fill='x')
        tk.Label(
            info, text=f"{qty:g} {unit}    {total:,.0f} so'm",
            font=ui_font(11, 'bold'), bg=self.C('card_bg'),
            fg=self.C('text_primary'), anchor='w'
        ).pack(fill='x', pady=(2, 0))
        tk.Label(
            info, text=f"{price:,.0f} so'm / {unit}",
            font=ui_font(9), bg=self.C('card_bg'), fg=self.C('price'), anchor='w'
        ).pack(fill='x', pady=(2, 0))

        def _change_qty(delta):
            r = self._find_cart_line(line_key)
            if r:
                new_q = max(0, round(self._number(r.get('qty')) + delta, 3))
                if new_q <= 0:
                    self.cart.remove(r)
                else:
                    r['qty'] = new_q
                    r['total'] = new_q * self._number(r.get('price'))
            self.refresh_cart()

        btn_m = tk.Button(qty_box, text="−", command=lambda: _change_qty(-step),
                          bg=self.C('bg_tertiary'), fg=self.C('text_primary'), font=ui_font(10, 'bold'),
                          bd=0, cursor='hand2', width=2)
        btn_m.pack(side='left')

        qty_var = tk.StringVar(value=f"{qty:g}".replace('.', ','))
        qty_entry = tk.Entry(
            qty_box, textvariable=qty_var, font=ui_font(10, 'bold'), width=5,
            bg=self.C('input_bg'), fg=self.C('text_primary'), justify='center', bd=0
        )
        qty_entry.pack(side='left', padx=2)

        def _commit_qty(_e=None):
            if getattr(self, '_weigh_dialog_open', False):
                return
            val = self._number(qty_var.get(), item.get('qty'))
            r = self._find_cart_line(line_key)
            if not r:
                return
            current = self._number(r.get('qty'))
            if abs(val - current) < 1e-9:
                return
            if val <= 0:
                self.cart.remove(r)
            else:
                r['qty'] = val
                r['total'] = val * self._number(r.get('price'))
            self.refresh_cart()

        qty_entry.bind('<Return>', _commit_qty)
        qty_entry.bind('<FocusOut>', _commit_qty)

        btn_p = tk.Button(qty_box, text="+", command=lambda: _change_qty(step),
                          bg=self.C('accent_blue'), fg=self.C('on_accent'), font=ui_font(10, 'bold'),
                          bd=0, cursor='hand2', width=2)
        btn_p.pack(side='left')
        if self._is_weigh_unit(unit):
            scale = self._scale_button(qty_box, lambda s=line_key: self.weigh_item(s))
            scale.pack(side='left', padx=(8, 0))

    def change_qty(self, delta, sku=None):
        if sku is None:
            return
        item = self._find_cart_line(sku)
        if not item:
            return
        self.set_qty(self._cart_line_key(item), round(max(0, item['qty'] + delta), 3))

    def set_qty(self, line_key, qty):
        item = self._find_cart_line(line_key)
        if not item:
            return
        qty = round(max(0, self._number(qty)), 3)
        if qty == 0:
            self.cart.remove(item)
        else:
            item['qty'] = qty
            item['total'] = qty * item['price']
        self.refresh_cart()

    def weigh_item(self, line_key):
        item = self._find_cart_line(line_key)
        if not item:
            return
        unit = item.get('unit', 'kg')
        price = self._number(item.get('price'))
        last_qty = {'value': self._number(item.get('qty'))}
        self._weigh_dialog_open = True
        win = tk.Toplevel(self.root)
        win.title("Tarozi")
        win.configure(bg=self.C('bg_primary'))
        win.transient(self.root)
        win.grab_set()
        win.geometry('760x520')
        win.minsize(660, 460)
        card = tk.Frame(
            win, bg=self.C('bg_secondary'),
            highlightbackground=self.C('border'), highlightthickness=1
        )
        card.pack(fill='both', expand=True, padx=14, pady=14)
        keypad_wrap = tk.Frame(card, bg=self.C('bg_primary'), width=270)
        keypad_wrap.pack(side='right', fill='y', padx=(8, 12), pady=14)
        keypad_wrap.pack_propagate(False)
        left = tk.Frame(card, bg=self.C('bg_secondary'))
        left.pack(side='left', fill='both', expand=True, padx=16, pady=14)
        tk.Label(
            left, text=item['name'], font=ui_font(13, 'bold'),
            bg=self.C('bg_secondary'), fg=self.C('text_primary'),
            wraplength=300, justify='left', anchor='w'
        ).pack(anchor='w', pady=(0, 4))
        tk.Label(
            left, text=f"{price:,.0f} so'm / {unit}",
            font=ui_font(9), bg=self.C('bg_secondary'), fg=self.C('price')
        ).pack(anchor='w')
        tk.Label(
            left, text=f"Tarozi ko'rsatkichi ({unit})", font=ui_font(9),
            bg=self.C('bg_secondary'), fg=self.C('text_secondary')
        ).pack(anchor='w', pady=(8, 0))
        qty_var = tk.StringVar(value=f"{last_qty['value']:g}".replace('.', ','))
        entry = tk.Entry(
            left, textvariable=qty_var, font=ui_font(14, 'bold'), justify='center',
            bg=self.C('input_bg'), fg=self.C('text_primary'),
            insertbackground=self.C('text_primary'), bd=0,
            highlightthickness=1, highlightbackground=self.C('border')
        )
        entry.pack(fill='x', pady=8, ipady=8)
        entry.focus_set()

        result_box = tk.Frame(left, bg=self.C('bg_tertiary'))
        result_box.pack(fill='x', pady=(4, 0))
        kg_lbl = tk.Label(
            result_box, text='', font=ui_font(11, 'bold'),
            bg=self.C('bg_tertiary'), fg=self.C('text_primary'), anchor='w'
        )
        kg_lbl.pack(fill='x', padx=10, pady=(8, 2))
        sum_lbl = tk.Label(
            result_box, text='', font=ui_font(12, 'bold'),
            bg=self.C('bg_tertiary'), fg=self.C('price'), anchor='w'
        )
        sum_lbl.pack(fill='x', padx=10, pady=(0, 8))

        def parse_qty():
            raw = str(qty_var.get() or '').strip().replace(' ', '').replace(',', '.')
            if not raw or raw in {'.', '-'}:
                return last_qty['value']
            try:
                value = float(raw)
            except ValueError:
                return last_qty['value']
            if value < 0:
                return last_qty['value']
            last_qty['value'] = value
            return value

        def refresh_totals(*_args):
            qty = parse_qty()
            kg_lbl.config(text=f"Baliq: {qty:g} {unit}")
            sum_lbl.config(text=f"Summa: {qty * price:,.0f} so'm")

        qty_var.trace_add('write', refresh_totals)
        refresh_totals()

        selected_prep = tk.StringVar(value=item.get('prep_type') or 'oddiy')
        tk.Label(
            left, text="Tayyorlash turi (kg va summa o'zgarmaydi)",
            font=ui_font(9), bg=self.C('bg_secondary'), fg=self.C('text_secondary'),
            anchor='w'
        ).pack(fill='x', pady=(10, 2))
        btn_frame = tk.Frame(left, bg=self.C('bg_secondary'))
        btn_frame.pack(fill='x')

        prep_buttons = {}
        options = ["quruq", "sochniy", "oddiy"]

        def set_prep(opt):
            selected_prep.set(opt)
            for key, btn in prep_buttons.items():
                if key == opt:
                    btn.config(bg=self.C('accent_blue'), fg=self.C('on_accent'))
                else:
                    btn.config(bg=self.C('bg_tertiary'), fg=self.C('text_primary'))

        for opt in options:
            btn = tk.Button(
                btn_frame, text=opt, font=ui_font(10, 'bold'),
                bd=0, cursor='hand2', pady=7, takefocus=0,
                command=lambda o=opt: set_prep(o)
            )
            btn.pack(side='left', expand=True, fill='x', padx=3)
            prep_buttons[opt] = btn

        set_prep(selected_prep.get())

        def close_weigh():
            self._weigh_dialog_open = False
            try:
                win.destroy()
            except tk.TclError:
                pass

        def confirm():
            value = parse_qty()
            if value < 0:
                return
            if value == 0:
                self.cart.remove(item)
            else:
                item['qty'] = round(value, 3)
                item['total'] = item['qty'] * price
                item['weighed'] = True
                item['prep_type'] = selected_prep.get()
            close_weigh()
            self.refresh_cart()

        tk.Button(
            left, text="Tasdiqlash", command=confirm, font=ui_font(11, 'bold'),
            bg=self.C('success'), fg=self.C('on_accent'), bd=0, cursor='hand2',
            pady=9, takefocus=0
        ).pack(fill='x', pady=(16, 0), side='bottom')
        keypad = NumericKeypad(keypad_wrap, self.colors, variable=qty_var, allow_decimal=True)
        keypad.pack()
        keypad.bind_entry(entry, qty_var, allow_decimal=True)
        win.bind('<Return>', lambda _e: confirm())
        win.protocol('WM_DELETE_WINDOW', close_weigh)

    def remove_item(self):
        pass

    def get_printer_list(self):
        printers = list_windows_printers()
        saved = (self.printer_name or '').strip()
        if saved and saved not in printers:
            printers = [saved] + printers
        return printers

    def refresh_printer_combo(self):
        if not hasattr(self, 'printer_combo'):
            return
        current = self.printer_var.get().strip() if hasattr(self, 'printer_var') else ''
        printers = self.get_printer_list()
        if current and current not in printers:
            printers = [current] + printers
        self.printer_combo['values'] = printers
        if current:
            self.printer_var.set(current)
        elif printers:
            self.printer_var.set(printers[0])

    def save_printer_choice(self):
        chosen = self.printer_var.get().strip() if hasattr(self, 'printer_var') else self.printer_name
        self.printer_name = chosen
        self._save_ui()
        messagebox.showinfo("Printer", f"Printer eslab qolindi:\n{chosen or 'Standart'}")

    def _kitchen_name(self):
        return str(self.data.get('restaurant_name') or 'Rem Fish').strip() or 'Rem Fish'

    def _order_number(self):
        number = self.data.get('next_sale_id')
        if number not in (None, ''):
            return number
        return datetime.now().strftime('%H%M')

    def _kitchen_printer(self):
        route = getattr(self, '_kitchen_printer_route', None)
        if route:
            return route
        if hasattr(self, 'printer_var'):
            return self.printer_var.get().strip()
        return self.printer_name

    def print_kitchen_ticket_locally(self):
        """Chekni ofitsiant printeridan chiqaradi. Bekor qilinsa False qaytaradi."""
        if not self.cart:
            return True
        room = self.room_var.get()
        order = {
            'order_id': self._order_number(),
            'sale_id': self._order_number(),
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'room': room,
            'items': [dict(item) for item in self.cart],
        }
        chosen_printer = self._kitchen_printer()
        if is_phone_order(room):
            info = self.ask_customer_phone(room, self._phone_numbers.get(room, {}))
            if not info or not info.get('phone'):
                return False
            self._phone_numbers[room] = info
            order['phone'] = info['phone']
            order['ready_time'] = info.get('ready_time', '')
            # Telefon buyurtmasi: faqat bitta narxsiz oshpaz cheki
            self._print_text_raw(
                build_phone_kitchen_receipt(self._kitchen_name(), order), chosen_printer
            )
            return True
        if is_takeaway(room):
            self._print_text_raw(build_takeaway_customer_ticket(self._kitchen_name(), order), chosen_printer)
        self._print_text_raw(build_kitchen_receipt(self._kitchen_name(), order), chosen_printer)
        return True

    def ask_customer_phone(self, room_name='', initial=''):
        """Telefon buyurtmasi uchun mijoz raqami va tayyor bo'lish vaqti (soat)."""
        pal = dict(self.colors)

        def c(key, fallback):
            return pal.get(key) or fallback

        bg_card = c('bg_secondary', '#202020')
        fg_main = c('text_primary', '#FFFFFF')

        initial_phone = ''
        initial_time = (datetime.now() + timedelta(minutes=30)).strftime('%H:%M')
        if isinstance(initial, dict):
            initial_phone = initial.get('phone', '')
            initial_time = initial.get('ready_time') or initial_time
        elif isinstance(initial, str):
            initial_phone = initial

        win = tk.Toplevel(self.root)
        win.title("Mijoz telefon raqami va tayyor bo'lish vaqti")
        win.configure(bg=c('bg_primary', '#161616'))
        win.transient(self.root)
        win.resizable(True, True)

        screen_w = win.winfo_screenwidth()
        screen_h = win.winfo_screenheight()
        width = max(520, min(780, screen_w - 60))
        height = max(380, min(560, screen_h - 100))
        win.geometry(
            f"{width}x{height}"
            f"+{max(0, (screen_w - width) // 2)}+{max(0, (screen_h - height) // 3)}"
        )
        win.minsize(min(520, width), min(380, height))

        phone_var = tk.StringVar(value=str(initial_phone or ''))
        ready_time_var = tk.StringVar(value=str(initial_time or ''))
        result = {'phone': '', 'ready_time': ''}

        win.rowconfigure(0, weight=1)
        win.columnconfigure(0, weight=1)

        card = tk.Frame(
            win, bg=bg_card,
            highlightbackground=c('border', '#303030'), highlightthickness=1
        )
        card.grid(row=0, column=0, sticky='nsew', padx=12, pady=12)
        card.rowconfigure(0, weight=1)
        card.columnconfigure(0, weight=1, minsize=280)
        card.columnconfigure(1, weight=0)

        left = tk.Frame(card, bg=bg_card)
        left.grid(row=0, column=0, sticky='nsew', padx=(14, 10), pady=14)

        keypad_wrap = tk.Frame(card, bg=c('bg_primary', '#161616'))
        keypad_wrap.grid(row=0, column=1, sticky='n', padx=(0, 14), pady=14)
        try:
            keypad = NumericKeypad(
                keypad_wrap, pal, variable=phone_var, allow_decimal=False, time_key=True
            )
            keypad.pack()
        except Exception:
            keypad = None
            keypad_wrap.grid_remove()

        def confirm(_event=None):
            value = phone_var.get().strip()
            digits = ''.join(ch for ch in value if ch.isdigit())
            if len(digits) < 7:
                messagebox.showwarning(
                    'Telefon', "Telefon raqamini to'liq kiriting (kamida 7 raqam).", parent=win
                )
                return
            result['phone'] = value
            result['ready_time'] = ready_time_var.get().strip()
            win.destroy()

        # Tugmalar pastga biriktiriladi — oyna kichraysa ham ko'rinib turadi
        btn_box = tk.Frame(left, bg=bg_card)
        btn_box.pack(side='bottom', fill='x', pady=(12, 0))
        tk.Button(
            btn_box, text="Bekor qilish", command=win.destroy, font=ui_font(11),
            bg=c('bg_tertiary', '#2a2a2a'), fg=fg_main,
            bd=0, cursor='hand2', padx=14, pady=10
        ).pack(side='left')
        tk.Button(
            btn_box, text="✓ Tasdiqlash", command=confirm, font=ui_font(12, 'bold'),
            bg=c('success', '#4CAF50'), fg=c('on_accent', '#FFFFFF'),
            bd=0, cursor='hand2', pady=10
        ).pack(side='left', fill='x', expand=True, padx=(8, 0))

        tk.Label(
            left, text="Mijoz telefon raqami", font=ui_font(15, 'bold'),
            bg=bg_card, fg=fg_main, anchor='w'
        ).pack(fill='x')
        tk.Label(
            left, text=f"{room_name} — chekda shu raqam va tayyor bo'lish vaqti chiqadi.",
            font=ui_font(9), bg=bg_card, fg=c('text_secondary', '#B0BEC5'),
            anchor='w', justify='left', wraplength=max(220, width - 320)
        ).pack(fill='x', pady=(4, 10))

        entry = tk.Entry(
            left, textvariable=phone_var, font=ui_font(18, 'bold'), justify='center',
            bg=c('input_bg', '#2a2a2a'), fg=fg_main, insertbackground=fg_main, bd=0,
            highlightthickness=1, highlightbackground=c('border', '#303030'),
            highlightcolor=c('accent_blue', '#2196F3')
        )
        entry.pack(fill='x', ipady=8)

        tk.Label(
            left, text="Tayyor bo'lish vaqti (soat):", font=ui_font(11, 'bold'),
            bg=bg_card, fg=fg_main, anchor='w'
        ).pack(fill='x', pady=(12, 2))

        ready_entry = tk.Entry(
            left, textvariable=ready_time_var, font=ui_font(14, 'bold'), justify='center',
            bg=c('input_bg', '#2a2a2a'), fg=fg_main, insertbackground=fg_main, bd=0,
            highlightthickness=1, highlightbackground=c('border', '#303030'),
            highlightcolor=c('accent_blue', '#2196F3')
        )
        ready_entry.pack(fill='x', ipady=6)

        quick_time_frame = tk.Frame(left, bg=bg_card)
        quick_time_frame.pack(fill='x', pady=8)

        def _add_minutes(mins):
            ready_time_var.set((datetime.now() + timedelta(minutes=mins)).strftime('%H:%M'))

        for mins, lbl in ((15, "+15 min"), (30, "+30 min"), (45, "+45 min"), (60, "+1 soat")):
            tk.Button(
                quick_time_frame, text=lbl, command=lambda m=mins: _add_minutes(m),
                font=ui_font(9, 'bold'), bg=c('bg_tertiary', '#2a2a2a'), fg=fg_main,
                bd=0, cursor='hand2', padx=6, pady=6
            ).pack(side='left', expand=True, fill='x', padx=2)

        if keypad is not None:
            keypad.bind_entry(entry, phone_var, allow_decimal=False)
            entry.bind('<FocusIn>', lambda _e: keypad.set_target(phone_var, allow_decimal=False))
            ready_entry.bind(
                '<FocusIn>',
                lambda _e: keypad.set_target(ready_time_var, allow_decimal=False, time_mode=True)
            )

        win.bind('<Return>', confirm)
        win.bind('<Escape>', lambda _e: win.destroy())
        win.update_idletasks()
        win.grab_set()
        entry.focus_set()
        self.root.wait_window(win)
        return result

    def _print_text_raw(self, content, printer_name=None):
        try:
            ok = print_raw_text(content, printer_name, 'Oshpaz cheki')
            if not ok and os.name != 'nt':
                from receipts import as_receipt_doc
                print("=== OSHPAZ CHEKI (TERMINAL) ===")
                print(as_receipt_doc(content).to_text())
            return ok
        except Exception as exc:
            messagebox.showerror('Printer xatosi', str(exc))
            return False

    def send_order(self):
        room = self.room_var.get()
        if not room or not self.cart:
            messagebox.showwarning("Buyurtma", "Xona tanlang va kamida bitta taom kiriting.")
            return

        # Oshpaz cheki faqat shu tugmada chiqadi; savat allaqachon POS da
        if not self.print_kitchen_ticket_locally():
            return

        payload = {
            'action': 'push_order',
            'data': {
                'room': room, 'waiter': self.username, 'password': self.password,
                'items': [dict(item) for item in self.cart]
            }
        }
        if self.client.send_message(payload):
            self.send_button.config(state='disabled')
            self.status_var.set("Oshpaz cheki chiqarilmoqda...")
        else:
            messagebox.showerror("Aloqa", "Oshpaz cheki chiqdi, lekin server bilan aloqa yo'q.")

    def _service_fee_for_room(self, room, items_total):
        """Xonalar uchun xizmat haqi; olib ketish va telefonda 0."""
        if not room or is_takeaway(room) or is_phone_order(room):
            return 0.0, 0.0
        try:
            pct = float((self.data or {}).get('service_fee_pct') or 0)
        except (TypeError, ValueError):
            pct = 0.0
        if pct <= 0:
            return 0.0, 0.0
        fee = round(float(items_total or 0) * (pct / 100.0))
        return fee, pct

    def _bill_items(self):
        if self.cart:
            return [dict(item) for item in self.cart]
        room = self.room_var.get()
        order = (self.data.get('open_orders') or {}).get(room, {})
        return [dict(item) for item in order.get('items', [])]

    def _print_guest_bill(self, room, items):
        items_total = sum(float(item.get('total', 0) or 0) for item in items)
        fee, pct = self._service_fee_for_room(room, items_total)
        grand = items_total + fee
        doc = build_customer_receipt(self._kitchen_name(), {
            'order_id': self._order_number(),
            'sale_id': self._order_number(),
            'room': room,
            'items': items,
            'final_total': grand,
            'total': grand,
            'service_fee': fee,
            'service_fee_pct': pct,
        }, include_payment=False)
        chosen = self.printer_var.get().strip() if hasattr(self, 'printer_var') else self.printer_name
        self._print_text_raw(doc, chosen)

    def request_bill(self):
        room = self.room_var.get()
        items = self._bill_items()
        if not room or not items:
            messagebox.showwarning("Hisob", "Xona tanlang. Avval buyurtma yuboring yoki savatga taom qo'shing.")
            return
        self._print_guest_bill(room, items)
        extra_items = [dict(item) for item in self.cart]
        payload = {
            'action': 'request_bill',
            'data': {
                'room': room, 'waiter': self.username, 'password': self.password,
                'items': extra_items
            }
        }
        if self.client.send_message(payload):
            self.bill_button.config(state='disabled')
            self.status_var.set("Hisob kassaga yuborilmoqda...")
        else:
            messagebox.showerror("Aloqa", "Server bilan aloqa yo'q. Hisob printerga chiqdi.")

    def close(self):
        self.client.stop()
        self.root.destroy()


if __name__ == '__main__':
    root = tk.Tk()
    WaiterApp(root)
    root.mainloop()
