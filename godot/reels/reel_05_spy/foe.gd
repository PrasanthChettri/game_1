class_name Foe
extends PaintedSprite
## A Husk Boy in the corridor, or Fresh P, who only stands there. The rules began as the brawl's (mass/brawl/foes.py).
## There are three kinds, and each asks for a different answer: a husk walks up and swings (parry him), a thrower keeps away
## and throws coconuts (send them back, or take cover), a charger runs at Peppu and nothing stops him (dodge).
## States: stand, approach, attack, throw, rev, charge, dazed, hurt, air, down.

const RADIUS := 0.35
const GRAVITY := 8.5                  # films have less of it
const WINDUP := 0.42                  # playback speed of an attack until it lands
const COMMITS := 0.46                 # the "!" is up this long before the blow
const REACH := 1.9
const DAMAGE := 12.0
const REV := 0.75                     # seconds a charger scrapes the floor for before he runs
const CHARGE := 9.0                   # metres a second
const BREATH := 1.25                  # seconds he can run like that
const RAM := 0.95                     # how near he passes to knock somebody over
const LOOKS := {"husk": Color.WHITE, "thrower": Color(0.74, 1.0, 1.0), "charger": Color(1.0, 0.62, 0.52)}
const HEALTH := {"husk": 36.0, "thrower": 30.0, "charger": 52.0}
const ENCORES := 5                    # slaps that a man already out cold can be kept up with
const HEADROOM := 1.7                 # how high feet can get before the ceiling objects

var reel: Corridor
var kind := "husk"
var watch := []                       # headings a guard looks along in turn, until he notices Peppu; none: at Peppu
var fights := true                    # Fresh P does not
var health := 36.0
var alive := true
var awake := false
var state := "stand"
var clock := 0.0
var vel := Vector3.ZERO
var gone := false
var _goal := Vector2.ZERO
var _linger := 0.0
var _warned := false
var _bowling := false
var _bowled: Array[Foe] = []
var _bounces := 0
var _juggles := 0
var _hot := 0.0
var _daze := 0.0                      # how long this one lasts
var _dash := Vector2.ZERO
var _met := false                     # this charge has already met Peppu
var _shadow: MeshInstance3D


static func create(where: Vector2, in_reel: Corridor, what := "husk", sheet_name := "husk_eye") -> Foe:
	var f := Foe.new()
	f.kind = what
	f.health = HEALTH[what]
	f.modulate = LOOKS[what]
	f.wear(sheet_name)
	f.play("idle")
	f.reel = in_reel
	f.position = Vector3(where.x, 0, where.y)
	f.heading = PI
	f.t = reel_time(where)
	f._goal = where
	f._shadow = VaultSet.shadow(0.55)
	f.add_child(f._shadow)
	return f


static func reel_time(where: Vector2) -> float:
	return fposmod(where.x * 0.37 + where.y, 1.0)          # so that no two of them breathe together


var at: Vector2:
	get: return Vector2(position.x, position.z)
	set(v): position = Vector3(v.x, position.y, v.y)


func can_be_hit() -> bool:
	return state == "air" and (alive or _juggles < ENCORES) or alive and state not in ["air", "down"]


func busy() -> bool:
	return state in ["approach", "attack", "rev", "charge"]


## Whether a warning over his head still means something.
func busy_with_peppu() -> bool:
	return state in ["attack", "throw", "rev", "charge"]


## Whether he notices Peppu now: from far off if he is looking that way, from close by if not.
func notices() -> bool:
	var way := reel.peppu.at - at
	if reel.golden:
		return way.length() < Corridor.HEARS
	var looking := absf(angle_difference(heading, way.angle())) < 1.1
	return way.length() < (Corridor.NOTICES if looking else Corridor.FEELS) and reel.sees(at, reel.peppu.at)


func enter(next: String, show := "", speed := 1.0) -> void:
	state = next
	clock = 0.0
	_warned = false
	if show:
		play(show, speed, true)


