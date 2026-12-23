extends Node3D
## Phase 0 test room: every kind of sheet on a lit floor, each standing on a post that marks its anchor.
## The camera looks down 30 degrees, as the city was painted. Pass `eye` after -- to look from head height.

var _actors: Array[PaintedSprite] = []


func _ready() -> void:
	var low := "eye" in OS.get_cmdline_user_args()
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(0.35, 0.42, 0.45)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.6, 0.6, 0.75)
	add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, 30, 0)
	add_child(sun)
	_slab(Vector3(0, -0.05, 0), Vector3(24, 0.1, 24), Color(0.55, 0.47, 0.38))
	var cast := [["auto", "drive"], ["velu_city", "run"], ["husk_city", "run"], ["husk_brawl", "walk"],
		["velu_brawl", "idle"], ["kesavan_brawl", "idle"], ["cow_city", "walk"]]
	var eye := Camera3D.new()
	add_child(eye)
	if low:
		eye.position = Vector3(0, 1.6, 7.5)
	else:
		eye.position = Vector3(0, 5.5, 9.5)
		eye.rotation_degrees.x = -30
	for i in cast.size():
		var at := Vector3((i - 3) * 1.9, 0, 0)
		var s := PaintedSprite.make(cast[i][0], cast[i][1])
		s.position = at
		if low and s.atlas.camera == "city":
			s.scale.y = 1 / cos(PI / 6)         # painted from above, so heights came out short
		add_child(s)
		_actors.append(s)
		_slab(at + Vector3(0, 0.005, 0), Vector3(1.4, 0.01, 0.04), Color.RED)
		_slab(at + Vector3(0, 0.005, 0), Vector3(0.04, 0.01, 1.4), Color.RED)


func _slab(at: Vector3, size: Vector3, colour: Color) -> void:
	var box := MeshInstance3D.new()
	box.mesh = BoxMesh.new()
	(box.mesh as BoxMesh).size = size
	var m := StandardMaterial3D.new()
	m.albedo_color = colour
	box.material_override = m
	box.position = at
	add_child(box)


func _process(dt: float) -> void:
	for s in _actors:
		s.tick(dt)
		s.heading += dt * 1.2
