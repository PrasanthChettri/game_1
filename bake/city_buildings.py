"""Every building of Kuzhambupuram: shells and houses that many share, then the shops and lodges by name.

build(stage, tag, building) paints one. It returns extra occluders ({"tag", "box", "h"}) where the
footprint alone would not do (the coffee stall). Landmarks live in city_landmarks.py.
"""
from __future__ import annotations

import functools
import math

import numpy as np

from bake import city_art as art
from bake.city_kit import (CLOTH, CREAM, DARK, GOLD, INK, LEAF, MAROON, NAVY, RED, TEAL, TIN, WOOD, Panel, Site, _c, antenna,
                           dim, dish, mix, pot_plant, tank, washing_line)
from bake.sdf import Model, ry, rz, vec

PINK, OCHRE, SKY, MINT, BRICK, LILAC = (226, 164, 150), (232, 188, 112), (144, 190, 196), (166, 204, 172), (196, 104, 78), (186, 164, 196)
BUFF, WHITEWASH, TILE, STRAW = (224, 200, 158), (238, 226, 202), (190, 92, 62), (204, 170, 108)


# -- shared pieces ------------------------------------------------------------------
def shell(s, base, trim=CREAM, y=("oso", "www"), x=("oso", "www"), shutter=TEAL, rail=TEAL, solid=None, roof=(178, 148, 128),
          parapet=0.8, wash=0.5, goods=None, door=(120, 66, 48)):
    """A plastered box. y and x list the floors of each wall from the ground up, one letter a bay:
    o open shop, s shutter, d door, w window, W wide window, b balcony, . blank."""
    n = len(y)
    fh = s.h / n
    skins, later = {}, []
    for side, rows in (("y", y), ("x", x)):
        W = s.wide[side]
        p = Panel(W, s.h, base, 64, s.tag * 2 + (side == "x"))
        p.weather(base)
        for f, row in enumerate(rows):
            z, cw = f * fh, W / len(row)
            if f:
                p.rect(0, z - 0.10, W, 0.22, trim)
            for i, k in enumerate(row):
                a = i * cw
                if k == "o":
                    p.opening(a + 0.25, cw - 0.5, min(2.6, fh - 0.8), goods, z, i + f * 9)
                elif k == "s":
                    p.shutter(a + 0.25, cw - 0.5, min(2.6, fh - 0.8), ((108, 128, 130), (150, 92, 70), (92, 116, 104), (136, 122, 140))[(i + s.tag) % 4], z)
                elif k == "d":
                    p.door(a + cw / 2 - 0.5, 1.0, 2.1, door, trim, z)
                elif k == "w":
                    ww = min(1.25, cw * 0.55)
                    p.window(a + cw / 2 - ww / 2, z + fh * 0.30, ww, min(1.35, fh * 0.42), trim, shutter)
                    later.append((side, a + cw / 2 - ww / 2 - 0.2, a + cw / 2 + ww / 2 + 0.2, z + fh * 0.30 + min(1.35, fh * 0.42) + 0.16))
                elif k == "W":
                    p.window(a + cw * 0.14, z + fh * 0.30, cw * 0.72, min(1.35, fh * 0.42), trim, shutter)
                elif k == "b":
                    p.door(a + cw * 0.5 - 0.95, 0.85, 2.0, shutter, trim, z)
                    p.window(a + cw * 0.5 + 0.15, z + 0.8, 0.85, 1.2, trim, shutter)
        skins[side] = p
    b = s.b
    s.box((b.x0, b.y0, 0), (b.x1, b.y1, s.h), None, skins["x"].tex(), skins["y"].tex())
    for side, rows in (("y", y), ("x", x)):
        W = s.wide[side]
        for f in range(1, n):
            s.bump(side, 0, W, f * fh - 0.06, f * fh + 0.08, 0.22, trim)
        for f, row in enumerate(rows):
            cw, i = W / len(row), 0
            while i < len(row):
                j = i
                while j < len(row) and row[j] == "b":
                    j += 1
                if j > i:
                    s.balcony(side, i * cw + 0.15, j * cw - 0.15, f * fh + 0.12, 1.0, trim, rail, solid, wash if (f + i + s.tag) % 3 else 0, s.tag * 7 + f * 3 + i)
                i = max(j, i + 1)
    for side, a0, a1, z in later:
        s.bump(side, a0, a1, z, z + 0.09, 0.38, trim)
    s.roof(roof, s.tag)
    s.parapet(parapet, mix(base, trim, 0.25))
    return fh


def sign(s, side, a0, a1, z0, z1, bg, lines, line=GOLD, depth=0.16, out=0.0, edge=WOOD, glow=None, seed=0):
    """A name board. lines: (text, bottom, height, options) with bottom and height as shares of the board."""
    p = Panel(a1 - a0 - 0.08, z1 - z0 - 0.08, bg, 80, seed + s.tag)
    if line:
        p.rect(0.05, 0.05, p.w - 0.10, p.h - 0.10, (*bg, 0), line, 0.05)
    for text, lo, h, kw in lines:
        kw = dict(kw)
        a, w = kw.pop("a", 0.03), kw.pop("w", 0.94)
        p.words(text, a * p.w, lo * p.h, w * p.w, h * p.h, **kw)
    s.board(side, a0, a1, z0, z1, p, depth, out, edge, glow)


def head_room(s, x, y, color, w=2.6, d=2.8, h=2.3):
    """The little room at the top of the stairs."""
    p, q = Panel(w, h, color, 48, s.tag), Panel(d, h, dim(color, 0.96), 48, s.tag + 1)
    p.door(w / 2 - 0.45, 0.9, 1.9, (92, 112, 110))
    q.window(d / 2 - 0.4, 0.9, 0.8, 0.8)
    p.drip(0, h, w, 7)
    z = s.h
    s.box((x, y, z), (x + w, y + d, z + h), (206, 186, 160), q.tex(), p.tex(), back=False)
    s.box((x - 0.15, y - 0.15, z + h), (x + w + 0.15, y + d + 0.15, z + h + 0.12), (218, 200, 172), color, CREAM, back=False)


def junk(s, base, seed=0, washing=True, room=True, tanks=1, dishes=1, plants=2, aerial=True):
    """What collects on a flat roof."""
    r, b, z = np.random.default_rng(seed + s.tag), s.b, s.h
    w, d = b.x1 - b.x0, b.y1 - b.y0
    if room:
        head_room(s, b.x0 + 0.6, b.y0 + 0.6, mix(base, CREAM, 0.3))
    for i in range(tanks):
        c = ((56, 52, 66), (56, 52, 66), (60, 110, 150), (214, 196, 120))[r.integers(4)]
        s.model(tank(0.7 + 0.15 * r.random(), 1.4, c), b.x1 - 1.5 - i * 1.8, b.y0 + 1.5, z)
    for i in range(dishes):
        s.model(dish(((214, 212, 206), (206, 120, 90))[i % 2]), b.x0 + w * (0.55 + 0.2 * i), b.y1 - 0.9, z)
    if aerial:
        s.model(antenna(2.2 + r.random()), b.x0 + 0.9 + r.random() * 1.6, b.y0 + 0.9 + r.random(), z + (2.3 if room else 0), 20)
    for i in range(plants):
        s.model(pot_plant(int(r.integers(5)), 1.1), b.x1 - 0.7, b.y1 - 0.9 - i * 0.9, z)
    if washing and w > 6:
        L = min(5.0, w * 0.45)
        x, y = b.x0 + w * 0.42, b.y0 + d * 0.52
        for q in (x, x + L):
            s.box((q, y - 0.05, z), (q + 0.07, y + 0.02, z + 1.75), WOOD, WOOD, WOOD, back=False)
        s.quad((x, y, z + 0.55), (L, 0, 0), (0, 0, 1.15), washing_line(L, s.tag + seed).tex(grain=0.05), n=(0, 1, 0))


