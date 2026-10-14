"""Sculpted hair (no alpha cards): a scalp-hugging mass inside a hairline
region plus tapered, flattened clumps grown along flow curves, smooth
unioned so it reads as one chunky Pixar sculpt.  Also caps and hats, and
beards (a jaw-hugging mass with clumps).

Head-local units: hh (head height), origin on the eye line at the cranium
centre column (see head.py).  Azimuth th: 0 = front (+Y), +90 = right (+X).
"""
import math

import numpy as np

from . import meshops as MO
from . import sdf as S
from . import util as U
from .body import _n, frame_from


class Ctx:
    def __init__(self, Hh):
        self.H = Hh
        self.hh = Hh.hh
        self.o = Hh.o
        self.scalp = S.Union(Hh.skull_parts)
        self.cz = Hh.lm["cz"]
        self.center = Hh.P(0, -0.04, Hh.lm["cz"])

    def P(self, x, y, z):
        return self.H.P(x, y, z)

    def local(self, p):
        return (np.asarray(p) - self.o) / self.hh

    def dir(self, th, el):
        th, el = math.radians(th), math.radians(el)
        return np.array([math.sin(th) * math.cos(el), math.cos(th) * math.cos(el), math.sin(el)])

    def root(self, th, el, lift=0.0):
        """Point on the scalp in direction (th, el) from the skull centre."""
        return self.root_dir(self.dir(th, el), lift)

    def root_dir(self, d, lift=0.0):
        d = np.asarray(d, np.float64)
        d = d / np.linalg.norm(d)
        lo, hi = 0.0, self.hh * 1.2
        for _ in range(28):
            m = (lo + hi) * 0.5
            if S.eval_points(self.scalp, (self.center + d * m)[None])[0] < 0:
                lo = m
            else:
                hi = m
        p = self.center + d * (lo + hi) * 0.5
        n = S.gradient(self.scalp, p[None].astype(np.float32))[0].astype(np.float64)
        return p + n * lift * self.hh, n


def band_el(ctx, th, band, below=0.02):
    """Elevation (deg) of the scalp point at azimuth th lying `below` hh
    under the band plane (n, c)."""
    n, c = band
    lo, hi = -80.0, 80.0
    for _ in range(30):
        m = (lo + hi) * 0.5
        p, _ = ctx.root(th, m, 0.0)
        d = (p - c) @ n
        if d > -below * ctx.hh:
            hi = m
        else:
            lo = m
    return (lo + hi) * 0.5


def grow(ctx, th, el, tangent, length, r0, r1=0.25, flat=0.5, steps=8, gravity=0.0, hug=0.06,
         hug_until=1.0, curl=None, lift=0.03, out=0.0):
    """Grow one clump.  tangent: initial world direction (projected on the
    scalp).  gravity: pull toward -Z (per unit length); hug: target height
    over the scalp (hh) while s < hug_until; curl: extra direction per step
    (vector, scaled by s); out: outward flip at the tip."""
    hh = ctx.hh
    p, n = ctx.root(th, el, lift)
    t = np.asarray(tangent, np.float64)
    t = _n(t - n * (t @ n))
    pts, rad, nrm = [p.copy()], [r0 * hh], [n.copy()]
    seg = length * hh / steps
    for i in range(steps):
        s = (i + 1) / steps
        t = t + np.array([0, 0, -gravity * seg / hh])
        if curl is not None:
            t = t + np.asarray(curl) * s
        nn = S.gradient(ctx.scalp, p[None].astype(np.float32))[0].astype(np.float64)
        if out:
            t = t + nn * out * s * s
        t = _n(t)
        p = p + t * seg
        if s <= hug_until:
            d = S.eval_points(ctx.scalp, p[None])[0]
            nn = S.gradient(ctx.scalp, p[None].astype(np.float32))[0].astype(np.float64)
            target = hug * hh
            p = p + nn * (target - d) * 0.85
            t = _n(t - nn * (t @ nn) * 0.6)
        else:
            d = S.eval_points(ctx.scalp, p[None])[0]
            if d < hug * hh * 0.6:
                nn = S.gradient(ctx.scalp, p[None].astype(np.float32))[0].astype(np.float64)
                p = p + nn * (hug * hh * 0.6 - d)
        pts.append(p.copy())
        rad.append(hh * (r0 * (1 - s) ** 0.8 + r0 * r1 * s))
        nrm.append(S.gradient(ctx.scalp, p[None].astype(np.float32))[0].astype(np.float64))
    return pts, rad, nrm, flat


def clump_node(cl, k=0.004):
    pts, rad, nrm, flat = cl
    items = []
    for i in range(len(pts) - 1):
        items.append((S.FlatCone(pts[i], pts[i + 1], rad[i], rad[i + 1], nrm[i] + nrm[i + 1], flat), k))
    return S.Union(items)


def hairline_region(ctx, front_z=0.30, temple_z=0.14, side_z=-0.02, nape_z=-0.20, ear_clear=True,
                    front_y_cut=None, cap_plane=None):
    """Inside (negative) above a smooth hairline around the head."""
    hh, o = ctx.hh, ctx.o
    Hh = ctx.H
    ears = [Hh.lm["ear_l"], Hh.lm["ear_r"]]
    tab_th = np.radians([0, 35, 60, 90, 120, 160, 180])
    tab_z = np.array([front_z, front_z - 0.03, temple_z, side_z, side_z - 0.04, nape_z + 0.02, nape_z])

    def f(X, Y, Z):
        lx, ly, lz = (X - o[0]) / hh, (Y - (o[1] - 0.04 * hh)) / hh, (Z - o[2]) / hh
        th = np.abs(np.arctan2(lx, ly))
        hz = np.interp(th, tab_th, tab_z)
        v = (hz - lz) * hh
        if ear_clear:
            for e in ears:
                de = np.sqrt((X - e[0]) ** 2 + (Y - e[1]) ** 2 + ((Z - e[2]) * 0.8) ** 2) - 0.12 * hh
                v = np.maximum(v, -de)
        if cap_plane is not None:
            n, c = cap_plane
            v = np.maximum(v, (X - c[0]) * n[0] + (Y - c[1]) * n[1] + (Z - c[2]) * n[2])
        return v.astype(np.float32)
    return S.Func(f)


def mass(ctx, region, thick, k_round=0.012):
    """Scalp offset by thickness (hh, or fn of local z) inside a region."""
    hh = ctx.hh
    sc = ctx.scalp
    o = ctx.o

    def f(X, Y, Z):
        d = sc.ev(X, Y, Z)
        t = thick((Z - o[2]) / hh, (X - o[0]) / hh, (Y - o[1]) / hh) if callable(thick) else thick
        return S.smax(d - t * hh, region.ev(X, Y, Z), k_round * hh)
    lo = ctx.center - hh * 0.75
    hi = ctx.center + hh * 0.75
    return S.Func(f, lo=lo, hi=hi)


def finish(name, node, ctx, material, voxel, budget, grooves=0.0, lo=None, hi=None):
    if grooves > 0:
        hh = ctx.hh

        def g(X, Y, Z):
            n1 = S.noise3(X, Y, Z, 160.0 / hh * 0.29, 3)
            return (grooves * hh * np.abs(n1)).astype(np.float32)
        node = S.Displace(node, g, grooves * hh)
    lo = node.lo - 0.01 if lo is None else lo
    hi = node.hi + 0.01 if hi is None else hi
    o = MO.from_sdf(name, node, lo, hi, voxel, budget)
    U.assign_material(o, material)
    return o


# ---------------------------------------------------------------------------
# caps and hats
# ---------------------------------------------------------------------------
def cap_band(ctx, front_z=0.25, back_z=0.02, tilt_back=0.0):
    """Band plane of a cap (normal, point) in world space."""
    f = ctx.P(0, 0.42, front_z)
    b = ctx.P(0, -0.50, back_z)
    n = _n(np.cross(f - b, [1.0, 0, 0]))
    if n[2] < 0:
        n = -n
    return n, (f + b) * 0.5


