class_name CorridorHud
extends Control
## Everything drawn at full resolution over the low-resolution film: bars, the crosshair, warnings, barks,
## the walkie-talkie, and the punch dialogue. Drawn afresh each frame, in the look of mass/ui.py.
## It never says which key to press while the film runs, and never puts words to a blow.

const SIZE := Vector2(1280, 720)
const INK := Color8(24, 20, 34)
const CREAM := Color8(240, 226, 196)
const GOLD := Color8(248, 190, 60)
const ORANGE := Color8(232, 112, 40)
const RED := Color8(200, 44, 34)
const TEAL := Color8(38, 112, 116)
const LEAF := Color8(96, 140, 60)
const DARK := Color8(40, 14, 66)
const BAND := Color8(120, 26, 96)
const FACE := Rect2(122, 196, 300, 300)     # where the face is in his portrait
const WORDS := Rect2(452, 132, 790, 440)    # where a punch dialogue is written
const VOICE := {"DIRECTOR": Color8(248, 190, 60), "PHYSICS": Color8(150, 200, 150), "PRODUCER": Color8(232, 130, 150),
	"DJ DHAN": Color8(190, 140, 220), "FRESH P": Color8(190, 190, 200)}

var reel: Corridor
var _poster: Font = load("res://assets/fonts/Anton-Regular.ttf")
var _body: Font = load("res://assets/fonts/LibreBaskerville.ttf")
var _caps: Font = load("res://assets/fonts/Oswald.ttf")
var _portrait: Texture2D = load("res://assets/faces/velu.png")
var _swash: Array[Texture2D] = [load("res://assets/ui/swash1.png"), load("res://assets/ui/swash2.png")]
var _nuts := SpriteAtlas.sheet("brawl_props")
var _slams: Array[Dictionary] = []
var _warnings: Array[Dictionary] = []
var _barks: Array[Dictionary] = []
var _radio: Array = []                 # what the crew still has to say
var _said := 0.0
var _flash := Color(1, 1, 1, 0)
var _flash_fades := 1.0
var _ghost := 100.0
var _time := 0.0
var _setting: Array[Dictionary] = []   # the punch dialogue, laid out


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE


# -- what others ask for --------------------------------------------------------------------
## A word slammed on the screen. where is a place on the 1280 x 720 screen.
func slam(word: String, where: Vector2, size_px := 80, fill := GOLD, life := 0.8, tilt := NAN) -> void:
	if _slams.any(func(s): return s.word == word):
		return
	_slams.append({"word": word, "at": where.clamp(Vector2(170, 180), Vector2(1110, 560)), "size": size_px, "fill": fill,
		"age": 0.0, "life": life, "tilt": deg_to_rad([-11, -7, 7, 11].pick_random()) if is_nan(tilt) else tilt})
	if _slams.size() > 6:
		_slams.pop_front()


## An attack is coming from him: "!" over his head, or a red "!!" if it cannot be parried. If he is out of the picture, at
## the edge he is nearest to.
func warn(who: Foe, red: bool) -> void:
	_warnings.append({"who": who, "red": red, "age": 0.0})


## A short line above somebody's head.
func bark(text: String, who: Node3D) -> void:
	if _barks:                                               # one at a time, politely
		return
	_barks.append({"text": text, "who": who, "age": 0.0})


## The crew, on the walkie-talkie. New orders cut off old ones.
func radio(lines: Array) -> void:
	_radio = lines.duplicate()
	_said = 0.0
	Sound.play("blip", 0.6)


func flash(colour: Color, seconds: float) -> void:
	_flash = colour
	_flash_fades = colour.a / seconds


