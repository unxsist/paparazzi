// Surf: a strip along the shore (UV.y 0 at the water's edge, 1 some 40 m out to sea) of white foam
// that runs in and out, broken up by noise, thinning seaward, over the shallows' turquoise. Over
// the sea, lit (dark at night like the water), blended.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled;

uniform vec4 foam_color : source_color = vec4(1.0, 0.99, 0.96, 0.85);
uniform vec4 shallow_color : source_color = vec4(0.45, 0.86, 0.82, 0.55);
varying vec3 v_wpos;

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), u.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), u.x), u.y);
}

void vertex() { v_wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }

void fragment() {
	float out_ = clamp(UV.y * 2.2, 0.0, 1.0);   // the foam's own 18 m
	// the wash: a line of foam that runs up the beach and back every few seconds
	float wash = 0.5 + 0.5 * sin(TIME * 0.9 + v_wpos.x * 0.02 + v_wpos.z * 0.013);
	float line = smoothstep(0.35, 0.0, abs(out_ - wash * 0.55)) * 0.9;
	float edge = smoothstep(0.25, 0.0, out_);
	// two turned octaves of noise (one alone shows its grid), and streaks along the beach where the
	// last wave broke, drifting in
	vec2 q = v_wpos.xz;
	float n = noise(mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8)) * q * 0.09 + vec2(TIME * 0.15, -TIME * 0.1)) * 0.6
		+ noise(mat2(vec2(0.5, -0.87), vec2(0.87, 0.5)) * q * 0.23 - vec2(TIME * 0.2, TIME * 0.12)) * 0.4;
	float streak = smoothstep(0.6, 1.0, sin(out_ * 24.0 - TIME * 1.2 + n * 5.0) * 0.5 + 0.5) * (1.0 - out_);
	float a = max(edge * (0.6 + 0.4 * n), max(line, streak * 0.5) * smoothstep(0.3, 0.7, n));
	float foam = clamp(a * foam_color.a * (1.0 - out_ * 0.7), 0.0, 1.0);
	float shallow = shallow_color.a * pow(clamp(1.0 - UV.y, 0.0, 1.0), 1.6);   // (clamped: pow of a negative is NaN, a black and blooming seam)
	// the foam over the shallows
	float alpha = foam + shallow * (1.0 - foam);
	ALBEDO = (foam_color.rgb * foam + shallow_color.rgb * shallow * (1.0 - foam)) / max(alpha, 0.001);
	ALPHA = alpha;
	ROUGHNESS = 0.55;
	SPECULAR = 0.3;
}
