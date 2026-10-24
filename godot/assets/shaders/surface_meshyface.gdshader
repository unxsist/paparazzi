shader_type spatial;
render_mode depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;
// A Meshy character's skin: its baked face blinks and talks (see surface.gdshaderinc, MESHYFACE)
#define MESHYFACE
#include "res://assets/shaders/surface.gdshaderinc"
