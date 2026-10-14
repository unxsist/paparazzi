"""Cycles CPU previews: telephoto portraits in warm golden light,
three-quarter full bodies, expression sheets, line-ups and contact sheets.

Material upgrades here (subsurface skin, cloth sheen, wet eyes, AO from the
vertex colours) are preview only; they are applied after export so the
exported materials stay plain (base colour, roughness, metallic)."""
import math
import os
import shutil
import subprocess

import bpy
import numpy as np
from mathutils import Vector

from . import util as U

COLOR_ATTR = "Col"
# skin tints, the same as the game's skin material (Surfaces.cs): five o'clock shadow and blush
SKIN_STUBBLE = (0.46, 0.49, 0.62)
SKIN_BLUSH = (1.0, 0.70, 0.68)
SKIN_TINT_GAIN = 1.0


def setup_cycles(scene, samples=32, size=(960, 540), threads=2, transparent=False):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.preview_samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 6
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.blur_glossy = 1.0
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = transparent
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.cycles.shadow_terminator_geometry_offset = 0.1


def world(scene, top=(0.30, 0.42, 0.62), horizon=(1.0, 0.62, 0.36), strength=0.6):
    w = bpy.data.worlds.new("pv_world")
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    ramp.color_ramp.elements[0].position = 0.45
    ramp.color_ramp.elements[0].color = (*horizon, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (*top, 1)
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    nt.links.new(bg.outputs[0], out.inputs[0])
    return w


def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def area_light(name, location, target, size, energy, colour):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = energy
    ld.size = size
    ld.color = colour
    o = bpy.data.objects.new(name, ld)
    U.link(o)
    o.location = Vector(location)
    look_at(o, target)
    try:
        o.visible_camera = False
    except Exception:
        pass
    return o


def sun(name, direction, energy, colour, angle_deg=1.2):
    ld = bpy.data.lights.new(name, "SUN")
    ld.energy = energy
    ld.color = colour
    ld.angle = math.radians(angle_deg)
    o = bpy.data.objects.new(name, ld)
    U.link(o)
    d = Vector(direction).normalized()
    o.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    return o


def camera(scene, location, target, lens=85.0, name="pv_cam", fstop=None, focus=None):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = 36.0
    cd.sensor_fit = "HORIZONTAL"
    cd.clip_start = 0.02
    cd.clip_end = 400
    c = bpy.data.objects.new(name, cd)
    U.link(c)
    c.location = Vector(location)
    look_at(c, target)
    if fstop:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fstop
        cd.dof.focus_distance = (Vector(focus if focus is not None else target) - Vector(location)).length
    scene.camera = c
    return c


def ground(size=30.0, colour=(0.42, 0.33, 0.27), name="pv_ground"):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=size * 0.5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    g = bpy.data.objects.new(name, me)
    U.link(g)
    m = bpy.data.materials.new(name + "_mat")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Roughness"].default_value = 0.85
    me.materials.append(m)
    return g


def backdrop(centre, normal_y=-1.0, w=6.0, h=4.0, colour=(0.5, 0.33, 0.22), name="pv_backdrop", dist=2.0):
    """A big soft plane behind a portrait subject (out of focus street tone)."""
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    U.link(o)
    o.scale = (w, h, 1)
    o.rotation_euler = (math.radians(90), 0, 0)
    o.location = Vector(centre) + Vector((0, -dist * normal_y * -1, 0))
    m = bpy.data.materials.new(name + "_mat")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Y"], ramp.inputs[0])
    ramp.color_ramp.elements[0].color = (colour[0] * 0.55, colour[1] * 0.5, colour[2] * 0.55, 1)
    ramp.color_ramp.elements[1].color = (colour[0] * 1.6, colour[1] * 1.3, colour[2] * 1.0, 1)
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 1.0
    me.materials.append(m)
    o.visible_shadow = False
    return o


def golden_rig(target, scale=1.0, key_dir=(-0.75, 0.9, 0.55), key_energy=7.5, fill=True, rim=True):
    """Warm low sun key, soft cool fill, warm rim from behind."""
    t = Vector(target)
    sun("pv_key", Vector(key_dir), key_energy, (1.0, 0.70, 0.42), angle_deg=2.5)
    if fill:
        area_light("pv_fill", t + Vector((1.6, 2.2, 0.4)) * scale, t, 2.5 * scale, 60.0 * scale * scale,
                   (0.70, 0.80, 1.0))
    if rim:
        area_light("pv_rim", t + Vector((1.2, -2.0, 1.2)) * scale, t, 1.0 * scale, 90.0 * scale * scale,
                   (1.0, 0.75, 0.5))


# ---------------------------------------------------------------------------
def upgrade_materials():
    """Preview-only shading: SSS skin, cloth sheen, wet eyes, glass cornea,
    and the baked AO (vertex colour R) multiplied into the base colour."""
    for m in bpy.data.materials:
        if not m.use_nodes or m.name.startswith("pv_") or m.get("pv_upgraded"):
            continue
        nt = m.node_tree
        b = nt.nodes.get("Principled BSDF")
        if b is None:
            continue
        m["pv_upgraded"] = True
        name = m.name
        base = tuple(b.inputs["Base Color"].default_value)
        surf = name.split("_")[0]
        if surf == "skin" and name not in ("skin_mouth",):
            b.inputs["Subsurface Weight"].default_value = 0.22
            b.inputs["Subsurface Radius"].default_value = (1.0, 0.40, 0.22)
            b.inputs["Subsurface Scale"].default_value = 0.006
            b.inputs["Roughness"].default_value = 0.42
            b.inputs["Specular IOR Level"].default_value = 0.45
        elif surf == "skin":
            b.inputs["Roughness"].default_value = 0.5
        elif surf == "hair":
            b.inputs["Roughness"].default_value = 0.38
            b.inputs["Specular IOR Level"].default_value = 0.6
            b.inputs["Coat Weight"].default_value = 0.0
            b.inputs["Roughness"].default_value = 0.5
            b.inputs["Sheen Weight"].default_value = 0.5
            b.inputs["Sheen Tint"].default_value = (base[0] * 1.5, base[1] * 1.5, base[2] * 1.5, 1)
        elif name == "eye_cornea":
            # transparent + gloss (no refraction, so light still reaches the iris)
            out = nt.nodes.get("Material Output")
            tr = nt.nodes.new("ShaderNodeBsdfTransparent")
            gl = nt.nodes.new("ShaderNodeBsdfGlossy")
            gl.inputs["Roughness"].default_value = 0.015
            lw = nt.nodes.new("ShaderNodeLayerWeight")
            lw.inputs["Blend"].default_value = 0.12
            mix = nt.nodes.new("ShaderNodeMixShader")
            nt.links.new(lw.outputs["Fresnel"], mix.inputs[0])
            nt.links.new(tr.outputs[0], mix.inputs[1])
            nt.links.new(gl.outputs[0], mix.inputs[2])
            add = nt.nodes.new("ShaderNodeAddShader")
            gl2 = nt.nodes.new("ShaderNodeBsdfGlossy")
            gl2.inputs["Roughness"].default_value = 0.01
            gl2.inputs["Color"].default_value = (0.06, 0.06, 0.06, 1)
            nt.links.new(mix.outputs[0], add.inputs[0])
            nt.links.new(gl2.outputs[0], add.inputs[1])
            nt.links.new(add.outputs[0], out.inputs["Surface"])
            continue
        elif surf == "eye":
            b.inputs["Coat Weight"].default_value = 1.0
            b.inputs["Coat Roughness"].default_value = 0.02
            b.inputs["Coat IOR"].default_value = 1.45
            if name == "eye_sclera":
                b.inputs["Subsurface Weight"].default_value = 0.2
                b.inputs["Subsurface Radius"].default_value = (1.0, 0.5, 0.4)
                b.inputs["Subsurface Scale"].default_value = 0.003
        elif surf in ("cloth", "fabric"):
            b.inputs["Sheen Weight"].default_value = 0.6
            b.inputs["Sheen Roughness"].default_value = 0.45
            b.inputs["Sheen Tint"].default_value = (1, 1, 1, 1)
        elif surf == "leather":
            b.inputs["Coat Weight"].default_value = 0.12      # a soft sheen, not lacquer
            b.inputs["Coat Roughness"].default_value = 0.4
        elif name.startswith("plastic_lens") or name == "plastic_teeth":
            b.inputs["Coat Weight"].default_value = 1.0
            b.inputs["Coat Roughness"].default_value = 0.02
        # AO multiply from the colour attribute (R)
        if name == "eye_cornea":
            continue
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_type = "GEOMETRY"
        attr.attribute_name = COLOR_ATTR
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(attr.outputs["Color"], sep.inputs[0])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value = 0.30
        mr.inputs["To Max"].default_value = 1.0
        nt.links.new(sep.outputs[0], mr.inputs["Value"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs[6].default_value = b.inputs["Base Color"].default_value
        nt.links.new(mr.outputs["Result"], mix.inputs[7])
        if surf == "skin" and name not in ("skin_mouth", "skin_tongue"):
            # soft stubble / blush from the vertex colours (B amount, A stubble or blush), as in the game
            tint = nt.nodes.new("ShaderNodeMix")
            tint.data_type = "RGBA"
            tint.inputs[6].default_value = SKIN_BLUSH + (1.0,)
            tint.inputs[7].default_value = SKIN_STUBBLE + (1.0,)
            sep_a = nt.nodes.new("ShaderNodeAttribute")
            sep_a.attribute_type = "GEOMETRY"
            sep_a.attribute_name = COLOR_ATTR
            nt.links.new(sep_a.outputs["Alpha"], tint.inputs["Factor"])
            tinted = nt.nodes.new("ShaderNodeMix")
            tinted.data_type = "RGBA"
            tinted.blend_type = "MULTIPLY"
            tinted.inputs["Factor"].default_value = 1.0
            nt.links.new(mix.outputs[2], tinted.inputs[6])
            nt.links.new(tint.outputs[2], tinted.inputs[7])
            amt = nt.nodes.new("ShaderNodeMath")
            amt.operation = "MULTIPLY"
            amt.use_clamp = True
            amt.inputs[1].default_value = SKIN_TINT_GAIN
            nt.links.new(sep.outputs[2], amt.inputs[0])
            out_mix = nt.nodes.new("ShaderNodeMix")
            out_mix.data_type = "RGBA"
            nt.links.new(amt.outputs[0], out_mix.inputs["Factor"])
            nt.links.new(mix.outputs[2], out_mix.inputs[6])
            nt.links.new(tinted.outputs[2], out_mix.inputs[7])
            nt.links.new(out_mix.outputs[2], b.inputs["Base Color"])
        else:
            nt.links.new(mix.outputs[2], b.inputs["Base Color"])


def render(scene, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


def compose(paths, cols, out_path, labels=None, cell=None, bg=(0.08, 0.06, 0.05)):
    """Grid of images into one PNG.  Uses ImageMagick for labels when
    available, numpy otherwise."""
    magick = shutil.which("magick") or shutil.which("montage")
    if magick and labels:
        args = [magick, "montage"] if magick.endswith("magick") else [magick]
        for p, l in zip(paths, labels):
            args += ["-label", l, p]
        geo = "%dx%d+2+2" % cell if cell else "+2+2"
        args += ["-tile", "%dx" % cols, "-geometry", geo, "-background", "#1a1410", "-fill", "#f6d09c",
                 "-pointsize", "14", out_path]
        try:
            subprocess.run(args, check=True, capture_output=True, timeout=120)
            return out_path
        except Exception as exc:
            print("montage failed (%s); numpy compose" % exc)
    imgs = []
    for p in paths:
        im = bpy.data.images.load(p)
        w, h = im.size
        a = np.array(im.pixels[:], np.float32).reshape(h, w, 4)
        imgs.append(a)
        bpy.data.images.remove(im)
    h = max(a.shape[0] for a in imgs)
    w = max(a.shape[1] for a in imgs)
    rows = (len(imgs) + cols - 1) // cols
    out = np.zeros((rows * h, cols * w, 4), np.float32)
    out[..., :3] = bg
    out[..., 3] = 1
    for i, a in enumerate(imgs):
        r, c = divmod(i, cols)
        r = rows - 1 - r
        out[r * h:r * h + a.shape[0], c * w:c * w + a.shape[1]] = a
    im = bpy.data.images.new("compose", cols * w, rows * h, alpha=False)
    im.pixels.foreach_set(out.ravel())
    im.filepath_raw = out_path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)
    return out_path
