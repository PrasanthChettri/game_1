"""The fight itself, with no drawing and no sound.

Call update(actions, real seconds) 60 times a second and read `events` for what to show.
When `asks` is 'intro' or 'rage' the fight waits for a Talk; call answer() afterwards.
`over` becomes 'won' or 'lost'.
"""
import random
from types import SimpleNamespace

from mass import script
from mass.brawl import lines
from mass.brawl.boss import Kesavan
from mass.brawl.foes import STANDING, HuskBoy, Queue
from mass.brawl.moves import BOWLED, SPOKEN
from mass.brawl.space import EDGE, LENGTH, clamp, sign
from mass.brawl.speech import Speech
from mass.brawl.velu import LAST_INSTANT, Velu
from mass.slowmo import GameTime

COMBO_LASTS = 2.4                    # seconds without a hit
REST = 2.0                           # seconds between waves


class Sim:
    def __init__(self, hero, fight, seed=None):
        self.hero, self.fight = hero, fight
        self.rng = random.Random(hero.stats["takes"] if seed is None else seed)
        self.chat = random.Random(7)                      # picks words only, so that jokes never change the fight
        self.clock = GameTime()
        self.you = Velu(3.2, 0.8)
        self.foes, self.coconuts, self.shocks = [], [], []
        self.queue = Queue()
        self.boss = None
        self.speech = None
        self.combo, self.combo_left, self.best = 0, 0.0, 0
        self.perfects, self.praised = 0, False
        self.wave, self.phase, self.phase_t = -1, "rest", REST - 0.3
        self.asks, self.over = None, None
        self.last_blow = None                             # how Kesavan was beaten
        self.events = []
        self.mercy = max(0.5, 0.85 - 0.15 * (hero.stats["takes"] - 1))     # the hero cannot lose for ever

    # -- talking to the scene -------------------------------------------------------
    def tell(self, what, **facts):
        self.events.append(SimpleNamespace(what=what, **facts))

    def say(self, who, choices):
        self.tell("say", who=who, text=choices if isinstance(choices, str) else self.chat.choice(choices))

    def answer(self):
        """The Talk that `asks` wanted is over."""
        if self.asks == "intro":
            self._go("fight")
            self.boss.enter("stand", "idle")
        elif self.asks == "rage":
            self.boss.shirt_off()
        self.asks = None

    @property
    def fighting(self) -> bool:
        return self.phase == "fight" and not self.over

    # -- time -------------------------------------------------------------------------
    def update(self, actions, dt):
        if self.asks:
            return
        self.you.hear(actions)
        if self.speech:
            return self._speaking(dt)
        dt = self.clock.step(dt)
        if dt <= 0:
            return
        self._flow(dt)
        self.you.update(self, actions, dt)
        for f in self.foes:
            f.update(self, dt)
        self.foes = [f for f in self.foes if not f.gone]
        if self.fighting:
            self.queue.update(self, dt)
        for thing in self.coconuts + self.shocks:
            thing.update(self, dt)
        self.coconuts = [c for c in self.coconuts if not c.done]
        self.shocks = [s for s in self.shocks if not s.done]
        self._bowl_over()
        self._make_room()
        self.combo_left -= dt
        if self.combo_left <= 0 and not any(f.state == "air" for f in self.foes):
            self.combo = 0

    def _go(self, phase):
        self.phase, self.phase_t = phase, 0.0

    def _flow(self, dt):
        """Waves, rests, and the boss's walk on."""
        self.phase_t += dt
        if self.over:
            return
        if self.phase == "rest" and self.phase_t > REST:
            if self.wave + 1 < len(self.fight.waves):
                self._next_wave()
            elif self.fight.boss:
                self._bring_boss()
            else:
                self.over = "won"
        elif self.phase == "enter":
            if self.phase_t > 0.7 and not self.spoke:
                self.spoke = True
                self.say(self.foes[-1], script.WAVE_LINES[self.wave % len(script.WAVE_LINES)])
            if self.phase_t > 2.2:
                for f in self.foes:
                    if f.state == "enter":
                        f.linger = 0.5 + self.rng.random()
                        f.enter("stand", "idle")
                self.queue.begin(self.wave)
                self._go("fight")
        elif self.phase == "boss":
            boss = self.boss
            if boss.walk(self.boss_mark, 0.8, 2.6, dt, look=self.you.x) and self.phase_t > 1.2:
                boss.play("laugh")
                self.boss_ready += dt
                if self.boss_ready > 0.7 and self.you.fair_game:
                    self.asks = "intro"
        elif self.phase == "fight" and self.boss is None and not any(f.alive or f.state == "air" for f in self.foes):
            self._go("rest")
            self.hero.health = min(100.0, self.hero.health + 20)
            self.tell("clear", wave=self.wave)

    def _next_wave(self):
        self.wave += 1
        self.spoke = False
        self._go("enter")
        kinds, you, r = self.fight.waves[self.wave], self.you, self.rng
        lanes = [0.35, 1.25, 0.8, 0.15, 1.5]
        for i, kind in enumerate(kinds):
            side = 1 if i % 2 == 0 else -1
            if not EDGE < you.x + side * 5.5 < LENGTH - EDGE:           # no room to come on from there
                side = -side
            x = clamp(you.x + side * (6.2 + 0.7 * i), EDGE, LENGTH - EDGE)
            boy = HuskBoy(kind, x, lanes[i % 5], -side, min(1, self.wave))
            boy.goal = (clamp(you.x + side * (2.5 + 0.55 * i), EDGE, LENGTH - EDGE), lanes[i % 5])
            boy.taunts, boy.waited = i > 0, r.random()
            boy.enter("enter", "walk")
            self.foes.append(boy)
        self.tell("wave", wave=self.wave)

    def _bring_boss(self):
        self._go("boss")
        side = 1 if self.you.x < LENGTH / 2 else -1
        self.boss = Kesavan(clamp(self.you.x + side * 8.0, EDGE + 0.4, LENGTH - EDGE - 0.4), 0.8)
        self.boss_mark, self.boss_ready = self.you.x + side * 4.2, 0.0
        self.boss.enter("enter", "walk")
        self.foes = [f for f in self.foes if f.state == "down"] + [self.boss]
        self.tell("boss", x=self.boss.x)

    # -- Velu's blows -----------------------------------------------------------------
    def target(self, you, kx):
        """The foe Velu means: near, and in front unless only someone behind him is close."""
        def cost(f):
            behind = (f.x - you.x) * you.face < 0
            return abs(f.x - you.x) + 1.2 * abs(f.y - you.y) + (0.9 if behind else 0) + (0 if f.alive else 1.0)
        near = [f for f in self.foes if f.can_be_hit and abs(f.x - you.x) < 2.5 and abs(f.y - you.y) < 0.85
                and f.z < 2.6 and (not kx or (f.x - you.x) * kx > -0.2)]
        return min(near, key=cost, default=None)

    def strike(self, move) -> bool:
        """The blow lands now: hit everyone within reach. True if it met anybody."""
        you = self.you
        hit = [f for f in self.foes if f.can_be_hit and f.z < 1.55 and abs(f.y - you.y) < 0.5
               and -0.35 < (f.x - you.x) * you.face < move.reach]
        for f in hit:
            self.blow(f, move, you.face)
        return bool(hit)

    def blow(self, foe, move, way):
        """One blow meets one foe. Everything that makes a hit feel like a hit starts here."""
        was = foe.alive
        x, y, z = foe.x - way * 0.2, foe.y, (foe.z + 0.8 if foe.state == "air" else move.high)
        result = foe.take(self, move, way)
        killed = was and not foe.alive
        self.clock.freeze(move.stop * (1.5 if killed else 0.7 if result in ("shrug", "armour") else 1.0))
        if result != "armour":
            self._count()
        self.hero.gain(move.mass * (0.5 if result == "armour" else 1.0 + 0.03 * min(self.combo, 20)))
        self.tell("hit", move=move, foe=foe, x=x, y=y, z=z, way=way, result=result, killed=killed, combo=self.combo)
        if result == "shrug" and self.rng.random() < 0.35:
            self.say(foe, lines.SHRUG)
        elif foe.kind != "kesavan" and foe.state == "air":
            if result == "air" and foe.juggles % 4 == 2:
                self.say(foe, lines.JUGGLED)
            elif result == "hit" and self.rng.random() < 0.6:
                self.say(foe, script.BARK["husk_flying"])
        if killed and foe.kind != "kesavan" and not any(f.alive for f in self.foes):
            self.clock.slow(0.22, 1.1, 0.4)
            self.tell("last", x=foe.x, y=foe.y)

    def _count(self):
        self.combo += 1
        self.combo_left = COMBO_LASTS
        self.best = max(self.best, self.combo)
        for n, word in script.COMBO:
            if self.combo == n:
                self.hero.gain(6)
                self.tell("combo", word=word)

    def swat(self) -> bool:
        """Slap any coconut within reach back at Kesavan."""
        you, hit = self.you, False
        for c in self.coconuts:
            if c.slappable and abs(c.y - you.y) < 0.65 and c.z < 2.15 and -0.4 < (c.x - you.x) * you.face < 1.5:
                c.send_back(you.face)
                hit = True
                self.clock.freeze(0.09)
                self._count()
                self.hero.gain(6)
                self.tell("swat", x=c.x, y=c.y, z=c.z)
        return hit

    def _bowl_over(self):
        for a in self.foes:
            if a.state != "air" or not a.bowling or abs(a.vx) < 3 or a.z > 1.3:
                continue
            for b in self.foes:
                if b is not a and b.state in STANDING and b.kind != "kesavan" and id(b) not in a.bowled \
                        and abs(a.x - b.x) < 0.8 and abs(a.y - b.y) < 0.6:
                    a.bowled.add(id(b))
                    a.vx *= 0.85
                    self.blow(b, BOWLED, sign(a.vx))
                    self.tell("strike", x=b.x, y=b.y)

    def _make_room(self):
        """Nobody stands inside anybody else."""
        up = [f for f in (self.you, *self.foes) if f.z <= 0 and f.state not in ("air", "down", "charge", "dodge", "beaten")]
        for i, a in enumerate(up):
            for b in up[i + 1:]:
                room = 0.8 if "kesavan" in (a.kind, b.kind) else 0.62 if "velu" in (a.kind, b.kind) else 0.85
                dx = b.x - a.x
                if abs(dx) < room and abs(a.y - b.y) < 0.3:
                    push = (room - abs(dx)) / 2 * sign(dx) * 0.3
                    a.x -= push
                    b.x += push
                    a.keep_in()
                    b.keep_in()

    # -- style and the punch dialogue ----------------------------------------------------
    def admire(self):
        """Velu has begun to show off: some of them stop to watch."""
        for f in self.foes:
            if f.alive and f.state in ("stand", "approach") and f.kind != "kesavan" \
                    and abs(f.x - self.you.x) < 5 and self.rng.random() < 0.55:
                f.enter("watch", "idle")
                self.say(f, lines.FANS)
        self.tell("style", x=self.you.x, y=self.you.y)

    def pay_style(self):
        near = sum(f.alive and abs(f.x - self.you.x) < 4 for f in self.foes)
        self.hero.gain(12 + 8 * near)
        self.hero.stats["style"] += 1
        self.tell("paid", x=self.you.x, y=self.you.y, near=near)

    def speak(self):
        self.hero.gain(-100)
        self.speech = Speech(self.rng.choice(script.PUNCH_DIALOGUES))
        self.you.enter("speak", "special")
        self.tell("speech")

    def _speaking(self, dt):
        self.you.tick(dt)
        for word in self.speech.step(dt):
            self.tell("word", word=word)
        if self.speech.over:
            self.speech = None
            self.you.clock, self.you.safe = 0.0, 1.0
            self.coconuts, self.shocks = [], []
            self.tell("shockwave", x=self.you.x, y=self.you.y)
            for f in self.foes:
                if f.alive or f.state == "air":
                    self.blow(f, SPOKEN, sign(f.x - self.you.x))
            self.clock.slow(0.3, 0.7, 0.3)

    # -- blows against Velu ------------------------------------------------------------------
    def threaten(self, x, y, face, reach, damage, knock):
        """A foe's blow lands now, reaching this far in front of (x, y)."""
        def within(px, py):
            return -0.3 < (px - x) * face < reach and abs(py - y) < 0.45
        you = self.you
        if within(you.x, you.y) or you.dodging and within(*you.dodge_from):
            self.hurt(damage, face, knock)

    def hurt(self, damage, way, knock) -> bool:
        """Something reaches Velu. True if it hurt him; a dodge or his grace period saves him."""
        you = self.you
        if you.dodging:
            if you.clock < LAST_INSTANT and not self.praised:
                self.praised = True
                self.perfects += 1
                self.hero.gain(15)
                self.clock.slow(0.25, 0.9, 0.35)
                self.tell("perfect", x=you.x, y=you.y)
            return False
        if you.safe > 0 or self.over or not you.fair_game:
            return False
        self.hero.health = max(0.0, self.hero.health - damage * self.mercy)
        self.combo = 0
        self.clock.freeze(0.12 if knock else 0.07)
        you.struck(way, knock)
        self.tell("hurt", x=you.x, y=you.y, way=way, knock=knock)
        if self.boss:
            self.boss.pleased = True
        if self.hero.health <= 0:
            you.enter("beaten", "fall")
            self.over = "lost"
            self.clock.slow(0.3, 1.4, 0.4)
            self.tell("lost")
        return True

    def shove(self, boss):
        """Kesavan gets his breath back and pushes Velu off."""
        you = self.you
        if you.state in ("free", "attack", "style"):
            you.enter("hurt", "hurt")
            you.vx, you.safe = sign(you.x - boss.x) * 4.5, 0.4
            self.tell("shove", x=boss.x, y=boss.y)

    def win(self, boss, move, way):
        self.over = "won"
        self.coconuts, self.shocks = [], []
        self.last_blow = SimpleNamespace(x=boss.x, y=boss.y, move=move, way=way)
        self.tell("won", x=boss.x, y=boss.y, way=way)
