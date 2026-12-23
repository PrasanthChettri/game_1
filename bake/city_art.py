"""Painted people for posters, hoardings and the cutout. Each is rendered once and kept in assets/city/art."""
from __future__ import annotations

import math
import os

import numpy as np
import pygame

from bake import oil, sdf
from bake.city_kit import CREAM, GOLD, INK, NAVY, RED, TEAL, Panel, dim, mix
from bake.sdf import Model, View, vec
from mass.assets import path

ART = path("city", "art")
HERO = dict(twist=10, lean=-6, arm_l=8, out_l=34, elb_l=62, tw_l=-40, arm_r=128, out_r=26, elb_r=8, leg_l=12, leg_r=-12,
            open_l=12, open_r=12, knee_l=4, knee_r=4, turn=-10, nod=-6)
ARMS = dict(lean=-6, arm_l=48, out_l=6, elb_l=96, tw_l=52, arm_r=48, out_r=6, elb_r=96, tw_r=52, leg_l=6, leg_r=-6, open_l=10, open_r=10, nod=4)
KICK = dict(lean=-26, twist=14, leg_r=104, knee_r=4, open_r=8, leg_l=-6, knee_l=10, arm_l=50, out_l=54, elb_l=70, arm_r=-30, out_r=64, elb_r=40, toe_r=-10)


def _shot(name, make, view, scale, size, anchor, strokes=(12, 6, 3), light=None, warm=1.0):
    """Banner-painter's version of a model, as a surface with clear background."""
    file = os.path.join(ART, name + ".png")
    if os.path.exists(file):
        return pygame.image.load(file)
    s = sdf.render(make(), view, size, scale, anchor, light=light)
    rgb = oil.shade(s, key=(1.30, 1.04, 0.80), shadow=(0.60, 0.44, 0.80), rim=(1.0, 0.45, 0.42), rim_power=1.5, bands=4, ink=0.7)
    rgb, a = oil.paint(rgb, s.alpha, strokes=strokes, accent=0.05, relief=0.2, fuss=0.09)
    oil.save(file, rgb, a)
    return pygame.image.load(file)


def _velu(pose):
    from bake.velu import velu
    return lambda: velu(pose)[0]


def hero(kind="full"):
    """full: pointing at the sky. arms: folded arms, waist up. kick. face: close up."""
    v = lambda az, el: View(180 + az, el)
    if kind == "full":
        return _shot("hero_full", _velu(HERO), v(18, -6), 330, (560, 800), (0.47, 0.955))
    if kind == "arms":
        return _shot("hero_arms", _velu(ARMS), v(22, -5), 520, (680, 640), (0.5, 1.80), (16, 8, 4))
    if kind == "kick":
        return _shot("hero_kick", _velu(KICK), v(78, -3), 330, (760, 700), (0.40, 0.95))
    return _shot("hero_face", _velu(dict(nod=-4, turn=-4)), v(28, -4), 1300, (640, 640), (0.5, 3.92), (18, 9, 4))


def kesavan():
    """Coconut Kesavan's idea of himself."""
    def make():
        from bake.dress import head
        from bake.rig import Body, pose_joints
        j, m = pose_joints(dict(nod=2), Body(shoulder_w=0.34)), Model()
        skin = (0.60, 0.36, 0.22)
        m.blob(j.chest + vec(-0.02, 0, 0.02), (0.30, 0.46, 0.30), color=(0.93, 0.91, 0.84), k=0.05)
        m.limb(j.throat, j.head, 0.15, 0.15, skin, k=0.05)
        head(m, j, skin, hair=None, size=1.55, quiff=0, moustache=2.1, glasses=(0.05, 0.05, 0.09), neck=1.6)
        h = j.head
        m.blob(h + vec(0.02, 0, -0.08), (0.155, 0.185, 0.10), color=skin, k=0.06)
        for y, z in ((0, 0.255), (-0.085, 0.235), (0.085, 0.235)):
            m.limb(h + vec(0.02, y, z - 0.05), h + vec(0.01, y * 1.5, z + 0.05), 0.020, 0.006, (0.09, 0.07, 0.10))
        for r_, z in ((0.20, -0.17), (0.25, -0.24)):
            m.ring(h + vec(0.03, 0, z), r_, 0.022, sdf.ry(24), (1.0, 0.77, 0.25), spec=1.0)
        return m
    return _shot("kesavan", make, View(190, -3), 700, (600, 600), (0.5, 2.62), (16, 8, 4))


