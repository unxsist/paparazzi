// The county's water (src/World/County.cs): the sea, the lakes, the marina and the pools. Its own
// colour from the vertices, darker where it is deep; moving waves in the normal (four swells and a
// chop, in world space, so the sea is one surface); smooth and wet, so the sky and the sun lie on it.
// Each wave fades out where it would be finer than a few pixels (far off, or from high up): there
// the sea is calm and a little rougher, never a moire of lines.
shader_type spatial;
render_mode depth_draw_opaque, cull_disabled, diffuse_burley, specular_schlick_ggx;

uniform float wave_scale = 1.0;
uniform float chop = 1.0;

varying vec3 v_wpos;

vec3 srgb_to_linear(vec3 c) {
	return mix(pow((c + vec3(0.055)) * (1.0 / 1.055), vec3(2.4)), c * (1.0 / 12.92), lessThan(c, vec3(0.04045)));
}

void vertex() {
	v_wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

vec2 wave(vec2 p, vec2 dir, float k, float speed, float a, float px) {
	float ph = dot(p, dir) * k + TIME * speed;
	return dir * cos(ph) * a * k * (1.0 - smoothstep(0.35, 1.1, k * px));
}

void fragment() {
	vec2 p = v_wpos.xz * wave_scale;
	float px = length(fwidth(p));   // metres of water under one pixel
	vec2 g = vec2(0.0);
	g += wave(p, normalize(vec2(0.8, 0.6)), 0.045, 0.9, 1.4, px);
	g += wave(p, normalize(vec2(-0.3, 1.0)), 0.07, 1.3, 0.8, px);
	g += wave(p, normalize(vec2(1.0, -0.2)), 0.13, 1.9, 0.35, px);
	g += wave(p, normalize(vec2(0.2, 0.9)), 0.21, 2.6, 0.18, px);
	// the chop: small fast ripples
	g += wave(p, normalize(vec2(-0.7, 0.7)), 0.55, 4.1, 0.06 * chop, px);
	g += wave(p, normalize(vec2(0.9, 0.45)), 0.9, 5.3, 0.035 * chop, px);
	vec3 n = normalize(vec3(-g.x, 1.0, -g.y));
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	vec3 base = srgb_to_linear(COLOR.rgb);
	// a touch of the crests lighter, the troughs deeper
	float crest = clamp(0.5 + 0.5 * (g.x + g.y) * 0.6, 0.0, 1.0);
	ALBEDO = base * mix(0.72, 1.05, crest);
	// glossy but not a mirror: a sharper sun on moving ripples sparkles pixel by pixel (and the
	// screen-space reflections flicker on it); the waves too fine to draw become a wider sheen
	ROUGHNESS = mix(0.16, 0.28, smoothstep(0.1, 2.0, px));
	METALLIC = 0.0;
	SPECULAR = 0.65;
}