def tiles(w, l, seed=0, color=TILE):
    """Clay roof tiles, seen as rows."""
    p = Panel(w, l, color, 40, seed)
    r = p.rng
    rows, cols = int(l / 0.36), int(w / 0.30)
    for j in range(rows + 1):
        for i in range(cols + 1):
            c = mix(dim(color, 0.80 + 0.36 * r.random()), (150, 120, 96), 0.35 * (r.random() < 0.12))
            p.rect(i * 0.30 + 0.02 + (j % 2) * 0.05, j * 0.36 + 0.05, 0.26, 0.31, c)
        p.rect(0, j * 0.36, w, 0.06, dim(color, 0.55))
    for _ in range(int(w * l / 12)):
        p.oval(r.random() * w, r.random() * l * 0.5, 0.3 + r.random() * 0.6, 0.15 + r.random() * 0.2, (*mix(color, (110, 128, 74), 0.55), ))
    return p.tex(28)


def thatch(w, l, seed=0):
    p = Panel(w, l, STRAW, 48, seed)
    r = p.rng
    for _ in range(int(w * l * 38)):
        a, z = r.random() * w, r.random() * l
        c = mix((230, 200, 132), (142, 108, 78), r.random())
        p.line((a, z), (a + (r.random() - 0.5) * 0.14, z - 0.45), c, 0.05)
    for j in range(1, int(l / 0.9) + 1):
        p.rect(0, j * 0.9, w, 0.07, (148, 112, 78))
    return p.tex(30)


def gable(s, ze, zr, cover, wall, over=0.45, y0=None, y1=None, x0=None, x1=None, ridge=(170, 80, 56)):
    """A pitched roof with its ridge along x, over the footprint or a part of it."""
    b = s.b
    x0, x1 = (b.x0 if x0 is None else x0) - over * 0.7, (b.x1 if x1 is None else x1) + over * 0.7
    y0, y1 = (b.y0 if y0 is None else y0) - over, (b.y1 if y1 is None else y1) + over
    ym, w = (y0 + y1) / 2, x1 - x0
    rise, run = zr - ze, (y1 - y0) / 2
    L = math.hypot(rise, run)
    s.quad((x0, y1, ze), (w, 0, 0), (0, -run, rise), cover(w, L, s.tag), n=(0, rise, run))
    s.quad((x1, y0, ze), (-w, 0, 0), (0, run, rise), cover(w, L, s.tag + 1), n=(0, -rise, run))
    s.quad((x0, y1, ze - 0.13), (w, 0, 0), (0, 0, 0.13), dim(ridge, 0.7), n=(0, 1, 0))
    s.box((x0, ym - 0.16, zr - 0.10), (x1, ym + 0.16, zr + 0.13), ridge, dim(ridge, 0.9), ridge, back=False)
    p = Panel(2 * run, rise, None, 48, s.tag)
    p.poly([(0, 0), (2 * run, 0), (run, rise)], wall)
    p.disc(run, rise * 0.42, min(0.32, rise * 0.24), dim(wall, 0.45))
    s.quad((x1 - over * 0.7, y1, ze), (0, -2 * run, 0), (0, 0, rise), p.tex(), n=(1, 0, 0))
    q = Panel(2 * run, rise + 0.02, None, 48)               # barge boards along the gable's edge
    for t0, t1 in (((0, 0), (run, rise)), ((2 * run, 0), (run, rise))):
        q.line(t0, t1, dim(ridge, 0.8), 0.24)
    s.quad((x1, y1, ze - 0.02), (0, -2 * run, 0), (0, 0, rise + 0.02), q.tex(grain=0), n=(1, 0, 0))


def house(s, base=OCHRE, trim=CREAM, door=TEAL, cover=tiles, verandah=1.5, band=MAROON):
    """A tiled house with a pillared verandah along its sunny side."""
    b, ze, zr = s.b, 2.55, 2.55 + min(1.9, (s.b.y1 - s.b.y0) * 0.19)
    yw = b.y1 - verandah
    W, D = b.x1 - b.x0, b.y1 - b.y0
    p = Panel(W, ze + 0.3, base, 64, s.tag)
    p.weather(base)
    n = max(2, int(W / 2.8))
    for i in range(n):
        a = (i + 0.5) * W / n
        if i == n // 2:
            p.door(a - 0.5, 1.0, 2.0, door, trim)
        else:
            p.window(a - 0.5, 0.95, 1.0, 1.0, trim, door)
    p.rect(0, 0, W, 0.5, band)
    q = Panel(D - verandah, ze + 0.3, base, 64, s.tag + 1)
    q.weather(base)
    for i in range(max(1, int(D / 3.6))):
        q.window(1.0 + i * 3.0, 0.95, 1.0, 1.0, trim, door)
    q.rect(0, 0, q.w, 0.5, band)
    s.box((b.x0, b.y0, 0), (b.x1, yw, ze + 0.3), None, q.tex(), p.tex())
    s.box((b.x0, yw, 0), (b.x1, b.y1, 0.35), (196, 120, 92), dim(band, 0.9), mix(band, CREAM, 0.12), back=False)
    k = max(3, int(W / 2.6))
    for i in range(k + 1):
        x = b.x0 + 0.1 + i * (W - 0.36) / k
        s.box((x, b.y1 - 0.32, 0.35), (x + 0.2, b.y1 - 0.1, ze - 0.1), trim, dim(trim, 0.9), trim, back=False)
        s.box((x - 0.05, b.y1 - 0.37, 0.35), (x + 0.25, b.y1 - 0.05, 0.85), band, dim(band, 0.9), band, back=False)
    gable(s, ze, zr, cover, base)
    L = min(3.6, W * 0.4)
    s.quad((b.x0 + 0.5, b.y1 - 0.2, 1.15), (L, 0, 0), (0, 0, 1.15), washing_line(L, s.tag).tex(grain=0.05), n=(0, 1, 0))
    s.model(pot_plant(s.tag % 5, 1.0), b.x1 - 0.5, b.y1 + 0.18, 0)
    s.model(pot_plant((s.tag + 2) % 5, 0.8), b.x1 - 1.1, b.y1 + 0.18, 0)


def pipes(s, side, a, c=(120, 104, 110)):
    s.bump(side, a, a + 0.12, 0, s.h, 0.12, c)
    s.bump(side, a - 0.5, a, s.h * 0.55, s.h * 0.55 + 0.1, 0.1, c)


def ad(s, side, a0, a1, z0, z1, bg, lines, frame=None):
    """An advertisement painted straight onto the plaster."""
    p = Panel(a1 - a0, z1 - z0, bg, 72, s.tag + int(a0 * 3))
    if frame:
        p.rect(0.08, 0.08, p.w - 0.16, p.h - 0.16, bg, frame, 0.07)
    for text, lo, h, kw in lines:
        kw = dict(kw)
        a, w = kw.pop("a", 0.05), kw.pop("w", 0.90)
        p.words(text, a * p.w, lo * p.h, w * p.w, h * p.h, **kw)
    p.drip(0, p.h, p.w, int(p.w * 1.5))
    s.sheet(side, a0, a1, z0, z1, p.tex(40, grain=0.12), 0.04, True, 0.24 if side == "x" else 0)
    return p


