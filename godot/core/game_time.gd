class_name GameTime
extends RefCounted
## Game time, separate from real time: slow motion and hit-stop.
## Call step() once per physics tick and simulate with what it returns.

var now := 0.0                        # game seconds
var scale := 1.0                      # what the last step used
var _stop := 0.0
var _slows: Array[PackedFloat64Array] = []    # [scale, seconds left, ease-out seconds]


## Stop dead (hit-stop). Overlapping calls keep the longest.
func freeze(seconds: float) -> void:
	_stop = maxf(_stop, seconds)


## Run at `to` for `seconds` of real time, easing back over the last `ease_out`.
func slow(to: float, seconds: float, ease_out := 0.25) -> void:
	_slows.append(PackedFloat64Array([to, seconds, maxf(ease_out, 1e-6)]))


func step(dt: float) -> float:
	if _stop > 0:
		_stop -= dt
		scale = 0.0
		return 0.0
	scale = 1.0
	for i in _slows.size():
		var s := _slows[i]
		scale = minf(scale, 1.0 - (1.0 - s[0]) * minf(1.0, s[1] / s[2]))
		s[1] -= dt
		_slows[i] = s
	_slows = _slows.filter(func(s): return s[1] > 0)
	now += dt * scale
	return dt * scale