## Lay out a punch dialogue now, so that no word moves as the next one lands.
func prepare(speech: Speech) -> void:
	var small := 68
	while true:
		_setting = []
		var rows: Array[Array] = [[]]
		var used := 0.0
		for word in speech.words:
			var px := int(small * 1.75) if word.big else small
			var wide := _poster.get_string_size(word.text, HORIZONTAL_ALIGNMENT_LEFT, -1, px).x
			var row: Array = rows[-1]
			if row and (used + wide > WORDS.size.x or row[-1].word.text[-1] in ".?!"):
				rows.append([])
				used = 0.0
			rows[-1].append({"word": word, "size": px, "wide": wide})
			used += wide + small * 0.32
		var tall := 0.0
		for row in rows:
			tall += _tallest(row)
		if tall > WORDS.size.y and small > 34:
			small -= 6
			continue
		var y := WORDS.get_center().y - tall / 2
		for row in rows:
			var width: float = row.reduce(func(sum, w): return sum + w.wide + small * 0.32, -small * 0.32)
			var x := WORDS.get_center().x - width / 2
			y += _tallest(row)
			for w in row:
				w.at = Vector2(x + w.wide / 2, y - w.size * 0.60)
				_setting.append(w)
				x += w.wide + small * 0.32
		return


static func _tallest(row: Array) -> float:
	return row.reduce(func(top, w): return maxf(top, w.size), 0.0) * 1.22


# -- drawing -----------------------------------------------------------------------------------
func _process(dt: float) -> void:
	_time += dt
	for s in _slams:
		s.age += dt
	_slams = _slams.filter(func(s): return s.age < s.life)
	for w in _warnings:
		w.age += dt
	_warnings = _warnings.filter(func(w): return w.age < (0.8 if w.red else 0.5) and is_instance_valid(w.who) and w.who.busy_with_peppu())
	for b in _barks:
		b.age += dt
	_barks = _barks.filter(func(b): return b.age < 1.7 and is_instance_valid(b.who))
	_flash.a = maxf(0, _flash.a - _flash_fades * dt)
	_ghost = maxf(reel.peppu.health, move_toward(_ghost, reel.peppu.health, 28 * dt))
	if _radio and not reel.speech:
		_said += dt
		if _said > 1.2 + 0.045 * str(_radio[0][1]).length():
			_radio.pop_front()
			_said = 0.0
			if _radio:
				Sound.play("blip", 0.6)
	queue_redraw()


func _draw() -> void:
	for b in _barks:
		_draw_bark(b)
	for w in _warnings:
		_draw_warning(w)
	for s in _slams:
		var pop := 1 + 0.9 * maxf(0, 1 - s.age / 0.10)
		_letters(s.word, s.at, s.size, s.fill, minf(1, (s.life - s.age) / 0.15), pop, s.tilt)
	draw_rect(Rect2(Vector2.ZERO, SIZE), _flash)
	if reel.over:
		_draw_card()
		return
	if reel.speech:
		_draw_speech(reel.speech)
		return
	_draw_status()
	if _radio:
		_draw_radio()
	if reel.paused:
		draw_rect(Rect2(Vector2.ZERO, SIZE), Color(INK, 0.7))
		_letters("SAMOSA BREAK", SIZE / 2, 96, GOLD)
		_plain("%s to go on" % Controls.label("pause"), SIZE / 2 + Vector2(0, 90), 24)


## Film-poster lettering: thick outline and a solid block shadow.
func _letters(text: String, centre: Vector2, px: int, fill := CREAM, alpha := 1.0, grow := 1.0, tilt := 0.0) -> void:
	var wide := _poster.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, px).x
	var at := Vector2(-wide / 2, px * 0.42)
	draw_set_transform(centre, tilt, Vector2(grow, grow))
	var edge := maxi(4, px / 7)
	var drop := maxi(2, px / 16)
	for d in range(drop, -1, -maxi(1, drop / 2)):
		draw_string_outline(_poster, at + Vector2(d, d), text, HORIZONTAL_ALIGNMENT_LEFT, -1, px, edge, Color(INK, alpha))
	draw_string(_poster, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, px, Color(fill, alpha))
	draw_set_transform(Vector2.ZERO)


func _plain(text: String, centre: Vector2, px: int, colour := CREAM, face := _body) -> void:
	var at := centre + Vector2(-face.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, px).x / 2, px * 0.35)
	draw_string_outline(face, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, px, 6, INK)
	draw_string(face, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, px, colour)


