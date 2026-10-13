"""flashkit2 core: materials, the part builder, scene and export helpers.

Conventions (docs/art/ASSET_SPEC.md): metres, Blender Z-up, +Y is the front, origin at the ground
centre of the footprint, one .glb per asset, the root named like the file. Materials are named
``<surface>_<colour>``; Godot swaps them for its surface shader by name and keeps base colour,
roughness and metallic. Vertex colours (COLOR_0) are baked by vcol.py.

The builder accumulates many small parts into one bmesh. Each part is created in its own local
frame at its final size, optionally subdivided (so AO and grime gradients have vertices to live on),
softly bevelled, and then moved into place through a transform stack (``with b.at(...)``).
"""

import math
import random
from contextlib import contextmanager

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector, noise

# --------------------------------------------------------------------------- #
# Materials
# --------------------------------------------------------------------------- #

MATS = {}


def _m(name, hexc, rough=0.8, metal=0.0, double=False, alpha=None):
    MATS[name] = dict(color=hexc, rough=rough, metal=metal, double=double, alpha=alpha)


# street
_m("asphalt_road", "#908880", 0.9)
_m("asphalt_patch", "#6e6660", 0.88)
_m("asphalt_patchold", "#928a82", 0.92)
_m("asphalt_seal", "#353130", 0.45)
_m("asphalt_oil", "#4d4846", 0.4)
_m("asphalt_fresh", "#4f4a47", 0.85)
_m("concrete_sidewalk", "#d3c7b3", 0.82)
_m("concrete_kerb", "#cdc3b1", 0.8)
_m("concrete_gutter", "#b3a998", 0.86)
_m("concrete_granite", "#a69d92", 0.6)
_m("concrete_light", "#e2d8c7", 0.8)
_m("concrete_coping", "#ddd3c2", 0.78)
_m("concrete_step", "#cfc4b2", 0.8)
_m("concrete_planter", "#d9cdb8", 0.8)
_m("concrete_grey", "#a7a29b", 0.85)
_m("concrete_stain", "#c2b6a3", 0.85)
_m("paint_kerbred", "#a3332f", 0.7)
_m("paint_kerbredworn", "#9a4a43", 0.8)
_m("paint_white", "#ece8dc", 0.62)
_m("paint_whiteworn", "#c9c4b7", 0.75)
_m("paint_yellow", "#eab43a", 0.62)
_m("paint_yellowworn", "#c9a659", 0.75)
_m("paint_blue", "#3f78c0", 0.6)
_m("paint_red", "#c23a33", 0.6)
_m("paint_green", "#3f8f5a", 0.6)
_m("metal_iron", "#433f3b", 0.62, 0.6)
_m("metal_ironrust", "#6a4a36", 0.8, 0.3)
_m("soil_median", "#6c513d", 0.96)
_m("soil_mulch", "#463a31", 0.95)
_m("soil_pot", "#5a4231", 0.95)
_m("terrazzo_star", "#f09aac", 0.22)
_m("terrazzo_charcoal", "#3f3b3b", 0.45)
_m("terrazzo_poolblue", "#7cc9d4", 0.3)
_m("terrazzo_cream", "#e9dfcc", 0.35)
_m("gold_door", "#d9aa45", 0.24, 1.0)
_m("gold_trim", "#cf9f3e", 0.3, 1.0)
_m("plastic_dish", "#e9e6df", 0.45, double=True)

# facades
for key, hexc in {
    "cream": "#efe2c9", "coral": "#ea8a76", "mint": "#8fd2bb", "mustard": "#e7b54b", "lilac": "#b8a0d8",
    "sky": "#8cc7e3", "white": "#f3ede2", "pink": "#eeaab3", "peach": "#f2bf98", "terracotta": "#c8714f",
    "trimcream": "#f5ebd7", "trimwhite": "#f7f2e9", "trimmint": "#d8efe4", "trimlilac": "#e6dcf0",
    "trimcoral": "#f6d8c9", "trimsky": "#e2f0f6", "trimmustard": "#f6e2b3", "deepmint": "#5fb39b",
    "deepcoral": "#d46a58", "deeplilac": "#9278b8", "deepsky": "#5fa4c8", "deepmustard": "#c9952f",
    "back": "#d9cdb9", "backwarm": "#d8c0a6",
}.items():
    _m("stucco_" + key, hexc, 0.88)
