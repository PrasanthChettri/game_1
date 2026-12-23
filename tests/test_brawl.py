"""The rules of the fight. Drawing is only checked for speed, and for not changing anything."""
import time

import pytest

from mass import assets, script
from mass.actions import NOTHING, Actions
from mass.brawl.boss import Kesavan
from mass.brawl.scene import Brawl
from mass.brawl.sim import Sim
from mass.brawl.space import DEPTH, LENGTH
from mass.scene import DT, Fight, FightResult, Hero
from tools.bot import Bot


def press(*names, held=()):
    return Actions(frozenset(names) | frozenset(held), frozenset(names))


def fight(*waves, boss=None, **hero):
    """A simulation past its opening walk-on, with everyone standing."""
    sim = Sim(Hero(**hero), Fight("godown", waves, boss))
    for _ in range(60 * 20):
        if sim.fighting:
            return sim
        sim.answer()                       # stands in for the Talk before the boss
        sim.update(NOTHING, DT)
    raise AssertionError("the fight never began")


def run(sim, seconds, act=lambda s: NOTHING, until=lambda s: False):
    for _ in range(round(seconds * 60)):
        sim.update(act(sim), DT)
        if until(sim):
            return True
    return False


def alone(sim, kind="husk", at=0.9):
    """Leave one foe, standing still in front of Velu and never attacking."""
    foe = next(f for f in sim.foes if f.kind == kind)
    sim.foes[:] = [foe]
    sim.queue.wait = 1e9
    foe.x, foe.y, foe.z = sim.you.x + at, sim.you.y, 0.0
    foe.enter("stand", "idle")
    sim.you.face = 1
    return foe


def kesavan(state, gap=4.0, **hero):
    """The boss about to do one thing, with Velu in front of him."""
    sim = fight(boss="kesavan", **hero)
    boss = sim.foes[0]
    sim.you.x, sim.you.y, boss.x, boss.y = 6.0, 0.8, 6.0 + gap, 0.8
    boss.plan = [state]
    boss.rest = 0.0
    return sim, boss


# -- Velu's hands ---------------------------------------------------------------
def test_a_slap_lands_on_the_contact_frame():
    sim = fight(("husk",))
    foe = alone(sim)
    before, t = foe.health, 0.0
    sim.update(press("light"), DT)
    while foe.health == before:
        t += DT
        assert t < 1
        sim.update(NOTHING, DT)
    assert t == pytest.approx(assets.sheet("velu_brawl").contact("light1"), abs=2.1 * DT)


def test_three_presses_make_slap_backhand_kick():
    sim, seen = fight(("tank",)), []
    alone(sim, "tank")
    for i in range(90):
        sim.update(press("light") if i % 8 == 0 else NOTHING, DT)
        if sim.you.anim not in seen:
            seen.append(sim.you.anim)
    assert [a for a in seen if a.startswith("light")] == ["light1", "light2", "light3"]


def test_a_press_during_hit_stop_is_not_lost():
    sim = fight(("husk",))
    alone(sim)
    sim.update(press("light"), DT)
    assert run(sim, 1, until=lambda s: s.clock.scale == 0 and s.combo == 1)
    sim.update(press("light"), DT)
    assert run(sim, 0.5, until=lambda s: s.you.anim == "light2")


def test_heavy_sends_him_across_the_arena_and_he_bowls_others_over():
    sim = fight(("husk", "husk"))
    a, b = sim.foes
    sim.queue.wait = 1e9
    sim.you.x, sim.you.y, sim.you.face = 4.0, 0.8, 1
    a.x, a.y, b.x, b.y = 4.9, 0.8, 8.0, 0.8
    for f in (a, b):
        f.enter("stand", "idle")
        f.goal = (f.x, f.y)
    sim.update(press("heavy"), DT)
    far = [0.0]

    def flown(s):
        far[0] = max(far[0], a.x)
        return False
    run(sim, 2.5, until=flown)
    assert far[0] > 10
    assert b.health < b.full and sim.hero.stats["launched"] >= 2


def test_launch_then_slaps_keep_him_up():
    sim = fight(("husk",))
    foe = alone(sim)
    foe.health = foe.full = 1e6
    sim.update(press("launch"), DT)
    assert run(sim, 1, until=lambda s: foe.state == "air")
    n = [0]

    def slap(s):
        n[0] += 1
        return press("light") if n[0] % 7 == 0 else NOTHING
    run(sim, 0.7)
    landed = run(sim, 6, slap, until=lambda s: foe.state != "air")
    assert not landed and sim.combo > 10
    assert sim.hero.stats["highest"] > 2


def test_tank_shrugs_off_light_but_not_heavy():
    sim = fight(("tank",))
    foe = alone(sim, "tank")
    sim.update(press("light"), DT)
    run(sim, 0.4)
    assert foe.health < foe.full and foe.state == "stand"
    sim.update(press("heavy"), DT)
    assert run(sim, 1, until=lambda s: foe.state == "air")


