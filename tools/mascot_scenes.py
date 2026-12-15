"""The ten "scene" animations of the built-in characters, in the spirit of Clawd's own.

Clawd's animations are little scenes (a detective with hat and magnifying glass, a racing kart
with helmet, a Viking ship, a trumpet with notes, an ollie on a skateboard…). These are the
same ten for the other characters, each with its own look: its own musical instrument, vehicle,
detective hat and boat, so the commands are the same but every character does them its way.

    cats      sax          red kart + cat-ear helmet   beret       Viking ship, pink stripes
    dogs      drums        green jeep, ears in the wind deerstalker pirate boat
    penguins  violin       blue bobsled                bowler      ice boat, captain's cap
    ghosts    flute        purple hot rod, flames      top hat     ghost ship with a lantern
    pandas    guitar       bamboo soapbox cart         straw hat   bamboo raft

Used by make_mascots.py (build): the scenes are wider than the 32 px frames of the other animations.
"""

from __future__ import annotations

import math

from PIL import Image, ImageDraw

import make_mascots as M
from make_mascots import (BELLY, GREY, GREY_D, INK, PINK, SHADOW, STAR, WHITE, char, head, heart, new, px, sparkle)

GOLD = (255, 208, 72, 255)
GOLD_D = (196, 134, 28, 255)
SILVER = (206, 212, 226, 255)
NAVY = (44, 50, 112, 255)
BANG = (255, 96, 120, 255)
BALL_O = (222, 104, 52, 255)
BALL_D = (130, 56, 24, 255)
WOOD = (176, 120, 70, 255)
WOOD_D = (106, 66, 38, 255)
WATER = (84, 162, 228, 255)
WATER_L = (176, 216, 248, 255)
BLACK = (28, 28, 36, 255)
RED = (232, 72, 64, 255)

VAR = {
    "cats": dict(hat="beret", car="kart", car_c=(236, 82, 110, 255), instr="sax", cloud=(255, 202, 226, 255), cloud_d=(232, 152, 192, 255),
                 trail=(255, 176, 214, 255), storm=False, deck=(236, 110, 150, 255), wheel=(255, 214, 90, 255), boat="viking",
                 sail=((255, 142, 192, 255), (255, 250, 250, 255)), hull=(168, 84, 56, 255)),
    "dogs": dict(hat="deer", car="jeep", car_c=(86, 160, 92, 255), instr="drum", cloud=(250, 250, 255, 255), cloud_d=(176, 190, 214, 255),
                 trail=(190, 216, 250, 255), storm=False, deck=(70, 120, 200, 255), wheel=(255, 214, 90, 255), boat="pirate",
                 sail=((34, 34, 46, 255), (245, 245, 245, 255)), hull=(112, 72, 44, 255)),
    "penguins": dict(hat="bowler", car="bobsled", car_c=(98, 170, 232, 255), instr="violin", cloud=(208, 234, 255, 255), cloud_d=(140, 184, 230, 255),
                     trail=(224, 242, 255, 255), storm=False, deck=(120, 196, 245, 255), wheel=(255, 255, 255, 255), boat="ice",
                     sail=((244, 250, 255, 255), (150, 198, 242, 255)), hull=(176, 216, 246, 255)),
    "ghosts": dict(hat="top", car="hotrod", car_c=(116, 72, 172, 255), instr="flute", cloud=(176, 164, 220, 255), cloud_d=(112, 98, 166, 255),
                   trail=(204, 194, 244, 255), storm=True, deck=(150, 110, 222, 255), wheel=(255, 222, 122, 255), boat="ghost",
                   sail=((228, 222, 248, 255), (64, 52, 96, 255)), hull=(150, 140, 192, 255)),
    "chiaretta": dict(hat="beret", car="hatch", car_c=(142, 156, 228, 255), stripe=(26, 24, 30, 255),
                      helmet=((34, 32, 38, 255), (14, 12, 16, 255), (150, 100, 230, 255)), instr="flute", cloud=(226, 210, 255, 255), cloud_d=(170, 150, 224, 255),
                      trail=(236, 222, 255, 255), storm=False, deck=(236, 96, 120, 255), wheel=(255, 214, 90, 255), boat="viking",
                      sail=((255, 250, 250, 255), (236, 96, 120, 255)), hull=(150, 96, 70, 255)),
    "pandas": dict(hat="straw", car="soapbox", car_c=(198, 150, 88, 255), instr="guitar", cloud=(210, 245, 230, 255), cloud_d=(140, 202, 172, 255),
                   trail=(192, 238, 212, 255), storm=False, deck=(112, 172, 92, 255), wheel=(255, 230, 122, 255), boat="raft",
                   sail=((122, 192, 102, 255), (78, 140, 70, 255)), hull=(200, 172, 92, 255)),
}


# ---------- small helpers ----------
def shade(c, f):
    return (min(255, int(c[0] * f)), min(255, int(c[1] * f)), min(255, int(c[2] * f)), 255)


def E(d, x0, y0, x1, y1, fill=None, outline=None):
    d.ellipse((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)), fill=fill, outline=outline)


def R(d, x0, y0, x1, y1, fill=None, outline=None):
    d.rectangle((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)), fill=fill, outline=outline)


def fit_stage(im):
    """Crop a scene to the board's stage (55 x 37 cells, + the room above a chibi head): the extra rows at the top and
    the last columns are empty."""
    w, h = im.size
    return im.crop((0, max(0, h - 37 - M.PAD_TOP), min(w, 55), h))


def note(d, x, y, c):
    d.ellipse((x, y + 3, x + 2, y + 5), fill=c)
    d.line((x + 2, y, x + 2, y + 4), fill=c)
    px(d, x + 3, y, c); px(d, x + 3, y + 1, c)


def headline(sp, by):
    """y of the head's baseline for a character drawn with `by` (the taller ghost's head sits 2 px higher)."""
    return by - 2 if sp["kind"] == "ghost" else by