def posters(s, side, spots, z=0.9, w=1.5, h=2.1):
    """Film posters pasted in a row: (a, which film)."""
    for a, i in spots:
        s.sheet(side, a, a + w, z, z + h, art.poster(i, w, h).tex(48, grain=0.10), 0.04, True, 0.22 if side == "x" else 0)


TA = dict(lang="tamil")
IMP, SHOW, COOP, ROCK, BRL, BAU, TCC, STEN = ("impact.ttf", "SHOWG.TTF", "COOPBL.TTF", "ROCKEB.TTF", "BRLNSDB.TTF", "BAUHS93.TTF", "TCCEB.TTF", "STENCIL.TTF")


# -- the block with the coffee stall ----------------------------------------------------
def sambar(s):
    shell(s, OCHRE, y=("oo", "bbb"), x=("so.o", "wwww"), shutter=(136, 60, 48), rail=RED, goods=((214, 120, 50), CREAM, (196, 66, 40), (110, 150, 80)))
    sign(s, "y", 0.3, 10.7, 2.75, 4.25, RED, (("HOTEL SAMBAR PALACE", 0.36, 0.56, dict(color=GOLD, font=COOP, block=(90, 16, 24))),
                                             ("100% VEG.   MEALS READY.   SAMBAR UNLIMITED", 0.09, 0.22, dict(color=CREAM))))
    s.awning("y", 0.4, 10.6, 2.75, 1.2, 0.45, ((214, 90, 40), CREAM))
    sign(s, "x", 0.4, 5.4, 2.8, 3.9, NAVY, (("சாம்பார்", 0.12, 0.76, dict(color=GOLD, **TA)),))
    ad(s, "x", 6.2, 11.7, 4.2, 6.9, (226, 200, 90), (("SAMBAR", 0.50, 0.42, dict(color=RED, font=COOP, block=CREAM)), ("IT IS A SOUP. IT IS A SAUCE.", 0.27, 0.16, dict(color=NAVY)),
                                                   ("IT IS A SITUATION.", 0.07, 0.17, dict(color=NAVY))), RED)
    m = Model()                                               # a bucket of sambar with its ladle
    steel = _c((206, 208, 204))
    m.tube((0, 0, 0), (0, 0, 1.9), 1.25, 1.65, color=steel, spec=0.5, round=0.05)
    m.rod((0, 0, 1.72), (0, 0, 1.96), 1.52, _c((222, 116, 40)))
    m.ring((0, 0, 1.9), 1.62, 0.10, color=steel, spec=0.8)
    for x, y, r, c in ((0.5, 0.3, 0.30, (150, 170, 70)), (-0.5, 0.5, 0.26, (206, 60, 40)), (0.1, -0.7, 0.28, (236, 160, 60)), (0.9, -0.5, 0.2, (110, 140, 60))):
        m.blob((x, y, 1.95), (r, r, 0.16), color=_c(c))
    m.limb((-0.4, -0.3, 1.9), (-1.7, -0.9, 3.6), 0.09, 0.07, steel, spec=0.6)
    s.model(m, 57.6, 86.2, s.h)
    junk(s, OCHRE, 1, washing=False)


def lakshya(s):
    shell(s, PINK, y=("oosd", "bbb", "bbb"), x=("oso", "bwb", "bwb"), shutter=TEAL, rail=(44, 128, 130), wash=0.62, roof=(170, 132, 118))
    sign(s, "y", 0.3, 10.7, 2.85, 3.75, NAVY, (("LAKSHYA LODGE", 0.12, 0.76, dict(color=GOLD, font=ROCK, block=(14, 20, 60))),))
    sign(s, "x", 0.3, 10.7, 2.85, 3.75, (24, 104, 110), (("BOARDING & LODGING. HOT WATER ON REQUEST. REQUEST DENIED.", 0.18, 0.62, dict(color=CREAM)),))
    s.hoarding("y", 0.3, 10.9, s.h + 1.2, s.h + 5.0, art.poster(0, 10.6, 3.8), -0.7)
    s.awning("y", 0.4, 5.2, 2.8, 1.0, 0.45, ((36, 120, 124), CREAM))
    s.awning("x", 0.4, 10.4, 2.8, 1.0, 0.45, ((214, 150, 50), (160, 50, 50)))
    posters(s, "y", ((8.1, 3),), 0.5, 1.3, 1.9)
    pipes(s, "x", 3.75)
    junk(s, PINK, 2, tanks=2, plants=0, dishes=0)


def meena(s):
    shell(s, SKY, y=("s.s", "www"), x=("ooo", "WWW"), shutter=MAROON, goods=((206, 50, 80), (240, 180, 50), (40, 130, 140), (150, 50, 120), (90, 150, 80)))
    sign(s, "x", 0.3, 12.7, 3.0, 4.35, (28, 52, 116), (("MEENA TEXTILES", 0.42, 0.52, dict(color=GOLD, font=COOP, block=(12, 20, 60))),
                                                    ("மீனா டெக்ஸ்டைல்ஸ்", 0.06, 0.34, dict(color=CREAM, **TA))))
    p = Panel(12.4, 2.5, None, 48, 5)                          # saris let down from the roof
    for i in range(17):
        c, l = CLOTH[(i * 5 + 2) % len(CLOTH)], 1.7 + 0.75 * p.rng.random()
        a = i * 0.735
        p.rect(a, 2.5 - l, 0.56, l, c)
        p.rect(a, 2.5 - l, 0.56, 0.24, GOLD)
        p.rect(a + 0.36, 2.5 - l, 0.07, l, dim(c, 0.72))
        p.rect(a + 0.10, 2.5 - l, 0.06, l, dim(c, 1.15))
    s.sheet("x", 0.3, 12.7, s.h - 1.75, s.h + 0.75, p.tex(grain=0.06), 0.10, False, 0.16)
    s.awning("x", 0.3, 12.7, 2.95, 1.1, 0.45, ((206, 60, 100), CREAM))
    ad(s, "y", 0.6, 9.4, 3.9, 6.6, (240, 224, 186), (("DISHYUM", 0.42, 0.50, dict(color=RED, font=SHOW, block=GOLD)), ("TOOTH POWDER. FOR THOSE WITH TEETH LEFT.", 0.10, 0.22, dict(color=NAVY))), RED)
    junk(s, SKY, 3)


def xerox(s):
    shell(s, MINT, y=("os",), x=("oo.",), goods=((230, 226, 210), (120, 80, 56), (170, 120, 80)))
    sign(s, "x", 0.3, 8.7, 2.9, 4.3, (236, 200, 70), (("XEROX & COFFIN BOX", 0.34, 0.58, dict(color=MAROON, font=IMP, block=CREAM)), ("BOTH SIDES. SAME DAY.", 0.08, 0.22, dict(color=INK))))
    sign(s, "y", 0.4, 7.6, 2.9, 4.2, MAROON, (("XEROX & COFFIN BOX", 0.2, 0.6, dict(color=GOLD, font=IMP)),))
    for i in range(3):                                         # stock, on the roof
        z = s.h + i * 0.62
        s.box((85.2 + i * 0.25, 54.2, z), (87.0 + i * 0.25, 58.6, z + 0.55), (164, 106, 66), (132, 80, 54), (150, 94, 60), back=False)
        s.box((85.9 + i * 0.25, 54.6, z + 0.55), (86.3 + i * 0.25, 58.2, z + 0.60), GOLD, GOLD, GOLD, back=False)
    junk(s, MINT, 4, room=False, washing=False)


