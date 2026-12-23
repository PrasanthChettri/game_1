"""Which scene follows which. Scenes never import each other; they are handed what comes next."""
from __future__ import annotations

from mass import script
from mass.brawl.scene import Brawl
from mass.cinema.entry import Entry
from mass.cinema.interval import Interval, Retake
from mass.cinema.talk import Talk
from mass.cinema.title import Certificate, Title
from mass.city.scene import City
from mass.scene import FightResult, Hero, Scene


def begin() -> Scene:
    return Title(then=lambda: Certificate(then=lambda: Entry(then=street)))


def street() -> Scene:
    hero = Hero()

    def reached(goal: str):
        if goal == "stall":
            return Talk(script.BRIEFING, behind=city, then=lambda: city)
        if goal == "jeeps":
            return Talk(script.JEEPS_DONE, behind=city, then=lambda: city)
        if goal == "godown":
            return godown(city)
        return None

    city = City(hero, script.GOALS, reached)
    return city


def godown(city: City) -> Scene:
    start = city.hero.copy()
    start.health = 100.0

    def done(result: FightResult) -> Scene:
        if result.won:
            city.hero = result.hero
            return Talk(script.INTERVAL_CALL, behind=brawl[0], then=lambda: Interval(result.hero, streets=lambda: city, again=begin))
        start.stats["takes"] += 1
        return Retake(start.stats["takes"], then=take)

    def take() -> Scene:
        brawl[0] = Brawl(start.copy(), script.GODOWN, done)
        return brawl[0]

    brawl = [None]
    return take()
