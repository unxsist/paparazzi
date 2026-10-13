"""Cycles CPU previews that approximate the Godot look.

Preview materials mimic godot/assets/shaders/surface.gdshaderinc: world-space box-projected detail
albedo divided by its mean colour, the baked masks (AO multiplies a little, grime tints toward a warm
brown, wear lightens edges), wall-base grime on stucco, emission for neon and lit windows. The exported
materials stay plain; these ``__pv`` copies are only swapped in after export.
"""

import math
import os

import bpy
from mathutils import Vector

from .core import MATS, hex_to_linear, hierarchy, surface_of

# per-surface recipe, copied from godot/src/World/Surfaces.cs (detail, repeat, wear, grime, base grime,
# ao_albedo, bump strength)
RECIPES = {
    "asphalt": dict(detail="asphalt", repeat=4, wear=0.0, grime=0.35, bump=0.35, rough=0.88, spec=0.3, wet=1.0,
                    poro=0.7),
    "concrete": dict(detail="sidewalk", repeat=4, wear=0.15, grime=0.4, bump=0.35, rough=0.8, spec=0.4, wet=0.8,
                     poro=0.55),
    "tile": dict(detail="sidewalk", repeat=4, wear=0.15, grime=0.4, bump=0.35, rough=0.6, wet=0.8, poro=0.4),
    "terrazzo": dict(wear=0.25, grime=0.2, rough=0.18, spec=0.6, wet=0.6, poro=0.2),
    "stucco": dict(height="stucco", repeat=2, grime=0.55, base_grime=0.45, bump=0.25, wet=0.5, poro=0.5),
    "brick": dict(height="stucco", repeat=2, grime=0.55, base_grime=0.45, bump=0.25),
    "paint": dict(wear=0.0, grime=0.3, rough=0.7, spec=0.35, wet=1.0, poro=0.3),
    "roof": dict(detail="roof", repeat=4, wear=0.1, grime=0.45, bump=0.3, rough=0.9, spec=0.35, wet=0.7, poro=0.5),
    "gravel": dict(detail="gravel", repeat=2, wear=0.0, grime=0.3, bump=0.0),
    "metal": dict(wear=0.35, grime=0.35, metal=0.65, rough=0.38, wet=0.4, poro=0.1),
    "brass": dict(wear=0.4, grime=0.2, metal=1.0, rough=0.16),
    "gold": dict(wear=0.3, grime=0.1, metal=1.0, rough=0.12),
    "chrome": dict(wear=0.15, grime=0.08, metal=1.0, rough=0.05, ao=0.15),
    "mirror": dict(wear=0.0, grime=0.05, metal=1.0, rough=0.02, ao=0.1),
    "marble": dict(wear=0.1, grime=0.15, rough=0.1, spec=0.65, wet=0.3, poro=0.1),
    "glaze": dict(wear=0.1, grime=0.2, rough=0.07, spec=0.7),
    "lacquer": dict(wear=0.25, grime=0.2, rough=0.12, spec=0.6, coat=0.6),
    "glass": dict(wear=0.0, grime=0.15, ao=0.1, rough=0.04, spec=0.85),
    "carpaint": dict(wear=0.1, grime=0.08, coat=1.0, rough=0.3, metal=0.35, ao=0.3),
    "rubber": dict(wear=0.1, grime=0.3, rough=0.85, wet=0.5),
    "plastic": dict(wear=0.2, grime=0.2),
    "wood": dict(wear=0.3, grime=0.35),
    "fabric": dict(wear=0.1, grime=0.2),
    "cloth": dict(wear=0.1, grime=0.12),
    "leather": dict(wear=0.35, grime=0.15),
    "foliage": dict(wear=0.0, grime=0.1, ao=0.5, sss=0.25),
    "bark": dict(wear=0.2, grime=0.3),
    "soil": dict(wear=0.0, grime=0.2),
    "neon": dict(wear=0.0, grime=0.0, emit=2.2),
    "window": dict(wear=0.0, grime=0.1, emit=0.14, rough=0.08, spec=0.8),
}
GRIME_TINT = (0.55, 0.45, 0.36)
TEX_CACHE = {}


