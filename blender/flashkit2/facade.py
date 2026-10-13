"""Facade system for the buildings.

The building mass is built from per-face grids that share the global z breakpoints (floor lines,
sills, heads), so the vertical corners weld and can be rounded, and AO / grime gradients have vertices
to live on. Openings are extruded into real recesses with softened reveals; the recess back face is the
glazing (``window_*`` panes glow at night in Godot) or a door / shop interior.

Components are authored in a *facade frame*: x = along the face, y = outward from the face plane
(+ toward the street), z up. ``face_frame(b, face, W, D)`` enters that frame for a face of the mass.
"""

import math
from dataclasses import dataclass, field

import bmesh
from mathutils import Matrix, Vector, noise

from .core import MATS, rng
from . import plants

FONT_SANS = "/usr/share/fonts/liberation/LiberationSans-Bold.ttf"
FONT_SERIF = "/usr/share/fonts/liberation/LiberationSerif-Bold.ttf"


@dataclass
class Opening:
    face: str
    a0: float
    a1: float
    z0: float
    z1: float
    depth: float = 0.22
    back: str = "window_warm"         # material of the recess back face (glazing)
    reveal: str = None                # material of the reveal sides (default: wall)
    kind: str = "window"              # window | door | shop | recess
    opts: dict = field(default_factory=dict)


FACES = ("front", "right", "back", "left")


def face_axes(face, W, D):
    """origin, along, outward for a face of a W x D mass centred at the origin."""
    if face == "front":
        return Vector((0, D / 2, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)), W
    if face == "right":
        return Vector((W / 2, 0, 0)), Vector((0, -1, 0)), Vector((1, 0, 0)), D
    if face == "back":
        return Vector((0, -D / 2, 0)), Vector((-1, 0, 0)), Vector((0, -1, 0)), W
    return Vector((-W / 2, 0, 0)), Vector((0, 1, 0)), Vector((-1, 0, 0)), D


class face_frame:
    """Context manager: enter the facade frame of ``face`` (optionally offset)."""

    def __init__(self, b, face, W, D, offset=(0, 0, 0)):
        o, a, d, _ = face_axes(face, W, D)
        m = Matrix.Identity(4)
        m.col[0][:3] = a
        m.col[1][:3] = d
        m.col[2][:3] = Vector((0, 0, 1))
        m.col[3][:3] = o + a * offset[0] + d * offset[1] + Vector((0, 0, offset[2]))
        self.cm = b.at(matrix=m)

    def __enter__(self):
        return self.cm.__enter__()

    def __exit__(self, *a):
        return self.cm.__exit__(*a)


def _fill(cuts, lo, hi, step):
    """Sorted breakpoints between lo and hi including ``cuts``; gaps wider than ``step`` are split evenly."""
    cuts = sorted(set([round(c, 4) for c in cuts if lo - 1e-6 <= c <= hi + 1e-6] + [round(lo, 4), round(hi, 4)]))
    out = [cuts[0]]
    for prev, c in zip(cuts, cuts[1:]):
        gap = c - prev
        if gap < 1e-4:
            continue
        n = int(math.ceil(gap / step - 1e-6))
        for k in range(1, n):
            out.append(prev + gap * k / n)
        out.append(c)
    return sorted(set(round(v, 4) for v in out))


