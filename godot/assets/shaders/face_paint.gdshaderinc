// Painted cartoon faces (the "painted" face style): eyes, brows and mouth drawn onto the skin, so
// they blink, look around, squint, widen, frown, smile, gasp and talk without any geometry. The
// Blender build stores head-local face coordinates in every skin vertex (UV: across the face and
// up it in head units, eye line at 0, +x the character's right; UV2.x: how far the vertex is in
// front of the face's back, negative on the back of the head), each character's shapes travel
// in its glb (extras "face_paint", set by src/World/Surfaces.cs) and src/Npc/Face.cs animates
// the fd_ uniforms. blender/flashchars2/facepaint.py is the same drawing for the Blender
// previews: change both together.

// the character's shapes (head units: the head's height is 1)
uniform vec4 fp_eye = vec4(0.172, 0.100, 0.07, 0.66);   // eye x, eye radius, tilt (rad, outer corner up), iris / eye radius
uniform vec4 fp_eye2 = vec4(0.78, 0.86, 0.10, 0.0);     // white above / below the eye line (eye radii), lash line weight (eye radii), lash flick
uniform vec4 fp_iris : source_color = vec4(0.61, 0.42, 0.22, 1.0);
uniform vec4 fp_lash : source_color = vec4(0.10, 0.08, 0.08, 1.0);
uniform vec4 fp_brow = vec4(0.045, 0.24, 0.145, 0.75);  // inner end x, length, height, thickness
uniform vec4 fp_brow2 = vec4(0.5, 0.0, 0.0, 0.0);       // arch, tilt (inner end up)
uniform vec4 fp_brow_col : source_color = vec4(0.27, 0.16, 0.10, 1.0);
uniform vec4 fp_mouth = vec4(-0.22, 0.0765, 0.027, 0.0055); // height, half width, corner lift (resting smile), line weight
uniform vec4 fp_lips = vec4(0.0, 1.0, 1.0, 0.0);        // lipstick on, upper lip, lower lip
uniform vec4 fp_lip_col : source_color = vec4(0.88, 0.31, 0.56, 1.0);
// the animation (Face.cs)
uniform vec4 fd_eyes = vec4(0.0);   // blink left, blink right, gaze x, gaze y (eye radii)
uniform vec4 fd_mood = vec4(0.0);   // happy (the eyes squeeze to arcs), wide, angry, sad
uniform vec4 fd_mouth = vec4(0.0);  // open, smile (-1 frown .. 1), round (an O), one corner up
uniform vec4 fd_brow = vec4(0.0);   // raise left, raise right

// coverage of a region (d < 0 inside), smoothed over one pixel whatever d's scale
float fp_cov(float d) {
	return clamp(0.5 - d / max(fwidth(d), 1e-6), 0.0, 1.0);
}

// an ellipse with different heights above and below its centre (roughly the distance)
float fp_ellipse(vec2 q, float a, float bt, float bb) {
	float b = q.y > 0.0 ? bt : bb;
	float k0 = length(q / vec2(a, b));
	float k1 = length(q / vec2(a * a, b * b));
	return k0 * (k0 - 1.0) / max(k1, 1e-6);
}

// paint over (premultiplied: acc.rgb and rough accumulate weighted by coverage)
void fp_over(inout vec4 acc, inout float rough, vec3 c, float k, float r) {
	acc.rgb = c * k + acc.rgb * (1.0 - k);
	acc.a = k + acc.a * (1.0 - k);
	rough = r * k + rough * (1.0 - k);
}

// the lids at s (-1 inner corner .. 1 outer) in the eye frame: (upper, lower) heights
vec2 fp_lids(float s, float bt, float bb, float blink) {
	float c = sqrt(max(1.0 - s * s, 0.0));
	float up = bt * c
		- fd_mood.z * bt * (0.62 * (0.5 - 0.5 * s) + 0.12)   // angry: drawn down toward the nose
		- fd_mood.w * bt * (0.50 * (0.5 + 0.5 * s) + 0.10);  // sad: the outer half droops
	float shut = -0.32 * bb * c;                             // closed: a soft arc bowed down
	float arc = 0.42 * bt * c;                               // happy: squeezed to an arc bowed up
	float lo = -bb * c;
	up = mix(mix(up, shut, blink), arc, fd_mood.x);
	lo = mix(mix(lo, shut, blink), arc, fd_mood.x);
	return vec2(up, lo);
}

