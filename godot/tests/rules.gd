extends Node
## Every rule of the fight in reel 5, one at a time, on an empty set:
##   Godot_v4.8-stable_win64_console --headless --path godot --fixed-fps 60 res://tests/rules.tscn
## Exits 1 if any is broken.

var _reel: Corridor
var _failures := 0


func _ready() -> void:
	for rule in ["buttons_and_keys", "parry_in_time", "parry_too_late", "parry_facing_away", "parry_missed_leaves_him_open", "dodge_a_swing",
			"coconut_comes_back", "dodge_a_coconut", "coconut_hits_peppu", "charge_beats_a_parry", "charge_meets_the_wall",
			"charge_shrugs_off_coconuts", "dazed_counts_double", "extra_in_the_air", "nothing_passes_through", "low_frame_rate",
			"empty_hands", "holding_goes_on_throwing", "quiet_knockout", "guard_turned_away", "fan_after_the_bgm", "crates_are_cover",
			"heap_is_picked_up", "knockout_by_hand_pays", "knockout_pays_once", "blood_is_in_front", "blood_but_no_words", "speech_drops_coconuts"]:
		seed(1)
		await _fresh_set()
		await call(rule)
		_reel.queue_free()
		await get_tree().process_frame
	print("FAILED: %d" % _failures if _failures else "ok: every rule holds")
	Sound.hush()
	for i in 5:                                          # let the voices stop, or Godot reports them as leaks
		await get_tree().process_frame
		OS.delay_msec(50)
	get_tree().quit(1 if _failures else 0)


## The corridor with nobody in it and nothing in the way, in its grey half.
func _fresh_set() -> void:
	_reel = load("res://reels/reel_05_spy/corridor.tscn").instantiate()
	add_child(_reel)
	for foe in _reel.foes:
		foe.queue_free()
	_reel.foes.clear()
	for b in _reel._blocks.filter(func(b): return b.kind == "crate"):
		_reel._blocks.erase(b)
	_reel._told = {"fresh": true, "fresh_hit": true}
	_reel._clear = true
	_reel.peppu.at = Vector2(4, 0)
	_reel.peppu.heading = 0.0
	await _ticks(2)


func _foe(kind: String, x: float, z := 0.0) -> Foe:
	var foe := Foe.create(Vector2(x, z), _reel, kind)
	foe.awake = true
	foe._linger = 99.0                                   # stays where he is put
	foe._goal = Vector2(x, z)
	_reel._wait = 99.0
	_reel._wait_throw = 99.0
	_reel._add_foe(foe)
	return foe


func _ticks(count: int) -> void:
	for i in count:
		await get_tree().physics_frame


func _press(action: String) -> void:
	Input.action_press(action)
	await _ticks(2)
	Input.action_release(action)


func _check(holds: bool, what: String) -> void:
	if not holds:
		_failures += 1
		print("BROKEN: " + what)


## Let him swing, and press something this long before it lands.
func _swing(foe: Foe, action := "", early := 0.12) -> void:
	foe.enter("attack", "punch", Foe.WINDUP)
	while foe.state == "attack" and foe.t < foe.atlas.contact("punch"):
		if action and (foe.atlas.contact("punch") - foe.t) / foe.rate <= early:
			Input.action_press(action)
		await _ticks(1)
	Input.action_release(action if action else "parry")
	await _ticks(10)


func buttons_and_keys() -> void:
	var wanted := {MOUSE_BUTTON_LEFT: "throw", MOUSE_BUTTON_RIGHT: "parry", KEY_E: "light", KEY_Q: "heavy", KEY_R: "launch",
		KEY_SPACE: "dodge", KEY_F: "special"}
	for button: int in wanted:
		for down in [true, false]:
			var e: InputEvent
			if button in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT]:
				e = InputEventMouseButton.new()
				e.button_index = button
			else:
				e = InputEventKey.new()
				e.physical_keycode = button
			e.pressed = down
			Input.parse_input_event(e)
			Input.flush_buffered_events()
			for action: String in wanted.values():
				_check(Input.is_action_pressed(action) == (down and action == wanted[button]), "%s only does %s" % [button, wanted[button]])


func parry_in_time() -> void:
	var foe := _foe("husk", 5.4)
	var had := _reel.peppu.coconuts
	await _swing(foe, "parry")
	_check(foe.state == "dazed" and _reel.peppu.health == 100, "a parry in time dazes him and costs nothing")
	_check(_reel.peppu.mass > 0 and _reel.peppu.coconuts == had + 1, "a parry pays in mass and a coconut")


func parry_too_late() -> void:
	var foe := _foe("husk", 5.4)
	await _swing(foe, "parry", 0.45)                     # long before the blow: the parry is over when it comes
	_check(_reel.peppu.health < 100 and foe.state != "dazed", "a parry pressed far too early does nothing")


func parry_facing_away() -> void:
	var foe := _foe("husk", 5.4)
	_reel.peppu.heading = PI
	await _swing(foe, "parry")
	_check(_reel.peppu.health < 100, "a parry does not cover his back")