def baseball_cap(ctx, mat="fabric_blue", brim_mat=None, band=None, brim_len=0.37, brim_w=0.58,
                 puff=0.050, backwards=False, under_mat=None, pitch=12.0, droop=0.12, crown_h=1.0):
    """Six-panel baseball cap: crown shell over the skull and hair, a taller
    structured front, panel seams, a top button, a band lip, and a curved
    brim pitched down from the front of the band."""
    hh = ctx.hh
    n, c = band or cap_band(ctx)
    sk = ctx.H.lm
    cw, cd, cz = sk["cw"], sk["cd"], sk["cz"]
    crown_c = ctx.P(0, -0.035, cz + 0.005)
    rx, ry, rz = hh * (cw + puff), hh * (cd + puff * 0.85), hh * (cd + puff) * crown_h
    outer = S.Union([S.Ellipsoid(crown_c, [rx, ry, rz]),
                     (S.Ellipsoid(crown_c + np.array([0, 0.10 * hh, 0.02 * hh]), [rx * 0.92, ry * 0.92, rz * 0.98]), 0.04 * hh)])
    t = 0.007 * hh
    shell = S.Shell(S.Offset(outer, -t), t)
    reg = S.Plane(-n, point=c)
    crown = S.Intersect(shell, reg, 0.003 * hh)
    crown.lo, crown.hi = outer.lo - 0.01, outer.hi + 0.01
    top = crown_c + np.array([0, 0.01 * hh, rz])

    def seams(X, Y, Z):
        a = np.arctan2(X - top[0], Y - top[1])
        u = np.abs(np.sin(a * 3.0))
        z = (Z - c[2]) / hh
        return (0.0030 * hh * np.exp(-(u / 0.045) ** 2) * U.smoothstep(0.0, 0.08, z)).astype(np.float32)
    crown = S.Displace(crown, seams, 0.0035 * hh)
    button = S.Sphere(top - np.array([0, 0, 0.004 * hh]), 0.020 * hh)
    # band lip around the bottom edge
    lip = S.Intersect(S.Shell(S.Offset(outer, 0.002 * hh), 0.0045 * hh),
                      S.Max([S.Plane(-n, point=c), S.Plane(n, point=c + n * 0.035 * hh)]), 0.002 * hh)
    lip.lo, lip.hi = outer.lo - 0.01, outer.hi + 0.01
    sgn = -1.0 if backwards else 1.0
    fwd = np.array([0, sgn, 0.0])
    fwd = _n(fwd - n * (fwd @ n))
    side = np.cross(fwd, n)
    # front point of the band on the crown
    tt = 0.0
    while S.eval_points(outer, (c + fwd * tt)[None])[0] < 0 and tt < hh:
        tt += 0.001
    F = c + fwd * (tt - 0.006 * hh) + n * 0.004 * hh
    pr = math.radians(pitch)
    v_dir = _n(fwd * math.cos(pr) - n * math.sin(pr))
    w_dir = np.cross(side, v_dir)
    R = np.stack([side, v_dir, w_dir], axis=1)
    W, Lb, tb = brim_w * 0.5 * hh, brim_len * hh, 0.009 * hh

    def brim_f(X, Y, Z):
        qx, qy, qz = S._local(X, Y, Z, F, R)
        qz = qz + droop * hh * (qx / W) ** 2 + 0.25 * np.maximum(qy, 0) ** 2 / hh
        e = np.sqrt((qx / W) ** 2 + (np.maximum(qy - 0.0, 0.0) / Lb) ** 2) - 1.0
        foot = np.maximum(e * min(W, Lb), -qy - 0.10 * hh)
        slab = np.abs(qz) - tb
        d = np.sqrt(np.maximum(foot, 0) ** 2 + np.maximum(slab, 0) ** 2) + np.minimum(np.maximum(foot, slab), 0) - 0.003 * hh
        return d.astype(np.float32)
    ext = max(W, Lb) * 1.3
    brim = S.Func(brim_f, lo=F - ext - 0.02, hi=F + ext + 0.02)
    node = S.Union([crown, (button, 0.004 * hh), (lip, 0.002 * hh), (brim, 0.008 * hh)])
    under = under_mat or brim_mat or mat
    return node, dict(mat=mat, brim=brim, under=under, n=n, c=c, outer=outer)


def sun_hat(ctx, mat="fabric_straw", band_mat="fabric_straw_band", brim=0.36, height=0.20, fedora=False):
    """Wide-brim straw sun hat (tourists)."""
    hh = ctx.hh
    sk = ctx.H.lm
    n, c = cap_band(ctx, front_z=0.30, back_z=0.10)
    crown_c = c + n * height * hh * 0.45
    cw, cd = sk["cw"], sk["cd"]
    crown = S.Ellipsoid(crown_c, [hh * (cw + 0.04), hh * (cd + 0.03), height * hh * 0.85])
    crown = S.Intersect(crown, S.Plane(-n, point=c - n * 0.01 * hh), 0.004 * hh)
    crown = S.Shell(crown, 0.006 * hh)
    crown.lo, crown.hi = crown_c - hh * 0.6, crown_c + hh * 0.6
    if fedora:
        dent = S.Ellipsoid(crown_c + n * height * hh * 0.7, [hh * 0.12, hh * 0.25, hh * 0.05])
        crown = S.Subtract(crown, dent, 0.02 * hh)
    R = frame_from(n, (1.0, 0, 0))
    rb = (cw + brim) * hh

    def brim_f(X, Y, Z):
        qx, qy, qz = S._local(X, Y, Z, c, R)
        r = np.sqrt(qx * qx + qy * qy)
        qz = qz + 0.18 * np.maximum(r - (cw + 0.05) * hh, 0) ** 2 / hh
        foot = r - rb
        slab = np.abs(qz) - 0.008 * hh
        return np.maximum(foot, slab).astype(np.float32)
    brim_n = S.Func(brim_f, lo=c - rb - 0.05, hi=c + rb + 0.05)
    band = S.Intersect(S.Shell(S.Ellipsoid(crown_c, [hh * (cw + 0.046), hh * (cd + 0.036), height * hh * 0.86]), 0.004 * hh),
                       S.Max([S.Plane(-n, point=c), S.Plane(n, point=c + n * 0.05 * hh)]), 0.002 * hh)
    band.lo, band.hi = crown_c - hh * 0.6, crown_c + hh * 0.6
    node = S.Union([crown, (brim_n, 0.008 * hh), (band, 0.002 * hh)])
    return node, dict(mat=mat, band=band, band_mat=band_mat, c=c, n=n)


# ---------------------------------------------------------------------------
# styles
# ---------------------------------------------------------------------------
class Style:
    """Base: returns list of (obj, tag) built for a head."""
    mat = "hair_brown"
    hat = None

    def build(self, built):
        raise NotImplementedError


def _voxel(built, base=0.0011):
    return base * (built.head.hh / 0.295) / (1.0 if built.spec.hero else 0.75)


def _budget(built, n):
    return int(n * U.ps(built.spec, 0.40))