## A hand-painted bar. ghost is where the value was a moment ago.
func _bar(r: Rect2, share: float, colour: Color, ghost := 0.0) -> void:
	draw_texture_rect(_swash[0], r.grow_individual(18, 13, 18, 13), false, Color(INK, 0.92))
	for part in [[ghost, Color(CREAM, 0.8)], [share, colour]]:
		var cut := clampf(part[0], 0, 1)
		if cut > 0:
			var whole := _swash[1].get_size()
			draw_texture_rect_region(_swash[1], Rect2(r.position - Vector2(0, 3), Vector2(r.size.x * cut, r.size.y + 6)),
				Rect2(0, 0, whole.x * cut, whole.y), part[1])


func _draw_status() -> void:
	var peppu := reel.peppu
	var full := peppu.mass >= 100
	var pulse := 0.5 + 0.5 * sin(_time * 9)
	_bar(Rect2(262, 660, 280, 20), peppu.health / 100, RED if peppu.health <= 30 else LEAF, _ghost / 100)
	_letters("HOT P", Vector2(300, 630), 30)
	var gold := GOLD.lerp(CREAM, pulse) if full else GOLD
	_bar(Rect2(738, 660, 280, 20), peppu.mass / 100, gold)
	_letters("MASS", Vector2(982, 630), 30, gold)
	var tilt := 0.25 * clampf(_flash.a * 3, 0, 1) if _flash.r > _flash.b * 1.5 else 0.0
	var middle := Vector2(640, 650)
	draw_circle(middle, 58, INK)
	draw_circle(middle, 54, gold if full else TEAL)
	draw_set_transform(middle, tilt)
	var round_face := PackedVector2Array()
	var places := PackedVector2Array()
	for i in 40:
		var way := Vector2.from_angle(TAU * i / 40)
		round_face.append(way * 50)
		places.append((FACE.get_center() + way * FACE.size.x / 2) / _portrait.get_size())
	draw_colored_polygon(round_face, Color.WHITE, places, _portrait)
	draw_set_transform(Vector2.ZERO)
	_draw_coconuts()
	_draw_crosshair()


## What is left to throw: the next one, and how many.
func _draw_coconuts() -> void:
	var left := reel.peppu.coconuts
	var c := _nuts.cell("half" if reel.golden else "coconut")
	var size_px := Vector2(c[2], c[3]) * 0.9
	draw_texture_rect(_swash[0], Rect2(1064, 616, 168, 76), false, Color(INK, 0.85))
	draw_texture_rect_region(_nuts.texture, Rect2(Vector2(1110, 654) - size_px / 2, size_px), SpriteAtlas.region(c), Color(1, 1, 1, 1.0 if left else 0.35))
	_letters(str(left), Vector2(1172, 652), 46, CREAM if left else RED)


## Four strokes that open as he throws, and turn gold when somebody is in the way.
func _draw_crosshair() -> void:
	var middle := SIZE / 2
	var gap := 9 + 16 * maxf(0, 1 - reel.peppu.thrown / 0.25)
	var colour := GOLD if reel.aimed() else CREAM
	if reel.peppu.coconuts == 0:
		colour = Color(CREAM, 0.4)
	for way: Vector2 in [Vector2.UP, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT]:
		draw_line(middle + way * (gap - 2), middle + way * (gap + 13), Color(INK, colour.a), 7)
	for way: Vector2 in [Vector2.UP, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT]:
		draw_line(middle + way * gap, middle + way * (gap + 11), colour, 3)


func _draw_warning(w: Dictionary) -> void:
	var who: Foe = w.who
	var where := reel.on_screen(who.position + Vector3(0, 2.25, 0))
	if not where.is_finite() or where.x < 40 or where.x > 1240:
		var side := angle_difference(reel.peppu.heading, (who.at - reel.peppu.at).angle())
		where = Vector2(1200 if side > 0 else 80, 330)
	var pop := 1 + 0.9 * maxf(0, 1 - w.age / 0.10)
	_letters("!!" if w.red else "!", where.clamp(Vector2(60, 150), Vector2(1220, 560)), 104 if w.red else 84, RED if w.red else GOLD, 1.0, pop)


