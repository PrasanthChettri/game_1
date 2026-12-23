class_name Peppu
extends Node3D
## Peppu with a camera taped to his forehead: walking, looking, the slap chain, heavy, launch, dodge and parry, and
## coconuts, which the left hand throws without the rest of him having to stop.
## Timing and numbers of the slaps are the brawl's (mass/brawl/velu.py, moves.py). States: free, attack, dodge, parry, beaten.

const EYES := 1.62
const RADIUS := 0.42
const TURN := 2.7                     # radians a second, by key or stick
const MOUSE := 0.0030                 # radians a pixel
const BUFFER := 0.14                  # how long a press waits for its chance, in game time
const UNTOUCHABLE := 0.34             # of the start of a dodge
const LAST_INSTANT := 0.20            # a dodge this fresh when the blow comes is a perfect one
const DODGE := 0.44
const CHAIN := 0.45                   # seconds after a slap in which the next one continues the chain
const PARRY := 0.24                   # of the start of a parry in which it works
const OPEN := 0.60                    # when one that met nothing is over
const FACING := 1.0                   # radians to either side that a parry covers
const POCKETS := 8                    # coconuts he can carry
const THROW := 0.40                   # seconds between one throw and the next
const ARM := 1.35                     # the distance a blow looks right at: he steps to it
const FOV := 64.0
const ORDER := ["special", "dodge", "parry", "launch", "heavy", "light", "throw"]

var reel: Corridor
var camera := Camera3D.new()
var heading := 0.0
var speed := 3.0
var health := 100.0
var mass := 0.0
var coconuts := 3
var state := "free"
var clock := 0.0
var safe := 0.0                       # seconds in which nothing can hurt him
var thrown := 9.0                     # seconds since the last throw, and since the last parry that worked
var parried := 9.0
var moving := 0.0                     # 0..1, eased, for the bob of head and hands
var move_name := ""
var t := 0.0                          # seconds into the current blow
var contact := 0.1                    # when it lands
var _length := 0.3
var _landed := false
var _connected := false
var _chain := "light1"
var _chain_left := 0.0
var _want := ""
var _want_age := 0.0
var _glide := Vector2.ZERO
var _bob := 0.0
var _lean := 0.0
var _kick := 0.0
var _shake := 0.0
var _shake_left := 0.0


var at: Vector2:
	get: return Vector2(position.x, position.z)
	set(v): position = Vector3(v.x, 0, v.y)

var ahead: Vector2:
	get: return Vector2.from_angle(heading)


func _ready() -> void:
	camera.fov = FOV
	camera.near = 0.08
	camera.far = 80
	add_child(camera)


func gain(amount: float) -> void:
	mass = clampf(mass + amount, 0, 100)


func pocket(count: int) -> void:
	coconuts = mini(POCKETS, coconuts + count)


func dodging() -> bool:
	return state == "dodge" and clock < UNTOUCHABLE


## Whether a parry would meet something coming from there.
func parrying(from: Vector2) -> bool:
	return state == "parry" and clock < PARRY and absf(angle_difference(heading, (from - at).angle())) < FACING


## The parry met something: he is free at once, and safe for a moment.
func caught() -> void:
	state = "free"
	parried = 0.0
	safe = maxf(safe, 0.3)
	pocket(1)


# -- in real time, so that it answers even while a blow has stopped the film ------------------
func hear(real: float) -> void:
	heading += Input.get_axis("look_left", "look_right") * TURN * real
	for action: String in ORDER:
		if Input.is_action_just_pressed(action):
			if action == "throw" and coconuts == 0:
				Sound.play("select", 0.3, 0.7)
				continue
			_want = action
			_want_age = 0.0
			return
	if _want.is_empty() and coconuts > 0 and Input.is_action_pressed("throw"):      # held down: go on throwing
		_want = "throw"
		_want_age = 0.0


func shake(pixels: float, seconds: float) -> void:
	_shake = maxf(_shake if _shake_left > 0 else 0.0, pixels)
	_shake_left = maxf(_shake_left, seconds)


## Push the lens in for a moment; negative pulls it out.
func kick(degrees: float) -> void:
	_kick = degrees


