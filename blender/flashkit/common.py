"""Shared helpers for the Flash! environment kit.

Conventions (the game depends on these):
  * 1 Blender unit = 1 m, Blender Z-up, exported with +Y up.
  * Every asset is built in local space with its origin at the ground-centre of
    its footprint (z = 0 is the ground).  +Y is the FRONT of the asset.
  * Materials are flat-colour Principled BSDFs named ``pal_<key>`` and shared
    between all assets so Godot can swap a palette entry in one place.
"""

import math
import os
import random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

# --------------------------------------------------------------------------- #
# Palette
# --------------------------------------------------------------------------- #

# Sunny, saturated, pastel-leaning; the listed keys match docs/art/ART_DIRECTION.md.
# Hex is sRGB; converted to linear for the shader (glTF baseColorFactor is linear).
PALETTE = {
    # street
    "asphalt":       "#6D6A66",   # warm mid grey, deliberately not black
    "asphalt_edge":  "#5C5955",   # gutter / lane-edge inset strip
    "sidewalk":      "#E9DFC8",   # cream paving
    "curb":          "#CFC8B8",   # warm tan curb stone
    "star_brass":    "#D9A441",
    "soil":          "#5E4530",
    # facades
    "coral":         "#FF7A6B",
    "mint":          "#7FD1B9",
    "mustard":       "#F2C14E",
    "sky":           "#7CC4F0",
    "lilac":         "#C3A6E8",
    "cream":         "#F6EFE0",
    # nature
    "palm_leaf":     "#4FAE5A",
    "palm_trunk":    "#A9825A",
    "bush":          "#63C25B",
    # materials
    "glass":         "#A7D8F0",
    "dark_metal":    "#3B3B42",
    "chrome":        "#D8DDE3",
    "white":         "#F8F6F1",
    "red":           "#DC4238",
    "wood":          "#B97C40",
    "billboard":     "#FFFFFF",   # dedicated so a texture can be dropped on later
}

# Non-default surface parameters per key (roughness, metallic).
SURFACE = {
    "glass":      (0.10, 0.0),
    "chrome":     (0.30, 0.8),
    "star_brass": (0.45, 0.0),
    "white":      (0.65, 0.0),
    "billboard":  (0.70, 0.0),
}
DEFAULT_ROUGHNESS = 0.7

# materials that must render double sided (leaf planes)
DOUBLE_SIDED = {"palm_leaf"}


def mat_name(key):
    return key if key.startswith("pal_") else "pal_" + key


def hex_to_linear(hexstr):
    h = hexstr.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]

    def to_lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return tuple(to_lin(c) for c in rgb) + (1.0,)


def get_material(key):
    """Return (creating on first use) the shared flat material for a palette key."""
    name = mat_name(key)
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    short = name[4:]
    if short not in PALETTE:
        raise KeyError(f"unknown palette key {key!r}")
    rough, metal = SURFACE.get(short, (DEFAULT_ROUGHNESS, 0.0))
    color = hex_to_linear(PALETTE[short])

    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (-300, 0)
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mat.diffuse_color = color
    mat.roughness = rough
    mat.metallic = metal
    mat.use_backface_culling = short not in DOUBLE_SIDED
    return mat


# --------------------------------------------------------------------------- #
# Deterministic randomness for organic bits
# --------------------------------------------------------------------------- #

def star_points(n, r_outer, r_inner, phase=math.pi / 2):
    """2D points of an n-pointed star, counter-clockwise, first tip at ``phase``."""
    pts = []
    for i in range(2 * n):
        r = r_outer if i % 2 == 0 else r_inner
        a = phase + math.pi * i / n
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def circle_points(n, r, phase=0.0):
    return [(r * math.cos(phase + 2 * math.pi * i / n), r * math.sin(phase + 2 * math.pi * i / n)) for i in range(n)]


def rng(seed):
    return random.Random(f"flashkit:{seed}")


# --------------------------------------------------------------------------- #
# Asset builder
# --------------------------------------------------------------------------- #

