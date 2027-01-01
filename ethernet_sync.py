# -*- coding: utf-8 -*-
"""
ethernet_sync.py
================
Ikkala komputer (rem_fish va girgitton) uchun umumiy Ethernet sinxronlash moduli.

Ishlash tartibi:
  SERVER (rem_fish):
    - UDP broadcast yuboradi: "REM_FISH_SERVER:<ip>:<port>"
    - TCP socket server ochadi (port 9999)
    - Mijozlar ulanganda to'liq ma'lumot yuboradi
    - Savdo/ombor o'zgarganda broadcast_to_clients() chaqiradi

  CLIENT (girgitton):
    - UDP broadcast tinglaydi, serverni avtomatik topadi
    - TCP socket orqali ulanadi
    - Ma'lumot olishi bilan UI ni yangilaydi
"""

import os
import socket
import threading
import json
import time
from datetime import datetime

# ─── Konstantalar ───────────────────────────────────────────────────────────
DISCOVERY_PORT   = 47777   # UDP broadcast port (server ushbu portdan e'lon qiladi)
SYNC_PORT        = 9999    # TCP sinxronlash port
BROADCAST_ADDR   = '255.255.255.255'
DISCOVERY_MSG    = b'REM_FISH_DISCOVER'
DISCOVERY_RESP   = 'REM_FISH_SERVER'
DISCOVERY_INTERVAL = 2     # Soniya oralig'i
LAST_HOST_FILE = os.path.join(os.path.expanduser('~'), '.rem_fish_last_host')


def _unique(items):
    seen = set()
    result = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            result.append(item)
    return result


def get_local_ips():
    """Internet bo'lmasa ham LAN/Ethernet IP larni qaytaradi."""
    ips = []
    probes = ('192.168.0.1', '192.168.1.1', '10.0.0.1', '172.16.0.1', '8.8.8.8')
    for probe in probes:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(0.2)
            sock.connect((probe, 1))
            ip = sock.getsockname()[0]
            sock.close()
            if ip and not ip.startswith('127.'):
                ips.append(ip)
        except Exception:
            pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith('127.'):
                ips.append(ip)
    except Exception:
        pass
    try:
        hostname_ip = socket.gethostbyname(socket.gethostname())
        if hostname_ip and not hostname_ip.startswith('127.'):
            ips.append(hostname_ip)
    except Exception:
        pass
    return _unique(ips)


def get_local_ip():
    """Asosiy tarmoq IP manzilni aniqlaydi (127.x dan boshqa)."""
    ips = get_local_ips()
    return ips[0] if ips else '127.0.0.1'


def load_last_host():
    try:
        with open(LAST_HOST_FILE, 'r', encoding='utf-8') as handle:
            text = handle.read().strip()
            if text:
                host, _, port = text.partition(':')
                return host, int(port or SYNC_PORT)
    except (OSError, ValueError):
        pass
    return None


def save_last_host(host, port=SYNC_PORT):
    try:
        with open(LAST_HOST_FILE, 'w', encoding='utf-8') as handle:
            handle.write(f"{host}:{port}")
    except OSError:
        pass


# ════════════════════════════════════════════════════════════════════════════
#  SERVER QISMI  (rem_fish tomonida ishlatiladi)
# ════════════════════════════════════════════════════════════════════════════

