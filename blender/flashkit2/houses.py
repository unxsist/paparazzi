"""Houses for the residential districts (the Basin and the Valley): detached family houses that the game
sets back in their yards. Front facade along X facing +Y (the street), origin at the ground centre of the
footprint, ground z = 0. Each model is only the house and what is attached to it (porch, steps, chimney,
the AC pad and bins against a wall); the game lays out the yard, the path and the driveway.

The high camera reads the roof first, so the roofs are built course by course: wood shakes and asphalt
shingles as rows of chunky wedges with random lengths, thicknesses and shades (their butts catch the
light and the AO bake darkens the crevice under each row), barrel clay tiles as tapered half-rounds in
mottled terracotta over darker pans, ridge and hip caps, fascia boards, bargeboards, gutters and
downspouts, chimneys of brick courses, vents, a dish, a skylight or solar panels.

Roof planes are authored in a plane frame: u along the eave, s up the slope, n out of the roof; plan
polygons are given as (u, v) with v the horizontal distance in from the wall line (negative under the
overhang). Planes of different roofs may run through each other: what ends up inside a roof or a wall
is hidden, so valleys come out of the intersection by themselves.
"""

import math

from mathutils import Matrix, Vector

from .core import _m, rng
from . import facade as F
from . import facade3 as G
from . import plants
from . import roofs as R

# --------------------------------------------------------------------------- #
# Materials (new colours on existing surfaces)
# --------------------------------------------------------------------------- #

# Craftsman bungalow
_m("wood_sage", "#94a273", 0.72)          # lap siding
_m("wood_sagedeep", "#71825a", 0.78)      # gable shingles
_m("wood_cream", "#efe3c3", 0.6)          # trim
_m("wood_rust", "#93432b", 0.55)          # sashes
_m("wood_porchgrey", "#8f8c82", 0.75)     # painted porch boards
_m("wood_shake1", "#87644d", 0.88)        # roof shakes
_m("wood_shake2", "#745645", 0.88)
_m("wood_shake3", "#977659", 0.88)
_m("wood_shake4", "#84776a", 0.9)         # a weathered grey one now and then
_m("brick_clinker", "#8a4838", 0.9)
_m("brick_clinker2", "#7d4134", 0.9)
_m("brick_clinker3", "#93503e", 0.9)
_m("brick_stone", "#a4977f", 0.92)        # fieldstone
_m("brick_stone2", "#8a7d6b", 0.92)
_m("brick_stone3", "#b6a88f", 0.92)
_m("stucco_found", "#9f978a", 0.9)        # painted foundation
# Spanish revival
_m("stucco_spanish", "#f3e8d4", 0.88)
_m("brick_clay1", "#c8653f", 0.72)        # barrel tiles, mottled
_m("brick_clay2", "#b3533a", 0.72)
_m("brick_clay3", "#d67d4d", 0.72)
_m("brick_clay4", "#a7472f", 0.72)
_m("brick_clay5", "#c97a55", 0.72)
_m("brick_claypan", "#9b4a34", 0.8)       # the pans between the caps
_m("brick_saltillo", "#c27a55", 0.75)     # entry floor pavers
_m("wood_beam", "#5c3b28", 0.7)           # dark stained beams, rafter tails, doors
# Mid-century ranch
_m("stucco_ranch", "#ecdfc4", 0.88)
_m("stucco_breeze", "#f2ebdc", 0.85)      # breeze blocks
_m("wood_teal", "#3e8f8a", 0.65)          # already a teal; the batten accent
_m("wood_batten", "#3f8a86", 0.65)
_m("lacquer_orange", "#e2652b", 0.12)     # the bold front door
_m("roof_ash1", "#a19b93", 0.9)           # light grey shingles
_m("roof_ash2", "#8f8a84", 0.9)
_m("roof_ash3", "#b2aca2", 0.9)
_m("roof_ash4", "#9a8f84", 0.9)
_m("brick_roman", "#b9765a", 0.85)        # long thin roman brick
_m("brick_roman2", "#a7644b", 0.85)
_m("glass_solar", "#1f2c48", 0.06)
_m("concrete_slab", "#cfc7b8", 0.85)
# Two-storey colonial
_m("wood_butter", "#f0dfa6", 0.68)        # siding
_m("wood_trimwhite", "#f6f2e8", 0.55)
_m("roof_char1", "#605d5a", 0.88)         # charcoal shingles
_m("roof_char2", "#555250", 0.88)
_m("roof_char3", "#6b6560", 0.88)
_m("roof_char4", "#5b6366", 0.88)
_m("lacquer_shutter", "#2f4f43", 0.15)

TRIM = "wood_cream"

# --------------------------------------------------------------------------- #
# Small geometry helpers
# --------------------------------------------------------------------------- #


def frame_matrix(X, Y, Z, O):
    M = Matrix.Identity(4)
    M.col[0][:3] = Vector(X)
    M.col[1][:3] = Vector(Y)
    M.col[2][:3] = Vector(Z)
    M.col[3][:3] = Vector(O)
    return M


def _range_at(poly, coord, axis):
    """Interval cut from a convex polygon [(u, s)] by the line ``axis`` = coord (axis 1: s = coord gives the
    u interval; axis 0: u = coord gives the s interval)."""
    other = 1 - axis
    vals = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        a, c = p[axis], q[axis]
        if abs(c - a) < 1e-9:
            if abs(a - coord) < 1e-9:
                vals += [p[other], q[other]]
            continue
        t = (coord - a) / (c - a)
        if -1e-9 <= t <= 1 + 1e-9:
            vals.append(p[other] + (q[other] - p[other]) * t)
    if len(vals) < 2:
        return None
    return min(vals), max(vals)


def _ccw(poly):
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1]))
    return poly if area > 0 else list(reversed(poly))


def _wedge(b, ua0, ub0, ua1, ub1, s0, s1, t, mat, d=0.004):
    """A course piece lying on the local XY plane: butt edge at y = s0 (thickness t), thinning to d at y = s1;
    x runs from ua..ub (ends may slant: ua0/ub0 at s0, ua1/ub1 at s1). Open underneath."""
    bm = b.bm
    A0 = bm.verts.new((ua0, s0, 0.0))
    B0 = bm.verts.new((ub0, s0, 0.0))
    A0t = bm.verts.new((ua0, s0, t))
    B0t = bm.verts.new((ub0, s0, t))
    A1t = bm.verts.new((ua1, s1, d))
    B1t = bm.verts.new((ub1, s1, d))
    bm.faces.new((A0, B0, B0t, A0t))
    bm.faces.new((A0t, B0t, B1t, A1t))
    bm.faces.new((A0, A0t, A1t))
    bm.faces.new((B0, B1t, B0t))
    return b._finish([A0, B0, A0t, B0t, A1t, B1t], mat, smooth=False)


def _strip(b, x0, x1, prof0, prof1, mat, butt=True, end=False, smooth=True):
    """A tapered profile strip along local X (profiles [(y, z)] ordered by increasing y, open underneath)."""
    bm = b.bm
    A = [bm.verts.new((x0, y, z)) for y, z in prof0]
    B = [bm.verts.new((x1, y, z)) for y, z in prof1]
    for i in range(len(A) - 1):
        bm.faces.new((A[i], B[i], B[i + 1], A[i + 1]))
    if butt:
        bm.faces.new(A)
    if end:
        bm.faces.new(list(reversed(B)))
    return b._finish(A + B, mat, smooth=smooth)


def _pick(r, mats, weights=None):
    if weights:
        x = r.random() * sum(weights)
        for m, w in zip(mats, weights):
            x -= w
            if x <= 0:
                return m
    return r.choice(mats)


# --------------------------------------------------------------------------- #
# Roof planes
# --------------------------------------------------------------------------- #

class Plane:
    """A roof plane rising from a wall line. ``wall_pt``: a point on the wall line at the wall-top height;
    ``d``: the horizontal direction in from that wall (toward the ridge). The deck's underside meets the
    wall top at the wall line; n = 0 is the deck's top surface."""

    def __init__(self, wall_pt, d, pitch, thick=0.15):
        self.d = Vector((d[0], d[1], 0.0)).normalized()
        self.a = Vector((self.d.y, -self.d.x, 0.0))
        self.p = pitch
        self.c, self.s = math.cos(pitch), math.sin(pitch)
        self.t = math.tan(pitch)
        self.sd = self.d * self.c + Vector((0, 0, self.s))
        self.n = self.a.cross(self.sd)
        self.thick = thick
        self.wall = Vector(wall_pt)
        self.O = self.wall + self.n * thick
        self.M = frame_matrix(self.a, self.sd, self.n, self.O)

    def s_of(self, v):
        return (v + self.thick * self.s) / self.c

    def local(self, poly_uv):
        return _ccw([(u, self.s_of(v)) for u, v in poly_uv])

    def world(self, u, v, n=0.0):
        return self.O + self.a * u + self.sd * self.s_of(v) + self.n * n

    def z_top(self, v):
        return self.wall.z + self.thick / self.c + v * self.t


def deck(b, pl, poly_uv, top, under=TRIM, edge=TRIM, sub=3.0):
    """The roof deck: a slab under the covering (its edges are the fascia, its underside the soffit)."""
    poly = pl.local(poly_uv)
    bm = b.bm
    with b.at(matrix=pl.M):
        A = [bm.verts.new((u, s, -pl.thick)) for u, s in poly]
        B = [bm.verts.new((u, s, 0.0)) for u, s in poly]
        fb = bm.faces.new(list(reversed(A)))
        ft = bm.faces.new(B)
        sides = []
        n = len(poly)
        for i in range(n):
            j = (i + 1) % n
            sides.append(bm.faces.new((A[i], A[j], B[j], B[i])))
        vs = b._finish(A + B, edge, sub=(sub, sub, 0) if sub else None, smooth=False)
    ti, ui = b.mi(top), b.mi(under)
    for v in vs:
        for f in v.link_faces:
            f.normal_update()
            k = f.normal.dot(pl.n)
            if k > 0.9:
                f.material_index = ti
            elif k < -0.9:
                f.material_index = ui
    return vs


def shingles(b, pl, poly_uv, mats, seed, s0=None, expo=0.3, t=(0.03, 0.045), seg=(0.55, 1.25), weights=None):
    """Courses of chunky shingles/shakes over a convex plan polygon of the plane, on a course grid that starts
    at the eave (``s0``, default the polygon's lowest s)."""
    r = rng(seed)
    poly = pl.local(poly_uv)
    smin = min(p[1] for p in poly)
    smax = max(p[1] for p in poly)
    g0 = smin if s0 is None else pl.s_of(s0)
    k = max(0, int(math.floor((smin - g0) / expo)))
    with b.at(matrix=pl.M):
        while True:
            c0 = g0 + k * expo
            c1 = c0 + expo
            k += 1
            if c0 >= smax - 0.03:
                break
            a0, a1 = max(c0, smin), min(c1, smax)
            if a1 - a0 < 0.04:
                continue
            r0 = _range_at(poly, a0 + 1e-5, 1)
            r1 = _range_at(poly, a1 - 1e-5, 1)
            if not r0 or not r1:
                continue
            lo0, hi0 = r0
            lo1, hi1 = r1
            if hi1 - lo1 < 0.02:
                mid = (lo1 + hi1) / 2
                lo1, hi1 = mid - 0.01, mid + 0.01
            inner_lo, inner_hi = max(lo0, lo1), min(hi0, hi1)
            cuts = []
            x = inner_lo + r.uniform(0.15, seg[1])
            while x < inner_hi - 0.25:
                cuts.append(x)
                x += r.uniform(*seg)
            xs0 = [lo0] + cuts + [hi0]
            xs1 = [lo1] + cuts + [hi1]
            for i in range(len(xs0) - 1):
                _wedge(b, xs0[i], xs0[i + 1], xs1[i], xs1[i + 1], a0, a1, r.uniform(*t), _pick(r, mats, weights))


def barrel_tiles(b, pl, poly_uv, mats, seed, s0=None, u0=0.0, pitch_u=0.34, course=0.46, rad=0.12, h=0.1,
                 weights=None):
    """Clay barrel caps in columns down the slope over a convex plan polygon (the deck top is the pan)."""
    r = rng(seed)
    poly = pl.local(poly_uv)
    umin = min(p[0] for p in poly)
    umax = max(p[0] for p in poly)
    smin = min(p[1] for p in poly)
    g0 = smin if s0 is None else pl.s_of(s0)

    def prof(k, dy):
        out = []
        for i in range(4):
            th = math.pi * (1 - i / 3)
            out.append((math.cos(th) * rad * k + dy, math.sin(th) * h * k))
        return out

    j0 = int(math.floor((umin - u0) / pitch_u))
    j1 = int(math.ceil((umax - u0) / pitch_u))
    for j in range(j0, j1 + 1):
        uj = u0 + (j + 0.5) * pitch_u
        ra = _range_at(poly, uj - rad * 0.8, 0)
        rb = _range_at(poly, uj + rad * 0.8, 0)
        if not ra or not rb:
            continue
        lo, hi = max(ra[0], rb[0]), min(ra[1], rb[1])
        if hi - lo < 0.1:
            continue
        # strip frame: X up the slope, Y = -u, Z = n
        M = frame_matrix((0, 1, 0), (-1, 0, 0), (0, 0, 1), (uj, 0, 0))
        with b.at(matrix=pl.M @ M):
            k = int(math.floor((lo - g0) / course))
            while True:
                c0 = g0 + k * course
                k += 1
                if c0 >= hi - 0.05:
                    break
                x0, x1 = max(c0, lo), min(c0 + course, hi)
                if x1 - x0 < 0.06:
                    continue
                dy = r.uniform(-0.012, 0.012)
                last = x1 >= hi - 1e-4
                _strip(b, x0, x1 + (0.0 if last else 0.02), prof(1.0, dy), prof(0.86, dy * 0.5),
                       _pick(r, mats, weights), butt=True, end=last)


def cap_line(b, p0, p1, up, fall, kind, mats, seed, piece=0.42, w=0.17, lift=0.04, weights=None):
    """Ridge or hip cap from p0 to p1 (asset space): overlapping pieces whose feet sit on the two planes
    falling away at ``fall`` (radians) to either side of ``up``."""
    r = rng(seed)
    p0, p1 = Vector(p0), Vector(p1)
    X = p1 - p0
    L = X.length
    X.normalize()
    Z = Vector(up)
    Z = (Z - X * Z.dot(X)).normalized()
    Y = Z.cross(X)
    tf = math.tan(fall)

    def prof(k):
        if kind == "barrel":
            out = []
            for i in range(6):
                th = math.pi * (1 - i / 5)
                y = math.cos(th) * w * k
                out.append((y, -w * tf * k + lift + math.sin(th) * w * 0.8 * k))
            return out
        ys = (-1.0, -0.55, 0.0, 0.55, 1.0)
        return [(y * w * k, (-abs(y) * w * tf + lift + 0.018 * (1 - y * y)) * k) for y in ys]

    n = max(1, int(round(L / piece)))
    step = L / n
    with b.at(matrix=frame_matrix(X, Y, Z, p0)):
        for i in range(n):
            x0 = i * step
            x1 = min(L, x0 + step + 0.03)
            _strip(b, x0, x1, prof(1.0), prof(0.93 if kind != "barrel" else 0.9), _pick(r, mats, weights), butt=True,
                   end=(i == n - 1))
    return L


def apex_beam(b, rf, end=1, mat=TRIM, out=0.28, w=0.16, h=0.3):
    """The ridge beam end poking out under a gable's apex (Craftsman), at the +/- end of the ridge."""
    zu = rf.z_ridge - rf.thick / math.cos(rf.pitch)
    if rf.axis == "y":
        ya = rf.y1 if end > 0 else rf.y0
        yb = (rf.y1 + rf.rake + out) if end > 0 else (rf.y0 - rf.rake - out)
        b.span(rf.xc - w / 2, rf.xc + w / 2, min(ya, yb), max(ya, yb), zu - h, zu + 0.02, mat, bevel=0.01, seg=1)
    else:
        xa = rf.x1 if end > 0 else rf.x0
        xb = (rf.x1 + rf.rake + out) if end > 0 else (rf.x0 - rf.rake - out)
        b.span(min(xa, xb), max(xa, xb), rf.yc - w / 2, rf.yc + w / 2, zu - h, zu + 0.02, mat, bevel=0.01, seg=1)


def fall_between(n1, n2, X):
    """The angle at which plane n1 falls away from the cap line X in its cross-section."""
    up = (Vector(n1) + Vector(n2)).normalized()
    Z = (up - X * up.dot(X)).normalized()
    Y = Z.cross(X)
    d = Vector(n1).cross(X).normalized()
    return math.atan2(abs(d.dot(Z)), max(1e-6, abs(d.dot(Y)))), up


def eave_frame(pl, u0, u1, v):
    """Frame along an eave: X along it, Y outward (horizontal), Z up; origin at the deck's top edge at u0."""
    X = -pl.a
    Y = -pl.d
    O = pl.world(u0, v)
    return frame_matrix(X, Y, (0, 0, 1), O), u1 - u0


def fascia_board(b, pl, u0, u1, v, mat=TRIM, drop=0.07, t=0.035):
    M, L = eave_frame(pl, u0, u1, v)
    with b.at(matrix=M):
        b.span(-L, 0.0, -0.012, t, -(pl.thick * pl.c + drop), 0.012, mat, bevel=0.01, seg=1)


GUTTER = [(0.0, 0.0), (0.0, -0.11), (0.018, -0.128), (0.12, -0.128), (0.138, -0.105), (0.15, 0.0), (0.137, 0.0),
          (0.126, -0.1), (0.114, -0.114), (0.024, -0.114), (0.012, -0.1), (0.012, 0.0)]


def gutter(b, pl, u0, u1, v, mat="metal_white", t=0.035):
    """K-style gutter along the eave (outside the fascia board), returns the world points of its two ends."""
    M, L = eave_frame(pl, u0, u1, v)
    with b.at(matrix=M):
        prof = [(y + t, z - 0.015) for y, z in GUTTER]
        b.ext(prof, -L - 0.02, 0.02, mat, axis="X", bevel=0)
        for xx in (-L - 0.02, 0.02):
            b.span(xx - 0.006, xx + 0.006, t, t + 0.15, -0.14, -0.015, mat, bevel=0)
    e0 = pl.world(u0, v) - pl.d * (t + 0.075) + Vector((0, 0, -0.14))
    e1 = pl.world(u1, v) - pl.d * (t + 0.075) + Vector((0, 0, -0.14))
    return e0, e1


def downspout(b, top, wall_pt, out, mat="metal_white", z_ground=0.0, r=0.035):
    """Downspout from a gutter outlet back to the wall and down it, kicking out at the bottom onto a splash block."""
    top = Vector(top)
    w = Vector((wall_pt[0], wall_pt[1], 0.0))
    o = Vector((out[0], out[1], 0.0)).normalized()
    p_wall = w + o * 0.07
    pts = [top + Vector((0, 0, 0.02)), top - Vector((0, 0, 0.12)),
           Vector((p_wall.x, p_wall.y, top.z - 0.5)), Vector((p_wall.x, p_wall.y, z_ground + 0.32)),
           Vector((p_wall.x + o.x * 0.28, p_wall.y + o.y * 0.28, z_ground + 0.1))]
    b.tube([tuple(p) for p in pts], r, mat, sides=6)
    for zz in (top.z - 1.2, (top.z + z_ground) / 2):
        if zz > z_ground + 0.5:
            b.box((0.1, 0.1, 0.03), (p_wall.x - o.x * 0.03, p_wall.y - o.y * 0.03, zz), mat, bevel=0)
    sb = Vector((p_wall.x + o.x * 0.45, p_wall.y + o.y * 0.45, z_ground))
    ang = math.atan2(o.y, o.x)
    b.box((0.55, 0.3, 0.05), (sb.x, sb.y, z_ground + 0.02), "concrete_grey", bevel=0.01, seg=1, rot=(0, 0, ang))


def gable_wall(b, axis_pos, side, lo, hi, zw, pitch, mat, ridge_axis="x", t=0.25, peak=None):
    """Gable-end triangle above a wall top (zw): its underside follows the two roof planes' underside.
    ridge_axis "x": the gable is on a face at x = axis_pos (side -1 left / +1 right), spanning y in [lo, hi];
    ridge_axis "y": on a face at y = axis_pos (side -1 back / +1 front), spanning x in [lo, hi]."""
    tp = math.tan(pitch)
    run = (hi - lo) / 2
    mid = (lo + hi) / 2
    zt = zw + 0.07 + run * tp if peak is None else peak
    poly = [(lo, zw + 0.045), (hi, zw + 0.045), (hi, zw + 0.075), (mid, zt), (lo, zw + 0.075)]
    if ridge_axis == "x":
        x1 = axis_pos
        x0 = axis_pos - side * t
        b.ext(poly, min(x0, x1), max(x0, x1), mat, axis="X", bevel=0)
    else:
        y1 = axis_pos
        y0 = axis_pos - side * t
        b.ext(poly, min(y0, y1), max(y0, y1), mat, axis="Y", bevel=0)


