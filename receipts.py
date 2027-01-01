# -*- coding: utf-8 -*-
"""Mijoz va oshpaz cheklari: maket, identifikator va matn tuzilishi."""

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, List, Optional, Sequence, Tuple, Union
import re


WIDTH = 32

STYLE_TITLE = 'title'
STYLE_LABEL = 'label'
STYLE_SUB_LABEL = 'sub_label'
STYLE_NOTE = 'note'
STYLE_AMOUNT = 'amount'
STYLE_ITEM = 'item'
STYLE_BODY = 'body'
STYLE_SEP = 'sep'

TAKEAWAY_NAME = 'Olib ketish'
PHONE_NAME = 'Telefon'
COUNTER_SLOT_COUNT = 5
PHONE_MARKERS = ('telefon', 'phone')
TAKEAWAY_MARKERS = (
    'olib ketish', 'olibketish', 'olib-ketish', 'takeaway', 'take away', 'take-away',
) + PHONE_MARKERS
PAY_TYPE_LABELS = {
    'plastik': 'Karta',
    'card': 'Karta',
    'karta': 'Karta',
    'naqd': 'Naqd',
    'cash': 'Naqd',
    'nasiya': 'Nasiya',
    'aralash': 'Aralash',
}


@dataclass(frozen=True)
class ReceiptLine:
    text: str
    style: str = STYLE_BODY


@dataclass(frozen=True)
class ReceiptDoc:
    lines: Tuple[ReceiptLine, ...]

    def to_text(self) -> str:
        return '\n'.join(line.text for line in self.lines)


ReceiptContent = Union[ReceiptDoc, Sequence[ReceiptLine], str, None]


def as_receipt_doc(content: ReceiptContent) -> ReceiptDoc:
    if isinstance(content, ReceiptDoc):
        return content
    if isinstance(content, (list, tuple)) and content and isinstance(content[0], ReceiptLine):
        return ReceiptDoc(tuple(content))
    text = str(content or '').replace('\r\n', '\n').replace('\r', '\n')
    raw_lines = text.split('\n')
    styled = []
    for index, raw in enumerate(raw_lines):
        style = STYLE_TITLE if index == 0 else STYLE_BODY
        styled.append(ReceiptLine(raw, style))
    return ReceiptDoc(tuple(styled))


def format_som(amount) -> str:
    try:
        value = int(round(float(amount or 0)))
    except (TypeError, ValueError):
        value = 0
    grouped = f'{value:,}'.replace(',', ' ')
    return f"{grouped} so'm"


def format_qty(qty) -> str:
    try:
        number = float(qty or 0)
    except (TypeError, ValueError):
        return '0'
    if abs(number - round(number)) < 1e-9:
        return str(int(round(number)))
    return f'{number:g}'


def is_takeaway(room) -> bool:
    name = str(room or '').strip().lower()
    if not name or name in {'-', 'n/a', 'yoq', "yo'q"}:
        return True
    collapsed = re.sub(r'\s+', ' ', name)
    return any(marker in collapsed for marker in TAKEAWAY_MARKERS)


def is_phone_order(room) -> bool:
    """Telefon orqali olib ketish bo'limimi?"""
    name = str(room or '').strip().lower()
    if not name:
        return False
    collapsed = re.sub(r'\s+', ' ', name)
    return any(marker in collapsed for marker in PHONE_MARKERS)


def takeaway_slot_name(index: int) -> str:
    return f'{TAKEAWAY_NAME} {int(index)}'


def phone_slot_name(index: int) -> str:
    return f'{PHONE_NAME} {int(index)}'


def is_dine_in_room(room) -> bool:
    return not is_takeaway(room) and not is_phone_order(room)


def counter_slot_number(room) -> Optional[int]:
    text = str(room or '').strip()
    match = re.search(r'(\d+)\s*$', text)
    if not match:
        return None
    try:
        return int(match.group(1))
    except (TypeError, ValueError):
        return None


def ensure_takeaway_room(rooms) -> List[str]:
    """Olib ketish 1-5, Telefon 1-5 va xonalarni tartibda saqlaydi."""
    names = [str(item).strip() for item in (rooms or []) if str(item).strip()]
    takeaways = [name for name in names if is_takeaway(name) and not is_phone_order(name)]
    phones = [name for name in names if is_phone_order(name)]
    others = [name for name in names if is_dine_in_room(name)]

    desired_takeaway = [takeaway_slot_name(i) for i in range(1, COUNTER_SLOT_COUNT + 1)]
    desired_phone = [phone_slot_name(i) for i in range(1, COUNTER_SLOT_COUNT + 1)]
    reserved = set(desired_takeaway + desired_phone + [TAKEAWAY_NAME, PHONE_NAME])
    extra_takeaway = [name for name in takeaways if name not in reserved]
    extra_phone = [name for name in phones if name not in reserved]
    return desired_takeaway + extra_takeaway + desired_phone + extra_phone + others