def set_texture_dirs(game_dir, cache_dir):
    TEX_CACHE["game"] = game_dir
    TEX_CACHE["cache"] = cache_dir


def _image(path, non_color=False):
    key = os.path.abspath(path)
    img = bpy.data.images.get(os.path.basename(path))
    if img is None or os.path.abspath(bpy.path.abspath(img.filepath)) != key:
        img = bpy.data.images.load(path, check_existing=True)
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    return img


def _linear_mean(img):
    import numpy as np
    if "fk2_mean" in img:
        return tuple(img["fk2_mean"])
    buf = np.empty(len(img.pixels), np.float32)
    img.pixels.foreach_get(buf)
    rgb = buf.reshape(-1, img.channels)[:, :3]
    m = tuple(float(x) for x in rgb.mean(0))
    img["fk2_mean"] = m
    return m


GLASS_ALPHA = {"glass_shop": 0.1, "glass_window": 0.3, "glass_car": 0.45}


def _glass_material(name, spec):
    """Mimics godot/assets/shaders/glass.gdshader: alpha = mix(base, 0.85, (1 - N.V)^4), tint * 0.15, glossy."""
    pv = bpy.data.materials.new(name + "__pv")
    pv.use_nodes = True
    nt = pv.node_tree
    N, L = nt.nodes, nt.links
    for n in list(N):
        N.remove(n)
    out = N.new("ShaderNodeOutputMaterial")
    col = hex_to_linear(spec["color"])
    gl = N.new("ShaderNodeBsdfPrincipled")
    gl.inputs["Base Color"].default_value = tuple(c * 0.15 for c in col) + (1.0,)
    gl.inputs["Roughness"].default_value = 0.02
    gl.inputs["Specular IOR Level"].default_value = 1.0
    tr = N.new("ShaderNodeBsdfTransparent")
    lw = N.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.5
    pw = N.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 4.0
    L.new(lw.outputs["Facing"], pw.inputs[0])
    mp = N.new("ShaderNodeMapRange")
    mp.inputs["To Min"].default_value = GLASS_ALPHA.get(name, 0.2)
    mp.inputs["To Max"].default_value = 0.85
    L.new(pw.outputs[0], mp.inputs["Value"])
    mix = N.new("ShaderNodeMixShader")
    L.new(mp.outputs[0], mix.inputs[0])
    L.new(tr.outputs[0], mix.inputs[1])
    L.new(gl.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs["Surface"])
    pv.use_backface_culling = True
    return pv