class Roof:
    """A gable or hip roof over a rectangle of wall lines [x0, x1] x [y0, y1] with the wall top at ``zw``.
    kind "gable" (ridge along ``axis``) or "hip". ``cover``: shingle | barrel. Keeps its planes and lines
    so the house can hang gutters, caps and chimneys off them."""

    def __init__(self, x0, x1, y0, y1, zw, pitch, kind="gable", axis="x", ov=0.6, rake=0.4, thick=0.15):
        self.x0, self.x1, self.y0, self.y1, self.zw = x0, x1, y0, y1, zw
        self.kind, self.axis, self.ov, self.rake, self.thick = kind, axis, ov, rake, thick
        self.pitch = pitch
        xc, yc = (x0 + x1) / 2, (y0 + y1) / 2
        self.xc, self.yc = xc, yc
        if axis == "x":
            L, run = x1 - x0, (y1 - y0) / 2
        else:
            L, run = y1 - y0, (x1 - x0) / 2
        self.L, self.run = L, run
        self.planes = []        # (plane, plan polygon, name)
        if kind == "gable":
            ext = L / 2 + rake
            if axis == "x":
                specs = [((xc, y1, zw), (0, -1), "front"), ((xc, y0, zw), (0, 1), "back")]
            else:
                specs = [((x1, yc, zw), (-1, 0), "right"), ((x0, yc, zw), (1, 0), "left")]
            for wp, d, nm in specs:
                pl = Plane(wp, d, pitch, thick)
                poly = [(-ext, -ov), (ext, -ov), (ext, run + 0.02), (-ext, run + 0.02)]
                self.planes.append((pl, poly, nm))
        else:
            # hip: ridge along the long axis (``axis``), 45-degree hips from the eave corners
            if axis == "x":
                long_specs = [((xc, y1, zw), (0, -1), "front"), ((xc, y0, zw), (0, 1), "back")]
                end_specs = [((x1, yc, zw), (-1, 0), "right"), ((x0, yc, zw), (1, 0), "left")]
                W2, D2 = (x1 - x0) / 2, (y1 - y0) / 2
            else:
                long_specs = [((x1, yc, zw), (-1, 0), "right"), ((x0, yc, zw), (1, 0), "left")]
                end_specs = [((xc, y1, zw), (0, -1), "front"), ((xc, y0, zw), (0, 1), "back")]
                W2, D2 = (y1 - y0) / 2, (x1 - x0) / 2
            for wp, d, nm in long_specs:
                pl = Plane(wp, d, pitch, thick)
                poly = [(-(W2 + ov), -ov), (W2 + ov, -ov), (W2 - D2, D2), (-(W2 - D2), D2)]
                self.planes.append((pl, poly, nm))
            for wp, d, nm in end_specs:
                pl = Plane(wp, d, pitch, thick)
                poly = [(-(D2 + ov), -ov), (D2 + ov, -ov), (0.0, D2)]
                self.planes.append((pl, poly, nm))
        pl0 = self.planes[0][0]
        self.z_ridge = pl0.z_top(run)
        self.z_eave = pl0.z_top(-ov)

    def plane(self, name):
        for pl, poly, nm in self.planes:
            if nm == name:
                return pl, poly
        raise KeyError(name)

    def z_at(self, x, y):
        """Top-surface height of the roof at a plan point (highest plane there)."""
        best = -1e9
        for pl, poly, nm in self.planes:
            rel = Vector((x, y, 0)) - Vector((pl.wall.x, pl.wall.y, 0))
            v = rel.dot(pl.d)
            u = rel.dot(pl.a)
            if _range_at(_ccw(list(poly)), v, 1) is None:
                continue
            lo, hi = _range_at(_ccw(list(poly)), v, 1)
            if lo - 1e-6 <= u <= hi + 1e-6:
                best = max(best, pl.z_top(v))
        return best

    def build(self, b, cover, mats, seed, top=None, under=TRIM, edge=TRIM, weights=None, tile_polys=None,
              expo=0.3, t=(0.03, 0.045), seg=(0.55, 1.25), skip=(), **kw):
        top = top or mats[0]
        for i, (pl, poly, nm) in enumerate(self.planes):
            deck(b, pl, poly, top, under, edge)
            if nm in skip:
                continue
            polys = (tile_polys or {}).get(nm, [poly])
            for k, pp in enumerate(polys):
                if cover == "barrel":
                    barrel_tiles(b, pl, pp, mats, f"{seed}{nm}{k}", s0=-self.ov, weights=weights, **kw)
                else:
                    shingles(b, pl, pp, mats, f"{seed}{nm}{k}", s0=-self.ov, expo=expo, t=t, seg=seg, weights=weights)

    def ridge_line(self):
        if self.axis == "x":
            if self.kind == "gable":
                return (self.x0 - self.rake, self.yc, self.z_ridge), (self.x1 + self.rake, self.yc, self.z_ridge)
            return (self.x0 + self.run, self.yc, self.z_ridge), (self.x1 - self.run, self.yc, self.z_ridge)
        if self.kind == "gable":
            return (self.xc, self.y0 - self.rake, self.z_ridge), (self.xc, self.y1 + self.rake, self.z_ridge)
        return (self.xc, self.y0 + self.run, self.z_ridge), (self.xc, self.y1 - self.run, self.z_ridge)

    def caps(self, b, kind, mats, seed, w=0.17, lift=0.04, piece=0.42, weights=None, inset=0.03):
        p0, p1 = (Vector(p) for p in self.ridge_line())
        X = (p1 - p0).normalized()
        p0, p1 = p0 + X * inset, p1 - X * inset
        cap_line(b, p0, p1, (0, 0, 1), self.pitch, kind, mats, seed + "r", piece=piece, w=w, lift=lift,
                 weights=weights)
        if self.kind == "hip":
            ov = self.ov
            corners = [(self.x0 - ov, self.y0 - ov), (self.x1 + ov, self.y0 - ov), (self.x1 + ov, self.y1 + ov),
                       (self.x0 - ov, self.y1 + ov)]
            ze = self.z_eave
            for k, (cx, cy) in enumerate(corners):
                q = Vector(p0) if (cx < self.xc if self.axis == "x" else cy < self.yc) else Vector(p1)
                pe = Vector((cx, cy, ze))
                X = (q - pe).normalized()
                ns = [pl.n for pl, poly, nm in self.planes]
                # the two planes meeting at this hip: those whose normal points toward the corner
                dirs = Vector((cx - self.xc, cy - self.yc, 0)).normalized()
                two = sorted(ns, key=lambda n: -Vector((n.x, n.y, 0)).normalized().dot(dirs))[:2]
                fall, up = fall_between(two[0], two[1], X)
                cap_line(b, pe, q, up, fall, kind, mats, f"{seed}h{k}", piece=piece, w=w * 0.9, lift=lift,
                         weights=weights)

    def fascia(self, b, mat=TRIM, gutters=False, gutter_mat="metal_white", rakes=True, barge=0.1, skip=(), eaves=True):
        """Fascia boards on every eave (and bargeboards on gable rakes); gutters optional. Returns gutter ends."""
        ends = []
        for pl, poly, nm in self.planes:
            if nm in skip:
                continue
            lo, hi = _range_at(_ccw(list(poly)), -self.ov + 1e-6, 1)
            if eaves:
                fascia_board(b, pl, lo, hi, -self.ov, mat)
            if gutters:
                ends.append((nm, pl) + gutter(b, pl, lo, hi, -self.ov, gutter_mat))
            if self.kind == "gable" and rakes:
                s_lo, s_hi = pl.s_of(-self.ov) - 0.035, pl.s_of(self.run)
                with b.at(matrix=pl.M):
                    for u in (lo, hi):
                        sx = 1 if u > 0 else -1
                        b.span(u - (0.0 if sx > 0 else 0.04), u + (0.04 if sx > 0 else 0.0), s_lo, s_hi,
                               -pl.thick - barge, 0.012, mat, bevel=0.01, seg=1)
        return ends


# --------------------------------------------------------------------------- #
# Walls: siding, trim, windows, doors
# --------------------------------------------------------------------------- #

def op(face, a, w, z0, z1, kind="window", depth=0.18, back="window_room", **opts):
    return F.Opening(face, a - w / 2, a + w / 2, z0, z1, depth=depth, back=back, kind=kind, opts=dict(opts))


def room(face, a, w, z0, z1, r, depth=0.18, deep=0.8, **kw):
    back = r.choice(("window_room", "window_room", "window_warm", "window_amber", "window_roomcool"))
    o = dict(deep=deep, interior=back, interior_floor="wood_floor", interior_ceiling="window_ceiling")
    o.update(kw)
    return F.Opening(face, a - w / 2, a + w / 2, z0, z1, depth=depth, back=back, kind="window", opts=o)


def walls(b, cx, cy, W, D, z0, H, wall, ops, faces=F.FACES, jitter=0.0, corner_r=0.03, seed="hw", z_cuts=(),
          step=1.8, reveal_r=0.0):
    with b.at((cx, cy, 0)):
        F.mass(b, W, D, H, wall, "roof_dark", [o for o in ops if o.face in faces], z_cuts=z_cuts, z0=z0, top=False,
               faces=faces, jitter=jitter, corner_r=corner_r, seed=seed, step=step, side_step=step, reveal_r=reveal_r)


def lap_siding(b, L, z0, z1, gaps, mats, seed, expo=0.2, t=0.03, x0=None, x1=None, width_at=None, seg=None,
               hidden=None):
    """Lap boards (frame space: x along the wall, y out, z up) from z0 to z1 broken around ``gaps``
    [(a0, a1, zb, zt)]. ``width_at(z)`` -> (x0, x1) narrows courses (gable triangles); ``seg`` splits the
    boards into shingles of random length."""
    r = rng(seed)
    mats = (mats,) if isinstance(mats, str) else mats
    lo, hi = (-L / 2 if x0 is None else x0), (L / 2 if x1 is None else x1)
    # siding frame: X along, Y up the wall, Z out of the wall (mirrored; _finish flips the winding)
    M = frame_matrix((1, 0, 0), (0, 0, 1), (0, 1, 0), (0, 0.003, 0))
    z = z0
    with b.at(matrix=M):
        while z < z1 - 0.03:
            zt = min(z + expo, z1)
            a, c = lo, hi
            if width_at:
                a, c = width_at(zt)
                a, c = max(a, lo), min(c, hi)
            if c - a < 0.08:
                z = zt
                continue
            ivs = [(a, c)]
            for g0, g1, gb, gt in gaps:
                if gt <= z + 0.005 or gb >= zt - 0.005:
                    continue
                nxt = []
                for p, q in ivs:
                    if g1 <= p or g0 >= q:
                        nxt.append((p, q))
                        continue
                    if g0 > p + 0.03:
                        nxt.append((p, g0))
                    if g1 < q - 0.03:
                        nxt.append((g1, q))
                ivs = nxt
            for p, q in ivs:
                cuts = [p]
                if seg:
                    x = p + r.uniform(0.05, seg[1])
                    while x < q - seg[0] * 0.5:
                        cuts.append(x)
                        x += r.uniform(*seg)
                cuts.append(q)
                for i in range(len(cuts) - 1):
                    if hidden and hidden(cuts[i], cuts[i + 1], z, zt):
                        continue
                    _wedge(b, cuts[i], cuts[i + 1], cuts[i], cuts[i + 1], z, zt, t * r.uniform(0.85, 1.15) if seg else t,
                           r.choice(mats))
            z = zt


def casing_gap(o, cw=0.13, head=0.24, sill=0.2):
    return (o.a0 - cw, o.a1 + cw, o.z0 - sill, o.z1 + head)


def casing(b, o, mat=TRIM, cw=0.13, pr=0.045, head="craftsman", sill=True):
    """Flat board casing round an opening (frame space), proud of the siding."""
    a0, a1, z0, z1 = o.a0, o.a1, o.z0, o.z1
    zb = z0 - (0.06 if sill else 0.0)
    b.span(a0 - cw, a0, -0.005, pr, zb, z1, mat, bevel=0)
    b.span(a1, a1 + cw, -0.005, pr, zb, z1, mat, bevel=0)
    if head == "craftsman":
        b.span(a0 - cw - 0.03, a1 + cw + 0.03, -0.005, pr + 0.005, z1, z1 + 0.18, mat, bevel=0)
        b.span(a0 - cw - 0.07, a1 + cw + 0.07, -0.005, pr + 0.04, z1 + 0.18, z1 + 0.235, mat, bevel=0)
    elif head == "colonial":
        b.span(a0 - cw - 0.02, a1 + cw + 0.02, -0.005, pr + 0.005, z1, z1 + 0.16, mat, bevel=0)
        b.span(a0 - cw - 0.06, a1 + cw + 0.06, -0.005, pr + 0.05, z1 + 0.16, z1 + 0.22, mat, bevel=0)
    else:
        b.span(a0 - cw, a1 + cw, -0.005, pr, z1, z1 + cw, mat, bevel=0)
    if sill:
        b.span(a0 - cw - 0.05, a1 + cw + 0.05, -0.02, pr + 0.06, z0 - 0.06, z0, mat, bevel=0)
        b.span(a0 - 0.02, a1 + 0.02, -0.005, pr, z0 - 0.2, z0 - 0.06, mat, bevel=0)


def sashes(b, o, mat, kind="dh", grid=(3, 1), pane_inset=0.0):
    """Sash members inside a window recess (frame space). kind: dh (double hung, ``grid`` = (columns in the
    upper sash, columns in the lower)), colonial (6 over 6), casement (centre stile + bars), slider, fixed."""
    a0, a1, z0, z1, rd = o.a0, o.a1, o.z0, o.z1, o.depth
    w, h = a1 - a0, z1 - z0
    y0, y1 = -rd + 0.02, -rd + 0.1
    zm = z0 + h * 0.5
    if kind in ("dh", "colonial"):
        b.span(a0, a1, y0 + 0.02, y1 + 0.01, zm - 0.035, zm + 0.035, mat, bevel=0)
        b.span(a0, a1, y0 + 0.02, y1 + 0.01, z0, z0 + 0.09, mat, bevel=0)
        cu, cl = (3, 3) if kind == "colonial" else grid
        for cols, za, zb in ((cu, zm, z1), (cl, z0, zm)):
            for k in range(1, cols):
                xx = a0 + w * k / cols
                b.span(xx - 0.016, xx + 0.016, y0 + 0.015, y1 - 0.01, za, zb, mat, bevel=0)
            if kind == "colonial":
                zz = (za + zb) / 2
                b.span(a0, a1, y0 + 0.015, y1 - 0.01, zz - 0.016, zz + 0.016, mat, bevel=0)
    elif kind == "casement":
        ac = (a0 + a1) / 2
        b.span(ac - 0.03, ac + 0.03, y0, y1, z0, z1, mat, bevel=0)
        for k in (1, 2):
            zz = z0 + h * k / 3
            b.span(a0, a1, y0 + 0.015, y1 - 0.01, zz - 0.016, zz + 0.016, mat, bevel=0)
    elif kind == "slider":
        xx = a0 + w * 0.5
        b.span(xx - 0.025, xx + 0.025, y0, y1 + 0.02, z0, z1, mat, bevel=0)


def house_window(b, o, seed, sash, trim=TRIM, kind="dh", grid=(3, 1), cased=True, head="craftsman", life=None,
                 curtains=True, flowers=None, box_mat=None, shutters=None, blinds=None, cw=0.13, sill_mat=None):
    """A house window: frame, pane and room (facade3.window), sashes, then casing, shutters, a window box."""
    st = dict(head=None, sill=False, mullions="none", flowers=False, ac=False)
    st["life"] = life if life is not None else rng(seed).uniform(0.3, 0.6)
    if curtains is not None:
        st["curtains"] = curtains
        if isinstance(curtains, str):
            st["curtains"] = True
            st["curtain_mat"] = curtains
    if blinds is not None:
        st["blind"] = blinds
    G.window(b, o, seed, trim, frame=sash, style=st)
    sashes(b, o, sash, kind, grid)
    if cased:
        casing(b, o, trim, cw=cw, head=head)
    elif sill_mat:
        b.span(o.a0 - 0.06, o.a1 + 0.06, -0.06, 0.08, o.z0 - 0.07, o.z0 + 0.005, sill_mat, bevel=0.015, seg=1)
    if shutters:
        sw = (o.a1 - o.a0) * 0.4
        off = cw if cased else 0.0
        for sx in (-1, 1):
            xc = (o.a0 - off - sw / 2 - 0.03) if sx < 0 else (o.a1 + off + sw / 2 + 0.03)
            zc = (o.z0 + o.z1) / 2
            hh = o.z1 - o.z0 + 0.05
            b.box((sw, 0.035, hh), (xc, 0.04, zc), shutters, bevel=0)
            b.span(xc - sw / 2 + 0.06, xc + sw / 2 - 0.06, 0.05, 0.066, o.z0 + 0.08, o.z1 - 0.08, shutters, bevel=0)
            b.box((sw - 0.12, 0.03, 0.04), (xc, 0.075, zc), shutters, bevel=0)
    if flowers:
        window_box(b, o.a0 - 0.02, o.a1 + 0.02, o.z0 - (0.06 if cased else 0.0), seed + "fb", flowers,
                   box_mat or trim, y0=0.1 if cased else 0.04)


def window_box(b, a0, a1, ztop, seed, bloom, box_mat=TRIM, y0=0.1, depth=0.24, h=0.24):
    """A planter box under a window (frame space): the box on two brackets, a cushion of leaves, flowers on
    top, a few trailing sprigs over the front."""
    r = rng(seed)
    w = a1 - a0
    ac = (a0 + a1) / 2
    zb = ztop - 0.1 - h
    b.span(a0, a1, y0, y0 + depth, zb, zb + h, box_mat, bevel=0.015, seg=1)
    for sx in (a0 + 0.12, a1 - 0.12):
        b.span(sx - 0.025, sx + 0.025, 0.0, y0 + 0.1, zb - 0.12, zb, box_mat, bevel=0)
    vs = b.blob((ac, y0 + depth / 2, zb + h + 0.02), 0.16, "foliage_shrub", seed=f"{seed}l", subdiv=1, amp=0.3,
                freq=3.0, scale=((w - 0.08) / 0.32, depth / 0.3, 0.75))
    b.sway(vs, lambda co: 0.3)
    n = max(3, int(w / 0.24))
    for k in range(n):
        xx = a0 + 0.08 + (w - 0.16) * (k + r.uniform(0.15, 0.85)) / n
        vs = b.blob((xx, y0 + depth / 2 + r.uniform(-0.06, 0.06), zb + h + 0.1 + r.uniform(-0.03, 0.04)),
                    r.uniform(0.06, 0.085), bloom, seed=f"{seed}f{k}", subdiv=0, amp=0.25)
        b.sway(vs, lambda co: 0.5)
    for k in range(max(2, int(w / 0.5))):
        xx = a0 + 0.12 + (w - 0.24) * k / max(1, int(w / 0.5) - 1)
        b.card((xx, y0 + depth + 0.02, zb + h - 0.12), (0.1, 0.22), "foliage_ivy", (0.15, 0.0, k * 0.7))


def panel_door(b, o, leaf, frame=TRIM, style="craftsman", knob="brass_polished", glass="glass_window",
               slot=True, step=None):
    """A front door set in its recess (frame space): jambs, the leaf with panels or lights, knob, deadbolt,
    kick plate, mail slot."""
    a0, a1, z0, z1, rd = o.a0, o.a1, o.z0, o.z1, o.depth
    y0 = -rd
    b.span(a0, a0 + 0.06, y0, y0 + 0.12, z0, z1, frame, bevel=0)
    b.span(a1 - 0.06, a1, y0, y0 + 0.12, z0, z1, frame, bevel=0)
    b.span(a0, a1, y0, y0 + 0.12, z1 - 0.06, z1, frame, bevel=0)
    la, lb, lz0, lz1 = a0 + 0.06, a1 - 0.06, z0 + 0.01, z1 - 0.06
    yl0, yl1 = y0 + 0.03, y0 + 0.08
    b.span(la, lb, yl0, yl1, lz0, lz1, leaf, bevel=0.008, seg=1)
    lw, lh = lb - la, lz1 - lz0
    yf = yl1
    if style == "craftsman":
        # four lights over a dentil shelf, three tall panels below
        zl0 = lz0 + lh * 0.68
        b.span(la + 0.08, lb - 0.08, yf - 0.01, yf + 0.004, zl0, lz1 - 0.1, "glass_window", bevel=0)
        for k in range(1, 4):
            xx = la + 0.08 + (lw - 0.16) * k / 4
            b.span(xx - 0.018, xx + 0.018, yf - 0.005, yf + 0.012, zl0, lz1 - 0.1, leaf, bevel=0)
        b.span(la + 0.04, lb - 0.04, yf, yf + 0.06, zl0 - 0.07, zl0, leaf, bevel=0.01, seg=1)
        for k in range(7):
            xx = la + 0.1 + (lw - 0.2) * k / 6
            b.box((0.04, 0.04, 0.04), (xx, yf + 0.02, zl0 - 0.09), leaf, bevel=0)
        for k in range(3):
            xa = la + 0.08 + (lw - 0.16) * k / 3 + 0.03
            xb = la + 0.08 + (lw - 0.16) * (k + 1) / 3 - 0.03
            b.span(xa, xb, yf - 0.004, yf + 0.018, lz0 + 0.18, zl0 - 0.2, leaf, bevel=0.008, seg=1)
    elif style == "glass":
        b.span(la + 0.1, lb - 0.1, yf - 0.01, yf + 0.004, lz0 + lh * 0.5, lz1 - 0.1, "glass_window", bevel=0)
        b.span(la + 0.1, lb - 0.1, yf - 0.004, yf + 0.016, lz0 + 0.15, lz0 + lh * 0.42, leaf, bevel=0)
    elif style == "six":
        for row_, (za, zb) in enumerate(((lz0 + 0.12, lz0 + lh * 0.38), (lz0 + lh * 0.43, lz0 + lh * 0.6),
                                          (lz0 + lh * 0.65, lz1 - 0.12))):
            for xa, xb in ((la + 0.09, la + lw / 2 - 0.05), (la + lw / 2 + 0.05, lb - 0.09)):
                b.span(xa, xb, yf - 0.004, yf + 0.02, za, zb, leaf, bevel=0.012, seg=1)
    elif style == "plank":
        n = max(3, int(lw / 0.14))
        for k in range(n):
            xx = la + lw * (k + 0.5) / n
            b.span(xx - lw / n / 2 + 0.006, xx + lw / n / 2 - 0.006, yf - 0.004, yf + 0.012, lz0 + 0.02, lz1 - 0.02,
                   leaf, bevel=0)
        for zz in (lz0 + 0.3, lz1 - 0.35):
            b.span(la + 0.03, lb - 0.03, yf + 0.012, yf + 0.025, zz - 0.035, zz + 0.035, "metal_black", bevel=0)
            for k in range(5):
                b.cyl(0.014, 0.012, (la + 0.08 + (lw - 0.16) * k / 4, yf + 0.025, zz), "metal_black", n=5, axis="Y",
                      bevel=0)
        # the little speakeasy grille
        zg = lz0 + lh * 0.7
        b.span(la + lw * 0.32, lb - lw * 0.32, yf - 0.01, yf + 0.004, zg - 0.13, zg + 0.13, "glass_window", bevel=0)
        for k in range(4):
            xx = la + lw * 0.32 + (lw * 0.36) * (k + 0.5) / 4
            b.cyl(0.008, 0.26, (xx, yf + 0.015, zg - 0.13), "metal_black", n=4, bevel=0)
    elif style == "slab":
        for k, (dx, dz) in enumerate(((-0.12, 0.2), (0.0, 0.0), (0.12, -0.2))):
            zz = lz0 + lh * 0.62 + dz
            b.span(la + lw / 2 + dx - 0.07, la + lw / 2 + dx + 0.07, yf - 0.01, yf + 0.004, zz - 0.07, zz + 0.07,
                   "glass_window", bevel=0)
            b.span(la + lw / 2 + dx - 0.09, la + lw / 2 + dx + 0.09, yf, yf + 0.012, zz - 0.09, zz + 0.09,
                   "metal_white", bevel=0)
            b.span(la + lw / 2 + dx - 0.07, la + lw / 2 + dx + 0.07, yf, yf + 0.016, zz - 0.07, zz + 0.07,
                   "glass_window", bevel=0)
    # hardware
    hx = lb - 0.09
    b.cyl(0.035, 0.04, (hx, yf, lz0 + 0.95), knob, n=6, axis="Y", bevel=0)
    b.ellipsoid(0.03, (hx, yf + 0.06, lz0 + 0.95), knob, n=6, rings=4)
    b.cyl(0.025, 0.025, (hx, yf, lz0 + 1.12), knob, n=6, axis="Y", bevel=0)
    if style not in ("plank", "glass"):
        b.span(la + 0.04, lb - 0.04, yf, yf + 0.006, lz0 + 0.02, lz0 + 0.2, knob, bevel=0)
    if slot:
        zs = lz0 + (0.78 if style != "slab" else 0.55)
        b.span(la + lw / 2 - 0.15, la + lw / 2 + 0.15, yf, yf + 0.018, zs - 0.04, zs + 0.04, knob, bevel=0)
        b.span(la + lw / 2 - 0.12, la + lw / 2 + 0.12, yf + 0.018, yf + 0.022, zs - 0.012, zs + 0.012, "metal_black",
               bevel=0)
    # threshold
    b.span(a0, a1, y0, 0.02, z0 - 0.03, z0 + 0.012, "brass_aged" if knob.startswith("brass") else "metal_galv",
           bevel=0.005, seg=1)


