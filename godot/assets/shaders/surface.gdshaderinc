// The Flash! surface: every model's material becomes this (see src/World/Surfaces.cs).
// Base colour from the Blender material, vertex-colour masks baked in Blender (R ambient occlusion,
// G edge wear, B grime, A sway), world-space tiling detail for big surfaces, height grime on walls,
// time-of-day emission for neon and lit windows, the see-through hole around Lou, and the
// street mirror from src/Look/PlanarReflection.cs. Define FAR for the backdrop: no scene fog, its own haze.
// Define FACE for painted character skin: the eyes, brows and mouth drawn on it (face_paint.gdshaderinc).
// Define CUT_RING for the see-through hole's soft rim: a blended pass drawn only where the hole is
// part-way (surface_ring.gdshader, on the few objects in the hole: src/Look/Cutaway.cs).

#include "res://assets/shaders/cutaway.gdshaderinc"

#ifdef FACE
#include "res://assets/shaders/face_paint.gdshaderinc"
#endif

#ifdef MESHYFACE
// A Meshy character's baked face (blender/meshy_face.py found it): a control map on the texture
// says where each texel is inside an eye or the mouth (R, G across and up in -1.5..1.5, B inside a
// feature, A which: 0.25 left eye, 0.5 right eye, 1 mouth). Npc/Face.cs drives the same fd_
// uniforms as the painted faces: lids come down over the eyes to blink, a mouth opens to talk.
uniform sampler2D mf_map : filter_linear, repeat_disable, hint_default_black;
uniform float mf_eyes = 0.0;
uniform vec3 mf_lid : source_color = vec3(0.85, 0.65, 0.55);
uniform vec3 mf_lash : source_color = vec3(0.07, 0.05, 0.05);
uniform vec3 mf_inner : source_color = vec3(0.36, 0.09, 0.1);
uniform vec4 fd_eyes = vec4(0.0);   // blink left, right, gaze x, y
uniform vec4 fd_mouth = vec4(0.0);  // open, smile, round, asym

// the lid over an eye (q: where in the eye, -1..1 across and up), and how much of it covers (for the normal map)
vec3 mf_lidded(vec3 base, vec2 q, float blink, out float cover) {
	cover = 0.0;
	if (blink < 0.02) {
		return base;
	}
	// the upper lid's edge comes down from the top of the eye to where it meets the lower lid, a
	// little low; closing, it curves down like a smile (the cartoon closed eye)
	float edge = mix(1.05, -0.32, blink) - 0.3 * blink * (1.0 - q.x * q.x);
	// closing, the lid grows past the painted eye's outline and top lashes
	float grow = mix(1.0, 1.28, smoothstep(0.6, 1.0, blink));
	float inside = smoothstep(1.08 * grow, 0.94 * grow, length(q * vec2(1.0, 0.9)));
	float upper = step(edge, q.y);
	float lower = smoothstep(0.82, 1.0, blink) * (1.0 - upper);
	cover = (upper + lower) * inside;
	vec3 col = mix(base, mf_lid * (0.95 + 0.05 * q.y), cover);
	float lash = smoothstep(0.16, 0.03, abs(q.y - edge)) * inside * smoothstep(0.05, 0.3, blink) * smoothstep(1.0, 0.75, abs(q.x));
	return mix(col, mf_lash, lash);
}

vec3 mf_open_mouth(vec3 base, vec2 q, float open, float round_) {
	if (open < 0.05) {
		return base;
	}
	float h = 0.35 + 1.5 * open;          // half its height, in the drawn mouth's half-heights
	vec2 e = vec2(q.x / mix(0.9, 0.6, round_), (q.y + 0.15) / h);
	float r = length(e);
	if (r > 1.0) {
		return base;
	}
	vec3 col = mf_inner;
	col = mix(col, vec3(0.93, 0.91, 0.87), step(0.62, e.y) * smoothstep(0.25, 0.4, open));   // the top teeth
	col = mix(col, vec3(0.78, 0.33, 0.35), smoothstep(-0.35, -0.75, e.y));                   // the tongue
	return mix(base, col, smoothstep(1.0, 0.86, r));
}
#endif