class CapShaggy(Style):
    """Lou: shaggy brown hair under a blue baseball cap: a fringe peeking
    under the brim, tufts over the ears and flicking out at the nape."""

    def __init__(self, mat="hair_brown", cap_mat="fabric_blue", backwards=False, cap_puff=0.050, messy=1.0,
                 front=True, seed=1, cap_front=0.24, cap_back=-0.02, cap_under=None, budget=1.0,
                 grey_mat=None, grey=0.0, length=1.0):
        self.mat, self.cap_mat, self.backwards, self.cap_puff, self.messy, self.front = mat, cap_mat, backwards, cap_puff, messy, front
        self.seed = seed
        self.cap_front, self.cap_back = cap_front, cap_back
        self.cap_under = cap_under or cap_mat
        self.budget = budget
        self.grey_mat, self.grey = grey_mat, grey      # greying temples (salt and pepper streaks)
        self.length = length                           # clump length scale (shorter for a grown-up cut)

    def build(self, built):
        ctx = Ctx(built.head)
        hh = ctx.hh
        rng = np.random.default_rng(self.seed)
        band = cap_band(ctx, front_z=self.cap_front, back_z=self.cap_back)
        n, c = band
        reg = hairline_region(ctx, front_z=0.27, temple_z=0.12, side_z=0.0, nape_z=-0.18)
        below_cap = S.Func(lambda X, Y, Z: (X - c[0]) * n[0] + (Y - c[1]) * n[1] + (Z - c[2]) * n[2] - 0.05 * hh)
        region = S.Max([reg, below_cap])
        base = mass(ctx, region, lambda lz, lx, ly: 0.030 + 0.016 * np.clip(-ly * 1.5, 0, 1), k_round=0.012)
        clumps = []
        m = self.messy
        # nape: thick clumps hanging from under the cap, flicking out
        for th in np.linspace(116, 244, 11):
            th = th + rng.uniform(-5, 5)
            el = band_el(ctx, th, band, 0.010)
            tang = np.array([0, 0, -1.0]) + ctx.dir(th, 0) * 0.1
            clumps.append(grow(ctx, th, el, tang, (0.13 + rng.uniform(0, 0.05) * m) * self.length,
                               0.064 + 0.012 * rng.random(), r1=0.18, flat=0.50, steps=7, gravity=0.5,
                               hug=0.034, hug_until=0.55, out=0.9 * m, lift=0.01))
        # sides: from under the cap over the ear tops, swept back and down
        for sgn in (-1, 1):
            for th in (60, 76, 92, 106):
                t2 = sgn * (th + rng.uniform(-3, 3))
                el = band_el(ctx, t2, band, 0.008)
                tang = np.array([0, -0.45, -1.0])
                clumps.append(grow(ctx, t2, el, tang, (0.10 + 0.03 * rng.random()) * self.length, 0.058,
                                   r1=0.22, flat=0.45, steps=6, gravity=0.35, hug=0.030, hug_until=0.8, out=0.5 * m, lift=0.01))
        # fringe under the brim, swept to one side
        if self.front and not self.backwards:
            for th in np.linspace(-40, 34, 7):
                t2 = th + rng.uniform(-3, 3)
                el = band_el(ctx, t2, band, 0.012)
                tang = np.array([0.30, 0.15, -1.0])
                clumps.append(grow(ctx, t2, el, tang, 0.10 + 0.025 * rng.random(), 0.052, r1=0.22,
                                   flat=0.40, steps=6, gravity=0.2, hug=0.024, hug_until=1.0, out=0.10, lift=0.0))
        items = [base] + [(clump_node(cl), 0.012 * hh) for cl in clumps]
        node = S.Union(items)
        lo = ctx.center - hh * 0.62
        hi = ctx.center + hh * 0.62
        hair = finish(built.spec.name + "_hair", node, ctx, self.mat, _voxel(built), _budget(built, int(2200 * self.budget)), grooves=0.0018, lo=lo, hi=hi)
        if self.grey_mat and self.grey > 0:
            _grey_temples(hair, ctx, self.mat, self.grey_mat, self.grey, self.seed)
        capn, info = baseball_cap(ctx, mat=self.cap_mat, band=band, puff=self.cap_puff, backwards=self.backwards,
                                  under_mat=self.cap_under)
        cap = MO.from_sdf(built.spec.name + "_cap", capn, capn.lo - 0.01, capn.hi + 0.01, _voxel(built, 0.0012),
                          _budget(built, int(1300 * self.budget)))
        _cap_materials(cap, info)
        self._hide = [S.Intersect(S.Offset(info["outer"], -0.012 * hh), S.Plane(-n, point=c + n * 0.03 * hh))]
        return [(hair, "hair"), (cap, "hat")]

    def hide(self, built):
        return getattr(self, "_hide", [])


def _grey_temples(hair, ctx, mat, grey_mat, amount, seed):
    """Salt-and-pepper: grey streaks running down the hair, strongest at the
    temples and over the ears, thinning toward the back and the crown."""
    hh, o = ctx.hh, ctx.o

    def g(V):
        lx, ly, lz = (V[:, 0] - o[0]) / hh, (V[:, 1] - o[1]) / hh, (V[:, 2] - o[2]) / hh
        side = U.smoothstep(0.20, 0.34, np.abs(lx)) * (0.35 + 0.65 * U.smoothstep(-0.32, 0.02, ly))
        side = side * (1.0 - 0.6 * U.smoothstep(0.20, 0.40, lz))
        n = S.noise3(V[:, 0] * 3.0, V[:, 1] * 3.0, V[:, 2] * 0.8, 55.0, seed + 17)
        return (amount * side + 0.42 * n - 0.48).astype(np.float64)
    MO.contour_split(hair, g)
    C = U.face_centers(hair)
    v = g(C)
    U.set_face_materials(hair, [grey_mat if x > 0 else mat for x in v])


def _cap_materials(cap, info):
    C = U.face_centers(cap)
    N = U.face_normals(cap)
    d = S.eval_points(info["brim"], C)
    mats = [info["mat"]] * len(C)
    for i in range(len(C)):
        if d[i] < 0.002 and N[i, 2] < -0.3:
            mats[i] = info["under"]
    U.set_face_materials(cap, mats)


def groove_paths(ctx, roots, target_fn, length_fn, hug, steps=10, gravity=0.0):
    """Flow lines over the hair surface (for carved grooves)."""
    out = []
    for th, el in roots:
        p, n = ctx.root(th, el, 0.0)
        tang = target_fn(p) - p
        L = length_fn(p, th, el)
        out.append(grow(ctx, th, el, tang, L, 0.010, r1=0.5, flat=1.0, steps=steps, gravity=gravity,
                        hug=hug, hug_until=1.0, lift=hug))
    return out


class Updo(Style):
    """Sleek hair pulled back into a high bun: a smooth mass with flow
    grooves carved toward the bun, a big side-swept bang swoop and two
    face-framing tendrils (Aria)."""

    def __init__(self, mat="hair_platinum", seed=3, bun_z=0.60, bun_y=-0.20, bun_r=0.17, part=1.0):
        self.mat, self.seed, self.bun_z, self.bun_y, self.bun_r, self.part = mat, seed, bun_z, bun_y, bun_r, part

    def build(self, built):
        ctx = Ctx(built.head)
        hh = ctx.hh
        rng = np.random.default_rng(self.seed)
        region = hairline_region(ctx, front_z=0.31, temple_z=0.17, side_z=0.03, nape_z=-0.10)
        t0 = 0.032
        base = mass(ctx, region, lambda lz, lx, ly: t0 + 0.010 * np.clip(lz - 0.25, 0, 1), k_round=0.014)
        bun_c = ctx.P(0, self.bun_y, self.bun_z)
        br = self.bun_r * hh
        # grooves carved into the mass, flowing to the bun
        roots = [(th + rng.uniform(-3, 3), 14 + 14 * math.cos(math.radians(th)) + rng.uniform(-2, 2))
                 for th in np.linspace(-170, 170, 26)]
        paths = groove_paths(ctx, roots, lambda p: bun_c, lambda p, th, el: np.linalg.norm(bun_c - p) / hh * 0.86,
                             hug=t0 + 0.006, steps=10)
        cuts = []
        for pts, rad, nrm, flat in paths:
            items = [(S.RoundCone(pts[i], pts[i + 1], 0.0055 * hh * (1 - 0.5 * i / len(pts)), 0.0055 * hh * (1 - 0.5 * (i + 1) / len(pts))), 0.0)
                     for i in range(len(pts) - 1)]
            cuts.append(S.Union(items))
        sleek = S.Subtract(base, cuts, 0.006 * hh)
        items = [sleek]
        items.append((S.Ellipsoid(bun_c, [br * 1.0, br * 0.95, br * 0.82]), 0.035 * hh))
        bun_cuts = []
        for i in range(3):
            R = _rot(0.3 + 0.45 * i, 0.5 * i, 0.9 * i)
            items.append((S.Torus(bun_c + R @ np.array([0, 0, br * 0.18]), br * 0.62, br * 0.36, R), 0.016 * hh))
        # big side-swept bang swoop
        sgn = self.part
        clumps = []
        for i, (th, el, L, r) in enumerate(((-26, 52, 0.36, 0.085), (-10, 50, 0.32, 0.075), (6, 47, 0.27, 0.062))):
            tang = np.array([sgn * 1.0, 0.30, -0.42])
            clumps.append(grow(ctx, sgn * th, el, tang, L, r, r1=0.22, flat=0.40, steps=10, gravity=0.30,
                               hug=t0 + 0.022, hug_until=1.0, lift=t0 + 0.01))
        for s in (-1, 1):
            tang = np.array([0.0, 0.30, -1.0])
            clumps.append(grow(ctx, s * 66, 20, tang, 0.30, 0.040, r1=0.25, flat=0.45, steps=10, gravity=0.7,
                               hug=t0 + 0.004, hug_until=0.30, out=0.4, lift=0.012, curl=np.array([-s * 0.04, 0.06, 0.0])))
        items += [(clump_node(cl), 0.010 * hh) for cl in clumps]
        node = S.Union(items)
        lo = np.minimum(ctx.center - hh * 0.65, bun_c - br * 1.6)
        hi = np.maximum(ctx.center + hh * 0.65, bun_c + br * 1.6)
        lo[2] -= 0.2 * hh
        hair = finish(built.spec.name + "_hair", node, ctx, self.mat, _voxel(built, 0.0010), _budget(built, 2300), grooves=0.0,
                      lo=lo, hi=hi)
        return [(hair, "hair")]


def _rot(rx, ry, rz):
    from .head import _rot_xyz
    return _rot_xyz(rx, ry, rz)


