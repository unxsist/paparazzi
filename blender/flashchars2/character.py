"""Assemble one character: SDF components -> meshes -> stitched skin ->
materials -> separate parts (eyes, brows, lashes, teeth, hair, wear) ->
weights -> armature -> shape keys -> vertex colours -> animations -> glb."""
import math
import time
from dataclasses import dataclass, field

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from . import body as B
from . import hands as HN
from . import head as HD
from . import meshops as MO
from . import sdf as S
from . import skeleton as SK
from . import skin as SKN
from . import util as U


@dataclass
class CharSpec:
    name: str
    body: B.BodyParams
    face: HD.FaceParams
    skin: str = "light"
    outfit: list = field(default_factory=list)       # garment objects (outfits.py)
    hair: object = None                              # hair style (hair.py)
    wear: list = field(default_factory=list)         # separate meshes: hats, shoes, glasses, jewellery ...
    hero: bool = True
    budget: int = 25000
    style: dict = field(default_factory=dict)        # animation personality
    skin_regions: list = field(default_factory=list) # [(fn(head) -> sdf, material)] hard-edged skin materials
    tints: list = field(default_factory=list)        # [(fn(head) -> sdf, amount, soft hh, "stubble"|"blush")] soft skin tints
    budgets: dict = field(default_factory=dict)      # scale factors for head / body / hand mesh budgets
    anims: list = None                               # clip names (None = every clip but ride)
    shape_keys: str = "all"                          # all | crowd
    seed: int = 0


class Built:
    """Everything the later stages need."""
    pass


def _log(msg):
    print(msg, flush=True)


# ---------------------------------------------------------------------------
def prepare(spec, log=_log, quality=1.0):
    """Layout, head, hands and the skin / garment fields (no meshes yet)."""
    t0 = time.time()
    bp, fp = spec.body, spec.face
    fp.hh = bp.H * bp.head_ratio * bp.head_scale
    fp.skin = spec.skin
    L = B.Layout(bp, fp.eye_line)
    Hh = HD.Head(fp, L.head_origin)
    hands = {s: HN.Hand(L, s) for s in ("l", "r")}
    for s in ("l", "r"):
        L.arm_chain(s, hands[s].joints["mcp_Middle"])
    hero = spec.hero
    H = L.H
    # resolution
    q = quality * (1.0 if hero else 0.72)
    vox_body = 0.0028 * (H / 1.55) / q
    vox_head = 0.00125 * (Hh.hh / 0.295) / q
    vox_hand = 0.00080 * (hands["r"].Lh / 0.167) / q
    bud = spec.budget / 25000.0
    budgets = dict(head=int(6500 * bud), body=int(5800 * bud), hand=int(1100 * bud))
    for k_, v_ in spec.budgets.items():
        budgets[k_] = int(budgets[k_] * v_)

    # --- skin field ------------------------------------------------------
    wrist_parts = [(p.node, p.k) for s in ("l", "r") for p in hands[s].parts if p.node is hands[s].wrist]
    body_items = L.nodes() + wrist_parts
    skin_union = S.Union(body_items + Hh.parts)
    skin_cut = S.Subtract(skin_union, [])
    skin_cut.cutters = list(Hh.cuts)
    skin = S.Union([skin_cut] + Hh.adds)
    wf = Hh.wrinkle_field()
    if wf is not None:
        skin = S.Displace(skin, wf, Hh.L(0.004))

    # garments over the skin
    layers, extras = [], []
    garment_info = []
    for g in spec.outfit:
        res = g.build(L, Hh, spec)
        layers += res.get("layers", [])
        extras += res.get("extras", [])
        garment_info.append(res)
    body_field = S.Layered(skin, layers, extras)

    # --- neck seam: a stitched plane on bare skin, or hidden under a collar --
    seam = find_neck_plane(body_field, L, log)
    na, nb = L.neck_a, L.neck_b
    if seam is not None:
        neck_co, ndir, neck_r = seam
        mode = "stitch"
    else:
        ndir = (nb - na) / np.linalg.norm(nb - na)
        neck_r = bp.neck_r * H * 2.6
        neck_co = na + (nb - na) * 0.6
        mode = "hidden"
        log("  neck seam hidden under the collar")
    gap_n = vox_body * 0.6
    built = Built()
    built.spec, built.layout, built.head, built.hands = spec, L, Hh, hands
    built.skin_node, built.body_field = skin, body_field
    z_low = L.z_sh - 0.012 * H              # hidden mode: head comp bottom, inside the torso
    z_collar = L.z_sh + 0.050 * H           # hidden mode: body comp top

    built.mode, built.neck = mode, (neck_co, ndir, neck_r, gap_n)
    built.z_low, built.vox = z_low, (vox_body, vox_head, vox_hand)
    built.body_items, built.layers, built.extras = body_items, layers, extras
    built.garment_info = garment_info
    built.budgets = budgets
    built.cache = {}
    built.t0 = t0
    return built