uniform vec4 albedo : source_color = vec4(1.0);
// Merged kit meshes (src/World/KitBatch.cs): surfaces of one kind share a material and carry their
// own colour in CUSTOM0 (linear), so a building is a handful of draws instead of seventy.
uniform bool albedo_from_custom = false;
uniform float roughness : hint_range(0.0, 1.0) = 0.7;
uniform float metallic : hint_range(0.0, 1.0) = 0.0;
uniform float specular : hint_range(0.0, 1.0) = 0.5;
uniform sampler2D albedo_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool use_albedo_texture = false;
// a tangent-space normal map in the model's own UVs (the Meshy characters and vehicles)
uniform sampler2D normal_texture : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool use_normal_texture = false;
uniform float normal_texture_strength = 1.0;
// and its occlusion-roughness-metal map (glTF packing: G roughness, B metal): the vehicles' paint shines, their tyres do not
uniform sampler2D orm_texture : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool use_orm_texture = false;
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
// Character skin: B is a soft tint amount and A picks it (1 grime_tint, a five o'clock shadow; 0 blush_tint).
uniform bool tint_by_alpha = false;
uniform vec3 blush_tint : source_color = vec3(1.0, 0.70, 0.68);
uniform int emission_mode = 0;
uniform float emission_energy = 1.0;
uniform bool cutaway = true;
uniform float sss = 0.0;
uniform float clearcoat = 0.0;
uniform float rim = 0.0;
// Wetness: vertex A is dryness on non-foliage (1 dry, 0 soaked); asphalt also gets world-space puddles.
uniform bool alpha_is_sway = false;
uniform float wet_capable = 0.0;
uniform float porosity = 0.5;
uniform float puddle_amount = 0.0;
uniform sampler2D puddle_noise : filter_linear_mipmap, repeat_enable;
uniform float clearcoat_roughness = 0.08;
uniform float lit = 1.0; // traffic-light lamps get their own material copy and switch this
uniform float planar = 0.0; // how much of the street mirror this surface shows (asphalt 1)

global uniform float neon_level;
global uniform float window_level;
global uniform float wet_level;
global uniform sampler2D planar_tex : filter_linear, repeat_disable;
global uniform float planar_on;
global uniform float planar_gain;
global uniform float planar_strength;
global uniform vec4 planar_sky; // the sky the street mirrors, linear (the mirror image itself has no sky: alpha 0)
global uniform vec4 planar_horizon;
global uniform mat4 planar_vp; // the mirror camera's view-projection (PlanarReflection.cs)
global uniform vec4 haze_color;
global uniform float haze_amount;
global uniform vec4 sun_dir;  // toward the sun
global uniform vec4 haze_sun; // rgb the haze looking into the sun, a its amount there
global uniform vec4 main_camera; // xyz the game camera, w 1 when set (by PlanarReflection)

varying vec3 v_wpos;
varying vec3 v_wnrm;
varying vec3 v_albedo;

void vertex() {
	v_wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wnrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	v_albedo = albedo_from_custom ? CUSTOM0.rgb : albedo.rgb;
}