class EthernetServer:
    """
    TCP server + UDP discovery broadcaster.

    Parametrlar
    -----------
    get_data_fn : callable
        Har yangilash uchun JSON string qaytaruvchi funksiya.
        Masalan: lambda: app.get_full_data_as_json()
    on_client_request_fn : callable, optional
        Mijoz so'rov yuborsa chaqiriladigan funksiya.
    on_sale_fn : callable(dict), optional
        Mijozdan sotuv kelganda chaqiriladi: on_sale_fn(sale_data_dict)
        Sotuv ombor va sales_history ga qo'shib, broadcast qilinadi.
    port : int
        TCP server porti (standart: SYNC_PORT=9999)
    """

    def __init__(self, get_data_fn, on_client_request_fn=None, on_sale_fn=None,
                 on_order_fn=None, port=SYNC_PORT):
        self.get_data_fn          = get_data_fn
        self.on_client_request_fn = on_client_request_fn
        self.on_sale_fn           = on_sale_fn
        self.on_order_fn          = on_order_fn
        self.port                 = port
        self.server_socket        = None
        self.client_sockets       = []
        self.connected_clients    = {}   # addr_str -> {username, ip, printer_name}
        self._running             = False
        self._lock                = threading.Lock()

    # ── Ichki yordamchi ──────────────────────────────────────────────────
    @staticmethod
    def _send_msg(sock, text: str):
        """Uzunlik prefiksli xabar yuboradi."""
        data = text.encode('utf-8')
        sock.sendall(len(data).to_bytes(4, 'big') + data)

    @staticmethod
    def _recv_msg(sock) -> str | None:
        """Uzunlik prefiksli xabar oladi."""
        hdr = _recv_exactly(sock, 4)
        if not hdr:
            return None
        n = int.from_bytes(hdr, 'big')
        body = _recv_exactly(sock, n)
        return body.decode('utf-8') if body else None

    # ── UDP Discovery ────────────────────────────────────────────────────
    def _broadcast_loop(self):
        """Har DISCOVERY_INTERVAL soniyada barcha Ethernet interfeyslardan e'lon qiladi."""
        while self._running:
            ips = get_local_ips() or [get_local_ip()]
            for ip in ips:
                try:
                    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    try:
                        sock.bind((ip, 0))
                    except OSError:
                        pass
                    msg = f"{DISCOVERY_RESP}:{ip}:{self.port}".encode()
                    for target in (BROADCAST_ADDR, '<broadcast>'):
                        try:
                            sock.sendto(msg, (target, DISCOVERY_PORT))
                        except Exception:
                            pass
                    sock.close()
                except Exception:
                    pass
            time.sleep(DISCOVERY_INTERVAL)

    # ── TCP Server ───────────────────────────────────────────────────────
    def _accept_loop(self):
        while self._running:
            try:
                self.server_socket.settimeout(1)
                try:
                    client_sock, addr = self.server_socket.accept()
                except socket.timeout:
                    continue
                print(f"[EthernetServer] Yangi mijoz: {addr}")
                client_sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                with self._lock:
                    self.client_sockets.append(client_sock)
                    addr_key = f"{addr[0]}:{addr[1]}"
                    self.connected_clients[addr_key] = {
                        'ip': addr[0], 'port': addr[1],
                        'username': '', 'printer_name': ''
                    }
                try:
                    self._send_msg(client_sock, self.get_data_fn())
                    print(f"[EthernetServer] Boshlang'ich ma'lumot yuborildi: {addr}")
                except Exception as e:
                    print(f"[EthernetServer] Yangi mijozga ma'lumot yuborishda xato: {e}")
                threading.Thread(target=self._handle_client,
                                 args=(client_sock, addr), daemon=True).start()
            except Exception as e:
                if self._running:
                    print(f"[EthernetServer] accept_loop xatosi: {e}")

    def _handle_client(self, sock, addr):
        while self._running:
            try:
                text = self._recv_msg(sock)
                if text is None:
                    break
                msg = json.loads(text)
                action = msg.get('action')

                if action == 'request_refresh':
                    # Mijoz barcha ma'lumotni so'radi
                    self._send_msg(sock, self.get_data_fn())

                elif action == 'push_sale':
                    # ── Girgittondan sotuv keldi ──────────────────────────
                    print(f"[EthernetServer] Girgittondan sotuv qabul qilindi: {addr}")
                    sale_payload = msg.get('data', {})
                    if self.on_sale_fn:
                        self.on_sale_fn(sale_payload)
                    # Barcha clientlarga yangilangan ma'lumot yuborish (broadcast)
                    self.broadcast_to_clients()
                    # Tasdiqlash xabari qaytarish
                    try:
                        self._send_msg(sock, json.dumps({'action': 'sale_accepted', 'status': 'ok'}))
                    except Exception:
                        pass

                elif action == 'push_order':
                    accepted = False
                    if self.on_order_fn:
                        self.on_order_fn(msg.get('data', {}))
                        accepted = True
                    elif self.on_client_request_fn:
                        accepted = self.on_client_request_fn(msg) is not False
                    try:
                        self._send_msg(sock, json.dumps({
                            'action': 'order_accepted',
                            'status': 'ok' if accepted else 'error',
                            'room': msg.get('data', {}).get('room')
                        }))
                    except Exception:
                        pass
                    if accepted:
                        self.broadcast_to_clients()

                elif action == 'sync_cart':
                    accepted = False
                    if self.on_client_request_fn:
                        accepted = self.on_client_request_fn(msg) is not False
                    try:
                        self._send_msg(sock, json.dumps({
                            'action': 'cart_synced',
                            'status': 'ok' if accepted else 'error',
                            'room': msg.get('data', {}).get('room')
                        }))
                    except Exception:
                        pass
                    if accepted:
                        self.broadcast_to_clients()

                elif action == 'request_bill':
                    accepted = False
                    if self.on_client_request_fn:
                        accepted = self.on_client_request_fn(msg) is not False
                    try:
                        self._send_msg(sock, json.dumps({
                            'action': 'bill_accepted',
                            'status': 'ok' if accepted else 'error',
                            'room': msg.get('data', {}).get('room')
                        }))
                    except Exception:
                        pass
                    if accepted:
                        self.broadcast_to_clients()

                elif action == 'push_data':
                    print(f"[EthernetServer] Mijozdan ma'lumot qabul qilindi: {addr}")
                    if self.on_client_request_fn:
                        self.on_client_request_fn(msg)

                elif action == 'register_client':
                    # Ofitsiant o'zini tanishtiradi: username va printer_name
                    addr_key = f"{addr[0]}:{addr[1]}"
                    with self._lock:
                        if addr_key in self.connected_clients:
                            self.connected_clients[addr_key]['username'] = msg.get('username', '')
                            self.connected_clients[addr_key]['printer_name'] = msg.get('printer_name', '')

                elif action == 'ping':
                    pass

                else:
                    if self.on_client_request_fn:
                        self.on_client_request_fn(msg)

            except (ConnectionResetError, OSError):
                break
            except Exception as e:
                print(f"[EthernetServer] mijoz xatosi {addr}: {e}")
                break
        print(f"[EthernetServer] Mijoz uzildi: {addr}")
        addr_key = f"{addr[0]}:{addr[1]}"
        with self._lock:
            if sock in self.client_sockets:
                self.client_sockets.remove(sock)
            self.connected_clients.pop(addr_key, None)
        try:
            sock.close()
        except Exception:
            pass

    def _pinger_loop(self):
        """Har 20 soniyada ping yuboradi — o'lik socketlarni tozalaydi."""
        while self._running:
            time.sleep(20)
            dead = []
            with self._lock:
                for s in self.client_sockets[:]:
                    try:
                        self._send_msg(s, json.dumps({'action': 'ping'}))
                    except Exception:
                        dead.append(s)
            for s in dead:
                with self._lock:
                    if s in self.client_sockets:
                        self.client_sockets.remove(s)

    # ── Ochiq API ────────────────────────────────────────────────────────
    def start(self):
        """Serverni va discovery broadcastni ishga tushiradi."""
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_socket.bind(('0.0.0.0', self.port))
        self.server_socket.listen(10)
        self._running = True

        threading.Thread(target=self._broadcast_loop, daemon=True, name="eth-broadcast").start()
        threading.Thread(target=self._accept_loop,    daemon=True, name="eth-accept").start()
        threading.Thread(target=self._pinger_loop,    daemon=True, name="eth-pinger").start()
        print(f"[EthernetServer] Ishga tushdi — IP: {get_local_ip()}, Port: {self.port}")

    def broadcast_to_clients(self):
        """Barcha ulangan mijozlarga yangi ma'lumot yuboradi."""
        data_json = self.get_data_fn()
        dead = []
        with self._lock:
            for s in self.client_sockets[:]:
                try:
                    self._send_msg(s, data_json)
                except Exception:
                    dead.append(s)
        for s in dead:
            with self._lock:
                if s in self.client_sockets:
                    self.client_sockets.remove(s)

    def stop(self):
        self._running = False
        if self.server_socket:
            try:
                self.server_socket.close()
            except Exception:
                pass

    @property
    def client_count(self):
        with self._lock:
            return len(self.client_sockets)