func update(dt: float) -> void:
	tick(dt)
	clock += dt
	_hot = maxf(0.0, _hot - dt)
	var glow := Color(1, 0.12, 0.10, 0.35 if _hot > 0 else 0.0)
	if state == "rev":
		glow.a = 0.5 * clock / REV
	elif state == "dazed" and _hot <= 0:
		glow = Color(1, 0.96, 0.85, 0.12 + 0.10 * sin(clock * 16))
	set_instance_shader_parameter("flash", glow)
	call("_" + state, dt)
	_shadow.position.y = 0.015 - position.y


func _face(where: Vector2) -> void:
	heading = (where - at).angle()


## Run towards a place; true once there.
func _run(where: Vector2, speed: float, dt: float) -> bool:
	var way := where - at
	if way.length() < 0.15:
		return true
	at = reel.slide(at, way.limit_length(speed * dt), RADIUS)
	play("run", speed / 4.0)
	return false


# -- waiting politely ----------------------------------------------------------------
func _stand(dt: float) -> void:
	if not awake or not fights:
		if watch:
			heading = watch[int(clock / 2.6) % watch.size()]
		else:
			_face(reel.peppu.at)
		play("idle")
		return
	if clock > _linger:
		clock = 0.0
		_linger = randf_range(1.4, 2.6)
		var away := (at - reel.peppu.at).angle() + randf_range(-0.8, 0.8)
		_goal = reel.peppu.at + Vector2.from_angle(away) * (randf_range(5.5, 8.5) if kind == "thrower" else randf_range(2.6, 4.2))
	if _run(_goal, reel.pace * 0.8, dt) or clock > 1.2:
		play("taunt")
	_face(reel.peppu.at)


func _approach(dt: float) -> void:
	_face(reel.peppu.at)
	_run(reel.peppu.at, reel.pace, dt)
	if at.distance_to(reel.peppu.at) < 1.45:
		enter("attack", "punch", WINDUP)
	elif clock > 4.0:
		enter("stand")


func _attack(_dt: float) -> void:
	var until := (atlas.contact("punch") - t) / rate
	if until > 0.12:
		_face(reel.peppu.at)
	if until < COMMITS and not _warned:
		_warned = true
		reel.warn(self)
	if landed():
		rate = 1.0
		reel.threaten(self, DAMAGE)
	if finished():
		_linger = 0.4
		enter("stand", "idle")


func _throw(_dt: float) -> void:
	_face(reel.peppu.at)
	if not _warned:
		_warned = true
		reel.warn(self)
	if landed():
		reel.foe_throws(self)
	if finished():
		_linger = 0.3
		enter("stand", "idle")


## Stick in the air, hopping, going red: there is time to see it coming.
func _rev(_dt: float) -> void:
	_face(reel.peppu.at)
	if not _warned:
		_warned = true
		reel.warn(self, true)
	if clock > REV:
		_dash = (reel.peppu.at - at).normalized()
		_met = false
		enter("charge", "run", 2.0)


## In a line. Whatever he meets, he ends up seeing stars.
func _charge(dt: float) -> void:
	if not _met and at.distance_to(reel.peppu.at) < RAM:
		_met = true
		if reel.rammed(self):
			_linger = 0.8
			enter("stand", "idle")
			return
	if reel.is_free(at + _dash * CHARGE * dt, RADIUS):
		at += _dash * CHARGE * dt
		if clock > BREATH:
			daze(1.2)
	else:
		reel.barged(self, _dash)
		daze(2.2)


## Seeing stars: he does nothing, and whatever hits him counts double.
func daze(seconds: float) -> void:
	enter("dazed", "hurt", 0.0)
	_daze = seconds


func _dazed(_dt: float) -> void:
	t = 0.07 + 0.05 * sin(clock * 9)                     # rocking between the first two pictures of being hit
	if clock > _daze:
		_linger = 0.5
		enter("stand", "idle")


