"""The places people remember: cinema, cutout, coffee stall, godown, beach, function ground, and the ramps."""
from __future__ import annotations

import math

import numpy as np

from bake import city_art as art
from bake.city_buildings import (BRICK, COOP, IMP, OCHRE, ROCK, SHOW, STEN, TA, ad, gable, garland, junk, posters, sign, thatch)
from bake.city_kit import (CLOTH, CREAM, DARK, GOLD, INK, MAROON, NAVY, RED, TEAL, TIN, WOOD, Panel, _c, coconuts, dim, mix, palm, pot_plant, tank)
from bake.sdf import Model, ry, rz, vec
from mass.city import layout as L

STALL_FRONT = 290                          # tag of the counter, roof and front posts


# -- Rocket Talkies ---------------------------------------------------------------------
def cinema(s):
    b, H = s.b, s.h
    base, trim = (232, 176, 160), (250, 236, 206)
    W, D = s.wide["y"], s.wide["x"]
    p = Panel(W, H, base, 64, 1)
    p.weather(base, age=0.6)
    for i in range(int(W / 1.3)):                                   # deco pilasters
        if i % 2:
            p.rect(i * 1.3, 4.6, 0.32, H - 4.6, mix(base, trim, 0.5))
    for z in (4.4, 11.4):
        p.rect(0, z, W, 0.3, (40, 128, 132))
        p.rect(0, z + 0.3, W, 0.14, GOLD)
    p.rect(0, 0, W, 3.5, (126, 40, 56))
    for i in range(3):                                              # doors to the dream
        a = 9.4 + i * 2.6
        p.rect(a - 0.1, 0, 2.2, 2.9, GOLD)
        p.rect(a, 0, 2.0, 2.8, (64, 30, 60))
        p.rect(a + 0.1, 0.1, 0.85, 2.6, (246, 178, 84))
        p.rect(a + 1.05, 0.1, 0.85, 2.6, (226, 130, 70))
        for k in (0.55, 1.5):
            p.disc(a + k, 1.3, 0.09, INK)
    for a, words in ((1.0, "BALCONY"), (3.6, "BENCH"), (6.2, "FLOOR")):     # booking windows
        p.rect(a, 0.9, 1.7, 1.5, trim)
        p.rect(a + 0.15, 1.05, 1.4, 1.2, (50, 36, 60))
        p.rect(a + 0.5, 1.05, 0.7, 0.45, (246, 190, 92))
        p.words(words, a + 0.05, 2.48, 1.6, 0.45, GOLD, IMP)
    q = Panel(D, H, base, 64, 2)
    q.weather(base, age=0.8)
    for z in (4.4, 11.4):
        q.rect(0, z, D, 0.3, (40, 128, 132))
        q.rect(0, z + 0.3, D, 0.14, GOLD)
    q.rect(0, 0, D, 2.2, (126, 40, 56))
    for a in (2.2, 13.6):
        q.door(a, 1.7, 2.6, (60, 96, 104))
        q.words("EXIT", a + 0.2, 2.75, 1.3, 0.5, RED, IMP)
    for i in range(6):
        q.rect(1.2 + i * 2.8, 9.9, 1.6, 0.9, (58, 44, 68))
        for k in range(4):
            q.rect(1.2 + i * 2.8, 9.98 + k * 0.22, 1.6, 0.07, (150, 122, 122))
    s.box((b.x0, b.y0, 0), (b.x1, b.y1, H), None, q.tex(), p.tex())
    s.roof((196, 176, 160), 3)
    s.parapet(0.9, mix(base, trim, 0.4))
    for side, w in (("y", W), ("x", D)):
        s.bump(side, 0, w, 4.45, 4.62, 0.25, trim)
        s.bump(side, 0, w, H - 0.45, H - 0.25, 0.3, trim)

    # the canopy, edged with bulbs
    s.bump("y", 0.4, 18.0, 3.55, 4.05, 1.5, (214, 56, 48))
    e = Panel(17.6, 0.5, (214, 56, 48), 64)
    for i in range(44):
        e.disc(0.2 + i * 0.4, 0.40, 0.075, (255, 236, 160))
        e.disc(0.2 + i * 0.4, 0.09, 0.075, (255, 236, 160))
    e.words("DAILY 11 SHOWS.  CLIMAX REPEATED ON REQUEST.", 0.4, 0.14, 16.8, 0.22, CREAM, IMP)
    s.sheet("y", 0.4, 18.0, 3.55, 4.05, e.tex(48, grain=0), 1.52, True)

    # the hoarding: 100 days and counting
    hw, hz0, hz1 = 21.5, 5.0, 11.3
    big = art.poster(0, hw, hz1 - hz0, 3)
    big.rect(0, 0, hw, 0.55, (30, 26, 50))
    big.words("100th DAY!   MUSIC: LOUD   STORY: APPLIED FOR   DIRECTION: UPWARDS", 0.4, 0.09, hw - 0.8, 0.38, GOLD, IMP)
    s.board("y", 0.6, 0.6 + hw, hz0, hz1, big, 0.35, 0.05, (104, 70, 60))
    g = Panel(hw, 1.7, None, 56, 5)
    garland(g, 0, 1.6, hw, 1.05, 7)
    s.sheet("y", 0.6, 0.6 + hw, hz1 - 1.35, hz1 + 0.35, g.tex(40, grain=0), 0.62)

    # the fin, with the name running up it
    fa, fw, fh = 22.6, 2.9, 17.0
    s.bump("y", fa, fa + fw, 0, fh, 0.55, (40, 128, 132), out=-0.1)
    for i in range(3):
        s.bump("y", fa - 0.18 + i * (fw + 0.2) / 2, fa + 0.0 + i * (fw + 0.2) / 2, 0, fh + 0.5, 0.72, trim, out=-0.1)
    f = Panel(fw - 0.2, 12.2, (28, 96, 108), 64)
    for i, c in enumerate("ROCKET"):
        f.words(c, 0.25, 12.2 - (i + 1) * 1.98, fw - 0.7, 1.75, GOLD, IMP, rim=INK, block=(150, 24, 30))
    for i in range(30):
        for a in (0.10, fw - 0.30):
            f.disc(a, 0.2 + i * 0.40, 0.075, (255, 238, 170))
    s.sheet("y", fa + 0.1, fa + fw - 0.1, 4.4, 16.6, f.tex(44, grain=0.04), 0.49, True)
    sign(s, "y", 3.2, 21.0, H + 1.1, H + 3.6, (150, 26, 40), (("ROCKET TALKIES", 0.12, 0.78, dict(color=(255, 222, 100), font=SHOW, block=(70, 8, 30))),),
         line=(255, 236, 170), out=-0.7, depth=0.25)
    for a in (4, 8, 12, 16, 20):
        s.bump("y", a, a + 0.14, H, H + 1.2, 0.14, (96, 72, 70), out=-0.6)

    # posters in frames, and the shady side wall
    posters(s, "y", ((17.9, 2),), 0.7, 1.7, 2.4)
    posters(s, "x", ((4.6, 1), (6.6, 3), (8.6, 4), (10.6, 5)), 0.35, 1.7, 2.4)
    ad(s, "x", 1.2, 16.8, 5.4, 9.4, (34, 60, 120), (("SILENCE PLEASE.", 0.52, 0.40, dict(color=GOLD, font=COOP, block=(14, 20, 66))), ("HERO IS TALKING.", 0.12, 0.34, dict(color=CREAM, font=COOP))), GOLD)
    for k in range(4):                                              # fire stairs
        z = 1.0 + k * 0.9
        s.bump("x", 15.6 + k * 0.4, 17.4, z, z + 0.08, 0.38, (150, 90, 70))

    # the rocket
    m, red, cream, blue = Model(), _c((206, 50, 42)), _c((248, 236, 208)), _c((40, 110, 130))
    def bands(P):
        out = np.tile(np.array(cream, np.float32), (len(P), 1))
        out[(P[:, 2] > 4.6) | (np.abs(P[:, 2] - 1.6) < 0.35)] = red
        return out
    m.blob((0, 0, 4.3), (1.25, 1.25, 4.1), color=lambda P: bands(P + vec(0, 0, 4.3)), spec=0.4)
    m.tube((0, 0, 0.0), (0, 0, 0.7), 0.85, 0.62, color=_c((96, 84, 100)))
    for i in range(4):
        R = rz(45 + i * 90)
        m.cone(R @ vec(0.7, 0, 2.3), R @ vec(2.2, 0, 0.35), 0.55, 0.30, flat=0.22, axis=R @ vec(0, 1, 0), color=red)
        m.limb(R @ vec(2.2, 0, 0.6), R @ vec(2.2, 0, -0.1), 0.16, color=red)
    m.blob((0.86, 0.86, 5.3), (0.42, 0.42, 0.42), color=blue, spec=0.9)
    m.ring((0.80, 0.80, 5.3), 0.45, 0.10, rz(45) @ ry(80), _c(GOLD))
    s.model(m, 133.6, 80.0, H + 0.1)

    # roof clutter behind the sign
    for x, y in ((115, 76), (119, 76), (123, 76)):
        s.box((x, y, H), (x + 2.2, y + 2.2, H + 1.5), (170, 166, 160), (110, 112, 122), (150, 150, 148), back=False)
        fan = Model()
        fan.rod((0, 0, 0), (0, 0, 0.12), 0.8, _c((70, 66, 84)))
        fan.rod((0, 0, 0.12), (0, 0, 0.18), 0.25, _c((190, 180, 166)))
        s.model(fan, x + 1.1, y + 1.1, H + 1.5)
    for i in range(3):
        s.model(tank(0.85, 1.6, ((56, 52, 66), (60, 110, 150), (56, 52, 66))[i]), 128.6 + i * 0.1, 75.0 + i * 2.1, H)
    r = Panel(14, 5.2, None, 40, 4)
    r.words("WHISTLE HERE", 0, 0.3, 14, 4.6, (214, 96, 76), IMP)
    s.quad((112.5, 85.6, H + 0.03), (14, 0, 0), (0, -5.2, 0), r.tex(24, grain=0.1), n=(0, 0, 1))


