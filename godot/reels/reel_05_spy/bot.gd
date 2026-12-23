class_name CorridorBot
extends Node
## Plays the corridor through the same named actions as a person. For tests, films and measuring speed.
## It reacts late, and sometimes not at all, about as often as a person who has played for an hour.

const PATH: Array[Vector2] = [Vector2(4, 0), Vector2(17, 0), Vector2(18.5, 0), Vector2(21.5, 0),
	Vector2(38, -0.8), Vector2(42.5, -1.2), Vector2(51.4, 0)]
const ACTIONS := ["light", "heavy", "launch", "special", "dodge", "parry", "throw", "up", "down", "left", "right", "look_left", "look_right"]

var reel: Corridor
var only_slaps := false               # walks up and slaps, and knows nothing else
var _next := 0
var _tapped := 0.0
var _was := Vector2.ZERO
var _aside := 0.0                     # seconds left of walking round something
var _meant := {}                      # attack -> what it has decided to do about it


func _init() -> void:
	process_physics_priority = -1                 # press before the reel listens


func _physics_process(dt: float) -> void:
	for action: String in ACTIONS:
		Input.action_release(action)
	if reel.over or reel.speech:
		return
	_tapped -= dt
	if not only_slaps and reel.peppu.state != "dodge" and _defend():
		return
	var peppu := reel.peppu
	var foe: Foe = null
	for f in reel.foes:
		var wanted := f.can_be_hit() and (f.awake or f == reel._fresh or f.at.distance_to(peppu.at) < 9) and reel.sees(peppu.at, f.at)
		if wanted and f.at.distance_to(peppu.at) < 11 and (foe == null or f.at.distance_to(peppu.at) < foe.at.distance_to(peppu.at)):
			foe = f
	while _next < PATH.size() - 1 and (peppu.at.distance_to(PATH[_next]) < 0.8 or reel.golden and PATH[_next].x < peppu.at.x):
		_next += 1
	var goal := foe.at if foe else PATH[_next]
	var off := angle_difference(peppu.heading, (goal - peppu.at).angle())
	if absf(off) > 0.02:
		Input.action_press("look_right" if off > 0 else "look_left", clampf(absf(off) * 5, 0.2, 1))
	var near := peppu.at.distance_to(goal)
	if absf(off) < 0.7 and near > (1.5 if foe else 0.2):
		Input.action_press("up")
		_aside = 0.6 if peppu.at.distance_to(_was) < 0.005 and peppu.state == "free" and reel.time.scale > 0 else _aside - dt
		if _aside > 0:
			var clear := -1.4 if peppu.at.x > 37 and peppu.at.x < 43 else 0.0          # past the cow, or the doorway
			Input.action_press("right" if clear > peppu.at.y else "left")
	_was = peppu.at
	if only_slaps:
		if foe and near < 2.2 and absf(off) < 0.5 and _tapped <= 0:
			_tapped = 0.13
			Input.action_press("light")
	elif peppu.mass >= 100 and reel.foes.filter(func(f): return f.awake and f.fights).size() >= 2:
		Input.action_press("special")
	elif foe and near < 2.2 and absf(off) < 0.5 and _tapped <= 0:
		_tapped = 0.13
		Input.action_press(["light", "light", "light", "light", "heavy", "launch"].pick_random())
	elif foe and near > 2.4 and peppu.coconuts > 0 and _tapped <= 0 and reel.aimed():
		_tapped = randf_range(0.35, 0.7)
		Input.action_press("throw")


## Parry what can be parried, step aside from what cannot, and get some of it wrong. True if it is doing so now.
func _defend() -> bool:
	var peppu := reel.peppu
	for foe in reel.foes:
		if foe.state == "attack" and foe.at.distance_to(peppu.at) < Foe.REACH + 0.2:
			var left := (foe.atlas.contact("punch") - foe.t) / foe.rate
			if left > 0 and left < 0.15 and _decide(foe, foe.at):
				return true
		elif foe.state == "charge" and not foe._met and foe.at.distance_to(peppu.at) < 2.6:
			if _decide(foe, foe.at, false):
				return true
	for c in reel.coconuts:
		if c.at_peppu and not c.missed and not c.spent and Vector2(c.position.x, c.position.z).distance_to(peppu.at) < 1.6:
			if _decide(c, Vector2(c.position.x, c.position.z)):
				return true
	return false


func _decide(what: Object, from: Vector2, can_parry := true) -> bool:
	if _meant.has(what):
		return false
	var facing := absf(angle_difference(reel.peppu.heading, (from - reel.peppu.at).angle())) < 0.9
	_meant[what] = true
	get_tree().create_timer(1.0).timeout.connect(func(): _meant.erase(what))
	var luck := randf()
	if luck < 0.3:
		return false
	if can_parry and facing and luck < 0.8:
		Input.action_press("parry")
	else:
		Input.action_press("right" if randf() < 0.5 else "left")
		Input.action_press("dodge")
	return true
