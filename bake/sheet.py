"""Turns posed models into the sprite sheets promised in mass/cast.py (bake time only).

    def build(anim, frame):                 # module level, so worker processes can call it
        return model                        # or (model, [((x, y, z), radius_m), ...]) for faces to keep sharp
    if __name__ == "__main__":
        sheet.bake("velu_city", build)                      # everything
        sheet.bake("velu_city", build, only=["run"])        # redo one animation, keep the rest
        sheet.contact("velu_city", "some/where.png")        # look at it!

Both cameras, the sun and the brush live here so that all sprites look painted by one hand.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")          # one thread per worker process

import json
import pickle
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from bake import oil, sdf
from mass.assets import path
from mass.cast import BRAWL, CITY, SHEETS

CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".cache")
VIOLET = (0.13, 0.11, 0.26)                 # colour of cast shadows

# how each camera paints: zoom = supersampling, strokes in supersampled pixels
LOOK = {
    "person": dict(zoom=3, strokes=(13, 7, 4), ink=0.6),
    "vehicle": dict(zoom=2, strokes=(12, 6, 3), ink=0.5),
    "brawl": dict(zoom=2, strokes=(26, 14, 7), ink=0.6),
}


def shoot(model, camera="brawl", heading=0.0, sharp=(), seed=0, look=None, view=None, light=None):
    """Render and paint one frame. camera: 'person' or 'vehicle' (city), or 'brawl'.

    heading is in degrees, city cameras only. sharp is [((x, y, z), radius)] in model space.
    Returns (rgb, alpha, (ox, oy)): final-size arrays, and where the top-left corner sits
    relative to the model's origin on the ground.
    """
    cfg = dict(LOOK[camera], **(look or {}))
    zoom = cfg.pop("zoom")
    ink, strokes = cfg.pop("ink"), cfg.pop("strokes")
    city = camera != "brawl"
    scale = (CITY if city else BRAWL) * zoom
    view = view or (sdf.ISO if city else sdf.SIDE)
    if heading:
        R = sdf.rz(heading)
        model, sharp = model.turned(R), [(R @ sdf.vec(*p), r) for p, r in sharp]
    r, u, _ = view.basis
    ends = np.array([[float(q @ r), float(q @ u), p.bound] for p in model.prims for q in (p.a, p.b)]) * scale
    pad = strokes[0] * 0.6 + 4
    x0 = int(np.floor(((ends[:, 0] - ends[:, 2]).min() - pad) / zoom))
    x1 = int(np.ceil(((ends[:, 0] + ends[:, 2]).max() + pad) / zoom))
    y0 = int(np.floor((-(ends[:, 1] + ends[:, 2]).max() - pad) / zoom))
    y1 = int(np.ceil((-(ends[:, 1] - ends[:, 2]).min() + pad) / zoom))
    w, h = (x1 - x0) * zoom, (y1 - y0) * zoom
    light = (sdf.SUN if city else None) if light is None else light
    shot = sdf.render(model, view, (w, h), scale, (-x0 * zoom / w, -y0 * zoom / h), light=light)
    rgb = oil.shade(shot, ink=ink, seed=seed)
    focus = np.zeros((h, w), np.float32)
    if sharp:
        Y, X = np.mgrid[0:h, 0:w]
        for p, radius in sharp:
            p = sdf.vec(*p)
            fx, fy = float(p @ r) * scale - x0 * zoom, -float(p @ u) * scale - y0 * zoom
            focus = np.maximum(focus, np.clip(1.5 - np.hypot(X - fx, Y - fy) / (radius * scale), 0, 1))
    out, a = oil.paint(rgb, shot.alpha, strokes=strokes, detail=focus * 0.8, keep=focus * 0.45, seed=seed, **cfg)
    out, a = oil.shrink(out, a, zoom)
    return out, a, (x0, y0)


def shoot_shadow(model, heading=0.0, opacity=0.5):
    """The soft violet shadow a city model throws on the ground."""
    if heading:
        model = model.turned(sdf.rz(heading))
    r, u, _ = sdf.ISO.basis
    tips = np.array([q for p in model.prims for q in (p.a, p.b)])
    reach = tips - np.outer(tips[:, 2] / sdf.SUN[2], sdf.SUN)
    pts = np.concatenate([tips * (1, 1, 0), reach])
    pad = max(p.bound for p in model.prims) * 1.6 + 0.2
    x0, x1 = int((float((pts @ r).min()) - pad) * CITY), int((float((pts @ r).max()) + pad) * CITY)
    y0, y1 = int((-float((pts @ u).max()) - pad) * CITY), int((-float((pts @ u).min()) + pad) * CITY)
    w, h = x1 - x0, y1 - y0
    m = sdf.ground_shadow(model, sdf.ISO, (w * 2, h * 2), CITY * 2, (-x0 / w, -y0 / h))
    m = oil.blur(m.reshape(h, 2, w, 2).mean(axis=(1, 3)), 1.2) * opacity
    return np.broadcast_to(np.array(VIOLET, np.float32), (h, w, 3)), m, (x0, y0)


def _pack8(rgb, a, off):
    data = (np.dstack([np.clip(rgb, 0, 1), np.clip(a, 0, 1)]) * 255 + 0.5).astype(np.uint8)
    ys, xs = np.nonzero(data[..., 3] > 6)
    if not len(ys):
        return np.zeros((1, 1, 4), np.uint8), off
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    return data[y0:y1, x0:x1], (off[0] + int(x0), off[1] + int(y0))


def _job(job):
    name, build, camera, anim, frame, dirs = job
    made = build(anim, frame)
    model, sharp = made if isinstance(made, tuple) else (made, ())
    cells = []
    for d in range(dirs):
        turn = 360.0 * d / dirs
        if anim == "shadow":
            cells.append(_pack8(*shoot_shadow(model, turn)))
        else:
            cells.append(_pack8(*shoot(model, camera, turn if camera != "brawl" else 0.0, sharp, seed=frame * 97 + d)))
    return anim, frame, cells


def bake(name, build, camera=None, only=None, workers=3):
    """Paint a sheet from cast.SHEETS and write assets/sprites/<name>.png and .json.

    With only=[...] just those animations are painted; the sheet itself is written once
    every animation has been painted at least once.
    """
    spec = SHEETS[name]
    camera = camera or ("brawl" if spec.scale == BRAWL else "person")
    os.makedirs(os.path.join(CACHE, name), exist_ok=True)
    todo = [a for a in spec.anims if only is None or a in only]
    jobs = [(name, build, camera, a, f, spec.anims[a].dirs or spec.dirs) for a in todo for f in range(spec.anims[a].frames)]
    fresh = {}
    with ProcessPoolExecutor(min(workers, max(1, len(jobs)))) as ex:
        for anim, frame, cells in ex.map(_job, jobs):
            fresh.setdefault(anim, {})[frame] = cells
    for anim, frames in fresh.items():
        rows = [[frames[f][d] for f in sorted(frames)] for d in range(len(frames[0]))]
        with open(os.path.join(CACHE, name, anim + ".pkl"), "wb") as f:
            pickle.dump(rows, f)
    missing = [a for a in spec.anims if not os.path.exists(os.path.join(CACHE, name, a + ".pkl"))]
    if missing:
        print(f"{name}: sheet not written yet, still to paint: {', '.join(missing)}")
    else:
        write(name)


def write(name):
    """Pack the cached animations of a sheet into one atlas."""
    import pygame
    spec, cells = SHEETS[name], []
    table = {}
    for anim in spec.anims:
        with open(os.path.join(CACHE, name, anim + ".pkl"), "rb") as f:
            rows = pickle.load(f)
        table[anim] = [[None] * len(r) for r in rows]
        cells += [(anim, d, i, px, off) for d, r in enumerate(rows) for i, (px, off) in enumerate(r)]
    cells.sort(key=lambda c: -c[3].shape[0])
    width = max(1024, min(4096, int((sum(c[3].shape[0] * c[3].shape[1] for c in cells) * 1.15) ** 0.5)),
                max(c[3].shape[1] for c in cells) + 2)
    x = y = tall = 0
    spots = []
    for anim, d, i, px, off in cells:
        h, w = px.shape[:2]
        if x + w + 1 > width:
            x, y, tall = 0, y + tall + 1, 0
        spots.append((x, y, px))
        table[anim][d][i] = [x, y, w, h, int(off[0]), int(off[1])]
        x, tall = x + w + 1, max(tall, h)
    atlas = np.zeros((y + tall, width, 4), np.uint8)
    for x, y, px in spots:
        atlas[y:y + px.shape[0], x:x + px.shape[1]] = px
    os.makedirs(path("sprites"), exist_ok=True)
    img = pygame.image.frombuffer(atlas.tobytes(), (atlas.shape[1], atlas.shape[0]), "RGBA")
    tmp = path("sprites", f"{name}.tmp.png")
    pygame.image.save(img, tmp)
    os.replace(tmp, path("sprites", name + ".png"))
    with open(path("sprites", name + ".tmp.json"), "w", encoding="utf-8") as f:
        json.dump(table, f, separators=(",", ":"))
    os.replace(path("sprites", name + ".tmp.json"), path("sprites", name + ".json"))


def contact(name, out, anims=None, dirs=(0,), back=(0.42, 0.46, 0.42)):
    """Write a picture of a baked sheet: one row per animation and heading, feet on a line."""
    rows = []
    for anim in anims or SHEETS[name].anims:
        if not os.path.exists(os.path.join(CACHE, name, anim + ".pkl")):
            continue
        with open(os.path.join(CACHE, name, anim + ".pkl"), "rb") as f:
            data = pickle.load(f)
        rows += [data[d] for d in dirs if d < len(data)]
    left = -min(off[0] for r in rows for _, off in r) + 4
    right = max(px.shape[1] + off[0] for r in rows for px, off in r) + 4
    spans = [(-min(off[1] for _, off in r) + 4, max(max(px.shape[0] + off[1] for px, off in r), 2) + 4) for r in rows]
    W, H = (left + right) * max(len(r) for r in rows), sum(a + b for a, b in spans)
    img = np.empty((H, W, 3), np.float32)
    img[:] = back
    y = 0
    for r, (above, below) in zip(rows, spans):
        img[y + above:y + above + 1] *= 0.75
        for i, (px, off) in enumerate(r):
            x0, y0 = i * (left + right) + left + off[0], y + above + off[1]
            a = px[..., 3:].astype(np.float32) / 255
            spot = img[y0:y0 + px.shape[0], x0:x0 + px.shape[1]]
            spot[:] = spot * (1 - a) + px[..., :3].astype(np.float32) / 255 * a
        y += above + below
    oil.save(out, img)
