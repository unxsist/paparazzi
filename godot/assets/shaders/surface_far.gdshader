shader_type spatial;
render_mode depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx, fog_disabled;
#define FAR
#include "res://assets/shaders/surface.gdshaderinc"
