class_name CorridorBot
extends Node
## Plays the corridor through the same named actions as a person. For tests, films and measuring speed.

const PATH: Array[Vector2] = [Vector2(4, 0), Vector2(17, 0), Vector2(18.5, 0), Vector2(21.5, 0),
	Vector2(38, -1.6), Vector2(43, -1.6), Vector2(51.4, 0)]

var reel: Corridor
var _next := 0
var _tapped := 0.0
var _was := Vector2.ZERO
var _aside := 0.0                     # seconds left of walking round something


func _init() -> void:
	process_physics_priority = -1                 # press before the reel listens


func _physics_process(dt: float) -> void:
	for action in ["light", "heavy", "launch", "special", "dodge", "up", "left", "right", "look_left", "look_right"]:
		Input.action_release(action)
	if reel.over or reel.speech:
		return
	_tapped -= dt
	var peppu := reel.peppu
	var foe: Foe = null
	for f in reel.foes:
		var wanted := f.can_be_hit() and (f.awake or f == reel._fresh)
		if wanted and f.at.distance_to(peppu.at) < 6 and (foe == null or f.at.distance_to(peppu.at) < foe.at.distance_to(peppu.at)):
			foe = f
	while _next < PATH.size() - 1 and peppu.at.distance_to(PATH[_next]) < 0.8:
		_next += 1
	var danger := reel.foes.any(func(f): return f.state == "attack" and f.at.distance_to(peppu.at) < Foe.REACH + 0.2 \
		and (f.atlas.contact("punch") - f.t) / f.rate < 0.16 and f.t < f.atlas.contact("punch"))
	if danger and peppu.state != "dodge" and randf() < 0.12:         # about two times in three
		Input.action_press("dodge")
		return
	var goal := foe.at if foe else PATH[_next]
	var off := angle_difference(peppu.heading, (goal - peppu.at).angle())
	if absf(off) > 0.04:
		Input.action_press("look_right" if off > 0 else "look_left", clampf(absf(off) * 5, 0.25, 1))
	var near := peppu.at.distance_to(goal)
	if absf(off) < 0.7 and near > (1.5 if foe else 0.2):
		Input.action_press("up")
		_aside = 0.6 if peppu.at.distance_to(_was) < 0.005 and peppu.state == "free" and reel.time.scale > 0 else _aside - dt
		if _aside > 0:
			var clear := -1.6 if peppu.at.x > 37 and peppu.at.x < 43 else 0.0          # past the cow, or the doorway
			Input.action_press("right" if clear > peppu.at.y else "left")
	_was = peppu.at
	if peppu.mass >= 100 and reel.foes.filter(func(f): return f.awake and f.fights).size() >= 2:
		Input.action_press("special")
	elif foe and near < 2.2 and absf(off) < 0.5 and _tapped <= 0:
		_tapped = 0.13
		Input.action_press(["light", "light", "light", "light", "heavy", "launch"].pick_random())