def arch_fill(b, o, rise, mat, y0=None, y1=0.0, n=10, trim=None, gap=0.035):
    """Fill the top corners of a rectangular opening so it reads as round-headed (frame space): the arch
    springs at z1 - rise and peaks ``gap`` under z1 (the two spandrels stay clean polygons). With ``trim`` an
    arched frame member follows the soffit."""
    a0, a1, z1 = o.a0, o.a1, o.z1
    ac, hw = (a0 + a1) / 2, (a1 - a0) / 2
    rr = rise - gap
    zs = z1 - rise
    y0 = -o.depth - 0.03 if y0 is None else y0
    half = n // 2
    left = [(a0, z1), (a0, zs)] + [(ac + math.cos(math.pi * (1 - k / n)) * hw, zs + math.sin(math.pi * (1 - k / n)) * rr)
                                   for k in range(1, half + 1)] + [(ac, z1)]
    right = [(ac, z1), (ac, zs + rr)] + [(ac + math.cos(math.pi * (1 - k / n)) * hw, zs + math.sin(math.pi * (1 - k / n)) *
                                          rr) for k in range(half + 1, n)] + [(a1, zs), (a1, z1)]
    for poly in (left, right):
        b.ext(_ccw(poly), y0, y1, mat, axis="Y", bevel=0)
    if trim:
        path = [(ac + math.cos(math.pi * (1 - k / n)) * (hw - 0.03), y0 + 0.06, zs + math.sin(math.pi * (1 - k / n)) *
                 (rr - 0.03)) for k in range(n + 1)]
        b.tube(path, 0.03, trim, sides=5)


def number_plate(b, a, z, text, plate="brass_aged", ink="metal_black", vertical=False, size=0.11, y=0.0):
    """House numbers (frame space)."""
    if vertical:
        n = len(text)
        b.box((size * 1.3, 0.02, size * 1.25 * n + 0.06), (a, y + 0.01, z), plate, bevel=0.006, seg=1)
        for i, ch in enumerate(text):
            zz = z + (n - 1) * size * 0.62 - i * size * 1.25
            F.text(b, ch, size, 0.0, ink, at=(a, y + 0.022, zz - size * 0.05), font=F.FONT_SERIF)
    else:
        w = size * 0.75 * len(text) + 0.08
        if plate:
            b.box((w, 0.02, size * 1.5), (a, y + 0.01, z), plate, bevel=0.006, seg=1)
        F.text(b, text, size, 0.0, ink, at=(a, y + (0.022 if plate else 0.004), z - size * 0.05), font=F.FONT_SERIF)


def wall_mailbox(b, a, z, mat="metal_black", y=0.0):
    with b.at((a, y, z)):
        b.box((0.34, 0.12, 0.4), (0, 0.06, 0), mat, bevel=0.015, seg=1)
        b.ext([(-0.19, 0.18), (0.19, 0.18), (0.19, 0.22), (0.0, 0.26), (-0.19, 0.22)][::-1], -0.005, 0.15, mat,
              axis="Y", bevel=0.005, seg=1)
        b.box((0.16, 0.02, 0.04), (0, 0.13, 0.1), "brass_polished", bevel=0)
        b.cyl(0.012, 0.03, (0.13, 0.12, -0.1), "brass_polished", n=5, axis="Y", bevel=0)
        b.box((0.07, 0.01, 0.1), (0, 0.125, -0.05), "brass_polished", bevel=0)


def hose_reel(b, x, y, rot, wall_off=0.0):
    """Wall spigot and a hose reel cart with the green hose coiled on it (asset space; +Y local = out)."""
    with b.at((x, y, 0), rz=rot):
        b.cyl(0.02, 0.12, (0, wall_off, 0.55), "brass_aged", n=6, axis="Y", bevel=0)
        b.cyl(0.035, 0.02, (0, wall_off + 0.1, 0.6), "metal_red", n=6, bevel=0)
        for sx in (-0.18, 0.18):
            b.box((0.03, 0.3, 0.55), (sx, wall_off + 0.32, 0.3), "plastic_green", bevel=0.01, seg=1)
        b.cyl(0.24, 0.32, (-0.16, wall_off + 0.32, 0.42), "plastic_green", n=10, axis="X", bevel=0)
        b.ring(0.2, 0.27, -0.12, 0.12, (0, wall_off + 0.32, 0.42), "rubber_dark", n=10, rot=(0, math.pi / 2, 0))
        b.tube([(0.0, wall_off + 0.1, 0.55), (0.05, wall_off + 0.15, 0.3), (0.12, wall_off + 0.2, 0.25),
                (0.05, wall_off + 0.32, 0.18)], 0.016, "plastic_green", sides=5)
        for sx in (-0.18, 0.18):
            b.cyl(0.06, 0.03, (sx, wall_off + 0.42, 0.06), "rubber_black", n=8, axis="X", bevel=0)


def ac_condenser(b, x, y, rot=0.0, s=0.78, gap=0.3, seed="acc"):
    """A residential condenser on a concrete pad: louvred sides, the fan grille on top, and the copper lines
    running back (local -Y) ``gap`` metres to the wall and up it into a service box."""
    with b.at((x, y, 0), rz=rot):
        b.box((s + 0.25, s + 0.25, 0.08), (0, 0, 0.04), "concrete_grey", bevel=0.015, seg=1)
        b.box((s, s, 0.72), (0, 0, 0.08 + 0.36), "metal_beige", bevel=0.03, seg=1)
        for k in range(3):
            zz = 0.25 + k * 0.17
            for sx in (-1, 1):
                b.box((0.012, s * 0.86, 0.03), (sx * (s / 2 + 0.004), 0, zz), "metal_galvdark", bevel=0)
            b.box((s * 0.86, 0.012, 0.03), (0, s / 2 + 0.004, zz), "metal_galvdark", bevel=0)
        zt = 0.08 + 0.72
        b.cyl(s * 0.4, 0.02, (0, 0, zt - 0.005), "metal_black", n=10, bevel=0)
        b.ring(s * 0.38, s * 0.42, 0.0, 0.03, (0, 0, zt), "metal_galvdark", n=10)
        for k in range(2):
            b.box((s * 0.8, 0.012, 0.012), (0, 0, zt + 0.03), "metal_galvdark", bevel=0, rot=(0, 0, k * math.pi / 4))
        b.cyl(0.07, 0.04, (0, 0, zt + 0.02), "metal_galvdark", n=6, bevel=0)
        yw = -s / 2 - gap
        b.box((0.16, 0.06, 0.2), (s / 2 - 0.12, -s / 2 - 0.03, 0.4), "metal_galvdark", bevel=0)
        b.tube([(s / 2 - 0.15, -s / 2, 0.3), (s / 2 - 0.15, yw + 0.12, 0.25), (s / 2 - 0.15, yw + 0.05, 0.3),
                (s / 2 - 0.15, yw + 0.05, 1.0)], 0.018, "brass_aged", sides=5)
        b.tube([(s / 2 - 0.08, -s / 2, 0.28), (s / 2 - 0.08, yw + 0.1, 0.22), (s / 2 - 0.08, yw + 0.04, 0.28),
                (s / 2 - 0.08, yw + 0.04, 1.0)], 0.012, "metal_black", sides=4)
        b.box((0.3, 0.1, 0.4), (s / 2 - 0.12, yw + 0.05, 1.15), "metal_galv", bevel=0.01, seg=1)


def wheelie_bin(b, x, y, rot, body="plastic_green", lid=None):
    with b.at((x, y, 0), rz=rot):
        b.box((0.58, 0.72, 0.95), (0, 0, 0.07 + 0.475), body, bevel=0.03, seg=1, taper=(1.06, 1.08))
        b.box((0.64, 0.8, 0.05), (0, 0.02, 1.07), lid or body, bevel=0.02, seg=1)
        b.box((0.56, 0.06, 0.06), (0, -0.4, 1.0), lid or body, bevel=0)
        for sx in (-0.24, 0.24):
            b.cyl(0.1, 0.05, (sx, -0.33, 0.1), "rubber_black", n=8, axis="X", bevel=0)


def terracotta_pot(b, x, y, z, r=0.2, h=0.36, mat="brick_terracotta", soil=True):
    b.lathe([(0.0, 0.0), (r * 0.75, 0.0), (r, h * 0.82), (r * 1.12, h * 0.86), (r * 1.12, h), (r * 0.98, h),
             (0.0, h - 0.04)], (x, y, z), mat, n=10)
    if soil:
        b.cyl(r * 0.95, 0.01, (x, y, z + h - 0.05), "soil_pot", n=10, bevel=0)


def potted(b, x, y, z, seed, kind="bush", r=0.2, h=0.36, pot="brick_terracotta", flowers=None, greens="shrub"):
    terracotta_pot(b, x, y, z, r, h, pot)
    zt = z + h - 0.04
    if kind == "bush":
        plants.puff_bush(b, (x, y, zt), r * 1.15, r * 1.7, seed, greens=greens, flowers=flowers, n=2, flower_n=4)
    elif kind == "fern":
        rr = rng(seed)
        for k in range(9):
            a = k * 2 * math.pi / 9 + rr.uniform(-0.2, 0.2)
            L = r * 2.2
            vs = b.sheet(lambda u, v, a=a, L=L: Vector((x + math.cos(a) * L * u + math.sin(a) * (v - 0.5) * 0.12 * (1 - u),
                                                        y + math.sin(a) * L * u - math.cos(a) * (v - 0.5) * 0.12 * (1 - u),
                                                        zt + 0.05 + 0.35 * u - 0.45 * u * u)), 3, 1, "foliage_fern")
            b.sway(vs, lambda co: 0.6)
    elif kind == "agave":
        plants.agave(b, x, y, zt, r * 1.6, seed, n=9)
    elif kind == "succulent":
        plants.cushion(b, (x, y, zt), r * 0.9, seed, greens="foliage_succulent", flowers=flowers)
    elif kind == "snake":
        rr = rng(seed)
        for k in range(7):
            a = rr.uniform(0, 2 * math.pi)
            hh = rr.uniform(0.35, 0.6) * (r / 0.2)
            dx, dy = math.cos(a) * r * 0.4, math.sin(a) * r * 0.4
            vs = b.sheet(lambda u, v, dx=dx, dy=dy, a=a, hh=hh: Vector((x + dx * v + math.sin(a) * (u - 0.5) * 0.08 * (1 - v),
                                                                       y + dy * v - math.cos(a) * (u - 0.5) * 0.08 * (1 - v),
                                                                       zt + hh * v)), 1, 2, "foliage_agave")
            b.sway(vs, lambda co: 0.3)


def rocking_chair(b, x, y, z, rot, mat="wood_white", cushion="fabric_red"):
    with b.at((x, y, z), rz=rot):
        for sx in (-0.24, 0.24):
            pts = [(sx, -0.42 + 0.84 * k / 6, 0.05 + 0.05 * ((k - 3) / 3) ** 2) for k in range(7)]
            b.tube(pts, 0.022, mat, sides=5)
            b.tube([(sx, 0.2, 0.06), (sx, 0.22, 0.45)], 0.022, mat, sides=5)
            b.tube([(sx, -0.2, 0.06), (sx, -0.22, 0.45), (sx, -0.3, 1.05)], 0.022, mat, sides=5)
            b.tube([(sx, -0.24, 0.66), (sx, 0.24, 0.64)], 0.02, mat, sides=5)
        b.box((0.52, 0.48, 0.05), (0, 0.0, 0.47), mat, bevel=0.01, seg=1)
        for k in range(5):
            b.box((0.06, 0.03, 0.5), (-0.2 + k * 0.1, -0.27, 0.78), mat, bevel=0, rot=(-0.15, 0, 0))
        b.box((0.48, 0.42, 0.06), (0, 0.02, 0.52), cushion, bevel=0.025, seg=1)


def porch_swing(b, x, y, z_ceiling, z_seat=0.45, w=1.4, mat="wood_white", cushion="fabric_sky", rot=0.0, z_floor=0.0):
    """A bench swing hung on chains from the porch ceiling (asset space; faces local +Y)."""
    with b.at((x, y, z_floor), rz=rot):
        zs = z_seat
        b.box((w, 0.5, 0.05), (0, 0, zs), mat, bevel=0.01, seg=1)
        for k in range(7):
            b.box((0.1, 0.03, 0.45), (-w / 2 + 0.12 + k * (w - 0.24) / 6, -0.24, zs + 0.28), mat, bevel=0,
                  rot=(-0.18, 0, 0))
        b.box((w, 0.05, 0.06), (0, -0.28, zs + 0.52), mat, bevel=0.01, seg=1)
        for sx in (-1, 1):
            b.box((0.05, 0.5, 0.05), (sx * w / 2, 0.0, zs + 0.24), mat, bevel=0)
            b.box((0.05, 0.05, 0.25), (sx * w / 2, 0.22, zs + 0.12), mat, bevel=0)
        b.box((w - 0.08, 0.44, 0.07), (0, 0.02, zs + 0.06), cushion, bevel=0.03, seg=1)
        b.box((0.32, 0.12, 0.3), (-w / 2 + 0.3, -0.18, zs + 0.25), "fabric_mustard", bevel=0.05, seg=1,
              rot=(-0.2, 0, 0.15))
        for sx in (-1, 1):
            for sy in (-0.22, 0.22):
                b.cyl(0.008, z_ceiling - z_floor - zs - 0.05, (sx * (w / 2 - 0.02), sy * 0.6, zs + 0.05), "metal_galvdark",
                      n=4, bevel=0)
        for sx in (-1, 1):
            b.box((0.06, 0.06, 0.03), (sx * (w / 2 - 0.02), 0.0, z_ceiling - z_floor - 0.02), "metal_galvdark", bevel=0)


def side_table(b, x, y, z, top="wood_white", things=True, seed="st"):
    b.cyl(0.24, 0.04, (x, y, z + 0.5), top, n=12, bevel=0.01, seg=1)
    for k in range(3):
        a = k * 2 * math.pi / 3
        b.tube([(x + math.cos(a) * 0.18, y + math.sin(a) * 0.18, z), (x + math.cos(a) * 0.12, y + math.sin(a) * 0.12,
                                                                        z + 0.5)], 0.015, top, sides=4)
    if things:
        b.cyl(0.05, 0.1, (x + 0.06, y, z + 0.54), "glass_window", n=8, bevel=0)
        b.cyl(0.045, 0.06, (x + 0.06, y, z + 0.54), "plastic_yellow", n=8, bevel=0)
        b.box((0.2, 0.15, 0.03), (x - 0.08, y + 0.04, z + 0.555), "plastic_navy", bevel=0, rot=(0, 0, 0.3))


def lantern(b, a, z, mat="metal_black", y=0.0, style="lantern"):
    if style == "box":
        # a cheap little coach light: back plate, a glowing glass box, a pyramid cap
        b.box((0.12, 0.03, 0.22), (a, y + 0.015, z), mat, bevel=0)
        b.box((0.03, 0.12, 0.03), (a, y + 0.08, z - 0.04), mat, bevel=0)
        b.box((0.14, 0.14, 0.2), (a, y + 0.15, z), "neon_bulb", bevel=0)
        b.box((0.2, 0.2, 0.08), (a, y + 0.15, z + 0.14), mat, bevel=0, taper=(0.3, 0.3))
        b.box((0.16, 0.16, 0.03), (a, y + 0.15, z - 0.115), mat, bevel=0)
        return
    G.sconce(b, a, z, mat=mat, style=style, y=y)


def stone_face(b, x0, x1, z0, z1, seed, mats=("brick_stone", "brick_stone2", "brick_stone3"), y=0.0, size=0.2,
               depth=0.05):
    """Rubble stones on a face (frame space): flattened lumpy blobs proud of the core."""
    r = rng(seed)
    nx = max(1, int((x1 - x0) / size))
    nz = max(1, int((z1 - z0) / (size * 0.8)))
    for j in range(nz):
        for i in range(nx):
            off = 0.5 * (j % 2)
            xx = x0 + (x1 - x0) * (i + 0.5 + off * 0.5 + r.uniform(-0.12, 0.12)) / (nx + 0.25)
            zz = z0 + (z1 - z0) * (j + 0.5 + r.uniform(-0.1, 0.1)) / nz
            rr = (x1 - x0) / nx * r.uniform(0.5, 0.62)
            b.blob((xx, y + depth * 0.2, zz), rr, r.choice(mats), seed=f"{seed}{i}_{j}", subdiv=0, amp=0.18, freq=2.5,
                   scale=(1.0, depth / rr, (z1 - z0) / nz / (x1 - x0) * nx * 0.95))


def brick_stack(b, x0, x1, y0, y1, z0, z1, mats, seed, course=0.3, jit=0.008, bevel=0.012, taper_to=None):
    """A chimney stack of brick courses: each a box with its own shade and a whisker of offset (asset space)."""
    r = rng(seed)
    n = max(1, int(round((z1 - z0) / course)))
    for k in range(n):
        za = z0 + (z1 - z0) * k / n
        zb = z0 + (z1 - z0) * (k + 1) / n
        dx, dy = r.uniform(-jit, jit), r.uniform(-jit, jit)
        if taper_to:
            t = (k + 0.5) / n
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            wx = (x1 - x0) + ((taper_to[0]) - (x1 - x0)) * t
            wy = (y1 - y0) + ((taper_to[1]) - (y1 - y0)) * t
            b.span(cx - wx / 2 + dx, cx + wx / 2 + dx, cy - wy / 2 + dy, cy + wy / 2 + dy, za, zb + 0.002,
                   _pick(r, mats), bevel=bevel, seg=1)
        else:
            b.span(x0 + dx, x1 + dx, y0 + dy, y1 + dy, za, zb + 0.002, _pick(r, mats), bevel=bevel, seg=1)


def chimney_top(b, cx, cy, wx, wy, z, crown="concrete_light", flue="brick_terracotta", n_flues=1, cap=False,
                cap_mat="metal_galvdark"):
    b.span(cx - wx / 2 - 0.06, cx + wx / 2 + 0.06, cy - wy / 2 - 0.06, cy + wy / 2 + 0.06, z, z + 0.1, crown,
           bevel=0.02, seg=1)
    b.box((wx - 0.04, wy - 0.04, 0.06), (cx, cy, z + 0.12), crown, bevel=0.02, seg=1, taper=(0.85, 0.85))
    for k in range(n_flues):
        fx = cx + (k - (n_flues - 1) / 2) * 0.32
        b.span(fx - 0.12, fx + 0.12, cy - 0.12, cy + 0.12, z + 0.1, z + 0.42, flue, bevel=0.01, seg=1)
        b.span(fx - 0.085, fx + 0.085, cy - 0.085, cy + 0.085, z + 0.38, z + 0.425, "metal_black", bevel=0)
        if cap:
            for sx in (-1, 1):
                for sy in (-1, 1):
                    b.cyl(0.008, 0.18, (fx + sx * 0.1, cy + sy * 0.1, z + 0.42), cap_mat, n=4, bevel=0)
            b.box((0.34, 0.34, 0.03), (fx, cy, z + 0.62), cap_mat, bevel=0.005, seg=1, taper=(0.4, 0.4))


def crawl_vent(b, a, z, w=0.36, h=0.16):
    b.span(a - w / 2 - 0.03, a + w / 2 + 0.03, -0.005, 0.03, z - h / 2 - 0.03, z + h / 2 + 0.03, "metal_galvdark", bevel=0)
    b.span(a - w / 2, a + w / 2, 0.025, 0.035, z - h / 2, z + h / 2, "metal_black", bevel=0)
    for k in range(3):
        xx = a - w / 2 + w * (k + 1) / 4
        b.span(xx - 0.008, xx + 0.008, 0.03, 0.04, z - h / 2, z + h / 2, "metal_galvdark", bevel=0)


