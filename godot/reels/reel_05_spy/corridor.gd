class_name Corridor
extends Node
## Phase 1 proof of concept: GoldenEye turning into Doom in one corridor. Peppu sneaks up a grey, silent vault with a few
## coconuts, slaps Fresh P, takes back his BGM, and the film becomes fast, golden and loud.
## This script is the referee: where people can stand, whose turn it is, what a blow does, what happens next.

const FILM := Vector2(426, 240)       # what the camera shoots on; the hud is drawn over it at full size
const ROOMS: Array[Rect2] = [Rect2(0, -2.4, 20, 4.8), Rect2(18.5, -1.2, 3, 2.4), Rect2(20, -4, 32, 8)]
const SNEAK := 3.0                    # Peppu's metres a second before the BGM, and after
const RUSH := 6.0
const NOTICES := 6.5                  # how far a guard sees, and how far he feels somebody behind him
const FEELS := 1.3
const HEARS := 12.0                   # how far anybody hears the BGM
const CAST := [                       # kind, x, z, and for guards the ways they look in turn
	["husk", 7.5, 0.8, [0.0]], ["husk", 11.8, -0.9, [PI, 0.0]], ["thrower", 15.2, 0.9, [PI]],
	["husk", 26, -0.6], ["husk", 28, 1.8], ["husk", 30, -2.5], ["thrower", 32.5, 0.0], ["thrower", 31, -3.2],
	["charger", 36, 0.4], ["husk", 37, 2.4], ["charger", 38, -2.6], ["thrower", 39, 2.2],
	["charger", 45, 1.0], ["husk", 44, -2.2], ["husk", 46, 0.0], ["thrower", 48, -2.0], ["thrower", 48, 2.6]]
const CRATES := [                     # x, z, how many on top of each other: two are cover
	[5.0, -1.8, 1], [9.6, 1.8, 2], [13.4, -1.8, 2], [24.0, 3.4, 1], [25.0, -1.9, 2], [30.8, 2.0, 2],
	[33.0, 3.4, 1], [35.0, -2.0, 2], [39.5, -3.4, 1], [42.8, 2.0, 2], [44.5, 3.4, 1], [47.0, -3.4, 1]]
const COW := Vector2(40.5, 0.6)
const HEAP := 3                       # coconuts under every crate
const FAN := [-0.12, -0.06, 0.0, 0.06, 0.12]         # radians: how five half shells spread
## Blows that the brawl does not have. soft: does not stop a charge. in_air: what it counts for against somebody flying.
const OWN := {
	"coconut": {"damage": 18.0, "push": [2.6, 0.0], "stop": 0.05, "shake": 4.0, "mass": 3.0, "light": false, "bowls": false, "soft": true, "in_air": 1.5},
	"half": {"damage": 7.0, "push": [2.2, 0.0], "stop": 0.03, "shake": 5.0, "mass": 1.0, "light": false, "bowls": false, "soft": true, "in_air": 1.5},
	"return": {"damage": 60.0, "push": [9.0, 4.5], "stop": 0.12, "shake": 10.0, "mass": 6.0, "light": false, "bowls": true},
	"bowled": {"damage": 12.0, "push": [8.0, 4.0], "stop": 0.0, "shake": 0.0, "mass": 5.0, "light": false, "bowls": false}}
const WALL := {"kind": "wall"}

static var takes := 1

var peppu := Peppu.new()
var foes: Array[Foe] = []
var coconuts: Array[Coconut] = []
var blood := Blood.new()
var stats := {"launched": 0, "highest": 0.0, "cow": 0, "perfect": 0, "spoken": 0, "parried": 0, "thrown": 0, "hits": 0, "hurt": 0.0}
var time := GameTime.new()
var speech: Speech
var golden := false                   # the BGM is back
var pace := 3.0                       # how fast Husk Boys run
var dodged := false                   # this dodge has been praised already
var paused := false
var over := ""                        # "", "won" or "lost"
var over_for := 0.0
var age := 0.0

var _set := VaultSet.new()
var _hud := CorridorHud.new()
var _screen := TextureRect.new()
var _film := SubViewport.new()
var _blocks: Array[Dictionary] = []   # {rect, tall, kind, nodes, knocks}: kind is crate, cow, door or shutter
var _heaps: Array[Node3D] = []        # coconuts on the floor, for whoever walks over them
var _fresh: Foe
var _wait := 1.2                      # seconds until the next Husk Boy may have his turn, and the next thrower
var _wait_throw := 0.6
var _clear := false
var _told := {}
var _sheets := [SpriteAtlas.sheet("fx"), SpriteAtlas.sheet("husk_eye"), SpriteAtlas.sheet("brawl_props")]      # kept in memory between one use and the next


func _ready() -> void:
	_film.size = Vector2i(FILM)
	_film.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(_film)
	_screen.texture = _film.get_texture()
	_screen.set_anchors_preset(Control.PRESET_FULL_RECT)
	_screen.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_screen.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_screen.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_screen.material = ShaderMaterial.new()
	(_screen.material as ShaderMaterial).shader = load("res://shaders/grade_toggle.gdshader")
	add_child(_screen)
	_hud.reel = self
	add_child(_hud)
	_film.add_child(_set)
	peppu.reel = self
	peppu.at = Vector2(1.2, 0)
	peppu.speed = SNEAK
	_film.add_child(peppu)
	var glove := CanvasLayer.new()
	var hands := Hands.new()
	hands.peppu = peppu
	glove.add_child(hands)
	_film.add_child(glove)
	_film.add_child(blood)
	for c in CRATES:
		var pile := []
		for i in c[2]:
			var crate := VaultSet.crate()
			crate.position = Vector3(c[0], i, c[1])
			crate.rotation.y = 0.12 * i
			_film.add_child(crate)
			pile.append(crate)
		_block(Rect2(c[0] - 0.5, c[1] - 0.5, 1, 1), "crate", c[2], pile)
	for who in CAST:
		var foe := Foe.create(Vector2(who[1], who[2]), self, who[0])
		if who.size() > 3:
			foe.watch = who[3]
			foe.heading = who[3][0]
		_add_foe(foe)
	_fresh = Foe.create(Vector2(17.3, 0), self, "husk", "velu_eye")
	_fresh.fights = false
	_fresh.health = 1
	_fresh.modulate = Color(0.80, 0.84, 0.94)             # the cheap, realistic one
	_add_foe(_fresh)
	var cow := PaintedSprite.make("cow_eye", "idle")
	cow.position = Vector3(COW.x, 0, COW.y)
	cow.heading = PI * 0.6
	cow.add_child(VaultSet.shadow(1.1))
	_film.add_child(cow)
	_block(Rect2(COW - Vector2(0.9, 0.7), Vector2(1.8, 1.4)), "cow", 1.5, [cow])
	_block(Rect2(19.8, -1.2, 0.4, 2.4), "door", 9)
	_block(Rect2(51.2, -4, 1, 8), "shutter", 9)
	_hud.radio(CorridorLines.START)
	Sound.duck(1.0)                                          # the last take may have ended quietly
	Sound.music("")
	Sound.play("wind", 0.5)
	if DisplayServer.get_name() != "headless":
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	if "bot" in OS.get_cmdline_user_args():
		rehearse()


## Let the bot play. Used by tools/film.tscn, tests/playthrough.gd and `-- bot`.
func rehearse(only_slaps := false) -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var bot := CorridorBot.new()
	bot.only_slaps = only_slaps
	bot.reel = self
	add_child(bot)


func _add_foe(foe: Foe) -> void:
	foes.append(foe)
	_film.add_child(foe)


func _block(rect: Rect2, kind: String, tall: float, nodes := []) -> void:
	_blocks.append({"rect": rect, "kind": kind, "tall": tall, "nodes": nodes, "knocks": 0})


func _unblock(kind: String) -> void:
	_blocks = _blocks.filter(func(b): return b.kind != kind)


