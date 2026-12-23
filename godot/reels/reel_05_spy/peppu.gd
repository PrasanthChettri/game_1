class_name Peppu
extends Node3D
## Peppu with a camera taped to his forehead: walking, looking, the slap chain, heavy, launch and dodge.
## Timing and numbers are the brawl's (mass/brawl/velu.py, moves.py). States: free, attack, dodge, beaten.

const EYES := 1.62
const RADIUS := 0.42
const TURN := 2.7                     # radians a second, by key or stick
const MOUSE := 0.0030                 # radians a pixel
const BUFFER := 0.14                  # how long a press waits for its chance, in game time
const UNTOUCHABLE := 0.34             # of the start of a dodge
const LAST_INSTANT := 0.20            # a dodge this fresh when the blow comes is a perfect one
const DODGE := 0.44
const CHAIN := 0.45                   # seconds after a slap in which the next one continues the chain
const ARM := 1.35                     # the distance a blow looks right at: he steps to it
const FOV := 64.0
const ORDER := ["special", "dodge", "launch", "heavy", "light"]

var reel: Corridor
var camera := Camera3D.new()
var heading := 0.0
var speed := 3.0
var health := 100.0
var mass := 0.0
var state := "free"
var clock := 0.0
var safe := 0.0                       # seconds in which nothing can hurt him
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


func dodging() -> bool:
	return state == "dodge" and clock < UNTOUCHABLE


# -- in real time, so that it answers even while a blow has stopped the film ------------------
func hear(real: float) -> void:
	heading += Input.get_axis("look_left", "look_right") * TURN * real
	for action: String in ORDER:
		if Input.is_action_just_pressed(action):
			_want = action
			_want_age = 0.0
			return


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
	_lean = lerpf(_lean, strafe * -0.025 + (0.5 if state == "beaten" else 0.0), 1 - exp(-8 * real))
	var jolt := Vector2(randf_range(-1, 1), randf_range(-1, 1)) * deg_to_rad(_shake * 0.10) * minf(1, _shake_left / 0.15)
	camera.position.y = lerpf(camera.position.y, 0.5 if state == "beaten" else EYES + absf(sin(_bob)) * -0.05 * moving, 1 - exp(-14 * real))
	camera.rotation = Vector3(jolt.y, -heading - PI / 2 + jolt.x, _lean + jolt.x * 0.5)
	camera.fov = FOV - _kick


# -- in game time ---------------------------------------------------------------------------------
func update(dt: float) -> void:
	clock += dt
	safe = maxf(0, safe - dt)
	_chain_left = maxf(0, _chain_left - dt)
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
	var going := wish.length() if state in ["free", "attack"] else 0.0
	moving = move_toward(moving, going, dt * 6)


func _walk(velocity: Vector2, dt: float) -> void:
	at = reel.slide(at, velocity * dt, RADIUS)


## Do what was asked for, if anything was.
func _act(wish: Vector2) -> bool:
	var asked := _want
	_want = ""
	if asked.is_empty() or asked == "special" and mass < 100:
		return false
	clock = 0.0
	if asked == "special":
		state = "free"
		reel.speak()
	elif asked == "dodge":
		state = "dodge"
		_glide = (wish.normalized() if wish else -ahead) * (6.0 + speed)
		reel.dodged = false
		Sound.play("whoosh", 0.5)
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
	if _want == "dodge" or after > (0.03 if _connected else 0.10) and _want:
		_act(wish)
	elif t > _length:
		state = "free"


func hurt(damage: float) -> void:
	health = maxf(0, health - damage)
	safe = 0.75
	if health <= 0:
		state = "beaten"