def louvre_vent(b, a, z, w=0.6, h=0.5, mat=TRIM, kind="rect"):
    """Attic gable vent (frame space)."""
    if kind == "tri":
        pts = [(a - w / 2, z - h / 2), (a + w / 2, z - h / 2), (a, z + h / 2)]
        b.ext(pts, -0.01, 0.05, mat, axis="Y", bevel=0.01, seg=1)
        b.ext([(a - w / 2 + 0.1, z - h / 2 + 0.07), (a + w / 2 - 0.1, z - h / 2 + 0.07), (a, z + h / 2 - 0.12)], 0.04,
              0.055, "metal_black", axis="Y", bevel=0)
        for k in range(4):
            zz = z - h / 2 + 0.12 + k * (h - 0.25) / 4
            hw = (w / 2 - 0.1) * (1 - (zz - (z - h / 2 + 0.07)) / (h - 0.19))
            if hw > 0.04:
                b.box((2 * hw, 0.02, 0.03), (a, 0.06, zz), mat, bevel=0, rot=(0.6, 0, 0))
        return
    b.span(a - w / 2, a + w / 2, -0.01, 0.05, z - h / 2, z + h / 2, mat, bevel=0.01, seg=1)
    b.span(a - w / 2 + 0.06, a + w / 2 - 0.06, 0.04, 0.055, z - h / 2 + 0.06, z + h / 2 - 0.06, "metal_black", bevel=0)
    n = max(3, int((h - 0.12) / 0.07))
    for k in range(n):
        zz = z - h / 2 + 0.09 + k * (h - 0.16) / (n - 1)
        b.box((w - 0.12, 0.02, 0.03), (a, 0.06, zz), mat, bevel=0, rot=(0.6, 0, 0))


def knee_brace(b, p_wall, p_out, z_top, mat=TRIM, drop=0.9):
    """Craftsman triangular bracket under a rake: a post on the wall, a beam out to the bargeboard, a strut
    (asset space: p_wall and p_out are (x, y) of the wall face and the bargeboard, z_top the beam top)."""
    pw, po = Vector((p_wall[0], p_wall[1], 0)), Vector((p_out[0], p_out[1], 0))
    d = (po - pw)
    L = d.length
    d.normalize()
    ang = math.atan2(d.y, d.x)
    with b.at((pw.x, pw.y, z_top), rz=ang):
        b.span(-0.02, L + 0.08, -0.06, 0.06, -0.16, 0.0, mat, bevel=0)
        b.span(0.0, 0.1, -0.055, 0.055, -drop, -0.1, mat, bevel=0)
        n = Vector((L * 0.7, 0, drop * 0.82))
        b.tube([(0.08, 0, -drop + 0.1), (0.08 + n.x, 0, -drop + 0.1 + n.z)], 0.045, mat, sides=4)


def rafter_tails(b, pl, u0, u1, step=0.6, mat=TRIM, out=None, h=0.12, w=0.07):
    """Exposed rafter ends under the eave overhang (plane space)."""
    s_wall = pl.s_of(0.0)
    s_end = pl.s_of(-(out if out is not None else 0.0))
    n = max(1, int((u1 - u0) / step))
    with b.at(matrix=pl.M):
        for k in range(n + 1):
            u = u0 + (u1 - u0) * k / n
            b.span(u - w / 2, u + w / 2, s_end, s_wall + 0.05, -pl.thick - h, -pl.thick + 0.01, mat, bevel=0)


def foundation(b, x0, x1, y0, y1, h, mat="stucco_found", out=0.04):
    b.span(x0 - out, x1 + out, y0 - out, y1 + out, 0.0, h, mat, bevel=0.015, seg=1, sub=(2.6, 2.6, 0))


def corner_posts(b, x0, x1, y0, y1, z0, z1, mat=TRIM, w=0.15, out=0.045):
    for x, sx in ((x0, -1), (x1, 1)):
        for y, sy in ((y0, -1), (y1, 1)):
            xa, xb = sorted((x + sx * out, x - sx * (w - out)))
            ya, yb = sorted((y + sy * out, y - sy * (w - out)))
            b.span(xa, xb, ya, yb, z0, z1, mat, bevel=0)


def frieze(b, face, W, D, z, h=0.22, mat=TRIM, out=0.045, a0=None, a1=None):
    L = W if face in ("front", "back") else D
    with F.face_frame(b, face, W, D):
        b.span(-L / 2 if a0 is None else a0, L / 2 if a1 is None else a1, -0.01, out, z - h, z + 0.04, mat, bevel=0)


def steps(b, x, y_wall, w, z_top, n, tread=0.3, mat="concrete_step", dir_=1, axis="y"):
    """Solid steps down from a landing at z_top (asset space): n risers, n - 1 treads leaving y_wall toward
    dir_ (axis "y"), or leaving x = y_wall along x (axis "x", ``x`` is then the centre y)."""
    rise = z_top / n
    for j in range(n - 1):
        zt = z_top - (j + 1) * rise
        a0, a1 = sorted((y_wall + dir_ * j * tread, y_wall + dir_ * (j + 1) * tread))
        if axis == "y":
            b.span(x - w / 2, x + w / 2, a0, a1, 0.0, zt, mat, bevel=0.015, seg=1)
        else:
            b.span(a0, a1, x - w / 2, x + w / 2, 0.0, zt, mat, bevel=0.015, seg=1)


def boug_vine(b, path, seed, density=0.42, rad=(0.2, 0.3), every=0.38, trunk=True):
    """Bougainvillea along a path (asset space): clumps of bract cards spaced along it, a woody trunk."""
    r = rng(seed)
    pts = [Vector(p) for p in path]
    if trunk:
        b.tube([tuple(p + Vector((0, 0, -0.1))) for p in pts[:2]], 0.035, "bark_brown", sides=5)
    acc = 0.0
    for p, q in zip(pts, pts[1:]):
        L = (q - p).length
        n = max(1, int(L / every))
        for i in range(n):
            t = (i + r.uniform(0.2, 0.8)) / n
            c = p.lerp(q, t) + Vector((r.uniform(-0.08, 0.08), r.uniform(-0.04, 0.04), r.uniform(-0.08, 0.08)))
            G.boug_cluster(b, tuple(c), r.uniform(*rad), f"{seed}{acc:.2f}_{i}", density=density, leafy=0.3)
        acc += L




def gable_cladding(b, W, zw, pitch, mats, seed, gaps=(), expo=0.19, t=0.035, seg=(0.22, 0.5), band=TRIM, hidden=None):
    """Shingles over a gable triangle (frame space: the gable face, x in [-W/2, W/2], wall top zw) with a
    trim band along its foot."""
    tp = math.tan(pitch)
    zr = zw + 0.07 + (W / 2) * tp

    def width_at(z):
        hw = W / 2 - (z - zw - 0.05) / tp
        return -hw + 0.04, hw - 0.04
    lap_siding(b, W, zw + 0.06, zr - 0.08, list(gaps), mats, seed, expo=expo, t=t, width_at=width_at, seg=seg,
               hidden=hidden)
    if band:
        b.span(-W / 2 - 0.02, W / 2 + 0.02, -0.01, 0.06, zw - 0.02, zw + 0.12, band, bevel=0.01, seg=1)


def front_gable_roof(b, x0, x1, y_wall, y_front, zw, pitch, mats, seed, ov=0.32, rake=0.3, top=None, under="wood_light",
                     weights=None, back_in=0.3, barge=0.14, cover="shingle", **kw):
    """A gable roof whose ridge runs out from a wall (along +Y): a porch or bay roof dying into the house at
    y_wall, its gable facing the street at y_front. Returns the Roof."""
    rf = Roof(x0, x1, y_wall - back_in, y_front, zw, pitch, kind="gable", axis="y", ov=ov, rake=rake, thick=0.15)
    half = (y_front - (y_wall - back_in)) / 2
    for i, (pl, poly, nm) in enumerate(rf.planes):
        # "right" (d = -x) runs u along +y, "left" along -y: keep the front rake, stop at the back
        if nm == "right":
            rf.planes[i] = (pl, [(-half, -ov), (half + rake, -ov), (half + rake, rf.run + 0.02), (-half, rf.run + 0.02)],
                            nm)
        else:
            rf.planes[i] = (pl, [(-half - rake, -ov), (half, -ov), (half, rf.run + 0.02), (-half - rake, rf.run + 0.02)],
                            nm)
    rf.build(b, cover, mats, seed, top=top or mats[0], under=under, edge=TRIM, weights=weights, **kw)
    xc = (x0 + x1) / 2
    if cover == "barrel":
        rf.caps_y = cap_line(b, (xc, y_wall - back_in * 0.6, rf.z_ridge), (xc, y_front + rake, rf.z_ridge), (0, 0, 1),
                             pitch, "barrel", mats, seed + "c", piece=0.42, w=0.16, lift=0.07, weights=weights)
    else:
        cap_line(b, (xc, y_wall - back_in * 0.6, rf.z_ridge), (xc, y_front + rake - 0.03, rf.z_ridge), (0, 0, 1), pitch,
                 "shingle", mats[:3], seed + "c", w=0.2, lift=0.045)
    for pl, poly, nm in rf.planes:
        lo, hi = _range_at(_ccw(list(poly)), -ov + 1e-6, 1)
        if barge:
            fascia_board(b, pl, lo, hi, -ov, TRIM)
        u_front = hi if nm == "right" else lo
        if barge:
            s_lo, s_hi = pl.s_of(-ov) - 0.035, pl.s_of(rf.run)
            with b.at(matrix=pl.M):
                sx = 1 if u_front > 0 else -1
                b.span(u_front - (0.0 if sx > 0 else 0.04), u_front + (0.04 if sx > 0 else 0.0), s_lo, s_hi,
                       -pl.thick - barge, 0.012, TRIM, bevel=0.01, seg=1)
    return rf


# --------------------------------------------------------------------------- #
# house_bungalow_12m: the Craftsman
# --------------------------------------------------------------------------- #

def house_bungalow_12m(b):
    """A Craftsman bungalow: sage lap siding, cream trim and rust sashes, a low front gable in shakes with
    knee braces and exposed rafter tails, a second gable over the deep porch on tapered columns and
    fieldstone piers (a swing at one end, a rocker and a fern at the other), window boxes, a clinker brick
    chimney between two little windows on the side, the side door with the hose and the AC on the driveway
    side (+X), the back stoop and the bins."""
    r = rng("bungalow")
    b.meta["views"] = [dict(eye=(5.0, 11.5, 23.5), target=(0.0, 0.0, 2.0), lens=40, suffix="game"),
                       dict(eye=(-15.0, -14.0, 15.0), target=(0.0, 0.0, 2.0), lens=40, suffix="back")]
    FL, ZW = 0.5, 3.2
    PF = FL - 0.02                                   # porch floor top
    X0, X1, Y0, Y1 = -5.0, 5.0, -5.3, 2.6            # main body wall lines
    W, D = X1 - X0, Y1 - Y0
    cx, cy = (X0 + X1) / 2, (Y0 + Y1) / 2
    sid, gsh, sash = "wood_sage", "wood_sagedeep", "wood_rust"
    shakes = ("wood_shake1", "wood_shake2", "wood_shake3", "wood_shake4")
    sw = (4, 3, 3, 1)
    pitch = math.radians(23)
    door_x = -1.9
    CH = (-1.75, -0.25)                              # chimney (y) on the left wall
    # --- openings (face-local a: front x-cx, back -(x-cx), left y-cy, right -(y-cy))
    o_door = op("front", door_x - cx, 0.98, FL, FL + 2.1, kind="door", depth=0.2, back="wood_door")
    o_f1 = room("front", -3.6 - cx, 1.3, FL + 0.8, FL + 2.1, r)
    o_f2 = room("front", -0.05 - cx, 1.0, FL + 0.8, FL + 2.1, r)
    o_f3 = room("front", 3.05 - cx, 2.5, FL + 0.8, FL + 2.1, r, deep=1.0)
    o_l1 = room("left", -2.25 - cy, 0.6, FL + 1.35, FL + 2.1, r)
    o_l2 = room("left", 0.25 - cy, 0.6, FL + 1.35, FL + 2.1, r)
    o_l3 = room("left", -4.2 - cy, 1.1, FL + 0.8, FL + 2.1, r)
    o_sd = op("right", -(-3.3 - cy), 0.86, FL, FL + 2.1, kind="door", depth=0.16, back="wood_door")
    o_r1 = room("right", -(-1.6 - cy), 1.1, FL + 0.8, FL + 2.1, r)
    o_r2 = room("right", -(1.2 - cy), 1.2, FL + 0.8, FL + 2.1, r)
    o_bd = op("back", -(1.6 - cx), 0.86, FL, FL + 2.1, kind="door", depth=0.16, back="wood_door")
    o_b1 = F.Opening("back", -(0.4 - cx) - 0.6, -(0.4 - cx) + 0.6, FL + 1.05, FL + 2.1, depth=0.16, back="window_warm",
                     kind="window")
    o_b2 = F.Opening("back", -(-2.3 - cx) - 0.35, -(-2.3 - cx) + 0.35, FL + 1.35, FL + 2.1, depth=0.16,
                     back="window_dim", kind="window")
    o_b3 = room("back", -(-4.0 - cx), 1.1, FL + 0.8, FL + 2.1, r)
    ops = [o_door, o_f1, o_f2, o_f3, o_l1, o_l2, o_l3, o_sd, o_r1, o_r2, o_bd, o_b1, o_b2, o_b3]
    walls(b, cx, cy, W, D, 0.0, ZW + 0.05, sid, ops, seed="bung", z_cuts=(FL,))
    foundation(b, X0, X1, Y0, Y1, FL - 0.06)
    # --- siding, trim, windows
    faces = {"front": W, "back": W, "left": D, "right": D}
    with b.at((cx, cy, 0)):
        for face, L in faces.items():
            fops = [o for o in ops if o.face == face]
            gaps = [casing_gap(o) for o in fops]
            if face == "left":
                gaps.append((CH[0] - cy, CH[1] - cy, 0.0, ZW + 0.3))
            hid = None
            if face == "front":
                def hid(xa, xb, za, zb):
                    return xa > -4.9 - cx + 0.3 and xb < 1.1 - cx - 0.3 and za > 2.7
            with F.face_frame(b, face, W, D):
                lap_siding(b, L, FL - 0.04, ZW - 0.2, gaps, sid, f"bsid{face}", expo=0.22, t=0.03,
                           x0=-L / 2 + 0.08, x1=L / 2 - 0.08, hidden=hid)
                b.span(-L / 2, L / 2, -0.01, 0.05, FL - 0.06, FL + 0.05, TRIM, bevel=0)
                for o in fops:
                    if o.kind == "door":
                        continue
                    if o is o_b1 or o is o_b2:
                        G.window(b, o, f"bw{face}{o.a0:.1f}", TRIM, frame=sash,
                                 style=dict(head=None, sill=False, mullions="none", flowers=False, ac=False,
                                            curtains=o is o_b1, curtain_mat="fabric_white", life=0.6))
                        sashes(b, o, sash, "dh", (1, 1))
                        casing(b, o)
                        continue
                    if o is o_f3:
                        # a picture window flanked by two narrow double-hung sashes, a window box below
                        w3 = o.a1 - o.a0
                        G.window(b, o, "bw_pic", TRIM, frame=sash,
                                 style=dict(head=None, sill=False, mullions="none", flowers=False, ac=False,
                                            curtains=True, curtain_mat="fabric_curtain", life=0.5))
                        for sx in (-1, 1):
                            xm = (o.a0 + o.a1) / 2 + sx * w3 * 0.25
                            b.span(xm - 0.04, xm + 0.04, -o.depth + 0.02, -o.depth + 0.11, o.z0, o.z1, sash, bevel=0)
                            xs = (o.a0 + o.a1) / 2 + sx * w3 * 0.375
                            zm = o.z0 + (o.z1 - o.z0) * 0.5
                            b.span(xs - w3 * 0.125, xs + w3 * 0.125, -o.depth + 0.04, -o.depth + 0.11, zm - 0.035,
                                   zm + 0.035, sash, bevel=0)
                        zt = o.z1 - 0.45
                        b.span(o.a0 + w3 * 0.25, o.a1 - w3 * 0.25, -o.depth + 0.03, -o.depth + 0.1, zt - 0.03,
                               zt + 0.03, sash, bevel=0)
                        for k in range(1, 4):
                            xx = o.a0 + w3 * 0.25 + w3 * 0.5 * k / 4
                            b.span(xx - 0.016, xx + 0.016, -o.depth + 0.03, -o.depth + 0.09, zt, o.z1, sash, bevel=0)
                        casing(b, o)
                        window_box(b, o.a0 + 0.1, o.a1 - 0.1, o.z0 - 0.06, "bung_fbx", "foliage_flowerred", TRIM)
                        continue
                    flw = None
                    if face == "front":
                        flw = "foliage_bougpink" if o is o_f1 else "foliage_floweryellow"
                    house_window(b, o, f"bw{face}{o.a0:.1f}", sash, kind="dh", grid=(3 if o.a1 - o.a0 > 0.9 else 2, 1),
                                 flowers=flw, life=0.66 if face == "front" else 0.1)
                # crawlspace vents in the foundation (not under the porch, not at doors)
                nv = max(1, int(L / 4))
                for k in range(nv):
                    a = -L / 2 + L * (k + 0.5) / nv
                    if face == "front" and -5.3 - cx < a < 1.5 - cx:
                        continue
                    if face == "left" and CH[0] - cy - 0.3 < a < CH[1] - cy + 0.3:
                        continue
                    if any(o.a0 - 0.5 < a < o.a1 + 0.5 for o in fops if o.kind == "door"):
                        continue
                    with b.at((0, 0.04, 0)):
                        crawl_vent(b, a, (FL - 0.06) * 0.5)
            frieze(b, face, W, D, ZW - 0.02, h=0.22)
        corner_posts(b, -W / 2, W / 2, -D / 2, D / 2, FL - 0.06, ZW - 0.02)
    # --- the main roof: front gable in shakes, ridge along Y, rafter tails under the side eaves
    rf = Roof(X0, X1, Y0, Y1, ZW, pitch, kind="gable", axis="y", ov=0.75, rake=0.55, thick=0.15)
    rf.build(b, "shingle", shakes, "bung_r", top="wood_shake2", under=TRIM, edge=TRIM, weights=sw, expo=0.3,
             t=(0.03, 0.05), seg=(0.55, 1.25))
    apex_beam(b, rf, 1)
    apex_beam(b, rf, -1)
    rf.caps(b, "shingle", shakes[:3], "bung_rc", w=0.2, lift=0.045)
    rf.fascia(b, TRIM, barge=0.14, eaves=False)
    for side, yy in ((1, Y1), (-1, Y0)):
        gable_wall(b, yy, side, X0, X1, ZW, pitch, gsh, ridge_axis="y")
        face = "front" if side > 0 else "back"
        vz = ZW + 1.05
        tpp = math.tan(math.radians(23))

        def behind_porch(xa, xb, za, zb, tpp=tpp):
            # hidden behind the porch roof (x is the front frame's along = asset x - cx)
            xm = (xa + xb) / 2 + cx
            if not (-4.9 - 0.2 < xa + cx and xb + cx < 1.1 + 0.2):
                return False
            return zb < 2.85 + 0.12 + (3.0 - abs(xm + 1.9)) * tpp - 0.05
        with b.at((cx, cy, 0)):
            with F.face_frame(b, face, W, D):
                if side > 0:
                    gable_cladding(b, W, ZW, pitch, (gsh, gsh, "wood_sage"), f"bg{face}",
                                   gaps=[(-0.45, 0.45, vz - 0.4, vz + 0.4)], seg=(0.3, 0.7), hidden=behind_porch)
                else:
                    gable_cladding(b, W, ZW, pitch, (gsh,), f"bg{face}", gaps=[(-0.45, 0.45, vz - 0.4, vz + 0.4)],
                                   expo=0.24, seg=None)
                louvre_vent(b, 0.0, vz, w=0.8, h=0.65)
        xs = (X1 - 2.3, X1 - 0.35) if side > 0 else (X0 + 0.35, X0 + 2.3, X1 - 2.3, X1 - 0.35)
        for xx in xs:
            v = min(xx - X0, X1 - xx)
            knee_brace(b, (xx, yy), (xx, yy + side * 0.55), ZW + v * math.tan(pitch) - 0.01, TRIM, drop=0.75)
    for nm in ("right", "left"):
        rafter_tails(b, rf.plane(nm)[0], -D / 2 - 0.5, D / 2 + 0.5, step=0.72, out=0.8)
    # --- the porch: fieldstone base, grey boards, steps with stone cheeks and urns
    PX0, PX1, PY0, PY1 = -4.9, 1.1, Y1, 5.0
    pcx = (PX0 + PX1) / 2
    zpe = 2.85
    b.span(PX0, PX1, PY0 - 0.05, PY1, 0.0, FL - 0.09, "brick_stone2", bevel=0.02, seg=1, sub=(1.5, 1.5, 0))
    with F.face_frame(b, "front", 0, 0, offset=(0, PY1, 0)):
        stone_face(b, PX0 + 0.55, door_x - 1.4, 0.03, FL - 0.12, "bung_psf1", size=0.3, depth=0.06)
        stone_face(b, door_x + 1.4, PX1 - 0.55, 0.03, FL - 0.12, "bung_psf2", size=0.3, depth=0.06)
    R.deck(b, PX0 - 0.04, PX1 + 0.04, PY0, PY1 + 0.06, FL - 0.11, mat="wood_porchgrey", plank=0.16, along="y",
           seed="bung_dk")
    steps(b, door_x, PY1 + 0.06, 1.76, PF, 3, tread=0.3, mat="concrete_step")
    for sx in (-1, 1):
        xx = door_x + sx * 1.12
        b.span(xx - 0.22, xx + 0.22, PY1 + 0.06, PY1 + 0.95, 0.0, FL + 0.18, "brick_stone", bevel=0.03, seg=1)
        b.span(xx - 0.26, xx + 0.26, PY1 + 0.03, PY1 + 0.99, FL + 0.18, FL + 0.26, "concrete_light", bevel=0.02, seg=1)
        with F.face_frame(b, "front", 0, 0, offset=(0, PY1 + 0.95, 0)):
            stone_face(b, xx - 0.2, xx + 0.2, 0.03, FL + 0.15, f"bung_ck{sx}", size=0.2, depth=0.05)
        potted(b, xx, PY1 + 0.52, FL + 0.26, f"bung_urn{sx}", kind="bush", r=0.2, h=0.34, pot="glaze_cream",
               flowers="foliage_flowerred" if sx < 0 else "foliage_flowerwhite", greens="boxwood")
    # piers, tapered columns, beams
    zpier = FL + 0.75
    py = PY1 - 0.24
    for k, px in enumerate((PX0 + 0.16, PX1 - 0.16)):
        b.span(px - 0.33, px + 0.33, py - 0.36, py + 0.3, 0.0, zpier, "brick_stone2", bevel=0.03, seg=1)
        with F.face_frame(b, "front", 0, 0, offset=(0, py + 0.3, 0)):
            stone_face(b, px - 0.31, px + 0.31, 0.05, zpier - 0.08, f"bung_pier{k}", size=0.26, depth=0.06)
        b.span(px - 0.37, px + 0.37, py - 0.4, py + 0.34, zpier, zpier + 0.1, "concrete_light", bevel=0.02, seg=1)
        hcol = zpe - 0.32 - zpier - 0.1
        b.box((0.42, 0.42, hcol), (px, py, zpier + 0.1 + hcol / 2), TRIM, bevel=0.02, seg=1, taper=(0.66, 0.66))
        b.span(px - 0.2, px + 0.2, py - 0.2, py + 0.2, zpe - 0.32, zpe - 0.24, TRIM, bevel=0.01, seg=1)
    b.span(PX0, PX1, PY1 - 0.4, PY1, zpe - 0.24, zpe, TRIM, bevel=0.015, seg=1)
    for xx in (PX0, PX1 - 0.3):
        b.span(xx, xx + 0.3, PY0 - 0.05, PY1 - 0.4, zpe - 0.24, zpe, TRIM, bevel=0.015, seg=1)
    # beadboard ceiling with a pendant lantern over the door
    b.span(PX0 + 0.3, PX1 - 0.3, PY0, PY1 - 0.4, zpe - 0.2, zpe - 0.16, "wood_light", bevel=0)
    b.cyl(0.006, 0.35, (door_x, 3.6, zpe - 0.55), "metal_black", n=4, bevel=0)
    b.lathe([(0.0, 0.0), (0.12, 0.0), (0.14, 0.12), (0.1, 0.26), (0.0, 0.3)], (door_x, 3.6, zpe - 0.85), "neon_bulb", n=8)
    b.cyl(0.13, 0.06, (door_x, 3.6, zpe - 0.6), "metal_black", n=8, r2=0.05, bevel=0)
    # railings: between the piers and the steps, and along the open end
    zr0, zr1 = PF + 0.1, PF + 0.84
    runs = [((PX0 + 0.49, py), (door_x - 0.92, py)), ((door_x + 0.92, py), (PX1 - 0.49, py)),
            ((PX0 + 0.16, py - 0.36), (PX0 + 0.16, PY0 + 0.05))]
    for (ax, ay), (bx, by) in runs:
        L = math.hypot(bx - ax, by - ay)
        with b.at((ax, ay, 0), rz=math.atan2(by - ay, bx - ax)):
            b.span(0, L, -0.05, 0.05, zr1, zr1 + 0.06, TRIM, bevel=0.01, seg=1)
            b.span(0, L, -0.035, 0.035, zr0, zr0 + 0.05, TRIM, bevel=0)
            n = int(L / 0.17)
            for k in range(1, n):
                b.span(k * L / n - 0.022, k * L / n + 0.022, -0.022, 0.022, zr0 + 0.05, zr1, TRIM, bevel=0)
    # the porch gable roof, its gable in shingles with a vent, the number on the beam
    ppitch = math.radians(23)
    prf = front_gable_roof(b, PX0, PX1, PY0, PY1, zpe, ppitch, shakes, "bung_pr", top="wood_shake2", weights=sw,
                           expo=0.3, t=(0.03, 0.05), seg=(0.5, 1.15))
    apex_beam(b, prf, 1, out=0.22, w=0.14, h=0.26)
    gable_wall(b, PY1, 1, PX0, PX1, zpe, ppitch, gsh, ridge_axis="y", t=0.3)
    pw = PX1 - PX0
    with F.face_frame(b, "front", 0, 0, offset=(pcx, PY1, 0)):
        gable_cladding(b, pw, zpe, ppitch, (gsh, gsh, "wood_sage"), "bung_pg", gaps=[(-0.35, 0.35, zpe + 0.25,
                                                                                      zpe + 0.85)], seg=(0.3, 0.7))
        louvre_vent(b, 0.0, zpe + 0.55, w=0.62, h=0.5)
        number_plate(b, door_x - pcx, zpe - 0.12, "1427", plate=None, ink="wood_rust", size=0.16)
    for xx in (PX0 + 0.3, PX1 - 0.3):
        v = min(xx - PX0, PX1 - xx)
        knee_brace(b, (xx, PY1), (xx, PY1 + 0.3), zpe + v * math.tan(ppitch) - 0.02, TRIM, drop=0.45)
    half = (PY1 - (PY0 - 0.3)) / 2
    rafter_tails(b, prf.plane("left")[0], -half - 0.25, half - 0.3, step=0.6, out=0.36)
    rafter_tails(b, prf.plane("right")[0], -half + 0.3, half + 0.25, step=0.6, out=0.36)
    # --- porch life
    with b.at((cx, cy, 0)):
        with F.face_frame(b, "front", W, D):
            panel_door(b, o_door, "wood_door", TRIM, style="craftsman")
            casing(b, o_door, TRIM, sill=False)
            lantern(b, o_door.a1 + 0.38, FL + 1.85, mat="metal_black")
            wall_mailbox(b, o_door.a1 + 0.42, FL + 1.25, mat="metal_black", y=0.03)
            G.door_mat(b, (o_door.a0 + o_door.a1) / 2, 0.95, PF + 0.004, text="HELLO", y0=0.03, depth=0.55)
    porch_swing(b, PX0 + 1.2, PY0 + 0.95, zpe - 0.2, z_seat=0.45, w=1.45, mat="wood_white", cushion="fabric_sky",
                rot=-math.pi / 2, z_floor=PF)
    rocking_chair(b, PX1 - 0.95, PY0 + 1.15, PF, rot=math.pi / 2 - 0.35, mat="wood_white", cushion="fabric_red")
    side_table(b, PX1 - 0.55, PY0 + 0.45, PF)
    potted(b, PX1 - 0.5, PY1 - 0.85, PF, "bung_fern", kind="fern", r=0.2, h=0.32, pot="brick_terracotta")
    potted(b, door_x - 0.85, PY0 + 0.4, PF, "bung_snake", kind="snake", r=0.16, h=0.36, pot="glaze_teal")
    # --- the chimney on the left side between the high windows
    chx0, chx1 = X0 - 0.62, X0 + 0.02
    bricks = ("brick_clinker", "brick_clinker2", "brick_clinker3")
    brick_stack(b, chx0, chx1, CH[0], CH[1], 0.0, ZW - 0.5, bricks, "bung_ch1", course=0.3)
    b.box((chx1 - chx0 - 0.02, CH[1] - CH[0], 0.4), ((chx0 + chx1) / 2 + 0.01, (CH[0] + CH[1]) / 2, ZW - 0.3),
          "brick_clinker2", bevel=0.01, seg=1, taper=(1.0, 0.55))
    brick_stack(b, chx0 + 0.04, chx1, -1.4, -0.6, ZW - 0.1, 6.0, bricks, "bung_ch2", course=0.3)
    chimney_top(b, (chx0 + 0.04 + chx1) / 2, -1.0, chx1 - chx0 - 0.04, 0.8, 6.0, n_flues=1, cap=True)
    # --- the driveway side (+X): side door stoop under a little hood, meters, the hose, the AC
    with b.at((cx, cy, 0)):
        with F.face_frame(b, "right", W, D):
            panel_door(b, o_sd, "wood_door", TRIM, style="glass", slot=False)
            casing(b, o_sd, TRIM, sill=False)
            b.span(o_sd.a0 - 0.45, o_sd.a1 + 0.45, 0.0, 0.95, 0.0, PF, "concrete_step", bevel=0.02, seg=1)
            b.span(o_sd.a0 - 0.3, o_sd.a1 + 0.3, 0.95, 1.25, 0.0, PF / 2, "concrete_step", bevel=0.02, seg=1)
            b.span(o_sd.a0 - 0.35, o_sd.a1 + 0.35, 0.0, 0.7, FL + 2.35, FL + 2.43, TRIM, bevel=0.015, seg=1)
            for sx in (o_sd.a0 - 0.25, o_sd.a1 + 0.25):
                b.span(sx - 0.03, sx + 0.03, 0.0, 0.6, FL + 2.2, FL + 2.35, TRIM, bevel=0)
            lantern(b, o_sd.a1 + 0.3, FL + 1.85, mat="metal_black", style="box")
            b.span(0.6, 1.0, 0.0, 0.25, 0.25, 0.75, "metal_galv", bevel=0.03, seg=1)
            b.cyl(0.03, 0.25, (0.8, 0.12, 0.0), "metal_galvdark", n=6, bevel=0)
            b.span(1.35, 1.65, 0.0, 0.14, 1.3, 1.75, "metal_galvdark", bevel=0.015, seg=1)
            b.cyl(0.09, 0.08, (1.5, 0.14, 1.55), "glass_window", n=10, axis="Y", bevel=0)
            b.tube([(1.5, 0.06, 1.75), (1.5, 0.06, ZW - 0.25)], 0.025, "metal_galvdark", sides=5)
    hose_reel(b, X1 + 0.02, -0.4, -math.pi / 2)
    ac_condenser(b, X1 + 0.72, 1.4, rot=-math.pi / 2, gap=0.33, seed="bung_ac")
    # --- the back: stoop, the bins
    with b.at((cx, cy, 0)):
        with F.face_frame(b, "back", W, D):
            panel_door(b, o_bd, "wood_door", TRIM, style="glass", slot=False)
            casing(b, o_bd, TRIM, sill=False)
            b.span(o_bd.a0 - 0.4, o_bd.a1 + 0.4, 0.0, 0.7, 0.0, PF, "wood_porchgrey", bevel=0.02, seg=1)
            b.span(o_bd.a0 - 0.3, o_bd.a1 + 0.3, 0.7, 0.95, 0.0, PF / 2, "wood_porchgrey", bevel=0.02, seg=1)
            lantern(b, o_bd.a0 - 0.3, FL + 1.85, mat="metal_black", style="box")
    for k, (bx_, body) in enumerate(((3.3, "plastic_green"), (4.05, "plastic_blue"))):
        wheelie_bin(b, bx_, Y0 - 0.5, math.pi + (0.06 if k == 2 else 0.0), body=body)
    # foundation shrubs in front of the picture window
    for k, (px, py_) in enumerate(((2.3, Y1 + 0.5), (4.3, Y1 + 0.5))):
        plants.puff_bush(b, (px, py_, 0.0), 0.45, 0.7, f"bung_fs{k}", greens="shrub",
                         flowers="foliage_flowerpurple" if k == 1 else None, n=3, flower_n=5)
    # --- roof life: plumbing vents, a turtle vent, a dish on the back half
    pr_right = rf.plane("right")[0]
    for u, v, h in ((-2.2, 2.4, 0.45), (-3.0, 3.4, 0.35)):
        p = pr_right.world(u, v)
        R.vent_pipe(b, p.x, p.y, p.z - 0.04, h=h, r=0.045, cap="flat")
    pl_left = rf.plane("left")[0]
    p = pl_left.world(2.6, 3.0)
    b.box((0.5, 0.5, 0.16), (p.x, p.y, p.z + 0.06), "metal_galvdark", bevel=0.04, seg=1, rot=(0, -pitch, 0),
          taper=(0.6, 0.6))
    p = pr_right.world(-3.9, 1.6)
    R.satellite_dish(b, p.x, p.y, p.z + 0.02, r=0.36, yaw=-2.2, tilt=0.7, mount="pole")


