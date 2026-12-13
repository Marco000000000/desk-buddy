"""GIF -> animazione per il firmware di Desk Buddy.

Il firmware disegna le animazioni come pixel art: una griglia di "celle" (4x4 pixel
sullo schermo da 2,4") dentro un palco di 55x37 celle, con al massimo 16 colori
(indice 0 = sfondo, cioè trasparente). È lo stesso formato delle animazioni già nel
firmware (splash_anim_def_t in firmware/src/splash_animations.h).

Da una GIF (o WebP/APNG animato, o un'immagine ferma) produce:
  <nome>.dba               file binario da mandare alla scheda (formato sotto)
  <nome>.h                 la stessa animazione come codice C da compilare nel firmware
  <nome>_anteprima.gif     come apparirà sullo schermo, a grandezza reale (4 px per cella)

Uso:
  python -m deskbuddy.gif_anim gatto.gif                       (o trascina la GIF su converti_gif.bat)
  python -m deskbuddy.gif_anim gatto.gif --larghezza 30 --colori 8 --nome gatto
  python -m deskbuddy.gif_anim *.gif --insieme custom_animations.h

Formato .dba (Desk Buddy Animation, versione 1), little endian:
  off  dim  campo
    0    4  "DBA1"
    4    1  versione = 1
    5    1  numero colori della tavolozza (1..16, compreso lo sfondo)
    6    1  w   larghezza in celle (1..55)
    7    1  h   altezza in celle (1..37)
    8    1  ox  posizione sul palco 55x37 (colonna)
    9    1  oy  posizione sul palco (riga)
   10    2  numero di frame
   12    2  loop_start  primo frame del ciclo
   14    2  loop_end    ultimo frame del ciclo (compreso); il bit 15 (0x8000) = andata e ritorno:
                     arrivata in fondo l'animazione torna indietro invece di ripartire da capo
                     (frame 0,1,..,n-1,n-2,..,1,0,1,...), senza ripetere il primo e l'ultimo
   16   24  nome, UTF-8, completato con zeri
   40   32  tavolozza: 16 colori RGB565 (indice 0 = sfondo)
   72  2*n  durata di ogni frame in ms
    .  n*ceil(w*h/2)  frame: 4 bit per cella, riga per riga, cella pari nel nibble alto
    .    4  CRC32 (zlib) di tutto quello che precede
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import struct
import sys
import zlib
from dataclasses import dataclass, field

try:
    from PIL import Image, ImageSequence
except ImportError:  # pragma: no cover
    Image = None

STAGE_W, STAGE_H = 55, 37      # palco del firmware, in celle
CELL_PX = 4                    # pixel per cella sullo schermo da 240 px
MAX_COLORS = 16
NAME_LEN = 24
MAGIC = b"DBA1"


@dataclass
class Anim:
    name: str
    w: int
    h: int
    ox: int
    oy: int
    palette: list            # [(r,g,b)] lunghezza 1..16, [0] = sfondo
    frames: list             # lista di bytes, w*h indici ciascuno
    holds: list              # ms per frame
    loop_start: int = 0
    loop_end: int = 0
    pingpong: bool = False   # andata e ritorno (bit 15 di loop_end nel .dba)
    notes: list = field(default_factory=list)

    @property
    def frame_bytes(self) -> int:
        return len(self.frames) * self.w * self.h

    @property
    def dba_bytes(self) -> int:
        return 72 + 2 * len(self.frames) + len(self.frames) * ((self.w * self.h + 1) // 2) + 4


# ─── utilità ───────────────────────────────────────────────────────────────────

def rgb565(c) -> int:
    r, g, b = c[:3]
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)


def parse_color(s: str):
    s = s.strip().lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", s):
        raise ValueError(f"colore non valido: {s!r} (usa #rrggbb)")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def safe_name(s: str) -> str:
    s = re.sub(r"[^0-9a-zA-Z_ -]+", "", s).strip().lower()
    return (s or "animazione")[:NAME_LEN - 1]


def c_ident(s: str) -> str:
    s = re.sub(r"[^0-9a-zA-Z]+", "_", s).strip("_").lower()
    return s if s and not s[0].isdigit() else f"a_{s}"


def _px(im):
    """Pixel di un'immagine come lista (getdata è deprecato da Pillow 12)."""
    f = getattr(im, "get_flattened_data", None)
    return list(f() if f else im.getdata())


