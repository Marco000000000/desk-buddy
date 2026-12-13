"""Generate Desk Buddy's built-in sprites: "Bit", an original little robot.

Every animation is a horizontal PNG strip of square frames, listed in
sprites.json. These sprites are original and released under CC0 with the app.
Replace any of them by dropping your own strip + entry in the user sprite
folder (see README, "Sprite personalizzati").

    python tools/make_sprites.py            # writes deskbuddy/web/sprites/
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

S = 32  # frame size
OUT = Path(__file__).resolve().parent.parent / "deskbuddy" / "web" / "sprites"

# palette
T = (0, 0, 0, 0)
BODY = (59, 184, 168, 255)
BODY_D = (31, 112, 104, 255)
BODY_L = (140, 226, 212, 255)
EYE = (250, 250, 245, 255)
PUP = (24, 28, 34, 255)
ANT = (255, 204, 64, 255)
FOOT = (36, 52, 60, 255)
GREY = (150, 158, 168, 255)
GREY_D = (90, 98, 110, 255)
SCREEN = (120, 200, 255, 255)
RED = (220, 70, 60, 255)
YEL = (245, 200, 60, 255)
ORG = (235, 130, 50, 255)
WHITE = (245, 245, 245, 255)
BLACK = (30, 30, 30, 255)
BLUE = (70, 130, 220, 255)
CLOUD = (230, 236, 244, 255)
CLOUD_D = (180, 192, 208, 255)
WOOD = (150, 100, 60, 255)
WAVE = (70, 150, 220, 255)
NOTE = (255, 255, 255, 230)


def frame():
    im = Image.new("RGBA", (S, S), T)
    return im, ImageDraw.Draw(im)


def px(d, x, y, c):
    if 0 <= x < S and 0 <= y < S:
        d.point((int(x), int(y)), fill=c)


def rect(d, x0, y0, x1, y1, c):
    d.rectangle((int(x0), int(y0), int(x1), int(y1)), fill=c)


def bit(d, cx, by, eyes="open", look=0, squash=0, feet=0, arms=None, ant_wobble=0):
    """Draw Bit. cx = centre x, by = y of the feet line."""
    w, h = 16, 12 - squash
    x0, y0 = cx - w // 2, by - 2 - h
    # feet
    if feet != "none":
        lf = 1 if feet == 1 else 0
        rf = 1 if feet == 2 else 0
        rect(d, x0 + 3, by - 2 - lf, x0 + 5, by - lf, FOOT)
        rect(d, x0 + w - 6, by - 2 - rf, x0 + w - 4, by - rf, FOOT)
    # body: rounded box
    rect(d, x0 + 1, y0, x0 + w - 2, y0 + h - 1, BODY_D)
    rect(d, x0, y0 + 1, x0 + w - 1, y0 + h - 2, BODY_D)
    rect(d, x0 + 1, y0 + 1, x0 + w - 2, y0 + h - 2, BODY)
    rect(d, x0 + 2, y0 + 1, x0 + w - 4, y0 + 1, BODY_L)
    # antenna
    ax = cx + ant_wobble
    rect(d, cx, y0 - 3, cx, y0 - 1, BODY_D)
    rect(d, ax - 1, y0 - 5, ax + 1, y0 - 4, ANT)
    # face screen
    ey = y0 + 3 + (0 if squash < 2 else -1)
    lx, rx = x0 + 4, x0 + w - 7
    if eyes == "open":
        for ex in (lx, rx):
            rect(d, ex, ey, ex + 2, ey + 3, EYE)
            rect(d, ex + 1 + look, ey + 1, ex + 1 + look, ey + 2, PUP)
    elif eyes == "closed":
        for ex in (lx, rx):
            rect(d, ex, ey + 2, ex + 2, ey + 2, PUP)
    elif eyes == "happy":
        for ex in (lx, rx):
            px(d, ex, ey + 2, PUP); px(d, ex + 1, ey + 1, PUP); px(d, ex + 2, ey + 2, PUP)
    elif eyes == "down":
        for ex in (lx, rx):
            rect(d, ex, ey + 2, ex + 2, ey + 3, EYE)
            rect(d, ex + 1, ey + 3, ex + 1, ey + 3, PUP)
    # mouth
    if eyes == "happy":
        rect(d, cx - 2, ey + 6, cx + 1, ey + 6, PUP); px(d, cx - 3, ey + 5, PUP); px(d, cx + 2, ey + 5, PUP)
    elif h >= 10:
        rect(d, cx - 1, ey + 6, cx, ey + 6, BODY_D)
    # arms: list of (side, dx, dy) end points relative to shoulder
    for side, dx, dy in (arms or []):
        sx = x0 - 1 if side == "l" else x0 + w
        sy = y0 + h // 2
        steps = max(abs(dx), abs(dy), 1)
        for i in range(steps + 1):
            px(d, sx + round(dx * i / steps), sy + round(dy * i / steps), BODY_D)
    return x0, y0, w, h


def arm(d, x0, y0, x1, y1, hand=True):
    """A proper arm: from the shoulder to the hand, with a grey claw at the end."""
    d.line((x0, y0, x1, y1), fill=BODY_D, width=3)
    d.line((x0, y0, x1, y1), fill=BODY, width=1)
    if hand:
        d.rectangle((x1 - 1, y1 - 1, x1 + 1, y1 + 1), fill=GREY, outline=GREY_D)


def note(d, x, y):
    rect(d, x + 2, y, x + 2, y + 3, NOTE)
    rect(d, x, y + 3, x + 2, y + 4, NOTE)
    px(d, x + 3, y, NOTE)


def letter_z(d, x, y, c=WHITE):
    rect(d, x, y, x + 3, y, c); px(d, x + 2, y + 1, c); px(d, x + 1, y + 2, c); rect(d, x, y + 3, x + 3, y + 3, c)


def strip(frames):
    im = Image.new("RGBA", (S * len(frames), S), T)
    for i, f in enumerate(frames):
        im.paste(f, (i * S, 0))
    return im


GROUND = 29

# ---------------------------------------------------------------- animations


def a_walking():
    out = []
    for i in range(8):
        f, d = frame()
        cx = 8 + i * 2
        bit(d, cx, GROUND - (i % 2), feet=1 + i % 2, look=1, ant_wobble=-(i % 2))
        out.append(f)
    return out, 8


def a_crab_walking():
    out = []
    xs = [12, 14, 16, 18, 20, 18, 16, 14]
    for i, cx in enumerate(xs):
        f, d = frame()
        bit(d, cx, GROUND, feet=1 + i % 2, look=1 if i < 4 else -1,
            arms=[("l", -2, -3 + (i % 2)), ("r", 2, -3 + ((i + 1) % 2))])
        out.append(f)
    return out, 10


def a_waving():
    out = []
    for i in range(6):
        f, d = frame()
        a = [(-1, -6), (1, -6), (2, -5), (1, -6), (-1, -6), (0, -6)][i]
        bit(d, 16, GROUND, eyes="happy" if i in (2, 3) else "open", arms=[("l", -1, 3), ("r", a[0] + 2, a[1])])
        out.append(f)
    return out, 8


def a_jumping():
    ys = [0, 0, -3, -7, -9, -9, -7, -3, 0, 0]
    sq = [0, 2, 0, 0, 0, 0, 0, 0, 2, 0]
    out = []
    for y, s in zip(ys, sq):
        f, d = frame()
        bit(d, 16, GROUND + y, squash=s, feet="none" if y < 0 else 0, arms=[("l", -2, -2), ("r", 2, -2)] if y < -5 else None)
        out.append(f)
    return out, 12


def a_jumping_happy():
    ys = [0, -4, -8, -10, -8, -4, 0, 0]
    out = []
    for i, y in enumerate(ys):
        f, d = frame()
        bit(d, 16, GROUND + y, eyes="happy", feet="none" if y < 0 else 0, arms=[("l", -3, -4), ("r", 3, -4)])
        if i % 2 == 0:
            for sx, sy in ((4, 6), (27, 9), (6, 18), (26, 20)):
                px(d, sx, sy + (i % 4) // 2, ANT); px(d, sx + 1, sy + 1, YEL)
        out.append(f)
    return out, 10


def a_pointing():
    out = []
    for i in range(6):
        f, d = frame()
        bit(d, 13, GROUND, eyes="open" if i != 4 else "closed", look=1, arms=[("l", -1, 3)])
        ang = [60, 30, 0, -20, -20, -12][i]                     # the arm swings up from the shoulder and points
        ex, ey = 21 + round(8 * math.cos(math.radians(ang))), 21 + round(8 * math.sin(math.radians(ang)))
        arm(d, 21, 21, ex, ey)
        if ang <= 0:
            rect(d, ex + 2, ey, ex + 3, ey, GREY_D)               # one finger
        if i >= 2:                                              # just a "!" in its little circle
            by = 4 + (i % 2)
            d.ellipse((23, by - 4, 31, by + 4), fill=WHITE, outline=GREY_D)
            rect(d, 26, by - 2, 27, by, RED)
            rect(d, 26, by + 2, 27, by + 2, RED)
        out.append(f)
    return out, 6


def a_dancing():
    out = []
    for i in range(8):
        f, d = frame()
        lean = [-2, -1, 0, 1, 2, 1, 0, -1][i]
        up = i % 4 < 2
        bit(d, 16 + lean, GROUND - (1 if i % 2 else 0), eyes="happy", feet=1 + i % 2, ant_wobble=-lean // 2,
            arms=[("l", -3, -5 if up else 2), ("r", 3, 2 if up else -5)])
        note(d, 2 + (i % 3), 4 + (i % 2))
        note(d, 26 - (i % 2), 8 - (i % 3))
        out.append(f)
    return out, 8


def a_laptop():
    out = []
    for i in range(6):
        f, d = frame()
        bit(d, 16, 19, eyes="down", feet="none", arms=[("l", 2, 4), ("r", -2, 4)])
        rect(d, 7, 22, 24, 23, GREY)        # base
        rect(d, 9, 15, 22, 21, GREY_D)      # lid back
        rect(d, 10, 16, 21, 20, SCREEN if i % 3 else BODY_L)
        rect(d, 6, 24, 25, 24, GREY_D)
        if i % 2:
            px(d, 12 + i, 18, WHITE)
        out.append(f)
    return out, 6


def a_cloud():
    out = []
    for i in range(8):
        f, d = frame()
        dy = [0, -1, -1, 0, 1, 1, 0, 0][i]
        bit(d, 16, 20 + dy, eyes="happy" if i in (2, 3) else "open", feet="none")
        cy = 21 + dy
        for cx, r in ((10, 4), (16, 5), (22, 4)):
            d.ellipse((cx - r, cy - r + 3, cx + r, cy + r + 1), fill=CLOUD)
        rect(d, 6, cy + 4, 26, cy + 5, CLOUD_D)
        if i % 2 == 0:
            px(d, 9 + i, cy + 8, WAVE); px(d, 20 - i, cy + 9, WAVE)
        out.append(f)
    return out, 6


def a_magnifier():
    out = []
    for i in range(8):
        f, d = frame()
        look = [1, 1, 0, -1, -1, 0, 1, 1][i]
        bit(d, 13, GROUND, look=look, arms=[("l", -1, 3)])
        mx, my = 25 + [0, 1, 1, 0, -1, -1, 0, 0][i], 14 + [0, 0, -1, -1, 0, 0, 1, 0][i]
        hx, hy = mx - 1, my + 9                                  # the hand holds the handle below the lens
        d.line((mx - 2, my + 3, hx, hy), fill=WOOD, width=2)
        arm(d, 21, 21, hx, hy)
        d.ellipse((mx - 4, my - 4, mx + 4, my + 4), outline=GREY_D)
        d.ellipse((mx - 3, my - 3, mx + 3, my + 3), fill=(200, 230, 255, 120))
        px(d, mx - 2, my - 2, WHITE)
        out.append(f)
    return out, 6


def a_racing_car():
    out = []
    for i in range(6):
        f, d = frame()
        bit(d, 15, 21, eyes="happy", feet="none")
        rect(d, 4, 19, 27, 24, RED)
        rect(d, 22, 17, 27, 19, RED)
        rect(d, 5, 20, 26, 20, (255, 120, 110, 255))
        for wx in (8, 22):
            d.ellipse((wx - 3, 22, wx + 3, 28), fill=BLACK)
            px(d, wx + (1 if i % 2 else -1), 25, GREY)
        for k in range(3):
            y = 14 + k * 5
            x = (i * 3 + k * 4) % 6
            rect(d, x, y, x + 2, y, WHITE)
        out.append(f)
    return out, 12


def a_trumpet():
    out = []
    for i in range(6):
        f, d = frame()
        bit(d, 12, GROUND, eyes="closed" if i % 3 else "happy")
        t = 1 if i % 3 == 1 else 0                               # the horn bobs a little with the tune
        rect(d, 19, 23 - t, 26, 24 - t, YEL)                     # the tube, from the mouth
        d.polygon([(26, 21 - t), (30, 19 - t), (30, 28 - t), (26, 26 - t)], fill=YEL)
        rect(d, 21, 21 - t, 22, 22 - t, ORG)                     # a valve
        arm(d, 20, 21, 23, 24 - t)                               # the arm from the shoulder holds it
        note(d, 24 + (i % 2), 3 + i)
        if i > 2:
            note(d, 18, 2 + (i - 3))
        out.append(f)
    return out, 6


def a_basketball():
    out = []
    by = [24, 20, 14, 10, 14, 20, 24, 26]
    for i, y in enumerate(by):
        f, d = frame()
        bit(d, 11, GROUND, look=1, arms=[("l", -1, 3), ("r", 4, 1 if y > 20 else -3)])
        d.ellipse((21, y - 3, 27, y + 3), fill=ORG)
        rect(d, 24, y - 3, 24, y + 3, BLACK)
        rect(d, 21, y, 27, y, BLACK)
        out.append(f)
    return out, 10


def a_skateboard():
    out = []
    for i in range(8):
        f, d = frame()
        cx = 6 + i * 3
        bit(d, cx, 25, eyes="happy", feet="none", arms=[("l", -3, -1), ("r", 3, -1)])
        rect(d, cx - 9, 25, cx + 8, 26, WOOD)
        for wx in (cx - 6, cx + 5):
            rect(d, wx, 27, wx + 1, 28, BLACK)
        out.append(f)
    return out, 10


def a_soccer():
    out = []
    bx = [20, 20, 22, 25, 28, 31, 34, 20]
    by = [26, 26, 24, 21, 19, 18, 18, 26]
    for i in range(8):
        f, d = frame()
        bit(d, 12, GROUND, feet=2 if i in (1, 2) else 0, look=1)
        if i in (1, 2):
            rect(d, 18, 27, 19, 28, FOOT)
        x, y = bx[i], by[i]
        d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=WHITE)
        px(d, x, y, BLACK); px(d, x - 2, y - 1, BLACK); px(d, x + 1, y + 2, BLACK)
        out.append(f)
    return out, 10


def a_sailing():
    out = []
    for i in range(8):
        f, d = frame()
        dy = [0, -1, -1, 0, 1, 1, 0, 0][i]
        bit(d, 12, 22 + dy, eyes="happy" if i in (3, 4) else "open", feet="none", look=1)
        d.polygon([(4, 22 + dy), (28, 22 + dy), (24, 26 + dy), (8, 26 + dy)], fill=WOOD)
        rect(d, 19, 7 + dy, 19, 21 + dy, GREY_D)
        d.polygon([(20, 8 + dy), (28, 19 + dy), (20, 19 + dy)], fill=WHITE)
        for k in range(0, S, 6):
            x = (k + i) % S
            px(d, x, 28, WAVE); px(d, x + 1, 27, WAVE); px(d, x + 2, 28, WAVE)
        rect(d, 0, 29, S - 1, 31, (40, 100, 180, 200))
        out.append(f)
    return out, 6


def a_lurking():
    out = []
    xs = [40, 36, 32, 28, 26, 26, 26, 26, 28, 32, 36, 40]
    looks = [0, 0, -1, -1, -1, 0, 1, -1, -1, 0, 0, 0]
    for x, lk in zip(xs, looks):
        f, d = frame()
        bit(d, x, GROUND, look=lk, feet="none", arms=[("l", -1, 0)])
        out.append(f)
    return out, 6


def a_face():
    out = []
    for i in range(10):
        f, d = frame()
        look = [0, 0, 1, 1, 0, -1, -1, 0, 0, 0][i]
        blink = i == 8
        for ex in (6, 19):
            if blink:
                rect(d, ex, 15, ex + 6, 16, BODY)
            else:
                rect(d, ex, 9, ex + 6, 21, EYE)
                rect(d, ex + 2 + look * 2, 13, ex + 4 + look * 2, 17, PUP)
        out.append(f)
    return out, 4


def a_sleep():
    out = []
    for i in range(8):
        f, d = frame()
        sq = 1 if i % 4 in (1, 2) else 0
        bit(d, 14, GROUND, eyes="closed", squash=sq, feet=0)
        for k in range(2):
            t = (i + k * 4) % 8
            letter_z(d, 22 + t // 3, 14 - t * 1.5, (230, 240, 255, 255 - t * 25))
        out.append(f)
    return out, 3


ANIMS = {
    "walking": a_walking, "crab_walking": a_crab_walking, "waving": a_waving, "jumping": a_jumping,
    "jumping_happy": a_jumping_happy, "pointing": a_pointing, "dancing": a_dancing, "laptop": a_laptop,
    "cloud": a_cloud, "magnifier": a_magnifier, "racing_car": a_racing_car, "trumpet": a_trumpet,
    "basketball": a_basketball, "skateboard": a_skateboard, "soccer": a_soccer, "sailing": a_sailing,
    "lurking": a_lurking, "face": a_face, "sleep": a_sleep,
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {"_info": "Sprite di Desk Buddy: un PNG orizzontale per animazione, fotogrammi quadrati affiancati. "
                         "Sprite originali «Bit», CC0.", "size": S}
    for name, fn in ANIMS.items():
        frames, fps = fn()
        strip(frames).save(OUT / f"{name}.png")
        manifest[name] = {"file": f"{name}.png", "frames": len(frames), "fps": fps, "w": S, "h": S}
        if name not in ("face", "sleep"):
            manifest[name]["pingpong"] = True              # plays backwards at the end instead of restarting
    (OUT / "sprites.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(ANIMS)} animazioni scritte in {OUT}")


if __name__ == "__main__":
    main()
