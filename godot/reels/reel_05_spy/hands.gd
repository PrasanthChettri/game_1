class_name Hands
extends Node2D
## Peppu's own two hands, painted on the low-resolution picture. Positions are of the wrist, on 426 x 240.

const WRIST := Vector2(75, 109)       # where it is in the pictures
const REST := {1: Vector2(330, 205), -1: Vector2(96, 214)}
const GHOSTS := 3                     # the hand itself, and where it was a moment ago

var peppu: Peppu
var _bob := 0.0
var _open: Texture2D = load("res://assets/vault/hand_open.png")
var _fist: Texture2D = load("res://assets/vault/hand_fist.png")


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
	for side: int in REST:
		if side != busy:
			_hand(_fist, side, REST[side] + sway, 0.0, 1.0, 1.0)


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
