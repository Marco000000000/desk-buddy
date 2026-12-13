"""Case per Desk Buddy - Freenove ESP32 Display 2.4" (FNK0114A / E32R24P), in orizzontale.

Genera gli STL dei pezzi con manifold3d (pip install manifold3d trimesh numpy).
Uso:  python case_deskbuddy.py [cartella_uscita]

Misure della scheda dal disegno ufficiale "ESP32E-2.4inch-size.pdf" (lcdwiki / Freenove):
PCB 42,89 x 74,33 x 1,6 mm, fori Ø3,2 a 4 mm dai bordi (interasse 34,89 x 66,33),
spessore davanti al PCB 3,84 mm (touch 1 + LCD 2,34 + biadesivo 0,5), componenti dietro max 4,63 mm,
LCD 42,6 x 60 a 6,34 mm dal bordo alto, area attiva 36,2 x 49.

Sistema di riferimento del case (mm): X verso destra, Y verso l'alto, Z verso chi guarda.
Faccia davanti del case a Z = 0, retro a Z = -PROF. La scheda è ruotata in orizzontale con la
presa USB-C a destra: il lato con BAT e microSD è in basso, quello con UART/SPI/IO in alto.
"""
import math
import os
import sys

import numpy as np
from manifold3d import Manifold, Mesh

# ─── parametri ────────────────────────────────────────────────────────────────
GIOCO = 0.3            # gioco generale tra pezzi
PARETE = 2.0
FRONTALE = 1.6         # spessore della parete davanti
BATTERIA = 10.0        # LiPo 103450 (2000 mAh): 10 x 34 x 50 mm
BATT_EXTRA = 1.0       # spazio in più: le LiPo si gonfiano un po' col tempo, non vanno strette
BATT_L, BATT_W = 50.0, 34.0
BATT_GIOCO = 1.0       # per lato nel vano (tolleranza della batteria e dei fili)
BATT_BORDO = 4.0       # altezza dei bordini che la tengono ferma
SEPARATORE = 1.2
FONDO = 2.0
ANGOLO = 18.0          # inclinazione all'indietro dei supporti (gradi)
VITE_SCHEDA_FORO = 2.5     # foro pilota viti scheda (M3 autofilettanti in PLA/PETG)
VITE_CASE_FORO = 2.5       # foro pilota viti di chiusura (M3)
VITE_PASSANTE = 3.4
TESTA_VITE = 6.5           # foro per la testa/cacciavite nelle colonne del coperchio
PERNO = 1.9                # foro per il perno del piedino (pezzo di filamento da 1,75)
SEG = 64

# scheda (riferimento del disegno, vista davanti in verticale: bx -> destra, by -> giù)
PCB_W, PCB_L, PCB_T = 42.89, 74.33, 1.6
FRONT_STACK = 3.84     # dalla superficie del touch alla faccia davanti del PCB
SMD = 4.63
LCD = dict(bx0=0.15, bx1=42.75, by0=6.34, by1=66.34)
AA = dict(bx0=3.35, bx1=39.55, by0=8.64, by1=57.54)     # area attiva LCD 36,2 x 49
FORI_SCHEDA = [(4.0, 4.0), (38.89, 4.0), (4.0, 70.33), (38.89, 70.33)]
USB_BX = 21.11         # centro USB-C (lato by = 74,33)

# spazi interni attorno alla scheda
LATO_CONN = 6.5        # sopra e sotto (connettori laterali, spina batteria, viti di chiusura)
LATO_ANT = 1.0         # lato antenna (sinistra)
LATO_USB = 0.3         # lato USB (destra): la spina deve arrivare alla presa

X0 = PARETE + LATO_ANT                 # X del bordo by=0 della scheda
Y0 = PARETE + LATO_CONN                # Y del bordo bx=0 della scheda
W = X0 + PCB_L + LATO_USB + PARETE     # larghezza esterna
H = Y0 + PCB_W + LATO_CONN + PARETE    # altezza esterna

Z_TOUCH = -(FRONTALE + GIOCO)          # superficie del touch (non tocca la cornice)
Z_PCB_F = Z_TOUCH - FRONT_STACK        # faccia davanti del PCB
Z_PCB_B = Z_PCB_F - PCB_T
Z_SMD = Z_PCB_B - SMD
PROF_F = round(-(Z_SMD - 0.6), 2)      # profondità della cornice (piano di unione)
Z_SEP = -PROF_F - SEPARATORE
Z_FONDO_IN = Z_SEP - BATTERIA - BATT_EXTRA
PROF = -(Z_FONDO_IN - FONDO)           # profondità totale