func _input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED and not paused and not over:
		peppu.heading += event.relative.x * Peppu.MOUSE
	elif event.is_action_pressed("pause") and not over:
		paused = not paused
		Sound.duck(0.25 if paused else 1.0)
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE if paused else Input.MOUSE_MODE_CAPTURED


# -- where people can stand, and coconuts fly ----------------------------------------------------------
static func indoors(at: Vector2, radius: float) -> bool:
	return ROOMS.any(func(room): return room.grow(-radius).has_point(at))


## What a coconut at this place is touching: a block, WALL for the building itself, or nothing (empty).
func meets(at: Vector3) -> Dictionary:
	var flat := Vector2(at.x, at.z)
	if at.y < 0.08 or at.y > VaultSet.HIGH - 0.1 or not indoors(flat, 0.08):
		return WALL
	for b in _blocks:
		if at.y < b.tall and b.rect.grow(0.05).has_point(flat):
			return b
	return {}


## Whether somebody standing at one place can see, or throw at, somebody standing at the other.
func sees(from: Vector2, to: Vector2) -> bool:
	var steps := ceili(from.distance_to(to) / 0.2)
	for i in range(1, steps):
		var at := from.lerp(to, float(i) / steps)
		if meets(Vector3(at.x, 1.3, at.y)):
			return false
	return true


func is_free(at: Vector2, radius: float) -> bool:
	if not indoors(at, radius):
		return false
	return not _blocks.any(func(b): return b.rect.grow(radius).has_point(at))


## Where a step ends up, sliding along whatever is in the way.
func slide(at: Vector2, step: Vector2, radius: float) -> Vector2:
	if is_free(at + step, radius):
		return at + step
	if is_free(at + Vector2(step.x, 0), radius):
		return at + Vector2(step.x, 0)
	if is_free(at + Vector2(0, step.y), radius):
		return at + Vector2(0, step.y)
	return at


## A place in the film -> a place on the 1280 x 720 screen; infinite when it is behind the camera.
func on_screen(where: Vector3) -> Vector2:
	if peppu.camera.is_position_behind(where):
		return Vector2.INF
	return peppu.camera.unproject_position(where) * CorridorHud.SIZE / FILM


# -- one tick ---------------------------------------------------------------------------------------
func _physics_process(real: float) -> void:
	if paused:
		return
	if over:
		over_for += real
		if over_for > 0.8 and Input.is_action_just_pressed("confirm"):
			takes = takes + 1 if over == "lost" else 1
			get_tree().reload_current_scene()
			return
	else:
		age += real
		peppu.hear(real)
	if speech:
		_speaking(real)
		peppu.look(real)
		return
	var dt := time.step(real)
	if dt > 0:
		if not over:
			peppu.update(dt)
		for foe in foes:
			foe.update(dt)
		for foe in foes:
			if foe.gone:
				foe.queue_free()
		foes = foes.filter(func(f): return not f.gone)
		for c in coconuts:
			c.update(dt)
			if c.gone:
				c.queue_free()
		coconuts = coconuts.filter(func(c): return not c.gone)
		blood.update(dt)
		if not over:
			_pick_up()
			_turns(dt)
			_make_room()
			_story()
	peppu.look(real)


## Whose turn it is to attack. One by one, because that is how it is done; three once the BGM is on. Throwers have turns of
## their own, so that there can be a coconut in the air while somebody else swings.
func _turns(dt: float) -> void:
	for foe in foes:
		if foe.fights and not foe.awake and foe.notices():
			foe.awake = true
			foe.enter("stand")
	_wait -= dt
	_wait_throw -= dt
	var ready_ones := foes.filter(func(f): return f.awake and f.fights and f.state == "stand" and f.clock > 0.15)
	ready_ones.sort_custom(func(a, b): return a.at.distance_to(peppu.at) < b.at.distance_to(peppu.at))
	var busy := foes.filter(func(f): return f.busy()).size()
	if _wait <= 0 and busy < (3 if golden else 1):
		for foe in ready_ones:
			if foe.kind == "thrower":
				continue
			var runs: bool = foe.kind == "charger" and foe.at.distance_to(peppu.at) > 2.5 and sees(foe.at, peppu.at)
			foe.enter("rev" if runs else "approach", "taunt" if runs else "", 1.8)
			_wait = randf_range(0.2, 0.55) if golden else randf_range(0.7, 1.2)
			if randf() < 0.5:
				_hud.bark(CorridorLines.TURN.pick_random(), foe)
			break
	var throwing := foes.filter(func(f): return f.state == "throw").size()
	if _wait_throw <= 0 and throwing < (2 if golden else 1):
		for foe in ready_ones:
			if foe.kind == "thrower" and foe.at.distance_to(peppu.at) < 13 and sees(foe.at, peppu.at):
				foe.enter("throw", "throw")
				_wait_throw = randf_range(0.35, 0.8) if golden else randf_range(1.2, 1.8)
				break