void fragment() {
	// The mirror camera sits below the road plane (y = 0): it must not see the street's underside.
	// The see-through hole and the street mirror are for the game camera only, not for reflection
	// probes, the mirror camera or shadow maps.
	bool main_view = main_camera.w < 0.5 || distance(CAMERA_POSITION_WORLD, main_camera.xyz) < 0.05;
	bool mirror_pass = CAMERA_POSITION_WORLD.y < -0.01;
	if (mirror_pass && v_wpos.y < 0.02) {
		discard;
	}
	// The see-through hole: what is in front of Lou inside a screen circle around him. The opaque
	// pass leaves out everything the hole touches; the ring pass draws its soft rim back in, blended
	// (a dithered fade read as grain). Only for the main perspective camera (shadow maps are orthographic).
	float cut = cutaway && main_view && !mirror_pass && PROJECTION_MATRIX[3][3] < 0.5
		? cut_amount(SCREEN_UV, VIEWPORT_SIZE, -VERTEX.z, v_wpos.y) : 0.0;
#ifdef CUT_RING
	if (cut <= 0.001 || cut >= 0.999) {
		discard;
	}
#else
	if (cut > 0.001) {
		discard;
	}
#endif
	vec3 n = normalize(v_wnrm);
	vec3 w = pow(abs(n), vec3(4.0));
	w /= (w.x + w.y + w.z);
	vec3 p = v_wpos / detail_repeat_m;

	vec3 base = v_albedo;
	if (use_albedo_texture) {
		base *= texture(albedo_texture, UV).rgb;
	}
#ifdef MESHYFACE
	vec4 mf = texture(mf_map, UV);
	float mf_cover = 0.0;
	if (mf.b > 0.98) {
		vec2 q = mf.rg * 3.0 - 1.5;
		if (mf.a > 0.8) {
			base = mf_open_mouth(base, q, fd_mouth.x, fd_mouth.z);
		} else if (mf_eyes > 0.5) {
			base = mf_lidded(base, q, mf.a > 0.37 ? fd_eyes.y : fd_eyes.x, mf_cover);
		}
	}
#endif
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
	vec3 gtint = tint_by_alpha ? mix(blush_tint, grime_tint, m.a) : grime_tint;
	base = mix(base, base * gtint, clamp(grime * grime_strength, 0.0, 1.0));
#ifdef FACE
	// (over the blush and stubble tints, under the occlusion)
	float face_rough, face_glow;
	vec4 face = face_paint(vec2(UV.x, 1.0 - UV.y), UV2.x, face_rough, face_glow);
	base = base * (1.0 - face.a) + face.rgb;
#endif
	base = mix(base, base * 1.18 + 0.04, wear * wear_strength);
	base *= mix(1.0, ao, ao_albedo);

	// Wet: darker, near-mirror smooth, flat in the middle of a puddle.
	float wet = 0.0;
	if (wet_capable > 0.0 && wet_level > 0.0) {
		float baked = (has_masks && !alpha_is_sway) ? 1.0 - m.a : 0.0;
		float puddle = 0.0;
		if (puddle_amount > 0.0 && n.y > 0.85) {
			// Large organic puddles, clustered: a fine shape mask inside a coarse "this area is wet" mask.
			float pn = texture(puddle_noise, v_wpos.xz / 23.0).r;
			float area = texture(puddle_noise, v_wpos.zx / 140.0 + vec2(0.37, 0.71)).r;
			float thr = mix(0.8, 0.55, puddle_amount);
			puddle = smoothstep(thr, thr + 0.12, pn) * smoothstep(0.45, 0.62, area);
		}
		wet = clamp(max(baked, puddle), 0.0, 1.0) * wet_capable * wet_level;
	}
	base *= mix(1.0, 1.0 - 0.55 * porosity, wet);

	ALBEDO = base;
	AO = ao;
	AO_LIGHT_AFFECT = 0.2;
	// Wet goes glossy, not mirror-perfect: a little roughness lets lamps and neon smear into highlights.
	float rough = roughness;
	float metal = metallic;
	if (use_orm_texture) {
		vec3 orm = texture(orm_texture, UV).rgb;
		rough = orm.g;
		metal = orm.b;
	}
	ROUGHNESS = mix(clamp(rough + grime * 0.12 - wear * 0.1, 0.03, 1.0), 0.09, smoothstep(0.0, 0.6, wet));
	// Seen from high above, real water reflects only a few percent; puddle cores get an art-directed
	// mirror so the street's reflections read from the game camera, as in the concept. With the
	// street mirror on, that comes from the mirror and the probes only add a little.
	bool mirrored = planar > 0.0 && planar_on > 0.0 && main_view && !mirror_pass && n.y > 0.8;
	float core = smoothstep(0.55, 0.95, wet);
	METALLIC = mix(metal, mirrored ? 0.12 : 0.35, core);
	ALBEDO = mix(ALBEDO, vec3(0.32, 0.31, 0.3) * dot(ALBEDO, vec3(0.333)) * 2.0, core * 0.6);
	SPECULAR = mix(specular, 0.8, wet);
#ifdef FACE
	ROUGHNESS = mix(ROUGHNESS, face_rough / max(face.a, 1e-4), face.a);
	EMISSION += vec3(0.3) * face_glow;
#endif

	vec3 wn = n;
	if (use_detail_normal && wet < 0.75) {
		vec3 tx = texture(detail_normal, p.zy).xyz * 2.0 - 1.0;
		vec3 ty = texture(detail_normal, p.xz).xyz * 2.0 - 1.0;
		vec3 tz = texture(detail_normal, p.xy).xyz * 2.0 - 1.0;
		float ns = detail_normal_strength * (1.0 - wet);
		tx.xy *= ns;
		ty.xy *= ns;
		tz.xy *= ns;
		// Whiteout triplanar blend (after Ben Golus).
		tx = vec3(tx.xy + n.zy, abs(tx.z) * n.x);
		ty = vec3(ty.xy + n.xz, abs(ty.z) * n.y);
		tz = vec3(tz.xy + n.xy, abs(tz.z) * n.z);
		wn = normalize(tx.zyx * w.x + ty.xzy * w.y + tz.xyz * w.z);
		NORMAL = normalize((VIEW_MATRIX * vec4(wn, 0.0)).xyz);
	}
	if (use_normal_texture) {
		NORMAL_MAP = texture(normal_texture, UV).rgb;
#ifdef MESHYFACE
		NORMAL_MAP = mix(NORMAL_MAP, vec3(0.5, 0.5, 1.0), mf_cover);   // the eye's bulge does not show through a closed lid
#endif
		NORMAL_MAP_DEPTH = normal_texture_strength;
	}
	if (emission_mode == 1) {
		EMISSION = v_albedo * emission_energy * mix(0.4, 9.0, neon_level) * lit;
	} else if (emission_mode == 2) {
		EMISSION = mix(v_albedo, vec3(1.0, 0.72, 0.42), 0.6) * emission_energy * 3.2 * window_level * lit;
	}
	// The street mirror: what the mirror camera saw through this street point, rippled by the
	// surface detail and smeared toward the camera the way lights streak on a wet road. Physically
	// water seen from 65 degrees up reflects a few percent; this is art-directed so the street reads
	// wet from the game camera.
	// From the game camera a street mostly mirrors the sky, which would wash it out: damp asphalt
	// shows little sky and stays dark under reflections of what stands on it (cars, people, lamps,
	// neon), pulled down the screen from their bases the way lights streak on a wet road; standing
	// water is crisper and mirrors the sky too, warmer toward the horizon.
	if (mirrored) {
		float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 5.0);
		float pool = smoothstep(0.55, 0.9, wet);
		float amount = min(1.0, planar * planar_strength * wet_level * mix(0.32, 0.8, pool) * (1.0 + 1.5 * fres));
		// Reflections hang toward the viewer from their bases, so a point shows what stands a little
		// further away: the taps step away from the camera along the ground.
		vec3 eye = v_wpos - CAMERA_POSITION_WORLD;
		vec3 away = normalize(vec3(eye.x, 0.0, eye.z) + vec3(0.0001));
		// Taps about a mirror texel apart, so the linear filter joins them into one smooth streak
		// (no per-pixel jitter: that read as grain, and no visible ghost copies either).
		float stride = mix(0.008, 0.035, 1.0 - pool) * length(eye) / 30.0;
		vec2 rip = (wn.xz - n.xz) * (0.4 - 0.25 * wet);
		vec4 r = vec4(0.0);
		float wsum = 0.0;
		for (int i = 0; i < 12; i++) {
			float wt = 1.0 - 0.075 * float(i);
			vec4 c = planar_vp * vec4(v_wpos + vec3(rip.x, 0.0, rip.y) + away * ((float(i) + 0.5) * stride), 1.0);
			vec2 ruv = vec2(c.x / c.w * 0.5 + 0.5, 0.5 - c.y / c.w * 0.5);
			r += wt * (c.w > 0.0 ? texture(planar_tex, ruv) : vec4(0.0));
			wsum += wt;
		}
		r /= wsum;
		vec3 rw = reflect(normalize(v_wpos - CAMERA_POSITION_WORLD), normalize(mix(n, wn, 0.5)));
		vec3 sky = mix(planar_horizon.rgb, planar_sky.rgb, clamp(rw.y * rw.y * 0.7, 0.0, 1.0));
		vec3 refl = r.rgb * planar_gain;
		refl = refl / (1.0 + 0.12 * refl); // soft roll-off: neon and lamps glow in the wet, they do not paint it
		refl += sky * (1.0 - clamp(r.a, 0.0, 1.0)) * mix(0.15, 0.4, pool);
		EMISSION += refl * amount;
		ALBEDO *= 1.0 - 0.6 * amount;
	}
