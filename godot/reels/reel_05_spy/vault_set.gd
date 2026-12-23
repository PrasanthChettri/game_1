class_name VaultSet
extends Node3D
## The set: a grey vault, a door, a brick tunnel and the shutter at the end. Runs along +X.
## Only looks. What can be walked on is Corridor.ROOMS and Corridor.blocks.

const HIGH := 3.4
const DOOR := 2.4                     # width of the doorway, and nearly its height
const LAMPS := [                      # x, z, colour once the BGM is back
	[2.5, 0.0, Color(1.0, 0.86, 0.62)], [7.5, 0.0, Color(1.0, 0.86, 0.62)], [12.5, 0.0, Color(1.0, 0.86, 0.62)], [17.5, 0.0, Color(1.0, 0.74, 0.36)],
	[23.5, -1.6, Color(1.0, 0.70, 0.36)], [28.5, 1.6, Color(0.30, 0.86, 0.90)], [33.5, -1.6, Color(1.0, 0.62, 0.30)],
	[38.5, 1.6, Color(0.92, 0.42, 0.82)], [43.5, -1.6, Color(0.30, 0.86, 0.90)], [49.0, 0.0, Color(1.0, 0.78, 0.44)]]
const BRICK := Color(0.74, 0.84, 0.94)    # takes some red out of the tunnel, so that people stand out from it
const FIRED := Color(0.78, 0.90, 1.0)     # every lamp before that

var _lamps: Array[OmniLight3D] = []
var _glass: Array[StandardMaterial3D] = []
var _env := Environment.new()
var _door: Node3D
var _shutter: Node3D
var drive: Node3D


static func paint(file: String, repeat := Vector2.ONE) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_texture = load("res://assets/vault/%s.png" % file)
	m.uv1_scale = Vector3(repeat.x, repeat.y, 1)
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
	m.roughness = 1.0
	m.specular_mode = BaseMaterial3D.SPECULAR_DISABLED
	return m


## A soft round shadow to lie on the floor.
static func shadow(radius: float) -> MeshInstance3D:
	var fade := GradientTexture2D.new()
	fade.gradient = Gradient.new()
	fade.gradient.set_color(0, Color(0.05, 0.03, 0.12, 0.75))
	fade.gradient.set_color(1, Color(0.05, 0.03, 0.12, 0.0))
	fade.fill = GradientTexture2D.FILL_RADIAL
	fade.fill_from = Vector2(0.5, 0.5)
	fade.fill_to = Vector2(0.5, 0.0)
	var m := StandardMaterial3D.new()
	m.albedo_texture = fade
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	var quad := MeshInstance3D.new()
	quad.mesh = PlaneMesh.new()
	(quad.mesh as PlaneMesh).size = Vector2(radius, radius) * 2
	quad.material_override = m
	quad.position.y = 0.015
	return quad


func _ready() -> void:
	_env.background_mode = Environment.BG_COLOR
	_env.background_color = Color(0.02, 0.02, 0.04)
	_env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	_env.ambient_light_color = Color(0.42, 0.46, 0.62)
	_env.ambient_light_energy = 0.55
	_env.fog_enabled = true
	_env.fog_light_color = Color(0.05, 0.05, 0.10)
	_env.fog_density = 0.035
	var world := WorldEnvironment.new()
	world.environment = _env
	add_child(world)
	_room(0, 20, 2.4, "wall")
	_room(20, 52, 4.0, "tunnel")
	_end(0, 2.4, 0, "wall", 0.0)
	for side: float in [-1.0, 1.0]:                          # either side of the doorway, seen from both rooms
		_panel(Vector3(19.98, HIGH / 2, side * 1.8), Vector2(1.2, HIGH), -PI / 2, "wall", 0.075, 0.40)
		_panel(Vector3(20.02, HIGH / 2, side * 2.6), Vector2(2.8, HIGH), PI / 2, "tunnel", 0.175, 0.60)
	_panel(Vector3(19.98, 3.0, 0), Vector2(DOOR, 0.8), -PI / 2, "ceiling", 0.6)
	_panel(Vector3(20.02, 3.0, 0), Vector2(DOOR, 0.8), PI / 2, "ceiling", 0.6)
	_door = Node3D.new()
	add_child(_door)
	_panel(Vector3(19.96, 1.3, 0), Vector2(DOOR, 2.6), -PI / 2, "ceiling", 0.6, 0.0, _door)
	_shutter = Node3D.new()
	add_child(_shutter)
	_panel(Vector3(51.9, HIGH / 2, 0), Vector2(8, HIGH), -PI / 2, "shutter", 1.0, 0.0, _shutter)
	var glow := MeshInstance3D.new()                         # daylight waiting behind the shutter
	glow.mesh = QuadMesh.new()
	(glow.mesh as QuadMesh).size = Vector2(8, HIGH)
	var sun := StandardMaterial3D.new()
	sun.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	sun.albedo_color = Color(1.0, 0.82, 0.48)
	sun.disable_fog = true
	glow.material_override = sun
	glow.position = Vector3(52, HIGH / 2, 0)
	glow.rotation.y = -PI / 2
	add_child(glow)
	for lamp in LAMPS:
		_lamp(lamp[0], lamp[1])
	_make_drive()


