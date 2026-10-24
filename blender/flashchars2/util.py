"""Scene, mesh, material and export helpers for the v2 character pipeline.

Conventions (docs/art/ASSET_SPEC.md): metres, Z up, the character's front is
+Y, its right side is +X, origin between the feet at the sole.  Materials are
named <surface>_<colour>; Godot swaps them for its own surface shaders, so the
base colour, roughness and metallic here are what carries over.
"""
import json
import math
import os
import struct

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

FPS = 30

# ---------------------------------------------------------------------------
# materials: name -> (sRGB hex, roughness, metallic)
# ---------------------------------------------------------------------------
SKIN_TONES = {
    "fair": "F3C9AE", "light": "EDB592", "peach": "E7A987", "tan": "D29467",
    "olive": "BF8A5E", "brown": "9C6443", "deep": "6E4330",
}
HAIR_COLOURS = {
    "brown": "6B4429", "chestnut": "7E4A2A", "darkbrown": "3B2618", "black": "1E1A18",
    "blonde": "E2BC6E", "platinum": "F0DCA6", "honey": "C99A4E", "grey": "B3AEA8",
    "silver": "CFCCC8", "steel": "8F8B87", "red": "A24A28", "auburn": "7A3420", "white": "E9E6E0",
    "lash": "1A1514", "stubble": "4A3A30",
    "pepper": "5A534E",          # grizzled dark grey (Vic's greying brows)
    # painted brows: a shade darker than the hair, so they read boldly on the skin
    "brow_brown": "45291A", "brow_honey": "8C6131", "brow_blonde": "9E7638", "brow_black": "17130F",
    "brow_pepper": "433E3A", "brow_chestnut": "4E2C18", "brow_darkbrown": "2A1A10", "brow_red": "6E2E18",
    "brow_auburn": "552414", "brow_grey": "77716B", "brow_steel": "5E5A56", "brow_platinum": "B0915C",
}
IRIS_COLOURS = {
    "brown": "9C6A38", "hazel": "8A6A34", "blue": "4E8FD0", "green": "5E9A55",
    "grey": "7F95A6", "amber": "B07A2A", "darkbrown": "4A2D18",
    "sage": "5F7A55",          # muted hazel-green (Kiki): less saturated than "green"
}
# inner iris (collarette) colours; by default the iris colour mixed toward pale gold
IRIS_INNER = {
    "sage": "72845A",          # a touch lighter and warmer than the outer band, no glow
}
MATERIALS = {
    # eyes
    "eye_sclera": ("F2EEE8", 0.18, 0.0),
    "eye_pupil": ("0A0807", 0.10, 0.0),
    "eye_limbal": ("2A1C14", 0.15, 0.0),
    "eye_cornea": ("FFFFFF", 0.02, 0.0),
    "eye_highlight": ("FFFFFF", 0.05, 0.0),
    # Vic's heavy five o'clock shadow (only he uses olive stubble): darker and greyer than the
    # generic skin_stubble_<tone> mix, so it reads on olive skin from the game camera
    "skin_stubble_olive": ("8A7261", 0.62, 0.0),
    # mouth
    "skin_mouth": ("6A2A2C", 0.45, 0.0),
    "skin_tongue": ("C0616A", 0.40, 0.0),
    "plastic_teeth": ("F4EFE4", 0.22, 0.0),
    # cloth (woven garments)
    "cloth_red": ("C9372F", 0.85, 0.0),
    "cloth_red_dark": ("8E241F", 0.85, 0.0),
    "cloth_denim": ("4F74A4", 0.88, 0.0),
    "cloth_denim_light": ("7B9CC6", 0.88, 0.0),
    "cloth_denim_dark": ("2E4466", 0.88, 0.0),
    "cloth_denim_seam": ("C9A15A", 0.80, 0.0),
    "cloth_white": ("EFEBE3", 0.85, 0.0),
    "cloth_cream": ("EADFC8", 0.85, 0.0),
    "cloth_black": ("1D1D22", 0.70, 0.0),
    "cloth_suit_black": ("202128", 0.62, 0.0),
    "cloth_shirt_white": ("F1EFEA", 0.70, 0.0),
    "cloth_khaki": ("BCA57B", 0.88, 0.0),
    "cloth_khaki_dark": ("8E7A55", 0.88, 0.0),
    "cloth_olive": ("6F6B45", 0.88, 0.0),
    "cloth_maroon": ("6F2D3B", 0.86, 0.0),
    "cloth_charcoal": ("43454B", 0.86, 0.0),
    "cloth_grey": ("8C8E93", 0.86, 0.0),
    "cloth_pink": ("F07DB5", 0.55, 0.0),
    "cloth_hotpink": ("E8559C", 0.55, 0.0),
    "cloth_navy": ("27324F", 0.82, 0.0),
    "cloth_navy_cop": ("1F2A44", 0.75, 0.0),
    "cloth_teal": ("2A9C93", 0.85, 0.0),
    "cloth_yellow": ("E8B83A", 0.85, 0.0),
    "cloth_orange": ("E2782F", 0.85, 0.0),
    "cloth_green": ("4F8F4F", 0.85, 0.0),
    "cloth_lilac": ("A890C8", 0.85, 0.0),
    "cloth_sky": ("7FB4DC", 0.85, 0.0),
    "cloth_mint": ("8FD0B4", 0.85, 0.0),
    "cloth_coral": ("EE7D68", 0.85, 0.0),
    "cloth_purple": ("6A4C9A", 0.85, 0.0),
    "cloth_beige": ("D6C3A0", 0.88, 0.0),
    "cloth_brown": ("7A5539", 0.88, 0.0),
    "cloth_tan": ("C29A6C", 0.88, 0.0),
    "cloth_floral_teal": ("3FA7A0", 0.85, 0.0),
    "cloth_floral_red": ("D9534A", 0.85, 0.0),
    "cloth_tracksuit_red": ("B42A32", 0.55, 0.0),
    "cloth_tracksuit_black": ("1E1E24", 0.50, 0.0),
    "cloth_stripe_white": ("F2F0EA", 0.6, 0.0),
    "cloth_apron_red": ("B8322E", 0.80, 0.0),
    # knit / soft fabric (caps, socks, ribbing, straps)
    "fabric_blue": ("2F57B8", 0.90, 0.0),
    "fabric_blue_dark": ("1F3C86", 0.90, 0.0),
    "fabric_khaki_faded": ("A89878", 0.92, 0.0),
    "fabric_black": ("1A1A1E", 0.85, 0.0),
    "fabric_white": ("F0EEE8", 0.90, 0.0),
    "fabric_red": ("C23A32", 0.90, 0.0),
    "fabric_straw": ("D9BE7E", 0.92, 0.0),
    "fabric_straw_band": ("3E5A8E", 0.85, 0.0),
    "fabric_navy": ("223052", 0.85, 0.0),
    "fabric_yellow": ("E8B83A", 0.90, 0.0),
    "fabric_purple": ("6A4C9A", 0.90, 0.0),
    "fabric_pink": ("F5A3C7", 0.85, 0.0),
    "fabric_olive": ("5E6040", 0.90, 0.0),
    "fabric_grey": ("8A8C90", 0.90, 0.0),
    "fabric_brown": ("6B4A32", 0.90, 0.0),
    # leather
    "leather_brown": ("6E4128", 0.48, 0.0),
    "leather_tan": ("A0693D", 0.50, 0.0),
    "leather_black": ("232022", 0.40, 0.0),
    "leather_jacket_brown": ("5A3321", 0.62, 0.0),
    "leather_pink": ("EE6FAE", 0.35, 0.0),
    "leather_red": ("A82A2A", 0.40, 0.0),
    "leather_white": ("ECE8E0", 0.45, 0.0),
    # rubber, plastic, metal
    "rubber": ("2A2A2C", 0.80, 0.0),
    "rubber_white": ("EFEDE6", 0.75, 0.0),
    "rubber_gum": ("B07A48", 0.75, 0.0),
    "plastic_black": ("141416", 0.18, 0.0),
    "plastic_lens_black": ("0A0B0E", 0.05, 0.0),
    "plastic_lens_brown": ("2A170C", 0.05, 0.0),
    "plastic_white": ("F2F0EA", 0.30, 0.0),
    "plastic_pink": ("F07AB4", 0.25, 0.0),
    "plastic_red": ("C8302C", 0.30, 0.0),
    "plastic_blue": ("2F6FD0", 0.30, 0.0),
    "plastic_skin": ("D9B49A", 0.40, 0.0),
    "plastic_nail_pink": ("F05A9E", 0.12, 0.0),
    "plastic_nail_red": ("C8233A", 0.12, 0.0),
    "plastic_screen": ("101826", 0.08, 0.0),
    "plastic_yellow": ("F2C230", 0.30, 0.0),
    "metal_dark": ("3A3D42", 0.35, 1.0),
    "metal_gunmetal": ("53575E", 0.30, 1.0),
    "metal_silver": ("C9CCD0", 0.22, 1.0),
    "chrome": ("E3E6EA", 0.06, 1.0),
    "gold": ("E9B54E", 0.22, 1.0),
    "brass": ("C69A48", 0.30, 1.0),
    "glass_lens": ("1A2230", 0.02, 0.0),
    "plastic_map_cream": ("EFE5C8", 0.85, 0.0),
    "plastic_map_teal": ("3FA7A0", 0.80, 0.0),
    "plastic_map_red": ("D9534A", 0.80, 0.0),
    "plastic_map_yellow": ("F2C230", 0.80, 0.0),
    "plastic_cup_white": ("F2EEE6", 0.60, 0.0),
    "plastic_cup_brown": ("6E4128", 0.70, 0.0),
    "plastic_lid_white": ("F7F5F0", 0.35, 0.0),
    "plastic_bag_pink": ("F29BC4", 0.70, 0.0),
    "plastic_bag_white": ("F4F2EC", 0.70, 0.0),
    "plastic_bag_kraft": ("B98A5A", 0.85, 0.0),
    "plastic_bag_black": ("1E1E22", 0.55, 0.0),
    "plastic_bag_teal": ("2A9C93", 0.65, 0.0),
    "fabric_ribbon_gold": ("E2B44E", 0.45, 0.0),
    "plastic_flash_white": ("F6F4EE", 0.25, 0.0),
    "plastic_red_ring": ("D02A2A", 0.35, 0.0),
    "rubber_grip": ("1C1C1E", 0.85, 0.0),
    "metal_lens_white": ("E8E6E0", 0.35, 0.3),
    "fur_dummy": ("000000", 1.0, 0.0),
    "fabric_dog_collar": ("C8302C", 0.6, 0.0),
}