def legacy_counter_renames(old_rooms) -> dict:
    """Eski 'Olib ketish'/'Telefon' nomlarini 1-raqamli katakka o'tkazadi."""
    mapping = {}
    old = [str(item).strip() for item in (old_rooms or []) if str(item).strip()]
    if TAKEAWAY_NAME in old:
        mapping[TAKEAWAY_NAME] = takeaway_slot_name(1)
    if PHONE_NAME in old:
        mapping[PHONE_NAME] = phone_slot_name(1)
    return mapping


def room_display_name(room) -> str:
    text = str(room or '').strip()
    if not text:
        return '-'
    if re.fullmatch(r'\d+', text):
        return f'Xona {text}'
    return text


def identity_for(room, order_no=None) -> Tuple[str, str]:
    """Olib ketish: Buyurtma raqami. Xona: 'Xona 4' (buyurtma raqami yo'q)."""
    if is_takeaway(room):
        value = str(order_no).strip() if order_no not in (None, '') else '-'
        return 'Buyurtma raqami', value or '-'
    return '', room_display_name(room)


def format_receipt_time(value=None) -> str:
    if not value:
        return datetime.now().strftime('%d.%m.%Y %H:%M')
    text = str(value).strip()
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%d.%m.%Y %H:%M:%S', '%d.%m.%Y %H:%M'):
        try:
            return datetime.strptime(text[:19], fmt).strftime('%d.%m.%Y %H:%M')
        except ValueError:
            continue
    return text


def payment_type_label(value) -> str:
    raw = str(value or 'Naqd').strip()
    return PAY_TYPE_LABELS.get(raw.lower(), raw or 'Naqd')


def _wrap(text, width: int) -> List[str]:
    text = str(text or '').strip()
    if not text:
        return ['']
    if len(text) <= width:
        return [text]
    words = text.split()
    lines: List[str] = []
    current = ''
    for word in words:
        trial = f'{current} {word}'.strip()
        if len(trial) <= width:
            current = trial
            continue
        if current:
            lines.append(current)
        if len(word) > width:
            while len(word) > width:
                lines.append(word[:width])
                word = word[width:]
            current = word
        else:
            current = word
    if current:
        lines.append(current)
    return lines or ['']


def _money_row(left: str, right: str, width: int = WIDTH) -> str:
    left = str(left or '')
    right = str(right or '')
    gap = width - len(left) - len(right)
    if gap < 1:
        return f'{left}\n{right.rjust(width)}' if len(right) <= width else f'{left}\n{right}'
    return left + (' ' * gap) + right


def _qty_unit(item: dict) -> str:
    qty = format_qty(item.get('qty', 0))
    unit = str(item.get('unit') or '').strip()
    if unit and unit.lower() not in {'dona', 'pcs', 'pc'}:
        return f'{qty} {unit}'
    return qty


def _item_name(item: dict) -> str:
    return str(item.get('name') or item.get('title') or 'Mahsulot').strip() or 'Mahsulot'


def _item_prep(item: dict) -> str:
    return str(item.get('prep_type') or '').strip()


def _item_amounts(item: dict) -> Tuple[float, float, float]:
    try:
        qty = float(item.get('qty') or 0)
    except (TypeError, ValueError):
        qty = 0.0
    try:
        price = float(item.get('price') or 0)
    except (TypeError, ValueError):
        price = 0.0
    try:
        total = float(item.get('total') or (qty * price))
    except (TypeError, ValueError):
        total = qty * price
    return qty, price, total


def _add(lines: List[ReceiptLine], text: str, style: str, width: Optional[int] = None) -> None:
    limit = WIDTH if width is None else width
    for chunk in str(text).split('\n'):
        for part in _wrap(chunk, limit):
            lines.append(ReceiptLine(part, style))


def _header(
    lines: List[ReceiptLine],
    kitchen_name: str,
    room,
    order_no=None,
    *,
    kitchen_first: bool = True,
    show_time: bool = False,
    time_value=None,
    time_after_kitchen: bool = False,
    identity: Optional[Tuple[str, str]] = None,
    ready_time: Optional[str] = None,
    has_logo: bool = False,
) -> None:
    if has_logo:
        _add(lines, "❖  LOGOTIP  ❖", STYLE_TITLE, width=16)
    name = str(kitchen_name or 'Oshxona').strip() or 'Oshxona'
    label, number = identity if identity else identity_for(room, order_no)
    time_placed = False
    if kitchen_first:
        _add(lines, name, STYLE_TITLE, width=16)
        if show_time and time_after_kitchen:
            _add(lines, format_receipt_time(time_value), STYLE_LABEL)
            time_placed = True
    if label:
        _add(lines, label, STYLE_LABEL)
    _add(lines, number, STYLE_TITLE, width=16)
    if ready_time:
        _add(lines, f"Tayyor bo'lish vaqti: {ready_time}", STYLE_SUB_LABEL)
    if show_time and not time_placed:
        _add(lines, format_receipt_time(time_value), STYLE_LABEL)
    if not kitchen_first:
        _add(lines, name, STYLE_TITLE, width=16)
        if show_time and time_after_kitchen and not time_placed:
            _add(lines, format_receipt_time(time_value), STYLE_LABEL)
    lines.append(ReceiptLine('-' * 24, STYLE_SEP))


