// The county blockout (src/World/County.cs): flat colours from the vertices (roads, ground) or the
// MultiMesh instances (buildings), lit, with the see-through hole round Lou like every street
// surface (cutaway.gdshaderinc): the opaque pass leaves the hole out, CUT_RING draws its soft rim.

#include "res://assets/shaders/cutaway.gdshaderinc"

uniform bool cutaway = false;
uniform float roughness_value = 0.85;
uniform bool facade = false; // the buildings' material: windows, shopfronts, parapets (the instance colour's alpha says which kind)
global uniform vec4 main_camera;
global uniform float window_level; // 0 by day, 1 with every window lit (TimeOfDay)

varying vec3 v_wpos;
varying float v_up; // how far up a block (unit box: 0 at its foot, 1 at its top)
varying vec3 v_local; // the unit box's own coordinates, -0.5..0.5
varying vec3 v_nlocal; // its face's normal, in the box
varying vec3 v_size; // the block's size in metres (the instance's scale)
varying float v_seed; // a number per block (which windows are lit)

void vertex() {
	v_wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_up = clamp(VERTEX.y + 0.5, 0.0, 1.0);
	v_local = VERTEX;
	v_nlocal = NORMAL;
	v_size = vec3(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[1].xyz), length(MODEL_MATRIX[2].xyz));
	v_seed = fract(sin(dot(MODEL_MATRIX[3].xz, vec2(12.9898, 78.233))) * 43758.5453);
}

float hash2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }

vec3 srgb_to_linear(vec3 c) {
	return mix(pow((c + vec3(0.055)) * (1.0 / 1.055), vec3(2.4)), c * (1.0 / 12.92), lessThan(c, vec3(0.04045)));
}

void fragment() {
	bool main_view = main_camera.w < 0.5 || distance(CAMERA_POSITION_WORLD, main_camera.xyz) < 0.05;
	float cut = cutaway && main_view && CAMERA_POSITION_WORLD.y > -0.01 && PROJECTION_MATRIX[3][3] < 0.5
		? cut_amount(SCREEN_UV, VIEWPORT_SIZE, -VERTEX.z, v_wpos.y) : 0.0;
#ifdef CUT_RING
	if (cut <= 0.001 || cut >= 0.999) {
		discard;
	}
	ALPHA = 1.0 - cut;
#else
	if (cut > 0.001) {
		discard;
	}
#endif
#ifdef TWO_SIDED
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;
	}
#endif
	// a little darker toward the ground, so blocks read as solid without textures
	float base = v_up;
	vec3 albedo = srgb_to_linear(COLOR.rgb) * mix(0.82, 1.0, base);
	float rough = roughness_value;
	float spec = 0.3;
	vec3 glow = vec3(0.0);
	// a facade (the instance colour's alpha says which: 1 a city block, 0.9 a house, less none):
	// floors of windows, a shopfront at the foot, a parapet; at night some windows lit
	if (facade && COLOR.a > 0.7 && abs(v_nlocal.y) < 0.5) {
		bool house = COLOR.a < 0.95;
		bool across_x = abs(v_nlocal.x) > 0.5;
		float width = across_x ? v_size.z : v_size.x;
		float a = (across_x ? v_local.z : v_local.x) * width;     // metres along the face, 0 its middle
		float h = (v_local.y + 0.5) * v_size.y;                    // metres up from its foot
		float edge = width * 0.5 - abs(a);
		float floor_h = house ? 2.9 : 3.3;
		float bay = house ? 3.2 : 2.6;
		float foot = house ? 0.9 : 4.2;
		vec2 cell = vec2((a + 500.0) / bay, (h - foot) / floor_h);
		vec2 f = fract(cell);
		float wx = house ? 0.26 : 0.17;
		bool window = h > foot && h < v_size.y - 0.9 && edge > 0.7 && f.x > wx && f.x < 1.0 - wx && f.y > 0.24 && f.y < (house ? 0.8 : 0.82);
		bool shop = !house && v_size.y > 5.0 && h > 0.35 && h < 3.3 && edge > 1.0 && fract((a + 500.0) / 5.2) > 0.07 && fract((a + 500.0) / 5.2) < 0.93;
		float band = (!house && h > foot && fract(cell.y) < 0.05 && edge > 0.4) ? 0.88 : 1.0;   // the floor lines
		if (h > v_size.y - 0.9 && h < v_size.y - 0.75) band = 0.8;   // under the parapet
		albedo *= band;
		if (window || shop) {
			vec3 glass = mix(albedo * 0.25, vec3(0.20, 0.27, 0.34), 0.65);
			albedo = shop ? mix(glass, vec3(0.13, 0.14, 0.15), 0.4) : glass;
			rough = 0.12;
			spec = 0.7;
			float lit = hash2(floor(cell) + v_seed * 97.0);
			float on = shop ? step(0.25, lit) : step(house ? 0.45 : 0.52, lit);
			vec3 warm = mix(vec3(1.0, 0.74, 0.42), vec3(0.95, 0.88, 0.72), hash2(floor(cell) * 1.7 + v_seed));
			glow = warm * on * window_level * (shop ? 2.2 : 1.5);
		}
	}
	if (facade && COLOR.a > 0.7 && v_nlocal.y > 0.5) {
		// the roof: a lighter parapet round a darker deck
		float ex = (0.5 - abs(v_local.x)) * v_size.x;
		float ez = (0.5 - abs(v_local.z)) * v_size.z;
		albedo *= min(ex, ez) < 0.45 ? 1.08 : 0.86;
	}
	ALBEDO = albedo;
	ROUGHNESS = rough;
	SPECULAR = spec;
	EMISSION = glow;
}