def srgb_to_linear(c):
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def hex_rgba(h, alpha=1.0):
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), alpha)


def _mix_hex(a, b, t):
    a = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return "".join("%02X" % int(round(x + (y - x) * t)) for x, y in zip(a, b))


def material_spec(name):
    """(hex, roughness, metallic) for a material name, deriving skin, lip,
    hair and iris variants from the tone tables."""
    if name in MATERIALS:
        return MATERIALS[name]
    parts = name.split("_")
    if parts[0] == "skin":
        if len(parts) == 3 and parts[1] == "lips" and parts[2] in SKIN_TONES:
            return (_mix_hex(SKIN_TONES[parts[2]], "B5525A", 0.38), 0.38, 0.0)
        if len(parts) == 3 and parts[1] == "lipstick":
            return ({"pink": "E0508E", "red": "B8202E", "nude": "C9786E", "coral": "E06A5A"}[parts[2]], 0.25, 0.0)
        if len(parts) == 3 and parts[1] == "nail" and parts[2] in SKIN_TONES:
            return (_mix_hex(SKIN_TONES[parts[2]], "F6E2DA", 0.45), 0.25, 0.0)
        if len(parts) == 3 and parts[1] == "stubble" and parts[2] in SKIN_TONES:
            return (_mix_hex(SKIN_TONES[parts[2]], "4D4048", 0.20), 0.6, 0.0)
        if len(parts) == 3 and parts[1] == "shadow" and parts[2] in SKIN_TONES:
            return (_mix_hex(SKIN_TONES[parts[2]], "3A3436", 0.16), 0.55, 0.0)
        if len(parts) == 3 and parts[1] == "greystubble" and parts[2] in SKIN_TONES:
            return (_mix_hex(SKIN_TONES[parts[2]], "8A8580", 0.35), 0.6, 0.0)
        if len(parts) == 3 and parts[1] == "blush" and parts[2] in SKIN_TONES:
            return (_mix_hex(SKIN_TONES[parts[2]], "E87A82", 0.22), 0.5, 0.0)
        if len(parts) == 2 and parts[1] in SKIN_TONES:
            return (SKIN_TONES[parts[1]], 0.50, 0.0)
    if parts[0] == "hair" and name[5:] in HAIR_COLOURS:
        return (HAIR_COLOURS[name[5:]], 0.45 if len(parts) == 2 else 0.6, 0.0)
    if parts[0] == "eye" and len(parts) == 3 and parts[1] == "iris" and parts[2] in IRIS_COLOURS:
        return (IRIS_COLOURS[parts[2]], 0.12, 0.0)
    if parts[0] == "eye" and len(parts) == 3 and parts[1] == "irisin" and parts[2] in IRIS_INNER:
        return (IRIS_INNER[parts[2]], 0.12, 0.0)
    if parts[0] == "eye" and len(parts) == 3 and parts[1] == "irisin" and parts[2] in IRIS_COLOURS:
        return (_mix_hex(IRIS_COLOURS[parts[2]], "F2C98A", 0.35), 0.12, 0.0)
    if parts[0] == "dog":
        pass
    raise KeyError("no material spec for %r" % name)