func _make_room() -> void:
	var up := foes.filter(func(f): return f.state not in ["air", "down", "charge"])
	for i in up.size():
		for other in up.slice(i + 1):
			var gap: Vector2 = other.at - up[i].at
			if gap.length() < 0.8:
				var push: Vector2 = (gap.normalized() if gap else Vector2.RIGHT) * (0.8 - gap.length()) * 0.15
				up[i].at = slide(up[i].at, -push, Foe.RADIUS)
				other.at = slide(other.at, push, Foe.RADIUS)
		var near: Vector2 = up[i].at - peppu.at
		if near.length() < 0.85:
			peppu.at = slide(peppu.at, -near.normalized() * (0.85 - near.length()) * 0.5, Peppu.RADIUS)


func _once(what: String) -> bool:
	if _told.has(what):
		return false
	_told[what] = true
	return true


## What happens next.
func _story() -> void:
	if not golden:
		var guarded := is_instance_valid(_fresh) and _fresh.state == "stand"
		if guarded and peppu.at.distance_to(_fresh.at) < 5 and _once("fresh"):
			_hud.radio(CorridorLines.FRESH)
		if not guarded and _once("fresh_hit"):               # by Peppu, or by a Husk Boy flying past
			_hud.radio(CorridorLines.FRESH_HIT)
		if not guarded and peppu.at.distance_to(Vector2(18.5, 0)) < 1.5:
			_bring_back_the_bgm()
	elif not _clear and not foes.any(func(f): return f.fights and f.alive and f.at.x > 20):     # whoever he sneaked past may stay
		_clear = true
		_unblock("shutter")
		_set.open_shutter()
		_hud.radio(CorridorLines.CLEAR)
		time.slow(0.25, 1.0, 0.4)
		Sound.play("cheer")
	if peppu.mass >= 100 and _once("full"):
		_hud.radio(CorridorLines.FULL)
		Sound.play("meter_full")
	if _clear and peppu.at.x > 50.6:
		_end("won")


func _bring_back_the_bgm() -> void:
	golden = true
	peppu.health = 100                                       # nobody is tired while his own music plays
	peppu.pocket(Peppu.POCKETS)
	pace = 4.2
	peppu.speed = RUSH
	_unblock("door")
	_set.turn_golden()
	create_tween().tween_method(func(share: float): (_screen.material as ShaderMaterial).set_shader_parameter("golden", share), 0.0, 1.0, 0.7)
	_hud.flash(Color(1, 0.93, 0.75, 1), 0.7)
	_hud.slam("DHAN DHANAA!", Vector2(640, 260), 120, CorridorHud.GOLD, 1.4)
	_hud.radio(CorridorLines.DRIVE)
	peppu.kick(-16)
	peppu.shake(20, 0.8)
	time.slow(0.15, 1.1, 0.5)
	Sound.play("dhan")
	Sound.play("thunder", 0.8)
	Sound.music("boss", 0.1)


func _end(how: String) -> void:
	over = how
	Sound.duck(0.4)
	Sound.play("cheer" if how == "won" else "rip")
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


