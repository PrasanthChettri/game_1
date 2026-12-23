"""Game time, separate from real time: slow motion and hit-stop."""
from __future__ import annotations


class GameTime:
    """Call step(real_dt) once per update and simulate with what it returns."""

    def __init__(self):
        self.now = 0.0             # game seconds
        self.scale = 1.0           # what the last step used
        self._stop = 0.0
        self._slows = []           # [scale, seconds left, ease-out seconds]

    def freeze(self, seconds: float) -> None:
        """Stop dead (hit-stop). Overlapping calls keep the longest."""
        self._stop = max(self._stop, seconds)

    def slow(self, scale: float, seconds: float, ease: float = 0.25) -> None:
        """Run at `scale` for `seconds` of real time, easing back over the last `ease`."""
        self._slows.append([scale, seconds, max(ease, 1e-6)])

    @property
    def slowed(self) -> bool:
        return self._stop > 0 or self.scale < 0.95

    def step(self, dt: float) -> float:
        if self._stop > 0:
            self._stop -= dt
            self.scale = 0.0
            return 0.0
        scale = 1.0
        for s in self._slows:
            left = min(1.0, s[1] / s[2])
            scale = min(scale, 1.0 - (1.0 - s[0]) * left)
            s[1] -= dt
        self._slows = [s for s in self._slows if s[1] > 0]
        self.scale = scale
        self.now += dt * scale
        return dt * scale