_m("brick_terracotta", "#c46a47", 0.8)
_m("brick_red", "#a8503d", 0.85)
_m("brick_old", "#a9735c", 0.9)
_m("roof_light", "#b9b2a8", 0.9)
_m("roof_warm", "#ab9f90", 0.9)
_m("roof_grey", "#9b968f", 0.9)
_m("roof_dark", "#6f6862", 0.88)
_m("roof_patch", "#7f776f", 0.9)
_m("roof_white", "#d6d1c8", 0.85)
_m("gravel_light", "#bfb5a6", 0.95)
_m("gravel_warm", "#b0a08a", 0.95)
_m("glass_water", "#3fb8c8", 0.03)
_m("glass_skylight", "#7f9fa8", 0.08)
_m("window_warm", "#6a4f3c", 0.2)
_m("window_amber", "#715234", 0.2)
_m("window_cool", "#55697a", 0.25)
_m("window_dim", "#463a33", 0.25)
_m("window_shop", "#d6a26c", 0.35)
_m("window_shopgold", "#e2b066", 0.3)
_m("metal_dark", "#323438", 0.5, 0.5)
_m("metal_black", "#1f2023", 0.45, 0.5)
_m("metal_green", "#2c4a3b", 0.45, 0.6)
_m("metal_white", "#e6e3dc", 0.5, 0.2)
_m("metal_beige", "#d8cdb6", 0.55, 0.2)
_m("metal_galv", "#a3a8aa", 0.42, 0.85)
_m("metal_galvdark", "#7c8285", 0.5, 0.8)
_m("metal_red", "#b8342e", 0.45, 0.4)
_m("metal_blue", "#2f5f9a", 0.45, 0.4)
_m("metal_yellow", "#e2b13a", 0.45, 0.3)
_m("metal_teal", "#2f8c86", 0.4, 0.4)
_m("metal_rust", "#7a4b33", 0.85, 0.3)
_m("wood_door", "#7b4a2b", 0.6)
_m("wood_deck", "#a7764b", 0.8)
_m("wood_planter", "#8b5b39", 0.8)
_m("wood_bench", "#b27a46", 0.7)
_m("wood_dark", "#5a3a26", 0.7)
_m("wood_light", "#d0a676", 0.7)
_m("wood_white", "#efe9dd", 0.65)
_m("wood_green", "#3f7a5c", 0.65)
_m("wood_teal", "#3e8f8a", 0.65)
_m("wood_black", "#26262a", 0.6)
for key, hexc in {
    "black": "#1f1f24", "white": "#f2ede3", "red": "#c43a3a", "cream": "#f0e2c4", "mint": "#6cc4ab",
    "coral": "#e9705e", "mustard": "#e5aa35", "teal": "#2f9c98", "pink": "#ee7fae", "navy": "#2d3a5e",
    "yellow": "#f2c94a", "green": "#3f8a52", "burgundy": "#8a2a3a", "lilac": "#a78bd0", "curtain": "#e8d6b8",
    "curtainred": "#b8483e", "curtainblue": "#6d8fb0", "blind": "#e9e2d2", "sky": "#7cbfe0",
}.items():
    _m("fabric_" + key, hexc, 0.9, double=True)
for key, hexc in {
    "pink": "#ff4fa6", "teal": "#36f0dc", "gold": "#ffc451", "red": "#ff3c3c", "white": "#fff3d9",
    "blue": "#4f8dff", "bulb": "#ffe1a0", "green": "#5cff7a", "orange": "#ff8a3a", "purple": "#b05cff",
}.items():
    _m("neon_" + key, hexc, 0.3)
for key, hexc in {
    "cream": "#f3e8d2", "red": "#c8352f", "black": "#222226", "white": "#f4f1ea", "teal": "#2a9d95",
    "mustard": "#e3a933", "pink": "#ee86b0", "navy": "#26345a", "green": "#2f7a4a", "grey": "#8e8e8e",
    "orange": "#ef7d32", "blue": "#3a6fc4", "lightgrey": "#c9c7c2", "brown": "#7a5236", "yellow": "#f2cc3b",
}.items():
    _m("plastic_" + key, hexc, 0.5)
_m("rubber_black", "#232325", 0.88)
_m("rubber_dark", "#2e2e30", 0.8)
_m("leather_tan", "#c8a27a", 0.55)
_m("leather_cream", "#e8d6b6", 0.55)
_m("leather_red", "#9a2f2f", 0.5)
_m("leather_black", "#262326", 0.5)
for key, hexc in {
    "palm": "#5e9a3c", "palmdark": "#3f7531", "palmdry": "#b0954f", "shrub": "#4f8a3b", "shrubdark": "#3c6f31",
    "agave": "#7ea98f", "grass": "#76a046", "topiary": "#3f7c34", "boxwood": "#4b8a3a", "ivy": "#3f7f3a",
    "bougleaf": "#2f6e2f", "bougainvillea": "#9c0e82", "bougpink": "#cc2fa4", "flowerred": "#d8433b",
    "flowerorange": "#ff8f2e", "floweryellow": "#f2cf3f", "flowerwhite": "#f4efe6", "flowerpurple": "#8f5ad0",
    "fern": "#5f9a40", "succulent": "#8bb087",
}.items():
    _m("foliage_" + key, hexc, 0.6, double=True)
_m("bark_palm", "#8d7861", 0.88)
_m("bark_palmdark", "#6e563f", 0.9)
_m("bark_brown", "#6b4d36", 0.9)
for key, hexc in {
    "teal": "#2d8f8a", "yellow": "#f2c230", "white": "#eeeeea", "red": "#c8302f", "black": "#1b1c20",
    "cream": "#efe2c2", "silver": "#b9bec2", "navy": "#24365e", "coral": "#e66f5c", "pink": "#ee8fb5",
    "mint": "#93d3bd", "sky": "#7fbfe2", "burgundy": "#7d2236", "orange": "#ec7a2e",
}.items():
    _m("carpaint_" + key, hexc, 0.3, 0.0)


# ---- v3 reflective set (Godot gives these SSR + probe reflections) ----
_m("chrome_bright", "#eef1f3", 0.04, 1.0)
_m("chrome_smoked", "#9ea5aa", 0.08, 1.0)
_m("gold_bright", "#ecc15a", 0.1, 1.0)
_m("brass_polished", "#d6a74c", 0.15, 1.0)
_m("brass_aged", "#a9813d", 0.3, 1.0)
_m("mirror", "#eef0f2", 0.02, 1.0)
for key, hexc in {"white": "#efebe4", "black": "#232327", "cream": "#e9ddc6", "green": "#2c5c4b", "pink": "#ecc8c0",
                  "grey": "#bcb8b1", "red": "#8f2f33", "gold": "#d9c08a"}.items():
    _m("marble_" + key, hexc, 0.08)
for key, hexc in {"teal": "#2b8d8a", "white": "#f3f1ea", "black": "#1e2125", "cream": "#f0e3c4", "pink": "#ea9db2",
                  "mint": "#92d5bf", "navy": "#2a3c6b", "yellow": "#f1c541", "red": "#b9332f", "green": "#2f7a52",
                  "sky": "#78bde0", "coral": "#ec7f6b"}.items():
    _m("glaze_" + key, hexc, 0.06)