# ---------------------------------------------------------------------------
# beards, bald heads, combinations
# ---------------------------------------------------------------------------
class Combo(Style):
    def __init__(self, *styles):
        self.styles = [s for s in styles if s is not None]

    def build(self, built):
        out = []
        for s in self.styles:
            out += s.build(built)
        return out

    def hide(self, built):
        out = []
        for s in self.styles:
            out += getattr(s, "hide", lambda b: [])(built)
        return out


class Bald(Style):
    def build(self, built):
        return []


class Beard(Style):
    """Full beard and moustache: a mass hugging the jaw, cheeks and chin,
    leaving the lips free, with combed grooves and a few chunky clumps at
    the chin.  Tagged 'beard' so jawOpen carries the lower part."""

    def __init__(self, mat="hair_black", thick=0.050, chin=0.075, moustache=True, sideburn=True, seed=7, length=1.0, budget=1700,
                 moustache_only=False):
        self.mat, self.thick, self.chin, self.moustache, self.sideburn, self.seed, self.length = mat, thick, chin, moustache, sideburn, seed, length
        self.budget = budget
        self.moustache_only = moustache_only

    def build(self, built):
        Hh = built.head
        f = Hh.fp
        hh, o = Hh.hh, Hh.o
        skin = built.skin_node
        mz = f.mouth_z
        cx = 0.105 * f.mouth_w
        T, Tc = self.thick, self.chin
        Lz = self.length

        def region(X, Y, Z):
            lx, ly, lz = (X - o[0]) / hh, (Y - o[1]) / hh, (Z - o[2]) / hh
            ax = np.abs(lx)
            # cheek line: from the sideburn down toward the mouth corner
            cheek = np.interp(ax, [0.0, cx + 0.02, 0.20, 0.28, 0.35, 0.42],
                              [mz + 0.070, mz + 0.040, mz + 0.060, mz + 0.090, -0.07 if self.sideburn else mz + 0.08, 0.02 if self.sideburn else mz + 0.08])
            r = lz - cheek
            r = np.maximum(r, -(ly + 0.10))                 # in front of the ears
            r = np.maximum(r, (-f.eye_line - 0.10 * Lz) - lz)   # not too far down the neck
            jy, jz = Hh.lm["jaw_line"]
            r = np.maximum(r, (np.interp(ly, jy, jz) - 0.05 * Lz) - lz)   # a trimmed neckline under the jaw
            # keep the lips free
            mouth = np.sqrt(((lx) / (cx + 0.025)) ** 2 + ((lz - mz) / 0.050) ** 2) - 1.0
            if self.moustache:
                must = np.maximum(np.abs(lx) - (cx + 0.035), np.maximum(lz - (mz + 0.075), (mz + 0.025) - lz))
                r = np.minimum(r, must)
                mouth = np.sqrt(((lx) / (cx + 0.02)) ** 2 + ((lz - mz + 0.008) / 0.034) ** 2) - 1.0
            r = np.maximum(r, -mouth * 0.06)
            if self.moustache_only:
                r = np.maximum(np.abs(lx) - (cx + 0.030), np.maximum(lz - (mz + 0.072), (mz + 0.018) - lz))
                r = np.maximum(r, -mouth * 0.06)
            return (r * hh).astype(np.float32)

        def thick(X, Y, Z):
            lz = (Z - o[2]) / hh
            lx = (X - o[0]) / hh
            ax = np.abs(lx)
            t = T + (Tc - T) * U.smoothstep(mz, -f.eye_line, lz) * (1 - U.smoothstep(0.08, 0.30, ax))
            t = t * (0.55 + 0.45 * U.smoothstep(-0.10, mz, lz))       # thin on the upper cheeks
            return (t * hh).astype(np.float32)

        def beard_f(X, Y, Z):
            d = skin.ev(X, Y, Z)
            reg = region(X, Y, Z)
            # thin at every border (cheek line, neckline, round the mouth), so the beard grows out of
            # the skin instead of ending in a slab edge
            t = thick(X, Y, Z)
            t = 0.004 * hh + (t - 0.004 * hh) * U.smoothstep(0.0, 0.035 * hh, -reg)
            g = d - t
            # combed strands running down and toward the chin
            lx = (X - o[0]) / hh
            n = S.noise3(X, Y, Z * 0.3, 60.0 / hh * 0.29, self.seed)
            u = lx * 70.0 + n * 2.5 + ((Z - o[2]) / hh) * 8.0 * np.sign(lx)
            g = g + 0.0022 * hh * (np.abs(np.sin(u)) - 0.3) + 0.0012 * hh * np.abs(n)
            return S.smax(g, reg, 0.006 * hh)
        lo = o + hh * np.array([-0.5, -0.25, -f.eye_line - 0.25])
        hi = o + hh * np.array([0.5, 0.65, 0.10])
        node = S.Func(beard_f, lo=lo, hi=hi)
        # chin clumps
        items = [node]
        rng = np.random.default_rng(self.seed)
        # a neatly trimmed, rounded chin (a few broad soft lobes, not spikes)
        for i in range(0 if self.moustache_only else 3):
            x = (i - 1) * 0.07 + rng.uniform(-0.005, 0.005)
            a = Hh.P(x, 0.30 - abs(x) * 0.5, -f.eye_line - 0.01)
            b = a + hh * np.array([x * 0.10, 0.03, -0.055 * Lz])
            items.append((S.FlatCone(a, b, 0.070 * hh, 0.040 * hh, (0, 1.0, 0.2), 0.60), 0.03 * hh))
        node = S.Union(items)
        q = 1.0 if built.spec.hero else 0.75
        obj = MO.from_sdf(built.spec.name + "_beard", node, lo, hi, 0.0011 * (hh / 0.3) / q, int(self.budget * U.ps(built.spec, 0.4)))
        U.assign_material(obj, self.mat)
        return [(obj, "beard")]


def stubble_region(Hh, kind="beard", cheek_hi=0.0, grow=0.0, ragged=0.0, seed=21):
    """SDF (negative inside) of a stubble/shadow region on the head skin:
    'beard' for jaw stubble, 'scalp' for a shaved head.  grow raises the
    cheek line (hh), ragged breaks it into an irregular growth edge."""
    f = Hh.fp
    hh, o = Hh.hh, Hh.o
    mz = f.mouth_z
    cx = 0.105 * f.mouth_w

    if kind == "scalp":
        reg = hairline_region(Ctx(Hh), front_z=0.33, temple_z=0.16, side_z=0.02, nape_z=-0.16)
        return reg

    def r(X, Y, Z):
        lx, ly, lz = (X - o[0]) / hh, (Y - o[1]) / hh, (Z - o[2]) / hh
        ax = np.abs(lx)
        cheek = np.interp(ax, [0.0, cx + 0.03, 0.22, 0.30, 0.40], [mz + 0.07, mz + 0.06, -0.15 + cheek_hi, -0.08 + cheek_hi, 0.02])
        cheek = cheek + grow * U.smoothstep(cx, cx + 0.08, ax)
        if ragged > 0:
            cheek = cheek + ragged * 0.022 * S.noise3(X, Y, Z, 22.0 / hh, seed) * U.smoothstep(cx, cx + 0.06, ax)
        v = lz - cheek
        v = np.maximum(v, -(ly + 0.10))
        v = np.maximum(v, (-f.eye_line - 0.14) - lz)
        lips = np.sqrt((lx / (cx + 0.012)) ** 2 + ((lz - mz) / 0.040) ** 2) - 1.0
        v = np.maximum(v, -lips * 0.05)
        return (v * hh).astype(np.float32)
    return S.Func(r)


def scalp_clump(ctx, d0, d1, r0, r1=0.4, flat=0.42, n=10, lift=lambda s: 0.03, bulge=0.25):
    """A clump lying on the scalp from direction d0 to d1 (from the skull
    centre), arching over the head; lift(s) is its height over the scalp (hh)."""
    d0, d1 = _n(np.asarray(d0, float)), _n(np.asarray(d1, float))
    up = np.array([0, 0, 1.0])
    pts, nrm, rad = [], [], []
    for i in range(n + 1):
        s = i / n
        d = _n(d0 * (1 - s) + d1 * s + up * bulge * math.sin(math.pi * s))
        p, nn = ctx.root_dir(d, lift(s))
        pts.append(p)
        nrm.append(nn)
        rad.append(ctx.hh * (r0 * (1 - s) ** 0.7 + r0 * r1 * s))
    return pts, rad, nrm, flat