def bxy(bx, by):
    """Da coordinate della scheda (disegno) a X, Y del case."""
    return X0 + by, Y0 + bx


# viti di chiusura: nei corridoi sopra/sotto la scheda, lontano dalla spina batteria
VITI_CASE = [(9.0, Y0 - LATO_CONN / 2), (W - 8.6, Y0 - LATO_CONN / 2),
             (9.0, Y0 + PCB_W + LATO_CONN / 2), (W - 8.6, Y0 + PCB_W + LATO_CONN / 2)]


# ─── primitive ────────────────────────────────────────────────────────────────
def box(x0, x1, y0, y1, z0, z1):
    return Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def cyl_z(x, y, r, z0, z1, seg=SEG):
    return Manifold.cylinder(z1 - z0, r, r, seg).translate([x, y, z0])


def cyl_x(y, z, r, x0, x1, seg=SEG):
    return Manifold.cylinder(x1 - x0, r, r, seg).rotate([0, 90, 0]).translate([x0, y, z])


def rrect(x0, x1, y0, y1, z0, z1, r):
    """Parallelepipedo con spigoli verticali arrotondati."""
    r = min(r, (x1 - x0) / 2 - 1e-3, (y1 - y0) / 2 - 1e-3)
    cs = [cyl_z(x, y, r, z0, z1) for x in (x0 + r, x1 - r) for y in (y0 + r, y1 - r)]
    return Manifold.batch_hull(cs)


def rrect_bevel(x0, x1, y0, y1, z0, z1, r, bevel, at_top=True):
    """Come rrect ma con lo spigolo della faccia z1 (o z0) smussato/arrotondato."""
    if at_top:
        a = rrect(x0, x1, y0, y1, z0, z1 - bevel, r)
        b = rrect(x0 + bevel, x1 - bevel, y0 + bevel, y1 - bevel, z1 - 0.01, z1, max(0.5, r - bevel))
    else:
        a = rrect(x0, x1, y0, y1, z0 + bevel, z1, r)
        b = rrect(x0 + bevel, x1 - bevel, y0 + bevel, y1 - bevel, z0, z0 + 0.01, max(0.5, r - bevel))
    return Manifold.batch_hull([a, b])


R_ANGOLO = 5.0

# ─── cornice davanti ──────────────────────────────────────────────────────────

def cornice():
    m = rrect_bevel(0, W, 0, H, -PROF_F, 0, R_ANGOLO, 1.0, at_top=True)
    m -= rrect(PARETE, W - PARETE, PARETE, H - PARETE, -PROF_F - 1, -FRONTALE, R_ANGOLO - PARETE)

    # finestra sull'area attiva (+0,5 mm per lato) con smusso a 45° verso l'esterno
    x0, y0 = bxy(AA["bx0"], AA["by0"])
    x1, y1 = bxy(AA["bx1"], AA["by1"])
    fx0, fx1 = min(x0, x1) - 0.5, max(x0, x1) + 0.5
    fy0, fy1 = min(y0, y1) - 0.5, max(y0, y1) + 0.5
    a = rrect(fx0, fx1, fy0, fy1, -FRONTALE - 0.1, -FRONTALE + 0.6, 1.0)
    b = rrect(fx0 - 1.2, fx1 + 1.2, fy0 - 1.2, fy1 + 1.2, 0.01, 0.2, 2.0)
    m -= Manifold.batch_hull([a, b])

    # colonnine per i 4 fori della scheda: tengono il touch a GIOCO mm dalla cornice
    lcd_x0, _ = bxy(0, LCD["by0"])
    for bx, by in FORI_SCHEDA:
        x, y = bxy(bx, by)
        c = cyl_z(x, y, 2.4, Z_PCB_F, -FRONTALE + 0.01)
        if by < 10:   # quelle vicine al bordo dell'LCD: taglio piatto per non toccarlo
            c ^= box(x - 5, lcd_x0 - 0.35, y - 5, y + 5, Z_PCB_F - 1, 0)
        m += c
        m -= cyl_z(x, y, VITE_SCHEDA_FORO / 2, Z_PCB_F - 1, -FRONTALE + 0.4)

    # torrette per le viti di chiusura, unite alla parete
    for x, y in VITI_CASE:
        t = cyl_z(x, y, 3.0, -PROF_F, -FRONTALE + 0.01)
        wall_y = PARETE - 0.5 if y < H / 2 else H - PARETE + 0.5
        t += box(x - 3.0, x + 3.0, min(y, wall_y), max(y, wall_y), -PROF_F, -FRONTALE + 0.01)
        m += t
        m -= cyl_z(x, y, VITE_CASE_FORO / 2, -PROF_F - 1, -PROF_F + 8.0)

    # apertura USB-C (a destra), aperta verso il piano di unione
    _, uy = bxy(USB_BX, 0)
    z_usb = Z_PCB_B - 1.55
    hz, hy = 3.65, 6.3
    cs = [cyl_x(yy, zz, 2.5, W - PARETE - 1, W + 1) for yy in (uy - hy + 2.5, uy + hy - 2.5)
          for zz in (z_usb + hz - 2.5, -PROF_F - 2)]
    m -= Manifold.batch_hull(cs)
    return m


