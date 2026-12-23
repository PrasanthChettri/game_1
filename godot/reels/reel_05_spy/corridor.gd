class_name Corridor
extends Node
## Phase 1 proof of concept: GoldenEye turning into Doom in one corridor. Peppu sneaks up a grey, silent vault,
## slaps Fresh P, takes back his BGM, and the film becomes fast, golden and loud.
## This script is the referee: where people can stand, whose turn it is, what a blow does, what happens next.

const FILM := Vector2(426, 240)       # what the camera shoots on; the hud is drawn over it at full size
const ROOMS: Array[Rect2] = [Rect2(0, -2.4, 20, 4.8), Rect2(18.5, -1.2, 3, 2.4), Rect2(20, -4, 32, 8)]
const SNEAK := 3.0                    # Peppu's metres a second before the BGM, and after
const RUSH := 6.0
const NOTICES := 5.0                  # how near he can sneak to a Husk Boy, and how near he can run
const HEARS := 12.0
const HUSKS: Array[Vector2] = [Vector2(8.5, 0.6), Vector2(12.5, -0.8),
	Vector2(27, -1.5), Vector2(28.5, 1.8), Vector2(30, 0), Vector2(35, -2.4), Vector2(36, 2.2), Vector2(37.5, 0.4),
	Vector2(43.5, -2.6), Vector2(44, 2.4), Vector2(45.5, 1), Vector2(46, -1)]
const CRATES: Array[Vector2] = [Vector2(5.5, -1.8), Vector2(10.5, 1.8), Vector2(24.5, 3.4), Vector2(25.5, 3.4),
	Vector2(31, -3.4), Vector2(33, 3.4), Vector2(39.5, -3.4), Vector2(40.5, -3.4), Vector2(47, 3.4)]
const COW := Vector2(40.5, 0.6)

static var takes := 1

var peppu := Peppu.new()
var foes: Array[Foe] = []
var stats := {"launched": 0, "highest": 0.0, "cow": 0, "perfect": 0, "spoken": 0}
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
var _blocks: Array[Dictionary] = []   # {rect, node, kind}: kind is crate, cow, door, fresh or shutter
var _fresh: Foe
var _wait := 1.2                      # seconds until the next Husk Boy may have his turn
var _clear := false
var _told := {}
var _sheets := [SpriteAtlas.sheet("fx"), SpriteAtlas.sheet("husk_eye")]      # kept in memory between one use and the next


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
	for where in CRATES:
		var crate := VaultSet.crate()
		crate.position = Vector3(where.x, 0, where.y)
		_film.add_child(crate)
		_block(Rect2(where - Vector2(0.5, 0.5), Vector2.ONE), "crate", crate)
	for where in HUSKS:
		_add_foe(Foe.create(where, self))
	_fresh = Foe.create(Vector2(17.3, 0), self, "velu_eye")
	_fresh.fights = false
	_fresh.health = 1
	_fresh.modulate = Color(0.80, 0.84, 0.94)             # the cheap, realistic one
	_add_foe(_fresh)
	var cow := PaintedSprite.make("cow_eye", "idle")
	cow.position = Vector3(COW.x, 0, COW.y)
	cow.heading = PI * 0.6
	cow.add_child(VaultSet.shadow(1.1))
	_film.add_child(cow)
	_block(Rect2(COW - Vector2(0.9, 0.7), Vector2(1.8, 1.4)), "cow", cow)
	_block(Rect2(19.8, -1.2, 0.4, 2.4), "door")
	_block(Rect2(51.2, -4, 1, 8), "shutter")
	_hud.radio(CorridorLines.START)
	Sound.duck(1.0)                                          # the last take may have ended quietly
	Sound.music("")
	Sound.play("wind", 0.5)
	if DisplayServer.get_name() != "headless":
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	if "bot" in OS.get_cmdline_user_args():
		rehearse()


## Let the bot play. Used by tools/film.tscn, tests/playthrough.gd and `-- bot`.
func rehearse() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var bot := CorridorBot.new()
	bot.reel = self
	add_child(bot)


func _add_foe(foe: Foe) -> void:
	foes.append(foe)
	_film.add_child(foe)


func _block(rect: Rect2, kind: String, node: Node3D = null) -> void:
	_blocks.append({"rect": rect, "kind": kind, "node": node})


func _unblock(kind: String) -> void:
	_blocks = _blocks.filter(func(b): return b.kind != kind)


func _input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED and not paused and not over:
		peppu.heading += event.relative.x * Peppu.MOUSE
	elif event.is_action_pressed("pause") and not over:
		paused = not paused
		Sound.duck(0.25 if paused else 1.0)
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE if paused else Input.MOUSE_MODE_CAPTURED


# -- where people can stand -----------------------------------------------------------------------
func is_free(at: Vector2, radius: float) -> bool:
	if not ROOMS.any(func(room): return room.grow(-radius).has_point(at)):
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
		if not over:
			_turns(dt)
			_make_room()
			_story()
	peppu.look(real)


## Whose turn it is to attack. One by one, because that is how it is done; two once the BGM is on.
func _turns(dt: float) -> void:
	for foe in foes:
		if foe.fights and not foe.awake and foe.at.distance_to(peppu.at) < (HEARS if golden else NOTICES):
			foe.awake = true
	_wait -= dt
	var busy := foes.filter(func(f): return f.state in ["approach", "attack"]).size()
	var ready_ones := foes.filter(func(f): return f.awake and f.fights and f.state == "stand")
	if _wait > 0 or busy >= (2 if golden else 1) or ready_ones.is_empty():
		return
	ready_ones.sort_custom(func(a, b): return a.at.distance_to(peppu.at) < b.at.distance_to(peppu.at))
	ready_ones[0].enter("approach")
	_wait = randf_range(0.3, 0.7) if golden else randf_range(0.7, 1.2)
	if randf() < 0.5:
		_hud.bark(CorridorLines.TURN.pick_random(), ready_ones[0])


func _make_room() -> void:
	var up := foes.filter(func(f): return f.state not in ["air", "down"])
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
			stats.cow += 1
			_hud.slam(CorridorLines.COW[(stats.cow - 1) % 3], on_screen(b.node.position + Vector3(0, 1.8, 0)), 46, CorridorHud.CREAM, 1.3, 0.0)
			Sound.play("moo")
			return true
		_blocks.erase(b)
		_smash(b.node)
		peppu.gain(6)
		time.freeze(0.05)
		return true
	return false


func _smash(crate: Node3D, aloud := true) -> void:
	var middle := crate.position + Vector3(0, 0.6, 0)
	_puff("hit", middle, 1.1)
	_puff("dust", crate.position + Vector3(0, 0.1, 0), 1.6)
	_bits(middle, 14, Color(0.72, 0.48, 0.25), 0.11)
	_bits(middle, 9, Color(1.0, 0.66, 0.12), 0.09)
	if aloud:
		_hud.slam("FRESH JUICE!", on_screen(middle + Vector3(0, 0.7, 0)), 52)
	Sound.play("crash", 0.8, randf_range(0.95, 1.1))
	peppu.shake(8, 0.2)
	crate.queue_free()


## One blow meets one foe. Everything that makes a hit feel like a hit starts here.
func blow(foe: Foe, move_name: String, way: Vector2) -> void:
	var move: Dictionary = SpriteAtlas.cast().moves[move_name]
	var was := foe.alive
	foe.take(move, way)
	var killed := was and not foe.alive
	var big := killed or move_name in ["heavy", "launch", "spoken"]
	time.freeze(move.stop * (1.4 if killed else 1.0))
	peppu.gain(move.mass)
	var middle := foe.position + Vector3(0, 1.25, 0)
	_puff("hit", middle, 1.0 if big else 0.6)
	_bits(middle, 14 if big else 6, Color(1.0, 0.80, 0.36), 0.045)
	peppu.shake(move.shake * (1.5 if killed else 1.0), 0.32 if big else 0.18)
	peppu.kick(9 if big else 3)
	if move_name != "spoken" and (big or move_name == "light3"):     # the punch dialogue has a word of its own
		_hud.slam(CorridorLines.NOISE.pick_random(), on_screen(middle + Vector3(0, 0.6, 0)), 92 if big else 60)
	Sound.play({"light3": "punch", "heavy": "heavy", "launch": "launch", "spoken": "heavy"}.get(move_name, "slap"), 1.0, randf_range(0.94, 1.08))
	Controls.rumble(0.9 if big else 0.4, 0.18 if big else 0.08)
	if foe != _fresh and foe.state == "air" and randf() < 0.45:
		_hud.bark(CorridorLines.FLYING.pick_random(), foe)


## A flying Husk Boy has met a standing one.
func strike_down(foe: Foe, way: Vector2) -> void:
	foe.take({"damage": 12.0, "push": [8.0, 4.0], "light": false, "bowls": false}, way)
	_puff("hit", foe.position + Vector3(0, 1.1, 0), 1.2)
	_hud.slam("STRIKE!", on_screen(foe.position + Vector3(0, 2, 0)), 66, CorridorHud.CREAM)
	peppu.gain(5)
	Sound.play("thud")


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
	_hud.slam(CorridorLines.NOISE.pick_random(), Vector2(640, 230), 150, CorridorHud.GOLD, 1.2)
	for foe in foes:
		if foe.fights and foe.awake and foe.can_be_hit():
			blow(foe, "spoken", (foe.at - peppu.at).normalized())
	for b in _blocks.filter(func(b): return b.kind == "crate" and b.rect.get_center().distance_to(peppu.at) < 9):
		_blocks.erase(b)
		_smash(b.node, false)
	peppu.kick(-18)
	peppu.shake(26, 0.8)
	Controls.rumble(1.0, 0.6)
	time.slow(0.3, 0.9, 0.4)


# -- blows against Peppu --------------------------------------------------------------------------------------
func warn(foe: Foe) -> void:
	_hud.slam("!", on_screen(foe.position + Vector3(0, 2.2, 0)), 96, CorridorHud.RED, 0.45, 0.0)
	Sound.play("whoosh", 0.4)


func threaten(foe: Foe, damage: float) -> void:
	if over or foe.at.distance_to(peppu.at) > Foe.REACH and not peppu.dodging():
		return
	if peppu.dodging():
		if peppu.clock < Peppu.LAST_INSTANT and not dodged:
			dodged = true
			stats.perfect += 1
			peppu.gain(15)
			time.slow(0.25, 0.9, 0.35)
			_hud.slam("MISSED!", Vector2(640, 250), 90, CorridorHud.CREAM, 0.9)
			_hud.flash(Color(0.47, 0.78, 0.78, 0.4), 0.25)
			Sound.play("style")
		return
	if peppu.safe > 0:
		return
	peppu.hurt(damage)
	time.freeze(0.07)
	peppu.shake(14, 0.3)
	_hud.flash(Color(0.75, 0.10, 0.10, 0.55), 0.35)
	Sound.play("punch", 0.9)
	Controls.rumble(0.8, 0.2)
	if peppu.health <= 0:
		time.slow(0.3, 1.4, 0.4)
		_end("lost")


# -- things that bodies do to the set -----------------------------------------------------------------------------
func crashed(foe: Foe, power: float) -> void:
	Sound.play("crash", clampf(power / 14, 0.3, 0.9))
	_puff("dust", foe.position + Vector3(0, 0.8, 0), 1.4)
	peppu.shake(minf(12, 4 + power * 0.6), 0.25)


func bonked(foe: Foe) -> void:
	Sound.play("coconut")
	_hud.slam("TOINGG!", on_screen(foe.position + Vector3(0, 1.4, 0)), 60, CorridorHud.CREAM)
	_puff("hit", foe.position + Vector3(0, 1.6, 0), 0.7)


func thumped(foe: Foe, power: float) -> void:
	Sound.play("thud", clampf(power / 8, 0.25, 1.0))
	_puff("dust", foe.position + Vector3(0, 0.1, 0), 1.2)
	if not foe.alive and randf() < 0.3:
		_hud.bark(CorridorLines.LANDED.pick_random(), foe)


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


## Splinters, sparks or mango.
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