class Slick(Style):
    """Slicked-back hair: thick swept-back clumps rising off the forehead in
    a pompadour and combed over the top to the back; short faded sides
    (Dirk's first hair; it read as a cap, so he now wears Pompadour)."""

    def __init__(self, mat="hair_grey", lift=1.0, seed=11, sides=0.6):
        self.mat, self.lift, self.seed, self.sides = mat, lift, seed, sides

    def build(self, built):
        ctx = Ctx(built.head)
        hh = ctx.hh
        rng = np.random.default_rng(self.seed)
        region = hairline_region(ctx, front_z=0.30, temple_z=0.15, side_z=0.04, nape_z=-0.15)
        base = mass(ctx, region, lambda lz, lx, ly: 0.010 + 0.008 * U.smoothstep(0.10, 0.35, lz), k_round=0.010)
        clumps = []
        L = self.lift
        for th in np.linspace(-62, 62, 8):
            th = th + rng.uniform(-3, 3)
            front = math.cos(math.radians(th)) ** 2
            d0 = ctx.dir(th, 36 + 6 * front)
            d1 = ctx.dir(180 - th * 0.6, 8 + rng.uniform(-4, 4))
            lf = lambda s, front=front: 0.028 + 0.10 * L * front * math.exp(-((s - 0.14) / 0.14) ** 2) + 0.010 * (1 - s)
            clumps.append(scalp_clump(ctx, d0, d1, 0.085 + 0.012 * front, r1=0.35, flat=0.58, n=12, lift=lf, bulge=0.35))
        for sgn in (-1, 1):
            for th in (80, 100, 122):
                d0 = ctx.dir(sgn * th, 26)
                d1 = ctx.dir(sgn * (th + 50), 6)
                clumps.append(scalp_clump(ctx, d0, d1, 0.056, r1=0.4, flat=0.50, n=7, lift=lambda s: 0.018, bulge=0.0))
        items = [base] + [(clump_node(cl), 0.0045 * hh) for cl in clumps]
        node = S.Union(items)
        lo = ctx.center - hh * 0.70
        hi = ctx.center + hh * 0.70
        hair = finish(built.spec.name + "_hair", node, ctx, self.mat, _voxel(built, 0.0010), _budget(built, 2200), grooves=0.0022,
                      lo=lo, hi=hi)
        return [(hair, "hair")]


def hairline_table(ctx, tab_th, tab_z, ear_clear=True):
    """Like hairline_region, but with a free (azimuth deg, local z) table, for
    receding temples and the like."""
    hh, o = ctx.hh, ctx.o
    ears = [ctx.H.lm["ear_l"], ctx.H.lm["ear_r"]]
    tth = np.radians(np.asarray(tab_th, np.float64))
    tz = np.asarray(tab_z, np.float64)

    def f(X, Y, Z):
        lx, ly, lz = (X - o[0]) / hh, (Y - (o[1] - 0.04 * hh)) / hh, (Z - o[2]) / hh
        th = np.abs(np.arctan2(lx, ly))
        v = (np.interp(th, tth, tz) - lz) * hh
        if ear_clear:
            for e in ears:
                de = np.sqrt((X - e[0]) ** 2 + (Y - e[1]) ** 2 + ((Z - e[2]) * 0.8) ** 2) - 0.12 * hh
                v = np.maximum(v, -de)
        return v.astype(np.float32)
    return S.Func(f)


def el_at_z(ctx, th, z_local):
    """Elevation (deg) of the scalp point at azimuth th whose head-local z is z_local."""
    lo, hi = -70.0, 89.0
    for _ in range(30):
        m = (lo + hi) * 0.5
        p, _ = ctx.root(th, m, 0.0)
        if ctx.local(p)[2] < z_local:
            lo = m
        else:
            hi = m
    return (lo + hi) * 0.5


class _Over(Ctx):
    """A Ctx whose 'scalp' is another surface (the hair volume), so clumps can
    be laid onto it."""

    def __init__(self, Hh, surface):
        super().__init__(Hh)
        self.scalp = surface


class Pompadour(Style):
    """A swept-back pompadour (Dirk): a high quiff rising off a visible,
    slightly receding hairline and rolling back over the crown, short
    combed-back sides, sideburns and a tapered nape.  A smooth volume gives
    the shape; strand groups (overlapping flat ribbons) laid onto it break the
    surface into clumps with grooves, and fine comb lines run along the flow,
    so the hair reads as styled hair instead of a smooth dome."""

    def __init__(self, mat="hair_steel", seed=11, height=1.0, part=-1.0, budget=1.0, voxel=0.0009):
        self.mat, self.seed, self.height, self.part, self.budget, self.vox = mat, seed, height, part, budget, voxel

    # hairline: (azimuth, local z) -- an M with gently receding temples
    TAB_TH = [0, 16, 28, 40, 52, 64, 76, 90, 112, 140, 165, 180]
    TAB_Z = [0.335, 0.345, 0.365, 0.320, 0.230, 0.130, 0.060, 0.030, 0.000, -0.080, -0.135, -0.145]

    def build(self, built):
        ctx = Ctx(built.head)
        hh, o = ctx.hh, ctx.o
        Hh = built.head
        rng = np.random.default_rng(self.seed)
        hz = lambda th: float(np.interp(abs(th), self.TAB_TH, self.TAB_Z))  # noqa: E731
        region = hairline_table(ctx, self.TAB_TH, self.TAB_Z)
        Hc = 0.20 * self.height           # quiff height over the scalp (hh)

        tth, tz = np.radians(self.TAB_TH), np.asarray(self.TAB_Z)

        def pad_t(lz, lx, ly):
            # the volume: nothing at the hairline (the hair grows out of the skin, no ledge),
            # rising steeply to the quiff just behind it (leaning forward a touch as it rises),
            # flattening over the crown, short at the sides and the nape
            edge = U.smoothstep(0.0, 0.06, lz - np.interp(np.abs(np.arctan2(lx, ly + 0.04)), tth, tz))
            lean = 0.12 * np.clip(lz - 0.33, 0.0, 0.35)
            rise = U.smoothstep(0.38 + lean, 0.23 + lean, ly)
            fall = 0.18 + 0.82 * U.smoothstep(-0.10, 0.26, ly)          # the front stands highest: a roll
            across = 1.0 - 0.72 * U.smoothstep(0.06, 0.36, np.abs(lx))
            top = U.smoothstep(0.10, 0.40, lz)
            return 0.002 + (0.008 + Hc * rise * fall * across * top + 0.012 * top) * edge
        pad = mass(ctx, region, pad_t, k_round=0.014)
        form = S.Union([(ctx.scalp, 0.0), (pad, 0.006 * hh)])
        on = _Over(built.head, form)
        up = np.array([0, 0, 1.0])
        P = self.part
        th_part = 40.0 * P                                    # side part on the left (P = -1)
        ribbons = []

        def lay(d0, d1, r0, r1, flat, n, lift, bulge, warp=1.0):
            """A ribbon laid on the hair volume from direction d0 to d1 (from the
            skull centre), arching up by bulge; lift(s) is its height over the volume."""
            d0, d1 = _n(d0), _n(d1)
            pts, nrm, rad = [], [], []
            for i in range(n + 1):
                s_ = (i / n) ** warp                                  # warp > 1: denser near the root
                d = _n(d0 * (1 - s_) + d1 * s_ + up * bulge * math.sin(math.pi * s_))
                p, nn = on.root_dir(d, lift(s_))
                pts.append(p)
                nrm.append(nn)
                ramp = 0.30 + 0.70 * U.smoothstep(0.0, 0.16, s_)     # roots grow out of the volume thin
                rad.append(hh * (r0 * (1 - s_) ** 0.6 + r0 * r1 * s_) * ramp)
            return pts, rad, nrm, flat

        # top: strand groups from the front hairline over the quiff to the back,
        # fanning away from the part
        n_top = 14
        for i in range(n_top):
            th0 = -50.0 + 102.0 * i / (n_top - 1) + rng.uniform(-2.5, 2.5)
            if abs(th0 - th_part) < 4.5:
                continue
            el0 = el_at_z(ctx, th0, hz(th0) + 0.035)          # rooted just behind the hairline
            right = (th0 - th_part) * (-P)                    # >0 on the swept side
            if right >= 0:
                th1 = 180.0 + P * (14.0 + 0.62 * right)      # over the top to the back, fanning to the swept side
            else:
                th1 = P * (150.0 - 0.5 * abs(right))          # the short side of the part: back along that side
            el1 = -18.0 + 26.0 * min(1.0, abs(th0) / 55.0) + rng.uniform(-4, 4)
            jit = rng.uniform(0.004, 0.022)
            pk = rng.uniform(0.10, 0.22)
            lf = lambda s_, jit=jit, pk=pk: (-0.012 + 0.020 * U.smoothstep(0.0, 0.14, s_)  # noqa: E731
                                              + jit * math.exp(-((s_ - pk) / 0.22) ** 2))
            r0 = 0.044 + 0.012 * rng.random()
            ribbons.append((lay(ctx.dir(th0, el0), ctx.dir(th1, el1), r0, 0.45, 0.50, 22, lf, 0.30, warp=1.4), 0.0030))
        # a finer layer between them (separate strands on top of the quiff)
        for i in range(10):
            th0 = -34.0 + 70.0 * (i + 0.5) / 10 + rng.uniform(-3, 3)
            if abs(th0 - th_part) < 6.0:
                continue
            el0 = el_at_z(ctx, th0, hz(th0) + 0.06)
            right = (th0 - th_part) * (-P)
            th1 = 180.0 + P * (18.0 + 0.55 * max(right, 0.0))
            el1 = -5.0 + rng.uniform(-6, 6)
            jit = rng.uniform(0.016, 0.032)
            pk = rng.uniform(0.10, 0.22)
            lf = lambda s_, jit=jit, pk=pk: (-0.008 + 0.020 * U.smoothstep(0.0, 0.14, s_)  # noqa: E731
                                              + jit * math.exp(-((s_ - pk) / 0.18) ** 2))
            ribbons.append((lay(ctx.dir(th0, el0), ctx.dir(th1, el1), 0.028 + 0.008 * rng.random(), 0.40, 0.50, 18, lf,
                                0.30, warp=1.4), 0.0022))
        # sides: short, combed straight back, above and behind the ears
        for sgn in (-1, 1):
            for th, el_off, L_ in ((58, 0.035, 1.0), (70, 0.06, 0.95), (84, 0.10, 0.9), (98, 0.12, 0.85), (114, 0.16, 0.8)):
                t0 = sgn * (th + rng.uniform(-2, 2))
                el0 = el_at_z(ctx, t0, hz(t0) + el_off)
                t1 = sgn * (th + 70.0 * L_)
                el1 = el0 - 12.0 - 6.0 * rng.random()
                ribbons.append((lay(ctx.dir(t0, el0), ctx.dir(t1, el1), 0.042 + 0.008 * rng.random(), 0.35, 0.40, 9,
                                    lambda s_: 0.003, 0.0), 0.003))
        # back: from the crown down to the nape
        for th in np.linspace(140, 220, 7):
            t0 = th + rng.uniform(-3, 3)
            t0 = t0 if t0 <= 180 else t0 - 360
            el0 = 55.0 + rng.uniform(-5, 5)
            el1 = el_at_z(ctx, t0, hz(t0) + 0.02)
            ribbons.append((lay(ctx.dir(t0, el0), ctx.dir(t0 * 1.0, el1), 0.050, 0.30, 0.40, 8, lambda s_: 0.003, 0.0), 0.004))
        items = [pad]
        for cl, k in ribbons:
            items.append((clump_node(cl, k=0.0025 * hh), k * hh))
        # sideburns on the skin in front of the ears
        skin = built.skin_node
        for sx in (-1.0, 1.0):
            items.append((_sideburn(Hh, skin, sx), 0.010 * hh))
        node = S.Union(items)
        # fine comb lines along the swept-back flow (around the front-back axis)
        cz = o[2] + 0.12 * hh
        seed = self.seed

        def comb(X, Y, Z):
            phi = np.arctan2(X - o[0], Z - cz)
            n1 = S.noise3(X, Y * 0.25, Z, 40.0 / hh * 0.29, seed)
            u = phi * 46.0 + n1 * 0.9
            return (0.0012 * hh * (np.abs(np.sin(u)) ** 0.6 - 0.55)).astype(np.float32)
        node = S.Displace(node, comb, 0.0025 * hh)
        lo = ctx.center - hh * np.array([0.62, 0.62, 0.62])
        hi = ctx.center + hh * np.array([0.62, 0.70, 0.74])
        hair = finish(built.spec.name + "_hair", node, ctx, self.mat, _voxel(built, self.vox),
                      _budget(built, int(2200 * self.budget)), grooves=0.0, lo=lo, hi=hi)
        return [(hair, "hair")]


