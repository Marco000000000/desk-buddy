"""Links to the board: USB serial (preferred) and Bluetooth LE.

The firmware accepts the same JSON payload on both:
  * USB: one JSON object per line at 115200 baud; replies {"ack":...} and
    {"dismiss":true} come back as lines on the same port.
  * BLE: one JSON object per write on the RX characteristic; replies are
    notifications on TX (docs/protocol.md in the firmware repo).

Both libraries are optional: without pyserial or bleak that link is simply
unavailable and the app runs with the on-screen preview only.
"""

from __future__ import annotations

import asyncio
import json
import queue
import threading
import time
from typing import Callable

from .log import log as applog

try:
    import serial  # pyserial
    from serial.tools import list_ports
except ImportError:  # pragma: no cover
    serial = None
    list_ports = None

try:
    from bleak import BleakClient, BleakScanner
except ImportError:  # pragma: no cover
    BleakClient = BleakScanner = None

SERVICE_UUID = "4c41555a-4465-7669-6365-000000000001"
RX_UUID = "4c41555a-4465-7669-6365-000000000002"
TX_UUID = "4c41555a-4465-7669-6365-000000000003"

# USB-UART bridges used by ESP32 boards (CH340 on the Freenove, CP210x, CH9102)
KNOWN_USB = {(0x1A86, 0x7523), (0x1A86, 0x55D4), (0x10C4, 0xEA60), (0x303A, 0x1001)}

MAX_PAYLOAD = 500

OnMessage = Callable[[str, dict], None]   # (link name, message)


def list_serial_ports() -> list[dict]:
    if list_ports is None:
        return []
    out = []
    for p in list_ports.comports():
        likely = (p.vid, p.pid) in KNOWN_USB or any(
            s in (p.description or "").upper() for s in ("CH340", "CH910", "CP210", "USB-SERIAL", "USB SERIAL"))
        out.append({"port": p.device, "description": p.description or "", "likely": likely})
    out.sort(key=lambda d: (not d["likely"], d["port"]))
    return out


class SerialLink:
    name = "usb"

    def __init__(self, on_message: OnMessage):
        self.on_message = on_message
        self.ser = None
        self.port = ""
        self._reader = None
        self._lock = threading.Lock()
        self.last_ack = 0.0
        self.board = ""

    @property
    def connected(self) -> bool:
        return self.ser is not None and self.ser.is_open

    def open(self, port: str) -> bool:
        if serial is None:
            return False
        self.close()
        try:
            s = serial.Serial()
            s.port = port
            s.baudrate = 115200
            s.timeout = 0.5
            s.write_timeout = 1
            # ESP32 auto-reset: DTR/RTS asserted on open would reboot the board.
            s.dtr = False
            s.rts = False
            s.open()
        except Exception:
            return False
        self.ser, self.port = s, port
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()
        try:
            self._write_line("info")
        except Exception:
            pass
        return True

    def close(self) -> None:
        s, self.ser = self.ser, None
        if s is not None:
            try:
                s.close()
            except Exception:
                pass

    def _write_line(self, line: str) -> None:
        with self._lock:
            self.ser.write((line + "\n").encode("utf-8"))
            self.ser.flush()

    def send(self, payload: dict) -> bool:
        if not self.connected:
            return False
        line = json.dumps(payload, separators=(",", ":"))
        if len(line) > MAX_PAYLOAD:
            return False
        try:
            self._write_line(line)
            return True
        except Exception:
            self.close()
            return False

    def _read_loop(self) -> None:
        buf = b""
        while self.connected:
            try:
                chunk = self.ser.read(256)
            except Exception:
                self.close()
                break
            if not chunk:
                continue
            buf += chunk
            while b"\n" in buf:
                raw, buf = buf.split(b"\n", 1)
                text = raw.decode("utf-8", "replace").strip()
                if not text.startswith("{"):
                    continue
                try:
                    msg = json.loads(text)
                except ValueError:
                    continue
                if "ack" in msg:
                    self.last_ack = time.time()
                if "env" in msg:
                    self.board = msg.get("env", "")
                self.on_message(self.name, msg)


def _is_board(dev, adv) -> bool:
    """Our board: it advertises the Desk Buddy service (the name comes only in the scan response, sometimes late)."""
    return SERVICE_UUID in [u.lower() for u in (adv.service_uuids or [])] or (adv.local_name or dev.name or "") == "Desk Buddy"