BEVEL_ANGLE = math.radians(40.0)   # edges sharper than this get a bevel
SHARP_ANGLE = math.radians(62.0)   # edges still sharper than this after bevel shade flat


class AssetBuilder:
    """Accumulates beveled parts into one mesh (plus optional child builders).

    All geometry goes into a single bmesh; parts are separate shells so each one
    can be beveled with its own width (bmesh's overlap clamp is per call).
    """

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.mats = []          # material keys in slot order
        self.children = []      # (AssetBuilder, Vector location)
        self.uv_layer = None

    # -- materials ---------------------------------------------------------- #
    def mat_index(self, key):
        key = mat_name(key)
        if key not in self.mats:
            self.mats.append(key)
        return self.mats.index(key)

    # -- children ----------------------------------------------------------- #
    def child(self, name, location):
        """Create a child builder whose origin is at ``location`` in parent space."""
        cb = AssetBuilder(name)
        self.children.append((cb, Vector(location)))
        return cb

    # -- part plumbing ------------------------------------------------------ #
    def _finish_part(self, verts, mat, bevel, segments, profile=0.55):
        """Assign material, bevel hard edges of a freshly created shell."""
        bm = self.bm
        vset = set(verts)
        faces = {f for v in verts for f in v.link_faces}
        edges = {e for v in verts for e in v.link_edges if e.other_vert(v) in vset}
        mi = self.mat_index(mat)
        for f in faces:
            f.material_index = mi
            f.smooth = True
        if bevel and bevel > 0 and segments > 0:
            hard = [e for e in edges
                    if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > BEVEL_ANGLE]
            if hard:
                res = bmesh.ops.bevel(
                    bm, geom=hard + list(vset), offset=bevel, offset_type="OFFSET",
                    profile_type="SUPERELLIPSE", segments=segments, profile=profile,
                    affect="EDGES", clamp_overlap=True, material=-1, loop_slide=True,
                    mark_seam=False, mark_sharp=False, harden_normals=False,
                )
                for f in res["faces"]:
                    f.material_index = mi
                    f.smooth = True
                faces |= set(res["faces"])
                faces = {f for f in faces if f.is_valid}
        return list(faces)

    def _part_from_mesh_ops(self, create, matrix, mat, bevel, segments, profile=0.55):
        res = create(self.bm)
        verts = res["verts"]
        bmesh.ops.transform(self.bm, matrix=matrix, verts=verts)
        return self._finish_part(verts, mat, bevel, segments, profile)

    # -- primitives --------------------------------------------------------- #
    def box(self, size, center, mat, bevel=0.04, segments=2, rot=None, profile=0.55):
        """Axis aligned box.  size=(sx,sy,sz), center=(x,y,z) of the box centre.
        ``rot`` is an optional Euler (radians) applied about the centre."""
        sx, sy, sz = size
        m = Matrix.Translation(Vector(center))
        if rot is not None:
            m = m @ Euler(rot, "XYZ").to_matrix().to_4x4()
        m = m @ Matrix.Diagonal((sx, sy, sz, 1.0))
        bevel = min(bevel, 0.45 * min(sx, sy, sz)) if bevel else 0
        return self._part_from_mesh_ops(
            lambda bm: bmesh.ops.create_cube(bm, size=1.0), m, mat, bevel, segments, profile)

    def box_bottom(self, size, base_center, mat, **kw):
        """Box positioned by the centre of its bottom face."""
        x, y, z = base_center
        return self.box(size, (x, y, z + size[2] / 2.0), mat, **kw)

    def cylinder(self, radius, depth, center, mat, segments=16, radius2=None,
                 bevel=0.03, bevel_segments=2, axis="Z", rot=None, cap=True):
        """Cylinder / cone along ``axis`` ('X','Y','Z'), centred at ``center``."""
        r1 = radius
        r2 = radius if radius2 is None else radius2
        m = Matrix.Translation(Vector(center))
        if rot is not None:
            m = m @ Euler(rot, "XYZ").to_matrix().to_4x4()
        if axis == "X":
            m = m @ Matrix.Rotation(math.radians(90), 4, "Y")
        elif axis == "Y":
            m = m @ Matrix.Rotation(math.radians(-90), 4, "X")
        bevel = min(bevel, 0.4 * min(depth, r1, r2 if r2 > 0 else r1)) if bevel else 0

        def create(bm):
            return bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=segments,
                                         radius1=r1, radius2=r2, depth=depth)
        return self._part_from_mesh_ops(create, m, mat, bevel, bevel_segments)

    def cylinder_bottom(self, radius, depth, base_center, mat, **kw):
        x, y, z = base_center
        return self.cylinder(radius, depth, (x, y, z + depth / 2.0), mat, **kw)

    def sphere(self, radius, center, mat, segments=12, rings=8, scale=(1, 1, 1)):
        m = Matrix.Translation(Vector(center)) @ Matrix.Diagonal(
            (radius * scale[0], radius * scale[1], radius * scale[2], 1.0))
        return self._part_from_mesh_ops(
            lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=1.0),
            m, mat, 0, 0)

    def prism(self, points_xy, z0, z1, mat, bevel=0.03, segments=2, offset=(0, 0, 0)):
        """Extrude a closed 2D polygon (XY, counter-clockwise) from z0 to z1."""
        bm = self.bm
        ox, oy, oz = offset
        bottom = [bm.verts.new((x + ox, y + oy, z0 + oz)) for x, y in points_xy]
        top = [bm.verts.new((x + ox, y + oy, z1 + oz)) for x, y in points_xy]
        n = len(points_xy)
        faces = [bm.faces.new(list(reversed(bottom))), bm.faces.new(top)]
        for i in range(n):
            j = (i + 1) % n
            faces.append(bm.faces.new((bottom[i], bottom[j], top[j], top[i])))
        if n > 4:
            bmesh.ops.triangulate(bm, faces=faces[:2], quad_method="BEAUTY", ngon_method="BEAUTY")
        bmesh.ops.recalc_face_normals(bm, faces=[f for f in faces if f.is_valid])
        verts = bottom + top
        bevel = min(bevel, 0.45 * abs(z1 - z0)) if bevel else 0
        return self._finish_part(verts, mat, bevel, segments)

    def profile_x(self, points_yz, x0, x1, mat, bevel=0.03, segments=2, profile=0.55, offset=(0, 0, 0)):
        """Extrude a closed polygon in the YZ plane (points (y,z), counter-clockwise
        when viewed from +X) along X from x0 to x1.  Great for car bodies."""
        bm = self.bm
        ox, oy, oz = offset
        a = [bm.verts.new((x0 + ox, y + oy, z + oz)) for y, z in points_yz]
        b = [bm.verts.new((x1 + ox, y + oy, z + oz)) for y, z in points_yz]
        n = len(points_yz)
        faces = [bm.faces.new(list(reversed(a))), bm.faces.new(b)]
        for i in range(n):
            j = (i + 1) % n
            faces.append(bm.faces.new((a[i], a[j], b[j], b[i])))
        if n > 4:
            bmesh.ops.triangulate(bm, faces=faces[:2], quad_method="BEAUTY", ngon_method="BEAUTY")
        bmesh.ops.recalc_face_normals(bm, faces=[f for f in faces if f.is_valid])
        bevel = min(bevel, 0.45 * abs(x1 - x0)) if bevel else 0
        return self._finish_part(a + b, mat, bevel, segments, profile)

    def profile_y(self, points_xz, y0, y1, mat, bevel=0.03, segments=2, profile=0.55, offset=(0, 0, 0)):
        """Extrude a closed polygon in the XZ plane (points (x,z)) along Y from y0 to y1."""
        bm = self.bm
        ox, oy, oz = offset
        a = [bm.verts.new((x + ox, y0 + oy, z + oz)) for x, z in points_xz]
        b = [bm.verts.new((x + ox, y1 + oy, z + oz)) for x, z in points_xz]
        n = len(points_xz)
        faces = [bm.faces.new(list(reversed(a))), bm.faces.new(b)]
        for i in range(n):
            j = (i + 1) % n
            faces.append(bm.faces.new((a[i], a[j], b[j], b[i])))
        if n > 4:
            bmesh.ops.triangulate(bm, faces=faces[:2], quad_method="BEAUTY", ngon_method="BEAUTY")
        bmesh.ops.recalc_face_normals(bm, faces=[f for f in faces if f.is_valid])
        bevel = min(bevel, 0.45 * abs(y1 - y0)) if bevel else 0
        return self._finish_part(a + b, mat, bevel, segments, profile)

    def tube(self, points, radius, mat, sides=8, cap=True, taper=None):
        """Swept tube along a polyline of Vector points (used for ropes, trunks, arms).
        ``taper(t)`` optionally scales the radius along 0..1."""
        bm = self.bm
        pts = [Vector(p) for p in points]
        rings = []
        u = None
        for i, p in enumerate(pts):
            if i == 0:
                t = (pts[1] - pts[0]).normalized()
            elif i == len(pts) - 1:
                t = (pts[-1] - pts[-2]).normalized()
            else:
                t = ((pts[i + 1] - pts[i]).normalized() + (pts[i] - pts[i - 1]).normalized()).normalized()
            if u is None:
                up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
                u = t.cross(up).normalized()
            else:
                # parallel transport: keep u perpendicular to t without twisting
                u = (u - t * u.dot(t)).normalized()
            v = t.cross(u).normalized()
            r = radius * (taper(i / (len(pts) - 1)) if taper else 1.0)
            ring = []
            for k in range(sides):
                ang = 2 * math.pi * k / sides
                ring.append(bm.verts.new(p + u * (math.cos(ang) * r) + v * (math.sin(ang) * r)))
            rings.append(ring)
        faces = []
        for i in range(len(rings) - 1):
            for k in range(sides):
                k2 = (k + 1) % sides
                faces.append(bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k])))
        if cap:
            faces.append(bm.faces.new(list(reversed(rings[0]))))
            faces.append(bm.faces.new(rings[-1]))
        bmesh.ops.recalc_face_normals(bm, faces=faces)
        verts = [v for ring in rings for v in ring]
        return self._finish_part(verts, mat, 0, 0)

    def mesh_from_grid(self, grid, mat, double=False):
        """Create faces from a 2D grid of points (list of rows of Vector).  Used
        for leaf fronds.  Returns the faces created."""
        bm = self.bm
        vgrid = [[bm.verts.new(p) for p in row] for row in grid]
        faces = []
        for i in range(len(vgrid) - 1):
            for j in range(len(vgrid[i]) - 1):
                quad = (vgrid[i][j], vgrid[i][j + 1], vgrid[i + 1][j + 1], vgrid[i + 1][j])
                if len({v.co.to_tuple(5) for v in quad}) < 3:
                    continue
                try:
                    faces.append(bm.faces.new(quad))
                except ValueError:
                    pass
        bmesh.ops.recalc_face_normals(bm, faces=faces)
        verts = [v for row in vgrid for v in row]
        return self._finish_part(verts, mat, 0, 0)

    def set_face_uvs(self, faces, uvs_by_corner):
        """Give ``faces`` a planar UV; uvs_by_corner(co) -> (u,v)."""
        if self.uv_layer is None:
            self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        for f in faces:
            for loop in f.loops:
                loop[self.uv_layer].uv = uvs_by_corner(loop.vert.co)

    # -- realise ------------------------------------------------------------ #
    def build(self, collection, location=(0, 0, 0)):
        """Create the Blender object (and children) in ``collection``; returns root."""
        bm = self.bm
        if self.uv_layer is None:
            # give every mesh a UV layer so Godot importers never complain
            self.uv_layer = bm.loops.layers.uv.new("UVMap")
            for f in bm.faces:
                n = f.normal
                for loop in f.loops:
                    co = loop.vert.co
                    if abs(n.z) >= abs(n.x) and abs(n.z) >= abs(n.y):
                        uv = (co.x, co.y)
                    elif abs(n.x) >= abs(n.y):
                        uv = (co.y, co.z)
                    else:
                        uv = (co.x, co.z)
                    loop[self.uv_layer].uv = uv
        # smooth shading with sharp edges where the geometry is still hard
        for e in bm.edges:
            if len(e.link_faces) == 2:
                e.smooth = e.calc_face_angle(0.0) <= SHARP_ANGLE
            else:
                e.smooth = True
        mesh = bpy.data.meshes.new(self.name)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        for key in self.mats:
            mesh.materials.append(get_material(key))
        obj = bpy.data.objects.new(self.name, mesh)
        obj.location = Vector(location)
        collection.objects.link(obj)
        if len(mesh.polygons):
            wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
            wn.keep_sharp = True
            wn.weight = 50
            wn.mode = "FACE_AREA"
        for cb, loc in self.children:
            c = cb.build(collection, location=loc)
            c.parent = obj
        return obj