# --------------------------------------------------------------------------- #
# house_spanish_12m: Spanish revival
# --------------------------------------------------------------------------- #

CLAY = ("brick_clay1", "brick_clay2", "brick_clay3", "brick_clay4", "brick_clay5")
CLAY_W = (4, 3, 2, 2, 1)


def iron_grille(b, o, mat="metal_black", y=0.07, step=0.13):
    """A wrought-iron window grille (frame space): bars, two rails, curls along the top."""
    a0, a1, z0, z1 = o.a0 - 0.05, o.a1 + 0.05, o.z0 - 0.04, o.z1 + 0.04
    n = max(2, int((a1 - a0) / step))
    for k in range(n + 1):
        xx = a0 + (a1 - a0) * k / n
        b.cyl(0.011, z1 - z0, (xx, y, z0), mat, n=4, bevel=0, cap=False)
    for zz in (z0 + 0.12, z1 - 0.12, (z0 + z1) / 2):
        b.span(a0 - 0.02, a1 + 0.02, y - 0.012, y + 0.012, zz - 0.014, zz + 0.014, mat, bevel=0)
    for k in range(n):
        xx = a0 + (a1 - a0) * (k + 0.5) / n
        pts = [(xx - 0.05, y, z1 - 0.12), (xx - 0.05, y, z1 - 0.05), (xx, y, z1 - 0.02), (xx + 0.05, y, z1 - 0.05),
               (xx + 0.05, y, z1 - 0.12)]
        b.tube(pts, 0.008, mat, sides=3, cap=False)
    for xx in (a0 + 0.04, a1 - 0.04):
        b.cyl(0.02, 0.04, (xx, 0.0, z0 + 0.12), mat, n=4, axis="Y", bevel=0)
        b.cyl(0.02, 0.04, (xx, 0.0, z1 - 0.12), mat, n=4, axis="Y", bevel=0)


def clay_vent(b, a, z, r=0.075, mat="brick_clay2"):
    """Three clay pipe ends set in a gable, in a little triangle (frame space)."""
    for dx, dz in ((-0.17, -0.1), (0.17, -0.1), (0.0, 0.17)):
        b.cyl(r, 0.09, (a + dx, -0.02, z + dz), mat, n=8, axis="Y", bevel=0)
        b.cyl(r * 0.7, 0.01, (a + dx, 0.065, z + dz), "metal_black", n=8, axis="Y", bevel=0)


def tile_riser(b, x0, x1, y, z0, z1, seed, mats=("glaze_teal", "glaze_yellow", "glaze_navy", "glaze_white",
                                                    "glaze_teal", "glaze_coral")):
    """A row of glazed decorative tiles on a step riser facing +y (asset space)."""
    r = rng(seed)
    n = max(1, int(round((x1 - x0) / (z1 - z0))))
    w = (x1 - x0) / n
    for k in range(n):
        m = mats[(k + r.randint(0, 1)) % len(mats)] if k % 2 else "glaze_white"
        b.span(x0 + k * w + 0.006, x0 + (k + 1) * w - 0.006, y, y + 0.012, z0 + 0.006, z1 - 0.006, m, bevel=0)
        if k % 2 == 0:
            cx, cz = x0 + (k + 0.5) * w, (z0 + z1) / 2
            b.box((w * 0.42, 0.006, w * 0.42), (cx, y + 0.014, cz), "glaze_navy", bevel=0, rot=(0, math.pi / 4, 0))


def tile_hood(b, x0, x1, y_wall, z_wall, depth, seed, pitch=0.5, d=(0, 1)):
    """A little clay-tile pent roof over a door (asset space; slopes out along +y from the wall)."""
    pl = Plane(((x0 + x1) / 2, y_wall + depth, z_wall - depth * math.tan(pitch)), (0, -1), pitch, thick=0.08)
    half = (x1 - x0) / 2
    poly = [(-half, -0.02), (half, -0.02), (half, depth + 0.02), (-half, depth + 0.02)]
    deck(b, pl, poly, "brick_claypan", "stucco_spanish", "stucco_spanish", sub=None)
    barrel_tiles(b, pl, poly, CLAY, seed, s0=-0.02, pitch_u=0.3, course=0.4, rad=0.1, h=0.085, weights=CLAY_W)
    for sx in (x0 + 0.12, x1 - 0.12):
        b.box((0.08, depth * 0.85, 0.08), (sx, y_wall + depth * 0.42, z_wall - depth * math.tan(pitch) - 0.1),
              "wood_beam", bevel=0)