def material(name):
    """Get or create the material `name` (Principled BSDF, flat values)."""
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    hexc, rough, metal = material_spec(name)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    alpha = 1.0
    if name == "eye_cornea":
        alpha = 0.06
        mat.surface_render_method = "BLENDED"
        try:
            mat.blend_method = "BLEND"
        except Exception:
            pass
    col = hex_rgba(hexc, alpha)
    bsdf.inputs["Base Color"].default_value = col
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
    mat.diffuse_color = col
    mat.roughness = rough
    mat.metallic = metal
    return mat


# ---------------------------------------------------------------------------
# scene
# ---------------------------------------------------------------------------
def reset_scene(fps=FPS):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.render.fps_base = 1.0
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.frame_start = 0
    return scene


def link(obj, collection=None):
    (collection or bpy.context.scene.collection).objects.link(obj)
    return obj


def select_only(objs, active=None):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or (objs[0] if objs else None)


def new_empty(name, location=(0, 0, 0), parent=None, size=0.05):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "PLAIN_AXES"
    e.empty_display_size = size
    e.location = Vector(location)
    link(e)
    if parent is not None:
        e.parent = parent
    return e


def hierarchy(root):
    out = [root]
    for c in root.children:
        out.extend(hierarchy(c))
    return out


# ---------------------------------------------------------------------------
# meshes from numpy
# ---------------------------------------------------------------------------
def mesh_from_numpy(name, verts, tris=None, quads=None, link_obj=True):
    """Create a mesh object from vertex positions (N,3) and triangle (M,3) /
    quad (K,4) index arrays."""
    verts = np.asarray(verts, dtype=np.float32).reshape(-1, 3)
    polys = []
    if tris is not None and len(tris):
        polys.append(np.asarray(tris, dtype=np.int32).reshape(-1, 3))
    if quads is not None and len(quads):
        polys.append(np.asarray(quads, dtype=np.int32).reshape(-1, 4))
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.ravel())
    sizes = np.concatenate([np.full(len(p), p.shape[1], np.int32) for p in polys]) if polys else np.zeros(0, np.int32)
    loops = np.concatenate([p.ravel() for p in polys]) if polys else np.zeros(0, np.int32)
    me.loops.add(len(loops))
    me.loops.foreach_set("vertex_index", loops)
    me.polygons.add(len(sizes))
    starts = np.zeros(len(sizes), np.int32)
    if len(sizes):
        starts[1:] = np.cumsum(sizes)[:-1]
    me.polygons.foreach_set("loop_start", starts)
    me.update(calc_edges=True)
    me.validate(clean_customdata=False)
    obj = bpy.data.objects.new(name, me)
    if link_obj:
        link(obj)
    return obj