# -- Peppu's blows --------------------------------------------------------------------------------------
## The foe Peppu means: near, and close to the middle of the picture.
func target() -> Foe:
	var best: Foe = null
	var least := INF
	for foe in foes:
		var way := foe.at - peppu.at
		var off := absf(angle_difference(peppu.heading, way.angle()))
		if foe.can_be_hit() and way.length() < 3.2 and off < 0.8 and way.length() + off * 1.5 < least:
			least = way.length() + off * 1.5
			best = foe
	return best


## The blow lands now. True if it met anybody or anything.
func strike(move_name: String) -> bool:
	var move: Dictionary = SpriteAtlas.cast().moves[move_name]
	var reach: float = move.reach + 0.75
	var hit: Array[Foe] = []
	for foe in foes:
		var way := foe.at - peppu.at
		var off := absf(angle_difference(peppu.heading, way.angle()))
		if foe.can_be_hit() and way.length() < reach and off < (1.2 if way.length() < 1.0 else 0.65):
			hit.append(foe)
	if hit and move_name != "heavy":                       # only the heavy slap is wide enough for a crowd
		var one := target()
		hit = [one if one in hit else hit[0]]
	for foe in hit:
		blow(foe, move_name, (foe.at - peppu.at).normalized())
		if not foe.alive and foe != _fresh:                  # every Husk Boy has one on him somewhere
			peppu.pocket(1)
	return _strike_things(move_name, reach) or not hit.is_empty()


func _strike_things(move_name: String, reach: float) -> bool:
	for b in _blocks:
		if b.kind not in ["crate", "cow"]:
			continue
		var near: Vector2 = peppu.at.clamp(b.rect.position, b.rect.end)
		var way: Vector2 = b.rect.get_center() - peppu.at
		if near.distance_to(peppu.at) > reach - 0.9 or absf(angle_difference(peppu.heading, way.angle())) > 0.8:
			continue
		if b.kind == "cow":
			_slap_the_cow(b)
			return true
		_smash(b)
		peppu.gain(6)
		time.freeze(0.05)
		return true
	return false


func _slap_the_cow(b: Dictionary) -> void:
	stats.cow += 1
	_hud.slam(CorridorLines.COW[(stats.cow - 1) % 3], on_screen(b.nodes[0].position + Vector3(0, 1.8, 0)), 46, CorridorHud.CREAM, 1.3, 0.0)
	Sound.play("moo")


## Break the top crate of a pile. Its coconuts end up on the floor beside whatever is left.
func _smash(b: Dictionary, aloud := true) -> void:
	var crate: Node3D = b.nodes.pop_back()
	b.tall -= 1
	b.knocks = 0
	if b.nodes.is_empty():
		_blocks.erase(b)
	var middle := crate.position + Vector3(0, 0.6, 0)
	_puff("dust", crate.position + Vector3(0, 0.1, 0), 1.6)
	_bits(middle, 14, Color(0.72, 0.48, 0.25), 0.11)
	_bits(middle, 9, Color(1.0, 0.66, 0.12), 0.09)
	_heap(Vector2(crate.position.x, crate.position.z))
	if aloud:
		Sound.play("crash", 0.8, randf_range(0.95, 1.1))
		peppu.shake(8, 0.2)
	crate.queue_free()


## Coconuts on the floor, as near to this place as somebody can walk, and on Peppu's side of it.
func _heap(where: Vector2) -> void:
	if not is_free(where, 0.3):
		var towards := (peppu.at - where).angle()
		for turn: float in [0.0, 0.8, -0.8, 1.6, -1.6, 2.4, -2.4, PI]:
			var beside := where + Vector2.from_angle(towards + turn) * 1.05
			if is_free(beside, 0.3):
				where = beside
				break
	var heap := Node3D.new()
	heap.position = Vector3(where.x, 0, where.y)
	for i in HEAP:
		var one := PaintedSprite.make("brawl_props", "coconut")
		one.t = i * 0.13
		one.position = Vector3(cos(i * 2.1) * 0.17, 0.15, sin(i * 2.1) * 0.17)
		heap.add_child(one)
	heap.add_child(VaultSet.shadow(0.4))
	_film.add_child(heap)
	_heaps.append(heap)


