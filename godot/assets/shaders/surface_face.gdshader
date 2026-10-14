shader_type spatial;
render_mode depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;
#define FACE
#include "res://assets/shaders/surface.gdshaderinc"