func look(real: float) -> void:
	_shake_left = maxf(0, _shake_left - real)
	_kick = lerpf(_kick, 0, 1 - exp(-7 * real))
	_bob += real * moving * 9.0
	var strafe := Input.get_axis("left", "right") * moving
	if state == "dodge":
		strafe = -_glide.normalized().dot(ahead.orthogonal()) * 5.0
	_lean = lerpf(_lean, strafe * -0.025 + (0.5 if state == "beaten" else 0.0), 1 - exp(-(16 if state == "dodge" else 8) * real))
	var jolt := Vector2(randf_range(-1, 1), randf_range(-1, 1)) * deg_to_rad(_shake * 0.10) * minf(1, _shake_left / 0.15)
	camera.position.y = lerpf(camera.position.y, 0.5 if state == "beaten" else EYES + absf(sin(_bob)) * -0.05 * moving, 1 - exp(-14 * real))
	camera.rotation = Vector3(jolt.y, -heading - PI / 2 + jolt.x, _lean + jolt.x * 0.5)
	camera.fov = FOV - _kick


# -- in game time ---------------------------------------------------------------------------------
func update(dt: float) -> void:
	clock += dt
	safe = maxf(0, safe - dt)
	_chain_left = maxf(0, _chain_left - dt)
	thrown += dt
	parried += dt
	_want_age += dt
	if _want_age > BUFFER:
		_want = ""
	var stick := Input.get_vector("left", "right", "up", "down")
	var wish := ahead * -stick.y + ahead.orthogonal() * -stick.x
	match state:
		"free":
			if not _act(wish):
				_walk(wish * speed, dt)
		"attack":
			_attack(wish, dt)
		"dodge":
			at = reel.slide(at, _glide * sqrt(maxf(0, 1 - clock / DODGE)) * dt, RADIUS)
			if clock > DODGE or clock > 0.3 and _want != "dodge" and _act(wish):
				if state == "dodge":
					state = "free"
		"parry":
			_walk(wish * speed * 0.4, dt)
			if clock > OPEN:
				state = "free"
	var going := wish.length() if state in ["free", "attack"] else 0.0
	moving = move_toward(moving, going, dt * 6)


func _walk(velocity: Vector2, dt: float) -> void:
	at = reel.slide(at, velocity * dt, RADIUS)


## Do what was asked for, if anything was.
func _act(wish: Vector2) -> bool:
	var asked := _want
	if asked == "throw" and thrown < THROW:                  # not yet, but he has heard
		return false
	_want = ""
	if asked.is_empty() or asked == "special" and mass < 100 or asked == "throw" and coconuts == 0:
		return false
	clock = 0.0
	if asked == "special":
		state = "free"
		reel.speak()
	elif asked == "dodge":
		state = "dodge"
		_glide = (wish.normalized() if wish else -ahead) * (8.0 + speed)
		reel.dodged = false
		kick(-7)
		Sound.play("whoosh", 0.5)
	elif asked == "parry":
		state = "parry"
		Sound.play("whoosh", 0.4, 1.3)
	elif asked == "throw":
		state = "free"
		thrown = 0.0
		coconuts -= 1
		reel.throw_coconut()
	else:
		_begin(asked)
	return true


func _begin(asked: String) -> void:
	move_name = asked
	if asked == "light":
		move_name = _chain if _chain_left > 0 else "light1"
	var blow: Dictionary = SpriteAtlas.cast().sheets.velu_brawl.anims[move_name]
	contact = blow.contact / blow.fps
	_length = blow.frames / blow.fps
	state = "attack"
	t = 0.0
	_landed = false
	_connected = false
	_glide = Vector2.ZERO
	var foe := reel.target()
	if foe:                                                  # step in, so that the blow lands at arm's length
		var way := foe.at - at
		_glide = way.normalized() * clampf((way.length() - ARM) / contact, -1.5, 9.0)
	Sound.play("whoosh", 0.8 if move_name in ["heavy", "launch"] else 0.35)


func _attack(wish: Vector2, dt: float) -> void:
	t += dt
	var after := t - contact
	if after < 0:
		_walk(_glide + wish * speed * 0.5, dt)
		var foe := reel.target()
		if foe:                                              # and turn a little towards him: hands are not mice
			heading += clampf(angle_difference(heading, (foe.at - at).angle()), -2.5 * dt, 2.5 * dt)
	else:
		_walk(wish * speed * 0.8, dt)
	if after >= 0 and not _landed:
		_landed = true
		_connected = reel.strike(move_name)
		var move: Dictionary = SpriteAtlas.cast().moves[move_name]
		if move.light:
			_chain = move.then
			_chain_left = CHAIN
	if (_want in ["dodge", "parry"] or after > (0.03 if _connected else 0.10) and _want) and _act(wish):
		pass
	elif t > _length:
		state = "free"


func hurt(damage: float) -> void:
	health = maxf(0, health - damage)
	safe = 0.75
	if health <= 0:
		state = "beaten"