def mesh_verts(obj):
    me = obj.data
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    return v.reshape(-1, 3)


def set_mesh_verts(obj, verts):
    obj.data.vertices.foreach_set("co", np.asarray(verts, np.float32).ravel())
    obj.data.update()


def mesh_tris(obj):
    """Triangulated faces (M,3) via loop triangles."""
    me = obj.data
    me.calc_loop_triangles()
    t = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", t)
    return t.reshape(-1, 3)


def face_centers(obj):
    me = obj.data
    c = np.empty(len(me.polygons) * 3, np.float32)
    me.polygons.foreach_get("center", c)
    return c.reshape(-1, 3)


def face_normals(obj):
    me = obj.data
    c = np.empty(len(me.polygons) * 3, np.float32)
    me.polygons.foreach_get("normal", c)
    return c.reshape(-1, 3)


def vertex_normals(obj):
    me = obj.data
    n = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("normal", n)
    return n.reshape(-1, 3)


def edges(obj):
    me = obj.data
    e = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", e)
    return e.reshape(-1, 2)


def tri_count(obj):
    me = obj.data
    n = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_total", n)
    return int(np.sum(np.maximum(n - 2, 0)))


def transform_mesh(obj, matrix):
    obj.data.transform(Matrix(matrix))
    obj.data.update()