# -- the cinema block -------------------------------------------------------------------
def mobiles(s):
    shell(s, LILAC, y=("os.", "www"), x=("oooo", "wwww"), shutter=NAVY, goods=((40, 60, 120), (220, 60, 80), (90, 190, 200), (240, 220, 120)))
    sign(s, "x", 0.3, 15.7, 2.8, 4.1, (226, 60, 40), (("MASS MOBILES", 0.12, 0.78, dict(color=(255, 240, 180), font=BAU, block=(110, 16, 40), a=0.02, w=0.55)),
                                                  ("RECHARGE. REPAIR. REVENGE.", 0.24, 0.52, dict(color=CREAM, a=0.60, w=0.38))))
    ad(s, "y", 1.0, 10.0, 3.7, 6.2, (56, 74, 140), (("MISSED CALL?", 0.48, 0.42, dict(color=GOLD, font=IMP)), ("HE WAS FLYING.", 0.12, 0.30, dict(color=CREAM, font=IMP))), GOLD)
    s.awning("x", 0.3, 15.7, 2.75, 1.0, 0.4, ((60, 80, 150), CREAM))
    x, y, z = 143.4, 71.6, s.h                                  # a telephone two storeys high
    q = Panel(2.6, 4.8, (36, 32, 48), 64, 3)
    scr = art.poster(3, 2.3, 3.9)
    q.image(scr.s, 0.15, 0.55, 2.3, 3.9)
    q.disc(1.3, 0.28, 0.17, (90, 84, 104))
    s.box((x, y - 0.35, z + 0.5), (x + 2.6, y, z + 5.3), (74, 68, 88), (54, 48, 70), (36, 32, 48), back=True)
    s.quad((x, y + 0.02, z + 0.5), (2.6, 0, 0), (0, 0, 4.8), q.tex(48, grain=0.04), sign=True, n=(0, 1, 0))
    s.box((x + 0.3, y - 0.9, z), (x + 2.3, y + 0.5, z + 0.5), (150, 140, 140), TIN, TIN, back=False)
    m = Model()                                                 # and a mast
    red, white = _c((206, 60, 44)), _c((236, 228, 214))
    for i in range(5):
        a, b_ = 0.75 - i * 0.12, 0.75 - (i + 1) * 0.12
        c = white if i % 2 else red
        for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            m.limb((sx * a, sy * a, i * 1.5), (sx * b_, sy * b_, (i + 1) * 1.5), 0.055, color=c)
        m.limb((a, a, i * 1.5), (b_, -b_, (i + 1) * 1.5), 0.035, color=c)
        m.limb((a, a, i * 1.5), (-b_, b_, (i + 1) * 1.5), 0.035, color=c)
    for k in (0, 2.1, 4.2):
        m.box((0.4 * math.cos(k), 0.4 * math.sin(k), 7.0), (0.10, 0.16, 0.6), rz(math.degrees(k)), white)
    s.model(m, 140.6, 63.4, z)
    junk(s, LILAC, 5, dishes=2)


def gravity(s):
    shell(s, (236, 206, 196), y=("o.s",), x=("oo",), goods=((230, 226, 214), (180, 60, 70), (60, 110, 150)))
    sign(s, "x", 0.2, 6.8, 2.7, 4.0, (40, 36, 60), (("HAIR BY GRAVITY", 0.32, 0.60, dict(color=(250, 150, 170), font=BRL)), ("CUT. SHAVE. SLOW MOTION.", 0.08, 0.20, dict(color=CREAM))))
    sign(s, "y", 0.3, 8.7, 2.7, 3.9, (40, 36, 60), (("HAIR BY GRAVITY", 0.18, 0.64, dict(color=(250, 150, 170), font=BRL)),))
    m = Model()                                                 # a comb for giants, teeth up
    c = _c((232, 96, 84))
    m.box((0, 0, 0.7), (2.6, 0.12, 0.28), color=c, round=0.10)
    for i in range(14):
        m.limb((-2.45 + i * 0.377, 0, 0.8), (-2.45 + i * 0.377, 0, 2.5 if i not in (4, 5) else 1.3), 0.085, 0.06, color=c)
    s.model(m, 144.6, 54.4, s.h, -45)
    junk(s, PINK, 6, room=False, washing=False, dishes=0)


# -- the market square --------------------------------------------------------------------
PRODUCE = {"BANANA": ((238, 200, 60), (206, 176, 50), (150, 168, 66)), "ONION": ((184, 74, 104), (206, 112, 124), (150, 54, 90)),
           "FLOWERS": ((250, 170, 40), (246, 236, 214), (220, 60, 90)), "BRINJAL": ((96, 44, 116), (126, 66, 140), (70, 36, 92)),
           "MANGO": ((248, 184, 60), (240, 138, 50), (190, 180, 70)), "POTS": ((194, 100, 64), (166, 80, 56), (210, 130, 84))}
CANOPY = {"BANANA": ((226, 70, 50), CREAM), "ONION": ((40, 128, 132), CREAM), "FLOWERS": ((214, 80, 130), (250, 220, 120)),
          "BRINJAL": ((236, 176, 60), (180, 50, 50)), "MANGO": ((60, 130, 90), CREAM), "POTS": ((70, 96, 160), (236, 220, 190))}
TAMIL = {"BANANA": "வாழைப்பழம்", "ONION": "வெங்காயம்", "FLOWERS": "பூக்கள்", "BRINJAL": "கத்தரிக்காய்", "MANGO": "மாம்பழம்", "POTS": "பானை"}


