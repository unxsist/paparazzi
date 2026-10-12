"""Shared helpers for the Flash! character pipeline.

Palette, flat PBR materials, primitive builders (spheres, capsules,
rounded boxes, prisms) with bevel/solidify modifiers applied in place,
mesh joining, statistics and glTF export.

Conventions (see build_characters.py): metres, Z up, character front = +Y.
"""
import math
import os

import bpy
import bmesh
from mathutils import Matrix, Quaternion, Vector

FPS = 30

# --------------------------------------------------------------------------
# Palette (sRGB hex).  Material names are "pal_" + key.
# --------------------------------------------------------------------------
PALETTE = {
    "skin_light": "F5C9A8",
    "skin_tan": "D8975F",
    "skin_dark": "7A4A2E",
    "hair_black": "1E1B22",
    "hair_blonde": "F3D269",
    "hair_pink": "FF5FB8",
    "hair_grey": "B9B9BF",
    "shirt_red": "E23D3D",
    "shirt_white": "F6F4EE",
    "denim": "3658A8",
    "suit_black": "22222B",
    "leather": "4E3024",
    "gold": "F2B840",
    "eye_dark": "141217",
    "cap_blue": "2E6CD8",
    "vest_khaki": "BBA272",
    "dress_pink": "FF7BC4",
    "chrome": "D8DDE3",
    "dark_metal": "3A3E45",
    "rubber": "262628",
    # extra keys used by props
    "teal": "1FB3A6",
}


def srgb_to_linear(c):
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def hex_to_rgba(h):
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), 1.0)


def get_material(key):
    """Return (creating if needed) the flat Principled material pal_<key>."""
    if key.startswith("pal_"):
        key = key[4:]
    name = "pal_" + key
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    if key not in PALETTE:
        raise KeyError("unknown palette key %r" % key)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = hex_to_rgba(PALETTE[key])
    bsdf.inputs["Roughness"].default_value = 0.7
    bsdf.inputs["Metallic"].default_value = 0.0
    if key in ("chrome", "gold"):
        bsdf.inputs["Roughness"].default_value = 0.45
        bsdf.inputs["Metallic"].default_value = 0.6
    mat.diffuse_color = hex_to_rgba(PALETTE[key])
    mat.roughness = 0.7
    return mat


# --------------------------------------------------------------------------
# Scene helpers
# --------------------------------------------------------------------------
def reset_scene(fps=FPS):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.render.fps_base = 1.0
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.frame_start = 0
    return scene


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def select_only(objs, active=None):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or (objs[0] if objs else None)


def new_empty(name, location=(0, 0, 0), parent=None, size=0.1):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "PLAIN_AXES"
    e.empty_display_size = size
    e.location = Vector(location)
    link(e)
    if parent is not None:
        e.parent = parent
    return e