for key, hexc in {"black": "#1c1c21", "red": "#a52b2b", "green": "#2d5f46", "teal": "#2b807c", "white": "#f3f0e9",
                  "navy": "#26365a", "cream": "#f0e4c7", "mint": "#6dc0a7", "pink": "#e58aa9", "mustard": "#daa33b",
                  "coral": "#e17b65", "sky": "#6fb1d7", "burgundy": "#6e1f2e", "yellow": "#f0c43c"}.items():
    _m("lacquer_" + key, hexc, 0.1)
# glass: the albedo is the tint (Godot shades glass_* panes with its fresnel glass shader)
_m("glass_shop", "#d2e3e6", 0.02)
_m("glass_window", "#b9ccd3", 0.03)
_m("glass_car", "#6a8691", 0.03)
# interiors that glow at night (window_* is emissive in Godot by the time of day)
_m("window_shopwall", "#ecd6b4", 0.6)
_m("window_room", "#a3876a", 0.6)
_m("window_roomcool", "#87949c", 0.6)
_m("window_ceiling", "#f2e6cf", 0.7)
_m("stucco_interior", "#e7dcc9", 0.85)
_m("stucco_interiorpink", "#f0d3cc", 0.85)
_m("wood_floor", "#b07a4c", 0.45)
_m("wood_cherry", "#7a3f2a", 0.4)
_m("fabric_carpetred", "#8e2533", 0.95, double=True)
_m("fabric_rug", "#b9584a", 0.95, double=True)
_m("rubber_mat", "#2c2a2a", 0.9)
_m("paint_ghost", "#d9c7a6", 0.9)
_m("paint_ghostred", "#b86a55", 0.9)
_m("paint_ghostblue", "#7d97a8", 0.9)
_m("foliage_jacaranda", "#8a6fd6", 0.6, double=True)
_m("foliage_jacarandadeep", "#6c4fbd", 0.6, double=True)
_m("foliage_washingtonia", "#6f9a45", 0.6, double=True)
_m("foliage_skirt", "#8a7552", 0.8, double=True)
_m("foliage_birdleaf", "#4a8a52", 0.55, double=True)
_m("bark_grey", "#8b8178", 0.9)
_m("soil_hill", "#b49a76", 0.95)
_m("soil_hilldark", "#8c7a5c", 0.95)
_m("foliage_chaparral", "#6f7a48", 0.8, double=True)
_m("concrete_tower", "#cfc6b8", 0.8)


def hex_to_linear(hexstr):
    h = hexstr.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple((c / 12.92) if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb)


def get_material(name):
    """The shared export material (plain Principled BSDF) for ``name``."""
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    if name not in MATS:
        raise KeyError(f"unknown material {name!r}")
    spec = MATS[name]
    col = hex_to_linear(spec["color"]) + (1.0,)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = col
    bsdf.inputs["Roughness"].default_value = spec["rough"]
    bsdf.inputs["Metallic"].default_value = spec["metal"]
    if name.startswith(("neon_", "window_")):
        bsdf.inputs["Emission Color"].default_value = col
        bsdf.inputs["Emission Strength"].default_value = 1.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mat.diffuse_color = col
    mat.roughness = spec["rough"]
    mat.metallic = spec["metal"]
    mat.use_backface_culling = not spec["double"]
    return mat


def surface_of(name):
    return name.split("_")[0]


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #

def rng(seed):
    return random.Random(f"flashkit2:{seed}")


def V(*a):
    if len(a) == 1:
        return Vector(a[0])
    return Vector(a)


def circle(n, r, phase=0.0, z=None):
    pts = [(r * math.cos(phase + 2 * math.pi * i / n), r * math.sin(phase + 2 * math.pi * i / n)) for i in range(n)]
    return pts if z is None else [Vector((x, y, z)) for x, y in pts]


