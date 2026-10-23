// A street lamp after dark, from afar (src/World/County.Dressing.cs): a warm point that blooms, always
// turned to the camera, lit with the city's windows (window_level). Additive, so it only adds light.
shader_type spatial;
render_mode blend_add, depth_draw_never, cull_disabled, unshaded, shadows_disabled, fog_disabled;   // (fog on an added glow adds its colour over the whole quad: a square)

uniform vec4 glow_color : source_color = vec4(1.0, 0.72, 0.4, 1.0);
uniform float intensity = 2.2;
uniform bool billboard = true;
global uniform float window_level;

void vertex() {
	if (billboard) MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
}

void fragment() {
	float r = length(UV * 2.0 - 1.0);
	float a = pow(clamp(1.0 - r, 0.0, 1.0), 2.2);
	// coming on as it gets dark, full by night
	ALBEDO = glow_color.rgb * a * intensity * smoothstep(0.35, 0.95, window_level);
}
