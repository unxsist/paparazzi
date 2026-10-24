// The county blockout's ground and roads (src/World/County.cs): flat vertex colours, both faces
// (the ground's triangles come in either winding), never cut by the see-through hole. With
// ground_detail the ground is not one flat colour: broad patches lighter and darker, greener and
// drier, metres across (never a grain at the pixel: the look is crisp); in the city (the vertex
// colour's alpha under 0.6) concrete with a parking lot's asphalt here, a lawn there; on wild land
// (alpha 0.9) golden grass and darker olive scrub.
shader_type spatial;
render_mode depth_draw_opaque, cull_disabled, diffuse_burley, specular_schlick_ggx;

uniform float roughness_value = 0.9;
uniform bool ground_detail = false;
// the roads (road_detail): vertex alpha 0.7 is asphalt, 0.6 a sidewalk or a shoulder: the districts'
// own asphalt and paving textures over the vertex colour, world-aligned, as CountyDetail's streets
uniform bool road_detail = false;
uniform sampler2D asphalt_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D paving_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 asphalt_mean = vec3(0.5);
uniform vec3 paving_mean = vec3(0.5);

varying vec3 v_wpos;

vec3 srgb_to_linear(vec3 c) {
	return mix(pow((c + vec3(0.055)) * (1.0 / 1.055), vec3(2.4)), c * (1.0 / 12.92), lessThan(c, vec3(0.04045)));
}

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), u.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), u.x), u.y);
}

void vertex() { v_wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }

void fragment() {
	vec3 c = srgb_to_linear(COLOR.rgb);
	if (ground_detail) {
		vec2 p = v_wpos.xz;
		float big = noise(p * 0.012) * 0.6 + noise(p * 0.031) * 0.4;
		float mid = noise(p * 0.09 + 7.3);
		c *= 0.85 + 0.28 * big;
		// greener in the hollows, drier on the rises: the land reads as land, not paper
		// (out on the hills, golden grass and darker olive scrub; softer in the city)
		float green = smoothstep(0.45, 0.85, mid * 0.6 + big * 0.4);
		bool land = abs(COLOR.a - 0.9) < 0.04;
		c = mix(c, c * (land ? vec3(0.7, 0.86, 0.5) : vec3(0.86, 1.0, 0.78)), green * (land ? 0.75 : 0.55));
		c = mix(c, c * vec3(1.06, 1.0, 0.9), (1.0 - green) * smoothstep(0.6, 0.95, big) * 0.4);
		// (the city's lots and lawns: their noise and its derivatives outside the branch below)
		float lot = noise(p * 0.028 + 11.0) * 0.75 + noise(p * 0.11) * 0.25;
		float lawn = noise(p * 0.045 - 5.0) * 0.8 + noise(p * 0.13 + 2.0) * 0.2;
		// their edges a metre soft, and never thinner than a pixel or two (no crawling edges far off)
		float wl = 0.012 + fwidth(lot) * 1.5;
		float wg = 0.012 + fwidth(lawn) * 1.5;
		if (COLOR.a < 0.6) {
			c = mix(c, c * vec3(0.68, 0.67, 0.69), smoothstep(0.6 - wl, 0.6 + wl, lot));
			c = mix(c, srgb_to_linear(vec3(0.55, 0.64, 0.36)), smoothstep(0.67 - wg, 0.67 + wg, lawn) * 0.9);
		}
	}
	float rough = roughness_value;
	if (road_detail) {
		vec2 q = v_wpos.xz / 4.0;
		if (abs(COLOR.a - 0.7) < 0.04) {
			vec3 t = texture(asphalt_tex, q).rgb / max(asphalt_mean, vec3(0.02));
			c *= mix(vec3(1.0), t, 0.85);
			rough = 0.55;
		} else if (abs(COLOR.a - 0.6) < 0.04) {
			vec3 t = texture(paving_tex, q).rgb / max(paving_mean, vec3(0.02));
			c *= mix(vec3(1.0), t, 0.9);
			rough = 0.75;
		}
	}
	ALBEDO = c;
	ROUGHNESS = rough;
	SPECULAR = 0.25;
}
