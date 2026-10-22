// The see-through hole's soft rim on the blockout's terrain and decks (see blockout.gdshaderinc).
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, diffuse_burley, specular_schlick_ggx;
#define TWO_SIDED
#define CUT_RING
#include "res://assets/shaders/blockout.gdshaderinc"