func _pick_up() -> void:
	for heap in _heaps:
		if peppu.coconuts < Peppu.POCKETS and Vector2(heap.position.x, heap.position.z).distance_to(peppu.at) < 1.1:
			_heaps.erase(heap)
			heap.queue_free()
			peppu.pocket(HEAP)
			Sound.play("select", 0.6, 1.2)
			return


static func _move(move_name: String) -> Dictionary:
	return OWN[move_name] if OWN.has(move_name) else SpriteAtlas.cast().moves[move_name]


## One blow meets one foe. Everything that makes a hit feel like a hit starts here.
func blow(foe: Foe, move_name: String, way: Vector2) -> void:
	var move := _move(move_name)
	if move_name == "coconut" and foe.fights and not foe.awake:             # he never knew
		move = move.duplicate()
		move.damage = 99.0
	var was := foe.alive
	foe.take(move, way)
	var killed := was and not foe.alive
	var big := killed or move_name in ["heavy", "launch", "spoken", "return"]
	time.freeze(move.stop * (1.4 if killed else 1.0))
	peppu.gain(move.mass)
	if OWN.has(move_name):
		stats.hits += 1
	blood.spill(foe.position + Vector3(0, 1.3, 0), way, 1.5 if killed else (0.9 if big else 0.4))
	peppu.shake(move.shake * (1.5 if killed else 1.0), 0.32 if big else 0.18)
	peppu.kick(9 if big else 3)
	var sound: String = {"light3": "punch", "heavy": "heavy", "launch": "launch", "spoken": "heavy", "return": "heavy",
		"coconut": "coconut", "half": "coconut"}.get(move_name, "slap")
	Sound.play(sound, 1.0, randf_range(0.94, 1.08))
	Controls.rumble(0.9 if big else 0.4, 0.18 if big else 0.08)


## A flying Husk Boy has met a standing one.
func strike_down(foe: Foe, way: Vector2) -> void:
	foe.take(OWN.bowled, way)
	blood.spill(foe.position + Vector3(0, 1.1, 0), way, 0.7)
	peppu.gain(OWN.bowled.mass)
	Sound.play("thud")


# -- coconuts -------------------------------------------------------------------------------------------
## Whoever the crosshair is on, if he can be seen from here.
func aimed() -> Foe:
	var best: Foe = null
	var least := INF
	for foe in foes:
		var way := foe.at - peppu.at
		var off := absf(angle_difference(peppu.heading, way.angle()))
		if foe.can_be_hit() and way.length() < 26 and off < atan(0.42 / maxf(way.length(), 0.5)) + 0.03 \
				and way.length() < least and sees(peppu.at, foe.at):
			least = way.length()
			best = foe
	return best


## Peppu lets go. Left and right is his business; how high is found for him, as it was in 1993.
func throw_coconut() -> void:
	var from := peppu.position + Vector3(0, 1.36, 0)
	var side := peppu.ahead * 0.30 + peppu.ahead.orthogonal() * 0.20
	from += Vector3(side.x, 0, side.y)
	var goal := peppu.position + Vector3(peppu.ahead.x * 14, 1.3, peppu.ahead.y * 14)
	var foe := aimed()
	if foe:
		goal = foe.position + Vector3(0, 0.7 if foe.state == "air" else 1.25, 0)
	else:                                                    # a crate, perhaps
		for b in _blocks:
			var way: Vector2 = b.rect.get_center() - peppu.at
			if b.kind == "crate" and way.length() < 12 and absf(angle_difference(peppu.heading, way.angle())) < atan(0.5 / way.length()):
				goal = Vector3(b.rect.get_center().x, b.tall - 0.5, b.rect.get_center().y)
	var way := (goal - from).normalized()
	stats.thrown += 1
	if golden:
		for turn: float in FAN:
			_launch(Coconut.create(self, from, way.rotated(Vector3.UP, turn) * 21.0 + Vector3(0, randf_range(-0.5, 0.5), 0), "half"))
		peppu.shake(7, 0.14)
		peppu.kick(-4)
	else:
		_launch(Coconut.create(self, from, way * 17.0))
	Sound.play("whoosh", 0.8, 1.2)
	Controls.rumble(0.4, 0.08)


func _launch(c: Coconut) -> void:
	coconuts.append(c)
	_film.add_child(c)


## A thrower lets go. He leads a running man a little, but not enough to hit one who changes his mind.
func foe_throws(foe: Foe) -> void:
	var from := foe.position + Vector3(cos(foe.heading) * 0.4, 1.6, sin(foe.heading) * 0.4)
	var goal := peppu.position + Vector3(0, 1.3, 0)
	_launch(Coconut.create(self, from, (goal - from).normalized() * (11.0 if golden else 8.0), "coconut", foe))
	Sound.play("whoosh", 0.5, 0.9)


## A foe's coconut has reached Peppu. True if its flight that way is over.
func coconut_for_peppu(c: Coconut) -> bool:
	match _comes(peppu.at - Vector2(c.vel.x, c.vel.z), 10.0):
		"parried":
			c.turn_back()
			return true
		"hit":
			c.spend()
			return true
	c.missed = true
	return false


func coconut_on_set(c: Coconut, what: Dictionary) -> void:
	Sound.play("coconut", 0.5, randf_range(0.9, 1.1))
	_puff("dust", c.position, 0.5)
	if what.kind == "crate":
		what.knocks += 1 if c.at_peppu or c.move == "half" else 2
		if what.knocks >= 2 and what.nodes:
			_smash(what)
	elif what.kind == "cow":
		Sound.play("moo", 0.6)


# -- the punch dialogue -----------------------------------------------------------------------------------
func speak() -> void:
	peppu.gain(-100)
	_told.erase("full")
	stats.spoken += 1
	speech = Speech.new(CorridorLines.PUNCH.pick_random())
	_hud.prepare(speech)
	Sound.duck(0.25)
	Sound.play("dhan")


## In real time: the film has stopped to listen.
func _speaking(real: float) -> void:
	for word in speech.step(real):
		Sound.play("dhan" if word.big else "blip", 0.9)
		if word.big:
			Controls.rumble(0.6, 0.12)
	if not speech.over():
		return
	speech = null
	peppu.safe = 1.0
	Sound.duck(1.0)
	Sound.play("boom")
	Sound.play("thunder", 0.7)
	_hud.flash(Color(1, 0.96, 0.86, 1), 0.4)
	for foe in foes:
		if foe.fights and foe.awake and foe.can_be_hit():
			blow(foe, "spoken", (foe.at - peppu.at).normalized())
	for b in _blocks.filter(func(b): return b.kind == "crate" and b.rect.get_center().distance_to(peppu.at) < 9):
		while b.nodes:
			_smash(b, false)
	for c in coconuts:
		if c.at_peppu and not c.spent:
			c.spend()
	peppu.kick(-18)
	peppu.shake(26, 0.8)
	Controls.rumble(1.0, 0.6)
	time.slow(0.3, 0.9, 0.4)


# -- blows against Peppu --------------------------------------------------------------------------------------
## Yellow: it can be parried. Red: it cannot.
func warn(foe: Foe, red := false) -> void:
	_hud.warn(foe, red)
	Sound.play("whistle" if red else "whoosh", 0.4)