func parry_missed_leaves_him_open() -> void:
	await _press("parry")
	await _ticks(17)
	_check(_reel.peppu.state == "parry" and not _reel.peppu.parrying(Vector2(6, 0)), "a parry that met nothing leaves him open")
	await _ticks(25)
	_check(_reel.peppu.state == "free", "and then it is over")


func dodge_a_swing() -> void:
	var foe := _foe("husk", 5.4)
	await _swing(foe, "dodge")
	_check(_reel.peppu.health == 100 and _reel.stats.perfect == 1, "a dodge in the last instant is a perfect one")


func coconut_comes_back() -> void:
	var foe := _foe("thrower", 10)
	_reel.foe_throws(foe)
	while _reel.coconuts and _reel.coconuts[0].position.x > 5.2:
		await _ticks(1)
	await _press("parry")
	await _ticks(60)
	_check(_reel.stats.parried == 1 and _reel.peppu.health == 100 and not (is_instance_valid(foe) and foe.alive),
		"a parried coconut knocks out whoever threw it")


func dodge_a_coconut() -> void:
	var foe := _foe("thrower", 10)
	_reel.foe_throws(foe)
	while _reel.coconuts and _reel.coconuts[0].position.x > 5.2:
		await _ticks(1)
	await _press("dodge")
	await _ticks(60)
	_check(_reel.peppu.health == 100, "a dodge goes through a coconut")


func coconut_hits_peppu() -> void:
	var foe := _foe("thrower", 10)
	_reel.foe_throws(foe)
	await _ticks(80)
	_check(_reel.peppu.health < 100 and foe.alive, "a coconut hurts somebody who only stands there")


func charge_beats_a_parry() -> void:
	var foe := _foe("charger", 9)
	foe.enter("rev", "taunt")
	while foe.state == "rev" or foe.state == "charge" and foe.at.x > 6.4:
		await _ticks(1)
	await _press("parry")
	await _ticks(30)
	_check(_reel.peppu.health < 100 and _reel.stats.parried == 0, "a charge cannot be parried")


func charge_meets_the_wall() -> void:
	var foe := _foe("charger", 8)
	foe.enter("rev", "taunt")
	while foe.state == "rev" or foe.state == "charge" and foe.at.x > 5.6:
		await _ticks(1)
	Input.action_press("right")
	await _press("dodge")
	Input.action_release("right")
	await _ticks(40)
	_check(_reel.peppu.health == 100 and foe.state == "dazed" and foe.at.x < 1.0, "dodge a charge and he meets the wall, dazed")


func charge_shrugs_off_coconuts() -> void:
	var foe := _foe("charger", 9)
	foe.enter("rev", "taunt")
	_reel.blow(foe, "coconut", Vector2.RIGHT)
	_check(foe.state == "rev" and foe.health < Foe.HEALTH.charger, "a coconut hurts a charger but does not stop him")
	_reel.blow(foe, "heavy", Vector2.RIGHT)
	_check(foe.state == "air", "the heavy slap does")


func dazed_counts_double() -> void:
	var one := _foe("husk", 6)
	var other := _foe("husk", 8)
	other.daze(2)
	_reel.blow(one, "light1", Vector2.RIGHT)
	_reel.blow(other, "light1", Vector2.RIGHT)
	_check(is_equal_approx((36 - other.health), (36 - one.health) * 2) and other.state == "dazed", "whatever hits a dazed foe counts double")


func extra_in_the_air() -> void:
	var foe := _foe("charger", 7)
	_reel.blow(foe, "launch", Vector2.RIGHT)
	await _ticks(20)
	var had := foe.health
	_reel.blow(foe, "coconut", Vector2.RIGHT)
	_check(foe.state == "air" and is_equal_approx(had - foe.health, 27), "a coconut counts extra against somebody in the air")


func _fly(at: Vector3, vel: Vector3, dt: float) -> Coconut:
	var c := Coconut.create(_reel, at, vel)
	_reel._launch(c)
	for i in int(1.0 / dt):
		if not c.spent:
			c.update(dt)
	return c


func nothing_passes_through() -> void:
	_check(_fly(Vector3(4, 1.3, 0), Vector3(0, 0, 21), 1 / 60.0).position.z < 2.4, "no coconut goes through a wall")
	_check(_fly(Vector3(15, 1.3, 1.8), Vector3(21, 0, 0), 1 / 60.0).position.x < 20, "nor beside the doorway")
	_check(_fly(Vector3(15, 1.3, 0), Vector3(21, 0, 0), 1 / 60.0).position.x < 20, "nor through the shut door")


func low_frame_rate() -> void:
	var foe := _foe("husk", 9)
	_fly(Vector3(4, 1.3, 0), Vector3(21, 0, 0), 1 / 10.0)
	_check(foe.health < 36, "a fast coconut finds a man even at ten steps a second")


func empty_hands() -> void:
	_reel.peppu.coconuts = 0
	await _press("throw")
	await _ticks(5)
	_check(_reel.stats.thrown == 0 and _reel.peppu.coconuts == 0, "nothing is thrown when there is nothing to throw")