def _blank(lines: List[ReceiptLine]) -> None:
    lines.append(ReceiptLine('', STYLE_BODY))


def _customer_items(lines: List[ReceiptLine], items: Iterable[dict]) -> None:
    for index, item in enumerate(items or []):
        if index:
            _blank(lines)
        name = _item_name(item)
        qty_text = _qty_unit(item)
        _qty, price, total = _item_amounts(item)
        _add(lines, name, STYLE_ITEM)
        prep = _item_prep(item)
        if prep:
            _add(lines, prep, STYLE_NOTE)
        _add(lines, _money_row(f'{qty_text} x {format_som(price)}', format_som(total)), STYLE_BODY)


def _kitchen_items(lines: List[ReceiptLine], items: Iterable[dict]) -> None:
    for index, item in enumerate(items or []):
        if index:
            _blank(lines)
        name = _item_name(item)
        qty_text = _qty_unit(item)
        _add(lines, f'{qty_text} x {name}', STYLE_ITEM)
        prep = _item_prep(item)
        if prep:
            _add(lines, prep, STYLE_NOTE)


def _payment_pair(lines: List[ReceiptLine], label: str, value: str, *, strong: bool = False) -> None:
    """To'lov satri: nomi chapda, qiymati o'ngda — taom satrlari kabi."""
    _add(lines, _money_row(label, value), STYLE_ITEM if strong else STYLE_BODY)


def sale_payment_fields(sale: dict) -> Tuple[float, float, float, str]:
    """Umumiy hisob, berilgan pul, qaytim, to'lov turi."""
    def _num(value, default=0.0):
        try:
            return float(value if value is not None else default)
        except (TypeError, ValueError):
            return float(default)

    total = _num(sale.get('final_total', sale.get('total', 0)))
    given = _num(sale.get('given_amount'))
    change = _num(sale.get('change_amount'))
    pay_type = payment_type_label(sale.get('payment_type', 'Naqd'))
    if given <= 0:
        cash = _num(sale.get('cash_amount'))
        if pay_type == 'Naqd' and cash > 0:
            given = max(cash, total)
        else:
            given = total
    if change <= 0:
        change = max(0.0, given - total)
    return total, given, change, pay_type


def build_customer_receipt(
    kitchen_name: str,
    sale: dict,
    *,
    include_payment: bool = True,
    has_logo: bool = False,
) -> ReceiptDoc:
    """Mijoz/to'lov cheki: identifikator, taomlar, ixtiyoriy to'lov bloki."""
    lines: List[ReceiptLine] = []
    room = sale.get('room')
    order_no = sale.get('sale_id', sale.get('order_id'))
    takeaway = is_takeaway(room)
    ready_time = sale.get('ready_time')
    _header(
        lines, kitchen_name, room, order_no,
        kitchen_first=True,
        show_time=True,
        time_value=sale.get('date'),
        time_after_kitchen=takeaway,
        identity=phone_identity(sale),
        ready_time=ready_time,
        has_logo=has_logo,
    )
    _customer_items(lines, sale.get('items') or [])
    
    # Xizmat haqi if present (chekdagi mahsulotlarni eng oxirida)
    service_fee = float(sale.get('service_fee', 0) or 0)
    service_fee_pct = float(sale.get('service_fee_pct', 0) or 0)
    if service_fee > 0:
        pct_str = f" ({service_fee_pct:g}%)" if service_fee_pct > 0 else ""
        _add(lines, _money_row(f"Xizmat haqi{pct_str}", format_som(service_fee)), STYLE_BODY)

    lines.append(ReceiptLine('-' * 24, STYLE_SEP))
    if include_payment:
        total, given, change, pay_type = sale_payment_fields(sale)
        _payment_pair(lines, 'Umumiy hisob', format_som(total), strong=True)
        _payment_pair(lines, 'Mijoz bergan', format_som(given))
        _payment_pair(lines, 'Qaytim', format_som(change))
        _payment_pair(lines, "To'lov turi", pay_type)
    else:
        total = sale.get('final_total', sale.get('total', 0))
        _payment_pair(lines, 'Umumiy hisob', format_som(total), strong=True)
    return ReceiptDoc(tuple(lines))