class BleLink:
    """BLE in its own asyncio loop on a background thread."""

    name = "ble"

    def __init__(self, on_message: OnMessage):
        self.on_message = on_message
        self.loop = asyncio.new_event_loop()
        self.client = None
        self.address = ""
        self.device_name = ""
        self._opening = threading.Lock()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()

    @property
    def available(self) -> bool:
        return BleakClient is not None

    @property
    def connected(self) -> bool:
        return self.client is not None and self.client.is_connected

    def _run(self, coro, timeout=20):
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout)

    def scan(self) -> list[dict]:
        if not self.available:
            return []

        async def go():
            found = await BleakScanner.discover(timeout=12, return_adv=True)
            return [{"address": d.address, "name": a.local_name or d.name or "Desk Buddy"}
                    for d, a in found.values() if _is_board(d, a)]
        try:
            return self._run(go(), timeout=20)
        except Exception:
            return []

    def open(self, address: str = "") -> bool:
        if not self.available:
            return False
        if not self._opening.acquire(blocking=False):
            return False                        # a search is already going on: two at once only slow each other down

        def on_gone(_c):
            applog.info("bluetooth: scheda scollegata")

        async def direct(addr: str):
            """Straight to a board we already know, without searching: about 1 s instead of 15-30."""
            client = BleakClient(addr, on_gone, services=[SERVICE_UUID],
                                 winrt={"use_cached_services": True, "address_type": "public"})
            try:
                client._backend._device_info = int(addr.replace(":", ""), 16)   # bleak would search first otherwise
            except Exception:  # noqa: BLE001 - other systems / bleak versions: it searches, still works
                pass
            await client.connect(timeout=15)    # no pairing: the board asks for none, and Windows would pop up a request
            try:
                await client.start_notify(TX_UUID, notify)   # Windows sometimes drops a fresh link right away: then try again
            except Exception:
                try:
                    await client.disconnect()
                except Exception:  # noqa: BLE001
                    pass
                raise
            return client

        def notify(_h, data: bytearray):
            try:
                self.on_message(self.name, json.loads(bytes(data).decode("utf-8", "replace")))
            except ValueError:
                pass

        def wanted(d, a) -> bool:
            return (address and d.address.upper() == address.upper()) or _is_board(d, a)

        async def go():
            client = None
            if address:
                for attempt in range(3):        # the first try after a restart is often refused: the second one works
                    try:
                        client = await direct(address)
                        self.device_name = self.device_name or "Desk Buddy"
                        break
                    except Exception:  # noqa: BLE001
                        await asyncio.sleep(1)
            if client is None:
                # One long search (the saved board or any Desk Buddy), stopping as soon as it shows up: Windows often hears
                # few advertisements (its radio is shared with mouse, keyboard, speakers), so short searches miss the board.
                found = await BleakScanner.find_device_by_filter(wanted, timeout=30)
                if found is None:
                    self._note("bluetooth: scheda non trovata (è accesa? il Bluetooth del PC è attivo?)")
                    return False
                self.device_name = found.name or "Desk Buddy"
                for attempt in range(2):
                    try:
                        client = await direct(found.address)
                        break
                    except Exception as e:  # noqa: BLE001
                        if attempt:
                            self._note(f"bluetooth: trovata ma il collegamento non riesce ({type(e).__name__}: {e})")
                            return False
                        await asyncio.sleep(1)
            target = client.address
            self.client, self.address = client, target
            applog.info("bluetooth: collegata a %s (%s)", self.device_name, target)
            self._last_note = ""
            return True
        try:
            return bool(self._run(go(), timeout=90))
        except Exception as e:  # noqa: BLE001
            self._note(f"bluetooth: errore ({type(e).__name__}: {e})")
            return False
        finally:
            self._opening.release()

    _last_note = ""

    def _note(self, text: str) -> None:
        """Say why the board is not connected, once (not every 10 seconds)."""
        if text != self._last_note:
            self._last_note = text
            applog.info("%s", text)

    def close(self) -> None:
        c, self.client = self.client, None
        if c is not None:
            try:
                self._run(c.disconnect(), timeout=5)
            except Exception:
                pass

    def send(self, payload: dict) -> bool:
        if not self.connected:
            return False
        data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        if len(data) > MAX_PAYLOAD:
            return False
        try:
            self._run(self.client.write_gatt_char(RX_UUID, data, response=True), timeout=5)
            return True
        except Exception:
            return False


class DeviceManager:
    """Chooses the link: USB when a board is plugged in, else BLE (mode auto)."""

    def __init__(self, cfg, on_message: OnMessage):
        self.cfg = cfg
        self.usb = SerialLink(on_message)
        self.ble = BleLink(on_message)
        self.replies: queue.Queue = queue.Queue(maxsize=200)   # the board's answers to installation messages (board_install.py)
        self.sent = 0
        self.failed = 0
        self.last_payload: dict | None = None
        self.last_sent_at = 0.0
        self._last_try = 0.0
        self._last_ble_try = 0.0

    def status(self) -> dict:
        link = self.active()
        return {
            "mode": self.cfg["device"]["mode"],
            "link": link.name if link else None,
            "usb": {"connected": self.usb.connected, "port": self.usb.port, "board": self.usb.board,
                    "available": serial is not None},
            "ble": {"connected": self.ble.connected, "address": self.ble.address,
                    "name": self.ble.device_name, "available": self.ble.available},
            "sent": self.sent, "failed": self.failed,
            "last_payload": self.last_payload, "last_sent_at": self.last_sent_at,
            "ports": list_serial_ports(),
        }

    def active(self):
        if self.usb.connected:
            return self.usb
        if self.ble.connected:
            return self.ble
        return None

    def ensure(self) -> None:
        """Try to connect according to the mode (rate-limited)."""
        if self.active() or time.time() - self._last_try < 10:
            return
        self._last_try = time.time()
        mode = self.cfg["device"]["mode"]
        if mode in ("auto", "usb"):
            port = self.cfg["device"].get("port") or ""
            candidates = [port] if port else [p["port"] for p in list_serial_ports() if p["likely"]]
            for p in candidates:
                if self.usb.open(p):
                    return
        if mode == "ble" or (mode == "auto" and time.time() - self._last_ble_try > 60):
            self._last_ble_try = time.time()
            if self.ble.open(self.cfg["device"].get("ble_address") or "") and self.ble.address != self.cfg["device"].get("ble_address"):
                self.cfg["device"]["ble_address"] = self.ble.address     # next time: straight to this board, no search
                try:
                    self.cfg.save()
                except Exception:
                    pass

    def reconnect(self) -> None:
        self.usb.close()
        self.ble.close()
        self._last_try = 0
        self._last_ble_try = 0
        self.ensure()

    def send(self, payload: dict) -> bool:
        self.last_payload = payload
        self.last_sent_at = time.time()
        link = self.active()
        if link is None:
            return False
        ok = link.send(payload)
        if ok:
            self.sent += 1
        else:
            self.failed += 1
        return ok
