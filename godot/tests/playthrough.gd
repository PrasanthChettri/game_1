extends Node
## The bot plays the corridor to the end, with no window:
##   Godot_v4.8-stable_win64_console --headless --path godot --fixed-fps 60 res://tests/playthrough.tscn -- SEED [slaps]
## Exits 1 unless it wins, after a punch dialogue, with nobody left standing in a wall. With `slaps` the bot does nothing
## but walk up and slap, and only says how that went.


## Every pad button reaches its action, and prompts change to match what is in the player's hands.
func _pad_works() -> bool:
	for action: String in Controls.PAD:
		for down in [true, false]:
			var e := InputEventJoypadButton.new()
			e.button_index = Controls.PAD[action]
			e.pressed = down
			Input.parse_input_event(e)
			Input.flush_buffered_events()
			if Input.is_action_pressed(action) != down or Controls.label(action) != Controls.PAD_LABEL[action]:
				return false
	for action: String in Controls.STICKS:
		var e := InputEventJoypadMotion.new()
		e.axis = Controls.STICKS[action][0]
		e.axis_value = Controls.STICKS[action][1]
		Input.parse_input_event(e)
		Input.flush_buffered_events()
		if not is_equal_approx(Input.get_action_strength(action), 1.0):
			return false
		var let_go := InputEventJoypadMotion.new()
		let_go.axis = e.axis
		Input.parse_input_event(let_go)
	Input.flush_buffered_events()
	return true


func _ready() -> void:
	var pad := _pad_works()
	seed(int(OS.get_cmdline_user_args()[0]) if OS.get_cmdline_user_args() else 1)
	var reel: Corridor = load("res://reels/reel_05_spy/corridor.tscn").instantiate()
	add_child(reel)
	var only_slaps := "slaps" in OS.get_cmdline_user_args()
	reel.rehearse(only_slaps)
	var stuck := 0
	var ticks := 0
	while not reel.over and ticks < 60 * 120:
		await get_tree().physics_frame
		ticks += 1
		if not reel.is_free(reel.peppu.at, Peppu.RADIUS - 0.01):
			stuck += 1
		for foe in reel.foes:
			if not reel.is_free(foe.at, Foe.RADIUS - 0.01):
				stuck += 1
	if not reel.over:
		print("at %s, facing %.1f, foes %s" % [reel.peppu.at, reel.peppu.heading, reel.foes.map(func(f): return [f.at, f.state, f.awake, f.alive])])
	var ok: bool = only_slaps or reel.over == "won" and reel.stats.spoken > 0 and reel.golden and stuck == 0 and pad
	print("%s: %s at x %.0f after %.0f s, health %.0f, stuck %d, pad %s, %s" % ["ok" if ok else "FAILED", reel.over, reel.peppu.at.x, reel.age, reel.peppu.health, stuck, pad, reel.stats])
	reel.queue_free()
	await get_tree().process_frame                       # it has one more tick to make a noise in
	Sound.hush()
	for i in 5:                                          # let the voices stop, or Godot reports them as leaks
		await get_tree().process_frame
		OS.delay_msec(50)
	get_tree().quit(0 if ok else 1)
