"""Tools for building the painted city: drawing in metres, hand-painted lettering, and parts to hang on walls.

Colours here are 0..255 and mean "how it should look in the sun". The sun in oil.shade() is
strongly yellow, so Tex divides part of that out again; without it all earth turns orange.
"""
from __future__ import annotations

import functools
import math
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import numpy as np
import pygame

from bake import oil
from bake.sdf import Model, unit, vec
from mass.ui import sign_font

KEY = np.array((1.30, 1.08, 0.74), np.float32)      # oil.shade's sunlight
SIGN = 1000                                         # added to a tag: lettering, kept sharp by the painter
VIEWER = np.array((1.0, 1.0, 0.8165), np.float32)

CREAM, INK, RED, GOLD = (250, 240, 214), (34, 26, 46), (190, 36, 32), (250, 196, 56)
TEAL, NAVY, MAROON, LEAF = (30, 118, 122), (32, 48, 108), (112, 26, 40), (70, 122, 58)
WOOD, DARK, TIN = (120, 78, 52), (40, 32, 50), (150, 156, 152)
CLOTH = ((206, 56, 50), (238, 180, 60), (40, 130, 136), (236, 226, 204), (170, 60, 110), (70, 96, 160),
         (110, 150, 80), (232, 130, 60), (150, 190, 200))


def tone(rgb, k=0.75):
    """0..255 look -> 0..1 paint, taking k of the yellow out of the light."""
    return np.asarray(rgb, np.float32) / 255 / KEY ** k


def mix(a, b, t):
    return tuple(int(p + (q - p) * t) for p, q in zip(a, b))


def dim(c, t):
    return tuple(int(max(0, min(255, v * t))) for v in c[:3])


@functools.lru_cache(maxsize=None)
def face(name, size):
    if not pygame.font.get_init():
        pygame.font.init()
    return pygame.font.Font(f"C:/Windows/Fonts/{name}", size)