def mesh_skin(built, budgets, log=_log):
    """Mesh the body, head and hand components, classify materials, cut and
    stitch them into one skin.  VDB meshes are cached on built so a second
    pass with smaller budgets only re-decimates."""
    spec, L, Hh, hands = built.spec, built.layout, built.head, built.hands
    bp = spec.body
    H = L.H
    mode = built.mode
    neck_co, ndir, neck_r, gap_n = built.neck
    z_low = built.z_low
    vox_body, vox_head, vox_hand = built.vox
    body_items, layers, extras = built.body_items, built.layers, built.extras
    garment_info = built.garment_info
    skin, body_field = built.skin_node, built.body_field
    na, nb = L.neck_a, L.neck_b
    t0 = time.time()

    # --- body component ----------------------------------------------------
    lo = np.min([n.lo for n, k in body_items], axis=0) - 0.03
    hi = np.max([n.hi for n, k in body_items], axis=0) + 0.03
    lo[2] = -0.004
    body_mesh_field = body_field
    top = _shoulder_top(body_field, L)
    if mode == "stitch":
        hi[2] = max(neck_co[2] + neck_r * 0.6, top + 0.012 * H)
    else:
        hi[2] = max(top + 0.012 * H, z_low + 0.02 * H)
    if True:
        if hi[2] > L.z_chin - 0.004 * H:
            # the shoulders rise past the chin: keep the head out of the body grid
            z_cut = L.z_chin - 0.004 * H
            if mode == "stitch":
                z_cut = max(z_cut, neck_co[2] + 0.015 * H)
            R_ex = max(Hh.fp.jaw_w, Hh.fp.face_w) * 0.5 * Hh.hh + 0.012 * H
            ax0 = L.neck_a

            def excl(X, Y, Z, z_cut=z_cut, R_ex=R_ex, ax0=ax0):
                rr = np.sqrt((X - ax0[0]) ** 2 + (Y - ax0[1]) ** 2)
                return np.minimum(R_ex - rr, Z - z_cut).astype(np.float32)   # allowed: outside the head column or below the cut
            body_mesh_field = S.Clip(body_field, excl)
            log("  shoulders above the chin: head clipped out of the body grid")
    log("  body comp")
    z_por = L.z_sh + 0.02 * H

    def body_protect(V, z_por=z_por):
        w = np.clip((z_por - V[:, 2]) / (0.30 * H), 0.0, 1.0)
        return 0.15 + 0.85 * w
    body = MO.from_sdf(spec.name + "_bodycomp", body_mesh_field, lo, hi, vox_body, budgets["body"], log=log,
                       vgroup_fn=body_protect, factor=1.2, cache=built.cache, key="body")
    _keep_largest(body)
    _split_layers(body, body_field, ["skin"] + [L_.name for L_ in layers] + sorted({n for n, _, _ in extras}))
    _classify_body(body, body_field, garment_info, spec)
    if mode == "stitch":
        MO.cut(body, neck_co - ndir * gap_n, ndir, keep="neg", radius=neck_r, axis_pt=neck_co, axis_dir=ndir)
        _keep_largest(body)
    else:
        n_del = _delete_neck_skin(body, spec, na, ndir, bp.neck_r * H * 1.9, z_low + 0.004 * H)
        log("  body comp: %d bare neck faces removed" % n_del)

    # --- head component ----------------------------------------------------
    log("  head comp")
    hlo = np.min([n.lo for n, k in Hh.parts], axis=0) - 0.01
    hhi = np.max([n.hi for n, k in Hh.parts], axis=0) + 0.01
    hlo[2] = (neck_co[2] - neck_r * 0.5) if mode == "stitch" else z_low
    if mode == "hidden":
        hlo[0] = min(hlo[0], -bp.neck_r * H * 2.2)
        hhi[0] = max(hhi[0], bp.neck_r * H * 2.2)
    mouth = Hh.lm["mouth"]

    def protect(V):
        d1 = np.minimum(np.linalg.norm(V - Hh.lm["eye_l"], axis=1), np.linalg.norm(V - Hh.lm["eye_r"], axis=1))
        d2 = np.linalg.norm(V - mouth, axis=1)
        d3 = np.linalg.norm(V - Hh.lm["nose_tip"], axis=1)
        r = Hh.lm["eye_rad"]
        w = np.minimum(np.minimum(d1 / (r * 1.7), d2 / (Hh.hh * 0.16)), d3 / (Hh.hh * 0.09))
        return np.clip(w, 0.0, 1.0) ** 1.5
    head_field = skin
    if mode == "stitch":
        Rc = neck_r * 0.95
        zc_ = L.z_chin - 0.002 * H
        a_, d_ = neck_co, ndir

        def neck_only(X, Y, Z, a_=a_, d_=d_, Rc=Rc, zc_=zc_):
            px, py, pz = X - a_[0], Y - a_[1], Z - a_[2]
            t = px * d_[0] + py * d_[1] + pz * d_[2]
            rr = np.sqrt(np.maximum((px - d_[0] * t) ** 2 + (py - d_[1] * t) ** 2 + (pz - d_[2] * t) ** 2, 0))
            return np.minimum(rr - Rc, -(Z - zc_)).astype(np.float32)
        head_field = S.Max([skin, S.Func(neck_only)])
        head_field.lo, head_field.hi = skin.lo, skin.hi
    head = MO.from_sdf(spec.name + "_headcomp", head_field, hlo, hhi, vox_head, budgets["head"], log=log,
                       vgroup_fn=protect, factor=1.5, cache=built.cache, key="head")
    _keep_largest(head)
    _classify_head(head, Hh, spec, built.skin_node)
    if mode == "stitch":
        MO.cut(head, neck_co + ndir * gap_n, ndir, keep="pos", radius=neck_r, axis_pt=neck_co, axis_dir=ndir)
        _keep_largest(head)

    else:
        n_del = _delete_covered(head, body_field, 0.0012)
        log("  head comp: %d faces under the shirt removed" % n_del)

    # --- hand components -----------------------------------------------------
    hand_objs = []
    for s in ("l", "r"):
        h = hands[s]
        items = [(p.node, p.k) for p in L.parts if p.label == "arm_" + s] + [(p.node, p.k) for p in h.parts]
        hn = S.Union(items)
        hlo2, hhi2 = h.bounds()
        hlo2 = hlo2 - 0.006
        hhi2 = hhi2 + 0.006
        log("  hand comp " + s)
        ho = MO.from_sdf(spec.name + "_hand_" + s, hn, hlo2, hhi2, vox_hand, budgets["hand"], log=log,
                         cache=built.cache, key="hand_" + s)
        _keep_largest(ho)
        _classify_hand(ho, h, spec)
        gap_h = vox_body * 0.5
        rad = bp.wrist_r * H * 2.4
        MO.cut(ho, h.cut_point + h.cut_normal * gap_h, h.cut_normal, keep="pos", radius=rad,
               axis_pt=h.cut_point, axis_dir=h.cut_normal)
        _keep_largest(ho)
        MO.cut(body, h.cut_point - h.cut_normal * gap_h, h.cut_normal, keep="neg", radius=rad,
               axis_pt=h.cut_point, axis_dir=h.cut_normal)
        hand_objs.append(ho)
    _keep_largest(body)

    # --- stitch ----------------------------------------------------------
    main = U.join([body, head] + hand_objs, spec.name + "_mesh")
    skin_idx = [m.name for m in main.data.materials].index(skin_mat(spec))
    planes = [(neck_co, ndir, gap_n, neck_r)] if mode == "stitch" else []
    for s in ("l", "r"):
        h = hands[s]
        planes.append((h.cut_point, h.cut_normal, vox_body * 0.5, bp.wrist_r * H * 2.4))
    nb_ = MO.bridge(main, planes, mat_index=skin_idx)
    open_edges = MO.boundary_count(main)
    log("  stitched: %d bridge faces, %d open edges left (%.1fs)" % (nb_, open_edges, time.time() - t0))
    U.shade_smooth(main)
    built.open_edges = open_edges
    return main