# --------------------------------------------------------------------------- #
# Scene / collection management
# --------------------------------------------------------------------------- #

def reset_scene():
    """Wipe everything except materials (shared across assets)."""
    bpy.ops.wm.read_homefile(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    return scene


def new_collection(name):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def remove_collection(col):
    for obj in list(col.objects):
        mesh = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if mesh is not None and mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    bpy.data.collections.remove(col)


def hierarchy(root):
    out = [root]
    for c in root.children:
        out.extend(hierarchy(c))
    return out


def copy_hierarchy(root, collection, location, rot_z=0.0):
    """Linked-data copy of an asset hierarchy for the kit preview."""
    mapping = {}
    for src in hierarchy(root):
        dup = src.copy()  # shares mesh data
        collection.objects.link(dup)
        mapping[src] = dup
    for src, dup in mapping.items():
        if src.parent in mapping:
            dup.parent = mapping[src.parent]
            dup.matrix_parent_inverse = src.matrix_parent_inverse.copy()
    new_root = mapping[root]
    new_root.location = Vector(location)
    new_root.rotation_euler = (0, 0, rot_z)
    return new_root


# --------------------------------------------------------------------------- #
# Stats
# --------------------------------------------------------------------------- #

def mesh_stats(root):
    """(verts, tris, (min, max)) for the evaluated hierarchy in world space."""
    deps = bpy.context.evaluated_depsgraph_get()
    verts = tris = 0
    lo = Vector((math.inf,) * 3)
    hi = Vector((-math.inf,) * 3)
    for obj in hierarchy(root):
        if obj.type != "MESH":
            continue
        ev = obj.evaluated_get(deps)
        me = ev.to_mesh()
        verts += len(me.vertices)
        tris += sum(len(p.vertices) - 2 for p in me.polygons)
        mw = ev.matrix_world
        for v in me.vertices:
            w = mw @ v.co
            lo = Vector((min(lo.x, w.x), min(lo.y, w.y), min(lo.z, w.z)))
            hi = Vector((max(hi.x, w.x), max(hi.y, w.y), max(hi.z, w.z)))
        ev.to_mesh_clear()
    return verts, tris, (lo, hi)


# --------------------------------------------------------------------------- #
# Export
# --------------------------------------------------------------------------- #

def export_glb(root, out_dir):
    """Export ``root`` (+children) as <out_dir>/<root.name>.glb, +Y up, one asset per file."""
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, root.name + ".glb")
    bpy.ops.object.select_all(action="DESELECT")
    objs = hierarchy(root)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_cameras=False,
        export_lights=False,
        export_animations=False,
        export_skins=False,
        export_morph=False,
        export_materials="EXPORT",
        export_image_format="NONE",
        export_texcoords=True,
        export_normals=True,
        export_extras=False,
        export_attributes=False,
        export_import_convert_lighting_mode="SPEC",
    )
    return path