# ─── coperchio dietro (vano batteria) ────────────────────────────────────────

def coperchio_base():
    z_top = -PROF_F
    m = rrect_bevel(0, W, 0, H, -PROF, z_top, R_ANGOLO, 1.0, at_top=False)
    # zona del separatore (pareti 2 mm), poi vano batteria (pareti 3 mm): gradino di appoggio
    m -= rrect(PARETE, W - PARETE, PARETE, H - PARETE, Z_SEP, z_top + 1, R_ANGOLO - PARETE)
    m -= rrect(PARETE + 1, W - PARETE - 1, PARETE + 1, H - PARETE - 1, Z_FONDO_IN, Z_SEP + 0.01,
               R_ANGOLO - PARETE - 1)
    for x, y in VITI_CASE:
        col = cyl_z(x, y, 4.25, Z_FONDO_IN - 0.01, z_top)
        wall_y = 0.5 if y < H / 2 else H - 0.5
        col += box(x - 4.25, x + 4.25, min(y, wall_y), max(y, wall_y), Z_FONDO_IN - 0.01, z_top)
        m += col
        m -= cyl_z(x, y, TESTA_VITE / 2, -PROF - 1, z_top - 3.0)
        m -= cyl_z(x, y, VITE_PASSANTE / 2, -PROF - 1, z_top + 1)
    # bordini che tengono ferma la batteria (fili verso destra, dove c'è il passaggio nel separatore)
    bx0, bx1 = W / 2 - BATT_L / 2 - BATT_GIOCO, W / 2 + BATT_L / 2 + BATT_GIOCO
    by0, by1 = H / 2 - BATT_W / 2 - BATT_GIOCO, H / 2 + BATT_W / 2 + BATT_GIOCO
    t, z0, z1 = 1.2, Z_FONDO_IN - 0.01, Z_FONDO_IN + BATT_BORDO
    ring = box(bx0 - t, bx1 + t, by0 - t, by1 + t, z0, z1) - box(bx0, bx1, by0, by1, z0 - 1, z1 + 1)
    ring -= box(bx1 - 1, bx1 + t + 1, by0 + 6, by1 - 6, z0 - 1, z1 + 1)      # uscita dei fili
    for cx in (bx0, bx1):                                                     # angoli aperti
        for cy in (by0, by1):
            ring -= box(cx - 4, cx + 4, cy - 4, cy + 4, z0 - 1, z1 + 1)
    m += ring
    return m


def separatore(premi_scheda=False):
    t = 0.25
    m = rrect(PARETE + t, W - PARETE - t, PARETE + t, H - PARETE - t, Z_SEP, -PROF_F, R_ANGOLO - PARETE - t)
    for x, y in VITI_CASE:
        m -= cyl_z(x, y, 4.6, Z_SEP - 1, 1)
        wall_y = 0 if y < H / 2 else H
        m -= box(x - 4.6, x + 4.6, min(y, wall_y), max(y, wall_y), Z_SEP - 1, 1)
    # passaggio per i fili della batteria accanto alla presa BAT (in basso)
    bat_x, _ = bxy(0, 61.42)
    m -= box(bat_x - 8.5, bat_x - 2.0, 0, PARETE + 5.0, Z_SEP - 1, 1)
    if premi_scheda:
        # versione senza viti: 4 colonnine spingono la scheda contro la cornice, sui cerchi
        # liberi attorno ai fori, e un pernetto entra nel foro per tenerla centrata
        for bx, by in FORI_SCHEDA:
            x, y = bxy(bx, by)
            m += cyl_z(x, y, 2.5, -PROF_F - 0.01, Z_PCB_B + PREMI_PRECARICO)
            m += cyl_z(x, y, 1.3, Z_PCB_B, Z_PCB_B + PREMI_PRECARICO + 1.2, 24)
    return m


