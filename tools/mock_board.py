"""A pretend board that speaks the installation protocol (see deskbuddy/board_install.py), for tests.

It stores the files in memory, checks order and CRC, has a limited flash size and can be told to drop
messages (to test the retries) or to refuse them. No hardware needed.
"""

from __future__ import annotations

import base64
import json
import zlib


class MockLink:
    name = "mock"

    def __init__(self, replies, flash_free: int = 900_000, drop_every: int = 0, silent: bool = False):
        self.replies = replies            # the queue the app reads the board's answers from
        self.free = flash_free
        self.files: dict[str, bytes] = {}
        self.pending: dict | None = None
        self.sent: list[str] = []         # every line the app sent (to check the 500-byte limit)
        self.drop_every, self.silent, self.count = drop_every, silent, 0

    def active(self):
        return self

    @property
    def connected(self) -> bool:
        return True

    def say(self, msg: dict) -> None:
        self.replies.put(msg)

    def send(self, payload: dict) -> bool:
        line = json.dumps(payload, separators=(",", ":"))
        self.sent.append(line)
        if len(line) > 500:
            return False
        if self.silent or "dba" not in payload:
            return True
        self.count += 1
        if self.drop_every and self.count % self.drop_every == 0:
            return True                   # a message lost on the way: no answer
        op = payload["dba"]
        if op == "ls":
            self.say({"dba": "list", "free": self.free - sum(len(v) for v in self.files.values()),
                      "items": [{"id": k, "sz": len(v), "crc": f"{zlib.crc32(v) & 0xFFFFFFFF:08x}"} for k, v in self.files.items()]})
        elif op == "rm":
            self.files.pop(payload["id"], None)
            self.say({"dba": "ok", "id": payload["id"]})
        elif op == "put":
            self.pending = {"id": payload["id"], "n": payload["n"], "sz": payload["sz"], "crc": payload["crc"], "next": 0, "buf": b""}
            self.say({"dba": "ok", "id": payload["id"]})
        elif op == "c":
            p = self.pending
            if p is None or payload["i"] != p["next"]:
                if p is not None and payload["i"] == p["next"] - 1:        # a piece sent twice: acknowledge again
                    self.say({"dba": "ack", "i": payload["i"]})
                else:
                    self.say({"dba": "err", "why": "order"})
                return True
            p["buf"] += base64.b64decode(payload["d"])
            p["next"] += 1
            self.say({"dba": "ack", "i": payload["i"]})
        elif op == "end":
            p = self.pending
            ok = p is not None and len(p["buf"]) == p["sz"] and f"{zlib.crc32(p['buf']) & 0xFFFFFFFF:08x}" == p["crc"]
            if not ok:
                self.say({"dba": "err", "why": "crc"})
            elif sum(len(v) for v in self.files.values()) + p["sz"] > self.free:
                self.say({"dba": "err", "why": "full"})
            else:
                self.files[p["id"]] = p["buf"]
                self.say({"dba": "done", "id": p["id"]})
            self.pending = None
        return True


class MockDevice:
    """Just enough of DeviceManager for the installer."""

    def __init__(self, **kw):
        import queue
        self.replies = queue.Queue()
        self.link = MockLink(self.replies, **kw)

    def active(self):
        return self.link