def mass(b, W, D, H, wall, roof, openings=(), z_cuts=(), step=1.2, roof_step=1.1, corner_r=0.08,
         jitter=0.008, seed="m", z0=0.0, reveal_r=0.022, roof_z=None, faces=FACES, top=True, wall_by_face=None,
         side_step=1.8):
    """Walls (with extruded openings) and the roof surface of a W x D x H mass. Returns {opening: back faces}."""
    bm = b.bm
    before = set(bm.verts)
    zs = _fill([z0, H] + [o.z0 for o in openings] + [o.z1 for o in openings] + list(z_cuts), z0, H, step)
    grids = {}
    made = []
    for face in faces:
        o, a_dir, d_dir, Lf = face_axes(face, W, D)
        fo = [op for op in openings if op.face == face]
        as_ = _fill([-Lf / 2, Lf / 2] + [op.a0 for op in fo] + [op.a1 for op in fo], -Lf / 2, Lf / 2,
                    step if face == "front" else side_step)
        rows = []
        for z in zs:
            row = []
            for a in as_:
                p = o + a_dir * a + Vector((0, 0, z))
                if jitter:
                    p = p + d_dir * (jitter * noise.noise(Vector((p.x * 0.45 + 3.1, p.y * 0.45 - 1.7, p.z * 0.3))))
                row.append(bm.verts.new(p))
            rows.append(row)
        cells = {}
        wmat = (wall_by_face or {}).get(face, wall)
        for j in range(len(zs) - 1):
            for i in range(len(as_) - 1):
                f = bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
                f.normal_update()
                if f.normal.dot(d_dir) < 0:
                    f.normal_flip()
                f.material_index = b.mi(wmat)
                f.smooth = True
                cells[(i, j)] = f
        grids[face] = (as_, zs, cells, d_dir)
        made += [v for r in rows for v in r]
    roof_faces = []
    if top:
        rz = H if roof_z is None else roof_z
        nx = max(1, int(math.ceil(W / roof_step)))
        ny = max(1, int(math.ceil(D / roof_step)))
        rows = [[bm.verts.new((-W / 2 + W * i / nx, -D / 2 + D * j / ny, rz)) for i in range(nx + 1)]
                for j in range(ny + 1)]
        for j in range(ny):
            for i in range(nx):
                f = bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
                f.material_index = b.mi(roof)
                f.smooth = True
                roof_faces.append(f)
        made += [v for r in rows for v in r]
    bmesh.ops.remove_doubles(bm, verts=made, dist=1e-3)
    made = [v for v in made if v.is_valid]
    # openings
    backs = {}
    rim_edges = []
    for op in openings:
        as_, zs_, cells, d_dir = grids[op.face]
        sel = []
        for (i, j), f in cells.items():
            if not f.is_valid:
                continue
            ac = (as_[i] + as_[i + 1]) / 2
            zc = (zs_[j] + zs_[j + 1]) / 2
            if op.a0 < ac < op.a1 and op.z0 < zc < op.z1:
                sel.append(f)
        if not sel:
            continue
        boundary = {e for f in sel for e in f.edges if sum(1 for lf in e.link_faces if lf in sel) == 1}
        res = bmesh.ops.extrude_face_region(bm, geom=sel)
        nverts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
        nfaces = [g for g in res["geom"] if isinstance(g, bmesh.types.BMFace)]
        bmesh.ops.translate(bm, vec=-d_dir * op.depth, verts=nverts)
        bmesh.ops.delete(bm, geom=sel, context="FACES_ONLY")
        nset = set(nverts)
        rmat = b.mi(op.reveal or (wall_by_face or {}).get(op.face, wall))
        fmat = b.mi(op.opts["floor"]) if op.opts.get("floor") else rmat
        for v in nverts:
            for f in v.link_faces:
                if f in nfaces:
                    continue
                f.normal_update()
                f.material_index = fmat if f.normal.z > 0.7 else rmat
                f.smooth = True
        for f in nfaces:
            f.material_index = b.mi(op.back)
            f.smooth = True
        deep = op.opts.get("deep")
        if deep:
            res2 = bmesh.ops.extrude_face_region(bm, geom=nfaces)
            nv2 = [g for g in res2["geom"] if isinstance(g, bmesh.types.BMVert)]
            nf2 = [g for g in res2["geom"] if isinstance(g, bmesh.types.BMFace)]
            bmesh.ops.translate(bm, vec=-d_dir * deep, verts=nv2)
            bmesh.ops.delete(bm, geom=nfaces, context="FACES_ONLY")
            iw = b.mi(op.opts.get("interior", op.back))
            ifl = b.mi(op.opts.get("interior_floor", "wood_light"))
            ice = b.mi(op.opts.get("interior_ceiling", op.opts.get("interior", op.back)))
            for v in nv2:
                for f in v.link_faces:
                    if f in nf2:
                        continue
                    f.normal_update()
                    f.material_index = ifl if f.normal.z > 0.7 else (ice if f.normal.z < -0.7 else iw)
                    f.smooth = False
            for f in nf2:
                f.material_index = b.mi(op.back)
            nfaces = nf2
            nverts = nverts + nv2
        backs[id(op)] = nfaces
        if op.opts.get("soft", not op.opts.get("lite") and op.face != "back"):
            rim_edges += [e for e in boundary if e.is_valid]
        made += nverts
    # soften: rounded vertical corners, softened reveals
    if corner_r:
        corner = []
        for e in bm.edges:
            if len(e.link_faces) != 2 or e.verts[0] not in made and e.verts[1] not in made:
                continue
            d = e.verts[1].co - e.verts[0].co
            if abs(d.z) < 0.9 * d.length:
                continue
            n0, n1 = e.link_faces[0].normal, e.link_faces[1].normal
            if abs(n0.dot(n1)) < 0.2 and abs(n0.z) < 0.1 and abs(n1.z) < 0.1:
                # only outer corners of the mass (convex)
                mid = (e.verts[0].co + e.verts[1].co) / 2
                if abs(abs(mid.x) - W / 2) < 0.05 and abs(abs(mid.y) - D / 2) < 0.05:
                    corner.append(e)
        if corner:
            bmesh.ops.bevel(bm, geom=corner, offset=corner_r, offset_type="OFFSET", segments=2, profile=0.5,
                            affect="EDGES", clamp_overlap=True, loop_slide=True)
    rim_edges = [e for e in rim_edges if e.is_valid and len(e.link_faces) == 2]
    if reveal_r and rim_edges:
        bmesh.ops.bevel(bm, geom=rim_edges, offset=reveal_r, offset_type="OFFSET", segments=1, profile=0.5,
                        affect="EDGES", clamp_overlap=True, loop_slide=True)
    allv = [v for v in bm.verts if v not in before]
    for f in {f for v in allv for f in v.link_faces}:
        f.smooth = True
    b.place(allv)
    return backs


# --------------------------------------------------------------------------- #
# Mouldings, parapets
# --------------------------------------------------------------------------- #

PROFILES = {
    # (out, up) points, closed, from the wall bottom going out and up; s = -out in the sweep
    "cornice": [(0.0, 0.0), (0.05, 0.0), (0.06, 0.03), (0.1, 0.05), (0.18, 0.12), (0.24, 0.2), (0.3, 0.22),
                (0.32, 0.26), (0.32, 0.32), (0.0, 0.32)],
    "cornice_big": [(0.0, 0.0), (0.06, 0.0), (0.08, 0.05), (0.14, 0.08), (0.26, 0.2), (0.36, 0.33), (0.44, 0.36),
                    (0.46, 0.42), (0.46, 0.5), (0.0, 0.5)],
    "band": [(0.0, 0.0), (0.04, 0.0), (0.07, 0.03), (0.07, 0.13), (0.04, 0.16), (0.0, 0.16)],
    "thin": [(0.0, 0.0), (0.035, 0.0), (0.05, 0.02), (0.05, 0.07), (0.0, 0.08)],
    "sill": [(0.0, 0.0), (0.09, 0.02), (0.11, 0.05), (0.1, 0.08), (0.0, 0.09)],
    "deco": [(0.0, 0.0), (0.05, 0.0), (0.05, 0.06), (0.1, 0.06), (0.1, 0.14), (0.15, 0.14), (0.15, 0.24),
             (0.0, 0.24)],
}


def moulding(b, path, kind, mat, scale=1.0):
    """Sweep a moulding profile along a path of (x, y, z) frame points (path runs along the wall;
    profile sticks out to the path's right... we pass s = -out so it sticks out of a CCW facade)."""
    prof = [(-o * scale, u * scale) for o, u in PROFILES[kind]]
    return b.sweep(prof, path, mat)


def cornice(b, W, D, z, mat, kind="cornice", ret=0.0, scale=1.0, faces=("front",)):
    """Moulding along the top of the front face (frame: front), returning ``ret`` m onto the sides."""
    hw = W / 2
    path = []
    if ret > 0:
        path.append((-hw, D / 2 - ret, z))
    path += [(-hw, D / 2, z), (hw, D / 2, z)]
    if ret > 0:
        path.append((hw, D / 2 - ret, z))
    # path in building coords; the sweep side vector is tangent x up: for +X it points -Y (into the
    # building), so s = -out gives an outward profile
    return moulding(b, path, kind, mat, scale)


def ring_moulding(b, W, D, z, mat, kind="band", scale=1.0):
    """Moulding all round the mass (closed path, counter-clockwise seen from above)."""
    hw, hd = W / 2, D / 2
    path = [(-hw, -hd, z), (hw, -hd, z), (hw, hd, z), (-hw, hd, z)]
    prof = [(o * scale, u * scale) for o, u in PROFILES[kind]]
    # CCW path: the side vector (tangent x up) points outward
    return b.sweep(prof, path, mat, closed=True)


