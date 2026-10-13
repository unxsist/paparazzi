"""Bake the COLOR_0 masks the Godot surface shader reads (docs/art/ASSET_SPEC.md):

  R  ambient occlusion  (Cycles AO bake into a point colour attribute; ground and context proxies
                         are in the scene so contact shadows and gutters read)
  G  edge wear          (mesh convexity on the bevel bands, broken up with noise)
  B  grime              (crevices from the AO, wall bases, drip streaks below sills and ledges found
                         by ray casts, dirt on ledges and roofs, authored extra grime per vertex)
  A  foliage: wind sway (authored); everything else: dryness, 1 dry .. 0 soaked (1 - authored wetness:
     damp gutters, puddle hollows, wet rings round pits and planters, drip zones under AC units/awnings)

The result is a FLOAT_COLOR point attribute named "Col", made active for the glTF exporter.
"""

import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree

from .core import hierarchy, surface_of

# per-surface multipliers (grime, wear)
SURF = {
    "glass": (0.25, 0.0), "neon": (0.0, 0.0), "window": (0.1, 0.0), "chrome": (0.15, 0.3), "gold": (0.3, 0.6),
    "mirror": (0.05, 0.0), "marble": (0.4, 0.4), "glaze": (0.4, 0.4), "lacquer": (0.5, 0.7),
    "brass": (0.5, 0.8), "foliage": (0.15, 0.0), "paint": (0.8, 0.4), "carpaint": (0.25, 0.4),
    "asphalt": (1.0, 0.0), "fabric": (0.5, 0.2), "rubber": (0.6, 0.2), "soil": (0.4, 0.0),
    "terrazzo": (0.6, 0.6), "metal": (0.9, 1.0), "stucco": (1.0, 1.0), "concrete": (1.0, 0.9),
    "roof": (1.0, 0.3), "gravel": (0.6, 0.0), "wood": (0.9, 1.0), "plastic": (0.6, 0.6), "bark": (0.6, 0.4),
    "leather": (0.4, 0.6), "brick": (1.0, 0.8),
}