# --------------------------------------------------------------------------
# Mesh primitive builders.  All return a linked mesh object with smooth
# shading, modifiers already applied, and (optionally) the whole object
# assigned to one vertex group (= bone) with weight 1.0.
# --------------------------------------------------------------------------
def _finish(name, bm, material=None, bone=None, bevel=0.0, bevel_segments=3,
            solidify=0.0, smooth=True, sharp_angle=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    link(obj)
    if material is not None:
        me.materials.append(get_material(material))
    if solidify:
        m = obj.modifiers.new("solid", "SOLIDIFY")
        m.thickness = solidify
        m.offset = 1.0
        m.use_rim = True
    if bevel > 0:
        m = obj.modifiers.new("bevel", "BEVEL")
        m.width = bevel
        m.segments = bevel_segments
        m.limit_method = "ANGLE"
        m.angle_limit = math.radians(30)
        m.miter_outer = "MITER_ARC"
        m.use_clamp_overlap = True
        m.harden_normals = True   # flat faces keep flat normals (custom split normals)
    if obj.modifiers:
        apply_modifiers(obj)
    if smooth:
        shade_smooth(obj, sharp_angle)
    if bone is not None:
        assign_bone(obj, bone)
    return obj


def apply_modifiers(obj):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    new_me = bpy.data.meshes.new_from_object(eval_obj, preserve_all_data_layers=True,
                                             depsgraph=depsgraph)
    old = obj.data
    obj.modifiers.clear()
    obj.data = new_me
    new_me.name = old.name
    bpy.data.meshes.remove(old)
    return obj


def shade_smooth(obj, sharp_angle=None):
    me = obj.data
    me.shade_smooth()
    if sharp_angle is not None:
        bm = bmesh.new()
        bm.from_mesh(me)
        for e in bm.edges:
            if len(e.link_faces) == 2:
                if e.calc_face_angle(0.0) > sharp_angle:
                    e.smooth = False
        bm.to_mesh(me)
        bm.free()


def assign_bone(obj, bone, weight=1.0):
    vg = obj.vertex_groups.get(bone) or obj.vertex_groups.new(name=bone)
    vg.add(list(range(len(obj.data.vertices))), weight, "REPLACE")
    return vg


def _xform(bm, matrix):
    bmesh.ops.transform(bm, matrix=matrix, verts=bm.verts)


def aim_matrix(direction, up_hint=Vector((0, -1, 0))):
    """Rotation matrix whose local Z axis points along `direction`."""
    z = Vector(direction).normalized()
    hint = Vector(up_hint)
    if abs(z.dot(hint.normalized())) > 0.98:
        hint = Vector((1, 0, 0)) if abs(z.x) < 0.9 else Vector((0, 0, 1))
    x = hint.cross(z).normalized()
    y = z.cross(x).normalized()
    m = Matrix((x, y, z)).transposed()
    return m.to_4x4()


def sphere(name, radius, location, scale=(1, 1, 1), segments=16, rings=10,
           material=None, bone=None, rotation=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=radius)
    m = Matrix.Translation(Vector(location))
    if rotation is not None:
        m = m @ rotation.to_4x4()
    m = m @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
    _xform(bm, m)
    return _finish(name, bm, material, bone)


def clipped_sphere(name, radius, location, keep, scale=(1, 1, 1), segments=16,
                   rings=10, material=None, bone=None, solidify=0.0):
    """UV sphere with vertices removed where keep(local_vector) is False.
    Used for hair shells and caps.  `keep` receives the unscaled local
    position relative to the sphere centre, in units of radius."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=radius)
    doomed = [v for v in bm.verts if not keep(v.co / radius)]
    bmesh.ops.delete(bm, geom=doomed, context="VERTS")
    m = Matrix.Translation(Vector(location)) @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
    _xform(bm, m)
    return _finish(name, bm, material, bone, solidify=solidify)


def capsule(name, p0, p1, r0, r1=None, segments=12, material=None, bone=None,
            round_frac=0.6, bevel_segments=3):
    """Tapered cylinder from p0 to p1 with rounded (beveled) caps."""
    p0 = Vector(p0)
    p1 = Vector(p1)
    if r1 is None:
        r1 = r0
    d = p1 - p0
    length = d.length
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments,
                          radius1=r0, radius2=r1, depth=length)
    m = Matrix.Translation((p0 + p1) * 0.5) @ aim_matrix(d)
    _xform(bm, m)
    bev = min(r0, r1) * round_frac
    bev = min(bev, length * 0.45)
    return _finish(name, bm, material, bone, bevel=bev, bevel_segments=bevel_segments)


def cylinder(name, p0, p1, r0, r1=None, segments=12, material=None, bone=None,
             bevel=0.0):
    p0 = Vector(p0)
    p1 = Vector(p1)
    if r1 is None:
        r1 = r0
    d = p1 - p0
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments,
                          radius1=r0, radius2=r1, depth=d.length)
    m = Matrix.Translation((p0 + p1) * 0.5) @ aim_matrix(d)
    _xform(bm, m)
    return _finish(name, bm, material, bone, bevel=bevel, bevel_segments=2,
                   sharp_angle=math.radians(50) if bevel == 0 else None)


def rounded_box(name, size, location, bevel=None, rotation=None, material=None,
                bone=None, taper_top=(1.0, 1.0), taper_front=None, segments=3,
                shift_top=(0.0, 0.0)):
    """Beveled cube.  size=(x,y,z) full extents, location = centre.
    taper_top scales the top face (x, y); shift_top moves the top face in x,y.
    taper_front scales the front (+Y) face (x, z)."""
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        if v.co.z > 0:
            v.co.x *= taper_top[0]
            v.co.y *= taper_top[1]
            v.co.x += shift_top[0]
            v.co.y += shift_top[1]
    if taper_front is not None:
        for v in bm.verts:
            if v.co.y > 0:
                v.co.x *= taper_front[0]
                v.co.z *= taper_front[1]
    m = Matrix.Translation(Vector(location))
    if rotation is not None:
        m = m @ rotation.to_4x4()
    m = m @ Matrix.Diagonal((sx, sy, sz, 1.0))
    _xform(bm, m)
    if bevel is None:
        bevel = min(sx, sy, sz) * 0.35
    bevel = min(bevel, min(sx, sy, sz) * 0.49)
    return _finish(name, bm, material, bone, bevel=bevel, bevel_segments=segments)


def prism(name, points2d, thickness, matrix, material=None, bone=None, bevel=0.0,
          segments=2):
    """Extrude a planar polygon (list of (x,y)) along +Z by `thickness`,
    then transform by `matrix`.  The polygon is centred on z=0."""
    bm = bmesh.new()
    verts = [bm.verts.new((x, y, -thickness * 0.5)) for (x, y) in points2d]
    face = bm.faces.new(verts)
    res = bmesh.ops.extrude_face_region(bm, geom=[face])
    new_verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=new_verts, vec=(0, 0, thickness))
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _xform(bm, matrix)
    return _finish(name, bm, material, bone, bevel=bevel, bevel_segments=segments,
                   sharp_angle=math.radians(50) if bevel == 0 else None)


def torus(name, major, minor, location, rotation=None, segments=24, rings=10,
          material=None, bone=None):
    bm = bmesh.new()
    # build torus manually (bmesh has no torus op)
    rows = []
    for i in range(segments):
        a = 2 * math.pi * i / segments
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for j in range(rings):
            b = 2 * math.pi * j / rings
            r = major + minor * math.cos(b)
            ring.append(bm.verts.new((r * ca, r * sa, minor * math.sin(b))))
        rows.append(ring)
    for i in range(segments):
        for j in range(rings):
            a = rows[i][j]
            b = rows[(i + 1) % segments][j]
            c = rows[(i + 1) % segments][(j + 1) % rings]
            d = rows[i][(j + 1) % rings]
            bm.faces.new((a, b, c, d))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m = Matrix.Translation(Vector(location))
    if rotation is not None:
        m = m @ rotation.to_4x4()
    _xform(bm, m)
    return _finish(name, bm, material, bone)


def arc_points(radius, a0, a1, n, cx=0.0, cy=0.0):
    pts = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        pts.append((cx + radius * math.cos(a), cy + radius * math.sin(a)))
    return pts


# --------------------------------------------------------------------------
# Joining, stats, export
# --------------------------------------------------------------------------
def join_objects(objs, name):
    """Join objects into one mesh object called `name` (vertex groups and
    materials are merged by name)."""
    objs = [o for o in objs if o is not None]
    base = objs[0]
    select_only(objs, active=base)
    with bpy.context.temp_override(active_object=base, selected_editable_objects=objs,
                                   selected_objects=objs, object=base):
        bpy.ops.object.join()
    base.name = name
    base.data.name = name
    return base


def mesh_stats(obj):
    me = obj.data
    tris = sum(max(0, len(p.vertices) - 2) for p in me.polygons)
    return len(me.vertices), tris


def recalc_normals(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()


def hierarchy(root):
    out = [root]
    for c in root.children:
        out.extend(hierarchy(c))
    return out


def export_glb(root, path, animations=True):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    objs = hierarchy(root)
    select_only(objs, active=root)
    kwargs = dict(
        filepath=path,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
        export_skins=True,
        export_def_bones=False,
        export_animations=animations,
        export_extras=False,
        export_texcoords=True,
        export_normals=True,
        export_morph=False,
        export_rest_position_armature=True,
        export_hierarchy_full_collections=False,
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
        )
    bpy.ops.export_scene.gltf(**kwargs)
    return path