def parapet(b, W, D, z, h, wall, coping="concrete_coping", t=0.28, front_shape=None, inner=None,
            coping_out=0.06):
    """Parapet walls round the roof edge with a rounded coping. ``front_shape`` = list of (x, top_z)
    breakpoints for a shaped front parapet (steps, pediments)."""
    hw, hd = W / 2, D / 2
    inner = inner or wall
    # back and side walls: plain
    b.span(-hw, hw, -hd, -hd + t, z - 0.05, z + h, wall, bevel=0.03, seg=2, sub=(2.4, 0, 0))
    for sx in (-1, 1):
        x0, x1 = (hw - t, hw) if sx > 0 else (-hw, -hw + t)
        b.span(x0, x1, -hd + t - 0.01, hd - t + 0.01, z - 0.05, z + h, wall, bevel=0.03, seg=2, sub=(0, 2.4, 0))
    # front wall: shaped polygon in (x, z) extruded along y
    if front_shape:
        # split the outline at vertical risers so every piece is a simple (convex-topped) polygon
        runs, cur = [], [front_shape[0]]
        for p in front_shape[1:]:
            if abs(p[0] - cur[-1][0]) < 1e-4:
                runs.append(cur)
                cur = [p]
            else:
                cur.append(p)
        runs.append(cur)
        for run in runs:
            if len(run) < 2:
                continue
            pts = [(run[0][0], z - 0.05), (run[-1][0], z - 0.05)] + [(x, tz) for x, tz in reversed(run)]
            b.ext(pts, hd - t, hd, wall, axis="Y", bevel=0.03, seg=1)
        top = [(x, hd - t / 2, tz) for x, tz in front_shape]
    else:
        b.span(-hw, hw, hd - t, hd, z - 0.05, z + h, wall, bevel=0.03, seg=2, sub=(2.4, 0, 0))
        top = [(-hw, hd - t / 2, z + h), (hw, hd - t / 2, z + h)]
    # coping: rounded cap
    cw = t + 2 * coping_out
    cap = [(-cw / 2, -0.02), (cw / 2, -0.02), (cw / 2 + 0.01, 0.04), (cw / 2 - 0.02, 0.085), (-cw / 2 + 0.02, 0.085),
           (-cw / 2 - 0.01, 0.04)]
    zt = z + h
    # back + sides as one swept path (open at the front corners)
    path = [(-hw + t / 2, hd - t / 2, zt), (-hw + t / 2, -hd + t / 2, zt), (hw - t / 2, -hd + t / 2, zt),
            (hw - t / 2, hd - t / 2, zt)]
    b.sweep(cap, path, coping)
    # front coping follows the shape (vertical risers get their own small caps)
    pts = []
    for p in top:
        pts.append(Vector(p))
    pts[0].x -= coping_out
    pts[-1].x += coping_out
    seg = [pts[0]]
    for p in pts[1:]:
        if abs(p.z - seg[-1].z) > 0.05 and abs(p.x - seg[-1].x) < 0.05:
            # a step: close the run and start a new one
            if len(seg) > 1:
                b.sweep(cap, [tuple(q) for q in seg], coping)
            seg = [p]
        else:
            seg.append(p)
    if len(seg) > 1:
        b.sweep(cap, [tuple(q) for q in seg], coping)


def stepped_shape(W, base, steps):
    """Front parapet top outline: ``steps`` = [(half_width, height_above_base), ...] from outer to inner."""
    hw = W / 2
    pts = [(-hw, base)]
    for w, hgt in steps:
        pts.append((-w, pts[-1][1]))
        pts.append((-w, base + hgt))
    left = pts[:]
    right = [(-x, zz) for x, zz in reversed(left)]
    return left + right


# --------------------------------------------------------------------------- #
# Text
# --------------------------------------------------------------------------- #