#ifdef FAR
	// The backdrop takes no scene fog (500 m of it swallows the hills, worst into the sun at golden
	// hour): it fades by a fixed, art-directed amount so the ridges stay layered silhouettes, cool
	// lavender away from the sun, a warm glow a shade darker than the sky looking into it. Further
	// ridges fade more.
	// Darker and matte at the source, or sunlit slopes come out the same value as the sky.
	ALBEDO *= 0.6;
	SPECULAR = 0.2;
	ROUGHNESS = 1.0;
	float sunward = pow(max(dot(normalize(v_wpos - CAMERA_POSITION_WORLD), sun_dir.xyz), 0.0), 3.0);
	vec3 hc = mix(haze_color.rgb, haze_sun.rgb, sunward);
	float h = clamp(mix(haze_amount, haze_sun.a, sunward) * mix(0.7, 1.25, smoothstep(220.0, 520.0, length(v_wpos.xz))), 0.0, 0.95);
	ALBEDO *= 1.0 - h;
	EMISSION = EMISSION * (1.0 - 0.5 * h) + hc * h;
#endif
#ifdef CUT_RING
	ALPHA = 1.0 - cut;
#else
	if (sss > 0.0) {
#ifdef FACE
		SSS_STRENGTH = sss * (1.0 - face.a);
#else
		SSS_STRENGTH = sss;
#endif
	}
#endif
	if (clearcoat > 0.0) {
		CLEARCOAT = clearcoat;
		CLEARCOAT_ROUGHNESS = clearcoat_roughness;
	}
	if (rim > 0.0) {
		RIM = rim;
		RIM_TINT = 0.6;
	}
}