def market(s):
    """An open stall: cloth roof on poles, a stepped bank of produce facing the square."""
    b, name = s.b, s.b.name
    side = "y" if b.x1 - b.x0 > b.y1 - b.y0 else "x"
    W, D = s.wide[side], s.wide["x" if side == "y" else "y"]
    pal, r = PRODUCE[name], np.random.default_rng(s.tag)
    glow = 0.20 if side == "x" else 0.0
    # back wall of sacking
    p = Panel(W, 2.3, (178, 142, 104), 48, s.tag)
    p.weather((178, 142, 104))
    s.sheet(side, 0, W, 0, 2.3, p.tex(), -D + 0.1, False, glow)
    # three steps of crates, heaped
    for k in range(3):
        out, z = -0.35 - k * 0.75, 0.45 + k * 0.32
        s.bump(side, 0.15, W - 0.15, 0, z, 0.72, (150, 104, 70), out=out - 0.72 + 0.02)
        q = Panel(W - 0.3, 0.78, (120, 82, 62), 56, s.tag + k)
        c = pal[(k + s.tag) % 3]
        for _ in range(int(W * 36)):
            a, y = r.random() * q.w, r.random() * q.h
            t = dim(pal[(int(a / 1.4) + k) % 3] if r.random() < 0.85 else c, 0.75 + 0.4 * r.random())
            if name == "BANANA":
                q.line((a, y), (a + 0.22, y + 0.10), t, 0.09)
            elif name == "BRINJAL":
                q.oval(a, y, 0.14, 0.08, t)
                q.disc(a + 0.13, y, 0.04, LEAF)
            elif name == "POTS":
                q.disc(a, y, 0.20, t)
                q.disc(a, y, 0.10, dim(t, 0.5))
            else:
                q.disc(a, y, 0.09 + 0.03 * r.random(), t)
        o = s.at(side, 0.15, out, z)
        s.quad(o, s.at(side, W - 0.15, out, z) - o, s.at(side, 0.15, out - 0.72, z + 0.30) - o, q.tex(40, grain=0.05), glow=glow)
        for i in range(int(W / 1.4)):                             # price cards
            a = 0.8 + i * 1.4 + 0.3 * r.random()
            if k == 0:
                t = Panel(0.42, 0.34, CREAM, 64)
                t.words(str(int(10 + 5 * r.integers(12))), 0.05, 0.05, 0.32, 0.24, RED)
                s.sheet(side, a, a + 0.42, z + 0.16, z + 0.50, t.tex(48, grain=0), out + 0.04, False, glow)
    # poles, cloth roof with a sag, name on the front edge
    for a in (0.1, W - 0.2):
        for out in (-0.15, -D + 0.1):
            s.bump(side, a, a + 0.09, 0, 2.75, 0.09, (150, 112, 78), out=out)
    c0, c1 = CANOPY[name]
    n = 5
    zs = [2.98, 2.86, 2.72, 2.62, 2.56, 2.52]
    for k in range(n):
        p = Panel(W + 0.3, D / n + 0.12, c0, 40, s.tag + k)
        for i in range(int(W / 0.6) + 2):
            if i % 2:
                p.rect(i * 0.6, 0, 0.6, p.h, c1)
        out0, out1 = -D + (k + 1) * (D + 0.35) / n, -D + k * (D + 0.35) / n
        o = s.at(side, -0.15, out0, zs[k + 1])
        s.quad(o, s.at(side, W + 0.15, out0, zs[k + 1]) - o, s.at(side, -0.15, out1, zs[k]) - o, p.tex())
    q = Panel(W + 0.3, 0.62, c0, 72, s.tag)
    q.words(name, 0.2, 0.08, W * 0.42, 0.46, CREAM, IMP, rim=INK)
    q.words(TAMIL[name], W * 0.52, 0.06, W * 0.46, 0.50, GOLD, lang="tamil", rim=INK)
    s.sheet(side, -0.15, W + 0.15, 1.95, 2.55, q.tex(48, grain=0.03), 0.36, True, 0.3 if side == "x" else 0)
    if name == "BANANA":
        for i in range(5):
            s.model(bananas(), *s.at(side, 0.8 + i * 1.1, -0.1, 1.95))
    if name == "FLOWERS":
        g = Panel(W - 0.4, 1.0, None, 56, 3)
        for i in range(int(g.w / 0.24)):
            c = pal[i % 3]
            l = 0.55 + 0.4 * r.random()
            for j in range(int(l / 0.09)):
                g.disc(0.12 + i * 0.24, 1.0 - j * 0.09, 0.075, dim(c, 0.85 + 0.3 * r.random()))
        s.sheet(side, 0.2, W - 0.2, 1.35, 2.35, g.tex(48, grain=0), -0.1, False, glow)
    if name == "POTS":
        m = Model()
        for i in range(4):
            m.blob((0, 0, 0.32 + i * 0.52), (0.38 - i * 0.05, 0.38 - i * 0.05, 0.30), color=_c(dim((200, 106, 68), 0.85 + 0.1 * i)))
            m.ring((0, 0, 0.60 + i * 0.52), 0.18, 0.05, color=_c((150, 74, 54)))
        s.model(m, *s.at(side, W - 0.7, 0.05, 0))


@functools.lru_cache(maxsize=None)
def bananas():
    m = Model()
    m.limb((0, 0, 0.7), (0, 0, 0), 0.05, color=_c((120, 112, 60)))
    for k in range(4):
        for i in range(6):
            a = i / 6 * 6.28 + k * 0.5
            z = 0.52 - k * 0.15
            m.limb((0.07 * math.cos(a), 0.07 * math.sin(a), z), (0.23 * math.cos(a), 0.23 * math.sin(a), z + 0.10), 0.055, 0.03, _c((240, 204, 66) if (i + k) % 3 else (206, 190, 70)))
    return m


def greens(s):
    shell(s, (176, 204, 142), y=("oso", "bbb"), x=("oo", "ww"), shutter=(60, 104, 72), rail=(70, 110, 70), goods=((110, 156, 70), (220, 80, 50), (240, 170, 60), (90, 130, 60)))
    sign(s, "y", 0.3, 11.7, 2.35, 3.55, (34, 92, 62), (("GREENS & GRAVY", 0.16, 0.70, dict(color=(250, 226, 130), font=COOP, block=(12, 44, 40))),))
    ad(s, "x", 0.6, 9.4, 3.2, 5.7, (240, 226, 190), (("TODAY'S SPECIAL:", 0.60, 0.28, dict(color=(34, 92, 62))), ("YESTERDAY'S SPECIAL", 0.16, 0.36, dict(color=RED, font=COOP))), (34, 92, 62))
    s.awning("y", 0.4, 11.6, 2.35, 1.0, 0.35, ((70, 140, 84), CREAM))
    junk(s, MINT, 7, plants=5)


def tailor(s):
    shell(s, (240, 180, 130), y=("os", "WW"), x=("s.o", "www"), shutter=(120, 52, 90), goods=CLOTH)
    sign(s, "y", 0.2, 7.8, 2.3, 3.4, (112, 34, 86), (("TAILOR TIGHT-FIT", 0.34, 0.60, dict(color=GOLD, font=BRL)), ("IF YOU CAN BREATHE, IT IS FREE", 0.08, 0.22, dict(color=CREAM))))
    ad(s, "x", 1.0, 9.0, 2.6, 4.8, (112, 34, 86), (("TIGHT-FIT", 0.46, 0.46, dict(color=GOLD, font=BRL)), ("தையல்", 0.06, 0.38, dict(color=CREAM, **TA))), GOLD)
    p = Panel(4.6, 4.4, None, 56, 8)                             # one shirt, three sizes too small for anybody
    c = (72, 160, 168)
    p.poly([(1.2, 4.3), (1.9, 3.95), (2.7, 3.95), (3.4, 4.3), (4.5, 3.3), (3.9, 2.6), (3.35, 3.0), (3.1, 0.3), (1.5, 0.3), (1.25, 3.0), (0.7, 2.6), (0.1, 3.3)], c)
    p.poly([(1.9, 3.95), (2.3, 3.4), (2.7, 3.95), (3.0, 4.1), (2.35, 3.2), (1.6, 4.1)], CREAM)
    p.line((2.3, 3.4), (2.3, 0.3), dim(c, 0.6), 0.09)
    for i in range(5):
        p.disc(2.42, 2.9 - i * 0.55, 0.08, CREAM)
        p.line((1.6, 2.7 - i * 0.55), (2.1, 2.55 - i * 0.55), dim(c, 0.72), 0.06)
        p.line((3.0, 2.7 - i * 0.55), (2.6, 2.55 - i * 0.55), dim(c, 0.72), 0.06)
    s.quad((74.2, 147.6, s.h + 0.6), (4.6, 0, 0), (0, 0, 4.4), p.tex(grain=0.06), n=(0, 1, 0))
    for x in (74.6, 78.2):
        s.box((x, 147.4, s.h), (x + 0.1, 147.5, s.h + 4.5), WOOD, WOOD, WOOD, back=False)
    s.box((74.0, 147.4, s.h + 4.4), (79.0, 147.5, s.h + 4.5), WOOD, WOOD, WOOD, back=False)
    junk(s, OCHRE, 8, washing=False, dishes=0)


