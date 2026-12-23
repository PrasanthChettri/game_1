"""Keeping score of swagger: what each stunt is worth in mass, the combo, and the words slammed on screen."""
from __future__ import annotations

from mass import audio, script, ui

WORTH = {"launch": 3.0, "husk": 6.0, "wreck": 10.0, "cart": 3.0, "near": 3.0, "air": 6.0, "air_big": 12.0,
         "no_look": 18.0, "crate": 1.0, "dodge": 2.0}
PAUSE = {"near": 0.8, "launch": 0.35, "cart": 0.5}        # seconds before the same word is slammed again
LINK = 3.5                                                 # seconds a combo waits for the next stunt


class Stunts:
    def __init__(self, world):
        self.w = world
        self.count, self.left = 0, 0.0
        self.recent = {}

    def gain(self, amount: float) -> None:
        hero = self.w.hero
        before = hero.mass
        hero.gain(amount)
        if before < 100 <= hero.mass:
            audio.play("meter_full", 0.8)

    def score(self, kind: str, at=None, word: str = None, size: int = 52, fill=ui.GOLD, low=ui.ORANGE) -> None:
        """Bank a stunt. at is where to slam its word (script.STUNT, or the word given)."""
        self.gain(WORTH[kind] * (1 + min(self.count, 20) * 0.03))
        self.count, self.left = self.count + 1, LINK
        word = word or script.STUNT.get(kind)
        now = self.w.time.now
        if at and word and now - self.recent.get(kind, -9.0) >= PAUSE.get(kind, 0.0):
            self.recent[kind] = now
            self.w.fx.slam(word, *at, size=size, fill=fill, low=low)
        for need, cheer in script.COMBO:
            if self.count == need:
                self.w.fx.slam(cheer, screen=(640, 150), size=74, fill=ui.CREAM, low=ui.MAGENTA, life=1.3, tilt=3)
                self.w.fx.confetti(40 + need * 3)
                audio.play("cheer", 0.7)

    def style(self, fans: int, danger: bool) -> None:
        """Velu has shown off in front of so many people."""
        w = self.w
        w.hero.stats["style"] += 1
        self.gain(4 + 5 * min(fans, 7) + (12 if danger else 0))
        self.count, self.left = self.count + 1, LINK
        word = script.STUNT["fans"].format(n=fans) if fans > 1 else script.STUNT["style"]
        w.fx.slam(word, w.you.x, w.you.y, w.you.z + 2.6, size=56 + 5 * min(fans, 7), life=1.1)
        w.fx.confetti(24 + 22 * min(fans, 7))
        audio.play("style")
        if fans:
            audio.play("whistle", min(1.0, 0.3 + 0.12 * fans))

    def update(self, dt: float) -> None:
        if self.left > 0:
            self.left -= dt
            if self.left <= 0:
                self.count = 0