# -- defence, style and the punch dialogue --------------------------------------
def swing_at(dodge_before):
    """A husk attacks; Velu dodges this many seconds before the blow."""
    sim = fight(("husk",))
    foe = alone(sim, at=1.0)
    foe.attack(sim)
    done = [False]

    def act(s):
        if dodge_before is not None and not done[0] and foe.state == "attack" and foe.until_blow <= dodge_before:
            done[0] = True
            return press("dodge")
        return NOTHING
    run(sim, 2.0, act)
    return sim


def test_an_undodged_attack_hurts_and_a_dodge_avoids_it():
    assert swing_at(None).hero.health < 100
    for before in (0.05, 0.15, 0.25):
        assert swing_at(before).hero.health == 100, before


def test_a_last_instant_dodge_pays_and_slows_time():
    late, early = swing_at(0.08), swing_at(0.45)
    assert late.hero.mass > early.hero.mass
    assert late.perfects == 1 and early.perfects == 0


def test_style_pays_more_near_foes_and_leaves_him_open():
    paid = []
    for near in (True, False):
        sim = fight(("husk", "husk"))
        sim.queue.wait = 1e9
        for f in sim.foes:
            f.x = sim.you.x + (2 if near else 9)
            f.goal = (f.x, f.y)
            f.enter("stand", "idle")
        before = sim.hero.mass
        sim.update(press("style"), DT)
        run(sim, 1.2)
        paid.append(sim.hero.mass - before)
    assert paid[0] > paid[1] > 0
    sim = fight(("husk",))
    foe = alone(sim, at=1.0)
    foe.attack(sim)
    run(sim, 0.3)
    sim.update(press("style"), DT)
    run(sim, 1.5)
    assert sim.hero.health < 100 and sim.hero.stats["style"] == 0


def test_punch_dialogue_empties_mass_and_hits_everyone():
    sim = fight(("husk", "tank", "husk"), mass=100.0)
    sim.queue.wait = 1e9
    before = [f.health for f in sim.foes]
    sim.update(press("special"), DT)
    assert sim.speech and sim.hero.mass == 0
    assert " ".join(w.text for w in sim.speech.words) in script.PUNCH_DIALOGUES
    assert run(sim, 8, until=lambda s: not s.speech)
    run(sim, 0.1)
    assert all(f.health < b and f.state == "air" for f, b in zip(sim.foes, before))


def test_no_punch_dialogue_without_mass():
    sim = fight(("husk",), mass=99.0)
    sim.update(press("special"), DT)
    assert sim.speech is None


# -- the gang ---------------------------------------------------------------------
@pytest.mark.parametrize("wave,most", ((0, 1), (1, 2)))
def test_they_attack_politely(wave, most):
    sim = Sim(Hero(), Fight("godown", (("husk",),) * wave + (("husk",) * 4,)))
    if wave:
        assert run(sim, 20, until=lambda s: s.fighting)
        sim.foes[0].health = 0
        sim.foes[0].alive = False
        sim.foes[0].enter("down", "down")
    assert run(sim, 20, until=lambda s: s.fighting and len(s.foes) == 4)
    top, taunts = 0, 0
    for _ in range(60 * 12):
        sim.hero.health = 100.0
        sim.update(NOTHING, DT)
        top = max(top, sum(f.state in ("approach", "attack") for f in sim.foes))
        taunts += any(f.anim == "taunt" for f in sim.foes)
    assert top == most and taunts > 60


def test_rest_between_waves_heals_twenty():
    sim = fight(("husk",), ("husk",))
    sim.hero.health = 50.0
    alone(sim).health = 1
    sim.update(press("light"), DT)
    assert run(sim, 12, until=lambda s: s.wave == 1 and s.fighting)
    assert sim.hero.health == 70


def test_nobody_leaves_the_arena():
    for seed in range(2):
        sim, bot = Sim(Hero(mass=100.0), script.GODOWN, seed), Bot(seed)
        sim.hero.stats["takes"] = 1
        shim = type("Brawl", (), {})()
        for _ in range(60 * 60):
            shim.you, shim.foes, shim.hero = sim.you, sim.foes, sim.hero
            sim.answer()
            sim.hero.health = max(sim.hero.health, 50.0)
            sim.update(bot(shim), DT)
            for f in (sim.you, *sim.foes):
                assert 0 <= f.x <= LENGTH and 0 <= f.y <= DEPTH and f.z >= -0.6, (f.kind, f.state)