def _pixel_grid(frames) -> int:
    """Pixel art ingrandita (es. 16x16 mostrata a 128x128): ritorna il lato del "pixel" (8)."""
    from math import gcd
    g = 0
    for im in frames[:4]:
        w, h = im.size
        px = im.load()
        for y in range(0, h, max(1, h // 24)):
            run = 1
            for x in range(1, w):
                if px[x, y] == px[x - 1, y]:
                    run += 1
                else:
                    g = gcd(g, run); run = 1
                    if g == 1:
                        return 1
        for x in range(0, w, max(1, w // 24)):
            run = 1
            for y in range(1, h):
                if px[x, y] == px[x, y - 1]:
                    run += 1
                else:
                    g = gcd(g, run); run = 1
                    if g == 1:
                        return 1
    return max(1, g)


def _dist2(a, b) -> int:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2


# ─── lettura e conversione ────────────────────────────────────────────────────

def load_frames(path: str, max_frames: int):
    """Frame già composti (Pillow gestisce i "disposal" delle GIF) + durate in ms."""
    im = Image.open(path)
    frames, holds = [], []
    for fr in ImageSequence.Iterator(im):
        d = fr.info.get("duration", im.info.get("duration", 100)) or 100
        frames.append(fr.convert("RGBA"))
        holds.append(max(20, int(d)))
        if len(frames) >= max_frames:
            break
    return frames, holds


def _background(frames, bg_opt: str, tol: int):
    """Ritorna (colore_sfondo, funzione 'è sfondo?')."""
    has_alpha = any(f.getextrema()[3][0] < 128 for f in frames)
    if bg_opt == "trasparente" or (bg_opt == "auto" and has_alpha):
        return (0, 0, 0), lambda p: p[3] < 128
    if bg_opt == "auto":
        f = frames[0]
        w, h = f.size
        px = f.load()
        border = [px[x, 0] for x in range(w)] + [px[x, h - 1] for x in range(w)] + \
                 [px[0, y] for y in range(h)] + [px[w - 1, y] for y in range(h)]
        counts = {}
        for p in border:
            counts[p[:3]] = counts.get(p[:3], 0) + 1
        bg = max(counts, key=counts.get)
    else:
        bg = parse_color(bg_opt)
    t2 = tol * tol * 3
    return bg, lambda p, bg=bg: p[3] < 128 or _dist2(p, bg) <= t2


def convert(path: str, *, name: str | None = None, max_w: int = STAGE_W, max_h: int = STAGE_H,
            colors: int = MAX_COLORS, background: str = "auto", tolerance: int = 24,
            resample: str = "auto", speed: int = 100, max_frames: int = 120,
            loop: str | None = None, align: str = "basso") -> Anim:
    if Image is None:
        raise RuntimeError("Serve Pillow: pip install pillow")
    max_w = max(1, min(STAGE_W, max_w))
    max_h = max(1, min(STAGE_H, max_h))
    colors = max(2, min(MAX_COLORS, colors))
    notes = []

    frames, holds = load_frames(path, max_frames)
    if len(frames) >= max_frames:
        notes.append(f"tenuti solo i primi {max_frames} frame")
    bg, is_bg = _background(frames, background, tolerance)

    # 1) Maschera: sfondo -> alpha 0, così il ridimensionamento non "sporca" i bordi.
    masked = []
    for f in frames:
        data = [(0, 0, 0, 0) if is_bg(p) else (p[0], p[1], p[2], 255) for p in _px(f)]
        m = Image.new("RGBA", f.size)
        m.putdata(data)
        masked.append(m)

    # 2) Ritaglio comune a tutti i frame (in pixel sorgente).
    box = None
    for m in masked:
        b = m.getchannel("A").getbbox()
        if b:
            box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]),
                                         max(box[2], b[2]), max(box[3], b[3]))
    if box is None:
        raise ValueError("l'immagine sembra tutta sfondo: prova --sfondo con un altro colore")
    masked = [m.crop(box) for m in masked]
    sw, sh = masked[0].size

    # Pixel art già ingrandita: torna alla griglia originale prima di tutto il resto.
    if resample in ("auto", "nearest"):
        g = _pixel_grid(masked)
        if g > 1 and sw % g == 0 and sh % g == 0:
            masked = [m.resize((sw // g, sh // g), Image.NEAREST) for m in masked]
            notes.append(f"pixel art ingrandita x{g}: riportata a {sw // g}x{sh // g}")
            sw, sh = sw // g, sh // g
            resample = "nearest"

    # 3) Scala per stare in max_w x max_h celle (mai ingrandire oltre 1 cella = 1 pixel sorgente).
    scale = min(max_w / sw, max_h / sh, 1.0)
    tw, th = max(1, round(sw * scale)), max(1, round(sh * scale))
    if resample == "auto":
        few = len(masked[0].getcolors(1 << 16) or range(1 << 16)) <= 64
        resample = "nearest" if few else "box"
    rs = Image.NEAREST if resample == "nearest" else Image.BOX
    small = [m.resize((tw, th), rs) for m in masked]
    if scale < 1.0:
        notes.append(f"ridotta da {sw}x{sh} px a {tw}x{th} celle ({resample})")

    # 4) Tavolozza unica per tutti i frame: colors-1 colori + lo sfondo.
    opaque = [p[:3] for s in small for p in _px(s) if p[3] >= 128]
    if not opaque:
        raise ValueError("dopo la riduzione non resta niente: aumenta --larghezza")
    from collections import Counter
    count = Counter(opaque)
    if len(count) <= 64:
        # pixel art (few colours): the most used ones stay exactly as they are (fur, outline, belly...), the rare ones
        # go to the nearest of those. Averaging them (median cut) shifted a character's fur colour in some scenes.
        palette = [bg] + [c for c, _n in count.most_common(colors - 1)]
    else:
        strip = Image.new("RGB", (len(opaque), 1))
        strip.putdata(opaque)
        q = strip.quantize(colors=colors - 1, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        pal_raw = q.getpalette()[:3 * (colors - 1)]
        used = sorted(set(_px(q)))
        palette = [bg] + [tuple(pal_raw[3 * i:3 * i + 3]) for i in used]

    cache = {}

    def index_of(c):
        if c not in cache:
            cache[c] = 1 + min(range(len(palette) - 1), key=lambda i: _dist2(c, palette[i + 1]))
        return cache[c]

    cells = [bytes(0 if p[3] < 128 else index_of(p[:3]) for p in _px(s)) for s in small]

    # 5) Frame uguali consecutivi -> uno solo, con le durate sommate.
    out_f, out_h = [], []
    for c, d in zip(cells, holds):
        d = max(20, int(d * 100 / max(1, speed)))
        if out_f and out_f[-1] == c:
            out_h[-1] = min(65535, out_h[-1] + d)
        else:
            out_f.append(c)
            out_h.append(min(65535, d))

    # 6) Posizione sul palco: centrata, appoggiata in basso come le animazioni del firmware.
    ox = (STAGE_W - tw) // 2
    oy = {"basso": STAGE_H - th, "centro": (STAGE_H - th) // 2, "alto": 0}.get(align, STAGE_H - th)

    n = len(out_f)
    ls, le = 0, n - 1
    if loop:
        a, _, b = loop.partition(":")
        ls = max(0, min(n - 1, int(a or 0)))
        le = max(ls, min(n - 1, int(b) if b else n - 1))

    return Anim(name=safe_name(name or os.path.splitext(os.path.basename(path))[0]),
                w=tw, h=th, ox=ox, oy=oy, palette=palette, frames=out_f, holds=out_h,
                loop_start=ls, loop_end=le, notes=notes)


# ─── scrittura ────────────────────────────────────────────────────────────────

def to_dba(a: Anim) -> bytes:
    pal = [rgb565(c) for c in a.palette] + [0] * (MAX_COLORS - len(a.palette))
    out = bytearray()
    out += MAGIC
    out += struct.pack("<BBBBBBHHH", 1, len(a.palette), a.w, a.h, a.ox, a.oy,
                       len(a.frames), a.loop_start, (a.loop_end & 0x7FFF) | (0x8000 if a.pingpong else 0))
    out += a.name.encode("utf-8")[:NAME_LEN - 1].ljust(NAME_LEN, b"\0")
    out += struct.pack("<16H", *pal)
    out += struct.pack(f"<{len(a.holds)}H", *a.holds)
    for f in a.frames:
        packed = bytearray((len(f) + 1) // 2)
        for i, v in enumerate(f):
            packed[i >> 1] |= (v & 0x0F) << (0 if i & 1 else 4)
        out += packed
    out += struct.pack("<I", zlib.crc32(bytes(out)) & 0xFFFFFFFF)
    return bytes(out)


def from_dba(data: bytes) -> Anim:
    if data[:4] != MAGIC:
        raise ValueError("non è un file .dba")
    if struct.unpack("<I", data[-4:])[0] != zlib.crc32(data[:-4]) & 0xFFFFFFFF:
        raise ValueError("CRC sbagliato: file danneggiato")
    ver, pc, w, h, ox, oy, n, ls, le = struct.unpack_from("<BBBBBBHHH", data, 4)
    pingpong, le = bool(le & 0x8000), le & 0x7FFF
    name = data[16:16 + NAME_LEN].split(b"\0")[0].decode("utf-8", "replace")
    pal565 = struct.unpack_from("<16H", data, 40)[:pc]
    palette = [(((c >> 11) & 31) * 255 // 31, ((c >> 5) & 63) * 255 // 63, (c & 31) * 255 // 31)
               for c in pal565]
    holds = list(struct.unpack_from(f"<{n}H", data, 72))
    off, fb, frames = 72 + 2 * n, (w * h + 1) // 2, []
    for k in range(n):
        chunk = data[off + k * fb: off + (k + 1) * fb]
        frames.append(bytes((chunk[i >> 1] >> (0 if i & 1 else 4)) & 0x0F for i in range(w * h)))
    return Anim(name, w, h, ox, oy, palette, frames, holds, ls, le, pingpong=pingpong)


def to_c(a: Anim, ident: str | None = None) -> str:
    ident = ident or f"custom_{c_ident(a.name)}"
    pal = [rgb565(c) for c in a.palette] + [0] * (MAX_COLORS - len(a.palette))
    lines = [f"// {a.name}: {len(a.frames)} frame, {a.w}x{a.h} celle, {len(a.palette)} colori, "
             f"{a.frame_bytes} byte",
             f"static const uint16_t {ident}_palette[16] = {{"
             + ",".join(f"0x{c:04X}" for c in pal) + "};",
             f"static const uint8_t {ident}_frames[{a.frame_bytes}] = {{"]
    for f in a.frames:
        for r in range(a.h):
            lines.append("    " + ",".join(str(v) for v in f[r * a.w:(r + 1) * a.w]) + ",")
    lines.append("};")
    lines.append(f"static const uint16_t {ident}_holds[{len(a.holds)}] = {{"
                 + ",".join(str(h) for h in a.holds) + "};")
    return "\n".join(lines) + "\n"


def c_entry(a: Anim, ident: str | None = None) -> str:
    ident = ident or f"custom_{c_ident(a.name)}"
    return (f'    {{"{a.name}", "custom", {a.w}, {a.h}, {a.ox}, {a.oy}, {len(a.frames)}, '
            f"{a.loop_start}, {a.loop_end}, {len(a.palette)}, "
            f"{ident}_palette, {ident}_frames, {ident}_holds}},")


def to_c_bundle(anims: list) -> str:
    head = ("// Animazioni personalizzate - generato da deskbuddy/gif_anim.py, non modificare a mano.\n"
            "// Stesso formato di splash_animations.h (splash_anim_def_t).\n"
            "#pragma once\n#include <stdint.h>\n#include \"splash_animations.h\"\n\n")
    body = "\n".join(to_c(a) for a in anims)
    table = (f"\n#define CUSTOM_ANIM_COUNT {len(anims)}\n"
             "static const splash_anim_def_t custom_anims[CUSTOM_ANIM_COUNT] = {\n"
             + "\n".join(c_entry(a) for a in anims) + "\n};\n")
    return head + body + table


def render_frame(a: Anim, k: int, cell: int = CELL_PX, bg=(20, 20, 24)) -> "Image.Image":
    """Il frame k come apparirà sul palco (55x37 celle), con lo sfondo dell'app."""
    img = Image.new("RGB", (STAGE_W * cell, STAGE_H * cell), bg)
    px = img.load()
    f = a.frames[k]
    for y in range(a.h):
        for x in range(a.w):
            v = f[y * a.w + x]
            if v:
                c = a.palette[v]
                X, Y = (a.ox + x) * cell, (a.oy + y) * cell
                for dy in range(cell):
                    for dx in range(cell):
                        px[X + dx, Y + dy] = c
    return img


def write_preview(a: Anim, path: str, cell: int = CELL_PX):
    imgs = [render_frame(a, k, cell) for k in range(len(a.frames))]
    imgs[0].save(path, save_all=True, append_images=imgs[1:], duration=a.holds, loop=0,
                 disposal=1, optimize=False)


def describe(a: Anim) -> str:
    ms = sum(a.holds)
    return (f"{a.name}: {len(a.frames)} frame ({ms / 1000:.1f} s), {a.w}x{a.h} celle "
            f"= {a.w * CELL_PX}x{a.h * CELL_PX} px, {len(a.palette)} colori, "
            f"{a.dba_bytes / 1024:.1f} KB (.dba)")


# ─── riga di comando ──────────────────────────────────────────────────────────

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="gif_anim", description="Converte GIF in animazioni per Desk Buddy.")
    p.add_argument("file", nargs="+", help="GIF, WebP/APNG animati o immagini (accetta *.gif)")
    p.add_argument("--nome", help="nome dell'animazione (default: nome del file)")
    p.add_argument("--larghezza", type=int, default=STAGE_W, help=f"celle max in larghezza (1-{STAGE_W})")
    p.add_argument("--altezza", type=int, default=STAGE_H, help=f"celle max in altezza (1-{STAGE_H})")
    p.add_argument("--colori", type=int, default=MAX_COLORS, help="colori compreso lo sfondo (2-16)")
    p.add_argument("--sfondo", default="auto", help="auto | trasparente | #rrggbb")
    p.add_argument("--tolleranza", type=int, default=24, help="quanto un colore può scostarsi dallo sfondo")
    p.add_argument("--riduzione", choices=["auto", "nearest", "box"], default="auto",
                   help="nearest per pixel art, box per immagini sfumate")
    p.add_argument("--velocita", type=int, default=100, help="percentuale (200 = doppia velocità)")
    p.add_argument("--max-frame", type=int, default=120)
    p.add_argument("--ciclo", help="frame del ciclo, es. 3:10 (default: tutti)")
    p.add_argument("--allinea", choices=["basso", "centro", "alto"], default="basso")
    p.add_argument("--uscita", default=None, help="cartella di uscita (default: accanto alla GIF)")
    p.add_argument("--insieme", metavar="FILE.h", help="scrive anche un unico header C con tutte le animazioni")
    p.add_argument("--senza-anteprima", action="store_true")
    args = p.parse_args(argv)

    if Image is None:
        print("Serve Pillow: python -m pip install --user pillow", file=sys.stderr)
        return 2

    files = [f for pat in args.file for f in (glob.glob(pat) or [pat])]
    done = []
    for path in files:
        try:
            a = convert(path, name=args.nome if len(files) == 1 else None,
                        max_w=args.larghezza, max_h=args.altezza, colors=args.colori,
                        background=args.sfondo, tolerance=args.tolleranza, resample=args.riduzione,
                        speed=args.velocita, max_frames=args.max_frame, loop=args.ciclo,
                        align=args.allinea)
        except Exception as e:  # noqa: BLE001 - messaggio chiaro all'utente
            print(f"✗ {path}: {e}", file=sys.stderr)
            continue
        out_dir = args.uscita or os.path.dirname(os.path.abspath(path))
        os.makedirs(out_dir, exist_ok=True)
        base = os.path.join(out_dir, c_ident(a.name))
        with open(base + ".dba", "wb") as fh:
            fh.write(to_dba(a))
        with open(base + ".h", "w", encoding="utf-8") as fh:
            fh.write("#pragma once\n#include <stdint.h>\n\n" + to_c(a) + "\n// voce per la tabella:\n// "
                     + c_entry(a).strip() + "\n")
        if not args.senza_anteprima:
            write_preview(a, base + "_anteprima.gif")
        print("✓ " + describe(a))
        for n in a.notes:
            print("  · " + n)
        print(f"  → {base}.dba / .h" + ("" if args.senza_anteprima else " / _anteprima.gif"))
        done.append(a)

    if args.insieme and done:
        with open(args.insieme, "w", encoding="utf-8") as fh:
            fh.write(to_c_bundle(done))
        total = sum(a.frame_bytes for a in done)
        print(f"✓ {args.insieme}: {len(done)} animazioni, {total / 1024:.0f} KB di frame in flash")
    return 0 if done else 1


if __name__ == "__main__":
    sys.exit(main())
