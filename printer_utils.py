# -*- coding: utf-8 -*-
"""Windows printerlarini topish va ESC/POS chek chiqarish."""

import os
import subprocess

try:
    import win32print
except ImportError:
    win32print = None


ESC_INIT = '\x1b\x40'
ESC_CENTER = '\x1b\x61\x01'
ESC_LEFT = '\x1b\x61\x00'
ESC_BOLD_ON = '\x1b\x45\x01'
ESC_BOLD_OFF = '\x1b\x45\x00'
ESC_SIZE_NORMAL = '\x1d\x21\x00\x1b\x21\x00'
ESC_SIZE_DOUBLE_H = '\x1d\x21\x01\x1b\x21\x10'
ESC_SIZE_DOUBLE = '\x1d\x21\x11\x1b\x21\x38'
ESC_CUT = '\x1dV\x00'
ESC_DRAWER = '\x1b\x70\x00\x19\xfa\x1b\x70\x01\x19\xfa'
# Pichoq chop kallagidan ~10–15 mm orqada. ESC d n — n qator qog'oz suradi.
ESC_FEED_BEFORE_CUT = '\x1b\x64\x08'


def _add_unique(names, seen, name):
    name = str(name or '').strip()
    if name and name not in seen:
        seen.add(name)
        names.append(name)


def _enum_printers(flag, level):
    if not win32print:
        return []
    try:
        return list(win32print.EnumPrinters(flag, None, level))
    except Exception:
        try:
            return list(win32print.EnumPrinters(flag))
        except Exception:
            return []


def _names_from_enum_row(row, level):
    if isinstance(row, dict):
        return [row.get('pPrinterName') or row.get('Name') or '']
    if not row:
        return []
    if level == 2 and len(row) > 1:
        return [row[1]]
    if len(row) > 2:
        return [row[2]]
    return [row[-1]] if row else []


def _list_printers_win32():
    names = []
    seen = set()
    if not win32print:
        return names

    flags = []
    for attr, default in (
        ('PRINTER_ENUM_LOCAL', 2),
        ('PRINTER_ENUM_CONNECTIONS', 4),
        ('PRINTER_ENUM_NETWORK', 64),
        ('PRINTER_ENUM_SHARED', 32),
    ):
        flags.append(getattr(win32print, attr, default))

    for flag in flags:
        for level in (1, 2):
            for row in _enum_printers(flag, level):
                for name in _names_from_enum_row(row, level):
                    _add_unique(names, seen, name)

    combined = getattr(win32print, 'PRINTER_ENUM_LOCAL', 2) | getattr(
        win32print, 'PRINTER_ENUM_CONNECTIONS', 4
    )
    for row in _enum_printers(combined, 1):
        for name in _names_from_enum_row(row, 1):
            _add_unique(names, seen, name)

    try:
        _add_unique(names, seen, win32print.GetDefaultPrinter())
    except Exception:
        pass
    return names


def _list_printers_os():
    names = []
    seen = set()
    creation = getattr(subprocess, 'CREATE_NO_WINDOW', 0) if os.name == 'nt' else 0
    commands = (
        [
            'powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command',
            'Get-CimInstance Win32_Printer | ForEach-Object { $_.Name }'
        ],
        ['wmic', 'printer', 'get', 'Name'],
    )
    for cmd in commands:
        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=8,
                encoding='utf-8', errors='replace', creationflags=creation
            )
        except Exception:
            continue
        if result.returncode not in (0, None) and not result.stdout:
            continue
        for line in (result.stdout or '').splitlines():
            line = line.strip()
            if not line or line.lower() in ('name', 'name--', 'name -'):
                continue
            _add_unique(names, seen, line)
        if names:
            break
    return names


def list_windows_printers():
    """Barcha mahalliy, ulangan va tarmoq printerlarini qaytaradi."""
    if os.name != 'nt':
        return []
    names = _list_printers_win32()
    if not names:
        names = _list_printers_os()
    return names


def default_printer_name():
    if win32print and os.name == 'nt':
        try:
            return (win32print.GetDefaultPrinter() or '').strip()
        except Exception:
            return ''
    return ''


def _escpos_style(style):
    """ReceiptLine.style -> ESC/POS align + size + bold."""
    from receipts import STYLE_AMOUNT, STYLE_BODY, STYLE_ITEM, STYLE_LABEL, STYLE_NOTE, STYLE_SUB_LABEL, STYLE_SEP, STYLE_TITLE

    if style == STYLE_TITLE:
        return ESC_CENTER + ESC_BOLD_ON + ESC_SIZE_DOUBLE
    if style in (STYLE_LABEL, STYLE_SUB_LABEL):
        return ESC_CENTER + ESC_BOLD_OFF + ESC_SIZE_NORMAL
    if style == STYLE_NOTE:
        return ESC_LEFT + ESC_BOLD_OFF + ESC_SIZE_NORMAL
    if style == STYLE_AMOUNT:
        return ESC_CENTER + ESC_BOLD_ON + ESC_SIZE_DOUBLE_H
    if style == STYLE_ITEM:
        return ESC_LEFT + ESC_BOLD_ON + ESC_SIZE_DOUBLE_H
    if style == STYLE_SEP:
        return ESC_CENTER + ESC_BOLD_OFF + ESC_SIZE_NORMAL
    if style == STYLE_BODY:
        return ESC_LEFT + ESC_BOLD_OFF + ESC_SIZE_NORMAL
    return ESC_LEFT + ESC_BOLD_OFF + ESC_SIZE_NORMAL


def wrap_escpos_receipt(content, open_drawer=False):
    """Chekni uslublar bo'yicha (sarlavha, label, body) ESC/POS ga o'raydi."""
    from receipts import as_receipt_doc

    doc = as_receipt_doc(content)
    parts = [ESC_INIT]
    current = None
    for line in doc.lines:
        style = line.style
        if style != current:
            parts.append(_escpos_style(style))
            current = style
        parts.append(str(line.text) + '\n')
    parts.append(ESC_SIZE_NORMAL)
    parts.append(ESC_BOLD_OFF)
    parts.append(ESC_LEFT)
    if open_drawer:
        parts.append(ESC_DRAWER)
    # Oxirgi qator kesim chizig'ida qolmasin — pastida bo'sh joy
    parts.extend(['\n', ESC_FEED_BEFORE_CUT, ESC_CUT])
    return ''.join(parts)


def print_raw_text(content, printer_name=None, doc_name='REM Fish chek', open_drawer=False):
    """Windows printerga RAW ESC/POS chek yuboradi. Muvaffaqiyatda True."""
    payload = wrap_escpos_receipt(content, open_drawer=open_drawer)
    if not (win32print and os.name == 'nt'):
        print(payload)
        return False
    printer = (printer_name or '').strip() or default_printer_name()
    if not printer:
        raise RuntimeError("Printer topilmadi. Windowsda printer o'rnating yoki ro'yxatdan tanlang.")
    handle = win32print.OpenPrinter(printer)
    try:
        win32print.StartDocPrinter(handle, 1, (doc_name, None, 'RAW'))
        win32print.StartPagePrinter(handle)
        win32print.WritePrinter(handle, payload.encode('cp1251', errors='replace'))
        win32print.EndPagePrinter(handle)
        win32print.EndDocPrinter(handle)
    finally:
        win32print.ClosePrinter(handle)
    return True