# -- Coconut Kesavan -----------------------------------------------------------------
def test_a_coconut_hurts_and_a_slapped_one_goes_back():
    sim, boss = kesavan("throw")
    run(sim, 4, until=lambda s: s.hero.health < 100)
    assert sim.hero.health < 100
    sim, boss = kesavan("throw")
    full = boss.health

    def slap(s):
        near = any(c.mode == "thrown" and 0 < c.x - s.you.x < 1.9 for c in s.coconuts)
        return press("light") if near and s.you.state == "free" else NOTHING
    assert run(sim, 5, slap, until=lambda s: boss.state == "dazed")
    assert boss.health <= full - 30


def test_sidestep_a_charge_and_he_hits_the_wall():
    sim, boss = kesavan("charge")
    sim.you.x, boss.x = 11.0, 7.0

    def step_aside(s):
        return Actions(frozenset(["down"])) if boss.state == "charge" else NOTHING
    assert run(sim, 5, step_aside, until=lambda s: boss.state == "dazed")
    assert sim.hero.health == 100
    sim, boss = kesavan("charge")
    assert run(sim, 5, until=lambda s: s.hero.health < 100)


def test_stomp_sends_a_wave_and_marks_where_coconuts_fall():
    sim, boss = kesavan("stomp", gap=1.5)
    assert run(sim, 3, until=lambda s: s.shocks)
    assert any(c.mode == "falling" for c in sim.coconuts)
    assert run(sim, 1, until=lambda s: s.hero.health < 100)


def test_armour_until_he_is_dazed():
    dealt = []
    for state in ("stand", "dazed"):
        sim, boss = kesavan("stomp", gap=0.9)
        boss.rest = 1e9
        boss.enter(state, "idle")
        boss.open_for = 5.0
        full = boss.health
        sim.you.face = 1
        sim.update(press("light"), DT)
        run(sim, 0.3)
        dealt.append(full - boss.health)
    assert 0 < dealt[0] < dealt[1] / 3


def test_he_laughs_when_he_hurts_velu():
    sim, boss = kesavan("stomp", gap=1.0)
    assert run(sim, 6, until=lambda s: boss.state == "laugh")
    assert sim.hero.health < 100 and boss.open


def test_nothing_skips_the_shirt():
    sim, boss = kesavan("stomp", mass=100.0)
    boss.health = boss.full / 2 + 1
    sim.update(press("special"), DT)
    assert run(sim, 12, until=lambda s: s.asks == "rage")
    assert boss.health == boss.full / 2 and boss.alive
    sim.answer()
    assert boss.sheet == "kesavan_rage_brawl"


# -- the scene ----------------------------------------------------------------------
def play(seed, fight=script.GODOWN, act=None, limit=260, skill=0.8, **hero):
    """Play one brawl; talks are skipped. Returns the results reported and the seconds taken."""
    results = []
    brawl, bot = Brawl(Hero(**hero), fight, results.append), Bot(seed, skill)
    for tick in range(limit * 60):
        nxt = brawl.update(act(brawl) if act else bot(brawl), DT)
        if nxt is not None:
            brawl.enter()
        if results:
            for _ in range(120):
                brawl.update(NOTHING, DT)
            return results, tick / 60, brawl
    return results, limit, brawl


@pytest.mark.parametrize("seed", range(3))
def test_the_bot_finishes_the_fight(seed):
    results, seconds, _ = play(seed)
    assert len(results) == 1 and isinstance(results[0], FightResult)
    assert 20 < seconds < 240


def test_losing_is_reported_once():
    results, _, brawl = play(0, act=lambda b: NOTHING)
    assert [r.won for r in results] == [False] and results[0].hero is brawl.hero


def test_winning_is_reported_once():
    def cheat(b):
        b.hero.health = 100.0
        b.hero.mass = 100.0
        return bot(b)
    bot = Bot(1)
    results, _, brawl = play(1, act=cheat)
    assert [r.won for r in results] == [True] and results[0].hero is brawl.hero


def test_drawing_changes_nothing_and_still_works_after_the_end(screen):
    _, _, brawl = play(0, act=lambda b: NOTHING)
    you = (brawl.you.x, brawl.you.anim, brawl.you.t)
    brawl.draw(screen)
    first = screen.copy()
    brawl.draw(screen)
    assert screen.get_buffer().raw == first.get_buffer().raw
    assert you == (brawl.you.x, brawl.you.anim, brawl.you.t)


def test_speed(screen):
    brawl, bot, spent = Brawl(Hero(mass=60.0), script.GODOWN, lambda r: None), Bot(2), {"update": 0.0, "draw": 0.0}
    n = 60 * 40
    for i in range(n):
        a = bot(brawl)
        t0 = time.process_time()
        if brawl.update(a, DT) is not None:
            brawl.enter()
        t1 = time.process_time()
        if i % 6 == 0:
            brawl.draw(screen)
            spent["draw"] += time.process_time() - t1
        spent["update"] += t1 - t0
    assert spent["update"] / n < 0.002
    assert spent["draw"] / (n / 6) < 0.009