## Something comes at Peppu from there. Says what became of it: "hit", "parried" or "missed".
func _comes(from: Vector2, damage: float, can_parry := true) -> String:
	if over:
		return "missed"
	if peppu.dodging():
		if peppu.clock < Peppu.LAST_INSTANT and not dodged:
			dodged = true
			stats.perfect += 1
			peppu.gain(15)
			time.slow(0.25, 0.9, 0.35)
			_hud.flash(Color(0.47, 0.78, 0.78, 0.4), 0.25)
			Sound.play("style")
		return "missed"
	if can_parry and peppu.parrying(from):
		stats.parried += 1
		peppu.caught()
		peppu.gain(12)
		peppu.kick(10)
		peppu.shake(9, 0.2)
		time.freeze(0.09)
		time.slow(0.35, 0.35, 0.2)
		_hud.flash(Color(1, 0.96, 0.82, 0.35), 0.18)
		_puff("hit", peppu.position + Vector3(peppu.ahead.x, 1.5, peppu.ahead.y), 0.5)
		Sound.play("punch")
		Sound.play("style", 0.7, 1.2)
		Controls.rumble(1.0, 0.15)
		return "parried"
	if peppu.safe > 0:
		return "missed"
	stats.hurt += damage
	peppu.hurt(damage)
	time.freeze(0.07)
	peppu.shake(14, 0.3)
	_hud.flash(Color(0.75, 0.10, 0.10, 0.55), 0.35)
	Sound.play("punch", 0.9)
	Controls.rumble(0.8, 0.2)
	if peppu.health <= 0:
		time.slow(0.3, 1.4, 0.4)
		_end("lost")
	return "hit"


## A stick has come down.
func threaten(foe: Foe, damage: float) -> void:
	if foe.at.distance_to(peppu.at) > Foe.REACH and not peppu.dodging():
		return
	if _comes(foe.at, damage) == "parried":
		foe.daze(1.8)


## A charger has reached Peppu. True if he got him.
func rammed(foe: Foe) -> bool:
	if _comes(foe.at, 20.0, false) != "hit":
		return false
	peppu.at = slide(peppu.at, (peppu.at - foe.at).normalized() * 0.8, Peppu.RADIUS)
	return true


# -- things that bodies do to the set -----------------------------------------------------------------------------
## A charger has met something harder than he is.
func barged(foe: Foe, way: Vector2) -> void:
	foe.vel = Vector3(-way.x, 0, -way.y)
	crashed(foe, 11)
	for b in _blocks.filter(func(b): return b.kind == "crate" and b.rect.grow(Foe.RADIUS + 0.3).has_point(foe.at + way * 0.3)):
		_smash(b)


func crashed(foe: Foe, power: float) -> void:
	Sound.play("crash", clampf(power / 14, 0.3, 0.9))
	_puff("dust", foe.position + Vector3(0, 0.8, 0), 1.4)
	blood.spill(foe.position + Vector3(0, 1.1, 0), Vector2(foe.vel.x, foe.vel.z).normalized() * -1, 0.6)
	peppu.shake(minf(12, 4 + power * 0.6), 0.25)


func bonked(foe: Foe) -> void:
	Sound.play("coconut")
	blood.spill(foe.position + Vector3(0, 1.5, 0), Vector2.ZERO, 0.3)


func thumped(foe: Foe, power: float) -> void:
	Sound.play("thud", clampf(power / 8, 0.25, 1.0))
	_puff("dust", foe.position + Vector3(0, 0.1, 0), 1.2)
	if power > 3:
		blood.spill(foe.position + Vector3(0, 0.3, 0), Vector2.ZERO, 0.3)


## One painted effect, played once.
func _puff(anim: String, where: Vector3, size: float) -> void:
	var s := PaintedSprite.make("fx", anim)
	s.pixel_size = 0.009
	s.scale = Vector3.ONE * size
	s.position = where
	_film.add_child(s)
	var show_all := s.create_tween()
	show_all.tween_method(func(at: float): s.t = at, 0.0, s.atlas.length(anim), s.atlas.length(anim))
	show_all.tween_callback(s.queue_free)


## Splinters or mango.
func _bits(where: Vector3, count: int, colour: Color, size: float) -> void:
	var p := CPUParticles3D.new()
	p.mesh = BoxMesh.new()
	(p.mesh as BoxMesh).size = Vector3.ONE * size
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = colour
	p.material_override = m
	p.amount = count
	p.one_shot = true
	p.explosiveness = 1.0
	p.lifetime = 0.8
	p.direction = Vector3.UP
	p.spread = 80
	p.initial_velocity_min = 2.5
	p.initial_velocity_max = 6.0
	p.gravity = Vector3(0, -12, 0)
	p.position = where
	_film.add_child(p)
	p.emitting = true
	p.finished.connect(p.queue_free)