def cutout(s):
    """Nine and a half metres of Velu on bamboo."""
    b = s.b
    bam = (196, 160, 98)
    for i in range(5):
        x = b.x0 + 0.5 + i * 1.2
        s.box((x, b.y0 + 0.1, 0), (x + 0.11, b.y0 + 0.21, 8.4 - abs(i - 2) * 1.3), bam, dim(bam, 0.9), bam, back=False)
    for z in (1.6, 3.2, 4.8, 6.4):
        k = 0.4 + z * 0.07
        s.box((b.x0 + k, b.y0 + 0.02, z), (b.x1 - k, b.y0 + 0.13, z + 0.11), bam, dim(bam, 0.9), bam, back=False)
    s.box((b.x0 + 0.1, b.y0, 0), (b.x1 - 0.1, b.y1, 1.1), (150, 30, 40), (120, 24, 40), (170, 34, 44))
    q = Panel(5.8, 1.1, (170, 34, 44), 72)
    q.words("VOLTAGE STAR", 0.2, 0.15, 5.4, 0.8, GOLD, IMP, rim=INK)
    s.sheet("y", 0.1, 5.9, 0, 1.1, q.tex(48, grain=0.04), 0.02, True)
    fig = art.cutout_panel(6.0, 8.45)
    s.sheet("y", 0, 6.0, 1.05, 9.5, fig.tex(48, k=0.55, grain=0.03), -0.12, True)
    s.sheet("y", 0.09, 6.09, 1.05, 9.5, _Flat(fig, (150, 104, 70)), -0.30)
    g = Panel(2.6, 3.0, None, 56, 3)                                  # a garland a crane had to lift
    for i in range(46):
        t = i / 45
        g.disc(1.3 + 0.95 * math.cos(math.pi * (1 + t)) * (1.0), 2.8 + 2.4 * math.sin(math.pi * (1 + t)), 0.15, (((250, 166, 36), (246, 214, 90), (226, 70, 60))[(i // 4) % 3]))
    s.sheet("y", 1.95, 4.55, 4.0, 7.0, g.tex(48, grain=0), -0.02)


class _Flat:
    """The shape of a panel in a single colour: the back of a cutout."""

    def __init__(self, panel, c):
        self.t, self.c = panel.tex(24, grain=0), _c(c)

    def __call__(self, u, v):
        out = self.t(u, v)
        out[:, :3] = self.c
        return out


# -- Kaapi Kamala ------------------------------------------------------------------------
def stall(s):
    """Two occluders. Kamala's sprite stands between them at (73, 88.3), so nothing in front may reach her:
    a thing at depth y and height z hides what is above z - 0.816 * (y - 88.3) behind it."""
    from bake.city_buildings import bananas
    b = s.b
    teal, teal2 = (44, 132, 130), (30, 96, 104)
    # back: wall, shelves, side wall
    p = Panel(6, 2.8, (226, 190, 130), 72, 3)
    p.weather((226, 190, 130), age=0.5)
    for z in (0.75, 1.35, 1.95):
        p.rect(0.2, z, 5.6, 0.08, (120, 78, 56))
        a = 0.3
        while a < 5.5:
            h, w, c = 0.26 + 0.2 * p.rng.random(), 0.18 + 0.14 * p.rng.random(), ((214, 120, 50), (196, 180, 150), (150, 70, 50), (240, 200, 90), (110, 140, 90))[p.rng.integers(5)]
            p.rect(a, z + 0.08, w, h, c, r=0.04)
            p.rect(a, z + 0.08 + h - 0.06, w, 0.08, (206, 60, 50))
            a += w + 0.07
    s.box((b.x0, b.y0, 0), (b.x1, b.y0 + 0.18, 2.75), WOOD, teal2, p.tex())
    s.box((b.x0 + 0.2, b.y0 + 0.18, 0), (b.x1 - 0.2, b.y0 + 0.62, 0.72), (150, 104, 74), (110, 74, 60), (128, 86, 64), back=False)
    for i, c in enumerate(((206, 204, 196), (190, 130, 60), (206, 204, 196), (90, 80, 96))):
        m = Model()
        m.tube((0, 0, 0), (0, 0, 0.32), 0.17, 0.15, color=_c(c), spec=0.4)
        s.model(m, b.x0 + 0.7 + i * 0.5 + (i > 1) * 2.2, b.y0 + 0.42, 0.72)

    # front: everything else, with its own tag
    s.tag = STALL_FRONT
    y0, y1 = 88.86, 90.14
    q = Panel(5.9, 1.04, teal, 80, 4)
    q.weather(teal, age=0.4)
    q.rect(0.06, 0.06, 5.78, 0.92, (190, 34, 38), GOLD, 0.05)
    q.words("KAAPI KAMALA", 0.25, 0.20, 3.5, 0.66, (255, 222, 100), COOP, block=(90, 12, 24))
    q.words("காப்பி", 3.95, 0.17, 1.75, 0.70, CREAM, **TA)
    e = Panel(y1 - y0, 1.04, teal, 64, 5)
    e.weather(teal, age=0.4)
    e.rect(0.12, 0.15, 1.04, 0.72, dim(teal, 1.15), CREAM, 0.03)
    s.box((b.x0 + 0.05, y0, 0), (b.x1 - 0.05, y1, 1.04), None, e.tex(), q.tex(48, grain=0.04))
    s.box((b.x0 - 0.05, y0 - 0.06, 1.04), (b.x1 + 0.05, y1 + 0.06, 1.12), (206, 160, 112), (150, 100, 70), (176, 122, 84), back=False)
    for x in (b.x0 + 0.05, b.x1 - 0.17):
        s.box((x, 88.62, 0), (x + 0.12, 88.74, 3.0), WOOD, dim(WOOD, 0.9), (150, 100, 66), back=False)
    s.box((b.x1 - 0.12, b.y0 + 0.2, 0), (b.x1, y0, 1.0), CREAM, teal, teal, back=False)          # low side wall
    # tin roof, rising to the road, and the name standing on it
    t = Panel(6.8, 2.75, (176, 172, 162), 56, 6)
    for i in range(int(6.8 / 0.2)):
        t.rect(i * 0.2, 0, 0.09, 2.75, (142, 140, 142))
    for _ in range(9):
        a = t.rng.random() * 6.4
        t.rect(a, t.rng.random() * 1.6, 0.3 + 0.6 * t.rng.random(), 0.5 + 0.8 * t.rng.random(), (190, 104, 66, 150))
    ro, rb, zo, zb = 88.80, 86.10, 3.05, 2.80
    s.quad((69.6, ro, zo), (6.8, 0, 0), (0, rb - ro, zb - zo), t.tex(), n=(0, 0.09, 1))
    s.quad((69.6, ro, zo - 0.10), (6.8, 0, 0), (0, 0, 0.10), (120, 90, 80), n=(0, 1, 0))
    s.quad((76.4, ro, zb - 0.1), (0, rb - ro, 0), (0, 0, 0.12), (110, 84, 80), n=(1, 0, 0))
    for x, y, w in ((70.3, 87.4, 0.5), (75.2, 86.9, 0.42), (72.6, 87.0, 0.36)):                  # stones, so the roof stays
        m = Model()
        m.blob((0, 0, 0.1), (w * 0.6, w * 0.5, 0.18), color=_c((150, 132, 128)))
        s.model(m, x, y, 2.9)
    sg = Panel(6.0, 0.86, (190, 34, 38), 80, 7)
    sg.rect(0.05, 0.05, 5.9, 0.76, (190, 34, 38), GOLD, 0.05)
    sg.words("KAAPI KAMALA", 0.2, 0.13, 5.6, 0.60, (255, 222, 100), COOP, block=(90, 12, 24))
    s.box((b.x0, ro - 0.12, zo + 0.04), (b.x1, ro - 0.02, zo + 0.96), WOOD, WOOD, (190, 34, 38))
    s.quad((b.x0, ro, zo + 0.07), (6, 0, 0), (0, 0, 0.86), sg.tex(48, grain=0.03), sign=True, n=(0, 1, 0))

    # on the counter: her side of it, right of x=73.8, stays clear
    brass, steel = _c((226, 160, 66)), _c((206, 208, 204))
    m = Model()
    m.tube((0, 0, 0.12), (0, 0, 0.95), 0.31, 0.29, color=brass, spec=0.9, round=0.05)
    m.blob((0, 0, 0.95), (0.29, 0.29, 0.17), color=brass, spec=0.9)
    m.limb((0, 0, 1.05), (0, 0, 1.38), 0.075, 0.09, color=_c((110, 80, 80)))
    m.limb((0.20, 0.26, 0.38), (0.30, 0.42, 0.30), 0.045, color=steel)
    m.ring((0, 0, 0.5), 0.31, 0.035, color=_c((180, 100, 50)))
    s.model(m, 70.75, 89.45, 1.12)
    for i in range(6):
        m = Model()
        m.tube((0, 0, 0), (0, 0, 0.17), 0.060, 0.080, color=steel, spec=0.5)
        s.model(m, 71.5 + 0.24 * (i % 3), 89.5 + 0.26 * (i // 3), 1.12)
    for i, c in enumerate(((236, 180, 90), (206, 110, 60), (226, 200, 150))):
        m = Model()
        m.tube((0, 0, 0), (0, 0, 0.36), 0.16, 0.16, color=_c(c), spec=0.4)
        m.tube((0, 0, 0.36), (0, 0, 0.44), 0.13, 0.13, color=_c(RED))
        s.model(m, 72.55 + i * 0.38, 89.75, 1.12)
    s.model(bananas(), 70.55, 88.75, 2.15)
    s.model(bananas(), 71.05, 88.75, 2.25)
    m = Model()
    m.limb((0, 0, 0.12), (0, 0, 0.55), 0.015, color=_c(DARK))
    m.blob((0, 0, 0), 0.12, color=(1.0, 0.90, 0.55), emit=1.0)
    s.model(m, 71.8, 88.75, 2.45)
    # the bench, tight against the counter
    s.box((70.3, 90.24, 0.42), (72.7, 90.56, 0.50), (186, 128, 84), (130, 84, 62), (156, 104, 70), back=False)
    for x in (70.45, 72.45):
        s.box((x, 90.3, 0), (x + 0.1, 90.5, 0.42), WOOD, WOOD, WOOD, back=False)
    s.model(pot_plant(2, 0.9), 75.6, 90.32, 0)
    return [{"tag": s.tag, "box": [b.x0, 89.3, b.x1, 90.2], "h": b.h}, {"tag": "own", "box": [b.x0, b.y0, b.x1, 87.4], "h": b.h}]


# -- Kesavan's godown ----------------------------------------------------------------------
def corrugated(w, l, color, seed=0, rust=1.0, step=0.42, draw=None):
    p = Panel(w, l, color, 40, seed)
    r = p.rng
    for j in range(int(l / 2.6) + 1):                               # sheets, each its own age
        for i in range(int(w / 2.0) + 1):
            c = mix(color, ((186, 110, 70), (150, 160, 158), (120, 104, 104), color)[r.integers(4)], 0.10 + 0.25 * r.random())
            p.rect(i * 2.0, j * 2.6, 2.02, 2.62, c)
    if draw:
        draw(p)
    for _ in range(int(w * l * 0.10 * rust)):
        a, z, k = r.random() * w, r.random() * l, 0.2 + 0.5 * r.random()
        p.rect(a, z - k * 2.4, k, k * 2.4, (176, 92, 56, 90))
        p.rect(a + k * 0.2, z - k * 1.6, k * 0.5, k * 1.6, (140, 66, 48, 90))
    for i in range(int(w / step) + 1):
        p.rect(i * step, 0, step * 0.42, l, (40, 30, 56, 46))
        p.rect(i * step + step * 0.5, 0, step * 0.2, l, (255, 240, 210, 40))
    for j in range(1, int(l / 2.6) + 1):
        p.rect(0, j * 2.6, w, 0.07, (60, 44, 60, 120))
    return p


def godown(s):
    b, ze, zr = s.b, 6.7, 10.2
    base = (150, 132, 112)
    W, D = s.wide["y"], s.wide["x"]
    face = art.kesavan()

    def yard(p):
        p.rect(0, 0, W, 1.0, (120, 74, 62))
        for i in range(5):
            a = 1.2 + i * 4.6
            p.rect(a - 0.1, 3.9, 3.2, 1.7, (92, 66, 62))
            p.rect(a, 4.0, 3.0, 1.5, (52, 38, 62))
            for k in range(40):                                      # coconuts pressed against the bars
                p.disc(a + 0.15 + p.rng.random() * 2.7, 4.1 + p.rng.random() * (0.5 + 0.7 * p.rng.random()), 0.15, dim(((150, 104, 66), (122, 136, 64), (176, 128, 84))[k % 3], 0.8 + 0.4 * p.rng.random()))
            for k in range(6):
                p.rect(a + 0.25 + k * 0.5, 4.0, 0.07, 1.5, (120, 96, 90))
    s.box((b.x0, b.y0, 0), (b.x1, b.y1, ze), None, None, corrugated(W, ze, base, 3, draw=yard).tex())

    def gate(p):
        mid = D / 2                                                  # y = 134
        p.rect(0, 0, D, 1.0, (120, 74, 62))
        p.rect(mid - 3.0, 0, 6.0, 4.7, (90, 60, 58))
        p.rect(mid - 2.8, 0, 5.6, 4.5, (48, 32, 58))
        p.oval(mid, 3.2, 2.0, 1.0, (196, 112, 60))
        p.oval(mid, 3.4, 1.0, 0.5, (250, 190, 100))
        for k in range(150):                                          # a hill of coconuts inside
            t = p.rng.random()
            a = mid + (p.rng.random() * 2 - 1) * 2.6
            z = p.rng.random() * (0.5 + 2.2 * (1 - abs(a - mid) / 2.8))
            p.disc(a, 0.15 + z, 0.19, dim(((150, 100, 64), (120, 134, 62), (182, 128, 80))[k % 3], 0.65 + 0.5 * t))
        for i in (-1, 1):
            a = mid - 5.75 if i < 0 else mid + 2.95                    # the leaves of the gate, slid open
            p.rect(a, 0, 2.8, 4.6, (58, 100, 92))
            for k in range(6):
                p.rect(a + 0.1 + k * 0.45, 0.1, 0.10, 4.4, (40, 74, 74))
            p.line((a, 0.2), (a + 2.8, 4.4), (120, 150, 130), 0.14)
            p.words("NO" if i < 0 else "ENTRY", a + 0.3, 1.7, 2.2, 0.95, CREAM, STEN)
        for a in (2.0, D - 5.0):
            p.rect(a - 0.1, 3.9, 3.2, 1.7, (92, 66, 62))
            p.rect(a, 4.0, 3.0, 1.5, (52, 38, 62))
            for k in range(6):
                p.rect(a + 0.25 + k * 0.5, 4.0, 0.07, 1.5, (120, 96, 90))
    s.sheet("x", 0, D, 0, ze, corrugated(D, ze, base, 4, draw=gate).tex(36), 0.0, False, 0.14)

    def lettered(w, l, seed):
        def draw(p):
            if seed != s.tag:
                return
            p.words("KESAVAN", 1.2, 5.6, w - 2.4, 5.2, (244, 226, 184), IMP, squeeze=0.9)
            p.words("COCONUT GODOWN", 1.2, 1.7, w - 2.4, 3.3, (244, 226, 184), IMP, squeeze=0.8)
        return corrugated(w, l, (176, 112, 82), seed, 1.0, draw=draw).tex(28)
    gable(s, ze, zr, lettered, base, 0.5, ridge=(120, 92, 88))
    for x in (129, 136, 143):                                         # ridge vents
        s.box((x, 133.2, zr - 0.1), (x + 2.6, 134.8, zr + 0.7), (190, 140, 104), (120, 84, 80), (160, 104, 80), back=False)

    # the sign over the gate: his face, his name, his bulbs
    sign(s, "x", 3.4, D - 3.4, 4.95, 7.0, (28, 84, 58), (("KESAVAN COCONUT GODOWN", 0.38, 0.54, dict(color=(255, 222, 96), font=ROCK, block=(8, 40, 34))),), line=(255, 230, 150), glow=0.42)
    t = Panel(17, 0.62, None, 72)
    t.words("തേങ്ങ", 0.4, 0.02, 3.6, 0.58, CREAM, lang="malayalam")
    t.words("COCONUT IS A LIFESTYLE", 4.4, 0.06, 8.2, 0.50, CREAM, IMP)
    t.words("தேங்காய்", 13.0, 0.02, 3.6, 0.58, CREAM, **TA)
    s.sheet("x", 4.5, 21.5, 5.06, 5.68, t.tex(48, grain=0), 0.20, True, 0.42)
    r = Panel(5.0, 5.0, None, 72)
    r.disc(2.5, 2.5, 2.45, GOLD)
    r.disc(2.5, 2.5, 2.25, (196, 60, 44))
    r.disc(2.5, 2.5, 2.05, (238, 176, 84))
    f = Panel(4.1, 4.1, None, 72)
    f.disc(2.05, 2.05, 2.02, (255, 255, 255))
    import pygame
    img = pygame.transform.smoothscale(face, f.s.get_size())
    f.s.blit(img, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    r.s.blit(f.s, r.at(0.45, 4.55))
    for i in range(20):
        a = i / 20 * 6.283
        r.disc(2.5 + 2.36 * math.cos(a), 2.5 + 2.36 * math.sin(a), 0.10, (255, 246, 200))
    s.sheet("x", D / 2 - 2.5, D / 2 + 2.5, 6.9, 11.9, r.tex(48, grain=0.03), 0.30, True, 0.40)

    # coconuts, everywhere, tight against the walls
    for i, (side, a, k) in enumerate((("x", 1.4, 1.0), ("x", 5.6, 0.7), ("x", 20.4, 0.7), ("x", 24.2, 1.0), ("y", 3.0, 1.0), ("y", 9.5, 0.8), ("y", 16.0, 1.0), ("y", 21.8, 1.0))):
        for j in range(3):
            P = s.at(side, a + (j - 1) * 0.75, 0.10, 0)
            s.model(coconuts(8 if j == 1 else 5, 0.42, i * 3 + j), P[0], P[1], 0)


# -- the beach ------------------------------------------------------------------------------
def lighthouse(s):
    b = s.b
    cx, cy = (b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2
    m, red, cream = Model(), np.array(_c((206, 60, 48)), np.float32), np.array(_c((248, 236, 212)), np.float32)
    # local z of a tube is not turned, so bands come straight from height
    bands = lambda P: np.where((np.floor((P[:, 2] + 0.4) / 2.35).astype(int) % 2 == 0)[:, None], cream, red)
    m.rod((0, 0, 0), (0, 0, 0.8), 2.45, _c((186, 158, 138)), round=0.1)
    m.tube((0, 0, 0.6), (0, 0, 12.6), 2.05, 1.35, color=bands, round=0.05)
    m.rod((0, 0, 12.6), (0, 0, 12.95), 1.95, _c((120, 100, 108)))
    for i in range(14):
        a = i / 14 * 6.283
        m.limb((1.85 * math.cos(a), 1.85 * math.sin(a), 12.9), (1.85 * math.cos(a), 1.85 * math.sin(a), 13.8), 0.045, color=_c((60, 52, 74)))
    m.ring((0, 0, 13.8), 1.85, 0.06, color=_c((60, 52, 74)))
    m.rod((0, 0, 12.9), (0, 0, 14.9), 0.95, (1.0, 0.82, 0.42), emit=0.75)
    for i in range(8):
        a = i / 8 * 6.283
        m.limb((0.97 * math.cos(a), 0.97 * math.sin(a), 12.9), (0.97 * math.cos(a), 0.97 * math.sin(a), 14.9), 0.05, color=_c((60, 52, 74)))
    m.cone((0, 0, 14.95), (0, 0, 16.4), 1.25, 0.10, color=_c((186, 50, 44)))
    m.limb((0, 0, 16.3), (0, 0, 17.2), 0.05, color=_c((60, 52, 74)))
    for z in (4.2, 8.6):
        m.box((1.25, 1.25, z), (0.35, 0.35, 0.55), rz(45), _c((52, 44, 70)), round=0.05)
    m.box((1.42, 1.42, 1.5), (0.30, 0.55, 1.05), rz(45), _c((40, 120, 124)), round=0.05)
    s.model(m, cx, cy, 0)
    for k in range(5):
        a = k * 1.2 + 0.3
        q = Model()
        q.blob((0, 0, 0.12), (0.5, 0.42, 0.32), rz(k * 40), _c(((150, 132, 130), (176, 152, 138))[k % 2]))
        s.model(q, cx + 2.35 * math.cos(a), cy + 2.35 * math.sin(a), 0)


def beach_hut(s):
    b, name = s.b, s.b.name
    W, D = s.wide["y"], s.wide["x"]
    fish = name == "FISH FRY"
    wall = (60, 140, 150) if fish else (226, 150, 90)
    p, q = Panel(W, 2.2, wall, 56, 1), Panel(D, 2.2, wall, 56, 2)
    for pan in (p, q):
        for i in range(int(pan.w / 0.3) + 1):
            pan.rect(i * 0.3, 0, 0.27, 2.2, dim(wall, 0.86 + 0.26 * pan.rng.random()))
        pan.weather(wall, dust=(214, 186, 146), age=0.6)
    q.opening(0.5, D - 1.0, 1.35, ((226, 150, 60), (190, 80, 50), (220, 210, 190)) if fish else ((120, 146, 64), (150, 104, 66), (90, 130, 70)), 0.75)
    p.window(W / 2 - 0.7, 0.9, 1.4, 0.95, CREAM, RED, 2)
    s.box((b.x0, b.y0, 0), (b.x1, b.y1, 2.2), None, q.tex(), p.tex())
    s.bump("x", 0.4, D - 0.4, 0.68, 0.78, 0.36, (186, 128, 84))
    gable(s, 2.15, 3.55, thatch, wall, 0.5, ridge=(150, 112, 74))
    if fish:
        sign(s, "x", 0.6, D - 0.6, 2.35, 3.35, (236, 196, 70), (("FISH FRY", 0.12, 0.76, dict(color=(24, 84, 120), font=SHOW, a=0.02, w=0.60)), ("മീൻ", 0.12, 0.76, dict(color=RED, lang="malayalam", a=0.64, w=0.34))), out=0.45)
        sign(s, "y", 0.3, W - 0.3, 2.05, 2.75, (236, 196, 70), (("FISH FRY", 0.14, 0.72, dict(color=(24, 84, 120), font=SHOW)),), out=0.55)
        m = Model()
        c = _c((90, 176, 190))
        m.blob((0, 0, 0), (1.25, 0.22, 0.48), color=c)
        m.cone((-1.1, 0, 0), (-1.75, 0, 0), 0.10, 0.45, flat=0.2, axis=(0, 1, 0), color=_c((236, 120, 70)))
        m.blob((0.75, 0.2, 0.12), 0.13, color=_c(CREAM))
        m.blob((0.78, 0.30, 0.12), 0.07, color=_c(INK))
        m.limb((-0.2, 0, -0.4), (-0.2, 0, -1.4), 0.05, color=_c(WOOD))
        s.model(m, (b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2, 4.7, -45)
    else:
        sign(s, "x", 0.4, D - 0.4, 2.35, 3.35, (60, 116, 66), (("TENDER COCONUT", 0.12, 0.76, dict(color=(250, 236, 170), font=IMP)),), out=0.45)
        t = Panel(3.6, 1.1, None, 72)
        t.rect(0.05, 0.1, 3.5, 0.9, (200, 30, 34), CREAM, 0.07)
        t.words("BANNED!", 0.2, 0.2, 3.2, 0.7, CREAM, STEN)
        t.s = pygame_turn(t.s, 7)
        s.sheet("x", 1.2, 4.8, 1.75, 2.85, t.tex(48, grain=0), 0.66, True, 0.34)
        sign(s, "y", 0.2, W - 0.2, 2.05, 2.75, (60, 116, 66), (("இளநீர்", 0.08, 0.84, dict(color=(250, 236, 170), **TA)),), out=0.55)
        for i in range(2):
            P = s.at("y", 0.9 + i * 2.6, 0.10, 0)
            s.model(coconuts(8, 0.40, 40 + i, False), P[0], P[1], 0)


def pygame_turn(surf, deg):
    """Rotate about the middle, keeping the size."""
    import pygame
    r = pygame.transform.rotozoom(surf, deg, 0.92)
    out = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    out.blit(r, r.get_rect(center=out.get_rect().center))
    return out


def paddy_hut(s):
    b = s.b
    W, D = s.wide["y"], s.wide["x"]
    wall = (206, 168, 128)
    p, q = Panel(W, 2.4, wall, 56, 1), Panel(D, 2.4, wall, 56, 2)
    for pan in (p, q):
        pan.weather(wall, age=1.6)
        pan.rect(0, 0, pan.w, 0.55, (176, 96, 70))
    p.door(W / 2 - 0.55, 1.1, 1.9, (92, 70, 60), WOOD)
    p.window(1.0, 0.95, 0.9, 0.8, WOOD, (80, 110, 90))
    p.window(W - 1.9, 0.95, 0.9, 0.8, WOOD, (80, 110, 90))
    q.window(D / 2 - 0.5, 0.95, 1.0, 0.8, WOOD, (80, 110, 90))
    s.box((b.x0, b.y0, 0), (b.x1, b.y1, 2.4), None, q.tex(), p.tex())
    gable(s, 2.15, 4.3, thatch, wall, 0.7, ridge=(150, 112, 74))
    m = Model()                                                       # a haystack leaning on the shady wall
    for i in range(5):
        m.blob((0, 0, 0.5 + i * 0.42), (0.95 - i * 0.17, 1.15 - i * 0.2, 0.5), color=_c(dim((226, 192, 110), 0.88 + 0.05 * i)), k=0.12)
    s.model(m, b.x1 - 0.4, b.y0 + 1.7, 0)


BOATS = (((36, 116, 160), (240, 200, 70), RED, "S.S. SAMBAR"), ((210, 70, 52), CREAM, (40, 120, 130), "TITAN IDLI"), ((240, 180, 60), (40, 110, 120), MAROON, "NO. 1 WAVE"))


def boat(s):
    """A wooden fishing boat drawn up on the sand, bow towards the viewer's left."""
    b = s.b
    i = [q for q in L.BUILDINGS if q.kind == "boat"].index(b)
    hull, stripe, inner, name = BOATS[i]
    cx, cy, half, hw = (b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2, (b.y1 - b.y0) / 2, (b.x1 - b.x0) / 2
    m, H, S, I = Model(), np.array(_c(hull), np.float32), np.array(_c(stripe), np.float32), np.array(_c((150, 104, 76)), np.float32)

    def paint(P):
        z = P[:, 2] + 0.75
        out = np.tile(H, (len(P), 1))
        out[(z > 0.72) & (z < 0.94)] = S
        out[z > 1.12] = np.array(_c(CREAM), np.float32)
        out[z < 0.2] = np.array(_c((120, 84, 84)), np.float32)
        return out
    m.blob((0, 0, 0.75), (hw, half * 1.02, 0.85), color=paint)
    m.limb((0, half * 0.62, 0.85), (0, half * 1.0, 1.62), 0.42, 0.10, color=H, k=0.35)
    m.limb((0, -half * 0.7, 0.8), (0, -half * 0.96, 1.25), 0.45, 0.16, color=H, k=0.35)
    m._add("blob", vec(0, 0, 1.42), vec(0, 0, 1.42), (hw * 0.80, half * 0.86, 0.78), None, I, 0.0, bound=half, cut=True)
    m._add("box", vec(0, 0, 2.05), vec(0, 0, 2.05), (hw * 1.2, half * 0.78, 0.62, 0.02), None, I, 0.0, bound=half * 1.3, cut=True)
    for y in (-0.45, 0.05, 0.5):
        m.box((0, y * half, 1.18), (hw * 0.86, 0.16, 0.05), color=_c(inner))
    m.box((0, 0, 0.62), (hw * 0.62, half * 0.62, 0.05), color=_c((150, 104, 76)))
    m.blob((0.2, -half * 0.18, 0.85), (0.55, 0.9, 0.34), color=_c((70, 150, 150)), k=0.05)
    m.limb((0.5, -half * 0.5, 1.3), (0.2, half * 0.72, 1.42), 0.05, color=_c((206, 170, 110)))
    m.limb((-0.5, -half * 0.5, 1.3), (-0.3, half * 0.70, 1.42), 0.05, color=_c((206, 170, 110)))
    for y in (-1, 1):
        m.blob((hw * 0.42, half * 0.80, 1.02), (0.10, 0.15, 0.13), rz(35), _c(CREAM))
    m.blob((hw * 0.47, half * 0.82, 1.02), (0.08, 0.08, 0.08), color=_c(INK))
    s.model(m, cx, cy, 0)
    p = Panel(3.2, 0.42, None, 90)
    p.words(name, 0, 0, 3.2, 0.42, CREAM if i != 1 else INK, IMP)
    s.quad((b.x1 + 0.02, cy + 1.6, 0.82), (0, -3.2, 0), (0, 0, 0.42), p.tex(56, grain=0), sign=True, glow=0.25, n=(1, 0, 0))


# -- the function ground ------------------------------------------------------------------------
def stage(s):
    b, H = s.b, s.h
    W, D = s.wide["y"], s.wide["x"]
    p, q = Panel(W, H, (150, 34, 50), 56, 1), Panel(D, H, (150, 34, 50), 56, 2)
    for pan in (p, q):                                                 # pleated skirt
        for i in range(int(pan.w / 0.4) + 1):
            pan.rect(i * 0.4, 0, 0.2, H, (186, 48, 58))
        pan.rect(0, H - 0.22, pan.w, 0.22, GOLD)
    s.box((b.x0, b.y0, 0), (b.x1, b.y1, H), None, q.tex(), p.tex())
    f = Panel(W, D, (196, 146, 104), 32, 3)
    for i in range(int(D / 0.5)):
        f.rect(0, i * 0.5, W, 0.05, (150, 104, 80))
    f.rect(4.0, 0, 4.0, D, (190, 40, 46))
    f.rect(4.0, 0, 0.2, D, GOLD)
    f.rect(7.8, 0, 0.2, D, GOLD)
    s.quad((b.x0, b.y1, H), (W, 0, 0), (0, -D, 0), f.tex(28), n=(0, 0, 1))
    back = Panel(W - 0.4, 4.6, (30, 104, 116), 64, 4)
    art.burst(back, 0, 0, (236, 140, 60), (140, 32, 70), seed=5)
    back.image(art.hero("face"), 0.1, -0.1, 4.6, 4.6)
    back.words("100 DAYS", 4.6, 2.2, 6.7, 1.9, (255, 226, 110), IMP, rim=INK, block=(130, 20, 30))
    back.words("CELEBRATION", 4.6, 1.05, 6.7, 1.0, CREAM, IMP, rim=INK)
    back.words("OF THE FIRST HALF", 4.6, 0.25, 6.7, 0.62, (255, 226, 110), IMP, rim=INK)
    s.box((b.x0 + 0.2, b.y0 + 0.15, H), (b.x1 - 0.2, b.y0 + 0.3, H + 4.7), WOOD, (120, 80, 64), WOOD)
    s.quad((b.x0 + 0.2, b.y0 + 0.33, H + 0.05), (W - 0.4, 0, 0), (0, 0, 4.6), back.tex(40, grain=0.05), sign=True, n=(0, 1, 0))
    for x in (b.x0 + 0.25, b.x1 - 1.45):                               # speakers
        for k in range(3):
            z = H + k * 1.05
            c = Panel(1.2, 1.0, (52, 46, 62), 48)
            c.disc(0.6, 0.5, 0.40, (96, 86, 104))
            c.disc(0.6, 0.5, 0.22, (36, 30, 46))
            s.box((x, b.y0 + 0.6, z), (x + 1.2, b.y0 + 1.6, z + 1.0), (90, 80, 98), (60, 52, 72), c.tex())
    m = Model()                                                        # microphone, and a very small chair for the chief guest
    m.limb((0, 0, 0), (0, 0, 1.35), 0.03, color=_c((70, 62, 80)))
    m.blob((0, 0, 1.42), 0.09, color=_c((60, 52, 72)))
    m.rod((0, 0, 0), (0, 0, 0.05), 0.22, _c((70, 62, 80)))
    s.model(m, 64, 184.6, H)
    g = Panel(W, 1.1, None, 56, 6)
    garland(g, 0, 1.05, W, 0.7, 5)
    s.sheet("y", 0, W, H - 1.0, H + 0.1, g.tex(40, grain=0), 0.06)


NAMED = {"ROCKET TALKIES": cinema, "VOLTAGE STAR": cutout, "KAAPI KAMALA": stall, "KESAVAN COCONUT GODOWN": godown,
         "FISH FRY": beach_hut, "TENDER COCONUT (BANNED)": beach_hut}
KINDS = {"lighthouse": lighthouse, "boat": boat, "stage": stage, "hut": paddy_hut}


# -- ramps, bunting ------------------------------------------------------------------------------
def ramp(st, r, tag):
    """A wedge exactly where physics has it. Returns occluders with thin boxes on its hidden edges,
    so that whoever is climbing it counts as in front of it."""
    from bake.city_kit import _paint
    from bake.sdf import unit
    LL, w, H = r.length, r.width, r.height
    slope = math.hypot(LL, H)
    name = r.name
    sand, plank = name == "MARKET SAND HEAP", name == "FISHERMAN'S PLANK"
    p = Panel(slope, w, {True: (226, 192, 140)}.get(sand, (176, 122, 84) if plank else (186, 40, 48)), 56, tag)   # a runs up the slope
    rng = p.rng
    if sand:
        for _ in range(420):
            a, z = rng.random() * slope, rng.random() * w
            p.oval(a, z, 0.10 + 0.2 * rng.random(), 0.05 + 0.07 * rng.random(), mix((246, 214, 160), (190, 148, 112), rng.random()))
    lanes = ((0.7, 1.7), (w - 2.4, 1.7)) if sand else ((0, w),)
    if sand or plank:
        for z0, zw in lanes:
            for i in range(int(slope / 0.45) + 1):
                p.rect(i * 0.45, z0, 0.41, zw, dim((186, 132, 88), 0.82 + 0.36 * rng.random()))
    else:
        for z in (0.0, w - 0.35):
            for i in range(int(slope / 0.7) + 1):
                p.rect(i * 0.7, z, 0.7, 0.35, (GOLD, CREAM)[i % 2])
    for i in range(3 if not sand else 2):                                 # chevrons: go on, then
        a, c = 1.0 + i * 2.6, (255, 214, 80) if not plank else (236, 84, 50)
        zc, k = w / 2, 0.8 if sand else 1.35
        if sand:
            c = (222, 70, 46)
        p.poly([(a, zc - k), (a + 0.9, zc - k), (a + 0.9 + k, zc), (a + 0.9, zc + k), (a, zc + k), (a + k, zc)], c)
    for i in range(int(w / 0.5) + 1):                                      # the lip
        p.rect(slope - 0.4, i * 0.5, 0.4, 0.5, ((34, 28, 46), (250, 206, 70))[i % 2])
    side = Panel(LL, H, None, 56, tag + 1)
    base = (206, 164, 118) if sand else (128, 86, 66) if plank else (150, 30, 44)
    side.poly([(0, 0), (LL, 0), (LL, H)], base)
    if sand:
        for _ in range(160):
            a = rng.random() * LL
            z = rng.random() * a / LL * H * 0.9
            side.oval(a, z, 0.2, 0.06, mix((232, 196, 146), (176, 130, 100), rng.random()))
    elif plank:
        for i in range(1, 7):
            a = i * LL / 6.5
            side.poly([(a, 0), (a + 0.9, 0), (a + 0.9, (a + 0.9) / LL * H - 0.25), (a, a / LL * H - 0.25)], (72, 50, 62))
    else:
        for i in range(int(LL / 0.8)):
            side.poly([(i * 0.8, 0), (i * 0.8 + 0.4, 0), (i * 0.8 + 0.4, (i * 0.8 + 0.4) / LL * H), (i * 0.8, i * 0.8 / LL * H)], (186, 46, 56))
        side.words("HERO ENTRY ONLY", 4.2, 0.25, 4.6, 0.85, GOLD, IMP)
    end = Panel(w, H, base, 56, tag + 2)
    for i in range(int(w / 0.5) + 1):
        end.rect(i * 0.5, 0, 0.45, H, dim(base, 0.8 + 0.3 * rng.random()))
    end.words("JUMP", 0.6, 0.5, w - 1.2, 1.5, (250, 210, 80), IMP, rim=INK)
    top, sd, en = p.tex(36), side.tex(36), end.tex(36)
    if r.heading == 0:
        x, y0, y1 = r.x, r.y - w / 2, r.y + w / 2
        st.quad((x, y1, 0), (LL, 0, H), (0, -w, 0), top, tag, n=unit((-H, 0, LL)))
        st.quad((x, y1, 0), (LL, 0, 0), (0, 0, H), sd, tag, n=(0, 1, 0))
        st.quad((x + LL, y1, 0), (0, -w, 0), (0, 0, H), en, tag, 0.15, n=(1, 0, 0))
        return [{"tag": tag, "box": [x, y0 - 0.1, x + LL, y0], "h": H}]
    x0, x1, y = r.x - w / 2, r.x + w / 2, r.y                               # climbs towards -y
    st.quad((x1, y, 0), (0, -LL, H), (-w, 0, 0), top, tag, n=unit((0, H, LL)))
    st.quad((x1, y, 0), (0, -LL, 0), (0, 0, H), sd, tag, 0.12, n=(1, 0, 0))
    st.quad((x0, y - LL, 0), (w, 0, 0), (0, 0, H), _paint((90, 60, 60)), tag, n=(0, -1, 0))
    return [{"tag": tag, "box": [x0, y - LL - 0.1, x1, y - LL], "h": H}, {"tag": tag, "box": [x0 - 0.1, y - LL, x0, y], "h": H}]


BUNTING = (((104, 171), (120, 176), 5.6), ((120, 176), (138, 172), 5.6), ((138, 172), (150, 182), 5.4), ((56, 172), (78, 189), 5.6),
           ((92.4, 150.5), (92.4, 107.6), 6.4), ((108, 150.5), (92.4, 150.5), 6.2), ((78, 134), (56, 145), 5.6))


def bunting(st, k, tag):
    """Little flags on a string from one palm to the next."""
    from bake.sdf import unit
    p0, p1, h = BUNTING[k]
    d = np.subtract(p1, p0).astype(float)
    if d[0] - d[1] < 0:                                                     # left to right on screen
        p0, d = p1, -d
    w = float(np.hypot(*d))
    p = Panel(w, 1.9, None, 48, k)
    n = max(1, round(w / 11))
    last = None
    for i in range(int(w / 0.5) + 1):
        t = i * 0.5 / w * n
        t -= int(min(t, n - 1e-6))
        z = 1.85 - 1.1 * 4 * t * (1 - t)
        if last:
            p.line(last, (i * 0.5, z), (90, 76, 84), 0.045)
            c = ((214, 60, 50), (246, 200, 70), (40, 140, 146), (244, 236, 214), (220, 90, 130))[i % 5]
            a = i * 0.5
            p.poly([(a - 0.42, last[1]), (a - 0.06, z), (a - 0.24, z - 0.55)], c)
        last = (i * 0.5, z)
    n_ = unit((-d[1], d[0], 0))
    if n_[0] + n_[1] < 0:
        n_ = -n_
    st.quad((p0[0], p0[1], h - 1.9), (d[0], d[1], 0), (0, 0, 1.9), p.tex(40, grain=0), tag, 0.15, n=n_)
    x0, x1 = sorted((p0[0], p0[0] + d[0]))
    y0, y1 = sorted((p0[1], p0[1] + d[1]))
    return [{"tag": tag, "box": [x0 - 0.1, y0 - 0.1, x1, y1], "h": h}]