def lettering(text, size, color, font="impact.ttf", lang=None, rim=None, block=None):
    """Sign-painter's letters: optional outline and solid block shadow."""
    f = sign_font(lang, size) if lang else face(font, size)
    core = f.render(text, True, color)
    box = core.get_bounding_rect()
    e, d = max(2, size // 16) if rim else 0, max(3, size // 11) if block else 0
    out = pygame.Surface((box.w + 2 * e + d, box.h + 2 * e + d), pygame.SRCALPHA)

    def put(c, x, y):
        out.blit(f.render(text, True, c), (e + x - box.x, e + y - box.y))
    if block:
        for i in range(d, 0, -1):
            put(block, i, i)
    if rim:
        for i in range(12):
            put(rim, round(math.cos(i / 12 * 6.283) * e), round(math.sin(i / 12 * 6.283) * e))
    put(color, 0, 0)
    return out


class Tex:
    """A drawn surface as a Stage texture, sampled smoothly. Row 0 is the top."""

    def __init__(self, surface, w, h, ppm=32, k=0.75, grain=0.10, seed=0):
        size = max(2, int(w * ppm)), max(2, int(h * ppm))
        rgb, a = oil.to_arrays(pygame.transform.smoothscale(surface, size))
        if grain:
            n = oil.noise(rgb.shape[:2], ppm * 0.8, seed) * 0.6 + oil.noise(rgb.shape[:2], ppm * 0.22, seed + 1) * 0.4
            rgb = rgb * (1 + (n[..., None] - 0.5) * 2 * grain)
        rgb = np.clip(rgb / KEY ** k, 0, 1.25)
        self.cut = bool((a < 0.98).any())
        self.img = np.dstack([rgb, a]) if self.cut else rgb
        self.sx, self.sy, self.h = size[0] / w, size[1] / h, h

    def __call__(self, u, v):
        im = self.img
        x = np.clip(u * self.sx - 0.5, 0, im.shape[1] - 1.001)
        y = np.clip((self.h - v) * self.sy - 0.5, 0, im.shape[0] - 1.001)
        i, j = x.astype(int), y.astype(int)
        fx, fy = (x - i)[:, None], (y - j)[:, None]
        return (im[j, i] * (1 - fx) + im[j, i + 1] * fx) * (1 - fy) + (im[j + 1, i] * (1 - fx) + im[j + 1, i + 1] * fx) * fy


class Panel:
    """A canvas measured in metres. a runs left to right, z runs UP from the bottom edge."""

    def __init__(self, w, h, base=None, ppm=64, seed=0):
        self.w, self.h, self.p, self.rng = w, h, ppm, np.random.default_rng(seed)
        self.seed = seed
        self.s = pygame.Surface((max(2, int(w * ppm)), max(2, int(h * ppm))), pygame.SRCALPHA)
        if base is not None:
            self.s.fill((*base[:3], 255))

    def at(self, a, z):
        return a * self.p, (self.h - z) * self.p

    def rect(self, a, z, w, h, c, line=None, lw=0.05, r=0.0):
        """(a, z) is the lower left corner. A 4-part colour blends over what is there."""
        x, y = self.at(a, z + h)
        R = pygame.Rect(round(x), round(y), max(1, round(w * self.p)), max(1, round(h * self.p)))
        if len(c) == 4:
            t = pygame.Surface(R.size, pygame.SRCALPHA)
            t.fill(c)
            self.s.blit(t, R)
        else:
            pygame.draw.rect(self.s, c, R, border_radius=int(r * self.p))
        if line:
            pygame.draw.rect(self.s, line, R, max(1, int(lw * self.p)), border_radius=int(r * self.p))

    def poly(self, pts, c):
        pygame.draw.polygon(self.s, c, [self.at(*p) for p in pts])

    def line(self, p, q, c, w=0.04):
        pygame.draw.line(self.s, c, self.at(*p), self.at(*q), max(1, int(w * self.p)))

    def disc(self, a, z, r, c):
        pygame.draw.circle(self.s, c, self.at(a, z), max(1, r * self.p))

    def oval(self, a, z, rx, ry, c):
        x, y = self.at(a - rx, z + ry)
        pygame.draw.ellipse(self.s, c, (x, y, 2 * rx * self.p, 2 * ry * self.p))

    def image(self, img, a, z, w, h):
        x, y = self.at(a, z + h)
        self.s.blit(pygame.transform.smoothscale(img, (max(1, int(w * self.p)), max(1, int(h * self.p)))), (x, y))

    def words(self, text, a, z, w, h, color=GOLD, font="impact.ttf", lang=None, rim=None, block=None, align=0.5, squeeze=0.72):
        """Letters as large as fit in the box; they may be narrowed to `squeeze` of their natural width."""
        img = lettering(text, max(24, int(h * self.p * 1.3)), color, font, lang, rim, block)
        k = h * self.p / img.get_height()
        iw, ih = img.get_width() * k, h * self.p
        if iw > w * self.p:
            kx = max(squeeze, w * self.p / iw)
            iw *= kx
            if iw > w * self.p:
                ih *= w * self.p / iw
                iw = w * self.p
        x, y = self.at(a, z + h)
        img = pygame.transform.smoothscale(img, (max(1, int(iw)), max(1, int(ih))))
        self.s.blit(img, (x + (w * self.p - iw) * align, y + (h * self.p - ih) / 2))

    # -- the usual furniture of a wall --------------------------------------
    def window(self, a, z, w=1.0, h=1.2, frame=CREAM, shutter=TEAL, state=None):
        r = self.rng
        state = r.integers(5) if state is None else state
        self.rect(a - 0.09, z - 0.09, w + 0.18, h + 0.18, frame)
        self.rect(a, z, w, h, (44, 38, 62))
        if state == 0:
            self.rect(a, z, w, h, (246, 190, 92))
            self.rect(a, z, w * 0.35, h, (214, 120, 70))
        elif state == 1:
            self.rect(a, z, w * 0.47, h, shutter)
            self.rect(a + w * 0.53, z, w * 0.47, h, shutter)
        elif state == 2:
            self.rect(a, z, w * 0.47, h, shutter)
        elif state == 3:
            self.rect(a, z, w, h * 0.55, CLOTH[r.integers(len(CLOTH))])
        if state in (1, 2):
            for i in range(1, int(h / 0.14)):
                self.line((a, z + i * 0.14), (a + w * (0.47 if state == 2 else 1), z + i * 0.14), dim(shutter, 0.72), 0.03)
        for i in range(1, 4):
            self.line((a + w * i / 4, z), (a + w * i / 4, z + h), dim(frame, 0.62), 0.025)
        self.rect(a - 0.16, z - 0.20, w + 0.32, 0.11, dim(frame, 0.92))
        self.drip(a - 0.05, z - 0.2, w + 0.1)

    def door(self, a, w=1.0, h=2.1, color=TEAL, frame=CREAM, z=0.0):
        self.rect(a - 0.1, z, w + 0.2, h + 0.12, frame)
        self.rect(a, z, w, h, color)
        for i in (0, 1):
            for j in (0, 1):
                self.rect(a + w * (0.08 + 0.48 * i), z + h * (0.08 + 0.46 * j), w * 0.36, h * 0.36, dim(color, 0.78))
        self.line((a + w / 2, z), (a + w / 2, z + h), dim(color, 0.5), 0.03)

    def shutter(self, a, w, h=2.7, color=(108, 128, 130), z=0.0, words=None):
        """A rolled-down metal shop shutter."""
        self.rect(a - 0.08, z, w + 0.16, h + 0.14, dim(color, 0.55))
        self.rect(a, z, w, h, color)
        for i in range(int(h / 0.16)):
            self.rect(a, z + i * 0.16, w, 0.045, dim(color, 0.76))
            self.rect(a, z + i * 0.16 + 0.05, w, 0.035, dim(color, 1.14))
        if words:
            self.words(words, a + w * 0.08, z + h * 0.35, w * 0.84, min(0.7, h * 0.3), CREAM)

    def opening(self, a, w, h=2.6, goods=None, z=0.0, seed=0):
        """An open shopfront: deep warm-to-violet dark, a lamp, shelves of goods."""
        r = np.random.default_rng(seed + self.seed)
        self.rect(a - 0.08, z, w + 0.16, h + 0.1, (92, 70, 66))
        self.rect(a, z, w, h, (46, 34, 58))
        self.rect(a, z + h * 0.45, w, h * 0.55, (84, 50, 58, 150))
        for i in range(3):
            self.oval(a + w * 0.5, z + h * 0.80, w * (0.42 - 0.1 * i), h * (0.24 - 0.06 * i), dim((250, 176, 84), 0.42 + 0.22 * i))
        pal = goods or CLOTH
        for shelf in range(3):
            sz = z + 0.55 + shelf * 0.62
            if sz > z + h - 0.7:
                break
            self.rect(a + 0.1, sz - 0.05, w - 0.2, 0.06, (120, 84, 62))
            x = a + 0.15
            while x < a + w - 0.4:
                bw, bh = 0.16 + r.random() * 0.26, 0.2 + r.random() * 0.26
                self.rect(x, sz, bw, bh, dim(pal[r.integers(len(pal))], 0.72 + 0.3 * r.random()))
                x += bw + 0.04
        self.rect(a + 0.05, z, w - 0.1, 0.42, dim(pal[int(r.integers(len(pal)))], 0.62))

    def drip(self, a, z, w, n=None):
        """Rain stains running down from an edge."""
        for _ in range(n or max(1, int(w * 2.2))):
            x, l = a + self.rng.random() * w, 0.25 + self.rng.random() * 0.9
            t = pygame.Surface((max(2, int(0.10 * self.p * (0.5 + self.rng.random()))), max(2, int(l * self.p))), pygame.SRCALPHA)
            for yy in range(t.get_height()):
                pygame.draw.line(t, (58, 48, 66, int(58 * (1 - yy / t.get_height()))), (0, yy), (t.get_width(), yy))
            self.s.blit(t, self.at(x, z))

    def weather(self, base, dust=(150, 112, 88), age=1.0):
        """Splashed earth at the foot, damp under the roof line, bald plaster and brick."""
        r = self.rng
        for _ in range(int(self.w * self.h * 0.035 * age)):
            a, z = r.random() * self.w, r.random() * self.h
            c = mix(base, (240, 230, 210) if r.random() < 0.5 else (90, 78, 96), 0.18 + 0.12 * r.random())
            pts = [(a + math.cos(t) * (0.3 + 0.6 * r.random()), z + math.sin(t) * (0.2 + 0.5 * r.random())) for t in np.linspace(0, 6.28, 9)[:-1]]
            self.poly(pts, c)
        for _ in range(int(self.w * 0.16 * age + r.random())):
            a, z = r.random() * self.w, r.random() * min(2.4, self.h)
            pts = [(a + math.cos(t) * (0.2 + 0.4 * r.random()), z + math.sin(t) * (0.15 + 0.35 * r.random())) for t in np.linspace(0, 6.28, 9)[:-1]]
            self.poly(pts, (176, 104, 78))
            for i in range(3):
                self.line((a - 0.3, z - 0.15 + i * 0.15), (a + 0.3, z - 0.15 + i * 0.15), (206, 164, 136), 0.025)
        self.drip(0, self.h, self.w, int(self.w * 2 * age))
        g = pygame.Surface((self.s.get_width(), int(0.8 * self.p)), pygame.SRCALPHA)
        for yy in range(g.get_height()):
            pygame.draw.line(g, (*dust, int(170 * (yy / g.get_height()) ** 1.6)), (0, yy), (g.get_width(), yy))
        self.s.blit(g, (0, self.s.get_height() - g.get_height()))
        return self

    def tex(self, ppm=32, k=0.75, grain=0.10):
        return Tex(self.s, self.w, self.h, ppm, k, grain, self.seed)


class Site:
    """One building on the Stage. All that is added through it carries its tag, so it is cut out with it.

    Walls are named by the way they face: "y" (down-left, sunny) or "x" (down-right, always in shade).
    `a` runs left to right along the wall as seen on screen, `out` is metres in front of it."""

    def __init__(self, st, b, tag, h=None):
        self.st, self.b, self.tag, self.h = st, b, tag, h or b.h
        self.wide = {"y": b.x1 - b.x0, "x": b.y1 - b.y0}

    def at(self, side, a, out=0.0, z=0.0):
        b = self.b
        return vec(b.x0 + a, b.y1 + out, z) if side == "y" else vec(b.x1 + out, b.y1 - a, z)

    def quad(self, o, u, v, tex, sign=False, glow=0.0, n=None):
        u, v = vec(*u), vec(*v)
        if n is None:
            n = unit(np.cross(u, v))
            n = n if n @ VIEWER > 0 else -n
        self.st.quad(o, u, v, _paint(tex), self.tag + SIGN * bool(sign), glow, n)

    def box(self, lo, hi, top=None, x=None, y=None, back=True):
        """A block in world metres. back=True also closes the hidden sides, so no sun leaks through."""
        t, x, y = (None if c is None else _paint(c) for c in (top, x, y))
        self.st.block(lo, hi, t, x, y, self.tag)
        if back:
            (x0, y0, z0), (x1, y1, z1) = lo, hi
            self.st.quad((x0, y0, z0), (x1 - x0, 0, 0), (0, 0, z1 - z0), (0.4, 0.4, 0.4), self.tag, n=(0, -1, 0))
            self.st.quad((x0, y0, z0), (0, y1 - y0, 0), (0, 0, z1 - z0), (0.4, 0.4, 0.4), self.tag, n=(-1, 0, 0))

    def bump(self, side, a0, a1, z0, z1, depth, color, front=None, out=0.0):
        """A box standing out from a wall: ledges, sign backs, slabs."""
        p, q = self.at(side, a0, out, z0), self.at(side, a1, out + depth, z1)
        lo, hi = np.minimum(p, q), np.maximum(p, q)
        f = front if front is not None else color
        c = dim(color, 0.92) if not callable(color) else color
        self.box(lo, hi, color, f if side == "x" else c, f if side == "y" else c, back=False)

    def sheet(self, side, a0, a1, z0, z1, tex, out=0.05, sign=False, glow=0.0):
        """A flat picture hung on (or in front of) a wall."""
        o = self.at(side, a0, out, z0)
        self.quad(o, self.at(side, a1, out, z0) - o, (0, 0, z1 - z0), tex, sign, glow)

    def board(self, side, a0, a1, z0, z1, panel, depth=0.14, out=0.0, edge=WOOD, glow=None):
        """A name board with thickness. In the shade it glows a little, or nobody could read it."""
        self.bump(side, a0, a1, z0, z1, depth, edge, out=out)
        self.sheet(side, a0 + 0.04, a1 - 0.04, z0 + 0.04, z1 - 0.04, panel.tex(40, grain=0.05), out + depth + 0.02, True,
                   (0.34 if side == "x" else 0.0) if glow is None else glow)

    def awning(self, side, a0, a1, z, depth=1.1, drop=0.55, colors=(RED, CREAM), scallop=True, stripe=0.55):
        w = a1 - a0
        p = Panel(w, math.hypot(depth, drop), colors[0], 48, seed=int(a0 * 7 + z * 3))
        for i in range(int(w / stripe) + 1):
            if i % 2 and len(colors) > 1:
                p.rect(i * stripe, 0, stripe, p.h, colors[1])
        o = self.at(side, a0, depth, z - drop)
        self.quad(o, self.at(side, a1, depth, z - drop) - o, self.at(side, a0, 0, z) - o, p.tex())
        if scallop:
            q = Panel(w, 0.32, None, 48)
            for i in range(int(w / stripe) + 1):
                c = dim(colors[i % len(colors)], 0.93)
                q.rect(i * stripe, 0.14, stripe, 0.18, c)
                q.oval((i + 0.5) * stripe, 0.15, stripe / 2, 0.14, c)
            self.sheet(side, a0, a1, z - drop - 0.32, z - drop, q.tex(grain=0.04), depth)

    def balcony(self, side, a0, a1, z, depth=1.0, slab=CREAM, rail=TEAL, solid=False, washing=0.0, seed=0):
        """A slab with a railing (or a solid front), and perhaps washing hung over it."""
        self.bump(side, a0, a1, z - 0.18, z, depth, slab)
        w = a1 - a0
        if solid:
            f = Panel(w, 0.95, solid, 48, seed)
            for i in range(int(w / 0.8)):
                f.rect(0.15 + i * 0.8, 0.2, 0.5, 0.5, dim(solid, 0.8))
            f.rect(0, 0.83, w, 0.12, slab)
            f.drip(0, 0.8, w)
            self.sheet(side, a0, a1, z, z + 0.95, f.tex(), depth)
            end = dim(solid, 0.95)
        else:
            f = self._rail(w, rail)
            self.sheet(side, a0, a1, z, z + 0.95, f, depth)
            end = self._rail(depth, rail)
        # the end that faces the viewer
        other = "x" if side == "y" else "y"
        o = self.at(side, a1, depth, z) if side == "y" else self.at(side, a0, 0, z)
        u = self.at(side, a1, 0, z) - o if side == "y" else self.at(side, a0, depth, z) - o
        self.quad(o, u, (0, 0, 0.95), end, n=(1, 0, 0) if other == "x" else (0, 1, 0))
        if washing:
            r = np.random.default_rng(seed + 5)
            span = w * washing
            s = (w - span) * r.random()
            self.sheet(side, a0 + s, a0 + s + span, z + 0.98 - 1.15, z + 0.98, washing_line(span, seed).tex(grain=0.05), depth + 0.05)

    @staticmethod
    def _rail(w, c):
        f = Panel(w, 0.95, None, 48)
        n = max(1, int(w / 0.22))
        for i in range(n + 1):
            f.rect(min(w - 0.07, i * w / n), 0, 0.07, 0.95, c)
        f.rect(0, 0.84, w, 0.11, dim(c, 1.15))
        f.rect(0, 0.05, w, 0.08, c)
        return f.tex(grain=0)

    def parapet(self, h=0.8, color=CREAM, cap=None, thick=0.22):
        b, z = self.b, self.h
        c, cap = color, cap or mix(color, (255, 250, 235), 0.45)
        w = Panel(4, h, c, 48, seed=self.tag)
        w.drip(0, h, 4, 9)
        for lo, hi in (((b.x0, b.y1 - thick), (b.x1, b.y1)), ((b.x1 - thick, b.y0), (b.x1, b.y1)),
                       ((b.x0, b.y0), (b.x1, b.y0 + thick)), ((b.x0, b.y0), (b.x0 + thick, b.y1))):
            self.box((*lo, z), (*hi, z + h), cap, c, c, back=False)

    def roof(self, color=(178, 148, 128), seed=0, z=None):
        """A flat roof: patched waterproofing, puddle stains, joints."""
        b, z = self.b, self.h if z is None else z
        w, d = b.x1 - b.x0, b.y1 - b.y0
        p = Panel(w, d, color, 24, seed + 3)
        r = p.rng
        for _ in range(int(w * d / 7)):
            a, c = r.random() * w, r.random() * d
            t = mix(color, (226, 208, 184) if r.random() < 0.6 else (112, 92, 104), 0.12 + 0.25 * r.random())
            p.poly([(a + math.cos(q) * (0.5 + r.random()), c + math.sin(q) * (0.5 + r.random())) for q in np.linspace(0, 6.28, 9)[:-1]], t)
        for i in range(1, int(w / 3.2)):
            p.line((i * 3.2, 0), (i * 3.2, d), dim(color, 0.78), 0.05)
        for i in range(1, int(d / 3.2)):
            p.line((0, i * 3.2), (w, i * 3.2), dim(color, 0.78), 0.05)
        self.st.quad((b.x0, b.y1, z), (w, 0, 0), (0, -d, 0), p.tex(24), self.tag, n=(0, 0, 1))

    def model(self, m, x, y, z, turn=0.0):
        """Place an sdf model at world (x, y, z)."""
        self.st.model(m, (x, y, z), self.tag, turn)

    def hoarding(self, side, a0, a1, z0, z1, panel, out=-0.6, legs=(90, 66, 60)):
        """A billboard on legs, standing on the roof. out is measured from the wall face."""
        for i in range(int((a1 - a0) / 2.2) + 2):
            a = min(a0 + i * 2.2, a1 - 0.1)
            self.bump(side, a, a + 0.1, self.h, z1 - 0.2, 0.1, legs, out=out - 0.14)
        self.bump(side, a0, a1, z0, z1, 0.12, legs, out=out - 0.02)
        self.sheet(side, a0, a1, z0, z1, panel.tex(40, grain=0.05), out + 0.13, True, 0.30 if side == "x" else 0.0)


def _paint(c):
    """0..255 triples become paint; textures and ready 0..1 arrays pass through."""
    if callable(c) or isinstance(c, np.ndarray):
        return c
    return tone(c) if max(c) > 1.5 else c


def washing_line(w, seed=0, h=1.15):
    """Clothes on a rope, on a clear panel."""
    p, r = Panel(w, h, None, 64, seed), np.random.default_rng(seed)
    x = 0.05
    while x < w - 0.35:
        c = CLOTH[r.integers(len(CLOTH))]
        kind, cw = r.integers(4), 0.45 + r.random() * 0.5
        cw = min(cw, w - x - 0.05)
        if kind == 0:                                              # shirt
            p.poly([(x, h), (x + cw, h), (x + cw * 0.98, h - 0.3), (x + cw * 0.78, h - 0.28), (x + cw * 0.78, h - 0.8),
                    (x + cw * 0.22, h - 0.8), (x + cw * 0.22, h - 0.28), (x + cw * 0.02, h - 0.3)], c)
        elif kind == 1:                                            # sari or veshti with a border
            l = 0.85 + 0.25 * r.random()
            p.rect(x, h - l, cw, l, c)
            p.rect(x, h - l, cw, 0.13, CLOTH[r.integers(len(CLOTH))])
        elif kind == 2:                                            # checked lungi
            p.rect(x, h - 0.9, cw, 0.9, c)
            for i in range(1, 6):
                p.line((x, h - i * 0.15), (x + cw, h - i * 0.15), dim(c, 0.7), 0.03)
            for i in range(1, int(cw / 0.14)):
                p.line((x + i * 0.14, h), (x + i * 0.14, h - 0.9), dim(c, 0.7), 0.03)
        else:                                                      # towel
            p.rect(x, h - 0.55, cw * 0.7, 0.55, c)
            cw *= 0.7
        x += cw + 0.06 + r.random() * 0.2
    p.line((0, h - 0.02), (w, h - 0.02), (70, 58, 66), 0.03)
    return p


# -- models -------------------------------------------------------------------
def _c(c, k=0.75):
    return tuple(float(v) for v in np.clip(tone(c, k), 0, 1))


@functools.lru_cache(maxsize=None)
def tank(r=0.75, h=1.5, color=(56, 52, 66), legs=0.5):
    m = Model()
    m.rod((0, 0, legs), (0, 0, legs + h), r, _c(color), round=0.10)
    for i in range(1, 4):
        m.ring((0, 0, legs + h * i / 4), r, 0.035, color=_c(dim(color, 1.35)))
    m.rod((0, 0, legs + h), (0, 0, legs + h + 0.16), r * 0.4, _c(dim(color, 1.2)))
    if legs:
        for a in (0.78, 2.35, 3.93, 5.5):
            m.limb((r * 0.7 * math.cos(a), r * 0.7 * math.sin(a), 0), (r * 0.7 * math.cos(a), r * 0.7 * math.sin(a), legs), 0.06, color=_c((160, 140, 128)))
    return m


@functools.lru_cache(maxsize=None)
def dish(color=(214, 212, 206)):
    """A television dish looking at the sun-side sky."""
    from bake.sdf import ry, rz
    m = Model()
    m.limb((0, 0, 0), (0, 0, 0.8), 0.05, color=_c((120, 112, 116)))
    R = rz(125) @ ry(50)
    m.blob((0, 0, 1.0), (0.52, 0.52, 0.13), R, _c(color))
    m.limb(vec(0, 0, 1.0), vec(0, 0, 1.0) + R @ vec(0, 0, 0.5), 0.03, color=_c((90, 84, 96)))
    m.blob(vec(0, 0, 1.0) + R @ vec(0, 0, 0.5), 0.08, color=_c(RED))
    return m


@functools.lru_cache(maxsize=None)
def antenna(h=2.6):
    m = Model()
    c = _c((96, 88, 104))
    m.limb((0, 0, 0), (0, 0, h), 0.035, color=c)
    for i in range(5):
        l = 0.65 - i * 0.1
        m.limb((-0.6 + i * 0.3, -l, h), (-0.6 + i * 0.3, l, h), 0.028, color=c)
    m.limb((-0.7, 0, h), (0.75, 0, h), 0.03, color=c)
    return m


@functools.lru_cache(maxsize=None)
def pot_plant(seed=0, s=1.0):
    r, m = np.random.default_rng(seed), Model()
    m.tube((0, 0, 0), (0, 0, 0.34 * s), 0.14 * s, 0.21 * s, color=_c((186, 92, 60)))
    for i in range(6):
        a = i / 6 * 6.28 + r.random()
        m.blob((0.18 * s * math.cos(a), 0.18 * s * math.sin(a), (0.55 + 0.35 * r.random()) * s), (0.17 * s, 0.17 * s, 0.22 * s),
               color=_c(((86, 132, 62), (120, 156, 70), (60, 108, 66))[i % 3]), k=0.03)
    return m


@functools.lru_cache(maxsize=None)
def coconuts(n=9, spread=0.8, seed=0, husk=True):
    """A small heap of coconuts."""
    r, m = np.random.default_rng(seed), Model()
    for i in range(n):
        t = i / max(1, n)
        rad = spread * (1 - t) * math.sqrt(r.random())
        a = r.random() * 6.28
        g = (132, 96, 62) if husk and r.random() < 0.7 else (126, 146, 66)
        m.blob((rad * math.cos(a), rad * math.sin(a), 0.16 + 0.55 * t * spread), (0.21, 0.19, 0.20), color=_c(dim(g, 0.85 + 0.3 * r.random())))
    return m


# -- coconut palms ----------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def _feather(shade, flip):
    """Half a coconut frond: leaflets hanging off one side of the rib. 4.0 m long, 0.95 m deep."""
    p, r = Panel(4.0, 0.95, None, 72, 11 + shade), np.random.default_rng(shade * 3 + 1)
    greens = (((58, 96, 48), (92, 132, 52)), ((86, 124, 46), (148, 166, 64)), ((132, 142, 52), (204, 186, 84)))[shade]
    for i in range(58):
        t = i / 58
        a = t * 3.95
        l = 0.92 * (math.sin(min(1.0, t * 2.6 + 0.35) * math.pi / 2)) * (1 - max(0, t - 0.55) * 1.55) * (0.82 + 0.25 * r.random())
        c = mix(*greens, r.random())
        q = a + 0.30 + 0.28 * t
        p.poly([(a - 0.045, 0.95), (a + 0.06, 0.95), (q + 0.02, 0.95 - l), (q - 0.05, 0.95 - l * 0.9)], c)
    p.rect(0, 0.89, 3.95, 0.06, (196, 178, 96))
    if flip:
        p.s = pygame.transform.flip(p.s, True, False)
    return Tex(p.s, 4.0, 0.95, 40, 0.75, 0.0)


class _Part:
    """A slice of a longer texture, from a0 metres along it."""

    def __init__(self, tex, a0):
        self.tex, self.a0 = tex, a0

    def __call__(self, u, v):
        return self.tex(u + self.a0, v)


def palm(st, x, y, tag, seed=0, h=None):
    """A tall coconut palm: ringed leaning trunk, and fronds that arch and hang."""
    r = np.random.default_rng(seed * 31 + 7)
    h = h or 7.2 + r.random() * 2.4
    lean = (r.random(2) - 0.35) * 1.5
    m = Model()
    pts = [vec(lean[0] * t * t, lean[1] * t * t, h * t) for t in np.linspace(0, 1, 7)]
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        m.limb(a, b, 0.215 - 0.013 * i, 0.20 - 0.013 * i, _c((150, 122, 104) if i % 2 else (128, 102, 96)), k=0.03)
    m.blob((0, 0, 0.05), (0.34, 0.34, 0.22), color=_c((126, 98, 90)), k=0.08)
    top = pts[-1] + vec(0, 0, 0.1)
    for i in range(7):
        a = i / 7 * 6.28
        m.blob(top + vec(0.30 * math.cos(a), 0.30 * math.sin(a), -0.34), (0.17, 0.17, 0.20),
               color=_c((176, 140, 56) if i % 3 == 0 else (110, 134, 58)))
    st.model(m, (x, y, 0), tag)
    base = vec(x, y, 0) + top
    n = 15 + int(r.integers(3))
    for i in range(n):
        ring = i % 3                                        # 0 upright young, 1 spreading, 2 old and hanging
        az = i / n * 6.283 * 2 + r.random() * 0.35
        L = (3.3, 3.9, 3.5)[ring] * (0.9 + 0.2 * r.random())
        pitch = math.radians((52, 22, -8)[ring] + r.random() * 14)
        bend = math.radians((30, 26, 24)[ring])
        shade = (1, 1, 0)[ring] if r.random() < 0.8 else 2
        if ring == 2 and r.random() < 0.35:
            shade = 2
        out, side = vec(math.cos(az), math.sin(az), 0), vec(-math.sin(az), math.cos(az), 0)
        p, steps = base.copy(), 5
        for k in range(steps):
            d = out * math.cos(pitch) + vec(0, 0, math.sin(pitch))
            up = -out * math.sin(pitch) + vec(0, 0, math.cos(pitch))
            seg = L / steps
            for s in (1, -1):
                fold = 0.62 + 0.10 * k                      # leaflets hang down more towards the tip
                wing = side * s * math.cos(fold) - up * math.sin(fold)
                nrm = unit(up * math.cos(fold) + side * s * math.sin(fold))
                deep = 0.95 * (L / 4.0)
                # the texture's top edge is the rib, so the quad starts at the hanging edge
                part = _Part(_feather(shade, False), k * 4.0 / steps)
                scaled = _Scaled(part, 4.0 / L, 0.95 / deep)
                st.quad(p + wing * deep, d * (seg + 0.03), -wing * deep, scaled, tag, n=nrm)
            p = p + d * seg
            pitch -= bend
    return h + 1.0


class _Scaled:
    def __init__(self, tex, ku, kv):
        self.tex, self.ku, self.kv = tex, ku, kv

    def __call__(self, u, v):
        return self.tex(u * self.ku, v * self.kv)