func holding_goes_on_throwing() -> void:
	Input.action_press("throw")
	await _ticks(60)
	Input.action_release("throw")
	_check(_reel.stats.thrown == 3 and _reel.peppu.coconuts == 0, "holding the button throws until he has none (threw %d)" % _reel.stats.thrown)


func quiet_knockout() -> void:
	var guard := _foe("husk", 9)
	var next := _foe("husk", 14)
	for foe: Foe in [guard, next]:
		foe.awake = false
		foe.watch = [0.0]
		foe.heading = 0.0
	await _press("throw")
	await _ticks(30)
	_check(not (is_instance_valid(guard) and guard.alive), "one coconut is enough for a guard who has not noticed")
	_check(not next.awake, "and the next one still has not")


func guard_turned_away() -> void:
	var guard := _foe("husk", 6.5)
	guard.awake = false
	guard.watch = [0.0]
	guard.heading = 0.0
	await _ticks(5)
	_check(not guard.awake, "a guard does not see behind him")
	guard.watch = [PI]
	await _ticks(5)
	_check(guard.awake, "but he sees in front of him")


func fan_after_the_bgm() -> void:
	_reel.golden = true
	var had := _reel.peppu.coconuts
	await _press("throw")
	_check(_reel.coconuts.size() == 5 and _reel.peppu.coconuts == had - 1, "with the BGM one throw is five half shells")


func crates_are_cover() -> void:
	var pile := []
	for i in 2:
		pile.append(VaultSet.crate())
		pile[i].position = Vector3(6, i, 0)
		_reel._film.add_child(pile[i])
	_reel._block(Rect2(5.5, -0.5, 1, 1), "crate", 2, pile)
	var foe := _foe("thrower", 11)
	_check(not _reel.sees(foe.at, _reel.peppu.at), "two crates hide him")
	_reel.foe_throws(foe)
	await _ticks(70)
	_check(_reel.peppu.health == 100 and pile.size() == 2, "and stop one coconut")
	_reel.foe_throws(foe)
	await _ticks(70)
	_check(_reel.peppu.health == 100 and pile.size() == 1 and _reel.sees(foe.at, _reel.peppu.at), "the second breaks the top one")


func heap_is_picked_up() -> void:
	_reel._heap(Vector2(5.5, 0))
	var had := _reel.peppu.coconuts
	Input.action_press("up")
	await _ticks(30)
	Input.action_release("up")
	_check(_reel.peppu.coconuts == had + 3 and _reel._heaps.is_empty(), "coconuts on the floor are picked up")
	_reel.peppu.pocket(99)
	_check(_reel.peppu.coconuts == Peppu.POCKETS, "but only so many")


func knockout_by_hand_pays() -> void:
	var foe := _foe("husk", 5.3)
	foe.health = 1
	var had := _reel.peppu.coconuts
	await _press("light")
	await _ticks(20)
	_check(not foe.alive and _reel.peppu.coconuts == had + 1, "a knockout by hand gives a coconut")


func knockout_pays_once() -> void:
	var foe := _foe("husk", 5.3)
	foe.health = 1
	await _press("light")
	await _ticks(20)
	var had := _reel.peppu.coconuts
	for i in 3:                                          # he is beaten, but still in the air and in reach
		foe.position = Vector3(5.3, 1.0, 0)
		foe.vel = Vector3.ZERO
		_reel.strike("heavy")
	_check(foe.state == "air" and _reel.peppu.coconuts == had, "a man who is already beaten has no more coconuts to give")


## Sprites are drawn nearer than they stand (painted_sprite.gdshader), and blood must be nearer still.
func blood_is_in_front() -> void:
	for x: float in [5.3, 9.0, 16.0]:
		var foe := _foe("husk", x)
		_reel.blow(foe, "light1", Vector2.RIGHT)
		var eye := _reel.peppu.camera.global_position
		var burst: Node3D = _reel.blood._bursts[-1].node
		var chest := foe.position + Vector3(0, 1.3, 0)
		var pull: float = 0.6
		_check(eye.distance_to(burst.global_position) < eye.distance_to(chest) - minf(pull, eye.distance_to(chest) * 0.5),
			"blood shows in front of a man %.0f metres away" % (x - 4))


func blood_but_no_words() -> void:
	var foe := _foe("husk", 5.4)
	_reel.blow(foe, "heavy", Vector2.RIGHT)
	await _ticks(70)
	_check(_reel.blood.splats() > 3, "a blow leaves blood on the set")
	_reel._slap_the_cow()
	_check(_reel._hud._slams.is_empty() and _reel._hud._barks.is_empty(), "and nothing written on the screen, by the cow either")


func speech_drops_coconuts() -> void:
	var foe := _foe("thrower", 10)
	_reel.foe_throws(foe)
	_reel.peppu.mass = 100
	await _press("special")
	while _reel.speech:
		await _ticks(1)
	await _ticks(60)
	_check(_reel.peppu.health == 100 and not (is_instance_valid(foe) and foe.alive), "a punch dialogue stops what is in the air")