def preview_material(name):
    pv = bpy.data.materials.get(name + "__pv")
    if pv is not None:
        return pv
    spec = MATS[name]
    if name in GLASS_ALPHA:
        return _glass_material(name, spec)
    surf = surface_of(name)
    rec = RECIPES.get(surf, {})
    col = hex_to_linear(spec["color"])
    pv = bpy.data.materials.new(name + "__pv")
    pv.use_nodes = True
    nt = pv.node_tree
    N, L = nt.nodes, nt.links
    for n in list(N):
        N.remove(n)
    out = N.new("ShaderNodeOutputMaterial")
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    L.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    geo = N.new("ShaderNodeNewGeometry")
    attr = N.new("ShaderNodeAttribute")
    attr.attribute_type = "GEOMETRY"
    attr.attribute_name = "Col"
    sep = N.new("ShaderNodeSeparateColor")
    L.new(attr.outputs["Color"], sep.inputs["Color"])

    def math_node(op, a, b=None, clamp=False):
        m = N.new("ShaderNodeMath")
        m.operation = op
        m.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                L.new(v, m.inputs[i])
        return m.outputs[0]

    def vmath(op, a, b=None, scale=None):
        m = N.new("ShaderNodeVectorMath")
        m.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (tuple, list)):
                m.inputs[i].default_value = v
            else:
                L.new(v, m.inputs[i])
        if scale is not None:
            m.inputs["Scale"].default_value = scale
        return m.outputs["Value"] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else m.outputs["Vector"]

    def mix(a, b, fac):
        m = N.new("ShaderNodeMix")
        m.data_type = "RGBA"
        m.clamp_factor = True
        for sock, v in ((m.inputs[6], a), (m.inputs[7], b)):
            if isinstance(v, (tuple, list)):
                sock.default_value = tuple(v) + ((1.0,) if len(v) == 3 else ())
            else:
                L.new(v, sock)
        if isinstance(fac, (int, float)):
            m.inputs[0].default_value = fac
        else:
            L.new(fac, m.inputs[0])
        return m.outputs[2]

    rgb = N.new("ShaderNodeRGB")
    rgb.outputs[0].default_value = col + (1.0,)
    base = rgb.outputs[0]
    lum = None
    repeat = rec.get("repeat", 4)
    pos = vmath("SCALE", geo.outputs["Position"], scale=1.0 / repeat)
    if rec.get("detail") and TEX_CACHE:
        img = _image(os.path.join(TEX_CACHE["game"], rec["detail"] + "_albedo.png"))
        tex = N.new("ShaderNodeTexImage")
        tex.image = img
        tex.projection = "BOX"
        tex.projection_blend = 0.25
        L.new(pos, tex.inputs["Vector"])
        mean = _linear_mean(img)
        rel = vmath("DIVIDE", tex.outputs["Color"], tuple(max(m, 0.02) for m in mean))
        base = vmath("MULTIPLY", base, rel)
        lum = vmath("DOT_PRODUCT", rel, (0.3333, 0.3333, 0.3333))
    hname = rec.get("height") or rec.get("detail")
    bump_out = None
    if hname and rec.get("bump", 0) > 0 and TEX_CACHE:
        himg = _image(os.path.join(TEX_CACHE["cache"], hname + "_height.png"), non_color=True)
        ht = N.new("ShaderNodeTexImage")
        ht.image = himg
        ht.projection = "BOX"
        ht.projection_blend = 0.25
        L.new(pos, ht.inputs["Vector"])
        bump = N.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = rec["bump"]
        bump.inputs["Distance"].default_value = 0.004 * repeat
        L.new(ht.outputs["Color"], bump.inputs["Height"])
        bump_out = bump.outputs["Normal"]
    # masks
    ao = sep.outputs[0]
    wear = sep.outputs[1]
    grime = sep.outputs[2]
    if rec.get("base_grime"):
        nz = N.new("ShaderNodeSeparateXYZ")
        L.new(geo.outputs["Normal"], nz.inputs[0])
        wall = math_node("SUBTRACT", 1.0, math_node("ABSOLUTE", nz.outputs[2]))
        pz = N.new("ShaderNodeSeparateXYZ")
        L.new(geo.outputs["Position"], pz.inputs[0])
        mr = N.new("ShaderNodeMapRange")
        mr.interpolation_type = "SMOOTHSTEP"
        mr.inputs["From Min"].default_value = 0.0
        mr.inputs["From Max"].default_value = 1.6
        mr.inputs["To Min"].default_value = 1.0
        mr.inputs["To Max"].default_value = 0.0
        L.new(pz.outputs[2], mr.inputs["Value"])
        hg = math_node("MULTIPLY", math_node("MULTIPLY", wall, rec["base_grime"]), mr.outputs[0])
        grime = math_node("ADD", grime, hg, clamp=True)
    if lum is not None:
        k = math_node("MINIMUM", math_node("ADD", 0.55, math_node("MULTIPLY", math_node("SUBTRACT", 1.0, lum), 0.7)),
                      1.25)
        grime = math_node("MULTIPLY", grime, k)
    gstr = rec.get("grime", 0.5)
    gfac = math_node("MULTIPLY", grime, gstr, clamp=True)
    dirty = vmath("MULTIPLY", base, GRIME_TINT)
    base = mix(base, dirty, gfac)
    wstr = rec.get("wear", 0.25)
    if wstr > 0:
        worn = vmath("ADD", vmath("MULTIPLY", base, (1.18, 1.18, 1.18)), (0.04, 0.04, 0.04))
        base = mix(base, worn, math_node("MULTIPLY", wear, wstr, clamp=True))
    aok = rec.get("ao", 0.35)
    aomix = math_node("ADD", math_node("MULTIPLY", ao, aok), 1.0 - aok)
    mul = N.new("ShaderNodeVectorMath")
    mul.operation = "SCALE"
    L.new(base, mul.inputs[0])
    L.new(aomix, mul.inputs["Scale"])
    L.new(mul.outputs["Vector"], bsdf.inputs["Base Color"])
    rough = rec.get("rough", spec["rough"])
    r = math_node("ADD", math_node("MULTIPLY", gfac, 0.12 / max(gstr, 0.01)), rough)
    r = math_node("SUBTRACT", r, math_node("MULTIPLY", wear, 0.1), clamp=True)
    wetk = rec.get("wet", 0.0)
    if wetk > 0 and surf != "foliage":
        # A is dryness: darken by porosity and go glossy where wet (the Godot wet shader, at full wet level)
        wet = math_node("MULTIPLY", math_node("SUBTRACT", 1.0, attr.outputs["Alpha"]), wetk * 0.85, clamp=True)
        dark = math_node("SUBTRACT", 1.0, math_node("MULTIPLY", wet, 0.55 * rec.get("poro", 0.5)))
        base2 = N.new("ShaderNodeVectorMath")
        base2.operation = "SCALE"
        L.new(mul.outputs["Vector"], base2.inputs[0])
        L.new(dark, base2.inputs["Scale"])
        L.new(base2.outputs["Vector"], bsdf.inputs["Base Color"])
        ws = N.new("ShaderNodeMapRange")
        ws.interpolation_type = "SMOOTHSTEP"
        ws.inputs["From Max"].default_value = 0.6
        L.new(wet, ws.inputs["Value"])
        rm = N.new("ShaderNodeMix")
        rm.data_type = "FLOAT"
        L.new(ws.outputs[0], rm.inputs[0])
        L.new(r, rm.inputs[2])
        rm.inputs[3].default_value = 0.03
        r = rm.outputs[0]
    L.new(r, bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = rec.get("metal", spec["metal"])
    if "spec" in rec:
        bsdf.inputs["Specular IOR Level"].default_value = rec["spec"]
    if rec.get("coat"):
        bsdf.inputs["Coat Weight"].default_value = rec["coat"]
        bsdf.inputs["Coat Roughness"].default_value = 0.06
    if rec.get("sss"):
        bsdf.inputs["Subsurface Weight"].default_value = 0.15
        bsdf.inputs["Subsurface Radius"].default_value = (0.3, 0.6, 0.15)
        bsdf.inputs["Subsurface Scale"].default_value = 0.05
    if rec.get("emit"):
        bsdf.inputs["Emission Color"].default_value = col + (1.0,)
        strength = rec["emit"]
        if name.startswith("window_shop"):
            strength *= 5.0
        bsdf.inputs["Emission Strength"].default_value = strength
    if bump_out is not None:
        L.new(bump_out, bsdf.inputs["Normal"])
    pv.use_backface_culling = False
    return pv


def apply_preview_materials(root):
    for obj in hierarchy(root):
        if obj.type != "MESH":
            continue
        me = obj.data
        for i, m in enumerate(me.materials):
            if m is not None and not m.name.endswith("__pv") and m.name in MATS:
                me.materials[i] = preview_material(m.name)


# --------------------------------------------------------------------------- #
# Light, camera, render
# --------------------------------------------------------------------------- #

def setup_golden_hour(scene, sun_elev=14.0, sun_az=-140.0, sun_strength=7.5, sky_strength=0.22):
    """Warm low sun (azimuth measured from +X, counter-clockwise; -140 = from the south-west) and a
    physical sky with the same sun position for warm-horizon / blue-zenith fill."""
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_disc = False
    sky.sun_elevation = math.radians(sun_elev)
    sky.sun_rotation = math.radians(sun_az - 90)      # Cycles: sun azimuth = rotation + 90 degrees
    sky.altitude = 50
    sky.air_density = 1.6
    sky.dust_density = 2.5
    sky.ozone_density = 1.0
    # warm the sky fill so shadows go warm brown like the concept rather than blue
    tint = nt.nodes.new("ShaderNodeMix")
    tint.data_type = "RGBA"
    tint.blend_type = "MULTIPLY"
    tint.inputs[0].default_value = 0.55
    nt.links.new(sky.outputs["Color"], tint.inputs[6])
    tint.inputs[7].default_value = (1.0, 0.72, 0.5, 1.0)
    nt.links.new(tint.outputs[2], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = sky_strength
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    sun = bpy.data.objects.get("_pv_sun")
    if sun is None:
        sd = bpy.data.lights.new("_pv_sun", "SUN")
        sun = bpy.data.objects.new("_pv_sun", sd)
        scene.collection.objects.link(sun)
    sd = sun.data
    sd.energy = sun_strength
    sd.color = (1.0, 0.68, 0.40)
    sd.angle = math.radians(1.2)
    # light travels away from the sun: point the lamp's -Z along that direction
    el, az = math.radians(sun_elev), math.radians(sun_az)
    to_sun = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    sun.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()
    return sun


def setup_render(scene, samples=32, size=(960, 540)):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 10
    scene.cycles.light_sampling_threshold = 0.05
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.35
    scene.render.threads_mode = "AUTO"


def camera(scene, name="_pv_cam"):
    cam = bpy.data.objects.get(name)
    if cam is None:
        cd = bpy.data.cameras.new(name)
        cam = bpy.data.objects.new(name, cd)
        scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.clip_start = 0.1
    cam.data.clip_end = 2000
    return cam


def look_at(cam, eye, target, fov_v_deg=None, lens=None):
    cam.location = Vector(eye)
    d = Vector(target) - Vector(eye)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    if fov_v_deg is not None:
        cam.data.sensor_fit = "VERTICAL"
        cam.data.angle_y = math.radians(fov_v_deg)
    elif lens is not None:
        cam.data.sensor_fit = "AUTO"
        cam.data.lens = lens


def game_camera(cam, target, pitch=65.0, dist=34.0, fov_v=35.0, yaw_deg=0.0):
    """The roaming camera: yaw 0 looks along Blender +Y (Godot -Z) from behind and above the target."""
    p = math.radians(pitch)
    yaw = math.radians(yaw_deg)
    fwd = Vector((-math.sin(yaw), math.cos(yaw), 0))
    eye = Vector(target) - fwd * (dist * math.cos(p)) + Vector((0, 0, dist * math.sin(p)))
    look_at(cam, eye, target, fov_v_deg=fov_v)


def frame_box(cam, lo, hi, pitch_deg=32.0, yaw_deg=28.0, fill=0.9, lens=50, aspect=16 / 9):
    """Tilted three-quarter view from the front (+Y) that fits the bounding box."""
    centre = (lo + hi) / 2
    pitch = math.radians(pitch_deg)
    yaw = math.radians(yaw_deg)
    d = Vector((math.sin(yaw) * math.cos(pitch), math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    right = d.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(d).normalized()
    cam.data.sensor_fit = "AUTO"
    cam.data.lens = lens
    fov_h = 2 * math.atan(cam.data.sensor_width / (2 * lens))
    fov_v = 2 * math.atan(math.tan(fov_h / 2) / aspect)
    th, tv = math.tan(fov_h / 2) * fill, math.tan(fov_v / 2) * fill
    dist = 1.0
    for cx in (lo.x, hi.x):
        for cy in (lo.y, hi.y):
            for cz in (lo.z, hi.z):
                rel = Vector((cx, cy, cz)) - centre
                depth = rel.dot(d)
                dist = max(dist, depth + abs(rel.dot(right)) / th, depth + abs(rel.dot(up)) / tv)
    look_at(cam, centre + d * dist, centre)


def render(scene, path, samples=32, size=(960, 540)):
    setup_render(scene, samples, size)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


def preview_ground(col, z=-0.003, size=400.0, color="#9c8f7f"):
    """A warm dusty ground plane for single-asset previews (not exported)."""
    import bmesh
    name = "_pv_ground"
    ob = bpy.data.objects.get(name)
    if ob is not None:
        return ob
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    s = size / 2
    vs = [bm.verts.new(p) for p in ((-s, -s, z), (s, -s, z), (s, s, z), (-s, s, z))]
    bm.faces.new(vs)
    bm.to_mesh(me)
    bm.free()
    mat = bpy.data.materials.new("_pv_ground")
    mat.use_nodes = True
    b = mat.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = hex_to_linear(color) + (1.0,)
    b.inputs["Roughness"].default_value = 0.95
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob
