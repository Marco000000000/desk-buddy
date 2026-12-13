"""Installing characters on the board: the app sends each animation file (.dba) in small pieces.

The board (firmware) keeps them in its own flash. Everything is one JSON object per line, at most 500 bytes,
on the same USB or Bluetooth link the rest of the app uses. The board answers each message.

  app -> board                                                   board -> app
  {"dba":"ls"}                                                   {"dba":"list","items":[{"id":"cats/walking","sz":3456,"crc":"1a2b3c4d"}],"free":912345}
  {"dba":"put","id":"cats/walking","n":12,"sz":3456,"crc":"…"}  {"dba":"ok","id":"cats/walking"}        (get ready to receive n pieces)
  {"dba":"c","i":0,"d":"<base64, up to 300 bytes>"}              {"dba":"ack","i":0}                      (one per piece, in order)
  {"dba":"end","id":"cats/walking"}                              {"dba":"done","id":"cats/walking"}       (whole-file CRC32 matched; saved)
  {"dba":"rm","id":"cats/walking"}  or  {"dba":"rm","id":"cats/*"}   {"dba":"ok","id":"cats/walking"}
  any problem                                                    {"dba":"err","why":"crc"|"full"|"order"|"size"|"unknown"}

`crc` is the CRC32 of the whole file as 8 lowercase hex digits (zlib.crc32). Files the board already has with
the same crc are skipped, so installing again is quick. Once a file is installed, {"play":"racing_car","ch":"cats"}
plays "cats/racing_car"; if it is not installed the board falls back to Clawd's built-in animation of that name.
"""

from __future__ import annotations

import base64
import json
import logging
import queue
import threading
import time

from .board_pack import crc_hex
from .config import data_dir

log = logging.getLogger("deskbuddy")
CHUNK = 300                      # raw bytes per piece: 400 base64 characters + framing stays under 500 bytes


LRU_PATH = data_dir() / "board_installed.json"      # {board id: when the app last installed or used it}


class BoardError(Exception):
    pass


