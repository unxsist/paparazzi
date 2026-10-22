// The county blockout's terrain and freeway decks (src/World/County.cs): both faces, with the see-through hole.
shader_type spatial;
render_mode depth_draw_opaque, cull_disabled, diffuse_burley, specular_schlick_ggx;
#define TWO_SIDED
#include "res://assets/shaders/blockout.gdshaderinc"
