extends SceneTree
## Checks the port against the pygame build. Run from the repo:
##   python -m tools.golden
##   Godot_v4.8-stable_win64_console --headless --path godot -s tests/run.gd
## Exits 1 if anything differs.

var _checks := 0
var _failures := 0
var _sheets := {}                     # held, so that each is read from disk once


func _init() -> void:
	for sheet_name: String in SpriteAtlas.cast().sheets:
		_sheets[sheet_name] = SpriteAtlas.sheet(sheet_name)
	var golden: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://tests/golden.json"))
	_frames(golden.frames)
	_timings(golden.timings)
	_speeches(golden.speeches)
	_clock(golden.clock)
	print("%d checks, %d failures" % [_checks, _failures])
	quit(1 if _failures or _checks < 1000 else 0)


func _same(got, want, what: String) -> void:
	_checks += 1
	if got is float and not is_equal_approx(got, want) or not got is float and got != want:
		_failures += 1
		if _failures <= 20:
			printerr("%s: got %s, want %s" % [what, got, want])


func _frames(rows: Array) -> void:
	for r in rows:
		var what := "%s/%s at %s heading %s" % [r[0], r[1], r[2], r[3]]
		var c := SpriteAtlas.sheet(r[0]).cell(r[1], r[2], r[3])
		_same(c, r[4], what)
		_same(SpriteAtlas.offset_2d(c), Vector2(r[4][4], r[4][5]), what + " offset")
		_same(SpriteAtlas.offset_2d(c, true).x, float(r[5]), what + " flipped")
		# the 3D offset is the same place, measured upwards from the bottom edge
		_same(-SpriteAtlas.offset_3d(c).y - r[4][3], float(r[4][5]), what + " upright")


func _timings(rows: Dictionary) -> void:
	for key: String in rows:
		var s := SpriteAtlas.sheet(key.get_slice("/", 0))
		_same(s.length(key.get_slice("/", 1)), rows[key][0], key + " length")
		_same(s.contact(key.get_slice("/", 1)), rows[key][1], key + " contact")


func _speeches(rows: Array) -> void:
	for r in rows:
		var s := Speech.new(r.line)
		_same(s.fires, r.fires, r.line)
		_same(s.words.map(func(w): return w.text), r.words.map(func(w): return w[0]), r.line)
		for i in s.words.size():
			_same(s.words[i].at, r.words[i][1], r.line + " word %d" % i)
			_same(s.words[i].big, r.words[i][2], r.line + " word %d big" % i)


func _clock(want: Array) -> void:
	var time := GameTime.new()
	for i in want.size():
		if i == 5:
			time.freeze(0.1)
		if i == 20:
			time.slow(0.2, 0.6)
		if i == 30:
			time.slow(0.5, 0.8, 0.4)
		_same(time.step(1.0 / 60), want[i], "clock step %d" % i)