def _lru() -> dict:
    try:
        return json.loads(LRU_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_lru(d: dict) -> None:
    try:
        LRU_PATH.parent.mkdir(parents=True, exist_ok=True)
        LRU_PATH.write_text(json.dumps(d), encoding="utf-8")
    except OSError:
        pass


class Installer:
    def __init__(self, device, publish):
        self.device = device
        self.publish = publish
        self.lock = threading.Lock()
        self.wait_scale = 1.0            # tests shrink the waiting times
        self.state = {"running": False, "done": 0, "total": 0, "item": "", "error": "", "skipped": 0, "installed": 0,
                      "free": None, "finished_at": 0.0, "on_board": None}

    # ---------- talking to the board ----------
    def _drain(self) -> None:
        while True:
            try:
                self.device.replies.get_nowait()
            except queue.Empty:
                return

    def _ask(self, msg: dict, accept, timeout: float = 3.0, tries: int = 3) -> dict:
        for _ in range(tries):
            link = self.device.active()
            if link is None:
                raise BoardError("La scheda non è collegata")
            self._drain()
            if not link.send(msg):
                continue
            end = time.time() + timeout * self.wait_scale
            while time.time() < end:
                try:
                    r = self.device.replies.get(timeout=max(0.05, end - time.time()))
                except queue.Empty:
                    break
                if r.get("dba") == "err":
                    raise BoardError(f"la scheda ha rifiutato ({r.get('why') or 'errore'})")
                if accept(r):
                    return r
        raise BoardError("La scheda non risponde ai comandi di installazione: serve il firmware con i personaggi")

    def _make_room(self, missing: int, items: dict, wanted: set, sizes: dict) -> None:
        """Not enough space: remove what the app installed longest ago and is not being installed now, until it fits."""
        lru = _lru()
        groups: dict = {}
        for i in items:
            if i not in wanted and not i.startswith("clawd/"):
                groups.setdefault(i.split("/")[0], []).append(i)
        freed = 0
        for _name, ids in sorted(groups.items(), key=lambda g: max(lru.get(i, 0) for i in g[1])):   # whole characters, oldest first
            if freed >= missing:
                break
            for fid in ids:
                self._ask({"dba": "rm", "id": fid}, lambda r, fid=fid: r.get("dba") == "ok" and r.get("id") == fid)
                freed += sizes.get(fid, 0) or 1
                lru.pop(fid, None)
            log.info("scheda: tolto %s per fare spazio", _name)
        _save_lru(lru)

    def listing(self) -> dict:
        r = self._ask({"dba": "ls"}, lambda r: r.get("dba") == "list")
        items = {str(i.get("id")): str(i.get("crc", "")).lower() for i in r.get("items") or [] if isinstance(i, dict)}
        return {"items": items, "free": r.get("free"),
                "sizes": {str(i.get("id")): int(i.get("sz") or 0) for i in r.get("items") or [] if isinstance(i, dict)}}

    def characters(self) -> dict:
        """What the board keeps in its memory, by character: [{"id", "files", "bytes"}] and the free space."""
        if self.state["running"]:
            raise BoardError("Sto già copiando sulla scheda: aspetta che finisca")
        have = self.listing()
        chars: dict = {}
        for fid, sz in have["sizes"].items():
            c = chars.setdefault(fid.split("/")[0], {"id": fid.split("/")[0], "files": 0, "bytes": 0})
            c["files"] += 1; c["bytes"] += sz
        return {"chars": sorted(chars.values(), key=lambda c: c["id"]), "free": have["free"]}

    def remove(self, char: str) -> None:
        """Take a whole character off the board's memory (the ones built into the firmware stay)."""
        if self.state["running"]:
            raise BoardError("Sto già copiando sulla scheda: aspetta che finisca")
        fid = f"{char}/*"
        self._ask({"dba": "rm", "id": fid}, lambda r: r.get("dba") == "ok" and r.get("id") == fid)
        lru = _lru()
        for k in [k for k in lru if k.startswith(char + "/")]:
            lru.pop(k, None)
        _save_lru(lru)
        log.info("scheda: tolto %s (a mano)", char)

    # ---------- the installation ----------
    def start(self, files: list) -> bool:
        """Install [(id, bytes)] in the background. False if one is already running."""
        with self.lock:
            if self.state["running"]:
                return False
            self.state.update(running=True, done=0, total=0, item="", error="", skipped=0, installed=0)
        threading.Thread(target=self._run, args=(files,), daemon=True).start()
        return True

    def _set(self, **kw) -> None:
        self.state.update(kw)
        self.publish("board_install", dict(self.state))

    def _run(self, files: list) -> None:
        try:
            have = self.listing()
            self._set(on_board=len(have["items"]), free=have["free"])
            todo = [(i, d) for i, d in files if have["items"].get(i) != crc_hex(d)]
            skipped = len(files) - len(todo)
            need = sum(len(d) for _i, d in todo)
            if have["free"] is not None and need > int(have["free"]):
                self._make_room(need - int(have["free"]), have["items"], {i for i, _d in files}, sizes=have.get("sizes", {}))
                have = self.listing()
                if have["free"] is not None and need > int(have["free"]):
                    raise BoardError(f"Spazio insufficiente sulla scheda: servono {need // 1024} KB, ce ne sono {int(have['free']) // 1024}")
            total = sum(-(-len(d) // CHUNK) for _i, d in todo)
            self._set(total=total, skipped=skipped)
            last = 0.0
            for fid, data in todo:
                n = -(-len(data) // CHUNK)
                self._set(item=fid)
                self._ask({"dba": "put", "id": fid, "n": n, "sz": len(data), "crc": crc_hex(data)},
                          lambda r, fid=fid: r.get("dba") == "ok" and r.get("id") == fid)
                for k in range(n):
                    piece = base64.b64encode(data[k * CHUNK:(k + 1) * CHUNK]).decode("ascii")
                    self._ask({"dba": "c", "i": k, "d": piece}, lambda r, k=k: r.get("dba") == "ack" and r.get("i") == k)
                    self.state["done"] += 1
                    if time.time() - last > 0.4:
                        last = time.time()
                        self._set()
                self._ask({"dba": "end", "id": fid}, lambda r, fid=fid: r.get("dba") == "done" and r.get("id") == fid, timeout=6.0)
                self.state["installed"] += 1
                lru = _lru(); lru[fid] = time.time(); _save_lru(lru)
            self._set(running=False, item="", finished_at=time.time())
            log.info("scheda: installati %d file, %d già presenti", len(todo), skipped)
        except BoardError as e:
            log.warning("scheda: installazione interrotta: %s", e)
            self._set(running=False, error=str(e), finished_at=time.time())
        except Exception as e:  # noqa: BLE001 - never leave the UI waiting
            log.exception("scheda: installazione fallita")
            self._set(running=False, error=f"Errore: {e}", finished_at=time.time())