## A key cap with words beside it, centred.
func _prompt(action: String, text: String, centre: Vector2, grow := 1.0) -> void:
	var key: String = Controls.label(action)
	var cap := maxf(34, _caps.get_string_size(key, HORIZONTAL_ALIGNMENT_LEFT, -1, 22).x + 18)
	var wide := cap + 10 + _body.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, 20).x
	draw_set_transform(centre, 0, Vector2(grow, grow))
	draw_texture_rect(_swash[0], Rect2(-wide / 2 - 30, -32, wide + 60, 64), false, Color(INK, 0.8))
	draw_rect(Rect2(-wide / 2, -14, cap, 34), Color8(120, 104, 84))
	draw_rect(Rect2(-wide / 2, -17, cap, 34), CREAM)
	draw_string(_caps, Vector2(-wide / 2, 8), key, HORIZONTAL_ALIGNMENT_CENTER, cap, 22, INK)
	draw_string(_body, Vector2(-wide / 2 + cap + 10, 7), text, HORIZONTAL_ALIGNMENT_LEFT, -1, 20, CREAM)
	draw_set_transform(Vector2.ZERO)


func _draw_radio() -> void:
	var who: String = _radio[0][0]
	var text: String = _radio[0][1]
	var wide := maxf(300, _body.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, 24).x)
	draw_texture_rect(_swash[0], Rect2(640 - wide / 2 - 60, 24, wide + 120, 104), false, Color(INK, 0.88))
	_plain(who, Vector2(640, 54), 20, VOICE[who], _caps)
	_plain(text, Vector2(640, 88), 24)


func _draw_bark(b: Dictionary) -> void:
	var where := reel.on_screen((b.who as Node3D).position + Vector3(0, 2.15, 0))
	if where.is_finite():
		_plain(b.text, where.clamp(Vector2(160, 150), Vector2(1120, 540)), 22)


## Port of mass/brawl/punch.py: time stopped, violet dark, his portrait, and the words landing one by one.
func _draw_speech(speech: Speech) -> void:
	draw_rect(Rect2(Vector2.ZERO, SIZE), Color(DARK, 0.80 * _ease(speech.t / 0.25)))
	draw_texture_rect(_swash[0], Rect2(1280 - 1300 * _ease((speech.t - 0.05) / 0.3), 160, 1320, 400), false, Color(BAND, 0.6))
	var x := -500 + 484 * _ease((speech.t - 0.1) / 0.3) + speech.t * 9
	draw_texture(_portrait, Vector2(x, SIZE.y - 38 - _portrait.get_height()))
	var bars := 62 * _ease(speech.t / 0.2)
	draw_rect(Rect2(0, 0, SIZE.x, bars), Color.BLACK)
	draw_rect(Rect2(0, SIZE.y - bars, SIZE.x, bars), Color.BLACK)
	for w in _setting:
		var word: Speech.Word = w.word
		var age := speech.t - word.at
		if age < 0:
			break
		var pop := (1.5 * maxf(0, 1 - age / 0.13)) if word.big else (0.7 * maxf(0, 1 - age / 0.07))
		_letters(word.text, w.at, w.size, GOLD if word.big else CREAM, 1, 1 + pop)


static func _ease(share: float) -> float:
	return 1 - (1 - clampf(share, 0, 1)) ** 3


func _draw_card() -> void:
	var won := reel.over == "won"
	var shown := _ease(reel.over_for / 0.5)
	draw_rect(Rect2(Vector2.ZERO, SIZE), Color(INK, 0.86 * shown))
	if shown < 0.6:
		return
	_letters("CUT! PRINT IT!" if won else "CUT! CUT!", Vector2(640, 210), 120, GOLD if won else RED, 1, 2.2 - 1.2 * shown)
	if won:
		var s := reel.stats
		_plain("Peppu escapes towards Rocket Talkies. The bridge is on fire. That is Reel 7.", Vector2(640, 330), 24)
		_plain("Time  %d:%02d      Coconuts that met somebody  %d      Parried  %d      Sent flying  %d      Lost to the cow  %d      Takes  %d" % [
			int(reel.age) / 60, int(reel.age) % 60, s.hits, s.parried, s.launched, s.cow, Corridor.takes], Vector2(640, 400), 22, GOLD, _caps)
	else:
		_plain("Sir, you are the hero. The hero cannot lose.", Vector2(640, 330), 26)
		_letters("TAKE %d" % (Corridor.takes + 1), Vector2(640, 410), 64)
	_prompt("confirm", "One more take", Vector2(640, 510))