def _sideburn(Hh, skin, sx, top=0.06, bottom=-0.115, thick=0.010):
    """A short sideburn hugging the skin in front of one ear."""
    o, hh = Hh.o, Hh.hh
    e = Hh.lm["ear_l" if sx < 0 else "ear_r"]
    ey = (e[1] - o[1]) / hh

    def f(X, Y, Z):
        lx, ly, lz = (X - o[0]) / hh, (Y - o[1]) / hh, (Z - o[2]) / hh
        d = skin.ev(X, Y, Z) - thick * hh
        u = U.smoothstep(top, bottom, lz)                       # 0 at the top, 1 at the bottom
        y_back = ey + 0.035 + 0.02 * u
        y_front = ey + 0.125 - 0.050 * u
        r = np.maximum(y_back - ly, ly - y_front)
        r = np.maximum(r, np.maximum(bottom - lz, lz - (top + 0.08)))
        r = np.maximum(r, 0.20 - sx * lx)
        return S.smax(d, r * hh, 0.010 * hh).astype(np.float32)
    lo = o + hh * np.array([0.20 if sx > 0 else -0.60, ey - 0.05, bottom - 0.05])
    hi = o + hh * np.array([0.60 if sx > 0 else -0.20, ey + 0.20, top + 0.12])
    return S.Func(f, lo=lo, hi=hi)