def _ground_plane(col, z, size=200.0, name="_bake_ground"):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    s = size / 2
    vs = [bm.verts.new(p) for p in ((-s, -s, z), (s, -s, z), (s, s, z), (-s, s, z))]
    bm.faces.new(vs)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def proxy_box(col, lo, hi, name="_bake_proxy"):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((lo[0] + (v.co.x + 0.5) * (hi[0] - lo[0]), lo[1] + (v.co.y + 0.5) * (hi[1] - lo[1]),
                       lo[2] + (v.co.z + 0.5) * (hi[2] - lo[2])))
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def _bake_ao(obj, samples):
    """AO per vertex. Decal vertices are pushed under the surface while baking (so they do not occlude
    what they lie on) and then take the AO of the surface below them."""
    me = obj.data
    dec = me.attributes.get("decal")
    dmask = None
    if dec is not None:
        dmask = np.zeros(len(me.vertices), np.int32)
        dec.data.foreach_get("value", dmask)
        dmask = dmask.astype(bool)
        if not dmask.any():
            dmask = None
    if dmask is not None:
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co0 = co.copy()
        co = co.reshape(-1, 3)
        co[dmask, 2] -= 0.25
        me.vertices.foreach_set("co", co.ravel())
        me.update()
    attr = me.color_attributes.new("ao_tmp", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = attr
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.bake(type="AO", target="VERTEX_COLORS", use_clear=True)
    buf = np.empty(len(me.vertices) * 4, np.float32)
    me.color_attributes["ao_tmp"].data.foreach_get("color", buf)
    me.color_attributes.remove(me.color_attributes["ao_tmp"])
    ao = buf.reshape(-1, 4)[:, 0].copy()
    if dmask is not None:
        me.vertices.foreach_set("co", co0)
        me.update()
        ao = _decal_ao(me, ao, dmask)
    return ao


def _decal_ao(me, ao, dmask):
    """Decal vertices: interpolate the AO of the non-decal face found straight below."""
    from mathutils.interpolate import poly_3d_calc
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    dead = [f for f in bm.faces if any(dmask[v.index] for v in f.verts)]
    keep_idx = {}
    faces = [f for f in bm.faces if not any(dmask[v.index] for v in f.verts)]
    verts_co = [v.co.copy() for v in bm.verts]
    polys = [[v.index for v in f.verts] for f in faces]
    bm.free()
    if not polys:
        return ao
    tree = BVHTree.FromPolygons(verts_co, polys, all_triangles=False)
    out = ao.copy()
    for i in np.nonzero(dmask)[0]:
        p = verts_co[i] + Vector((0, 0, 0.05))
        hit = tree.ray_cast(p, Vector((0, 0, -1)), 0.3)
        if hit[0] is None:
            out[i] = 1.0
            continue
        poly = polys[hit[2]]
        w = poly_3d_calc([verts_co[j] for j in poly], hit[0])
        out[i] = float(sum(wk * ao[j] for wk, j in zip(w, poly)))
    return out


def _smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def bake_masks(root, ground_z=0.0, proxies=(), ao_dist=1.0, samples=48, ground=True, drip=True,
               base_height=0.9, roof_dirt=1.0, wear_k=1.0, grime_k=1.0, seed=0.0):
    """Bake masks for every mesh object under ``root``. ``proxies``: list of (lo, hi) boxes that stand in
    for neighbours (kerbs next to the road, the building line next to the sidewalk) during the AO bake."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.world.light_settings.distance = ao_dist
    tmp = bpy.data.collections.new("_bake_tmp")
    scene.collection.children.link(tmp)
    helpers = []
    if ground:
        helpers.append(_ground_plane(tmp, ground_z - 0.001))
    for lo, hi in proxies:
        helpers.append(proxy_box(tmp, lo, hi))
    objs = [o for o in hierarchy(root) if o.type == "MESH" and len(o.data.vertices)]
    try:
        for obj in objs:
            _masks_for(obj, samples, ground_z, drip, base_height, roof_dirt, wear_k, grime_k, seed)
    finally:
        for h in helpers:
            me = h.data
            bpy.data.objects.remove(h, do_unlink=True)
            bpy.data.meshes.remove(me)
        bpy.data.collections.remove(tmp)


def _masks_for(obj, samples, ground_z, drip, base_height, roof_dirt, wear_k, grime_k, seed):
    me = obj.data
    nv = len(me.vertices)
    ao = _bake_ao(obj, samples)
    mw = obj.matrix_world
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    l_gadd = bm.verts.layers.float.get("gadd")
    l_wadd = bm.verts.layers.float.get("wadd")
    l_sway = bm.verts.layers.float.get("sway")
    l_sset = bm.verts.layers.int.get("swayset")
    mats = [m.name if m else "" for m in me.materials]
    # per-vertex dominant material surface
    gmul = np.ones(nv, np.float32)
    wmul = np.ones(nv, np.float32)
    is_found = np.zeros(nv, bool)
    for f in bm.faces:
        name = mats[f.material_index] if f.material_index < len(mats) else ""
        g, w = SURF.get(surface_of(name), (0.8, 0.8))
        for v in f.verts:
            i = v.index
            if not is_found[i]:
                gmul[i], wmul[i] = g, w
                is_found[i] = True
            else:
                gmul[i] = min(gmul[i], g)
                wmul[i] = min(wmul[i], w)
    co = np.array([tuple(mw @ v.co) for v in bm.verts], np.float32)
    nrm = np.array([tuple((mw.to_3x3() @ v.normal).normalized()) for v in bm.verts], np.float32)
    # convexity
    conv = np.zeros(nv, np.float32)
    for v in bm.verts:
        n = v.normal
        acc = 0.0
        k = 0
        for e in v.link_edges:
            d = v.co - e.other_vert(v).co
            L = d.length
            if L < 1e-6:
                continue
            acc += n.dot(d) / L
            k += 1
        conv[v.index] = acc / max(k, 1)
    # noise fields in world space
    nz_a = np.array([noise.noise(Vector((p[0] * 0.9 + seed, p[1] * 0.9 - seed, p[2] * 0.9))) for p in co], np.float32)
    nz_b = np.array([noise.noise(Vector((p[0] * 3.1 - seed, p[1] * 3.1 + 7.7, p[2] * 3.1 + seed))) for p in co],
                    np.float32)
    # ---- wear
    wear = _smoothstep(0.08, 0.45, conv) * (0.55 + 0.6 * _smoothstep(-0.3, 0.5, nz_b))
    wear *= wmul * wear_k
    if l_wadd:
        wear = np.maximum(wear, np.array([v[l_wadd] for v in bm.verts], np.float32))
    # ---- grime
    h = co[:, 2] - ground_z
    wall = 1.0 - np.abs(nrm[:, 2])
    up = np.clip(nrm[:, 2], 0, 1)
    crevice = _smoothstep(0.92, 0.45, ao)                  # 1 - ao, eased
    base = wall * np.exp(-np.maximum(h, 0) / max(base_height, 0.05)) * 0.55
    patch = _smoothstep(-0.25, 0.6, nz_a)
    grime = crevice * 0.75 + base + up * patch * 0.22 * roof_dirt + (1 - up) * patch * 0.08
    if drip:
        tree = BVHTree.FromBMesh(bm)
        m3 = mw.to_3x3()
        inv = mw.inverted()
        drips = np.zeros(nv, np.float32)
        for v in bm.verts:
            n = v.normal
            if abs(n.z) > 0.35:
                continue
            o = v.co + n * 0.04
            hit = tree.ray_cast(o, Vector((0, 0, 1)), 2.5)
            if hit[0] is None:
                continue
            hn = hit[1]
            if hn.z > -0.5:                                   # only overhangs (faces pointing down)
                continue
            dist = hit[3]
            p = co[v.index]
            u = (p[0] + p[1]) * 7.0
            streak = noise.noise(Vector((u, p[2] * 0.25 + seed, 3.3 + seed)))
            streak = max(0.0, streak * 1.6 + 0.25)
            drips[v.index] = min(1.0, streak) * math.exp(-dist / 1.1)
        grime = grime + drips * 0.7
    grime *= (0.6 + 0.6 * patch)
    if l_gadd:
        grime = np.maximum(grime, np.array([v[l_gadd] for v in bm.verts], np.float32))
    grime = np.clip(grime * gmul * grime_k, 0, 1)
    # A: sway on foliage, dryness elsewhere
    alpha = np.ones(nv, np.float32)
    l_wet = bm.verts.layers.float.get("wet")
    is_fol = np.zeros(nv, bool)
    for f in bm.faces:
        name = mats[f.material_index] if f.material_index < len(mats) else ""
        if surface_of(name) == "foliage":
            for v in f.verts:
                is_fol[v.index] = True
    for v in bm.verts:
        i = v.index
        if is_fol[i]:
            if l_sway and l_sset and v[l_sset]:
                alpha[i] = v[l_sway]
        elif l_wet:
            alpha[i] = 1.0 - min(1.0, max(0.0, v[l_wet]))
    sway = alpha
    bm.free()
    data = np.stack([np.clip(ao, 0, 1), np.clip(wear, 0, 1), grime, sway], 1).astype(np.float32)
    if "Col" in me.color_attributes:
        me.color_attributes.remove(me.color_attributes["Col"])
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    attr.data.foreach_set("color", data.ravel())
    me.color_attributes.active_color = attr
    me.color_attributes.render_color_index = me.color_attributes.active_color_index
    # drop the authoring layers so they are not exported as attributes
    for name in ("gadd", "wadd", "sway", "swayset", "decal", "wet"):
        a = me.attributes.get(name)
        if a is not None:
            me.attributes.remove(a)
