class_name SpriteAtlas
extends RefCounted
## One baked sheet: the texture, the table of cells, and what mass/cast.py says about each animation.
## A cell is [x, y, w, h, ox, oy]: where it is in the texture, and where its top-left corner sits
## relative to the point on the ground between the feet (y down, in pixels).

static var _cast := {}
static var _shared := {}              # name -> WeakRef, so a sheet leaves memory with the last scene that used it

var name: String
var texture: Texture2D
var camera: String                    # "city" (from 30 degrees above), "brawl" (side on) or "flat"
var pixels_per_metre: float
var _table: Dictionary
var _anims: Dictionary


## Everything bake/export_godot.py wrote about sheets, moves and sounds.
static func cast() -> Dictionary:
	if _cast.is_empty():
		_cast = (load("res://assets/cast.json") as JSON).data
	return _cast


## The sheet of this name, loaded once however many sprites use it.
static func sheet(sheet_name: String) -> SpriteAtlas:
	var known: WeakRef = _shared.get(sheet_name)
	var atlas: SpriteAtlas = known.get_ref() if known else null
	if atlas == null:
		atlas = SpriteAtlas.new(sheet_name)
		_shared[sheet_name] = weakref(atlas)
	return atlas


func _init(sheet_name: String) -> void:
	var spec: Dictionary = cast().sheets[sheet_name]
	name = sheet_name
	camera = spec.camera
	pixels_per_metre = spec.scale
	_anims = spec.anims
	_table = (load("res://assets/sprites/%s.json" % sheet_name) as JSON).data
	texture = load("res://assets/sprites/%s.png" % sheet_name)


func dirs(anim: String) -> int:
	return int(_anims[anim].dirs)


## Which frame shows at t seconds.
func index(anim: String, t: float) -> int:
	var frames := int(_anims[anim].frames)
	var i := int(maxf(0.0, t) * _anims[anim].fps)
	return i % frames if _anims[anim].loop else mini(i, frames - 1)


func length(anim: String) -> float:
	return _anims[anim].frames / _anims[anim].fps


func loops(anim: String) -> bool:
	return _anims[anim].loop


## Seconds from the start of anim to the moment the blow lands.
func contact(anim: String) -> float:
	return _anims[anim].contact / _anims[anim].fps


## heading is in radians from +x towards +y, as the baked camera saw it.
func cell(anim: String, t := 0.0, heading := 0.0) -> Array:
	var n := dirs(anim)
	return _table[anim][posmod(roundi(heading / TAU * n), n)][index(anim, t)]


static func region(c: Array) -> Rect2:
	return Rect2(c[0], c[1], c[2], c[3])


## For a Sprite2D or Sprite3D with centered off. Sprite3D counts y upwards from the cell's bottom edge.
static func offset_2d(c: Array, flip := false) -> Vector2:
	return Vector2(-c[4] - c[2] if flip else c[4], c[5])


static func offset_3d(c: Array, flip := false) -> Vector2:
	return Vector2(-c[4] - c[2] if flip else c[4], -(c[5] + c[3]))