def build_takeaway_customer_ticket(kitchen_name: str, order: dict, *, has_logo: bool = False) -> ReceiptDoc:
    """Olib ketish mijoz cheki: oshxona nomi, vaqt, buyurtma raqami, mahsulot va narx."""
    lines: List[ReceiptLine] = []
    order_no = order.get('sale_id', order.get('order_id'))
    items = list(order.get('items') or [])
    ready_time = order.get('ready_time')
    _header(
        lines, kitchen_name, TAKEAWAY_NAME, order_no,
        kitchen_first=True,
        show_time=True,
        time_value=order.get('date'),
        time_after_kitchen=True,
        ready_time=ready_time,
        has_logo=has_logo,
    )
    _customer_items(lines, items)
    lines.append(ReceiptLine('-' * 24, STYLE_SEP))
    total = order.get('final_total', order.get('total'))
    if total is None:
        total = sum(_item_amounts(item)[2] for item in items)
    _payment_pair(lines, 'Umumiy hisob', format_som(total), strong=True)
    return ReceiptDoc(tuple(lines))


def phone_identity(order: dict) -> Optional[Tuple[str, str]]:
    """Telefon buyurtmasida buyurtma raqami o'rniga mijoz raqami chiqadi."""
    phone = str((order or {}).get('phone') or '').strip()
    return (PHONE_NAME, phone) if phone else None


def build_kitchen_receipt(kitchen_name: str, order: dict, *, has_logo: bool = False) -> ReceiptDoc:
    """Oshpaz cheki: xona nomi yoki buyurtma raqami, mahsulot va miqdor."""
    lines: List[ReceiptLine] = []
    room = order.get('room')
    order_no = order.get('sale_id', order.get('order_id'))
    ready_time = order.get('ready_time')
    _header(lines, kitchen_name, room, order_no, identity=phone_identity(order), ready_time=ready_time, has_logo=has_logo)
    _kitchen_items(lines, order.get('items') or [])
    return ReceiptDoc(tuple(lines))


def build_phone_kitchen_receipt(kitchen_name: str, order: dict, *, has_logo: bool = False) -> ReceiptDoc:
    """Telefon buyurtmasi: oshxona nomi, vaqt, mijoz raqami va narxsiz taomlar."""
    lines: List[ReceiptLine] = []
    phone = str(order.get('phone') or '').strip() or '-'
    ready_time = order.get('ready_time')
    _header(
        lines, kitchen_name, PHONE_NAME, None,
        kitchen_first=True,
        show_time=True,
        time_value=order.get('date'),
        time_after_kitchen=True,
        identity=(PHONE_NAME, phone),
        ready_time=ready_time,
        has_logo=has_logo,
    )
    _kitchen_items(lines, order.get('items') or [])
    return ReceiptDoc(tuple(lines))


def build_test_receipt(kitchen_name: str, *, has_logo: bool = False) -> ReceiptDoc:
    sample = {
        'sale_id': '12',
        'room': 'Olib ketish',
        'items': [{'name': 'Sinov taom', 'qty': 1, 'price': 10000, 'total': 10000}],
        'final_total': 10000,
        'given_amount': 10000,
        'change_amount': 0,
        'payment_type': 'Naqd',
    }
    return build_customer_receipt(kitchen_name, sample)


PREVIEW_FONTS = {
    STYLE_TITLE: ('Courier New', 22, 'bold'),
    STYLE_LABEL: ('Courier New', 11),
    STYLE_SUB_LABEL: ('Courier New', 9),
    STYLE_NOTE: ('Courier New', 10),
    STYLE_AMOUNT: ('Courier New', 16, 'bold'),
    STYLE_ITEM: ('Courier New', 16, 'bold'),
    STYLE_BODY: ('Courier New', 13),
    STYLE_SEP: ('Courier New', 11),
}
PREVIEW_COLORS = {
    STYLE_TITLE: '#111111',
    STYLE_LABEL: '#666666',
    STYLE_SUB_LABEL: '#444444',
    STYLE_NOTE: '#555555',
    STYLE_AMOUNT: '#111111',
    STYLE_ITEM: '#111111',
    STYLE_BODY: '#1a1a1a',
    STYLE_SEP: '#999999',
}
PREVIEW_JUSTIFY = {
    STYLE_TITLE: 'center',
    STYLE_LABEL: 'center',
    STYLE_SUB_LABEL: 'center',
    STYLE_NOTE: 'left',
    STYLE_AMOUNT: 'center',
    STYLE_ITEM: 'left',
    STYLE_BODY: 'left',
    STYLE_SEP: 'center',
}
