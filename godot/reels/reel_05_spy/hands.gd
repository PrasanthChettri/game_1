class_name Hands
extends Node2D
## Peppu's own two hands, painted on the low-resolution picture. Positions are of the wrist, on 426 x 240.
## The right one slaps and parries; the left one holds the next coconut.

const WRIST := Vector2(75, 109)       # where it is in the pictures
const REST := {1: Vector2(330, 205), -1: Vector2(96, 214)}
const GHOSTS := 3                     # the hand itself, and where it was a moment ago

var peppu: Peppu
var _bob := 0.0
var _open: Texture2D = load("res://assets/vault/hand_open.png")
var _fist: Texture2D = load("res://assets/vault/hand_fist.png")
var _nuts := SpriteAtlas.sheet("brawl_props")


func _process(dt: float) -> void:
	_bob += dt * peppu.moving * 9.0
	queue_redraw()


func _draw() -> void:
	var sway := Vector2(sin(_bob) * 5, absf(cos(_bob)) * 6) * peppu.moving
	var busy := 0
	if peppu.state == "attack":
		busy = -1 if peppu.move_name == "light2" else 1
		for i in range(GHOSTS - 1, -1, -1):
			var then := peppu.t - i * 0.022
			if then >= 0 and (i == 0 or absf(peppu.t - peppu.contact) < 0.09):
				_strike(busy, then, [1.0, 0.40, 0.18][i])
	elif peppu.state == "parry" or peppu.parried < 0.22:
		busy = 1
		_parry()
	if busy != 1:
		_hand(_fist, 1, REST[1] + sway, 0.0, 1.0, 1.0)
	if busy != -1:
		_left(sway)


## Up across his face, and then either flung wide, because it met something, or slowly down again.
func _parry() -> void:
	if peppu.state != "parry":
		var out := peppu.parried / 0.22
		_hand(_open, 1, Vector2(238, 140).lerp(Vector2(372, 118), 1 - (1 - out) ** 3), lerpf(-0.55, 0.9, out), 1.45, 1.0)
		return
	var up := minf(peppu.clock / 0.05, 1)
	var down := clampf((peppu.clock - Peppu.PARRY) / (Peppu.OPEN - Peppu.PARRY), 0, 1)
	_hand(_open, 1, REST[1].lerp(Vector2(238, 140), up).lerp(REST[1] + Vector2(-10, 30), down), -0.55 * up * (1 - down), lerpf(1.35, 1.0, down), 1.0)


## Thrust out empty, down, and up again with the next one, if there is one.
func _left(sway: Vector2) -> void:
	var t := peppu.thrown
	var at: Vector2 = REST[-1] + sway
	var full := peppu.coconuts > 0
	if t < 0.12:
		_hand(_open, -1, Vector2(168, 158).lerp(Vector2(150, 170), t / 0.12), 0.35, 1.05, 1.0)
		return
	if t < Peppu.THROW:
		var back := (t - 0.12) / (Peppu.THROW - 0.12)
		at = at.lerp(Vector2(70, 330), sin(back * PI))
		full = full and back > 0.5
	if full:
		var c := _nuts.cell("half" if peppu.reel.golden else "coconut")
		draw_set_transform(at + Vector2(6, -46), 0.0, Vector2.ONE * 0.95)
		draw_texture_rect_region(_nuts.texture, Rect2(-Vector2(c[2], c[3]) / 2, Vector2(c[2], c[3])), SpriteAtlas.region(c))
	_hand(_fist, -1, at, 0.0, 1.0, 1.0)


func _strike(side: int, t: float, alpha: float) -> void:
	var before := clampf(t / peppu.contact, 0, 1)
	var after := clampf((t - peppu.contact) / 0.14, 0, 1)
	var home := clampf((t - peppu.contact - 0.14) / 0.12, 0, 1)
	var swing := before ** 3 - 1 + after                     # -1 drawn back, 0 landing, 1 swept past
	var at: Vector2
	var turn := 0.0
	var size := 1.3
	var picture := _open
	match peppu.move_name:
		"light1", "light2":
			at = Vector2(222 - side * swing * 175, 128 + 34 * swing * swing)
			turn = -side * swing * 0.7
		"heavy":
			size = 1.35 + 0.5 * before ** 3
			at = Vector2(226 - side * swing * 190, 122 - 30 * minf(0, swing) * swing + 70 * maxf(0, swing))
			turn = -side * swing * 1.0
		"light3":
			picture = _fist
			size = 0.9 + 0.85 * (1 + minf(0, swing)) - 0.4 * after
			at = Vector2(312, 220).lerp(Vector2(228, 128), 1 + minf(0, swing)) + Vector2(20, 60) * after
			turn = -0.35 * (1 + minf(0, swing))
		_:                                                   # launch: straight up from the knees
			picture = _fist
			size = 1.7
			at = Vector2(232, 330 - 205 * (1 + minf(0, swing)) - 90 * after)
			turn = -0.2
	_hand(picture, side, at.lerp(REST[side], home), turn * (1 - home), lerpf(size, 1.0, home), alpha)


func _hand(picture: Texture2D, side: int, at: Vector2, turn: float, size: float, alpha: float) -> void:
	draw_set_transform(at, turn, Vector2(side * size, size))
	draw_texture(picture, -WRIST, Color(1, 1, 1, alpha))
