"""Character previews: telephoto portrait, three-quarter full body,
expression sheet (rendered from the in-memory character after export)."""
import math
import os

import bpy
import numpy as np

from . import faceshapes as FS
from . import facepaint as FP
from . import preview as PV
from . import util as U


def _clear_preview():
    for o in list(bpy.data.objects):
        if o.name.startswith("pv_"):
            bpy.data.objects.remove(o, do_unlink=True)


def portrait_scene(built, samples, size=(960, 540), lens=135.0, yaw=24.0, fstop=4.0, frame_h=2.1):
    """Camera and lights for a paparazzi-style telephoto head-and-shoulders shot."""
    _clear_preview()
    sc = bpy.context.scene
    PV.setup_cycles(sc, samples=samples, size=size)
    PV.world(sc, top=(0.28, 0.36, 0.52), horizon=(0.95, 0.60, 0.36), strength=0.45)
    Hh = built.head
    tgt = Hh.o + np.array([0.0, 0.05 * Hh.hh, -0.22 * Hh.hh])
    vfov = 2 * math.atan((36.0 * size[1] / size[0]) / 2 / lens)
    dist = (frame_h * Hh.hh * 0.5) / math.tan(vfov * 0.5)
    a = math.radians(yaw)
    cam_dir = np.array([math.sin(a), math.cos(a), 0.06])
    cam_dir /= np.linalg.norm(cam_dir)
    loc = tgt + cam_dir * dist
    PV.camera(sc, loc, tgt, lens=lens, fstop=fstop, focus=Hh.o + np.array([0, 0.30 * Hh.hh, 0]))
    # warm low key from camera left, soft cool fill, warm rim
    key = np.array([-0.85, 0.75, 0.42])
    PV.sun("pv_key", key, 6.5, (1.0, 0.68, 0.40), angle_deg=3.0)
    PV.area_light("pv_fill", tgt + np.array([1.4, 1.6, 0.2]), tgt, 1.6, 22.0, (0.70, 0.80, 1.0))
    PV.area_light("pv_rim", tgt + np.array([0.9, -1.2, 0.6]), tgt, 0.8, 55.0, (1.0, 0.72, 0.45))
    cdir = (loc - Hh.o) / np.linalg.norm(loc - Hh.o)
    PV.area_light("pv_catch", Hh.o + cdir * 1.2 + np.array([-0.25, 0.0, 0.30]), Hh.o, 0.30, 28.0, (1.0, 0.96, 0.92))
    # out of focus street behind
    _street_backdrop(tgt, cam_dir, dist)
    return sc


def _street_backdrop(tgt, cam_dir, dist):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    me = bpy.data.meshes.new("pv_backdrop")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("pv_backdrop", me)
    U.link(o)
    back = tgt - cam_dir * 4.0
    o.location = back
    PV.look_at(o, tgt + cam_dir * 10)
    o.rotation_euler.rotate_axis("X", 0.0)
    o.scale = (9, 6, 1)
    m = bpy.data.materials.new("pv_backdrop_mat")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    em = nt.nodes.new("ShaderNodeEmission")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (0.10, 0.07, 0.06, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.95, 0.55, 0.28, 1)
    nt.links.new(tc.outputs["Generated"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs[0])
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = 0.9
    nt.links.new(em.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    me.materials.append(m)
    o.visible_shadow = False
    o.visible_diffuse = False
    o.visible_glossy = True


def fullbody_scene(built, samples, size=(960, 540), yaw=32.0, elev=12.0, lens=55.0):
    _clear_preview()
    sc = bpy.context.scene
    PV.setup_cycles(sc, samples=samples, size=size)
    PV.world(sc, strength=0.55)
    L = built.layout
    H = L.z_top
    tgt = np.array([0.0, 0.0, H * 0.50])
    vfov = 2 * math.atan((36.0 * size[1] / size[0]) / 2 / lens)
    dist = (H * 1.18 * 0.5) / math.tan(vfov * 0.5)
    a, e = math.radians(yaw), math.radians(elev)
    d = np.array([math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)])
    PV.camera(sc, tgt + d * dist, tgt, lens=lens)
    PV.sun("pv_key", np.array([-0.7, 0.8, 0.45]), 6.0, (1.0, 0.70, 0.42), angle_deg=2.0)
    PV.area_light("pv_fill", tgt + np.array([2.2, 2.6, 0.6]), tgt, 3.0, 90.0, (0.7, 0.8, 1.0))
    PV.area_light("pv_rim", tgt + np.array([1.5, -2.5, 1.5]), tgt, 1.5, 160.0, (1.0, 0.72, 0.45))
    PV.ground(colour=(0.50, 0.38, 0.30))
    return sc


def render_set(built, prev_dir, samples, log=print):
    """Portrait, full body and expression sheet for one character."""
    name = built.spec.name
    main = built.main
    os.makedirs(prev_dir, exist_ok=True)
    PV.upgrade_materials()
    FP.paint_previews()
    out = {}
    FS.set_expression(main, "neutral")
    portrait_scene(built, samples)
    out["portrait"] = PV.render(bpy.context.scene, os.path.join(prev_dir, "char_%s_portrait.png" % name))
    fullbody_scene(built, samples)
    out["full"] = PV.render(bpy.context.scene, os.path.join(prev_dir, "char_%s_full.png" % name))
    # expression sheet
    tmp = []
    for ex in ("neutral", "smile", "shock", "anger", "sad", "talk"):
        FS.set_expression(main, ex)
        FP.paint_previews(ex)
        portrait_scene(built, max(12, samples // 2), size=(320, 270), lens=135, yaw=14.0, frame_h=1.45)
        p = os.path.join(prev_dir, "char_tmp_%s_%s.png" % (name, ex))
        PV.render(bpy.context.scene, p)
        tmp.append(p)
    FS.set_expression(main, "neutral")
    FP.paint_previews()
    sheet = os.path.join(prev_dir, "char_%s_expressions.png" % name)
    PV.compose(tmp, 3, sheet, labels=["neutral", "smile", "shock", "anger", "sad", "talk"], cell=(320, 270))
    for p in tmp:
        try:
            os.remove(p)
        except OSError:
            pass
    out["expressions"] = sheet
    return out


def prop_shot(root, path, samples):
    """Three-quarter studio shot of a hand prop."""
    _clear_preview()
    from . import util as U
    sc = bpy.context.scene
    PV.upgrade_materials()
    PV.setup_cycles(sc, samples=samples, size=(480, 360))
    PV.world(sc, strength=0.7)
    if root.name == "shopping_bags":
        root.rotation_euler = (math.radians(-90), 0, 0)      # hang the bags as they are carried
        bpy.context.view_layer.update()
    meshes = [o for o in U.hierarchy(root) if o.type == "MESH"]
    import mathutils
    lo = np.array([1e9] * 3)
    hi = -lo
    for o in meshes:
        for c in o.bound_box:
            w = np.array(o.matrix_world @ mathutils.Vector(c))
            lo, hi = np.minimum(lo, w), np.maximum(hi, w)
    tgt = (lo + hi) * 0.5
    size = float(np.max(hi - lo))
    d = np.array([0.75, 0.55, 0.40])
    d /= np.linalg.norm(d)
    PV.camera(sc, tgt + d * size * 2.6, tgt, lens=60)
    PV.sun("pv_key", np.array([-0.6, 0.6, 0.6]), 5.0, (1.0, 0.75, 0.5), angle_deg=4.0)
    PV.area_light("pv_fill", tgt + np.array([0.6, 0.8, 0.3]) * size * 3, tgt, size * 2, 60.0 * size * size * 10, (0.7, 0.8, 1.0))
    PV.render(sc, path)