class LongWavy(Style):
    """Long styled waves (Kiki), sculpted the Pixar way: a full scalp volume with a side part, a
    swept fringe across the forehead, and broad overlapping locks that merge into one sheet near
    the head and only separate toward the ends, all waving together (no separate noodles). Kept
    outside the body; side locks frame the face and fall in front of the shoulders."""

    def __init__(self, mat="hair_blonde", length=1.5, seed=5, wave=1.0, part=-22.0, n=18, sweep=True):
        self.mat, self.length, self.seed, self.wave, self.part, self.n, self.sweep = mat, length, seed, wave, part, n, sweep

    def build(self, built):
        ctx = Ctx(built.head)
        hh = ctx.hh
        L = built.layout
        H = L.H
        rng = np.random.default_rng(self.seed)
        region = hairline_region(ctx, front_z=0.31, temple_z=0.16, side_z=0.02, nape_z=-0.20)
        th_p = self.part
        # volume: full on top and at the crown, lifting off the part
        base = mass(ctx, region, lambda lz, lx, ly: 0.032 + 0.020 * U.smoothstep(0.05, 0.40, lz)
                    + 0.010 * U.smoothstep(-0.2, 0.2, -ly), k_round=0.016)
        pts = [ctx.root(th_p, el, 0.045)[0] for el in np.linspace(42, 100, 9)]
        part = S.Union([(S.Capsule(pts[i], pts[i + 1], 0.010 * hh), 0.0) for i in range(len(pts) - 1)])
        base = S.Subtract(base, part, 0.016 * hh)
        on = _Over(built.head, S.Union([(ctx.scalp, 0.0), (base, 0.004 * hh)]))
        # body collision: torso, neck and shoulders offset a little
        body = S.Union([(p.node, p.k) for p in L.parts if p.label in ("torso", "neck", "arm_l", "arm_r")])
        collide = S.Union([(ctx.scalp, 0.0), (S.Offset(body, 0.014 * H), 0.03 * H)])
        locks = []
        Lmax = self.length
        n = self.n
        for i in range(n):
            th = -180 + 360 * (i + 0.5) / n + rng.uniform(-3, 3)
            ath = abs(th)
            if ath < 48:
                continue   # the face stays free; the framing locks come next
            side = 1.0 if th > 0 else -1.0
            el = 4 + 26 * max(0.0, math.cos(math.radians(th))) + rng.uniform(-2, 2)
            length = Lmax * (0.90 + 0.10 * rng.random()) * (1.0 if ath > 75 else 0.92)
            tang = np.array([side * 0.35, -0.35 if ath > 110 else 0.05, -1.0])
            locks.append(self._lock(ctx, on, collide, th, el, tang, length, 0.115 + 0.015 * rng.random(), side, rng))
        # framing locks from the temples, falling in front of the shoulders
        for side in (-1.0, 1.0):
            for th, r0, fwd in ((side * 50.0, 0.100, 0.30), (side * 62.0, 0.110, 0.15)):
                locks.append(self._lock(ctx, on, collide, th, 16.0, np.array([side * 0.25, fwd, -1.0]), Lmax * 0.86, r0, side, rng))
        items = [base] + [(c, 0.010 * hh) for c in locks]
        if self.sweep:
            items.append((self._fringe(ctx, on), 0.014 * hh))
        node = S.Union(items)
        lo = ctx.center - np.array([hh * 0.95, hh * 0.95, hh * 0.6 + Lmax * hh])
        hi = ctx.center + hh * 0.85
        hair = finish(built.spec.name + "_hair", node, ctx, self.mat, _voxel(built, 0.0012), _budget(built, 3600),
                      grooves=0.0, lo=lo, hi=hi)
        return [(hair, "hair")]

    def _fringe(self, ctx, on):
        """The side-swept fringe: from the part over the top of the forehead, sweeping down past
        the opposite temple into the framing locks."""
        hh = ctx.hh
        th_p = self.part
        far = -math.copysign(1.0, th_p) if th_p else 1.0
        # (elevations from the skull centre: 0 is about brow height, 22 the hairline)
        path = [(th_p, 40.0, 0.020), (th_p * 0.3 + far * 8.0, 25.0, 0.030), (far * 24.0, 17.0, 0.034),
                (far * 44.0, 11.0, 0.030), (far * 60.0, 0.0, 0.022), (far * 70.0, -14.0, 0.014)]
        pts, rad, nrm = [], [], []
        m = len(path)
        for i, (th, el, lift) in enumerate(path):
            p, nn = on.root_dir(ctx.dir(th, el), lift)
            s_ = i / (m - 1)
            pts.append(p)
            nrm.append(nn)
            rad.append(hh * (0.075 + 0.040 * math.sin(math.pi * min(1.0, s_ * 1.4))) * (1.0 - 0.35 * s_ ** 2))
        # smooth the path: a few Chaikin passes so the sweep is one continuous curve
        for _ in range(3):
            P2, R2, N2 = [pts[0]], [rad[0]], [nrm[0]]
            for j in range(len(pts) - 1):
                for t in (0.25, 0.75):
                    P2.append(pts[j] * (1 - t) + pts[j + 1] * t)
                    R2.append(rad[j] * (1 - t) + rad[j + 1] * t)
                    N2.append(nrm[j] * (1 - t) + nrm[j + 1] * t)
            P2.append(pts[-1]); R2.append(rad[-1]); N2.append(nrm[-1])
            pts, rad, nrm = P2, R2, N2
        return clump_node((pts, rad, nrm, 0.42), k=0.006 * hh)

    def _lock(self, ctx, on, collide, th, el, tang, length_hh, r0, side, rng):
        """One lock: laid over the scalp volume from the part down to (th, el), so the hair flows
        from the parting with soft grooves between the locks, then falling (_fall)."""
        hh = ctx.hh
        th_p = self.part
        start = ctx.dir(th_p + (th - th_p) * 0.08, 74.0)
        end = ctx.dir(th, el)
        pts, rad, nrm = [], [], []
        m = 8
        for i in range(m):
            s_ = i / m
            d = _n(start * (1 - s_) + end * s_)
            p, nn = on.root_dir(d, 0.004 + 0.008 * s_)
            pts.append(p)
            nrm.append(nn)
            rad.append(hh * r0 * (0.55 + 0.45 * U.smoothstep(0.0, 0.6, s_)))
        p, nn = on.root_dir(end, 0.012)
        f_pts, f_rad, f_nrm = self._fall(ctx, collide, p, nn, tang, length_hh, r0, side, th, rng)
        return clump_node((pts + f_pts, rad + f_rad, nrm + f_nrm, 0.42), k=0.008 * hh)

    def _fall(self, ctx, collide, p, n, tang, length_hh, r0, side, th, rng):
        hh = ctx.hh
        steps = 18
        seg = length_hh * hh / steps
        t = _n(np.asarray(tang) - n * (np.asarray(tang) @ n))
        pts, rad, nrm = [p.copy()], [r0 * hh], [n.copy()]
        # one shared wave for the whole head (a touch of phase drift around it), so the locks wave
        # together like a set style instead of each doing its own thing
        ph = 0.6 + math.radians(th) * 0.25 * side + rng.uniform(-0.15, 0.15)
        for i in range(steps):
            s = (i + 1) / steps
            t = _n(t + np.array([0, 0, -0.30]))
            q = pts[-1] + t * seg
            d = S.eval_points(collide, q[None])[0]
            if d < 0.014 * hh:
                g = S.gradient(collide, q[None].astype(np.float32))[0].astype(np.float64)
                q = q + g * (0.014 * hh - d)
                t = _n(t - g * min(0.0, t @ g))
            g = S.gradient(collide, q[None].astype(np.float32))[0].astype(np.float64)
            # waves outward from the body (S-curves), growing toward the ends
            amp = 0.045 * hh * self.wave * U.smoothstep(0.10, 0.6, s)
            q = q + g * amp * math.sin(ph + s * 2.0 * math.pi * 1.25)
            pts.append(q)
            # broad at the root, narrowing to a chunky rounded end
            rad.append(hh * r0 * (1.0 - 0.45 * s ** 1.5))
            nrm.append(g)
        # the ends turn under a little, toward the body, and finish round
        inward = _n(-nrm[-1] * 0.5 + t)
        for j, a in enumerate((0.4, 0.8)):
            pts.append(pts[-1] + _n(t * (1 - a) + inward * a) * seg * 0.45)
            rad.append(hh * r0 * (0.52 - 0.08 * j))
            nrm.append(nrm[-1])
        return pts[1:], rad[1:], nrm[1:]


# ---------------------------------------------------------------------------
# generic styles for the crowd: hair kind x hat
# ---------------------------------------------------------------------------
def police_cap(ctx, mat="fabric_navy", band_mat="plastic_black", badge="gold"):
    hh = ctx.hh
    n, c = cap_band(ctx, front_z=0.30, back_z=0.10)
    sk = ctx.H.lm
    cw, cd = sk["cw"], sk["cd"]
    top_c = c + n * 0.20 * hh + np.array([0, 0.02 * hh, 0])
    crown = S.Union([S.RoundCone(c + n * 0.02 * hh, top_c, hh * (cw + 0.03), hh * (cw + 0.09)),
                     (S.Ellipsoid(top_c, [hh * (cw + 0.09), hh * (cd + 0.06), 0.035 * hh]), 0.02 * hh)])
    crown = S.Intersect(crown, S.Plane(-n, point=c), 0.002 * hh)
    crown.lo, crown.hi = c - hh * 0.8, c + hh * 0.8
    band = S.Intersect(S.Shell(S.RoundCone(c + n * 0.02 * hh, top_c, hh * (cw + 0.034), hh * (cw + 0.09)), 0.004 * hh),
                       S.Max([S.Plane(-n, point=c), S.Plane(n, point=c + n * 0.06 * hh)]), 0.001 * hh)
    band.lo, band.hi = crown.lo, crown.hi
    fwd = _n(np.array([0, 1.0, 0]) - n * n[1])
    F = c + fwd * hh * (cd + 0.02) + n * 0.01 * hh
    R = np.stack([np.cross(fwd, n), fwd, n], axis=1)
    peak = S.Intersect(S.Ellipsoid(F + fwd * 0.04 * hh, [hh * 0.30, hh * 0.16, 0.01 * hh], R), S.Plane(-fwd, point=F - fwd * 0.02 * hh), 0.002 * hh)
    peak.lo, peak.hi = F - hh * 0.5, F + hh * 0.5
    bdg = S.Ellipsoid(c + fwd * hh * (cd + 0.09) + n * 0.11 * hh, [0.035 * hh, 0.012 * hh, 0.04 * hh], R)
    node = S.Union([crown, (band, 0.001 * hh), (peak, 0.004 * hh), (bdg, 0.002 * hh)])
    return node, [(crown, mat), (band, band_mat), (peak, "plastic_black"), (bdg, badge)], (n, c)