func _panel(at: Vector3, size: Vector2, turn: float, file: String, repeat: float, start := 0.0, parent: Node3D = self) -> void:
	var quad := MeshInstance3D.new()
	quad.mesh = QuadMesh.new()
	(quad.mesh as QuadMesh).size = size
	var m := paint(file, Vector2(repeat, 1))
	m.uv1_offset.x = start
	if file == "tunnel":
		m.albedo_color = BRICK
	quad.material_override = m
	quad.position = at
	quad.rotation.y = turn
	parent.add_child(quad)


func _end(x: float, half: float, turn_from: float, file: String, start: float) -> void:
	_panel(Vector3(x, HIGH / 2, 0), Vector2(half * 2, HIGH), PI / 2 + turn_from, file, half * 2 / 16, start)


func _room(x0: float, x1: float, half: float, wall: String) -> void:
	var long := x1 - x0
	var mid := (x0 + x1) / 2
	_panel(Vector3(mid, HIGH / 2, -half), Vector2(long, HIGH), 0, wall, long / 16)
	_panel(Vector3(mid, HIGH / 2, half), Vector2(long, HIGH), PI, wall, long / 16, 0.5)
	for up in [false, true]:
		var flat := MeshInstance3D.new()
		flat.mesh = PlaneMesh.new()
		(flat.mesh as PlaneMesh).size = Vector2(long, half * 2)
		flat.material_override = paint("ceiling" if up else "floor", Vector2(long / 4, half / 2))
		flat.position = Vector3(mid, HIGH if up else 0.0, 0)
		flat.rotation.x = PI if up else 0.0
		add_child(flat)


func _lamp(x: float, z: float) -> void:
	var light := OmniLight3D.new()
	light.position = Vector3(x, HIGH - 0.55, z)
	light.omni_range = 7.5
	light.omni_attenuation = 1.1
	light.light_color = FIRED
	light.light_energy = 1.5
	add_child(light)
	_lamps.append(light)
	var tube := MeshInstance3D.new()
	tube.mesh = BoxMesh.new()
	(tube.mesh as BoxMesh).size = Vector3(1.3, 0.09, 0.26)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = FIRED
	tube.material_override = m
	tube.position = Vector3(x, HIGH - 0.10, z)
	add_child(tube)
	_glass.append(m)


## A crate of mangoes, one metre each way.
static func crate() -> Node3D:
	var box := Node3D.new()
	for k in 5:
		var face := MeshInstance3D.new()
		face.mesh = QuadMesh.new()
		face.material_override = paint("crate")
		if k < 4:
			face.rotation.y = k * PI / 2
			face.position = Vector3(sin(k * PI / 2), 1, cos(k * PI / 2)) * 0.5
		else:
			face.rotation.x = -PI / 2
			face.position = Vector3(0, 1, 0)
		box.add_child(face)
	box.add_child(shadow(0.95))
	return box


func _make_drive() -> void:
	drive = Node3D.new()
	drive.position = Vector3(18.5, 1.15, 0)
	var box := MeshInstance3D.new()
	box.mesh = BoxMesh.new()
	(box.mesh as BoxMesh).size = Vector3(0.50, 0.16, 0.36)
	var gold := StandardMaterial3D.new()
	gold.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	gold.albedo_color = Color(1.0, 0.76, 0.22)
	box.material_override = gold
	drive.add_child(box)
	var word := Label3D.new()
	word.text = "BGM"
	word.font = load("res://assets/fonts/Anton-Regular.ttf")
	word.font_size = 64
	word.outline_size = 18
	word.pixel_size = 0.005
	word.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	word.position.y = 0.38
	drive.add_child(word)
	var glow := OmniLight3D.new()
	glow.light_color = Color(1.0, 0.76, 0.3)
	glow.omni_range = 3.0
	drive.add_child(glow)
	add_child(drive)


func _process(dt: float) -> void:
	drive.rotation.y += dt * 1.8


## The BGM is back: colour comes into the lamps from the near end to the far one.
func turn_golden() -> void:
	drive.visible = false
	var change := create_tween().set_parallel()
	for i in _lamps.size():
		var delay := 0.08 * absf(i - 3)
		var energy := 3.4 if i > 3 else 2.0
		change.tween_property(_lamps[i], "light_color", LAMPS[i][2], 0.3).set_delay(delay)
		change.tween_property(_lamps[i], "light_energy", energy, 0.3).set_delay(delay)
		change.tween_property(_glass[i], "albedo_color", (LAMPS[i][2] as Color).lightened(0.5), 0.3).set_delay(delay)
	change.tween_property(_env, "ambient_light_color", Color(0.44, 0.44, 0.66), 0.6)
	change.tween_property(_env, "ambient_light_energy", 0.8, 0.6)
	change.tween_property(_env, "fog_light_color", Color(0.13, 0.07, 0.16), 0.6)
	change.tween_property(_door, "position:y", 2.7, 0.5).set_delay(0.5).set_trans(Tween.TRANS_BACK)


func open_shutter() -> void:
	create_tween().tween_property(_shutter, "position:y", 3.1, 1.4).set_trans(Tween.TRANS_BOUNCE).set_ease(Tween.EASE_OUT)
