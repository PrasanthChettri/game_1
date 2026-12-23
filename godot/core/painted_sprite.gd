class_name PaintedSprite
extends Sprite3D
## A baked sprite standing in a 3D world. Its origin is the point on the ground between the feet; it turns
## to the camera by itself and shows whichever painted heading the camera should be seeing.
## The pygame build's (x, y, z up) is Godot's (x, z, y up), so a heading runs from +X towards +Z.

const BAKED_FROM := PI / 4            # the city camera stood on the +x +y side of every model
const SHADER := preload("res://shaders/painted_sprite.gdshader")

var atlas: SpriteAtlas
var heading := 0.0
var anim := ""
var t := 0.0
var rate := 1.0
var _was := 0.0


static func make(sheet_name: String, first_anim: String) -> PaintedSprite:
	var s := PaintedSprite.new()
	s.wear(sheet_name)
	s.play(first_anim)
	return s


func wear(sheet_name: String) -> void:
	atlas = SpriteAtlas.sheet(sheet_name)
	texture = atlas.texture
	pixel_size = 1.0 / atlas.pixels_per_metre
	centered = false
	region_enabled = true
	extra_cull_margin = 3.0           # the shader turns the quad after Godot has measured it
	var m := ShaderMaterial.new()
	m.shader = SHADER
	m.set_shader_parameter("sheet", texture)
	material_override = m


## Show an animation. Carries on if it is already showing, unless fresh.
func play(next: String, speed := 1.0, fresh := false) -> void:
	if fresh or next != anim:
		anim = next
		t = 0.0
		_was = 0.0
	rate = speed


func tick(dt: float) -> void:
	_was = t
	t += dt * rate


## True on the one step where the current animation's blow lands.
func landed() -> bool:
	var at := atlas.contact(anim)
	return _was < at and at <= t


func finished() -> bool:
	return t >= atlas.length(anim)


func _process(_dt: float) -> void:
	var eye := get_viewport().get_camera_3d()
	if eye == null or anim.is_empty():
		return
	var flip := false
	var seen := 0.0
	if atlas.dirs(anim) > 1:
		var way := eye.global_position - global_position
		seen = heading - atan2(way.z, way.x) + BAKED_FROM
	else:                             # painted once, facing right: mirror it to face left
		flip = Vector3(cos(heading), 0, sin(heading)).dot(eye.global_basis.x) < -0.01
	var c := atlas.cell(anim, t, seen)
	region_rect = SpriteAtlas.region(c)
	flip_h = flip
	offset = SpriteAtlas.offset_3d(c, flip)