def text(b, body, size, depth, mat, at=(0, 0, 0), align="CENTER", font=FONT_SANS, bevel=0.0, face_y=True,
         spacing=1.0, resolution=1):
    """Extruded text mesh. With ``face_y`` the letters stand up in the XZ plane facing +Y (frame space).
    Returns the vertices."""
    import bpy
    import os
    cu = bpy.data.curves.new("_fk2_txt", "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = depth / 2 if depth > 0 else 0.0
    cu.bevel_depth = bevel
    cu.bevel_resolution = 1 if bevel else 0
    # serif glyphs break up (O, U) at resolution 1; they are only used on a few hero signs
    cu.resolution_u = max(resolution, 3) if font == FONT_SERIF else resolution
    cu.align_x = align
    cu.align_y = "CENTER"
    cu.space_character = spacing
    if font and os.path.exists(font):
        f = bpy.data.fonts.get(os.path.basename(font))
        if f is None:
            f = bpy.data.fonts.load(font, check_existing=True)
        cu.font = f
    ob = bpy.data.objects.new("_fk2_txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.evaluated_get(dg).to_mesh()
    tmp = bmesh.new()
    tmp.from_mesh(me)
    ob.evaluated_get(dg).to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    bm = b.bm
    # letters stand up in XZ, reading left to right for a viewer at +Y looking back at the face
    rot = (Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")) if face_y else Matrix.Identity(4)
    m = Matrix.Translation(Vector(at)) @ rot
    vmap = {}
    for v in tmp.verts:
        vmap[v] = bm.verts.new(m @ v.co)
    for f in tmp.faces:
        try:
            bm.faces.new([vmap[v] for v in f.verts])
        except ValueError:
            pass
    tmp.free()
    vs = list(vmap.values())
    faces = list({f for v in vs for f in v.link_faces})
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = b.mi(mat)
        f.smooth = False
    b.place(vs)
    return vs


# --------------------------------------------------------------------------- #
# Windows and doors (facade frame, opening rect a0..a1 x z0..z1, recess depth rd)
# --------------------------------------------------------------------------- #

def window_dressing(b, op, seed, trim, frame="metal_white", style=None):
    """Frame, mullions, sill, head, and some life: curtains, blinds, AC units, flower boxes, shutters,
    a little awning. ``style`` overrides the random choices (dict)."""
    r = rng(seed)
    st = dict(op.opts)
    if style:
        st.update(style)
    a0, a1, z0, z1, rd = op.a0, op.a1, op.z0, op.z1, op.depth
    w, h = a1 - a0, z1 - z0
    ac = (a0 + a1) / 2
    fd0, fd1 = -rd + 0.015, -rd + 0.075        # frame depth range (y)
    fw = 0.055
    if st.get("lite"):
        # upper floors of tall buildings: frame, a transom, a sill, a blind or curtains
        b.span(a0, a1, fd0, fd1, z0, z0 + fw, frame, bevel=0)
        b.span(a0, a1, fd0, fd1, z1 - fw, z1, frame, bevel=0)
        b.span(a0, a0 + fw, fd0, fd1, z0, z1, frame, bevel=0)
        b.span(a1 - fw, a1, fd0, fd1, z0, z1, frame, bevel=0)
        zt = z0 + h * 0.62
        b.span(a0, a1, fd0 + 0.01, fd1 - 0.01, zt - 0.025, zt + 0.025, frame, bevel=0)
        b.span(ac - 0.022, ac + 0.022, fd0 + 0.01, fd1 - 0.01, z0, zt, frame, bevel=0)
        b.span(a0 - 0.08, a1 + 0.08, -0.05, 0.09, z0 - 0.08, z0 + 0.005, trim, bevel=0.02, seg=1)
        life = st.get("life", r.random())
        cz = -rd + 0.008
        if life < 0.4:
            cm = r.choice(("fabric_curtain", "fabric_curtainred", "fabric_curtainblue", "fabric_white"))
            for xa, xb in ((a0 + fw, a0 + fw + w * 0.24), (a1 - fw - w * 0.24, a1 - fw)):
                b.span(xa, xb, cz - 0.004, cz + 0.004, z0 + fw, z1 - fw, cm, bevel=0)
        elif life < 0.7:
            bh = (h - 2 * fw) * r.uniform(0.25, 0.55)
            b.span(a0 + fw, a1 - fw, cz - 0.004, cz + 0.004, z1 - fw - bh, z1 - fw, "fabric_blind", bevel=0)
        elif life > 0.93 and w < 1.6:
            uw = min(0.6, w * 0.5)
            b.span(ac - uw / 2, ac + uw / 2, -rd + 0.05, 0.26, z0 + 0.03, z0 + 0.4, "metal_beige", bevel=0.02, seg=1)
        return
    # frame
    b.span(a0, a1, fd0, fd1, z0, z0 + fw, frame, bevel=0)
    b.span(a0, a1, fd0, fd1, z1 - fw, z1, frame, bevel=0)
    b.span(a0, a0 + fw, fd0, fd1, z0, z1, frame, bevel=0)
    b.span(a1 - fw, a1, fd0, fd1, z0, z1, frame, bevel=0)
    mull = st.get("mullions", "cross" if w > 1.0 else "transom")
    if mull in ("cross", "vertical"):
        b.span(ac - 0.025, ac + 0.025, fd0 + 0.01, fd1 - 0.01, z0, z1, frame, bevel=0)
    if mull in ("cross", "transom"):
        zt = z0 + h * 0.62
        b.span(a0, a1, fd0 + 0.01, fd1 - 0.01, zt - 0.025, zt + 0.025, frame, bevel=0)
    if mull == "grid":
        for k in (1, 2):
            xx = a0 + w * k / 3
            b.span(xx - 0.018, xx + 0.018, fd0 + 0.01, fd1 - 0.01, z0, z1, frame, bevel=0)
        for k in (1, 2, 3):
            zz = z0 + h * k / 4
            b.span(a0, a1, fd0 + 0.01, fd1 - 0.01, zz - 0.018, zz + 0.018, frame, bevel=0)
    # sill and head
    if st.get("sill", True):
        b.span(a0 - 0.09, a1 + 0.09, -0.06, 0.1, z0 - 0.09, z0 + 0.005, trim, bevel=0.025, seg=1)
    head = st.get("head", "flat")
    if head == "flat":
        b.span(a0 - 0.12, a1 + 0.12, -0.04, 0.06, z1 + 0.0, z1 + 0.15, trim, bevel=0.02, seg=1)
    elif head == "keystone":
        b.span(a0 - 0.1, a1 + 0.1, -0.03, 0.045, z1, z1 + 0.12, trim, bevel=0.015, seg=1)
        b.box((0.2, 0.09, 0.26), (ac, 0.0, z1 + 0.1), trim, bevel=0.02, seg=1, taper=(1.3, 1.0))
    elif head == "hood":
        b.span(a0 - 0.16, a1 + 0.16, -0.04, 0.16, z1 + 0.05, z1 + 0.14, trim, bevel=0.03, seg=1)
        for sx in (a0 - 0.1, a1 + 0.1):
            b.box((0.06, 0.12, 0.16), (sx, 0.06, z1 - 0.02), trim, bevel=0)
    if st.get("surround"):
        t = 0.09
        b.span(a0 - t, a0, -0.02, 0.035, z0, z1, trim, bevel=0.012, seg=1)
        b.span(a1, a1 + t, -0.02, 0.035, z0, z1, trim, bevel=0.012, seg=1)
    # curtains / blinds (just in front of the pane, inside the frame)
    life = st.get("life", r.random())
    cz = -rd + 0.008
    if st.get("curtains", life < 0.45):
        cm = st.get("curtain_mat", r.choice(("fabric_curtain", "fabric_curtain", "fabric_curtainred",
                                              "fabric_curtainblue", "fabric_white")))
        cwid = w * r.uniform(0.18, 0.3)
        for sx, xa in ((1, a0 + fw), (-1, a1 - fw)):
            xb = xa + sx * cwid
            vs = b.sheet(lambda u, v, xa=xa, xb=xb: Vector((xa + (xb - xa) * u, cz + 0.01 * math.sin(u * 9.0),
                                                             z0 + fw + (h - 2 * fw) * v)), 3, 1, cm)
    elif st.get("blind", life < 0.65):
        bh = (h - 2 * fw) * r.uniform(0.25, 0.55)
        b.span(a0 + fw, a1 - fw, cz - 0.004, cz + 0.004, z1 - fw - bh, z1 - fw, "fabric_blind", bevel=0)
    # window AC unit sitting in the lower sash
    if st.get("ac", life > 0.9 and w < 1.6 and h > 1.0):
        uw = min(0.62, w * 0.55)
        ux = ac + r.uniform(-0.15, 0.15) * (w - uw)
        b.span(ux - uw / 2, ux + uw / 2, -rd + 0.05, 0.28, z0 + 0.03, z0 + 0.42, "metal_beige", bevel=0.02, seg=1)
        for k in range(5):
            b.span(ux - uw / 2 + 0.05, ux + uw / 2 - 0.05, 0.28, 0.29, z0 + 0.08 + k * 0.06, z0 + 0.1 + k * 0.06,
                   "metal_galvdark", bevel=0)
    # flower box under the sill
    if st.get("flowers", 0.62 < life < 0.8):
        fb = st.get("box_mat", r.choice(("wood_planter", "metal_dark", "plastic_cream")))
        b.span(a0 + 0.02, a1 - 0.02, 0.1, 0.34, z0 - 0.33, z0 - 0.09, fb, bevel=0.02, seg=1)
        # one lumpy cushion of leaves along the box, flowers dotted on top
        vs = b.blob((ac, 0.22, z0 - 0.08), 0.17, "foliage_shrub", seed=f"{seed}fb", subdiv=1, amp=0.3, freq=3.0,
                    scale=((w - 0.1) / 0.34, 0.85, 0.7))
        b.sway(vs, lambda co: 0.3)
        bloom = st.get("bloom", r.choice(("foliage_flowerred", "foliage_bougpink", "foliage_floweryellow",
                                          "foliage_flowerwhite")))
        for k in range(max(3, int(w / 0.22))):
            xx = a0 + 0.1 + (w - 0.2) * (k + r.uniform(0.2, 0.8)) / max(3, int(w / 0.22))
            b.blob((xx, 0.22 + r.uniform(-0.08, 0.08), z0 + 0.0 + r.uniform(-0.03, 0.04)), r.uniform(0.045, 0.065),
                   bloom, seed=f"{seed}fl{k}", subdiv=0, amp=0.25)
    # shutters
    if st.get("shutters"):
        sm = st["shutters"]
        sw = w * 0.5
        for sx in (-1, 1):
            xc = (a0 - sw / 2 - 0.06) if sx < 0 else (a1 + sw / 2 + 0.06)
            b.box((sw, 0.04, h + 0.04), (xc, 0.03, (z0 + z1) / 2), sm, bevel=0.012, seg=1)
            for k in range(int(h / 0.12)):
                b.box((sw - 0.08, 0.02, 0.03), (xc, 0.06, z0 + 0.1 + k * 0.12), sm, bevel=0, rot=(0.5, 0, 0))
    # small fabric awning over the window
    if st.get("awning"):
        mats = st["awning"]
        awning(b, a0 - 0.1, a1 + 0.1, z1 + 0.3, 0.6, 0.45, mats, f"{seed}aw", valance=0.16, scallop=0.22,
               arms=False, stripe_w=0.22)


def door_unit(b, op, seed, leaf="wood_door", frame="metal_dark", glass="window_shop", double=False, transom=True,
              handle="brass_polished", step_mat="concrete_step"):
    """Door in a recess: frame, leaf (or two) with glass panes, kick plates, handles, a step."""
    a0, a1, z0, z1, rd = op.a0, op.a1, op.z0, op.z1, op.depth
    w = a1 - a0
    ac = (a0 + a1) / 2
    d0, d1 = -rd + 0.01, -rd + 0.09
    b.span(a0, a1, d0, d1 + 0.02, z0, z0 + 0.06, frame, bevel=0)
    b.span(a0, a1, d0, d1 + 0.02, z1 - 0.08, z1, frame, bevel=0)
    b.span(a0, a0 + 0.08, d0, d1 + 0.02, z0, z1, frame, bevel=0.01, seg=1)
    b.span(a1 - 0.08, a1, d0, d1 + 0.02, z0, z1, frame, bevel=0.01, seg=1)
    ztop = z1 - 0.08
    if transom:
        zt = z1 - 0.55
        b.span(a0, a1, d0, d1 + 0.02, zt - 0.04, zt + 0.04, frame, bevel=0)
        ztop = zt - 0.04
    leaves = [(a0 + 0.08, a1 - 0.08)] if not double else [(a0 + 0.08, ac - 0.005), (ac + 0.005, a1 - 0.08)]
    for i, (la, lb) in enumerate(leaves):
        lw = lb - la
        b.span(la, lb, d0 + 0.02, d1 - 0.005, z0 + 0.06, ztop, leaf, bevel=0.012, seg=1)
        # glass panel set into the leaf
        b.span(la + 0.12, lb - 0.12, d1 - 0.004, d1, z0 + 0.45, ztop - 0.15, glass, bevel=0)
        b.span(la + 0.06, lb - 0.06, d1 - 0.004, d1 + 0.004, z0 + 0.1, z0 + 0.35, handle if leaf.startswith("gold")
               else leaf, bevel=0.005, seg=1)
        hx = lb - 0.1 if (i == 0 and not double) or (double and i == 0) else la + 0.1
        if double:
            hx = lb - 0.07 if i == 0 else la + 0.07
        b.cyl(0.018, 0.55, (hx, d1 + 0.05, z0 + 0.75), handle, n=8, bevel=0.006, seg=1)
        for zz in (z0 + 0.8, z0 + 1.25):
            b.box((0.025, 0.05, 0.025), (hx, d1 + 0.025, zz), handle, bevel=0)
    # step
    if step_mat:
        b.span(a0 - 0.15, a1 + 0.15, -rd, 0.3, -0.02, z0, step_mat, bevel=0.02, seg=2)


def shopfront(b, op, seed, frame="metal_dark", bulkhead="stucco_trimcream", glass=None, mullions=2,
              transom=True, door_at=None, door_w=1.2, door_leaf="wood_door", door_glass="window_shop", double=False,
              handle="brass_polished", bulk_h=0.5, display=None):
    """Glazing set into a shop opening: bulkhead, mullions, transom bar, optional door bay, display props."""
    a0, a1, z0, z1, rd = op.a0, op.a1, op.z0, op.z1, op.depth
    d0, d1 = -rd + 0.01, -rd + 0.1
    bays = [(a0, a1)]
    if door_at is not None:
        da, db = door_at - door_w / 2, door_at + door_w / 2
        bays = [bb for bb in ((a0, da), (db, a1)) if bb[1] - bb[0] > 0.3]
        dop = Opening(op.face, da, db, z0, z1, depth=rd, kind="door")
        door_unit(b, dop, seed + "d", leaf=door_leaf, frame=frame, glass=door_glass, double=double, handle=handle,
                  transom=transom, step_mat=None)
    zt = z1 - 0.55 if transom else z1
    for (ba, bb) in bays:
        w = bb - ba
        b.span(ba, bb, d0 - 0.005, d1 + 0.04, z0, z0 + bulk_h, bulkhead, bevel=0.02, seg=1)
        b.span(ba + 0.06, bb - 0.06, d1 + 0.04, d1 + 0.055, z0 + 0.08, z0 + bulk_h - 0.08, bulkhead, bevel=0.01, seg=1)
        b.span(ba, bb, d0, d1, z0 + bulk_h, z0 + bulk_h + 0.06, frame, bevel=0)
        b.span(ba, bb, d0, d1, z1 - 0.07, z1, frame, bevel=0)
        b.span(ba, ba + 0.07, d0, d1, z0, z1, frame, bevel=0)
        b.span(bb - 0.07, bb, d0, d1, z0, z1, frame, bevel=0)
        if transom:
            b.span(ba, bb, d0, d1, zt - 0.04, zt + 0.04, frame, bevel=0)
            for k in range(1, int(w / 0.6)):
                xx = ba + w * k / int(w / 0.6)
                b.span(xx - 0.02, xx + 0.02, d0, d1 - 0.02, zt, z1, frame, bevel=0)
        n = max(1, int(round(w / 1.6))) if mullions else 1
        for k in range(1, n):
            xx = ba + w * k / n
            b.span(xx - 0.035, xx + 0.035, d0, d1, z0 + bulk_h, z1, frame, bevel=0)
    if display:
        display(b, a0, a1, z0 + bulk_h, -rd)


def awning(b, a0, a1, z_top, depth, drop, mats, seed, valance=0.26, scallop=0.3, stripe_w=0.32, sag=0.035,
           arms=True, frame="metal_dark", y0=0.0, sides=True):
    """Fabric awning hung from the wall at z_top, sloping out ``depth`` and down ``drop``; stripes cycle
    through ``mats``; the cloth sags between frame ribs; a scalloped valance hangs at the front edge."""
    n = max(1, int(round((a1 - a0) / stripe_w)))
    sw = (a1 - a0) / n
    rib = max(1, int(round((a1 - a0) / 1.2)))
    rib_w = (a1 - a0) / rib

    def surf(x, u):
        # u: 0 at the wall, 1 at the front edge
        t = (x - a0) / rib_w
        between = math.sin(math.pi * (t - math.floor(t)))
        s = sag * between * math.sin(math.pi * u) * 1.0
        return Vector((x, y0 + depth * u, z_top - drop * u - s - 0.02 * math.sin(math.pi * u)))

    for i in range(n):
        xa, xb = a0 + i * sw, a0 + (i + 1) * sw
        m = mats[i % len(mats)]
        vs = b.sheet(lambda u, v, xa=xa, xb=xb: surf(xa + (xb - xa) * u, v), 2, 5, m)
        # valance with scallops
        def val(u, v, xa=xa, xb=xb):
            x = xa + (xb - xa) * u
            p = surf(x, 1.0)
            sc = 0.06 * abs(math.sin(math.pi * (x - a0) / scallop)) if scallop else 0.0
            return Vector((x, p.y + 0.005, p.z - (valance - 0.06 + sc) * v))
        b.sheet(val, 4 if scallop else 1, 1, m)
    if sides:
        zb = z_top - drop - valance + 0.06
        for xx in (a0, a1):
            def cheek(u, v, xx=xx):
                p = surf(xx, u)
                return Vector((xx, p.y, p.z + (zb - p.z) * v * u))
            b.sheet(cheek, 3, 1, mats[0])
    # frame: front bar, wall bar and diagonal arms
    pf = [surf(a0, 1.0) + Vector((0, -0.01, -0.01)), surf(a1, 1.0) + Vector((0, -0.01, -0.01))]
    b.tube([tuple(pf[0]), tuple(pf[1])], 0.018, frame, sides=6)
    b.tube([(a0, y0 + 0.03, z_top + 0.02), (a1, y0 + 0.03, z_top + 0.02)], 0.022, frame, sides=6)
    if arms:
        for k in range(rib + 1):
            x = a0 + k * rib_w
            p = surf(x, 1.0)
            b.tube([(x, y0 + 0.02, z_top - drop * 1.6 - 0.2), (x, p.y - 0.02, p.z - 0.02)], 0.014, frame, sides=6)


def sign_board(b, a, z, w, h, words, board="paint_white", letters="metal_black", depth=0.12, font=FONT_SANS,
               frame=None, letter_depth=0.04, size=None, y=0.0, lamp=None):
    """Rectangular board on the wall with raised letters."""
    b.box((w, depth, h), (a, y + depth / 2, z), board, bevel=min(0.03, h * 0.15), seg=2)
    if frame:
        b.box((w + 0.08, depth * 0.8, h + 0.08), (a, y + depth * 0.4, z), frame, bevel=0.03, seg=2)
    sz = size or h * 0.62
    # flat letters a hair in front of the board (extruded letters triple the triangle count)
    text(b, words, sz, 0.0, letters, at=(a, y + depth + 0.006, z - sz * 0.05), font=font)
    if lamp:
        for k in range(max(2, int(w / 1.5))):
            xx = a - w / 2 + w * (k + 0.5) / max(2, int(w / 1.5))
            b.tube([(xx, y + 0.02, z + h / 2 + 0.05), (xx, y + 0.35, z + h / 2 + 0.25), (xx, y + 0.45, z + h / 2 + 0.2)],
                   0.015, lamp, sides=6)
            b.cyl(0.07, 0.08, (xx, y + 0.45, z + h / 2 + 0.12), lamp, n=10, r2=0.04, bevel=0.01, seg=1)


def wall_lamp(b, a, z, mat="brass_polished", glass="neon_bulb", style="lantern"):
    """Sconce on the wall (frame space)."""
    b.box((0.14, 0.04, 0.22), (a, 0.02, z), mat, bevel=0.015, seg=1)
    b.tube([(a, 0.03, z), (a, 0.18, z + 0.02)], 0.015, mat, sides=6)
    if style == "lantern":
        b.cyl(0.08, 0.04, (a, 0.2, z - 0.1), mat, n=6, bevel=0)
        b.cyl(0.065, 0.2, (a, 0.2, z - 0.06), "neon_bulb", n=6, r2=0.075, bevel=0)
        b.cyl(0.09, 0.07, (a, 0.2, z + 0.14), mat, n=6, r2=0.02, bevel=0)
    else:
        b.cyl(0.11, 0.12, (a, 0.22, z - 0.02), mat, n=8, r2=0.05, bevel=0)
        b.cyl(0.09, 0.02, (a, 0.22, z - 0.03), "neon_bulb", n=8, bevel=0)


def drainpipe(b, a, z0, z1, mat="metal_galv", y=0.07):
    b.cyl(0.05, z1 - z0, (a, y, z0), mat, n=8, bevel=0.0)
    b.cyl(0.07, 0.25, (a, y, z0), mat, n=8, r2=0.05, bevel=0.0)
    for zz in range(int(z0) + 1, int(z1), 2):
        b.box((0.14, 0.09, 0.04), (a, y - 0.02, zz), mat, bevel=0.0)
    b.box((0.18, 0.2, 0.22), (a, y + 0.02, z1 - 0.1), mat, bevel=0.02, seg=1, taper=(1.3, 1.3))
    b.cyl(0.07, 0.12, (a, y + 0.1, z0 + 0.02), mat, n=8, axis="Y", bevel=0.0)


def balcony(b, a, z, w, depth, slab="stucco_trimwhite", rail="metal_black", style="bars", plants_mat=None, seed="b"):
    """Balcony slab with a rounded edge and a railing (frame space; z = slab top)."""
    r = rng(seed)
    b.box((w, depth + 0.05, 0.16), (a, depth / 2 - 0.025, z - 0.08), slab, bevel=0.05, seg=2)
    for sx in (-1, 1):
        b.box((0.12, 0.25, 0.2), (a + sx * (w / 2 - 0.25), 0.1, z - 0.24), slab, bevel=0.03, seg=1, taper=(1, 0.4))
    hr = 1.0
    zt = z + hr
    yr = depth - 0.06
    path = [(a - w / 2 + 0.06, 0.0, zt), (a - w / 2 + 0.06, yr, zt), (a + w / 2 - 0.06, yr, zt),
            (a + w / 2 - 0.06, 0.0, zt)]
    b.tube(path, 0.025, rail, sides=5, cap=True)
    b.tube([(p[0], p[1], z + 0.12) for p in path], 0.016, rail, sides=4)
    if style == "bars":
        n = int((w - 0.12) / 0.18)
        for k in range(n + 1):
            xx = a - w / 2 + 0.06 + (w - 0.12) * k / n
            b.cyl(0.012, hr, (xx, yr, z), rail, n=4, bevel=0, cap=False)
        for sx in (-1, 1):
            for k in range(1, int(yr / 0.18) + 1):
                b.cyl(0.012, hr, (a + sx * (w / 2 - 0.06), yr - k * 0.18, z), rail, n=4, bevel=0, cap=False)
    elif style == "glass":
        b.span(a - w / 2 + 0.07, a + w / 2 - 0.07, yr - 0.01, yr + 0.01, z + 0.1, zt - 0.05, "glass_shop", bevel=0)
    if plants_mat:
        for k in range(1):
            px = a + r.uniform(-w / 2 + 0.3, w / 2 - 0.3)
            b.cyl(0.14, 0.28, (px, yr - 0.2, z), "brick_terracotta", n=10, r2=0.17, bevel=0.015, seg=1)
            plants.puff_bush(b, (px, yr - 0.2, z + 0.26), 0.22, 0.32, f"{seed}p{k}", greens="shrub",
                             flowers=plants_mat, n=2, flower_n=4)


def bougainvillea(b, a0, a1, z_top, z_bot, seed, y=0.08, density=1.0, spill=0.0):
    """Cascade of magenta bracts and leaves hanging down a wall from z_top (frame space)."""
    r = rng(seed)
    w = a1 - a0
    hgt = z_top - z_bot
    mass_pts = []
    # top band of foliage along the support
    n_top = max(2, int(w / 0.55))
    for i in range(n_top):
        x = a0 + w * (i + r.uniform(0.2, 0.8)) / n_top
        rad = r.uniform(0.32, 0.42)
        c = Vector((x, y + rad * 0.55 + spill, z_top - r.uniform(0.0, 0.2)))
        vs = b.blob(tuple(c), rad, r.choice(("foliage_bougleaf", "foliage_bougainvillea", "foliage_shrubdark")),
                    seed=f"{seed}t{i}", subdiv=1, amp=0.32, freq=3.0, scale=(1.25, 0.75, 0.9))
        b.sway(vs, lambda co: 0.4)
        mass_pts.append((c, rad))
    # the mass hangs in a few rounded lobes, deeper toward the middle of the run
    n_lobes = max(1, int(round(w / 0.85 * density)))
    for k in range(n_lobes):
        x = a0 + w * (k + r.uniform(0.3, 0.7)) / n_lobes
        mid = 1.0 - abs((x - a0) / w - 0.5) * 1.2
        L = hgt * r.uniform(0.45, 1.0) * (0.55 + 0.45 * mid)
        n = max(1, int(L / 0.55))
        for j in range(1, n + 1):
            t = j / n
            rad = (0.4 - 0.2 * t) * r.uniform(0.85, 1.15)
            c = Vector((x + math.sin(t * 2.2 + k) * 0.12, y + rad * 0.6 + spill * (1 - t) + 0.05 * math.sin(math.pi * t),
                        z_top - 0.1 - t * L))
            m = "foliage_bougainvillea" if r.random() < 0.5 else r.choice(("foliage_bougleaf", "foliage_shrubdark"))
            vs = b.blob(tuple(c), rad, m, seed=f"{seed}l{k}_{j}", subdiv=1, amp=0.32, freq=3.0,
                        scale=(1.15, 0.7, 1.05))
            b.sway(vs, lambda co, t=t: 0.4 + 0.6 * t)
            mass_pts.append((c, rad))
    # bract clusters scattered over the outer surface of the mass
    nf = int(len(mass_pts) * 4.5 * density)
    for i in range(nf):
        c, rad = mass_pts[r.randrange(len(mass_pts))]
        a = r.uniform(-math.pi, math.pi)
        el = r.uniform(-0.9, 1.2)
        d = Vector((math.cos(a) * math.cos(el) * 1.15, abs(math.sin(a)) * math.cos(el) * 0.7 + 0.25, math.sin(el)))
        d.normalize()
        p = c + Vector((d.x * rad * 1.1, d.y * rad * 0.75, d.z * rad * 0.95))
        mat = "foliage_bougainvillea" if r.random() < 0.65 else "foliage_bougpink"
        vs = b.blob(tuple(p), r.uniform(0.11, 0.18), mat, seed=f"{seed}f{i}", subdiv=0, amp=0.35, freq=3.0)
        b.sway(vs, lambda co: 0.7)


# --------------------------------------------------------------------------- #
# Shop interiors (frame space; the interior runs from y = y0 back to y0 - depth)
# --------------------------------------------------------------------------- #

def pendant(b, x, y, z, drop=0.6, shade="metal_black"):
    b.cyl(0.006, drop, (x, y, z - drop), "rubber_black", n=4, bevel=0)
    b.cyl(0.16, 0.18, (x, y, z - drop - 0.16), shade, n=10, r2=0.04, bevel=0.01, seg=1)
    b.ellipsoid(0.06, (x, y, z - drop - 0.14), "neon_bulb", n=6, rings=4)


def display_cafe(depth):
    def fn(b, a0, a1, z, y0):
        yb = y0 - depth
        w = a1 - a0
        # counter along the back with a pastry case and an espresso machine
        b.span(a0 + 0.2, a1 - 0.2, yb + 0.25, yb + 0.85, z, z + 1.0, "wood_dark", bevel=0.02, seg=1)
        b.span(a0 + 0.15, a1 - 0.15, yb + 0.2, yb + 0.9, z + 1.0, z + 1.06, "terrazzo_cream", bevel=0.015, seg=1)
        b.span(a0 + 0.4, a0 + 0.4 + w * 0.4, yb + 0.35, yb + 0.85, z + 1.06, z + 1.45, "glass_shop", bevel=0.01, seg=1)
        for k in range(5):
            b.cyl(0.07, 0.08, (a0 + 0.55 + k * w * 0.075, yb + 0.6, z + 1.1), r_choice(k), n=8, bevel=0)
        b.span(a1 - 1.2, a1 - 0.6, yb + 0.35, yb + 0.75, z + 1.06, z + 1.5, "chrome_bright", bevel=0.02, seg=1)
        for k in range(3):
            b.cyl(0.04, 0.08, (a1 - 1.05 + k * 0.15, yb + 0.6, z + 1.5), "plastic_white", n=6, bevel=0)
        # shelves with jars and cups on the back wall
        for k, zz in enumerate((z + 1.75, z + 2.2)):
            b.span(a0 + 0.3, a1 - 0.3, yb + 0.02, yb + 0.25, zz, zz + 0.04, "wood_light", bevel=0)
            for i in range(int((w - 0.8) / 0.22)):
                b.cyl(0.05, 0.16, (a0 + 0.45 + i * 0.22, yb + 0.13, zz + 0.04),
                      ("plastic_white", "brick_terracotta", "glass_shop", "plastic_mustard")[(i + k) % 4], n=6,
                      bevel=0)
        b.span(a0 + w * 0.55, a0 + w * 0.85, yb + 0.005, yb + 0.03, z + 2.5, z + 3.0, "metal_black", bevel=0)
        for k in range(4):
            b.span(a0 + w * 0.58, a0 + w * (0.8 - 0.04 * (k % 2)), yb + 0.03, yb + 0.035, z + 2.88 - k * 0.1,
                   z + 2.9 - k * 0.1, "paint_white", bevel=0)
        for k in range(3):
            pendant(b, a0 + w * (k + 0.5) / 3, y0 - depth * 0.45, z + 3.1, drop=0.55)
        # a little table just inside the window
        b.cyl(0.3, 0.04, (a0 + 0.8, y0 - 0.45, z + 0.72), "terrazzo_cream", n=12, bevel=0.01, seg=1)
        b.cyl(0.03, 0.72, (a0 + 0.8, y0 - 0.45, z), "metal_black", n=6, bevel=0)
    return fn


def r_choice(k):
    return ("plastic_pink", "plastic_cream", "plastic_brown", "plastic_mustard", "plastic_pink")[k % 5]


def dress_form(b, x, y, z, fabric, h=1.75, stand="gold_trim"):
    b.cyl(0.22, 0.04, (x, y, z), stand, n=10, bevel=0)
    b.cyl(0.02, h * 0.45, (x, y, z), stand, n=6, bevel=0)
    zz = z + h * 0.42
    b.lathe([(0.0, 0.0), (0.32, 0.0), (0.26, 0.3), (0.16, 0.55), (0.2, 0.78), (0.17, 0.9), (0.0, 1.0)],
            (x, y, zz), fabric, n=10, scale_xy=(1.0, 0.75))
    b.cyl(0.035, 0.12, (x, y, zz + 1.0), stand, n=6, bevel=0)
    b.ellipsoid(0.05, (x, y, zz + 1.13), stand, n=6, rings=4)


def display_boutique(depth, fabrics=("fabric_pink", "fabric_black", "fabric_cream")):
    def fn(b, a0, a1, z, y0):
        yb = y0 - depth
        w = a1 - a0
        n = len(fabrics)
        for i, fab in enumerate(fabrics):
            dress_form(b, a0 + w * (i + 0.5) / n, y0 - depth * (0.45 + 0.15 * (i % 2)), z, fab)
        # plinth with handbags, a mirror, a chandelier
        b.span(a0 + w * 0.35, a0 + w * 0.65, yb + 0.1, yb + 0.6, z, z + 0.7, "terrazzo_cream", bevel=0.02, seg=1)
        for k, m in enumerate(("leather_red", "leather_black", "leather_tan")):
            b.box((0.28, 0.12, 0.22), (a0 + w * 0.4 + k * w * 0.1, yb + 0.35, z + 0.81), m, bevel=0.03, seg=1)
        b.span(a0 + 0.3, a0 + 0.9, yb + 0.005, yb + 0.03, z + 0.4, z + 2.4, "chrome_bright", bevel=0.01, seg=1)
        b.span(a0 + 0.26, a0 + 0.94, yb + 0.0, yb + 0.02, z + 0.36, z + 2.44, "gold_trim", bevel=0.01, seg=1)
        cx = (a0 + a1) / 2
        cz = z + 2.75
        b.cyl(0.006, 0.4, (cx, y0 - depth * 0.5, cz + 0.2), "gold_trim", n=4, bevel=0)
        b.ring(0.26, 0.3, -0.015, 0.015, (cx, y0 - depth * 0.5, cz + 0.05), "gold_trim", n=14)
        for k in range(6):
            a = k * math.pi / 3
            b.ellipsoid(0.04, (cx + math.cos(a) * 0.28, y0 - depth * 0.5 + math.sin(a) * 0.28, cz + 0.1), "neon_bulb",
                        n=6, rings=4)
            b.ellipsoid(0.025, (cx + math.cos(a) * 0.2, y0 - depth * 0.5 + math.sin(a) * 0.2, cz - 0.1), "glass_shop",
                        n=5, rings=3, scale=(1, 1, 2))
    return fn


def display_shelves(depth, colours=("plastic_red", "plastic_teal", "plastic_mustard", "plastic_pink", "plastic_navy",
                                    "plastic_cream")):
    def fn(b, a0, a1, z, y0):
        yb = y0 - depth
        w = a1 - a0
        for k, zz in enumerate((z + 0.6, z + 1.2, z + 1.8)):
            b.span(a0 + 0.2, a1 - 0.2, yb + 0.02, yb + 0.4, zz, zz + 0.04, "wood_light", bevel=0)
            for i in range(int((w - 0.5) / 0.3)):
                hh = 0.2 + 0.15 * ((i * 7 + k * 3) % 3) / 2
                b.box((0.22, 0.25, hh), (a0 + 0.38 + i * 0.3, yb + 0.22, zz + 0.04 + hh / 2),
                      colours[(i + k * 2) % len(colours)], bevel=0)
        for k in range(max(1, int(w / 1.6))):
            pendant(b, a0 + w * (k + 0.5) / max(1, int(w / 1.6)), y0 - depth * 0.5, z + 3.0, drop=0.5)
    return fn