def star_points(n, r_outer, r_inner, phase=math.pi / 2):
    pts = []
    for i in range(2 * n):
        r = r_outer if i % 2 == 0 else r_inner
        a = phase + math.pi * i / n
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def rounded_rect(w, h, r, n=4):
    """Closed CCW polygon of a rounded rectangle centred at the origin."""
    r = min(r, w / 2 - 1e-4, h / 2 - 1e-4)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180),
                       (w / 2 - r, -h / 2 + r, 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def bezier(p0, p1, p2, t):
    return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t * t * p2


def noise3(p, scale=1.0, seed=0.0):
    return noise.noise(Vector((p[0] * scale + seed * 17.3, p[1] * scale - seed * 5.1, p[2] * scale + seed * 3.7)))


BEVEL_ANGLE = math.radians(35.0)
SHARP_ANGLE = math.radians(64.0)


# --------------------------------------------------------------------------- #
# Builder
# --------------------------------------------------------------------------- #

class Builder:
    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.l_gadd = self.bm.verts.layers.float.new("gadd")      # authored extra grime
        self.l_sway = self.bm.verts.layers.float.new("sway")      # foliage sway weight
        self.l_swayset = self.bm.verts.layers.int.new("swayset")
        self.l_wear = self.bm.verts.layers.float.new("wadd")      # authored extra wear
        self.l_decal = self.bm.verts.layers.int.new("decal")      # flat overlays: no AO occluders
        self.l_wet = self.bm.verts.layers.float.new("wet")        # 0 dry .. 1 soaked (COLOR_0.A = 1 - wet)
        self.l_snrm = self.bm.verts.layers.float_vector.new("snrm")   # soft normal target (foliage cards)
        self.l_snset = self.bm.verts.layers.int.new("snset")
        self.mats = []
        self.children = []
        self.stack = [Matrix.Identity(4)]
        self.uv_faces = []                                         # (faces, fn) explicit UVs
        self.meta = {}

    # ---- transforms ------------------------------------------------------- #
    @property
    def M(self):
        return self.stack[-1]

    @contextmanager
    def at(self, loc=(0, 0, 0), rz=0.0, rx=0.0, ry=0.0, scale=None, matrix=None):
        m = Matrix.Translation(Vector(loc))
        if rz or rx or ry:
            m = m @ Euler((rx, ry, rz), "XYZ").to_matrix().to_4x4()
        if scale is not None:
            s = scale if isinstance(scale, (tuple, list)) else (scale, scale, scale)
            m = m @ Matrix.Diagonal((s[0], s[1], s[2], 1.0))
        if matrix is not None:
            m = m @ matrix
        self.stack.append(self.M @ m)
        try:
            yield
        finally:
            self.stack.pop()

    # ---- materials / children --------------------------------------------- #
    def mi(self, mat):
        if mat not in MATS:
            raise KeyError(f"unknown material {mat!r}")
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def child(self, name, location):
        cb = Builder(name)
        self.children.append((cb, Vector(location)))
        return cb

    # ---- per-vertex authoring --------------------------------------------- #
    def grime(self, verts, amount):
        for v in verts:
            if v.is_valid:
                v[self.l_gadd] = max(v[self.l_gadd], amount)

    def wear(self, verts, amount):
        for v in verts:
            if v.is_valid:
                v[self.l_wear] = max(v[self.l_wear], amount)

    def wet(self, verts, amount):
        """Author wetness (0 dry .. 1 soaked); amount may be a function of the asset-space position."""
        for v in verts:
            if v.is_valid:
                a = amount(v.co) if callable(amount) else amount
                v[self.l_wet] = max(v[self.l_wet], max(0.0, min(1.0, a)))
        return verts

    def soft_normals(self, verts, centre, flatten=1.0):
        """Point the shading normals of a foliage clump away from its centre (soft, volumetric look)."""
        c = Vector(centre)
        for v in verts:
            if v.is_valid:
                d = v.co - c
                d.z *= flatten
                if d.length < 1e-6:
                    d = Vector((0, 0, 1))
                v[self.l_snrm] = d.normalized()
                v[self.l_snset] = 1
        return verts

    def pane(self, x0, x1, z0, z1, y, mat="glass_shop", sub=None):
        """Single outward (+Y in the current frame) glass quad: Godot's glass is one-sided."""
        bm = self.bm
        nx = max(1, int(math.ceil((x1 - x0) / sub))) if sub else 1
        nz = max(1, int(math.ceil((z1 - z0) / sub))) if sub else 1
        rows = [[bm.verts.new((x0 + (x1 - x0) * i / nx, y, z0 + (z1 - z0) * j / nz)) for i in range(nx + 1)]
                for j in range(nz + 1)]
        for j in range(nz):
            for i in range(nx):
                bm.faces.new((rows[j][i], rows[j + 1][i], rows[j + 1][i + 1], rows[j][i + 1]))
        vs = [v for r in rows for v in r]
        return self._finish(vs, mat, smooth=False)

    def card(self, centre, size, mat, rot):
        """A small double-sided foliage card (petal, bract, leaf) rotated by Euler ``rot``."""
        m = Euler(rot, "XYZ").to_matrix()
        c = Vector(centre)
        bm = self.bm
        w, h = size if isinstance(size, (tuple, list)) else (size, size)
        pts = [Vector((-w / 2, 0, -h / 2)), Vector((w / 2, 0, -h / 2)), Vector((w / 2, 0, h / 2)),
               Vector((-w / 2, 0, h / 2))]
        vs = [bm.verts.new(c + m @ p) for p in pts]
        bm.faces.new(vs)
        return self._finish(vs, mat)

    def card_n(self, centre, size, mat, normal, spin=0.0):
        """Foliage card whose front face points along ``normal`` (so soft normals and the face agree, which
        keeps double-sided cards from shading dark when the renderer flips back faces)."""
        n = Vector(normal).normalized()
        up = Vector((0, 0, 1)) if abs(n.z) < 0.95 else Vector((1, 0, 0))
        t1 = up.cross(n).normalized()
        t2 = n.cross(t1)
        c, s_ = math.cos(spin), math.sin(spin)
        t1, t2 = t1 * c + t2 * s_, -t1 * s_ + t2 * c
        w, h = size if isinstance(size, (tuple, list)) else (size, size)
        p = Vector(centre)
        bm = self.bm
        vs = [bm.verts.new(p - t1 * w / 2 - t2 * h / 2), bm.verts.new(p + t1 * w / 2 - t2 * h / 2),
              bm.verts.new(p + t1 * w / 2 + t2 * h / 2), bm.verts.new(p - t1 * w / 2 + t2 * h / 2)]
        bm.faces.new(vs)
        return self._finish(vs, mat)

    def decal(self, verts):
        """Mark flat overlays (paint, patches, stains): they inherit the AO of the surface below and
        do not occlude it."""
        for v in verts:
            if v.is_valid:
                v[self.l_decal] = 1
        return verts

    def sway(self, verts, fn):
        """fn(local_co) -> 0..1; local_co is the asset-space position."""
        for v in verts:
            if v.is_valid:
                v[self.l_sway] = max(0.0, min(1.0, fn(v.co)))
                v[self.l_swayset] = 1

    # ---- part plumbing ---------------------------------------------------- #
    @staticmethod
    def _component(seed_verts):
        seen = set(seed_verts)
        todo = list(seed_verts)
        while todo:
            v = todo.pop()
            for e in v.link_edges:
                o = e.other_vert(v)
                if o not in seen:
                    seen.add(o)
                    todo.append(o)
        return seen

    def _subdivide(self, verts, sub):
        """Bisect the part (in its local frame) so no edge is much longer than ``sub``."""
        if not sub:
            return verts
        bm = self.bm
        sx, sy, sz = (sub if isinstance(sub, (tuple, list)) else (sub, sub, sub))
        for axis, step in ((0, sx), (1, sy), (2, sz)):
            if not step:
                continue
            lo = min(v.co[axis] for v in verts)
            hi = max(v.co[axis] for v in verts)
            n = int(math.ceil((hi - lo) / step - 1e-6))
            if n < 2:
                continue
            no = Vector((0, 0, 0))
            no[axis] = 1.0
            for k in range(1, n):
                c = lo + (hi - lo) * k / n
                co = Vector((0, 0, 0))
                co[axis] = c
                comp = self._component(verts)
                faces = {f for v in comp for f in v.link_faces}
                edges = {e for v in comp for e in v.link_edges}
                bmesh.ops.bisect_plane(bm, geom=list(comp) + list(edges) + list(faces), dist=1e-5,
                                       plane_co=co, plane_no=no)
                verts = list(self._component([v for v in verts if v.is_valid][:1]))
        return verts

    def _finish(self, verts, mat, bevel=0.0, seg=2, profile=0.5, sub=None, matrix=None, angle=BEVEL_ANGLE,
                smooth=True):
        bm = self.bm
        verts = list(verts)
        if sub:
            verts = self._subdivide(verts, sub)
        comp = self._component(verts)
        mi = self.mi(mat)
        if bevel and bevel > 0 and seg > 0:
            edges = {e for v in comp for e in v.link_edges}
            hard = [e for e in edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > angle]
            if hard:
                res = bmesh.ops.bevel(bm, geom=hard, offset=bevel, offset_type="OFFSET",
                                      profile_type="SUPERELLIPSE", segments=seg, profile=profile, affect="EDGES",
                                      clamp_overlap=True, material=-1, loop_slide=True, harden_normals=False,
                                      miter_outer="ARC")
                # bevelling replaces the original corner verts: re-seed from what survived plus the new faces
                seed = [v for v in comp if v.is_valid] + [v for f in res["faces"] for v in f.verts]
                comp = self._component(seed)
        faces = {f for v in comp for f in v.link_faces}
        for f in faces:
            f.material_index = mi
            f.smooth = smooth
        m = self.M if matrix is None else self.M @ matrix
        bmesh.ops.transform(bm, matrix=m, verts=list(comp))
        if m.determinant() < 0:
            bmesh.ops.reverse_faces(bm, faces=list(faces))
        return list(comp)

    def place(self, verts):
        """Apply the current frame to freshly created verts (for parts built directly in the bmesh)."""
        m = self.M
        verts = [v for v in verts if v.is_valid]
        bmesh.ops.transform(self.bm, matrix=m, verts=verts)
        if m.determinant() < 0:
            bmesh.ops.reverse_faces(self.bm, faces=list({f for v in verts for f in v.link_faces}))
        return verts

    # ---- primitives ------------------------------------------------------- #
    def box(self, size, center, mat, bevel=0.03, seg=2, rot=None, sub=None, profile=0.5, taper=None):
        """Box of ``size`` centred at ``center`` (in the current frame). ``rot`` = (rx, ry, rz) radians.
        ``taper`` = (sx, sy) scales the top face (for plinths, chimneys, slightly leaning walls)."""
        sx, sy, sz = size
        if max(sx, sy, sz) < 0.6 and seg > 1:
            seg = 1                      # small detail parts: one soft chamfer is enough
        res = bmesh.ops.create_cube(self.bm, size=1.0)
        vs = res["verts"]
        for v in vs:
            v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
            if taper and v.co.z > 0:
                v.co.x *= taper[0]
                v.co.y *= taper[1]
        m = Matrix.Translation(Vector(center))
        if rot is not None:
            m = m @ Euler(rot, "XYZ").to_matrix().to_4x4()
        bevel = min(bevel, 0.45 * min(sx, sy, sz)) if bevel else 0
        return self._finish(vs, mat, bevel, seg, profile, sub, m)

    def boxb(self, size, base, mat, **kw):
        """Box positioned by the centre of its bottom face."""
        return self.box(size, (base[0], base[1], base[2] + size[2] / 2), mat, **kw)

    def span(self, x0, x1, y0, y1, z0, z1, mat, **kw):
        """Box from min/max corners."""
        return self.box((abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
                        mat, **kw)

    def cyl(self, r, h, base, mat, n=16, r2=None, bevel=0.02, seg=2, axis="Z", cap=True, rot=None, sub=None):
        """Cylinder or cone of height ``h`` standing on ``base`` (for axis X/Y: ``base`` is the centre
        of the start cap and the cylinder runs along +axis)."""
        r2 = r if r2 is None else r2
        res = bmesh.ops.create_cone(self.bm, cap_ends=cap, cap_tris=False, segments=n, radius1=r, radius2=r2,
                                    depth=h)
        vs = res["verts"]
        for v in vs:
            v.co.z += h / 2
        m = Matrix.Translation(Vector(base))
        if rot is not None:
            m = m @ Euler(rot, "XYZ").to_matrix().to_4x4()
        if axis == "X":
            m = m @ Matrix.Rotation(math.radians(90), 4, "Y")
        elif axis == "Y":
            m = m @ Matrix.Rotation(math.radians(-90), 4, "X")
        bevel = min(bevel, 0.4 * min(h, r, r2 if r2 > 0 else r)) if bevel else 0
        return self._finish(vs, mat, bevel, seg, 0.5, sub, m)

    def lathe(self, prof, base, mat, n=16, bevel=0.0, seg=1, rot=None, phase=0.0, close_top=True,
              close_bottom=True, scale_xy=(1.0, 1.0), loop=False):
        """Revolve a profile [(r, z), ...] (bottom to top) about Z. r = 0 points become poles.
        ``loop`` closes the profile itself (rings, tori: no caps)."""
        bm = self.bm
        rings = []
        for r, z in prof:
            if r <= 1e-5:
                rings.append([bm.verts.new((0, 0, z))])
            else:
                rings.append([bm.verts.new((r * math.cos(phase + 2 * math.pi * i / n) * scale_xy[0],
                                            r * math.sin(phase + 2 * math.pi * i / n) * scale_xy[1], z))
                              for i in range(n)])
        pairs = list(zip(rings, rings[1:]))
        if loop:
            pairs.append((rings[-1], rings[0]))
            close_top = close_bottom = False
        for a, b in pairs:
            if len(a) == 1 and len(b) == 1:
                continue
            if len(a) == 1:
                for i in range(n):
                    bm.faces.new((a[0], b[i], b[(i + 1) % n]))
            elif len(b) == 1:
                for i in range(n):
                    bm.faces.new((a[(i + 1) % n], a[i], b[0]))
            else:
                for i in range(n):
                    bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
        if close_bottom and len(rings[0]) > 1:
            bm.faces.new(list(reversed(rings[0])))
        if close_top and len(rings[-1]) > 1:
            bm.faces.new(rings[-1])
        vs = [v for ring in rings for v in ring]
        m = Matrix.Translation(Vector(base))
        if rot is not None:
            m = m @ Euler(rot, "XYZ").to_matrix().to_4x4()
        return self._finish(vs, mat, bevel, seg, 0.5, None, m, angle=math.radians(50))

    def ring(self, r_in, r_out, z0, z1, base, mat, n=16, rot=None):
        """Flat annulus (washer) from z0 to z1."""
        return self.lathe([(r_in, z0), (r_out, z0), (r_out, z1), (r_in, z1)], base, mat, n=n, loop=True, rot=rot)

    def ext(self, poly, a0, a1, mat, axis="Z", bevel=0.02, seg=2, profile=0.5, sub=None):
        """Extrude a closed CCW polygon along ``axis`` from a0 to a1.
        axis Z: poly in (x, y); axis X: poly in (y, z); axis Y: poly in (x, z)."""
        bm = self.bm

        def P(p, a):
            if axis == "Z":
                return (p[0], p[1], a)
            if axis == "X":
                return (a, p[0], p[1])
            return (p[0], a, p[1])

        A = [bm.verts.new(P(p, a0)) for p in poly]
        B = [bm.verts.new(P(p, a1)) for p in poly]
        n = len(poly)
        faces = [bm.faces.new(list(reversed(A))), bm.faces.new(B)]
        for i in range(n):
            j = (i + 1) % n
            faces.append(bm.faces.new((A[i], A[j], B[j], B[i])))
        if n > 4:
            bmesh.ops.triangulate(bm, faces=faces[:2], quad_method="BEAUTY", ngon_method="EAR_CLIP")
        bmesh.ops.recalc_face_normals(bm, faces=list({f for v in A + B for f in v.link_faces}))
        bevel = min(bevel, 0.45 * abs(a1 - a0)) if bevel else 0
        return self._finish(A + B, mat, bevel, seg, profile, sub)

    def sweep(self, prof, path, mat, up=(0, 0, 1), cap=True, closed=False, scale=None, bevel=0.0, seg=1):
        """Sweep a closed 2D profile [(s, t), ...] along a polyline. s runs along the side vector
        (path tangent x up), t along up. ``scale(i)`` optionally scales the profile per path point."""
        bm = self.bm
        pts = [Vector(p) for p in path]
        upv = Vector(up)
        rings = []
        npts = len(pts)
        for i, p in enumerate(pts):
            if closed:
                t = (pts[(i + 1) % npts] - pts[i - 1]).normalized()
            elif i == 0:
                t = (pts[1] - pts[0]).normalized()
            elif i == npts - 1:
                t = (pts[-1] - pts[-2]).normalized()
            else:
                t = ((pts[i + 1] - pts[i]).normalized() + (pts[i] - pts[i - 1]).normalized()).normalized()
            side = t.cross(upv)
            if side.length < 1e-6:
                side = t.cross(Vector((1, 0, 0)))
            side.normalize()
            u2 = side.cross(t).normalized()
            k = 1.0
            if not closed and 0 < i < npts - 1:
                # miter: keep the profile width constant around corners
                a = (pts[i + 1] - pts[i]).normalized()
                c = a.dot(t)
                k = 1.0 / max(c, 0.3)
            sc = scale(i) if scale else 1.0
            ring = [bm.verts.new(p + side * (s * k * sc) + u2 * (tt * sc)) for s, tt in prof]
            rings.append(ring)
        m = len(prof)
        faces = []
        segs = len(rings) if closed else len(rings) - 1
        for i in range(segs):
            a, b = rings[i], rings[(i + 1) % len(rings)]
            for j in range(m):
                j2 = (j + 1) % m
                faces.append(bm.faces.new((a[j], a[j2], b[j2], b[j])))
        if cap and not closed:
            f0 = bm.faces.new(list(reversed(rings[0])))
            f1 = bm.faces.new(rings[-1])
            if m > 4:
                bmesh.ops.triangulate(bm, faces=[f0, f1], quad_method="BEAUTY", ngon_method="EAR_CLIP")
        allf = list({f for r in rings for v in r for f in v.link_faces})
        bmesh.ops.recalc_face_normals(bm, faces=allf)
        vs = [v for r in rings for v in r]
        return self._finish(vs, mat, bevel, seg, 0.5, None, None, angle=math.radians(60))

    def tube(self, points, radius, mat, sides=8, cap=True, taper=None, wobble=None):
        """Round tube along a polyline. ``taper(t)`` scales the radius (t = 0..1 along the path)."""
        bm = self.bm
        pts = [Vector(p) for p in points]
        rings = []
        u = None
        npts = len(pts)
        for i, p in enumerate(pts):
            if i == 0:
                t = (pts[1] - pts[0]).normalized()
            elif i == npts - 1:
                t = (pts[-1] - pts[-2]).normalized()
            else:
                t = ((pts[i + 1] - pts[i]).normalized() + (pts[i] - pts[i - 1]).normalized()).normalized()
            if u is None:
                ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
                u = t.cross(ref).normalized()
            else:
                u = (u - t * u.dot(t)).normalized()
            v = t.cross(u).normalized()
            r = radius * (taper(i / (npts - 1)) if taper else 1.0)
            ring = []
            for k in range(sides):
                ang = 2 * math.pi * k / sides
                rr = r * (wobble(i, k) if wobble else 1.0)
                ring.append(bm.verts.new(p + u * (math.cos(ang) * rr) + v * (math.sin(ang) * rr)))
            rings.append(ring)
        for i in range(len(rings) - 1):
            for k in range(sides):
                k2 = (k + 1) % sides
                bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
        if cap:
            bm.faces.new(list(reversed(rings[0])))
            bm.faces.new(rings[-1])
        allf = list({f for r in rings for v in r for f in v.link_faces})
        bmesh.ops.recalc_face_normals(bm, faces=allf)
        vs = [v for r in rings for v in r]
        return self._finish(vs, mat, 0, 0)

    def sheet(self, fn, nu, nv, mat, thickness=0.0, flip=False):
        """Parametric surface: fn(u, v) -> Vector for u, v in [0, 1]; nu x nv quads.
        With ``thickness`` it is solidified (closed shell)."""
        bm = self.bm
        grid = [[bm.verts.new(fn(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
        faces = []
        for j in range(nv):
            for i in range(nu):
                q = (grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i])
                if flip:
                    q = tuple(reversed(q))
                try:
                    faces.append(bm.faces.new(q))
                except ValueError:
                    pass
        vs = [v for row in grid for v in row]
        if thickness:
            res = bmesh.ops.solidify(bm, geom=faces, thickness=thickness)
            vs = list({v for f in res["geom"] if isinstance(f, bmesh.types.BMFace) for v in f.verts} | set(vs))
        return self._finish(vs, mat, 0, 0)

    def ellipsoid(self, r, center, mat, scale=(1, 1, 1), n=12, rings=8, rot=None):
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=n, v_segments=rings, radius=1.0)
        vs = res["verts"]
        for v in vs:
            v.co = Vector((v.co.x * r * scale[0], v.co.y * r * scale[1], v.co.z * r * scale[2]))
        m = Matrix.Translation(Vector(center))
        if rot is not None:
            m = m @ Euler(rot, "XYZ").to_matrix().to_4x4()
        return self._finish(vs, mat, 0, 0, matrix=m)

    def blob(self, center, r, mat, seed=0, subdiv=2, amp=0.22, freq=2.2, scale=(1, 1, 1), flat_bottom=None):
        """Lumpy rounded clump (foliage puffs, topiary, rocks)."""
        res = bmesh.ops.create_icosphere(self.bm, subdivisions=subdiv, radius=1.0)
        vs = res["verts"]
        s = (hash(str(seed)) % 1000) * 0.137
        for v in vs:
            d = v.co.normalized()
            k = 1.0 + amp * noise.noise(d * freq + Vector((s, s * 0.7, -s)))
            k += amp * 0.5 * noise.noise(d * freq * 2.3 + Vector((-s, s, s * 0.3)))
            p = Vector((d.x * r * scale[0] * k, d.y * r * scale[1] * k, d.z * r * scale[2] * k))
            if flat_bottom is not None and p.z < flat_bottom:
                p.z = flat_bottom + (p.z - flat_bottom) * 0.15
            v.co = p
        return self._finish(vs, mat, 0, 0, matrix=Matrix.Translation(Vector(center)))

    def octa(self, center, r, mat):
        """Tiny octahedron: the cheapest round-looking bulb (8 triangles)."""
        bm = self.bm
        c = Vector(center)
        pts = [c + Vector(d) * r for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1.2), (0, 0, -1.2))]
        v = [bm.verts.new(p) for p in pts]
        for a, b2 in ((0, 2), (2, 1), (1, 3), (3, 0)):
            bm.faces.new((v[a], v[b2], v[4]))
            bm.faces.new((v[b2], v[a], v[5]))
        return self._finish(v, mat)

    def grid(self, x0, x1, y0, y1, z, mat, step=0.5, zfn=None, stepy=None):
        """Upward-facing flat grid patch (roofs, road, soil) with optional height function zfn(x, y)."""
        bm = self.bm
        nx = max(1, int(math.ceil((x1 - x0) / step - 1e-6)))
        ny = max(1, int(math.ceil((y1 - y0) / (stepy or step) - 1e-6)))
        rows = []
        for j in range(ny + 1):
            y = y0 + (y1 - y0) * j / ny
            row = []
            for i in range(nx + 1):
                x = x0 + (x1 - x0) * i / nx
                row.append(bm.verts.new((x, y, z + (zfn(x, y) if zfn else 0.0))))
            rows.append(row)
        for j in range(ny):
            for i in range(nx):
                bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
        vs = [v for r in rows for v in r]
        return self._finish(vs, mat, 0, 0)

    def grid_lines(self, xs, ys, z, mat, zfn=None):
        """Upward grid on explicit breakpoints (lists of x and y)."""
        bm = self.bm
        rows = [[bm.verts.new((x, y, z + (zfn(x, y) if zfn else 0.0))) for x in xs] for y in ys]
        for j in range(len(ys) - 1):
            for i in range(len(xs) - 1):
                bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
        vs = [v for r in rows for v in r]
        return self._finish(vs, mat, 0, 0)

    def poly(self, pts, mat, z=0.0, up=True):
        """Single flat polygon (decals: paint, stains); pts (x, y)."""
        bm = self.bm
        vs = [bm.verts.new((x, y, z)) for x, y in pts]
        f = bm.faces.new(vs if up else list(reversed(vs)))
        if len(vs) > 4:
            bmesh.ops.triangulate(bm, faces=[f], quad_method="BEAUTY", ngon_method="EAR_CLIP")
        return self._finish(vs, mat, 0, 0)

    def ribbon(self, path, width, mat, z=0.0, widths=None):
        """Flat strip along a 2D/3D polyline lying on the ground (tar snakes, paint lines)."""
        bm = self.bm
        pts = [Vector((p[0], p[1], p[2] if len(p) > 2 else z)) for p in path]
        L, R = [], []
        for i, p in enumerate(pts):
            a = pts[max(i - 1, 0)]
            b = pts[min(i + 1, len(pts) - 1)]
            t = (b - a)
            t.z = 0
            t.normalize()
            nrm = Vector((-t.y, t.x, 0))
            w = (widths[i] if widths else width) / 2
            L.append(bm.verts.new(p + nrm * w))
            R.append(bm.verts.new(p - nrm * w))
        for i in range(len(pts) - 1):
            bm.faces.new((R[i], R[i + 1], L[i + 1], L[i]))
        return self._finish(L + R, mat, 0, 0)

    def jitter(self, verts, amp, freq=1.0, seed=0.0, axes=(1, 1, 1), only=None):
        """Low-frequency noise displacement in asset space (gentle irregularity)."""
        s = seed * 13.1
        for v in verts:
            if not v.is_valid:
                continue
            if only is not None and not only(v):
                continue
            p = v.co
            d = noise.noise_vector(Vector((p.x * freq + s, p.y * freq - s, p.z * freq + s * 0.5)))
            v.co = p + Vector((d.x * amp * axes[0], d.y * amp * axes[1], d.z * amp * axes[2]))

    # ---- realise ---------------------------------------------------------- #
    def build(self, collection, location=(0, 0, 0)):
        bm = self.bm
        bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if not v.link_faces], dist=0.0)
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
        uv = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                if az >= ax and az >= ay:
                    loop[uv].uv = (co.x, co.y)
                elif ax >= ay:
                    loop[uv].uv = (co.y, co.z)
                else:
                    loop[uv].uv = (co.x, co.z)
        for faces, fn in self.uv_faces:
            for f in faces:
                if f.is_valid:
                    for loop in f.loops:
                        loop[uv].uv = fn(loop.vert.co)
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
        obj["fk2_meta"] = str(self.meta)
        if len(mesh.polygons):
            wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
            wn.keep_sharp = True
            wn.weight = 50
            wn.mode = "FACE_AREA"
            with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj]):
                bpy.ops.object.modifier_apply(modifier=wn.name)
            _apply_soft_normals(mesh)
        for cb, loc in self.children:
            c = cb.build(collection, location=loc)
            c.parent = obj
            c["fk2_name"] = cb.name           # the exact name the game expects (wheel_fl, red, ...)
        return obj


