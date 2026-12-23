class_name Coconut
extends PaintedSprite
## A coconut, or half of one, on its way to somebody. It flies straight until it meets a person, a crate or a wall, then
## drops to the floor and is gone. `move` is the name of the blow it deals (Corridor.OWN).

const STEP := 0.12                    # metres between one look round and the next: less than anything is thick
const BODY := 0.42                    # how near the middle of a person counts as a hit
const TALL := 1.95
const SLIPS := 1.3                    # how near a dodge lets one pass: or it would catch up with somebody who dodges backwards
const FALL := 9.0

var reel: Corridor
var vel := Vector3.ZERO
var move := "coconut"
var by: Foe = null                    # who threw it, if a foe did
var at_peppu := false                 # whether it is meant for him
var missed := false                   # he has dodged this one
var spent := false
var gone := false
var clock := 0.0


static func create(in_reel: Corridor, from: Vector3, velocity: Vector3, blow := "coconut", thrower: Foe = null) -> Coconut:
	var c := Coconut.new()
	c.wear("brawl_props")
	c.play("half" if blow == "half" else "coconut", 1.6)
	c.scale = Vector3.ONE * (0.5 if blow == "half" else 0.75)
	c.reel = in_reel
	c.position = from
	c.vel = velocity
	c.move = blow
	c.by = thrower
	c.at_peppu = thrower != null
	return c


func update(dt: float) -> void:
	tick(dt)
	clock += dt
	if spent:
		_drop(dt)
		return
	if move == "return" and is_instance_valid(by) and by.can_be_hit():      # he will not get away from it
		vel = (by.position + Vector3(0, 1.2, 0) - position).normalized() * vel.length()
	var steps := maxi(1, ceili(vel.length() * dt / STEP))
	for i in steps:
		var was := position
		position += vel * dt / steps
		if _meets_somebody():
			return
		if _meets_something():
			position = was
			return
	if clock > 4:
		gone = true


func _near(who: Vector3, reach := BODY) -> bool:
	var up := position.y - who.y
	return Vector2(position.x - who.x, position.z - who.z).length() < reach and up > -0.2 and up < TALL


func _meets_somebody() -> bool:
	if at_peppu:
		var reach := SLIPS if reel.peppu.dodging() else BODY
		return not missed and _near(reel.peppu.position, reach) and reel.coconut_for_peppu(self)
	for foe in reel.foes:
		if foe.can_be_hit() and _near(foe.position):
			reel.blow(foe, move, Vector2(vel.x, vel.z).normalized())
			spend()
			return true
	return false


func _meets_something() -> bool:
	var what := reel.meets(position)
	if what.is_empty():
		return false
	reel.coconut_on_set(self, what)
	spend()
	return true


## Back to whoever threw it, faster than it came.
func turn_back() -> void:
	at_peppu = false
	move = "return"
	vel = -vel.normalized() * 18.0
	clock = 0.0


## It has done what it could, and falls.
func spend() -> void:
	spent = true
	clock = 0.0
	vel = Vector3(vel.x * -0.18, 1.8, vel.z * -0.18)


func _drop(dt: float) -> void:
	vel.y -= FALL * dt
	var next := position + Vector3(vel.x, 0, vel.z) * dt
	if Corridor.indoors(Vector2(next.x, next.z), 0.1):
		position = next
	position.y += vel.y * dt
	if position.y < 0.12 and vel.y < 0:
		position.y = 0.12
		vel = Vector3(vel.x * 0.6, vel.y * -0.4, vel.z * 0.6)
	visible = clock < 0.9 or fmod(clock, 0.12) < 0.07
	gone = clock > 1.3