PREMI_PRECARICO = 0.1   # le colonnine sono 0,1 mm più lunghe: la scheda resta stretta


# ─── supporti ────────────────────────────────────────────────────────────────
# Il case è profondo ~30 mm e la batteria sta dietro: inclinato all'indietro, una spinta sul
# touch lo farebbe ribaltare. Tutti e tre i supporti allungano quindi l'appoggio dietro il case
# (~30 mm oltre il retro) così regge una spinta di circa 1 N (100 g) in alto sullo schermo.

TAN = math.tan(math.radians(ANGOLO))
CODA = 33.0            # quanto si allunga l'appoggio dietro il retro (lungo il tavolo)


def prism_x(pts_zy, x0, x1):
    """Prisma con sezione poligonale (convessa) nel piano (Z, Y), estruso lungo X."""
    pts = [(x, y, z) for z, y in pts_zy for x in (x0, x1)]
    return Manifold.hull_points(np.array(pts, dtype=np.float64))


def piede_fisso():
    """A: cuneo sotto il case (inclinazione ANGOLO) + coda appoggiata sul tavolo, tutto col coperchio."""
    t_back, t_front = 2.0, 2.0 + PROF * TAN
    wedge = prism_x([(-PROF, 0.0), (0.0, 0.0), (0.0, -t_front), (-PROF, -t_back)], 1.0, W - 1.0)
    ca, sa = math.cos(math.radians(ANGOLO)), math.sin(math.radians(ANGOLO))
    pb = (-PROF, -t_back)                         # spigolo dietro-sotto, sul tavolo

    def p(t, s):                                  # t lungo il tavolo all'indietro, s verso l'alto
        return (pb[0] - t * ca + s * sa, pb[1] + t * sa + s * ca)

    # coda più stretta del case: lascia libere le viti in basso per il cacciavite
    tail = prism_x([pb, p(CODA, 0), p(CODA, 3.0), p(0, 3.0)], 16.0, W - 16.0)
    m = wedge + tail
    for gx in (16.0, W / 2 - 2.0, W - 20.0):      # costole tra coda e retro
        m += prism_x([pb, (-PROF + 0.01, 18.0), (-PROF + 0.01, -0.5), p(CODA - 4, 3.0), p(CODA - 4, 0)],
                     gx, gx + 4.0)
    m += box(1.0, W - 1.0, -0.01, 1.0, -PROF, -PROF_F)   # incolla il cuneo al coperchio
    # smusso della punta della coda
    return m


# B: pattino con due piedini girevoli (perno verticale = pezzetto di filamento da 1,75)
PB_T = 5.0             # spessore del pattino
PB_SOFF = 1.8          # spessore del "soffitto" sopra i piedini
PB_BR = 5.5            # metà larghezza del piedino
PB_L = 27.5            # dal perno al centro della punta
PB_PIV = [(6.5, -PROF + 6.5), (W - 6.5, -PROF + 6.5)]     # (X, Z) dei perni


def _braccio(px, pz, verso):
    """Piedino in posizione chiusa: verso = +1 punta a destra, -1 a sinistra."""
    a = cyl_z(0, 0, PB_BR, 0, 1)
    b = cyl_z(PB_L, 0, PB_BR, 0, 1)
    arm = Manifold.batch_hull([a, b])                       # nel piano XY, spessore lungo Z
    arm -= cyl_z(0, 0, (PERNO + 0.3) / 2, -1, 2, 24)
    arm -= cyl_z(0, 0, 2.2, 1 - 1.0 / 3.0, 2, 32)   # incavo sotto per la testa del perno (1 mm)
    if verso < 0:
        arm = arm.rotate([0, 0, 180])
    # porta il piano XY nel piano XZ del case (Y = altezza)
    arm = arm.rotate([90, 0, 0])            # Z -> -Y ; Y -> Z
    arm = arm.scale([1, (PB_T - PB_SOFF - 0.2), 1])
    return arm.translate([px, -0.01 - PB_SOFF - 0.2, pz]).translate([0, 0, 0])


