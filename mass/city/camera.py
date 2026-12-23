"""Where the camera looks. It leads the way Velu is going and never leaves the painting."""
from __future__ import annotations

import math

from mass import iso
from mass.scene import SIZE


class Camera:
    def __init__(self, x: float, y: float):
        self.lead = [0.0, 0.0]
        self.cx, self.cy = self._wanted(x, y, 0.0)
        self.x = self.y = 0                      # picture pixel at the screen's top-left corner
        self._settle()

    def _wanted(self, x, y, z):
        px, py = iso.project(x, y, min(z, 7.0) * 0.6)
        return px + self.lead[0], py + self.lead[1] - 20

    def _settle(self):
        self.cx = max(SIZE[0] / 2, min(iso.PICTURE[0] - SIZE[0] / 2, self.cx))
        self.cy = max(SIZE[1] / 2, min(iso.PICTURE[1] - SIZE[1] / 2, self.cy))
        self.x, self.y = round(self.cx - SIZE[0] / 2), round(self.cy - SIZE[1] / 2)

    def follow(self, x, y, z, vx, vy, dt) -> None:
        """Drift towards a point moving at (vx, vy) metres a second."""
        want = ((vx - vy) * iso.ACROSS * 0.62, (vx + vy) * iso.DOWN * 0.78)
        k = 1 - math.exp(-2.2 * dt)
        self.lead[0] += (want[0] - self.lead[0]) * k
        self.lead[1] += (want[1] - self.lead[1]) * k
        wx, wy = self._wanted(x, y, z)
        k = 1 - math.exp(-9.0 * dt)
        self.cx += (wx - self.cx) * k
        self.cy += (wy - self.cy) * k
        self._settle()

    def cut(self, x, y) -> None:
        """Jump straight there."""
        self.lead = [0.0, 0.0]
        self.cx, self.cy = self._wanted(x, y, 0.0)
        self._settle()

    def seen(self, x, y, margin: float = 130) -> bool:
        """Is this ground point on screen, or nearly?"""
        px, py = iso.project(x, y)
        return -margin < px - self.x < SIZE[0] + margin and -margin < py - self.y < SIZE[1] + margin
