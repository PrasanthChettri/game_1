shader_type canvas_item;

// The look of the film: 0 is the flat grey Peppu was fired into, 1 is golden hour with his BGM playing.
uniform float golden : hint_range(0.0, 1.0) = 0.0;

void fragment() {
	vec3 c = texture(TEXTURE, UV).rgb;
	float luma = dot(c, vec3(0.30, 0.59, 0.11));
	vec3 grey = mix(vec3(luma), c, 0.20) * vec3(0.84, 0.95, 1.0);
	grey = mix(grey, c, smoothstep(0.55, 0.75, c.r - max(c.g, c.b)));       // stage blood is red in any film
	vec3 rich = mix(vec3(luma), c, 1.06);
	rich = mix(rich, rich * rich * (3.0 - 2.0 * rich), 0.35) * vec3(1.12, 1.06, 0.96);
	float corner = 1.0 - 0.45 * smoothstep(0.45, 1.0, distance(UV, vec2(0.5)) * 1.35);
	COLOR = vec4(mix(grey, rich, golden) * corner, 1.0);
}