def house_spanish_12m(b):
    """Spanish revival: warm white stucco, a mottled clay barrel-tile roof, a front-gabled living-room wing
    with a big arched picture window, an arched entry loggia with saltillo pavers and a plank door,
    wrought-iron grilles and lantern, Malibu tiles on the step risers, bougainvillea over the arch,
    terracotta pots, clay pipe vents in the gables, a stucco chimney with an arched cap. The driveway
    side is -X (the side door, meters and the hose); the AC and the bins are behind."""
    r = rng("spanish")
    b.meta["views"] = [dict(eye=(4.0, 12.5, 23.0), target=(0.0, 0.0, 1.8), lens=40, suffix="game"),
                       dict(eye=(15.0, -14.0, 14.0), target=(0.0, 0.0, 1.8), lens=40, suffix="back")]
    wall, sash, beam = "stucco_spanish", "wood_beam", "wood_beam"
    pitch = math.radians(22)
    tp, cp = math.tan(pitch), math.cos(pitch)
    thick = 0.15
    FL, ZW = 0.3, 3.1
    X0, X1, Y0, Y1 = -5.8, 5.8, -5.0, 1.4
    W, D = X1 - X0, Y1 - Y0
    cx, cy = 0.0, (Y0 + Y1) / 2
    run = D / 2
    ov, rake = 0.4, 0.18
    z_ridge = ZW + thick / cp + run * tp
    # the wing: front gable, its ridge as high as the main one, so its walls stand taller
    WX0, WX1, WY0, WY1 = -5.4, -0.6, Y1, 5.0
    wcx, wcy = (WX0 + WX1) / 2, (WY0 + WY1) / 2
    WW, WD = WX1 - WX0, WY1 - WY0
    run_w = WW / 2
    ov_w = 0.35
    ZWW = z_ridge - thick / cp - run_w * tp
    dv = (ZWW - ZW) / tp                     # how far the valleys start behind the main wall line
    # --- openings
    o_lg = op("front", 1.1 - cx, 1.8, FL, FL + 2.35, kind="door", depth=0.35, back=wall, deep=1.4, interior=wall,
              interior_floor="brick_saltillo", interior_ceiling=beam, soft=False)
    o_m1 = room("front", 3.5 - cx, 0.95, FL + 0.75, FL + 2.15, r, depth=0.3)
    o_m2 = room("front", 5.0 - cx, 0.7, FL + 0.75, FL + 2.15, r, depth=0.3)
    o_r1 = room("right", -(-0.4 - cy), 1.0, FL + 0.8, FL + 2.15, r, depth=0.3)
    o_r2 = room("right", -(-3.8 - cy), 1.0, FL + 0.8, FL + 2.15, r, depth=0.3)
    o_l1 = room("left", -0.6 - cy, 1.0, FL + 0.8, FL + 2.15, r, depth=0.3)
    o_sd = op("left", -3.3 - cy, 0.9, FL, FL + 2.15, kind="door", depth=0.25, back="wood_beam")
    o_bd = op("back", -(2.6 - cx), 0.9, FL, FL + 2.15, kind="door", depth=0.25, back="wood_beam")
    o_b1 = F.Opening("back", -(1.2 - cx) - 0.55, -(1.2 - cx) + 0.55, FL + 1.1, FL + 2.15, depth=0.3,
                     back="window_warm", kind="window")
    o_b2 = F.Opening("back", -(-1.6 - cx) - 0.3, -(-1.6 - cx) + 0.3, FL + 1.4, FL + 2.15, depth=0.3,
                     back="window_dim", kind="window")
    o_b3 = room("back", -(-4.0 - cx), 1.1, FL + 0.8, FL + 2.15, r, depth=0.3)
    o_b4 = room("back", -(4.4 - cx), 1.1, FL + 0.8, FL + 2.15, r, depth=0.3)
    ops = [o_lg, o_m1, o_m2, o_r1, o_r2, o_l1, o_sd, o_bd, o_b1, o_b2, o_b3, o_b4]
    walls(b, cx, cy, W, D, 0.0, ZW + 0.05, wall, ops, seed="span", jitter=0.006, corner_r=0.07, z_cuts=(FL,),
          reveal_r=0.03)
    o_pic = room("front", 0.0, 2.3, FL + 0.55, FL + 2.85, r, depth=0.2, deep=1.1)
    o_wl = room("left", 0.2, 0.8, FL + 0.8, FL + 2.15, r, depth=0.3)
    walls(b, wcx, wcy, WW, WD, 0.0, ZWW + 0.05, wall, [o_pic, o_wl], faces=("front", "left", "right"), seed="spanw",
          jitter=0.006, corner_r=0.07, z_cuts=(FL,), reveal_r=0.03)
    # --- the main roof with the wing cut out of its front plane along the valleys
    rf = Roof(X0, X1, Y0, Y1, ZW, pitch, kind="gable", axis="x", ov=ov, rake=rake, thick=thick)
    vmax = run + 0.02
    u0, u1 = -(WX1 + ov_w), -(WX0 - ov_w)       # the wing span in the front plane's u (= -x)
    ur = -wcx
    front_polys = [
        [(-(X1 + rake), -ov), (u0, -ov), (u0, vmax), (-(X1 + rake), vmax)],
        [(u0, dv + WX1 + u0), (ur, dv + WX1 + ur), (ur, vmax), (u0, vmax)],
        [(ur, dv - ur - WX0), (u1, dv - u1 - WX0), (u1, vmax), (ur, vmax)],
        [(u1, -ov), (-(X0 - rake), -ov), (-(X0 - rake), vmax), (u1, vmax)],
    ]
    rf.build(b, "barrel", CLAY, "span_r", top="brick_claypan", under=wall, edge=wall, weights=CLAY_W,
             tile_polys={"front": front_polys}, pitch_u=0.34, course=0.46, rad=0.12, h=0.1)
    rf.caps(b, "barrel", CLAY, "span_rc", w=0.16, lift=0.075, piece=0.42, weights=CLAY_W, inset=0.0)
    for side, xx in ((-1, X0), (1, X1)):
        gable_wall(b, xx, side, Y0, Y1, ZW, pitch, wall, ridge_axis="x", t=0.3)
    # --- the wing roof, cut along the same valleys
    yb = cy                                       # the wing ridge runs back to the main ridge
    rw = Roof(WX0, WX1, yb, WY1, ZWW, pitch, kind="gable", axis="y", ov=ov_w, rake=rake, thick=thick)
    ycw = (yb + WY1) / 2
    uf_l = -(WY1 + rake - ycw)
    uf_r = WY1 + rake - ycw
    vm = run_w + 0.02
    for i, (pl, poly, nm) in enumerate(rw.planes):
        if nm == "left":        # u = -(y - ycw); visible where u < (ycw - Y1 + dv) + v
            k0 = ycw - Y1 + dv
            rw.planes[i] = (pl, [(uf_l, -ov_w), (k0 - ov_w, -ov_w), (k0 + vm, vm), (uf_l, vm)], nm)
        else:                   # u = y - ycw; visible where u > (Y1 - dv - ycw) - v
            k0 = Y1 - dv - ycw
            rw.planes[i] = (pl, [(k0 + ov_w, -ov_w), (uf_r, -ov_w), (uf_r, vm), (k0 - vm, vm)], nm)
    rw.build(b, "barrel", CLAY, "span_w", top="brick_claypan", under=wall, edge=wall, weights=CLAY_W, pitch_u=0.34,
             course=0.46, rad=0.12, h=0.1)
    cap_line(b, (wcx, yb + 0.05, z_ridge), (wcx, WY1 + rake, z_ridge), (0, 0, 1), pitch, "barrel", CLAY, "span_wc",
             piece=0.42, w=0.16, lift=0.075, weights=CLAY_W)
    gable_wall(b, WY1, 1, WX0, WX1, ZWW, pitch, wall, ridge_axis="y", t=0.3)
    # valley flashings: from the wing's eave corners up to the ridge junction
    plm = rf.plane("front")[0]
    for (ua, ub) in ((u0, ur), (u1, ur)):
        pts = []
        for k in range(7):
            u = ua + (ub - ua) * k / 6
            v = dv + WX1 + u if ua == u0 else dv - u - WX0
            pts.append(tuple(plm.world(u, v, 0.0)))
        kv = tp / math.sqrt(2.0) * 0.2
        b.sweep([(-0.2, 0.115 + kv), (0.0, 0.115), (0.2, 0.115 + kv), (0.2, 0.085 + kv), (0.0, 0.085),
                 (-0.2, 0.085 + kv)], pts, "brick_claypan", up=(0, 0, 1))
    # fill the slots between the main roof and the wing's eaves where the wing walls end
    for xx, side in ((WX0, 1), (WX1, -1)):
        poly = [(Y1 + 0.02, ZW - 0.1), (Y1 + 0.02, ZWW + 0.06), (Y1 - dv - 0.15, ZWW + 0.06)]
        x_in = xx + side * 0.25
        b.ext(poly, min(xx, x_in), max(xx, x_in), wall, axis="X", bevel=0)
    # rafter tails (vigas) under the eaves
    rafter_tails(b, plm, -(X1 + rake) + 0.2, u0 - 0.2, step=0.7, mat=beam, out=0.43, h=0.1, w=0.09)
    rafter_tails(b, plm, u1 + 0.05, -(X0 - rake) - 0.05, step=0.7, mat=beam, out=0.43, h=0.1, w=0.09)
    rafter_tails(b, rf.plane("back")[0], -(X1 - 0.2), X1 - 0.2, step=0.7, mat=beam, out=0.43, h=0.1, w=0.09)
    for nm in ("left", "right"):
        pl = rw.plane(nm)[0]
        lo, hi = (uf_l + 0.2, ycw - Y1 + dv - 0.6) if nm == "left" else (Y1 - dv - ycw + 0.6, uf_r - 0.2)
        rafter_tails(b, pl, lo, hi, step=0.7, mat=beam, out=0.38, h=0.1, w=0.09)
    # --- the wing front: arched picture window, clay vent, house tile
    with b.at((wcx, wcy, 0)):
        with F.face_frame(b, "front", WW, WD):
            o = o_pic
            G.window(b, o, "sp_pic", wall, frame=sash, style=dict(head=None, sill=False, mullions="none", flowers=False,
                                                                ac=False, curtains=True, curtain_mat="fabric_curtain",
                                                                life=0.66))
            w3 = o.a1 - o.a0
            zs = o.z1 - w3 / 2
            for xm in (o.a0 + w3 / 3, o.a0 + 2 * w3 / 3):
                b.span(xm - 0.03, xm + 0.03, -o.depth + 0.02, -o.depth + 0.1, o.z0, o.z1, sash, bevel=0)
            b.span(o.a0, o.a1, -o.depth + 0.02, -o.depth + 0.1, zs - 0.03, zs + 0.03, sash, bevel=0)
            b.span(o.a0, o.a1, -o.depth + 0.02, -o.depth + 0.1, o.z0 + 0.75 - 0.025, o.z0 + 0.75 + 0.025, sash, bevel=0)
            arch_fill(b, o, w3 / 2, wall, y0=-o.depth + 0.1, trim=sash)
            b.span(o.a0 - 0.08, o.a1 + 0.08, -0.04, 0.1, o.z0 - 0.08, o.z0 + 0.005, "brick_saltillo", bevel=0.015, seg=1)
            clay_vent(b, 0.0, ZWW + 0.62)
            # a planter bench of geraniums under the window
            b.span(o.a0 - 0.1, o.a1 + 0.1, 0.0, 0.42, 0.0, 0.42, wall, bevel=0.04, seg=1)
            b.span(o.a0 - 0.05, o.a1 + 0.05, 0.05, 0.37, 0.41, 0.44, "soil_mulch", bevel=0)
            for k in range(4):
                xx = o.a0 + (w3 + 0.1) * (k + 0.5) / 4 - 0.05
                plants.puff_bush(b, (xx, 0.21, 0.42), 0.22, 0.34, f"sp_ger{k}", greens="shrub",
                                 flowers="foliage_flowerred" if k % 2 == 0 else "foliage_bougpink", n=2, flower_n=4)
        with F.face_frame(b, "left", WW, WD):
            o = o_wl
            house_window(b, o, "sp_wl", sash, kind="casement", cased=False, sill_mat="brick_saltillo", life=0.1)
            iron_grille(b, o)
    # --- the main front: the loggia, the grilled windows
    with b.at((cx, cy, 0)):
        with F.face_frame(b, "front", W, D):
            o = o_lg
            arch_fill(b, o, 0.8, wall, y0=-o.depth - 0.01)
            yb_ = -o.depth - o.opts["deep"]
            with b.at((0, yb_, 0)):
                dop = F.Opening("front", 0.62, 1.58, FL, FL + 2.12, depth=0.0, kind="door")
                panel_door(b, dop, "wood_beam", "wood_beam", style="plank", knob="metal_black", slot=False)
                wall_mailbox(b, 0.3, FL + 1.3, mat="metal_black")
                b.span(1.75, 1.95, 0.0, 0.03, FL + 1.35, FL + 1.65, "glaze_white", bevel=0)
            # beams across the loggia ceiling and a hanging lantern
            for k in range(3):
                xx = o.a0 + 0.3 + k * (o.a1 - o.a0 - 0.6) / 2
                b.span(xx - 0.06, xx + 0.06, yb_, -0.05, o.z1 - 0.14, o.z1 + 0.01, beam, bevel=0)
            ac_ = (o.a0 + o.a1) / 2
            b.cyl(0.008, 0.35, (ac_, -0.95, o.z1 - 0.35), "metal_black", n=4, bevel=0)
            lantern(b, ac_, o.z1 - 0.5, mat="metal_black", y=-1.1, style="box")
            potted(b, o.a0 + 0.28, -1.5, FL, "sp_lgp", kind="snake", r=0.15, h=0.34, pot="glaze_teal")
            G.door_mat(b, 1.1, 0.95, FL + 0.004, y0=yb_ + 0.15, depth=0.55, text=None, mat="fabric_rug")
            lantern(b, o.a1 + 0.35, FL + 2.05, mat="metal_black")
            # the house number on a painted tile
            b.span(o.a1 + 0.2, o.a1 + 0.62, -0.005, 0.02, FL + 1.25, FL + 1.53, "glaze_white", bevel=0)
            b.span(o.a1 + 0.17, o.a1 + 0.65, -0.008, 0.012, FL + 1.22, FL + 1.56, "glaze_navy", bevel=0)
            number_plate(b, o.a1 + 0.41, FL + 1.39, "2218", plate=None, ink="glaze_navy", size=0.085, y=0.02)
            for o in (o_m1, o_m2):
                house_window(b, o, f"sp_m{o.a0:.1f}", sash, kind="casement", cased=False, sill_mat="brick_saltillo",
                             life=0.66, curtains="fabric_white")
                iron_grille(b, o)
        # the sides and back
        for face, oo in (("right", (o_r1, o_r2)), ("left", (o_l1,)), ("back", (o_b3, o_b4))):
            with F.face_frame(b, face, W, D):
                for o in oo:
                    house_window(b, o, f"sp_{face}{o.a0:.1f}", sash, kind="casement", cased=False,
                                 sill_mat="brick_saltillo", life=0.1)
        with F.face_frame(b, "back", W, D):
            for o in (o_b1, o_b2):
                G.window(b, o, f"sp_b{o.a0:.1f}", wall, frame=sash, style=dict(head=None, sill=False, mullions="none",
                                                                              flowers=False, ac=False,
                                                                              curtains=o is o_b1, life=0.6))
                sashes(b, o, sash, "casement")
                b.span(o.a0 - 0.06, o.a1 + 0.06, -0.06, 0.08, o.z0 - 0.07, o.z0 + 0.005, "brick_saltillo", bevel=0)
            iron_grille(b, o_b2, step=0.12)
            panel_door(b, o_bd, "wood_beam", "wood_beam", style="glass", knob="metal_black", slot=False)
            lantern(b, o_bd.a0 - 0.3, FL + 1.95, mat="metal_black", style="box")
            b.span(o_bd.a0 - 0.35, o_bd.a1 + 0.35, 0.0, 0.7, 0.0, FL, "brick_saltillo", bevel=0.02, seg=1)
            # the water heater closet
            b.span(-0.1, 0.7, 0.0, 0.62, 0.0, 2.05, wall, bevel=0.04, seg=1)
            b.span(0.0, 0.6, 0.62, 0.64, 0.12, 1.85, "wood_beam", bevel=0)
            for k in range(8):
                b.box((0.52, 0.02, 0.03), (0.3, 0.65, 0.4 + k * 0.17), "wood_beam", bevel=0, rot=(0.5, 0, 0))
            b.span(-0.15, 0.75, -0.02, 0.68, 2.05, 2.12, "brick_saltillo", bevel=0.01, seg=1)
            b.cyl(0.04, 1.0, (0.45, 0.3, 2.1), "metal_galvdark", n=6, bevel=0)
        with F.face_frame(b, "left", W, D):
            o = o_sd
            panel_door(b, o, "wood_beam", "wood_beam", style="glass", knob="metal_black", slot=False)
            b.span(o.a0 - 0.35, o.a1 + 0.35, 0.0, 0.7, 0.0, FL, "brick_saltillo", bevel=0.02, seg=1)
            lantern(b, o.a1 + 0.3, FL + 1.95, mat="metal_black", style="box")
            b.span(-1.0, -0.6, 0.0, 0.25, 0.2, 0.7, "metal_galv", bevel=0.03, seg=1)
            b.cyl(0.03, 0.2, (-0.8, 0.12, 0.0), "metal_galvdark", n=6, bevel=0)
            b.span(-0.2, 0.1, 0.0, 0.14, 1.3, 1.75, "metal_galvdark", bevel=0.015, seg=1)
            b.cyl(0.09, 0.08, (-0.05, 0.14, 1.55), "glass_window", n=10, axis="Y", bevel=0)
            b.tube([(-0.05, 0.06, 1.75), (-0.05, 0.06, ZW - 0.2)], 0.025, "metal_galvdark", sides=5)
    hose_reel(b, X0 - 0.02, 0.5, math.pi / 2)
    # --- steps with Malibu tile risers, pots, bougainvillea over the arch
    lx = 1.1
    steps(b, lx, Y1, 2.3, FL, 2, tread=0.34, mat="brick_saltillo")
    tile_riser(b, lx - 1.13, lx + 1.13, Y1 + 0.34, 0.0, FL / 2, "span_t1")
    tile_riser(b, o_lg.a0 + 0.02, o_lg.a1 - 0.02, Y1 + 0.012, FL / 2, FL, "span_t2")
    terracotta_pot(b, lx + 1.6, Y1 + 0.45, 0.0, r=0.3, h=0.55)
    plants.agave(b, lx + 1.6, Y1 + 0.45, 0.5, 0.55, "span_ag1", n=10)
    potted(b, lx - 1.45, Y1 + 0.35, 0.0, "span_p2", kind="bush", r=0.22, h=0.4, flowers="foliage_flowerred")
    potted(b, lx + 2.2, Y1 + 0.3, 0.0, "span_p3", kind="succulent", r=0.16, h=0.26)
    boug_vine(b, [(-0.4, Y1 + 0.18, 0.05), (-0.38, Y1 + 0.2, 1.3), (-0.3, Y1 + 0.22, 2.4), (0.4, Y1 + 0.25, 2.95),
                  (1.4, Y1 + 0.25, 3.05), (2.4, Y1 + 0.22, 2.9)], "span_boug", density=0.4, rad=(0.2, 0.3),
              every=0.5)
    boug_vine(b, [(WX0 + 0.12, WY1 + 0.18, 0.05), (WX0 + 0.1, WY1 + 0.2, 1.5), (WX0 + 0.15, WY1 + 0.22, 2.7),
                  (WX0 + 0.8, WY1 + 0.24, 3.25)], "span_boug2", density=0.38, rad=(0.2, 0.28), every=0.5)
    # --- the chimney on the right gable: stucco stack, an arched cap with a little tile roof
    cyc = cy
    b.span(X1 - 0.02, X1 + 0.62, cyc - 0.65, cyc + 0.65, 0.0, ZW - 0.4, wall, bevel=0.06, seg=2, sub=(0, 0, 1.5))
    b.box((0.64, 1.3, 0.45), (X1 + 0.3, cyc, ZW - 0.4 + 0.225), wall, bevel=0.04, seg=1, taper=(0.85, 0.66))
    zc0, zc1 = ZW - 0.2, z_ridge + 0.85
    b.span(X1 - 0.02, X1 + 0.52, cyc - 0.42, cyc + 0.42, zc0, zc1, wall, bevel=0.05, seg=2, sub=(0, 0, 1.5))
    b.span(X1 - 0.08, X1 + 0.58, cyc - 0.48, cyc + 0.48, zc1, zc1 + 0.08, wall, bevel=0.03, seg=1)
    b.span(X1 - 0.02, X1 + 0.52, cyc - 0.42, cyc + 0.42, zc1 + 0.08, zc1 + 0.48, wall, bevel=0.03, seg=1)
    for sy in (-0.2, 0.2):
        b.span(X1 + 0.515, X1 + 0.53, cyc + sy - 0.09, cyc + sy + 0.09, zc1 + 0.16, zc1 + 0.4, "metal_black", bevel=0)
        b.span(X1 - 0.035, X1 - 0.02, cyc + sy - 0.09, cyc + sy + 0.09, zc1 + 0.16, zc1 + 0.4, "metal_black", bevel=0)
    for sx in (X1 + 0.25,):
        for side in (-1, 1):
            yy = cyc + side * 0.42
            b.span(sx - 0.09, sx + 0.09, min(yy, yy + side * 0.015), max(yy, yy + side * 0.015), zc1 + 0.16, zc1 + 0.4,
                   "metal_black", bevel=0)
    b.box((0.78, 1.08, 0.3), (X1 + 0.25, cyc, zc1 + 0.48 + 0.15), "brick_clay2", bevel=0.02, seg=1, taper=(0.15, 0.45))
    # --- the back: AC and bins, a vent stack and a little dish on the back slope
    ac_condenser(b, -3.4, Y0 - 0.72, rot=math.pi, gap=0.33, seed="span_ac")
    for k, (bx_, body) in enumerate(((4.75, "plastic_green"), (5.45, "plastic_blue"))):
        wheelie_bin(b, bx_, Y0 - 0.5, math.pi, body=body)
    plb = rf.plane("back")[0]
    for u, v, h in ((1.8, 1.6, 0.4), (-1.0, 2.2, 0.5)):
        p = plb.world(u, v)
        R.vent_pipe(b, p.x, p.y, p.z + 0.02, h=h, r=0.045, cap="cone")


# --------------------------------------------------------------------------- #
# house_ranch_16m: mid-century ranch
# --------------------------------------------------------------------------- #

ASH = ("roof_ash1", "roof_ash2", "roof_ash3", "roof_ash4")
ASH_W = (4, 3, 3, 1)


def breeze_screen(b, a0, a1, z0, z1, seed, cell=0.32, t=0.14, mat="stucco_breeze", axis="x", at=0.0):
    """A breeze-block screen wall: a lattice of block edges with a diamond in every cell (asset space; the
    wall runs along ``axis`` at the other coordinate ``at``)."""
    nx = max(1, int(round((a1 - a0) / cell)))
    nz = max(1, int(round((z1 - z0) / cell)))
    cw, ch = (a1 - a0) / nx, (z1 - z0) / nz
    e = 0.035

    def box(x0, x1, za, zb, mat_=mat):
        if axis == "x":
            b.span(x0, x1, at - t / 2, at + t / 2, za, zb, mat_, bevel=0)
        else:
            b.span(at - t / 2, at + t / 2, x0, x1, za, zb, mat_, bevel=0)
    for i in range(nx + 1):
        x = a0 + i * cw
        box(x - e, x + e, z0, z1)
    for j in range(nz + 1):
        z = z0 + j * ch
        box(a0 - e, a1 + e, z - e, z + e)
    for i in range(nx):
        for j in range(nz):
            x = a0 + (i + 0.5) * cw
            z = z0 + (j + 0.5) * ch
            sz = min(cw, ch) * 0.5
            if axis == "x":
                b.box((sz, t * 0.92, sz), (x, at, z), mat, bevel=0, rot=(0, math.pi / 4, 0))
            else:
                b.box((t * 0.92, sz, sz), (at, x, z), mat, bevel=0, rot=(math.pi / 4, 0, 0))
    box(a0 - 0.06, a1 + 0.06, z1, z1 + 0.06, "concrete_light")


def brick_courses(b, a0, a1, z0, z1, mats, seed, y=0.0, course=0.1, brick=0.42, depth=0.05):
    """Roman brick courses on a face (frame space): long thin bricks, joints staggered course by course."""
    r = rng(seed)
    n = max(1, int(round((z1 - z0) / course)))
    ch = (z1 - z0) / n
    for j in range(n):
        x = a0 - (brick * 0.5 if j % 2 else 0.0)
        while x < a1 - 0.02:
            xa, xb = max(x, a0), min(x + brick, a1)
            if xb - xa > 0.05:
                b.span(xa + 0.004, xb - 0.004, y, y + depth * r.uniform(0.85, 1.0), z0 + j * ch + 0.006,
                       z0 + (j + 1) * ch - 0.006, _pick(r, mats), bevel=0)
            x += brick


def solar_array(b, pl, u0, v0, cols, rows, seed, pw=1.0, ph=1.62, gap=0.04):
    """Solar panels on rails above a roof plane (plane space): dark glass on aluminium frames."""
    with b.at(matrix=pl.M):
        s0 = pl.s_of(v0)
        for j in range(rows):
            sa = s0 + j * (ph + 0.12)
            for sr in (sa + 0.3, sa + ph - 0.3):
                b.span(u0 - 0.1, u0 + cols * (pw + gap) + 0.06, sr - 0.025, sr + 0.025, 0.03, 0.09, "metal_galv", bevel=0)
            for i in range(cols):
                ua = u0 + i * (pw + gap)
                b.span(ua, ua + pw, sa, sa + ph, 0.09, 0.13, "metal_galv", bevel=0)
                b.span(ua + 0.03, ua + pw - 0.03, sa + 0.03, sa + ph - 0.03, 0.13, 0.137, "glass_solar", bevel=0)
                for k in (1, 2):
                    b.span(ua + pw * k / 3 - 0.006, ua + pw * k / 3 + 0.006, sa + 0.03, sa + ph - 0.03, 0.137, 0.142,
                           "metal_galvdark", bevel=0)


def turbine_vent(b, x, y, z):
    """A whirlybird roof vent."""
    b.cyl(0.13, 0.25, (x, y, z - 0.05), "metal_galv", n=8, bevel=0)
    b.lathe([(0.2, 0.0), (0.22, 0.12), (0.17, 0.24), (0.06, 0.3), (0.0, 0.31)], (x, y, z + 0.2), "metal_galv", n=10)
    for k in range(5):
        a = k * 2 * math.pi / 5
        b.box((0.02, 0.06, 0.22), (x + math.cos(a) * 0.21, y + math.sin(a) * 0.21, z + 0.31), "metal_galvdark", bevel=0,
              rot=(0, 0.4, a))


def starburst(b, a, z, r=0.45, mat="brass_polished", y=0.0):
    """The atomic-age starburst ornament (frame space)."""
    b.cyl(0.07, 0.05, (a, y, z), mat, n=8, axis="Y", bevel=0)
    for k in range(8):
        ang = k * math.pi / 4
        L = r * (1.0 if k % 2 == 0 else 0.62)
        b.box((L, 0.02, 0.022), (a + math.cos(ang) * L / 2, y + 0.02, z + math.sin(ang) * L / 2), mat, bevel=0,
              rot=(0, -ang, 0))
        b.octa((a + math.cos(ang) * L, y + 0.02, z + math.sin(ang) * L), 0.028, mat)


