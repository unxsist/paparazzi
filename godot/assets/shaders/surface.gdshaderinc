// The Flash! surface: every model's material becomes this (see src/World/Surfaces.cs).
// Base colour from the Blender material, vertex-colour masks baked in Blender (R ambient occlusion,
// G edge wear, B grime, A sway), world-space tiling detail for big surfaces, height grime on walls,
// time-of-day emission for neon and lit windows, and the soft see-through hole around Lou.

uniform vec4 albedo : source_color = vec4(1.0);
uniform float roughness : hint_range(0.0, 1.0) = 0.7;
uniform float metallic : hint_range(0.0, 1.0) = 0.0;
uniform float specular : hint_range(0.0, 1.0) = 0.5;
uniform sampler2D albedo_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool use_albedo_texture = false;
uniform sampler2D detail_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D detail_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool use_detail_albedo = false;
uniform bool use_detail_normal = false;
uniform vec3 detail_mean = vec3(0.5);
uniform float detail_repeat_m = 4.0;
uniform float detail_albedo_mix : hint_range(0.0, 1.0) = 1.0;
uniform float detail_normal_strength = 0.7;
uniform bool has_masks = false;
uniform float ao_albedo = 0.35;
uniform float wear_strength = 0.25;
uniform vec3 grime_tint : source_color = vec3(0.55, 0.45, 0.36);
uniform float grime_strength = 0.5;
uniform float base_grime = 0.0;
uniform int emission_mode = 0;
uniform float emission_energy = 1.0;
uniform bool cutaway = true;
uniform float sss = 0.0;
uniform float clearcoat = 0.0;
uniform float rim = 0.0;
uniform float lit = 1.0; // traffic-light lamps get their own material copy and switch this

global uniform vec4 cut_params;
global uniform float neon_level;
global uniform float window_level;

varying vec3 v_wpos;
varying vec3 v_wnrm;

void vertex() {
	v_wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wnrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

float ign(vec2 p) {
	return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715))));
}

void fragment() {
	// The see-through hole: fragments in front of Lou, inside a soft screen circle around him,
	// dissolve with a dither. Only for the main perspective camera (shadow maps are orthographic).
	if (cutaway && cut_params.z > 0.0 && PROJECTION_MATRIX[3][3] < 0.5) {
		float depth = -VERTEX.z;
		if (depth < cut_params.w - 1.5) {
			vec2 d = SCREEN_UV - cut_params.xy;
			d.x *= VIEWPORT_SIZE.x / VIEWPORT_SIZE.y;
			float r = length(d) / cut_params.z;
			float keep = smoothstep(0.55, 1.0, r);
			if (keep < ign(FRAGCOORD.xy)) {
				discard;
			}
		}
	}
	vec3 n = normalize(v_wnrm);
	vec3 w = pow(abs(n), vec3(4.0));
	w /= (w.x + w.y + w.z);
	vec3 p = v_wpos / detail_repeat_m;

	vec3 base = albedo.rgb;
	if (use_albedo_texture) {
		base *= texture(albedo_texture, UV).rgb;
	}
	float detail_lum = 1.0;
	if (use_detail_albedo) {
		vec3 dcol = texture(detail_albedo, p.zy).rgb * w.x + texture(detail_albedo, p.xz).rgb * w.y + texture(detail_albedo, p.xy).rgb * w.z;
		vec3 rel = dcol / max(detail_mean, vec3(0.02));
		base = mix(base, base * rel, detail_albedo_mix);
		detail_lum = dot(rel, vec3(0.3333));
	}
	vec4 m = has_masks ? COLOR : vec4(1.0, 0.0, 0.0, 1.0);
	float ao = m.r;
	float wear = m.g;
	float wall = 1.0 - abs(n.y);
	float hgrime = wall * base_grime * (1.0 - smoothstep(0.0, 1.6, v_wpos.y));
	float grime = clamp(m.b + hgrime, 0.0, 1.0) * clamp(0.55 + 0.7 * (1.0 - detail_lum), 0.0, 1.25);
	base = mix(base, base * grime_tint, clamp(grime * grime_strength, 0.0, 1.0));
	base = mix(base, base * 1.18 + 0.04, wear * wear_strength);
	base *= mix(1.0, ao, ao_albedo);

	ALBEDO = base;
	AO = ao;
	AO_LIGHT_AFFECT = 0.2;
	ROUGHNESS = clamp(roughness + grime * 0.12 - wear * 0.1, 0.03, 1.0);
	METALLIC = metallic;
	SPECULAR = specular;

	if (use_detail_normal) {
		vec3 tx = texture(detail_normal, p.zy).xyz * 2.0 - 1.0;
		vec3 ty = texture(detail_normal, p.xz).xyz * 2.0 - 1.0;
		vec3 tz = texture(detail_normal, p.xy).xyz * 2.0 - 1.0;
		tx.xy *= detail_normal_strength;
		ty.xy *= detail_normal_strength;
		tz.xy *= detail_normal_strength;
		// Whiteout triplanar blend (after Ben Golus).
		tx = vec3(tx.xy + n.zy, abs(tx.z) * n.x);
		ty = vec3(ty.xy + n.xz, abs(ty.z) * n.y);
		tz = vec3(tz.xy + n.xy, abs(tz.z) * n.z);
		vec3 wn = normalize(tx.zyx * w.x + ty.xzy * w.y + tz.xyz * w.z);
		NORMAL = normalize((VIEW_MATRIX * vec4(wn, 0.0)).xyz);
	}
	if (emission_mode == 1) {
		EMISSION = albedo.rgb * emission_energy * mix(0.4, 9.0, neon_level) * lit;
	} else if (emission_mode == 2) {
		EMISSION = mix(albedo.rgb, vec3(1.0, 0.72, 0.42), 0.6) * emission_energy * 3.2 * window_level * lit;
	}
	if (sss > 0.0) {
		SSS_STRENGTH = sss;
	}
	if (clearcoat > 0.0) {
		CLEARCOAT = clearcoat;
		CLEARCOAT_ROUGHNESS = 0.08;
	}
	if (rim > 0.0) {
		RIM = rim;
		RIM_TINT = 0.6;
	}
}
