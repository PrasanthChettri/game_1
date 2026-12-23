"""The seams between parts of the game. Everything on screen is a Scene."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Callable, Optional

SIZE = (1280, 720)
DT = 1 / 60


class Scene:
    """update() is called exactly 60 times a second with real seconds; draw() after it."""

    pausable = True

    def enter(self) -> None:
        """Called every time this scene becomes the current one, including after a pause or a
        Talk, so start music here but never reset the scene's state."""

    def update(self, actions, dt: float) -> Optional["Scene"]:
        """Return the scene to switch to, or None to stay."""

    def draw(self, screen) -> None:
        ...


@dataclass
class Hero:
    """What Velu carries between the city and a brawl."""
    health: float = 100.0
    mass: float = 0.0              # 0..100. Style fills it, a punch dialogue empties it.
    stats: dict = field(default_factory=lambda: {
        "launched": 0, "highest": 0.0, "borrowed": 0, "cow": 0, "takes": 1, "style": 0})

    def gain(self, amount: float) -> None:
        self.mass = max(0.0, min(100.0, self.mass + amount))

    def copy(self) -> "Hero":
        return replace(self, stats=dict(self.stats))


@dataclass(frozen=True)
class Fight:
    """What a brawl is made of. Foe kinds: 'husk', 'tank'. Boss kinds: 'kesavan'."""
    arena: str
    waves: tuple
    boss: Optional[str] = None


@dataclass
class FightResult:
    won: bool
    hero: Hero


@dataclass(frozen=True)
class Goal:
    """One step of a mission. kind 'reach' = get to `place`; 'wreck' = flatten `count` Husk jeeps."""
    name: str
    kind: str
    text: str
    place: Optional[str] = None
    count: int = 0


OnFight = Callable[[FightResult], Scene]
OnGoal = Callable[[str], Optional[Scene]]
