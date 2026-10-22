// The see-through hole's soft rim on the county blockout (see blockout.gdshaderinc).
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, diffuse_burley, specular_schlick_ggx;
#define CUT_RING
#include "res://assets/shaders/blockout.gdshaderinc"