def chairs(s):
    shell(s, (150, 200, 208), y=("os", "WW"), x=("os", "WW"), shutter=(190, 70, 60), goods=((220, 60, 50), (60, 110, 180), (240, 190, 60), (90, 160, 90)))
    for side, w in (("y", 9), ("x", 9)):
        sign(s, side, 0.2, w - 0.2, 2.3, 3.5, (236, 190, 60), (("PLASTIC CHAIR WORLD", 0.30, 0.62, dict(color=(170, 30, 50), font=IMP, block=CREAM)), ("SIT. BREAK. REPEAT.", 0.07, 0.20, dict(color=NAVY))))
    m, c = Model(), _c((222, 58, 44))
    m.box((0, 0, 1.55), (1.05, 1.05, 0.10), color=c, round=0.09)
    for x, y in ((0.9, 0.9), (0.9, -0.9), (-0.9, 0.9), (-0.9, -0.9)):
        m.limb((x * 1.15, y * 1.12, 0.08), (x, y, 1.55), 0.13, 0.12, c)
    for y in (-0.95, -0.48, 0, 0.48, 0.95):
        m.limb((-0.98, y, 1.55), (-1.40, y * 0.95, 3.6), 0.13, 0.12, c)
    m.limb((-1.40, -0.95, 3.62), (-1.40, 0.95, 3.62), 0.20, color=c, k=0.05)
    for y in (-1, 1):
        m.limb((-1.15, y * 1.08, 2.4), (0.85, y * 1.12, 2.35), 0.14, 0.13, c, k=0.05)
        m.limb((0.85, y * 1.12, 2.35), (0.95, y * 0.98, 1.55), 0.13, 0.12, c, k=0.05)
    s.model(m, 87.0, 116.0, s.h, 45)
    for i, c2 in enumerate(((60, 116, 180), (240, 190, 60), (90, 160, 96))):       # stacks along the parapet
        t = Model()
        for k in range(6):
            t.box((0, 0, 0.35 + k * 0.17), (0.28, 0.28, 0.05), color=_c(dim(c2, 0.85 + 0.06 * k)), round=0.04)
            t.box((-0.27, 0, 0.65 + k * 0.17), (0.05, 0.27, 0.28), color=_c(dim(c2, 0.85 + 0.06 * k)), round=0.04)
        s.model(t, 83.2 + i * 1.0, 118.9, s.h, 90)
    junk(s, SKY, 9, washing=False, dishes=0, plants=0)


# -- north ----------------------------------------------------------------------------------
def second_half(s):
    shell(s, (232, 196, 150), y=("osds", "bbbb", "bbbb"), x=("sooo", "wwww", "wbbw"), shutter=(150, 64, 52), rail=(150, 64, 52), wash=0.55)
    sign(s, "y", 0.3, 11.7, 2.35, 3.3, MAROON, (("HOTEL SECOND HALF", 0.14, 0.74, dict(color=GOLD, font=ROCK, block=(60, 10, 26))),))
    sign(s, "x", 1.0, 13.0, 2.35, 3.3, MAROON, (("CHECK OUT BEFORE THE CLIMAX", 0.2, 0.62, dict(color=CREAM)),))
    s.hoarding("y", 1.0, 11.0, s.h + 1.0, s.h + 4.2, art.poster(4, 10, 3.2), -0.8)
    junk(s, OCHRE, 10, tanks=2, dishes=0)


def gold(s):
    shell(s, (240, 214, 150), y=("dso", "WWW"), x=("ooo.", "WWWW"), shutter=(110, 60, 40), goods=((250, 200, 60), (214, 150, 40), (250, 226, 140)))
    sign(s, "y", 0.3, 11.7, 2.55, 4.0, (120, 22, 30), (("GOLD LOAN IN 5 MIN", 0.34, 0.58, dict(color=(255, 214, 80), font=IMP, block=(60, 8, 20))), ("INTEREST FOR 50 YEARS", 0.08, 0.20, dict(color=CREAM))))
    sign(s, "x", 0.3, 11.7, 2.55, 3.8, (120, 22, 30), (("GOLD LOAN IN 5 MIN", 0.18, 0.66, dict(color=(255, 214, 80), font=IMP)),))
    m = Model()                                                   # a bangle nobody can carry away
    R, g = ry(90), _c((250, 190, 50))
    m.ring((0, 0, 2.2), 1.75, 0.34, R, g, spec=0.9)
    for i in range(12):
        a = i / 12 * 6.283
        m.blob((0.30, 1.75 * math.cos(a), 2.2 + 1.75 * math.sin(a)), 0.17, color=_c((206, 40, 60) if i % 2 else (40, 150, 120)), spec=0.9)
    m.box((0, 0, 0.15), (0.6, 1.3, 0.2), color=_c(MAROON))
    s.model(m, 72.4, 29.6, s.h, 45)
    junk(s, BUFF, 11, washing=False)


def tuition(s):
    shell(s, (176, 200, 214), y=("osd", "WWW", "WWW", "WWW"), x=("sooo", "WWWW", "WWWW", "WWWW"), shutter=(60, 84, 140), roof=(166, 150, 146))
    sign(s, "y", 0.3, 11.7, 2.25, 3.4, (28, 48, 120), (("TOWER OF TUITION", 0.34, 0.58, dict(color=(255, 226, 110), font=IMP)), ("SLEEP IS FOR THE SECOND RANK", 0.08, 0.20, dict(color=CREAM))))
    sign(s, "x", 0.5, 14.5, 2.25, 3.3, (28, 48, 120), (("TOWER OF TUITION", 0.16, 0.68, dict(color=(255, 226, 110), font=IMP)),))
    p = Panel(11, 4.6, (250, 214, 80), 64, 4)                       # the toppers
    p.rect(0, 3.55, 11, 1.05, (190, 30, 40))
    p.words("ALL FIRST RANK! ALL SAME BOY!", 0.3, 3.68, 10.4, 0.80, CREAM, IMP)
    for i in range(7):
        a = 0.35 + i * 1.5
        p.rect(a, 0.75, 1.3, 2.6, (120, 170, 200), CREAM, 0.08)
        p.oval(a + 0.65, 1.05, 0.55, 0.42, CREAM)
        p.oval(a + 0.65, 1.95, 0.36, 0.48, (166, 104, 72))
        p.oval(a + 0.65, 2.34, 0.40, 0.24, (40, 30, 44))
        for e in (-0.15, 0.15):
            p.disc(a + 0.65 + e, 1.98, 0.13, CREAM)
            p.disc(a + 0.65 + e, 1.98, 0.09, (60, 50, 70))
        p.line((a + 0.5, 1.68), (a + 0.8, 1.68), (90, 40, 40), 0.05)
        p.words("99.9", a + 0.15, 0.20, 1.0, 0.48, (190, 30, 40), IMP)
    s.hoarding("y", 0.5, 11.5, s.h + 0.9, s.h + 5.5, p, -0.7)
    junk(s, SKY, 12, tanks=3, washing=False, dishes=0)


