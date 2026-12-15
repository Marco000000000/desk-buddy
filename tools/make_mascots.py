"""Generate Desk Buddy's mascot sets: cats, dogs, penguins, ghosts, pandas (original pixel art, CC0).

Each set is a folder under deskbuddy/web/sprites/<set>/ with one horizontal PNG strip per
animation plus sprites.json (strips + a "meta" block: name, emoji, title, captions, button icons).
The same format is what you drop into %APPDATA%\\DeskBuddy\\mascots\\<name>\\ for your own mascot.

    python tools/make_mascots.py            # writes every set
    python tools/make_mascots.py dogs       # only one
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

S = 32
OUT = Path(__file__).resolve().parent.parent / "deskbuddy" / "web" / "sprites"

T = (0, 0, 0, 0)
INK = (60, 40, 50, 255)
WHITE = (255, 255, 255, 255)
PINK = (255, 140, 175, 255)
BLUSH = (255, 170, 190, 255)
MOUTH = (225, 80, 110, 255)
GREY = (196, 202, 216, 255)
GREY_D = (120, 126, 145, 255)
HEART = (255, 100, 140, 255)
ZZ = (120, 140, 220, 255)
WALL = (170, 130, 110, 255)
WALL_D = (130, 96, 80, 255)
SHADOW = (0, 0, 0, 40)
STAR = (255, 226, 90, 255)
ORANGE = (255, 160, 50, 255)
ORANGE_D = (205, 110, 30, 255)
GHOST = (249, 247, 255, 255)
GHOST_D = (172, 162, 214, 255)
BELLY = (255, 240, 220, 255)

# ---------- species ----------
CAT = dict(kind="body", fur=(255, 196, 128, 255), fur_d=(214, 140, 80, 255), body=(255, 196, 128, 255), belly=BELLY,
           limb=(255, 196, 128, 255), paw=BELLY, ears="point", ear_c=(255, 196, 128, 255), ear_in=PINK, muzzle=None,
           patch=None, nose="small", nose_c=PINK, whisk=True, stripes=True, tail="curl", blush=BLUSH)
DOG = dict(kind="body", fur=(222, 170, 110, 255), fur_d=(160, 110, 60, 255), body=(222, 170, 110, 255), belly=(255, 244, 226, 255),
           limb=(222, 170, 110, 255), paw=(255, 244, 226, 255), ears="floppy", ear_c=(150, 96, 52, 255), ear_in=None,
           muzzle="dog", patch=None, nose="dog", nose_c=INK, whisk=False, stripes=False, tail="wag", blush=BLUSH)
PENGUIN = dict(kind="body", fur=(50, 62, 92, 255), fur_d=(28, 36, 56, 255), body=(50, 62, 92, 255), belly=WHITE,
               limb=(50, 62, 92, 255), paw=ORANGE, ears=None, ear_c=None, ear_in=None, muzzle="penguin",
               patch=None, nose="beak", nose_c=ORANGE, whisk=False, stripes=False, tail=None, blush=(255, 170, 150, 255))
PANDA = dict(kind="body", fur=(250, 250, 250, 255), fur_d=(90, 90, 104, 255), body=(250, 250, 250, 255), belly=(250, 250, 250, 255),
             limb=(46, 46, 56, 255), paw=(46, 46, 56, 255), ears="round", ear_c=(46, 46, 56, 255), ear_in=None, muzzle=None,
             patch=(46, 46, 56, 255), nose="small", nose_c=INK, whisk=False, stripes=False, tail=None, blush=BLUSH)
# Chiaretta: a small girl, big head and little body; dark brown wavy hair down to the shoulders, brown eyes
SKIN, SKIN_D = (255, 214, 184, 255), (214, 156, 124, 255)
HAIR, HAIR_D = (52, 36, 32, 255), (30, 22, 20, 255)
JACKET, JACKET_D = (44, 44, 52, 255), (24, 24, 30, 255)
CHIARA = dict(kind="body", fur=SKIN, fur_d=SKIN_D, body=JACKET, belly=JACKET,
              limb=SKIN, paw=(244, 244, 246, 255), ears=None, ear_c=None, ear_in=None, muzzle=None, patch=None,
              nose="tiny", nose_c=(222, 150, 120, 255), whisk=False, stripes=False, tail=None, blush=(240, 150, 140, 255),
              hair=HAIR, hair_d=HAIR_D, eye=(110, 64, 36, 255), hand=SKIN, proud=True, glasses=(36, 30, 32, 255), chibi=True,
              tank=True, strap=(120, 78, 48, 255), jeans=(132, 172, 214, 255), jeans_d=(92, 130, 178, 255), cuff=(176, 206, 236, 255))
GHOSTSP = dict(kind="ghost", fur=GHOST, fur_d=GHOST_D, body=GHOST, belly=GHOST, limb=GHOST, paw=GHOST, ears=None,
               ear_c=None, ear_in=None, muzzle=None, patch=None, nose="ghost", nose_c=INK, whisk=False, stripes=False,
               tail=None, blush=BLUSH)


# Room above the drawing: the chibi heads (Chiaretta's big hair) go over the top of the usual canvases. With PAD_TOP > 0
# every canvas is that much taller and everything drawn on it moves down by the same amount (draw_on), so no scene
# has to change.
PAD_TOP = 0
_SHIFTED = ("line", "rectangle", "ellipse", "polygon", "point", "arc", "chord", "pieslice", "rounded_rectangle", "text")


def _shift(xy, dy):
    if isinstance(xy, (list, tuple)) and xy and isinstance(xy[0], (list, tuple)):
        return [(q[0], q[1] + dy) for q in xy]
    return [v + dy if i % 2 else v for i, v in enumerate(xy)]


class _Shifted:
    def __init__(self, d, dy):
        self._d, self._dy, self.im = d, dy, d.im

    def __getattr__(self, k):
        f = getattr(self._d, k)
        if k not in _SHIFTED:
            return f
        return lambda xy, *a, **kw: f(_shift(xy, self._dy), *a, **kw)


def draw_on(im):
    d = ImageDraw.Draw(im)
    return _Shifted(d, PAD_TOP) if PAD_TOP else d


def new(w: int = S, h: int = S):
    im = Image.new("RGBA", (w, h + PAD_TOP), T)
    return im, draw_on(im)


def px(d, x, y, c):
    W, H = d.im.size
    if 0 <= x < W and 0 <= y < H:
        d.point((int(x), int(y)), fill=c)


def heart(d, x, y, c=HEART):
    return                                      # no hearts anywhere (the owner's choice): the calls stay, nothing is drawn
    for dx, dy in [(1, 0), (3, 0), (0, 1), (1, 1), (2, 1), (3, 1), (4, 1), (1, 2), (2, 2), (3, 2), (2, 3)]:
        px(d, x + dx, y + dy, c)


def zed(d, x, y, c=ZZ):
    for dx, dy in [(0, 0), (1, 0), (2, 0), (1, 1), (0, 2), (1, 2), (2, 2)]:
        px(d, x + dx, y + dy, c)


def sparkle(d, x, y):
    for dx, dy in [(1, 0), (0, 1), (1, 1), (2, 1), (1, 2)]:
        px(d, x + dx, y + dy, STAR)


def eyes(d, hx, y, kind, look=0, dx=5, ink=INK):
    for x in (hx - dx + look, hx + dx - 1 + look):
        if kind == "open":
            d.rectangle((x, y, x + 1, y + 2), fill=ink)
            px(d, x, y, WHITE if ink == INK else INK)
        elif kind == "happy":
            for ox, oy in [(-1, 2), (0, 1), (1, 1), (2, 2)]:
                px(d, x + ox, y + oy, ink)
        else:
            for ox in (-1, 0, 1, 2):
                px(d, x + ox, y + 1, ink)



# ---------- Chiaretta: chibi head (big head, big eyes with glasses, dark wavy hair to the shoulders) ----------
LASH = (40, 26, 22, 255)
IRIS_L = (196, 128, 70, 255)


def chibi_head(d, hx, by, sp, kind="open", mouth="w", look=0):
    hair, hd, skin, skd = sp["hair"], sp["hair_d"], sp["fur"], sp["fur_d"]
    d.ellipse((hx - 11, by - 27, hx + 11, by - 9), fill=hair)                    # the hair behind (fits under the frame's top)
    for side in (-1, 1):                                                        # wavy locks down to the shoulders
        x0 = hx + side * 9
        d.rectangle((min(x0, x0 + side * 3), by - 20, max(x0, x0 + side * 3), by - 7), fill=hair)
        for k, yy in enumerate(range(by - 18, by - 6, 3)):
            px(d, x0 + side * (3 + (k % 2)), yy, hd); px(d, x0 + side * (3 + (k % 2)), yy + 1, hd)
        px(d, x0 + side, by - 6, hair); px(d, x0 + side * 2, by - 6, hd)
    d.ellipse((hx - 8, by - 25, hx + 8, by - 9), fill=skin)                      # the face
    d.polygon([(hx - 9, by - 26), (hx + 9, by - 26), (hx + 9, by - 19), (hx + 6, by - 22), (hx + 2, by - 23),
               (hx - 2, by - 24), (hx - 6, by - 23), (hx - 9, by - 20)], fill=hair)   # fringe swept to one side
    d.line((hx - 3, by - 27, hx - 4, by - 25), fill=hd)                         # the parting
    px(d, hx + 3, by - 25, (92, 70, 66, 255)); px(d, hx + 4, by - 25, (92, 70, 66, 255))   # a shine
    ey = by - 20
    for x0 in (hx - 6 + look, hx + 3 + look):                                   # big eyes
        if kind == "open":
            d.rectangle((x0, ey, x0 + 2, ey + 3), fill=sp["eye"])
            d.line((x0 - 1, ey - 1, x0 + 3, ey - 1), fill=LASH)                 # the lash line
            px(d, x0, ey, WHITE); px(d, x0 + 1, ey + 3, IRIS_L)
        elif kind == "happy":
            for ox, oy in ((-1, 2), (0, 1), (1, 0), (2, 1), (3, 2)):
                px(d, x0 + ox, ey + oy, LASH)
        else:
            d.line((x0 - 1, ey + 2, x0 + 3, ey + 2), fill=LASH)
        d.ellipse((x0 - 3, ey - 3, x0 + 5, ey + 5), outline=sp["glasses"])    # her round glasses, big
    d.line((hx - 1 + look, ey, hx + 0 + look, ey), fill=sp["glasses"])
    for ox in (-8, -7, 7, 8):                                                   # cheeks
        px(d, hx + ox + look, by - 14, sp["blush"])
    if mouth == "w":                                                            # a small smile
        px(d, hx - 1 + look, by - 13, LASH); px(d, hx + look, by - 12, LASH); px(d, hx + 1 + look, by - 13, LASH)
    else:
        d.rectangle((hx + look, by - 13, hx + 1 + look, by - 12), fill=MOUTH)


CHIBI_LIFT = 3                                   # her head sits higher: a thin body with long legs under it


def chibi_body(d, cx, by, sp, arm_r=None, arm_l=None, paws=(0, 0)):
    """A thin, lanky body under the big head (like Street Football's kids): narrow black tank top, thin bare arms,
    long thin legs in light jeans rolled up, white sneakers."""
    top = (34, 32, 38, 255)
    lp, rp = paws
    d.rectangle((cx - 4, by - 1 - lp, cx - 1, by - lp), fill=sp["paw"])          # sneakers
    d.rectangle((cx + 1, by - 1 - rp, cx + 4, by - rp), fill=sp["paw"])
    d.rectangle((cx - 3, by - 8, cx - 1, by - 2 - lp), fill=sp["jeans"])         # long thin legs
    d.rectangle((cx + 1, by - 8, cx + 3, by - 2 - rp), fill=sp["jeans"])
    d.line((cx - 3, by - 2 - lp, cx - 1, by - 2 - lp), fill=sp["cuff"])          # rolled up
    d.line((cx + 1, by - 2 - rp, cx + 3, by - 2 - rp), fill=sp["cuff"])
    d.rectangle((cx - 3, by - 13, cx + 3, by - 8), fill=top)                     # narrow tank top
    d.line((cx - 2, by - 13, cx + 1, by - 9), fill=sp["strap"])                  # backpack strap
    for sx, arm in ((1, arm_r), (-1, arm_l)):                                    # thin bare arms
        if arm == -1:                                                           # this one is busy elsewhere
            continue
        x = cx + sx * 4
        if arm and arm >= 5:                                                     # raised (waving, cheering)
            d.line((x, by - 12, x + sx, by - 17), fill=sp["fur"])
        else:
            d.line((x, by - 12, x + sx, by - 7), fill=sp["fur"])


def outline(im, color=(28, 20, 22, 255)):
    """A dark line all around (the chibi pixel-art look): every empty pixel next to a full one."""
    src = im.load()
    w, h = im.size
    out = im.copy()
    o = out.load()
    for y in range(h):
        for x in range(w):
            if src[x, y][3] > 40:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                xx, yy = x + dx, y + dy
                if 0 <= xx < w and 0 <= yy < h and src[xx, yy][3] > 40:
                    o[x, y] = color
                    break
    return out

# ---------- head ----------
def head(d, hx, by, sp, kind="open", mouth="w", look=0):
    if sp.get("chibi"):
        chibi_head(d, hx, by, sp, kind, mouth, look)
        return
    if sp["kind"] == "ghost":
        ghost_head(d, hx, by, kind, mouth, look)
        return
    fur, fd = sp["fur"], sp["fur_d"]
    e = sp["ears"]
    if e == "point":
        for pts in ([(hx - 9, by - 17), (hx - 8, by - 28), (hx - 2, by - 23)], [(hx + 9, by - 17), (hx + 8, by - 28), (hx + 2, by - 23)]):
            d.polygon(pts, fill=fur, outline=fd)
        d.polygon([(hx - 7, by - 19), (hx - 7, by - 25), (hx - 4, by - 22)], fill=sp["ear_in"])
        d.polygon([(hx + 7, by - 19), (hx + 7, by - 25), (hx + 4, by - 22)], fill=sp["ear_in"])
    elif e == "floppy":
        d.ellipse((hx - 13, by - 25, hx - 6, by - 11), fill=sp["ear_c"], outline=fd)
        d.ellipse((hx + 6, by - 25, hx + 13, by - 11), fill=sp["ear_c"], outline=fd)
    elif e == "round":
        d.ellipse((hx - 11, by - 29, hx - 5, by - 23), fill=sp["ear_c"])
        d.ellipse((hx + 5, by - 29, hx + 11, by - 23), fill=sp["ear_c"])
    hair, hd = sp.get("hair"), sp.get("hair_d")
    adult = bool(sp.get("proud"))
    if hair and adult:                                                               # grown up: smaller head, hair on the shoulders
        d.ellipse((hx - 10, by - 28, hx + 10, by - 11), fill=hair, outline=hd)
        for side in (-1, 1):
            x0 = hx + side * 7
            d.rectangle((min(x0, x0 + side * 3), by - 19, max(x0, x0 + side * 3), by - 9), fill=hair)
            for k, yy in enumerate(range(by - 18, by - 8, 3)):                       # wavy ends
                xx = x0 + side * (3 + (k % 2))
                px(d, xx, yy, hd); px(d, xx, yy + 1, hd)
            px(d, x0 + side, by - 8, hd)
    elif hair:
        d.ellipse((hx - 11, by - 28, hx + 11, by - 8), fill=hair, outline=hd)        # the volume of the hair
        for side in (-1, 1):                                                         # locks down to the shoulders
            x0 = hx + side * 8
            d.rectangle((min(x0, x0 + side * 3), by - 18, max(x0, x0 + side * 3), by - 5), fill=hair)
            for k, yy in enumerate(range(by - 16, by - 4, 3)):                       # wavy edge
                xx = x0 + side * (3 + (k % 2))
                px(d, xx, yy, hd); px(d, xx, yy + 1, hd)
            px(d, x0 + side * 1, by - 4, hd); px(d, x0 + side * 2, by - 4, hair)
    face_box = (hx - 9, by - 25, hx + 9, by - 9) if not hair else (hx - 7, by - 25, hx + 7, by - 11) if adult else (hx - 8, by - 23, hx + 8, by - 8)
    d.ellipse(face_box, fill=fur, outline=fd)
    if hair:                                                                         # the fringe, a little wavy
        if sp.get("proud"):                                                       # parted on one side, swept across
            d.polygon([(hx - 8, by - 28), (hx + 8, by - 28), (hx + 8, by - 21), (hx + 5, by - 23), (hx + 1, by - 24),
                       (hx - 4, by - 24), (hx - 8, by - 23)], fill=hair)
            d.line((hx - 3, by - 28, hx - 4, by - 25), fill=hd)                     # the parting
        else:
            d.chord((hx - 9, by - 28, hx + 9, by - 12), 180, 360, fill=hair)
            for x in range(hx - 7, hx + 8, 3):
                px(d, x, by - 20, hair); px(d, x + 1, by - 19, hair)
        px(d, hx - 2, by - 25, (130, 86, 60, 255)); px(d, hx - 1, by - 25, (130, 86, 60, 255))   # a shine on the hair
    if sp["muzzle"] == "dog":
        d.ellipse((hx - 5 + look, by - 17, hx + 5 + look, by - 9), fill=BELLY)
    elif sp["muzzle"] == "penguin":
        d.ellipse((hx - 7, by - 23, hx + 7, by - 10), fill=WHITE)
    if sp["stripes"]:
        for x in (hx - 2, hx, hx + 2):
            px(d, x, by - 24, fd)
        px(d, hx, by - 23, fd)
    ink = INK
    if sp["patch"]:
        for x in (hx - 5, hx + 4):
            d.ellipse((x - 2, by - 20, x + 3, by - 14), fill=sp["patch"])
        ink = WHITE
    if sp.get("eye"):
        ink = sp["eye"]
    ey = by - 20 if hair and sp.get("proud") else by - 17 if hair else by - 18
    eyes(d, hx, ey, kind, look, ink=ink)
    if sp.get("glasses"):                                                  # thin dark frames, a bridge between them
        g = sp["glasses"]
        for x in (hx - 5 + look, hx + 4 + look):
            d.rectangle((x - 2, ey - 1, x + 3, ey + 3), outline=g)
        d.line((hx - 1 + look, ey, hx + 1 + look, ey), fill=g)
    hx += look                               # nose, mouth and cheeks go with the eyes (else the face looks out of step)
    n = sp["nose"]
    if n == "tiny":
        px(d, hx, by - 16 if sp.get("proud") else by - 14, sp["nose_c"])
    elif n == "small":
        px(d, hx - 1, by - 14, sp["nose_c"]); px(d, hx, by - 14, sp["nose_c"])
    elif n == "dog":
        d.rectangle((hx - 2, by - 15, hx + 1, by - 14), fill=INK)
    elif n == "beak":
        d.rectangle((hx - 2, by - 15, hx + 2, by - 15), fill=ORANGE)          # a small beak, wider than tall
        d.rectangle((hx - 1, by - 14, hx + 1, by - 14), fill=ORANGE)
        px(d, hx, by - 13, ORANGE_D)
    if sp.get("proud") and kind == "open":                                 # eyebrows, a little raised on one side: sure of herself
        for x0, dy in ((hx - 6, 0), (hx + 3, -1)):
            d.line((x0, by - 22 + dy, x0 + 3, by - 23 + dy), fill=sp["hair_d"])
    if sp.get("proud") and mouth == "w":                                   # a half smile
        for ox, oy in [(-2, -14), (-1, -13), (0, -13), (1, -13), (2, -14), (3, -15)]:
            px(d, hx + ox, by + oy, (150, 70, 70, 255))
        n = "proud"
    if n != "beak" and n != "ghost" and n != "proud" and not sp.get("proud"):
        if mouth == "w":
            for ox, oy in [(-2, -12), (-1, -11), (0, -11), (1, -12)]:
                px(d, hx + ox, by + oy, INK)
        else:
            d.rectangle((hx - 1, by - 12, hx, by - 10 if n == "dog" else by - 11), fill=MOUTH)
    if sp.get("proud") and mouth != "w":                                   # an open mouth, on her (smaller, higher) face
        d.rectangle((hx - 1, by - 14, hx, by - 13), fill=MOUTH)
    if n == "ghost":
        if mouth == "w":
            for ox in (-1, 0):
                px(d, hx + ox, by - 12, INK)
        else:
            d.ellipse((hx - 1, by - 13, hx, by - 11), fill=INK)
    if sp["blush"] and n != "beak" or n == "beak":
        for ox in (-8, -7, 6, 7):
            px(d, hx + ox, by - 14, sp["blush"])
    if sp["whisk"]:
        d.line((hx - 12, by - 15, hx - 10, by - 15), fill=GREY_D)
        d.line((hx - 12, by - 12, hx - 10, by - 13), fill=GREY_D)
        d.line((hx + 10, by - 15, hx + 12, by - 15), fill=GREY_D)
        d.line((hx + 10, by - 13, hx + 12, by - 12), fill=GREY_D)


# ---------- whole character ----------
# ---------- the ghost: one white shape like the 👻 emoji (dome, scalloped hem, little arms, big black eyes) ----------
GH_INK = (34, 28, 46, 255)


def blob(d, shapes, fill, outline):
    """Several ellipses / rectangles drawn as ONE shape with a single outline (no seams inside)."""
    for kind, (x0, y0, x1, y1) in shapes:
        (d.ellipse if kind == "e" else d.rectangle)((x0 - 1, y0 - 1, x1 + 1, y1 + 1), fill=outline)
    for kind, box in shapes:
        (d.ellipse if kind == "e" else d.rectangle)(box, fill=fill)


def ghost_face(d, hx, yh, kind="open", mouth="w", look=0):
    """Tall black oval eyes, a small oval mouth and rosy cheeks. yh = baseline of the head (dome top = yh - 25)."""
    for x in (hx - 4 + look, hx + 2 + look):
        if kind == "open":
            d.ellipse((x, yh - 19, x + 2, yh - 13), fill=GH_INK)
            px(d, x, yh - 18, WHITE)
        elif kind == "happy":
            for ox, oy in ((-1, -13), (0, -14), (1, -14), (2, -13)):
                px(d, x + ox, yh + oy, GH_INK)
        else:
            for ox in (-1, 0, 1, 2):
                px(d, x + ox, yh - 15, GH_INK)
    if mouth == "o":
        d.ellipse((hx - 1, yh - 11, hx + 1, yh - 7), fill=GH_INK)
    else:
        d.ellipse((hx - 1, yh - 10, hx, yh - 8), fill=GH_INK)
    for ox in (-7, -6, 5, 6):
        px(d, hx + ox, yh - 12, BLUSH)


def ghost_head(d, hx, yh, kind="open", mouth="w", look=0):
    """Only the top of the ghost (peeking out of a car, a boat, from behind a wall)."""
    blob(d, [("e", (hx - 8, yh - 25, hx + 8, yh - 9)), ("r", (hx - 8, yh - 17, hx + 8, yh - 3))], GHOST, GHOST_D)
    ghost_face(d, hx, yh, kind, mouth, look)


def ghost_body(d, cx, by, sp, tail, arm_r, arm_l, extra=None):
    """The whole ghost: taller than wide, like the emoji. Its head baseline is by - 2 (dome top = by - 27)."""
    ar = 0 if arm_r is None else arm_r
    al = 0 if arm_l is None else arm_l
    shapes = [("e", (cx - 8, by - 27, cx + 8, by - 11)), ("r", (cx - 8, by - 19, cx + 8, by - 3))]
    for i, x0 in enumerate((cx - 8, cx - 4, cx, cx + 4)):                      # the scalloped hem, rippling
        off = round(1.4 * math.sin(tail + i * 1.7))
        shapes.append(("e", (x0, by - 5 + off, x0 + 4, by + off)))
    shapes.append(("e", (cx + 7, by - 19 - ar, cx + 12, by - 12 - ar // 2)))   # little arms out to the sides
    shapes.append(("e", (cx - 12, by - 19 - al, cx - 7, by - 12 - al // 2)))
    shapes += extra or []                                                         # e.g. its own arm stretched out to point
    blob(d, shapes, GHOST, GHOST_D)


def char(d, cx, by, sp, kind="open", mouth="w", arm_r=None, arm_l=None, tail=0.0, tilt=0, paws=(0, 0), look=0, extra=None):
    if sp["kind"] == "ghost":
        ghost_body(d, cx, by, sp, tail, arm_r, arm_l, extra)
        ghost_face(d, cx + tilt, by - 2, kind, mouth, look)
        return
    if sp.get("chibi"):
        chibi_body(d, cx, by, sp, arm_r, arm_l, paws)
        head(d, cx + tilt, by - CHIBI_LIFT, sp, kind, mouth, look)
        return
    fd = sp["fur_d"]
    if sp["tail"] == "curl":
        pts = []
        for i in range(10):                  # a wave runs up the tail: the tip moves most, the base not at all
            amp = 3.2 * i / 9
            pts.append((cx + 7 + i * 0.35 + amp * math.sin(tail - i * 0.7), by - 3 - i))
        d.line(pts, fill=fd, width=2)
    elif sp["tail"] == "wag":
        w = round(2.5 * math.sin(tail * 1.8))
        d.line((cx + 7, by - 5, cx + 10 + w, by - 11), fill=fd, width=3)
    d.ellipse((cx - 7, by - 14, cx + 7, by), fill=sp["body"], outline=fd if not sp.get("dress") else sp["dress"])
    if sp.get("dress"):
        d.polygon([(cx - 8, by - 2), (cx + 8, by - 2), (cx + 6, by - 7), (cx - 6, by - 7)], fill=sp["dress"])
    if sp.get("tee"):                                                   # the open jacket: a red tee in the middle, lapels
        d.rectangle((cx - 2, by - 12, cx + 1, by - 6), fill=sp["tee"])
        d.line((cx - 3, by - 12, cx - 3, by - 6), fill=sp["jacket"])
        d.line((cx + 2, by - 12, cx + 2, by - 6), fill=sp["jacket"])
        px(d, cx - 5, by - 9, (170, 170, 182, 255))                      # a zip tab, a stud on the collar
        px(d, cx + 4, by - 11, (210, 210, 220, 255))
    if sp.get("tank"):                                                  # black tank top: bare shoulders, the backpack strap
        for sx in (-1, 1):
            d.rectangle((cx + sx * 6 - (1 if sx > 0 else 0), by - 12, cx + sx * 6 + (0 if sx > 0 else 1), by - 10), fill=sp["fur"])
        d.line((cx - 5, by - 12, cx - 2, by - 6), fill=sp["strap"])
    if sp.get("jeans") and sp.get("cuff"):                              # wide light-blue jeans, rolled up at the bottom
        d.rectangle((cx - 7, by - 6, cx + 6, by - 1), fill=sp["jeans"])
        d.line((cx, by - 5, cx, by - 2), fill=sp["jeans_d"])
        d.line((cx - 7, by - 2, cx + 6, by - 2), fill=sp["cuff"])
    elif sp.get("jeans"):                                               # jeans: two legs, a seam in the middle, a belt
        d.rectangle((cx - 6, by - 5, cx + 5, by - 1), fill=sp["jeans"])
        d.line((cx, by - 4, cx, by - 1), fill=sp["jeans_d"])
        d.line((cx - 6, by - 5, cx + 5, by - 5), fill=(30, 26, 30, 255))
        px(d, cx - 1, by - 5, (220, 190, 90, 255))                       # the buckle
    if sp["muzzle"] == "penguin":
        d.ellipse((cx - 6, by - 13, cx + 6, by - 1), fill=WHITE)
    elif not (sp.get("tee") or sp.get("tank")):                         # (Chiaretta: her clothes, no belly)
        d.ellipse((cx - 4, by - 10, cx + 4, by - 1), fill=sp["belly"])
    if arm_r is not None:
        d.ellipse((cx + 6, by - 13 - arm_r, cx + 9, by - 6 - arm_r // 2), fill=sp["limb"], outline=fd)
    if arm_l is not None:
        d.ellipse((cx - 9, by - 13 - arm_l, cx - 6, by - 6 - arm_l // 2), fill=sp["limb"], outline=fd)
    head(d, cx + tilt, by, sp, kind, mouth, look)
    lp, rp = paws
    if sp["muzzle"] == "penguin":   # flat orange feet
        d.ellipse((cx - 7, by - 2 - lp, cx - 1, by - lp), fill=ORANGE, outline=ORANGE_D)
        d.ellipse((cx + 1, by - 2 - rp, cx + 7, by - rp), fill=ORANGE, outline=ORANGE_D)
    else:
        if sp.get("jeans"):                                                       # boots
            d.rectangle((cx - 6, by - 1 - lp, cx - 2, by - lp), fill=sp["paw"])
            d.rectangle((cx + 1, by - 1 - rp, cx + 5, by - rp), fill=sp["paw"])
        else:
            d.ellipse((cx - 6, by - 3 - lp, cx - 2, by - lp), fill=sp["paw"], outline=fd)
            d.ellipse((cx + 2, by - 3 - rp, cx + 6, by - rp), fill=sp["paw"], outline=fd)


def sheet(frames):
    fw, fh = frames[0].size
    out = Image.new("RGBA", (fw * len(frames), fh), T)
    for i, f in enumerate(frames):
        out.paste(f, (i * fw, 0))
    return out


# ---------- animations ----------
def walking(sp):
    fr = []
    for i in range(8):
        im, d = new()
        sway = round(2 * math.sin(2 * math.pi * i / 8))
        l, r = (2, 0) if i % 4 < 2 else (0, 2)
        char(d, 16 + sway, 30 - (i % 2), sp, "open", tail=i * 0.8, tilt=-sway // 2, paws=(l, r), look=sway // 2)
        fr.append(im)
    return fr


def waving(sp):
    fr = []
    for i in range(6):
        im, d = new()
        char(d, 14, 30, sp, "happy" if i % 3 else "open", "o" if i % 3 == 0 else "w", arm_r=[9, 6, 9, 6, 9, 6][i], tail=i * 0.9)
        if i >= 3:
            heart(d, 25, 4 - (i - 3))
        fr.append(im)
    return fr


def jumping(sp, happy=False):
    n = 8 if happy else 10
    fr = []
    for i in range(n):
        im, d = new()
        h = round(3 * math.sin(math.pi * i / (n - 1)))
        if h > 0:
            d.ellipse((10, 30, 22, 31), fill=SHADOW)
        up = 6 if h > 1 else None
        char(d, 16, 31 - h, sp, "happy" if h > 1 else "open", "o" if h > 1 else "w", arm_r=up, arm_l=up, tail=i * 0.7,
             paws=(0, 0) if h == 0 else (1, 1))
        if happy and i in (3, 4, 5):
            heart(d, 3, 6 - (i - 3) * 2)
            heart(d, 25, 3 - (i - 3))
        fr.append(im)
    return fr


def dancing(sp):
    fr = []
    for i in range(8):
        im, d = new()
        tilt = [-2, -1, 1, 2, 1, -1, -2, -1][i]
        char(d, 16 + tilt, 30 - (i % 2), sp, "happy", "o" if i % 4 == 0 else "w",
             arm_r=8 if i % 2 == 0 else 3, arm_l=3 if i % 2 == 0 else 8, tail=i * 1.1, tilt=tilt)
        if i % 4 == 1:
            sparkle(d, 3, 8)
        if i % 4 == 3:
            heart(d, 25, 6)
        fr.append(im)
    return fr


def laptop(sp):
    if sp.get("chibi"):
        return chibi_laptop(sp)
    """Working at the computer, like Clawd does: the character stands on the left, a laptop appears on the floor to its
    right (seen from the side, screen open towards it), it turns, crouches a little and types, the screen flickering."""
    fr = []
    LAP, LAP_D, GLOW = (176, 182, 198, 255), (110, 116, 134, 255), (160, 210, 255, 255)
    for i in range(12):
        im, d = new(38, 32)
        cx, by = 13, 30
        lx = 20                                                   # the laptop, on the floor right next to it
        if i < 2:                                                 # standing, a blink, no laptop yet
            char(d, cx, by, sp, "closed" if i == 1 else "open", "w", tail=i * 0.6)
        elif i < 4:                                               # the laptop is there: it turns towards it
            char(d, cx, by, sp, "open", "w", tail=i * 0.6, tilt=1, look=1)
        else:                                                     # crouched a little, typing
            char(d, cx, by + 1, sp, "happy" if i in (7, 8) else "open", "w", tail=i * 0.6, tilt=1, look=1,
                 arm_r=-1 if sp.get("chibi") else None)
        if i >= 2:
            d.line((lx, by - 1, lx + 9, by - 1), fill=LAP_D, width=2)                   # the base and keyboard
            d.line((lx + 9, by - 1, lx + 13, by - 10), fill=LAP_D, width=2)             # the screen, open towards it
            if i >= 4 and i % 2 == 0:
                px(d, lx + 11, by - 6, GLOW); px(d, lx + 12, by - 8, GLOW)              # it flickers as it types
        if i >= 4:                                                # the arm reaching the keyboard, tapping
            tap = (i % 2) * 2
            sx, sy = cx + 5, by - 9
            ex, ey = lx + 2 + tap, by - 3
            if sp.get("chibi"):
                d.line((sx, sy, ex, ey), fill=sp["fur"])
                d.rectangle((ex, ey, ex + 1, ey + 1), fill=sp["fur"])
            else:
                dark = sum(sp["limb"][:3]) / 3 <= 110
                d.line((sx, sy, ex, ey), fill=sp["fur_d"], width=4)
                d.line((sx, sy, ex, ey), fill=sp["limb"], width=2)
                hand = sp.get("hand") or (sp["paw"] if not dark else (246, 246, 246, 255))
                d.ellipse((ex - 1, ey - 1, ex + 2, ey + 2), fill=hand, outline=sp["fur_d"])
        if i == 9:
            sparkle(d, 33, 6)
        fr.append(im)
    return fr


CHAIR, CHAIR_D, CHAIR_METAL, CHAIR_WHEEL = (58, 58, 70, 255), (36, 36, 46, 255), (150, 154, 168, 255), (24, 24, 30, 255)


def chibi_on_chair(d, sp, br=0):
    """Chiaretta sitting on her swivel office chair with her knees pulled up (the chair and her legs; no arms, no head)."""
    top = (34, 32, 38, 255)
    d.rounded_rectangle((4, 12, 9, 31), radius=2, fill=CHAIR, outline=CHAIR_D)    # backrest
    d.line((9, 27, 10, 30), fill=CHAIR_D, width=2)
    d.rounded_rectangle((6, 30, 38, 33), radius=1, fill=CHAIR, outline=CHAIR_D)   # seat
    d.rectangle((18, 34, 20, 34), fill=CHAIR_METAL)                               # gas lift
    d.line((9, 35, 30, 35), fill=CHAIR_D, width=1)                                # five-star base
    for wx in (9, 19, 29):
        d.ellipse((wx - 1, 35, wx + 1, 36), fill=CHAIR_WHEEL)                     # wheels
    d.rectangle((11, 20 + br, 17, 30), fill=top)                                  # tank top, leaning on the backrest
    d.line((12, 20 + br, 16, 28), fill=sp["strap"])
    d.polygon([(12, 26), (28, 18), (31, 20), (15, 30)], fill=sp["jeans"])         # thigh, up to the knee
    d.polygon([(28, 19), (32, 18), (35, 28), (31, 29)], fill=sp["jeans"])         # shin, down to the seat
    d.line((30, 21, 32, 27), fill=sp["jeans_d"])                                   # the crease behind the knee
    d.line((31, 28, 34, 27), fill=sp["cuff"])
    d.rectangle((31, 29, 37, 30), fill=sp["paw"])                                 # sneakers on the seat


def chibi_sleep(sp):
    """Chiaretta asleep sitting on her swivel office chair: knees pulled up to her chest, arms around them,
    feet on the seat, head resting, breathing slowly. Upright, not lying down."""
    fr = []
    skin = sp["fur"]
    for i in range(8):
        im, d = new(40, 37)
        br = 1 if i in (2, 3, 4, 5) else 0
        chibi_on_chair(d, sp, br)
        d.line((16, 23 + br, 28, 23), fill=skin, width=2)                           # the arm round the legs...
        d.rectangle((28, 22, 30, 24), fill=skin)                                    # ...the hand on the shin
        chibi_head(d, 13, 28 + br, sp, "closed", "w", 0)                            # the head, resting
        for k in range(3):
            ph = (i + k * 3) % 8
            y = 10 - ph
            if y > -2 and ph < 7:
                zed(d, 28 + k * 3 - ph // 3, y)
        fr.append(im)
    return fr


def chibi_laptop(sp):
    """Chiaretta working the way she sleeps: on her swivel chair, knees up, the laptop resting on her knees, typing."""
    fr = []
    skin = sp["fur"]
    LAP, LAP_D, GLOW = (176, 182, 198, 255), (110, 116, 134, 255), (160, 210, 255, 255)
    for i in range(10):
        im, d = new(40, 37)
        chibi_on_chair(d, sp)
        d.line((20, 17, 31, 17), fill=LAP_D, width=2)                               # the laptop on her knees: keyboard...
        d.line((31, 17, 34, 7), fill=LAP_D, width=2)                                # ...and the screen, open towards her
        if i % 2 == 0:
            px(d, 32, 13, GLOW); px(d, 33, 10, GLOW)                                 # the screen flickers as she types
        chibi_head(d, 13, 28, sp, "happy" if i in (6, 7) else "open", "w", 1)       # looking at the screen
        down = i % 2 == 0                                                            # one hand, the right, typing
        ex, ey = (24, 16) if down else (23, 13)                                      # (after the head: hair behind)
        d.line((16, 21, ex, ey), fill=skin, width=2)                                 # the forearm, from her lap
        d.rectangle((ex, ey, ex + 1, ey + 1), fill=skin)                             # the fingers: down on a key, or up
        if i == 7:
            sparkle(d, 36, 4)
        fr.append(im)
    return fr


def sleep(sp):
    if sp.get("chibi"):
        return chibi_sleep(sp)
    fr = []
    ghost = sp["kind"] == "ghost"
    for i in range(8):
        im, d = new()
        br = 1 if i in (2, 3, 4, 5) else 0
        fd = sp["fur_d"]
        if ghost:   # a sleepy ghost floating sideways
            bob = [0, 0, 1, 1, 1, 1, 0, 0][i]
            shapes = [("e", (4, 12 + bob, 24, 28 + bob)), ("r", (14, 12 + bob, 26, 28 + bob))]
            for k in range(3):                                           # the hem, on the right side
                shapes.append(("e", (23, 12 + bob + k * 5, 29, 18 + bob + k * 5)))
            shapes.append(("e", (6, 24 + bob, 12, 30 + bob)))              # a little arm tucked under the cheek
            blob(d, shapes, GHOST, GHOST_D)
            for x in (8, 14):                                              # closed eyes
                d.line((x, 19 + bob, x + 3, 19 + bob), fill=GH_INK)
            d.ellipse((11, 22 + bob, 12, 23 + bob), fill=GH_INK)
            for ox in (5, 6, 16, 17):
                px(d, ox, 22 + bob, BLUSH)
        else:
            d.ellipse((6, 17 - br, 29, 30), fill=sp["body"], outline=fd)
            d.ellipse((10, 22, 24, 30), fill=sp["belly"] if sp["muzzle"] != "penguin" else WHITE)
            if sp["tail"]:
                d.arc((4, 22, 24, 33), 20, 170, fill=fd, width=2)
            e = sp["ears"]
            if e == "point":
                d.polygon([(3, 19), (4, 12), (9, 17)], fill=sp["fur"], outline=fd)
                d.polygon([(14, 19), (13, 12), (9, 17)], fill=sp["fur"], outline=fd)
            elif e == "floppy":
                d.ellipse((-1, 17, 5, 29), fill=sp["ear_c"], outline=fd)
                d.ellipse((13, 17, 19, 29), fill=sp["ear_c"], outline=fd)
            elif e == "round":
                d.ellipse((2, 12, 7, 17), fill=sp["ear_c"])
                d.ellipse((11, 12, 16, 17), fill=sp["ear_c"])
            if sp.get("hair"):                                           # hair spread on the pillow
                d.ellipse((0, 13, 19, 31), fill=sp["hair"], outline=sp["hair_d"])
                d.rectangle((15, 22, 20, 28), fill=sp["hair"])
            d.ellipse((2, 16, 16, 29), fill=sp["fur"], outline=fd)
            if sp.get("hair"):                                           # the fringe
                d.chord((1, 14, 17, 30), 180, 360, fill=sp["hair"])
            if sp["muzzle"] == "penguin":
                d.ellipse((4, 18, 14, 28), fill=WHITE)
            ink = INK
            if sp["patch"]:
                d.ellipse((4, 20, 8, 25), fill=sp["patch"]); d.ellipse((10, 20, 14, 25), fill=sp["patch"]); ink = WHITE
            for x in (5, 8):
                for ox in (0, 1, 2):
                    px(d, x + ox, 23, ink)
            n = sp["nose"]
            if n == "beak":
                for x in (7, 8, 9):
                    px(d, x, 25, ORANGE)
                px(d, 8, 26, ORANGE)
            else:
                px(d, 8, 25, sp["nose_c"]); px(d, 9, 25, sp["nose_c"])
            px(d, 4, 25, sp["blush"]); px(d, 13, 25, sp["blush"])
        for k in range(3):
            ph = (i + k * 3) % 8
            y = 15 - ph
            if y > -2 and ph < 7:
                zed(d, 20 + k * 3 - ph // 3, y)
        fr.append(im)
    return fr


def lurking(sp):
    """Peeks in from behind the right edge of the picture, looks around, slips back, then does the same from the left edge (like Clawd)."""
    fr = []
    xs = [41, 37, 33, 30, 28, 28, 28, 28, 30, 33, 37, 41]
    looks = [0, 0, -1, -1, -1, 0, -1, -1, -1, 0, 0, 0]
    for i, (x, lk) in enumerate(zip(xs, looks)):
        im, d = new(32, 32)
        char(d, x, 30, sp, "open" if i % 11 else "closed", "w", tail=i * 0.7, tilt=-1, look=lk)
        fr.append(im)
    from PIL import ImageOps
    return fr + [ImageOps.mirror(f) for f in fr]                     # ...then from the left edge too, like Clawd


def face(sp):
    fr = []
    fd = sp["fur_d"]
    for i in range(10):
        im, d = new()
        blink = i in (7, 8)
        look = [0, 0, 0, -1, -1, 0, 0, 0, 0, 1][i]
        e = sp["ears"]
        if e == "point":
            d.polygon([(2, 14), (3, 1), (13, 8)], fill=sp["fur"], outline=fd)
            d.polygon([(29, 14), (28, 1), (18, 8)], fill=sp["fur"], outline=fd)
            d.polygon([(5, 11), (5, 5), (10, 8)], fill=sp["ear_in"])
            d.polygon([(26, 11), (26, 5), (21, 8)], fill=sp["ear_in"])
        elif e == "floppy":
            d.ellipse((-2, 7, 7, 27), fill=sp["ear_c"], outline=fd)
            d.ellipse((24, 7, 33, 27), fill=sp["ear_c"], outline=fd)
        elif e == "round":
            d.ellipse((1, 1, 10, 10), fill=sp["ear_c"])
            d.ellipse((21, 1, 30, 10), fill=sp["ear_c"])
        if sp["kind"] == "ghost":
            d.ellipse((1, 3, 30, 30), fill=GHOST, outline=GHOST_D)
        else:
            d.ellipse((1, 6, 30, 30), fill=sp["fur"], outline=fd)
        if sp["muzzle"] == "dog":
            d.ellipse((8, 18, 23, 30), fill=BELLY)
        elif sp["muzzle"] == "penguin":
            d.ellipse((4, 10, 27, 29), fill=WHITE)
        if sp["stripes"]:
            for x in (13, 16, 19):
                px(d, x, 8, fd)
            px(d, 16, 9, fd); px(d, 16, 10, fd)
        ink = INK
        if sp["patch"]:
            d.ellipse((5, 12, 13, 22), fill=sp["patch"]); d.ellipse((18, 12, 26, 22), fill=sp["patch"]); ink = WHITE
        for ex in (8, 20):
            if blink:
                d.line((ex + look, 17, ex + 3 + look, 17), fill=ink)
            else:
                d.rectangle((ex + look, 14, ex + 3 + look, 19), fill=ink)
                for hx_, hy_ in ((0, 0), (1, 0), (0, 1)):
                    px(d, ex + look + hx_, 14 + hy_, WHITE if ink == INK else INK)
        n = sp["nose"]
        if n == "small":
            d.rectangle((15, 21, 16, 22), fill=sp["nose_c"])
        elif n == "dog":
            d.rectangle((13, 21, 18, 23), fill=INK)
        elif n == "beak":
            d.polygon([(12, 21), (19, 21), (16, 27)], fill=ORANGE, outline=ORANGE_D)
        if n in ("small", "dog"):
            for x, y in [(13, 24), (14, 25), (15, 25), (16, 24), (17, 25), (18, 25), (19, 24)]:
                px(d, x, y + (1 if n == "dog" else 0), INK)
        if n == "ghost":
            d.ellipse((14, 23, 17, 27), fill=INK)
        for x in (3, 4, 5, 26, 27, 28):
            px(d, x, 22, sp["blush"])
        if sp["whisk"]:
            d.line((0, 21, 5, 20), fill=GREY_D); d.line((0, 25, 5, 24), fill=GREY_D)
            d.line((31, 21, 26, 20), fill=GREY_D); d.line((31, 25, 26, 24), fill=GREY_D)
        fr.append(im)
    return fr


# ---------- the ten "action" animations (same set as Clawd and the robot, drawn for every character) ----------
RED_CAR = (232, 72, 64, 255)
RED_D = (166, 38, 40, 255)
WHEEL = (44, 46, 60, 255)
RIM = (196, 202, 216, 255)
GOLD = (255, 208, 72, 255)
GOLD_D = (196, 134, 28, 255)
BALL_O = (255, 152, 44, 255)
BALL_D = (116, 58, 20, 255)
CLOUD_C = (236, 242, 252, 255)
CLOUD_D = (156, 170, 202, 255)
RAIN = (96, 158, 236, 255)
WOOD = (176, 120, 70, 255)
WOOD_D = (110, 70, 40, 255)
SAIL = (255, 252, 247, 255)
WATER = (84, 162, 228, 255)
WATER_L = (160, 210, 246, 255)
NOTE_P = (255, 120, 170, 255)
NOTE_B = (110, 150, 235, 255)
GLASS = (204, 234, 255, 255)
GLASS_D = (72, 92, 124, 255)
BANG = (255, 96, 120, 255)


def crab_walking(sp):
    """Side-steps across the screen."""
    fr = []
    for i in range(8):
        im, d = new()
        off = round(5 * math.sin(2 * math.pi * i / 8))
        sgn = 1 if math.cos(2 * math.pi * i / 8) > 0 else -1
        l, r = (2, 0) if i % 2 == 0 else (0, 2)
        if i % 2 == 0:
            px(d, 16 + off - 9 * sgn, 29, GREY); px(d, 16 + off - 11 * sgn, 28, GREY)
        char(d, 16 + off, 30 - (i % 2), sp, "happy" if i % 4 == 1 else "open", tail=i * 0.9, tilt=sgn, paws=(l, r), look=sgn)
        fr.append(im)
    return fr


def pointing(sp):
    """Points to the right, with a "!" popping up."""
    fr = []
    for i in range(6):
        im, d = new()
        ext = [4, 6, 8, 6, 8, 6][i]
        char(d, 11, 30, sp, "open" if i % 3 else "happy", "w", tail=i * 0.7, look=1)
        ay = 18
        d.ellipse((17, ay - 1, 19 + ext, ay + 3), fill=sp["limb"], outline=sp["fur_d"])
        px(d, 20 + ext, ay + 1, sp["limb"])
        if i >= 2:
            d.rectangle((29, 3, 30, 9), fill=BANG)
            d.rectangle((29, 11, 30, 12), fill=BANG)
        fr.append(im)
    return fr


def cloud(sp):
    """A little rain cloud drifts by; the character looks up at it."""
    fr = []
    for i in range(8):
        im, d = new()
        cx = 23 + round(1.5 * math.sin(2 * math.pi * i / 8))
        char(d, 9, 30, sp, "open", "w", tail=i * 0.6, look=1, tilt=1)
        for dx, ph in ((-5, 0), (0, 3), (5, 6)):
            y = 10 + ((i * 3 + ph) % 19)
            if y < 29:
                d.line((cx + dx, y, cx + dx, y + 1), fill=RAIN)
            if y >= 27:
                px(d, cx + dx - 1, 29, RAIN); px(d, cx + dx + 1, 29, RAIN)
        d.ellipse((cx - 9, 3, cx + 9, 10), fill=CLOUD_C, outline=CLOUD_D)
        d.ellipse((cx - 8, 0, cx - 1, 7), fill=CLOUD_C, outline=CLOUD_D)
        d.ellipse((cx - 3, -1, cx + 6, 6), fill=CLOUD_C, outline=CLOUD_D)
        d.ellipse((cx - 8, 3, cx + 8, 9), fill=CLOUD_C)
        fr.append(im)
    return fr


def magnifier(sp):
    """A magnifying glass held up, sweeping left and right."""
    fr = []
    for i in range(8):
        im, d = new()
        dx = round(2 * math.sin(2 * math.pi * i / 8))
        char(d, 11, 30, sp, "open", "w", arm_r=2, tail=i * 0.6, look=1 if dx >= 0 else 0)
        gx, gy = 23 + dx, 14
        d.line((gx - 3, gy + 5, 19, 23), fill=WOOD_D, width=4)          # wooden handle
        d.line((gx - 3, gy + 5, 19, 23), fill=WOOD, width=2)
        d.ellipse((gx - 6, gy - 6, gx + 6, gy + 6), fill=GLASS, outline=GLASS_D)
        d.ellipse((gx - 5, gy - 5, gx + 5, gy + 5), outline=(128, 148, 182, 255))      # thick rim
        px(d, gx - 3, gy - 3, WHITE); px(d, gx - 2, gy - 4, WHITE); px(d, gx - 4, gy - 2, WHITE); px(d, gx - 2, gy - 3, WHITE)
        if i in (3, 4):
            sparkle(d, gx + 4, gy - 9)
        fr.append(im)
    return fr


def racing_car(sp):
    """Driving a little red racing car; only the face peeks out."""
    fr = []
    for i in range(6):
        im, d = new()
        bob = i % 2
        head(d, 15, 36 - bob, sp, "happy" if i % 2 else "open", "o", 1)
        y0 = 22 - bob
        d.rounded_rectangle((2, y0, 29, y0 + 7), radius=3, fill=RED_CAR, outline=RED_D)
        d.line((6, y0 + 3, 24, y0 + 3), fill=WHITE)
        d.rectangle((19, y0 - 1, 23, y0), fill=GLASS_D)
        for wx in (8, 23):
            d.ellipse((wx - 3, 26 - bob, wx + 3, 32 - bob), fill=WHEEL)
            if i % 2:
                d.line((wx - 2, 29 - bob, wx + 2, 29 - bob), fill=RIM)
            else:
                d.line((wx, 27 - bob, wx, 31 - bob), fill=RIM)
        for k in range(3):
            x = (i * 3 + k * 4) % 12
            d.line((x, 21 + k * 3, x + 3, 21 + k * 3), fill=WHITE)
        if i % 3 == 0:
            px(d, 0, 29, GREY); px(d, 1, 28, GREY)
        fr.append(im)
    return fr


def trumpet(sp):
    """Plays a golden trumpet; notes float away."""
    fr = []
    for i in range(6):
        im, d = new()
        char(d, 11, 30, sp, "happy", "w", tail=i * 0.7, tilt=1 if i % 2 else 0)
        d.rectangle((14, 17, 21, 18), fill=GOLD, outline=GOLD_D)
        d.polygon([(21, 15), (27, 11), (27, 23), (21, 20)], fill=GOLD, outline=GOLD_D)
        for vx in (15, 17, 19):
            px(d, vx, 16, GOLD_D)
        for k in range(2):
            ph = (i + k * 3) % 6
            x, y = 24 + k * 4 + ph // 3, 9 - ph * 2
            if y >= 1:
                c = NOTE_P if k == 0 else NOTE_B
                d.ellipse((x, y + 3, x + 2, y + 5), fill=c)
                d.line((x + 2, y, x + 2, y + 4), fill=c)
        fr.append(im)
    return fr


def basketball(sp):
    """Dribbles a basketball."""
    fr = []
    for i in range(8):
        im, d = new()
        b = abs(math.sin(math.pi * i / 8))
        y = round(26 - 14 * b)
        char(d, 10, 30, sp, "happy" if b > 0.8 else "open", "w", arm_r=round(6 * b), tail=i * 0.8, look=1)
        d.ellipse((21, 30, 27, 31), fill=SHADOW)
        d.ellipse((21, y - 3, 27, y + 3), fill=BALL_O, outline=BALL_D)
        d.line((21, y, 27, y), fill=BALL_D)
        d.line((24, y - 3, 24, y + 3), fill=BALL_D)
        if i == 4:
            sparkle(d, 27, 3)
        fr.append(im)
    return fr


def skateboard(sp):
    """Rolls along on a skateboard and hops."""
    fr = []
    for i in range(8):
        im, d = new()
        hop = 1 if i in (3, 4, 5) else 0
        by = 29 - hop
        char(d, 16, by, sp, "happy" if hop else "open", "w", arm_r=3, arm_l=3, tail=i * 1.0, tilt=1 if i % 2 else 0)
        d.rectangle((5, by, 27, by + 1), fill=(236, 110, 150, 255), outline=(150, 50, 90, 255))
        for wx in (8, 23):
            d.ellipse((wx, by + 1, wx + 3, by + 3), fill=WHEEL)
        if hop:
            d.ellipse((7, 31, 25, 31), fill=SHADOW)
        for k in range(2):
            x = (i * 3 + k * 5) % 9
            d.line((x, 20 + k * 4, x + 3, 20 + k * 4), fill=GREY)
        if i == 4:
            sparkle(d, 27, 4)
        fr.append(im)
    return fr


def soccer(sp):
    """Kicks a football."""
    fr = []
    for i in range(8):
        im, d = new()
        rp = [0, 1, 3, 4, 2, 0, 0, 0][i]
        char(d, 9, 30, sp, "happy" if i in (2, 3) else "open", "w", paws=(0, rp), tail=i * 0.8, look=1)
        if i < 3:
            bx, byy = 19, 28
        else:
            t = i - 3
            bx, byy = 19 + t * 3, 27 - round(9 * math.sin(math.pi * min(1.0, t / 4)))
        if bx < 31:
            d.ellipse((bx - 3, byy - 3, bx + 3, byy + 3), fill=WHITE, outline=GREY_D)
            for ox, oy in ((0, 0), (-2, -1), (2, -1), (-1, 2), (1, 2)):
                px(d, bx + ox, byy + oy, INK)
        if i == 3:
            sparkle(d, 15, 22)
        fr.append(im)
    return fr


def sailing(sp):
    """Sails along on a little boat."""
    fr = []
    for i in range(8):
        im, d = new()
        bob = round(math.sin(2 * math.pi * i / 8))
        head(d, 9, 35 + bob, sp, "happy" if i % 4 < 2 else "open", "w", 1)
        d.line((19, 3 + bob, 19, 25 + bob), fill=WOOD_D)
        d.polygon([(20, 5 + bob), (20, 21 + bob), (30, 21 + bob)], fill=SAIL, outline=GREY_D)
        d.polygon([(19, 3 + bob), (24, 4 + bob), (19, 6 + bob)], fill=RED_CAR)
        d.polygon([(3, 23 + bob), (29, 23 + bob), (25, 29 + bob), (7, 29 + bob)], fill=WOOD, outline=WOOD_D)
        for x in range(32):
            y = 29 + round(1.2 * math.sin((x + i * 4) * 0.6))
            px(d, x, y, WATER_L if (x + i) % 5 == 0 else WATER)
            for yy in range(y + 1, 32):
                px(d, x, yy, WATER)
        fr.append(im)
    return fr


ANIMS = {
    "walking": (walking, 8), "waving": (waving, 8), "jumping": (lambda sp: jumping(sp, False), 12),
    "jumping_happy": (lambda sp: jumping(sp, True), 10), "dancing": (dancing, 8), "laptop": (laptop, 7),
    "sleep": (sleep, 3), "lurking": (lurking, 6), "face": (face, 4),
    # the other ten of the engine's animations: every character has all 19, like Clawd and the robot
    "crab_walking": (crab_walking, 10), "pointing": (pointing, 7), "cloud": (cloud, 8), "magnifier": (magnifier, 8),
    "racing_car": (racing_car, 12), "trumpet": (trumpet, 6), "basketball": (basketball, 10), "skateboard": (skateboard, 9),
    "soccer": (soccer, 9), "sailing": (sailing, 7),
}

EXTRA_ORDER = ["crab_walking", "pointing", "cloud", "magnifier", "racing_car", "trumpet", "basketball", "skateboard", "soccer", "sailing"]
EXTRA_ICONS = ["↔️", "👉", "🌧️", "🔍", "🏎️", "🎺", "🏀", "🛹", "⚽", "⛵"]
EXTRA_SAY = {
    "cats": ["Passetti di lato", "Miao, guarda!", "Su una nuvola rosa", "Il gatto detective", "Kart rosso, miao!", "Sax da gatto jazz", "Canestro, miao!", "Skate-gatto!", "Gol! Miao!", "Il drakkar rosa"],
    "dogs": ["Bau di lato!", "Bau, guarda!", "Su una nuvola, bau", "Cane investigatore", "Fuoristrada! Bau!", "Batteria! Bau!", "Palla! Bau!", "Skate-cane!", "Gol! Bau!", "Cane pirata!"],
    "penguins": ["Passetti buffi", "Guarda, pip!", "Su una nuvola di neve", "Pinguino detective", "Bob sul ghiaccio!", "Violino polare", "Canestro, pip!", "Skate sul ghiaccio!", "Gol! Pip!", "Capitano pinguino"],
    "ghosts": ["Scivolo di lato", "Buu, guarda!", "Una nuvola temporalesca", "Fantasma detective", "Hot rod fantasma!", "Flauto spettrale", "Canestro, buu!", "Skate fantasma!", "Gol! Buu!", "Veliero fantasma"],
    "chiaretta": ["Passetti di lato", "Ehi, guarda!", "Su una nuvola lilla", "Chiaretta detective", "In macchina!", "Canta!", "Calcio balilla!", "Skate!", "Gol!", "Capitana Chiaretta"],
    "pandas": ["Passetti di lato", "Guarda, panda!", "Su una nuvola di menta", "Panda detective", "Carretto di bambù!", "Chitarra di bambù", "Canestro!", "Skate-panda!", "Gol!", "Zattera di bambù"],
}
# the same command, a different instrument / vehicle / boat for each character
ICON_OVERRIDE = {
    "cats": {"trumpet": "🎷", "sailing": "⛵"},
    "dogs": {"trumpet": "🥁", "racing_car": "🚙", "sailing": "🏴‍☠️"},
    "penguins": {"trumpet": "🎻", "racing_car": "🛷", "sailing": "🧊"},
    "ghosts": {"trumpet": "🪈", "racing_car": "🔥", "sailing": "👻"},
    "pandas": {"trumpet": "🎸", "racing_car": "🎋", "sailing": "🎋"},
    "chiaretta": {"trumpet": "🎤", "basketball": "⚽", "racing_car": "🚗", "sailing": "⛵"},
}

# animations that already loop seamlessly (feet alternate, a face blinks, a sleeper breathes): they restart; all others go there and back
CYCLIC = {"face", "sleep"}
CLAWD_MANIFEST = Path(__file__).resolve().parent.parent / "deskbuddy" / "web" / "sprites" / "clawd" / "sprites.json"


def calm_fps(anim, n, fps, name):
    """One pace for every character: the one Clawd's animations have. Clawd draws many frames per cycle, ours few,
    so the frame rate is lowered until a cycle lasts about as long as Clawd's (never below 3.5 frames a second)."""
    try:
        c = json.loads(CLAWD_MANIFEST.read_text(encoding="utf-8"))[anim]
    except (OSError, ValueError, KeyError):
        return fps
    if anim in ("face", "sleep"):
        return fps
    target = max(4.0, min(float(c["fps"]), n / (int(c["frames"]) / float(c["fps"]))))
    if anim in ("walking", "waving"):                                        # same number of steps as Clawd: its frame rate
        target = float(c["fps"])
    if anim == "crab_walking":                                               # its steps are longer than Clawd's: slower
        target = round(float(c["fps"]) * 0.55, 2)
    if name == "ghosts":                                                     # ghosts float: slower still
        target = max(3.2, target * 0.75)
    return round(target, 2)


ORDER = ["waving", "dancing", "jumping_happy", "walking", "laptop", "sleep", "lurking", "face"]


def meta(name, emoji, title, say, icons):
    return {"name": name, "emoji": emoji, "title": title, "say": dict(zip(ORDER, say)), "icons": dict(zip(ORDER, icons))}


SETS = {
    "cats": (CAT, meta("Gatto", "🐱", "Desk Micio 🐾",
                       ["Ciao ciao!", "Danza dei gatti!", "Evviva!", "Passeggiata", "Miao al lavoro", "Ronf ronf…", "Cucù!", "Miao?"],
                       ["😻", "🎶", "💖", "🐾", "😺", "💤", "🙈", "🐱"])),
    "dogs": (DOG, meta("Cagnolino", "🐶", "Desk Cucciolo 🦴",
                       ["Bau bau!", "Scodinzolo!", "Evviva, bau!", "A spasso!", "Bau al lavoro", "Zzz… bau", "Cucù!", "Bau?"],
                       ["🐶", "🎶", "🦴", "🐾", "🐕", "💤", "🙈", "🐶"])),
    "penguins": (PENGUIN, meta("Pinguino", "🐧", "Desk Pinguino 🧊",
                               ["Ciao ciao!", "Danza del pinguino!", "Evviva!", "Passeggiata sul ghiaccio", "Al lavoro, al fresco", "Zzz… brrr", "Cucù!", "Pip?"],
                               ["🧊", "🎶", "❄️", "🐾", "🐧", "💤", "🙈", "🐧"])),
    "chiaretta": (CHIARA, meta("Chiaretta", "👧", "Desk Chiaretta",
                               ["Ciao!", "Balliamo!", "Evviva!", "Passeggiata", "Al lavoro!", "Zzz…", "Cucù!", "Mh?"],
                               ["👋", "🎶", "🎉", "🚶", "💻", "💤", "👀", "🙂"])),
    "pandas": (PANDA, meta("Panda", "🐼", "Desk Panda 🎋",
                           ["Ciao!", "Danza del panda", "Evviva!", "Passeggiata", "Bambù e lavoro", "Zzz… mmh", "Cucù!", "Panda?"],
                           ["🐼", "🎶", "🎋", "🐾", "💻", "💤", "🙈", "🐼"])),
}


FACE = {"cats": {"bg": "#ffc480", "eye": "#3c2832"}, "dogs": {"bg": "#deaa6e", "eye": "#3c2832"}, "penguins": {"bg": "#323e5c", "eye": "#ffffff", "pupil": "#141413"}, "ghosts": {"bg": "#f4f0ff", "eye": "#3c2832"}, "pandas": {"bg": "#fafafa", "eye": "#2e2e38", "pupil": "#ffffff"}, "chiaretta": {"bg": "#ffd6b8", "eye": "#6e4024"}}


def build(name: str) -> None:
    sp, md = SETS[name]
    folder = OUT / name
    folder.mkdir(parents=True, exist_ok=True)
    md = {**md, "face": FACE[name], "say": {**md["say"], **dict(zip(EXTRA_ORDER, EXTRA_SAY[name]))}, "icons": {**md["icons"], **dict(zip(EXTRA_ORDER, EXTRA_ICONS)), **ICON_OVERRIDE.get(name, {})}}
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from deskbuddy.phrases import CHAR_LINES             # what it says: the app's table, in its own voice
    md = {**md, "say": {**{k: v for k, v in md["say"].items() if k != "face"}, **{a: l[0] for a, l in CHAR_LINES.get(name, {}).items()}}}
    manifest = {"_info": f"Mascotte «{md['name']}» di Desk Buddy: sprite originali, CC0.", "size": S, "fallback": "walking", "meta": md}
    import mascot_scenes                      # loaded here (not at the top) to avoid a circular import
    actions = mascot_scenes.actions(name)
    global PAD_TOP
    PAD_TOP = 4 if sp.get("chibi") else 0                   # room for the big chibi hair (it was cut at the top)
    import make_mascots as _self                            # (run as a script, the scenes see the module under this name)
    _self.PAD_TOP = PAD_TOP
    for anim, (fn, fps) in ANIMS.items():
        if anim in actions:
            fn, fps = actions[anim]
            frames = fn(sp)
        else:
            frames = fn(sp)
        if sp.get("chibi"):
            frames = [outline(f) for f in frames]
        fps = calm_fps(anim, len(frames), fps, name)
        sheet(frames).save(folder / f"{anim}.png")
        manifest[anim] = {"file": f"{anim}.png", "frames": len(frames), "fps": fps, "w": frames[0].size[0], "h": frames[0].size[1]}
        if anim not in CYCLIC:
            manifest[anim]["pingpong"] = True                  # at the end it plays backwards instead of jumping back to the start
    (folder / "sprites.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print("scritta", name, "→", folder)


if __name__ == "__main__":
    for n in (sys.argv[1:] or list(SETS)):
        build(n)