def apply_modifiers(obj):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    new_me = bpy.data.meshes.new_from_object(eval_obj, preserve_all_data_layers=True, depsgraph=depsgraph)
    old = obj.data
    obj.modifiers.clear()
    obj.data = new_me
    new_me.name = old.name
    bpy.data.meshes.remove(old)
    return obj


def shade_smooth(obj):
    obj.data.shade_smooth()


def decimate(obj, target_tris, vgroup=None, factor=1.0, invert=False):
    """Collapse-decimate `obj` to about `target_tris` triangles.  With a
    vertex group, low weights are protected (Blender adds a length cost
    to edges whose vertices have low weight), scaled by `factor`."""
    cur = tri_count(obj)
    if cur <= target_tris:
        return obj
    for _ in range(3):
        cur = tri_count(obj)
        if cur <= target_tris * 1.03:
            break
        m = obj.modifiers.new("decimate", "DECIMATE")
        m.decimate_type = "COLLAPSE"
        m.ratio = max(0.0005, min(1.0, target_tris / float(cur)))
        m.use_collapse_triangulate = True
        if vgroup:
            m.vertex_group = vgroup
            m.vertex_group_factor = factor
            m.invert_vertex_group = invert
        apply_modifiers(obj)
    return obj


def join(objs, name):
    """Join mesh objects into the first one (renamed `name`)."""
    objs = [o for o in objs if o is not None]
    if len(objs) == 1:
        objs[0].name = name
        objs[0].data.name = name
        return objs[0]
    base = objs[0]
    select_only(objs, active=base)
    with bpy.context.temp_override(active_object=base, selected_editable_objects=objs,
                                   selected_objects=objs, object=base):
        bpy.ops.object.join()
    base.name = name
    base.data.name = name
    return base


def assign_material(obj, name):
    """Give every face of obj the material `name` (single slot)."""
    me = obj.data
    me.materials.clear()
    me.materials.append(material(name))
    return obj


def set_face_materials(obj, names_per_face):
    """names_per_face: sequence of material names, one per polygon."""
    me = obj.data
    me.materials.clear()
    uniq = []
    for n in names_per_face:
        if n not in uniq:
            uniq.append(n)
    for n in uniq:
        me.materials.append(material(n))
    idx = np.array([uniq.index(n) for n in names_per_face], np.int32) if len(uniq) > 1 else \
        np.zeros(len(names_per_face), np.int32)
    me.polygons.foreach_set("material_index", idx)
    me.update()


def set_face_material_index(obj, mat_names, index):
    me = obj.data
    me.materials.clear()
    for n in mat_names:
        me.materials.append(material(n))
    me.polygons.foreach_set("material_index", np.asarray(index, np.int32))
    me.update()


def face_material_names(obj):
    me = obj.data
    idx = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", idx)
    names = [m.name if m else "" for m in me.materials]
    return [names[i] for i in idx]


