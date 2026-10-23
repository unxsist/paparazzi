// The county blockout (src/World/County.cs): flat colours from the vertices (roads, ground) or the
// MultiMesh instances (buildings), lit, with the see-through hole round Lou like every street
// surface (cutaway.gdshaderinc): the opaque pass leaves the hole out, CUT_RING draws its soft rim.

#include "res://assets/shaders/cutaway.gdshaderinc"

uniform bool cutaway = false;
uniform float roughness_value = 0.85;
uniform bool ground_detail = false; // the terrain: broad patches of golden grass and olive scrub, metres across (never a grain)
uniform vec4 haze_color : source_color = vec4(0.0); // the far land fading toward the sky's horizon (its alpha the most it takes)
uniform vec2 haze_range = vec2(1500.0, 6000.0);    // from no haze to all of it, metres from the camera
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
float vnoise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash2(i), hash2(i + vec2(1, 0)), u.x), mix(hash2(i + vec2(0, 1)), hash2(i + vec2(1, 1)), u.x), u.y);
}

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
	// metres of the box under one pixel, along its own axes (taken here, outside every branch:
	// derivatives inside a branch that differs pixel to pixel are undefined)
	vec3 fpx = fwidth(v_local * v_size);
	// a little darker toward the ground, so blocks read as solid without textures
	float base = v_up;
	vec3 albedo = srgb_to_linear(COLOR.rgb) * mix(0.82, 1.0, base);
	if (ground_detail) {
		vec2 p = v_wpos.xz;
		float big = vnoise(p * 0.012) * 0.6 + vnoise(p * 0.031) * 0.4;
		float scrub = smoothstep(0.45, 0.85, vnoise(p * 0.09 + 7.3) * 0.6 + big * 0.4);
		float snowy = smoothstep(0.6, 0.8, min(albedo.r, min(albedo.g, albedo.b)));   // the snow and the bare rock keep their colour
		vec3 d = albedo * (0.85 + 0.28 * big);
		d = mix(d, d * vec3(0.62, 0.8, 0.45), scrub * 0.7);
		albedo = mix(d, albedo, snowy);
	}
	float rough = roughness_value;
	float spec = 0.3;
	vec3 glow = vec3(0.0);
	// a facade (the instance colour's alpha says which: 1 a city block, 0.9 a house, less none):
	// floors of windows, a shopfront at the foot, a parapet; at night some windows lit
	if (facade && COLOR.a > 0.7 && abs(v_nlocal.y) < 0.5) {
		vec3 wall = albedo;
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
		// far off (a bay a few pixels wide) the windows give way to what they average to, the wall
		// and its glass in their share: a grid that fine would shimmer and moire as the camera moves
		float sharp = 1.0 - smoothstep(0.22, 0.55, length(vec2((across_x ? fpx.z : fpx.x) / bay, fpx.y / floor_h)));
		float cover = house ? 0.27 : 0.38;
		vec3 avg = mix(wall * (house ? 1.0 : 0.97), mix(wall * 0.25, vec3(0.20, 0.27, 0.34), 0.65), cover);
		albedo = mix(avg, albedo, sharp);
		rough = mix(mix(roughness_value, 0.12, cover), rough, sharp);
		spec = mix(mix(0.3, 0.7, cover), spec, sharp);
		glow = mix(vec3(1.0, 0.8, 0.56) * 0.75 * cover * window_level, glow, sharp);
	}
	if (facade && COLOR.a > 0.7 && v_nlocal.y > 0.5) {
		float ex = (0.5 - abs(v_local.x)) * v_size.x;
		float ez = (0.5 - abs(v_local.z)) * v_size.z;
		if (COLOR.a < 0.95) {
			// a house's roof seen from up the hill: clay tiles, slate or shingle, its two slopes
			// one in the sun and one not (a pitched roof without the triangles)
			vec3 tile = v_seed < 0.5 ? vec3(0.62, 0.30, 0.20) : v_seed < 0.72 ? vec3(0.42, 0.40, 0.40) : v_seed < 0.88 ? vec3(0.50, 0.37, 0.28) : vec3(0.70, 0.66, 0.58);
			bool along_x = v_size.x > v_size.z;
			float across = along_x ? v_local.z : v_local.x;
			// (the ridge and the eaves anti-aliased: a hard edge a pixel wide would flicker far off)
			float wr = (along_x ? fpx.z / v_size.z : fpx.x / v_size.x) + 1e-4;
			float e = min(ex, ez);
			float we = max(fpx.x, fpx.z) + 1e-4;
			albedo = srgb_to_linear(tile) * mix(0.74, 1.0, smoothstep(-wr, wr, across)) * mix(0.8, 1.0, smoothstep(0.25 - we, 0.25 + we, e));
			rough = 0.8;
		} else {
			// a flat roof: a pale deck of gravel or membrane (some tar-dark), a parapet in the walls' colour
			vec3 deck = v_seed < 0.22 ? vec3(0.30, 0.29, 0.29) : mix(vec3(0.64, 0.62, 0.59), vec3(0.56, 0.57, 0.56), fract(v_seed * 7.0));
			float e = min(ex, ez);
			float we = max(fpx.x, fpx.z) + 1e-4;
			albedo = mix(albedo * 1.08, srgb_to_linear(deck), smoothstep(0.45 - we, 0.45 + we, e));
		}
	}
	float hz = haze_color.a * smoothstep(haze_range.x, haze_range.y, length(VERTEX));
	ALBEDO = albedo * (1.0 - hz);
	ROUGHNESS = rough;
	SPECULAR = spec * (1.0 - hz);
	EMISSION = glow + haze_color.rgb * hz;
}
