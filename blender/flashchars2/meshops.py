"""Cutting and stitching meshed components.

Components are meshed at different resolutions (fine head and hands,
coarser body).  Each is decimated while still closed, then cut by a plane on
bare skin (neck, wrists) and the two open loops are bridged, so the skin is
one watertight surface with no seam."""
import bmesh
import bpy
import numpy as np
from mathutils import Vector

from . import util as U


def cut(obj, co, no, keep="neg", radius=None, axis_pt=None, axis_dir=None):
    """Bisect obj by plane (co, no) and delete one side ('neg' keeps the side
    opposite the normal).  With radius, only geometry within `radius` of
    the axis (axis_pt, axis_dir) is cut/deleted."""
    co = np.asarray(co, np.float64)
    no = np.asarray(no, np.float64)
    no = no / np.linalg.norm(no)
    bm = bmesh.new()
    bm.from_mesh(obj.data)

    def near(v):
        if radius is None:
            return True
        p = np.array(v.co[:]) - axis_pt
        p = p - axis_dir * (p @ axis_dir)
        return np.linalg.norm(p) < radius
    faces = [f for f in bm.faces if all(near(v) for v in f.verts)]
    geom = set()
    for f in faces:
        geom.add(f)
        geom.update(f.edges)
        geom.update(f.verts)
    bmesh.ops.bisect_plane(bm, geom=list(geom), dist=1e-7, plane_co=Vector(co), plane_no=Vector(no),
                           clear_inner=False, clear_outer=False)
    sign = 1.0 if keep == "neg" else -1.0
    doomed = []
    for f in bm.faces:
        c = np.array(f.calc_center_median()[:])
        if not all(near(v) for v in f.verts):
            continue
        if sign * ((c - co) @ no) > 0:
            doomed.append(f)
    bmesh.ops.delete(bm, geom=doomed, context="FACES")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def bridge(obj, planes, mat_index=0):
    """Bridge open boundary loops of obj pairwise.  planes: list of
    (co, no, gap): the two loops of a seam lie at co -/+ gap*no."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.edges.ensure_lookup_table()
    boundary = [e for e in bm.edges if e.is_boundary]
    made = []
    for co, no, gap, radius in planes:
        co = np.asarray(co, np.float64)
        no = np.asarray(no, np.float64) / np.linalg.norm(no)
        sel = []
        for e in boundary:
            m = (np.array(e.verts[0].co[:]) + np.array(e.verts[1].co[:])) * 0.5
            d = (m - co) @ no
            r = np.linalg.norm((m - co) - no * d)
            if abs(abs(d) - gap) < max(gap * 0.6, 2e-4) and r < radius:
                sel.append(e)
        if not sel:
            print("bridge: no loops found at", co)
            continue
        try:
            res = bmesh.ops.bridge_loops(bm, edges=sel, use_pairs=False, use_cyclic=False, use_merge=False)
        except Exception as exc:
            print("bridge: failed at %s with %d edges (%s)" % (np.round(co, 3), len(sel), exc))
            continue
        if not res["faces"]:
            print("bridge: no faces at %s from %d edges" % (np.round(co, 3), len(sel)))
        for f in res["faces"]:
            f.material_index = mat_index
            f.smooth = True
        made += res["faces"]
    # close any small leftover holes at the seams
    left = [e for e in bm.edges if e.is_boundary]
    near = []
    for e in left:
        m_ = (np.array(e.verts[0].co[:]) + np.array(e.verts[1].co[:])) * 0.5
        for co, no, gap, radius in planes:
            co = np.asarray(co, np.float64)
            if np.linalg.norm(m_ - co) < radius * 1.2:
                near.append(e)
                break
    if near:
        res = bmesh.ops.holes_fill(bm, edges=near, sides=24)
        for f in res["faces"]:
            f.material_index = mat_index
            f.smooth = True
        made += res["faces"]
    # relax a band around the seams so the two resolutions blend
    band = set()
    for f in made:
        band.update(f.verts)
    for _ in range(3):
        grow_ = set(band)
        for v in band:
            for e in v.link_edges:
                grow_.add(e.other_vert(v))
        band = grow_
    if band:
        for _ in range(4):
            bmesh.ops.smooth_vert(bm, verts=list(band), factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return len(made)


def boundary_count(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    n = sum(1 for e in bm.edges if e.is_boundary)
    bm.free()
    return n


def triangulate(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()


def from_sdf(name, node, lo, hi, voxel, target_tris, log=None, vgroup_fn=None, factor=1.0, cache=None, key=None,
             normals=True):
    """Mesh an SDF node, decimate to the target, smooth shade, and keep the field's normals
    (store_normals) for apply_normals once the mesh is final."""
    from . import sdf as S
    if cache is not None and key in cache:
        v, t, q = cache[key]
    else:
        v, t, q = S.mesh_arrays(node, lo, hi, voxel, log=log)
        if cache is not None:
            cache[key] = (v, t, q)
    if len(v) == 0:
        raise RuntimeError("empty mesh for %s" % name)
    obj = U.mesh_from_numpy(name, v, t, q)
    if vgroup_fn is not None:
        w = vgroup_fn(U.mesh_verts(obj))
        vg = obj.vertex_groups.new(name="_dec")
        _set_weights(vg, w)
        U.decimate(obj, target_tris, vgroup="_dec", factor=factor)
        obj.vertex_groups.remove(obj.vertex_groups["_dec"])
    else:
        U.decimate(obj, target_tris)
    U.shade_smooth(obj)
    if normals:
        store_normals(obj, node, h=min(0.0004, voxel * 0.5))
    return obj


NORMAL_ATTR = "sdf_n"


def store_normals(obj, node, h=0.0004):
    """The field's gradient at every vertex: the normal of the smooth surface the decimated mesh
    approximates. Kept as a point attribute so cuts, splits and joins carry it along (new vertices
    interpolate it); apply_normals turns it into the shading normals at the end."""
    from . import sdf as S
    V = U.mesh_verts(obj)
    if len(V) == 0:
        return
    N = S.gradient(node, V, h=h)
    me = obj.data
    a = me.attributes.get(NORMAL_ATTR) or me.attributes.new(NORMAL_ATTR, "FLOAT_VECTOR", "POINT")
    a.data.foreach_set("vector", N.astype(np.float32).ravel())


def apply_normals(obj, min_dot=-0.3):
    """Custom normals from the stored field normals, so a decimated surface shades as smoothly as
    the field it came from: no facets on cheeks, no shards on lenses. Vertices without a stored
    normal (eyeballs, bridges) or where it disagrees with the mesh keep the mesh normal."""
    me = obj.data
    a = me.attributes.get(NORMAL_ATTR)
    if a is None:
        return 0
    n = np.empty(len(me.vertices) * 3, np.float32)
    a.data.foreach_get("vector", n)
    n = n.reshape(-1, 3)
    vn = U.vertex_normals(obj)
    ln = np.linalg.norm(n, axis=1)
    ok = (ln > 0.5) & (np.einsum("ij,ij->i", n, vn) > min_dot * np.maximum(ln, 1e-9))
    N = np.where(ok[:, None], n / np.maximum(ln, 1e-9)[:, None], vn)
    me.attributes.remove(me.attributes[NORMAL_ATTR])
    me.normals_split_custom_set_from_vertices([tuple(v) for v in N.astype(float)])
    return int(ok.sum())


def _set_weights(vg, w):
    q = np.round(np.clip(w, 0, 1) * 100).astype(int)
    for val in np.unique(q):
        idx = np.nonzero(q == val)[0].tolist()
        vg.add(idx, float(val) / 100.0, "REPLACE")


def refine_near(obj, value_fn, band, max_len, surface=None, iters=2, slack=0.5):
    """Subdivide the edges longer than max_len near the zero contour of value_fn (within band, or
    crossing it), putting the new vertices back onto the `surface` field, so a material border cut
    along the contour is a smooth curve instead of following a decimated mesh's big triangles.
    slack: how much of an edge's length counts as near (a feature thinner than the triangles)."""
    from . import sdf as S
    for _ in range(iters):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.verts.ensure_lookup_table()
        V = np.array([v.co[:] for v in bm.verts], np.float64)
        f = np.asarray(value_fn(V), np.float64)
        af = np.abs(f)
        # an edge may hold the contour if it crosses it, or if an end is closer to it than the edge
        # is long (a feature smaller than the triangles, a thin brow, sits inside a face otherwise)
        edges = []
        for e in bm.edges:
            i0, i1 = e.verts[0].index, e.verts[1].index
            ln = e.calc_length()
            if ln > max_len and (f[i0] * f[i1] < 0 or min(af[i0], af[i1]) < band + slack * ln):
                edges.append(e)
        if not edges:
            bm.free()
            break
        res = bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=True)
        new = list({v for v in res["geom_split"] + res["geom_inner"] if isinstance(v, bmesh.types.BMVert)})
        bm.verts.index_update()
        idx = np.array([v.index for v in new], np.int64)
        if surface is not None and len(new):
            P = S.project_to_surface(surface, np.array([v.co[:] for v in new]), iters=3)
            for v, p in zip(new, P):
                v.co = Vector(p.tolist())
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()
        a = obj.data.attributes.get(NORMAL_ATTR)
        if surface is not None and a is not None and len(idx):
            n = np.empty(len(obj.data.vertices) * 3, np.float32)
            a.data.foreach_get("vector", n)
            n = n.reshape(-1, 3)
            n[idx] = S.gradient(surface, U.mesh_verts(obj)[idx])
            a.data.foreach_set("vector", n.ravel())