def _apply_soft_normals(mesh):
    import numpy as np
    flag = mesh.attributes.get("snset")
    tgt = mesh.attributes.get("snrm")
    if flag is None or tgt is None:
        return
    nv = len(mesh.vertices)
    f = np.zeros(nv, np.int32)
    flag.data.foreach_get("value", f)
    if f.any():
        t = np.zeros(nv * 3, np.float32)
        tgt.data.foreach_get("vector", t)
        t = t.reshape(-1, 3)
        nl = len(mesh.loops)
        cur = np.zeros(nl * 3, np.float32)
        mesh.corner_normals.foreach_get("vector", cur)
        cur = cur.reshape(-1, 3)
        lv = np.zeros(nl, np.int32)
        mesh.loops.foreach_get("vertex_index", lv)
        sel = f[lv] == 1
        cur[sel] = t[lv[sel]]
        mesh.normals_split_custom_set([tuple(x) for x in cur])
    for name in ("snset", "snrm"):
        a = mesh.attributes.get(name)
        if a is not None:
            mesh.attributes.remove(a)


# --------------------------------------------------------------------------- #
# Scene helpers
# --------------------------------------------------------------------------- #

def reset_scene():
    bpy.ops.wm.read_homefile(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    if scene.world is None:
        scene.world = bpy.data.worlds.new("World")
    return scene


def new_collection(name, parent=None):
    col = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(col)
    return col


def layer_col(col):
    def find(lc):
        if lc.collection == col:
            return lc
        for c in lc.children:
            r = find(c)
            if r:
                return r
        return None
    return find(bpy.context.view_layer.layer_collection)


def set_excluded(col, excluded):
    lc = layer_col(col)
    if lc is not None:
        lc.exclude = excluded


def hierarchy(root):
    out = [root]
    for c in root.children:
        out.extend(hierarchy(c))
    return out


def mesh_stats(root):
    verts = tris = 0
    lo = Vector((math.inf,) * 3)
    hi = Vector((-math.inf,) * 3)
    for obj in hierarchy(root):
        if obj.type != "MESH":
            continue
        me = obj.data
        verts += len(me.vertices)
        tris += sum(len(p.vertices) - 2 for p in me.polygons)
        mw = obj.matrix_world
        for v in me.vertices:
            w = mw @ v.co
            lo = Vector((min(lo.x, w.x), min(lo.y, w.y), min(lo.z, w.z)))
            hi = Vector((max(hi.x, w.x), max(hi.y, w.y), max(hi.z, w.z)))
    return verts, tris, (lo, hi)


def export_glb(root, out_dir):
    import os
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, root.name + ".glb")
    # Blender keeps object names unique per file; earlier assets in this session may hold the child names
    # (wheel_fl, ...), so swap the wanted names onto this asset's children before exporting
    for o in hierarchy(root)[1:]:
        want = o.get("fk2_name")
        if want and o.name != want:
            holder = bpy.data.objects.get(want)
            if holder is not None:
                holder.name = want + "__held"
            o.name = want
    bpy.ops.object.select_all(action="DESELECT")
    for o in hierarchy(root):
        o.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_yup=True,
        export_cameras=False, export_lights=False, export_animations=False, export_skins=False,
        export_morph=False, export_materials="EXPORT", export_image_format="AUTO", export_texcoords=True,
        export_normals=True, export_tangents=False, export_extras=False, export_attributes=False,
        export_vertex_color="ACTIVE", export_all_vertex_colors=False,
        export_active_vertex_color_when_no_material=True,
        export_import_convert_lighting_mode="SPEC",
    )
    return path