def piedini(aperti=False):
    m = Manifold()
    for (px, pz), verso in zip(PB_PIV, (+1, -1)):
        arm = _braccio(0, 0, verso)
        if aperti:  # ruota di 90° attorno all'asse verticale (Y) verso il retro
            arm = arm.rotate([0, 90 * verso, 0])
        m += arm.translate([px, 0, pz])
    return m


def pattino_girevole():
    m = box(1.0, W - 1.0, -PB_T, 0.0, -PROF, 0.0) + box(1.0, W - 1.0, -0.01, 1.0, -PROF, -PROF_F)
    r = PB_L + PB_BR + 0.6
    for (px, pz), verso in zip(PB_PIV, (+1, -1)):
        # alloggiamento: quarto di disco spazzato dal piedino + piedino chiuso, aperto sotto
        sweep = cyl_z(0, 0, r, 0, 1).rotate([90, 0, 0])
        sector = box(-PB_BR - 0.6 if verso > 0 else -r, r if verso > 0 else PB_BR + 0.6,
                     -2, 2, -r, PB_BR + 0.6)
        pocket = (sweep ^ sector)
        pocket = pocket.scale([1, (PB_T - PB_SOFF) + 1.0, 1]).translate([px, -PB_SOFF, pz])
        m -= pocket
        # foro del perno (cieco: entra 3,5 mm nel soffitto e nel fondo del coperchio)
        m -= Manifold.cylinder(PB_T + 3.5, PERNO / 2, PERNO / 2, 24).rotate([-90, 0, 0]) \
            .translate([px, -PB_T - 0.5, pz])
    return m


# C: supporto separato
def to_world(m, ang=ANGOLO):
    return m.rotate([-ang, 0, 0])


def supporto_separato():
    """Culla: il case (coperchio senza pattino) ci si appoggia inclinato di ANGOLO."""
    xs0, xs1 = 9.0, W - 9.0
    g = 0.4
    seat = box(xs0, xs1, -3.5, -g, -PROF - 3.5, 3.0)
    lip = box(xs0, xs1, -3.0, 4.0, g, 2.8)
    back = box(xs0, xs1, -3.0, 34.0, -PROF - 3.6, -PROF - g)
    seat_w, lip_w, back_w = to_world(seat), to_world(lip), to_world(back)
    ymin = (seat_w + lip_w + back_w).bounding_box()[1]
    z_back = -PROF - CODA - 2

    def drop(m, extra_z=None):
        v = m.to_mesh().vert_properties[:, :3].copy()
        v[:, 1] = ymin
        allp = [m.to_mesh().vert_properties[:, :3], v]
        if extra_z is not None:
            x0, x1 = v[:, 0].min(), v[:, 0].max()
            allp.append(np.array([(x, y, z) for x in (x0, x1) for y in (ymin, ymin + 2.5)
                                  for z in (extra_z, extra_z + 3.0)]))
        return Manifold.hull_points(np.concatenate(allp).astype(np.float64))

    base = drop(seat_w) + lip_w
    tail = box(xs0 + 0.3, xs1 - 0.3, ymin, ymin + 2.5, z_back, -10.0)
    gussets = Manifold()
    for gx0 in (xs0 + 0.5, xs1 - 4.5, (xs0 + xs1) / 2 - 2.0):
        gussets += drop(to_world(box(gx0, gx0 + 4.0, -3.2, 33.0, -PROF - 3.2, -PROF - g - 0.3)), z_back)
    m = base + back_w + gussets + tail
    global SUPPORTO_DY
    SUPPORTO_DY = -ymin
    return m.translate([0, -ymin, 0])


SUPPORTO_DY = 0.0

# Supporto universale: lo stesso case ci sta in orizzontale (lato lungo giù) o in verticale
# (lato corto giù). In verticale il baricentro è più alto, quindi schienale e coda sono più lunghi.
# Al centro del sedile c'è una scanalatura per un cavo USB-C a L quando la presa è in basso.
U_SCHIENALE = 35.0
U_CODA = 30.0
U_MARGINE = 6.0
U_MONETE = True      # 2 tasche sotto il bordino davanti, 2 monete da 1 euro ciascuna (zavorra)
U_SCAN_L, U_SCAN_P = 16.0, 13.0      # larghezza e profondità della scanalatura del cavo
SUPPORTO_U_DY = 0.0