# -- being hit ------------------------------------------------------------------------
## Suffer a blow. way is the direction it came from, going outwards.
func take(move: Dictionary, way: Vector2) -> void:
	var air := state == "air"
	var counts := 1.0
	if air:
		counts = move.get("in_air", 0.5)
	elif state == "dazed":
		counts = 2.0
	awake = true
	health -= move.damage * counts
	if health <= 0:
		alive = false
	_hot = 0.1
	if alive and state in ["rev", "charge"] and (move.light or move.get("soft", false)):
		return                        # he has not even noticed
	heading = (-way).angle()
	var along: float = move.push[0]
	var up: float = move.push[1]
	if air and move.get("soft", false):               # a coconut knocks him further up
		up = 3.0
	if air and move.light:            # keep him up, an arm's length away
		var hold := (reel.peppu.at + way * 1.7 - at) * 2.5
		vel = Vector3(hold.x, maxf(0.8, 2.6 - 1.2 * position.y), hold.y)
		_bounces = 0
		_juggles += 1
		return
	if up == 0 and not (alive and fights):        # the last slap, or any slap at all for Fresh P
		along = 7.0
		up = 3.6
	if up > 0 or air:
		if not air:
			reel.stats.launched += 1
			enter("air", "tumble")
			_juggles = 0
		vel = Vector3(way.x * along, up, way.y * along)
		_bowling = move.bowls
		_bowled.clear()
		_bounces = 0
	elif state != "dazed":            # a dazed one stays dazed: that is what the parry was for
		vel = Vector3(way.x * along, 0, way.y * along) * 1.6
		enter("hurt", "hurt")


func _slide(dt: float, grip: float) -> void:
	at = reel.slide(at, Vector2(vel.x, vel.z) * dt, RADIUS)
	vel = vel.move_toward(Vector3.ZERO, grip * dt)


func _hurt(dt: float) -> void:
	_slide(dt, 9.0)
	if clock > 0.42:
		_linger = 0.5
		enter("stand", "idle")


func _air(dt: float) -> void:
	vel.y -= GRAVITY * dt
	var step := Vector2(vel.x, vel.z) * dt
	if reel.is_free(at + step, RADIUS):
		at += step
	else:
		var power := Vector2(vel.x, vel.z).length()
		vel = Vector3(vel.x * -0.5, vel.y, vel.z * -0.5)
		if power > 3:                                    # only a real crash lifts him, or he would hang there
			vel.y = maxf(vel.y, 2.0)
			reel.crashed(self, power)
	position.y += vel.y * dt
	reel.stats.highest = maxf(reel.stats.highest, position.y)
	if position.y > HEADROOM and vel.y > 0:
		vel.y *= -0.35
		reel.bonked(self)
	for other in reel.foes:
		if _bowling and other != self and other not in _bowled and other.can_be_hit() and other.state != "air" \
				and position.y < 1.3 and at.distance_to(other.at) < 0.9 and Vector2(vel.x, vel.z).length() > 3:
			_bowled.append(other)
			reel.strike_down(other, Vector2(vel.x, vel.z).normalized())
	if position.y <= 0 and vel.y < 0:
		var hard := -vel.y
		position.y = 0
		reel.thumped(self, hard)
		if hard > 4.0 and _bounces < 2:
			_bounces += 1
			vel = Vector3(vel.x * 0.7, hard * 0.4, vel.z * 0.7)
		else:
			_bowling = false
			vel = Vector3(vel.x * 0.4, 0, vel.z * 0.4)
			enter("down", "down" if "down" in SpriteAtlas.cast().sheets[atlas.name].anims else "idle")


func _down(dt: float) -> void:
	_slide(dt, 7.0)
	if alive and clock > 0.9:
		_linger = 0.4
		enter("stand", "idle")
	elif not alive and clock > 1.2:
		visible = fmod(clock, 0.12) < 0.07           # flicker away, as things did in 1993
		gone = clock > 1.8
