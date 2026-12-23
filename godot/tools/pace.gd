extends Node
## Plays a scene in real time and reports hitches, which an average frame rate hides.
##   Godot_v4.8-stable_win64_console --path godot --disable-vsync res://tools/pace.tscn -- SCENE SECONDS


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var scene: Node = (load(args[0]) as PackedScene).instantiate()
	add_child(scene)
	if scene.has_method("rehearse"):
		scene.call("rehearse")
	var took := PackedFloat64Array()
	var slow := []
	var start := Time.get_ticks_usec()
	var last := start
	while last - start < float(args[1]) * 1e6:
		await get_tree().process_frame
		var now := Time.get_ticks_usec()
		took.append((now - last) / 1000.0)
		if took[-1] > 16.7:
			slow.append("%.0f ms at %.1f s" % [took[-1], (now - start) / 1e6])
		last = now
	took.sort()
	print("%d frames, median %.1f ms, 99.9%% under %.1f ms, over 16.7 ms: %d %s" % [
		took.size(), took[took.size() / 2], took[int(took.size() * 0.999)], slow.size(), slow])
	get_tree().quit()
