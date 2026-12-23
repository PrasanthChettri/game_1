"""Paints the district of mass/city/layout.py into assets/city/ (bake time only).

    python -m bake.city all WORKDIR              render, paint, cut out the occluders
    python -m bake.city paint WORKDIR            paint again from the render kept in WORKDIR
    python -m bake.city crop X Y W H OUT.png     one piece, in picture pixels, to look at

Occluders (assets/city/occluders.json): {"img", "x", "y", "box": [x0, y0, x1, y1], "h"}. Someone at (x, y)
is in front of a box if x >= x1 or y >= y1 (or if flying higher than h); otherwise draw the image over them.
A ramp's boxes are slivers along its hidden edges, so anyone driving up it counts as in front.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import json
import math
import sys
import time

import numpy as np

from bake import oil, sdf
from bake.stage import CITY_SCALE, Ortho, Stage, paint_big
from mass import iso
from mass.assets import path
from mass.city import layout as L

W, H = iso.PICTURE
PALM, RAMP, BUNT = 100, 200, 220           # first tag of each kind; buildings are 1.. in layout order
STRIP, MARGIN = 640, 100

# lamps: x, y, z, radius in metres, colour, strength
LAMPS = ((71.8, 88.75, 2.4, 2.6, (1.0, 0.62, 0.24), 0.42), (148.4, 134, 2.6, 4.2, (1.0, 0.50, 0.20), 0.30), (124, 91.2, 2.0, 4.0, (1.0, 0.55, 0.25), 0.20),
         (128, 91.2, 2.0, 4.0, (1.0, 0.55, 0.25), 0.20), (174.5, 60.5, 13.9, 3.4, (1.0, 0.75, 0.35), 0.40))


def _box_on_screen(x0, y0, x1, y1, h):
    pts = [iso.project(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (0, h)]
    return min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)


def build(region=None):
    """The set, or only what matters to a rectangle of the picture. Returns (stage, occluder boxes)."""
    from bake import city_buildings, city_landmarks
    from bake.city_ground import Ground
    from bake.city_kit import palm
    rx0, ry0, rx1, ry1 = region or (0, 0, W, H)

    def near(x0, y0, x1, y1, h):
        a, b, c, d = _box_on_screen(x0 - 1, y0 - 1, x1 + 1, y1 + 1, h)
        return c + h * 22 > rx0 and a < rx1 and d > ry0 - 60 and b < ry1 + 60      # shadows fall to the right
    st, boxes = Stage(), []
    for i, b in enumerate(L.BUILDINGS):
        if near(b.x0, b.y0, b.x1, b.y1, b.h + 6):
            own = {"tag": i + 1, "box": [b.x0, b.y0, b.x1, b.y1], "h": b.h}
            for e in city_buildings.build(st, i + 1, b) or [own]:
                boxes.append(dict(e, tag=i + 1 if e["tag"] == "own" else e["tag"]))
    for i, (x, y) in enumerate(L.PALMS):
        if near(x - 4, y - 4, x + 4, y + 4, 11):
            h = palm(st, x, y, PALM + i, seed=i)
            boxes.append({"tag": PALM + i, "box": [x - 0.18, y - 0.18, x + 0.18, y + 0.18], "h": round(h, 2)})
    for i, r in enumerate(L.RAMPS):
        if near(r.x - 9, r.y - 9, r.x + 9, r.y + 9, r.height):
            boxes += city_landmarks.ramp(st, r, RAMP + i)
    for i, (p, q, h) in enumerate(city_landmarks.BUNTING):
        if near(min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1]), h):
            boxes += city_landmarks.bunting(st, i, BUNT + i)
    c = [iso.unproject(x, y) for x in (rx0 - 40, rx1 + 40) for y in (ry0 - 40, ry1 + 40)]
    Ground(min(p[0] for p in c) - 1, min(p[1] for p in c) - 1, max(p[0] for p in c) + 1, max(p[1] for p in c) + 1).lay(st)
    return st, boxes


def corners(depth):
    """Darkness where surfaces meet, 0..1. Depth steps too deep to be a corner are ignored, so no halos."""
    out = np.zeros_like(depth)
    for r, share in ((4, 0.30), (10, 0.35), (24, 0.35)):
        for dy, dx in ((1, 0), (0, 1), (0.7, 0.7), (0.7, -0.7)):
            dy, dx = round(dy * r), round(dx * r)
            a = depth - np.roll(depth, (dy, dx), (0, 1))
            b = depth - np.roll(depth, (-dy, -dx), (0, 1))
            far = 0.10 * r + 0.25
            out += share / 4 * 1.7 * np.clip((a + b) / (0.075 * r), 0, 1) * (np.abs(a) < far) * (np.abs(b) < far)
    return np.clip(out, 0, 1)


def light(st, x0, y0, w, h):
    """Render and light one rectangle of the picture: (rgb, tags)."""
    look = st.render(Ortho(sdf.ISO, (w, h), CITY_SCALE, iso.OX - x0, iso.OY - y0))
    look.shot.ao = 1 - 0.95 * corners(look.shot.depth)
    rgb = oil.shade(look.shot, key=(1.30, 1.08, 0.74), shadow=(0.50, 0.45, 0.62), bands=4, ink=0.30, seed=y0 % 97)
    for x, y, z, r, c, k in LAMPS:
        px, py = iso.project(x, y, z)
        r *= CITY_SCALE
        if -r < px - x0 < w + r and -r < py - y0 < h + r:
            Y, X = np.mgrid[0:h, 0:w]
            g = np.exp(-((X + x0 - px) ** 2 + ((Y + y0 - py) * 1.25) ** 2) / (r * 0.55) ** 2)[..., None].astype(np.float32)
            rgb = 1 - (1 - rgb) * (1 - g * k * np.array(c, np.float32))
    return rgb.astype(np.float32), look.tag


def render(region=None, say=print):
    """Light the whole region in strips from one Stage, whose shadow map is reused."""
    x0, y0, x1, y1 = region or (0, 0, W, H)
    t = time.time()
    st, boxes = build(region)
    say(f"built: {len(st.quads)} panels, {len(st.models)} models, {time.time() - t:.0f}s")
    rgb, tags = np.zeros((y1 - y0, x1 - x0, 3), np.float32), np.zeros((y1 - y0, x1 - x0), np.int32)
    for top in range(y0, y1, STRIP):
        end = min(y1, top + STRIP)
        part, tag = light(st, x0 - MARGIN, top - MARGIN, x1 - x0 + 2 * MARGIN, end - top + 2 * MARGIN)
        cut = np.s_[MARGIN:MARGIN + end - top, MARGIN:-MARGIN]
        rgb[top - y0:end - y0], tags[top - y0:end - y0] = part[cut], tag[cut]
        say(f"  lit to {end}, {time.time() - t:.0f}s")
    return rgb, tags, boxes


def paint(rgb, tags, workers=8):
    """Broad calm strokes for the ground, finer ones for all that stands on it, and crisp lettering."""
    lum = rgb.mean(2)
    gy, gx = np.gradient(oil.blur(lum, 0.8))
    edge = np.clip(oil.blur(np.hypot(gx, gy), 1.2) * 14, 0, 1)
    del gx, gy, lum
    sign = oil.blur((tags >= 1000).astype(np.float32), 0.8)
    solid = tags % 1000 > 0
    ground = paint_big(rgb, strokes=(30, 15, 7), detail=edge * 0.8, keep=edge * 0.55, seed=2, fuss=0.17, accent=0.018, jitter=0.036, relief=0.20, workers=workers)
    if not solid.any():
        return ground
    things = paint_big(rgb, strokes=(13, 7, 4), detail=np.maximum(edge * 0.8, sign * 0.7), keep=np.clip(0.10 + edge * 0.42 + sign * 0.72, 0, 0.88), seed=5,
                       fuss=0.12, accent=0.03, jitter=0.045, relief=0.24, workers=workers)
    near = np.clip(oil.blur(solid.astype(np.float32), 3.0) * 4 - 0.25 + (oil.noise(solid.shape, 9, 6) - 0.5) * 0.5, 0, 1)
    near = np.where(solid, 1, near)[..., None]
    return np.clip(ground * (1 - near) + things * near, 0, 1)


def swap(tmp, final):
    for _ in range(40):
        try:
            os.replace(tmp, final)
            return
        except PermissionError:                  # somebody is reading it
            time.sleep(0.25)
    raise PermissionError(final)


def _opaque(rgb):
    import pygame
    h, w = rgb.shape[:2]
    return pygame.image.frombuffer((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes(), (w, h), "RGB")


def cut_out(rgb, tags, boxes):
    """Write the occluder images, then the list that names them."""
    import pygame
    os.makedirs(path("city", "occ"), exist_ok=True)
    own, table, done = tags % 1000, [], {}
    order = np.argsort(own, axis=None, kind="stable")
    ids, starts = np.unique(own.ravel()[order], return_index=True)
    spans = {int(k): (starts[i], starts[i + 1] if i + 1 < len(starts) else own.size) for i, k in enumerate(ids)}
    for e in boxes:
        t = e["tag"]
        if t not in spans:
            continue
        if t not in done:
            where = order[spans[t][0]:spans[t][1]]
            ys, xs = where // own.shape[1], where % own.shape[1]
            x0, x1, y0, y1 = max(0, xs.min() - 3), min(W, xs.max() + 4), max(0, ys.min() - 3), min(H, ys.max() + 4)
            mask = np.clip(oil.blur((own[y0:y1, x0:x1] == t).astype(np.float32), 0.8) * 1.5 - 0.15, 0, 1)
            name = f"occ/{t}.png"
            pygame.image.save(oil.to_surface(rgb[y0:y1, x0:x1], mask), path("city", "occ", f"{t}.tmp.png"))
            swap(path("city", "occ", f"{t}.tmp.png"), path("city", "occ", f"{t}.png"))
            done[t] = {"img": name, "x": int(x0), "y": int(y0)}
        table.append(dict(done[t], box=[round(float(v), 2) for v in e["box"]], h=float(e["h"])))
    with open(path("city", "occluders.tmp.json"), "w", encoding="utf-8") as f:
        json.dump(table, f, indent=0)
    swap(path("city", "occluders.tmp.json"), path("city", "occluders.json"))
    return len(table)


def main(argv):
    import pygame
    t, job = time.time(), argv[0]
    if job == "crop":
        x, y, w, h = (int(v) for v in argv[1:5])
        rgb, tags, _ = render((x, y, x + w, y + h))
        if "raw" in argv:
            oil.save(argv[5].replace(".png", "_raw.png"), rgb)
        oil.save(argv[5], paint(rgb, tags))
        print(f"{time.time() - t:.0f}s")
        return
    work = argv[1]
    if job == "all":
        rgb, tags, boxes = render()
        np.save(os.path.join(work, "raw.npy"), (rgb * 65535).astype(np.uint16))
        np.save(os.path.join(work, "tags.npy"), tags.astype(np.int16))
        json.dump(boxes, open(os.path.join(work, "boxes.json"), "w"))
    else:
        rgb = np.load(os.path.join(work, "raw.npy")).astype(np.float32) / 65535
        tags = np.load(os.path.join(work, "tags.npy")).astype(np.int32)
        boxes = json.load(open(os.path.join(work, "boxes.json")))
    out = paint(rgb, tags)
    del rgb
    print(f"painted {time.time() - t:.0f}s")
    os.makedirs(path("city"), exist_ok=True)
    pygame.image.save(_opaque(out), path("city", "picture.tmp.jpg"), "picture.jpg")
    n = cut_out(out, tags, boxes)
    swap(path("city", "picture.tmp.jpg"), path("city", "picture.jpg"))
    print(f"{n} occluders, {time.time() - t:.0f}s")


if __name__ == "__main__":
    main(sys.argv[1:])
