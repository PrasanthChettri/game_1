class_name Blood
extends Node3D
## Stage blood: bright red, and fooling nobody. A burst where a blow lands, drops that fly out of it, and splats that
## stay on whatever the drops meet. In game time, so it hangs in the air with everything else in slow motion.

const SPLATS := 140                   # that can lie about at once; then the oldest is used again
const DROPS := 160
const FALL := 10.0
const BURST := 0.16                   # seconds
const RED := Color(0.94, 0.03, 0.06)

var _looks: Array[StandardMaterial3D] = []
var _bursting: Array[StandardMaterial3D] = []         # the same, turned to the camera
var _splats: Array[MeshInstance3D] = []
var _next := 0
var _drops: Array[Dictionary] = []    # {at, vel, size}
var _bursts: Array[Dictionary] = []   # {node, age, size}
var _air := MultiMeshInstance3D.new()


func _ready() -> void:
	for i in 4:
		_looks.append(_look(i))
		_bursting.append(_looks[i].duplicate())
		_bursting[i].billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
		_bursting[i].billboard_keep_scale = true
	for i in SPLATS:
		var splat := MeshInstance3D.new()
		splat.mesh = QuadMesh.new()
		splat.material_override = _looks[i % 4]
		splat.visible = false
		add_child(splat)
		_splats.append(splat)
	var ball := SphereMesh.new()
	ball.radius = 1.0
	ball.height = 2.0
	ball.radial_segments = 8
	ball.rings = 4
	var wet := StandardMaterial3D.new()
	wet.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	wet.albedo_color = RED
	wet.disable_fog = true
	ball.material = wet
	_air.multimesh = MultiMesh.new()
	_air.multimesh.transform_format = MultiMesh.TRANSFORM_3D
	_air.multimesh.mesh = ball
	_air.multimesh.instance_count = DROPS
	_air.multimesh.visible_instance_count = 0
	_air.custom_aabb = AABB(Vector3(-5, -5, -10), Vector3(70, 15, 20))
	add_child(_air)


## One of the four splats in the picture.
func _look(i: int) -> StandardMaterial3D:
	var m := VaultSet.paint("blood", Vector2(0.5, 0.5))
	m.uv1_offset = Vector3(i % 2, i / 2, 0) * 0.5
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
	m.alpha_scissor_threshold = 0.4
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.disable_fog = true
	return m


## Somebody has been hit at `where`, by a blow going `way`. much: 0.3 for a slap, 1.5 for the last one he takes.
func spill(where: Vector3, way: Vector2, much: float) -> void:
	for i in int(5 + 20 * much):
		if _drops.size() >= DROPS:
			break
		var out := Vector3(way.x, 0, way.y) * randf_range(0.3, 4.5) * (0.7 + 0.5 * much)
		var loose := Vector3(randf_range(-1, 1), randf_range(-0.2, 1.3), randf_range(-1, 1)) * (1.4 + 1.3 * much)
		_drops.append({"at": where, "vel": out + loose, "size": randf_range(0.012, 0.034) * (0.8 + 0.4 * much)})
	var burst := MeshInstance3D.new()
	burst.mesh = QuadMesh.new()
	burst.material_override = _bursting.pick_random()
	burst.position = where
	add_child(burst)
	_bursts.append({"node": burst, "age": 0.05, "size": 0.55 + 0.75 * much})
	update(0.0)                                              # to be seen at once: a hit-stop may be about to begin


func update(dt: float) -> void:
	for b in _bursts:
		b.age += dt
		var share: float = clampf(b.age / BURST, 0, 1)
		b.node.scale = Vector3.ONE * b.size * (1 - (1 - share) ** 3)
		if b.age > BURST:
			b.node.queue_free()
	_bursts = _bursts.filter(func(b): return b.age <= BURST)
	for d in _drops:
		d.vel.y -= FALL * dt
		var next: Vector3 = d.at + d.vel * dt
		var facing := _surface(d.at, next)
		if facing:
			_splat(next, facing, d.size)
			d.size = 0.0
		d.at = next
	_drops = _drops.filter(func(d): return d.size > 0)
	_air.multimesh.visible_instance_count = _drops.size()
	for i in _drops.size():
		_air.multimesh.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ONE * _drops[i].size), _drops[i].at))


## Which way the surface faces that lies between two places, or zero.
func _surface(from: Vector3, to: Vector3) -> Vector3:
	if to.y <= 0.02:
		return Vector3.UP
	if to.y >= VaultSet.HIGH - 0.02:
		return Vector3.DOWN
	if Corridor.indoors(Vector2(to.x, to.z), 0.02):
		return Vector3.ZERO
	if Corridor.indoors(Vector2(from.x, to.z), 0.02):
		return Vector3(-signf(to.x - from.x), 0, 0)
	return Vector3(0, 0, -signf(to.z - from.z))


func _splat(where: Vector3, facing: Vector3, drop: float) -> void:
	var splat := _splats[_next]
	var lift := 0.004 + 0.0006 * (_next % 12)                # so that two of them never fight for the same depth
	_next = (_next + 1) % SPLATS
	var up := Vector3.UP if facing.y == 0 else Vector3.RIGHT
	var turned := Basis.looking_at(-facing, up).rotated(facing, randf() * TAU)
	if facing.y > 0:
		where.y = 0
	elif facing.y < 0:
		where.y = VaultSet.HIGH
	splat.transform = Transform3D(turned.scaled_local(Vector3.ONE * drop * randf_range(11, 22)), where + facing * lift)
	splat.visible = true


## How many splats there are to see. For the tests.
func splats() -> int:
	return _splats.filter(func(s): return s.visible).size()
