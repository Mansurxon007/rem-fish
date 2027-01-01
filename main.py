# -*- coding: utf-8 -*-
"""
main.py - Rem Fish Ombor Management System
Restored application source code
"""

import base64
import ctypes
import os
import sys
import json
import time
import uuid
import io
import pickle
import tempfile
import socket
import threading
import requests
import traceback
import subprocess
import random
import string
import shutil
from datetime import datetime, timedelta
from dateutil import parser
from collections import defaultdict
import numpy as np

import tkinter as tk
from tkinter import filedialog
import tkinter.font as tkfont
from tkinter import ttk, messagebox, simpledialog, filedialog

import matplotlib
matplotlib.use('TkAgg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

import barcode
from barcode.writer import ImageWriter
from PIL import Image, ImageTk, ImageDraw, ImageFont, ImageWin

from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors as rl_colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

try:
    import win32print
    import win32ui
    import win32con
except ImportError:
    win32print = None
    win32ui = None
    win32con = None

try:
    import server
except ImportError:
    server = None

try:
    _eth_dir = os.path.dirname(os.path.abspath(__file__)) if not getattr(sys, 'frozen', False) else os.path.dirname(sys.executable)
    if _eth_dir not in sys.path:
        sys.path.insert(0, _eth_dir)
    _desktop = os.path.join(os.path.expanduser('~'), 'Desktop')
    if _desktop not in sys.path:
        sys.path.insert(0, _desktop)
    from ethernet_sync import EthernetServer, get_local_ip as _eth_get_local_ip, get_local_ips as _eth_get_local_ips
    _ETHERNET_SYNC_AVAILABLE = True
except Exception:
    _ETHERNET_SYNC_AVAILABLE = False
    _eth_get_local_ips = lambda: []
    _eth_get_local_ip = lambda: 'aniqlanmadi'

from theme import (
    HEADER_MAIN_BG, HEADER_MAIN_FG, HEADER_OTHER_BG, HEADER_OTHER_FG, MAIN_CATEGORIES,
    NumericKeypad, apply_palette_to_widget, build_color_map, configure_ttk,
    load_ui_config, save_ui_config, theme_palette, ui_font
)
from printer_utils import list_windows_printers, print_raw_text
from receipts import (
    COUNTER_SLOT_COUNT, PHONE_NAME, PREVIEW_COLORS, PREVIEW_FONTS, PREVIEW_JUSTIFY,
    TAKEAWAY_NAME, as_receipt_doc, build_customer_receipt, build_kitchen_receipt,
    build_phone_kitchen_receipt, build_test_receipt,
    build_takeaway_customer_ticket, ensure_takeaway_room, is_dine_in_room,
    is_phone_order, is_takeaway, legacy_counter_renames, phone_slot_name,
    takeaway_slot_name,
)

ROOM_CARD_WIDTH = 80
ROOM_CARD_HEIGHT = 68
PINNED_CARD_WIDTH = 110
COUNTER_CARD_WIDTH = 108
HISOBLAR_CARD_WIDTH = 148
HISOBLAR_CARD_HEIGHT = 108
ROOM_CARD_PADX = 3
ROOM_CARD_PADY = 3
ROOMS_SCROLL_BTN_WIDTH = 34
ROOMS_BAR_HEIGHT = (ROOM_CARD_HEIGHT + ROOM_CARD_PADY * 2) * 2 + 4
ROOMS_ROW_HEIGHT = ROOMS_BAR_HEIGHT
HISOBLAR_BAR_HEIGHT = HISOBLAR_CARD_HEIGHT + 36
ROOM_LIMIT = 40
MEASURE_UNITS = ('kg', 'dona', 'litr', 'pors', 'bt')
WEIGH_UNITS = ('kg', 'gr', 'g', 'litr', 'l', 'lt')
SCROLLBAR_WIDTH = 26
SIDEBAR_COLLAPSED = 52
SIDEBAR_EXPANDED = 220
ROLE_LABELS = {
    'admin': 'Admin',
    'kassir': 'Kassir',
    'ofitsiant': 'Ofitsiant',
}
def get_font_path(filename_regular, filename_bold, bold=False):
    """Shrift faylining to'liq yo'lini qaytaradi."""
    filename = filename_bold if bold else filename_regular
    if getattr(sys, 'frozen', False):
        bundle_font = os.path.join(sys._MEIPASS, 'fonts', filename)
        if os.path.exists(bundle_font):
            return bundle_font
        exe_dir = os.path.dirname(sys.executable)
    else:
        exe_dir = os.path.dirname(os.path.abspath(__file__))
    local_font = os.path.join(exe_dir, 'fonts', filename)
    if os.path.exists(local_font):
        return local_font
    win_fonts = os.path.join(os.environ.get('WINDIR', 'C:\\Windows'), 'Fonts')

    fallback_names = [
        filename,
        'arialbd.ttf' if bold else 'arial.ttf',
        'verdanab.ttf' if bold else 'verdana.ttf',
        'tahomabd.ttf' if bold else 'tahoma.ttf',
        'cour.ttf'
    ]
    for fn in fallback_names:
        candidate = os.path.join(win_fonts, fn)
        if os.path.exists(candidate):
            return candidate
    return filename


def get_writable_data_dir():
    """EXE uchun administrator huquqi talab qilmaydigan ma'lumot papkasi (%APPDATA% / %LOCALAPPDATA%)."""
    if os.name == 'nt':
        base = os.environ.get('APPDATA') or os.environ.get('LOCALAPPDATA') or os.path.expanduser('~')
        preferred = os.path.join(base, 'RemFish')
    else:
        preferred = os.path.dirname(os.path.abspath(__file__))
    try:
        os.makedirs(preferred, exist_ok=True)
        probe = os.path.join(preferred, '.write_test')
        with open(probe, 'w', encoding='utf-8') as file:
            file.write('ok')
        os.remove(probe)
        return preferred
    except OSError:
        fallback = os.path.join(os.path.expanduser('~'), 'RemFish')
        os.makedirs(fallback, exist_ok=True)
        return fallback


class AccessoryShopManagementSystem:
    def __init__(self, root):
        self.root = root
        self.root.geometry('1600x950')
        self.root.minsize(960, 600)
        if getattr(sys, 'frozen', False):
            base_path = sys._MEIPASS
        else:
            base_path = os.path.dirname(os.path.abspath(__file__))

        try:
            myappid = 'rem_pro.shop_management.system.v1'
            if os.name == 'nt':
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
            icon_path_ico = os.path.join(base_path, 'my_icon.ico')
            if os.path.exists(icon_path_ico):
                self.root.iconbitmap(icon_path_ico)
        except Exception as e:
            print(f"Icon error: {e}")

        try:
            self.root.attributes('-fullscreen', True)
            self.root.bind('<Escape>', lambda e: self.root.attributes('-fullscreen', False))
        except Exception:
            pass

        self.app_dir = get_writable_data_dir()
        self.config_file = os.path.join(self.app_dir, 'ui_config.json')
        self.theme_mode = 'dark'
        self.colors = theme_palette(self.theme_mode)
        self.data_file = os.path.join(self.app_dir, 'rem_pro_data.pkl')
        self.customer_file = os.path.join(self.app_dir, 'customers.pkl')
        executable_dir = (os.path.dirname(sys.executable) if getattr(sys, 'frozen', False)
                          else os.path.dirname(os.path.abspath(__file__)))
        self.legacy_data_file = os.path.join(executable_dir, 'rem_pro_data.pkl')
        self.products = {}
        self.inventory = {}
        self.sales_history = []
        self.customers = {}
        self.cart = []
        self.suppliers = {}
        self.expenses = []
        self.payments = []
        self.credits = []
        self.arrived_fish = []
        self.cashiers = {
            'admin': {'password': '4321', 'role': 'admin'},
            'ofitsiant': {'password': '1234', 'role': 'ofitsiant'}
        }
        self.rooms = ensure_takeaway_room([f'Xona {i}' for i in range(1, 6)])
        self.open_orders = {}
        self.kitchen_tickets = []
        self.product_images = {}
        self._photo_cache = {}
        self.service_fee_pct = 0.0
        self.hide_kitchen_check_button = False
        self.product_images_nav_enabled = False
        self._sidebar_expanded = False
        self._sidebar_pinned = False
        self._sidebar_collapse_job = None
        
        self.receipt_printer_name = ''
        self.printer_name_var = tk.StringVar(value=self.receipt_printer_name)
        self.barcode_printer_name = ''
        self.barcode_printer_name_var = tk.StringVar(value=self.barcode_printer_name)
        
        self.next_sale_id = 1
        self.custom_program_name = 'Rem Fish Oshxonasi'
        self.custom_receipt_name = tk.StringVar(value=self.custom_program_name)
        
        self.inventory_password = '4321'
        self.settings_password = '4321'
        self.cashier_report_password = '4321'
        self.remote_server_url = tk.StringVar()

        self.load_config()
        self.root.title(self.custom_program_name)
        self.root.configure(bg=self.colors['bg_primary'])

        self.pos_instances = {
            i: {
                'cart': [],
                'room_name': self.rooms[i - 1] if i <= len(self.rooms) else f'Xona {i}',
                'print_check_var': tk.BooleanVar(value=True)
            }
            for i in range(1, 21)
        }
        self.active_pos_index = 1
        self.current_sale_data = {}
        self.pending_bills = []
        self._bill_confirm_win = None
        self._bill_confirm_room = None
        self._pos_bar_mode = 'rooms'
        self._pos_counter_kind = None

        self.expense_period = tk.StringVar(value='Barchasi')
        self.payment_period = tk.StringVar(value='Barchasi')
        self.credit_period = tk.StringVar(value='Barchasi')
        self.report_period = tk.StringVar(value='Barchasi')
        self.prod_cat_var = tk.StringVar()

        self.load_data()
        self.load_product_categories()

        self.flask_process = None
        self.is_syncing_to_server = False
        self.ethernet_server = None
        self.current_role = 'admin'
        self.current_user = 'admin'

        self.setup_modern_ui()
        self.setup_keyboard_shortcuts()

        self.last_local_change_time = 0
        self.last_confirmed_server_timestamp = 0
        self.sync_lock = threading.Lock()

    @staticmethod
    def _number(value, default=0.0):
        try:
            if isinstance(value, str):
                value = value.strip().replace(' ', '').replace(',', '.')
            return float(value or 0)
        except (TypeError, ValueError):
            return float(default)

    @staticmethod
    def _record_date(record):
        value = str(record.get('date', record.get('added_date', '')))
        try:
            return parser.parse(value)
        except (TypeError, ValueError, OverflowError):
            return datetime.min

    def _sale_total(self, sale):
        return self._number(sale.get('final_total', sale.get('total', 0)))

    def _sale_service_fee(self, sale):
        return self._number(sale.get('service_fee', 0))

    def _period_records(self, records, period):
        now = datetime.now()
        period = period or 'Barchasi'
        if period in ('Barchasi', 'Hammasi'):
            return list(records)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        if period == 'Bu Hafta':
            start -= timedelta(days=start.weekday())
        elif period == 'Bu Oy':
            start = start.replace(day=1)
        return [row for row in records if start <= self._record_date(row) <= now]

    def normalize_data(self):
        """Migrate old pickle shapes in-place without discarding unknown fields."""
        normalized_inventory = {}
        source_inventory = self.inventory if isinstance(self.inventory, dict) else {}
        for raw_sku, raw in source_inventory.items():
            item = dict(raw) if isinstance(raw, dict) else {}
            sku = str(item.get('sku', raw_sku)).strip()
            if not sku:
                continue
            item.update({
                'sku': sku,
                'name': item.get('name', item.get('product_name', "Noma'lum")),
                'quantity': self._number(item.get('quantity', item.get('qty', item.get('stock', 0)))),
                'unit': item.get('unit') or 'dona',
                'min_stock': self._number(item.get('min_stock', item.get('minimum', 5)), 5),
                'cost_price': self._number(item.get('cost_price', item.get('purchase_price', item.get('cost', 0)))),
                'selling_price': self._number(item.get('selling_price', item.get('price', 0))),
                'supplier': item.get('supplier', ''),
                'category': item.get('category', ''),
                'expiry_date': item.get('expiry_date', '')
            })
            normalized_inventory[sku] = item
        self.inventory = normalized_inventory

        self.sales_history = self.sales_history if isinstance(self.sales_history, list) else []
        for index, sale in enumerate(self.sales_history, 1):
            if not isinstance(sale, dict):
                self.sales_history[index - 1] = sale = {}
            total = self._number(sale.get('total', sum(
                self._number(i.get('total', self._number(i.get('qty')) * self._number(i.get('price'))))
                for i in sale.get('items', []) if isinstance(i, dict)
            )))
            discount = self._number(sale.get('discount', 0))
            final_total = self._number(sale.get('final_total', max(0, total - discount)))
            payment_type = str(sale.get('payment_type', 'Naqd')).title()
            if payment_type.lower() == 'naqd':
                payment_type = 'Naqd'
            sale.update({
                'sale_id': sale.get('sale_id', index), 'total': total,
                'discount': discount, 'final_total': final_total,
                'payment_type': payment_type,
                'cash_amount': self._number(sale.get('cash_amount', final_total if payment_type == 'Naqd' else 0)),
                'card_amount': self._number(sale.get('card_amount', final_total if payment_type == 'Plastik' else 0)),
                'credit_amount': self._number(sale.get('credit_amount', final_total if payment_type == 'Nasiya' else 0)),
                'customer_phone': sale.get('customer_phone', sale.get('customer', '')),
                'returns': sale.get('returns', [])
            })
            for item in sale.get('items', []):
                if isinstance(item, dict):
                    item['cost_price'] = self._number(item.get(
                        'cost_price', self.inventory.get(str(item.get('sku')), {}).get('cost_price', 0)
                    ))

        source_customers = self.customers if isinstance(self.customers, dict) else {}
        normalized_customers = {}
        for key, raw in source_customers.items():
            customer = dict(raw) if isinstance(raw, dict) else {'name': str(raw)}
            phone = str(customer.get('phone', key)).strip()
            customer.update({
                'phone': phone, 'name': customer.get('name', phone),
                'purchases': customer.get('purchases', customer.get('history', [])) or [],
                'payment_history': customer.get('payment_history', []) or [],
                'total_spent': self._number(customer.get('total_spent', 0)),
                'debt': self._number(customer.get('debt', 0)),
                'added_date': customer.get('added_date', datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
                'note': customer.get('note', '')
            })
            normalized_customers[phone] = customer
        self.customers = normalized_customers
        self.recalculate_customer_debts()

        self.arrived_fish = self.arrived_fish if isinstance(self.arrived_fish, list) else []
        for index, raw in enumerate(self.arrived_fish):
            if not isinstance(raw, dict):
                self.arrived_fish[index] = raw = {}
            quantity = self._number(raw.get('quantity', raw.get('weight', 0)))
            cleaned = raw.get('cleaned_history', []) or []
            waste = raw.get('waste_history', []) or []
            processed = sum(self._number(x.get('quantity')) for x in cleaned + waste if isinstance(x, dict))
            raw.update({
                'batch_id': str(raw.get('batch_id') or uuid.uuid4()),
                'sku': str(raw.get('sku') or f"FISH-{index + 1:04d}"),
                'name': raw.get('name', raw.get('fish_name', "Noma'lum baliq")),
                'quantity': quantity,
                'remaining_quantity': self._number(raw.get('remaining_quantity', max(0, quantity - processed))),
                'unit': 'kg',
                'cost_price': self._number(raw.get('cost_price', raw.get('price', 0))),
                'selling_price': self._number(raw.get('selling_price', 0)),
                'supplier': raw.get('supplier', ''),
                'cleaned_history': cleaned, 'waste_history': waste,
                'date': raw.get('date', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
            })

        self.expenses = self.expenses if isinstance(self.expenses, list) else []
        self.payments = self.payments if isinstance(self.payments, list) else []
        self.credits = self.credits if isinstance(self.credits, list) else []
        self.suppliers = self.suppliers if isinstance(self.suppliers, dict) else {}
        self.next_sale_id = max(
            int(self._number(getattr(self, 'next_sale_id', 1), 1)),
            max((int(self._number(x.get('sale_id'))) for x in self.sales_history), default=0) + 1
        )
        old_rooms = list(self.rooms) if isinstance(self.rooms, list) else []
        carts_by_name = {}
        for index, data in self.pos_instances.items():
            try:
                index = int(index)
            except (TypeError, ValueError):
                continue
            name = data.get('room_name')
            if not name and 1 <= index <= len(old_rooms):
                name = old_rooms[index - 1]
            if name:
                carts_by_name[name] = list(data.get('cart') or [])
        renames = legacy_counter_renames(old_rooms)
        for old_name, new_name in renames.items():
            if old_name in self.open_orders and new_name not in self.open_orders:
                order = self.open_orders.pop(old_name)
                if isinstance(order, dict):
                    order['room'] = new_name
                self.open_orders[new_name] = order
            if old_name in carts_by_name and new_name not in carts_by_name:
                carts_by_name[new_name] = carts_by_name.pop(old_name)
        self.rooms = ensure_takeaway_room(old_rooms)
        for index, name in enumerate(self.rooms, 1):
            slot = self.pos_instances.setdefault(index, {
                'cart': [],
                'print_check_var': tk.BooleanVar(value=True),
            })
            slot['room_name'] = name
            if name in carts_by_name:
                slot['cart'] = carts_by_name[name]

    def setup_keyboard_shortcuts(self):
        """Setup keyboard shortcuts for quick navigation"""
        for i in range(1, 10):
            idx = i
            self.root.bind(f'<Alt-Key-{i}>', lambda e, index=idx: self.switch_tab_by_index(index))
        self.root.bind('<Alt-f>', lambda e: self.toggle_fullscreen())
        self.root.bind('<Escape>', lambda e: self.exit_fullscreen())

    def switch_tab_by_index(self, index):
        """Switch to a tab by numeric index"""
        if hasattr(self, 'notebook') and self.notebook:
            try:
                if index < self.notebook.index('end'):
                    self.notebook.select(index)
            except Exception:
                pass

    def toggle_fullscreen(self):
        """Toggle fullscreen mode"""
        try:
            current = self.root.attributes('-fullscreen')
            self.root.attributes('-fullscreen', not current)
        except Exception as e:
            print(f"Error toggling fullscreen: {e}")

    def exit_fullscreen(self):
        """Exit fullscreen mode"""
        try:
            self.root.attributes('-fullscreen', False)
        except Exception as e:
            print(f"Error exiting fullscreen: {e}")

    def set_appwindow(self, root):
        if os.name == 'nt':
            GWL_EXSTYLE = -20
            WS_EX_APPWINDOW = 0x00040000
            WS_EX_TOOLWINDOW = 0x00000080
            hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
            style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            style = style & ~WS_EX_TOOLWINDOW
            style = style | WS_EX_APPWINDOW
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
            root.withdraw()
            root.after(10, root.deiconify)

    def setup_modern_ui(self):
        self.configure_ttk_styles()
        main_container = tk.Frame(self.root, bg=self.colors['bg_primary'])
        main_container.pack(fill='both', expand=True)

        self.create_top_bar(main_container)

        content_container = tk.Frame(main_container, bg=self.colors['bg_primary'])
        content_container.pack(fill='both', expand=True)

        self.sidebar_container = content_container
        self.create_sidebar(self.sidebar_container)

        self.content_frame = tk.Frame(content_container, bg=self.colors['bg_primary'])
        self.content_frame.pack(side='left', fill='both', expand=True, padx=10, pady=10)
        self.content_frame.update_idletasks()

        self.pages = {}
        self.current_page = None
        self.page_creators = {
            'dashboard': self.create_dashboard_page,
            'pos': self.create_multi_pos_page,
            'hisoblar': self.create_hisoblar_page,
            'arrived_fish': self.create_arrived_fish_page,
            'products': self.create_products_page,
            'product_images': self.create_product_images_page,
            'inventory': self.create_inventory_page,
            'customers': self.create_customers_page,
            'reports': self.create_reports_page,
            'others': self.create_others_page,
            'receipts': self.create_receipts_page,
            'settings': self.create_settings_page,
            'low_stock_report': self.create_low_stock_report_page,
            'cashiers_report': getattr(self, 'create_cashiers_report_page', lambda: None)
        }

        self.server_socket = None
        self.client_sockets = []
        self.is_server = False
        self.server_thread = None
        self.is_connected_to_server = False
        self.server_host = None
        self.server_port = None

        self.show_login_dialog()
        self.save_data()
        self.start_auto_sync()
        self.start_ethernet_server()

    def configure_ttk_styles(self):
        configure_ttk(self.colors)

    def apply_theme(self, mode=None, persist=True):
        old_colors = dict(self.colors)
        if mode in ('light', 'dark'):
            self.theme_mode = mode
        self.colors = theme_palette(self.theme_mode)
        self.root.configure(bg=self.colors['bg_primary'])
        configure_ttk(self.colors)
        apply_palette_to_widget(self.root, build_color_map(old_colors, self.colors))
        self._refresh_chrome_theme()
        if hasattr(self, 'theme_status_var'):
            self.theme_status_var.set(
                "Hozir: oq rejim" if self.theme_mode == 'light' else "Hozir: tungi rejim"
            )
        if hasattr(self, 'settings_theme_button') and self.settings_theme_button.winfo_exists():
            self.settings_theme_button.config(
                text="Tungi rejimga qaytish" if self.theme_mode == 'light' else "Oq rejimni yoqish"
            )
        if persist:
            self.save_config()

    def toggle_theme(self):
        self.apply_theme('light' if self.theme_mode != 'light' else 'dark')

    def _theme_button_text(self):
        return "Oq rejim" if self.theme_mode != 'light' else "Tungi rejim"

    def _refresh_chrome_theme(self):
        if hasattr(self, 'theme_button') and self.theme_button.winfo_exists():
            self.theme_button.config(
                text=self._theme_button_text(),
                bg=self.colors['bg_tertiary'],
                fg=self.colors['text_primary'],
                activebackground=self.colors['hover'],
                activeforeground=self.colors['text_primary']
            )
        if hasattr(self, 'eth_status_label') and self.eth_status_label.winfo_exists():
            self.eth_status_label.config(
                bg=self.colors['topbar'], fg=self.colors['success']
            )
        page = getattr(self, 'current_page', None)
        for name, item in getattr(self, 'sidebar_buttons', {}).items():
            selected = name == page
            btn = item[0]
            color_key = item[1]
            accent = self.colors.get(color_key, self.colors['accent_blue'])
            if len(item) >= 4:
                btn_frame = item[2]
                indicator = item[3]
                if selected:
                    btn_frame.config(bg=self.colors['hover'])
                    btn.config(bg=self.colors['hover'], fg=accent,
                               font=ui_font(10, 'bold'),
                               activebackground=self.colors['hover'],
                               activeforeground=accent)
                    indicator.config(bg=accent)
                else:
                    btn_frame.config(bg=self.colors['sidebar'])
                    btn.config(bg=self.colors['sidebar'], fg=self.colors['text_primary'],
                               font=ui_font(10),
                               activebackground=self.colors['hover'],
                               activeforeground=self.colors['text_primary'])
                    indicator.config(bg=self.colors['sidebar'])
            else:
                btn.config(
                    bg=accent if selected else self.colors['sidebar'],
                    fg=self.colors['on_accent'] if selected else self.colors['text_primary'],
                    activebackground=self.colors['hover'],
                    activeforeground=self.colors['text_primary']
                )
        self.update_room_button_colors()

    def page_header(self, parent, icon, title, subtitle=None):
        header = tk.Frame(parent, bg=self.colors['bg_primary'])
        header.pack(fill='x', padx=14, pady=(12, 14))
        full_title = f"{icon}  {title}" if icon else title
        if subtitle:
            if subtitle.startswith('('):
                full_title = f"{full_title} {subtitle}"
            else:
                full_title = f"{full_title} ({subtitle})"
        tk.Label(
            header, text=full_title, font=ui_font(18, 'bold'),
            bg=self.colors['bg_primary'], fg=self.colors['text_primary'], anchor='w'
        ).pack(side='left', anchor='w')
        return header

    def _qty_step(self, unit):
        unit = str(unit or 'dona').strip().lower()
        if unit in ('kg', 'litr', 'l', 'lt', 'gr', 'g'):
            return 0.1
        return 1.0

    def _soft_entry(self, parent, textvariable=None, width=12, **pack):
        entry = tk.Entry(
            parent, textvariable=textvariable, font=ui_font(11), width=width,
            bg=self.colors['input_bg'], fg=self.colors['text_primary'],
            insertbackground=self.colors['text_primary'], bd=0,
            highlightthickness=1, highlightbackground=self.colors['border'],
            highlightcolor=self.colors['accent_blue'], relief='flat'
        )
        if pack:
            entry.pack(**pack)
        return entry

    def _action_button(self, parent, text, bg_key, command, font_size=11, **pack):
        button = tk.Button(
            parent, text=text, command=command, font=ui_font(font_size, 'bold'),
            bg=self.colors[bg_key], fg=self.colors['on_accent'],
            activebackground=self.colors[bg_key], activeforeground=self.colors['on_accent'],
            bd=0, cursor='hand2', padx=12, pady=8
        )
        if pack:
            button.pack(**pack)
        return button

    def _qty_button(self, parent, text, command, accent=False):
        bg = self.colors['success'] if accent else self.colors['bg_tertiary']
        fg = self.colors['on_accent'] if accent else self.colors['text_primary']
        return tk.Button(
            parent, text=text, command=command, font=ui_font(13, 'bold'),
            bg=bg, fg=fg, activebackground=bg, activeforeground=fg,
            bd=0, cursor='hand2', width=3, pady=2
        )

    def _all_categories(self):
        names = []
        seen = set()
        for category in self.products.keys():
            text = str(category or '').strip()
            key = text.lower()
            if text and key not in seen:
                seen.add(key)
                names.append(text)
        for item in self.inventory.values():
            text = str(item.get('category') or '').strip()
            key = text.lower()
            if text and key not in seen:
                seen.add(key)
                names.append(text)
        return names

    def _refresh_category_combos(self):
        values = self._all_categories()
        for combo in (
            getattr(self, 'inv_category_combo', None),
            getattr(self, 'prod_category_combo', None),
        ):
            if combo is None:
                continue
            try:
                combo.config(values=values)
            except tk.TclError:
                pass

    def _find_any_by_sku(self, sku):
        sku = str(sku or '').strip()
        if not sku:
            return None
        if sku in self.inventory:
            item = self.inventory[sku]
            return {
                'sku': sku,
                'name': item.get('name', ''),
                'category': item.get('category', ''),
                'unit': item.get('unit', 'dona'),
                'cost_price': item.get('cost_price', ''),
                'selling_price': item.get('selling_price', ''),
                'min_stock': item.get('min_stock', 5),
                'supplier': item.get('supplier', ''),
                'expiry_date': item.get('expiry_date', ''),
                'price': item.get('selling_price', 0),
                'source': 'inventory',
            }
        for category, items in self.products.items():
            for item in items:
                if str(item.get('sku', '')).strip() == sku:
                    return {
                        'sku': sku,
                        'name': item.get('name', ''),
                        'category': category,
                        'unit': item.get('unit', 'dona'),
                        'price': item.get('price', 0),
                        'selling_price': item.get('price', 0),
                        'source': 'menu',
                    }
        for fish in getattr(self, 'arrived_fish', []) or []:
            if str(fish.get('sku', '')).strip() == sku:
                return {
                    'sku': sku,
                    'name': fish.get('name', ''),
                    'category': fish.get('category', 'Baliq'),
                    'unit': 'kg',
                    'cost_price': fish.get('cost_price', 0),
                    'selling_price': fish.get('selling_price', 0),
                    'min_stock': fish.get('min_stock', 10),
                    'price': fish.get('selling_price', 0),
                    'source': 'fish',
                }
        return None

    def _images_dir(self):
        path = os.path.join(self.app_dir, 'product_images')
        os.makedirs(path, exist_ok=True)
        return path

    def _product_image_path(self, sku):
        sku = str(sku or '').strip()
        if not sku:
            return ''
        mapping = getattr(self, 'product_images', {}) or {}
        stored = mapping.get(sku)
        if stored is None:
            stored = mapping.get(str(sku))
        if stored is None:
            for key, value in mapping.items():
                if str(key) == sku:
                    stored = value
                    break
        if stored:
            path = stored if os.path.isabs(stored) else os.path.join(self._images_dir(), stored)
            if os.path.exists(path):
                return path
        for ext in ('.jpg', '.jpeg', '.png', '.gif', '.webp'):
            path = os.path.join(self._images_dir(), sku + ext)
            if os.path.exists(path):
                return path
        return ''

    def _load_product_photo(self, sku, size=88):
        path = self._product_image_path(sku)
        if not path:
            return None
        cache = getattr(self, '_photo_cache', None)
        if cache is None:
            self._photo_cache = cache = {}
        try:
            stamp = os.path.getmtime(path)
        except OSError:
            return None
        key = (str(sku), int(size), stamp)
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

    def _save_product_image_file(self, sku, source_path):
        sku = str(sku or '').strip()
        if not sku or not source_path:
            return False
        try:
            resample = getattr(getattr(Image, 'Resampling', Image), 'LANCZOS', Image.LANCZOS)
            image = Image.open(source_path).convert('RGB')
            image.thumbnail((256, 256), resample)
            square = Image.new('RGB', (256, 256), (24, 24, 24))
            square.paste(image, ((256 - image.width) // 2, (256 - image.height) // 2))
            filename = f'{sku}.jpg'
            dest = os.path.join(self._images_dir(), filename)
            square.save(dest, 'JPEG', quality=78)
            self.product_images[sku] = filename
            self._photo_cache = {
                key: value for key, value in getattr(self, '_photo_cache', {}).items()
                if key[0] != sku
            }
            self.save_data()
            return True
        except Exception as exc:
            messagebox.showerror('Rasm', str(exc))
            return False

    def _forget_product_photos(self, sku):
        sku = str(sku or '').strip()
        cache = getattr(self, '_photo_cache', None) or {}
        self._photo_cache = {
            key: value for key, value in cache.items()
            if str(key[0]) != sku
        }

    def _pop_product_image_entry(self, sku):
        sku = str(sku or '').strip()
        mapping = getattr(self, 'product_images', None)
        if not isinstance(mapping, dict):
            self.product_images = {}
            return
        for key in list(mapping.keys()):
            if str(key) == sku:
                mapping.pop(key, None)

    def delete_product_image(self, sku):
        sku = str(sku or '').strip()
        if not sku:
            return
        path = self._product_image_path(sku)
        mapping = getattr(self, 'product_images', {}) or {}
        has_entry = any(str(key) == sku for key in mapping)
        if not path and not has_entry:
            messagebox.showinfo('Rasm', "Bu mahsulotda o'chiriladigan rasm yo'q.")
            return
        if not messagebox.askyesno(
            "Tasdiqlash",
            "Bu mahsulot rasmini o'chirishni xohlaysizmi?",
            icon='warning'
        ):
            return
        self._forget_product_photos(sku)
        self._pop_product_image_entry(sku)
        removed = False
        paths = []
        if path:
            paths.append(path)
        for ext in ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'):
            paths.append(os.path.join(self._images_dir(), sku + ext))
        seen = set()
        for item in paths:
            if not item or item in seen:
                continue
            seen.add(item)
            try:
                if os.path.isfile(item):
                    os.remove(item)
                    removed = True
            except OSError:
                pass
        self.save_data()
        self.refresh_product_images_grid()
        self.refresh_pos_product_lists()
        self.broadcast_data_to_clients()
        if removed or not self._product_image_path(sku):
            messagebox.showinfo('Rasm', "Rasm o'chirildi.")
        else:
            messagebox.showerror('Rasm', "Rasm faylini o'chirishning iloji bo'lmadi.")

    def _product_images_payload(self):
        payload = {}
        for sku in set(list(self.inventory.keys()) + [
            str(item.get('sku', '')) for items in self.products.values() for item in items
        ]):
            path = self._product_image_path(sku)
            if not path:
                continue
            try:
                with open(path, 'rb') as handle:
                    payload[str(sku)] = base64.b64encode(handle.read()).decode('ascii')
            except OSError:
                pass
        return payload

    def _iter_sellable_products(self, needle=''):
        needle = (needle or '').strip().lower()
        seen = set()
        for sku, data in self.inventory.items():
            name = data.get('name', "Noma'lum")
            if needle and needle not in name.lower() and needle not in str(sku).lower():
                continue
            seen.add(str(sku))
            yield (
                str(sku), name,
                float(data.get('selling_price', data.get('price', 0)) or 0),
                data.get('unit', 'dona'),
                data.get('category') or 'Ombor',
            )
        for category, items in self.products.items():
            for data in items:
                sku = str(data.get('sku', ''))
                name = data.get('name', "Noma'lum")
                if not sku or sku in seen:
                    continue
                if needle and needle not in name.lower() and needle not in sku.lower():
                    continue
                seen.add(sku)
                yield (sku, name, float(data.get('price', 0) or 0), data.get('unit', 'dona'), category or 'Menyu')

    def _make_rooms_scroll(self, parent):
        """Chapda mahkam Olib ketish/Telefon, o'ngda 2 qatorli gorizontal scroll."""
        bg = self.colors['bg_primary']
        wrap = tk.Frame(parent, bg=bg)

        v_btn_bar = tk.Frame(wrap, bg=bg, width=ROOMS_SCROLL_BTN_WIDTH)
        v_btn_bar.pack(side='right', fill='y', padx=(4, 0), pady=2)
        v_btn_bar.pack_propagate(False)

        left_btn = tk.Button(
            v_btn_bar, text="◀", font=ui_font(12, 'bold'),
            bg=self.colors['bg_tertiary'], fg=self.colors['text_primary'],
            bd=0, cursor='hand2'
        )
        left_btn.pack(side='top', fill='both', expand=True, pady=(0, 2))

        right_btn = tk.Button(
            v_btn_bar, text="▶", font=ui_font(12, 'bold'),
            bg=self.colors['bg_tertiary'], fg=self.colors['text_primary'],
            bd=0, cursor='hand2'
        )
        right_btn.pack(side='bottom', fill='both', expand=True, pady=(2, 0))

        pinned = tk.Frame(wrap, bg=bg, width=PINNED_CARD_WIDTH + ROOM_CARD_PADX * 2)
        pinned.pack(side='left', fill='y')
        pinned.pack_propagate(False)

        canvas = tk.Canvas(wrap, bg=bg, highlightthickness=0, bd=0)
        canvas.pack(side='left', fill='both', expand=True)
        inner = tk.Frame(canvas, bg=bg)
        row1 = tk.Frame(inner, bg=bg)
        row2 = tk.Frame(inner, bg=bg)
        row1.pack(side='top', anchor='w')
        row2.pack(side='top', anchor='w')
        window_id = canvas.create_window((0, 0), window=inner, anchor='nw')

        left_btn.config(command=lambda: canvas.xview_scroll(-3, 'units'))
        right_btn.config(command=lambda: canvas.xview_scroll(3, 'units'))
        canvas.configure(xscrollincrement=ROOM_CARD_WIDTH + ROOM_CARD_PADX * 2)

        syncing = {'on': False}

        def _sync(_event=None):
            if syncing['on']:
                return
            syncing['on'] = True
            try:
                canvas.update_idletasks()
                cw = max(int(canvas.winfo_width()), 1)
                r1w = max(int(row1.winfo_reqwidth()), 1)
                r2w = max(int(row2.winfo_reqwidth()), 1)
                iw = max(r1w, r2w, 1)
                ih = max(int(inner.winfo_reqheight()), (ROOM_CARD_HEIGHT + ROOM_CARD_PADY * 2) * 2)
                canvas.itemconfigure(window_id, width=iw, height=ih)
                canvas.configure(scrollregion=(0, 0, max(iw, cw), ih))
                if iw <= cw + 2:
                    canvas.xview_moveto(0)
            finally:
                syncing['on'] = False

        inner.bind('<Configure>', _sync)
        canvas.bind('<Configure>', _sync)
        row1.bind('<Configure>', _sync)
        row2.bind('<Configure>', _sync)
        wrap._scroll_canvas = canvas
        wrap._scroll_inner = inner
        wrap._force_x_scroll = True
        inner._scroll_canvas = canvas
        inner._scroll_inner = inner
        inner._force_x_scroll = True
        canvas._scroll_canvas = canvas
        canvas._scroll_inner = inner
        canvas._force_x_scroll = True
        self.rooms_pinned_frame = pinned
        self.rooms_row1_frame = row1
        self.rooms_row2_frame = row2
        self._rooms_scroll_sync = _sync
        self._ensure_global_wheel()
        return wrap, inner, canvas

    def _make_scroll_area(self, parent, bg, hide_scrollbars=False, y_buttons=False):
        """Viewport kichik bo'lsa vertikal va gorizontal scroll ochiladi."""
        wrap = tk.Frame(parent, bg=bg)
        canvas = tk.Canvas(wrap, bg=bg, highlightthickness=0, bd=0)
        vbar = tk.Scrollbar(wrap, orient='vertical', command=canvas.yview, width=SCROLLBAR_WIDTH)
        hbar = tk.Scrollbar(wrap, orient='horizontal', command=canvas.xview, width=SCROLLBAR_WIDTH)
        inner = tk.Frame(canvas, bg=bg)
        window_id = canvas.create_window((0, 0), window=inner, anchor='nw')
        syncing = {'on': False}

        def _sync(_event=None):
            if syncing['on']:
                return
            syncing['on'] = True
            try:
                canvas.update_idletasks()
                cw = max(int(canvas.winfo_width()), 1)
                ch = max(int(canvas.winfo_height()), 1)
                iw = max(int(inner.winfo_reqwidth()), 1)
                ih = max(int(inner.winfo_reqheight()), 1)
                fit_width = bool(y_buttons or getattr(wrap, '_fit_width', False))
                mapped = canvas.winfo_ismapped() and cw > 20
                if mapped and (fit_width or not getattr(self, '_sidebar_expanded', True)):
                    tw = cw
                else:
                    tw = max(cw, iw) if mapped else iw
                # Balandlikni canvasga cho'zmaslik — aks holda overflow yo'qoladi
                # va vertikal scroll tugmalari hech qachon chiqmaydi.
                canvas.itemconfigure(window_id, width=tw, height=ih)
                canvas.configure(scrollregion=(0, 0, tw, ih))
                show_v = (not hide_scrollbars) and (not y_buttons) and ih > ch + 2
                if show_v:
                    vbar.grid()
                else:
                    vbar.grid_remove()
                    if ih <= ch + 2:
                        canvas.yview_moveto(0)
                if (not hide_scrollbars) and (not y_buttons) and (not fit_width) and iw > cw + 2:
                    hbar.grid()
                else:
                    hbar.grid_remove()
                    if iw <= cw + 2:
                        canvas.xview_moveto(0)
            finally:
                syncing['on'] = False

        inner.bind('<Configure>', _sync)
        canvas.bind('<Configure>', _sync)
        canvas.configure(yscrollcommand=vbar.set, xscrollcommand=hbar.set)
        if y_buttons:
            canvas.configure(yscrollincrement=48)
        wrap.grid_rowconfigure(0, weight=1)
        wrap.grid_columnconfigure(0, weight=1)
        canvas.grid(row=0, column=0, sticky='nsew')
        vbar.grid(row=0, column=1, sticky='ns')
        hbar.grid(row=1, column=0, sticky='ew')
        vbar.grid_remove()
        hbar.grid_remove()
        if y_buttons:
            btn_bar = tk.Frame(wrap, bg=bg, width=ROOMS_SCROLL_BTN_WIDTH)
            btn_bar.grid(row=0, column=2, sticky='ns', padx=(4, 0))
            btn_bar.grid_propagate(False)
            tk.Button(
                btn_bar, text="▲", font=ui_font(12, 'bold'),
                bg=self.colors['bg_tertiary'], fg=self.colors['text_primary'],
                bd=0, cursor='hand2',
                command=lambda: canvas.yview_scroll(-3, 'units')
            ).pack(side='top', fill='both', expand=True, pady=(0, 2))
            tk.Button(
                btn_bar, text="▼", font=ui_font(12, 'bold'),
                bg=self.colors['bg_tertiary'], fg=self.colors['text_primary'],
                bd=0, cursor='hand2',
                command=lambda: canvas.yview_scroll(3, 'units')
            ).pack(side='bottom', fill='both', expand=True, pady=(2, 0))
        wrap._scroll_canvas = canvas
        wrap._scroll_inner = inner
        wrap._scroll_sync = _sync
        self._ensure_global_wheel()
        return wrap, inner, canvas

    def _ensure_global_wheel(self):
        if getattr(self, '_wheel_bound', False):
            return
        self._wheel_bound = True
        self.root.bind_all('<MouseWheel>', self._on_mousewheel, add='+')
        self.root.bind_all('<Button-4>', self._on_mousewheel, add='+')
        self.root.bind_all('<Button-5>', self._on_mousewheel, add='+')

    def _on_mousewheel(self, event):
        widget = getattr(event, 'widget', None)
        if isinstance(widget, str):
            try:
                widget = self.root.nametowidget(widget)
            except Exception:
                return
        step = -1 if event.num == 4 or getattr(event, 'delta', 0) > 0 else 1
        current = widget
        while current is not None:
            try:
                cls = current.winfo_class()
            except tk.TclError:
                break
            if cls in ('Treeview', 'Listbox', 'Text'):
                try:
                    if getattr(event, 'state', 0) & 0x0001:
                        current.xview_scroll(step, 'units')
                    else:
                        current.yview_scroll(step, 'units')
                    return 'break'
                except tk.TclError:
                    return
            canvas = getattr(current, '_scroll_canvas', None)
            inner = getattr(current, '_scroll_inner', None)
            if canvas is not None and inner is not None:
                shift = bool(getattr(event, 'state', 0) & 0x0001)
                can_y = inner.winfo_reqheight() > canvas.winfo_height() + 2
                can_x = inner.winfo_reqwidth() > canvas.winfo_width() + 2
                force_x = bool(
                    getattr(current, '_force_x_scroll', False)
                    or getattr(canvas, '_force_x_scroll', False)
                    or getattr(inner, '_force_x_scroll', False)
                )
                if not can_y and not can_x and not force_x:
                    current = getattr(current, 'master', None)
                    continue
                if force_x or shift or (can_x and not can_y):
                    canvas.xview_scroll(step, 'units')
                else:
                    canvas.yview_scroll(step, 'units')
                return 'break'
            current = getattr(current, 'master', None)

    def _page_shell(self, name, y_buttons=False, fit_width=False):
        page = tk.Frame(self.content_frame, bg=self.colors['bg_primary'])
        self.pages[name] = page
        wrap, inner, _canvas = self._make_scroll_area(
            page, self.colors['bg_primary'], y_buttons=y_buttons
        )
        if fit_width or y_buttons:
            wrap._fit_width = True
        wrap.pack(fill='both', expand=True)
        return page, inner

    def _tree_host(self, parent, **pack):
        try:
            bg = parent.cget('bg')
        except tk.TclError:
            bg = self.colors['bg_primary']
        box = tk.Frame(parent, bg=bg)
        opts = {'fill': 'both', 'expand': True}
        opts.update(pack)
        box.pack(**opts)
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

    def _is_weigh_unit(self, unit):
        return str(unit or '').strip().lower() in WEIGH_UNITS

    @staticmethod
    def _new_line_id():
        return uuid.uuid4().hex[:12]

    @staticmethod
    def _cart_line_key(item):
        return str(item.get('line_id') or item.get('sku') or '')

    def _find_cart_line(self, pos_data, line_key):
        """Savat qatorini line_id bo'yicha topadi, topilmasa sku bo'yicha."""
        line_key = str(line_key)
        cart = pos_data.get('cart', [])
        for item in cart:
            if str(item.get('line_id') or '') == line_key:
                return item
        for item in cart:
            if str(item.get('sku')) == line_key:
                return item
        return None

    def _themed_dialog(self, title, width=460, height=420):
        win = tk.Toplevel(self.root)
        win.title(title)
        win.configure(bg=self.colors['bg_primary'])
        win.transient(self.root)
        win.grab_set()
        win.geometry(f'{width}x{height}')
        win.minsize(min(360, width), min(280, height))
        win.resizable(True, True)
        card = tk.Frame(
            win, bg=self.colors['bg_secondary'],
            highlightbackground=self.colors['border'], highlightthickness=1
        )
        card.pack(fill='both', expand=True, padx=16, pady=16)
        tk.Label(
            card, text=title, font=ui_font(15, 'bold'),
            bg=self.colors['bg_secondary'], fg=self.colors['text_primary']
        ).pack(anchor='w', padx=18, pady=(16, 8))
        wrap, body, _canvas = self._make_scroll_area(card, self.colors['bg_secondary'])
        wrap.pack(fill='both', expand=True, padx=18, pady=(0, 8))
        return win, body

    def _dialog_labeled_entry(self, parent, label, variable, readonly=False):
        tk.Label(
            parent, text=label, font=ui_font(9), anchor='w',
            bg=self.colors['bg_secondary'], fg=self.colors['text_secondary']
        ).pack(fill='x', pady=(6, 2))
        entry = tk.Entry(
            parent, textvariable=variable, font=ui_font(12),
            bg=self.colors['bg_tertiary'] if readonly else self.colors['input_bg'],
            fg=self.colors['text_primary'], insertbackground=self.colors['text_primary'],
            bd=0, state='readonly' if readonly else 'normal',
            highlightthickness=1, highlightbackground=self.colors['border'],
            highlightcolor=self.colors['accent_blue']
        )
        entry.pack(fill='x', ipady=7)
        return entry

    def _unit_combo(self, parent, variable, width=8):
        combo = ttk.Combobox(
            parent, textvariable=variable, values=MEASURE_UNITS,
            state='readonly', width=width, font=ui_font(10)
        )
        if not variable.get():
            variable.set('kg')
        return combo

    def _scale_button(self, parent, command):
        holder = tk.Frame(parent, bg=self.colors['accent_blue'], cursor='hand2', width=34, height=34)
        holder.pack_propagate(False)
        canvas = tk.Canvas(
            holder, width=34, height=34, bg=self.colors['accent_blue'],
            highlightthickness=0, cursor='hand2'
        )
        canvas.pack()
        fg = self.colors['on_accent']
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

    def create_top_bar(self, parent):
        top_bar = tk.Frame(parent, bg=self.colors['topbar'], height=62,
                           highlightbackground=self.colors['border'], highlightthickness=1)
        top_bar.pack(fill='x')
        top_bar.pack_propagate(False)
        self.top_bar = top_bar

        logo_frame = tk.Frame(top_bar, bg=self.colors['topbar'])
        logo_frame.pack(side='left', padx=(8, 0))

        # Hamburger toggle tugmasi
        ham_btn = tk.Button(
            logo_frame, text='☰', font=ui_font(16, 'bold'),
            bg=self.colors['topbar'], fg=self.colors['text_primary'],
            activebackground=self.colors['hover'], bd=0,
            padx=10, pady=4, cursor='hand2',
            command=self._toggle_sidebar_pin
        )
        ham_btn.pack(side='left', padx=(0, 8))
        self.ham_btn = ham_btn

        mark = tk.Label(logo_frame, text=" RF ", font=ui_font(12, 'bold'),
                        bg=self.colors['accent_blue'], fg=self.colors['on_accent'],
                        padx=8, pady=5)
        mark.pack(side='left', padx=(0, 12))
        name_col = tk.Frame(logo_frame, bg=self.colors['topbar'])
        name_col.pack(side='left')
        logo_label = tk.Label(name_col, text=self.custom_program_name, font=ui_font(15, 'bold'),
                              bg=self.colors['topbar'], fg=self.colors['text_primary'])
        logo_label.pack(anchor='w')
        tk.Label(name_col, text='REM PRO  v2', font=ui_font(8),
                 bg=self.colors['topbar'], fg=self.colors['text_secondary']).pack(anchor='w')
        self.logo_label = logo_label

        stats_frame = tk.Frame(top_bar, bg=self.colors['topbar'])
        stats_frame.pack(side='right', padx=12)

        self.eth_status_var = tk.StringVar(value="LAN: kutilmoqda")
        self.eth_status_label = tk.Label(
            stats_frame, textvariable=self.eth_status_var, font=ui_font(9, 'bold'),
            bg=self.colors['topbar'], fg=self.colors['success']
        )
        self.eth_status_label.pack(side='left', padx=6)

        sep1 = tk.Frame(stats_frame, bg=self.colors['border'], width=1, height=28)
        sep1.pack(side='left', padx=6, fill='y')

        self.theme_button = tk.Button(
            stats_frame, text=self._theme_button_text(), font=ui_font(9, 'bold'),
            bg=self.colors['bg_tertiary'], fg=self.colors['text_primary'],
            activebackground=self.colors['hover'], activeforeground=self.colors['text_primary'],
            command=self.toggle_theme, bd=0, padx=10, pady=5, cursor='hand2'
        )
        self.theme_button.pack(side='left', padx=4)

        self.low_stock_button = tk.Button(
            stats_frame, text="⚠ 0 kam", font=ui_font(9, 'bold'),
            bg=self.colors['warning'], fg=self.colors['on_accent'],
            command=lambda: self.switch_page('low_stock_report'),
            bd=0, cursor='hand2', padx=10, pady=5
        )
        self.low_stock_button.pack(side='left', padx=4)

        self.refresh_button = tk.Button(
            stats_frame, text="↻ Yangilash", font=ui_font(9),
            bg=self.colors['bg_tertiary'], fg=self.colors['text_primary'],
            command=self.update_all_displays, bd=0, padx=10, pady=5, cursor='hand2'
        )
        self.refresh_button.pack(side='left', padx=4)

        sep2 = tk.Frame(stats_frame, bg=self.colors['border'], width=1, height=28)
        sep2.pack(side='left', padx=6, fill='y')

        self.time_label = tk.Label(stats_frame, font=ui_font(10, 'bold'),
                                   bg=self.colors['topbar'], fg=self.colors['accent_blue'])
        self.time_label.pack(side='left', padx=8)

        sep3 = tk.Frame(stats_frame, bg=self.colors['border'], width=1, height=28)
        sep3.pack(side='left', padx=6, fill='y')

        user_badge = tk.Frame(stats_frame, bg=self.colors['bg_tertiary'],
                              highlightbackground=self.colors['border'], highlightthickness=1)
        user_badge.pack(side='left', padx=6)
        self.user_label = tk.Label(
            user_badge, text=f"👤 {self.current_user}  ·  {self.current_role}",
            font=ui_font(9, 'bold'), bg=self.colors['bg_tertiary'], fg=self.colors['text_primary'],
            padx=10, pady=4
        )
        self.user_label.pack()

        exit_button = tk.Button(
            stats_frame, text="✕ Chiqish", font=ui_font(9, 'bold'),
            bg=self.colors['danger'], fg=self.colors['on_accent'],
            command=self.root.destroy, bd=0, padx=12, pady=5, cursor='hand2'
        )
        exit_button.pack(side='left', padx=6)

        self.update_clock()
        self.root.after(1500, self.update_ethernet_status)

    def update_clock(self):
        now = datetime.now()
        time_str = now.strftime('%H:%M:%S')
        date_str = now.strftime('%d.%m.%Y')
        if hasattr(self, 'time_label') and self.time_label:
            self.time_label.config(text=f"{time_str}  {date_str}")

        low_stock_count = sum(1 for inv in self.inventory.values() if inv.get('quantity', 0) <= inv.get('min_stock', 5))
        if hasattr(self, 'low_stock_button') and self.low_stock_button:
            self.low_stock_button.config(text=f"⚠ {low_stock_count} kam")

        self.root.after(1000, self.update_clock)

    def show_login_dialog(self):
        login_win = tk.Toplevel(self.root)
        login_win.title('Kirish')
        login_win.geometry('460x460')
        login_win.configure(bg=self.colors['bg_primary'])
        login_win.resizable(False, False)
        login_win.transient(self.root)
        login_win.grab_set()

        card = tk.Frame(login_win, bg=self.colors['bg_secondary'], padx=40, pady=32,
                        highlightbackground=self.colors['border'], highlightthickness=1)
        card.place(relx=0.5, rely=0.5, anchor='center')

        mark = tk.Label(card, text="RF", font=ui_font(14, 'bold'),
                        bg=self.colors['accent_blue'], fg=self.colors['on_accent'], padx=10, pady=5)
        mark.pack(pady=(0, 12))
        tk.Label(card, text=self.custom_program_name, font=ui_font(22, 'bold'),
                 bg=self.colors['bg_secondary'], fg=self.colors['text_primary']).pack()
        tk.Label(card, text="REM PRO", font=ui_font(9),
                 bg=self.colors['bg_secondary'], fg=self.colors['text_secondary']).pack(pady=(2, 0))
        tk.Label(card, text="Asosiy POS tizimiga kirish", font=ui_font(11),
                 bg=self.colors['bg_secondary'], fg=self.colors['text_secondary']).pack(pady=(4, 22))

        user_var = tk.StringVar(value='admin')
        pwd_var = tk.StringVar()
        tk.Label(card, text="Login", bg=self.colors['bg_secondary'],
                 fg=self.colors['text_secondary'], font=ui_font(10)).pack(anchor='w')
        user_entry = tk.Entry(card, textvariable=user_var, font=ui_font(13),
                              bg=self.colors['input_bg'], fg=self.colors['text_primary'],
                              insertbackground=self.colors['text_primary'], bd=0, width=28,
                              highlightthickness=1, highlightbackground=self.colors['border'],
                              highlightcolor=self.colors['accent_blue'])
        user_entry.pack(pady=(4, 12), ipady=8)
        tk.Label(card, text="Parol", bg=self.colors['bg_secondary'],
                 fg=self.colors['text_secondary'], font=ui_font(10)).pack(anchor='w')
        pwd_entry = tk.Entry(card, textvariable=pwd_var, font=ui_font(13), show='*',
                             bg=self.colors['input_bg'], fg=self.colors['text_primary'],
                             insertbackground=self.colors['text_primary'], bd=0, width=28,
                             highlightthickness=1, highlightbackground=self.colors['border'],
                             highlightcolor=self.colors['accent_blue'])
        pwd_entry.pack(pady=(4, 16), ipady=8)
        pwd_entry.focus_set()

        def login():
            username = user_var.get().strip()
            pwd = pwd_var.get().strip()
            account = self.cashiers.get(username)
            if account and account.get('password') == pwd:
                self.current_user = username
                self.current_role = account.get('role', 'kassir')
                login_win.destroy()
                self.setup_main_ui()
            else:
                messagebox.showerror('Xato', "Login yoki parol noto'g'ri!", parent=login_win)

        tk.Button(card, text="Kirish", font=ui_font(12, 'bold'),
                  bg=self.colors['accent_blue'], fg=self.colors['on_accent'],
                  command=login, bd=0, cursor='hand2').pack(fill='x', ipady=9)

        def toggle_login_theme():
            self.toggle_theme()
            login_win.configure(bg=self.colors['bg_primary'])

        tk.Button(
            card, text=self._theme_button_text(), font=ui_font(10),
            bg=self.colors['bg_tertiary'], fg=self.colors['text_primary'],
            command=toggle_login_theme, bd=0, cursor='hand2'
        ).pack(fill='x', pady=(10, 0), ipady=6)

        user_entry.bind('<Return>', lambda e: pwd_entry.focus_set())
        pwd_entry.bind('<Return>', lambda e: login())
        login_win.protocol('WM_DELETE_WINDOW', self.root.destroy)
        self.root.wait_window(login_win)

    def setup_main_ui(self):
        if hasattr(self, 'user_label') and self.user_label:
            self.user_label.config(text=f"👤 {self.current_user}  ·  {self.current_role}")
        # Barcha sahifalarni darhol yaratamiz
        for page_name, creator in self.page_creators.items():
            if page_name not in self.pages:
                try:
                    creator()
                except Exception as e:
                    import traceback
                    traceback.print_exc()
        self.switch_page('dashboard')

    def _sidebar_nav_items(self):
        items = [
            ('🏠  Bosh Sahifa', 'dashboard', 'accent_blue'),
            ('🛒  Savdo POS', 'pos', 'accent_blue'),
            ('🧾  Hisoblar', 'hisoblar', 'warning'),
            ('🐟  Yetib kelgan baliq', 'arrived_fish', 'success'),
            ('🛍️  Mahsulotlar', 'products', 'accent_blue'),
        ]
        if getattr(self, 'product_images_nav_enabled', False):
            items.append(('🖼  Mahsulot rasmlari', 'product_images', 'accent_purple'))
        items.extend([
            ('📦  Ombor', 'inventory', 'warning'),
            ('👥  Mijozlar', 'customers', 'success'),
            ('📊  Hisobotlar', 'reports', 'accent_purple'),
            ('💻  Boshqalar', 'others', 'danger'),
            ('🧾  Cheklar Ro\'yxati', 'receipts', 'warning'),
            ('⚙  Sozlamalar', 'settings', 'text_secondary'),
        ])
        return items

    def _nav_button_text(self, text, expanded=None):
        if expanded is None:
            expanded = getattr(self, '_sidebar_expanded', False)
        if expanded:
            return text
        return (text.split() or [text])[0]

    def _set_sidebar_width(self, expanded):
        self._sidebar_expanded = expanded
        width = SIDEBAR_EXPANDED if expanded else SIDEBAR_COLLAPSED
        if hasattr(self, 'sidebar') and self.sidebar.winfo_exists():
            self.sidebar.config(width=width)
            self.sidebar.pack_propagate(False)
        if hasattr(self, 'sidebar_menu_label') and self.sidebar_menu_label.winfo_exists():
            self.sidebar_menu_label.config(text='MENYU' if expanded else '')
        if hasattr(self, 'sidebar_ver_label') and self.sidebar_ver_label.winfo_exists():
            self.sidebar_ver_label.config(text='REM PRO  v2.0' if expanded else '')
        for page, item in getattr(self, 'sidebar_buttons', {}).items():
            btn = item[0]
            full = item[4] if len(item) > 4 else btn.cget('text')
            try:
                if expanded:
                    btn.config(text=self._nav_button_text(full, True), anchor='w', padx=8,
                               font=ui_font(10))
                else:
                    icon = (full.split() or [full])[0]
                    btn.config(text=icon, anchor='center', padx=0, pady=10,
                               font=ui_font(14))
            except tk.TclError:
                pass

    def _expand_sidebar(self, _event=None):
        if getattr(self, '_sidebar_collapse_job', None):
            try:
                self.root.after_cancel(self._sidebar_collapse_job)
            except Exception:
                pass
            self._sidebar_collapse_job = None
        self._set_sidebar_width(True)

    def _schedule_collapse_sidebar(self, event=None):
        if getattr(self, '_sidebar_pinned', False):
            return
        if event is not None:
            try:
                widget = self.sidebar.winfo_containing(event.x_root, event.y_root)
            except tk.TclError:
                widget = None
            current = widget
            while current is not None:
                if current == self.sidebar:
                    return
                current = getattr(current, 'master', None)
        def collapse():
            self._sidebar_collapse_job = None
            if not getattr(self, '_sidebar_pinned', False):
                self._set_sidebar_width(False)
        self._sidebar_collapse_job = self.root.after(220, collapse)

    def _toggle_sidebar_pin(self, _event=None):
        self._sidebar_pinned = not getattr(self, '_sidebar_pinned', False)
        self._set_sidebar_width(True if self._sidebar_pinned else False)

    def _rebuild_sidebar(self):
        parent = getattr(self, 'sidebar_container', None)
        if parent is None:
            return
        if hasattr(self, 'sidebar') and self.sidebar.winfo_exists():
            self.sidebar.destroy()
        self.create_sidebar(parent)
        self._refresh_chrome_theme()

    def create_sidebar(self, parent):
        collapsed = not getattr(self, '_sidebar_pinned', False)
        self._sidebar_expanded = not collapsed
        width = SIDEBAR_EXPANDED if self._sidebar_expanded else SIDEBAR_COLLAPSED
        self.sidebar = tk.Frame(parent, bg=self.colors['sidebar'], width=width,
                                highlightbackground=self.colors['border'], highlightthickness=1)
        self.sidebar.pack(side='left', fill='y')
        self.sidebar.pack_propagate(False)
        self.sidebar.bind('<Enter>', self._expand_sidebar)
        self.sidebar.bind('<Leave>', self._schedule_collapse_sidebar)

        self.sidebar_buttons = {}

        brand_frame = tk.Frame(self.sidebar, bg=self.colors['sidebar'], cursor='hand2')
        brand_frame.pack(fill='x', padx=0, pady=0)
        tk.Frame(brand_frame, bg=self.colors['accent_blue'], height=3).pack(fill='x')
        brand_frame.bind('<Button-1>', self._toggle_sidebar_pin)

        self.sidebar_menu_label = tk.Label(
            self.sidebar, text='MENYU' if self._sidebar_expanded else '', font=ui_font(8, 'bold'),
            bg=self.colors['sidebar'], fg=self.colors['text_secondary'], anchor='w',
            padx=14
        )
        self.sidebar_menu_label.pack(fill='x', pady=(18, 6))

        self.sidebar_ver_label = tk.Label(
            self.sidebar, text="REM PRO  v2.0" if self._sidebar_expanded else 'v2', font=ui_font(8),
            bg=self.colors['sidebar'], fg=self.colors['muted'], anchor='w'
        )
        self.sidebar_ver_label.pack(side='bottom', fill='x', padx=14, pady=(0, 8))
        tk.Frame(self.sidebar, bg=self.colors['border'], height=1).pack(side='bottom', fill='x', padx=10, pady=12)

        nav_wrap, nav_inner, _nav_canvas = self._make_scroll_area(self.sidebar, self.colors['sidebar'], hide_scrollbars=True)
        nav_wrap.pack(fill='both', expand=True)

        for text, page, color in self._sidebar_nav_items():
            if self.current_role != 'admin' and page in ('reports', 'settings'):
                continue

            btn_frame = tk.Frame(nav_inner, bg=self.colors['sidebar'])
            btn_frame.pack(fill='x', padx=2, pady=1)

            indicator = tk.Frame(btn_frame, bg=self.colors['sidebar'], width=4)
            indicator.pack(side='left', fill='y')

            icon_only = (text.split() or [text])[0]
            if self._sidebar_expanded:
                btn_text = text
                btn_anchor = 'w'
                btn_padx = 8
            else:
                btn_text = icon_only
                btn_anchor = 'center'
                btn_padx = 0

            btn = tk.Button(
                btn_frame, text=btn_text, font=ui_font(10 if self._sidebar_expanded else 14),
                bg=self.colors['sidebar'], fg=self.colors['text_primary'],
                activebackground=self.colors['hover'],
                activeforeground=self.colors['text_primary'],
                cursor='hand2', bd=0, padx=btn_padx, pady=10,
                anchor=btn_anchor,
                command=lambda p=page: self.switch_page(p)
            )
            btn.pack(side='left', fill='x', expand=True)
            self.sidebar_buttons[page] = (btn, color, btn_frame, indicator, text)

    def switch_page(self, page_name):
        if self.current_role != 'admin' and page_name in ('reports', 'settings', 'full_product_report'):
            messagebox.showwarning('Inkor etildi', "Sizda bu sahifaga kirish huquqi yo'q!")
            return
        if page_name == 'inventory':
            if not self.ask_inventory_password():
                return
        if page_name not in self.pages and page_name in self.page_creators:
            try:
                self.page_creators[page_name]()
            except Exception as e:
                import traceback
                traceback.print_exc()
                messagebox.showerror('Xato', f"Sahifa ochishda xato: {e}")
                return
        self.current_page = page_name
        self._show_page(page_name)
        if page_name == 'hisoblar':
            self._refresh_hisoblar()
        for name, item in getattr(self, 'sidebar_buttons', {}).items():
            selected = name == page_name
            btn = item[0]
            color_key = item[1]
            accent = self.colors.get(color_key, self.colors['accent_blue'])
            if len(item) >= 4:
                btn_frame = item[2]
                indicator = item[3]
                if selected:
                    btn_frame.config(bg=self.colors['hover'])
                    btn.config(bg=self.colors['hover'], fg=accent,
                               font=ui_font(10, 'bold'))
                    indicator.config(bg=accent)
                else:
                    btn_frame.config(bg=self.colors['sidebar'])
                    btn.config(bg=self.colors['sidebar'], fg=self.colors['text_primary'],
                               font=ui_font(10))
                    indicator.config(bg=self.colors['sidebar'])
            else:
                btn.config(
                    bg=accent if selected else self.colors['sidebar'],
                    fg=self.colors['on_accent'] if selected else self.colors['text_primary']
                )

    def _show_page(self, page_name):
        # Barcha sahifalarni yashiramiz
        for p in self.pages.values():
            try:
                p.place_forget()
            except Exception:
                pass
        # Kerakli sahifani ko'rsatamiz
        if page_name in self.pages:
            page = self.pages[page_name]
            try:
                # place bilan content_frame ga to'liq joylashtiramiz
                page.place(in_=self.content_frame, x=0, y=0, relwidth=1.0, relheight=1.0)
                page.lift()
                self.content_frame.update_idletasks()
                for child in page.winfo_children():
                    sync = getattr(child, '_scroll_sync', None)
                    if callable(sync):
                        self.root.after_idle(sync)
                    canvas = getattr(child, '_scroll_canvas', None)
                    if canvas is not None and page_name == 'settings':
                        canvas.yview_moveto(0)
            except Exception:
                # Zaxira usul
                try:
                    for p in self.pages.values():
                        p.pack_forget()
                    page.pack(in_=self.content_frame, fill='both', expand=True)
                except Exception:
                    pass

    def open_cashiers_report(self):
        pwd = simpledialog.askstring("Parol", "Kassir hisoboti parolini kiriting:", show='*')
        if pwd == getattr(self, 'cashier_report_password', '4321'):
            self.switch_page('cashiers_report')
        else:
            messagebox.showerror('Xato', "Parol noto'g'ri!")

    def ask_inventory_password(self):
        pwd = simpledialog.askstring("Parol", "Ombor parolini kiriting:", show='*')
        if pwd == self.inventory_password:
            return True
        messagebox.showerror('Xato', "Parol noto'g'ri!")
        return False

    def ask_settings_password(self):
        return True

    def create_multi_pos_page(self):
        page = tk.Frame(self.content_frame, bg=self.colors['bg_primary'])
        self.pages['pos'] = page
        inner = page

        self.page_header(inner, "🛒", "Buyurtmalar POS", "Xona yoki stolni tanlang va taomlarni kiriting")
        pos_selector_frame = tk.Frame(inner, bg=self.colors['bg_primary'])
        pos_selector_frame.pack(side='top', fill='x', padx=8, pady=(0, 6))

        add_buttons = tk.Frame(pos_selector_frame, bg=self.colors['bg_primary'])
        add_buttons.pack(side='right', padx=5, pady=4)
        for text, color_key, command in (
            ("+ Xona qo'shish", 'success', self.add_room),
            ("+ Olib ketish", 'takeaway', self.add_takeaway_station),
            ("+ Telefon", 'accent_blue', self.add_phone_station),
        ):
            tk.Button(
                add_buttons, text=text, font=('Arial', 10, 'bold'),
                bg=self.colors[color_key], fg=self.colors['on_accent'], bd=0,
                padx=10, pady=6, anchor='w', command=command
            ).pack(side='top', fill='x', pady=2)

        self.rooms_holder = tk.Frame(
            pos_selector_frame, bg=self.colors['bg_primary'], height=ROOMS_BAR_HEIGHT
        )
        self.rooms_holder.pack(side='left', fill='both', expand=True)
        self.rooms_holder.pack_propagate(False)
        rooms_wrap, rooms_inner, rooms_canvas = self._make_rooms_scroll(self.rooms_holder)
        rooms_wrap.pack(fill='both', expand=True)
        self.room_buttons_frame = rooms_inner
        self.rooms_canvas = rooms_canvas
        self._build_room_rows()

        self.pos_cells_container = tk.Frame(inner, bg=self.colors['bg_primary'])
        self.pos_cells_container.pack(side='top', fill='both', expand=True)

        for i in range(1, len(self.rooms) + 1):
            self.create_pos_cell(self.pos_cells_container, i)

        dine_in = [index for index, name in enumerate(self.rooms, 1) if is_dine_in_room(name)]
        start = dine_in[0] if dine_in else self.active_pos_index or 1
        self.switch_pos_instance(start)

    def create_hisoblar_page(self):
        page = tk.Frame(self.content_frame, bg=self.colors['bg_primary'])
        self.pages['hisoblar'] = page
        self.page_header(
            page, "🧾", "Hisoblar",
            "Ofitsiant hisob chiqarsa xonalar shu yerda ko'rinadi. O'ng tomonda to'lovni tasdiqlang."
        )
        container = tk.Frame(page, bg=self.colors['bg_primary'])
        container.pack(fill='both', expand=True, padx=12, pady=(0, 12))

        right_panel = tk.Frame(container, bg=self.colors['bg_secondary'], width=440)
        right_panel.pack(side='right', fill='y', padx=(8, 0))
        right_panel.pack_propagate(False)
        self.hisoblar_right_panel = right_panel

        left_panel = tk.Frame(container, bg=self.colors['bg_primary'])
        left_panel.pack(side='left', fill='both', expand=True)

        self.hisoblar_hint = tk.Label(
            left_panel,
            text="Ofitsiant hisob chiqarsa xona shu yerda chiqadi",
            font=ui_font(10), bg=self.colors['bg_primary'],
            fg=self.colors['text_secondary'], anchor='w'
        )
        self.hisoblar_hint.pack(fill='x', padx=6, pady=(0, 8))

        wrap, inner, _canvas = self._make_scroll_area(left_panel, self.colors['bg_primary'])
        wrap.pack(fill='both', expand=True)
        self.hisoblar_holder = inner
        self._selected_pending_bill = None
        self._refresh_hisoblar()

    def create_pos_cell(self, parent, pos_index):
        existing_frame = self.pos_instances.get(pos_index, {}).get('frame')
        if existing_frame and existing_frame.winfo_exists():
            return
        self.pos_instances.setdefault(pos_index, {})
        page = tk.Frame(parent, bg=self.colors['bg_primary'])
        self.pos_instances[pos_index]['frame'] = page
        room_name = self.rooms[pos_index - 1] if pos_index <= len(self.rooms) else f"Xona {pos_index}"
        self.pos_instances[pos_index]['room_name'] = room_name
        if not self.pos_instances[pos_index].get('cart'):
            saved_order = self.open_orders.get(room_name, {})
            self.pos_instances[pos_index]['cart'] = [dict(item) for item in saved_order.get('items', [])]
        self.pos_instances[pos_index]['print_check_var'] = tk.BooleanVar(value=True)

        main_frame = tk.Frame(page, bg=self.colors['bg_primary'])
        main_frame.pack(fill='both', expand=True)

        cart_frame = self.create_cart_section(main_frame, pos_index)
        prod_frame = self.create_products_section(main_frame, pos_index)

        def _split_pos(_event=None, mf=main_frame, left=prod_frame, right=cart_frame):
            w = max(int(mf.winfo_width()), 1)
            h = max(int(mf.winfo_height()), 1)
            if w < 10 or h < 10:
                return
            cart_w = 380 if w >= 900 else max(300, int(w * 0.38))
            gap = 8
            left.place(x=0, y=0, width=max(w - cart_w - gap, 240), height=h)
            right.place(x=w - cart_w, y=0, width=cart_w, height=h)

        main_frame.bind('<Configure>', _split_pos)
        self.root.after(20, _split_pos)
        self.pos_instances[pos_index]['main_frame'] = main_frame

    def switch_pos_instance(self, new_pos_index):
        if new_pos_index not in self.pos_instances:
            return
        for index, data in self.pos_instances.items():
            frame = data.get('frame')
            if not frame:
                continue
            try:
                if not frame.winfo_exists():
                    continue
            except tk.TclError:
                continue
            if index == new_pos_index:
                continue
            try:
                frame.pack_forget()
                frame.place_forget()
            except tk.TclError:
                pass

        self.active_pos_index = new_pos_index
        active_pos_data = self.pos_instances[self.active_pos_index]
        frame = active_pos_data.get('frame')
        if frame:
            try:
                if frame.winfo_exists():
                    frame.pack(fill='both', expand=True)
            except tk.TclError:
                pass
        title = active_pos_data.get('room_title_label')
        room_name = active_pos_data.get('room_name', '')
        if title:
            try:
                if title.winfo_exists():
                    title.config(text=room_name)
            except tk.TclError:
                pass
        self.update_cart_display()
        self.update_room_button_colors()

    def _room_chip_color(self, room_name, occupied=False):
        if is_phone_order(room_name):
            return self.colors['accent_blue']
        if is_takeaway(room_name):
            return self.colors['takeaway']
        return self.colors['danger'] if occupied else self.colors['success']

    def _room_title_font(self):
        font_obj = getattr(self, '_room_title_font_obj', None)
        if font_obj is None:
            font_obj = tkfont.Font(family='Arial', size=10, weight='bold')
            self._room_title_font_obj = font_obj
        return font_obj

    def _ellipsize_text(self, text, max_px):
        text = str(text or '')
        font_obj = self._room_title_font()
        try:
            if font_obj.measure(text) <= max_px:
                return text
        except tk.TclError:
            return text
        ellipsis = '…'
        for i in range(len(text), 0, -1):
            candidate = text[:i].rstrip() + ellipsis
            try:
                if font_obj.measure(candidate) <= max_px:
                    return candidate
            except tk.TclError:
                return candidate
        return ellipsis

    def _clear_room_frame(self, frame):
        if frame is None:
            return
        try:
            if not frame.winfo_exists():
                return
        except tk.TclError:
            return
        for child in frame.winfo_children():
            child.destroy()

    def _partition_room_slots(self):
        """Xonalar yoki olib ketish/telefon kataklarini 2 qatorga ajratadi."""
        takeaways, phones, rooms = [], [], []
        for index, room_name in enumerate(self.rooms, 1):
            if is_phone_order(room_name):
                phones.append((index, room_name))
            elif is_takeaway(room_name):
                takeaways.append((index, room_name))
            else:
                rooms.append((index, room_name))
        if getattr(self, '_pos_bar_mode', 'rooms') == 'counters':
            return takeaways, phones
        mid = (len(rooms) + 1) // 2
        return rooms[:mid], rooms[mid:]

    def _open_counter_bar(self, kind):
        """Olib ketish/Telefon: xonalar o'rnida raqamli kataklar."""
        current = getattr(self, '_pos_bar_mode', 'rooms')
        if current == 'counters' and getattr(self, '_pos_counter_kind', None) == kind:
            self._pos_bar_mode = 'rooms'
            self._pos_counter_kind = None
            target = None
            for index, name in enumerate(self.rooms, 1):
                if is_dine_in_room(name):
                    target = index
                    break
        else:
            self._pos_bar_mode = 'counters'
            self._pos_counter_kind = kind
            wanted = []
            for index, name in enumerate(self.rooms, 1):
                if kind == 'phone' and is_phone_order(name):
                    wanted.append((index, name))
                elif kind == 'takeaway' and is_takeaway(name) and not is_phone_order(name):
                    wanted.append((index, name))
            target = None
            for index, name in wanted:
                data = self.pos_instances.get(index, {})
                order = self.open_orders.get(name) or {}
                if not data.get('cart') and not order.get('items'):
                    target = index
                    break
            if target is None and wanted:
                target = wanted[0][0]

        def apply():
            self._build_room_rows()
            if target:
                self.switch_pos_instance(target)
            else:
                self.update_room_button_colors()

        self.root.after_idle(apply)

    def _select_pos_room(self, index):
        if index < 1 or index > len(self.rooms):
            return
        room_name = self.rooms[index - 1]
        if is_dine_in_room(room_name):
            need_rebuild = getattr(self, '_pos_bar_mode', 'rooms') != 'rooms'
            self._pos_bar_mode = 'rooms'
            self._pos_counter_kind = None
        else:
            new_kind = 'phone' if is_phone_order(room_name) else 'takeaway'
            need_rebuild = (
                getattr(self, '_pos_bar_mode', 'rooms') != 'counters'
                or getattr(self, '_pos_counter_kind', None) != new_kind
            )
            self._pos_bar_mode = 'counters'
            self._pos_counter_kind = new_kind
        if need_rebuild:
            self.root.after_idle(self._build_room_rows)
        self.switch_pos_instance(index)

    def _make_category_card(self, kind, parent, pack_side='top'):
        name = PHONE_NAME if kind == 'phone' else TAKEAWAY_NAME
        selected = (
            getattr(self, '_pos_bar_mode', 'rooms') == 'counters'
            and getattr(self, '_pos_counter_kind', None) == kind
        )
        bg = self.colors['accent_blue'] if kind == 'phone' else self.colors['takeaway']
        card = tk.Frame(
            parent, bg=bg, cursor='hand2',
            width=PINNED_CARD_WIDTH, height=ROOM_CARD_HEIGHT,
            highlightbackground=self.colors['on_accent'] if selected else bg,
            highlightthickness=2
        )
        card.pack_propagate(False)
        card.pack(side=pack_side, padx=ROOM_CARD_PADX, pady=ROOM_CARD_PADY)
        lbl = tk.Label(
            card, text=name, font=self._room_title_font(),
            bg=bg, fg=self.colors['on_accent'], anchor='center'
        )
        lbl.pack(expand=True)
        for widget in (card, lbl):
            widget.bind('<Button-1>', lambda _e, k=kind: self._open_counter_bar(k))
        key = 'phone_category_card' if kind == 'phone' else 'takeaway_category_card'
        setattr(self, key, card)
        return card

    def _build_room_rows(self):
        """Chapda mahkam Olib ketish/Telefon, o'ngda xonalar yoki raqamli kataklar."""
        pinned = getattr(self, 'rooms_pinned_frame', None)
        row1 = getattr(self, 'rooms_row1_frame', None)
        row2 = getattr(self, 'rooms_row2_frame', None)
        if pinned is None or row1 is None or row2 is None:
            return
        try:
            if not (pinned.winfo_exists() and row1.winfo_exists() and row2.winfo_exists()):
                return
        except tk.TclError:
            return

        self._clear_room_frame(pinned)
        self._clear_room_frame(row1)
        self._clear_room_frame(row2)

        self._make_category_card('takeaway', pinned, 'top')
        self._make_category_card('phone', pinned, 'top')

        row1_items, row2_items = self._partition_room_slots()
        for index, room_name in row1_items:
            width = COUNTER_CARD_WIDTH if not is_dine_in_room(room_name) else ROOM_CARD_WIDTH
            self._make_pos_room_card(index, room_name, row1, width, 'left')
        for index, room_name in row2_items:
            width = COUNTER_CARD_WIDTH if not is_dine_in_room(room_name) else ROOM_CARD_WIDTH
            self._make_pos_room_card(index, room_name, row2, width, 'left')

        if hasattr(self, 'rooms_holder') and self.rooms_holder.winfo_exists():
            self.rooms_holder.configure(height=ROOMS_BAR_HEIGHT)
        sync = getattr(self, '_rooms_scroll_sync', None)
        if callable(sync):
            self.root.after_idle(sync)

    def _on_rooms_area_resize(self, _event=None):
        sync = getattr(self, '_rooms_scroll_sync', None)
        if callable(sync):
            sync()

    def _bill_totals(self, room_name, items):
        items_total = sum(self._number(item.get('total')) for item in (items or []))
        is_room = is_dine_in_room(room_name)
        pct = getattr(self, 'service_fee_pct', 0.0) if is_room else 0.0
        try:
            pct = float(pct or 0)
        except (TypeError, ValueError):
            pct = 0.0
        fee = round(items_total * (pct / 100.0)) if pct > 0 else 0.0
        return items_total, fee, pct, items_total + fee

    def _hisoblar_entries(self):
        entries = []
        seen = set()
        for row in getattr(self, 'pending_bills', []) or []:
            room = str(row.get('room') or '').strip()
            if not room or room in seen:
                continue
            seen.add(room)
            entries.append({
                'room': room,
                'waiter': row.get('waiter', ''),
                'items': list(row.get('items') or []),
            })
        for room, order in (self.open_orders or {}).items():
            if not order or not order.get('bill_requested') or room in seen:
                continue
            seen.add(room)
            entries.append({
                'room': room,
                'waiter': order.get('waiter', ''),
                'items': list(order.get('items') or []),
            })
        return entries

    def _refresh_hisoblar(self):
        holder = getattr(self, 'hisoblar_holder', None)
        if holder is None:
            return
        try:
            if not holder.winfo_exists():
                return
        except tk.TclError:
            return
        for child in holder.winfo_children():
            child.destroy()
        entries = self._hisoblar_entries()
        hint = getattr(self, 'hisoblar_hint', None)
        if hint:
            try:
                if hint.winfo_exists():
                    hint.config(
                        text=f"{len(entries)} ta hisob kutilmoqda" if entries
                        else "Ofitsiant hisob chiqarsa xona shu yerda chiqadi"
                    )
            except tk.TclError:
                pass

        if entries:
            current_selected = getattr(self, '_selected_pending_bill', None)
            matching = [row for row in entries if row.get('room') == (current_selected or {}).get('room')]
            if matching:
                self._selected_pending_bill = matching[0]
            else:
                self._selected_pending_bill = entries[0]
        else:
            self._selected_pending_bill = None
            tk.Label(
                holder, text="Hozircha hisob yo'q", font=ui_font(12),
                bg=self.colors['bg_primary'], fg=self.colors['text_secondary']
            ).grid(row=0, column=0, padx=8, pady=24, sticky='w')

        cols = 3
        for index, pending in enumerate(entries):
            card = self._make_hisoblar_card(holder, pending)
            card.grid(row=index // cols, column=index % cols, padx=8, pady=8, sticky='nw')

        self._render_hisoblar_confirm_panel()

    def _make_hisoblar_card(self, parent, pending):
        room_name = pending.get('room', '-')
        items = pending.get('items') or []
        waiter = pending.get('waiter') or ''
        _items_total, fee, pct, grand = self._bill_totals(room_name, items)
        bg = self._room_chip_color(room_name, occupied=True)
        is_selected = getattr(self, '_selected_pending_bill', None) == pending
        card = tk.Frame(
            parent, bg=bg, cursor='hand2',
            width=HISOBLAR_CARD_WIDTH, height=HISOBLAR_CARD_HEIGHT,
            highlightbackground=self.colors['on_accent'] if is_selected else self.colors['warning'],
            highlightthickness=3 if is_selected else 1
        )
        card.pack_propagate(False)
        tk.Label(
            card, text=self._ellipsize_text(room_name, HISOBLAR_CARD_WIDTH - 16),
            font=self._room_title_font(), bg=bg, fg=self.colors['on_accent']
        ).pack(side='top', fill='x', padx=6, pady=(8, 0))
        tk.Label(
            card, text=f"🛒  {len(items)} ta  |  {grand:,.0f} so'm",
            font=ui_font(9, 'bold'), bg=bg, fg=self.colors['on_accent']
        ).pack(side='top', fill='x', padx=6, pady=(4, 0))
        if fee > 0:
            tk.Label(
                card, text=f"Xizmat {pct:g}%: {fee:,.0f}",
                font=ui_font(8), bg=bg, fg=self.colors['on_accent']
            ).pack(side='top', fill='x', padx=6)
        if waiter:
            tk.Label(
                card, text=waiter, font=ui_font(8),
                bg=bg, fg=self.colors['on_accent']
            ).pack(side='bottom', pady=(0, 6))

        def open_bill(_event=None, row=pending):
            self._open_hisoblar_bill(row)

        for widget in (card, *card.winfo_children()):
            widget.bind('<Button-1>', open_bill)
        return card

    def _open_hisoblar_bill(self, pending):
        self._selected_pending_bill = pending
        room_name = pending.get('room', '')
        items = pending.get('items') or []
        if room_name:
            self._select_pos_room_by_name(room_name, items)
        self._refresh_hisoblar()

    def _render_hisoblar_confirm_panel(self):
        panel = getattr(self, 'hisoblar_right_panel', None)
        if panel is None:
            return
        try:
            if not panel.winfo_exists():
                return
        except tk.TclError:
            return

        for child in panel.winfo_children():
            child.destroy()

        wrap, inner, _canvas = self._make_scroll_area(panel, self.colors['bg_secondary'])
        wrap.pack(fill='both', expand=True)

        pending = getattr(self, '_selected_pending_bill', None)
        entries = self._hisoblar_entries()

        if (not pending or pending not in entries) and entries:
            pending = entries[0]
            self._selected_pending_bill = pending

        if not pending or pending not in entries:
            self._selected_pending_bill = None
            empty_wrap = tk.Frame(inner, bg=self.colors['bg_secondary'])
            empty_wrap.pack(expand=True, pady=40)
            tk.Label(
                empty_wrap, text="🧾", font=('Arial', 36),
                bg=self.colors['bg_secondary'], fg=self.colors['text_secondary']
            ).pack(pady=(0, 8))
            tk.Label(
                empty_wrap, text="Tasdiqlash uchun hisobni tanlang",
                font=ui_font(11, 'bold'), bg=self.colors['bg_secondary'],
                fg=self.colors['text_secondary']
            ).pack()
            return

        room_name = pending.get('room', '-')
        waiter = pending.get('waiter', '-')
        items = pending.get('items', [])

        header = tk.Frame(inner, bg=self.colors['success'])
        header.pack(fill='x')
        tk.Label(
            header, text="TO'LOVNI TASDIQLASH", font=ui_font(14, 'bold'),
            bg=self.colors['success'], fg=self.colors['on_accent'], pady=10
        ).pack()
        tk.Label(
            header, text=f"{room_name}   •   Ofitsiant: {waiter}",
            font=ui_font(11), bg=self.colors['success'], fg=self.colors['on_accent']
        ).pack(pady=(0, 8))

        content_wrap = tk.Frame(inner, bg=self.colors['bg_secondary'])
        content_wrap.pack(fill='x', padx=8, pady=6)

        for item in items:
            row = tk.Frame(content_wrap, bg=self.colors['bg_secondary'])
            row.pack(fill='x', pady=3)
            tk.Label(
                row, text=f"{item.get('qty', 0):g} x {item.get('name', 'Taom')}",
                font=ui_font(11, 'bold'), bg=self.colors['bg_secondary'],
                fg=self.colors['text_primary'], anchor='w'
            ).pack(side='left')
            tk.Label(
                row, text=f"{self._number(item.get('total')):,.0f}",
                font=ui_font(11, 'bold'), bg=self.colors['bg_secondary'],
                fg=self.colors['text_primary'], anchor='e'
            ).pack(side='right')

        items_total, service_fee, service_fee_pct, grand_total = self._bill_totals(room_name, items)
        if service_fee > 0:
            fee_row = tk.Frame(content_wrap, bg=self.colors['bg_secondary'])
            fee_row.pack(fill='x', pady=4)
            tk.Label(
                fee_row, text=f"🍽 Xizmat haqi ({service_fee_pct:g}%):",
                font=ui_font(11, 'bold'), bg=self.colors['bg_secondary'],
                fg=self.colors['warning'], anchor='w'
            ).pack(side='left')
            tk.Label(
                fee_row, text=f"{service_fee:,.0f} so'm",
                font=ui_font(11, 'bold'), bg=self.colors['bg_secondary'],
                fg=self.colors['warning'], anchor='e'
            ).pack(side='right')

        totals_frame = tk.Frame(inner, bg=self.colors['bg_secondary'])
        totals_frame.pack(fill='x', padx=10, pady=4)

        if service_fee > 0:
            tk.Label(
                totals_frame, text=f"Taomlar: {items_total:,.0f} so'm   |   Xizmat: {service_fee:,.0f} so'm",
                font=ui_font(10), bg=self.colors['bg_secondary'],
                fg=self.colors['text_secondary']
            ).pack(anchor='w')

        tk.Label(
            totals_frame, text=f"JAMI: {grand_total:,.0f} so'm", font=ui_font(16, 'bold'),
            bg=self.colors['bg_secondary'], fg=self.colors['success']
        ).pack(anchor='w', pady=(2, 4))

        given_var = tk.StringVar(
            value=f"{int(grand_total) if float(grand_total).is_integer() else grand_total:g}".replace('.', ',')
        )

        keypad_wrap = tk.Frame(inner, bg=self.colors['bg_primary'], padx=6, pady=6)
        keypad_wrap.pack(fill='x', padx=8, pady=(0, 6))

        tk.Label(
            keypad_wrap, text="Mijoz bergan pul (so'm):", font=ui_font(9, 'bold'),
            bg=self.colors['bg_primary'], fg=self.colors['text_secondary'], anchor='w'
        ).pack(fill='x', pady=(2, 2))

        given_entry = tk.Entry(
            keypad_wrap, textvariable=given_var, font=ui_font(14, 'bold'), justify='center',
            bg=self.colors['input_bg'], fg=self.colors['text_primary'],
            insertbackground=self.colors['text_primary'], bd=0,
            highlightthickness=1, highlightbackground=self.colors['border'],
            highlightcolor=self.colors['accent_blue']
        )
        given_entry.pack(fill='x', pady=(0, 4), ipady=4)

        keypad = NumericKeypad(keypad_wrap, self.colors, variable=given_var, allow_decimal=True)
        keypad.pack()
        keypad.bind_entry(given_entry, given_var, allow_decimal=True)

        actions = tk.Frame(inner, bg=self.colors['bg_secondary'])
        actions.pack(fill='x', padx=10, pady=(0, 14))

        def confirm_payment():
            given = self._number(given_var.get()) if str(given_var.get() or '').strip() else None
            self._activate_room_for_bill(room_name, items, switch_ui=False)
            self._selected_pending_bill = None
            self.process_sale(given_amount=given)

        def close_panel():
            self._selected_pending_bill = None
            self._refresh_hisoblar()

        tk.Button(
            actions, text="✓ To'lovni tasdiqlash", command=confirm_payment,
            font=ui_font(12, 'bold'), bg=self.colors['success'], fg=self.colors['on_accent'],
            bd=0, pady=8, cursor='hand2'
        ).pack(fill='x', pady=(0, 4))

        tk.Button(
            actions, text="Yopish", command=close_panel,
            font=ui_font(10, 'bold'), bg=self.colors['bg_tertiary'], fg=self.colors['text_primary'],
            bd=0, pady=6, cursor='hand2'
        ).pack(fill='x')

    def _select_pos_room_by_name(self, room_name, items=None):
        try:
            index = self.rooms.index(room_name) + 1
        except ValueError:
            return
        if items is not None:
            self.pos_instances.setdefault(index, {})
            self.pos_instances[index]['cart'] = [dict(item) for item in items]
        self._select_pos_room(index)

    def _make_pos_room_card(self, index, room_name, parent=None, card_width=None, pack_side='left'):
        self.pos_instances.setdefault(index, {})
        self.pos_instances[index]['room_name'] = room_name
        bg = self._room_chip_color(room_name)
        width = int(card_width or ROOM_CARD_WIDTH)
        host = parent if parent is not None else self.room_buttons_frame
        card = tk.Frame(
            host, bg=bg, cursor='hand2',
            width=width, height=ROOM_CARD_HEIGHT,
            highlightbackground=bg, highlightthickness=2
        )
        card.pack_propagate(False)
        if pack_side == 'top':
            card.pack(side='top', padx=ROOM_CARD_PADX, pady=ROOM_CARD_PADY)
        else:
            card.pack(side='left', padx=ROOM_CARD_PADX, pady=ROOM_CARD_PADY)

        text_max = max(24, width - 12)
        display = self._ellipsize_text(room_name, text_max)
        lbl = tk.Label(
            card, text=display, font=self._room_title_font(),
            bg=bg, fg=self.colors['on_accent'], anchor='center'
        )
        lbl.pack(side='top', fill='x', padx=4, pady=(6, 0))

        btn_row = tk.Frame(card, bg=bg)
        btn_row.pack(side='bottom', pady=(0, 5))
        edit_bg = '#0D47A1' if is_takeaway(room_name) else '#1e6b4a'
        edit_btn = tk.Button(
            btn_row, text='✏', font=('Arial', 8), bd=0, cursor='hand2',
            bg=edit_bg, fg=self.colors['on_accent'], width=2,
            command=lambda i=index: self.rename_room(i)
        )
        edit_btn.pack(side='left', padx=(0, 2))
        del_btn = tk.Button(
            btn_row, text='✕', font=('Arial', 8), bd=0, cursor='hand2',
            bg='#8b1a1a', fg=self.colors['on_accent'], width=2,
            command=lambda i=index: self.delete_room(i)
        )
        del_btn.pack(side='left')
        card.bind('<Button-1>', lambda _e, i=index: self._select_pos_room(i))
        lbl.bind('<Button-1>', lambda _e, i=index: self._select_pos_room(i))
        card.bind('<Button-3>', lambda _e, i=index: self.rename_room(i))
        lbl.bind('<Button-3>', lambda _e, i=index: self.rename_room(i))
        self.pos_instances[index]['button_card'] = card
        self.pos_instances[index]['button_label'] = lbl
        self.pos_instances[index]['card_text_width'] = text_max

    def _room_has_guests(self, index):
        data = self.pos_instances.get(index, {})
        room_name = data.get('room_name', '')
        if data.get('cart'):
            return True
        order = self.open_orders.get(room_name) or {}
        return bool(order.get('items'))

    def update_room_button_colors(self):
        for index, data in self.pos_instances.items():
            card = data.get('button_card')
            if not card:
                continue
            room_name = data.get('room_name', '')
            occupied = self._room_has_guests(index)
            bg = self._room_chip_color(room_name, occupied)
            selected = index == self.active_pos_index
            try:
                if not card.winfo_exists():
                    continue
            except tk.TclError:
                continue
            card.config(
                bg=bg,
                highlightbackground=self.colors['on_accent'] if selected else bg,
                highlightthickness=2,
            )

            def _tint(widget):
                try:
                    if widget.winfo_class() == 'Button':
                        return
                except tk.TclError:
                    return
                try:
                    widget.config(bg=bg)
                except tk.TclError:
                    pass
                try:
                    widget.config(fg=self.colors['on_accent'])
                except tk.TclError:
                    pass
                for child in widget.winfo_children():
                    _tint(child)

            _tint(card)
        for kind, attr in (('takeaway', 'takeaway_category_card'), ('phone', 'phone_category_card')):
            card = getattr(self, attr, None)
            if not card:
                continue
            try:
                if not card.winfo_exists():
                    continue
            except tk.TclError:
                continue
            bg = self.colors['accent_blue'] if kind == 'phone' else self.colors['takeaway']
            selected = (
                getattr(self, '_pos_bar_mode', 'rooms') == 'counters'
                and getattr(self, '_pos_counter_kind', None) == kind
            )
            card.config(
                bg=bg,
                highlightbackground=self.colors['on_accent'] if selected else bg,
                highlightthickness=2,
            )
            for child in card.winfo_children():
                try:
                    child.config(bg=bg, fg=self.colors['on_accent'])
                except tk.TclError:
                    pass

    def add_room(self):
        if len([name for name in self.rooms if is_dine_in_room(name)]) >= ROOM_LIMIT:
            messagebox.showwarning('Cheklov', f"Ko'pi bilan {ROOM_LIMIT} ta xona qo'shish mumkin.")
            return
        name = simpledialog.askstring("Yangi xona", "Xona yoki stol nomi:")
        if not name or not name.strip():
            return
        name = name.strip()
        if name in self.rooms:
            messagebox.showwarning('Ogohlantirish', "Bu nomdagi xona mavjud.")
            return
        self.rooms.append(name)
        self._sync_pos_rooms()
        self.save_data()
        self.switch_pos_instance(len(self.rooms))

    def add_takeaway_station(self):
        if len(self.rooms) >= ROOM_LIMIT:
            messagebox.showwarning('Cheklov', f"Ko'pi bilan {ROOM_LIMIT} ta xona/olib ketish qo'shish mumkin.")
            return
        existing = [
            name for name in self.rooms
            if is_takeaway(name) and not is_phone_order(name)
        ]
        default = TAKEAWAY_NAME if not existing else f"{TAKEAWAY_NAME} {len(existing) + 1}"
        name = simpledialog.askstring("Olib ketish", "Olib ketish nomi:", initialvalue=default)
        if not name or not name.strip():
            return
        name = name.strip()
        if name in self.rooms:
            messagebox.showwarning('Ogohlantirish', "Bu nom allaqachon mavjud.")
            return
        if is_phone_order(name):
            messagebox.showwarning(
                'Ogohlantirish', "Nomda 'telefon' so'zi bo'lsa, uni '+ Telefon' tugmasi orqali qo'shing."
            )
            return
        insert_at = len(existing)
        self.rooms.insert(insert_at, name)
        self._sync_pos_rooms()
        self.save_data()
        self.switch_pos_instance(insert_at + 1)

    def add_phone_station(self):
        """Telefon orqali olib ketish bo'limi: chekda mijoz raqami chiqadi."""
        if len(self.rooms) >= ROOM_LIMIT:
            messagebox.showwarning('Cheklov', f"Ko'pi bilan {ROOM_LIMIT} ta xona/olib ketish qo'shish mumkin.")
            return
        existing = [name for name in self.rooms if is_phone_order(name)]
        default = PHONE_NAME if not existing else f"{PHONE_NAME} {len(existing) + 1}"
        name = simpledialog.askstring("Telefon", "Telefon bo'limi nomi:", initialvalue=default)
        if not name or not name.strip():
            return
        name = name.strip()
        if name in self.rooms:
            messagebox.showwarning('Ogohlantirish', "Bu nom allaqachon mavjud.")
            return
        if not is_phone_order(name):
            name = f"{PHONE_NAME} {name}"
        insert_at = len([
            item for item in self.rooms
            if is_takeaway(item) and not is_phone_order(item)
        ]) + len(existing)
        self.rooms.insert(insert_at, name)
        self._sync_pos_rooms()
        self.save_data()
        self.switch_pos_instance(insert_at + 1)

    def rename_room(self, index):
        if index < 1 or index > len(self.rooms):
            return
        old = self.rooms[index - 1]
        if is_phone_order(old):
            kind = PHONE_NAME
        elif is_takeaway(old):
            kind = "Olib ketish"
        else:
            kind = "Xona"
        name = simpledialog.askstring(f"{kind} nomi", "Yangi nom:", initialvalue=old)
        if not name or not name.strip() or name.strip() == old:
            return
        name = name.strip()
        if is_phone_order(old) and not is_phone_order(name):
            name = f"{PHONE_NAME} {name}"
        if name in self.rooms:
            messagebox.showwarning('Ogohlantirish', "Bu nomdagi xona mavjud.")
            return
        self.rooms[index - 1] = name
        slot = self.pos_instances.get(index, {})
        slot['room_name'] = name
        if old in self.open_orders:
            self.open_orders[name] = self.open_orders.pop(old)
        label = slot.get('button_label')
        if label and label.winfo_exists():
            text_max = slot.get('card_text_width', PINNED_CARD_WIDTH - 12)
            label.config(text=self._ellipsize_text(name, text_max))
        title = slot.get('room_title_label')
        if title and title.winfo_exists():
            title.config(text=name)
        self.save_data()
        self._build_room_rows()
        self.update_room_button_colors()

    def delete_room(self, index):
        if index < 1 or index > len(self.rooms):
            return
        room_name = self.rooms[index - 1]
        default_slots = {
            takeaway_slot_name(i) for i in range(1, COUNTER_SLOT_COUNT + 1)
        } | {
            phone_slot_name(i) for i in range(1, COUNTER_SLOT_COUNT + 1)
        }
        if room_name in default_slots:
            messagebox.showwarning(
                'Cheklov',
                "Olib ketish 1-5 va Telefon 1-5 kataklarini o'chirib bo'lmaydi."
            )
            return
        if self._room_has_guests(index):
            if not messagebox.askyesno(
                "Diqqat",
                f"'{room_name}' xonasida ochiq buyurtma bor!\nBaribir o'chirishni xohlaysizmi?",
                icon='warning'
            ):
                return
        else:
            if not messagebox.askyesno("Tasdiqlash", f"'{room_name}' xonasini o'chirishni xohlaysizmi?"):
                return
        # Ochiq buyurtmani ham o'chiramiz
        self.open_orders.pop(room_name, None)
        self.rooms.pop(index - 1)
        # Agar o'chirilgan xona aktiv bo'lsa, birinchisiga o'tamiz
        if self.active_pos_index == index:
            self.active_pos_index = 1
        elif self.active_pos_index > index:
            self.active_pos_index -= 1
        self._sync_pos_rooms()
        self.save_data()
        if self.rooms:
            self.switch_pos_instance(min(self.active_pos_index, len(self.rooms)))

    def _sync_pos_rooms(self):
        by_name = {}
        for data in self.pos_instances.values():
            name = data.get('room_name')
            if name and name not in by_name:
                by_name[name] = data
        new_instances = {}
        for index, room_name in enumerate(self.rooms, 1):
            slot = by_name.pop(room_name, None) or {
                'cart': [],
                'print_check_var': tk.BooleanVar(value=True),
            }
            slot['room_name'] = room_name
            title = slot.get('room_title_label')
            if title:
                try:
                    if title.winfo_exists():
                        title.config(text=room_name)
                except tk.TclError:
                    pass
            new_instances[index] = slot
        leftover_frames = []
        for data in by_name.values():
            frame = data.get('frame')
            if frame is not None:
                leftover_frames.append(frame)
        self.pos_instances = new_instances
        for frame in leftover_frames:
            try:
                if frame.winfo_exists():
                    frame.destroy()
            except tk.TclError:
                pass
        if hasattr(self, 'room_buttons_frame') and self.room_buttons_frame.winfo_exists():
            self._build_room_rows()
        if hasattr(self, 'pos_cells_container') and self.pos_cells_container.winfo_exists():
            for index, room_name in enumerate(self.rooms, 1):
                self.create_pos_cell(self.pos_cells_container, index)
        if self.rooms:
            active = min(max(int(self.active_pos_index or 1), 1), len(self.rooms))
            self.switch_pos_instance(active)
        self.update_room_button_colors()
        self._refresh_hisoblar()

    def find_and_switch_to_empty_pos(self):
        for i in range(1, 6):
            if not self.pos_instances[i].get('cart'):
                self.switch_pos_instance(i)
                return
        messagebox.showinfo('Band', 'Barcha savdo oynalari band. Birortasini tozalang.')

    def find_product_by_sku(self, sku):
        if sku in self.inventory:
            data = self.inventory[sku]
            return {
                'name': data.get('name', "Noma'lum mahsulot"),
                'sku': sku,
                'price': data.get('selling_price', 0),
                'qty_in_stock': data.get('quantity', 0),
                'unit': data.get('unit', 'dona'),
                'expiry_date': data.get('expiry_date')
            }
        for cat, items in self.products.items():
            for item in items:
                if item.get('sku') == sku:
                    return {
                        'name': item.get('name', "Noma'lum mahsulot"),
                        'sku': sku,
                        'price': item.get('price', 0),
                        'qty_in_stock': 0,
                        'unit': 'dona',
                        'expiry_date': None
                    }
        return None

    def _add_sku_to_cart(self, sku, pos_index=None, qty=None):
        pos_index = pos_index or self.active_pos_index
        self.active_pos_index = pos_index
        pos_data = self.pos_instances[pos_index]
        product_info = self.find_product_by_sku(str(sku).strip())
        if not product_info:
            messagebox.showerror('Xato', f"SKU '{sku}' topilmadi!")
            return
        if qty is None:
            try:
                qty = float(pos_data.get('cart_qty_var').get()) if pos_data.get('cart_qty_var') else 1
            except Exception:
                qty = self._qty_step(product_info.get('unit'))
        qty = self._number(qty, self._qty_step(product_info.get('unit')))
        if qty <= 0:
            return
        cart = pos_data['cart']
        for item in cart:
            if str(item['sku']) != str(sku):
                continue
            # Tarozida tasdiqlangan qator yopiq: keyingi mahsulot yangi qatorga tushadi
            if item.get('weighed'):
                continue
            item['qty'] = round(self._number(item.get('qty')) + qty, 3)
            item['total'] = item['qty'] * self._number(item.get('price'))
            self.update_cart_display()
            self._save_active_order()
            if pos_data.get('cart_sku_var'):
                pos_data['cart_sku_var'].set('')
            return
        cart.append({
            'line_id': self._new_line_id(),
            'sku': str(sku),
            'name': product_info['name'],
            'price': product_info['price'],
            'qty': qty,
            'total': qty * product_info['price'],
            'unit': product_info['unit']
        })
        self.update_cart_display()
        self._save_active_order()
        if pos_data.get('cart_sku_var'):
            pos_data['cart_sku_var'].set('')

    def add_to_cart_by_sku(self):
        current_pos_data = self.pos_instances[self.active_pos_index]
        sku = current_pos_data['cart_sku_var'].get().strip()
        if not sku:
            return
        self._add_sku_to_cart(sku, self.active_pos_index)

    def update_products_display(self, search_term='', pos_index=None):
        pos_data = self.pos_instances[pos_index or self.active_pos_index]
        inner = pos_data.get('products_inner')
        tree = pos_data.get('products_tree')
        if inner:
            for child in inner.winfo_children():
                child.destroy()
            grouped = {}
            for sku, name, price, unit, category in self._iter_sellable_products(search_term):
                grouped.setdefault(category or 'Boshqa', []).append((sku, name, price, unit))
            if not grouped:
                tk.Label(
                    inner, text="Mahsulot topilmadi. Ombordan kirim qiling.",
                    font=ui_font(12), bg=self.colors['bg_secondary'],
                    fg=self.colors['text_secondary']
                ).pack(pady=40)
                return

            def _is_main_category(cat):
                return any(k in cat.lower() for k in MAIN_CATEGORIES)

            def _cat_priority(cat_tuple):
                cat_name = cat_tuple[0]
                c_lower = cat_name.lower()
                if 'asosiy taom' in c_lower or c_lower == 'asosiy taom':
                    return (0, c_lower)
                elif _is_main_category(cat_name):
                    return (1, c_lower)
                return (2, c_lower)

            sorted_grouped = sorted(grouped.items(), key=_cat_priority)

            # Layout: one row per category, cards side by side
            inner.grid_columnconfigure(0, weight=1)
            current_row = [0]  # mutable counter

            for category, items in sorted_grouped:
                is_main = _is_main_category(category)
                hdr_bg = HEADER_MAIN_BG if is_main else HEADER_OTHER_BG
                hdr_fg = HEADER_MAIN_FG if is_main else HEADER_OTHER_FG

                # Category header row
                hdr_frame = tk.Frame(inner, bg=hdr_bg)
                hdr_frame.grid(row=current_row[0], column=0, sticky='ew', padx=4, pady=(8, 2))
                hdr_frame.grid_columnconfigure(0, weight=1)
                tk.Label(
                    hdr_frame, text=(' ★ ' if is_main else ' · ') + category,
                    font=ui_font(10, 'bold'), bg=hdr_bg, fg=hdr_fg,
                    anchor='w', padx=8, pady=4
                ).pack(fill='x')
                current_row[0] += 1

                # Products row (horizontal, wrapping every N cards)
                cards_per_row = 4
                prod_row_frame = tk.Frame(inner, bg=self.colors['bg_secondary'])
                prod_row_frame.grid(row=current_row[0], column=0, sticky='ew', padx=4, pady=(0, 4))
                for col_idx in range(cards_per_row):
                    prod_row_frame.grid_columnconfigure(col_idx, weight=1, uniform='pcard')

                for card_idx, (sku, name, price, unit) in enumerate(items):
                    card_row = card_idx // cards_per_row
                    card_col = card_idx % cards_per_row
                    if card_idx > 0 and card_col == 0:
                        # new sub-row within same category
                        prod_row_frame = tk.Frame(inner, bg=self.colors['bg_secondary'])
                        prod_row_frame.grid(row=current_row[0] + card_row, column=0,
                                            sticky='ew', padx=4, pady=(0, 4))
                        for col_idx in range(cards_per_row):
                            prod_row_frame.grid_columnconfigure(col_idx, weight=1, uniform='pcard')
                    self._make_product_card(
                        prod_row_frame, sku, name, price, unit,
                        pos_index or self.active_pos_index, 0, card_col
                    )

                sub_rows = max(1, (len(items) + cards_per_row - 1) // cards_per_row)
                current_row[0] += sub_rows

            return
        if not tree:
            return
        tree.delete(*tree.get_children())
        for sku, name, price, unit, category in self._iter_sellable_products(search_term):
            tree.insert('', 'end', iid=str(sku), values=(sku, name, f"{price:,.0f}"))

    def _make_product_card(self, parent, sku, name, price, unit, pos_index, row, col, add_fn=None):
        card = tk.Frame(
            parent, bg=self.colors['card_bg'], cursor='hand2', width=128, height=148,
            highlightbackground=self.colors['border'], highlightthickness=1, padx=6, pady=6
        )
        card.grid(row=row, column=col, sticky='nsew', padx=4, pady=4)
        card.grid_propagate(False)
        card.pack_propagate(False)
        photo = self._load_product_photo(sku, 72)
        if photo:
            img_lbl = tk.Label(card, image=photo, bg=self.colors['card_bg'])
            img_lbl.image = photo
            img_lbl.pack(pady=(0, 2))
        tk.Label(
            card, text=name, font=ui_font(10, 'bold'), bg=self.colors['card_bg'],
            fg=self.colors['text_primary'], wraplength=114, justify='center'
        ).pack(fill='x')
        tk.Label(
            card, text=f"{price:,.0f} so'm", font=ui_font(10, 'bold'),
            bg=self.colors['card_bg'], fg=self.colors['price']
        ).pack()
        add_btn = tk.Button(
            card, text="Qo'shish", font=ui_font(9, 'bold'),
            bg=self.colors['success'], fg=self.colors['on_accent'],
            activebackground=self.colors['success'], bd=0, cursor='hand2', pady=3
        )
        add_btn.pack(fill='x', side='bottom')

        def add_item(_event=None, s=sku, p=pos_index, u=unit):
            if add_fn:
                add_fn(s)
            else:
                self._add_sku_to_cart(s, p, self._qty_step(u))

        add_btn.config(command=add_item)
        for widget in (card, *card.winfo_children()):
            if widget is not add_btn:
                widget.bind('<Button-1>', add_item)

    def add_selected_product(self, pos_index):
        self.active_pos_index = pos_index
        pos_data = self.pos_instances[pos_index]
        tree = pos_data.get('products_tree')
        if not tree:
            return
        selected = tree.selection()
        if not selected:
            return
        self._add_sku_to_cart(str(selected[0]), pos_index)

    def create_cart_section(self, parent, pos_index):
        cart_frame = tk.Frame(
            parent, bg=self.colors['bg_secondary'],
            highlightbackground=self.colors['border'], highlightthickness=1
        )

        room_name = self.rooms[pos_index - 1] if pos_index <= len(self.rooms) else f"Xona {pos_index}"
        header = tk.Frame(cart_frame, bg=self.colors['bg_secondary'])
        header.pack(side='top', fill='x', padx=16, pady=(14, 8))
        tk.Label(
            header, text="BUYURTMA TAFSILOTLARI", font=ui_font(12, 'bold'),
            bg=self.colors['bg_secondary'], fg=self.colors['text_primary']
        ).pack(anchor='w')
        room_title = tk.Label(
            header, text=room_name, font=ui_font(10),
            bg=self.colors['bg_secondary'], fg=self.colors['text_secondary']
        )
        room_title.pack(anchor='w', pady=(2, 0))
        self.pos_instances[pos_index]['room_title_label'] = room_title

        actions = tk.Frame(cart_frame, bg=self.colors['bg_secondary'])
        actions.pack(side='bottom', fill='x', padx=16, pady=(4, 16))

        # Main Row 1: Payment (50%) + Kitchen Check (50%)
        main_pay_row = tk.Frame(actions, bg=self.colors['bg_secondary'])
        main_pay_row.pack(fill='x', pady=(0, 6))

        tk.Button(
            main_pay_row, text="💳 To'lov", font=ui_font(12, 'bold'),
            bg=self.colors['success'], fg=self.colors['on_accent'],
            command=self.process_sale, bd=0, cursor='hand2', pady=11
        ).pack(side='left', fill='x', expand=True, padx=(0, 4))

        kitchen_btn = tk.Button(
            main_pay_row, text="👨‍🍳 Oshpaz cheki", font=ui_font(11, 'bold'),
            bg=self.colors['warning'], fg=self.colors['on_accent'],
            command=self.print_kitchen_check, bd=0, cursor='hand2', pady=11
        )
        self.pos_instances[pos_index]['kitchen_btn'] = kitchen_btn
        if not getattr(self, 'hide_kitchen_check_button', False):
            kitchen_btn.pack(side='left', fill='x', expand=True, padx=(4, 0))

        # Row 2: Clear cart
        tk.Button(
            actions, text="🗑 Bekor qilish", font=ui_font(10, 'bold'),
            bg=self.colors['danger'], fg=self.colors['on_accent'],
            command=self._confirm_clear_cart, bd=0, cursor='hand2', pady=7
        ).pack(fill='x')

        printer_bar = tk.Frame(actions, bg=self.colors['bg_secondary'])
        printer_bar.pack(fill='x', pady=(10, 0))
        tk.Label(printer_bar, text="🖨 Printer:", font=ui_font(9, 'bold'),
                 bg=self.colors['bg_secondary'], fg=self.colors['text_secondary']).pack(side='left', padx=(0, 4))
        
        self.pos_instances[pos_index]['printer_var'] = tk.StringVar(value=self.receipt_printer_name or "")
        printers = self.get_printer_list()
        printer_combo = ttk.Combobox(printer_bar, textvariable=self.pos_instances[pos_index]['printer_var'],
                                     values=printers, font=ui_font(9), width=18)
        printer_combo.pack(side='left', fill='x', expand=True, padx=(0, 6))
        self.pos_instances[pos_index]['printer_combo'] = printer_combo
        printer_combo.bind('<Button-1>', lambda _e, c=printer_combo: self.refresh_printer_combo(c))
        if printers and not self.receipt_printer_name:
            self.pos_instances[pos_index]['printer_var'].set(printers[0])
        elif self.receipt_printer_name and self.receipt_printer_name not in printers:
            printer_combo['values'] = [self.receipt_printer_name] + printers

        tk.Button(
            printer_bar, text="↻", command=lambda c=printer_combo: self.refresh_printer_combo(c),
            font=ui_font(9, 'bold'), bg=self.colors['bg_tertiary'], fg=self.colors['text_primary'],
            bd=0, padx=6, pady=4, cursor='hand2'
        ).pack(side='left', padx=(0, 4))
        tk.Button(
            printer_bar, text="✓ Eslab qolish", command=lambda p_idx=pos_index: self.save_pos_printer_choice(p_idx),
            font=ui_font(9, 'bold'), bg=self.colors['accent_blue'], fg=self.colors['on_accent'],
            bd=0, padx=8, pady=4, cursor='hand2'
        ).pack(side='left')

        summary = tk.Frame(cart_frame, bg=self.colors['bg_secondary'])
        summary.pack(side='bottom', fill='x', padx=16, pady=(4, 6))
        self.pos_instances[pos_index]['cart_count_label'] = tk.Label(
            summary, text="0 ta mahsulot", font=ui_font(10),
            bg=self.colors['bg_secondary'], fg=self.colors['text_secondary']
        )
        self.pos_instances[pos_index]['cart_count_label'].pack(anchor='w')
        total_row = tk.Frame(summary, bg=self.colors['bg_secondary'])
        total_row.pack(fill='x', pady=(6, 0))
        tk.Label(
            total_row, text="JAMI", font=ui_font(11, 'bold'),
            bg=self.colors['bg_secondary'], fg=self.colors['text_secondary']
        ).pack(side='left')
        total_lbl = tk.Label(
            total_row, text="0 so'm", font=ui_font(14, 'bold'),
            bg=self.colors['bg_secondary'], fg=self.colors['text_primary'],
            wraplength=220, justify='right'
        )
        total_lbl.pack(side='right')
        self.pos_instances[pos_index]['cart_total_label'] = total_lbl
        fee_lbl = tk.Label(
            summary, text="", font=ui_font(9),
            bg=self.colors['bg_secondary'], fg=self.colors['text_secondary'],
            wraplength=320, justify='left', anchor='w'
        )
        fee_lbl.pack(fill='x', pady=(2, 0))
        self.pos_instances[pos_index]['cart_fee_label'] = fee_lbl

        list_wrap, list_inner, list_canvas = self._make_scroll_area(
            cart_frame, self.colors['bg_secondary'], y_buttons=True
        )
        list_wrap.pack(side='top', fill='both', expand=True, padx=10, pady=(0, 6))
        self.pos_instances[pos_index]['cart_list'] = list_inner
        self.pos_instances[pos_index]['cart_canvas'] = list_canvas
        self.pos_instances[pos_index]['cart_wrap'] = list_wrap
        self.pos_instances[pos_index]['cart_tree'] = None
        return cart_frame

    def save_pos_printer_choice(self, pos_index):
        chosen = self.pos_instances[pos_index]['printer_var'].get().strip()
        self.receipt_printer_name = chosen
        self.save_config()
        messagebox.showinfo("Printer", f"Printer eslab qolindi:\n{chosen or 'Standart'}")

    def save_settings_printer(self):
        chosen = self.settings_printer_var.get().strip() if hasattr(self, 'settings_printer_var') else self.receipt_printer_name
        self.receipt_printer_name = chosen
        self.save_config()
        messagebox.showinfo("Printer", f"Printer eslab qolindi:\n{chosen or 'Standart'}")

    def test_print_check(self):
        has_logo = bool(self.data.get('receipt_logo_path') and os.path.exists(self.data.get('receipt_logo_path')))
        self._print_text(build_test_receipt(self._receipt_name(), has_logo=has_logo))
        messagebox.showinfo("Sinov", "Sinov cheki printerga yuborildi.")

    def create_products_section(self, parent, pos_index):
        prod_frame = tk.Frame(
            parent, bg=self.colors['bg_secondary'],
            highlightbackground=self.colors['border'], highlightthickness=1
        )

        head = tk.Frame(prod_frame, bg=self.colors['bg_secondary'])
        head.pack(fill='x', padx=16, pady=(14, 8))
        tk.Label(
            head, text="Mahsulotlar", font=ui_font(16, 'bold'),
            bg=self.colors['bg_secondary'], fg=self.colors['text_primary']
        ).pack(side='left')

        search_var = tk.StringVar()
        self.pos_instances[pos_index]['product_search_var'] = search_var
        search_entry = self._soft_entry(prod_frame, textvariable=search_var)
        search_entry.pack(fill='x', padx=16, pady=(0, 10), ipady=8)
        search_entry.bind('<KeyRelease>', lambda e, p=pos_index: self.update_products_display(search_var.get(), p))

        grid_wrap, grid_inner, _canvas = self._make_scroll_area(prod_frame, self.colors['bg_secondary'])
        grid_wrap.pack(fill='both', expand=True, padx=10, pady=(0, 12))
        self.pos_instances[pos_index]['products_inner'] = grid_inner
        self.update_products_display('', pos_index)
        return prod_frame

    def update_cart_display(self):
        pos_data = self.pos_instances[self.active_pos_index]
        inner = pos_data.get('cart_list')
        tree = pos_data.get('cart_tree')
        cart = pos_data.get('cart', [])
        for item in cart:
            if not item.get('line_id'):
                item['line_id'] = self._new_line_id()

        def _item_cat_priority(item):
            cat = str(item.get('category') or '').strip()
            if not cat:
                cat = str(self.inventory.get(str(item.get('sku', '')), {}).get('category') or '').strip()
            c_lower = cat.lower()
            if 'asosiy taom' in c_lower or c_lower == 'asosiy taom':
                return (0, item.get('name', ''))
            elif any(key in c_lower for key in MAIN_CATEGORIES):
                return (1, item.get('name', ''))
            return (2, item.get('name', ''))

        cart.sort(key=_item_cat_priority)

        total_sum = sum(self._number(item.get('total')) for item in cart)
        room_name = pos_data.get('room_name', self.rooms[self.active_pos_index - 1] if self.active_pos_index <= len(self.rooms) else f"Xona {self.active_pos_index}")
        is_room = not is_takeaway(room_name) and not is_phone_order(room_name)
        service_fee_pct = getattr(self, 'service_fee_pct', 0.0) if is_room else 0.0
        service_fee = round(total_sum * (service_fee_pct / 100.0)) if service_fee_pct > 0 else 0.0
        grand_total = total_sum + service_fee
        pos_data['service_fee'] = service_fee
        pos_data['service_fee_pct'] = service_fee_pct

        if inner:
            for child in inner.winfo_children():
                child.destroy()
            if not cart:
                tk.Label(
                    inner, text="Savat bo'sh", font=ui_font(12),
                    bg=self.colors['bg_secondary'], fg=self.colors['text_secondary']
                ).pack(pady=28)
            else:
                for item in cart:
                    self._make_cart_row(inner, item, self.active_pos_index)
            if pos_data.get('cart_count_label'):
                pos_data['cart_count_label'].config(text=f"{len(cart)} ta mahsulot")
            if pos_data.get('cart_total_label'):
                pos_data['cart_total_label'].config(text=f"{grand_total:,.0f} so'm")
            if pos_data.get('cart_fee_label'):
                if service_fee > 0:
                    pos_data['cart_fee_label'].config(
                        text=f"Xizmat haqi {service_fee_pct:g}%: {service_fee:,.0f} so'm"
                    )
                else:
                    pos_data['cart_fee_label'].config(text='')
            wrap = pos_data.get('cart_wrap')
            sync = getattr(wrap, '_scroll_sync', None) if wrap is not None else None
            if callable(sync):
                self.root.after_idle(sync)
            self.update_room_button_colors()
            return

        if not tree:
            return
        for item in tree.get_children():
            tree.delete(item)
        for item in cart:
            tree.insert('', 'end', values=(item['sku'], item['name'], item['qty'], f"{item['price']:,}", f"{item['total']:,}"))
        if pos_data.get('cart_total_label'):
            pos_data['cart_total_label'].config(text=f"{grand_total:,.0f} so'm")
        if pos_data.get('cart_fee_label'):
            if service_fee > 0:
                pos_data['cart_fee_label'].config(
                    text=f"Xizmat haqi {service_fee_pct:g}%: {service_fee:,.0f} so'm"
                )
            else:
                pos_data['cart_fee_label'].config(text='')
        self.update_room_button_colors()

    def _make_cart_row(self, parent, item, pos_index):
        sku = str(item.get('sku'))
        line_key = self._cart_line_key(item)
        unit = item.get('unit', 'dona')
        step = self._qty_step(unit)
        qty = self._number(item.get('qty'))
        price = self._number(item.get('price'))
        total = self._number(item.get('total', qty * price))
        prep = str(item.get('prep_type') or '').strip()
        row = tk.Frame(
            parent, bg=self.colors['card_bg'],
            highlightbackground=self.colors['border'], highlightthickness=1
        )
        row.pack(fill='x', padx=6, pady=4)

        qty_box = tk.Frame(row, bg=self.colors['card_bg'])
        qty_box.pack(side='right', padx=8, pady=8)

        info = tk.Frame(row, bg=self.colors['card_bg'])
        info.pack(side='left', fill='both', expand=True, padx=10, pady=8)
        name = item.get('name', sku)
        tk.Label(
            info, text=name, font=ui_font(11, 'bold'),
            bg=self.colors['card_bg'], fg=self.colors['text_primary'], anchor='w'
        ).pack(fill='x')
        if prep:
            tk.Label(
                info, text=prep, font=ui_font(9),
                bg=self.colors['card_bg'], fg=self.colors['text_secondary'], anchor='w'
            ).pack(fill='x')
        tk.Label(
            info, text=f"{qty:g} {unit}    {total:,.0f} so'm",
            font=ui_font(11, 'bold'), bg=self.colors['card_bg'],
            fg=self.colors['text_primary'], anchor='w'
        ).pack(fill='x', pady=(2, 0))
        tk.Label(
            info, text=f"{price:,.0f} so'm / {unit}",
            font=ui_font(9), bg=self.colors['card_bg'], fg=self.colors['price'], anchor='w'
        ).pack(fill='x', pady=(2, 0))

        minus = self._qty_button(
            qty_box, "−",
            lambda s=line_key, p=pos_index, d=-step: self.change_cart_item_qty(s, d, p)
        )
        minus.pack(side='left')
        qty_var = tk.StringVar(value=f"{qty:g}".replace('.', ','))
        qty_entry = tk.Entry(
            qty_box, textvariable=qty_var, font=ui_font(11, 'bold'), width=6,
            bg=self.colors['input_bg'], fg=self.colors['text_primary'],
            insertbackground=self.colors['text_primary'], bd=0, justify='center',
            highlightthickness=1, highlightbackground=self.colors['border']
        )
        qty_entry.pack(side='left', padx=4, ipady=4)

        def commit_qty(_event=None, s=line_key, p=pos_index, var=qty_var, current=qty):
            if getattr(self, '_weigh_dialog_open', False):
                return
            try:
                value = float(str(var.get() or '').replace(',', '.').replace(' ', ''))
            except ValueError:
                self.update_cart_display()
                return
            if abs(value - current) < 1e-9:
                return
            self.set_cart_item_qty(s, value, p)

        qty_entry.bind('<Return>', commit_qty)
        qty_entry.bind('<FocusOut>', commit_qty)
        plus = self._qty_button(
            qty_box, "+",
            lambda s=line_key, p=pos_index, d=step: self.change_cart_item_qty(s, d, p),
            accent=True
        )
        plus.pack(side='left')
        if self._is_weigh_unit(unit):
            scale = self._scale_button(
                qty_box,
                lambda s=line_key, p=pos_index: self.weigh_cart_item(s, p)
            )
            scale.pack(side='left', padx=(8, 0))

    def change_cart_item_qty(self, line_key, delta, pos_index=None):
        pos_index = pos_index or self.active_pos_index
        self.active_pos_index = pos_index
        pos_data = self.pos_instances[pos_index]
        item = self._find_cart_line(pos_data, line_key)
        if item:
            item['qty'] = round(max(0, self._number(item.get('qty')) + self._number(delta)), 3)
            item['total'] = item['qty'] * self._number(item.get('price'))
            if item['qty'] <= 0:
                pos_data['cart'].remove(item)
        self.update_cart_display()
        self._save_active_order()

    def set_cart_item_qty(self, line_key, qty, pos_index=None):
        pos_index = pos_index or self.active_pos_index
        self.active_pos_index = pos_index
        pos_data = self.pos_instances[pos_index]
        qty = self._number(qty)
        item = self._find_cart_line(pos_data, line_key)
        if item:
            if qty <= 0:
                pos_data['cart'].remove(item)
            else:
                item['qty'] = round(qty, 3)
                item['total'] = item['qty'] * self._number(item.get('price'))
        self.update_cart_display()
        self._save_active_order()

    def weigh_cart_item(self, line_key, pos_index=None):
        pos_index = pos_index or self.active_pos_index
        pos_data = self.pos_instances[pos_index]
        item = self._find_cart_line(pos_data, line_key)
        if not item:
            return
        sku = str(item.get('sku'))
        line_key = self._cart_line_key(item)
        unit = item.get('unit', 'kg')
        price = self._number(item.get('price'))
        last_qty = {'value': self._number(item.get('qty'))}
        self._weigh_dialog_open = True
        win = tk.Toplevel(self.root)
        win.title("Tarozi")
        win.configure(bg=self.colors['bg_primary'])
        win.transient(self.root)
        win.grab_set()
        win.geometry('780x540')
        win.minsize(680, 480)
        win.resizable(True, True)
        card = tk.Frame(
            win, bg=self.colors['bg_secondary'],
            highlightbackground=self.colors['border'], highlightthickness=1
        )
        card.pack(fill='both', expand=True, padx=16, pady=16)
        keypad_wrap = tk.Frame(card, bg=self.colors['bg_primary'], width=280)
        keypad_wrap.pack(side='right', fill='y', padx=(8, 12), pady=16)
        keypad_wrap.pack_propagate(False)
        left = tk.Frame(card, bg=self.colors['bg_secondary'])
        left.pack(side='left', fill='both', expand=True, padx=18, pady=16)
        tk.Label(
            left, text=item.get('name', sku), font=ui_font(15, 'bold'),
            bg=self.colors['bg_secondary'], fg=self.colors['text_primary'],
            wraplength=340, justify='left', anchor='w'
        ).pack(anchor='w')
        tk.Label(
            left, text=f"{price:,.0f} so'm / {unit}",
            font=ui_font(10), bg=self.colors['bg_secondary'], fg=self.colors['price']
        ).pack(anchor='w', pady=(4, 8))
        qty_var = tk.StringVar(value=f"{last_qty['value']:g}".replace('.', ','))
        entry = self._dialog_labeled_entry(left, f"Tarozi ko'rsatkichi ({unit})", qty_var)

        result_box = tk.Frame(left, bg=self.colors['bg_tertiary'])
        result_box.pack(fill='x', pady=(10, 0))
        kg_lbl = tk.Label(
            result_box, text='', font=ui_font(12, 'bold'),
            bg=self.colors['bg_tertiary'], fg=self.colors['text_primary'], anchor='w'
        )
        kg_lbl.pack(fill='x', padx=10, pady=(8, 2))
        sum_lbl = tk.Label(
            result_box, text='', font=ui_font(13, 'bold'),
            bg=self.colors['bg_tertiary'], fg=self.colors['price'], anchor='w'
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
            font=ui_font(9), bg=self.colors['bg_secondary'], fg=self.colors['text_secondary'],
            anchor='w'
        ).pack(fill='x', pady=(12, 2))
        btn_frame = tk.Frame(left, bg=self.colors['bg_secondary'])
        btn_frame.pack(fill='x')

        prep_buttons = {}
        options = ["quruq", "sochniy", "oddiy"]

        def set_prep(opt):
            selected_prep.set(opt)
            for key, btn in prep_buttons.items():
                if key == opt:
                    btn.config(bg=self.colors['accent_blue'], fg=self.colors['on_accent'])
                else:
                    btn.config(bg=self.colors['bg_tertiary'], fg=self.colors['text_primary'])

        for opt in options:
            btn = tk.Button(
                btn_frame, text=opt, font=ui_font(10, 'bold'),
                bd=0, cursor='hand2', pady=7, takefocus=0,
                command=lambda o=opt: set_prep(o)
            )
            btn.pack(side='left', expand=True, fill='x', padx=3)
            prep_buttons[opt] = btn

        set_prep(selected_prep.get())

        actions = tk.Frame(left, bg=self.colors['bg_secondary'])
        actions.pack(fill='x', pady=(18, 0), side='bottom')

        def close_weigh():
            self._weigh_dialog_open = False
            try:
                win.destroy()
            except tk.TclError:
                pass

        def confirm():
            value = parse_qty()
            if value < 0:
                messagebox.showerror("Tarozi", "Miqdor manfiy bo'lmasin.", parent=win)
                return
            item['weighed'] = True
            item['prep_type'] = selected_prep.get()
            item['qty'] = round(value, 3)
            item['total'] = item['qty'] * price
            close_weigh()
            self.set_cart_item_qty(line_key, value, pos_index)

        tk.Button(
            actions, text="Tasdiqlash", command=confirm, font=ui_font(11, 'bold'),
            bg=self.colors['success'], fg=self.colors['on_accent'], bd=0, cursor='hand2', pady=9
        ).pack(fill='x')
        tk.Button(
            actions, text="Yopish", command=close_weigh, font=ui_font(10, 'bold'),
            bg=self.colors['bg_tertiary'], fg=self.colors['text_primary'], bd=0, cursor='hand2', pady=8
        ).pack(fill='x', pady=(8, 0))
        keypad = NumericKeypad(keypad_wrap, self.colors, variable=qty_var, allow_decimal=True)
        keypad.pack()
        keypad.bind_entry(entry, qty_var, allow_decimal=True)
        entry.focus_set()
        win.bind('<Return>', lambda _e: confirm())
        win.protocol('WM_DELETE_WINDOW', close_weigh)

    def _confirm_clear_cart(self):
        pos_data = self.pos_instances[self.active_pos_index]
        if not pos_data.get('cart'):
            return
        if messagebox.askyesno("Bekor qilish", "Savatdagi barcha mahsulotlar o'chirilsinmi?"):
            self.clear_cart()

    def change_selected_qty(self, delta):
        pos_data = self.pos_instances[self.active_pos_index]
        tree = pos_data.get('cart_tree')
        selected = tree.selection() if tree else ()
        if not selected:
            return
        sku = str(tree.item(selected[0], 'values')[0])
        self.change_cart_item_qty(sku, delta)

    def remove_selected_cart_item(self):
        pos_data = self.pos_instances[self.active_pos_index]
        tree = pos_data.get('cart_tree')
        selected = tree.selection() if tree else ()
        if not selected:
            return
        sku = str(tree.item(selected[0], 'values')[0])
        pos_data['cart'] = [item for item in pos_data['cart'] if str(item.get('sku')) != sku]
        self.update_cart_display()
        self._save_active_order()

    def _save_active_order(self):
        pos_data = self.pos_instances[self.active_pos_index]
        room_name = pos_data.get('room_name', f"Xona {self.active_pos_index}")
        if pos_data.get('cart'):
            previous = self.open_orders.get(room_name, {})
            self.open_orders[room_name] = {
                'room': room_name,
                'items': [dict(item) for item in pos_data['cart']],
                'waiter': previous.get('waiter', self.current_user),
                'updated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
        else:
            self.open_orders.pop(room_name, None)
        self.save_data()
        self.update_dashboard_kpis()
        if self.ethernet_server:
            self.ethernet_server.broadcast_to_clients()

    def remove_from_cart(self, item):
        pass

    def change_cart_item_quantity(self, item_to_change):
        pass

    def clear_cart(self):
        self.pos_instances[self.active_pos_index]['cart'] = []
        self.update_cart_display()
        self._save_active_order()

    def toggle_print_check(self, pos_index):
        pass

    def process_sale(self, given_amount=None):
        pos_data = self.pos_instances[self.active_pos_index]
        cart = pos_data.get('cart', [])
        if not cart:
            messagebox.showwarning('Ogohlantirish', "Savat bo'sh!")
            return

        room_name = pos_data.get('room_name', self.rooms[self.active_pos_index - 1] if self.active_pos_index <= len(self.rooms) else f"Xona {self.active_pos_index}")
        is_room = not is_takeaway(room_name) and not is_phone_order(room_name)
        service_fee_pct = getattr(self, 'service_fee_pct', 0.0) if is_room else 0.0
        items_total = sum(self._number(i.get('total')) for i in cart)
        service_fee = round(items_total * (service_fee_pct / 100.0)) if service_fee_pct > 0 else 0.0
        total_with_fee = items_total + service_fee

        payment = self._payment_dialog(total_with_fee, given_amount=given_amount, service_fee=service_fee, service_fee_pct=service_fee_pct)
        if payment is None:
            return
        try:
            sale_record = self.complete_sale(
                cart, payment, room=room_name,
                waiter=self.open_orders.get(room_name, {}).get('waiter', self.current_user),
                service_fee=service_fee, service_fee_pct=service_fee_pct
            )
        except ValueError as exc:
            messagebox.showerror("Savdo xatosi", str(exc))
            return

        if is_phone_order(room_name) and pos_data.get('phone'):
            sale_record['phone'] = pos_data['phone']
            sale_record['ready_time'] = pos_data.get('ready_time', '')
            pos_data['phone'] = ''
            pos_data['ready_time'] = ''
        self.clear_cart()
        self.save_data()
        self.update_dashboard_kpis()
        self.update_reports()
        self.update_receipts_display()
        self.update_inventory_display()
        if self.ethernet_server:
            self.ethernet_server.broadcast_to_clients()
        receipt_doc = self._generate_receipt_content(sale_record)
        self.print_receipt(sale_record)
        if getattr(self, 'show_receipt_preview_enabled', False):
            self.show_receipt_preview("Buyurtma raqami", receipt_doc)
        self._close_bill_confirm_if_room(room_name)
        self._show_next_pending_bill()

    def _payment_dialog(self, total, given_amount=None, service_fee=0, service_fee_pct=0):
        win = tk.Toplevel(self.root)
        win.title("To'lov")
        win.geometry('860x640')
        win.minsize(720, 480)
        win.resizable(True, True)
        win.configure(bg=self.colors['bg_secondary'])
        win.transient(self.root)
        win.grab_set()
        result = {}
        payment_var = tk.StringVar(value='Naqd')
        discount_var = tk.StringVar(value='0')
        if given_amount is not None and self._number(given_amount) > 0:
            cash_start = self._number(given_amount)
        else:
            cash_start = int(total) if float(total).is_integer() else total
        cash_var = tk.StringVar(value=f"{cash_start:g}".replace('.', ','))
        card_var = tk.StringVar(value='0')
        credit_var = tk.StringVar(value='0')
        customer_var = tk.StringVar()
        change_var = tk.StringVar(value="Qaytim: 0 so'm")
        fields = (
            ("To'lov turi", payment_var, ('Naqd', 'Plastik', 'Nasiya', 'Aralash')),
            ("Chegirma", discount_var, None), ("Mijoz bergan", cash_var, None),
            ("Plastik", card_var, None), ("Nasiya", credit_var, None),
            ("Mijoz telefoni", customer_var, tuple(self.customers.keys()))
        )
        tk.Label(win, text=f"Jami: {total:,.0f} so'm", font=ui_font(18, 'bold'),
                 bg=self.colors['bg_secondary'], fg=self.colors['success']).pack(pady=(12, 2))
        if service_fee > 0:
            items_subtotal = total - service_fee
            tk.Label(
                win,
                text=f"(Taomlar: {items_subtotal:,.0f} so'm   |   Xizmat haqi {service_fee_pct:g}%: {service_fee:,.0f} so'm)",
                font=ui_font(11, 'bold'), bg=self.colors['bg_secondary'], fg=self.colors['warning']
            ).pack(pady=(0, 8))
        content = tk.Frame(win, bg=self.colors['bg_secondary'])
        content.pack(fill='both', expand=True, padx=20)
        content.grid_columnconfigure(0, weight=1)
        content.grid_rowconfigure(0, weight=1)
        body_wrap, body, _body_canvas = self._make_scroll_area(content, self.colors['bg_secondary'])
        body_wrap.grid(row=0, column=0, sticky='nsew', padx=(10, 12))
        keypad_wrap = tk.Frame(content, bg=self.colors['bg_primary'])
        keypad_wrap.grid(row=0, column=1, sticky='n', padx=(0, 8), pady=4)
        keypad = NumericKeypad(keypad_wrap, self.colors, variable=cash_var, allow_decimal=True)
        keypad.pack()
        customer_widget = None
        cash_label = None
        cash_entry = None
        last_kind = {'value': None}

        for row, (label, variable, values) in enumerate(fields):
            lbl = tk.Label(body, text=label, bg=self.colors['bg_secondary'],
                           fg=self.colors['text_primary'], font=ui_font(11, 'bold'))
            lbl.grid(row=row, column=0, sticky='w', pady=8)
            if values:
                widget = ttk.Combobox(body, textvariable=variable, values=values, font=ui_font(11), width=20)
            else:
                widget = tk.Entry(
                    body, textvariable=variable, font=ui_font(11), width=22,
                    bg=self.colors['input_bg'], fg=self.colors['text_primary'],
                    insertbackground=self.colors['text_primary'], bd=0,
                    highlightthickness=1, highlightbackground=self.colors['border'],
                    highlightcolor=self.colors['accent_blue']
                )
                if label != "Mijoz telefoni":
                    keypad.bind_entry(widget, variable, allow_decimal=True)
            widget.grid(row=row, column=1, pady=8, padx=8, ipady=3)
            if label == "Mijoz telefoni":
                customer_widget = widget
            if label == "Mijoz bergan":
                cash_label = lbl
                cash_entry = widget

        tk.Label(body, textvariable=change_var, font=ui_font(13, 'bold'),
                 bg=self.colors['bg_secondary'], fg=self.colors['accent_blue']).grid(
            row=len(fields), column=0, columnspan=2, sticky='w', pady=(4, 0)
        )

        def current_final():
            return max(0, total - self._number(discount_var.get()))

        def refresh_change(*_):
            kind = payment_var.get()
            final = current_final()
            cash = self._number(cash_var.get())
            if kind == 'Naqd':
                change = max(0, cash - final)
            else:
                change = 0
            change_var.set(f"Qaytim: {change:,.0f} so'm")

        def adjust(*_):
            kind = payment_var.get()
            final = current_final()
            if cash_label is not None:
                cash_label.config(text="Mijoz bergan" if kind == 'Naqd' else "Naqd")
            if last_kind['value'] != kind:
                if kind == 'Naqd':
                    cash_var.set(f"{final:g}")
                    card_var.set('0')
                    credit_var.set('0')
                elif kind == 'Plastik':
                    cash_var.set('0')
                    card_var.set(f"{final:g}")
                    credit_var.set('0')
                elif kind == 'Nasiya':
                    cash_var.set('0')
                    card_var.set('0')
                    credit_var.set(f"{final:g}")
                last_kind['value'] = kind
            refresh_change()

        payment_var.trace_add('write', adjust)
        discount_var.trace_add('write', lambda *_: (adjust() if payment_var.get() != 'Aralash' else refresh_change()))
        cash_var.trace_add('write', refresh_change)
        last_kind['value'] = payment_var.get()
        refresh_change()
        if cash_entry is not None:
            cash_entry.focus_set()
            keypad.set_target(cash_var, allow_decimal=True)

        def submit():
            try:
                kind = payment_var.get()
                discount = self._number(discount_var.get())
                cash_entered = self._number(cash_var.get())
                card = self._number(card_var.get())
                credit = self._number(credit_var.get())
                final = total - discount
                if discount < 0 or final < 0:
                    raise ValueError("Chegirma noto'g'ri")
                if kind == 'Naqd':
                    if cash_entered + 1e-9 < final:
                        raise ValueError("Mijoz bergan pul hisobdan kam")
                    given = cash_entered
                    change = given - final
                    cash = final
                else:
                    if abs(cash_entered + card + credit - final) > 0.01:
                        raise ValueError("To'lov qismlari yakuniy summaga teng emas")
                    given = final
                    change = 0
                    cash = cash_entered
                if credit > 0 and customer_var.get().strip() not in self.customers:
                    raise ValueError("Nasiya uchun mavjud mijozni tanlang yoki avval mijoz qo'shing")
                data = {
                    'payment_type': kind, 'discount': discount,
                    'cash_amount': cash, 'card_amount': card,
                    'credit_amount': credit, 'given_amount': given,
                    'change_amount': change,
                    'customer_phone': customer_var.get().strip()
                }
            except ValueError as exc:
                messagebox.showerror("Xato", str(exc), parent=win)
                return
            result.update(data)
            win.destroy()

        def add_payment_customer():
            phone = self.add_customer_from_sale()
            if phone:
                customer_var.set(phone)
                if customer_widget is not None:
                    customer_widget.configure(values=tuple(self.customers.keys()))

        actions = tk.Frame(win, bg=self.colors['bg_secondary'])
        actions.pack(fill='x', padx=30, pady=18)
        tk.Button(actions, text="➕ Mijoz qo'shish", command=add_payment_customer,
                  bg=self.colors['accent_blue'], fg=self.colors['on_accent'], bd=0, padx=16, pady=10,
                  font=ui_font(11, 'bold'), cursor='hand2').pack(side='left')
        tk.Button(actions, text="✓ Tasdiqlash", command=submit,
                  bg=self.colors['success'], fg=self.colors['on_accent'], bd=0, padx=26, pady=10,
                  font=ui_font(13, 'bold'), cursor='hand2').pack(side='right')
        win.wait_window()
        return result or None

    def complete_sale(self, cart, payment, room='-', waiter=None, service_fee=0.0, service_fee_pct=0.0):
        items_total = sum(self._number(x.get('total', self._number(x.get('qty')) * self._number(x.get('price')))) for x in cart)
        total = items_total + service_fee
        discount = self._number(payment.get('discount'))
        final_total = total - discount
        cash = self._number(payment.get('cash_amount'))
        card = self._number(payment.get('card_amount'))
        credit = self._number(payment.get('credit_amount'))
        if final_total < 0 or min(cash, card, credit) < 0 or abs(cash + card + credit - final_total) > 0.01:
            raise ValueError("To'lov taqsimoti noto'g'ri")
        phone = str(payment.get('customer_phone', '')).strip()
        if credit > 0 and phone not in self.customers:
            raise ValueError("Nasiya uchun mijoz talab qilinadi")
        if phone and phone not in self.customers:
            phone = ''
        sale_items = []
        for original in cart:
            item = dict(original)
            sku = str(item.get('sku', ''))
            qty = self._number(item.get('qty'))
            inv = self.inventory.get(sku)
            item['cost_price'] = self._number(item.get('cost_price', inv.get('cost_price', 0) if inv else 0))
            item['total'] = self._number(item.get('total', qty * self._number(item.get('price'))))
            sale_items.append(item)
        sale = {
            'sale_id': self.next_sale_id, 'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'items': sale_items, 'total': total, 'discount': discount, 'final_total': final_total,
            'service_fee': service_fee, 'service_fee_pct': service_fee_pct,
            'payment_type': payment.get('payment_type', 'Naqd'), 'cash_amount': cash,
            'card_amount': card, 'credit_amount': credit,
            'given_amount': self._number(payment.get('given_amount', cash + card + credit)),
            'change_amount': self._number(payment.get('change_amount', 0)),
            'customer_phone': phone,
            'cashier': self.current_user, 'room': room, 'waiter': waiter or self.current_user,
            'status': 'completed', 'returns': []
        }
        for item in sale_items:
            sku = str(item.get('sku'))
            if sku in self.inventory:
                self.inventory[sku]['quantity'] = max(
                    0, self._number(self.inventory[sku].get('quantity')) - self._number(item.get('qty'))
                )
        if phone:
            customer = self.customers[phone]
            customer['total_spent'] = self._number(customer.get('total_spent')) + final_total
            customer['debt'] = self._number(customer.get('debt')) + credit
            customer.setdefault('purchases', []).append({
                'date': sale['date'], 'sale_id': sale['sale_id'], 'amount': final_total,
                'credit': credit, 'items': [dict(x) for x in sale_items]
            })
        self.sales_history.append(sale)
        self.next_sale_id += 1
        return sale

    def _receipt_name(self):
        name = (self.custom_receipt_name.get() or self.custom_program_name or 'Oshxona').strip()
        return name

    def _generate_receipt_content(self, sale_record):
        has_logo = bool(self.data.get('receipt_logo_path') and os.path.exists(self.data.get('receipt_logo_path')))
        return build_customer_receipt(self._receipt_name(), sale_record or {}, has_logo=has_logo)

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

    def print_kitchen_check(self):
        pos_data = self.pos_instances[self.active_pos_index]
        cart = pos_data.get('cart', [])
        if not cart:
            messagebox.showwarning('Ogohlantirish', "Savat bo'sh!")
            return
        room_name = pos_data.get('room_name', self.rooms[self.active_pos_index - 1] if self.active_pos_index <= len(self.rooms) else f"Xona {self.active_pos_index}")
        phone = ''
        ready_time = ''
        if is_phone_order(room_name):
            initial_info = {'phone': pos_data.get('phone', ''), 'ready_time': pos_data.get('ready_time', '')}
            info = self.ask_customer_phone(room_name, initial_info)
            if not info or not info.get('phone'):
                return
            phone = info['phone']
            ready_time = info.get('ready_time', '')
            pos_data['phone'] = phone
            pos_data['ready_time'] = ready_time
        order = {
            'order_id': self.next_sale_id,
            'sale_id': self.next_sale_id,
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'room': room_name,
            'phone': phone,
            'ready_time': ready_time,
            'waiter': self.open_orders.get(room_name, {}).get('waiter', self.current_user),
            'items': [dict(item) for item in cart]
        }
        pos_data['kitchen_sent'] = True
        self.kitchen_tickets.append(order)
        self._save_active_order()
        self._print_kitchen_flow(order)

    def _print_kitchen_flow(self, order, preview=None):
        has_logo = bool(self.data.get('receipt_logo_path') and os.path.exists(self.data.get('receipt_logo_path')))
        if preview is None:
            preview = getattr(self, 'show_receipt_preview_enabled', False)
        if is_phone_order(order.get('room')):
            # Telefon buyurtmasi: faqat bitta narxsiz oshpaz cheki
            phone_doc = build_phone_kitchen_receipt(self._receipt_name(), order, has_logo=has_logo)
            self._print_text(phone_doc)
            if preview:
                self.show_receipt_preview("Telefon buyurtmasi", phone_doc)
            return
        kitchen_doc = self._generate_kitchen_receipt(order)
        if is_takeaway(order.get('room')):
            guest_doc = build_takeaway_customer_ticket(self._receipt_name(), order, has_logo=has_logo)
            self._print_text(guest_doc)
            self._print_text(kitchen_doc)
            if preview:
                self.show_receipt_preview("Buyurtma raqami", guest_doc)
                self.show_receipt_preview("Oshpaz cheki", kitchen_doc)
            return
        self._print_text(kitchen_doc)
        if preview:
            self.show_receipt_preview("Oshpaz cheki", kitchen_doc)

    def _generate_kitchen_receipt(self, order):
        has_logo = bool(self.data.get('receipt_logo_path') and os.path.exists(self.data.get('receipt_logo_path')))
        return build_kitchen_receipt(self._receipt_name(), order or {}, has_logo=has_logo)

    def show_receipt_preview(self, title, content):
        doc = as_receipt_doc(content)
        win = tk.Toplevel(self.root)
        win.title(title)
        win.geometry('420x720')
        win.minsize(320, 360)
        win.resizable(True, True)
        win.configure(bg='white')

        logo_path = self.data.get('receipt_logo_path', '')
        if logo_path and os.path.exists(logo_path):
            try:
                from PIL import Image, ImageTk
                img = Image.open(logo_path)
                img.thumbnail((140, 70))
                photo = ImageTk.PhotoImage(img)
                logo_lbl = tk.Label(win, image=photo, bg='white')
                logo_lbl.image = photo
                logo_lbl.pack(pady=(12, 0))
            except Exception:
                pass

        text_host = tk.Frame(win, bg='white')
        text_host.pack(fill='both', expand=True, padx=10, pady=10)
        text = tk.Text(text_host, font=('Courier New', 13), bg='white', fg='black',
                       padx=18, pady=16, wrap='none')
        self._attach_tree_scroll(text)
        for style, font in PREVIEW_FONTS.items():
            text.tag_configure(
                style,
                font=font,
                foreground=PREVIEW_COLORS.get(style, '#111111'),
                justify=PREVIEW_JUSTIFY.get(style, 'left'),
                spacing1=8 if style == 'label' else 1,
                spacing3=6 if style in ('title', 'amount') else 2,
            )
        for line in doc.lines:
            start = text.index('end-1c')
            text.insert('end', line.text + '\n')
            text.tag_add(line.style, start, 'end-1c')
        text.config(state='disabled')
        buttons = tk.Frame(win, bg='white')
        buttons.pack(fill='x', padx=10, pady=(0, 10))
        tk.Button(buttons, text="🖨 Printerga chiqarish",
                  command=lambda: self._print_text(doc),
                  bg=self.colors['accent_blue'], fg=self.colors['on_accent'], bd=0,
                  padx=15, pady=8).pack(side='left')
        tk.Button(buttons, text="Yopish", command=win.destroy,
                  bg=self.colors['bg_tertiary'], fg=self.colors['on_accent'], bd=0,
                  padx=15, pady=8).pack(side='right')

    def _current_receipt_printer(self):
        pos = self.pos_instances.get(getattr(self, 'active_pos_index', 1), {})
        var = pos.get('printer_var')
        if var is not None:
            chosen = var.get().strip()
            if chosen:
                return chosen
        if hasattr(self, 'settings_printer_var'):
            chosen = self.settings_printer_var.get().strip()
            if chosen:
                return chosen
        return (self.receipt_printer_name or '').strip()

    def _print_text(self, content, open_drawer=False):
        try:
            print_raw_text(
                content, self._current_receipt_printer(), 'REM Fish chek',
                open_drawer=open_drawer
            )
        except Exception as exc:
            if win32print and os.name == 'nt':
                messagebox.showerror('Printer xatosi', str(exc))
                return
            print(as_receipt_doc(content).to_text())
            messagebox.showinfo('Printer', "Chek konsolga chiqarildi. Windowsda standart printer ishlatiladi.")

    def print_receipt(self, sale_record):
        cash = self._number(sale_record.get('cash_amount'))
        pay_type = str(sale_record.get('payment_type', '')).lower()
        open_drawer = cash > 0 or pay_type in ('naqd', 'aralash')
        self._print_text(self._generate_receipt_content(sale_record), open_drawer=open_drawer)

    def open_inventory_browser(self):
        pass

    def generate_random_barcode(self):
        return str(random.randint(100000000000, 999999999999))

    def create_inventory_page(self):
        page, inner = self._page_shell('inventory')

        # Header Title
        form_head = tk.Frame(inner, bg=self.colors['bg_primary'])
        form_head.pack(fill='x', padx=10, pady=(10, 5))
        tk.Label(
            form_head, text="📦 OMBOR BOSHQARUVI", font=ui_font(16, 'bold'),
            bg=self.colors['bg_primary'], fg=self.colors['text_primary']
        ).pack(side='left')

        # Form Card Container
        form_card = tk.Frame(
            inner, bg=self.colors['bg_secondary'],
            highlightbackground=self.colors['border'], highlightthickness=1
        )
        form_card.pack(fill='x', padx=10, pady=(0, 10))

        # Variables
        self.inv_sku_var = tk.StringVar()
        self.inv_name_var = tk.StringVar()
        self.inv_qty_var = tk.StringVar()
        self.inv_unit_var = tk.StringVar(value='dona')
        self.inv_min_var = tk.StringVar(value='5')
        self.inv_cost_var = tk.StringVar()
        self.inv_supplier_var = tk.StringVar()
        self.inv_category_var = tk.StringVar()
        self.inv_price_var = tk.StringVar()
        self.inv_expiry_var = tk.StringVar()

        # Grid container inside form_card
        grid_frame = tk.Frame(form_card, bg=self.colors['bg_secondary'])
        grid_frame.pack(side='left', fill='both', expand=True, padx=12, pady=10)

        # Custom entry styling helper
        def make_entry(parent, var, width=12):
            return tk.Entry(
                parent, textvariable=var, font=ui_font(10), width=width,
                bg=self.colors['input_bg'], fg=self.colors['text_primary'],
                insertbackground=self.colors['text_primary'], bd=0,
                highlightthickness=1, highlightbackground=self.colors['border'],
                highlightcolor=self.colors['accent_blue']
            )

        def make_label(parent, text):
            return tk.Label(
                parent, text=text, font=ui_font(9, 'bold'),
                bg=self.colors['bg_secondary'], fg=self.colors['text_primary']
            )

        def make_blue_btn(parent, text, command):
            return tk.Button(
                parent, text=text, command=command, font=ui_font(9, 'bold'),
                bg='#2980b9', fg='#ffffff', bd=0, cursor='hand2', padx=6, pady=2
            )

        # Row 0
        r0 = tk.Frame(grid_frame, bg=self.colors['bg_secondary'])
        r0.pack(fill='x', pady=4)

        make_label(r0, "SKU:").pack(side='left', padx=(0, 4))
        sku_entry = make_entry(r0, self.inv_sku_var, 14)
        sku_entry.pack(side='left', padx=(0, 2), ipady=3)
        sku_entry.bind('<FocusOut>', lambda _e: self._fill_form_from_sku('inventory'))
        sku_entry.bind('<Return>', lambda _e: self._fill_form_from_sku('inventory'))
        sku_entry.bind('<KeyRelease>', lambda _e: self._schedule_sku_fill('inventory'))
        make_blue_btn(r0, "Barcode", lambda: self.inv_sku_var.set(self.generate_random_barcode())).pack(side='left', padx=(0, 15))

        make_label(r0, "Nomi:").pack(side='left', padx=(0, 4))
        make_entry(r0, self.inv_name_var, 20).pack(side='left', padx=(0, 15), ipady=3)

        make_label(r0, "Miqdor:").pack(side='left', padx=(0, 4))
        make_entry(r0, self.inv_qty_var, 8).pack(side='left', padx=(0, 4), ipady=3)

        rb_frame = tk.Frame(r0, bg=self.colors['bg_secondary'])
        rb_frame.pack(side='left', padx=(0, 15))
        tk.Radiobutton(
            rb_frame, text="dona", variable=self.inv_unit_var, value='dona',
            bg=self.colors['bg_secondary'], fg=self.colors['text_primary'],
            selectcolor=self.colors['bg_primary'], font=ui_font(9), activebackground=self.colors['bg_secondary']
        ).pack(side='left')
        tk.Radiobutton(
            rb_frame, text="kg", variable=self.inv_unit_var, value='kg',
            bg=self.colors['bg_secondary'], fg=self.colors['text_primary'],
            selectcolor=self.colors['bg_primary'], font=ui_font(9), activebackground=self.colors['bg_secondary']
        ).pack(side='left', padx=(4, 0))

        make_label(r0, "Min:").pack(side='left', padx=(0, 4))
        make_entry(r0, self.inv_min_var, 6).pack(side='left', padx=(0, 15), ipady=3)

        make_label(r0, "Sotib olish narxi:").pack(side='left', padx=(0, 4))
        make_entry(r0, self.inv_cost_var, 12).pack(side='left', ipady=3)

        # Row 1
        r1 = tk.Frame(grid_frame, bg=self.colors['bg_secondary'])
        r1.pack(fill='x', pady=4)

        make_label(r1, "Yetkazib beruvchi:").pack(side='left', padx=(0, 4))
        self.inv_supplier_combo = ttk.Combobox(
            r1, textvariable=self.inv_supplier_var, values=list(self.suppliers.keys()),
            font=ui_font(9), width=16
        )
        self.inv_supplier_combo.pack(side='left', padx=(0, 2))
        make_blue_btn(r1, "+", self.add_supplier_inv).pack(side='left', padx=(0, 15))

        make_label(r1, "Kategoriya:").pack(side='left', padx=(0, 4))
        self.inv_category_combo = ttk.Combobox(
            r1, textvariable=self.inv_category_var, values=self._all_categories(),
            font=ui_font(9), width=16
        )
        self.inv_category_combo.pack(side='left', padx=(0, 15))

        make_label(r1, "Sotish narxi:").pack(side='left', padx=(0, 4))
        make_entry(r1, self.inv_price_var, 12).pack(side='left', padx=(0, 15), ipady=3)

        make_label(r1, "Yaroqlilik muddati:").pack(side='left', padx=(0, 4))
        make_entry(r1, self.inv_expiry_var, 12).pack(side='left', padx=(0, 2), ipady=3)
        make_blue_btn(r1, "Sana", lambda: self.inv_expiry_var.set(datetime.now().strftime('%Y-%m-%d'))).pack(side='left')

        # Right side "+ Qo'shish" button
        btn_frame = tk.Frame(form_card, bg=self.colors['bg_secondary'])
        btn_frame.pack(side='right', fill='y', padx=12, pady=10)
        tk.Button(
            btn_frame, text="+ Qo'shish", command=self.submit_inventory_form,
            bg='#2ecc71', fg='#ffffff', font=ui_font(12, 'bold'),
            bd=0, cursor='hand2', padx=20, pady=12
        ).pack(fill='both', expand=True)

        # Treeview Data Table
        tree_card = tk.Frame(
            inner, bg=self.colors['bg_secondary'],
            highlightbackground=self.colors['border'], highlightthickness=1
        )
        tree_card.pack(fill='both', expand=True, padx=10, pady=(0, 5))

        columns = ('sku', 'name', 'category', 'qty', 'unit', 'min', 'cost')
        tree_host = self._tree_host(tree_card, padx=8, pady=8)
        self.inventory_tree = ttk.Treeview(tree_host, columns=columns, show='headings')
        headings = {
            'sku': 'SKU', 'name': 'Mahsulot', 'category': 'Kategoriya',
            'qty': 'Miqdor', 'unit': 'Birlik', 'min': 'Min', 'cost': 'Sotib olish narxi'
        }
        for column in columns:
            self.inventory_tree.heading(column, text=headings[column])
            self.inventory_tree.column(column, width=110 if column != 'name' else 220)

        self._attach_tree_scroll(self.inventory_tree)
        self.inventory_tree.bind('<Double-1>', lambda _e: self.fill_inventory_form_from_selection())
        self.inventory_tree.bind('<<TreeviewSelect>>', lambda _e: self.fill_inventory_form_from_selection())

        # Action Buttons row (above bottom bar, right aligned)
        actions_bar = tk.Frame(inner, bg=self.colors['bg_primary'])
        actions_bar.pack(fill='x', padx=10, pady=(0, 5))

        tk.Button(
            actions_bar, text="🗑 Tanlangan mahsulotni o'chirish", command=self.delete_selected_inventory_item,
            bg='#e74c3c', fg='#ffffff', font=ui_font(10, 'bold'), bd=0, padx=14, pady=7, cursor='hand2'
        ).pack(side='right', padx=(6, 0))

        tk.Button(
            actions_bar, text="🏷 Barcode Chop Etish", command=self.prepare_barcode_print,
            bg='#6c5ce7', fg='#ffffff', font=ui_font(10, 'bold'), bd=0, padx=14, pady=7, cursor='hand2'
        ).pack(side='right')

        # Bottom Barcode Print Bar
        bottom_bar = tk.Frame(inner, bg=self.colors['bg_secondary'], highlightbackground=self.colors['border'], highlightthickness=1)
        bottom_bar.pack(fill='x', padx=10, pady=(0, 10))

        b_inner = tk.Frame(bottom_bar, bg=self.colors['bg_secondary'])
        b_inner.pack(fill='x', padx=10, pady=8)

        self.inv_barcode_sku_var = tk.StringVar()
        self.inv_barcode_qty_var = tk.StringVar(value='1')
        self.inv_barcode_printer_var = tk.StringVar(value=self.barcode_printer_name or self.receipt_printer_name or "")

        make_label(b_inner, "Barcode SKU:").pack(side='left', padx=(0, 4))
        make_entry(b_inner, self.inv_barcode_sku_var, 14).pack(side='left', padx=(0, 15), ipady=3)

        make_label(b_inner, "Miqdor:").pack(side='left', padx=(0, 4))
        make_entry(b_inner, self.inv_barcode_qty_var, 5).pack(side='left', padx=(0, 10), ipady=3)

        tk.Button(
            b_inner, text="Chop Etish", command=self.print_barcode_action,
            bg='#2ecc71', fg='#ffffff', font=ui_font(10, 'bold'), bd=0, padx=12, pady=5, cursor='hand2'
        ).pack(side='left', padx=(0, 20))

        make_label(b_inner, "Printer:").pack(side='left', padx=(0, 4))
        printers = self.get_printer_list()
        printer_combo = ttk.Combobox(
            b_inner, textvariable=self.inv_barcode_printer_var, values=printers,
            font=ui_font(9), width=24
        )
        printer_combo.bind('<Button-1>', lambda _e, c=printer_combo: self.refresh_printer_combo(c))
        printer_combo.pack(side='left', padx=(0, 8))

        tk.Button(
            b_inner, text="Eslab Qolish", command=self.save_barcode_printer_choice,
            bg='#2980b9', fg='#ffffff', font=ui_font(10, 'bold'), bd=0, padx=12, pady=5, cursor='hand2'
        ).pack(side='left')

        self.update_inventory_display()
        return page

    def add_supplier_inv(self):
        self.add_supplier()
        if hasattr(self, 'inv_supplier_combo'):
            self.inv_supplier_combo.config(values=list(self.suppliers.keys()))

    def clear_inventory_form(self):
        if not hasattr(self, 'inv_sku_var'):
            return
        self.inv_sku_var.set('')
        self.inv_name_var.set('')
        self.inv_qty_var.set('')
        self.inv_unit_var.set('dona')
        self.inv_min_var.set('5')
        self.inv_cost_var.set('')
        self.inv_supplier_var.set('')
        self.inv_category_var.set('')
        self.inv_price_var.set('')
        self.inv_expiry_var.set('')

    def fill_inventory_form_from_selection(self):
        selected = self.inventory_tree.selection() if hasattr(self, 'inventory_tree') else ()
        if not selected:
            return
        sku = str(selected[0])
        item = self.inventory.get(sku, {})
        self.inv_sku_var.set(sku)
        self.inv_name_var.set(item.get('name', ''))
        self.inv_qty_var.set('')
        self.inv_unit_var.set(item.get('unit', 'dona'))
        self.inv_min_var.set(str(item.get('min_stock', 5)))
        self.inv_cost_var.set(str(item.get('cost_price', '')))
        self.inv_supplier_var.set(item.get('supplier', ''))
        self.inv_category_var.set(item.get('category', ''))
        self.inv_price_var.set(str(item.get('selling_price', '')))
        self.inv_expiry_var.set(item.get('expiry_date', ''))
        self.inv_barcode_sku_var.set(sku)

    def submit_inventory_form(self):
        if not hasattr(self, 'inv_sku_var'):
            return
        sku = self.inv_sku_var.get().strip()
        name = self.inv_name_var.get().strip()
        qty_raw = self.inv_qty_var.get().strip()

        if not sku:
            sku = self.generate_random_barcode()
        if not name:
            messagebox.showerror("Ombor", "Mahsulot nomini kiriting.")
            return

        try:
            qty = float(qty_raw.replace(',', '.')) if qty_raw else 0
        except ValueError:
            messagebox.showerror("Ombor", "Miqdorni to'g'ri kiriting.")
            return

        unit = self.inv_unit_var.get().strip() or 'dona'
        try:
            cost = float(str(self.inv_cost_var.get() or 0).replace(',', '.') or 0)
            price = float(str(self.inv_price_var.get() or 0).replace(',', '.') or 0)
            minimum = float(str(self.inv_min_var.get() or 5).replace(',', '.') or 5)
        except ValueError:
            messagebox.showerror("Ombor", "Narx yoki minimum miqdorini to'g'ri kiriting.")
            return

        expiry_date = self.inv_expiry_var.get().strip()
        if expiry_date:
            try:
                parser.parse(expiry_date)
            except (ValueError, TypeError):
                messagebox.showerror("Ombor", "Yaroqlilik sanasi YYYY-MM-DD formatida bo'lsin.")
                return

        supplier = self.inv_supplier_var.get().strip()
        category = self.inv_category_var.get().strip()

        if supplier:
            self.suppliers.setdefault(supplier, {
                'name': supplier, 'added_date': datetime.now().strftime('%Y-%m-%d')
            })

        existing = self.inventory.get(sku, {})
        self.inventory[sku] = {
            **existing, 'sku': sku, 'name': name,
            'quantity': self._number(existing.get('quantity')) + qty, 'unit': unit,
            'cost_price': cost, 'selling_price': price, 'min_stock': minimum,
            'supplier': supplier, 'category': category, 'expiry_date': expiry_date
        }

        self.save_data()
        self.update_inventory_display()
        self.refresh_pos_product_lists()
        self._refresh_category_combos()
        self.clear_inventory_form()
        messagebox.showinfo("Ombor", f"{name} ({sku}) omborga saqlandi.")

    def set_expiry_date(self):
        pass

    def add_inventory(self):
        self.submit_inventory_form()

    def update_inventory_display(self):
        if not hasattr(self, 'inventory_tree'):
            return
        self.inventory_tree.delete(*self.inventory_tree.get_children())
        for sku, item in sorted(self.inventory.items(), key=lambda row: row[1].get('name', '')):
            tag = 'low' if float(item.get('quantity', 0)) <= float(item.get('min_stock', 5)) else ''
            expiry = item.get('expiry_date', '')
            expired = bool(expiry and self._record_date({'date': expiry}) < datetime.now())
            self.inventory_tree.insert('', 'end', iid=str(sku), values=(
                sku, item.get('name', ''), item.get('category', ''),
                f"{float(item.get('quantity', 0)):g}",
                item.get('unit', 'dona'),
                f"{float(item.get('min_stock', 5)):g}",
                f"{float(item.get('cost_price', 0)):,.0f}"
            ), tags=('expired' if expired else tag,))
        self.inventory_tree.tag_configure('low', foreground=self.colors['warning'])
        self.inventory_tree.tag_configure('expired', foreground=self.colors['danger'])

    def prepare_barcode_print(self):
        selected = self.inventory_tree.selection() if hasattr(self, 'inventory_tree') else ()
        if selected:
            self.inv_barcode_sku_var.set(str(selected[0]))
        else:
            messagebox.showinfo("Barcode", "Avval jadvaldan mahsulotni tanlang.")

    def print_barcode_action(self):
        sku = self.inv_barcode_sku_var.get().strip()
        if not sku:
            messagebox.showwarning("Barcode", "Barcode SKU kiritilmadi.")
            return
        messagebox.showinfo("Barcode", f"SKU: {sku} uchun barcode chop etish yuborildi.")

    def save_barcode_printer_choice(self):
        chosen = self.inv_barcode_printer_var.get().strip() if hasattr(self, 'inv_barcode_printer_var') else ""
        self.barcode_printer_name = chosen
        self.save_config()
        messagebox.showinfo("Printer", f"Barcode printeri saqlandi:\n{chosen or 'Standart'}")

    def add_supplier(self):
        name = simpledialog.askstring("Yetkazuvchi", "Yetkazuvchi nomi:")
        if not name or not name.strip():
            return
        phone = simpledialog.askstring("Yetkazuvchi", "Telefon:") or ''
        self.suppliers[name.strip()] = {
            **self.suppliers.get(name.strip(), {}), 'name': name.strip(), 'phone': phone.strip(),
            'added_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        self.save_data()

    def print_barcode_from_selection(self):
        self.prepare_barcode_print()

    def delete_selected_inventory_item(self):
        selected = self.inventory_tree.selection() if hasattr(self, 'inventory_tree') else ()
        if selected and messagebox.askyesno("Tasdiqlash", "Tanlangan mahsulot ombordan o'chirilsinmi?"):
            self.inventory.pop(str(selected[0]), None)
            self.save_data()
            self.update_inventory_display()
            self.refresh_pos_product_lists()

    def create_products_page(self):
        page, inner = self._page_shell('products')
        self.page_header(inner, "🍽️", "Menyu", "Oshxonada sotiladigan taom va mahsulotlar")

        form_card = tk.Frame(
            inner, bg=self.colors['bg_secondary'],
            highlightbackground=self.colors['border'], highlightthickness=1
        )
        form_card.pack(fill='x', padx=10, pady=(0, 10))
        grid = tk.Frame(form_card, bg=self.colors['bg_secondary'])
        grid.pack(side='left', fill='both', expand=True, padx=12, pady=10)

        self.prod_sku_var = tk.StringVar()
        self.prod_name_var = tk.StringVar()
        self.prod_category_var = tk.StringVar()
        self.prod_price_var = tk.StringVar()
        self.prod_unit_var = tk.StringVar(value='dona')

        def make_entry(parent, var, width=12):
            return tk.Entry(
                parent, textvariable=var, font=ui_font(10), width=width,
                bg=self.colors['input_bg'], fg=self.colors['text_primary'],
                insertbackground=self.colors['text_primary'], bd=0,
                highlightthickness=1, highlightbackground=self.colors['border'],
                highlightcolor=self.colors['accent_blue']
            )

        def make_label(parent, text):
            return tk.Label(
                parent, text=text, font=ui_font(9, 'bold'),
                bg=self.colors['bg_secondary'], fg=self.colors['text_primary']
            )

        row = tk.Frame(grid, bg=self.colors['bg_secondary'])
        row.pack(fill='x', pady=4)
        make_label(row, "SKU:").pack(side='left', padx=(0, 4))
        sku_entry = make_entry(row, self.prod_sku_var, 14)
        sku_entry.pack(side='left', padx=(0, 2), ipady=3)
        sku_entry.bind('<FocusOut>', lambda _e: self._fill_form_from_sku('products'))
        sku_entry.bind('<Return>', lambda _e: self._fill_form_from_sku('products'))
        sku_entry.bind('<KeyRelease>', lambda _e: self._schedule_sku_fill('products'))
        tk.Button(
            row, text="Barcode", command=lambda: self.prod_sku_var.set(self.generate_random_barcode()),
            font=ui_font(9, 'bold'), bg='#2980b9', fg='#ffffff', bd=0, cursor='hand2', padx=6, pady=2
        ).pack(side='left', padx=(0, 15))
        make_label(row, "Nomi:").pack(side='left', padx=(0, 4))
        make_entry(row, self.prod_name_var, 20).pack(side='left', padx=(0, 15), ipady=3)
        make_label(row, "Kategoriya:").pack(side='left', padx=(0, 4))
        self.prod_category_combo = ttk.Combobox(
            row, textvariable=self.prod_category_var, values=self._all_categories(),
            font=ui_font(9), width=16
        )
        self.prod_category_combo.pack(side='left', padx=(0, 15))
        make_label(row, "Narxi:").pack(side='left', padx=(0, 4))
        make_entry(row, self.prod_price_var, 12).pack(side='left', padx=(0, 15), ipady=3)
        make_label(row, "Birlik:").pack(side='left', padx=(0, 4))
        ttk.Combobox(
            row, textvariable=self.prod_unit_var, values=MEASURE_UNITS,
            font=ui_font(9), width=8, state='readonly'
        ).pack(side='left')

        tk.Button(
            form_card, text="+ Qo'shish", command=self.submit_product_form,
            bg='#2ecc71', fg='#ffffff', font=ui_font(12, 'bold'),
            bd=0, cursor='hand2', padx=20, pady=12
        ).pack(side='right', fill='y', padx=12, pady=10)

        toolbar = tk.Frame(inner, bg=self.colors['bg_primary'])
        toolbar.pack(fill='x', padx=8, pady=(0, 8))
        tk.Button(toolbar, text="+ Kategoriya", command=self.add_category,
                  bg=self.colors['accent_blue'], fg=self.colors['on_accent'], bd=0, padx=15, pady=9).pack(side='left')
        tk.Button(toolbar, text="O'chirish", command=self.delete_product,
                  bg=self.colors['danger'], fg=self.colors['on_accent'], bd=0, padx=15, pady=9).pack(side='left', padx=8)
        tk.Button(toolbar, text="Kategoriyani o'chirish", command=self.delete_category,
                  bg=self.colors['warning'], fg=self.colors['on_accent'], bd=0, padx=15, pady=9).pack(side='left')
        self.product_filter_var = tk.StringVar()
        search = tk.Entry(toolbar, textvariable=self.product_filter_var, font=('Arial', 11),
                          bg=self.colors['bg_tertiary'], fg=self.colors['text_primary'],
                          insertbackground=self.colors['text_primary'], bd=0)
        search.pack(side='right', fill='x', expand=True, padx=(30, 0), ipady=7)
        search.bind('<KeyRelease>', lambda _e: self.update_products_tree())
        columns = ('sku', 'name', 'category', 'qty', 'unit', 'price')
        tree_host = self._tree_host(inner, padx=8, pady=(0, 8))
        self.products_admin_tree = ttk.Treeview(tree_host, columns=columns, show='headings')
        for column, title, width in (
            ('sku', 'Kod', 120), ('name', 'Taom nomi', 300),
            ('category', 'Kategoriya', 180), ('qty', 'Qoldiq', 100),
            ('unit', 'Birlik', 80), ('price', 'Narxi', 140)
        ):
            self.products_admin_tree.heading(column, text=title)
            self.products_admin_tree.column(column, width=width)
        self._attach_tree_scroll(self.products_admin_tree)
        self.update_products_tree()
        return page

    def add_category(self):
        name = simpledialog.askstring("Kategoriya", "Kategoriya nomi:")
        if name and name.strip():
            self.products.setdefault(name.strip(), [])
            self.save_data()
            self.update_products_tree()
            self._refresh_category_combos()

    def add_product(self):
        self.submit_product_form()

    def submit_product_form(self):
        if not hasattr(self, 'prod_sku_var'):
            return
        sku = self.prod_sku_var.get().strip() or self.generate_random_barcode()
        name = self.prod_name_var.get().strip()
        category = self.prod_category_var.get().strip() or 'Menyu'
        unit = self.prod_unit_var.get().strip() or 'dona'
        if not name:
            messagebox.showerror("Taom", "Taom nomini kiriting.")
            return
        try:
            price = float(str(self.prod_price_var.get() or 0).replace(',', '.') or 0)
        except ValueError:
            messagebox.showerror("Taom", "Narxni to'g'ri kiriting.")
            return
        found = self._find_any_by_sku(sku)
        if found and found.get('source') == 'inventory':
            item = self.inventory[sku]
            item['name'] = name
            item['category'] = category
            item['unit'] = unit
            item['selling_price'] = price
        else:
            for cat, items in list(self.products.items()):
                self.products[cat] = [row for row in items if str(row.get('sku')) != sku]
            self.products.setdefault(category, []).append({
                'sku': sku, 'name': name, 'price': price, 'unit': unit
            })
        self.save_data()
        self.update_products_tree()
        self.update_inventory_display()
        self.refresh_pos_product_lists()
        self._refresh_category_combos()
        self.prod_sku_var.set('')
        self.prod_name_var.set('')
        self.prod_price_var.set('')
        messagebox.showinfo("Taom", f"{name} ({sku}) saqlandi.")

    def _schedule_sku_fill(self, target):
        attr = f'_sku_fill_job_{target}'
        prev = getattr(self, attr, None)
        if prev:
            try:
                self.root.after_cancel(prev)
            except Exception:
                pass
        setattr(self, attr, self.root.after(350, lambda: self._fill_form_from_sku(target)))
        sku = ''
        if target == 'inventory' and hasattr(self, 'inv_sku_var'):
            sku = self.inv_sku_var.get().strip()
        elif target == 'products' and hasattr(self, 'prod_sku_var'):
            sku = self.prod_sku_var.get().strip()
        elif target == 'fish' and hasattr(self, 'af_sku_var'):
            sku = self.af_sku_var.get().strip()
        found = self._find_any_by_sku(sku)
        if not found:
            return
        if target == 'inventory' and hasattr(self, 'inv_name_var'):
            self.inv_name_var.set(found.get('name', ''))
            self.inv_unit_var.set(found.get('unit', 'dona'))
            self.inv_min_var.set(str(found.get('min_stock', 5)))
            self.inv_cost_var.set(str(found.get('cost_price', '')))
            self.inv_supplier_var.set(found.get('supplier', ''))
            self.inv_category_var.set(found.get('category', ''))
            self.inv_price_var.set(str(found.get('selling_price', found.get('price', ''))))
            self.inv_expiry_var.set(found.get('expiry_date', ''))
        elif target == 'products' and hasattr(self, 'prod_name_var'):
            self.prod_name_var.set(found.get('name', ''))
            self.prod_category_var.set(found.get('category', ''))
            self.prod_price_var.set(str(found.get('price', found.get('selling_price', ''))))
            self.prod_unit_var.set(found.get('unit', 'dona'))
        elif target == 'fish' and hasattr(self, 'af_name_var'):
            self.af_name_var.set(found.get('name', ''))
            self.af_min_var.set(str(found.get('min_stock', 10)))
            self.af_cost_var.set(str(found.get('cost_price', 0)))
            self.af_price_var.set(str(found.get('selling_price', found.get('price', 0))))

    def update_products_tree(self):
        if not hasattr(self, 'products_admin_tree'):
            return
        self.products_admin_tree.delete(*self.products_admin_tree.get_children())
        needle = self.product_filter_var.get().strip().lower() if hasattr(self, 'product_filter_var') else ''
        row_index = 0
        seen = set()
        for sku, item in sorted(self.inventory.items()):
            name = str(item.get('name', ''))
            category = item.get('category', 'Ombor')
            if needle and needle not in name.lower() and needle not in str(sku).lower():
                continue
            self.products_admin_tree.insert('', 'end', iid=f"inventory-{sku}", values=(
                sku, name, category, f"{self._number(item.get('quantity')):g}",
                item.get('unit', 'dona'), f"{self._number(item.get('selling_price')):,.0f}"
            ))
            seen.add(str(sku))
        for category, items in sorted(self.products.items()):
            for item in items:
                sku = str(item.get('sku', ''))
                if sku in seen:
                    continue
                name = item.get('name', '')
                if needle and needle not in name.lower() and needle not in sku.lower():
                    continue
                row_index += 1
                self.products_admin_tree.insert('', 'end', iid=f"product-{row_index}", values=(
                    sku, name, category, '-', item.get('unit', 'dona'),
                    f"{float(item.get('price', 0)):,.0f}"
                ))

    def search_products(self):
        self.update_products_tree()

    def delete_product(self):
        selected = self.products_admin_tree.selection() if hasattr(self, 'products_admin_tree') else ()
        if not selected:
            return
        sku = str(self.products_admin_tree.item(selected[0], 'values')[0])
        if sku in self.inventory:
            if messagebox.askyesno(
                "Ombor mahsuloti", "Bu omborga bog'langan mahsulot. Ombordan ham o'chirilsinmi?"
            ):
                self.inventory.pop(sku, None)
                self.save_data()
                self.update_products_tree()
                self.update_inventory_display()
                self.refresh_pos_product_lists()
            return
        for category, items in self.products.items():
            self.products[category] = [item for item in items if str(item.get('sku')) != sku]
        self.save_data()
        self.update_products_tree()
        self.refresh_pos_product_lists()

    def refresh_pos_product_lists(self):
        for index, pos_data in self.pos_instances.items():
            search = ''
            if pos_data.get('product_search_var'):
                try:
                    search = pos_data['product_search_var'].get()
                except tk.TclError:
                    search = ''
            if pos_data.get('products_inner') or pos_data.get('products_tree'):
                self.update_products_display(search, index)

    def delete_category(self):
        category = simpledialog.askstring("Kategoriya", "O'chiriladigan kategoriya:")
        if not category:
            return
        category = category.strip()
        if any(str(item.get('category', '')).strip() == category for item in self.inventory.values()):
            messagebox.showerror("Xato", "Bu kategoriya ombor mahsulotlarida ishlatilmoqda.")
            return
        if category not in self.products:
            messagebox.showerror("Xato", "Kategoriya topilmadi.")
            return
        if self.products[category] and not messagebox.askyesno(
            "Tasdiqlash", "Kategoriya ichidagi menyu taomlari ham o'chadi. Davom etilsinmi?"
        ):
            return
        self.products.pop(category, None)
        self.save_data()
        self.update_products_tree()
        self._refresh_category_combos()
        self.refresh_pos_product_lists()

    def create_customers_page(self):
        page, inner = self._page_shell('customers')
        self.page_header(inner, "👥", "Mijozlar", "Doimiy mijozlar va qarzdorlik nazorati")
        toolbar = tk.Frame(inner, bg=self.colors['bg_primary'])
        toolbar.pack(fill='x', padx=8, pady=(0, 8))
        tk.Button(toolbar, text="+ Mijoz", command=self.add_customer,
                  bg=self.colors['success'], fg=self.colors['on_accent'], bd=0, padx=15, pady=9).pack(side='left')
        tk.Button(toolbar, text="Tahrirlash", command=self.edit_selected_customer,
                  bg=self.colors['accent_blue'], fg=self.colors['on_accent'], bd=0, padx=15, pady=9).pack(side='left', padx=8)
        tk.Button(toolbar, text="O'chirish", command=self.delete_selected_customer,
                  bg=self.colors['danger'], fg=self.colors['on_accent'], bd=0, padx=15, pady=9).pack(side='left')
        tk.Button(toolbar, text="Tarix", command=self.view_customer_history,
                  bg=self.colors['warning'], fg=self.colors['on_accent'], bd=0, padx=15, pady=9).pack(side='left', padx=8)
        tk.Button(toolbar, text="Qarz to'lovi", command=self.make_customer_payment,
                  bg=self.colors['success'], fg=self.colors['on_accent'], bd=0, padx=15, pady=9).pack(side='left')
        columns = ('name', 'phone', 'purchases', 'spent', 'debt', 'added', 'note')
        tree_host = self._tree_host(inner, padx=8, pady=(0, 8))
        self.customers_tree = ttk.Treeview(tree_host, columns=columns, show='headings')
        for column, title, width in (
            ('name', 'F.I.Sh.', 260), ('phone', 'Telefon', 170),
            ('purchases', 'Xaridlar', 90), ('spent', 'Jami xarid', 140),
            ('debt', 'Qarzdorlik', 140), ('added', "Qo'shilgan", 150), ('note', 'Izoh', 220)
        ):
            self.customers_tree.heading(column, text=title)
            self.customers_tree.column(column, width=width)
        self._attach_tree_scroll(self.customers_tree)
        self.update_customers_tree()
        return page

    def recalculate_customer_debts(self):
        if not hasattr(self, 'customers') or not isinstance(self.customers, dict):
            return
        for phone, customer in self.customers.items():
            str_phone = str(phone).strip()
            if not str_phone:
                continue
            sales_credit = sum(
                self._number(s.get('credit_amount'))
                for s in self.sales_history
                if str(s.get('customer_phone', '')).strip() == str_phone
            )
            sales_spent = sum(
                self._sale_total(s)
                for s in self.sales_history
                if str(s.get('customer_phone', '')).strip() == str_phone
            )
            paid_debt = sum(
                self._number(p.get('amount'))
                for p in self.payments
                if (p.get('type') == 'customer_payment' or p.get('phone'))
                and str(p.get('phone', p.get('name', ''))).strip() == str_phone
            )
            history_paid = sum(
                self._number(p.get('amount'))
                for p in customer.get('payment_history', [])
            )
            total_paid = max(paid_debt, history_paid)

            customer['debt'] = max(0.0, sales_credit - total_paid)
            if sales_spent > 0:
                customer['total_spent'] = max(self._number(customer.get('total_spent')), sales_spent)

    def update_customers_tree(self):
        if not hasattr(self, 'customers_tree'):
            return
        self.recalculate_customer_debts()
        self.customers_tree.delete(*self.customers_tree.get_children())
        for key, item in sorted(self.customers.items(), key=lambda row: str(row[1].get('name', ''))):
            self.customers_tree.insert('', 'end', iid=str(key), values=(
                item.get('name', ''), item.get('phone', key),
                len(item.get('purchases', [])), f"{self._number(item.get('total_spent')):,.0f}",
                f"{self._number(item.get('debt')):,.0f}", item.get('added_date', ''),
                item.get('note', '')
            ))

    def add_customer(self):
        name = simpledialog.askstring("Mijoz", "F.I.Sh.:")
        if not name:
            return
        phone = simpledialog.askstring("Mijoz", "Telefon raqami:")
        if not phone:
            return
        phone = phone.strip()
        if phone in self.customers:
            messagebox.showwarning("Telefon", "Bu telefon raqamli mijoz mavjud.")
            return
        note = simpledialog.askstring("Mijoz", "Izoh:") or ''
        self.customers[phone] = {
            'name': name.strip(), 'phone': phone, 'debt': 0, 'note': note,
            'purchases': [], 'payment_history': [], 'total_spent': 0,
            'added_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        self.save_data()
        self.update_customers_tree()

    def add_customer_from_sale(self):
        self.add_customer()
        return next(reversed(self.customers), '') if self.customers else ''

    def edit_selected_customer(self):
        selected = self.customers_tree.selection() if hasattr(self, 'customers_tree') else ()
        if not selected:
            return
        key = str(selected[0])
        item = self.customers[key]
        name = simpledialog.askstring("Mijoz", "F.I.Sh.:", initialvalue=item.get('name', ''))
        debt = simpledialog.askfloat("Mijoz", "Qarzdorlik:", initialvalue=item.get('debt', 0), minvalue=0)
        note = simpledialog.askstring("Mijoz", "Izoh:", initialvalue=item.get('note', ''))
        if name and debt is not None:
            item.update(name=name.strip(), debt=debt, note=note or '')
            self.save_data()
            self.update_customers_tree()

    def delete_selected_customer(self):
        selected = self.customers_tree.selection() if hasattr(self, 'customers_tree') else ()
        if selected and messagebox.askyesno("Tasdiqlash", "Mijoz o'chirilsinmi?"):
            self.customers.pop(str(selected[0]), None)
            self.save_data()
            self.update_customers_tree()

    def view_customer_history(self):
        selected = self.customers_tree.selection() if hasattr(self, 'customers_tree') else ()
        if not selected:
            messagebox.showwarning("Mijoz", "Avval mijozni tanlang.")
            return
        customer = self.customers.get(str(selected[0]))
        if not customer:
            return
        win = tk.Toplevel(self.root)
        win.title(f"{customer.get('name')} — tarix")
        win.geometry('850x550')
        notebook = ttk.Notebook(win)
        notebook.pack(fill='both', expand=True, padx=10, pady=10)
        for title, records, columns in (
            ("Xaridlar", customer.get('purchases', []), ('date', 'sale_id', 'amount', 'credit')),
            ("To'lovlar", customer.get('payment_history', []), ('date', 'amount', 'note'))
        ):
            frame = tk.Frame(notebook)
            notebook.add(frame, text=title)
            tree_host = self._tree_host(frame)
            tree = ttk.Treeview(tree_host, columns=columns, show='headings')
            for column in columns:
                tree.heading(column, text=column.replace('_', ' ').title())
                tree.column(column, width=170)
            self._attach_tree_scroll(tree)
            for index, row in enumerate(records):
                tree.insert('', 'end', iid=f"{title}-{index}", values=tuple(row.get(c, '') for c in columns))

    def create_customer_details_page(self):
        pass

    def create_customer_detail_tabs(self):
        pass

    def create_debt_details_view(self):
        pass

    def create_history_tree_frame(self):
        pass

    def switch_customer_detail_tab(self):
        pass

    def show_debt_items(self):
        pass

    def update_customer_details_display(self):
        pass

    def make_payment_from_details_page(self):
        self.make_customer_payment()

    def make_customer_payment(self):
        selected = self.customers_tree.selection() if hasattr(self, 'customers_tree') else ()
        phone = str(selected[0]) if selected else simpledialog.askstring("Qarz to'lovi", "Mijoz telefoni:")
        if not phone or phone not in self.customers:
            messagebox.showerror("Xato", "Mijoz topilmadi.")
            return
        customer = self.customers[phone]
        debt = self._number(customer.get('debt'))
        amount = simpledialog.askfloat(
            "Qarz to'lovi", f"Qarz: {debt:,.0f}\nTo'lov summasi:",
            minvalue=0.01, maxvalue=debt if debt > 0 else None
        )
        if amount is None:
            return
        try:
            self.record_customer_payment(phone, amount)
        except ValueError as exc:
            messagebox.showerror("Xato", str(exc))
            return
        self.save_data()
        self.update_customers_tree()
        self.update_movements_display()

    def record_customer_payment(self, phone, amount, note="Mijoz qarz to'lovi"):
        customer = self.customers.get(str(phone))
        if not customer:
            raise ValueError("Mijoz topilmadi")
        amount = self._number(amount)
        debt = self._number(customer.get('debt'))
        if amount <= 0 or amount > debt + 1e-9:
            raise ValueError("To'lov qarzdan katta yoki noto'g'ri")
        record = {
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'phone': str(phone), 'name': customer.get('name', ''),
            'amount': amount, 'note': note, 'type': 'customer_payment'
        }
        customer['debt'] = max(0, debt - amount)
        customer.setdefault('payment_history', []).append(dict(record))
        self.payments.append(record)
        return record

    def create_reports_page(self):
        page, inner = self._page_shell('reports')

        # Header Title
        form_head = tk.Frame(inner, bg=self.colors['bg_primary'])
        form_head.pack(fill='x', padx=10, pady=(10, 5))
        tk.Label(
            form_head, text="📊 HISOBOTLAR VA STATISTIKA", font=ui_font(16, 'bold'),
            bg=self.colors['bg_primary'], fg=self.colors['text_primary']
        ).pack(side='left')

        # Control / Filter Bar
        ctrl_card = tk.Frame(inner, bg=self.colors['bg_secondary'], highlightbackground=self.colors['border'], highlightthickness=1)
        ctrl_card.pack(fill='x', padx=10, pady=(0, 8))

        c_inner = tk.Frame(ctrl_card, bg=self.colors['bg_secondary'])
        c_inner.pack(fill='x', padx=12, pady=8)

        tk.Label(
            c_inner, text="Davr:", font=ui_font(9, 'bold'),
            bg=self.colors['bg_secondary'], fg=self.colors['text_primary']
        ).pack(side='left', padx=(0, 6))

        rb_frame = tk.Frame(c_inner, bg=self.colors['bg_secondary'])
        rb_frame.pack(side='left')

        if not hasattr(self, 'report_period'):
            self.report_period = tk.StringVar(value='Bugun')

        for val in ('Bugun', 'Bu Hafta', 'Bu Oy', 'Hammasi'):
            tk.Radiobutton(
                rb_frame, text=val, variable=self.report_period, value=val,
                command=self.update_reports,
                bg=self.colors['bg_secondary'], fg=self.colors['text_primary'],
                selectcolor=self.colors['bg_primary'], font=ui_font(9),
                activebackground=self.colors['bg_secondary']
            ).pack(side='left', padx=4)

        tk.Button(
            c_inner, text="👤 Kassirlar Statistikasi", command=self.plot_waiters_report,
            bg='#8b5cf6', fg='#ffffff', font=ui_font(10, 'bold'), bd=0, padx=14, pady=5, cursor='hand2'
        ).pack(side='right')

        # 6 KPI Metric Cards
        cards_frame = tk.Frame(inner, bg=self.colors['bg_primary'])
        cards_frame.pack(fill='x', padx=10, pady=(0, 8))

        self.rep_total_var = tk.StringVar(value='0')
        self.rep_cash_var = tk.StringVar(value='0')
        self.rep_card_var = tk.StringVar(value='0')
        self.rep_credit_var = tk.StringVar(value='0')
        self.rep_fee_var = tk.StringVar(value='0')
        self.rep_profit_var = tk.StringVar(value='0')
        self.rep_top_product_var = tk.StringVar(value='0')

        kpi_configs = (
            ("💰 Jami Sotuv", self.rep_total_var, '#22c55e'),
            ("💳 Naqd", self.rep_cash_var, '#3b82f6'),
            ("💳 Plastik", self.rep_card_var, '#a855f7'),
            ("📦 Nasiya (To'langan)", self.rep_credit_var, '#f97316'),
            ("🍽 Xizmat haqi", self.rep_fee_var, '#eab308'),
            ("📈 Foyda", self.rep_profit_var, '#22c55e'),
            ("⭐ Top Mahsulot", self.rep_top_product_var, '#ffffff')
        )

        for idx, (title, var, col) in enumerate(kpi_configs):
            card = tk.Frame(
                cards_frame, bg=self.colors['bg_secondary'],
                highlightbackground=self.colors['border'], highlightthickness=1
            )
            card.pack(side='left', fill='both', expand=True, padx=3 if idx > 0 else (0, 3))

            tk.Label(
                card, text=title, font=ui_font(9, 'bold'),
                bg=self.colors['bg_secondary'], fg=col
            ).pack(anchor='center', pady=(10, 4))

            tk.Label(
                card, textvariable=var, font=ui_font(18, 'bold'),
                bg=self.colors['bg_secondary'], fg=self.colors['text_primary']
            ).pack(anchor='center', pady=(0, 10))

        # Bottom Split Cards (Left: Sotuv Trendi, Right: Top 5 Mahsulotlar)
        split_frame = tk.Frame(inner, bg=self.colors['bg_primary'])
        split_frame.pack(fill='both', expand=True, padx=10, pady=(0, 10))

        # Left Panel (Sotuv Trendi)
        left_card = tk.Frame(split_frame, bg=self.colors['bg_secondary'], highlightbackground=self.colors['border'], highlightthickness=1)
        left_card.pack(side='left', fill='both', expand=True, padx=(0, 5))

        tk.Label(
            left_card, text="📈 Sotuv Trendi", font=ui_font(12, 'bold'),
            bg=self.colors['bg_secondary'], fg=self.colors['text_primary']
        ).pack(anchor='center', pady=(8, 4))

        # Visual Chart Canvas
        self.report_trend_canvas = tk.Canvas(left_card, bg='#18181b', height=220, highlightthickness=0)
        self.report_trend_canvas.pack(fill='x', padx=8, pady=(0, 4))

        columns_t = ('date', 'total')
        self.report_trend_tree = ttk.Treeview(left_card, columns=columns_t, show='headings', height=5)
        self.report_trend_tree.heading('date', text='Sana / Vaqt')
        self.report_trend_tree.heading('total', text='Jami Savdo')
        self.report_trend_tree.column('date', width=140)
        self.report_trend_tree.column('total', width=160)

        vsb_l = tk.Scrollbar(left_card, orient='vertical', command=self.report_trend_tree.yview)
        hsb_l = tk.Scrollbar(left_card, orient='horizontal', command=self.report_trend_tree.xview)
        self.report_trend_tree.configure(yscrollcommand=vsb_l.set, xscrollcommand=hsb_l.set)
        self.report_trend_tree.pack(side='left', fill='both', expand=True, padx=(8, 0), pady=(0, 4))
        vsb_l.pack(side='right', fill='y', pady=(0, 4), padx=(0, 8))

        # Bottom Total Sum Label
        self.report_trend_sum_var = tk.StringVar(value="Jami trend savdosi: 0 so'm")
        tk.Label(
            left_card, textvariable=self.report_trend_sum_var, font=ui_font(10, 'bold'),
            bg=self.colors['bg_secondary'], fg=self.colors['success']
        ).pack(anchor='center', pady=(2, 6))

        # Right Panel (Top 5 Mahsulotlar)
        right_card = tk.Frame(split_frame, bg=self.colors['bg_secondary'], highlightbackground=self.colors['border'], highlightthickness=1)
        right_card.pack(side='right', fill='both', expand=True, padx=(5, 0))

        top_r_head = tk.Frame(right_card, bg=self.colors['bg_secondary'])
        top_r_head.pack(fill='x', padx=10, pady=8)

        tk.Label(
            top_r_head, text="🏆 Top 5 Mahsulotlar", font=ui_font(12, 'bold'),
            bg=self.colors['bg_secondary'], fg=self.colors['text_primary']
        ).pack(side='left', expand=True)

        tk.Button(
            top_r_head, text="Ko'proq...", command=self.plot_top_products,
            bg='#2563eb', fg='#ffffff', font=ui_font(9, 'bold'), bd=0, padx=10, pady=3, cursor='hand2'
        ).pack(side='right')

        columns_p = ('name', 'qty', 'total')
        self.report_top5_tree = ttk.Treeview(right_card, columns=columns_p, show='headings')
        self.report_top5_tree.heading('name', text='Mahsulot')
        self.report_top5_tree.heading('qty', text='Miqdor')
        self.report_top5_tree.heading('total', text='Jami Summa')
        self.report_top5_tree.column('name', width=160)
        self.report_top5_tree.column('qty', width=80)
        self.report_top5_tree.column('total', width=120)

        vsb_r = tk.Scrollbar(right_card, orient='vertical', command=self.report_top5_tree.yview)
        self.report_top5_tree.configure(yscrollcommand=vsb_r.set)
        self.report_top5_tree.pack(side='left', fill='both', expand=True, padx=(8, 0), pady=(0, 8))
        vsb_r.pack(side='right', fill='y', pady=(0, 8), padx=(0, 8))

        self.update_reports()
        return page

    def create_others_page(self):
        page, inner = self._page_shell('others')
        self.page_header(inner, "💸", "Kassa harakatlari", "Xarajatlar, to‘lovlar va kreditlar")
        notebook = ttk.Notebook(inner)
        notebook.pack(fill='both', expand=True, padx=8, pady=8)
        self.movement_trees = {}
        configs = (
            ('expense', 'Xarajatlar', self.expense_period, self.colors['danger']),
            ('payment', "To'lovlar", self.payment_period, self.colors['success']),
            ('credit', 'Kreditlar', self.credit_period, self.colors['warning'])
        )
        for kind, title, period_var, color in configs:
            frame = tk.Frame(notebook, bg=self.colors['bg_primary'])
            notebook.add(frame, text=title)
            toolbar = tk.Frame(frame, bg=self.colors['bg_primary'])
            toolbar.pack(fill='x', pady=6)
            tk.Button(toolbar, text="+ Qo'shish", command=lambda k=kind: self.add_cash_movement(k),
                      bg=color, fg=self.colors['on_accent'], bd=0, padx=12, pady=7).pack(side='left')
            tk.Button(toolbar, text="Tahrirlash", command=lambda k=kind: self.edit_cash_movement(k),
                      bg=self.colors['accent_blue'], fg=self.colors['on_accent'], bd=0, padx=12, pady=7).pack(side='left', padx=6)
            tk.Button(toolbar, text="O'chirish", command=lambda k=kind: self.delete_cash_movement(k),
                      bg=self.colors['danger'], fg=self.colors['on_accent'], bd=0, padx=12, pady=7).pack(side='left')
            combo = ttk.Combobox(toolbar, textvariable=period_var, values=(
                'Bugun', 'Bu Hafta', 'Bu Oy', 'Barchasi'
            ), state='readonly', width=15)
            combo.pack(side='right')
            period_var.trace_add('write', lambda *_: self.update_movements_display())
            tree_host = self._tree_host(frame)
            tree = ttk.Treeview(tree_host, columns=('date', 'name', 'phone', 'amount', 'note'), show='headings')
            for column, title_text, width in (
                ('date', 'Sana', 180), ('name', 'Nomi', 220), ('phone', 'Telefon', 150),
                ('amount', 'Summa', 150), ('note', 'Izoh', 280)
            ):
                tree.heading(column, text=title_text)
                tree.column(column, width=width)
            self._attach_tree_scroll(tree)
            self.movement_trees[kind] = tree
        self.update_movements_display()
        return page

    def add_cash_movement(self, kind):
        labels = {'expense': 'Xarajat', 'payment': "To'lov", 'credit': 'Kredit'}
        name = simpledialog.askstring(labels[kind], "Nomi:")
        if not name:
            return
        amount = simpledialog.askfloat(labels[kind], "Summa:", minvalue=0)
        if amount is None:
            return
        note = simpledialog.askstring(labels[kind], "Izoh:") or ''
        record = {
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'name': name.strip(), 'amount': amount, 'note': note
        }
        {'expense': self.expenses, 'payment': self.payments, 'credit': self.credits}[kind].append(record)
        self.save_data()
        self.update_movements_display()

    def update_movements_display(self):
        if not hasattr(self, 'movement_trees'):
            return
        configs = (
            ('expense', self.expenses, self.expense_period.get()),
            ('payment', self.payments, self.payment_period.get()),
            ('credit', self.credits, self.credit_period.get())
        )
        for kind, records, period in configs:
            tree = self.movement_trees[kind]
            tree.delete(*tree.get_children())
            filtered_ids = {id(x) for x in self._period_records(records, period)}
            for index, item in enumerate(records):
                if id(item) not in filtered_ids:
                    continue
                tree.insert('', 'end', iid=f"{kind}-{index}", values=(
                    item.get('date', ''), item.get('name', item.get('description', '')),
                    item.get('phone', ''), f"{self._number(item.get('amount', item.get('sum', 0))):,.0f}",
                    item.get('note', '')
                ))

    def _movement_list(self, kind):
        return {'expense': self.expenses, 'payment': self.payments, 'credit': self.credits}[kind]

    def edit_cash_movement(self, kind):
        tree = getattr(self, 'movement_trees', {}).get(kind)
        selected = tree.selection() if tree else ()
        if not selected:
            return
        index = int(str(selected[0]).rsplit('-', 1)[-1])
        record = self._movement_list(kind)[index]
        name = simpledialog.askstring("Tahrirlash", "Nomi:", initialvalue=record.get('name', ''))
        amount = simpledialog.askfloat("Tahrirlash", "Summa:", initialvalue=self._number(record.get('amount')), minvalue=0)
        note = simpledialog.askstring("Tahrirlash", "Izoh:", initialvalue=record.get('note', ''))
        if name and amount is not None:
            record.update(name=name.strip(), amount=amount, note=note or '')
            self.save_data()
            self.update_movements_display()

    def delete_cash_movement(self, kind):
        tree = getattr(self, 'movement_trees', {}).get(kind)
        selected = tree.selection() if tree else ()
        if not selected:
            return
        index = int(str(selected[0]).rsplit('-', 1)[-1])
        if messagebox.askyesno("Tasdiqlash", "Tanlangan yozuv o'chirilsinmi?"):
            self._movement_list(kind).pop(index)
            self.save_data()
            self.update_movements_display()

    def create_kpi_card(self, parent, title, value, color):
        card = tk.Frame(parent, bg=self.colors['card_bg'], padx=15, pady=15)
        tk.Label(card, text=title, font=('Arial', 11), bg=self.colors['card_bg'], fg=self.colors['text_secondary']).pack()
        tk.Label(card, text=value, font=('Arial', 18, 'bold'), bg=self.colors['card_bg'], fg=color).pack()
        return card

    def update_reports(self):
        if not hasattr(self, 'report_trend_tree') or not hasattr(self, 'report_top5_tree'):
            return
        period_str = self.report_period.get() if hasattr(self, 'report_period') else 'Bugun'
        sales = self._period_records(self.sales_history, period_str)
        sales_total = sum(self._sale_total(sale) for sale in sales)

        customer_payments = sum(
            self._number(payment.get('amount'))
            for payment in self._period_records(self.payments, period_str)
            if payment.get('type') == 'customer_payment' or payment.get('phone')
        )
        total = sales_total + customer_payments

        cash_sum = 0.0
        card_sum = 0.0
        credit_sum = 0.0
        fee_sum = 0.0
        gross_profit = 0.0

        for sale in sales:
            item_margin = sum(
                self._number(item.get('total')) -
                self._number(item.get('cost_price')) * self._number(item.get('qty'))
                for item in sale.get('items', [])
            )
            gross_profit += item_margin - self._number(sale.get('discount'))
            cash_sum += self._number(sale.get('cash_amount'))
            card_sum += self._number(sale.get('card_amount'))
            credit_sum += self._number(sale.get('credit_amount'))
            fee_sum += self._sale_service_fee(sale)

        totals = defaultdict(lambda: [0.0, 0.0])
        for sale in sales:
            for item in sale.get('items', []):
                key = item.get('name', item.get('sku', ''))
                totals[key][0] += self._number(item.get('qty'))
                totals[key][1] += self._number(item.get('total'))

        sorted_products = sorted(totals.items(), key=lambda x: x[1][1], reverse=True)
        top_prod_str = sorted_products[0][0] if sorted_products else "0"

        # Deduct waste loss for the selected period from profit
        waste_loss = 0.0
        for fish in self.arrived_fish:
            for w in self._period_records(fish.get('waste_history', []), period_str):
                waste_loss += self._number(w.get('cost_loss', self._number(w.get('quantity')) * self._number(fish.get('cost_price'))))

        net_profit = gross_profit - waste_loss

        if hasattr(self, 'rep_total_var'):
            self.rep_total_var.set(f"{total:,.0f}")
            self.rep_cash_var.set(f"{cash_sum:,.0f}")
            self.rep_card_var.set(f"{card_sum:,.0f}")
            self.rep_credit_var.set(f"{credit_sum:,.0f}")
            if hasattr(self, 'rep_fee_var'):
                self.rep_fee_var.set(f"{fee_sum:,.0f}")
            self.rep_profit_var.set(f"{net_profit:,.0f}")
            self.rep_top_product_var.set(top_prod_str)

        # Update Sales Trend Groupings (Bugun: 24 hours, Bu Hafta/Bu Oy: days, Hammasi: months)
        trend_items = []
        if period_str == 'Bugun':
            hours_map = {f"{h:02d}:00": 0.0 for h in range(24)}
            for sale in sales:
                d_str = str(sale.get('date', ''))
                if len(d_str) >= 13:
                    try:
                        h = int(d_str[11:13])
                        hours_map[f"{h:02d}:00"] += self._sale_total(sale)
                    except ValueError:
                        pass
            trend_items = [(k, v) for k, v in sorted(hours_map.items())]
        elif period_str == 'Hammasi':
            month_map = defaultdict(float)
            for sale in sales:
                d_str = str(sale.get('date', ''))
                label = d_str[:7] if len(d_str) >= 7 else "Boshqa"
                month_map[label] += self._sale_total(sale)
            trend_items = [(k, v) for k, v in sorted(month_map.items())]
        else: # 'Bu Hafta' or 'Bu Oy'
            day_map = defaultdict(float)
            for sale in sales:
                d_str = str(sale.get('date', ''))
                label = d_str[:10] if len(d_str) >= 10 else "Boshqa"
                day_map[label] += self._sale_total(sale)
            trend_items = [(k, v) for k, v in sorted(day_map.items())]

        self.report_trend_tree.delete(*self.report_trend_tree.get_children())
        trend_total_sum = sum(v for _, v in trend_items)

        for key, val in reversed(trend_items):
            if val > 0 or period_str != 'Bugun':
                self.report_trend_tree.insert('', 'end', values=(key, f"{val:,.0f} so'm"))

        if hasattr(self, 'report_trend_sum_var'):
            self.report_trend_sum_var.set(
                f"Jami trend savdosi: {trend_total_sum:,.0f} so'm   |   Xizmat haqi: {fee_sum:,.0f} so'm"
            )

        if hasattr(self, 'report_trend_canvas'):
            self.root.after(50, lambda: self._render_trend_chart(trend_items))

        self.report_top5_tree.delete(*self.report_top5_tree.get_children())
        for idx, (p_name, (p_qty, p_tot)) in enumerate(sorted_products[:5], 1):
            self.report_top5_tree.insert('', 'end', values=(f"{idx}. {p_name}", f"{p_qty:g}", f"{p_tot:,.0f} so'm"))

    def _render_trend_chart(self, trend_items):
        if not hasattr(self, 'report_trend_canvas'):
            return
        canvas = self.report_trend_canvas
        canvas.delete("all")

        width = canvas.winfo_width() or 460
        height = canvas.winfo_height() or 220

        # Background matching reference image (#121316 dark mode)
        canvas.create_rectangle(0, 0, width, height, fill='#121316', outline='')

        # Top Title
        canvas.create_text(width // 2, 14, text="📈 Sotuv Trendi", fill='#ffffff', font=ui_font(11, 'bold'))

        if not trend_items:
            canvas.create_text(width // 2, height // 2, text="Ma'lumot yo'q", fill='#a1a1aa', font=ui_font(10))
            return

        margin_left = 65
        margin_right = 20
        margin_top = 32
        margin_bottom = 50

        plot_w = width - margin_left - margin_right
        plot_h = height - margin_top - margin_bottom

        vals = [val for _, val in trend_items]
        raw_max = max(vals) if vals else 0.0
        if raw_max <= 0:
            max_y = 10000.0
        else:
            max_y = math.ceil((raw_max * 1.2) / 2000.0) * 2000.0 if raw_max <= 10000 else math.ceil((raw_max * 1.2) / 5000.0) * 5000.0

        # Draw Y-Axis Horizontal Grid Lines & Ticks (5 ticks)
        num_y_ticks = 5
        for i in range(num_y_ticks + 1):
            y_val = (max_y / num_y_ticks) * i
            py = (height - margin_bottom) - (i / num_y_ticks) * plot_h
            canvas.create_line(margin_left, py, width - margin_right, py, fill='#27272a', width=1)
            lbl_str = f"{y_val:,.0f}" if y_val < 1000000 else f"{y_val/1000000:g}M"
            canvas.create_text(margin_left - 8, py, text=lbl_str, fill='#9ca3af', font=ui_font(8), anchor='e')

        # Vertical Y-Axis Title
        canvas.create_text(16, margin_top + plot_h / 2, text="Sotuv (so'm)", fill='#9ca3af', font=ui_font(9, 'bold'), angle=90)

        # Baseline Line
        baseline_y = height - margin_bottom
        canvas.create_line(margin_left, baseline_y, width - margin_right, baseline_y, fill='#4b5563', width=1.5)

        # Bottom X-Axis Title
        period_name = self.report_period.get() if hasattr(self, 'report_period') else 'Bugun'
        x_title = "Soatlar" if period_name == 'Bugun' else ("Oylar" if period_name == 'Hammasi' else "Kunlar")
        canvas.create_text(margin_left + plot_w / 2, height - 10, text=x_title, fill='#9ca3af', font=ui_font(9, 'bold'))

        # Point Coordinates Calculation
        n_pts = len(trend_items)
        coords = []
        step_x = plot_w / (n_pts - 1) if n_pts > 1 else plot_w / 2

        for i, (label, val) in enumerate(trend_items):
            px = margin_left + i * step_x if n_pts > 1 else margin_left + plot_w / 2
            py = baseline_y - (val / max_y) * plot_h if max_y > 0 else baseline_y
            coords.append((px, py, label, val))

            # Vertical Grid Lines
            canvas.create_line(px, margin_top, px, baseline_y, fill='#27272a', width=1, dash=(2, 4))

            # Angled Label
            short_lbl = label.split(' - ')[0] if ' - ' in label else (label[-5:] if len(label) > 5 else label)
            canvas.create_text(px, baseline_y + 8, text=short_lbl, fill='#9ca3af', font=ui_font(7), angle=55, anchor='ne')

        # Filled Shaded Region under the line
        if coords:
            poly_points = [coords[0][0], baseline_y]
            for px, py, _, _ in coords:
                poly_points.extend([px, py])
            poly_points.extend([coords[-1][0], baseline_y])
            try:
                canvas.create_polygon(poly_points, fill='#1e3a8a', outline='')
            except Exception:
                pass

        # Blue Line connecting all points
        line_pts = []
        for px, py, _, _ in coords:
            line_pts.extend([px, py])
        if len(line_pts) >= 4:
            canvas.create_line(line_pts, fill='#3b82f6', width=2.5)

        # Draw Node Dots & Exact Value Labels
        for px, py, label, val in coords:
            canvas.create_oval(px - 4, py - 4, px + 4, py + 4, fill='#3b82f6', outline='#60a5fa', width=1.5)
            if val > 0:
                val_str = f"{val:,.0f}"
                canvas.create_text(px, max(12, py - 12), text=val_str, fill='#ffffff', font=ui_font(8, 'bold'))

    def plot_sales_trend(self):
        sales = self._period_records(self.sales_history, self.report_period.get())
        daily = defaultdict(float)
        for sale in sales:
            daily[str(sale.get('date', ''))[:10]] += self._sale_total(sale)
        self._show_summary_tree("Savdo trendi", ('date', 'total'), (
            (date, f"{value:,.0f}") for date, value in sorted(daily.items())
        ))

    def plot_top_products(self):
        totals = defaultdict(lambda: [0.0, 0.0])
        for sale in self._period_records(self.sales_history, self.report_period.get()):
            for item in sale.get('items', []):
                key = item.get('name', item.get('sku', ''))
                totals[key][0] += self._number(item.get('qty'))
                totals[key][1] += self._number(item.get('total'))
        rows = ((name, f"{values[0]:g}", f"{values[1]:,.0f}")
                for name, values in sorted(totals.items(), key=lambda x: x[1][1], reverse=True))
        self._show_summary_tree("Top mahsulotlar", ('name', 'qty', 'total'), rows)

    def plot_waiters_report(self):
        sales = self._period_records(self.sales_history, self.report_period.get())
        waiters_map = defaultdict(lambda: {'count': 0, 'total': 0.0, 'fee': 0.0})
        for sale in sales:
            w_name = str(sale.get('waiter', sale.get('cashier', '-'))).strip() or '-'
            st_total = self._sale_total(sale)
            waiters_map[w_name]['count'] += 1
            waiters_map[w_name]['total'] += st_total
            waiters_map[w_name]['fee'] += self._sale_service_fee(sale)
        rows = [
            (
                name, str(data['count']),
                f"{data['total']:,.0f} so'm",
                f"{data['fee']:,.0f} so'm",
                f"{(data['total'] / data['count'] if data['count'] else 0):,.0f} so'm"
            )
            for name, data in sorted(waiters_map.items(), key=lambda x: x[1]['total'], reverse=True)
        ]
        self._show_summary_tree(
            "Ofitsiantlar savdosi hisoboti",
            ('ofitsiant', 'cheklar_soni', 'jami_savdo', 'xizmat_haqi', 'ortacha_chek'),
            rows
        )

    def _show_summary_tree(self, title, columns, rows):
        win = tk.Toplevel(self.root)
        win.title(title)
        win.geometry('700x500')
        win.minsize(420, 280)
        win.resizable(True, True)
        tree_host = self._tree_host(win, padx=10, pady=10)
        tree = ttk.Treeview(tree_host, columns=columns, show='headings')
        labels = {
            'ofitsiant': 'Ofitsiant',
            'cheklar_soni': 'Cheklar soni',
            'jami_savdo': 'Jami savdo',
            'xizmat_haqi': 'Xizmat haqi',
            'ortacha_chek': "O'rtacha chek",
            'date': 'Sana',
            'total': 'Jami',
            'name': 'Nomi',
            'qty': 'Miqdor',
        }
        for column in columns:
            tree.heading(column, text=labels.get(column, column.replace('_', ' ').title()))
            tree.column(column, width=200)
        self._attach_tree_scroll(tree)
        for index, values in enumerate(rows):
            tree.insert('', 'end', iid=f"summary-{index}", values=values)

    def create_full_product_report_page(self):
        pass

    def update_full_report_display(self):
        pass

    def create_low_stock_report_page(self):
        page, inner = self._page_shell('low_stock_report')
        self.page_header(inner, "⚠️", "Kam qolgan mahsulotlar", "Minimal qoldiqqa yetgan ombor pozitsiyalari")
        tree_host = self._tree_host(inner, padx=8, pady=8)
        self.low_stock_tree = ttk.Treeview(
            tree_host, columns=('sku', 'name', 'qty', 'min'), show='headings'
        )
        for column, title, width in (
            ('sku', 'Kod', 150), ('name', 'Nomi', 330),
            ('qty', 'Qoldiq', 150), ('min', 'Minimum', 150)
        ):
            self.low_stock_tree.heading(column, text=title)
            self.low_stock_tree.column(column, width=width)
        self._attach_tree_scroll(self.low_stock_tree)
        self.update_low_stock_report_display()
        return page

    def update_low_stock_report_display(self):
        if not hasattr(self, 'low_stock_tree'):
            return
        self.low_stock_tree.delete(*self.low_stock_tree.get_children())
        for sku, item in self.inventory.items():
            qty = float(item.get('quantity', 0))
            minimum = float(item.get('min_stock', 5))
            if qty <= minimum:
                self.low_stock_tree.insert('', 'end', iid=str(sku), values=(
                    sku, item.get('name', ''), f"{qty:g}", f"{minimum:g}"
                ))

    def download_low_stock_pdf(self):
        pass

    def create_expenses_page(self):
        return self.create_others_page()

    def create_credits_page(self):
        return self.create_others_page()

    def update_credits_display(self):
        self.update_movements_display()

    def add_credit_from_page(self):
        self.add_cash_movement('credit')

    def pay_selected_credit(self):
        tree = getattr(self, 'movement_trees', {}).get('credit')
        selected = tree.selection() if tree else ()
        if not selected:
            messagebox.showwarning("Kredit", "Avval kreditni tanlang.")
            return
        index = int(str(selected[0]).rsplit('-', 1)[-1])
        credit = self.credits[index]
        balance = self._number(credit.get('amount'))
        amount = simpledialog.askfloat(
            "Kredit to'lovi", f"Qoldiq: {balance:,.0f}\nTo'lov miqdori:",
            minvalue=0.01, maxvalue=balance
        )
        if amount is None:
            return
        credit['amount'] = max(0, balance - amount)
        self.expenses.append({
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'name': f"Kredit to'lovi: {credit.get('name', '')}",
            'amount': amount, 'note': credit.get('note', ''), 'type': 'credit_payment'
        })
        if credit['amount'] <= 1e-9:
            self.credits.pop(index)
        self.save_data()
        self.update_movements_display()

    def delete_selected_credit(self):
        self.delete_cash_movement('credit')

    def edit_selected_credit(self):
        self.edit_cash_movement('credit')

    def create_payments_page(self):
        return self.create_others_page()

    def update_expenses_display(self):
        self.update_movements_display()

    def add_payment_from_page(self):
        self.add_cash_movement('payment')

    def update_payments_display(self):
        self.update_movements_display()

    def delete_selected_payment(self):
        self.delete_cash_movement('payment')

    def edit_selected_payment(self):
        self.edit_cash_movement('payment')

    def add_expense_from_page(self):
        self.add_cash_movement('expense')

    def delete_selected_expense(self):
        self.delete_cash_movement('expense')

    def edit_selected_expense(self):
        self.edit_cash_movement('expense')

    def add_expense(self):
        self.add_cash_movement('expense')

    def open_expenses_window(self):
        self.switch_page('others')

    def open_payments_window(self):
        self.switch_page('others')

    def add_payment(self):
        self.add_cash_movement('payment')

    def open_credits_window(self):
        self.switch_page('others')

    def add_credit(self):
        self.add_cash_movement('credit')

    def update_dashboard_kpis(self):
        today = datetime.now().strftime('%Y-%m-%d')
        today_sales = [sale for sale in self.sales_history if str(sale.get('date', '')).startswith(today)]
        today_debt_payments = sum(
            self._number(payment.get('amount')) for payment in self.payments
            if str(payment.get('date', '')).startswith(today)
            and (payment.get('type') == 'customer_payment' or payment.get('phone'))
        )
        product_skus = set(map(str, self.inventory))
        product_skus.update(
            str(item.get('sku', '')) for items in self.products.values() for item in items
            if str(item.get('sku', '')).strip()
        )
        values = {
            'today': f"{sum(self._sale_total(s) for s in today_sales) + today_debt_payments:,.0f} so'm",
            'orders': str(len(today_sales)),
            'open': str(len(self.open_orders)),
            'low': str(sum(
                1 for item in self.inventory.values()
                if float(item.get('quantity', 0)) <= float(item.get('min_stock', 5))
            )),
            'products': str(len(product_skus)),
            'customers': str(len(self.customers)),
            'inventory_value': f"{sum(self._number(x.get('quantity')) * self._number(x.get('cost_price')) for x in self.inventory.values()):,.0f}",
            'expected_profit': f"{sum(self._number(x.get('quantity')) * (self._number(x.get('selling_price')) - self._number(x.get('cost_price'))) for x in self.inventory.values()):,.0f}"
        }
        if hasattr(self, 'dashboard_values') and self.dashboard_values:
            for key, variable in self.dashboard_values.items():
                if key in values:
                    variable.set(values[key])
        if hasattr(self, 'dashboard_recent_tree') and self.dashboard_recent_tree:
            self.dashboard_recent_tree.delete(*self.dashboard_recent_tree.get_children())
            for index, sale in enumerate(reversed(self.sales_history[-15:])):
                self.dashboard_recent_tree.insert('', 'end', iid=f"recent-{index}", values=(
                    sale.get('sale_id', ''), sale.get('date', ''), sale.get('room', '-'),
                    sale.get('waiter', sale.get('cashier', '-')), f"{self._sale_total(sale):,.0f}"
                ))
    def get_printer_list(self):
        printers = list_windows_printers()
        saved = (self.receipt_printer_name or '').strip()
        if saved and saved not in printers:
            printers = [saved] + printers
        return printers

    def refresh_printer_combo(self, combo):
        if combo is None:
            return
        current = ''
        try:
            current = combo.get().strip()
        except tk.TclError:
            pass
        printers = self.get_printer_list()
        if current and current not in printers:
            printers = [current] + printers
        try:
            combo['values'] = printers
        except tk.TclError:
            pass
        if current:
            combo.set(current)
        elif printers:
            combo.set(printers[0])

    def create_settings_page(self):
        page, scroll_inner = self._page_shell('settings', fit_width=True)
        self.page_header(scroll_inner, "⚙", "Sozlamalar", "Oshxona nomi, foydalanuvchilar va tarmoq parametrlari")
        is_admin = getattr(self, 'current_role', 'kassir') == 'admin'
        btn_state = 'normal' if is_admin else 'disabled'

        # Foydalanuvchilar va xatarli zona sahifa boshida, oddiy scroll bilan.
        waiter_card = tk.Frame(scroll_inner, bg=self.colors['bg_secondary'],
                               highlightbackground=self.colors['warning'],
                               highlightthickness=2)
        waiter_card.pack(fill='x', padx=14, pady=(0, 8))
        header_waiter = tk.Frame(waiter_card, bg=self.colors['warning'])
        header_waiter.pack(fill='x')
        tk.Label(header_waiter, text="👥  Foydalanuvchilar (admin, kassir, ofitsiant)",
                 font=ui_font(11, 'bold'),
                 bg=self.colors['warning'], fg=self.colors['on_accent'],
                 padx=12, pady=8).pack(anchor='w')
        inner_waiter = tk.Frame(waiter_card, bg=self.colors['bg_secondary'])
        inner_waiter.pack(fill='x', padx=14, pady=(10, 12))

        tree_host = tk.Frame(inner_waiter, bg=self.colors['bg_secondary'])
        tree_host.pack(fill='x')
        self.waiters_tree = ttk.Treeview(
            tree_host, columns=('login', 'role'), show='headings', height=3
        )
        self.waiters_tree.heading('login', text='Login')
        self.waiters_tree.heading('role', text='Lavozim')
        self.waiters_tree.column('login', width=280)
        self.waiters_tree.column('role', width=200)
        vsb = tk.Scrollbar(tree_host, orient='vertical', command=self.waiters_tree.yview,
                           width=SCROLLBAR_WIDTH)
        self.waiters_tree.configure(yscrollcommand=vsb.set)
        self.waiters_tree.pack(side='left', fill='x', expand=True)
        vsb.pack(side='right', fill='y')

        actions = tk.Frame(inner_waiter, bg=self.colors['bg_secondary'])
        actions.pack(fill='x', pady=(10, 0))
        tk.Button(actions, text="➕ Foydalanuvchi qo'shish", command=self.add_user_account,
                  bg=self.colors['success'], fg=self.colors['on_accent'], bd=0, padx=14, pady=8,
                  font=ui_font(10, 'bold'), cursor='hand2', state=btn_state).pack(side='left')
        tk.Button(actions, text="🔑 Parolni o'zgartirish", command=self.change_selected_user_password,
                  bg=self.colors['accent_blue'], fg=self.colors['on_accent'], bd=0, padx=14, pady=8,
                  font=ui_font(10, 'bold'), cursor='hand2', state=btn_state).pack(side='left', padx=8)
        tk.Button(actions, text="🗑 O'chirish", command=self.remove_user_account,
                  bg=self.colors['danger'], fg=self.colors['on_accent'], bd=0, padx=14, pady=8,
                  font=ui_font(10, 'bold'), cursor='hand2', state=btn_state).pack(side='left')
        if not is_admin:
            tk.Label(actions, text="⚠ Foydalanuvchi boshqaruvi faqat adminda",
                     bg=self.colors['bg_secondary'], fg=self.colors['danger'],
                     font=ui_font(10, 'bold')).pack(side='left', padx=12)
        else:
            tk.Label(actions, text="Standart: admin / 4321",
                     bg=self.colors['bg_secondary'], fg=self.colors['text_secondary'],
                     font=ui_font(10)).pack(side='left', padx=12)
        self.refresh_waiters_tree()

        danger_card = tk.Frame(scroll_inner, bg=self.colors['bg_secondary'],
                                highlightbackground=self.colors['danger'],
                                highlightthickness=2)
        danger_card.pack(fill='x', padx=14, pady=(0, 8))
        header_danger = tk.Frame(danger_card, bg=self.colors['danger'])
        header_danger.pack(fill='x')
        tk.Label(header_danger, text="⛔  Xatarli zona — Savdo, ombor va tizimni tozalash",
                 font=ui_font(11, 'bold'),
                 bg=self.colors['danger'], fg=self.colors['on_accent'],
                 padx=12, pady=8).pack(anchor='w')
        inner_danger = tk.Frame(danger_card, bg=self.colors['bg_secondary'])
        inner_danger.pack(fill='x', padx=14, pady=12)
        tk.Label(inner_danger,
                 text="⚠  Diqqat! Bu amallar qaytarilmaydi. Avval tasdiqlash so'raladi.",
                 bg=self.colors['bg_secondary'], fg=self.colors['danger'],
                 font=ui_font(10, 'bold'), justify='left', wraplength=760, anchor='w').pack(fill='x')
        tk.Button(
            inner_danger, text="🧹  Savdoni nollash",
            command=self.clear_sales_history,
            font=ui_font(10, 'bold'),
            bg=self.colors['warning'], fg=self.colors['on_accent'],
            bd=0, cursor='hand2', padx=14, pady=10,
            state=btn_state, anchor='w'
        ).pack(fill='x', pady=(10, 6))
        tk.Button(
            inner_danger, text="📦  Mahsulotlar sonini nollash",
            command=self.zero_out_product_quantities,
            font=ui_font(10, 'bold'),
            bg=self.colors['warning'], fg=self.colors['on_accent'],
            bd=0, cursor='hand2', padx=14, pady=10,
            state=btn_state, anchor='w'
        ).pack(fill='x', pady=(0, 6))
        tk.Button(
            inner_danger, text="🗑  FULL RESET",
            command=self.full_reset_system,
            font=ui_font(10, 'bold'),
            bg=self.colors['danger'], fg=self.colors['on_accent'],
            bd=0, cursor='hand2', padx=14, pady=10,
            state=btn_state, anchor='w'
        ).pack(fill='x')
        if not is_admin:
            tk.Label(inner_danger, text="Amallar faqat admin uchun",
                     bg=self.colors['bg_secondary'], fg=self.colors['muted'],
                     font=ui_font(10)).pack(anchor='w', pady=(8, 0))

        # ─── Top row: Ko'rinish + Oshxona nomi ─────────────────────────────
        top_row = tk.Frame(scroll_inner, bg=self.colors['bg_primary'])
        top_row.pack(fill='x', padx=14, pady=(10, 0))

        # Ko'rinish karti
        look = tk.Frame(top_row,
                        bg=self.colors['bg_secondary'],
                        highlightbackground=self.colors['accent_blue'],
                        highlightthickness=2)
        look.pack(side='left', fill='both', expand=True, padx=(0, 8))
        header_look = tk.Frame(look, bg=self.colors['accent_blue'])
        header_look.pack(fill='x')
        tk.Label(header_look, text="🎨  Ko'rinish (Tema)", font=ui_font(11, 'bold'),
                 bg=self.colors['accent_blue'], fg=self.colors['on_accent'],
                 padx=12, pady=8).pack(anchor='w')
        inner_look = tk.Frame(look, bg=self.colors['bg_secondary'])
        inner_look.pack(fill='x', padx=14, pady=12)
        self.theme_status_var = tk.StringVar(
            value="Hozir: oq rejim" if self.theme_mode == 'light' else "Hozir: tungi rejim"
        )
        tk.Label(inner_look, text="Kunduzgi yoki tungi rejim tanlang.",
                 bg=self.colors['bg_secondary'], fg=self.colors['text_secondary'],
                 font=ui_font(10)).pack(anchor='w')
        theme_row = tk.Frame(inner_look, bg=self.colors['bg_secondary'])
        theme_row.pack(fill='x', pady=(10, 0))
        self.settings_theme_button = tk.Button(
            theme_row,
            text="☀ Oq rejimni yoqish" if self.theme_mode != 'light' else "🌙 Tungi rejimga qaytish",
            command=self.toggle_theme, font=ui_font(11, 'bold'),
            bg=self.colors['accent_blue'], fg=self.colors['on_accent'],
            bd=0, padx=16, pady=9, cursor='hand2'
        )
        self.settings_theme_button.pack(side='left')
        tk.Label(theme_row, textvariable=self.theme_status_var,
                 bg=self.colors['bg_secondary'], fg=self.colors['text_primary'],
                 font=ui_font(10)).pack(side='left', padx=12)

        # Oshxona nomi karti
        kitchen = tk.Frame(top_row,
                           bg=self.colors['bg_secondary'],
                           highlightbackground=self.colors['success'],
                           highlightthickness=2)
        kitchen.pack(side='left', fill='both', expand=True)
        header_kitchen = tk.Frame(kitchen, bg=self.colors['success'])
        header_kitchen.pack(fill='x')
        tk.Label(header_kitchen, text="🏷  Chekdagi oshxona nomi", font=ui_font(11, 'bold'),
                 bg=self.colors['success'], fg=self.colors['on_accent'],
                 padx=12, pady=8).pack(anchor='w')
        inner_kitchen = tk.Frame(kitchen, bg=self.colors['bg_secondary'])
        inner_kitchen.pack(fill='x', padx=14, pady=12)
        tk.Label(inner_kitchen, text="Chek yuqorisida shu nom chiqadi.",
                 bg=self.colors['bg_secondary'], fg=self.colors['text_secondary'],
                 font=ui_font(10)).pack(anchor='w')
        name_row = tk.Frame(inner_kitchen, bg=self.colors['bg_secondary'])
        name_row.pack(fill='x', pady=(10, 0))
        name_entry = tk.Entry(
            name_row, textvariable=self.custom_receipt_name, font=ui_font(12),
            bg=self.colors['input_bg'], fg=self.colors['text_primary'],
            insertbackground=self.colors['text_primary'], bd=0,
            highlightthickness=1, highlightbackground=self.colors['border'],
            highlightcolor=self.colors['success']
        )
        name_entry.pack(side='left', fill='x', expand=True, ipady=8)
        tk.Button(
            name_row, text="✓ Saqlash", command=self.save_restaurant_name,
            font=ui_font(10, 'bold'), bg=self.colors['success'], fg=self.colors['on_accent'],
            bd=0, cursor='hand2', padx=14, pady=8
        ).pack(side='left', padx=(8, 0))
        # ─── Chek uchun logotip karti ─────────────────────────────────────
        logo_card = tk.Frame(scroll_inner, bg=self.colors['bg_secondary'],
                            highlightbackground=self.colors['warning'],
                            highlightthickness=2)
        logo_card.pack(fill='x', padx=14, pady=(10, 0))
        header_logo = tk.Frame(logo_card, bg=self.colors['warning'])
        header_logo.pack(fill='x')
        tk.Label(header_logo, text="🖼  Chek uchun logotip", font=ui_font(11, 'bold'),
                 bg=self.colors['warning'], fg=self.colors['on_accent'],
                 padx=12, pady=8).pack(anchor='w')
        inner_logo = tk.Frame(logo_card, bg=self.colors['bg_secondary'])
        inner_logo.pack(fill='x', padx=14, pady=12)
        tk.Label(inner_logo, text="Chekning eng yuqori qismida oshxona nomi ustida chiqadigan logotip rasmi.",
                 bg=self.colors['bg_secondary'], fg=self.colors['text_secondary'],
                 font=ui_font(10)).pack(anchor='w')

        logo_row = tk.Frame(inner_logo, bg=self.colors['bg_secondary'])
        logo_row.pack(fill='x', pady=(10, 0))

        self.logo_preview_lbl = tk.Label(logo_row, text="(Logotip biriktirilmagan)",
                                          bg=self.colors['bg_tertiary'], fg=self.colors['text_primary'],
                                          font=ui_font(10), width=30, height=4)
        self.logo_preview_lbl.pack(side='left', padx=(0, 12))

        logo_btns = tk.Frame(logo_row, bg=self.colors['bg_secondary'])
        logo_btns.pack(side='left', fill='y')

        tk.Button(
            logo_btns, text="📁 Rasm yuklash (Logotip tanlash)", command=self.upload_receipt_logo,
            font=ui_font(10, 'bold'), bg=self.colors['warning'], fg=self.colors['on_accent'],
            bd=0, cursor='hand2', padx=14, pady=8
        ).pack(anchor='w', pady=(0, 6))

        tk.Button(
            logo_btns, text="🗑 Logotipni o'chirish", command=self.remove_receipt_logo,
            font=ui_font(10, 'bold'), bg=self.colors['danger'], fg=self.colors['on_accent'],
            bd=0, cursor='hand2', padx=14, pady=6
        ).pack(anchor='w')

        self._update_settings_logo_preview()

        # ─── Printer Sozlamalari karti ────────────────────────────────────
        printer_card = tk.Frame(scroll_inner, bg=self.colors['bg_secondary'],
                                highlightbackground=self.colors['accent_blue'],
                                highlightthickness=2)
        printer_card.pack(fill='x', padx=14, pady=(10, 0))
        header_printer = tk.Frame(printer_card, bg=self.colors['accent_blue'])
        header_printer.pack(fill='x')
        tk.Label(header_printer, text="🖨  Printer Sozlamalari", font=ui_font(11, 'bold'),
                 bg=self.colors['accent_blue'], fg=self.colors['on_accent'],
                 padx=12, pady=8).pack(anchor='w')
        inner_printer = tk.Frame(printer_card, bg=self.colors['bg_secondary'])
        inner_printer.pack(fill='x', padx=14, pady=12)
        tk.Label(inner_printer, text="Oshxona va cheklar uchun standart printerni tanlang va saqlang.",
                 bg=self.colors['bg_secondary'], fg=self.colors['text_secondary'],
                 font=ui_font(10)).pack(anchor='w')
        printer_row = tk.Frame(inner_printer, bg=self.colors['bg_secondary'])
        printer_row.pack(fill='x', pady=(10, 0))
        
        self.settings_printer_var = tk.StringVar(value=self.receipt_printer_name or "")
        printers = self.get_printer_list()
        self.settings_printer_combo = ttk.Combobox(
            printer_row, textvariable=self.settings_printer_var,
            values=printers, font=ui_font(11)
        )
        self.settings_printer_combo.pack(side='left', fill='x', expand=True, ipady=4)
        self.settings_printer_combo.bind(
            '<Button-1>', lambda _e: self.refresh_printer_combo(self.settings_printer_combo)
        )
        if printers and not self.receipt_printer_name:
            self.settings_printer_var.set(printers[0])

        tk.Button(
            printer_row, text="↻ Yangilash",
            command=lambda: self.refresh_printer_combo(self.settings_printer_combo),
            font=ui_font(10, 'bold'), bg=self.colors['bg_tertiary'], fg=self.colors['text_primary'],
            bd=0, cursor='hand2', padx=12, pady=8
        ).pack(side='left', padx=(8, 0))
        tk.Button(
            printer_row, text="✓ Saqlash", command=self.save_settings_printer,
            font=ui_font(10, 'bold'), bg=self.colors['accent_blue'], fg=self.colors['on_accent'],
            bd=0, cursor='hand2', padx=14, pady=8
        ).pack(side='left', padx=(8, 0))
        
        tk.Button(
            printer_row, text="🖨 Sinov cheki", command=self.test_print_check,
            font=ui_font(10, 'bold'), bg=self.colors['bg_tertiary'], fg=self.colors['text_primary'],
            bd=0, cursor='hand2', padx=14, pady=8
        ).pack(side='left', padx=(8, 0))

        self.preview_check_var = tk.BooleanVar(value=getattr(self, 'show_receipt_preview_enabled', False))
        chk_preview = tk.Checkbutton(
            inner_printer, text="🖥 Chek shaklini ekranda ko'rsatish (preview oynasi)",
            variable=self.preview_check_var, command=self.toggle_receipt_preview,
            bg=self.colors['bg_secondary'], fg=self.colors['text_primary'],
            selectcolor=self.colors['bg_primary'], font=ui_font(10, 'bold'),
            activebackground=self.colors['bg_secondary'], activeforeground=self.colors['text_primary'],
            cursor='hand2'
        )
        chk_preview.pack(anchor='w', pady=(12, 0))

        extra_row = tk.Frame(inner_printer, bg=self.colors['bg_secondary'])
        extra_row.pack(fill='x', pady=(12, 0))
        tk.Button(
            extra_row, text="🖼 Mahsulot rasmlari bo'limini ochish",
            command=self.enable_product_images_nav,
            font=ui_font(10, 'bold'), bg=self.colors['accent_purple'], fg=self.colors['on_accent'],
            bd=0, cursor='hand2', padx=14, pady=8
        ).pack(side='left')
        self.hide_kitchen_var = tk.BooleanVar(value=getattr(self, 'hide_kitchen_check_button', False))
        tk.Checkbutton(
            extra_row, text="POS dagi «Oshpaz cheki» tugmasini yashirish",
            variable=self.hide_kitchen_var, command=self.toggle_hide_kitchen_button,
            bg=self.colors['bg_secondary'], fg=self.colors['text_primary'],
            selectcolor=self.colors['bg_primary'], font=ui_font(10, 'bold'),
            activebackground=self.colors['bg_secondary'], activeforeground=self.colors['text_primary'],
            cursor='hand2'
        ).pack(side='left', padx=16)

        # ─── Ethernet karti ────────────────────────────────────────────────
        lan_card = tk.Frame(scroll_inner, bg=self.colors['bg_secondary'],
                            highlightbackground=self.colors['accent_purple'],
                            highlightthickness=2)
        lan_card.pack(fill='x', padx=14, pady=(10, 0))
        header_lan = tk.Frame(lan_card, bg=self.colors['accent_purple'])
        header_lan.pack(fill='x')
        tk.Label(header_lan, text="🌐  Ethernet / Ofitsiant ulanishi", font=ui_font(11, 'bold'),
                 bg=self.colors['accent_purple'], fg=self.colors['on_accent'],
                 padx=12, pady=8).pack(anchor='w')
        inner_lan = tk.Frame(lan_card, bg=self.colors['bg_secondary'])
        inner_lan.pack(fill='x', padx=14, pady=12)
        self.lan_info_var = tk.StringVar(value=self._lan_info_text())
        tk.Label(inner_lan, textvariable=self.lan_info_var, justify='left',
                 bg=self.colors['bg_secondary'], fg=self.colors['text_primary'],
                 font=ui_font(10)).pack(anchor='w')
        tk.Label(inner_lan,
                 text="Ofitsiant kompyuteri shu tarmoqqa ulanilsa, menyu va xonalar avtomatik keladi.",
                 bg=self.colors['bg_secondary'], fg=self.colors['text_secondary'],
                 font=ui_font(10)).pack(anchor='w', pady=(6, 0))

        # ─── Xizmat haqi (%) karti ──────────────────────────────────────────
        fee_card = tk.Frame(scroll_inner, bg=self.colors['bg_secondary'],
                            highlightbackground=self.colors['accent_blue'],
                            highlightthickness=2)
        fee_card.pack(fill='x', padx=14, pady=(10, 0))
        header_fee = tk.Frame(fee_card, bg=self.colors['accent_blue'])
        header_fee.pack(fill='x')
        tk.Label(header_fee, text="💰  Xizmat haqi (%) — Faqat xonalar uchun", font=ui_font(11, 'bold'),
                 bg=self.colors['accent_blue'], fg=self.colors['on_accent'],
                 padx=12, pady=8).pack(anchor='w')
        inner_fee = tk.Frame(fee_card, bg=self.colors['bg_secondary'])
        inner_fee.pack(fill='x', padx=14, pady=12)
        tk.Label(inner_fee, text="Xonalar uchun avtomatik hisoblanadigan xizmat haqi foizi (masalan: 10%).",
                 bg=self.colors['bg_secondary'], fg=self.colors['text_secondary'],
                 font=ui_font(10)).pack(anchor='w')
        fee_row = tk.Frame(inner_fee, bg=self.colors['bg_secondary'])
        fee_row.pack(fill='x', pady=(10, 0))

        self.service_fee_pct_var = tk.StringVar(value=f"{getattr(self, 'service_fee_pct', 0.0):g}")
        fee_entry = tk.Entry(
            fee_row, textvariable=self.service_fee_pct_var, font=ui_font(12, 'bold'), width=10,
            bg=self.colors['input_bg'], fg=self.colors['text_primary'],
            insertbackground=self.colors['text_primary'], bd=0,
            highlightthickness=1, highlightbackground=self.colors['border'],
            highlightcolor=self.colors['accent_blue']
        )
        fee_entry.pack(side='left', ipady=6)
        tk.Label(fee_row, text="%", font=ui_font(12, 'bold'),
                 bg=self.colors['bg_secondary'], fg=self.colors['text_primary']).pack(side='left', padx=6)
        tk.Button(
            fee_row, text="✓ Saqlash", command=self.save_service_fee_pct,
            font=ui_font(10, 'bold'), bg=self.colors['accent_blue'], fg=self.colors['on_accent'],
            bd=0, cursor='hand2', padx=14, pady=8
        ).pack(side='left', padx=(10, 0))

        # ─── Ma'lumot karti ────────────────────────────────────────────────
        info_card = tk.Frame(scroll_inner, bg=self.colors['bg_secondary'],
                             highlightbackground=self.colors['accent_blue'],
                             highlightthickness=2)
        info_card.pack(fill='x', padx=14, pady=(10, 20))

        header_info = tk.Frame(info_card, bg=self.colors['bg_secondary'])
        header_info.pack(fill='x', padx=14, pady=(12, 8))
        tk.Label(header_info, text="ℹ️  Ma'lumot", font=ui_font(13, 'bold'),
                 bg=self.colors['bg_secondary'], fg='#2563eb').pack(anchor='center')

        inner_info = tk.Frame(info_card, bg=self.colors['bg_secondary'])
        inner_info.pack(fill='both', expand=True, padx=16, pady=(4, 14))

        info_items = (
            ("👤 Yaratuvchi: ", "Mansurxon Isroilov"),
            ("📞 Ishonch raqam: ", "+998 95 887 17 00"),
            ("📱 Telegram: ", "@Mansurxonisroilov")
        )

        for prefix, val in info_items:
            i_row = tk.Frame(inner_info, bg=self.colors['bg_secondary'])
            i_row.pack(anchor='w', pady=4)
            tk.Label(i_row, text=prefix, font=ui_font(10, 'bold'),
                     bg=self.colors['bg_secondary'], fg=self.colors['text_primary']).pack(side='left')
            tk.Label(i_row, text=val, font=ui_font(10, 'bold'),
                     bg=self.colors['bg_secondary'], fg=self.colors['text_primary']).pack(side='left')

        return page

    def save_service_fee_pct(self):
        try:
            val = float(self.service_fee_pct_var.get().strip().replace(',', '.'))
            if val < 0:
                val = 0.0
            self.service_fee_pct = val
            self.save_config()
            self.save_data()
            self.update_cart_display()
            messagebox.showinfo("Xizmat haqi", f"Xizmat haqi {val:g}% qilib saqlandi.")
        except Exception:
            messagebox.showerror("Xato", "Xizmat haqini to'g'ri foizda kiriting (masalan: 10).")

    def clear_sales_history(self):
        if getattr(self, 'current_role', 'kassir') != 'admin':
            messagebox.showerror("Ruxsat yo'q", "Sotuvni tozalash faqat admin uchun.")
            return
        if not messagebox.askyesno("Sotuvni tozalash", "Haqiqatan ham sotuv tarixini to'liq o'chirmoqchimisiz?\n\nBarcha savdo yozuvlari va ochiq buyurtmalar o'chiriladi!"):
            return
        self.sales_history = []
        self.kitchen_tickets = []
        self.open_orders = {}
        self.next_sale_id = 1
        for p in self.pos_instances.values():
            p['cart'] = []
            p['phone'] = ''
            p['ready_time'] = ''
        self.save_data()
        self.update_cart_display()
        self.update_dashboard_kpis()
        self.update_reports()
        self.update_receipts_display()
        if self.ethernet_server:
            self.ethernet_server.broadcast_to_clients()
        messagebox.showinfo("Sotuv tozalandi", "Sotuv tarixi muvaffaqiyatli o'chirildi.")

    def zero_out_product_quantities(self):
        if getattr(self, 'current_role', 'kassir') != 'admin':
            messagebox.showerror("Ruxsat yo'q", "Mahsulotlar miqdorini nollash faqat admin uchun.")
            return
        if not messagebox.askyesno("Miqdorni nollash", "Barcha ombordagi mahsulotlar sonini 0 qilmoqchimisiz?\n\nNomlar, tannarx va sotish narxlari saqlanib qoladi."):
            return
        for item in self.inventory.values():
            item['quantity'] = 0.0
        for cat_list in self.products.values():
            for prod in cat_list:
                if 'quantity' in prod:
                    prod['quantity'] = 0.0
        self.save_data()
        self.update_inventory_display()
        self.refresh_pos_product_lists()
        if self.ethernet_server:
            self.ethernet_server.broadcast_to_clients()
        messagebox.showinfo("Miqdorlar nollanadi", "Barcha ombordagi mahsulotlar miqdori 0 ga o'zgartirildi.")

    def full_reset_system(self):
        """Barcha ma'lumotlarni boshlang'ich holatga qaytarish (FULL RESET)."""
        if getattr(self, 'current_role', 'kassir') != 'admin':
            messagebox.showerror('Ruxsat yo\'q', 'Full Reset faqat admin tomonidan amalga oshirilishi mumkin.')
            return

        # Birinchi tasdiqlash
        confirm1 = messagebox.askyesno(
            '⛔ FULL RESET',
            'DIQQAT!\n\n'
            'Bu amal quyidagilarni BUTUNLAY o\'chirib yuboradi:\n'
            '  • Barcha savdo tarixi va cheklar\n'
            '  • Butun ombor inventarizatsiyasi\n'
            '  • Barcha mijozlar va qarzlar\n'
            '  • Barcha xarajatlar va to\'lovlar\n'
            '  • Barcha yetib kelgan baliqlar\n\n'
            'Foydalanuvchi hisoblar (admin/parollar) SAQLANIB qoladi.\n\n'
            'Davom etish uchun "Ha" ni bosing.',
            icon='warning'
        )
        if not confirm1:
            return

        # Ikkinchi tasdiqlash (admin paroli orqali)
        import tkinter.simpledialog as sd
        pwd = sd.askstring(
            'FULL RESET — Tasdiqlash',
            'Iltimos, admin parolini kiriting (tasdiqlash uchun):',
            show='*'
        )
        if pwd is None:
            return
        if pwd != self.cashiers.get('admin', {}).get('password', '4321'):
            messagebox.showerror('Xato', 'Admin paroli noto\'g\'ri! Reset bekor qilindi.')
            return

        # Reset amal
        self.sales_history = []
        self.inventory = {}
        self.products = {}
        self.customers = {}
        self.expenses = []
        self.payments = []
        self.credits = []
        self.arrived_fish = []
        self.next_sale_id = 1
        self.cart = []
        self.open_orders = {}
        self.kitchen_tickets = []
        self.product_images = {}
        self.pos_instances = {
            i: {'cart': [], 'print_check_var': None}
            for i in range(1, len(self.rooms) + 1)
        }

        self.save_data()

        # Sahifalar keshini tozalash (qayta yaratilsin)
        pages_to_clear = ['dashboard', 'pos', 'arrived_fish', 'products', 'inventory',
                          'customers', 'reports', 'others', 'receipts',
                          'low_stock_report', 'cashiers_report']
        for pg in pages_to_clear:
            if pg in self.pages:
                try:
                    self.pages[pg].destroy()
                except Exception:
                    pass
                del self.pages[pg]

        messagebox.showinfo(
            '✅ FULL RESET bajarildi',
            'Barcha ma\'lumotlar muvaffaqiyatli o\'chirildi.\n\n'
            'Foydalanuvchi hisoblar (admin, kassir va boshqalar) saqlanib qoldi.\n\n'
            'Tizim boshlang\'ich holatga qaytarildi.'
        )
        self.switch_page('dashboard')

    def refresh_waiters_tree(self):

        if not hasattr(self, 'waiters_tree'):
            return
        self.waiters_tree.delete(*self.waiters_tree.get_children())
        for username, data in sorted(self.cashiers.items()):
            role = data.get('role', 'kassir')
            self.waiters_tree.insert(
                '', 'end', iid=username,
                values=(username, ROLE_LABELS.get(role, role))
            )

    def add_user_account(self):
        if getattr(self, 'current_role', 'kassir') != 'admin':
            messagebox.showerror("Ruxsat etilmadi", "Foydalanuvchi qo'shish faqat Admin uchun ruxsat etilgan!")
            return
        win, body = self._themed_dialog("Yangi foydalanuvchi", width=420, height=380)
        user_var = tk.StringVar()
        pwd_var = tk.StringVar()
        role_var = tk.StringVar(value='Ofitsiant')
        self._dialog_labeled_entry(body, "Login", user_var)
        pwd_entry = self._dialog_labeled_entry(body, "Parol", pwd_var)
        try:
            pwd_entry.configure(show='*')
        except tk.TclError:
            pass
        tk.Label(
            body, text="Lavozim", font=ui_font(9), anchor='w',
            bg=self.colors['bg_secondary'], fg=self.colors['text_secondary']
        ).pack(fill='x', pady=(8, 2))
        role_combo = ttk.Combobox(
            body, textvariable=role_var, state='readonly', font=ui_font(11),
            values=tuple(ROLE_LABELS.values())
        )
        role_combo.pack(fill='x', ipady=4)

        def save():
            username = user_var.get().strip()
            password = pwd_var.get()
            label = role_var.get().strip()
            role = next((key for key, value in ROLE_LABELS.items() if value == label), 'ofitsiant')
            if not username or not password:
                messagebox.showerror("Login", "Login va parol shart.", parent=win)
                return
            if username in self.cashiers:
                messagebox.showwarning("Login", "Bu login band.", parent=win)
                return
            if role not in ROLE_LABELS:
                messagebox.showerror("Lavozim", "Lavozim noto'g'ri.", parent=win)
                return
            self.cashiers[username] = {'password': password, 'role': role}
            self.save_data()
            self.refresh_waiters_tree()
            if self.ethernet_server:
                self.ethernet_server.broadcast_to_clients()
            win.destroy()

        tk.Button(
            body, text="Saqlash", command=save, font=ui_font(11, 'bold'),
            bg=self.colors['success'], fg=self.colors['on_accent'], bd=0, cursor='hand2', pady=9
        ).pack(fill='x', pady=(16, 0))

    def add_waiter_account(self):
        self.add_user_account()

    def change_selected_user_password(self):
        if getattr(self, 'current_role', 'kassir') != 'admin':
            messagebox.showerror("Ruxsat etilmadi", "Foydalanuvchilar parolini o'zgartirish faqat Admin uchun ruxsat etilgan!")
            return
        selected = self.waiters_tree.selection() if hasattr(self, 'waiters_tree') else ()
        if not selected:
            messagebox.showwarning("Foydalanuvchi", "Avval loginni tanlang.")
            return
        username = str(selected[0])
        password = simpledialog.askstring("Parol", f"{username} uchun yangi parol:", show='*')
        if not password:
            return
        self.cashiers.setdefault(username, {})['password'] = password
        self.save_data()
        if self.ethernet_server:
            self.ethernet_server.broadcast_to_clients()
        messagebox.showinfo("Parol", f"{username} paroli yangilandi.")

    def remove_user_account(self):
        if getattr(self, 'current_role', 'kassir') != 'admin':
            messagebox.showerror("Ruxsat etilmadi", "Foydalanuvchini o'chirish faqat Admin uchun ruxsat etilgan!")
            return
        selected = self.waiters_tree.selection() if hasattr(self, 'waiters_tree') else ()
        if not selected:
            return
        username = str(selected[0])
        if username == self.current_user:
            messagebox.showerror("Login", "Hozir tizimga kirgan foydalanuvchini o'chirib bo'lmaydi.")
            return
        role = self.cashiers.get(username, {}).get('role')
        admins = [name for name, data in self.cashiers.items() if data.get('role') == 'admin']
        if role == 'admin' and len(admins) <= 1:
            messagebox.showerror("Admin", "Oxirgi admin o'chirilmaydi.")
            return
        if messagebox.askyesno("Tasdiqlash", f"{username} loginini o'chirasizmi?"):
            self.cashiers.pop(username, None)
            self.save_data()
            self.refresh_waiters_tree()
            if self.ethernet_server:
                self.ethernet_server.broadcast_to_clients()

    def remove_waiter_account(self):
        self.remove_user_account()

    def save_restaurant_name(self):
        name = self.custom_receipt_name.get().strip()
        if not name:
            messagebox.showwarning("Nomi", "Oshxona nomini kiriting.")
            return
        self._apply_restaurant_name(name)
        self.save_config()
        self.save_data()
        messagebox.showinfo("Chek", "Oshxona nomi saqlandi. Chek yuqorisida shu nom katta va qalin chiqadi.")

    def upload_receipt_logo(self):
        file_path = filedialog.askopenfilename(
            title="Chek uchun logotip rasmini tanlang",
            filetypes=[("Rasm fayllari", "*.png *.jpg *.jpeg *.bmp *.gif *.ico"), ("Barchasi", "*.*")]
        )
        if not file_path:
            return
        try:
            target_dir = os.path.dirname(os.path.abspath(__file__))
            ext = os.path.splitext(file_path)[1]
            dest_filename = f"receipt_logo{ext}"
            dest_path = os.path.join(target_dir, dest_filename)
            shutil.copyfile(file_path, dest_path)
            self.data['receipt_logo_path'] = dest_path
            self.save_data()
            self._update_settings_logo_preview()
            messagebox.showinfo("Logotip", "Chek logotipi muvaffaqiyatli saqlandi!")
        except Exception as exc:
            messagebox.showerror("Xato", f"Logotipni saqlashda xato: {exc}")

    def remove_receipt_logo(self):
        if self.data.get('receipt_logo_path'):
            self.data['receipt_logo_path'] = ''
            self.save_data()
            self._update_settings_logo_preview()
            messagebox.showinfo("Logotip", "Logotip o'chirildi.")

    def _update_settings_logo_preview(self):
        lbl = getattr(self, 'logo_preview_lbl', None)
        if lbl is None:
            return
        path = self.data.get('receipt_logo_path', '')
        if path and os.path.exists(path):
            try:
                from PIL import Image, ImageTk
                img = Image.open(path)
                img.thumbnail((120, 60))
                photo = ImageTk.PhotoImage(img)
                lbl.config(image=photo, text="", width=120, height=60)
                lbl.image = photo
                return
            except Exception:
                lbl.config(image='', text=f"📷 {os.path.basename(path)}", width=30, height=4)
                lbl.image = None
                return
        lbl.config(image='', text="(Logotip biriktirilmagan)", width=30, height=4)
        lbl.image = None

    def _apply_restaurant_name(self, name):
        name = (name or '').strip() or 'Rem Fish Oshxonasi'
        self.custom_program_name = name
        if self.custom_receipt_name.get() != name:
            self.custom_receipt_name.set(name)
        try:
            self.root.title(name)
        except tk.TclError:
            pass
        if hasattr(self, 'logo_label'):
            try:
                if self.logo_label.winfo_exists():
                    self.logo_label.config(text=name)
            except tk.TclError:
                pass

    def update_system_stats(self):
        pass

    def create_dashboard_page(self):
        page, inner = self._page_shell('dashboard')

        # Header Title
        form_head = tk.Frame(inner, bg=self.colors['bg_primary'])
        form_head.pack(fill='x', padx=10, pady=(10, 5))
        tk.Label(
            form_head, text="🏠 BOSH SAHIFA (Dashboard)", font=ui_font(16, 'bold'),
            bg=self.colors['bg_primary'], fg=self.colors['text_primary']
        ).pack(side='left')

        self.dashboard_values = {
            'today': tk.StringVar(value="0 so'm"),
            'products': tk.StringVar(value="0"),
            'customers': tk.StringVar(value="0"),
            'low': tk.StringVar(value="0"),
            'inventory_value': tk.StringVar(value="0 so'm"),
            'expected_profit': tk.StringVar(value="0 so'm")
        }

        # Grid of Cards
        cards_container = tk.Frame(inner, bg=self.colors['bg_primary'])
        cards_container.pack(fill='x', padx=10, pady=(0, 10))

        # Row 1 (4 cards)
        r1_frame = tk.Frame(cards_container, bg=self.colors['bg_primary'])
        r1_frame.pack(fill='x', pady=(0, 6))

        r1_cards = (
            ("💰 Jami Sotuv (Bugun)", self.dashboard_values['today'], '#22c55e'),
            ("📦 Jami Mahsulotlar", self.dashboard_values['products'], '#3b82f6'),
            ("👥 Jami Mijozlar", self.dashboard_values['customers'], '#a855f7'),
            ("⚠️ Kam Qolgan Mahsulotlar", self.dashboard_values['low'], '#f97316')
        )

        for idx, (title, var, color) in enumerate(r1_cards):
            card = tk.Frame(
                r1_frame, bg=self.colors['bg_secondary'],
                highlightbackground=self.colors['border'], highlightthickness=1
            )
            card.pack(side='left', fill='both', expand=True, padx=3 if idx > 0 else (0, 3))

            tk.Label(
                card, text=title, font=ui_font(10, 'bold'),
                bg=self.colors['bg_secondary'], fg=color
            ).pack(anchor='center', pady=(12, 6))

            tk.Label(
                card, textvariable=var, font=ui_font(18, 'bold'),
                bg=self.colors['bg_secondary'], fg=self.colors['text_primary']
            ).pack(anchor='center', pady=(0, 12))

        # Row 2 (2 cards)
        r2_frame = tk.Frame(cards_container, bg=self.colors['bg_primary'])
        r2_frame.pack(fill='x')

        r2_cards = (
            ("🧺 Ombor Summasi", self.dashboard_values['inventory_value'], '#22c55e'),
            ("📈 Kutilayotgan Foyda", self.dashboard_values['expected_profit'], '#3b82f6')
        )

        for idx, (title, var, color) in enumerate(r2_cards):
            card = tk.Frame(
                r2_frame, bg=self.colors['bg_secondary'],
                highlightbackground=self.colors['border'], highlightthickness=1
            )
            card.pack(side='left', fill='both', expand=True, padx=3 if idx > 0 else (0, 3))

            tk.Label(
                card, text=title, font=ui_font(10, 'bold'),
                bg=self.colors['bg_secondary'], fg=color
            ).pack(anchor='center', pady=(12, 6))

            tk.Label(
                card, textvariable=var, font=ui_font(18, 'bold'),
                bg=self.colors['bg_secondary'], fg=self.colors['text_primary']
            ).pack(anchor='center', pady=(0, 12))

        # Bottom Quick Actions Card
        actions_card = tk.Frame(inner, bg=self.colors['bg_secondary'], highlightbackground=self.colors['border'], highlightthickness=1)
        actions_card.pack(fill='x', padx=10, pady=10)

        tk.Label(
            actions_card, text="Tezkor Amallar / So'nggi Sotuvlar", font=ui_font(11, 'bold'),
            bg=self.colors['bg_secondary'], fg=self.colors['text_primary']
        ).pack(anchor='w', padx=14, pady=(12, 8))

        btn_row = tk.Frame(actions_card, bg=self.colors['bg_secondary'])
        btn_row.pack(fill='x', padx=14, pady=(0, 14))

        tk.Button(
            btn_row, text="🛒 Yangi Savdo Boshlash", command=lambda: self.switch_page('pos'),
            bg='#2563eb', fg='#ffffff', font=ui_font(10, 'bold'), bd=0, padx=16, pady=10, cursor='hand2'
        ).pack(side='left', padx=(0, 10))

        tk.Button(
            btn_row, text="📦 Omborni Ko'rish", command=lambda: self.switch_page('inventory'),
            bg='#f97316', fg='#ffffff', font=ui_font(10, 'bold'), bd=0, padx=16, pady=10, cursor='hand2'
        ).pack(side='left', padx=(0, 10))

        tk.Button(
            btn_row, text="📊 Hisobotlarni Ko'rish", command=lambda: self.switch_page('reports'),
            bg='#22c55e', fg='#ffffff', font=ui_font(10, 'bold'), bd=0, padx=16, pady=10, cursor='hand2'
        ).pack(side='left')

        self.update_dashboard_kpis()
        return page

    def create_receipts_page(self):
        page, inner = self._page_shell('receipts')
        self.page_header(inner, "🧾", "Cheklar", "Yakunlangan buyurtmalar va qayta chop etish")
        toolbar = tk.Frame(inner, bg=self.colors['bg_primary'])
        toolbar.pack(fill='x', padx=8, pady=(0, 8))
        self.today_receipts_value = tk.StringVar()
        tk.Label(toolbar, textvariable=self.today_receipts_value, font=('Arial', 13, 'bold'),
                 bg=self.colors['bg_primary'], fg=self.colors['success']).pack(side='right')
        tk.Button(toolbar, text="Chekni ko'rish", command=self.show_receipt_details,
                  bg=self.colors['accent_blue'], fg=self.colors['on_accent'], bd=0, padx=15, pady=9).pack(side='left')
        tk.Button(toolbar, text="Mahsulotni qaytarish", command=self.show_receipt_details,
                  bg=self.colors['danger'], fg=self.colors['on_accent'], bd=0, padx=15, pady=9).pack(side='left', padx=8)
        tk.Button(toolbar, text="Qayta chop etish", command=lambda: self.show_receipt_details(True),
                  bg=self.colors['warning'], fg=self.colors['on_accent'], bd=0, padx=15, pady=9).pack(side='left')
        tree_host = self._tree_host(inner, padx=8, pady=(0, 8))
        self.receipts_tree = ttk.Treeview(
            tree_host, columns=('id', 'date', 'room', 'waiter', 'items', 'fee', 'total'), show='headings'
        )
        for column, title, width in (
            ('id', 'Chek', 75), ('date', 'Sana', 175), ('room', 'Xona/Stol', 130),
            ('waiter', 'Ofitsiant', 145), ('items', 'Pozitsiya', 90),
            ('fee', 'Xizmat haqi', 130), ('total', 'Jami', 145)
        ):
            self.receipts_tree.heading(column, text=title)
            self.receipts_tree.column(column, width=width)
        self._attach_tree_scroll(self.receipts_tree)
        self.receipts_tree.bind('<Double-1>', lambda _e: self.show_receipt_details())
        self.update_receipts_display()
        return page

    def update_receipts_display(self):
        if hasattr(self, 'receipts_tree') and self.receipts_tree:
            self.receipts_tree.delete(*self.receipts_tree.get_children())
            for index, sale in enumerate(reversed(self.sales_history)):
                self.receipts_tree.insert('', 'end', iid=f"receipt-{index}", values=(
                    sale.get('sale_id', ''), sale.get('date', ''), sale.get('room', '-'),
                    sale.get('waiter', sale.get('cashier', '-')), len(sale.get('items', [])),
                    f"{self._sale_service_fee(sale):,.0f}",
                    f"{self._sale_total(sale):,.0f}"
                ))
        if hasattr(self, 'today_receipts_value') and self.today_receipts_value:
            today = datetime.now().strftime('%Y-%m-%d')
            self.today_receipts_value.set(
                f"Bugungi tushum: {sum(self._sale_total(s) for s in self.sales_history if str(s.get('date', '')).startswith(today)):,.0f} so'm"
            )

    def show_receipt_details(self, print_now=False):
        selected = self.receipts_tree.selection() if hasattr(self, 'receipts_tree') else ()
        if not selected:
            messagebox.showwarning("Chek", "Avval chekni tanlang.")
            return
        values = self.receipts_tree.item(selected[0], 'values')
        sale_id = str(values[0])
        sale = next((row for row in self.sales_history if str(row.get('sale_id')) == sale_id), None)
        if not sale:
            return
        if print_now:
            self._print_text(self._generate_receipt_content(sale))
            return
        win = tk.Toplevel(self.root)
        win.title(f"Chek #{sale_id}")
        win.geometry('850x550')
        win.minsize(520, 360)
        win.resizable(True, True)
        tree_host = self._tree_host(win, padx=10, pady=10)
        tree = ttk.Treeview(tree_host, columns=('sku', 'name', 'qty', 'price', 'total'), show='headings')
        for column, title in (('sku', 'SKU'), ('name', 'Mahsulot'), ('qty', 'Miqdor'), ('price', 'Narx'), ('total', 'Jami')):
            tree.heading(column, text=title)
            tree.column(column, width=140)
        self._attach_tree_scroll(tree)
        for index, item in enumerate(sale.get('items', [])):
            tree.insert('', 'end', iid=f"item-{index}", values=(
                item.get('sku', ''), item.get('name', ''), f"{self._number(item.get('qty')):g}",
                f"{self._number(item.get('price')):,.0f}", f"{self._number(item.get('total')):,.0f}"
            ))
        fee = self._sale_service_fee(sale)
        fee_pct = self._number(sale.get('service_fee_pct'))
        fee_txt = f" | Xizmat haqi: {fee:,.0f}"
        if fee > 0 and fee_pct > 0:
            fee_txt += f" ({fee_pct:g}%)"
        summary = tk.Label(
            win, text=f"Chegirma: {self._number(sale.get('discount')):,.0f}{fee_txt} | Yakuniy: {self._sale_total(sale):,.0f}",
            font=('Arial', 13, 'bold')
        )
        summary.pack(pady=5)

        def do_return():
            chosen = tree.selection()
            if not chosen:
                messagebox.showwarning("Qaytarish", "Mahsulotni tanlang.", parent=win)
                return
            item_index = int(str(chosen[0]).split('-')[-1])
            available = self._number(sale['items'][item_index].get('qty'))
            qty = simpledialog.askfloat(
                "Qaytarish", f"Qaytariladigan miqdor (maks. {available:g}):",
                minvalue=0.001, maxvalue=available, parent=win
            )
            if qty is None:
                return
            try:
                self.return_sale_item(sale_id, item_index, qty)
            except ValueError as exc:
                messagebox.showerror("Xato", str(exc), parent=win)
                return
            win.destroy()
            self.update_all_displays()
        actions = tk.Frame(win)
        actions.pack(fill='x', padx=10, pady=10)
        tk.Button(actions, text="Mahsulotni qaytarish", command=do_return,
                  bg=self.colors['danger'], fg=self.colors['on_accent'], bd=0, padx=14, pady=8).pack(side='left')
        tk.Button(actions, text="Chekni ko'rish", command=lambda: self.show_receipt_preview(
            "Buyurtma raqami", self._generate_receipt_content(sale)
        ), bg=self.colors['accent_blue'], fg=self.colors['on_accent'], bd=0, padx=14, pady=8).pack(side='right')

    def return_selected_product(self):
        self.show_receipt_details()

    def return_sale_item(self, sale_id, item_index, quantity):
        sale = next((x for x in self.sales_history if str(x.get('sale_id')) == str(sale_id)), None)
        if not sale or item_index < 0 or item_index >= len(sale.get('items', [])):
            raise ValueError("Chek yoki mahsulot topilmadi")
        item = sale['items'][item_index]
        quantity = self._number(quantity)
        available = self._number(item.get('qty'))
        if quantity <= 0 or quantity > available + 1e-9:
            raise ValueError("Qaytarish miqdori noto'g'ri")
        old_total = self._number(sale.get('total'))
        old_final = self._sale_total(sale)
        refund_gross = quantity * self._number(item.get('price'))
        refund_final = refund_gross * (old_final / old_total if old_total else 0)
        sku = str(item.get('sku', ''))
        if sku in self.inventory:
            self.inventory[sku]['quantity'] = self._number(self.inventory[sku].get('quantity')) + quantity
        item['qty'] = max(0, available - quantity)
        item['total'] = item['qty'] * self._number(item.get('price'))
        sale['total'] = max(0, old_total - refund_gross)
        sale['final_total'] = max(0, old_final - refund_final)
        ratio = refund_final / old_final if old_final else 0
        old_payment_amounts = {
            field: self._number(sale.get(field))
            for field in ('cash_amount', 'card_amount', 'credit_amount')
        }
        for field in ('cash_amount', 'card_amount', 'credit_amount'):
            sale[field] = max(0, old_payment_amounts[field] * (1 - ratio))
        sale['discount'] = max(0, self._number(sale.get('total')) - self._number(sale.get('final_total')))
        returned = {
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'sku': sku,
            'name': item.get('name', ''), 'quantity': quantity, 'amount': refund_final
        }
        sale.setdefault('returns', []).append(returned)
        phone = str(sale.get('customer_phone', ''))
        if phone in self.customers:
            customer = self.customers[phone]
            customer['total_spent'] = max(0, self._number(customer.get('total_spent')) - refund_final)
            credit_refund = old_payment_amounts['credit_amount'] * ratio
            customer['debt'] = max(0, self._number(customer.get('debt')) - credit_refund)
            for purchase in customer.get('purchases', []):
                if str(purchase.get('sale_id')) == str(sale_id):
                    purchase['amount'] = max(0, self._number(purchase.get('amount')) - refund_final)
                    purchase['credit'] = max(0, self._number(purchase.get('credit')) - credit_refund)
                    purchase.setdefault('returns', []).append(dict(returned))
                    break
        self.expenses.append({
            'date': returned['date'], 'name': f"Chek #{sale_id} qaytarish",
            'amount': refund_final, 'note': f"{item.get('name')} {quantity:g}", 'type': 'return'
        })
        self.save_data()
        return returned

    def export_data(self):
        pass

    def reset_system(self):
        pass

    def save_receipt_printer_name(self):
        pass

    def save_barcode_printer_name(self):
        pass

    def change_password(self):
        pass

    def change_cashier_report_password(self):
        pass

    def refresh_cashier_list(self):
        pass

    def add_cashier(self):
        self.add_user_account()

    def admin_change_user_password(self):
        self.change_selected_user_password()

    def remove_cashier(self):
        self.remove_user_account()

    def save_customization(self):
        self.save_restaurant_name()

    def print_barcode_for_sku(self, sku):
        pass

    def save_data(self):
        self.save_data_locally()
        self.broadcast_data_to_clients()

    def save_data_locally(self):
        data = {
            'products': self.products,
            'inventory': self.inventory,
            'sales_history': self.sales_history,
            'customers': self.customers,
            'suppliers': self.suppliers,
            'expenses': self.expenses,
            'payments': self.payments,
            'credits': self.credits,
            'arrived_fish': getattr(self, 'arrived_fish', []),
            'next_sale_id': self.next_sale_id,
            'cashiers': self.cashiers,
            'rooms': self.rooms,
            'open_orders': self.open_orders,
            'kitchen_tickets': self.kitchen_tickets,
            'product_images': getattr(self, 'product_images', {}),
            'restaurant_name': self._receipt_name(),
            'service_fee_pct': getattr(self, 'service_fee_pct', 0.0),
            'room_carts': {
                index: value.get('cart', [])
                for index, value in self.pos_instances.items()
                if value.get('cart')
            }
        }
        try:
            with open(self.data_file, 'wb') as f:
                pickle.dump(data, f)
        except Exception as e:
            print(f"Error saving data locally: {e}")

    def broadcast_data_to_clients(self):
        if self.ethernet_server:
            try:
                self.ethernet_server.broadcast_to_clients()
            except Exception as exc:
                print(f"Ethernet broadcast xatosi: {exc}")

    def keep_alive_pinger(self):
        pass

    def toggle_receipt_preview(self):
        if hasattr(self, 'preview_check_var'):
            self.show_receipt_preview_enabled = bool(self.preview_check_var.get())
            self.save_config()

    def enable_product_images_nav(self):
        self.product_images_nav_enabled = True
        self.save_config()
        self._rebuild_sidebar()
        messagebox.showinfo(
            "Mahsulot rasmlari",
            "Chap menyuda «Mahsulot rasmlari» tugmasi ochildi. SKU yoki nom bo'yicha topib rasm qo'shing."
        )
        self.switch_page('product_images')

    def toggle_hide_kitchen_button(self):
        self.hide_kitchen_check_button = bool(
            self.hide_kitchen_var.get() if hasattr(self, 'hide_kitchen_var') else False
        )
        self.save_config()
        for data in self.pos_instances.values():
            btn = data.get('kitchen_btn')
            if not btn:
                continue
            try:
                if self.hide_kitchen_check_button:
                    btn.pack_forget()
                else:
                    btn.pack(side='left', fill='x', expand=True, padx=(4, 0))
            except tk.TclError:
                pass

    def create_product_images_page(self):
        page, inner = self._page_shell('product_images')
        self.page_header(inner, "🖼", "Mahsulot rasmlari", "SKU yoki nom bo'yicha topib rasm biriktiring")
        bar = tk.Frame(inner, bg=self.colors['bg_primary'])
        bar.pack(fill='x', padx=10, pady=(0, 8))
        self.image_search_var = tk.StringVar()
        search = tk.Entry(
            bar, textvariable=self.image_search_var, font=ui_font(12),
            bg=self.colors['input_bg'], fg=self.colors['text_primary'],
            insertbackground=self.colors['text_primary'], bd=0,
            highlightthickness=1, highlightbackground=self.colors['border']
        )
        search.pack(side='left', fill='x', expand=True, ipady=7)
        search.bind('<KeyRelease>', lambda _e: self.refresh_product_images_grid())
        tk.Button(
            bar, text="Qidirish", command=self.refresh_product_images_grid,
            bg=self.colors['accent_blue'], fg=self.colors['on_accent'],
            font=ui_font(10, 'bold'), bd=0, padx=14, pady=8, cursor='hand2'
        ).pack(side='left', padx=(8, 0))
        grid_wrap, grid_inner, _canvas = self._make_scroll_area(inner, self.colors['bg_primary'])
        grid_wrap.pack(fill='both', expand=True, padx=10, pady=(0, 12))
        self.product_images_inner = grid_inner
        self.refresh_product_images_grid()
        return page

    def refresh_product_images_grid(self):
        inner = getattr(self, 'product_images_inner', None)
        if inner is None or not inner.winfo_exists():
            return
        for child in inner.winfo_children():
            child.destroy()
        needle = self.image_search_var.get().strip().lower() if hasattr(self, 'image_search_var') else ''
        items = list(self._iter_sellable_products(needle))
        if not items:
            tk.Label(
                inner, text="Mahsulot topilmadi.",
                bg=self.colors['bg_primary'], fg=self.colors['text_secondary'],
                font=ui_font(12)
            ).pack(pady=30)
            return
        columns = 4
        for col in range(columns):
            inner.grid_columnconfigure(col, weight=1, uniform='img')
        for index, (sku, name, price, unit, category) in enumerate(items):
            row, col = divmod(index, columns)
            card = tk.Frame(
                inner, bg=self.colors['bg_secondary'],
                highlightbackground=self.colors['border'], highlightthickness=1, padx=10, pady=10
            )
            card.grid(row=row, column=col, sticky='nsew', padx=6, pady=6)
            photo = self._load_product_photo(sku, 96)
            if photo:
                img_lbl = tk.Label(card, image=photo, bg=self.colors['bg_secondary'])
                img_lbl.image = photo
                img_lbl.pack()
            else:
                tk.Label(
                    card, text="Rasm yo'q", font=ui_font(10),
                    bg=self.colors['bg_secondary'], fg=self.colors['text_secondary']
                ).pack(pady=20)
            tk.Label(
                card, text=name, font=ui_font(11, 'bold'),
                bg=self.colors['bg_secondary'], fg=self.colors['text_primary'], wraplength=160
            ).pack(pady=(6, 0))
            tk.Label(
                card, text=f"SKU: {sku}", font=ui_font(9),
                bg=self.colors['bg_secondary'], fg=self.colors['text_secondary']
            ).pack()
            btn_frame_img = tk.Frame(card, bg=self.colors['bg_secondary'])
            btn_frame_img.pack(fill='x', pady=(8, 0))
            tk.Button(
                btn_frame_img, text="📷 Rasm qo'shish", command=lambda s=sku: self.pick_product_image(s),
                bg=self.colors['success'], fg=self.colors['on_accent'],
                font=ui_font(9, 'bold'), bd=0, pady=6, cursor='hand2'
            ).pack(fill='x')
            if self._load_product_photo(sku, 32):
                tk.Button(
                    btn_frame_img, text="🗑 Rasmni o'chirish", command=lambda s=sku: self.delete_product_image(s),
                    bg=self.colors['danger'], fg=self.colors['on_accent'],
                    font=ui_font(9, 'bold'), bd=0, pady=5, cursor='hand2'
                ).pack(fill='x', pady=(4, 0))

    def pick_product_image(self, sku):
        path = filedialog.askopenfilename(
            title="Mahsulot rasmi",
            filetypes=[('Rasmlar', '*.png *.jpg *.jpeg *.gif *.webp *.bmp'), ('Barchasi', '*.*')]
        )
        if not path:
            return
        if self._save_product_image_file(sku, path):
            self.refresh_product_images_grid()
            self.refresh_pos_product_lists()
            messagebox.showinfo("Rasm", "Rasm saqlandi. POS va ofitsiantda kartada ko'rinadi.")

    def load_config(self):
        data = load_ui_config(self.config_file)
        mode = str(data.get('theme_mode', 'dark')).lower()
        self.theme_mode = 'light' if mode == 'light' else 'dark'
        self.colors = theme_palette(self.theme_mode)
        name = str(data.get('restaurant_name', '')).strip()
        if name:
            self.custom_program_name = name
            self.custom_receipt_name.set(name)
        self.show_receipt_preview_enabled = bool(data.get('show_receipt_preview', False))
        self.hide_kitchen_check_button = bool(data.get('hide_kitchen_check_button', False))
        self.product_images_nav_enabled = bool(data.get('product_images_nav_enabled', False))
        self.receipt_printer_name = str(data.get('printer_name', self.receipt_printer_name or '')).strip()
        self.barcode_printer_name = str(data.get('barcode_printer_name', self.barcode_printer_name or '')).strip()
        if hasattr(self, 'printer_name_var'):
            self.printer_name_var.set(self.receipt_printer_name)
        if hasattr(self, 'barcode_printer_name_var'):
            self.barcode_printer_name_var.set(self.barcode_printer_name)

    def save_config(self):
        existing = load_ui_config(self.config_file)
        existing.update({
            'theme_mode': self.theme_mode,
            'restaurant_name': self._receipt_name(),
            'show_receipt_preview': getattr(self, 'show_receipt_preview_enabled', False),
            'hide_kitchen_check_button': getattr(self, 'hide_kitchen_check_button', False),
            'product_images_nav_enabled': getattr(self, 'product_images_nav_enabled', False),
            'printer_name': self.receipt_printer_name,
            'barcode_printer_name': self.barcode_printer_name,
        })
        save_ui_config(self.config_file, existing)

    def start_auto_sync(self):
        pass

    def _apply_sync_data(self, data):
        pass

    def load_data(self):
        source_file = self.data_file
        if not os.path.exists(source_file) and os.path.exists(self.legacy_data_file):
            source_file = self.legacy_data_file
        if os.path.exists(source_file):
            try:
                with open(source_file, 'rb') as f:
                    data = pickle.load(f)
                    self.products = data.get('products', {})
                    self.inventory = data.get('inventory', {})
                    self.sales_history = data.get('sales_history', [])
                    self.customers = data.get('customers', {})
                    self.suppliers = data.get('suppliers', {})
                    self.expenses = data.get('expenses', [])
                    self.payments = data.get('payments', [])
                    self.credits = data.get('credits', [])
                    self.arrived_fish = data.get('arrived_fish', [])
                    self.next_sale_id = data.get('next_sale_id', 1)
                    self.cashiers.update(data.get('cashiers', {}))
                    self.rooms = data.get('rooms', self.rooms)
                    self.open_orders = data.get('open_orders', {})
                    self.kitchen_tickets = data.get('kitchen_tickets', [])
                    self.product_images = data.get('product_images', {}) or {}
                    self.service_fee_pct = float(data.get('service_fee_pct', getattr(self, 'service_fee_pct', 0.0)) or 0.0)
                    restaurant_name = str(data.get('restaurant_name', '')).strip()
                    if restaurant_name:
                        self._apply_restaurant_name(restaurant_name)
                    for index, cart in data.get('room_carts', {}).items():
                        index = int(index)
                        if index in self.pos_instances:
                            self.pos_instances[index]['cart'] = cart
                            if cart and index <= len(self.rooms):
                                room_name = self.rooms[index - 1]
                                self.open_orders.setdefault(room_name, {
                                    'room': room_name,
                                    'items': cart,
                                    'waiter': 'admin',
                                    'updated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                                })
                    self.normalize_data()
                    if source_file != self.data_file:
                        self.save_data_locally()
            except Exception as e:
                print(f"Error loading data: {e}")
        else:
            self.normalize_data()

    def default_products(self):
        return {}

    def load_product_categories(self):
        pass

    def _products_from_inventory(self):
        pass

    def _send_message(self, sock, data):
        pass

    def _receive_message(self, sock):
        pass

    def start_as_server(self):
        pass

    def accept_clients(self):
        pass

    def handle_client(self, client_sock):
        pass

    def connect_to_server(self):
        pass

    def _connect_and_listen(self):
        pass

    def listen_to_server(self):
        pass

    def request_data_from_server(self):
        pass

    def process_network_data(self, data):
        pass

    def update_ui_from_network(self):
        pass

    def toggle_usb_sync(self):
        pass

    def _start_flask_server(self):
        if server:
            try:
                threading.Thread(target=lambda: server.app.run(host='0.0.0.0', port=5000, debug=False), daemon=True).start()
            except Exception as e:
                print(f"Flask start error: {e}")

    def start_ethernet_server(self):
        if _ETHERNET_SYNC_AVAILABLE and not self.ethernet_server:
            try:
                self.ethernet_server = EthernetServer(
                    get_data_fn=self.get_full_data_as_json,
                    on_client_request_fn=self._on_ethernet_message,
                    on_sale_fn=self._on_ethernet_sale_received
                )
                self.ethernet_server.start()
                print(f"[POS] Ethernet server: {', '.join(_eth_get_local_ips() or [_eth_get_local_ip()])}")
            except Exception as e:
                print(f"Ethernet server error: {e}")

    def _lan_info_text(self):
        ips = []
        try:
            ips = list(_eth_get_local_ips())
        except Exception:
            pass
        if not ips:
            try:
                ips = [_eth_get_local_ip()]
            except Exception:
                ips = ['aniqlanmadi']
        clients = self.ethernet_server.client_count if self.ethernet_server else 0
        return (
            f"POS IP: {', '.join(ips)}   Port: 9999\n"
            f"Ulangan ofitsiantlar: {clients}\n"
            f"Holat: {'server ishlayapti' if self.ethernet_server else 'server yoqilmagan'}"
        )

    def update_ethernet_status(self):
        if hasattr(self, 'eth_status_var'):
            clients = self.ethernet_server.client_count if self.ethernet_server else 0
            if not self.ethernet_server:
                self.eth_status_var.set("LAN: o'chiq")
            elif clients:
                self.eth_status_var.set(f"LAN: {clients} ofitsiant ulandi")
            else:
                self.eth_status_var.set("LAN: ofitsiant kutilmoqda")
        if hasattr(self, 'lan_info_var'):
            self.lan_info_var.set(self._lan_info_text())
        self.root.after(2000, self.update_ethernet_status)

    def _on_ethernet_sale_received(self, sale_payload):
        pass

    def _authenticate_waiter(self, payload):
        username = str(payload.get('waiter', '')).strip()
        password = str(payload.get('password', ''))
        account = self.cashiers.get(username, {})
        if account.get('role') not in ('ofitsiant', 'kassir') or account.get('password') != password:
            print(f"[EthernetServer] Ofitsiant autentifikatsiyasi rad etildi: {username}")
            return None
        return username

    def _normalize_waiter_items(self, items):
        normalized = []
        if not isinstance(items, list):
            return normalized
        for incoming in items:
            product = self.find_product_by_sku(str(incoming.get('sku', '')))
            if not product:
                continue
            try:
                qty = max(0, float(incoming.get('qty', 0)))
            except (TypeError, ValueError):
                continue
            if qty:
                row = {
                    'sku': product['sku'],
                    'name': incoming.get('name') or product['name'],
                    'price': product['price'],
                    'qty': qty,
                    'total': qty * product['price'],
                    'unit': incoming.get('unit') or product['unit'],
                    'category': incoming.get('category') or product.get('category', ''),
                    'weighed': bool(incoming.get('weighed')),
                    'prep_type': str(incoming.get('prep_type') or '').strip(),
                }
                if incoming.get('line_id'):
                    row['line_id'] = incoming.get('line_id')
                normalized.append(row)
        return normalized

    def _replace_room_order(self, room_name, username, incoming_items, bill_requested=False):
        previous = self.open_orders.get(room_name, {})
        if not incoming_items:
            self.open_orders.pop(room_name, None)
            return []
        self.open_orders[room_name] = {
            'room': room_name,
            'items': [dict(item) for item in incoming_items],
            'waiter': username or previous.get('waiter', self.current_user),
            'updated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'bill_requested': bill_requested or bool(previous.get('bill_requested'))
        }
        return self.open_orders[room_name]['items']

    def _merge_room_order(self, room_name, username, incoming_items, bill_requested=False):
        return self._replace_room_order(room_name, username, incoming_items, bill_requested)

    def _on_ethernet_message(self, message):
        action = message.get('action')
        payload = message.get('data', {})
        if action in ('sync_cart', 'push_order'):
            username = self._authenticate_waiter(payload)
            if not username:
                return False
            room_name = str(payload.get('room', '')).strip()
            if room_name not in self.rooms:
                return False
            normalized = self._normalize_waiter_items(payload.get('items', []))
            if action == 'sync_cart':
                items = self._replace_room_order(room_name, username, normalized, bill_requested=False)
                self.root.after(0, lambda r=room_name, i=items: self._apply_waiter_cart(r, i))
                return True
            if not normalized:
                return False
            items = self._replace_room_order(room_name, username, normalized, bill_requested=False)
            self.root.after(0, lambda r=room_name, i=items: self._apply_waiter_order(r, i))
            return True
        if action == 'request_bill':
            username = self._authenticate_waiter(payload)
            if not username:
                return False
            room_name = str(payload.get('room', '')).strip()
            if room_name not in self.rooms:
                return False
            normalized = self._normalize_waiter_items(payload.get('items', []))
            if normalized:
                items = self._replace_room_order(room_name, username, normalized, bill_requested=True)
            else:
                items = list((self.open_orders.get(room_name) or {}).get('items') or [])
                if room_name in self.open_orders:
                    self.open_orders[room_name]['bill_requested'] = True
            if not items:
                return False
            self.root.after(0, lambda r=room_name, u=username, i=items: self._show_bill_confirmation(r, u, i))
            return True
        return False

    def _apply_waiter_cart(self, room_name, items):
        try:
            index = self.rooms.index(room_name) + 1
        except ValueError:
            return
        self.pos_instances.setdefault(index, {})
        self.pos_instances[index]['cart'] = [dict(item) for item in items]
        if index == getattr(self, 'active_pos_index', None):
            self.update_cart_display()
        self.update_room_button_colors()
        self._refresh_hisoblar()
        self.save_data()

    def _apply_waiter_order(self, room_name, items):
        order = self.open_orders.get(room_name, {})
        self.kitchen_tickets.append({
            'date': order.get('updated_at') or datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'room': room_name,
            'waiter': order.get('waiter', 'ofitsiant'),
            'items': [dict(item) for item in items]
        })
        # Chek ofitsiant monoblokidagi printerdan chiqadi, asosiy POS faqat buyurtmani qabul qiladi
        self._apply_waiter_cart(room_name, items)

    def _activate_room_for_bill(self, room_name, items, switch_ui=True):
        if 'pos' not in self.pages and 'pos' in self.page_creators:
            try:
                self.page_creators['pos']()
            except Exception:
                pass
        if switch_ui and hasattr(self, 'switch_page'):
            try:
                self.switch_page('pos')
            except Exception:
                self._show_page('pos')
        try:
            index = self.rooms.index(room_name) + 1
        except ValueError:
            return
        self.pos_instances[index]['cart'] = [dict(item) for item in items]
        self._select_pos_room(index)
        self.update_room_button_colors()

    def _show_bill_confirmation(self, room_name, waiter, items):
        pending = {
            'room': room_name,
            'waiter': waiter,
            'items': [dict(item) for item in items],
        }
        updated = False
        for row in self.pending_bills:
            if row.get('room') == room_name:
                row['items'] = [dict(item) for item in items]
                row['waiter'] = waiter
                updated = True
                break
        if not updated:
            self.pending_bills.append(pending)
        self._apply_waiter_cart(room_name, items)
        if 'pos' not in self.pages and 'pos' in self.page_creators:
            try:
                self.page_creators['pos']()
            except Exception:
                pass
        if hasattr(self, 'switch_page'):
            try:
                self.switch_page('hisoblar')
            except Exception:
                try:
                    self._show_page('hisoblar')
                except Exception:
                    pass
        self._refresh_hisoblar()
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.attributes('-topmost', True)
            self.root.after(500, lambda: self.root.attributes('-topmost', False))
            self.root.bell()
        except tk.TclError:
            pass

    def _open_bill_confirm_window(self, pending):
        self._open_hisoblar_bill(pending)

    def _close_bill_confirm_if_room(self, room_name):
        if self._bill_confirm_room == room_name:
            win = getattr(self, '_bill_confirm_win', None)
            if win is not None and win.winfo_exists():
                win.destroy()
            self._bill_confirm_win = None
            self._bill_confirm_room = None
        self.pending_bills = [row for row in self.pending_bills if row.get('room') != room_name]
        order = self.open_orders.get(room_name)
        if order:
            order['bill_requested'] = False
        self._refresh_hisoblar()

    def _show_next_pending_bill(self):
        self._refresh_hisoblar()

    def _after_ethernet_sale(self):
        pass

    def _update_ethernet_status_label(self):
        pass

    def _get_sync_payload_for_server(self):
        return {
            'inventory': self.inventory,
            'products': self.products,
            'sales_history': self.sales_history,
            'customers': self.customers,
            'suppliers': self.suppliers,
            'expenses': self.expenses,
            'payments': self.payments,
            'credits': self.credits,
            'arrived_fish': self.arrived_fish,
            'next_sale_id': self.next_sale_id,
            'waiters': {
                name: data for name, data in self.cashiers.items()
                if data.get('role') in ('ofitsiant', 'kassir')
            },
            'rooms': self.rooms,
            'open_orders': self.open_orders,
            'restaurant_name': self._receipt_name(),
            'service_fee_pct': getattr(self, 'service_fee_pct', 0.0),
            'product_images': self._product_images_payload(),
        }

    def get_full_data_as_json(self):
        payload = self._get_sync_payload_for_server()
        # Ulangan ofitsiantlar ro'yxatini qo'shamiz
        if self.ethernet_server and hasattr(self.ethernet_server, 'connected_clients'):
            payload['connected_clients'] = list(self.ethernet_server.connected_clients.values())
        else:
            payload['connected_clients'] = []
        return json.dumps({'action': 'full_sync', 'data': payload}, default=self.json_serializer)

    def json_serializer(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        raise TypeError(f"Type {type(obj)} not serializable")

    def load_data_from_dict(self, data):
        if not isinstance(data, dict):
            return
        for key in (
            'inventory', 'products', 'sales_history', 'customers', 'suppliers',
            'expenses', 'payments', 'credits', 'arrived_fish', 'rooms',
            'open_orders', 'kitchen_tickets'
        ):
            if key in data:
                setattr(self, key, data[key])
        if 'next_sale_id' in data:
            self.next_sale_id = data['next_sale_id']
        if 'cashiers' in data and isinstance(data['cashiers'], dict):
            self.cashiers.update(data['cashiers'])
        if data.get('restaurant_name'):
            self._apply_restaurant_name(str(data['restaurant_name']))
        self.normalize_data()
        self.save_data_locally()
        self.update_all_displays()

    def update_all_displays(self):
        self.update_inventory_display()
        self.update_products_tree()
        self.update_customers_tree()
        self.update_reports()
        self.update_dashboard_kpis()
        self.update_receipts_display()
        self.update_low_stock_report_display()
        self.update_movements_display()
        self.update_arrived_fish_display()
        if hasattr(self, 'pos_cells_container'):
            self._sync_pos_rooms()
        self._refresh_hisoblar()

    def create_arrived_fish_page(self):
        page, scroll_inner = self._page_shell('arrived_fish')

        def make_entry(parent, var, width=12):
            return tk.Entry(
                parent, textvariable=var, font=ui_font(10), width=width,
                bg=self.colors['input_bg'], fg=self.colors['text_primary'],
                insertbackground=self.colors['text_primary'], bd=0,
                highlightthickness=1, highlightbackground=self.colors['border'],
                highlightcolor=self.colors['accent_blue']
            )

        def make_label(parent, text, fg=None):
            return tk.Label(
                parent, text=text, font=ui_font(9, 'bold'),
                bg=self.colors['bg_secondary'], fg=fg or self.colors['text_primary']
            )

        # ─── SECTION 1: OTXOD (CHIQINDI) QILISH ──────────────────────────────
        s1_head = tk.Frame(scroll_inner, bg=self.colors['bg_primary'])
        s1_head.pack(fill='x', padx=10, pady=(10, 4))
        tk.Label(
            s1_head, text="🗑 OTXOD (CHIQINDI) QILISH", font=ui_font(13, 'bold'),
            bg=self.colors['bg_primary'], fg='#e74c3c'
        ).pack(side='left')

        card_waste = tk.Frame(scroll_inner, bg=self.colors['bg_secondary'], highlightbackground=self.colors['border'], highlightthickness=1)
        card_waste.pack(fill='x', padx=10, pady=(0, 10))

        cw_inner = tk.Frame(card_waste, bg=self.colors['bg_secondary'])
        cw_inner.pack(fill='x', padx=12, pady=10)

        make_label(cw_inner, "Tanlangan baliq:").pack(side='left', padx=(0, 4))
        self.af_selected_fish_label_waste = tk.Label(
            cw_inner, text="-- Yo'q --", font=ui_font(10, 'bold'),
            bg=self.colors['bg_secondary'], fg=self.colors['text_primary']
        )
        self.af_selected_fish_label_waste.pack(side='left', padx=(0, 20))

        make_label(cw_inner, "Otxod miqdori (kg):").pack(side='left', padx=(0, 4))
        self.af_waste_qty_var = tk.StringVar(value='0.0')
        make_entry(cw_inner, self.af_waste_qty_var, 10).pack(side='left', padx=(0, 20), ipady=3)

        tk.Button(
            cw_inner, text="🗑 Otxodga Chiqarish", command=self.action_process_fish_waste,
            bg='#e74c3c', fg='#ffffff', font=ui_font(10, 'bold'), bd=0, padx=14, pady=6, cursor='hand2'
        ).pack(side='left')

        # ─── SECTION 2: YETIB KELGAN BALIQ (QABUL QILISH) ──────────────────────
        s2_head = tk.Frame(scroll_inner, bg=self.colors['bg_primary'])
        s2_head.pack(fill='x', padx=10, pady=(0, 4))
        tk.Label(
            s2_head, text="📦 YETIB KELGAN BALIQ (QABUL QILISH)", font=ui_font(13, 'bold'),
            bg=self.colors['bg_primary'], fg=self.colors['text_primary']
        ).pack(side='left')

        card_arrival = tk.Frame(scroll_inner, bg=self.colors['bg_secondary'], highlightbackground=self.colors['border'], highlightthickness=1)
        card_arrival.pack(fill='x', padx=10, pady=(0, 10))

        ca_inner = tk.Frame(card_arrival, bg=self.colors['bg_secondary'])
        ca_inner.pack(fill='x', padx=12, pady=10)

        self.af_sku_var = tk.StringVar()
        self.af_name_var = tk.StringVar()
        self.af_qty_var = tk.StringVar(value='0.0')
        self.af_min_var = tk.StringVar(value='10.0')
        self.af_cost_var = tk.StringVar(value='0.0')
        self.af_price_var = tk.StringVar(value='0.0')

        # Row 0
        r0 = tk.Frame(ca_inner, bg=self.colors['bg_secondary'])
        r0.pack(fill='x', pady=3)

        make_label(r0, "Kod (SKU):").pack(side='left', padx=(0, 4))
        af_sku_entry = make_entry(r0, self.af_sku_var, 12)
        af_sku_entry.pack(side='left', padx=(0, 15), ipady=3)
        af_sku_entry.bind('<FocusOut>', lambda _e: self._fill_form_from_sku('fish'))
        af_sku_entry.bind('<Return>', lambda _e: self._fill_form_from_sku('fish'))
        af_sku_entry.bind('<KeyRelease>', lambda _e: self._schedule_sku_fill('fish'))

        make_label(r0, "Baliq Nomi:").pack(side='left', padx=(0, 4))
        make_entry(r0, self.af_name_var, 16).pack(side='left', padx=(0, 15), ipady=3)

        make_label(r0, "Kelgan Miqdor (kg):").pack(side='left', padx=(0, 4))
        make_entry(r0, self.af_qty_var, 8).pack(side='left', padx=(0, 15), ipady=3)

        make_label(r0, "Ogohlantirish min. (kg):").pack(side='left', padx=(0, 4))
        make_entry(r0, self.af_min_var, 8).pack(side='left', ipady=3)

        # Row 1
        r1 = tk.Frame(ca_inner, bg=self.colors['bg_secondary'])
        r1.pack(fill='x', pady=3)

        make_label(r1, "Tannarx (so'm):").pack(side='left', padx=(0, 4))
        make_entry(r1, self.af_cost_var, 12).pack(side='left', padx=(0, 15), ipady=3)

        make_label(r1, "Sotish Narxi (so'm):").pack(side='left', padx=(0, 4))
        make_entry(r1, self.af_price_var, 12).pack(side='left', ipady=3)

        # Row 2 (Buttons)
        r2 = tk.Frame(ca_inner, bg=self.colors['bg_secondary'])
        r2.pack(fill='x', pady=(8, 0))

        tk.Button(
            r2, text="+ Qabul qilish", command=self.action_submit_arrived_fish,
            bg='#2ecc71', fg='#ffffff', font=ui_font(10, 'bold'), bd=0, padx=16, pady=7, cursor='hand2'
        ).pack(side='left', padx=(0, 10))

        tk.Button(
            r2, text="🗑 O'chirish", command=self.delete_arrived_fish,
            bg='#e74c3c', fg='#ffffff', font=ui_font(10, 'bold'), bd=0, padx=16, pady=7, cursor='hand2'
        ).pack(side='left')

        # Treeview Data Table
        tree_card = tk.Frame(scroll_inner, bg=self.colors['bg_secondary'], highlightbackground=self.colors['border'], highlightthickness=1)
        tree_card.pack(fill='x', padx=10, pady=(0, 10))

        columns = ('sku', 'name', 'remaining', 'cleaned', 'min', 'cost', 'price')
        tree_host = self._tree_host(tree_card, padx=8, pady=8)
        self.arrived_fish_tree = ttk.Treeview(tree_host, columns=columns, show='headings', height=7)
        headings = {
            'sku': 'Kod (SKU)', 'name': 'Baliq Nomi', 'remaining': 'Qolgan Miqdor (kg)',
            'cleaned': 'Tozalangan (kg)', 'min': 'Min. Miqdor (kg)', 'cost': 'Tannarx', 'price': 'Sotish Narxi'
        }
        for column in columns:
            self.arrived_fish_tree.heading(column, text=headings[column])
            self.arrived_fish_tree.column(column, width=110 if column != 'name' else 180)

        self._attach_tree_scroll(self.arrived_fish_tree)
        self.arrived_fish_tree.bind('<<TreeviewSelect>>', self.on_af_tree_select)

        # ─── SECTION 3: TOZALANIB OMBORGA KO'CHIRISH ──────────────────────────
        s3_head = tk.Frame(scroll_inner, bg=self.colors['bg_primary'])
        s3_head.pack(fill='x', padx=10, pady=(0, 4))
        tk.Label(
            s3_head, text="🔪 TOZALANIB OMBORGA KO'CHIRISH", font=ui_font(13, 'bold'),
            bg=self.colors['bg_primary'], fg='#38bdf8'
        ).pack(side='left')

        card_clean = tk.Frame(scroll_inner, bg=self.colors['bg_secondary'], highlightbackground=self.colors['border'], highlightthickness=1)
        card_clean.pack(fill='x', padx=10, pady=(0, 16))

        cc_inner = tk.Frame(card_clean, bg=self.colors['bg_secondary'])
        cc_inner.pack(fill='x', padx=12, pady=10)

        make_label(cc_inner, "Tanlangan baliq:").pack(side='left', padx=(0, 4))
        self.af_selected_fish_label_clean = tk.Label(
            cc_inner, text="-- Yo'q --", font=ui_font(10, 'bold'),
            bg=self.colors['bg_secondary'], fg=self.colors['text_primary']
        )
        self.af_selected_fish_label_clean.pack(side='left', padx=(0, 20))

        make_label(cc_inner, "Tozalangan miqdor (kg):").pack(side='left', padx=(0, 4))
        self.af_clean_qty_var = tk.StringVar(value='0.0')
        make_entry(cc_inner, self.af_clean_qty_var, 10).pack(side='left', padx=(0, 20), ipady=3)

        tk.Button(
            cc_inner, text="➡ Omborga O'tkazish", command=self.action_transfer_to_inventory,
            bg='#6c5ce7', fg='#ffffff', font=ui_font(10, 'bold'), bd=0, padx=14, pady=6, cursor='hand2'
        ).pack(side='left')

        self.update_arrived_fish_display()
        return page

    def update_arrived_fish_display(self):
        if not hasattr(self, 'arrived_fish_tree'):
            return
        self.arrived_fish_tree.delete(*self.arrived_fish_tree.get_children())
        for index, item in enumerate(self.arrived_fish):
            cleaned = sum(self._number(x.get('quantity')) for x in item.get('cleaned_history', []))
            self.arrived_fish_tree.insert('', 'end', iid=f"fish-{index}", values=(
                item.get('sku', ''),
                item.get('name', ''),
                f"{self._number(item.get('remaining_quantity')):g}",
                f"{cleaned:g}",
                f"{self._number(item.get('min_stock', 10)):g}",
                f"{self._number(item.get('cost_price')):,.0f}",
                f"{self._number(item.get('selling_price')):,.0f}"
            ))

    def on_af_tree_select(self, event=None):
        fish = self._selected_fish()
        if fish:
            rem = self._number(fish.get('remaining_quantity'))
            name_text = f"{fish.get('name', '')} ({rem:g} kg)"
            self.af_selected_fish_label_waste.config(text=name_text)
            self.af_selected_fish_label_clean.config(text=name_text)
            self.af_waste_qty_var.set(f"{rem:g}")
            self.af_clean_qty_var.set(f"{rem:g}")
        else:
            self.af_selected_fish_label_waste.config(text="-- Yo'q --")
            self.af_selected_fish_label_clean.config(text="-- Yo'q --")
            self.af_waste_qty_var.set("0.0")
            self.af_clean_qty_var.set("0.0")

    def _selected_fish(self):
        selected = self.arrived_fish_tree.selection() if hasattr(self, 'arrived_fish_tree') else ()
        if not selected:
            return None
        index = int(str(selected[0]).split('-')[-1])
        return self.arrived_fish[index] if 0 <= index < len(self.arrived_fish) else None

    def action_submit_arrived_fish(self):
        sku = self.af_sku_var.get().strip()
        name = self.af_name_var.get().strip()
        if not sku or not name:
            messagebox.showerror("Baliq kirimi", "Kod (SKU) va baliq nomini kiriting.")
            return
        try:
            quantity = float(self.af_qty_var.get().replace(',', '.') or 0)
            min_qty = float(self.af_min_var.get().replace(',', '.') or 10)
            cost = float(self.af_cost_var.get().replace(',', '.') or 0)
            selling_price = float(self.af_price_var.get().replace(',', '.') or 0)
        except ValueError:
            messagebox.showerror("Baliq kirimi", "Miqdor va narxlarni to'g'ri kiriting.")
            return
        if quantity <= 0:
            messagebox.showerror("Baliq kirimi", "Miqdor 0 dan katta bo'lsin.")
            return

        self.arrived_fish.append({
            'batch_id': str(uuid.uuid4()), 'sku': sku,
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'name': name, 'quantity': quantity, 'unit': 'kg',
            'remaining_quantity': quantity, 'min_stock': min_qty,
            'cost_price': cost, 'selling_price': selling_price,
            'supplier': '', 'cleaned_history': [], 'waste_history': []
        })
        self.save_data()
        self.update_arrived_fish_display()
        self.af_sku_var.set('')
        self.af_name_var.set('')
        self.af_qty_var.set('0.0')
        self.af_min_var.set('10.0')
        self.af_cost_var.set('0.0')
        self.af_price_var.set('0.0')
        messagebox.showinfo("Baliq kirimi", f"{name} ({quantity:g} kg) qabul qilindi.")

    def action_process_fish_waste(self):
        fish = self._selected_fish()
        if not fish:
            messagebox.showwarning("Tanlang", "Avval baliq partiyasini tanlang.")
            return
        try:
            quantity = float(self.af_waste_qty_var.get().replace(',', '.') or 0)
        except ValueError:
            messagebox.showerror("Axlat", "Miqdorni to'g'ri kiriting.")
            return
        try:
            self.process_fish_batch(fish['batch_id'], fish.get('sku'), quantity, 'waste')
        except ValueError as exc:
            messagebox.showerror("Xato", str(exc))
            return
        self.save_data()
        self.update_arrived_fish_display()
        self.update_movements_display()
        self.update_reports()
        self.on_af_tree_select()
        messagebox.showinfo("Axlat", f"{quantity:g} kg otxodga chiqarildi va Xarajatlarga yozildi.")

    def action_transfer_to_inventory(self):
        fish = self._selected_fish()
        if not fish:
            messagebox.showwarning("Tanlang", "Avval baliq kirimini tanlang.")
            return
        try:
            quantity = float(self.af_clean_qty_var.get().replace(',', '.') or 0)
        except ValueError:
            messagebox.showerror("Tozalash", "Miqdorni to'g'ri kiriting.")
            return
        try:
            self.process_fish_batch(fish['batch_id'], fish.get('sku'), quantity, 'cleaned')
        except ValueError as exc:
            messagebox.showerror("Xato", str(exc))
            return
        self.save_data()
        self.update_arrived_fish_display()
        self.update_inventory_display()
        self.refresh_pos_product_lists()
        self.on_af_tree_select()
        messagebox.showinfo("Ombor", f"{quantity:g} kg omborga o'tkazildi.")

    def add_arrived_fish(self):
        self.action_submit_arrived_fish()

    def process_fish_waste(self):
        self.action_process_fish_waste()

    def transfer_af_to_inventory(self):
        self.action_transfer_to_inventory()

    def delete_arrived_fish(self):
        selected = self.arrived_fish_tree.selection() if hasattr(self, 'arrived_fish_tree') else ()
        if not selected:
            messagebox.showwarning("Tanlang", "Avval baliq kirimini tanlang.")
            return
        index = int(str(selected[0]).split('-')[-1])
        fish = self.arrived_fish[index]
        processed = bool(fish.get('cleaned_history') or fish.get('waste_history'))
        prompt = ("Bu partiyada qayta ishlash tarixi bor. Baribir o'chirilsinmi?"
                  if processed else "Tanlangan kirim o'chirilsinmi?")
        if messagebox.askyesno("Tasdiqlash", prompt):
            self.arrived_fish.pop(index)
            self.save_data()
            self.update_arrived_fish_display()
            self.on_af_tree_select()

    def _selected_fish(self):
        selected = self.arrived_fish_tree.selection() if hasattr(self, 'arrived_fish_tree') else ()
        if not selected:
            return None
        index = int(str(selected[0]).split('-')[-1])
        return self.arrived_fish[index] if 0 <= index < len(self.arrived_fish) else None

    def process_fish_batch(self, batch_id, sku, quantity, kind):
        fish = next((x for x in self.arrived_fish if str(x.get('batch_id')) == str(batch_id)), None)
        if not fish:
            raise ValueError("Baliq partiyasi topilmadi")
        if str(sku).strip() != str(fish.get('sku', '')).strip():
            raise ValueError("SKU partiya SKUiga mos emas")
        quantity = self._number(quantity)
        remaining = self._number(fish.get('remaining_quantity'))
        if quantity <= 0:
            raise ValueError("Miqdor musbat bo'lishi kerak")
        if quantity > remaining + 1e-9:
            raise ValueError("Miqdor partiya qoldig'idan ortiq")
        if kind not in ('cleaned', 'waste'):
            raise ValueError("Noma'lum qayta ishlash turi")
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        fish['remaining_quantity'] = max(0, remaining - quantity)
        if kind == 'cleaned':
            existing = self.inventory.get(str(sku), {})
            existing.update({
                'sku': str(sku),
                'name': fish.get('name', 'Baliq'),
                'quantity': self._number(existing.get('quantity')) + quantity,
                'unit': 'kg',
                'cost_price': self._number(fish.get('cost_price')),
                'selling_price': self._number(fish.get('selling_price')),
                'supplier': fish.get('supplier', existing.get('supplier', '')),
                'category': existing.get('category', 'Baliq'),
                'min_stock': self._number(existing.get('min_stock', 5), 5),
                'expiry_date': existing.get('expiry_date', '')
            })
            self.inventory[str(sku)] = existing
            fish.setdefault('cleaned_history', []).append({
                'date': timestamp, 'sku': str(sku), 'quantity': quantity
            })
        elif kind == 'waste':
            cost_loss = quantity * self._number(fish.get('cost_price'))
            fish.setdefault('waste_history', []).append({
                'date': timestamp, 'sku': str(sku), 'quantity': quantity,
                'cost_loss': cost_loss
            })
            self.expenses.append({
                'date': timestamp,
                'name': f"Chiqindi (otxod) baliq: {fish.get('name', 'Baliq')} ({quantity:g} kg)",
                'amount': cost_loss,
                'note': f"Baliq otxod xarajati (SKU: {sku})",
                'phone': ''
            })
        return fish

    def process_fish_waste(self):
        fish = self._selected_fish()
        if not fish:
            messagebox.showwarning("Tanlang", "Avval baliq partiyasini tanlang.")
            return
        remaining = self._number(fish.get('remaining_quantity'))
        if remaining <= 0:
            messagebox.showwarning("Qoldiq", "Bu partiyada qoldiq yo'q.")
            return
        win, body = self._themed_dialog("Axlat / chiqit", width=400, height=280)
        tk.Label(
            body, text=fish.get('name', ''), font=ui_font(13, 'bold'),
            bg=self.colors['bg_secondary'], fg=self.colors['text_primary']
        ).pack(anchor='w')
        tk.Label(
            body, text=f"Qoldiq: {remaining:g} kg", font=ui_font(10),
            bg=self.colors['bg_secondary'], fg=self.colors['text_secondary']
        ).pack(anchor='w', pady=(4, 8))
        qty_var = tk.StringVar(value=f"{remaining:g}")
        self._dialog_labeled_entry(body, "Axlat miqdori (kg)", qty_var)

        def save():
            try:
                quantity = float(qty_var.get().replace(',', '.'))
            except ValueError:
                messagebox.showerror("Axlat", "Miqdorni to'g'ri kiriting.", parent=win)
                return
            try:
                self.process_fish_batch(fish['batch_id'], fish.get('sku'), quantity, 'waste')
            except ValueError as exc:
                messagebox.showerror("Xato", str(exc), parent=win)
                return
            self.save_data()
            self.update_arrived_fish_display()
            self.update_reports()
            win.destroy()

        tk.Button(
            body, text="Hisobdan chiqarish", command=save, font=ui_font(11, 'bold'),
            bg=self.colors['warning'], fg=self.colors['on_accent'], bd=0, cursor='hand2', pady=9
        ).pack(fill='x', pady=(16, 0))

    def transfer_af_to_inventory(self):
        item = self._selected_fish()
        if not item:
            messagebox.showwarning("Tanlang", "Avval baliq kirimini tanlang.")
            return
        remaining = self._number(item.get('remaining_quantity'))
        if remaining <= 0:
            messagebox.showwarning("Qoldiq", "Bu partiyada tozalash uchun qoldiq yo'q.")
            return
        cost = self._number(item.get('cost_price'))
        price = self._number(item.get('selling_price'))
        win, body = self._themed_dialog("Tozalangan baliq", width=440, height=460)
        tk.Label(
            body, text=item.get('name', ''), font=ui_font(14, 'bold'),
            bg=self.colors['bg_secondary'], fg=self.colors['text_primary']
        ).pack(anchor='w')
        tk.Label(
            body, text="Tozalangan qism avtomatik omborga kg da o'tadi.",
            font=ui_font(10), bg=self.colors['bg_secondary'], fg=self.colors['text_secondary']
        ).pack(anchor='w', pady=(4, 10))
        sku_var = tk.StringVar(value=item.get('sku', ''))
        unit_var = tk.StringVar(value='kg')
        cost_var = tk.StringVar(value=f"{cost:g}")
        price_var = tk.StringVar(value=f"{price:g}")
        qty_var = tk.StringVar(value=f"{remaining:g}")
        self._dialog_labeled_entry(body, "Kod", sku_var, readonly=True)
        self._dialog_labeled_entry(body, "O'lchov birligi", unit_var, readonly=True)
        self._dialog_labeled_entry(body, "Tannarx (1 kg)", cost_var, readonly=True)
        self._dialog_labeled_entry(body, "Sotuv narxi (1 kg)", price_var, readonly=True)
        self._dialog_labeled_entry(body, f"Tozalangan miqdor (qoldiq {remaining:g} kg)", qty_var)

        def save():
            try:
                quantity = float(qty_var.get().replace(',', '.'))
            except ValueError:
                messagebox.showerror("Tozalash", "Miqdorni to'g'ri kiriting.", parent=win)
                return
            try:
                self.process_fish_batch(item['batch_id'], item.get('sku'), quantity, 'cleaned')
            except ValueError as exc:
                messagebox.showerror("Xato", str(exc), parent=win)
                return
            self.save_data()
            self.update_arrived_fish_display()
            self.update_inventory_display()
            self.refresh_pos_product_lists()
            win.destroy()
            messagebox.showinfo(
                "Ombor",
                f"{quantity:g} kg omborga o'tkazildi.\n"
                f"Tannarx: {cost:,.0f} so'm/kg\n"
                f"Sotuv: {price:,.0f} so'm/kg"
            )

        tk.Button(
            body, text="Omborga o'tkazish", command=save, font=ui_font(12, 'bold'),
            bg=self.colors['success'], fg=self.colors['on_accent'], bd=0, cursor='hand2', pady=10
        ).pack(fill='x', pady=(16, 0))

    def create_cashiers_report_page(self):
        page, inner = self._page_shell('cashiers_report')
        lbl = tk.Label(inner, text="📊 Kassirlar Hisoboti", font=('Arial', 18, 'bold'), bg=self.colors['bg_primary'], fg=self.colors['text_primary'])
        lbl.pack(pady=10)
        return page

    def update_cashiers_report_display(self):
        pass


if __name__ == '__main__':
    root = tk.Tk()
    app = AccessoryShopManagementSystem(root)
    root.mainloop()