def build_geometry(spec, log=_log, quality=1.0):
    built = prepare(spec, log, quality)
    built.main = mesh_skin(built, built.budgets, log)
    return built




def find_neck_plane(field_node, L, log=_log):
    """A plane across the neck whose cross-section (within 2.6 neck radii)
    is one clean loop of bare skin, searching from mid-neck toward the head."""
    na, nb = L.neck_a, L.neck_b
    ndir = (nb - na) / np.linalg.norm(nb - na)
    R = L.bp.neck_r * L.H * 2.6
    u = np.cross(ndir, [1.0, 0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(ndir, u)
    g = np.linspace(-R, R, 81)
    GU, GV = np.meshgrid(g, g, indexing="ij")
    inside_r = (GU ** 2 + GV ** 2) < R * R
    for t in np.arange(0.36, 0.86, 0.04):
        co = na + (nb - na) * t
        P = co + GU.reshape(-1, 1) * u + GV.reshape(-1, 1) * v
        vals = field_node.layer_values(P)
        tot = np.min(np.stack(list(vals.values()), axis=1), axis=1).reshape(GU.shape)
        ins = (tot < 0) & inside_r
        rim = ins & ~((GU ** 2 + GV ** 2) < (R * 0.92) ** 2)
        surf = (np.abs(tot) < 0.003) & inside_r
        garment = np.zeros_like(ins)
        for k_, vv in vals.items():
            if k_ != "skin":
                garment |= (np.abs(vv.reshape(GU.shape) - tot) < 1e-6) & surf & (vals["skin"].reshape(GU.shape) > tot + 1e-6)
        ncomp = _components2d(ins)
        if ncomp == 1 and not rim.any() and not garment.any():
            log("  neck seam at %.2f of the neck" % t)
            return co, ndir, R
    return None


def _components2d(mask):
    lab = np.zeros(mask.shape, np.int32)
    n = 0
    for i, j in zip(*np.nonzero(mask)):
        if lab[i, j]:
            continue
        n += 1
        stack = [(i, j)]
        lab[i, j] = n
        while stack:
            a, b = stack.pop()
            for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                x, y = a + da, b + db
                if 0 <= x < mask.shape[0] and 0 <= y < mask.shape[1] and mask[x, y] and not lab[x, y]:
                    lab[x, y] = n
                    stack.append((x, y))
    return n


def _cleanup(obj):
    """Remove degenerate faces and loose geometry, then validate."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges[:])
    loose_e = [e for e in bm.edges if not e.link_faces]
    bmesh.ops.delete(bm, geom=loose_e, context="EDGES")
    loose_v = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.validate(clean_customdata=False)
    obj.data.update()


def _shoulder_top(field_node, L):
    """Highest clothed shoulder surface beside the neck (for the body grid)."""
    H = L.H
    bp = L.bp
    best = L.z_sh
    for x in np.linspace(bp.neck_r * H * 1.9, bp.shoulder_w * H, 6):
        for y in (-0.03 * H, 0.0, 0.02 * H):
            zs = np.linspace(L.z_sh - 0.05 * H, L.z_chin, 120)
            P = np.stack([np.full_like(zs, x), np.full_like(zs, y), zs], axis=1)
            vals = field_node.layer_values(P)
            tot = np.min(np.stack(list(vals.values()), axis=1), axis=1)
            inside = np.nonzero(tot < 0)[0]
            if len(inside):
                best = max(best, zs[inside.max()])
    return best


def _delete_faces(obj, mask):
    if not mask.any():
        return 0
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(mask)[0]], context="FACES")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return int(mask.sum())


def _delete_neck_skin(obj, spec, a, d, radius, z_min):
    """Remove bare skin faces of the body around the neck (the head
    component's neck passes through the collar there)."""
    C = U.face_centers(obj)
    names = np.array(U.face_material_names(obj), dtype=object)
    p = C - a
    r = np.linalg.norm(p - np.outer(p @ d, d), axis=1)
    m = (names == skin_mat(spec)) & (r < radius) & (C[:, 2] > z_min)
    return _delete_faces(obj, m)


def _delete_covered(obj, field_node, margin):
    """Remove faces that lie inside a garment layer (hidden under cloth)."""
    C = U.face_centers(obj)
    vals = field_node.layer_values(C)
    covered = np.zeros(len(C), bool)
    for k, v in vals.items():
        if k != "skin":
            covered |= v < -margin
    return _delete_faces(obj, covered)


def skin_mat(spec):
    return "skin_" + spec.skin


def _keep_largest(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    seen = set()
    comps = []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack = [v]
        comp = []
        seen.add(v.index)
        while stack:
            x = stack.pop()
            comp.append(x)
            for e in x.link_edges:
                o = e.other_vert(x)
                if o.index not in seen:
                    seen.add(o.index)
                    stack.append(o)
        comps.append(comp)
    if len(comps) > 1:
        comps.sort(key=len, reverse=True)
        doomed = [v for c in comps[1:] for v in c]
        bmesh.ops.delete(bm, geom=doomed, context="VERTS")
        bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


# ---------------------------------------------------------------------------
# material classification
# ---------------------------------------------------------------------------
def _classify_body(obj, field_node, garment_info, spec):
    C = U.face_centers(obj)
    vals = field_node.layer_values(C)
    names = list(vals.keys())
    D = np.stack([vals[n] for n in names], axis=1)
    win = np.argmin(D, axis=1)
    matmap = {"skin": skin_mat(spec)}
    sub = {}
    for gi in garment_info:
        matmap.update(gi.get("materials", {}))
        sub.update(gi.get("submaterials", {}))
    out = []
    for i, w in enumerate(win):
        n = names[w]
        out.append(matmap.get(n, matmap["skin"]))
    out = np.array(out, dtype=object)
    for lname, fn in sub.items():
        m = np.array([names[w] == lname for w in win])
        if m.any():
            out[m] = fn(C[m], out[m])
    U.set_face_materials(obj, list(out))


def _split_layers(obj, field_node, names):
    """Cut the mesh along the borders where the outermost layer changes, so
    garment and skin borders are smooth lines."""
    for nm in names:
        def f(V, nm=nm):
            vals = field_node.layer_values(V)
            if nm not in vals:
                return np.ones(len(V))
            others = np.min(np.stack([v for k, v in vals.items() if k != nm], axis=1), axis=1)
            return vals[nm] - others
        MO.contour_split(obj, f)


def _skin_regions(obj, Hh, spec, mats):
    """Hard-edged skin materials (spec.skin_regions) cut into the skin."""
    for reg_fn, mat in getattr(spec, "skin_regions", []):
        reg = reg_fn(Hh)
        U.set_face_materials(obj, list(mats))
        MO.contour_split(obj, lambda V, reg=reg: S.eval_points(reg, V))
        C = U.face_centers(obj)
        mats = np.array(U.face_material_names(obj), dtype=object)
        inside = (S.eval_points(reg, C) < 0) & (mats == skin_mat(spec))
        mats[inside] = mat
    return mats


def _classify_head(obj, Hh, spec, skin_node=None):
    if getattr(Hh, "painted", False):
        # painted face: nothing is cut into the skin, the game draws the eyes, brows and mouth
        # (facepaint.py, face_paint.gdshaderinc)
        mats = np.array([skin_mat(spec)] * len(obj.data.polygons), dtype=object)
        U.set_face_materials(obj, list(_skin_regions(obj, Hh, spec, mats)))
        return
    lips = S.Union(Hh.lips)
    lip_fn = lambda V: S.eval_points(lips, V) - Hh.lip_edge  # noqa: E731
    front_y = Hh.lm["mouth"][1] - Hh.L(0.035)

    def visible(fn):      # only the borders on the face count (not the ones inside the mouth)
        return lambda V: np.where(V[:, 1] > front_y, fn(V), 1.0)
    if skin_node is not None:
        # a finer mesh along the lip outline, so the colour border is a smooth curve
        # (crowd faces are seen small: one coarser pass, so the triangles stay on the rest of the body)
        MO.refine_near(obj, visible(lip_fn), band=Hh.L(0.005), max_len=Hh.L(0.006 if spec.hero else 0.010),
                       surface=skin_node, iters=2 if spec.hero else 1)
    MO.contour_split(obj, lip_fn)
    cav = S.Union(Hh.mouth_cav)
    cav_fn = lambda V: S.eval_points(cav, V) - Hh.L(0.002)  # noqa: E731
    if skin_node is not None:
        # (a narrow band: the slit walls themselves sit at -0.002 and need no refining)
        MO.refine_near(obj, visible(cav_fn), band=Hh.L(0.0012), max_len=Hh.L(0.005 if spec.hero else 0.009),
                       surface=skin_node, iters=2 if spec.hero else 1, slack=0.0)
    MO.contour_split(obj, cav_fn)
    C = U.face_centers(obj)
    fp = spec.face
    mats = np.array([skin_mat(spec)] * len(C), dtype=object)
    dl = S.eval_points(lips, C)
    lip_mat = ("skin_lipstick_" + fp.lipstick) if fp.lipstick else ("skin_lips_" + spec.skin)
    mats[dl < Hh.lip_edge] = lip_mat
    dc = S.eval_points(cav, C)
    mats[dc < Hh.L(0.002)] = "skin_mouth"
    mats = _skin_regions(obj, Hh, spec, mats)
    if fp.brow_paint and skin_node is not None:
        # painted brows: the brow volumes' footprints on the skin, split along their outline on a
        # mesh refined along it (crisp, smooth edges like a drawn brow)
        brows = S.Union([HD.brow_nodes(Hh, side, skin_node, painted=True) for side in ("l", "r")])
        brow_fn = lambda V: S.eval_points(brows, V)  # noqa: E731
        U.set_face_materials(obj, list(mats))
        MO.refine_near(obj, brow_fn, band=Hh.L(0.003), max_len=Hh.L(0.009 if spec.hero else 0.014),
                       surface=skin_node, iters=2)
        MO.contour_split(obj, brow_fn)
        C = U.face_centers(obj)
        mats = np.array(U.face_material_names(obj), dtype=object)
        brow_mat = fp.brow_colour.replace("hair_", "hair_brow_", 1)
        if brow_mat[5:] not in U.HAIR_COLOURS:
            brow_mat = fp.brow_colour
        mats[(S.eval_points(brows, C) < 0) & (mats == skin_mat(spec))] = brow_mat
    U.set_face_materials(obj, list(mats))


def _classify_hand(obj, hand, spec):
    nails = S.Union(hand.nail_nodes)
    MO.contour_split(obj, lambda V: S.eval_points(nails, V) - 0.0004)
    C = U.face_centers(obj)
    mats = np.array([skin_mat(spec)] * len(C), dtype=object)
    d = S.eval_points(nails, C)
    nail = spec.body.nails or ("skin_nail_" + spec.skin)
    mats[d < 0.0004] = nail
    U.set_face_materials(obj, list(mats))


# ---------------------------------------------------------------------------
# skeleton joints
# ---------------------------------------------------------------------------
def joints(built):
    L, Hh, hands = built.layout, built.head, built.hands
    j = L.j
    H = L.H
    fwd = (0, 1.0, 0)
    up = (0, 0, 1.0)
    J = {}
    J["Root"] = ((0, 0, 0), (0, 0.12 * H, 0), up)
    J["Hips"] = (j["hips"], j["spine"], fwd)
    J["Spine"] = (j["spine"], j["chest"], fwd)
    J["Chest"] = (j["chest"], j["upper_chest"], fwd)
    J["UpperChest"] = (j["upper_chest"], j["neck_base"], fwd)
    J["Neck"] = (j["neck_base"], j["neck_top"], fwd)
    J["Head"] = (j["neck_top"], j["head_top"], fwd)
    er = Hh.lm["eye_rad"]
    for s, n in (("l", "LeftEye"), ("r", "RightEye")):
        c = Hh.lm["eye_" + s]
        J[n] = (c, c + np.array([0, er, 0]), up)
    J["Jaw"] = (Hh.lm["jaw_pivot"], Hh.lm["chin"], up)
    for s, S_ in (("l", "Left"), ("r", "Right")):
        J[S_ + "Shoulder"] = (j["clav_" + s], j["shoulder_" + s], fwd)
        J[S_ + "UpperArm"] = (j["shoulder_" + s], j["elbow_" + s], fwd)
        J[S_ + "LowerArm"] = (j["elbow_" + s], j["wrist_" + s], fwd)
        h = hands[s]
        J[S_ + "Hand"] = (j["wrist_" + s], h.joints["mcp_Middle"], -h.R[:, 0])
        for f in SK.FINGERS:
            for seg in SK.FINGER_SEGS[f]:
                n = S_ + f + seg
                a, b = h.joints[n]
                J[n] = (a, b, -h.R[:, 0])
        J[S_ + "UpperLeg"] = (j["hipj_" + s], j["knee_" + s], fwd)
        J[S_ + "LowerLeg"] = (j["knee_" + s], j["ankle_" + s], fwd)
        J[S_ + "Foot"] = (j["ankle_" + s], j["ball_" + s], up)
        J[S_ + "Toes"] = (j["ball_" + s], j["toe_" + s], up)
    hr = hands["r"]
    J["camera_hold"] = (hr.palm, hr.palm + hr.R[:, 2] * 0.05, -hr.R[:, 0])
    return J


def chains_all(built):
    ch = dict(built.layout.chains)
    for s in ("l", "r"):
        ch.update(built.hands[s].chains)
    L = built.layout
    ch["head"] = (["Neck", "Head"], [L.j["neck_top"][2] - 0.05 * L.H, L.j["neck_top"][2] - 0.012 * L.H, L.z_top + 0.1],
                  [0.02 * L.H])
    return ch


def all_parts(built):
    parts = list(built.layout.parts)
    for s in ("l", "r"):
        parts += built.hands[s].parts
    parts += [B.Part(n, k, "head") for n, k in built.head.parts]
    return parts


def exclusive_groups():
    g = []
    for s in ("l", "r"):
        g.append({"hand_" + s} | {"finger_%s_%s" % (s, f) for f in SK.FINGERS})
    return g


# ---------------------------------------------------------------------------
# rig
# ---------------------------------------------------------------------------
def make_armature(built):
    J = joints(built)
    arm = SK.build_armature(built.spec.name, J)
    built.armature = arm
    built.joints = J
    return arm


def skin_main(built, obj, iters=3):
    L = built.layout
    P = U.mesh_verts(obj).astype(np.float64)
    W = SKN.compute(P, all_parts(built), chains_all(built), tau=0.010 * L.H,
                    exclusive_groups=exclusive_groups())
    W = SKN.smooth(W, U.edges(obj), iters=iters)
    W = SKN.limit(rigid_head(built, P, SKN.limit(W)))
    SKN.write_groups(obj, W)
    return W


def rigid_head(built, P, W):
    """Everything above the jaw line moves with the Head bone alone; the blend into the neck is
    under the jaw. (The neck's weights reached up to the mouth, so when the head turned or nodded
    the mouth stayed behind with the neck and sheared sideways under the eyes: a lopsided face.)"""
    Hh = built.head
    q = (np.asarray(P, np.float64) - Hh.o) / Hh.hh
    jy, jz = Hh.lm["jaw_line"]            # side view, from under the ear to under the chin
    zc = np.interp(q[:, 1], jy, jz)
    near = (np.abs(q[:, 0]) < 0.75) & (q[:, 2] > -1.6)
    h = U.smoothstep(zc - 0.10, zc - 0.02, q[:, 2]) * near
    head = np.zeros_like(W)
    head[:, SKN.BONE_INDEX["Head"]] = 1.0
    return W * (1.0 - h)[:, None] + head * h[:, None]


def bind(obj, arm):
    obj.parent = arm
    obj.matrix_parent_inverse = Matrix.Identity(4)
    m = obj.modifiers.get("Armature") or obj.modifiers.new("Armature", "ARMATURE")
    m.object = arm
    m.use_vertex_groups = True
    return obj


# ---------------------------------------------------------------------------
# separate parts
# ---------------------------------------------------------------------------
PART = dict(skin=0, eyeball=1, cornea=2, brow=3, lash=4, teeth_up=5, teeth_low=6, tongue=7, hair=8,
            hat=9, cloth=10, shoe=11, acc=12, beard=13, eyewear=14)


def tag(obj, part):
    me = obj.data
    a = me.attributes.get("part") or me.attributes.new("part", "INT", "POINT")
    a.data.foreach_set("value", np.full(len(me.vertices), PART[part], np.int32))


def get_tags(obj):
    me = obj.data
    a = me.attributes.get("part")
    v = np.zeros(len(me.vertices), np.int32)
    if a is not None:
        a.data.foreach_get("value", v)
    return v


def face_parts(built, log=_log):
    """Eyeballs, corneas, brows, lashes, teeth and tongue as (obj, weights)."""
    spec, Hh = built.spec, built.head
    fp = spec.face
    out = []
    hero = spec.hero
    q = 1.0 if hero else 0.7
    painted = getattr(Hh, "painted", False)      # painted eyes and mouth: nothing to model there
    for side, bone in (("l", "LeftEye"), ("r", "RightEye")) if not painted else ():
        eb, co = HD.eyeball_mesh(spec.name + "_eye_" + side, Hh.lm["eye_" + side], Hh.lm["eye_rad"], fp.iris_size,
                                 "eye_iris_" + fp.iris, segs=26 if hero else 16, pupil=fp.pupil, limbal=fp.limbal)
        tag(eb, "eyeball")
        out.append((eb, SKN.rigid(len(eb.data.vertices), bone)))
        if co is not None:
            tag(co, "cornea")
            out.append((co, SKN.rigid(len(co.data.vertices), bone)))
    # brows (raised sheets; painted brows are skin, see _classify_head)
    for side in ("l", "r") if not (fp.brow_paint or painted) else ():
        bn = HD.brow_nodes(Hh, side, built.skin_node, painted=False)
        o = MO.from_sdf(spec.name + "_brow_" + side, bn, bn.lo - 0.003, bn.hi + 0.003, 0.00045 / q,
                        int(260 * U.ps(spec, 0.6)))
        U.assign_material(o, fp.brow_colour)
        tag(o, "brow")
        out.append((o, SKN.rigid(len(o.data.vertices), "Head")))
    # lashes
    for side in ("l", "r") if not painted else ():
        ln = HD.lash_nodes(Hh, side)
        o = MO.from_sdf(spec.name + "_lash_" + side, ln, ln.lo - 0.003, ln.hi + 0.003, 0.00035 / q,
                        int((220 if fp.lashes > 0 else 120) * U.ps(spec, 0.6)))
        U.assign_material(o, "hair_lash")
        tag(o, "lash")
        out.append((o, SKN.rigid(len(o.data.vertices), "Head")))
    # teeth and tongue
    if painted:
        return out
    for kind in ("up", "low"):
        tn = teeth_node(Hh, kind)
        o = MO.from_sdf(spec.name + "_teeth_" + kind, tn, tn.lo - 0.002, tn.hi + 0.002, 0.0006 / q, int(130 * U.ps(spec, 0.5)))
        U.assign_material(o, "plastic_teeth")
        tag(o, "teeth_" + kind)
        out.append((o, SKN.rigid(len(o.data.vertices), "Head")))
    tg = tongue_node(Hh)
    o = MO.from_sdf(spec.name + "_tongue", tg, tg.lo - 0.002, tg.hi + 0.002, 0.0008 / q, int(120 * U.ps(spec, 0.5)))
    U.assign_material(o, "skin_tongue")
    tag(o, "tongue")
    out.append((o, SKN.rigid(len(o.data.vertices), "Head")))
    return out


def teeth_node(Hh, kind):
    f = Hh.fp
    m = Hh.lm["mouth"]
    hh = Hh.hh
    up = kind == "up"
    arc_r = (0.082 if up else 0.074) * f.mouth_w * hh
    c = m + np.array([0, -arc_r - (0.022 if up else 0.030) * hh, (0.017 if up else -0.018) * hh])
    pts = []
    for i in range(9):
        a = -1.15 + 2.3 * i / 8
        pts.append(c + np.array([math.sin(a) * arc_r, math.cos(a) * arc_r, 0.0]))
    items = []
    h = (0.026 if up else 0.022) * hh
    for i in range(len(pts) - 1):
        radial = (pts[i] + pts[i + 1]) * 0.5 - c
        items.append((S.FlatCone(pts[i], pts[i + 1], h, h, radial, 0.42), 0.002))
    tn = S.Union(items)
    o = c

    def gaps(X, Y, Z):
        a = np.arctan2(X - o[0], Y - o[1])
        return (0.0008 * hh / 0.29 * (np.abs(np.sin(a * 9.0)) ** 8)).astype(np.float32)
    return S.Displace(tn, gaps, 0.002 * hh)


def tongue_node(Hh):
    m = Hh.lm["mouth"]
    hh = Hh.hh
    return S.Ellipsoid(m + np.array([0, -0.11 * hh, -0.045 * hh]), [0.060 * hh, 0.085 * hh, 0.022 * hh])


def strap_shell(built, sh, log=_log):
    pts, inward = sh["path"], sh["inward"]
    Q, N = None, None
    from . import outfits as OF
    Q, N = OF.surface_path(built.body_field, pts, inward, sh["thick"] * 0.6 + 0.0015)
    Q, N = OF.smooth_curve(Q, N, iters=4)
    n = len(Q)
    w = sh["width"] * 0.5
    node = OF.chain_node(Q, [w] * n, N, sh["thick"] / w, 0.002)
    vox = max(0.0008, sh["thick"] * 0.45)
    o = MO.from_sdf(built.spec.name + "_" + sh["name"], node, node.lo - 0.004, node.hi + 0.004, vox, sh.get("budget", 500))
    U.shade_smooth(o)
    U.assign_material(o, sh["material"])
    return o


def shells(built, log=_log):
    out = []
    scale = U.ps(built.spec, 0.42)
    for gi in built.garment_info:
        for sh in gi.get("shells", []):
            sh = dict(sh)
            sh["budget"] = int(sh.get("budget", 800) * scale)
            if not built.spec.hero:
                sh["voxel"] = sh.get("voxel", 0.002) * 1.35
            if sh.get("kind") == "strap":
                o = strap_shell(built, sh, log)
            else:
                node = sh["node"]
                o = MO.from_sdf(built.spec.name + "_" + sh["name"], node, node.lo - 0.004, node.hi + 0.004,
                                sh.get("voxel", 0.002), sh.get("budget", 800))
                if "parts" in sh:
                    C = U.face_centers(o)
                    D = np.stack([S.eval_points(n, C) for n, m in sh["parts"]], axis=1)
                    mats = [sh["parts"][i][1] for i in np.argmin(D, axis=1)]
                    U.set_face_materials(o, mats)
                elif "classify" in sh:
                    U.set_face_materials(o, list(sh["classify"](U.face_centers(o))))
                else:
                    U.assign_material(o, sh["material"])
            tag(o, sh.get("tag", "cloth"))
            out.append((o, sh.get("labels"), sh.get("weight_fn", sh.get("weights"))))
    return out


# ---------------------------------------------------------------------------
# full assembly
# ---------------------------------------------------------------------------
def label_weights(built, obj, labels, iters=2):
    L = built.layout
    P = U.mesh_verts(obj).astype(np.float64)
    W = SKN.compute(P, all_parts(built), chains_all(built), tau=0.010 * L.H,
                    exclusive_groups=exclusive_groups(), labels=labels)
    W = SKN.smooth(W, U.edges(obj), iters=iters)
    return SKN.limit(W)


def hair_weights(built, obj):
    """Hair follows the head; long hair below the jaw blends to the chest."""
    L = built.layout
    P = U.mesh_verts(obj).astype(np.float64)
    W = np.zeros((len(P), len(SK.BONES)))
    z_neck = L.j["neck_top"][2] - 0.02 * L.H
    z_low = L.z_sh - 0.02 * L.H
    t = U.smoothstep(z_low, z_neck, P[:, 2])
    W[:, SKN.BONE_INDEX["Head"]] = t
    mid = (1 - t) * U.smoothstep(z_low - 0.08 * L.H, z_low, P[:, 2])
    W[:, SKN.BONE_INDEX["Neck"]] += mid * 0.5
    W[:, SKN.BONE_INDEX["UpperChest"]] += (1 - t) - mid * 0.5
    return SKN.limit(rigid_head(built, P, W))


def delete_hidden(obj, nodes, margin=0.0015):
    if not nodes:
        return 0
    C = U.face_centers(obj)
    hide = np.zeros(len(C), bool)
    for n in nodes:
        hide |= S.eval_points(n, C) < -margin
    if not hide.any():
        return 0
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    doomed = [bm.faces[i] for i in np.nonzero(hide)[0]]
    bmesh.ops.delete(bm, geom=doomed, context="FACES")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return int(hide.sum())


def assemble(spec, log=_log, quality=1.0):
    t0 = time.time()
    built = prepare(spec, log, quality)
    pieces = []      # (obj, W)
    hide_nodes = []
    eyewear = []
    log("  face parts")
    for o, W in face_parts(built, log):
        pieces.append((o, W))
    if spec.hair is not None:
        log("  hair")
        for o, t in spec.hair.build(built):
            tag(o, t)
            pieces.append((o, hair_weights(built, o)))
        hide_nodes += getattr(spec.hair, "hide", lambda b: [])(built)
    for w in spec.wear:
        log("  wear %s" % type(w).__name__)
        for item in w.build(built):
            o, t, ws = item[:3]
            tag(o, t)
            pieces.append((o, ws, t))
        hide_nodes += getattr(w, "hide", lambda b: [])(built)
    for o, labels, ws in shells(built, log):
        pieces.append((o, (labels, ws), "cloth"))
    parts_tris = sum(U.tri_count(p[0]) for p in pieces)
    # the skin gets what is left of the budget
    skin_target = spec.budget * 0.99 - parts_tris
    budgets = dict(built.budgets)
    base = sum(budgets[k] for k in ("head", "body")) + 2 * budgets["hand"]
    f = min(1.0, skin_target / (base * 1.12))
    budgets = {k: int(v * f) for k, v in budgets.items()}
    main = None
    for attempt in range(3):
        if main is not None:
            bpy.data.objects.remove(main, do_unlink=True)
        main = mesh_skin(built, budgets, log)
        skin_tris = U.tri_count(main)
        over = skin_tris - skin_target
        if over <= 0:
            break
        f = min(0.98, (skin_tris - over * 1.15) / skin_tris)
        budgets = {k: int(v * f) for k, v in budgets.items()}
        log("  skin %d tris is %d over; re-decimating at %.2f" % (skin_tris, over, f))
    built.main = main
    arm = make_armature(built)
    tag(main, "skin")
    # weights for the separate pieces
    final = []
    for p in pieces:
        o, ws = p[0], p[1]
        if len(p) == 3:
            t = p[2]
            if isinstance(ws, tuple):
                labels, wfn = ws
                if callable(wfn):
                    W = wfn(built, o)
                elif wfn is None:
                    W = label_weights(built, o, labels)
                else:
                    W = wfn
            elif isinstance(ws, str):
                W = SKN.rigid(len(o.data.vertices), ws)
            elif ws is None:
                W = hair_weights(built, o)
            else:
                W = label_weights(built, o, ws)
            if t == "eyewear":
                eyewear.append((o, W))
                continue
            final.append((o, W))
        else:
            final.append((o, ws))
    pieces = final
    shoe_nodes = getattr(built, "shoe_nodes", [])
    removed = delete_hidden(main, shoe_nodes + hide_nodes)
    log("  hidden faces removed: %d" % removed)
    log("  weights")
    skin_main(built, main)
    for o, W in pieces + eyewear:
        SKN.write_groups(o, W)
    # join
    counts = sorted(((U.tri_count(o), o.name) for o, _ in pieces + eyewear), reverse=True)
    log("  parts: skin %d; %s" % (U.tri_count(main), ", ".join("%s %d" % (n.replace(spec.name + "_", ""), t) for t, n in counts)))
    main = U.join([main] + [o for o, _ in pieces], spec.name + "_mesh")
    _cleanup(main)
    U.shade_smooth(main)
    for o in [main] + [o for o, _ in eyewear]:
        MO.apply_normals(o)
    built.main = main
    tags = get_tags(main)
    built.painted = getattr(built.head, "painted", False)
    if built.painted:
        # the game draws the face: face coordinates in the UVs, the shapes on the object (glTF extras)
        from . import facepaint as FP
        FP.face_uvs(main, built.head)
        main["face_paint"] = FP.params(spec.face)
    # shape keys (a painted face animates in the shader: none)
    from . import faceshapes as FS
    keys = [] if built.painted else FS.HERO_KEYS if spec.shape_keys == "all" else FS.CROWD_KEYS
    if keys:
        log("  shape keys")
        FS.add_shape_keys(main, built.head, tags, keys)
    built.keys = keys
    # vertex colours
    from . import bake as BK
    log("  AO bake")
    objs = [main] + [o for o, _ in eyewear]
    ao = BK.bake_ao(objs)
    for o in objs:
        grime, alpha = None, None
        if o is main:
            V = U.mesh_verts(o)
            grime = (0.03 + 0.30 * (1 - U.smoothstep(0.0, 0.06, V[:, 2]))).astype(np.float32)
            grime, alpha = skin_tints(built, V, tags == PART["skin"], grime)
        BK.write_colours(o, ao[o.name], grime, alpha=alpha)
    bind(main, arm)
    for o, _ in eyewear:
        bind(o, arm)
    built.eyewear = [o for o, _ in eyewear]
    built.tris = U.tri_count(main) + sum(U.tri_count(o) for o, _ in eyewear)
    log("  assembled %s: %d tris (%.1fs)" % (spec.name, built.tris, time.time() - t0))
    return built


def blush_region(Hh):
    """The painted cheeks: soft ovals on the cheek apples, under the outer half of the eyes."""
    return S.Union([S.Ellipsoid(Hh.P(sx * 0.19, 0.36, -0.12), [Hh.L(0.065), Hh.L(0.10), Hh.L(0.042)]) for sx in (-1, 1)])


def skin_tints(built, V, on_skin, grime):
    """Soft tints in the vertex colours of the skin (ASSET_SPEC.md): B is the amount, A picks
    the colour (1 a cool five o'clock shadow, 0 a warm blush). The shader multiplies the skin by
    it, so stubble and blush fade into the skin instead of ending at a material edge."""
    alpha = np.ones(len(V), np.float32)
    best = np.zeros(len(V), np.float32)
    tints = list(getattr(built.spec, "tints", []))
    if built.spec.face.blush > 0 and not any(t[3] == "blush" for t in tints):
        tints.append((blush_region, built.spec.face.blush, 0.05, "blush"))
    for fn, amount, soft, kind in tints:
        d = S.eval_points(fn(built.head), V)
        w = (amount * U.smoothstep(soft * built.head.hh, -soft * built.head.hh, d)).astype(np.float32)
        w = np.where(on_skin, w, 0.0)
        take = w > best
        best = np.where(take, w, best)
        if kind == "blush":
            alpha = np.where(take, 0.0, alpha).astype(np.float32)
    return np.maximum(grime, best).astype(np.float32), alpha


def lite(spec):
    """Layout, head and hands without meshing (for animation work on a
    cached .blend)."""
    bp, fp = spec.body, spec.face
    fp.hh = bp.H * bp.head_ratio * bp.head_scale
    fp.skin = spec.skin
    L = B.Layout(bp, fp.eye_line)
    Hh = HD.Head(fp, L.head_origin)
    hands = {s: HN.Hand(L, s) for s in ("l", "r")}
    for s in ("l", "r"):
        L.arm_chain(s, hands[s].joints["mcp_Middle"])
    b = Built()
    b.spec, b.layout, b.head, b.hands = spec, L, Hh, hands
    return b
