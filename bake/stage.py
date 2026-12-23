"""Builds painted sets: flat textured panels plus soft models, one sun, then oil paint (bake time only).

    st = Stage()
    st.block((0, 0, 0), (8, 6, 5), top=..., x=..., y=..., tag=3)   # a building
    st.model(palm(), at=(10, 2, 0), tag=4)                         # an sdf.Model
    look = st.render(iso_cam(w, h, origin=(400, 60)))              # -> Look
    rgb, _ = oil.paint(oil.shade(look.shot, ink=0.4))

Textures may be a colour, an (h,w,3|4) image (row 0 is the TOP of a wall), or a
function of metres along and up the panel: tex(u, v) -> (n,3|4).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from bake import oil, sdf
from bake.sdf import FAR, SUN, Shot, View, unit, vec


@dataclass
class Ortho:
    """Parallel camera. (cx, cy) is the pixel where the world origin lands."""
    view: View
    size: tuple
    scale: float
    cx: float
    cy: float

    def rays(self, x0, y0, x1, y1):
        r, u, a = self.view.basis
        X = (np.arange(x0, x1, dtype=np.float32) + 0.5 - self.cx) / self.scale
        Y = (self.cy - np.arange(y0, y1, dtype=np.float32) - 0.5) / self.scale
        X, Y = np.meshgrid(X, Y)
        return X.ravel()[:, None] * r + Y.ravel()[:, None] * u, a[None, :]

    def project(self, P):
        r, u, a = self.view.basis
        P = np.atleast_2d(P)
        return np.stack([self.cx + P @ r * self.scale, self.cy - P @ u * self.scale, P @ a], 1)


@dataclass
class Lens:
    """Perspective camera at `eye` looking at `target`; focal length in pixels."""
    eye: tuple
    target: tuple
    size: tuple
    focal: float

    def __post_init__(self):
        a = unit(vec(*self.target) - vec(*self.eye))
        flat = unit((a[0], a[1], 0))
        r = vec(-flat[1], flat[0], 0)
        u = vec(-a[2] * flat[0], -a[2] * flat[1], math.hypot(a[0], a[1]))
        self.axes = r, u, a

    def rays(self, x0, y0, x1, y1):
        r, u, a = self.axes
        w, h = self.size
        X, Y = np.meshgrid((np.arange(x0, x1) + 0.5 - w / 2) / self.focal, (h / 2 - np.arange(y0, y1) - 0.5) / self.focal)
        D = X.ravel()[:, None] * r + Y.ravel()[:, None] * u + a
        return vec(*self.eye)[None, :], D.astype(np.float32)

    def project(self, P):
        r, u, a = self.axes
        Q = np.atleast_2d(P) - vec(*self.eye)
        d = np.maximum(Q @ a, 0.05)
        return np.stack([self.size[0] / 2 + Q @ r / d * self.focal, self.size[1] / 2 - Q @ u / d * self.focal, d], 1)


@dataclass
class Look:
    shot: Shot
    tag: np.ndarray          # (h,w) int: which object each pixel shows, 0 = none/ground
    pos: np.ndarray          # (h,w,3) world position of each pixel


class Stage:
    def __init__(self):
        self.quads, self.models = [], []
        self._sunlit = None                  # cached shadow map: reused while the set does not change

    def quad(self, o, u, v, tex, tag=0, glow=0.0, n=None):
        """A rectangle: corner o, edges u (along) and v (up). u and v must be at right angles."""
        o, u, v = vec(*o), vec(*u), vec(*v)
        n = unit(np.cross(u, v)) if n is None else unit(n)
        self.quads.append((o, u, v, n, tex, tag, glow))

    def block(self, lo, hi, top=None, x=None, y=None, tag=0, glow=0.0):
        """An axis-aligned box. Give textures for the faces the camera sees:
        top, the +x side (faces down-right on screen) and the +y side (faces down-left)."""
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        if top is not None:
            self.quad((x0, y1, z1), (x1 - x0, 0, 0), (0, y0 - y1, 0), top, tag, glow, (0, 0, 1))
        if y is not None:
            self.quad((x0, y1, z0), (x1 - x0, 0, 0), (0, 0, z1 - z0), y, tag, glow, (0, 1, 0))
        if x is not None:
            self.quad((x1, y1, z0), (0, y0 - y1, 0), (0, 0, z1 - z0), x, tag, glow, (1, 0, 0))

    def model(self, model, at=(0, 0, 0), tag=0, turn=0.0):
        """Place an sdf.Model, turned `turn` degrees about z."""
        m = model if not turn else model.turned(sdf.rz(turn))
        self.models.append((m, vec(*at), tag))

    # -- rendering ---------------------------------------------------------
    def _draw(self, cam, depth_only=False):
        w, h = cam.size
        z = np.full((h, w), FAR, np.float32)
        if not depth_only:
            alb, nor = np.zeros((h, w, 3), np.float32), np.zeros((h, w, 3), np.float32)
            tags, emit = np.zeros((h, w), np.int32), np.zeros((h, w), np.float32)
            spec = np.zeros((h, w), np.float32)
        for o, u, v, n, tex, tag, glow in self.quads:
            c = cam.project(np.stack([o, o + u, o + v, o + u + v]))
            x0, y0 = max(0, int(c[:, 0].min()) - 1), max(0, int(c[:, 1].min()) - 1)
            x1, y1 = min(w, int(c[:, 0].max()) + 2), min(h, int(c[:, 1].max()) + 2)
            if x0 >= x1 or y0 >= y1:
                continue
            P0, D = cam.rays(x0, y0, x1, y1)
            slope = D @ n
            slope = np.where(np.abs(slope) < 1e-5, 1e-5, slope)
            t = ((o - P0) @ n) / slope
            H = P0 + t[:, None] * D
            lu, lv = float(np.linalg.norm(u)), float(np.linalg.norm(v))
            a, b = (H - o) @ u / lu ** 2, (H - o) @ v / lv ** 2
            zs = z[y0:y1, x0:x1].ravel()
            ok = (a >= 0) & (a <= 1) & (b >= 0) & (b <= 1) & (t < zs)
            if isinstance(cam, Lens):
                ok &= t > 0.05
            i = np.nonzero(ok)[0]
            if not len(i):
                continue
            col = None
            if callable(tex) or (isinstance(tex, np.ndarray) and tex.ndim == 3):
                if callable(tex):
                    col = np.asarray(tex(a[i] * lu, b[i] * lv), np.float32)
                else:
                    th, tw = tex.shape[:2]
                    col = tex[np.clip(((1 - b[i]) * th).astype(int), 0, th - 1), np.clip((a[i] * tw).astype(int), 0, tw - 1)]
                if col.shape[1] == 4:
                    solid = col[:, 3] > 0.5
                    i, col = i[solid], col[solid, :3]
            yy, xx = i // (x1 - x0) + y0, i % (x1 - x0) + x0
            z[yy, xx] = t[i]
            if not depth_only:
                alb[yy, xx] = tex if col is None else col
                nor[yy, xx], tags[yy, xx], emit[yy, xx], spec[yy, xx] = n, tag, glow, 0
        for m, at, tag in self.models:
            self._stamp(cam, m, at, tag, z, None if depth_only else (alb, nor, tags, emit, spec))
        return z if depth_only else (z, alb, nor, tags, emit, spec)

    @staticmethod
    def _stamp(cam, m, at, tag, z, layers):
        w, h = cam.size
        px, py, dist = cam.project(at)[0]
        if isinstance(cam, Lens):
            to = unit(at - vec(*cam.eye))
            view = View(math.degrees(math.atan2(to[1], to[0])), -math.degrees(math.asin(to[2])))
            scale = cam.focal / float((at - vec(*cam.eye)) @ to)
            base = float(np.linalg.norm(at - vec(*cam.eye)))
        else:
            view, scale, base = cam.view, cam.scale, float(at @ cam.view.basis[2])
        r, u, _ = view.basis
        ends = np.array([[float(q @ r), float(q @ u), p.bound] for p in m.prims for q in (p.a, p.b)])
        x0 = int(px + (ends[:, 0] - ends[:, 2]).min() * scale) - 2
        x1 = int(px + (ends[:, 0] + ends[:, 2]).max() * scale) + 3
        y0 = int(py - (ends[:, 1] + ends[:, 2]).max() * scale) - 2
        y1 = int(py - (ends[:, 1] - ends[:, 2]).min() * scale) + 3
        if x1 <= 0 or y1 <= 0 or x0 >= w or y0 >= h:
            return
        s = sdf.render(m, view, (x1 - x0, y1 - y0), scale, ((px - x0) / (x1 - x0), (py - y0) / (y1 - y0)),
                       light=SUN, shadows=False)
        cx0, cy0, cx1, cy1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
        cut = np.s_[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0]
        d = s.depth[cut] + base
        win = (s.alpha[cut] > 0) & (d < z[cy0:cy1, cx0:cx1])
        z[cy0:cy1, cx0:cx1][win] = d[win]
        if layers:
            alb, nor, tags, emit, spec = layers
            world = s.normal[cut] @ np.stack(view.basis * np.array([[1], [1], [-1]], np.float32))
            alb[cy0:cy1, cx0:cx1][win] = s.albedo[cut][win]
            nor[cy0:cy1, cx0:cx1][win] = world[win]
            tags[cy0:cy1, cx0:cx1][win] = tag
            emit[cy0:cy1, cx0:cx1][win] = s.emit[cut][win]
            spec[cy0:cy1, cx0:cx1][win] = s.spec[cut][win]

    def render(self, cam, sun=SUN, shadow_res=22.0, sky=(0.62, 0.66, 0.60)) -> Look:
        """Ray cast the set and light it with sun shadows and contact darkening."""
        w, h = cam.size
        z, alb, nor, tags, emit, spec = self._draw(cam)
        P0, D = cam.rays(0, 0, w, h)
        seen = z < FAR
        pos = (P0 + np.where(seen, z, 0).ravel()[:, None] * D).reshape(h, w, 3).astype(np.float32)
        pts = np.concatenate([np.stack([o, o + u, o + v, o + u + v]) for o, u, v, *_ in self.quads]
                             + [np.stack([p.a + at, p.b + at]) for m, at, _ in self.models for p in m.prims])
        sv = View(math.degrees(math.atan2(-sun[1], -sun[0])), math.degrees(math.asin(sun[2])))
        r, u, a = sv.basis
        sx, sy = pts @ r, pts @ u
        res = min(shadow_res, 9000 / max(np.ptp(sx) + 6, np.ptp(sy) + 6))
        size = (int((np.ptp(sx) + 6) * res), int((np.ptp(sy) + 6) * res))
        scam = Ortho(sv, size, res, (3 - sx.min()) * res, (sy.max() + 3) * res)
        key = (tuple(sun), res, len(self.quads), len(self.models))
        if self._sunlit is None or self._sunlit[0] != key:
            self._sunlit = key, self._draw(scam, depth_only=True)
        smap = self._sunlit[1]
        flat = pos.reshape(-1, 3) + nor.reshape(-1, 3) * 0.06
        q = scam.project(flat)
        shade = np.zeros(h * w, np.float32)
        for ox, oy in ((0, 0), (0.8, 0.3), (-0.5, 0.7), (0.2, -0.9)):
            ix = np.clip((q[:, 0] + ox).astype(int), 0, size[0] - 1)
            iy = np.clip((q[:, 1] + oy).astype(int), 0, size[1] - 1)
            shade += (q[:, 2] < smap[iy, ix] + 0.09) * 0.25
        lit = np.clip(nor @ sun, 0, 1) * shade.reshape(h, w) * 1.25
        zz = np.where(seen, z, z[seen].max() if seen.any() else 0)
        scale = getattr(cam, "scale", 40.0)
        near = np.zeros((h, w), np.float32)
        for m_ in (0.5, 1.6):
            near += np.clip((zz - oil.blur(zz, m_ * scale * 0.5)) / (m_ * 1.2), 0, 1) * 0.5
        ao = 1 - 0.75 * near
        if isinstance(cam, Lens):
            cr, cu, ca = cam.axes
        else:
            cr, cu, ca = cam.view.basis
        cn = np.stack([nor @ cr, nor @ cu, -(nor @ ca)], -1)
        alb[~seen] = sky
        emit[~seen] = 1.0
        shot = Shot(alb, np.ones((h, w), np.float32), cn, zz, np.clip(lit, 0, 1), np.clip(ao, 0, 1),
                    np.zeros((h, w), np.float32), spec * 0, emit, tags)
        return Look(shot, tags, pos)


CITY_SCALE = 24 * math.sqrt(2)      # pixels per metre for the city; matches mass/iso.py


def iso_cam(w, h, origin=(0, 0), zoom=1.0):
    """The city camera. `origin` is the pixel where world (0,0,0) lands."""
    return Ortho(sdf.ISO, (w, h), CITY_SCALE * zoom, *origin)


def drawn(w_m, h_m, draw, px=40, base=(1, 1, 1)):
    """Draw a wall texture with pygame: draw(surface, px_per_metre). Row 0 is the top."""
    import pygame
    s = pygame.Surface((max(1, int(w_m * px)), max(1, int(h_m * px))), pygame.SRCALPHA)
    s.fill(tuple(int(c * 255) for c in base) + (255,))
    draw(s, px)
    rgb, a = oil.to_arrays(s)
    return np.dstack([rgb, a]) if (a < 1).any() else rgb


def paint_big(rgb, tile=768, pad=96, workers=3, **kw):
    """oil.paint() for large pictures: overlapping tiles painted in parallel, then feathered together."""
    from concurrent.futures import ProcessPoolExecutor
    h, w = rgb.shape[:2]
    jobs, spots = [], []
    detail, keep = kw.pop("detail", None), kw.pop("keep", 0.0)
    for ty in range(0, h, tile):
        for tx in range(0, w, tile):
            y0, y1, x0, x1 = max(0, ty - pad), min(h, ty + tile + pad), max(0, tx - pad), min(w, tx + tile + pad)
            k = dict(kw, seed=kw.get("seed", 0) + ty * 7 + tx)
            if detail is not None:
                k["detail"] = detail[y0:y1, x0:x1]
            k["keep"] = keep if np.isscalar(keep) else keep[y0:y1, x0:x1]
            jobs.append((rgb[y0:y1, x0:x1], k))
            spots.append((y0, y1, x0, x1))
    out, total = np.zeros_like(rgb), np.zeros((h, w, 1), np.float32)
    with ProcessPoolExecutor(min(workers, len(jobs))) as ex:
        for (y0, y1, x0, x1), part in zip(spots, ex.map(_paint_job, jobs)):
            wy = np.clip(np.minimum(np.arange(y1 - y0) + 1 + (y0 == 0) * 999, np.arange(y1 - y0, 0, -1) + (y1 == h) * 999) / (2 * pad), 0, 1)
            wx = np.clip(np.minimum(np.arange(x1 - x0) + 1 + (x0 == 0) * 999, np.arange(x1 - x0, 0, -1) + (x1 == w) * 999) / (2 * pad), 0, 1)
            wt = (np.clip(wy * 2 - 0.5, 1e-3, 1)[:, None] * np.clip(wx * 2 - 0.5, 1e-3, 1)[None, :])[..., None].astype(np.float32)
            out[y0:y1, x0:x1] += part * wt
            total[y0:y1, x0:x1] += wt
    return out / total


def _paint_job(job):
    rgb, kw = job
    return oil.paint(rgb, **kw)[0]