# --------------------------------------------------------------------------- #
# Preview rendering (Cycles CPU, low samples)
# --------------------------------------------------------------------------- #

def _ensure_render_settings(scene, samples, size):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_use_gpu = False
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transparent_max_bounces = 2
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.render.threads_mode = "AUTO"


def setup_preview_lighting(scene, ground=True, ground_size=200.0):
    """Sunny sky world + warm sun + neutral ground plane (not exported)."""
    col = new_collection("_preview_rig")
    # world
    world = bpy.data.worlds.get("PreviewWorld") or bpy.data.worlds.new("PreviewWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.42, 0.62, 0.95, 1.0)
    bg.inputs["Strength"].default_value = 0.7
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    # sun from the front-left, high in the sky
    sun_data = bpy.data.lights.new("PreviewSun", "SUN")
    sun_data.energy = 3.2
    sun_data.color = (1.0, 0.95, 0.86)
    sun_data.angle = math.radians(3.0)
    sun = bpy.data.objects.new("PreviewSun", sun_data)
    col.objects.link(sun)
    sun.rotation_euler = (math.radians(42), math.radians(-18), math.radians(28))
    if ground:
        gmat = bpy.data.materials.get("_preview_ground")
        if gmat is None:
            gmat = bpy.data.materials.new("_preview_ground")
            gmat.use_nodes = True
            bsdf = gmat.node_tree.nodes.get("Principled BSDF")
            bsdf.inputs["Base Color"].default_value = (0.36, 0.34, 0.31, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.9
        gmesh = bpy.data.meshes.new("_preview_ground")
        bm = bmesh.new()
        s = ground_size / 2
        vs = [bm.verts.new(p) for p in ((-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0))]
        bm.faces.new(vs)
        bm.to_mesh(gmesh)
        bm.free()
        gmesh.materials.append(gmat)
        g = bpy.data.objects.new("_preview_ground", gmesh)
        g.location.z = -0.002
        col.objects.link(g)
    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = 40
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    col.objects.link(cam)
    scene.camera = cam
    return col, cam


def frame_camera(cam, lo, hi, pitch_deg=55.0, yaw_deg=32.0, fill=0.92, min_dist=2.0):
    """Place the camera on a tilted top-down ray so the bounding box fills the frame."""
    scene = bpy.context.scene
    centre = (lo + hi) / 2
    pitch = math.radians(pitch_deg)
    yaw = math.radians(yaw_deg)
    # direction from target to camera; camera sits on the +Y (front) side
    d = Vector((math.sin(yaw) * math.cos(pitch), math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    right = d.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(d).normalized()
    aspect = scene.render.resolution_x / scene.render.resolution_y
    fov_h = 2 * math.atan(cam.data.sensor_width / (2 * cam.data.lens))
    fov_v = 2 * math.atan(math.tan(fov_h / 2) / aspect)
    th, tv = math.tan(fov_h / 2) * fill, math.tan(fov_v / 2) * fill
    dist = min_dist
    for cx in (lo.x, hi.x):
        for cy in (lo.y, hi.y):
            for cz in (lo.z, hi.z):
                rel = Vector((cx, cy, cz)) - centre
                depth = rel.dot(d)
                dist = max(dist, depth + abs(rel.dot(right)) / th, depth + abs(rel.dot(up)) / tv)
    cam.location = centre + d * dist
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_end = max(1000.0, dist * 4)
    return dist


def image_mean(path):
    """Mean brightness (0..1) of a rendered PNG, used to catch black renders."""
    import numpy as np
    img = bpy.data.images.load(path)
    try:
        buf = np.empty(len(img.pixels), dtype=np.float32)
        img.pixels.foreach_get(buf)
        rgb = buf.reshape(-1, img.channels)[:, :3]
        return float(rgb.mean()), float(rgb.std())
    finally:
        bpy.data.images.remove(img)


def render_to(path, samples=32, size=(1024, 768)):
    scene = bpy.context.scene
    _ensure_render_settings(scene, samples, size)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return image_mean(path)
