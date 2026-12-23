extends SceneTree
## The bot finishes the corridor as the game's main scene, then Enter is pressed; everything must begin again.
## Before that, Esc must stop the film and start it again. With `lose` as well as `bot`, Peppu is beaten instead.
##   Godot_v4.8-stable_win64_console --headless --path godot --fixed-fps 60 -s tests/restart.gd -- bot


func _initialize() -> void:
	seed(1)
	change_scene_to_file(ProjectSettings.get_setting("application/run/main_scene"))
	_watch()


func _tap(key: Key) -> void:
	for down in [true, false]:
		var e := InputEventKey.new()
		e.physical_keycode = key
		e.pressed = down
		Input.parse_input_event(e)
	Input.flush_buffered_events()


func _watch() -> void:
	for i in 20:
		await process_frame
	_tap(KEY_ESCAPE)
	var age: float = current_scene.age
	var crowd: int = current_scene.foes.size()
	for i in 20:
		await process_frame
	var held: bool = current_scene.paused and current_scene.age == age
	_tap(KEY_ESCAPE)
	var lose := "lose" in OS.get_cmdline_user_args()
	if lose:                                         # no bot this time: stand near a Husk Boy and take it
		current_scene.peppu.at = Vector2(9, -0.6)          # in front of the one who turns about
		current_scene.peppu.health = 1
	while current_scene == null or current_scene.over.is_empty():
		await process_frame
	held = held and current_scene.over == ("lost" if lose else "won")
	var first := current_scene.get_instance_id()
	while current_scene.over_for < 1.5:
		await process_frame
	var enter := InputEventKey.new()                 # as a person would: a real key, not a named action
	enter.physical_keycode = KEY_ENTER
	enter.pressed = true
	Input.parse_input_event(enter)
	for i in 30:
		await process_frame
		if current_scene and current_scene.get_instance_id() != first:
			break
	await process_frame
	var now := current_scene
	var fresh: bool = now.age < 1 and not now.golden and now.foes.size() == crowd and now.peppu.coconuts + now.stats.thrown == 3 and now.peppu.mass == 0 and now.over == "" and held \
		and now.takes == (2 if lose else 1) and root.get_node("Sound")._duck == 1.0
	print("ok: fresh start" if fresh else "FAILED: left over from the last take: %s" % [[held, now.age, now.golden, now.foes.size(), crowd,
		now.peppu.mass, now.peppu.coconuts, now.over, now.takes]])
	now.queue_free()
	await process_frame                              # it has one more tick to make a noise in
	root.get_node("Sound").hush()
	for i in 5:
		await process_frame
		OS.delay_msec(50)
	quit(0 if fresh else 1)
