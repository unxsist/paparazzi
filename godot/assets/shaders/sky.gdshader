// The sky (src/Look/TimeOfDay.cs drives it from the clock): a gradient from the horizon to the top,
// the sun as a disc with its glow, and clouds: soft banks low over the horizon, thin streaks high,
// lit warm on the sun's side. The cloud field moves by a uniform the day sets now and then (not
// TIME, so the reflections are not re-rendered every frame).
shader_type sky;

uniform vec3 top_color : source_color = vec3(0.27, 0.55, 0.95);
uniform vec3 horizon_color : source_color = vec3(0.8, 0.88, 0.98);
uniform vec3 ground_color : source_color = vec3(0.5, 0.52, 0.55);
uniform vec3 cloud_lit : source_color = vec3(1.0, 0.96, 0.9);
uniform vec3 cloud_shade : source_color = vec3(0.62, 0.66, 0.78);
uniform float cloud_cover : hint_range(0.0, 1.0) = 0.45;
uniform vec2 cloud_offset = vec2(0.0);
uniform float sun_disc = 0.9995;
uniform float sun_glow = 0.35;
uniform float night = 0.0;

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), u.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), u.x), u.y);
}
float fbm(vec2 p) {
	float v = 0.0, a = 0.5;
	for (int i = 0; i < 5; i++) { v += a * noise(p); p = p * 2.03 + vec2(1.7, 9.2); a *= 0.5; }
	return v;
}

void sky() {
	vec3 d = EYEDIR;
	float h = d.y;
	vec3 col = mix(horizon_color, top_color, pow(clamp(h, 0.0, 1.0), 0.55));
	// a brighter band along the horizon, warmer toward the sun
	vec3 sun = normalize(LIGHT0_DIRECTION);
	float toward = max(dot(normalize(vec3(d.x, 0.0, d.z)), normalize(vec3(sun.x, 0.0, sun.z))), 0.0);
	col += horizon_color * 0.25 * exp(-abs(h) * 14.0) * (0.4 + 0.6 * toward);
	if (h < 0.0) col = mix(horizon_color, ground_color, clamp(-h * 4.0, 0.0, 1.0));
	// the sun: a disc and its glow (none at night)
	float sd = dot(d, sun);
	vec3 sunCol = LIGHT0_COLOR * min(LIGHT0_ENERGY, 4.0);
	if (LIGHT0_ENABLED && !AT_CUBEMAP_PASS) col += sunCol * smoothstep(sun_disc - 0.0004, sun_disc, sd) * 6.0 * (1.0 - night);
	if (LIGHT0_ENABLED) col += sunCol * (pow(max(sd, 0.0), 24.0) * sun_glow + pow(max(sd, 0.0), 4.0) * sun_glow * 0.18) * (1.0 - night);
	// clouds on a plane overhead, seen in perspective
	if (h > 0.0) {
		vec2 uv = d.xz / (h + 0.08) * 0.55 + cloud_offset;
		float shape = fbm(uv * 0.9);
		float wisp = fbm(uv * vec2(0.6, 2.4) + vec2(5.2, 1.3));
		float cover = mix(0.75, 0.35, cloud_cover);
		float c = smoothstep(cover, cover + 0.22, shape) * 0.85 + smoothstep(0.62, 0.8, wisp) * 0.35 * cloud_cover;
		c *= smoothstep(0.0, 0.05, h) * (1.0 - smoothstep(0.55, 1.0, h) * 0.4);
		// lit from the sun's side, darker underneath and away from it
		float lit = 0.45 + 0.55 * pow(max(sd, 0.0), 2.0) + 0.25 * (shape - cover);
		vec3 cc = mix(cloud_shade, cloud_lit, clamp(lit, 0.0, 1.0));
		cc = mix(cc, cc * vec3(0.35, 0.38, 0.55), night);
		col = mix(col, cc, clamp(c, 0.0, 1.0));
	}
	// stars at night
	if (night > 0.0 && h > 0.0) {
		vec2 sp = d.xz / (h + 0.4) * 120.0;
		float s = step(0.996, hash(floor(sp))) * (0.5 + 0.5 * hash(floor(sp) + 3.1));
		col += vec3(s) * night * smoothstep(0.05, 0.3, h);
	}
	COLOR = col;
}
