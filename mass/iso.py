"""The city camera: world metres <-> pixels of the painted city picture.

+x runs down-right on screen, +y runs down-left, +z is up. A heading is an angle
in radians from +x towards +y. bake/stage.py's iso_cam() is this same camera.
"""
from __future__ import annotations

import math

PICTURE = (6144, 3456)            # size of the painted city, in pixels
ACROSS, DOWN = 24.0, 12.0         # pixels per metre along the ground
LIFT = 24.0 * math.sqrt(2) * math.cos(math.radians(30))     # pixels per metre of height
OX, OY = 3072.0, -672.0           # where world (0, 0, 0) lands in the picture


def project(x: float, y: float, z: float = 0.0) -> tuple:
    return OX + (x - y) * ACROSS, OY + (x + y) * DOWN - z * LIFT


def unproject(px: float, py: float) -> tuple:
    """Ground point under a picture pixel."""
    u, v = (px - OX) / ACROSS, (py - OY) / DOWN
    return (u + v) / 2, (v - u) / 2


def push(kx: float, ky: float) -> tuple:
    """Screen-direction keys -> unit world direction. Two keys together run along a road."""
    x, y = kx + ky, ky - kx
    n = math.hypot(x, y)
    return (x / n, y / n) if n else (0.0, 0.0)