def hat(d, hx, yt, kind):
    """A hat sitting on a head whose top is at row yt."""
    if kind == "fedora":
        R(d, hx - 5, yt - 6, hx + 5, yt - 1, (132, 132, 140, 255), (96, 96, 104, 255))
        R(d, hx - 5, yt - 3, hx + 5, yt - 2, (112, 70, 38, 255))
        R(d, hx - 9, yt - 1, hx + 9, yt, (132, 132, 140, 255), (96, 96, 104, 255))
    elif kind == "beret":
        E(d, hx - 8, yt - 5, hx + 7, yt + 1, (214, 62, 74, 255), (150, 30, 46, 255))
        px(d, hx - 1, yt - 6, (150, 30, 46, 255)); px(d, hx, yt - 6, (150, 30, 46, 255))
    elif kind == "deer":
        E(d, hx - 7, yt - 6, hx + 7, yt + 1, (160, 114, 70, 255), (100, 66, 38, 255))
        R(d, hx - 2, yt, hx + 7, yt + 1, (120, 80, 46, 255))
        for k in (-4, -1, 2, 5):
            d.line((hx + k, yt - 5, hx + k, yt - 1), fill=(130, 90, 54, 255))
        px(d, hx, yt - 7, (100, 66, 38, 255)); px(d, hx + 1, yt - 7, (100, 66, 38, 255))
    elif kind == "bowler":
        E(d, hx - 6, yt - 7, hx + 6, yt + 1, (42, 42, 54, 255), (20, 20, 28, 255))
        R(d, hx - 9, yt, hx + 9, yt + 1, (42, 42, 54, 255), (20, 20, 28, 255))
        R(d, hx - 6, yt - 2, hx + 6, yt - 1, (110, 110, 140, 255))
    elif kind == "top":
        R(d, hx - 4, yt - 10, hx + 4, yt - 1, (38, 36, 50, 255), (18, 18, 26, 255))
        R(d, hx - 8, yt - 1, hx + 8, yt, (38, 36, 50, 255), (18, 18, 26, 255))
        R(d, hx - 4, yt - 3, hx + 4, yt - 2, (164, 112, 224, 255))
    elif kind == "straw":
        d.polygon([(hx - 10, yt + 1), (hx, yt - 9), (hx + 10, yt + 1)], fill=(228, 198, 122, 255), outline=(160, 120, 60, 255))
        for k in (-5, 0, 5):
            d.line((hx + k // 2, yt - 6 + abs(k) // 3, hx + k, yt), fill=(190, 150, 80, 255))


def spoke(d, cx, cy, r, i, c=(190, 196, 212, 255)):
    if i % 2:
        d.line((cx - r + 2, cy, cx + r - 2, cy), fill=c); d.line((cx, cy - r + 2, cx, cy + r - 2), fill=c)
    else:
        d.line((cx - r + 3, cy - r + 3, cx + r - 3, cy + r - 3), fill=c); d.line((cx - r + 3, cy + r - 3, cx + r - 3, cy - r + 3), fill=c)


def wheel(d, cx, cy, r, i):
    E(d, cx - r, cy - r, cx + r, cy + r, BLACK)
    E(d, cx - r + 1, cy - r + 1, cx + r - 1, cy + r - 1, (58, 60, 76, 255))
    spoke(d, cx, cy, r, i)


# ---------- 1. crab_walking: side-steps across the screen ----------
def crab_walking(sp, v):
    fr = []
    for i in range(8):
        im, d = new(40, 32)
        ph = 2 * math.pi * i / 8
        off = round(9 * math.sin(ph))
        sgn = 1 if math.cos(ph) > 0 else -1
        step = i % 2
        cx = 20 + off
        if step == 0:
            for k, ox in enumerate((11, 14)):
                px(d, cx - sgn * ox, 29 - k, GREY)
        char(d, cx, 30 - step, sp, "happy" if i % 4 == 1 else "open", "w", arm_r=6 if step else 2, arm_l=2 if step else 6,
             tail=i * 1.3, tilt=sgn, paws=(2, 0) if step else (0, 2), look=sgn)
        fr.append(im)
    return fr


# ---------- 2. pointing: an arm shoots out and a "!" pops up ----------
def pointing(sp, v):
    fr = []
    for i in range(8):
        im, d = new(44, 32)
        cx, by = 12, 30
        # the arm swings up from the shoulder until it is level, then the hand points
        ang = [75, 50, 25, 0, -18, -18, -18, -6][i]
        kind, mouth = ("open" if i < 4 else "happy"), ("o" if i < 3 else "w")
        if sp["kind"] == "ghost":
            # the ghost uses its own little arm, stretched out as part of the same white shape (one outline, no seams)
            cx = 14
            ang = [75, 50, 25, 0, -4, -4, -4, -2][i]
            sx, sy = cx + 9, by - 15
            ex, ey = sx + round(7 * math.cos(math.radians(ang))), sy + round(7 * math.sin(math.radians(ang)))
            extra = []
            for k in range(5):
                t = k / 4
                x, y = sx + (ex - sx) * t, sy + (ey - sy) * t
                r = 2.7 - 0.6 * t
                extra.append(("e", (round(x - r), round(y - r), round(x + r), round(y + r))))
            extra.append(("e", (ex - 2, ey - 3, ex + 3, ey + 2)))                    # a rounded hand
            if ang <= 0:
                extra.append(("e", (ex + 2, ey - 2, ex + 6, ey)))                    # the finger
            char(d, cx, by, sp, kind, mouth, tail=i * 0.7, tilt=1, look=1, extra=extra)
        elif sp.get("chibi"):                                                            # Chiaretta: a thin arm, a small hand
            char(d, cx, by, sp, kind, mouth, tilt=1, look=1, arm_r=-1)                   # (the pointing arm replaces it)
            sx, sy = cx + 4, by - 12
            ex, ey = sx + round(6 * math.cos(math.radians(ang))), sy + round(6 * math.sin(math.radians(ang)))
            d.line((sx, sy, ex, ey), fill=sp["fur"], width=1)                             # as thin as her other arm
            d.rectangle((ex, ey - 1, ex + 1, ey), fill=sp["fur"])
            if ang <= 0:                                                                  # the finger
                d.line((ex + 2, ey - 1, ex + 3, ey - 1), fill=sp["fur"])
        else:
            sx, sy = cx + 5, by - 10
            ex, ey = sx + round(9 * math.cos(math.radians(ang))), sy + round(9 * math.sin(math.radians(ang)))
            fd = sp["fur_d"]
            dark = sum(sp["limb"][:3]) / 3 <= 110
            d.line((sx, sy, ex, ey), fill=fd, width=3 if dark else 5)                   # outline
            if not dark:
                d.line((sx, sy, ex, ey), fill=sp["limb"], width=3)
            char(d, cx, by, sp, kind, mouth, tail=i * 0.7, tilt=1, look=1)             # the body covers the root of the arm
            hand = sp.get("hand") or (sp["paw"] if not dark else (246, 246, 246, 255))  # dark arms get a white glove
            d.ellipse((ex - 2, ey - 2, ex + 2, ey + 2), fill=hand, outline=fd)
            if ang <= 0:                                                                  # one finger out
                d.rectangle((ex + 2, ey - 1, ex + 5, ey), fill=fd)
                d.rectangle((ex + 2, ey - 1, ex + 4, ey - 1), fill=hand)
        if i >= 3:                                              # just a "!" in its little circle, above the arm
            bx, byy = (38, 6) if sp["kind"] == "ghost" else (37, 8)
            byy += 1 if i % 2 else 0
            d.ellipse((bx - 6, byy - 6, bx + 6, byy + 6), fill=WHITE, outline=GREY_D)
            d.rectangle((bx - 1, byy - 4, bx, byy + 1), fill=BANG)
            d.rectangle((bx - 1, byy + 3, bx, byy + 4), fill=BANG)
        fr.append(im)
    return fr


# ---------- 3. cloud: riding a little swirly cloud ----------
def cloud(sp, v):
    fr = []
    c, cd = v["cloud"], v["cloud_d"]
    for i in range(8):
        im, d = new(44, 36)
        bob = round(1.3 * math.sin(2 * math.pi * i / 8))
        cx, by = 25, 27 + bob
        for k in range(3):                                           # wind trail
            x0 = (i * 5 + k * 9) % 22
            y = 28 + k * 3 + bob
            d.line((x0, y, x0 + 6, y), fill=v["trail"])
            px(d, x0 + 8, y - 1, v["trail"])
        char(d, cx, by, sp, "happy" if i % 4 < 2 else "open", "w", arm_r=3, arm_l=3, tail=i * 1.1, tilt=-1)
        for box in ((cx - 13, 29 + bob, cx + 13, 36 + bob), (cx - 10, 25 + bob, cx - 1, 33 + bob), (cx - 4, 23 + bob, cx + 6, 32 + bob), (cx + 3, 25 + bob, cx + 12, 33 + bob)):
            E(d, *box, fill=c, outline=cd)
        E(d, cx - 11, 27 + bob, cx + 11, 35 + bob, fill=c)
        d.arc((cx - 9, 29 + bob, cx - 2, 35 + bob), 190, 350, fill=cd)
        d.arc((cx - 1, 28 + bob, cx + 7, 35 + bob), 190, 350, fill=cd)
        d.arc((cx + 5, 30 + bob, cx + 11, 35 + bob), 190, 350, fill=cd)
        if v["storm"] and i in (2, 3, 6):                              # a little lightning under a stormy cloud
            d.polygon([(cx - 6, 36), (cx - 4, 31), (cx - 7, 31), (cx - 3, 26), (cx - 5, 32), (cx - 2, 32)], fill=(255, 226, 90, 255))
        fr.append(im)
    return fr


# ---------- 4. magnifier: a detective with hat and lens ----------
def _shoulder(sp, cx, by):
    return (cx + 8, by - 8) if sp["kind"] == "ghost" else (cx + 5, by - 10)


def _limb(d, sp, sx, sy, ex, ey):
    dark = sum(sp["limb"][:3]) / 3 <= 110
    d.line((sx, sy, ex, ey), fill=sp["fur_d"], width=3 if dark else 5)
    if not dark:
        d.line((sx, sy, ex, ey), fill=sp["limb"], width=3)


def _hand(d, sp, ex, ey):
    hand = sp.get("hand") or (sp["paw"] if sum(sp["limb"][:3]) / 3 > 110 else (246, 246, 246, 255))   # dark arms get a white glove
    d.ellipse((ex - 2, ey - 2, ex + 2, ey + 2), fill=hand, outline=sp["fur_d"])


def magnifier(sp, v):
    fr = []
    cx, by = 16, 33
    ey = by - 17
    for i in range(8):
        im, d = new(40, 34)
        t = i / 7
        lx = round(27 - 13 * t)
        hx_, hy_ = lx + 5, ey + 10                                                          # the hand holds the handle
        sx, sy = _shoulder(sp, cx, by)
        _limb(d, sp, sx, sy, hx_, hy_)                                                      # behind the body: it covers the root
        char(d, cx, by, sp, "open", "w", tail=i * 0.8, look=1 if i < 4 else -1)
        yh = headline(sp, by)
        hat(d, cx, yh - 25, v["hat"])
        lens = (lx - 6, ey - 6, lx + 6, ey + 6)
        d.ellipse(lens, fill=sp["belly"] if sp["muzzle"] == "penguin" else sp["fur"])    # the glass hides what is behind it…
        for exx in (cx - 5, cx + 4):                                                      # …and shows the eye bigger
            if abs(lx - exx) <= 4:
                bx = lx + 2 * (exx - lx)
                R(d, bx - 1, ey - 2, bx + 2, ey + 3, INK)
                px(d, bx - 1, ey - 2, WHITE); px(d, bx, ey - 2, WHITE)
        d.ellipse(lens, outline=NAVY, width=2)
        px(d, lx - 3, ey - 4, WHITE); px(d, lx - 2, ey - 5, WHITE)
        d.line((lx + 4, ey + 5, hx_, hy_), fill=NAVY, width=2)                              # the handle
        _hand(d, sp, hx_, hy_)
        if i in (3, 4):
            sparkle(d, lx + 5, ey - 11)
        fr.append(im)
    return fr


# ---------- 5. racing_car: a vehicle of its own, the face peeking out ----------
def _gear(d, hx, yh, sp, v):
    car = v["car"]
    if sp.get("proud"):
        yh -= 3                                         # Chiaretta's face sits higher: the helmet must not cover her eyes
    if car == "kart":                                   # red helmet with a visor (and cat ears, for the cat)
        for sx in ((-1, 1) if sp.get("ears") == "point" else ()):
            d.polygon([(hx + sx * 9, yh - 22), (hx + sx * 8, yh - 31), (hx + sx * 3, yh - 26)], fill=(220, 56, 68, 255), outline=(150, 30, 46, 255))
        hc, hcd, vis = v.get("helmet", ((226, 60, 72, 255), (150, 30, 46, 255), (40, 40, 56, 255)))
        E(d, hx - 9, yh - 27, hx + 9, yh - 19, hc, hcd)
        R(d, hx - 8, yh - 20, hx + 8, yh - 19, vis)
    elif car == "hatch":                                # an everyday car: nothing on her head
        pass
    elif car == "jeep":                                 # leather cap, ear flaps in the wind, goggles
        E(d, hx - 9, yh - 27, hx + 9, yh - 17, (140, 96, 56, 255), (96, 62, 34, 255))
        for sx in (-1, 1):
            d.polygon([(hx + sx * 9, yh - 21), (hx + sx * 16, yh - 17), (hx + sx * 10, yh - 11)], fill=(120, 80, 46, 255), outline=(90, 58, 32, 255))
        for ex in (hx - 5, hx + 4):
            E(d, ex - 3, yh - 21, ex + 3, yh - 15, (150, 200, 240, 255), (230, 190, 60, 255))
    elif car == "bobsled":                              # ice goggles
        R(d, hx - 10, yh - 19, hx + 10, yh - 17, (80, 190, 220, 255))
        for ex in (hx - 5, hx + 4):
            E(d, ex - 3, yh - 21, ex + 3, yh - 14, (190, 236, 252, 255), (60, 160, 200, 255))
    elif car == "hotrod":                               # sunglasses
        R(d, hx - 9, yh - 19, hx - 2, yh - 14, (20, 20, 30, 255)); R(d, hx + 2, yh - 19, hx + 9, yh - 14, (20, 20, 30, 255))
        d.line((hx - 2, yh - 17, hx + 2, yh - 17), fill=(20, 20, 30, 255))
        px(d, hx - 7, yh - 18, (190, 190, 230, 255)); px(d, hx + 4, yh - 18, (190, 190, 230, 255))
    else:
        hat(d, hx, yh - 25, "straw")


def racing_car(sp, v):
    fr = []
    car = v["car"]
    for i in range(6):
        im, d = new(56, 36)
        bob = i % 2
        hx, yh = 27, 36 - bob
        if car == "hatch":
            hx, yh = 31, 30 - bob                                                  # at the wheel, her face in the window
        for k in range(3):                                                         # speed lines
            x0 = (i * 6 + k * 7) % 20
            d.line((x0, 14 + k * 6, x0 + 7, 14 + k * 6), fill=(214, 222, 238, 255))
        if car == "hatch":                                                         # drawn apart, seen through the window
            layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
            head(M.draw_on(layer), hx, yh, sp, "open" if i % 2 else "happy", "w", 0)
        else:
            head(d, hx + (1 if i % 2 else 0), yh, sp, "open" if i % 2 else "happy", "o", 1)
        _gear(d, hx + (1 if i % 2 else 0), yh, sp, v)
        c = v["car_c"]; cd = shade(c, 0.62); cl = shade(c, 1.25)
        if car == "kart":
            d.rounded_rectangle((8, 25 - bob, 47, 33 - bob), radius=3, fill=c, outline=cd)
            d.polygon([(45, 26 - bob), (55, 31 - bob), (55, 33 - bob), (45, 33 - bob)], fill=c, outline=cd)
            R(d, 49, 33 - bob, 55, 34 - bob, BLACK)
            d.polygon([(3, 22 - bob), (11, 23 - bob), (11, 26 - bob), (5, 26 - bob)], fill=cd)
            d.line((4, 22 - bob, 10, 23 - bob), fill=cl)
            d.line((13, 29 - bob, 43, 29 - bob), fill=v.get("stripe", WHITE))
            E(d, 22, 26 - bob, 28, 32 - bob, v.get("stripe", WHITE), cd)
            wheel(d, 14, 32 - bob, 5, i); wheel(d, 43, 32 - bob, 4, i)
        elif car == "hatch":                                                        # her small raised city car (no badge)
            y = -bob
            body = [(5, 13 + y), (12, 6 + y), (36, 5 + y), (44, 14 + y), (52, 17 + y), (54, 21 + y), (54, 28 + y), (5, 28 + y)]
            d.polygon(body, fill=c, outline=cd)                                         # lavender body
            d.polygon([(5, 13 + y), (12, 6 + y), (20, 5 + y), (16, 16 + y), (14, 28 + y), (5, 28 + y)], fill=BLACK)   # black rear
            d.line((12, 5 + y, 36, 4 + y), fill=BLACK, width=2)                         # black roof
            window = [(22, 7 + y), (35, 7 + y), (42, 15 + y), (22, 15 + y)]
            d.polygon(window, fill=(60, 66, 86, 255))                                   # side window (she shows through it)
            d.polygon([(14, 8 + y), (19, 7 + y), (17, 14 + y), (12, 14 + y)], fill=(30, 32, 40, 255))   # dark rear glass
            d.line((21, 6 + y, 21, 16 + y), fill=BLACK)                                 # pillar behind her
            d.line((36, 5 + y, 43, 15 + y), fill=BLACK)                                 # windscreen pillar
            mask = Image.new("L", im.size, 0)
            M.draw_on(mask).polygon(window, fill=255)
            im.paste(layer, (0, 0), Image.composite(layer, Image.new("RGBA", im.size, (0, 0, 0, 0)), mask).getchannel("A"))
            d.line((31, 16 + y, 31, 26 + y), fill=cd)                                   # the door
            R(d, 34, 18 + y, 37, 18 + y, cd)                                            # handle
            R(d, 43, 16 + y, 45, 17 + y, BLACK)                                         # mirror
            d.line((48, 18 + y, 53, 19 + y), fill=(235, 240, 255, 255), width=2)        # thin headlight
            R(d, 6, 14 + y, 7, 19 + y, (220, 50, 60, 255))                              # tail light
            d.line((6, 27 + y, 53, 27 + y), fill=BLACK, width=2)                        # black sills
            for wx in (16, 45):                                                         # black arches, big light wheels
                d.pieslice((wx - 9, 20 + y, wx + 9, 38 + y), 180, 360, fill=BLACK)
                E(d, wx - 6, 23 + y, wx + 6, 35 + y, BLACK)
                E(d, wx - 4, 25 + y, wx + 4, 33 + y, (214, 218, 228, 255))
                E(d, wx - 2, 27 + y, wx + 2, 31 + y, (40, 40, 48, 255))
                for k in range(5):                                                      # five spokes, turning
                    ang = 2 * math.pi * (k / 5 + i / 12)
                    d.line((wx, 29 + y, wx + round(3.6 * math.cos(ang)), 29 + y + round(3.6 * math.sin(ang))), fill=(40, 40, 48, 255))
        elif car == "jeep":
            R(d, 8, 23 - bob, 48, 33 - bob, c, cd)
            R(d, 38, 23 - bob, 48, 28 - bob, cl)
            d.line([(17, 23 - bob), (17, 11), (34, 11), (34, 23 - bob)], fill=(70, 74, 88, 255), width=2)
            E(d, 45, 25 - bob, 49, 29 - bob, (255, 236, 130, 255), cd)
            E(d, 2, 25 - bob, 9, 32 - bob, BLACK); spoke(d, 5, 28 - bob, 4, i)
            wheel(d, 16, 33 - bob, 5, i); wheel(d, 41, 33 - bob, 5, i)
        elif car == "bobsled":
            d.polygon([(6, 29 - bob), (10, 23 - bob), (46, 23 - bob), (55, 27 - bob), (50, 33 - bob), (8, 33 - bob)], fill=c, outline=cd)
            d.line((12, 28 - bob, 48, 28 - bob), fill=cl)
            R(d, 20, 25 - bob, 26, 26 - bob, WHITE)
            d.line([(3, 35 - bob), (50, 35 - bob), (55, 31 - bob)], fill=SILVER, width=2)
            for xx in (14, 40):
                d.line((xx, 33 - bob, xx, 35 - bob), fill=GREY_D)
            for k in range(3):
                px(d, (i * 3 + k * 5) % 12, 31 + (k % 2) * 3, WHITE)
        elif car == "hotrod":
            d.polygon([(3, 29 - bob), (9, 24 - bob), (41, 24 - bob), (47, 27 - bob), (55, 29 - bob), (55, 33 - bob), (3, 33 - bob)], fill=c, outline=cd)
            for k, fx in enumerate((14, 22, 30, 38)):                                   # flames
                fl = 3 + ((i + k) % 3)
                d.polygon([(fx - 4, 33 - bob), (fx, 33 - bob - fl - 2), (fx + 4, 33 - bob)], fill=(255, 150, 40, 255))
                d.polygon([(fx - 2, 33 - bob), (fx, 33 - bob - fl), (fx + 2, 33 - bob)], fill=(255, 226, 90, 255))
            R(d, 0, 25 - bob, 3, 27 - bob, SILVER); R(d, 0, 29 - bob, 3, 31 - bob, SILVER)
            if i % 2:
                px(d, 0, 22 - bob, (255, 170, 60, 255)); px(d, 1, 23 - bob, (255, 226, 90, 255))
            wheel(d, 13, 32 - bob, 6, i); wheel(d, 46, 33 - bob, 4, i)
        else:                                                                           # bamboo soapbox cart
            R(d, 10, 24 - bob, 46, 33 - bob, c, cd)
            for yy in (27, 30):
                d.line((10, yy - bob, 46, yy - bob), fill=cd)
            d.line((8, 33 - bob, 8, 12 - bob), fill=(110, 170, 80, 255), width=2)
            d.polygon([(10, 13 - bob), (18, 11 - bob), (14, 17 - bob)], fill=(122, 192, 102, 255), outline=(70, 130, 60, 255))
            d.line((6, 32 - bob, 12, 34 - bob), fill=WOOD_D)
            wheel(d, 17, 34 - bob, 3, i); wheel(d, 40, 34 - bob, 3, i)
        fr.append(fit_stage(im))
    return fr


# ---------- 6. trumpet (the instrument command): one instrument for each character ----------
def trumpet(sp, v):
    fr = []
    kind = v["instr"]
    for i in range(8):
        im, d = new(44, 32)
        cx, by = (22 if kind == "violin" else 14), 30
        sw = math.sin(2 * math.pi * i / 8)
        bob = 1 if kind == "flute" and i % 4 in (1, 2) else 0
        hy = by - bob
        # the player
        if kind == "violin":
            char(d, cx, by, sp, "happy", "w", tail=i * 0.7, tilt=-1)
        elif kind == "drum":
            char(d, cx, by, sp, "happy", "o" if i % 2 else "w", arm_r=7 if i % 2 else 3, arm_l=3 if i % 2 else 7, tail=i * 1.3)
        elif kind == "flute":
            char(d, cx, hy, sp, "happy", "o", tail=i * 0.7, tilt=1)
        elif kind == "guitar":
            char(d, cx, by, sp, "happy", "w", tail=i * 0.7, tilt=1 if i % 2 else 0)
        else:
            char(d, cx, by, sp, "happy", "o", tail=i * 0.7, tilt=1)
        # the instrument
        if kind == "sax":                                                                  # golden saxophone
            sh = round(sw)
            d.line([(cx + 1, hy - 12), (cx + 5, hy - 13)], fill=(60, 40, 20, 255), width=2)
            d.line([(cx + 5, hy - 13), (cx + 10, hy - 12), (cx + 11, hy - 8)], fill=GOLD_D, width=3)
            d.polygon([(cx + 9, hy - 9), (cx + 14, hy - 9), (cx + 15, hy - 1), (cx + 9, hy - 1)], fill=GOLD, outline=GOLD_D)
            for k in range(4):
                px(d, cx + 12, hy - 8 + k * 2, WHITE)
            d.polygon([(cx + 9, hy - 2), (cx + 15, hy - 2), (cx + 22 + sh, hy - 9), (cx + 17 + sh, hy - 12)], fill=GOLD, outline=GOLD_D)
            E(d, cx + 17 + sh, hy - 13, cx + 23 + sh, hy - 8, (120, 70, 20, 255), GOLD_D)
        elif kind == "drum":                                                               # drum with bone sticks
            R(d, 25, 22, 41, 30, (212, 64, 70, 255), (140, 30, 40, 255))
            for k in range(5):
                d.line((26 + k * 3, 23, 28 + k * 3, 29), fill=WHITE)
            E(d, 25, 19, 41, 25, (242, 234, 214, 255), (170, 150, 120, 255))
            up = i % 2
            for k, (x0, y0) in enumerate(((cx + 6, hy - 6), (cx + 8, hy - 9))):   # a stick in each paw, low at the side, hitting in turn
                hit = (k == 0) == (up == 1)
                x1, y1 = (28 if k == 0 else 37), (20 if hit else 13)
                d.line((x0, y0, x1, y1), fill=(120, 84, 52, 255), width=3)
                d.line((x0, y0, x1, y1), fill=(246, 240, 222, 255), width=1)
                E(d, x1 - 1, y1 - 1, x1 + 1, y1 + 1, (246, 240, 222, 255), (120, 84, 52, 255))
                E(d, x0 - 2, y0 - 2, x0 + 2, y0 + 2, sp["limb"], sp["fur_d"])         # the paw holding it
            if up == 0:
                d.line((22, 17, 20, 15), fill=GREY); d.line((44, 17, 46, 15), fill=GREY)
        elif kind == "violin":                                     # a cello: standing on the floor, the bow across the strings
            wood, wd = (176, 100, 44, 255), (104, 58, 26, 255)
            ax, ay = cx - 10, hy                                   # the spike on the floor
            ux, uy = 0.17, -0.985                                  # up the cello, leaning a little towards the penguin
            nx, ny = -uy, ux
            P = lambda u, w=0.0: (ax + ux * u + nx * w, ay + uy * u + ny * w)
            d.line([P(0), P(2)], fill=GREY_D, width=1)             # the spike
            prof = [(2, 3.0), (3, 4.6), (5, 5.0), (7, 4.0), (9, 3.2), (11, 3.8), (13, 4.0), (15, 3.0), (16, 1.6)]   # two bouts and a waist
            body = [P(u, w) for u, w in prof] + [P(u, -w) for u, w in reversed(prof)]
            d.polygon(body, fill=wood, outline=wd)
            for side in (-1.6, 1.6):                               # the f-holes
                fx_, fy_ = P(9, side)
                d.line([(fx_, fy_ - 1), (fx_, fy_ + 1)], fill=(60, 34, 16, 255))
            d.line([P(16), P(24)], fill=wd, width=2)               # the neck
            sx_, sy_ = P(25)
            E(d, round(sx_) - 1, round(sy_) - 1, round(sx_) + 1, round(sy_) + 1, wd)   # the scroll
            d.line([P(3), P(23)], fill=(232, 210, 170, 255))      # the strings
            hxb, hyb = cx + 6 + round(4 * sw), hy - 9              # the bow, held by the right flipper, sliding left and right
            bx_, by_ = P(7)
            L = math.hypot(bx_ - hxb, by_ - hyb) or 1
            ex_, ey_ = bx_ + (bx_ - hxb) / L * 5, by_ + (by_ - hyb) / L * 5
            d.line([(hxb, hyb), (ex_, ey_)], fill=(204, 168, 108, 255), width=1)
            d.line([(hxb, hyb + 1), (ex_, ey_ + 1)], fill=WHITE)
            E(d, hxb - 2, hyb - 2, hxb + 2, hyb + 2, sp["limb"], sp["fur_d"])
        elif kind == "flute":                                                              # silver flute
            R(d, cx + 1, hy - 14, cx + 25, hy - 11, SILVER, GREY_D)
            R(d, cx + 1, hy - 14, cx + 4, hy - 11, (170, 176, 196, 255), GREY_D)
            for k in range(5):
                E(d, cx + 8 + k * 3, hy - 13, cx + 9 + k * 3, hy - 12, INK)
            px(d, cx + 25, hy - 13, GREY_D); px(d, cx + 25, hy - 12, GREY_D)
        else:                                                                              # acoustic guitar
            E(d, cx - 1, hy - 10, cx + 11, hy - 1, (176, 112, 56, 255), (110, 64, 30, 255))
            E(d, cx + 5, hy - 13, cx + 15, hy - 5, (176, 112, 56, 255), (110, 64, 30, 255))
            E(d, cx + 6, hy - 9, cx + 9, hy - 6, (50, 30, 20, 255))
            d.line((cx + 12, hy - 11, cx + 25, hy - 22), fill=(80, 50, 30, 255), width=2)
            R(d, cx + 24, hy - 25, cx + 28, hy - 20, (60, 36, 20, 255))
            hy2 = hy - 7 + round(3 * sw)
            E(d, cx + 3, hy2 - 2, cx + 7, hy2 + 2, sp["limb"], sp["fur_d"])
        for k in range(2):                                                                 # notes floating up
            ph = (i + k * 4) % 8
            y = 12 - ph * 2
            if y >= 0:
                note(d, 33 + k * 5 + ph // 3, y, [(255, 120, 170, 255), (110, 150, 235, 255)][k] if kind != "flute" else (190, 150, 255, 255))
        fr.append(im)
    return fr


# ---------- 7. basketball: passes the ball over its head ----------
def _ball(d, x, y, a, c=BALL_O, dk=BALL_D):
    E(d, x - 3, y - 3, x + 3, y + 3, c, dk)
    for th in (a, a + math.pi / 2):
        d.line((x - round(3 * math.cos(th)), y - round(3 * math.sin(th)), x + round(3 * math.cos(th)), y + round(3 * math.sin(th))), fill=dk)
    px(d, x - 1, y - 2, (255, 190, 140, 255))


def basketball(sp, v):
    fr = []
    n = 12
    for i in range(n):
        im, d = new(44, 34)
        a = 2 * math.pi * i / n
        bx = 22 + round(14 * math.cos(a))
        top = math.sin(a) > 0
        byy = round(26 - 22 * math.sin(a)) if top else round(27 + 3 * abs(math.sin(a)))
        right = math.cos(a) > 0
        char(d, 22, 33, sp, "happy" if top else "open", "w", arm_r=6 if (right and top) else 2, arm_l=6 if (not right and top) else 2,
             tail=i * 0.9, tilt=1 if right else -1, look=1 if right else -1)
        if not top:
            E(d, bx - 4, 32, bx + 4, 33, SHADOW)
        _ball(d, bx, byy, a)
        if i == n // 4:
            sparkle(d, 31, 2)
        fr.append(im)
    return fr


# ---------- 8. skateboard: rolls and does an ollie ----------
def skateboard(sp, v):
    fr = []
    for i in range(10):
        im, d = new(40, 38)
        lift = [0, 0, 1, 2, 3, 3, 2, 1, 0, 0][i]
        cx, by = 20, 32 - lift
        for k in range(2):
            x0 = (i * 4 + k * 5) % 10
            d.line((x0, 24 + k * 5, x0 + 4, 24 + k * 5), fill=(210, 216, 232, 255))
        if lift:
            E(d, cx - 9, 36, cx + 9, 37, SHADOW)
        char(d, cx, by, sp, "happy" if lift else "open", "w", arm_r=3, arm_l=3, tail=i * 1.0, tilt=1 if i in (2, 3) else 0)
        dk, wc = shade(v["deck"], 0.6), v["wheel"]
        R(d, cx - 12, by + 1, cx + 12, by + 2, v["deck"], dk)
        R(d, cx + 10, by, cx + 13, by + 1, v["deck"], dk)
        R(d, cx - 13, by, cx - 10, by + 1, v["deck"], dk)
        for wx in (cx - 8, cx + 8):
            E(d, wx - 1, by + 3, wx + 1, by + 5, wc, shade(wc, 0.6))
        if lift == 3 and i == 4:
            sparkle(d, cx + 12, 3)
        fr.append(fit_stage(im))
    return fr


# ---------- 9. soccer: juggles a ball with head and foot ----------
def _football(d, x, y, a):
    E(d, x - 4, y - 4, x + 4, y + 4, WHITE, GREY_D)
    for ox, oy in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):          # the central pentagon
        px(d, x + ox, y + oy, INK)
    for k in range(5):                                                   # five patches around it, turning
        th = a + k * 2 * math.pi / 5
        px(d, x + round(3.3 * math.cos(th)), y + round(3.3 * math.sin(th)), INK)


def soccer(sp, v):
    fr = []
    path = [(18, 5), (22, 12), (26, 19), (28, 25), (33, 18), (36, 10), (33, 5), (28, 4), (23, 4), (18, 5)]
    for i, (bx, byy) in enumerate(path):
        im, d = new(48, 32)
        rp = [0, 0, 2, 4, 2, 0, 0, 0, 0, 0][i]
        char(d, 18, 30, sp, "happy" if i in (3, 4, 9, 0) else "open", "w", paws=(0, rp), tail=i * 0.8,
             tilt=1 if 1 <= i <= 4 else 0, look=1)
        _football(d, bx, byy, i * 0.8)
        if i == 3:
            sparkle(d, 25, 22)
        fr.append(im)
    return fr


# ---------- 10. sailing: a boat of its own ----------
def _sail(d, v, x0, y0, bob, i):
    boat = v["boat"]
    s1, s2 = v["sail"]
    mast = WOOD_D
    d.line((x0, y0 - 4 + bob, x0, y0 + 24 + bob), fill=mast, width=2)
    if boat == "viking":                                    # striped square sail
        for k in range(6):
            xs = x0 + 2 + k * 2
            col = s1 if k % 2 == 0 else s2
            d.line((xs, y0 + 1 + bob, xs, y0 + 17 + bob - (k % 2)), fill=col, width=2)
        d.line((x0 + 1, y0 + bob, x0 + 14, y0 + bob), fill=mast)
        d.polygon([(x0, y0 - 5 + bob), (x0 + 5, y0 - 4 + bob), (x0, y0 - 2 + bob)], fill=RED)
    elif boat == "pirate":                                  # black sail with crossbones
        d.polygon([(x0 + 1, y0 + 1 + bob), (x0 + 14, y0 + 2 + bob), (x0 + 14, y0 + 16 + bob), (x0 + 7, y0 + 18 + bob), (x0 + 1, y0 + 16 + bob)], fill=s1, outline=(10, 10, 16, 255))
        E(d, x0 + 5, y0 + 5 + bob, x0 + 10, y0 + 10 + bob, s2)
        for ox, oy in ((6, 7), (9, 7)):
            px(d, x0 + ox, y0 + oy + bob, s1)
        d.line((x0 + 3, y0 + 12 + bob, x0 + 12, y0 + 15 + bob), fill=s2); d.line((x0 + 3, y0 + 15 + bob, x0 + 12, y0 + 12 + bob), fill=s2)
    elif boat == "ice":                                     # white triangular sail with a blue stripe
        d.polygon([(x0 + 1, y0 + bob), (x0 + 1, y0 + 18 + bob), (x0 + 14, y0 + 18 + bob)], fill=s1, outline=(120, 170, 220, 255))
        d.line((x0 + 2, y0 + 12 + bob, x0 + 10, y0 + 17 + bob), fill=s2, width=2)
    elif boat == "ghost":                                   # tattered ghostly sail with two eye holes
        pts = [(x0 + 1, y0 + 1 + bob), (x0 + 14, y0 + 1 + bob), (x0 + 14, y0 + 17 + bob)]
        for k in range(5):
            pts.append((x0 + 14 - k * 3 - 2, y0 + 17 + bob + (2 if k % 2 == 0 else -1)))
        pts.append((x0 + 1, y0 + 17 + bob))
        d.polygon(pts, fill=s1, outline=(150, 140, 190, 255))
        R(d, x0 + 4, y0 + 6 + bob, x0 + 5, y0 + 9 + bob, s2); R(d, x0 + 9, y0 + 6 + bob, x0 + 10, y0 + 9 + bob, s2)
        px(d, x0 + 7, y0 + 12 + bob, s2)
        if i % 2 == 0:                                      # the flickering lantern
            E(d, x0 - 4, y0 + 8 + bob, x0 - 1, y0 + 12 + bob, (255, 224, 110, 255), (220, 170, 40, 255))
        else:
            E(d, x0 - 4, y0 + 9 + bob, x0 - 1, y0 + 12 + bob, (255, 200, 80, 255), (220, 150, 30, 255))
        d.line((x0 - 3, y0 + 3 + bob, x0 - 3, y0 + 8 + bob), fill=GREY_D)
    else:                                                   # a big green leaf
        d.polygon([(x0 + 1, y0 + 17 + bob), (x0 + 3, y0 + 6 + bob), (x0 + 14, y0 + 1 + bob), (x0 + 13, y0 + 13 + bob)], fill=s1, outline=s2)
        d.line((x0 + 1, y0 + 17 + bob, x0 + 13, y0 + 2 + bob), fill=s2)


def _hull(d, v, bob, i):
    boat = v["boat"]
    h = v["hull"]; hd = shade(h, 0.6)
    if boat == "raft":                                      # bamboo logs tied together
        for k in range(3):
            y = 28 + k * 3 + bob
            R(d, 8, y, 48, y + 2, h, hd)
            for xx in (14, 26, 38):
                d.line((xx, y, xx, y + 2), fill=hd)
        for xx in (20, 34):
            d.line((xx, 27 + bob, xx, 35 + bob), fill=(120, 80, 40, 255))
        return
    pts = [(5, 25 + bob), (8, 31 + bob), (14, 36 + bob), (42, 36 + bob), (48, 31 + bob), (52, 24 + bob), (46, 28 + bob), (12, 28 + bob)]
    d.polygon(pts, fill=h, outline=hd)
    d.line((10, 31 + bob, 47, 31 + bob), fill=hd)
    if boat == "viking":
        for xx in (16, 24, 32, 40):
            E(d, xx - 2, 29 + bob, xx + 2, 33 + bob, (212, 64, 70, 255) if (xx // 8) % 2 else (240, 220, 120, 255), hd)
    elif boat == "pirate":
        for xx in (18, 28, 38):
            R(d, xx - 1, 32 + bob, xx + 1, 33 + bob, BLACK)
    elif boat == "ice":
        d.line((12, 33 + bob, 44, 33 + bob), fill=WHITE)


def sailing(sp, v):
    fr = []
    for i in range(8):
        im, d = new(56, 40)
        bob = round(math.sin(2 * math.pi * i / 8))
        cx, by = 22, 33 + bob
        char(d, cx, by, sp, "happy" if i % 4 < 2 else "open", "w", arm_r=(4 if i % 2 else None), tail=i * 0.8, look=1)
        yt = headline(sp, by) - 25
        b = v["boat"]
        if b == "pirate":                                   # bandana and eye patch
            d.polygon([(cx - 9, yt + 3), (cx, yt - 3), (cx + 9, yt + 3), (cx + 9, yt + 5), (cx - 9, yt + 5)], fill=RED, outline=(150, 30, 40, 255))
            d.polygon([(cx + 9, yt + 4), (cx + 14, yt + 8), (cx + 10, yt + 9)], fill=RED)
            E(d, cx - 7, headline(sp, by) - 19, cx - 3, headline(sp, by) - 15, BLACK)
        elif b == "ice":                                    # captain's cap
            E(d, cx - 8, yt - 4, cx + 8, yt + 3, WHITE, GREY_D)
            R(d, cx - 8, yt, cx + 8, yt + 1, NAVY)
            R(d, cx - 3, yt + 1, cx + 5, yt + 2, BLACK)
            px(d, cx, yt - 1, GOLD); px(d, cx + 1, yt - 1, GOLD)
        elif b == "raft":
            hat(d, cx, yt, "straw")
        _sail(d, v, 38, 7, bob, i)
        _hull(d, v, bob, i)
        for x in range(56):                                 # moving water
            y = 36 + round(1.3 * math.sin(0.55 * x + i * 0.8))
            for yy in range(y, 40):
                px(d, x, yy, WATER)
            px(d, x, y, WATER_L if (x + i) % 6 in (0, 1) else WATER)
        fr.append(fit_stage(im))
    return fr


# ---------- Chiaretta: she sings (instead of an instrument) and plays table football (instead of basketball) ----------
MIC, MIC_D, MIC_GRILL = (40, 40, 48, 255), (20, 20, 26, 255), (190, 194, 206, 255)


def singing(sp, v):
    """With a microphone in her hand, singing; notes float up."""
    fr = []
    for i in range(8):
        im, d = new(44, 32)
        cx, by = 18, 30
        sway = (0, 1, 1, 0, 0, -1, -1, 0)[i]
        char(d, cx + sway, by, sp, "happy" if i % 4 in (1, 2) else "open", "o" if i % 2 == 0 else "w", tilt=sway)
        mx, my = cx + sway + 4, by - 15                                     # the microphone, near her mouth
        d.line((mx, my + 2, mx + 2, my + 8), fill=MIC, width=2)
        E(d, mx - 2, my - 2, mx + 2, my + 2, MIC_GRILL, MIC_D)
        E(d, mx, my + 6, mx + 3, my + 9, sp["fur"], sp["fur_d"])            # her hand holding it
        for k in range(3):                                                  # notes
            ph = (i + k * 3) % 8
            y = 14 - ph * 2
            if y >= 0:
                note(d, 28 + k * 4 + ph // 3, y, [(242, 154, 31, 255), (190, 150, 255, 255), (255, 120, 170, 255)][k])
        fr.append(im)
    return fr


FOOS_WOOD, FOOS_WOOD_D, FOOS_FIELD = (150, 96, 56, 255), (100, 62, 34, 255), (64, 150, 82, 255)


def foosball(sp, v):
    """At the table-football table, on her side of it. Goals at the left and right ends, 8 rods across the table with the
    red and blue players in the usual order; the blue rods are hers (handles on her side), the red ones have their
    handles on the far side. She grips two blue rods and twists them; the ball runs."""
    fr = []
    n = 10
    RED, BLUE = (232, 72, 64, 255), (70, 120, 220, 255)
    order = [RED, RED, BLUE, RED, BLUE, RED, BLUE, BLUE]          # red goal on the left, blue goal on the right
    COUNT = [1, 2, 3, 5, 5, 3, 2, 1]                              # goalie 1, defence 2, midfield 5, attack 3 (by the other goal)
    PLAYERS = {1: (30,), 2: (28, 32), 3: (27, 30, 33), 5: (26, 28, 30, 32, 34)}
    for i in range(n):
        im, d = new(52, 37)
        cx, by = 26, 33
        twist = i % 2
        char(d, cx, by, sp, "happy" if i in (4, 5) else "open", "o" if i in (4, 5) else "w", look=(-1, 0, 1, 1, 0, 0, -1, -1, 0, 1)[i])
        d.rectangle((4, 24, 48, 36), fill=FOOS_WOOD, outline=FOOS_WOOD_D)    # the table
        d.rectangle((6, 25, 46, 34), fill=FOOS_FIELD)
        d.line((26, 25, 26, 34), fill=(200, 236, 200, 255))                  # halfway line
        R(d, 5, 27, 6, 32, WHITE); R(d, 46, 27, 47, 32, WHITE)                # goals, left and right
        xs = [9 + k * 5 for k in range(8)]                                    # 8 rods across the table
        for k, (rx, team) in enumerate(zip(xs, order)):
            mine = team == BLUE                                               # (lei tiene i blu)
            d.line((rx, 22 if mine else 25, rx, 36 if not mine else 34), fill=(196, 200, 212, 255))
            if mine:
                R(d, rx - 1, 21, rx + 1, 23, (30, 28, 32, 255))                # her handle, on her side
            kick = (twist + k) % 2 if mine else 0
            ys = PLAYERS[COUNT[k]]                                             # 1 by the goal, then 2, 5, 3
            for py in ys:                                                      # the little players
                R(d, rx - 1, py - (1 if len(ys) < 5 else 0), rx + (1 if kick else 0), py, team)
        bx = 14 + round(12 * (1 + math.sin(2 * math.pi * i / n)))            # the ball runs across
        E(d, bx - 1, 29, bx + 1, 31, WHITE, GREY_D)
        for sx, rx in ((-1, xs[2]), (1, xs[4])):                              # her hands on two blue handles
            d.line((cx + sx * 4, by - 12, rx, 22 + twist), fill=sp["fur"])
            E(d, rx - 1, 21 + twist, rx + 1, 23 + twist, sp["fur"], sp["fur_d"])
        if i in (4, 5):
            sparkle(d, 46, 10)
        fr.append(im)
    return fr


def actions(name: str) -> dict:
    """anim id -> (function(sp), fps) for the character `name` (cats, dogs, penguins, ghosts, pandas)."""
    v = VAR[name]
    mk = lambda fn: (lambda sp: fn(sp, v))   # noqa: E731
    return {
        "crab_walking": (mk(crab_walking), 10), "pointing": (mk(pointing), 8), "cloud": (mk(cloud), 8), "magnifier": (mk(magnifier), 8),
        "racing_car": (mk(racing_car), 12), "trumpet": (mk(trumpet), 8), "basketball": (mk(basketball), 12), "skateboard": (mk(skateboard), 10),
        "soccer": (mk(soccer), 10), "sailing": (mk(sailing), 7),
    } | ({"trumpet": (mk(singing), 6), "basketball": (mk(foosball), 8)} if name == "chiaretta" else {})
