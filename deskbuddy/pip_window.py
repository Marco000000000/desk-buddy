"""The picture-in-picture: a small native window, always on top, with no frame and a see-through background,
that shows only what the board shows (the character and its animation, as big as fits).

It is drawn by the app itself with tkinter (the web page cannot be see-through in a window on Windows).
Drag it with the left mouse button, make it bigger or smaller with the wheel, close it with a double click
or a right click (or from the button in the app / the tray menu).
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

try:
    import tkinter as tk
    from PIL import Image, ImageTk
except Exception:  # noqa: BLE001 - no tkinter / Pillow: the page falls back to a browser pop-up
    tk = None

KEY = "#010203"                 # painted where the window must be see-through
MIN_SIZE, MAX_SIZE = 100, 900


class Pip:
    def __init__(self, app, log):
        self.app, self.log = app, log
        self.thread: threading.Thread | None = None
        self.stop = threading.Event()
        self.size = 170                 # starts small; the wheel makes it bigger
        self.pos: tuple | None = None
        self.sets: dict = {}            # character -> manifest + loaded strips
        self.cache: dict = {}           # (character, anim, size) -> frames ready to draw
        self.shown = None
        self.want = False               # should the window be on screen? (the window itself is made once and then only hidden)

    @property
    def available(self) -> bool:
        return tk is not None

    # Tk lives in ONE thread for the whole life of the app. Making a new Tk window in a new thread every time it was
    # opened again made Tcl crash the whole app (pictures of the old window thrown away by the wrong thread).
    def is_open(self) -> bool:
        return bool(self.want and self.thread and self.thread.is_alive())

    def open(self) -> bool:
        if not self.available:
            return False
        self.log.info("schermino: apro")
        self.want = True
        if not (self.thread and self.thread.is_alive()):
            self.thread = threading.Thread(target=self._run, daemon=True, name="pip")
            self.thread.start()
        return True

    def close(self) -> None:
        self.want = False

    # ---------- what to show ----------
    def _current(self):
        e = self.app.engine
        nt = e.now_theme if e.cfg["mode"] == "random_all" else None
        ch = (nt["ch"] if nt else e.cfg["character"]) or "clawd"
        p = e.current()                                   # the same reaction-then-loop logic the app window follows
        mn = p.get("mn") if e.cfg["look"].get("show_mn", True) else None   # the line under it, if «Scritte» is on
        return ch, p.get("anim") or "walking", p.get("at", 0), (str(mn)[:39] if mn else "")

    def _manifest(self, ch: str):
        if ch not in self.sets:
            from . import server
            try:
                m = server.sprite_manifest(ch)
            except Exception as ex:  # noqa: BLE001
                self.log.info("schermino: personaggio %s non leggibile (%s)", ch, ex)
                m = server.sprite_manifest("clawd")
            folder = server.set_folder(ch) if ch != "robot" else server.SPRITES_BUILTIN
            self.sets[ch] = (m, folder or server.SPRITES_BUILTIN)
        return self.sets[ch]

    def _frames(self, ch: str, anim: str, size: int):
        """The animation, every frame cropped to the box that holds all of them and scaled to fill the window."""
        key = (ch, anim, size)
        if key in self.cache:
            return self.cache[key]
        m, folder = self._manifest(ch)
        sprites = m.get("sprites", {})
        name = anim if anim in sprites else (m.get("fallback") if m.get("fallback") in sprites else "walking")
        e = sprites.get(name)
        if not e:
            return None
        from . import server
        url = str(e["url"])
        if url.startswith("/sprites/set/"):                          # a mascot of yours completed with a base character's animations
            path = Path(server.set_folder(url.split("/")[3]) or folder) / Path(url).name
        elif url.startswith("/sprites/builtin/"):
            path = server.SPRITES_BUILTIN / Path(url).name
        else:
            path = Path(folder) / Path(url).name
        im = Image.open(path).convert("RGBA")
        n = max(1, int(e.get("frames", 1)))
        if path.parent.name == "clawd":                              # Clawd's pictures are drawn 4 pixels per cell: back to one pixel per cell
            im = im.resize((im.width // 4, im.height // 4), Image.NEAREST)
        fw = im.width // n
        frames = [im.crop((i * fw, 0, (i + 1) * fw, im.height)) for i in range(n)]
        box = None
        for f in frames:
            b = f.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
            if b:
                box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
        box = box or (0, 0, fw, im.height)
        bw, bh = box[2] - box[0], box[3] - box[1]
        fit = min(size / bw, size / bh) * 0.96
        k = max(1, int(fit)) if fit >= 1 else fit                    # whole-number scale: every pixel the same size, nothing looks squashed
        out = [ImageTk.PhotoImage(f.crop(box).resize((max(1, round(bw * k)), max(1, round(bh * k))), Image.NEAREST)) for f in frames]
        res = (out, float(e.get("fps", 8)), bool(e.get("pingpong")), name, self._face_style(ch, m.get("meta", {}).get("face")) if name == "face" else None)
        if len(self.cache) > 60:
            self.cache.clear()
        self.cache[key] = res
        return res

    # ---------- the window ----------
    def _run(self) -> None:
        try:
            root = tk.Tk()
        except Exception as ex:  # noqa: BLE001
            self.log.warning("schermino: finestra non aperta (%s)", ex)
            return
        self.cache.clear()                  # pictures made for an earlier window do not exist in this one
        self._bg_key = None
        root.title("Schermino")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=KEY)
        try:
            root.attributes("-transparentcolor", KEY)
        except tk.TclError:
            pass
        cv = tk.Canvas(root, bg=KEY, highlightthickness=0, bd=0)
        cv.pack(fill="both", expand=True)
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        x, y = self.pos or (sw - self.size - 40, sh - self.size - 90)

        def place(w=None):
            s = self.size
            root.geometry(f"{s}x{s}+{int(x)}+{int(y)}")
        place()
        drag = {}
        state = {"key": None, "start": 0.0}

        def press(e):
            drag["x"], drag["y"] = e.x_root - root.winfo_x(), e.y_root - root.winfo_y()

        def move(e):
            nonlocal x, y
            x, y = e.x_root - drag.get("x", 0), e.y_root - drag.get("y", 0)
            self.pos = (x, y)
            root.geometry(f"+{int(x)}+{int(y)}")

        def wheel(e):
            self.size = max(MIN_SIZE, min(MAX_SIZE, int(self.size * (1.12 if e.delta > 0 else 1 / 1.12))))
            place()

        def shut(_e=None):
            self.want = False
            self.app.pip_closed()
        cv.bind("<ButtonPress-1>", press)
        cv.bind("<B1-Motion>", move)
        cv.bind("<MouseWheel>", wheel)
        cv.bind("<Double-Button-1>", shut)
        cv.bind("<Button-3>", shut)

        state["shown"] = True

        def tick():
            if not self.want:                                        # closed: the window is only hidden, never destroyed
                if state["shown"]:
                    root.withdraw(); cv.delete("all"); state["shown"] = False
                    self.log.info("schermino: chiuso")
                root.after(250, tick)
                return
            if not state["shown"]:
                place(); root.deiconify(); root.attributes("-topmost", True); state["shown"] = True
            try:
                ch, anim, at, mn = self._current()
                if anim == "black":                                  # the black between two animations: nothing on screen
                    cv.delete("all")
                    root.after(100, tick)
                    return
                cur = (ch, anim, at, self.size)
                if state["key"] != cur:
                    state["key"], state["start"] = cur, time.time()
                pic = int(self.size * 0.74) if mn else self.size        # with a line under it the picture leaves room
                data = self._frames(ch, anim, pic)
                cv.delete("all")
                if data:
                    frames, fps, pong, name, face = data
                    if name == "face" and face:
                        img = self._face_image(pic, face, time.time() - state["start"])
                        cv.create_image(self.size // 2, pic // 2, image=img)
                        cv.image = img
                    else:
                        k, n = int((time.time() - state["start"]) * fps), len(frames)
                        if pong and n > 2:                          # to the end and back instead of starting over
                            k %= 2 * n - 2
                            i = k if k < n else 2 * n - 2 - k
                        else:
                            i = k % n
                        cv.create_image(self.size // 2, pic // 2, image=frames[i])
                        cv.image = frames[i]                    # keep a reference or tk drops it
                if mn:                                               # the line, as on the board: a dark pill with a dot
                    fs = max(10, self.size // 14)                     # in pixels (a negative size), not points: Windows scaling
                    t = cv.create_text(self.size // 2 + fs // 2, pic + (self.size - pic) // 2, text=mn, fill="#faf9f5",
                                       font=("Segoe UI", -fs, "bold"), width=self.size - 2 * fs - 10, justify="center")
                    x0, y0, x1, y1 = cv.bbox(t)
                    r = min(14, (y1 - y0) // 2 + 4)
                    bx0, by0, bx1, by1 = x0 - fs - 6, y0 - 4, x1 + 8, y1 + 4
                    cv.create_polygon(bx0 + r, by0, bx1 - r, by0, bx1, by0, bx1, by0 + r, bx1, by1 - r, bx1, by1, bx1 - r, by1,
                                      bx0 + r, by1, bx0, by1, bx0, by1 - r, bx0, by0 + r, bx0, by0, smooth=True, fill="#1b1d1b")
                    d = max(3, fs // 3)
                    cy = (by0 + by1) // 2
                    cv.create_oval(bx0 + 7, cy - d, bx0 + 7 + 2 * d, cy + d, fill=self._accent(), outline="")
                    cv.tag_raise(t)
            except Exception as ex:  # noqa: BLE001 - a bad frame must not close the window
                self.log.info("schermino: %s", ex)
            root.after(40, tick)
        tick()
        try:
            root.mainloop()
        except Exception:  # noqa: BLE001
            pass
        # Tk pictures must be thrown away by the thread (and window) that made them: if the next window's thread did it,
        # Tk would bring the whole app down.
        cv.image = None
        self.cache.clear()
        self.thread = None
        self.log.info("schermino: chiuso")

    def _accent(self) -> str:
        try:
            v = self.app.cfg["look"]["palette"].get("accent") or "d97757"
            return "#" + str(v).lstrip("#")[:6]
        except Exception:  # noqa: BLE001
            return "#d97757"

    def _face_style(self, ch, face):
        """The character's own face colours; a mascot without them gets its most common body colour."""
        if face:
            return face
        try:
            m, folder = self._manifest(ch)
            e = m["sprites"]["walking"]
            im = Image.open(Path(folder) / Path(e["url"]).name).convert("RGBA")
            im = im.crop((0, 0, im.width // max(1, int(e.get("frames", 1))), im.height)).resize((32, 32))
            count: dict = {}
            for r, g, b, a in im.getdata():
                if a < 200 or (r * .3 + g * .59 + b * .11) < 60:
                    continue
                k = (r >> 4, g >> 4, b >> 4)
                count[k] = count.get(k, 0) + 1
            top = max(count, key=count.get) if count else (8, 9, 9)
            rgb = [v * 16 + 8 for v in top]
            bright = (rgb[0] * .3 + rgb[1] * .59 + rgb[2] * .11) > 128
            return {"bg": "#%02x%02x%02x" % tuple(rgb), "eye": "#2a2230" if bright else "#ffffff"}
        except Exception:  # noqa: BLE001
            return {"bg": "#8a8f98", "eye": "#222222"}

    def _face_image(self, size, face, t):
        """The "face" animation, the same as in the app: the whole picture is the face (with rounded corners) and only the
        little eyes are left. Drawn smooth at four times the size and scaled down, so the eyes have no notches."""
        from PIL import ImageColor, ImageDraw
        eye = ImageColor.getrgb(face.get("eye", "#222222"))
        bg = ImageColor.getrgb(face.get("bg", "#8a8f98"))              # the face-coloured plate, with the character's eyes
        lit = False
        pupil = ImageColor.getrgb(face["pupil"]) if face.get("pupil") else None
        key = (size, bg)
        if getattr(self, "_bg_key", None) != key:                       # the rounded face-coloured plate, hard edges (see-through outside)
            self._bg_key = key
            big = Image.new("L", (size * 4, size * 4), 0)
            ImageDraw.Draw(big).rounded_rectangle((0, 0, size * 4 - 1, size * 4 - 1), radius=int(size * 4 * 0.12), fill=255)
            mask = big.resize((size, size), Image.LANCZOS).point(lambda v: 255 if v > 127 else 0)
            plate = Image.new("RGBA", (size, size), bg + (255,))
            plate.putalpha(mask)
            self._bg_img = plate
        bp = t % 3.4                                                   # a blink every ~3.4 s
        close = 1 - abs(2 * ((bp - 3.2) / 0.2) - 1) if bp > 3.2 else 0
        gp = t % 6.5                                                   # glances left and right
        target = -1 if 2.2 < gp < 3.4 else 1 if 4.6 < gp < 5.8 else 0
        self._gx = getattr(self, "_gx", 0) + (target - getattr(self, "_gx", 0)) * 0.12
        u = float(size)
        sq = face.get("shape") == "square"
        ew = u * 0.2 if pupil else u * 0.15
        eh = u * 0.27 if pupil else (u * 0.15 if sq else u * 0.21)
        cx, cy, gap = u / 2 + self._gx * u * 0.05, u * 0.46, u * 0.46
        ss = 4 if size <= 500 else 2
        y0, y1 = int(cy - u * 0.2), int(cy + u * 0.2)                   # only the band with the eyes is redrawn
        layer = Image.new("RGB", (size * ss, (y1 - y0) * ss), bg)
        d = ImageDraw.Draw(layer)
        for side in (-1, 1):
            ex = cx + side * gap / 2
            hh = max(u * 0.012, eh * (1 - close * 0.92))
            box = [(ex - ew / 2) * ss, (cy - hh / 2 - y0) * ss, (ex + ew / 2) * ss, (cy + hh / 2 - y0) * ss]
            if sq:
                d.rectangle(box, fill=eye)
            else:
                d.rounded_rectangle(box, radius=min(ew, hh) / 2 * ss, fill=eye)
            if pupil and close < 0.5:
                r, px = u * 0.06 * ss, (ex + self._gx * ew * 0.2) * ss
                d.ellipse((px - r, (cy - y0) * ss - r, px + r, (cy - y0) * ss + r), fill=pupil)
            elif not pupil and not sq and not lit and close < 0.4:      # a sparkle in the eye
                r, sx, sy = ew * 0.13 * ss, (ex - ew * 0.2) * ss, (cy - hh * 0.22 - y0) * ss
                spark = tuple(int(c + (255 - c) * 0.9) for c in eye)
                d.ellipse((sx - r, sy - r, sx + r, sy + r), fill=spark)
        img = self._bg_img.copy()
        img.paste(layer.resize((size, y1 - y0), Image.LANCZOS), (0, y0))
        return ImageTk.PhotoImage(img)