def paper_hat(ctx, mat="plastic_cup_white", stripe="plastic_red"):
    """Folded paper garrison cap of a hot-dog vendor."""
    hh = ctx.hh
    sk = ctx.H.lm
    n, c = cap_band(ctx, front_z=0.40, back_z=0.28)
    top = c + n * 0.02 * hh
    w, l, h = (sk["cw"] * 0.92) * hh, (sk["cd"] * 1.02) * hh, 0.24 * hh

    def tent(X, Y, Z):
        q = S._local(X, Y, Z, top, frame_from(n, (1.0, 0, 0)))
        qx, qy, qz = q
        e = np.sqrt((qx / w) ** 2 + (qy / l) ** 2 + (np.maximum(qz, 0) / h) ** 2) - 1.0
        wedge = np.abs(qx) - w * np.clip(1.0 - qz / h, 0.05, 1.0)       # walls lean in to a ridge
        return np.maximum(np.maximum(e * min(w, h), wedge), -qz - 0.01 * hh).astype(np.float32)
    body = S.Func(tent, lo=top - hh, hi=top + hh)
    shell = S.Intersect(S.Shell(body, 0.006 * hh), S.Plane(-n, point=c + n * 0.005 * hh), 0.002 * hh)
    shell.lo, shell.hi = top - hh, top + hh
    band = S.Intersect(S.Offset(shell, 0.002 * hh), S.Plane(n, point=c + n * 0.05 * hh), 0.001 * hh)
    band.lo, band.hi = shell.lo, shell.hi
    node = S.Union([shell, (band, 0.001 * hh)])
    return node, [(shell, mat), (band, stripe)], (n, c)


class Styled(Style):
    """Crowd hair: kind in short | buzz | bob | ponytail | curly | bald,
    hat in None | cap | cap_back | sunhat | bucket | police | paper."""

    def __init__(self, kind="short", mat="hair_brown", hat=None, hat_mat="fabric_red", hat_under=None, seed=1,
                 band_mat="fabric_straw_band", length=1.0):
        self.kind, self.mat, self.hat, self.hat_mat, self.seed = kind, mat, hat, hat_mat, seed
        self.hat_under = hat_under or hat_mat
        self.band_mat = band_mat
        self.length = length

    def build(self, built):
        ctx = Ctx(built.head)
        hh = ctx.hh
        rng = np.random.default_rng(self.seed)
        out = []
        hat_node, hat_parts, band = None, None, None
        if self.hat in ("cap", "cap_back"):
            band = cap_band(ctx, front_z=0.24, back_z=-0.02)
            hat_node, info = baseball_cap(ctx, mat=self.hat_mat, band=band, backwards=self.hat == "cap_back", under_mat=self.hat_under)
            hat_parts = None
        elif self.hat in ("sunhat", "bucket"):
            hat_node, info = sun_hat(ctx, mat=self.hat_mat, band_mat=self.band_mat, brim=0.36 if self.hat == "sunhat" else 0.16,
                                     height=0.20 if self.hat == "sunhat" else 0.16)
            band = (info["n"], info["c"])
            hat_parts = [(info["band"], self.band_mat)]
        elif self.hat == "police":
            hat_node, hat_parts, band = police_cap(ctx, mat=self.hat_mat)
        elif self.hat == "paper":
            hat_node, hat_parts, band = paper_hat(ctx, mat=self.hat_mat)
        k = self.kind
        if k != "bald":
            fz = {"short": 0.30, "buzz": 0.30, "bob": 0.30, "ponytail": 0.31, "curly": 0.30}.get(k, 0.3)
            reg = hairline_region(ctx, front_z=fz, temple_z=0.14, side_z=0.0 if k != "bob" else -0.05,
                                  nape_z=-0.16 if k in ("short", "buzz", "curly") else -0.20)
            if band is not None:
                n, c = band
                below = S.Func(lambda X, Y, Z, n=n, c=c: ((X - c[0]) * n[0] + (Y - c[1]) * n[1] + (Z - c[2]) * n[2] - 0.05 * hh).astype(np.float32))
                reg = S.Max([reg, below])
            thick = {"short": 0.030, "buzz": 0.012, "bob": 0.036, "ponytail": 0.024, "curly": 0.050}[k]
            base = mass(ctx, reg, lambda lz, lx, ly, t=thick: t + 0.010 * U.smoothstep(0.1, 0.4, lz) * (t > 0.02), k_round=0.012)
            items = [base]
            if k == "short":
                for th in np.linspace(-150, 150, 14):
                    th += rng.uniform(-5, 5)
                    d0 = ctx.dir(th, 40 + 10 * math.cos(math.radians(th)))
                    d1 = ctx.dir(th * 1.08 + (8 if th >= 0 else -8), 14 + 6 * math.cos(math.radians(th)))
                    items.append((clump_node(scalp_clump(ctx, d0, d1, 0.060, r1=0.3, flat=0.5, n=6, lift=lambda s: 0.030, bulge=0.1)), 0.008 * hh))
            elif k == "curly":
                def curls(X, Y, Z, s=self.seed):
                    return (-0.016 * hh * np.abs(S.noise3(X, Y, Z, 55.0 / hh * 0.29, s)) - 0.006 * hh * S.noise3(X, Y, Z, 140.0 / hh * 0.29, s + 1)).astype(np.float32)
                items = [S.Displace(base, curls, 0.024 * hh)]
            elif k == "bob":
                for th in np.linspace(-160, 160, 18):
                    if abs(th) < 30:
                        continue
                    th += rng.uniform(-4, 4)
                    tang = np.array([0.4 * np.sign(th), -0.2, -1.0])
                    items.append((clump_node(grow(ctx, th, 30 + 10 * math.cos(math.radians(th)), tang, 0.42 * self.length, 0.070,
                                                  r1=0.45, flat=0.55, steps=8, gravity=0.5, hug=0.036, hug_until=0.75, out=0.3, lift=0.02)), 0.010 * hh))
                for th in np.linspace(-26, 26, 4):   # fringe
                    items.append((clump_node(grow(ctx, th, 46, np.array([0.1, 0.4, -1.0]), 0.20, 0.060, r1=0.4, flat=0.5, steps=6,
                                                  gravity=0.3, hug=0.03, hug_until=1.0, lift=0.02)), 0.010 * hh))
            elif k == "ponytail":
                tie = ctx.P(0, -0.42, 0.18 if band is None else 0.05)
                for th in np.linspace(-160, 160, 14):
                    th += rng.uniform(-3, 3)
                    el = 18 + 12 * math.cos(math.radians(th))
                    p, n_ = ctx.root(th, el, 0.0)
                    items.append((clump_node(grow(ctx, th, el, tie - p, np.linalg.norm(tie - p) / hh * 0.9, 0.050, r1=0.6, flat=0.4,
                                                  steps=7, hug=0.030, hug_until=1.0, lift=0.015)), 0.008 * hh))
                tail = [tie + np.array([0, -0.03 * hh, 0])]
                for i in range(1, 9):
                    s = i / 8
                    tail.append(tie + hh * np.array([0.03 * math.sin(s * 5), -0.10 - 0.08 * s, -0.55 * s * self.length]))
                rad = [hh * 0.075 * (1 - 0.7 * (i / 8) ** 1.3) for i in range(9)]
                nrm = [np.array([0, -1.0, 0])] * 9
                items.append((clump_node((tail, rad, nrm, 0.75)), 0.02 * hh))
                items.append((S.Torus(tie + np.array([0, -0.035 * hh, -0.02 * hh]), 0.055 * hh, 0.014 * hh, frame_from((0, -0.6, -0.8), (1, 0, 0))), 0.004 * hh))
            node = S.Union(items)
            lo = ctx.center - hh * 0.75
            lo[2] -= 0.5 * hh * self.length
            hi = ctx.center + hh * 0.75
            hair = finish(built.spec.name + "_hair", node, ctx, self.mat, _voxel(built, 0.0011), _budget(built, 2600 if k in ("bob", "ponytail") else 2000),
                          grooves=0.0016 if k != "curly" else 0.0, lo=lo, hi=hi)
            out.append((hair, "hair"))
        if hat_node is not None:
            hat = MO.from_sdf(built.spec.name + "_hat", hat_node, hat_node.lo - 0.01, hat_node.hi + 0.01, _voxel(built, 0.0013),
                              _budget(built, 1300))
            if self.hat in ("cap", "cap_back"):
                _cap_materials(hat, info)
            else:
                C = U.face_centers(hat)
                mats = np.array([self.hat_mat] * len(C), dtype=object)
                for node_, m_ in (hat_parts or []):
                    d = S.eval_points(node_, C)
                    mats[d < 0.0008] = m_
                U.set_face_materials(hat, list(mats))
            out.append((hat, "hat"))
            n, c = band
            sk = ctx.H.lm
            self._hide = [S.Intersect(S.Ellipsoid(c + n * 0.05 * hh, [hh * (sk["cw"] - 0.01), hh * (sk["cd"] - 0.01), hh * 0.3]),
                                      S.Plane(-n, point=c + n * 0.035 * hh))]
        return out

    def hide(self, built):
        return getattr(self, "_hide", [])