def contour_split(obj, value_fn, eps=1e-7):
    """Cut the mesh along the zero contour of value_fn(verts) so that
    material borders follow a smooth line instead of the face stairs."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    V = np.array([v.co[:] for v in bm.verts], np.float32)
    f = np.asarray(value_fn(V), np.float64)
    f = np.where(np.abs(f) < eps, eps, f)
    vals = {v: f[i] for i, v in enumerate(bm.verts)}
    cross = [e for e in bm.edges if vals[e.verts[0]] * vals[e.verts[1]] < 0]
    new_verts = []
    for e in cross:
        if not e.is_valid:
            continue
        a, b = e.verts
        fa, fb = vals[a], vals[b]
        if fa * fb >= 0:
            continue
        t = fa / (fa - fb)
        if t < 0.04 or t > 0.96:
            # snap the near vertex onto the contour instead of making a sliver
            v = a if t < 0.5 else b
            o_ = b if v is a else a
            tt = t if v is a else 1 - t
            v.co = v.co.lerp(o_.co, tt)
            vals[v] = 0.0
            new_verts.append(v)
            continue
        ne, nv = bmesh.utils.edge_split(e, a, t)
        vals[nv] = 0.0
        new_verts.append(nv)
    if new_verts:
        bmesh.ops.connect_verts(bm, verts=list(set(new_verts)), check_degenerate=True)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
