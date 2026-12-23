extends Node
## Plays a scene and photographs it. Needs a real window, because --headless draws nothing.
##   Godot_v4.8-stable_win64_console --path godot --fixed-fps 60 res://tools/film.tscn -- SCENE OUT_DIR SECONDS[,SECONDS...]
## If the scene has a method called `rehearse`, it is called first, so that it can play itself.


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var scene: Node = (load(args[0]) as PackedScene).instantiate()
	add_child(scene)
	if scene.has_method("rehearse"):
		scene.call("rehearse")
	var frame := 0
	for at in args[2].split_floats(","):
		while frame < roundi(at * 60):
			await get_tree().process_frame
			frame += 1
		await RenderingServer.frame_post_draw
		var file := "%s/%06.2f.png" % [args[1], at]
		var failed := get_viewport().get_texture().get_image().save_png(file)
		print("cannot save " + file if failed else file)
	get_tree().quit()
