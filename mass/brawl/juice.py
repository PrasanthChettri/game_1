"""Turns what happened in the simulation into noise: sparks, words, shake, sound, litter."""
import random

from mass import audio, script, ui
from mass.brawl import lines
from mass.brawl.picture import Actor
from mass.brawl.space import EDGE, GRAVITY, LENGTH, clamp
from mass.fx import Fx

HUSK = ((150, 104, 60), (110, 72, 42), (196, 150, 92), (244, 232, 206))
SPARK = (ui.CREAM, ui.GOLD, ui.ORANGE, (255, 246, 214))
CLOTH = ((236, 232, 220), (206, 200, 214), (250, 246, 236))
SMALL, BIG, HUGE = 46, 80, 112       # the only lettering sizes, so that they are all ready beforehand
SOUND = {"light1": "slap", "light2": "slap", "light3": "punch", "heavy": "heavy", "launch": "launch",
         "bowled": "thud", "coconut": "coconut", "spoken": "heavy"}


class Juice:
    def __init__(self, camera):
        self.fx, self.camera = Fx(), camera
        self.rng = random.Random(3)
        self.waves = []              # [x, y, age] of rings racing out from Velu
        self.litter = []             # [anim, x, y, z, vx, vy, vz, age, life]
        self._said, self._later = -9.0, None
        for word in script.NOISE:    # painting a word takes a while, so do it before the fight
            for size in (SMALL, BIG):
                ui.poster(word, size, ui.GOLD, ui.ORANGE)

    # -- helpers ------------------------------------------------------------------
    def noise(self, x, y, z, size=BIG, word=None, fill=ui.GOLD, low=ui.ORANGE, life=0.7):
        z = min(z, 1.85 + 0.87 * y)                                  # below the bars at the top of the screen
        self.fx.slam(word or self.rng.choice(script.NOISE), x, y, z, size, fill, low, life, tilt=self.rng.choice((-11, -7, 7, 11)))

    def scatter(self, x, y, z, n, anims=("half", "shell"), speed=4.0, up=5.0, life=1.6):
        r = self.rng
        for _ in range(n):
            self.litter.append([r.choice(anims), x, y, z, r.uniform(-speed, speed), r.uniform(-0.6, 0.6),
                                r.uniform(0.4, 1.0) * up, r.random(), life])
        del self.litter[:-40]

    def sound(self, name, x, volume=1.0):
        pan = clamp((x * 150 - self.camera.scroll - 640) / 900, -0.7, 0.7)
        audio.play(name, volume, pan)

    def update(self, dt, real_dt):
        """While time is stopped the sparks still crawl, so a freeze never looks like a crash."""
        self.fx.update(dt if dt > 0 else real_dt * 0.3, real_dt)
        if self._later and self.fx.time > self._later[0]:
            self.fx.say(self._later[1].text, self._later[1].who.mouth)
            self._later = None
        for w in self.waves:
            w[2] += real_dt
        self.waves = [w for w in self.waves if w[2] < 0.7]
        for b in self.litter:
            b[6] -= GRAVITY * 1.4 * dt
            for i in range(3):
                b[1 + i] += b[4 + i] * dt
            b[1], b[2] = clamp(b[1], 0.2, LENGTH - 0.2), clamp(b[2], 0.0, 1.6)
            if b[3] < 0.12 and b[6] < 0:
                b[3], b[6], b[4], b[5] = 0.12, -b[6] * 0.4, b[4] * 0.6, 0.0
            b[7] += dt
            b[8] -= dt
        self.litter = [b for b in self.litter if b[8] > 0]

    def actors(self):
        return [Actor("brawl_props", b[0], b[7], b[1], b[2], b[3], fade=clamp(b[8] / 0.3, 0, 1)) for b in self.litter]

    def rings(self):
        return tuple((x, y, 14 * age, age / 0.7) for x, y, age in self.waves if age > 0)

    # -- one method for each thing that can happen ------------------------------------
    def show(self, e):
        do = getattr(self, "_" + e.what, None)
        if do:
            do(e)

    def _hit(self, e):
        fx, move, z = self.fx, e.move, e.z
        self.sound(SOUND.get(move.anim, "punch"), e.x)
        if e.result in ("shrug", "armour"):
            fx.sprite("hit", e.x, e.y, z, 0.6)
            fx.bits(e.x, e.y, z, 5, HUSK, 3, 3, size=3)
            fx.shake(3, 0.12)
            self.sound("coconut", e.x, 0.6)
            if move.anim != "light1":
                self.noise(e.x, e.y, z + 0.5, SMALL, "TOINGG!", ui.CREAM, ui.TEAL, 0.5)
            return
        big = move.anim in ("heavy", "launch", "coconut", "spoken") or e.killed
        power = move.shake * (1.5 if e.killed else 1.0)
        fx.sprite("hit", e.x, e.y, z, 1.4 if big else 1.0 if move.anim == "light3" else 0.72)
        fx.bits(e.x, e.y, z, 16 if big else 8, SPARK, 9 if big else 5, 6, size=5)
        fx.bits(e.x, e.y, z, 12 if big else 4, HUSK, 6, 7, size=4)
        fx.shake(power, 0.32 if big else 0.18)
        if big:
            if move.anim not in ("spoken", "bowled"):                # those have a word of their own
                self.noise(e.x - e.way * 0.5, e.y, z + 1.0, BIG, life=0.8)
            fx.streaks(0.22)
            self.camera.kick(1.16 if e.killed else 1.10, (e.x, e.y, z), move.stop, 0.12)
            if move.anim == "heavy":
                self.camera.lean(e.way * 2.2, 0.8)
                self.sound("whoosh", e.x)
        elif move.anim == "light3" or e.combo % 3 == 2:
            self.noise(e.x, e.y, z + 0.8, SMALL, life=0.5)
        if e.killed:
            fx.flash((255, 236, 200), 0.10, 130)

    def _say(self, e):
        """Barks, thinned out so that they can be read."""
        if self.fx.time - self._said > 0.7 or e.who.kind == "kesavan" or e.text in script.WAVE_LINES:
            self._said = self.fx.time
            if e.who.state == "air":
                self._later = (self.fx.time + 0.35, e)               # let the blow be seen first
            else:
                self.fx.say(e.text, e.who.mouth)

    def _swing(self, e):
        self.sound("whoosh", e.x, 0.8 if e.move.anim in ("heavy", "launch") else 0.35)
        if e.move.anim == "heavy":
            self.fx.puff(e.x, e.y, 0.05, 3, spread=0.4, scale=0.6)

    def _dodge(self, e):
        self.sound("whoosh", e.x, 0.5)
        self.fx.puff(e.x, e.y, 0.1, 4, spread=0.4, scale=0.6)

    def _perfect(self, e):
        self.fx.slam(lines.MISSED, e.x, e.y, 2.35, BIG, ui.CREAM, ui.TEAL, 0.9, tilt=-7)
        self.fx.flash((120, 200, 200), 0.18, 110)
        self.camera.kick(1.12, (e.x, e.y, 1.1), 0.25, 0.3)
        self.sound("style", e.x)

    def _warn(self, e):
        f = e.foe
        self.fx.slam("!", f.x + f.face * 0.42, f.y, 2.1, BIG, ui.GOLD, ui.RED, 0.5, tilt=0)
        self.sound("whoosh", f.x, 0.4)

    def _hurt(self, e):
        self.sound("punch", e.x, 0.9)
        self.fx.sprite("hit", e.x, e.y, 1.3, 1.2)
        self.fx.flash((190, 30, 60), 0.2, 110)
        self.fx.shake(12 if e.knock else 6, 0.25)

    def _shove(self, e):
        self.fx.puff(e.x, e.y, 0.2, 6, spread=1.0)
        self.sound("whoosh", e.x)

    def _wall(self, e):
        """A flying man meets the end of the godown."""
        self.sound("crash", e.x)
        self.fx.shake(min(14, 5 + e.power), 0.3)
        self.noise(clamp(e.x, 1.2, LENGTH - 1.2), e.y, e.z + 1.4, SMALL)
        self.scatter(e.x, e.y, e.z + 1.0, 4, ("coconut", "half"), 4, 6)
        self.fx.bits(e.x, e.y, e.z + 1, 12, HUSK, 5, 6)

    def _thump(self, e):
        self.sound("thud", e.x, clamp(e.power / 8, 0.3, 1))
        self.fx.puff(e.x, e.y, 0.0, 6 if e.power > 4 else 3, spread=0.8, scale=0.9)
        self.fx.shake(clamp(e.power * 0.9, 2, 10), 0.2)

    def _strike(self, e):
        self.noise(e.x, e.y, 2.3, SMALL, lines.STRIKE, ui.CREAM, ui.MAGENTA)

    def _last(self, e):
        self.camera.kick(1.3, (e.x, e.y, 1.0), 0.5, 0.5)
        self.fx.notice(self.rng.choice(script.WARNINGS))
        audio.play("cheer", 0.7)

    def _combo(self, e):
        self.fx.slam(e.word, size=BIG, fill=ui.CREAM, low=ui.MAGENTA, life=1.3, tilt=5, screen=(960, 250))
        audio.play("whistle", 0.8)

    def _style(self, e):
        self.sound("style", e.x)

    def _paid(self, e):
        word = script.STUNT["fans"].format(n=e.near) if e.near > 1 else script.STUNT["style"]
        self.fx.slam(word, e.x, e.y, 2.5, BIG, ui.CREAM, ui.GOLD, 0.9, tilt=6)
        self.fx.bits(e.x, e.y, 2.0, 24, (ui.GOLD, ui.MAGENTA, ui.CREAM, ui.ORANGE), 3, 5, gravity=5)
        audio.play("cheer", 0.5 + 0.1 * e.near)

    # -- the punch dialogue -----------------------------------------------------------
    def _speech(self, e):
        audio.duck(0.25)
        audio.play("dhan")

    def _word(self, e):
        audio.play("dhan" if e.word.big else "blip", 0.9)
        if e.word.big:
            self.fx.shake(13, 0.25)

    def _shockwave(self, e):
        audio.duck(1.0)
        audio.play("boom")
        audio.play("thunder", 0.7)
        self.fx.flash((255, 246, 220), 0.3, 255)
        self.fx.shake(26, 0.7)
        self.fx.streaks(0.5)
        for i in range(12):                                          # dust racing out along the floor
            way = 1 if i % 2 else -1
            self.fx.sprite("dust", e.x + way * (0.8 + 0.25 * i), clamp(e.y + self.rng.uniform(-0.7, 0.7), 0, 1.6), 0.1,
                           self.rng.uniform(1.0, 1.7), (way * 6.0, 0, 0.6), 0.02 * i)
        self.waves = [[e.x, e.y, -0.10 * i] for i in range(3)]
        self.fx.slam(self.rng.choice(script.NOISE), size=HUGE, life=1.1, tilt=-6, screen=(640, 210))

    # -- Kesavan ------------------------------------------------------------------------
    def _boss(self, e):
        self.sound("boom", e.x, 0.6)
        self.fx.shake(8, 0.6)

    def _tell(self, e):
        f = e.foe
        self.fx.slam("!", f.x + f.face * 0.65, f.y, 2.15, BIG, ui.GOLD, ui.RED, 0.7, tilt=0)
        self.sound("whoosh", f.x, 0.6)

    def _thrown(self, e):
        self.sound("whoosh", e.x, 0.9)

    def _smash(self, e):
        self.sound("coconut", e.x)
        self.fx.bits(e.x, e.y, e.z + 0.1, 9, HUSK, 4, 4)
        self.fx.puff(e.x, e.y, e.z, 2, spread=0.4, scale=0.6)
        self.scatter(e.x, e.y, e.z + 0.15, 2, speed=2.5, up=4.0, life=1.3)

    def _swat(self, e):
        self.sound("slap", e.x)
        self.sound("coconut", e.x)
        self.fx.sprite("hit", e.x, e.y, e.z, 1.5)
        self.noise(e.x, e.y, e.z + 0.9, BIG)
        self.fx.shake(9, 0.2)
        self.fx.streaks(0.2)

    def _charge(self, e):
        self.sound("whoosh", e.foe.x)
        self.fx.shake(5, 0.8)

    def _crash(self, e):
        self.sound("crash", e.x)
        self.sound("boom", e.x, 0.7)
        self.fx.shake(20, 0.5)
        self.noise(clamp(e.x, 1.6, LENGTH - 1.6), e.y, 2.6, BIG, "DUMEEL!")
        self.scatter(clamp(e.x + e.face * 0.4, EDGE, LENGTH - EDGE), e.y, 2.4, 9, ("coconut", "coconut", "half"), 5, 5, 2.4)
        self.fx.bits(e.x, e.y, 1.6, 26, HUSK, 7, 8, size=5)
        self.fx.puff(e.x, e.y, 0.3, 8, spread=1.2, scale=1.3)

    def _dazed(self, e):
        self.sound("whistle", e.x, 0.4)

    def _stomp(self, e):
        self.sound("boom", e.x)
        self.fx.shake(17, 0.45)
        self.noise(e.x, e.y, 2.6, BIG, "GUMUK!")
        self.fx.puff(e.x, e.y, 0.0, 9, spread=1.6, scale=1.2)

    def _laugh(self, e):
        self.sound("laugh", e.x)

    def _rage(self, e):
        f = e.foe
        audio.play("rip")
        audio.play("dhan", 0.8)
        self.fx.flash((255, 220, 190), 0.25, 190)
        self.fx.shake(16, 0.9)
        self.fx.bits(f.x, f.y, 1.6, 40, CLOTH, 8, 8, gravity=6, size=9)
        self.camera.kick(1.25, (f.x, f.y, 1.3), 0.7, 0.4)