def bisect(obj, co, no, geom_filter=None):
    """Cut every face of obj by the plane (co, no) (no deletion).  With
    geom_filter(verts (N,3)) -> bool mask only faces whose vertices are all
    selected by the filter are cut."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    if geom_filter is not None:
        vs = np.array([v.co[:] for v in bm.verts], np.float32)
        keep = geom_filter(vs)
        faces = [f for f in bm.faces if all(keep[v.index] for v in f.verts)]
        ed = set()
        vv = set()
        for f in faces:
            ed.update(f.edges)
            vv.update(f.verts)
        geom = list(vv) + list(ed) + faces
    else:
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    if geom:
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=Vector(co), plane_no=Vector(no),
                               clear_inner=False, clear_outer=False)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


# ---------------------------------------------------------------------------
# export / glb
# ---------------------------------------------------------------------------
def export_glb(root, path, animations=True, morph=True, extras=False, images="AUTO", quality=90):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    objs = hierarchy(root)
    select_only(objs, active=root)
    kwargs = dict(
        filepath=path,
        export_format="GLTF_SEPARATE" if path.endswith(".gltf") else "GLB",
        use_selection=True,
        export_apply=False,
        export_yup=True,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
        export_skins=True,
        export_def_bones=False,
        export_leaf_bone=False,
        export_animations=animations,
        export_extras=extras,       # characters: the painted face's shapes (facepaint.py)
        export_texcoords=True,
        export_normals=True,
        export_tangents=False,
        export_morph=morph,
        # no morph normals: the meshes carry custom normals from their fields, and Blender's
        # shape-key normals ignore those, so every key would revert the shading to the facets
        export_morph_normal=False,
        export_morph_tangent=False,
        export_morph_animation=False,
        export_try_sparse_sk=True,
        export_vertex_color="ACTIVE",
        export_all_vertex_colors=False,
        export_rest_position_armature=True,
        export_hierarchy_full_collections=False,
        export_image_format=images,          # the Meshy models: JPEG (their textures were 16 MB as PNG)
        export_jpeg_quality=quality,
        export_image_quality=quality,
    )
    if animations:
        kwargs.update(
            export_animation_mode="ACTIONS",
            export_nla_strips=True,
            export_force_sampling=True,
            export_frame_range=False,
            export_frame_step=1,
            export_optimize_animation_size=True,
            export_optimize_animation_keep_anim_armature=True,
            export_optimize_animation_keep_anim_object=False,
            export_anim_single_armature=True,
            export_bake_animation=False,
            export_current_frame=False,
            export_anim_slide_to_zero=False,
        )
    bpy.ops.export_scene.gltf(**kwargs)
    return path


def glb_json(path):
    if path.endswith(".gltf"):
        with open(path) as f:
            return json.load(f)
    with open(path, "rb") as f:
        data = f.read()
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        raise ValueError("%s is not a glb" % path)
    chunk_len, chunk_type = struct.unpack_from("<I4s", data, 12)
    return json.loads(data[20:20 + chunk_len])


def glb_accessor(path, js, index):
    """Read accessor `index` of a glb as a numpy array (no sparse support)."""
    with open(path, "rb") as f:
        data = f.read()
    chunk_len, _ = struct.unpack_from("<I4s", data, 12)
    bin_off = 20 + chunk_len + 8
    acc = js["accessors"][index]
    bv = js["bufferViews"][acc["bufferView"]]
    comp = {5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8, 5122: np.int16, 5120: np.int8}[acc["componentType"]]
    ncomp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[acc["type"]]
    start = bin_off + bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    count = acc["count"]
    stride = bv.get("byteStride", 0)
    itemsize = np.dtype(comp).itemsize * ncomp
    if stride and stride != itemsize:
        raw = np.frombuffer(data, np.uint8, count * stride, start).reshape(count, stride)[:, :itemsize]
        arr = np.frombuffer(raw.tobytes(), comp).reshape(count, ncomp)
    else:
        arr = np.frombuffer(data, comp, count * ncomp, start).reshape(count, ncomp)
    return arr


def smoothstep(e0, e1, x):
    t = np.clip((np.asarray(x, np.float32) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def sstep(e0, e1, x):
    """Scalar smoothstep."""
    if e1 == e0:
        return 1.0 if x >= e1 else 0.0
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def ensure_color(obj, rgba=(1.0, 1.0, 1.0, 1.0), name="Col"):
    """Point-domain float colour attribute (exported as COLOR_0)."""
    me = obj.data
    attr = me.color_attributes.get(name)
    if attr is None:
        attr = me.color_attributes.new(name, "FLOAT_COLOR", "POINT")
    n = len(me.vertices)
    arr = np.tile(np.asarray(rgba, np.float32), n)
    attr.data.foreach_set("color", arr)
    me.color_attributes.active_color = attr
    try:
        me.color_attributes.render_color_index = me.color_attributes.active_color_index
    except Exception:
        pass
    return attr


def ps(spec, crowd_factor=0.4):
    """Part budget scale: heroes scale with their triangle budget (25k = 0.9),
    crowds with theirs relative to 10k times the crowd factor."""
    if spec.hero:
        return spec.budget / 25000.0 * 0.9
    return crowd_factor * spec.budget / 10000.0
