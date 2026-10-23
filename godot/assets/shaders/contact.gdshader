// A building's contact shade (src/World/County.Dressing.cs): a soft darkening of the ground round its
// foot, so a block stands on the street instead of floating over it (and far off, past the sun's
// shadows, still reads as solid). A unit quad per building, a little bigger than its footprint.
shader_type spatial;
render_mode blend_mul, depth_draw_never, cull_disabled, unshaded, shadows_disabled, fog_disabled;

uniform float strength = 0.42;
varying vec2 v_local;

void vertex() { v_local = VERTEX.xz; }

void fragment() {
	vec2 q = abs(v_local) * 2.0;           // 0 in the middle, 1 at the edge
	float d = max(q.x, q.y);
	float shade = (1.0 - smoothstep(0.55, 1.0, d)) * strength;
	ALBEDO = vec3(1.0 - shade);
}