def house_ranch_16m(b):
    """A mid-century ranch: one long low hip roof in pale grey shingles over the house and an open carport,
    warm cream stucco, a big picture window over a roman-brick planter of succulents, teal board-and-batten
    on the bedroom wing with a ribbon of high windows, a recessed entry with an orange front door behind a
    breeze-block screen, a starburst and big house numbers, a breeze-block screen closing the back of the
    carport (storage cabinets, the bins, a basketball hoop over the front), solar panels on the back slope,
    a roman-brick chimney, gutters and downspouts, a back patio with a lounger. The carport (+X) is where a
    car parks; the driveway runs in from the street to it."""
    r = rng("ranch")
    b.meta["views"] = [dict(eye=(4.0, 13.5, 25.0), target=(0.0, 0.0, 1.5), lens=36, suffix="game"),
                       dict(eye=(-16.0, -16.0, 14.0), target=(0.0, 0.0, 1.5), lens=38, suffix="back")]
    wall, frame_m = "stucco_ranch", "metal_white"
    pitch = math.radians(14)
    FL, ZW = 0.25, 2.75
    RX0, RX1, Y0, Y1 = -7.6, 7.6, -4.0, 3.6      # the roof's wall lines
    HX1 = 3.0                                     # the house ends here; the carport runs to RX1
    hx0, hx1 = RX0, HX1
    W, D = hx1 - hx0, Y1 - Y0
    cx, cy = (hx0 + hx1) / 2, (Y0 + Y1) / 2
    ov = 0.9
    # --- openings
    o_pic = room("front", -5.3 - cx, 3.2, FL + 0.45, ZW - 0.3, r, depth=0.14, deep=1.2)
    o_ent = op("front", -1.9 - cx, 1.8, FL, ZW - 0.22, kind="door", depth=0.2, back=wall, deep=1.15, interior=wall,
               interior_floor="terrazzo_cream", interior_ceiling="wood_light", soft=False)
    o_rib = room("front", 1.15 - cx, 2.9, FL + 1.55, FL + 2.2, r, depth=0.14, deep=0.6)
    o_l1 = room("left", 1.6 - cy, 1.4, FL + 0.9, FL + 2.2, r, depth=0.14)
    o_l2 = room("left", -2.0 - cy, 1.4, FL + 0.9, FL + 2.2, r, depth=0.14)
    o_sl = room("back", -(-5.2 - cx), 2.3, FL, FL + 2.15, r, depth=0.14, deep=1.0)
    o_k = F.Opening("back", -(-1.3 - cx) - 0.7, -(-1.3 - cx) + 0.7, FL + 1.1, FL + 2.2, depth=0.14, back="window_warm",
                    kind="window")
    o_bt = F.Opening("back", -(0.9 - cx) - 0.35, -(0.9 - cx) + 0.35, FL + 1.55, FL + 2.2, depth=0.14, back="window_dim",
                     kind="window")
    o_b2 = room("back", -(2.2 - cx), 1.0, FL + 0.9, FL + 2.2, r, depth=0.14)
    o_ud = op("right", -(1.2 - cy), 0.9, FL, FL + 2.1, kind="door", depth=0.14, back="wood_light")
    ops = [o_pic, o_ent, o_rib, o_l1, o_l2, o_sl, o_k, o_bt, o_b2, o_ud]
    walls(b, cx, cy, W, D, 0.0, ZW + 0.05, wall, ops, seed="ranch", jitter=0.004, corner_r=0.04, z_cuts=(FL,))
    # a low painted foundation band round the house (the carport side faces the slab)
    b.span(hx0 - 0.03, hx1 + 0.03, Y0 - 0.03, Y1 + 0.03, 0.0, FL - 0.03, "stucco_found", bevel=0.01, seg=1,
           sub=(3.0, 3.0, 0))
    # --- the long hip roof
    rf = Roof(RX0, RX1, Y0, Y1, ZW, pitch, kind="hip", axis="x", ov=ov, thick=0.15)
    rf.build(b, "shingle", ASH, "ranch_r", top="roof_ash2", under="stucco_breeze", edge="wood_white", weights=ASH_W,
             expo=0.3, t=(0.025, 0.04), seg=(0.6, 1.35))
    rf.caps(b, "shingle", ASH[:3], "ranch_rc", w=0.19, lift=0.04, piece=0.5)
    ends = rf.fascia(b, "wood_white", gutters=True, gutter_mat="metal_white", rakes=False)
    # downspouts at the front-left corner and the carport's front post, the back corners
    for nm, pl, e0, e1 in ends:
        if nm == "front":
            # u runs -x: e0 is the +x end
            top_r = pl.world(-(RX1 - 0.15 - rf.xc), -ov) - pl.d * 0.11 + Vector((0, 0, -0.14))
            top_l = pl.world(-(RX0 + 0.15 - rf.xc), -ov) - pl.d * 0.11 + Vector((0, 0, -0.14))
            downspout(b, top_l, (RX0 - 0.0, Y1), (0, 1), mat="metal_white")
            downspout(b, top_r, (RX1 - 0.08, Y1 - 0.05), (0, 1), mat="metal_white")
        if nm == "back":
            top = pl.world(RX0 + 0.15 - rf.xc, -ov) - pl.d * 0.11 + Vector((0, 0, -0.14))
            downspout(b, top, (RX0, Y0), (0, -1), mat="metal_white")
    # --- the carport: perimeter beams on steel posts, a soffit ceiling, the slab, screen, cabinets, hoop
    bm_ = "wood_white"
    b.span(HX1, RX1, Y1 - 0.2, Y1, ZW - 0.3, ZW + 0.05, bm_, bevel=0.01, seg=1)
    b.span(HX1, RX1, Y0, Y0 + 0.2, ZW - 0.3, ZW + 0.05, bm_, bevel=0.01, seg=1)
    b.span(RX1 - 0.2, RX1, Y0 + 0.2, Y1 - 0.2, ZW - 0.3, ZW + 0.05, bm_, bevel=0.01, seg=1)
    b.span(HX1, RX1 - 0.2, Y0 + 0.2, Y1 - 0.2, ZW - 0.29, ZW - 0.25, "stucco_breeze", bevel=0, sub=(2.4, 2.4, 0))
    for py in (Y1 - 0.12, -0.2, Y0 + 0.12):
        b.cyl(0.055, ZW - 0.3, (RX1 - 0.1, py, 0.0), "metal_black", n=8, bevel=0)
        b.box((0.2, 0.2, 0.02), (RX1 - 0.1, py, 0.04), "metal_black", bevel=0)
    b.span(HX1, RX1 + 0.1, Y0 - 0.05, Y1 + ov - 0.05, 0.0, 0.035, "concrete_slab", bevel=0.01, seg=1, sub=(2.5, 2.5, 0))
    R.decal_patch(b, 5.3, 0.6, 0.035, 1.0, 1.6, "asphalt_oil", "ranch_oil", rot=0.1, lift=0.006)
    breeze_screen(b, HX1 + 0.1, RX1 - 0.25, 0.035, ZW - 0.36, "ranch_bs2", cell=0.4, axis="x", at=Y0 + 0.1)
    # storage cabinets on the house wall, the utility door
    for k in range(4):
        ya, yb = -3.7 + k * 0.7, -3.7 + (k + 1) * 0.7 - 0.02
        b.span(HX1, HX1 + 0.55, ya, yb, 0.2, 2.2, "wood_light", bevel=0.01, seg=1)
        b.span(HX1 + 0.55, HX1 + 0.57, (ya + yb) / 2 - 0.01, (ya + yb) / 2 + 0.01, 1.0, 1.25, "metal_black", bevel=0)
    b.span(HX1, HX1 + 0.6, -3.72, -0.88, 0.0, 0.2, "wood_batten", bevel=0.01, seg=1)
    with b.at((cx, cy, 0)):
        with F.face_frame(b, "right", W, D):
            panel_door(b, o_ud, "wood_light", "wood_white", style="glass", knob="chrome_bright", slot=False)
            b.span(o_ud.a0 - 0.25, o_ud.a1 + 0.25, 0.0, 0.5, 0.0, FL, "concrete_step", bevel=0.015, seg=1)
            lantern(b, o_ud.a0 - 0.3, FL + 1.9, mat="metal_black", style="box")
    wheelie_bin(b, RX1 - 0.65, Y0 + 0.75, -math.pi / 2, body="plastic_green")
    wheelie_bin(b, RX1 - 0.65, Y0 + 1.5, -math.pi / 2, body="plastic_blue")
    # the hoop over the carport front
    hx, hy = 5.3, Y1 + ov + 0.06
    zf = rf.z_eave
    b.span(hx - 0.55, hx + 0.55, hy, hy + 0.03, zf - 0.25, zf + 0.5, "plastic_white", bevel=0.01, seg=1)
    for (xa, xb, za, zb) in ((hx - 0.2, hx + 0.2, zf + 0.0, zf + 0.025), (hx - 0.2, hx + 0.2, zf + 0.27, zf + 0.295),
                             (hx - 0.2, hx - 0.175, zf, zf + 0.295), (hx + 0.175, hx + 0.2, zf, zf + 0.295)):
        b.span(xa, xb, hy + 0.03, hy + 0.036, za, zb, "plastic_orange", bevel=0)
    b.ring(0.21, 0.23, -0.012, 0.012, (hx, hy + 0.27, zf + 0.02), "metal_red", n=12)
    b.lathe([(0.22, 0.0), (0.14, -0.38)], (hx, hy + 0.27, zf + 0.02), "fabric_white", n=10, close_top=False,
            close_bottom=False)
    b.box((0.1, 0.12, 0.06), (hx, hy + 0.08, zf + 0.02), "metal_red", bevel=0)
    # --- the front: picture window over the planter, the entry nook behind its screen, battens, numbers
    with b.at((cx, cy, 0)):
        with F.face_frame(b, "front", W, D):
            o = o_pic
            G.window(b, o, "rn_pic", wall, frame=frame_m, style=dict(head=None, sill=False, mullions="none",
                                                                     flowers=False, ac=False, curtains=True,
                                                                     curtain_mat="fabric_mustard", life=0.66))
            for xm in (o.a0 + 0.55, o.a1 - 0.55):
                b.span(xm - 0.03, xm + 0.03, -o.depth + 0.02, -o.depth + 0.09, o.z0, o.z1, frame_m, bevel=0)
            b.span(o.a0 - 0.05, o.a1 + 0.05, -0.04, 0.07, o.z0 - 0.06, o.z0 + 0.005, "concrete_light", bevel=0)
            # the roman brick planter
            pa0, pa1 = o.a0 - 0.35, o.a1 + 0.25
            b.span(pa0, pa1, 0.0, 0.75, 0.0, 0.5, "brick_roman", bevel=0.01, seg=1)
            with b.at((0, 0.75, 0)):
                brick_courses(b, pa0 + 0.01, pa1 - 0.01, 0.0, 0.48, ("brick_roman", "brick_roman2"), "rn_pb", depth=0.03)
            b.span(pa0 - 0.03, pa1 + 0.03, -0.01, 0.8, 0.5, 0.56, "concrete_light", bevel=0.01, seg=1)
            b.span(pa0 + 0.08, pa1 - 0.08, 0.08, 0.7, 0.5, 0.565, "soil_mulch", bevel=0)
            for k, kind in enumerate(("agave", "succ", "agave", "succ", "agave")):
                xx = pa0 + 0.45 + k * (pa1 - pa0 - 0.9) / 4
                if kind == "agave":
                    plants.agave(b, xx, 0.38, 0.56, 0.42, f"rn_ag{k}", n=8)
                else:
                    plants.cushion(b, (xx, 0.4, 0.56), 0.22, f"rn_su{k}", greens="foliage_succulent",
                                   flowers="foliage_flowerorange")
            # the entry nook: terrazzo floor, the orange door and its sidelight, an up-down light
            o = o_ent
            yb_ = -o.depth - o.opts["deep"]
            with b.at((0, yb_, 0)):
                dop = F.Opening("front", o.a0 + 0.35, o.a0 + 1.3, FL, FL + 2.1, depth=0.0, kind="door")
                panel_door(b, dop, "lacquer_orange", "wood_white", style="slab", knob="brass_polished")
                b.span(o.a0 + 1.38, o.a1 - 0.12, 0.0, 0.04, FL + 0.05, FL + 2.1, "metal_white", bevel=0)
                b.span(o.a0 + 1.42, o.a1 - 0.16, 0.04, 0.045, FL + 0.09, FL + 2.06, "window_roomcool", bevel=0)
                wall_mailbox(b, o.a0 + 0.17, FL + 1.3, mat="metal_black")
            G.door_mat(b, o.a0 + 0.82, 0.9, FL + 0.004, y0=yb_ + 0.1, depth=0.5, text=None, mat="rubber_mat")
            b.cyl(0.07, 0.4, (o.a1 + 0.3, 0.1, FL + 1.7), "metal_black", n=8, bevel=0)
            b.cyl(0.06, 0.02, (o.a1 + 0.3, 0.1, FL + 1.69), "neon_bulb", n=8, bevel=0)
            b.cyl(0.06, 0.02, (o.a1 + 0.3, 0.1, FL + 2.09), "neon_bulb", n=8, bevel=0)
            b.span(o.a1 + 0.27, o.a1 + 0.33, 0.0, 0.05, FL + 1.85, FL + 1.95, "metal_black", bevel=0)
            b.span(o.a0 - 0.05, o.a1 + 0.05, 0.0, 0.5, 0.0, FL, "terrazzo_cream", bevel=0.015, seg=1)
            # board-and-batten on the bedroom wing, round the ribbon window
            o = o_rib
            ba0, ba1 = o_ent.a1 + 0.15, W / 2 - 0.02
            panels = [(ba0, ba1, FL - 0.02, o.z0 - 0.02), (ba0, ba1, o.z1 + 0.02, ZW - 0.05),
                      (ba0, o.a0 - 0.02, o.z0 - 0.02, o.z1 + 0.02), (o.a1 + 0.02, ba1, o.z0 - 0.02, o.z1 + 0.02)]
            for (xa, xb, za, zb) in panels:
                if xb - xa > 0.03 and zb - za > 0.03:
                    b.span(xa, xb, -0.005, 0.02, za, zb, "wood_batten", bevel=0)
            nb = int((ba1 - ba0) / 0.4)
            for k in range(nb + 1):
                xx = ba0 + 0.03 + (ba1 - ba0 - 0.06) * k / nb
                for (za, zb) in ((FL - 0.02, o.z0 - 0.02), (o.z1 + 0.02, ZW - 0.05)):
                    b.span(xx - 0.03, xx + 0.03, 0.02, 0.05, za, zb, "wood_batten", bevel=0)
            G.window(b, o, "rn_rib", wall, frame=frame_m, style=dict(head=None, sill=False, mullions="none",
                                                                     flowers=False, ac=False, curtains=False, blind=True,
                                                                     life=0.66))
            for k in range(1, 4):
                xm = o.a0 + (o.a1 - o.a0) * k / 4
                b.span(xm - 0.025, xm + 0.025, -o.depth + 0.02, -o.depth + 0.09, o.z0, o.z1, frame_m, bevel=0)
            b.span(o.a0 - 0.04, o.a1 + 0.04, -0.04, 0.08, o.z0 - 0.05, o.z0 + 0.005, "wood_white", bevel=0)
            # numbers and the starburst on the battens
            F.text(b, "3410", 0.3, 0.02, "metal_black", at=(ba0 + 0.85, 0.07, FL + 1.05), font=F.FONT_SANS,
                   spacing=1.3)
            starburst(b, ba1 - 0.75, FL + 1.1, r=0.38, y=0.05)
    # the breeze-block screen in front of the entry, on a low roman-brick base, with a planter at its foot
    sy = Y1 + 1.1
    sx0, sx1 = -3.6, -2.0
    b.span(sx0 - 0.08, sx1 + 0.08, sy - 0.12, sy + 0.12, 0.0, 0.3, "brick_roman", bevel=0.01, seg=1)
    breeze_screen(b, sx0, sx1, 0.3, 2.3, "ranch_bs1", cell=0.32, axis="x", at=sy)
    b.span(sx0 - 0.02, sx1 + 0.02, sy + 0.14, sy + 0.6, 0.0, 0.35, "concrete_light", bevel=0.01, seg=1)
    b.span(sx0 + 0.04, sx1 - 0.04, sy + 0.18, sy + 0.56, 0.35, 0.36, "soil_mulch", bevel=0)
    for k in range(3):
        plants.grass_tuft(b, sx0 + 0.3 + k * 0.5, sy + 0.37, 0.36, f"rn_gt{k}", n=6, h=0.5)
    potted(b, -0.35, Y1 + 0.45, 0.0, "rn_pot1", kind="snake", r=0.2, h=0.45, pot="glaze_white")
    plants.puff_bush(b, (1.0, Y1 + 0.45, 0.0), 0.42, 0.6, "rn_fs1", greens="boxwood", n=3)
    plants.puff_bush(b, (2.35, Y1 + 0.45, 0.0), 0.38, 0.55, "rn_fs2", greens="boxwood", n=3)
    # --- the left side and the back
    with b.at((cx, cy, 0)):
        with F.face_frame(b, "left", W, D):
            for o in (o_l1, o_l2):
                house_window(b, o, f"rn_l{o.a0:.1f}", frame_m, kind="slider", cased=False, sill_mat="concrete_light",
                             life=0.1)
        with F.face_frame(b, "back", W, D):
            o = o_sl
            G.window(b, o, "rn_sl", wall, frame=frame_m, style=dict(head=None, sill=False, mullions="none",
                                                                    flowers=False, ac=False, curtains=True,
                                                                    curtain_mat="fabric_white", life=0.66))
            sashes(b, o, frame_m, "slider")
            b.span(o.a0 - 0.05, o.a1 + 0.05, -o.depth, 0.04, FL - 0.03, FL + 0.01, "metal_galv", bevel=0)
            for o in (o_k, o_bt):
                G.window(b, o, f"rn_b{o.a0:.1f}", wall, frame=frame_m, style=dict(head=None, sill=False,
                                                                                  mullions="none", flowers=False,
                                                                                  ac=False, curtains=o is o_k,
                                                                                  life=0.6))
                sashes(b, o, frame_m, "slider")
                b.span(o.a0 - 0.05, o.a1 + 0.05, -0.04, 0.07, o.z0 - 0.06, o.z0 + 0.005, "concrete_light", bevel=0)
            house_window(b, o_b2, "rn_b2", frame_m, kind="slider", cased=False, sill_mat="concrete_light", life=0.1)
    hose_reel(b, RX0 - 0.02, 2.4, math.pi / 2)
    # the patio behind the slider, a lounger and a pot
    b.span(-7.2, -2.6, Y0 - 1.15, Y0 - 0.03, 0.0, 0.06, "concrete_slab", bevel=0.01, seg=1, sub=(2.4, 0, 0))
    R.deck_chair(b, -3.4, Y0 - 0.6, 0.06, rot=math.pi / 2, fabric="fabric_mustard", frame="metal_white", lounger=True)
    potted(b, -6.8, Y0 - 0.55, 0.06, "rn_pot2", kind="bush", r=0.22, h=0.42, pot="glaze_teal", greens="shrub")
    ac_condenser(b, -1.3, Y0 - 0.75, rot=math.pi, gap=0.35, seed="rn_ac")
    # --- the chimney through the front slope, solar on the back, a whirlybird, vent stacks, a dish
    chx0, chx1, chy0, chy1 = -5.4, -3.9, -0.2, 0.55
    brick_stack(b, chx0, chx1, chy0, chy1, ZW, 4.75, ("brick_roman", "brick_roman2", "brick_roman"), "rn_ch",
                course=0.2, jit=0.004, bevel=0.008)
    b.span(chx0 - 0.08, chx1 + 0.08, chy0 - 0.08, chy1 + 0.08, 4.75, 4.85, "concrete_light", bevel=0.015, seg=1)
    b.span(chx0 + 0.15, chx0 + 0.5, chy0 + 0.15, chy1 - 0.15, 4.85, 5.05, "metal_galvdark", bevel=0)
    b.span(chx0 + 0.1, chx0 + 0.55, chy0 + 0.1, chy1 - 0.1, 5.05, 5.08, "metal_galvdark", bevel=0)
    plb = rf.plane("back")[0]
    solar_array(b, plb, -3.6, 0.35, 5, 2, "rn_solar")
    pf = rf.plane("front")[0]
    p = pf.world(-2.0, 2.4)
    turbine_vent(b, p.x, p.y, p.z)
    for u, v in ((3.1, 1.2), (3.6, 2.0)):
        p = plb.world(u, v)
        R.vent_pipe(b, p.x, p.y, p.z, h=0.35, r=0.04, cap="cone")
    p = rf.plane("right")[0].world(0.8, 1.4)
    R.satellite_dish(b, p.x, p.y, p.z, r=0.34, yaw=2.4, tilt=0.65, mount="pole")


# --------------------------------------------------------------------------- #
# house_twostory_12m: colonial revival
# --------------------------------------------------------------------------- #

CHAR = ("roof_char1", "roof_char2", "roof_char3", "roof_char4")
CHAR_W = (4, 3, 2, 2)


def tuscan_column(b, x, y, z0, z1, mat="wood_trimwhite", r=0.16):
    """A round column with a plinth, a gentle entasis, an astragal and a square capital (asset space)."""
    h = z1 - z0
    b.box((r * 2.5, r * 2.5, 0.1), (x, y, z0 + 0.05), mat, bevel=0.01, seg=1)
    b.lathe([(r * 1.12, 0.1), (r * 1.08, 0.18), (r, 0.22), (r * 0.98, h * 0.4), (r * 0.86, h - 0.3), (r * 0.98, h - 0.26),
             (r * 0.98, h - 0.22), (r * 1.15, h - 0.12), (r * 1.15, h - 0.11)], (x, y, z0), mat, n=10,
            close_bottom=False, close_top=False)
    b.box((r * 2.6, r * 2.6, 0.11), (x, y, z1 - 0.055), mat, bevel=0.01, seg=1)


def balustrade(b, pts, z0, h, mat="wood_trimwhite", step=0.16, post=0.12):
    """Top and bottom rails with square balusters along a polyline of (x, y) points (asset space)."""
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        L = math.hypot(bx - ax, by - ay)
        with b.at((ax, ay, 0), rz=math.atan2(by - ay, bx - ax)):
            b.span(0, L, -0.05, 0.05, z0 + h - 0.06, z0 + h, mat, bevel=0)
            b.span(0, L, -0.035, 0.035, z0 + 0.06, z0 + 0.11, mat, bevel=0)
            n = max(1, int(L / step))
            for k in range(1, n):
                b.span(k * L / n - 0.02, k * L / n + 0.02, -0.02, 0.02, z0 + 0.11, z0 + h - 0.06, mat, bevel=0)
    for (x, y) in pts:
        b.span(x - post / 2, x + post / 2, y - post / 2, y + post / 2, z0, z0 + h + 0.06, mat, bevel=0)
        b.span(x - post / 2 - 0.02, x + post / 2 + 0.02, y - post / 2 - 0.02, y + post / 2 + 0.02, z0 + h + 0.06,
               z0 + h + 0.1, mat, bevel=0)


def fanlight(b, o, z_leaf, mat, glass="glass_window"):
    """The half-round glazed transom over a door (frame space), radial muntins, set behind arch_fill."""
    a0, a1, z1, rd = o.a0, o.a1, o.z1, o.depth
    ac, hw = (a0 + a1) / 2, (a1 - a0) / 2
    zs = z1 - hw
    b.span(a0, a1, -rd + 0.04, -rd + 0.1, z_leaf, z_leaf + 0.08, mat, bevel=0)
    b.span(a0 + 0.06, a1 - 0.06, -rd + 0.06, -rd + 0.065, z_leaf + 0.08, z1, glass, bevel=0)
    for k in range(1, 6):
        th = math.pi * k / 6
        L = hw - 0.05
        b.box((L, 0.03, 0.025), (ac + math.cos(th) * L / 2, -rd + 0.08, zs + math.sin(th) * L / 2), mat, bevel=0,
              rot=(0, -th, 0))
    b.cyl(0.12, 0.04, (ac, -rd + 0.06, zs), mat, n=8, axis="Y", bevel=0)


