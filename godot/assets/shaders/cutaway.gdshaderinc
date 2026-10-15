// The see-through hole around Lou (src/Look/Cutaway.cs, set by src/Cameras/TopDownRig.cs): what
// stands in front of him inside a screen circle is taken away, all of it in the middle, less and
// less toward the rim, so the hole has a soft edge rather than a hard border. Not below his feet
// (the ground under the circle stays), and not what is level with him or behind him.
// cut_params: xy Lou's head on screen (0..1), z the circle's radius (in screen heights), w his depth.
global uniform vec4 cut_params;
global uniform float cut_floor; // world height under which nothing is cut (just above his feet)

// The clear middle, as a fraction of the radius; from there to the rim it fades back in.
const float CUT_CORE = 0.45;

// How much of a fragment the hole takes: 1 gone, 0 kept.
float cut_amount(vec2 screen_uv, vec2 viewport, float depth, float world_y) {
	if (cut_params.z <= 0.0 || world_y < cut_floor) {
		return 0.0;
	}
	vec2 d = screen_uv - cut_params.xy;
	d.x *= viewport.x / viewport.y;
	float r = length(d) / cut_params.z;
	float radial = 1.0 - smoothstep(CUT_CORE, 1.0, r);
	float front = 1.0 - smoothstep(cut_params.w - 2.2, cut_params.w - 0.8, depth);
	return radial * front;
}