def supporto_universale():
    xs0, xs1 = U_MARGINE, W - U_MARGINE
    xc = (xs0 + xs1) / 2
    g = 0.4
    seat = box(xs0, xs1, -5.5, -g, -PROF - 3.5, 3.0)
    lip = box(xs0, xs1, -3.0, 4.0, g, 2.8)
    back = box(xs0, xs1, -3.0, U_SCHIENALE, -PROF - 3.6, -PROF - g)
    seat_w, lip_w, back_w = to_world(seat), to_world(lip), to_world(back)
    ymin = (seat_w + lip_w + back_w).bounding_box()[1]
    z_back = -PROF - U_CODA - 2

    def drop(m, extra_z=None):
        v = m.to_mesh().vert_properties[:, :3].copy()
        v[:, 1] = ymin
        allp = [m.to_mesh().vert_properties[:, :3], v]
        if extra_z is not None:
            x0, x1 = v[:, 0].min(), v[:, 0].max()
            allp.append(np.array([(x, y, z) for x in (x0, x1) for y in (ymin, ymin + 2.5)
                                  for z in (extra_z, extra_z + 3.0)]))
        return Manifold.hull_points(np.concatenate(allp).astype(np.float64))

    base = drop(seat_w) + lip_w
    tail = box(xs0 + 0.3, xs1 - 0.3, ymin, ymin + 2.5, z_back, -10.0)
    gussets = Manifold()
    for gx0 in (xs0 + 0.5, xs1 - 4.5, xc - 20.0, xc + 16.0):   # niente costola al centro: c'è il cavo
        gussets += drop(to_world(box(gx0, gx0 + 4.0, -3.2, U_SCHIENALE - 2, -PROF - 3.2, -PROF - g - 0.3)),
                        z_back)
    m = base + back_w + gussets + tail
    # scanalatura del cavo: parte sotto la presa USB (a ~9 mm dalla faccia davanti) e va verso il retro
    z_usb = Z_PCB_B - 1.55
    scan = box(xc - U_SCAN_L / 2, xc + U_SCAN_L / 2, -U_SCAN_P, 0.5, -PROF - 60.0, z_usb + 5.0)
    m -= to_world(scan)
    m = m.translate([0, -ymin, 0])
    if U_MONETE:
        # tasche aperte sotto: 1 euro = 23,25 x 2,33 mm, due per tasca; si fermano con un pezzetto di nastro
        zf = m.bounding_box()[5]
        for sx in (-1, 1):
            m -= _tasca(xc + sx * 20.6, zf - 13.6)
    # e lascia libera la presa anche nel bordino davanti (per i cavi dritti corti / a L girati)
    global SUPPORTO_U_DY
    SUPPORTO_U_DY = -ymin
    return m


def _tasca(x, z):
    # cilindro verticale (asse Y del mondo) che parte dal tavolo
    return Manifold.cylinder(5.0, 11.9, 11.9, 64).rotate([-90, 0, 0]).translate([x, -0.01, z])


# ─── modello della scheda (per controllo e immagini) ─────────────────────────


# Supporto basso: niente schienale a triangolo. Una piastra piatta dietro fa da "coda" e un
# appoggio basso (U_BASSO_R mm lungo il retro del case) dà l'inclinazione. Va stampato pieno (100%).
U_BASSO_ANG = 13.0
U_BASSO_R = 20.0
U_BASSO_PROF = 70.0      # profondità totale della base
U_BASSO_SPESS = 4.0


def supporto_basso():
    ang = U_BASSO_ANG
    xs0, xs1 = U_MARGINE, W - U_MARGINE
    xc = (xs0 + xs1) / 2
    g = 0.4
    tw = lambda m: to_world(m, ang)
    seat = tw(box(xs0, xs1, -4.0, -g, -PROF - 3.6, 3.0))
    lip = tw(box(xs0, xs1, -3.0, 4.0, g, 2.8))
    rest = tw(box(xs0, xs1, -3.0, U_BASSO_R, -PROF - 3.6, -PROF - g))
    ymin = (seat + lip + rest).bounding_box()[1]

    def drop(m):
        v = m.to_mesh().vert_properties[:, :3]
        w = v.copy()
        w[:, 1] = ymin
        return Manifold.hull_points(np.concatenate([v, w]).astype(np.float64))

    zf = (seat + lip).bounding_box()[5]
    m = drop(seat) + lip + drop(rest)
    plate = box(xs0, xs1, ymin, ymin + U_BASSO_SPESS, zf - U_BASSO_PROF, zf - 5)
    m += plate
    z_usb = Z_PCB_B - 1.55
    m -= tw(box(xc - U_SCAN_L / 2, xc + U_SCAN_L / 2, -U_SCAN_P, 0.5, -PROF - 80.0, z_usb + 5.0))
    m -= box(xc - U_SCAN_L / 2, xc + U_SCAN_L / 2, ymin - 1, ymin + U_BASSO_SPESS + 1,
             zf - U_BASSO_PROF - 1, zf - 20)          # il cavo esce dietro passando nella piastra
    global SUPPORTO_B_DY
    SUPPORTO_B_DY = -ymin
    return m.translate([0, -ymin, 0])


