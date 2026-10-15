// The see-through hole's soft rim (see cutaway.gdshaderinc and src/Look/Cutaway.cs).
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, diffuse_burley, specular_schlick_ggx;
#define CUT_RING
#include "res://assets/shaders/surface.gdshaderinc"