# ════════════════════════════════════════════════════════════════════════════
#  CLIENT QISMI  (girgitton tomonida ishlatiladi)
# ════════════════════════════════════════════════════════════════════════════

class EthernetClient:
    """
    UDP discovery + TCP client.

    Parametrlar
    -----------
    on_data_fn : callable(dict)
        Serverdan ma'lumot kelganda chaqiriladi.
    on_connect_fn : callable(host, port)
        Ulanish muvaffaqiyatli bo'lganda chaqiriladi.
    on_disconnect_fn : callable()
        Aloqa uzilganda chaqiriladi.
    """

    def __init__(self, on_data_fn, on_connect_fn=None, on_disconnect_fn=None):
        self.on_data_fn       = on_data_fn
        self.on_connect_fn    = on_connect_fn
        self.on_disconnect_fn = on_disconnect_fn
        self._sock            = None
        self._running         = False
        self.connected        = False
        self._server_host     = None
        self._server_port     = None
        last = load_last_host()
        if last:
            self._server_host, self._server_port = last

    # ── Ichki yordamchi ──────────────────────────────────────────────────
    @staticmethod
    def _send_msg(sock, text: str):
        data = text.encode('utf-8')
        sock.sendall(len(data).to_bytes(4, 'big') + data)

    @staticmethod
    def _recv_msg(sock) -> str | None:
        hdr = _recv_exactly(sock, 4)
        if not hdr:
            return None
        n = int.from_bytes(hdr, 'big')
        body = _recv_exactly(sock, n)
        return body.decode('utf-8') if body else None

    # ── UDP Discovery ────────────────────────────────────────────────────
    def _discover_server(self, timeout=8) -> tuple[str, int] | None:
        """UDP broadcast orqali asosiy POS serverini qidiradi."""
        udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if hasattr(socket, 'SO_REUSEPORT'):
            try:
                udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            except OSError:
                pass
        try:
            udp.bind(('', DISCOVERY_PORT))
        except OSError as e:
            print(f"[EthernetClient] UDP bind xatosi: {e}")
            udp.close()
            return None

        udp.settimeout(0.8)
        deadline = time.time() + timeout
        print(f"[EthernetClient] Serverni qidiryapti (max {timeout}s)...")
        while time.time() < deadline and self._running:
            try:
                raw, addr = udp.recvfrom(256)
                text = raw.decode('utf-8', errors='ignore')
                if text.startswith(DISCOVERY_RESP + ':'):
                    parts = text.split(':')
                    if len(parts) >= 3:
                        host = parts[1]
                        port = int(parts[2])
                        print(f"[EthernetClient] Server topildi: {host}:{port}")
                        udp.close()
                        return host, port
            except socket.timeout:
                pass
            except Exception as e:
                print(f"[EthernetClient] discovery xatosi: {e}")
        udp.close()
        print("[EthernetClient] UDP orqali server topilmadi.")
        return None

    def _scan_lan(self, timeout=6) -> tuple[str, int] | None:
        """UDP ishlamasa, lokal Ethernet tarmog'ida 9999-portni qidiradi."""
        found = []
        lock = threading.Lock()
        local_ips = get_local_ips()
        prefixes = _unique('.'.join(ip.split('.')[:3]) for ip in local_ips)
        if not prefixes:
            return None
        print(f"[EthernetClient] LAN skan: {', '.join(prefixes)}")

        def probe(ip):
            if not self._running or found:
                return
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(0.25)
                sock.connect((ip, SYNC_PORT))
                sock.close()
                with lock:
                    if not found:
                        found.append(ip)
            except Exception:
                pass

        threads = []
        for prefix in prefixes:
            for last in range(1, 255):
                ip = f"{prefix}.{last}"
                if ip in local_ips:
                    continue
                thread = threading.Thread(target=probe, args=(ip,), daemon=True)
                threads.append(thread)
                thread.start()
        deadline = time.time() + timeout
        while time.time() < deadline and self._running and not found:
            time.sleep(0.1)
        if found:
            print(f"[EthernetClient] LAN da POS topildi: {found[0]}:{SYNC_PORT}")
            return found[0], SYNC_PORT
        return None

    def _open_socket(self, host, port, timeout=4):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        sock.settimeout(timeout)
        sock.connect((host, port))
        sock.settimeout(None)
        return sock

    def _probe_host(self, host, port) -> bool:
        try:
            sock = self._open_socket(host, port, timeout=0.5)
            sock.close()
            return True
        except Exception:
            return False

    def _find_server(self) -> tuple[str, int] | None:
        candidates = []
        last = load_last_host()
        if last:
            candidates.append(last)
        candidates.append(('127.0.0.1', SYNC_PORT))
        for host, port in _unique(candidates):
            if self._probe_host(host, port):
                print(f"[EthernetClient] POS javob berdi: {host}:{port}")
                return host, port
        found = self._discover_server(timeout=8)
        if found:
            return found
        return self._scan_lan(timeout=7)

    # ── TCP ulash va tinglash ────────────────────────────────────────────
    def _connect_loop(self):
        while self._running:
            result = self._find_server()
            if not result:
                if not self._running:
                    break
                time.sleep(3)
                continue

            host, port = result
            self._server_host = host
            self._server_port = port

            try:
                self._sock = self._open_socket(host, port)
                self.connected = True
                save_last_host(host, port)
                print(f"[EthernetClient] Serverga ulandi: {host}:{port}")
                if self.on_connect_fn:
                    self.on_connect_fn(host, port)
                try:
                    self._send_msg(self._sock, json.dumps({'action': 'request_refresh'}))
                except Exception as exc:
                    print(f"[EthernetClient] Boshlang'ich so'rov xatosi: {exc}")
                self._listen_loop()
            except Exception as e:
                print(f"[EthernetClient] Ulanish xatosi: {e}")
            finally:
                self.connected = False
                if self._sock:
                    try:
                        self._sock.close()
                    except Exception:
                        pass
                    self._sock = None
                if self.on_disconnect_fn:
                    self.on_disconnect_fn()
                if self._running:
                    print("[EthernetClient] 3 soniyadan keyin qayta urinadi...")
                    time.sleep(3)

    def _listen_loop(self):
        while self._running and self.connected:
            try:
                text = self._recv_msg(self._sock)
                if text is None:
                    break
                msg = json.loads(text)
                if msg.get('action') == 'ping':
                    continue
                self.on_data_fn(msg)
            except (ConnectionResetError, OSError):
                break
            except json.JSONDecodeError as e:
                print(f"[EthernetClient] JSON xatosi: {e}")
            except Exception as e:
                print(f"[EthernetClient] listen xatosi: {e}")
                break

    # ── Ochiq API ────────────────────────────────────────────────────────
    def start(self):
        """Fonda serverni qidirish va ulanishni boshlaydi."""
        self._running = True
        threading.Thread(target=self._connect_loop, daemon=True, name="eth-client").start()

    def request_refresh(self):
        """Serverdan yangi ma'lumot so'raydi."""
        if self.connected and self._sock:
            try:
                self._send_msg(self._sock, json.dumps({'action': 'request_refresh'}))
            except Exception as e:
                print(f"[EthernetClient] refresh so'rovida xato: {e}")

    def send_sale(self, sale_record: dict, json_serializer=None) -> bool:
        """
        Serverga (rem_fish) sotuv ma'lumotini yuboradi.

        sale_record — savdoning to'liq dict yozuvi:
          {'sale_id': ..., 'date': ..., 'items': [...], 'total': ...,
           'final_total': ..., 'payment_type': ..., 'inventory_deltas': {...}}

        inventory_deltas = {sku: delta_qty, ...}  — har mahsulotdan qancha kamaygani

        Qaytaradi True — server qabul qildi, False — xato/uzilgan.
        """
        if not self.connected or not self._sock:
            print("[EthernetClient] Server bilan aloqa yo'q, sotuv yuklanmadi.")
            return False
        try:
            def default_ser(obj):
                if isinstance(obj, __import__('datetime').datetime):
                    return obj.isoformat()
                raise TypeError(f"Not serializable: {type(obj)}")

            serializer = json_serializer or default_ser
            payload = json.dumps(
                {'action': 'push_sale', 'data': sale_record},
                default=serializer
            )
            self._send_msg(self._sock, payload)
            print(f"[EthernetClient] Sotuv serverga yuborildi (sale_id={sale_record.get('sale_id')})")
            return True
        except Exception as e:
            print(f"[EthernetClient] Sotuv yuborishda xato: {e}")
            return False

    def send_message(self, msg_dict: dict, json_serializer=None) -> bool:
        """Serverga ixtiyoriy xabar yuboradi."""
        if not self.connected or not self._sock:
            return False
        try:
            def default_ser(obj):
                if isinstance(obj, __import__('datetime').datetime):
                    return obj.isoformat()
                raise TypeError(f"Not serializable: {type(obj)}")
            serializer = json_serializer or default_ser
            self._send_msg(self._sock, json.dumps(msg_dict, default=serializer))
            return True
        except Exception as e:
            print(f"[EthernetClient] send_message xatosi: {e}")
            return False

    def stop(self):
        self._running = False
        self.connected = False
        if self._sock:
            try:
                self._sock.close()
            except Exception:
                pass


# ════════════════════════════════════════════════════════════════════════════
#  YORDAMCHI FUNKSIYA
# ════════════════════════════════════════════════════════════════════════════

def _recv_exactly(sock: socket.socket, n: int) -> bytes | None:
    """Aniq n bayt oladi, ulanish uzilsa None qaytaradi."""
    buf = b''
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            return None
        buf += chunk
    return buf
