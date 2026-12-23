"""What each of Velu's blows does. When it lands comes from the sheet's contact frame, not from here."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Move:
    anim: str
    damage: float
    push: tuple = (0.0, 0.0)         # speed given to a foe, along and up; up > 0 takes him off his feet
    stop: float = 0.05               # hit-stop, seconds
    shake: float = 4.0
    mass: float = 2.0
    reach: float = 1.6
    arm: float = 1.0                 # the distance at which the blow looks right: Velu steps to it
    high: float = 1.2                # height of the hand or foot as it lands
    light: bool = False              # tanks shrug these off, and they juggle
    bowls: bool = False              # whoever he hits flies into the others
    then: str = "light1"             # what `light` does next


LIGHT = {
    "light1": Move("light1", 6, (1.4, 0), 0.055, 4, 2.0, arm=1.1, light=True, then="light2"),
    "light2": Move("light2", 7, (1.8, 0), 0.065, 5, 2.0, arm=0.95, high=1.15, light=True, then="light3"),
    "light3": Move("light3", 12, (6.0, 3.9), 0.11, 10, 4.0, arm=1.05, high=1.3, light=True),
}
MOVES = {
    **LIGHT,
    "heavy": Move("heavy", 22, (17.0, 4.2), 0.17, 17, 6.0, 1.85, arm=1.35, high=1.05, bowls=True),
    "launch": Move("launch", 11, (0.7, 6.3), 0.13, 12, 5.0, 1.45, arm=0.75, high=1.5),
}
# Blows nobody throws by hand.
BOWLED = Move("bowled", 12, (8.0, 4.0), 0.04, 6, 5.0)
SPOKEN = Move("spoken", 64, (12.0, 7.5), 0.0, 0, 0.0, bowls=True)
COCONUT = Move("coconut", 40, (0.0, 0.0), 0.16, 16, 8.0)

SKY_HIGH = 11.5                      # upward speed of a launch on a man already in the air