# -- posters ------------------------------------------------------------------------
FILMS = (("LUNGI LIGHTNING", "kick", (232, 108, 40), (120, 30, 70)), ("ONE SLAP, THREE FLIGHTS", "arms", (36, 128, 136), (30, 44, 96)),
         ("REVENGE OF THE TOWEL", "full", (226, 164, 52), (170, 44, 40)), ("AMMA'S PROMISE", "face", (190, 70, 104), (74, 34, 90)),
         ("GRAVITY? NEVER HEARD", "kick", (88, 150, 170), (40, 50, 112)), ("SON OF THUNDER'S SON", "arms", (240, 190, 70), (190, 60, 40)))


def burst(p, a, z, c0, c1, n=9, seed=0):
    """Jagged brush-painted sky: slanting bands and lightning, never a rising sun."""
    r = np.random.default_rng(seed)
    p.rect(0, 0, p.w, p.h, c1)
    for i in range(n):
        t = i / n
        y = p.h * (1 - t) + (r.random() - 0.5) * p.h * 0.15
        p.poly([(-0.1, y), (p.w + 0.1, y + p.h * 0.22), (p.w + 0.1, y - p.h * 0.02), (p.w * 0.5, y - p.h * 0.10), (-0.1, y - p.h * 0.16)], mix(c0, c1, t * 0.9))
    for k in range(2):
        x, y, pts = p.w * (0.15 + 0.68 * k), p.h, []
        for i in range(6):
            pts.append((x, y))
            x += (0.22 if i % 2 else -0.14) * p.w * 0.4
            y -= p.h * 0.13
        p.poly(pts + [(a_ + 0.05 * p.w, z_ + 0.03 * p.h) for a_, z_ in pts[::-1]], (255, 238, 170))


def poster(i, w, h, seed=0):
    """A film poster panel. Wide ones put the hero beside the title, tall ones above it."""
    title, who, c0, c1 = FILMS[i % len(FILMS)]
    p = Panel(w, h, c1, 72, seed + i)
    burst(p, w / 2, h / 2, c0, c1, seed=seed + i)
    img = hero(who)
    k = img.get_width() / img.get_height()
    if w > h * 1.25:
        ih = h * (1.12 if who in ("arms", "face") else 1.0)
        p.image(img, w * 0.02, 0 if who != "face" else -h * 0.05, ih * k, ih)
        if w > h * 2.4:
            f = hero("face")
            p.image(f, w - h * 1.0, -h * 0.02, h * 1.04, h * 1.04)
        a0, a1 = h * k * 0.94, w - (h * 0.92 if w > h * 2.4 else 0.1)
        p.words("VOLTAGE STAR VELU in", a0, h * 0.74, a1 - a0, h * 0.17, CREAM, "impact.ttf", rim=INK)
        words = title.split()
        half = (len(words) + 1) // 2
        p.words(" ".join(words[:half]), a0, h * 0.40, a1 - a0, h * 0.34, GOLD, "impact.ttf", rim=INK, block=(150, 24, 30))
        p.words(" ".join(words[half:]), a0, h * 0.08, a1 - a0, h * 0.32, (255, 240, 200), "impact.ttf", rim=INK, block=(150, 24, 30))
    else:
        iw = min(w * 1.08, h * 0.80 * k)
        p.image(img, (w - iw) / 2, h * 0.24, iw, iw / k)
        p.rect(0, 0, w, h * 0.27, c1)
        p.poly([(0, h * 0.27), (w, h * 0.33), (w, h * 0.2), (0, h * 0.2)], c1)
        words = title.split()
        half = (len(words) + 1) // 2
        p.words(" ".join(words[:half]), w * 0.05, h * 0.145, w * 0.9, h * 0.135, GOLD, rim=INK, block=(150, 24, 30))
        p.words(" ".join(words[half:]), w * 0.05, h * 0.02, w * 0.9, h * 0.125, CREAM, rim=INK, block=(150, 24, 30))
        p.words("VOLTAGE STAR", w * 0.08, h * 0.90, w * 0.84, h * 0.08, CREAM, rim=INK)
    return p


def cutout_panel(w, h):
    """The figure for the giant cutout: Velu, sky-pointing, on a clear panel."""
    p = Panel(w, h, None, 72)
    img = hero("full")
    box = img.get_bounding_rect()
    img = img.subsurface(box)
    ih = h * 0.985
    iw = min(w, ih * box.w / box.h)
    p.image(img, (w - iw) / 2, 0, iw, ih)
    return p