def biryani(s):
    shell(s, (240, 200, 120), y=("oooo", "bbbb"), x=("ooso", "WWWW"), shutter=(40, 110, 80), rail=(40, 110, 80), wash=0, goods=((240, 170, 60), (206, 80, 40), CREAM, (120, 150, 60)))
    sign(s, "y", 0.3, 12.7, 2.75, 4.2, (24, 92, 72), (("BIRYANI UNIVERSITY", 0.34, 0.58, dict(color=(255, 214, 90), font=ROCK, block=(8, 44, 40))), ("DEGREE IN DUM.   PH.D. IN LEG PIECE.", 0.08, 0.20, dict(color=CREAM))))
    sign(s, "x", 0.4, 12.6, 2.75, 3.95, (24, 92, 72), (("பிரியாணி", 0.10, 0.80, dict(color=(255, 214, 90), a=0.02, w=0.46, **TA)), ("బిర్యానీ", 0.10, 0.80, dict(color=CREAM, lang="telugu", a=0.52, w=0.46))))
    s.awning("y", 0.4, 12.6, 2.75, 1.1, 0.4, ((206, 70, 40), (250, 220, 130)))
    m, cu = Model(), _c((214, 124, 66))                            # the pot has graduated
    m.blob((0, 0, 1.35), (2.05, 2.05, 1.30), color=cu, spec=0.5)
    m.tube((0, 0, 2.1), (0, 0, 2.75), 1.45, 1.62, color=cu, spec=0.5, k=0.10)
    m.ring((0, 0, 2.78), 1.60, 0.13, color=_c((240, 170, 100)), spec=0.7)
    m.blob((0, 0, 2.8), (1.45, 1.45, 0.42), color=_c((206, 200, 190)), spec=0.5)
    cap = _c((44, 38, 62))
    m.tube((0, 0, 3.1), (0, 0, 3.65), 0.75, 0.78, color=cap)
    m.box((0, 0, 3.72), (1.25, 1.25, 0.07), rz(8), cap)
    m.limb((0, 0, 3.8), (1.0, 0.75, 3.8), 0.045, color=_c(GOLD))
    m.limb((1.0, 0.75, 3.8), (1.05, 0.8, 3.0), 0.05, 0.10, _c(GOLD))
    s.model(m, 116.6, 27.4, s.h)
    junk(s, OCHRE, 13, washing=False, dishes=1)


def stunt(s):
    shell(s, (200, 176, 160), y=("sds", "www", "www"), x=("osso", "wwww", "wwww"), shutter=(150, 60, 44), rail=INK, roof=(160, 140, 134))
    sign(s, "y", 0.3, 10.7, 2.45, 3.6, INK, (("STUNT UNION OFFICE", 0.34, 0.58, dict(color=(250, 170, 50), font=STEN)), ("PLEASE USE THE DOOR", 0.08, 0.20, dict(color=CREAM))))
    sign(s, "x", 0.5, 14.5, 2.45, 3.5, INK, (("STUNT UNION OFFICE", 0.16, 0.68, dict(color=(250, 170, 50), font=STEN)),))
    for side, a, z, k in (("y", 3.0, 4.6, 1.0), ("x", 5.0, 7.6, 1.0), ("x", 11.0, 4.4, -1.0)):    # members leaving for work
        p = Panel(3.4, 3.2, None, 64, int(a * 7))
        r = p.rng
        c, w = (232, 214, 190), 1.7
        star = [(w + (1.05 + 0.5 * (i % 2) + 0.25 * r.random()) * math.cos(i / 22 * 6.283), 1.6 + (1.0 + 0.35 * (i % 2) + 0.2 * r.random()) * math.sin(i / 22 * 6.283)) for i in range(22)]
        p.poly(star, (186, 104, 78))
        d = (38, 30, 52)
        p.disc(w + 0.05 * k, 2.42, 0.26, d)
        p.poly([(w - 0.3, 2.15), (w + 0.3, 2.15), (w + 0.24, 1.35), (w - 0.24, 1.35)], d)
        for q0, q1 in (((w - 0.25, 2.05), (w - 0.95 * k, 2.65)), ((w + 0.25, 2.05), (w + 0.95 * k, 1.75)), ((w - 0.12, 1.4), (w - 0.62 * k, 0.55)), ((w + 0.12, 1.4), (w + 0.75 * k, 0.85))):
            p.line(q0, q1, d, 0.24)
            p.disc(*q1, 0.14, d)
        for i in range(9):
            t = i / 9 * 6.283
            p.line((w + 1.3 * math.cos(t), 1.6 + 1.2 * math.sin(t)), (w + 1.65 * math.cos(t + 0.1), 1.6 + 1.5 * math.sin(t + 0.1)), (96, 78, 92), 0.05)
        s.sheet(side, a, a + 3.4, z, z + 3.2, p.tex(40, grain=0.03), 0.03, True, 0.1 if side == "x" else 0)
    m = Model()                                                    # a springboard and mattresses, for the commute
    for i, c in enumerate(((60, 110, 170), (206, 70, 60), (240, 200, 90))):
        m.box((0.1 * i, 0, 0.25 + i * 0.42), (1.5, 1.0, 0.2), rz(i * 5), _c(c), round=0.16)
    s.model(m, 131.6, 30.6, s.h)
    junk(s, BUFF, 14, washing=True)


def moustache(s):
    shell(s, (226, 170, 140), y=("sdo", "WWW"), x=("oso.", "wwww"), shutter=(60, 60, 96), goods=(CREAM, (70, 60, 80), (200, 160, 80)))
    sign(s, "y", 0.3, 11.7, 2.35, 3.7, (24, 72, 84), (("MOUSTACHE BANK", 0.34, 0.60, dict(color=GOLD, font=ROCK, block=(8, 30, 44))), ("GROWTH: 14% PER ANNUM", 0.08, 0.22, dict(color=CREAM))))
    sign(s, "x", 0.4, 11.6, 2.35, 3.5, (24, 72, 84), (("மீசை", 0.10, 0.80, dict(color=GOLD, a=0.02, w=0.30, **TA)), ("MOUSTACHE BANK", 0.16, 0.66, dict(color=CREAM, font=ROCK, a=0.34, w=0.64))))
    m, c = Model(), _c((46, 38, 58))
    for k in (-1, 1):
        pts = [(0.05, 1.9), (0.9, 1.75), (1.9, 1.45), (2.8, 1.55), (3.3, 2.2), (3.1, 2.85), (2.6, 2.85)]
        rad = (0.42, 0.62, 0.50, 0.36, 0.25, 0.16, 0.08)
        for (a, b_), (r0, r1) in zip(zip(pts, pts[1:]), zip(rad, rad[1:])):
            m.limb((0, k * a[0], a[1]), (0, k * b_[0], b_[1]), r0, r1, c, k=0.10, spec=0.5)
    for y in (-1.2, 1.2):
        m.limb((-0.2, y, 0), (-0.2, y, 1.6), 0.09, color=_c((150, 120, 100)))
    s.model(m, 144.2, 28.8, s.h, 45)
    junk(s, PINK, 15, washing=False, dishes=0)