SUPPORTO_B_DY = 0.0


def scheda():
    x0, y0 = bxy(0, 0)
    x1, y1 = bxy(PCB_W, PCB_L)
    pcb = box(min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), Z_PCB_B, Z_PCB_F)
    lx0, ly0 = bxy(LCD["bx0"], LCD["by0"])
    lx1, ly1 = bxy(LCD["bx1"], LCD["by1"])
    lcd = box(min(lx0, lx1), max(lx0, lx1), min(ly0, ly1), max(ly0, ly1), Z_PCB_F, Z_TOUCH)
    smd = box(min(x0, x1) + 0.5, max(x0, x1) - 0.5, min(y0, y1) + 0.5, max(y0, y1) - 0.5, Z_SMD, Z_PCB_B)
    ux, uy = bxy(USB_BX, PCB_L)
    usb = box(ux - 7.3, ux + 0.2, uy - 4.5, uy + 4.5, Z_PCB_B - 3.2, Z_PCB_B)
    return pcb, lcd, smd, usb


# ─── uscita ──────────────────────────────────────────────────────────────────

def write_stl(m, path):
    import trimesh
    mesh = m.to_mesh()
    t = trimesh.Trimesh(vertices=mesh.vert_properties[:, :3], faces=mesh.tri_verts, process=False)
    t.export(path)
    return t


def per_stampa(m, faccia):
    """Appoggia il pezzo sul piatto (Z=0) con la faccia indicata verso il basso."""
    if faccia == "davanti":
        m = m.rotate([180, 0, 0])
    elif faccia == "fianco_x":
        m = m.rotate([0, 90, 0])
    bb = m.bounding_box()
    return m.translate([-bb[0], -bb[1], -bb[2]])


def pezzi():
    cop = coperchio_base()
    return {
        "1_cornice": (cornice(), "davanti"),
        "2_separatore": (separatore(), "retro"),
        "2_separatore_senza_viti": (separatore(premi_scheda=True), "retro"),
        "3A_coperchio_piede_fisso": (cop + piede_fisso(), "tavolo"),
        "3B_coperchio_piedini_girevoli": (cop + pattino_girevole(), "retro"),
        "3B_piedino_x2": (_braccio(0, 0, +1), "piedino"),
        "3C_coperchio_semplice": (cop, "retro"),
        "3C_supporto_separato": (supporto_separato(), "supporto"),
        "3U_supporto_universale": (supporto_universale(), "supporto"),
        "3V_supporto_basso": (supporto_basso(), "supporto"),
    }


def main(out):
    os.makedirs(out, exist_ok=True)
    print(f"Case esterno: {W:.1f} x {H:.1f} x {PROF:.1f} mm (cornice {PROF_F:.1f} + coperchio {PROF - PROF_F:.1f})")
    for name, (m, faccia) in pezzi().items():
        if faccia == "davanti":
            p = per_stampa(m, "davanti")
        elif faccia == "piedino":
            p = per_stampa(m.rotate([-90, 0, 0]), "retro")
        elif faccia == "tavolo":   # appoggiato sul piano del tavolo, come starà sulla scrivania
            p = per_stampa(to_world(m).rotate([90, 0, 0]), "retro")
        elif faccia == "supporto":
            p = per_stampa(m.rotate([90, 0, 0]), "retro")
        else:
            p = per_stampa(m, "retro")
        t = write_stl(p, os.path.join(out, name + ".stl"))
        bb = p.bounding_box()
        print(f"  {name}: {bb[3]-bb[0]:.1f} x {bb[4]-bb[1]:.1f} x {bb[5]-bb[2]:.1f} mm, "
              f"{p.volume()/1000:.1f} cm³, chiuso={t.is_watertight}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "stl")

