// The county blockout (src/World/County.cs): flat colours from the vertices (roads, ground) or the
// MultiMesh instances (buildings), lit, with the see-through hole round Lou like every street
// surface (cutaway.gdshaderinc): the opaque pass leaves the hole out, CUT_RING draws its soft rim.

#include "res://assets/shaders/cutaway.gdshaderinc"

uniform bool cutaway = false;
uniform float roughness_value = 0.85;
global uniform vec4 main_camera;

varying vec3 v_wpos;
varying float v_up; // how far up a block (unit box: 0 at its foot, 1 at its top)

void vertex() {
	v_wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_up = clamp(VERTEX.y + 0.5, 0.0, 1.0);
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
	// a little darker toward the ground, so blocks read as solid without textures
	float base = v_up;
	ALBEDO = srgb_to_linear(COLOR.rgb) * mix(0.82, 1.0, base);
	ROUGHNESS = roughness_value;
	SPECULAR = 0.3;
}