def back_lodge(s):
    wide = max(3, int(s.wide["y"] / 3.4))
    deep = max(2, int(s.wide["x"] / 3.4))
    i = s.tag % 3
    base = (LILAC, (206, 190, 150), (196, 206, 180))[i]
    shell(s, base, y=("s" * wide, "w" * wide, "wb" * (wide // 2)), x=("ds" * (deep // 2) or "d", "w" * deep, "wbb" * max(1, deep // 3)),
          shutter=((60, 96, 120), (140, 70, 56), TEAL)[i], rail=(120, 72, 60), wash=0.6)
    junk(s, base, 16, tanks=2, dishes=2)


# -- west -------------------------------------------------------------------------------------
def clinic(s):
    shell(s, (214, 226, 214), y=("s.s", "www"), x=("dooo", "wwww"), shutter=(60, 130, 120), goods=(CREAM, (150, 200, 200), (214, 90, 80)))
    sign(s, "x", 0.3, 11.7, 2.55, 3.95, (236, 236, 220), (("DR. DISHYUM CLINIC", 0.34, 0.58, dict(color=(24, 120, 104), font=IMP)), ("YOU BREAK IT, HE FIXES IT. HE ALSO BREAKS IT.", 0.08, 0.20, dict(color=RED))), line=(24, 120, 104))
    ad(s, "y", 1.5, 11.5, 3.6, 6.0, (24, 120, 104), (("FRACTURES:", 0.52, 0.38, dict(color=CREAM)), ("BUY 2 GET 1", 0.10, 0.38, dict(color=GOLD, font=IMP))), CREAM)
    m, sk, w = Model(), _c((196, 124, 88)), _c((244, 238, 222))       # the doctor's hand
    m.tube((0, 0, 0), (0, 0, 1.5), 0.70, 0.80, color=w, round=0.05)
    m.blob((0, 0, 2.3), (0.85, 1.05, 0.95), color=sk)
    for i in range(4):
        y = -0.75 + i * 0.5
        m.limb((0.45, y, 2.75), (1.0, y, 2.55), 0.30, 0.29, sk, k=0.05)
        m.limb((1.0, y, 2.55), (0.85, y, 1.95), 0.28, 0.24, sk, k=0.05)
    m.limb((0.75, -0.95, 1.75), (1.15, 0.25, 1.85), 0.29, 0.25, sk, k=0.05)
    for z in (0.35, 0.75, 1.15):
        m.ring((0, 0, z), 0.78, 0.07, rz(0) @ ry(8), _c((206, 200, 190)))
    m.box((0.98, 0.3, 2.35), (0.33, 0.34, 0.13), ry(20), w, round=0.05)
    s.model(m, 27.8, 57.4, s.h, 40)
    junk(s, MINT, 17, washing=False)


def fans(s):
    shell(s, (238, 176, 84), y=("sos", "www", "www"), x=("ods", "bbb", "bbb"), shutter=(176, 44, 40), rail=RED, wash=0)
    sign(s, "x", 0.2, 10.8, 2.35, 3.4, (170, 28, 34), (("FANS ASSOCIATION H.Q.", 0.34, 0.58, dict(color=(255, 226, 110), font=IMP)), ("MEMBERS: 4 CRORE.  CHAIRS: 6.", 0.08, 0.21, dict(color=CREAM))))
    p = Panel(8.5, 5.0, (36, 120, 130), 64, 6)
    art.burst(p, 0, 0, (244, 150, 60), (150, 36, 60), seed=2)
    p.image(art.hero("face"), 1.7, -0.3, 5.1, 5.1)
    p.words("THALAIVA!", 0.3, 0.15, 7.9, 1.05, (255, 230, 120), SHOW, rim=INK, block=(150, 24, 30))
    s.hoarding("x", 1.2, 9.7, s.h + 0.9, s.h + 5.9, p, -0.7)
    q = Panel(8.5, 1.5, None, 56, 7)                                  # marigolds over the hoarding
    garland(q, 0, 1.45, 8.5, 0.9, 4)
    s.sheet("x", 1.2, 9.7, s.h + 4.5, s.h + 6.0, q.tex(40, grain=0), -0.52, False, 0.2)
    ad(s, "y", 1.0, 11.0, 5.7, 8.5, (170, 28, 34), (("வேலு", 0.36, 0.58, dict(color=(255, 226, 110), **TA)), ("PAST. PRESENT. SEQUEL.", 0.08, 0.22, dict(color=CREAM))), GOLD)
    posters(s, "x", ((3.9, 1), (5.6, 2)), 0.4, 1.35, 1.8)
    junk(s, OCHRE, 18, dishes=0, washing=False)


def garland(p, a, z, w, sag, loops, colors=((250, 166, 36), (244, 206, 70), (236, 110, 40))):
    """Loops of marigolds from a to a+w, hanging sag metres below z."""
    for k in range(loops):
        for i in range(34):
            t = i / 33
            x, y = a + (k + t) * w / loops, z - sag * 4 * t * (1 - t)
            p.disc(x, y, 0.13, dim(colors[(i // 3) % 3], 0.86 + 0.26 * p.rng.random()))


def puncture(s):
    shell(s, (190, 178, 160), y=("oso", "www"), x=("oso", "w.w"), shutter=(80, 90, 120), goods=((60, 54, 66), (90, 80, 90), (180, 60, 50)))
    for side, w in (("y", 14), ("x", 13)):
        sign(s, side, 0.3, w - 0.3, 1.95, 3.15, (250, 206, 60), (("PUNCTURE & PHILOSOPHY", 0.34, 0.58, dict(color=INK, font=IMP)), ("EVERY TUBE HAS A HOLE. SO DO WE ALL.", 0.08, 0.21, dict(color=RED))), line=INK)
    m = Model()
    for i, (x, y) in enumerate(((0, 0), (0.12, 0.05), (-0.06, 0.1), (0.05, -0.08), (0.2, 0))):
        m.ring((x, y, 0.28 + i * 0.46), 0.95, 0.27, color=_c((62, 56, 72) if i % 2 else (78, 70, 84)))
    m.ring((0.2, 1.75, 1.0), 0.80, 0.23, rz(8) @ ry(78), _c((70, 62, 78)))
    m.ring((-0.2, -2.0, 0.27), 0.95, 0.27, color=_c((64, 58, 74)))
    s.model(m, 28.2, 87.0, s.h, 30)
    t = Panel(1.5, 1.5, None, 48)
    for i in range(5):
        s.model(_tyre(), *s.at("y", 5.4 + i * 0.95, 0.20, 0.42))
    junk(s, BUFF, 19, dishes=0)


@functools.lru_cache(maxsize=None)
def _tyre():
    m = Model()
    m.ring((0, 0, 0), 0.32, 0.10, rz(0) @ np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], np.float32), _c((62, 56, 70)))
    return m


# -- tiled houses, by number -------------------------------------------------------------------
HOUSES = ((OCHRE, CREAM, TEAL, MAROON), (PINK, CREAM, (60, 104, 84), (120, 50, 60)), (SKY, CREAM, (150, 66, 48), (40, 84, 110)),
          (WHITEWASH, (214, 190, 150), (40, 104, 120), BRICK), (MINT, CREAM, (140, 60, 50), (50, 96, 84)), ((240, 176, 120), CREAM, (50, 90, 130), MAROON))


def any_house(s):
    base, trim, door, band = HOUSES[s.tag % len(HOUSES)]
    house(s, base, trim, door, band=band, verandah=min(1.6, (s.b.y1 - s.b.y0) * 0.22))


NAMED = {"HOTEL SAMBAR PALACE": sambar, "LAKSHYA LODGE": lakshya, "MEENA TEXTILES": meena, "XEROX & COFFIN BOX": xerox, "MASS MOBILES": mobiles,
         "HAIR BY GRAVITY": gravity, "GREENS & GRAVY": greens, "TAILOR TIGHT-FIT": tailor, "PLASTIC CHAIR WORLD": chairs, "HOTEL SECOND HALF": second_half,
         "GOLD LOAN IN 5 MIN": gold, "TOWER OF TUITION": tuition, "BIRYANI UNIVERSITY": biryani, "STUNT UNION OFFICE": stunt, "MOUSTACHE BANK": moustache,
         "DR. DISHYUM CLINIC": clinic, "FANS ASSOCIATION H.Q.": fans, "PUNCTURE & PHILOSOPHY": puncture}
KINDS = {"house": any_house, "lodge": back_lodge, "market": market}


def build(st, tag, b):
    from bake import city_landmarks as marks
    s = Site(st, b, tag)
    f = marks.NAMED.get(b.name) or marks.KINDS.get(b.kind) or NAMED.get(b.name) or KINDS[b.kind]
    return f(s) or []
