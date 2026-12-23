"""Side-on fights with depth: waves of foes, then the boss.

Brawl joins the parts: sim (the fight itself), juice (what a hit feels like), stage and hud (what it looks
like), punch (the punch dialogue) and finale (the last blow).
"""
from collections import deque

from mass import audio, fx, script
from mass.brawl import punch, stage
from mass.brawl.camera import Camera
from mass.brawl.finale import Finale
from mass.brawl.hud import Hud
from mass.brawl.juice import Juice
from mass.brawl.picture import snap
from mass.brawl.sim import Sim
from mass.scene import Fight, FightResult, Hero, Scene


class Brawl(Scene):
    """Calls on_done(FightResult) exactly once and returns the scene it gives."""

    def __init__(self, hero: Hero, fight: Fight, on_done):
        self.hero, self.fight, self.on_done = hero, fight, on_done
        self.sim = Sim(hero, fight)
        self.camera = Camera(self.you.x)
        self.juice = Juice(self.camera)
        self.hud = Hud(hero)
        self.finale = None
        self.picture = snap(self.sim)
        self._tape = deque(maxlen=60)
        self._full = hero.mass >= 100
        self._lost_for = self._won_for = 0.0
        self._reported = False

    @property
    def you(self):
        return self.sim.you

    @property
    def foes(self):
        return self.sim.foes

    def enter(self):
        audio.music("boss" if self.sim.boss else "brawl")

    # -- time ----------------------------------------------------------------------
    def update(self, actions, dt):
        if self._reported:
            return None
        sim, juice = self.sim, self.juice
        self.hud.hear(actions)
        sim.update(actions, dt)
        for e in sim.events:
            self._show(e)
        sim.events.clear()
        game_dt = 0.0 if sim.speech else dt * sim.clock.scale
        juice.update(game_dt, dt)
        self.camera.update(sim, dt)
        self.hud.update(sim, dt)
        extra = juice.actors()
        if self.finale:
            self.finale.tick(game_dt)
            extra += self.finale.actors()
        self.picture = snap(sim, extra, juice.rings())
        if game_dt > 0 and not self.finale:
            self._tape.append((self.picture, self.camera.scroll))
        if self.hero.mass >= 100 and not self._full:
            audio.play("meter_full")
        self._full = self.hero.mass >= 100
        if sim.asks:
            return self._talk(sim.asks)
        return self._ending(dt, game_dt)

    def _show(self, e):
        self.juice.show(e)
        if e.what == "tell":
            self.hud.advise(e.attack)
        elif e.what == "dazed":
            self.hud.advise("dazed")
        elif e.what == "speech":
            punch.prepare(self.sim.speech)
        elif e.what == "boss":
            audio.music("boss")
        elif e.what == "won":
            self.finale = Finale(self.sim, self.camera, self.juice)
            self.finale.record(self._tape)

    def _talk(self, about):
        from mass.cinema.talk import Talk          # late, so that this module never waits for the cinema

        self.sim.answer()
        self.juice.fx = self._quiet_fx()
        return Talk(script.BOSS_INTRO if about == "intro" else script.BOSS_RAGE, behind=self, then=lambda: self)

    def _quiet_fx(self):
        """No half-finished words or flashes behind a conversation."""
        fresh = fx.Fx()
        fresh.time = self.juice.fx.time
        return fresh

    def _ending(self, dt, game_dt):
        over = self.sim.over
        if self.finale:
            return self._report(True) if self.finale.update(dt, game_dt, self.picture) else None
        if over == "won":                          # a fight with no boss ends quietly
            self._won_for += dt
            if self.you.state != "win" and self._won_for > 0.3:
                self.you.enter("win", "win")
            return self._report(True) if self._won_for > 2.4 else None
        if over == "lost":
            self._lost_for += dt
            return self._report(False) if self._lost_for > 2.6 else None
        return None

    def _report(self, won):
        self._reported = True
        return self.on_done(FightResult(won, self.hero))

    # -- pictures ---------------------------------------------------------------------
    def draw(self, screen):
        effects, now = self.juice.fx, self.juice.fx.time
        if self.finale and self.finale.replaying:
            self.finale.draw_replay(screen, now)
            effects.draw_screen(screen)
            return
        shake = effects.offset
        stage.draw(screen, self.picture, self.camera, shake, now)
        if self.finale:
            self.finale.draw_light(screen, shake)
        effects.draw_world(screen, lambda x, y, z=0.0: self.camera.place(x, y, z, shake))
        stage.draw_near(screen, self.camera, shake)
        self.camera.finish(screen)
        if self.sim.speech:
            punch.draw(screen, self.sim.speech, now)
        elif self.finale:
            fx.letterbox(screen, 1.0, 58)
            self.finale.draw_card(screen)
        else:
            self.hud.draw(screen, self.sim, self.camera)
        effects.draw_screen(screen)
        if self.sim.over == "lost":
            fx.veil(screen, (30, 8, 40), int(min(1.0, self._lost_for / 1.6) * 170))