void fp_draw_eye(vec2 p, float sx, float blink, inout vec4 acc, inout float rough, inout float glow) {
	float er = fp_eye.y;
	float wide = fd_mood.y;
	float sc = 1.0 + 0.14 * wide;
	float a = er * sc, bt = er * fp_eye2.x * (sc + 0.08 * wide), bb = er * fp_eye2.y * sc;
	float ct = cos(fp_eye.z), st = sin(fp_eye.z);
	vec2 q = vec2((p.x - sx * fp_eye.x) * sx, p.y);          // outward, up
	vec2 e = vec2(q.x * ct + q.y * st, -q.x * st + q.y * ct);
	float s = clamp(e.x / a, -1.0, 1.0);
	vec2 lid = fp_lids(s, bt, bb, blink);
	float d_white = max(fp_ellipse(e, a, bt, bb), max(e.y - lid.x, lid.y - e.y));
	float open = fp_cov(d_white);
	// the white, shaded a little under the upper lid
	vec3 white = vec3(0.89, 0.86, 0.81) * mix(0.80, 1.0, smoothstep(0.0, 0.35 * er, lid.x - e.y));
	fp_over(acc, rough, white, open, 0.22);
	// iris and pupil follow the gaze, under the lids
	vec2 ic = vec2(sx * (fp_eye.x - 0.04 * er) + fd_eyes.z * er, -0.03 * er + fd_eyes.w * er);
	float ir = er * fp_eye.w * (1.0 - 0.12 * wide);
	float r = length(p - ic);
	vec3 iris = fp_iris.rgb * mix(1.3, 0.8, smoothstep(ic.y - ir, ic.y + ir, p.y)) * mix(1.0, 0.55, smoothstep(0.80 * ir, ir, r));
	fp_over(acc, rough, iris, min(fp_cov(r - ir), open), 0.15);
	fp_over(acc, rough, vec3(0.004, 0.003, 0.003), min(fp_cov(r - ir * 0.52 * (1.0 - 0.45 * wide)), open), 0.12);
	// catch lights: a big one up toward the key light (screen left), a small one opposite
	vec2 g = ic + (vec2(0.30, 0.30) - 0.3 * fd_eyes.zw) * er;
	float kg = max(fp_cov(length(p - g) - 0.15 * er * (1.0 + 0.2 * wide)),
	               0.85 * fp_cov(length(p - ic - vec2(-0.22, -0.24) * er) - 0.065 * er));
	kg = min(kg, open);
	fp_over(acc, rough, vec3(1.0), kg, 0.05);
	glow = max(glow, kg);
	// the lash line along the upper lid, fuller toward the outer corner, with a flick on the lashed
	float tl = fp_eye2.z * er * (0.8 + 0.5 * s);
	float d_lash = max(e.y - (lid.x + 0.2 * tl), (lid.x - tl) - e.y);
	d_lash = max(d_lash, fp_ellipse(e, a * 1.04, bt * 1.3 + tl, bb * 1.04 + tl));
	if (fp_eye2.w > 0.0) {
		float x0 = 0.80 * a, x1 = a + 0.30 * er * fp_eye2.w;
		float l85 = fp_lids(0.85, bt, bb, blink).x;
		float t = clamp((e.x - x0) / (x1 - x0), 0.0, 1.0);
		float vf = l85 + (e.x - 0.85 * a) * mix(0.55, -0.35, max(blink, fd_mood.x));
		d_lash = min(d_lash, max(abs(e.y - vf) - tl * 0.6 * (1.0 - 0.7 * t), max(x0 - e.x, e.x - x1)));
	}
	fp_over(acc, rough, fp_lash.rgb, fp_cov(d_lash), 0.55);
}

// the brow's centre line (head-local height) at t (0 inner end .. 1 tail)
float fp_brow_z(float t, float raise) {
	float flatten = 1.0 - 0.7 * max(fd_mood.z, fd_mood.w);
	return fp_brow.z + fp_brow2.x * 0.05 * flatten * sin(3.14159 * min(1.0, 1.25 * t)) + fp_brow2.y * 0.03 * (1.0 - t) - 0.022 * t * t
		+ 0.045 * raise + 0.03 * fd_mood.y
		- fd_mood.z * (0.08 * (1.0 - t) - 0.012)
		+ fd_mood.w * (0.06 * (1.0 - t) * (1.0 - t) - 0.008 * t);
}

void fp_draw_brow(vec2 p, float sx, float raise, inout vec4 acc, inout float rough) {
	float len = fp_brow.y;
	float tb = (sx * p.x - fp_brow.x) / len;
	float t = clamp(tb, 0.0, 1.0);
	float z = fp_brow_z(t, raise);
	float slope = (fp_brow_z(min(t + 0.02, 1.0), raise) - fp_brow_z(max(t - 0.02, 0.0), raise)) / (0.04 * len);
	float dv = (p.y - z) / sqrt(1.0 + slope * slope);
	// full at the inner third, tapering toward the tail
	float th = 0.021 * (1.0 - 0.15 * t) * (1.0 - smoothstep(0.35, 1.0, t) * 0.78) * fp_brow.w;
	fp_over(acc, rough, fp_brow_col.rgb, fp_cov(length(vec2((tb - t) * len, dv)) - th), 0.6);
}

