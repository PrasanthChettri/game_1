shader_type spatial;
render_mode unshaded, cull_disabled, skip_vertex_transform, shadows_disabled;

// A painted sprite that stands on its anchor and faces the camera.

uniform sampler2D sheet : source_color, filter_nearest, repeat_disable;
// Metres to bring the sprite towards the eye. Feet and wheels are painted a little below the anchor, and
// would otherwise sink into the floor. Moving along the line of sight changes depth and nothing else.
uniform float pull = 0.6;
instance uniform vec4 flash : source_color = vec4(1.0, 1.0, 1.0, 0.0);

void vertex() {
	vec3 at = (VIEW_MATRIX * vec4(MODEL_MATRIX[3].xyz, 1.0)).xyz;
	at.x += VERTEX.x * length(MODEL_MATRIX[0].xyz);
	at.y += VERTEX.y * length(MODEL_MATRIX[1].xyz);
	VERTEX = at * (1.0 - min(pull / length(at), 0.5));
	NORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	vec4 paint = texture(sheet, UV) * COLOR;
	ALBEDO = mix(paint.rgb, flash.rgb, flash.a);
	ALPHA = paint.a;
	ALPHA_SCISSOR_THRESHOLD = 0.4;
}
