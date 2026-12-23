"""Paints the brush strokes and the dialogue column used by mass/ui.py. Run: python -m bake.ui"""
from __future__ import annotations

import numpy as np

from bake import oil
from mass.assets import path


def swash(seed, w=900, h=170):
    """One dry, bristly stroke. White with grain, so the game can tint it."""
    rng = np.random.default_rng(seed)
    x = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    y = np.linspace(-1, 1, h, dtype=np.float32)[:, None]
    bend = np.interp(x[0], np.linspace(0, 1, 6), (rng.random(6) - 0.5) * 0.16)[None, :]
    v = y + bend
    hair = np.repeat(rng.random(h // 2 + 1), 2)[:h, None].astype(np.float32)
    hair = oil.blur(np.repeat(hair, 4, 1), 0.8)[:, :1]
    start = 0.015 + 0.05 * hair + 0.02 * np.abs(y)
    end = 0.985 - 0.13 * (1 - hair) ** 1.5 - 0.02 * np.abs(y)
    body = np.clip((x - start) * 60, 0, 1) * np.clip((end - x) * 45, 0, 1)
    edge = np.clip((0.90 + 0.10 * hair - np.abs(v)) * 14, 0, 1)
    dry = oil.noise((h, w), 3, seed) * 0.5 + np.repeat(oil.noise((h, w // 24 + 2), 3, seed + 1), 24, 1)[:, :w] * 0.5
    worn = np.clip((dry - 0.30 + 0.34 * (1 - x) + 0.10 * (1 - np.abs(v))) * 7, 0, 1)
    alpha = body * edge * (0.35 + 0.65 * worn)
    grain = 0.80 + 0.20 * np.clip(hair + (dry - 0.5) * 0.6, 0, 1)
    return np.repeat((grain * np.ones((1, w), np.float32))[..., None], 3, 2), alpha


def column(w=470, h=720):
    """Night-coloured paint with a ragged left edge."""
    n = oil.noise((h, w), 130, 4)[..., None]
    m = oil.noise((h, w), 60, 9)[..., None]
    c = lambda *v: np.array(v, np.float32)
    rgb = c(0.075, 0.075, 0.115) * (1 - n) + c(0.055, 0.115, 0.135) * n + c(0.055, 0.02, 0.045) * np.clip(m - 0.55, 0, 1) * 2
    out, _ = oil.paint(rgb, strokes=(44, 22), seed=5, jitter=0.045, accent=0.0, relief=0.22, fuss=0.03, aspect=3.4)
    rng = np.random.default_rng(3)
    edge = np.zeros(h, np.float32)
    at = 0
    while at < h:                                # stroke ends of uneven height and reach
        tall = int(rng.integers(5, 34))
        edge[at:at + tall] = rng.random() * (0.5 + tall / 68)
        at += tall
    edge = oil.blur(np.repeat(edge[:, None], 4, 1), 1.0)[:, 0] + 0.10 * rng.random(h).astype(np.float32)
    x = np.arange(w, dtype=np.float32)[None, :]
    cut = 6 + 34 * edge[:, None]
    alpha = np.clip((x - cut) / 7, 0, 1) * 0.93
    thin = np.clip((x - cut - 40) / 60, 0, 1)
    return out, alpha * (0.82 + 0.18 * thin)


if __name__ == "__main__":
    for i in range(4):
        oil.save(path("ui", f"swash{i}.png"), *swash(i + 1))
    oil.save(path("ui", "column.png"), *column())