def house_twostory_12m(b):
    """A two-storey colonial revival: butter-yellow clapboard, white trim, dark green shutters, six-over-six
    windows, charcoal shingles on a side-gabled roof with cornice returns, a red six-panel door under a
    fanlight in a white portico on Tuscan columns, the portico roof a balcony off the upstairs French door,
    a brick chimney up the left gable with an attic lunette beside it, gutters and downspouts, a skylight,
    vents and a dish behind; the side door, the AC and the hose on the driveway side (+X), a little back
    porch over the kitchen door."""
    r = rng("colonial")
    b.meta["views"] = [dict(eye=(5.0, 14.0, 27.0), target=(0.0, 0.0, 3.0), lens=40, suffix="game"),
                       dict(eye=(-16.0, -15.0, 17.0), target=(0.0, 0.0, 3.0), lens=40, suffix="back")]
    sid, trim, sash, shut = "wood_butter", "wood_trimwhite", "wood_trimwhite", "lacquer_shutter"
    pitch = math.radians(32)
    FL, Z1, ZW = 0.5, 3.25, 5.9
    X0, X1, Y0, Y1 = -5.4, 5.4, -5.0, 2.4
    W, D = X1 - X0, Y1 - Y0
    cx, cy = 0.0, (Y0 + Y1) / 2
    ov, rake = 0.4, 0.3
    # --- openings: a five-bay front
    o_door = op("front", 0.0, 1.1, FL, FL + 2.75, kind="door", depth=0.2, back="lacquer_red")
    bays = (-4.35, -2.5, 2.5, 4.35)
    gf = [room("front", x, 0.85, FL + 0.75, FL + 2.35, r) for x in bays]
    uf = [room("front", x, 0.85, Z1 + 0.6, Z1 + 2.1, r) for x in bays]
    o_fr = room("front", 0.0, 1.2, Z1 + 0.15, Z1 + 2.2, r, deep=1.0)
    ch_y0, ch_y1 = cy - 0.75, cy + 0.75
    o_l = [room("left", 2.1, 0.9, FL + 0.75, FL + 2.35, r), room("left", -2.3, 0.9, Z1 + 0.6, Z1 + 2.1, r)]
    o_sd = op("right", -(-3.4 - cy), 0.9, FL, FL + 2.15, kind="door", depth=0.16, back="wood_white")
    o_r = [room("right", -(0.6 - cy), 0.95, FL + 0.75, FL + 2.35, r), room("right", -(-3.0 - cy), 0.95, Z1 + 0.6,
                                                                          Z1 + 2.1, r)]
    o_bd = op("back", -(2.0 - cx), 0.9, FL, FL + 2.15, kind="door", depth=0.16, back="wood_white")
    o_bk = F.Opening("back", -(0.4 - cx) - 0.6, -(0.4 - cx) + 0.6, FL + 1.15, FL + 2.35, depth=0.16, back="window_warm",
                     kind="window")
    o_b = [room("back", -(-3.4 - cx), 1.1, FL + 0.75, FL + 2.35, r), room("back", -(3.4 - cx), 0.95, Z1 + 0.6, Z1 + 2.1, r),
           F.Opening("back", -(0.4 - cx) - 0.35, -(0.4 - cx) + 0.35, Z1 + 1.3, Z1 + 2.1, depth=0.16, back="window_dim",
                     kind="window")]
    ops = [o_door, o_fr, o_sd, o_bd, o_bk] + gf + uf + o_l + o_r + o_b
    walls(b, cx, cy, W, D, 0.0, ZW + 0.05, sid, ops, seed="colo", z_cuts=(FL, Z1))
    foundation(b, X0, X1, Y0, Y1, FL - 0.06, mat="brick_red")
    # --- siding, trim, windows, shutters
    faces = {"front": W, "back": W, "left": D, "right": D}
    with b.at((cx, cy, 0)):
        for face, L in faces.items():
            fops = [o for o in ops if o.face == face]
            gaps = [casing_gap(o, cw=0.11, head=0.24, sill=0.2) for o in fops]
            if face == "left":
                gaps.append((ch_y0 - cy - 0.02, ch_y1 - cy + 0.02, 0.0, ZW + 1.0))
            hid = None
            if face == "front":
                def hid(xa, xb, za, zb):
                    return xa > -1.3 and xb < 1.3 and 3.0 < za < 3.45
            with F.face_frame(b, face, W, D):
                lap_siding(b, L, FL - 0.04, ZW - 0.24, gaps, sid, f"csid{face}", expo=0.24, t=0.028,
                           x0=-L / 2 + 0.08, x1=L / 2 - 0.08, hidden=hid)
                b.span(-L / 2, L / 2, -0.01, 0.05, FL - 0.06, FL + 0.08, trim, bevel=0)
                for o in fops:
                    if o.kind == "door" or o is o_fr:
                        continue
                    if o is o_bk or o.back == "window_dim":
                        G.window(b, o, f"cw{face}{o.a0:.1f}{o.z0:.1f}", trim, frame=sash,
                                 style=dict(head=None, sill=False, mullions="none", flowers=False, ac=False,
                                            curtains=o is o_bk, curtain_mat="fabric_white", life=0.6))
                        sashes(b, o, sash, "colonial")
                        casing(b, o, trim, cw=0.11, head="colonial")
                        continue
                    front = face == "front"
                    house_window(b, o, f"cw{face}{o.a0:.1f}{o.z0:.1f}", sash, trim=trim,
                                 kind="colonial" if front else "dh", grid=(2, 1), cw=0.11,
                                 head="colonial" if front else "flat", life=0.66 if (front and o.z0 < 2) else 0.1,
                                 shutters=shut if front else None,
                                 flowers="foliage_flowerred" if (front and o.z0 < 2 and abs(o.a0) > 3.5) else None,
                                 box_mat=trim)
            frieze(b, face, W, D, ZW - 0.02, h=0.3, mat=trim, out=0.05)
        corner_posts(b, -W / 2, W / 2, -D / 2, D / 2, FL - 0.06, ZW - 0.02, mat=trim, w=0.16)
        # the upstairs French door onto the balcony
        with F.face_frame(b, "front", W, D):
            o = o_fr
            G.window(b, o, "c_fr", trim, frame=sash, style=dict(head=None, sill=False, mullions="none", flowers=False,
                                                                ac=False, curtains=True, curtain_mat="fabric_white",
                                                                life=0.66))
            ac_ = (o.a0 + o.a1) / 2
            b.span(ac_ - 0.03, ac_ + 0.03, -o.depth + 0.02, -o.depth + 0.11, o.z0, o.z1, sash, bevel=0)
            for xa, xb in ((o.a0, ac_), (ac_, o.a1)):
                b.span(xa, xb, -o.depth + 0.02, -o.depth + 0.11, o.z0, o.z0 + 0.22, sash, bevel=0)
                xm = (xa + xb) / 2
                b.span(xm - 0.015, xm + 0.015, -o.depth + 0.03, -o.depth + 0.1, o.z0 + 0.22, o.z1, sash, bevel=0)
                for k in (1, 2, 3):
                    zz = o.z0 + 0.22 + (o.z1 - o.z0 - 0.22) * k / 4
                    b.span(xa, xb, -o.depth + 0.03, -o.depth + 0.1, zz - 0.015, zz + 0.015, sash, bevel=0)
            casing(b, o, trim, cw=0.11, head="colonial", sill=False)
            for sx in (-1, 1):
                xc = (o.a0 - 0.11 - 0.3) if sx < 0 else (o.a1 + 0.11 + 0.3)
                b.box((0.56, 0.035, o.z1 - o.z0), (xc, 0.04, (o.z0 + o.z1) / 2), shut, bevel=0.01, seg=1)
            # the front door: six panels under a fanlight, carriage lanterns, the number
            o = o_door
            z_leaf = FL + 2.2
            dop = F.Opening("front", o.a0, o.a1, FL, z_leaf, depth=o.depth, kind="door")
            panel_door(b, dop, "lacquer_red", trim, style="six", knob="brass_polished")
            fanlight(b, o, z_leaf, trim)
            arch_fill(b, o, (o.a1 - o.a0) / 2, sid, y0=-o.depth + 0.11, gap=0.03)
            b.tube([(math.cos(math.pi * k / 12) * 0.68, 0.03, z_leaf + 0.0 + math.sin(math.pi * k / 12) * 0.62)
                    for k in range(13)], 0.05, trim, sides=5)
            for sx in (-1, 1):
                b.span(sx * 0.62 - 0.07, sx * 0.62 + 0.07, -0.005, 0.05, FL, z_leaf, trim, bevel=0)
                lantern(b, sx * 0.95, FL + 1.85, mat="metal_black", style="box")
            G.door_mat(b, 0.0, 1.0, FL - 0.015, y0=0.03, depth=0.6, text=None, mat="fabric_rug")
    # --- the roof: charcoal shingles, side gables with cornice returns, gutters and downspouts
    rf = Roof(X0, X1, Y0, Y1, ZW, pitch, kind="gable", axis="x", ov=ov, rake=rake, thick=0.15)
    rf.build(b, "shingle", CHAR, "colo_r", top="roof_char2", under=trim, edge=trim, weights=CHAR_W, expo=0.3,
             t=(0.025, 0.04), seg=(0.6, 1.3))
    rf.caps(b, "shingle", CHAR[:3], "colo_rc", w=0.19, lift=0.04, piece=0.46)
    ends = rf.fascia(b, trim, gutters=True, gutter_mat="metal_white", barge=0.12)
    for nm, pl, e0, e1 in ends:
        sgn = 1 if nm == "front" else -1
        yw = Y1 if nm == "front" else Y0
        for xx in ((X0 + 0.2, X1 - 0.2) if nm == "front" else (X1 - 0.2,)):
            u = -(xx - cx) if nm == "front" else (xx - cx)
            top = pl.world(u, -ov) - pl.d * 0.11 + Vector((0, 0, -0.14))
            downspout(b, top, (xx - math.copysign(0.12, xx), yw), (0, sgn), mat="metal_white")
    for side, xx in ((-1, X0), (1, X1)):
        gable_wall(b, xx, side, Y0, Y1, ZW, pitch, sid, ridge_axis="x", t=0.3)
        face = "left" if side < 0 else "right"
        with b.at((cx, cy, 0)):
            with F.face_frame(b, face, W, D):
                gaps = [(-0.6, 0.6, ZW + 0.5, ZW + 1.3)]
                if side < 0:
                    gaps.append((ch_y0 - cy - 0.02, ch_y1 - cy + 0.02, 0.0, 10.0))
                gable_cladding(b, D, ZW, pitch, (sid,), f"cg{face}", gaps=gaps, expo=0.22, seg=None, band=trim)
                # the attic lunette (left: beside the chimney, right: centred)
                la = -1.45 if side < 0 else 0.0
                lo = F.Opening(face, la - 0.45, la + 0.45, ZW + 0.55, ZW + 1.0, depth=0.05)
                b.span(lo.a0 - 0.06, lo.a1 + 0.06, -0.01, 0.06, lo.z0 - 0.06, lo.z0, trim, bevel=0)
                pts = [(la + math.cos(math.pi * k / 10) * 0.45, 0.03, lo.z0 + math.sin(math.pi * k / 10) * 0.45)
                       for k in range(11)]
                b.tube(pts, 0.05, trim, sides=5)
                b.ext([(la + math.cos(math.pi * k / 10) * 0.42, lo.z0 + math.sin(math.pi * k / 10) * 0.42)
                       for k in range(11)][::-1], -0.01, 0.02, "window_amber", axis="Y", bevel=0)
                for k in range(1, 4):
                    th = math.pi * k / 4
                    b.box((0.4, 0.02, 0.02), (la + math.cos(th) * 0.21, 0.035, lo.z0 + math.sin(th) * 0.21), trim,
                          bevel=0, rot=(0, -th, 0))
        # cornice returns at the gable corners
        for yy, sy in ((Y1, 1), (Y0, -1)):
            b.span(min(xx, xx + side * 0.06), max(xx, xx + side * 0.06) + 0.0, min(yy, yy - sy * 0.5),
                   max(yy, yy - sy * 0.5), ZW - 0.3, ZW + 0.06, trim, bevel=0)
            b.span(min(xx, xx + side * 0.12), max(xx, xx + side * 0.12), min(yy + sy * 0.4, yy - sy * 0.55),
                   max(yy + sy * 0.4, yy - sy * 0.55), ZW + 0.06, ZW + 0.18, trim, bevel=0)
    # --- the portico: brick floor and steps, Tuscan columns, entablature, the balcony on top
    PX0, PX1, PY0, PY1 = -1.5, 1.5, Y1, 4.3
    b.span(PX0, PX1, PY0 - 0.04, PY1, 0.0, FL - 0.02, "brick_red", bevel=0.02, seg=1)
    b.span(PX0 - 0.03, PX1 + 0.03, PY0, PY1 + 0.03, FL - 0.06, FL - 0.0, "concrete_light", bevel=0.015, seg=1)
    steps(b, 0.0, PY1, 2.1, FL - 0.02, 3, tread=0.3, mat="brick_red")
    zb0, zb1 = 3.02, 3.38
    for x in (PX0 + 0.22, PX1 - 0.22):
        tuscan_column(b, x, PY1 - 0.22, FL, zb0)
        b.span(x - 0.16, x + 0.16, PY0, PY0 + 0.06, FL, zb0, trim, bevel=0)
    b.span(PX0, PX1, PY1 - 0.42, PY1, zb0, zb1, trim, bevel=0.015, seg=1)
    for x0_, x1_ in ((PX0, PX0 + 0.3), (PX1 - 0.3, PX1)):
        b.span(x0_, x1_, PY0 - 0.02, PY1 - 0.42, zb0, zb1, trim, bevel=0.015, seg=1)
    b.span(PX0 - 0.06, PX1 + 0.06, PY0 - 0.02, PY1 + 0.06, zb1, zb1 + 0.08, trim, bevel=0.015, seg=1)
    b.span(PX0 + 0.3, PX1 - 0.3, PY0, PY1 - 0.42, zb0 + 0.02, zb0 + 0.06, "wood_trimwhite", bevel=0)
    b.span(PX0 + 0.02, PX1 - 0.02, PY0 + 0.02, PY1 + 0.02, zb1 + 0.08, zb1 + 0.1, "roof_dark", bevel=0)
    with F.face_frame(b, "front", 0, 0, offset=(0, PY1, 0)):
        number_plate(b, 0.0, zb0 + 0.18, "212", plate=None, ink="brass_polished", size=0.16)
    b.cyl(0.006, 0.3, (0.0, 3.35, zb0 - 0.3), "metal_black", n=4, bevel=0)
    lantern(b, 0.0, zb0 - 0.45, mat="metal_black", y=3.2, style="box")
    zbal = zb1 + 0.1
    balustrade(b, [(PX0 + 0.05, PY0 + 0.05), (PX0 + 0.05, PY1 - 0.04), (PX1 - 0.05, PY1 - 0.04),
                   (PX1 - 0.05, PY0 + 0.05)], zbal, 0.95, step=0.2)
    potted(b, PX0 + 0.4, PY1 - 0.4, zbal, "c_bp0", kind="bush", r=0.18, h=0.34, flowers="foliage_flowerwhite",
           greens="boxwood")
    potted(b, PX1 - 0.4, PY1 - 0.4, zbal, "c_bp1", kind="snake", r=0.15, h=0.32, pot="glaze_white")
    G.bistro_chair(b, 0.75, 3.1, zbal, rot=-0.6, mat="lacquer_black")
    for k, x in enumerate((-1.3, 1.3)):
        potted(b, x, PY1 + 0.45, 0.0, f"c_sp{k}", kind="bush", r=0.24, h=0.5, pot="glaze_white", greens="topiary")
    # foundation shrubs
    for k, x in enumerate(bays):
        plants.puff_bush(b, (x, Y1 + 0.5, 0.0), 0.42, 0.6, f"c_fs{k}", greens="boxwood", n=2)
    # --- the chimney up the left gable: shoulders, stack, crown, two flue pots
    bricks = ("brick_red", "brick_old", "brick_red")
    chx0, chx1 = X0 - 0.7, X0 + 0.02
    brick_stack(b, chx0, chx1, ch_y0, ch_y1, 0.0, 4.8, bricks, "c_ch1", course=0.34, bevel=0.01)
    b.box((chx1 - chx0 - 0.02, ch_y1 - ch_y0, 0.5), ((chx0 + chx1) / 2 + 0.01, cy, 4.8 + 0.25), "brick_red", bevel=0.01,
          seg=1, taper=(0.75, 0.6))
    brick_stack(b, chx0 + 0.12, chx1, cy - 0.45, cy + 0.45, 5.3, 8.95, bricks, "c_ch2", course=0.34, bevel=0.01)
    chimney_top(b, (chx0 + 0.12 + chx1) / 2, cy, chx1 - chx0 - 0.12, 0.9, 8.95, n_flues=2, flue="brick_terracotta")
    # --- the driveway side (+X): side door with a stoop and a hood, the AC, the hose, meters
    with b.at((cx, cy, 0)):
        with F.face_frame(b, "right", W, D):
            o = o_sd
            panel_door(b, o, "wood_white", trim, style="glass", knob="brass_polished", slot=False)
            casing(b, o, trim, cw=0.11, head="colonial", sill=False)
            b.span(o.a0 - 0.4, o.a1 + 0.4, 0.0, 0.85, 0.0, FL - 0.02, "concrete_step", bevel=0.02, seg=1)
            b.span(o.a0 - 0.3, o.a1 + 0.3, 0.85, 1.1, 0.0, (FL - 0.02) / 2, "concrete_step", bevel=0.02, seg=1)
            b.span(o.a0 - 0.35, o.a1 + 0.35, 0.0, 0.65, o.z1 + 0.32, o.z1 + 0.4, trim, bevel=0.015, seg=1)
            for sx in (o.a0 - 0.25, o.a1 + 0.25):
                b.span(sx - 0.03, sx + 0.03, 0.0, 0.55, o.z1 + 0.18, o.z1 + 0.32, trim, bevel=0)
            lantern(b, o.a1 + 0.3, FL + 1.85, mat="metal_black", style="box")
            b.span(1.6, 1.9, 0.0, 0.14, 1.3, 1.75, "metal_galvdark", bevel=0.015, seg=1)
            b.cyl(0.09, 0.08, (1.75, 0.14, 1.55), "glass_window", n=10, axis="Y", bevel=0)
            b.tube([(1.75, 0.06, 1.75), (1.75, 0.06, ZW - 0.35)], 0.025, "metal_galvdark", sides=5)
    ac_condenser(b, X1 + 0.6, -1.6, rot=-math.pi / 2, gap=0.21, seed="c_ac")
    hose_reel(b, X1 + 0.02, 1.6, -math.pi / 2)
    # --- the back porch: a shed roof on two posts over the kitchen door, steps
    with b.at((cx, cy, 0)):
        with F.face_frame(b, "back", W, D):
            panel_door(b, o_bd, "wood_white", trim, style="glass", knob="brass_polished", slot=False)
            casing(b, o_bd, trim, cw=0.11, head="colonial", sill=False)
    bx0, bx1 = 0.85, 3.15
    b.span(bx0, bx1, Y0 - 0.95, Y0 + 0.03, 0.0, FL - 0.02, "wood_porchgrey", bevel=0.02, seg=1)
    steps(b, 2.0, Y0 - 0.95, 1.2, FL - 0.02, 3, tread=0.28, mat="wood_porchgrey", dir_=-1)
    zsh = 3.0
    spl = Plane((2.0, Y0 - 1.0, zsh - 0.95 * math.tan(math.radians(20)) - 0.0), (0, 1), math.radians(20), thick=0.1)
    spoly = [(-(bx1 - bx0) / 2 - 0.15, -0.2), ((bx1 - bx0) / 2 + 0.15, -0.2), ((bx1 - bx0) / 2 + 0.15, 1.02),
             (-(bx1 - bx0) / 2 - 0.15, 1.02)]
    deck(b, spl, spoly, "roof_char2", trim, trim, sub=None)
    shingles(b, spl, spoly, CHAR, "c_bpr", s0=-0.2, expo=0.3, t=(0.025, 0.04), seg=(0.6, 1.2), weights=CHAR_W)
    fascia_board(b, spl, spoly[0][0], spoly[1][0], -0.2, trim)
    zpost = spl.z_top(0.0) - 0.1 / math.cos(math.radians(20))
    for x in (bx0 + 0.08, bx1 - 0.08):
        b.span(x - 0.06, x + 0.06, Y0 - 0.98, Y0 - 0.86, FL - 0.02, zpost, trim, bevel=0)
    b.span(bx0 - 0.1, bx1 + 0.1, Y0 - 1.02, Y0 - 0.86, zpost - 0.18, zpost, trim, bevel=0)
    for k, (bx_, body) in enumerate(((-1.4, "plastic_green"), (-2.15, "plastic_blue"))):
        wheelie_bin(b, bx_, Y0 - 0.5, math.pi, body=body)
    # --- roof life: a skylight and vents on the back slope, a dish
    plb = rf.plane("back")[0]
    with b.at(matrix=plb.M):
        s0 = plb.s_of(1.4)
        b.span(1.6, 2.5, s0, s0 + 1.2, 0.0, 0.16, "metal_white", bevel=0.02, seg=1)
        b.span(1.66, 2.44, s0 + 0.06, s0 + 1.14, 0.16, 0.18, "glass_skylight", bevel=0)
    for u, v, h in ((-1.2, 2.0, 0.45), (0.4, 2.6, 0.35)):
        p = plb.world(u, v)
        R.vent_pipe(b, p.x, p.y, p.z, h=h, r=0.045, cap="flat")
    p = plb.world(3.8, 2.4)
    R.satellite_dish(b, p.x, p.y, p.z, r=0.36, yaw=-2.6, tilt=0.6, mount="pole")




GENERATORS = {
    "house_bungalow_12m": house_bungalow_12m,
    "house_spanish_12m": house_spanish_12m,
    "house_ranch_16m": house_ranch_16m,
    "house_twostory_12m": house_twostory_12m,
}
