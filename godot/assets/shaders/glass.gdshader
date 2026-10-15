// See-through reflective glass: shop windows, upper-floor panes, car windows. A fresnel term makes
// grazing views mirror-like (the concept's shopfronts), straight-on views show the interior.
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

uniform vec4 tint : source_color = vec4(0.75, 0.85, 0.9, 1.0);
uniform float base_alpha : hint_range(0.0, 1.0) = 0.12;
uniform float edge_alpha : hint_range(0.0, 1.0) = 0.85;
uniform float roughness : hint_range(0.0, 1.0) = 0.02;
uniform bool cutaway = true;
uniform float night_glow = 0.0;

#include "res://assets/shaders/cutaway.gdshaderinc"

global uniform float window_level;
global uniform vec4 main_camera;

varying vec3 v_wpos;

void vertex() {
	v_wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	bool main_view = main_camera.w < 0.5 || distance(CAMERA_POSITION_WORLD, main_camera.xyz) < 0.05;
	// The see-through hole around Lou (cutaway.gdshaderinc); glass is blended, so it simply fades.
	float keep = 1.0;
	if (cutaway && main_view && PROJECTION_MATRIX[3][3] < 0.5) {
		keep = 1.0 - cut_amount(SCREEN_UV, VIEWPORT_SIZE, -VERTEX.z, v_wpos.y);
		if (keep <= 0.001) {
			discard;
		}
	}
	float fres = pow(1.0 - clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0), 4.0);
	ALBEDO = tint.rgb * 0.15;
	ALPHA = clamp(mix(base_alpha, edge_alpha, fres), 0.0, 1.0) * keep;
	METALLIC = 0.0;
	ROUGHNESS = roughness;
	SPECULAR = 1.0;
	EMISSION = vec3(1.0, 0.75, 0.45) * night_glow * window_level * 0.4 * keep;
}