void fp_draw_mouth(vec2 p, inout vec4 acc, inout float rough) {
	float open = fd_mouth.x, smile = fd_mouth.y, round_ = fd_mouth.z;
	float sm = max(smile, 0.0);
	float W = fp_mouth.y * (1.0 + 0.18 * sm - 0.40 * round_);
	float w = clamp(p.x / W, -1.0, 1.0);
	float cw = sqrt(max(1.0 - w * w, 0.0));
	// a smile is a wide U, a frown a clear downturn (the resting lift gives way to it)
	float lift = fp_mouth.z * (1.0 - 0.8 * round_) * (1.0 - max(-smile, 0.0)) + smile * (smile > 0.0 ? 0.05 : 0.065);
	float zc = fp_mouth.x + lift * w * w + fd_mouth.w * 0.011 * (w * w + w);
	float h = 0.12 * open;
	float ht = h * mix(0.35 - 0.25 * sm, 0.55, round_), hb = h * mix(0.65 + 0.25 * sm, 0.55, round_);
	float zt = zc + ht * cw, zb = zc - hb * cw;   // an open smile is a D: flat on top
	float side = abs(p.x) - W;
	float d_line = max(abs(p.y - zc) - fp_mouth.w * (0.35 + 0.65 * cw), side);
	float d_open = max(max(p.y - zt, zb - p.y), side);
	if (fp_lips.x > 0.0) {
		// lipstick: the lips around the mouth, following it open
		float up = fp_ellipse(vec2(abs(p.x) - 0.244 * W, p.y - zt - 0.004), 0.667 * W, 0.012 * fp_lips.y, 0.004);
		float lo = fp_ellipse(vec2(p.x, p.y - zb + 0.003), 0.822 * W, 0.004, 0.018 * fp_lips.z);
		fp_over(acc, rough, fp_lip_col.rgb, fp_cov(min(up, lo)), 0.3);
	}
	// a big smile gets little brackets round its corners
	float d_crease = 1.0;
	float crease = smoothstep(0.35, 0.85, sm);
	if (crease > 0.0) {
		for (float sx = -1.0; sx < 2.0; sx += 2.0) {
			float wz = fp_mouth.x + lift + fd_mouth.w * 0.011 * (1.0 + sx);
			vec2 q = p - vec2(sx * (W - 0.008), wz + 0.006);
			d_crease = min(d_crease, max(abs(length(q) - 0.014) - 0.0026 * crease, 0.55 * 0.014 - q.x * sx));
		}
	}
	fp_over(acc, rough, vec3(0.141, 0.025, 0.027), fp_cov(min(min(d_line, d_open), d_crease)), 0.45);
	// inside an open mouth (inset, so the line colour outlines it): dark, upper teeth, the tongue
	float inner = fp_cov(d_open + 0.0025) * smoothstep(0.03, 0.12, open);
	fp_over(acc, rough, vec3(0.06, 0.012, 0.016), inner, 0.5);
	float tth = 0.017 * (1.0 - round_) * smoothstep(0.12, 0.45, open);
	float k_teeth = max(fp_cov((zt - tth) - p.y), fd_mood.z * fp_cov(p.y - (zb + tth)));   // angry: gritted
	k_teeth = min(min(k_teeth, inner), fp_cov(abs(p.x) - 0.78 * W)) * step(0.0005, tth);
	fp_over(acc, rough, vec3(0.90, 0.86, 0.79), k_teeth, 0.25);
	float hb0 = max(hb, 1e-4);
	float k_tongue = min(fp_cov(fp_ellipse(vec2(p.x, p.y - (fp_mouth.x - 0.7 * hb0)), 0.55 * W, 0.42 * hb0, 0.42 * hb0)), inner);
	fp_over(acc, rough, vec3(0.53, 0.12, 0.14), k_tongue * smoothstep(0.2, 0.5, open), 0.4);
}

// The face at face coordinates p (UV.x, 1 - UV.y) with front mask m (UV2.x): rgb premultiplied
// paint, a its coverage; rough (premultiplied) and glow (the catch lights) alongside.
vec4 face_paint(vec2 p, float m, out float rough, out float glow) {
	vec4 acc = vec4(0.0);
	rough = 0.0;
	glow = 0.0;
	fp_draw_brow(p, -1.0, fd_brow.x, acc, rough);
	fp_draw_brow(p, 1.0, fd_brow.y, acc, rough);
	fp_draw_eye(p, -1.0, fd_eyes.x, acc, rough, glow);
	fp_draw_eye(p, 1.0, fd_eyes.y, acc, rough, glow);
	fp_draw_mouth(p, acc, rough);
	float front = clamp(0.5 + m / max(fwidth(m), 1e-6), 0.0, 1.0);
	glow *= front;
	rough *= front;
	return acc * front;
}
