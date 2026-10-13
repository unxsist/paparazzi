"""Garments as SDF layers over the skin field, plus separate shells.

A layer is the skin offset outward by a thickness (with an optional drape
hull for loose cloth), clipped to a region (negative inside), with fold
displacement; hems are rounded where the region ends.  Extras (collars,
cuffs, waistbands, pockets, belt loops ...) are unioned onto the layered
field and get their own material names.  Shells (camera strap, skirts,
open jacket fronts, ties ...) are meshed separately and skinned from the
same labels.

Every garment's build(L, Hh, spec) returns a dict with:
  layers, extras, materials {layer/extra name: material},
  submaterials {layer name: fn(centers, current) -> names},
  shells [dict(name, node, voxel, budget, material | classify, labels)]
"""
import math

import numpy as np

from . import sdf as S
from . import util as U
from .body import _n, frame_from, rot_about


# ---------------------------------------------------------------------------
# region helpers (negative inside)
# ---------------------------------------------------------------------------
def above(z, tilt_y=0.0):
    """Inside when Z > z + tilt_y * Y."""
    return S.Plane((0.0, -tilt_y, -1.0), point=(0, 0, z))


def below(z, tilt_y=0.0):
    return S.Plane((0.0, tilt_y, 1.0), point=(0, 0, z))


def keep_side(n, point):
    """Inside where (p - point) . n > 0."""
    return S.Plane(-np.asarray(n, np.float64), point=point)


def xabs_below(x):
    """Inside where |X| < x."""
    return S.Func(lambda X, Y, Z: np.abs(X) - x)


def bound_box(lo, hi):
    lo, hi = np.asarray(lo, np.float64), np.asarray(hi, np.float64)
    return S.RoundBox((lo + hi) * 0.5, (hi - lo) * 0.5, 0.0)


def ring(center, normal, major, minor, name=None):
    R = frame_from(normal, (1.0, 0, 0))
    return S.Torus(center, major, minor, R)


def limb_radius_at(node, center, axis, guess, n=12):
    """Average radius of the field around `axis` at `center` (cross section)."""
    axis = _n(axis)
    u = _n(np.cross(axis, [0.3, 0.2, 0.9]))
    v = np.cross(axis, u)
    rs = []
    for i in range(n):
        a = 2 * math.pi * i / n
        d = u * math.cos(a) + v * math.sin(a)
        lo, hi = 0.0, guess * 3.0
        for _ in range(22):
            mid = (lo + hi) * 0.5
            val = S.eval_points(node, (center + d * mid)[None, :])[0]
            if val < 0:
                lo = mid
            else:
                hi = mid
        rs.append((lo + hi) * 0.5)
    return float(np.mean(rs))


def surface_path(field_node, pts, inward, offset):
    """Project points onto the surface marching along per-point inward
    directions; returns surface points pushed out by `offset` and normals."""
    P = np.asarray(pts, np.float64)
    D = np.asarray(inward, np.float64)
    D = D / np.linalg.norm(D, axis=1, keepdims=True)
    out = []
    for p, d in zip(P, D):
        start = p - d * 0.25
        # march until inside, remembering the closest approach
        t = 0.0
        prev = S.eval_points(field_node, start[None], marg=0.3)[0]
        hit, best, best_v = None, start, prev
        while t < 0.6:
            t += 0.004
            q = start + d * t
            v = S.eval_points(field_node, q[None], marg=0.3)[0]
            if v < best_v:
                best, best_v = q, v
            if v < 0 <= prev:
                a, b = t - 0.004, t
                for _ in range(16):
                    m = (a + b) * 0.5
                    if S.eval_points(field_node, (start + d * m)[None], marg=0.3)[0] < 0:
                        b = m
                    else:
                        a = m
                hit = start + d * (a + b) * 0.5
                break
            prev = v
        if hit is None:      # missed the body: slide the closest approach onto the surface
            q = best.astype(np.float64)
            for _ in range(6):
                v = S.eval_points(field_node, q[None], marg=0.3)[0]
                g = S.gradient(field_node, q[None].astype(np.float32))[0].astype(np.float64)
                if not np.all(np.isfinite(g)) or np.linalg.norm(g) < 1e-6:
                    break
                q = q - g * v
            hit = q
        out.append(hit)
    Q = np.array(out)
    N = S.gradient(field_node, Q.astype(np.float32)).astype(np.float64)
    bad = ~np.all(np.isfinite(N), axis=1) | (np.linalg.norm(np.nan_to_num(N), axis=1) < 0.5)
    if bad.any():
        N[bad] = -D[bad]
    return Q + N * offset, N


def smooth_curve(Q, N, iters=3, closed=False):
    """Moving-average smoothing of a projected path and its normals (keeps the ends)."""
    Q = np.asarray(Q, np.float64).copy()
    N = np.asarray(N, np.float64).copy()
    for _ in range(iters):
        if closed:
            Q = (np.roll(Q, 1, 0) + 2 * Q + np.roll(Q, -1, 0)) / 4
            N = (np.roll(N, 1, 0) + 2 * N + np.roll(N, -1, 0)) / 4
        else:
            Q[1:-1] = (Q[:-2] + 2 * Q[1:-1] + Q[2:]) / 4
            N[1:-1] = (N[:-2] + 2 * N[1:-1] + N[2:]) / 4
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    return Q, N


def chain_node(points, radii, normals, flat, k):
    items = []
    for i in range(len(points) - 1):
        nrm = normals[i] + normals[i + 1]
        items.append((S.FlatCone(points[i], points[i + 1], radii[i], radii[i + 1], nrm, flat), k))
    return S.Union(items)


def smooth_path(pts, n_out):
    """Catmull-Rom resample of a closed/open polyline."""
    P = np.asarray(pts, np.float64)
    out = []
    m = len(P)
    for i in range(m - 1):
        p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, m - 1)]
        steps = max(1, n_out // (m - 1))
        for s in range(steps):
            t = s / steps
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-1])
    return np.array(out)


# ---------------------------------------------------------------------------
# fold functions (outward displacement in metres)
# ---------------------------------------------------------------------------
def ridge(u, sharp=2.0):
    """Soft fold profile in [0, 1] with rounded crests and tighter valleys."""
    return (0.5 + 0.5 * np.cos(2 * math.pi * u)) ** sharp


def bands_z(z0, z1, amp, wl, seed=0, warp=0.25, sharp=2.0, fade=0.3):
    """Horizontal folds between z0 and z1 with a wavy, irregular phase."""
    def f(X, Y, Z):
        n = S.noise3(X, Y, Z, 7.0, seed)
        n2 = S.noise3(X, Y, Z, 19.0, seed + 7)
        u = (Z + (n * warp + n2 * warp * 0.3) * wl) / wl
        env = U.smoothstep(z0, z0 + (z1 - z0) * fade, Z) * (1 - U.smoothstep(z1 - (z1 - z0) * fade, z1, Z))
        a = amp * (0.75 + 0.25 * S.noise3(X, Y, Z, 11.0, seed + 3))
        return (a * ridge(u, sharp) * env).astype(np.float32)
    return f


def limb_rings(a, b, amp, wl, s0, s1, seed=0, tilt=0.3, sharp=2.0, back_boost=0.0, front_axis=(0, 1.0, 0)):
    """Folds around a limb segment a->b between fractions s0..s1."""
    a = np.asarray(a, np.float64)
    b = np.asarray(b, np.float64)
    ax = b - a
    L = np.linalg.norm(ax)
    ax /= L
    fwd = _n(np.asarray(front_axis) - ax * (np.asarray(front_axis) @ ax))
    side = np.cross(ax, fwd)

    def f(X, Y, Z):
        px, py, pz = X - a[0], Y - a[1], Z - a[2]
        s = (px * ax[0] + py * ax[1] + pz * ax[2]) / L
        cf = px * fwd[0] + py * fwd[1] + pz * fwd[2]
        cs = px * side[0] + py * side[1] + pz * side[2]
        th = np.arctan2(cs, cf)
        n = S.noise3(X, Y, Z, 9.0, seed)
        u = s * L / wl + tilt * np.sin(th + n) + n * 0.35
        env = U.smoothstep(s0, s0 + 0.08, s) * (1 - U.smoothstep(s1 - 0.08, s1, s))
        boost = 1.0 + back_boost * (0.5 - 0.5 * np.cos(th))
        return (amp * boost * ridge(u, sharp) * env).astype(np.float32)
    return f


def add_folds(*fs):
    fs = [f for f in fs if f is not None]

    def g(X, Y, Z):
        r = 0.0
        for f in fs:
            r = r + f(X, Y, Z)
        return r
    return g


# ---------------------------------------------------------------------------
class Garment:
    def build(self, L, Hh, spec):
        raise NotImplementedError


class TShirt(Garment):
    """Loose crew-neck t-shirt with short sleeves, collar rib, sleeve bands,
    waist bunching and drape."""

    def __init__(self, mat="cloth_red", rib=None, sleeve=0.42, hem=0.06, loose=1.0, neck="crew",
                 logo=None, tucked=False, sleeveless=False, crop=None, name="shirt", sleeve_len=None, pattern=None):
        self.mat, self.rib = mat, rib or mat
        self.sleeve, self.hem, self.loose, self.neck = sleeve, hem, loose, neck
        self.logo, self.tucked, self.sleeveless, self.crop = logo, tucked, sleeveless, crop
        self.name = name
        self.sleeve_len = sleeve_len
        self.pattern = pattern          # (accent material, blob size in m, coverage 0..1): a printed pattern

    def build(self, L, Hh, spec):
        H, bp = L.H, L.bp
        j = L.j
        nm = self.name
        z_hem = (L.z_crotch + self.hem * H) if self.crop is None else (L.z_waist + self.crop * H)
        regs = [above(z_hem, tilt_y=0.10)]
        layers, extras, mats = [], [], {}
        # sleeves
        for s, sx in (("l", -1.0), ("r", 1.0)):
            S0, Ee = j["shoulder_" + s], j["elbow_" + s]
            d = j["arm_dir_" + s]
            if self.sleeveless:
                hp = S0 + d * (-0.01 * H)
            elif self.sleeve_len is not None:   # long sleeves: fraction along the forearm
                W = j["wrist_" + s]
                hp = Ee + (W - Ee) * self.sleeve_len
                d = j["fore_dir_" + s]
            else:
                hp = S0 + d * (self.sleeve * bp.upper_len * H)
            beyond = keep_side(d, hp)
            lateral = S.Func(lambda X, Y, Z, sx=sx: (bp.chest_w + 0.010) * H - sx * X)
            near_arm = S.Min([S.Cylinder(S0, j["arm_dir_" + s], bp.arm_r * H * 2.4),
                              S.Cylinder(Ee, j["fore_dir_" + s], bp.fore_r * H * 2.6)])
            regs.append(S.Neg(S.Max([beyond, lateral, near_arm])))
            if not self.sleeveless:
                ra = limb_radius_at(L_skin(L), hp, d, bp.arm_r * H)
                extras.append((nm + "_cuff", ring(hp - d * 0.004 * H, d, ra + 0.0065 * self.loose * H ** 0 * 1.0 + 0.004, 0.0040), 0.004))
                mats[nm + "_cuff"] = self.rib
        # neckline: the shirt stays below a tilted neckline plane near the neck,
        # and below a cap plane everywhere (never climbs the jaw)
        na, nb = L.neck_a, L.neck_b
        ndir = _n(nb - na)
        drop = {"crew": 0.0, "scoop": 0.045, "v": 0.03, "none": 0.0}.get(self.neck, 0.0)
        front = np.array([0, (bp.chest_d * 0.55) * H, L.z_sh + (0.010 - drop) * H])
        back = np.array([0, -bp.chest_d * 0.5 * H, L.z_sh + 0.034 * H])
        nrm = _n(np.cross(back - front, [1.0, 0, 0]))
        if nrm[2] < 0:
            nrm = -nrm
        cpt = (front + back) * 0.5
        below_neck = keep_side(-nrm, cpt)
        rn = limb_radius_at(L_skin(L), cpt, ndir, bp.neck_r * H * 1.2)
        minor = 0.0052 * H / 1.55
        Rc = rn + minor * 0.55 + (drop * H * 1.2)
        cyl = S.Cylinder(L.neck_a, ndir, Rc)
        cap_z = min(L.z_sh + 0.040 * H, L.z_chin - 0.008 * H)
        y_front = float(L.neck_a[1] + Rc)
        behind = S.Func(lambda X, Y, Z, y0=y_front: Y - y0)
        regs.append(S.Min([below_neck, S.Max([S.Neg(cyl), S.Min([below(cap_z), behind])])]))
        if self.neck == "crew":
            extras.append((nm + "_collar", ring(cpt + nrm * 0.001, nrm, Rc, minor), 0.004))
            mats[nm + "_collar"] = self.rib
        if self.neck == "none":
            regs.pop()
            regs.append(S.Max([S.Neg(S.Cylinder(L.neck_a, ndir, rn + 0.0035)), below(L.z_sh + 0.040 * H)]))
        regs.append(xabs_below(0.30 * H))
        regs.append(bound_box((-0.6 * H, -0.3 * H, z_hem - 0.05 * H), (0.6 * H, 0.3 * H, L.z_chin)))
        region = S.Max(regs)
        lo = self.loose
        zc, zw = L.z_chest, L.z_waist

        def tfun(X, Y, Z):
            return (0.0035 + 0.006 * lo * U.smoothstep(zc + 0.02 * H, zw, Z)).astype(np.float32)
        folds = add_folds(
            bands_z(z_hem, zw + 0.05 * H, 0.0024 * lo, 0.034 * H / 1.55 * 1.55, seed=3),
            bands_z(zc - 0.02 * H, zc + 0.05 * H, 0.0010 * lo, 0.05, seed=5, sharp=1.5),
            limb_rings(j["shoulder_l"], j["elbow_l"], 0.0016 * lo, 0.028, 0.05, self.sleeve + 0.02, seed=8, back_boost=0.8),
            limb_rings(j["shoulder_r"], j["elbow_r"], 0.0016 * lo, 0.028, 0.05, self.sleeve + 0.02, seed=9, back_boost=0.8),
        )
        lay = S.Layer(nm, region, tfun, fold=folds, round_k=0.006, amp=0.04)
        if not self.tucked:
            hull_c = np.array([0, bp.belly * 0.4 * H, (zc + z_hem) * 0.5])
            hull = S.Ellipsoid(hull_c, [(bp.chest_w * 1.04 + bp.belly * 0.3) * H,
                                        (bp.chest_d * 1.08 + bp.belly * 0.65) * H,
                                        (zc - z_hem) * 0.5 + 0.075 * H])
            lay.hull = hull
            lay.hull_k = 0.03 * H
        layers.append(lay)
        mats[nm] = self.mat
        res = dict(layers=layers, extras=extras, materials=mats)
        if self.logo:
            lc = np.array([0.045 * H, bp.chest_d * 1.0 * H, zc + 0.03 * H])

            def logo_fn(C, cur, lc=lc, r=0.022 * H, mat=self.logo):
                d = np.linalg.norm((C - lc) * np.array([1.0, 0.4, 1.0]), axis=1)
                out = cur.copy()
                out[(d < r) & (C[:, 1] > 0)] = mat
                return out
            res["submaterials"] = {nm: logo_fn}
        if self.pattern:
            pm, size, cover = self.pattern
            seed = spec.seed + 17

            def pat_fn(C, cur, pm=pm, size=size, cover=cover, seed=seed):
                n = S.noise3(C[:, 0], C[:, 1], C[:, 2], 1.0 / size, seed)
                out = cur.copy()
                out[n > 1.0 - 2.0 * cover] = pm
                return out
            res["submaterials"] = {nm: pat_fn}
        return res


def L_skin(L):
    """Skin node of the layout parts only (for radius probes)."""
    if not hasattr(L, "_skin_probe"):
        L._skin_probe = S.Union([(p.node, p.k) for p in L.parts])
    return L._skin_probe


class Jeans(Garment):
    """Straight-leg jeans: waistband with loops, back pockets, front pocket
    seams, fly, knee folds, stacked ankles and optional rolled cuffs."""

    def __init__(self, mat="cloth_denim", cuff_mat=None, cuff=True, loose=1.0, hem=0.018, wb=0.012,
                 name="jeans", shorts=None, pockets=True, cargo=False, crease=False):
        self.mat, self.cuff_mat = mat, cuff_mat or mat
        self.cuff, self.loose, self.hem, self.wb = cuff, loose, hem, wb
        self.name = name
        self.shorts = shorts          # None or fraction down the thigh
        self.pockets, self.cargo, self.crease = pockets, cargo, crease

    def build(self, L, Hh, spec):
        H, bp, j = L.H, L.bp, L.j
        nm = self.name
        z_wb = L.z_waist - self.wb * H
        if self.shorts is not None:
            z_hem = L.z_knee + (L.z_hipj - L.z_knee) * self.shorts
        else:
            z_hem = L.z_ankle + self.hem * H
        regs = [below(z_wb, tilt_y=-0.12), above(z_hem), xabs_below(max(0.15 * H, (bp.pelvis_w + 0.03) * H)),
                bound_box((-0.4 * H, -0.3 * H, z_hem - 0.02), (0.4 * H, 0.3 * H, z_wb + 0.05 * H))]
        region = S.Max(regs)
        lo = self.loose
        # straight-leg drape hull per leg
        hulls = []
        for s in ("l", "r"):
            hj, K, A = j["hipj_" + s], j["knee_" + s], j["ankle_" + s]
            r_top = bp.thigh_r * H * 1.02
            r_knee = bp.knee_r * H * 1.15 + 0.010 * lo
            r_ank = bp.knee_r * H * 1.05 + 0.012 * lo
            hulls.append((S.RoundCone(hj + (K - hj) * 0.35, K, r_top * 0.92, r_knee), 0.03 * H))
            hulls.append((S.RoundCone(K, np.array([A[0], A[1] + 0.004 * H, z_hem]), r_knee, r_ank), 0.02 * H))
        hull = S.Union(hulls)

        def tfun(X, Y, Z):
            return np.full(np.broadcast(X, Y, Z).shape, 0.0045, np.float32)
        folds = []
        for s in ("l", "r"):
            hj, K, A = j["hipj_" + s], j["knee_" + s], j["ankle_" + s]
            folds.append(limb_rings(K + (hj - K) * 0.25, A, 0.0022 * lo, 0.030, 0.0, 0.30, seed=11 if s == "l" else 12,
                                    tilt=0.45, back_boost=1.2))
            if self.shorts is None:
                ankle_top = np.array([A[0], A[1], z_hem + 0.10 * H])
                folds.append(limb_rings(ankle_top, np.array([A[0], A[1], z_hem]), 0.0032 * lo, 0.022, 0.0, 1.0,
                                        seed=21 if s == "l" else 22, tilt=0.55, sharp=1.6))
            # crotch whiskers on the front of the upper thigh
            folds.append(_whiskers(hj, K, s, H, 0.0016))
        fold = add_folds(*folds)
        lay = S.Layer(nm, region, tfun, fold=fold, round_k=0.005, amp=0.05)
        lay.hull = hull
        lay.hull_k = 0.02 * H
        layers = [lay]
        mats = {nm: self.mat}
        extras = []
        # waistband: a slightly proud band under the shirt line
        band_reg = S.Max([below(z_wb, tilt_y=-0.12), above(z_wb - 0.024 * H, tilt_y=-0.12),
                          xabs_below((bp.pelvis_w + 0.04) * H),
                          bound_box((-0.4 * H, -0.3 * H, z_wb - 0.05 * H), (0.4 * H, 0.3 * H, z_wb + 0.04 * H))])
        band = S.Layer(nm + "_band", band_reg, 0.0072, round_k=0.003, amp=0.02)
        layers.append(band)
        mats[nm + "_band"] = self.mat
        if self.pockets:
            for sx in (-1, 1):
                pc = np.array([sx * 0.046 * H, -0.2, z_wb - 0.075 * H])
                preg = S.Max([S.RoundBox(pc, [0.033 * H, 0.25, 0.038 * H], 0.010 * H), S.Func(lambda X, Y, Z: Y + 0.01 * H),
                              bound_box((sx * 0.046 * H - 0.05 * H, -0.3 * H, z_wb - 0.14 * H), (sx * 0.046 * H + 0.05 * H, 0.0, z_wb))])
                layers.append(S.Layer(nm + "_pocket", preg, 0.0060 + 0.0012, round_k=0.0015, amp=0.02))
            mats[nm + "_pocket"] = self.mat
        if self.cargo:
            for sx in (-1, 1):
                hj, K = j["hipj_" + (("l", "r")[sx > 0])], j["knee_" + (("l", "r")[sx > 0])]
                mid = hj + (K - hj) * 0.55
                pc = mid + np.array([sx * 0.06 * H, 0, 0])
                preg = S.Max([S.RoundBox(pc, [0.08 * H, 0.04 * H, 0.05 * H], 0.008 * H), S.Func(lambda X, Y, Z, sx=sx, x0=mid[0]: -(sx * (X - x0)))])
                layers.append(S.Layer(nm + "_cargo", preg, 0.0140, round_k=0.002, amp=0.03))
            mats[nm + "_cargo"] = self.mat
        # belt loops
        n_loops = 6
        for i in range(n_loops):
            a = -math.pi * 0.5 + 2 * math.pi * (i + 0.5) / n_loops
            d = np.array([math.cos(a), math.sin(a), 0.0])
            p0 = np.array([0, 0, z_wb - 0.012 * H]) + d * 0.5
            q, nrm = surface_path(L_skin(L), [p0], [-d], 0.0078)
            R = frame_from((0, 0, 1.0), np.cross([0, 0, 1.0], nrm[0]))
            extras.append((nm + "_loop", S.RoundBox(q[0], [0.006 * H, 0.0022, 0.017 * H], 0.0015, R), 0.002))
        mats[nm + "_loop"] = self.mat
        if self.cuff and self.shorts is None:
            for s in ("l", "r"):
                A = j["ankle_" + s]
                c = np.array([A[0], A[1] + 0.004 * H, z_hem + 0.012 * H])
                rr = bp.knee_r * H * 1.05 + 0.012 * lo + 0.004
                extras.append((nm + "_cuff", ring(c, (0, 0, 1.0), rr + 0.003, 0.0125 * H / 1.55 * 1.0 + 0.0005), 0.004))
                extras.append((nm + "_cuff", ring(c + np.array([0, 0, 0.022 * H]), (0, 0, 1.0), rr + 0.001, 0.0085), 0.006))
            mats[nm + "_cuff"] = self.cuff_mat
        return dict(layers=layers, extras=extras, materials=mats)


def _whiskers(hj, K, side, H, amp):
    sx = -1.0 if side == "l" else 1.0
    a = np.asarray(hj, np.float64)
    b = np.asarray(K, np.float64)

    def f(X, Y, Z):
        s = (Z - a[2]) / (b[2] - a[2])
        env = U.smoothstep(0.0, 0.15, s) * (1 - U.smoothstep(0.35, 0.55, s)) * U.smoothstep(0.0, 0.03 * H, Y)
        u = (Z - (X - a[0]) * sx * 0.9) / (0.022 * H)
        return (-amp * ridge(u, 3.0) * env).astype(np.float32)
    return f


class Strap(Garment):
    """Bandolier camera strap: right shoulder -> chest -> left hip, back."""

    def __init__(self, mat="fabric_black", width=0.016, thick=0.0018, name="strap", side="r"):
        self.mat, self.width, self.thick, self.name, self.side = mat, width, thick, name, side

    def build(self, L, Hh, spec):
        H, bp = L.H, L.bp
        sx = 1.0 if self.side == "r" else -1.0
        zs, zw = L.z_sh, L.z_waist
        front = [(sx * 0.055, 0.02, zs + 0.035), (sx * 0.035, 0.07, zs - 0.02), (0.0, 0.08, zs - 0.09),
                 (-sx * 0.045, 0.085, zw + 0.03), (-sx * 0.085, 0.06, zw - 0.035), (-sx * 0.10, 0.0, zw - 0.06)]
        back = [(-sx * 0.085, -0.06, zw - 0.035), (-sx * 0.04, -0.085, zw + 0.03), (0.0, -0.08, zs - 0.09),
                (sx * 0.035, -0.07, zs - 0.02), (sx * 0.055, -0.02, zs + 0.035)]
        pts = np.array([(x * H, y * H, z) for x, y, z in front + back[0:]], np.float64)
        pts = smooth_path(pts, 60)
        axis = np.array([0, 0, 1.0])
        inward = []
        for p in pts:
            c = np.array([0.0, 0.0, p[2]])
            d = c - p
            d[2] = 0.0
            if p[2] > zs - 0.01:
                d = d + np.array([0, 0, -0.04])
            inward.append(d)
        return dict(layers=[], extras=[], materials={}, strap_path=(pts, inward),
                    shells=[dict(name=self.name, kind="strap", path=pts, inward=inward, width=self.width * H / 1.55 * 1.55,
                                 thick=self.thick, material=self.mat, labels={"torso", "neck"})])


class Dress(Garment):
    """Fitted slip dress: bodice layer with a sweetheart neckline and thin
    straps, a belt with a buckle, and a flared skirt shell that follows the
    hips and partly the thighs."""

    def __init__(self, mat="cloth_pink", hem=0.09, flare=1.22, straps=True, belt="leather_pink", buckle="gold",
                 name="dress", strap_mat=None, sleeves=None, skirt_only=False):
        self.mat, self.hem, self.flare, self.straps, self.belt, self.buckle = mat, hem, flare, straps, belt, buckle
        self.skirt_only = skirt_only
        self.name = name
        self.strap_mat = strap_mat or mat
        self.sleeves = sleeves

    def build(self, L, Hh, spec):
        H, bp, j = L.H, L.bp, L.j
        nm = self.name
        zc, zw = L.z_chest, L.z_waist
        bust_x = 0.042 * H

        def top_f(X, Y, Z):
            ax = np.abs(X)
            front = zc + 0.030 * H - 0.020 * H * np.exp(-(X / (0.016 * H)) ** 2) \
                - 0.025 * H * np.clip((ax - 0.065 * H) / (0.04 * H), 0, 1)
            back = zc + 0.012 * H + 0.0 * X
            s = U.smoothstep(-0.03 * H, 0.03 * H, Y)
            return (Z - (back + (front - back) * s)).astype(np.float32)
        regs = [S.Func(top_f), above(L.z_crotch + 0.015 * H), xabs_below(0.25 * H),
                bound_box((-0.4 * H, -0.3 * H, L.z_crotch - 0.02), (0.4 * H, 0.3 * H, L.z_sh + 0.02 * H))]
        for s, sx in (("l", -1.0), ("r", 1.0)):
            S0 = j["shoulder_" + s]
            d = j["arm_dir_" + s]
            beyond = keep_side(d, S0 - d * 0.012 * H)
            lateral = S.Func(lambda X, Y, Z, sx=sx: (bp.chest_w + 0.006) * H - sx * X)
            near = S.Cylinder(S0, d, bp.arm_r * H * 2.4)
            regs.append(S.Neg(S.Max([beyond, lateral, near])))
        region = S.Max(regs)
        folds = bands_z(zw - 0.03 * H, zw + 0.04 * H, 0.0008, 0.025, seed=31, sharp=1.5)
        if self.skirt_only:
            region = S.Max([below(zw + 0.012 * H), above(L.z_crotch + 0.015 * H), xabs_below(0.25 * H),
                            bound_box((-0.4 * H, -0.3 * H, L.z_crotch - 0.02), (0.4 * H, 0.3 * H, zw + 0.05 * H))])
        layers = [S.Layer(nm, region, 0.0045 if self.skirt_only else 0.0026, fold=folds, round_k=0.003, amp=0.02)]
        mats = {nm: self.mat}
        extras = []
        if self.belt:
            breg = S.Max([below(zw + 0.006 * H), above(zw - 0.006 * H), xabs_below((bp.pelvis_w + 0.012) * H),
                          bound_box((-0.3 * H, -0.3 * H, zw - 0.03 * H), (0.3 * H, 0.3 * H, zw + 0.03 * H))])
            layers.append(S.Layer(nm + "_belt", breg, 0.0048, round_k=0.0015, amp=0.015))
            mats[nm + "_belt"] = self.belt
            q, nrm = surface_path(L_skin(L), [np.array([0, 0.3, zw])], [np.array([0, -1.0, 0])], 0.0062)
            extras.append((nm + "_buckle", S.RoundBox(q[0], [0.010 * H, 0.0025, 0.007 * H], 0.0015), 0.001))
            mats[nm + "_buckle"] = self.buckle
        shells = []
        # skirt
        z_top = zw - 0.012 * H
        z_hem = L.z_crotch - self.hem * H
        sk = S.Union([(p.node, p.k) for p in L.parts if p.label == "torso"])

        def hips_f(X, Y, Z):
            t = 0.0030 + 0.010 * U.smoothstep(z_top, L.z_hipj - 0.02 * H, Z)
            return (sk.ev(X, Y, Z) - t).astype(np.float32)
        r_top = (bp.pelvis_w + 0.012) * H
        r_hem = r_top * self.flare
        cone = S.Warp(S.RoundCone((0, 0.004 * H, L.z_hipj), (0, 0.010 * H, z_hem - 0.01 * H), r_top, r_hem),
                      lambda X, Y, Z: (X, Y / 0.84, Z), 0.02 * H)
        hull = S.Union([S.Func(hips_f, lo=(-0.4 * H, -0.3 * H, z_hem - 0.05), hi=(0.4 * H, 0.3 * H, zw + 0.05)),
                        (cone, 0.05 * H)])

        def flutes(X, Y, Z):
            th = np.arctan2(X, Y)
            k = U.smoothstep(L.z_hipj, z_hem, Z)
            return (0.0022 * k * (0.5 - 0.5 * np.cos(th * 9.0 + S.noise3(X, Y, Z, 6.0, 4) * 1.5))).astype(np.float32)
        skirt = S.Displace(hull, lambda X, Y, Z: -flutes(X, Y, Z), 0.005)
        shell = S.Shell(S.Offset(skirt, -0.0024), 0.0024)
        sreg = S.Max([below(z_top), above(z_hem)])
        skirt_n = S.Intersect(shell, sreg, 0.002)
        skirt_n.lo = np.array([-0.4 * H, -0.3 * H, z_hem - 0.02])
        skirt_n.hi = np.array([0.4 * H, 0.3 * H, z_top + 0.02])
        z_cr = L.z_crotch

        def skirt_weights(built, obj, z_cr=z_cr, z_hem=z_hem):
            from . import skin as SKN
            P = U.mesh_verts(obj).astype(np.float64)
            W = np.zeros((len(P), len(SKN.BONE_INDEX)))
            k = U.smoothstep(z_cr + 0.05 * H, z_hem, P[:, 2]) * 0.55
            for side, sx in (("l", -1.0), ("r", 1.0)):
                sw = U.smoothstep(-0.7, 0.7, sx * P[:, 0] / (0.05 * H))
                W[:, SKN.BONE_INDEX[("Left" if side == "l" else "Right") + "UpperLeg"]] = k * sw
            W[:, SKN.BONE_INDEX["Hips"]] = 1.0 - k
            return SKN.limit(W)
        shells.append(dict(name=nm + "_skirt", node=skirt_n, voxel=0.0013 * H / 1.6, budget=1050, material=self.mat,
                           weight_fn=skirt_weights, labels=None))
        if self.straps and not self.skirt_only:
            for s, sx in (("l", -1.0), ("r", 1.0)):
                pts = [(sx * 0.050 * H, 0.06 * H, zc + 0.026 * H), (sx * 0.055 * H, 0.04 * H, L.z_sh), (sx * 0.060 * H, 0.0, L.z_sh + 0.022 * H),
                       (sx * 0.058 * H, -0.04 * H, L.z_sh + 0.004 * H), (sx * 0.052 * H, -0.06 * H, zc + 0.012 * H)]
                pts = smooth_path(np.array(pts), 18)
                inward = []
                for p in pts:
                    d = np.array([-p[0] * 0.4, -p[1], 0.0])
                    if p[2] > L.z_sh - 0.01 * H:
                        d = d + np.array([0, 0, -0.06])
                    inward.append(d)
                shells.append(dict(name=nm + "_strap_" + s, kind="strap", path=pts, inward=inward, width=0.007 * H,
                                   thick=0.0012, material=self.strap_mat, labels={"torso", "neck"}, budget=220))
        return dict(layers=layers, extras=extras, materials=mats, shells=shells)


# ---------------------------------------------------------------------------
# tailored layers: shirts with collars and ties, jackets with lapels
# ---------------------------------------------------------------------------
def _neck_ring_point(L, ang_deg, rad_scale=1.25, dz=0.0):
    """Point around the neck base: ang 0 = front, 90 = right."""
    H, bp = L.H, L.bp
    a = math.radians(ang_deg)
    rn = bp.neck_r * H * rad_scale
    return np.array([L.neck_a[0] + math.sin(a) * rn, L.neck_a[1] + math.cos(a) * rn, L.z_sh + dz * H])


def ribbon(field_node, pts, inward, offset, width, thick, k=0.002, smooth=3):
    Q, N = surface_path(field_node, pts, inward, offset)
    Q, N = smooth_curve(Q, N, iters=smooth)
    w = np.broadcast_to(np.asarray(width, np.float64), (len(Q),))
    return chain_node(Q, list(w * 0.5), N, thick / max(float(np.min(w)) * 0.5, 1e-4), k), Q, N


def _extras_to_shell(res, shell_name, names, voxel=0.0008, budget=800, labels=("torso", "neck", "arm_l", "arm_r")):
    """Move thin extras (collars, lapels, ties, buttons) out of the coarse
    body field into one finely meshed shell with per-part materials."""
    keep, parts = [], []
    for nm, node, k in res.get("extras", []):
        if nm in names:
            parts.append((node, res["materials"][nm], k))
        else:
            keep.append((nm, node, k))
    res["extras"] = keep
    if parts:
        u = S.Union([(n, k) for n, m, k in parts])
        res.setdefault("shells", []).append(dict(name=shell_name, node=u, voxel=voxel, budget=budget,
                                                 parts=[(n, m) for n, m, k in parts], labels=set(labels)))
    return res


class DressShirt(Garment):
    """Long-sleeved collared shirt (optionally only seen inside a jacket),
    with a tie."""

    def __init__(self, mat="cloth_shirt_white", tie=None, tie_knot=None, sleeve_len=0.92, name="dshirt", loose=0.6,
                 open_collar=False, tucked=True, buttons="plastic_white"):
        self.mat, self.tie, self.sleeve_len, self.name, self.loose = mat, tie, sleeve_len, name, loose
        self.tie_knot = tie_knot or tie
        self.open_collar, self.tucked, self.buttons = open_collar, tucked, buttons

    def build(self, L, Hh, spec):
        H, bp, j = L.H, L.bp, L.j
        nm = self.name
        base = TShirt(mat=self.mat, rib=self.mat, sleeve_len=self.sleeve_len, loose=self.loose, neck="none",
                      tucked=self.tucked, name=nm, hem=0.0, crop=-0.012 if self.tucked else None)
        res = base.build(L, Hh, spec)
        # replace the cuff rings (TShirt adds them) with shirt cuffs: keep
        extras = res["extras"]
        mats = res["materials"]
        sk = L_skin(L)
        # collar: a band standing around the neck and two points folding down in front
        pts, inward = [], []
        for ang in np.linspace(-150, 150, 25):
            p = _neck_ring_point(L, ang, 1.6, 0.040 - 0.010 * math.cos(math.radians(ang)))
            pts.append(p)
            d = L.neck_a - p
            d[2] = 0.0
            inward.append(d)
        band, Q, N = ribbon(sk, pts, inward, 0.0045, 0.026 * H, 0.0030)
        extras.append((nm + "_collar", band, 0.003))
        mats[nm + "_collar"] = self.mat
        for sx in (-1.0, 1.0):
            a = _neck_ring_point(L, sx * 25, 1.5, 0.045)
            b = np.array([sx * 0.038 * H, bp.chest_d * 0.6 * H + 0.03, L.z_sh - 0.012 * H])
            pts = [a, (a + b) * 0.5, b]
            pt, Qp, Np = ribbon(sk, pts, [np.array([0, -1.0, 0.3])] * 3, 0.0065, [0.024 * H, 0.020 * H, 0.010 * H], 0.0022, smooth=1)
            extras.append((nm + "_collar", pt, 0.002))
        if self.tie:
            top = np.array([0, bp.chest_d * 0.7 * H + 0.05, L.z_sh + 0.016 * H])
            pts = [top + np.array([0, 0, -dz * H]) for dz in np.linspace(0.0, (L.z_sh - L.z_waist) / H + 0.01, 9)]
            widths = np.linspace(0.016, 0.034, 9) * H
            widths[-1] *= 0.5
            tie, Qt, Nt = ribbon(sk, pts, [np.array([0, -1.0, 0])] * len(pts), 0.0085, widths, 0.0030, smooth=2)
            knot = S.Ellipsoid(Qt[0] + Nt[0] * 0.004, [0.016 * H, 0.008 * H, 0.014 * H])
            extras.append((nm + "_tie", tie, 0.002))
            extras.append((nm + "_tieknot", knot, 0.003))
            mats[nm + "_tie"] = self.tie
            mats[nm + "_tieknot"] = self.tie_knot
        return _extras_to_shell(res, nm + "_details", [nm + "_collar", nm + "_tie", nm + "_tieknot"], voxel=0.0008, budget=900)


class Jacket(Garment):
    """Tailored or leather jacket: long sleeves, a front opening (closed V
    to a button, or open), lapels or a wide collar, buttons, pocket flaps
    and a back collar standing on the neck."""

    def __init__(self, mat="cloth_suit_black", hem=0.04, sleeve_len=0.84, v_depth=0.62, open_front=False, lapel=True,
                 lapel_w=0.040, buttons="plastic_black", n_buttons=2, pockets=True, pocket_square=None, loose=1.0,
                 name="jacket", thick=0.011, collar_mat=None, zip_mat=None, open_w=0.055):
        self.mat, self.hem, self.sleeve_len, self.v_depth, self.open_front = mat, hem, sleeve_len, v_depth, open_front
        self.lapel, self.lapel_w, self.buttons, self.n_buttons, self.pockets = lapel, lapel_w, buttons, n_buttons, pockets
        self.pocket_square, self.loose, self.name, self.thick = pocket_square, loose, name, thick
        self.collar_mat = collar_mat or mat
        self.zip_mat = zip_mat
        self.open_w = open_w

    def build(self, L, Hh, spec):
        H, bp, j = L.H, L.bp, L.j
        nm = self.name
        z_hem = L.z_crotch + self.hem * H
        z_top = L.z_sh + 0.01 * H
        z_btn = L.z_sh - self.v_depth * (L.z_sh - L.z_waist) - 0.02 * H
        regs = [above(z_hem, tilt_y=0.06)]
        mats, extras = {nm: self.mat}, []
        for s, sx in (("l", -1.0), ("r", 1.0)):
            S0, Ee, W = j["shoulder_" + s], j["elbow_" + s], j["wrist_" + s]
            d = j["fore_dir_" + s]
            hp = Ee + (W - Ee) * self.sleeve_len
            beyond = keep_side(d, hp)
            lateral = S.Func(lambda X, Y, Z, sx=sx: (bp.chest_w + 0.008) * H - sx * X)
            near_arm = S.Min([S.Cylinder(S0, j["arm_dir_" + s], bp.arm_r * H * 2.6), S.Cylinder(Ee, d, bp.fore_r * H * 2.8)])
            regs.append(S.Neg(S.Max([beyond, lateral, near_arm])))
            ra = limb_radius_at(L_skin(L), hp, d, bp.fore_r * H)
            extras.append((nm + "_cuff", ring(hp - d * 0.006 * H, d, ra + self.thick * 0.9, 0.0032), 0.004))
        mats[nm + "_cuff"] = self.mat
        # neckline: the jacket rises up the neck at the back (collar), lower in front
        na, nb = L.neck_a, L.neck_b
        ndir = _n(nb - na)
        rn = limb_radius_at(L_skin(L), na + ndir * 0.02 * H, ndir, bp.neck_r * H * 1.2)
        cyl = S.Cylinder(na, ndir, rn + self.thick * 0.6 + 0.002)
        regs.append(S.Min([S.Neg(cyl), below(z_top + 0.03 * H)]))     # the collar stands on the neck
        regs.append(below(L.z_chin - 0.01 * H))
        # front opening
        y0 = 0.0
        ow = self.open_w * H
        fwd_y = bp.chest_d * 0.2 * H

        if self.open_front:
            def opening(X, Y, Z, ow=ow):
                w = ow + 0.10 * np.clip(Z - L.z_chest, 0, None) + 0.012 * H * U.smoothstep(L.z_waist, z_hem, Z)
                return np.maximum(np.abs(X) - w, fwd_y - Y).astype(np.float32)
        else:
            top_w = 0.060 * H

            def opening(X, Y, Z, top_w=top_w):
                t = np.clip((Z - z_btn) / max(z_top - z_btn, 1e-3), 0, 1)
                w = top_w * t ** 0.9
                cut = 0.025 * H * U.smoothstep(z_btn - 0.05 * H, z_hem, Z)  # cutaway below the button
                w = np.where(Z > z_btn, w, cut)
                return np.maximum(np.abs(X) - w, fwd_y - Y).astype(np.float32)
        regs.append(S.Neg(S.Func(opening)))
        regs.append(xabs_below(0.36 * H))
        regs.append(bound_box((-0.7 * H, -0.3 * H, z_hem - 0.04 * H), (0.7 * H, 0.3 * H, L.z_chin)))
        region = S.Max(regs)
        lo = self.loose
        tk = self.thick

        def tfun(X, Y, Z):
            return (tk + 0.004 * lo * U.smoothstep(L.z_chest, L.z_waist, Z)).astype(np.float32)
        folds = add_folds(
            limb_rings(j["elbow_l"], j["wrist_l"], 0.0022 * lo, 0.032, 0.0, self.sleeve_len, seed=41, back_boost=0.6, tilt=0.5),
            limb_rings(j["elbow_r"], j["wrist_r"], 0.0022 * lo, 0.032, 0.0, self.sleeve_len, seed=42, back_boost=0.6, tilt=0.5),
            limb_rings(j["shoulder_l"], j["elbow_l"], 0.0016 * lo, 0.034, 0.55, 1.0, seed=43, back_boost=1.0),
            limb_rings(j["shoulder_r"], j["elbow_r"], 0.0016 * lo, 0.034, 0.55, 1.0, seed=44, back_boost=1.0),
            bands_z(L.z_waist - 0.04 * H, L.z_waist + 0.05 * H, 0.0012 * lo, 0.04, seed=45, sharp=1.6),
        )
        lay = S.Layer(nm, region, tfun, fold=folds, round_k=0.004, amp=0.05)
        # drape: the jacket hangs from the chest and falls straight to the hem
        r_top = bp.chest_w * 1.00 * H + tk
        r_bot = max(bp.pelvis_w * 1.04, bp.waist_w * 1.02 + bp.belly * 0.4) * H + tk
        sq = (bp.chest_d * 1.05 + bp.belly * 0.6) / (bp.chest_w * 1.0)
        yc = bp.belly * 0.35 * H
        cone = S.RoundCone((0, yc, L.z_chest), (0, yc, z_hem + 0.02 * H), r_top, r_bot)
        lay.hull = S.Warp(cone, lambda X, Y, Z, yc=yc, sq=sq: (X, (Y - yc) / sq + yc, Z), 0.05 * H)
        lay.hull_k = 0.025 * H
        layers = [lay]
        sk = L_skin(L)
        # lapels / collar along the opening edges
        if self.lapel:
            for sx in (-1.0, 1.0):
                if self.open_front:
                    zz = np.linspace(z_top + 0.02 * H, L.z_waist + 0.02 * H, 9)
                    pts = []
                    for z in zz:
                        w = ow + 0.10 * max(z - L.z_chest, 0) + self.lapel_w * H * 0.45
                        pts.append(np.array([sx * w, 0.2, z]))
                    pts[0] = _neck_ring_point(L, sx * 70, 1.7, 0.035)
                    widths = np.concatenate([[self.lapel_w * H * 0.9], np.linspace(self.lapel_w * H * 1.3, self.lapel_w * H * 0.5, 8)])
                else:
                    zz = np.linspace(z_top, z_btn, 8)
                    pts = []
                    for z in zz:
                        t = np.clip((z - z_btn) / max(z_top - z_btn, 1e-3), 0, 1)
                        w = 0.060 * H * t ** 0.9 + self.lapel_w * H * 0.42 * (0.4 + 0.6 * t)
                        pts.append(np.array([sx * w, 0.2, z]))
                    pts[0] = _neck_ring_point(L, sx * 62, 1.65, 0.030)
                    widths = np.concatenate([[self.lapel_w * H * 0.7], self.lapel_w * H * np.linspace(1.0, 0.25, 7)])
                inward = [np.array([-0.15 * p[0], -1.0, 0.0]) for p in pts]
                inward[0] = L.neck_a - pts[0]
                inward[0][2] = 0
                lap, Q, N = ribbon(sk, pts, inward, tk + 0.0035, widths, 0.0036, smooth=2)
                extras.append((nm + "_lapel", lap, 0.004))
            mats[nm + "_lapel"] = self.collar_mat
            # back collar band
            pts, inward = [], []
            for ang in np.linspace(-115, 115, 15):
                p = _neck_ring_point(L, ang + 180, 1.55, 0.030)
                pts.append(p)
                d = L.neck_a - p
                d[2] = 0
                inward.append(d)
            band, Q, N = ribbon(sk, pts, inward, tk + 0.002, 0.030 * H, 0.004)
            extras.append((nm + "_lapel", band, 0.004))
        if self.buttons and not self.open_front:
            for i in range(self.n_buttons):
                z = z_btn - i * 0.065 * H
                q, nrm = surface_path(sk, [np.array([0.004 * H, 0.3, z])], [np.array([0, -1.0, 0])], tk + 0.002)
                extras.append((nm + "_button", S.Ellipsoid(q[0], [0.008 * H, 0.0035 * H, 0.008 * H]), 0.001))
            mats[nm + "_button"] = self.buttons
        if self.zip_mat and self.open_front:
            for sx in (-1.0, 1.0):
                pts = [np.array([sx * (ow + 0.10 * max(z - L.z_chest, 0) - 0.002 * H), 0.3, z]) for z in np.linspace(L.z_chest, z_hem + 0.01 * H, 7)]
                zp, Q, N = ribbon(sk, pts, [np.array([0, -1.0, 0])] * 7, tk + 0.0015, 0.006 * H, 0.0025, smooth=1)
                extras.append((nm + "_zip", zp, 0.001))
            mats[nm + "_zip"] = self.zip_mat
        if self.pockets:
            for sx in (-1.0, 1.0):
                z = z_hem + 0.07 * H
                q, nrm = surface_path(sk, [np.array([sx * 0.07 * H, 0.3, z])], [np.array([0, -1.0, 0])], tk + 0.003)
                Rf = frame_from(nrm[0], (1.0, 0, 0))
                extras.append((nm + "_flap", S.RoundBox(q[0], [0.034 * H, 0.012 * H, 0.0022], 0.0015, Rf), 0.002))
            mats[nm + "_flap"] = self.mat
            if self.pocket_square:
                q, nrm = surface_path(sk, [np.array([-0.065 * H, 0.3, L.z_chest + 0.03 * H])], [np.array([0, -1.0, 0])], tk + 0.003)
                Rf = frame_from(nrm[0], (1.0, 0, 0))
                extras.append((nm + "_square", S.RoundBox(q[0] + np.array([0, 0, 0.008 * H]), [0.016 * H, 0.008 * H, 0.0025], 0.002, Rf), 0.002))
                mats[nm + "_square"] = self.pocket_square
        res = dict(layers=layers, extras=extras, materials=mats)
        return _extras_to_shell(res, nm + "_details", [nm + "_lapel", nm + "_button", nm + "_flap", nm + "_square", nm + "_zip"],
                                voxel=0.0010, budget=1100)


class Vest(Garment):
    """Photographer's vest: sleeveless, open front, lots of patch pockets
    with flaps and snaps (Vic)."""

    def __init__(self, mat="cloth_khaki", flap="cloth_khaki_dark", snap="metal_dark", hem=0.03, thick=0.007, name="vest"):
        self.mat, self.flap, self.snap, self.hem, self.thick, self.name = mat, flap, snap, hem, thick, name

    def build(self, L, Hh, spec):
        H, bp, j = L.H, L.bp, L.j
        nm = self.name
        z_hem = L.z_crotch + self.hem * H
        regs = [above(z_hem, tilt_y=0.04), below(L.z_sh + 0.035 * H)]
        for s, sx in (("l", -1.0), ("r", 1.0)):
            S0 = j["shoulder_" + s]
            d = j["arm_dir_" + s]
            beyond = keep_side(d, S0 - d * 0.004 * H)
            lateral = S.Func(lambda X, Y, Z, sx=sx: (bp.chest_w + 0.004) * H - sx * X)
            near = S.Cylinder(S0, d, bp.arm_r * H * 2.6)
            regs.append(S.Neg(S.Max([beyond, lateral, near])))
        na, nb = L.neck_a, L.neck_b
        ndir = _n(nb - na)
        rn = limb_radius_at(L_skin(L), na + ndir * 0.02 * H, ndir, bp.neck_r * H * 1.2)
        regs.append(S.Neg(S.Cylinder(na, ndir, rn + 0.012 * H)))
        ow = 0.050 * H

        def opening(X, Y, Z):
            w = ow + 0.12 * np.clip(Z - L.z_chest, 0, None)
            return np.maximum(np.abs(X) - w, 0.0 - Y).astype(np.float32)
        regs.append(S.Neg(S.Func(opening)))
        region = S.Max(regs)
        tk = self.thick
        lay = S.Layer(nm, region, tk, fold=bands_z(L.z_waist - 0.05 * H, L.z_waist + 0.04 * H, 0.0015, 0.04, seed=61),
                      round_k=0.004, amp=0.03)
        r_top = bp.chest_w * 1.0 * H + tk
        r_bot = max(bp.pelvis_w * 1.03, bp.waist_w + bp.belly * 0.4) * H + tk
        sq = (bp.chest_d * 1.05 + bp.belly * 0.6) / bp.chest_w
        yc = bp.belly * 0.35 * H
        cone = S.RoundCone((0, yc, L.z_chest), (0, yc, z_hem + 0.02 * H), r_top, r_bot)
        lay.hull = S.Warp(cone, lambda X, Y, Z, yc=yc, sq=sq: (X, (Y - yc) / sq + yc, Z), 0.05 * H)
        lay.hull_k = 0.025 * H
        mats = {nm: self.mat}
        sk = L_skin(L)
        extras = []
        # pockets: (x, z) centres on the front, (half w, half h)
        spots = []
        for sx in (-1.0, 1.0):
            spots += [(sx * 0.072, L.z_chest + 0.02 * H, 0.030, 0.035), (sx * 0.078, L.z_waist - 0.005 * H, 0.036, 0.038),
                      (sx * 0.080, z_hem + 0.045 * H, 0.040, 0.034), (sx * 0.125, L.z_waist + 0.02 * H, 0.020, 0.040)]
        for x, z, hw, hz in spots:
            q, nrm = surface_path(sk, [np.array([x * H, 0.4, z])], [np.array([-0.25 * np.sign(x), -1.0, 0])], tk + 0.006)
            R = frame_from(nrm[0], (1.0, 0, 0))
            box = S.RoundBox(q[0], [hw * H, hz * H, 0.0065], 0.0025, R)
            flap = S.RoundBox(q[0] + R[:, 1] * (hz * H * 0.70) + nrm[0] * 0.0045, [hw * H * 1.06, hz * H * 0.34, 0.0026], 0.0016, R)
            snap = S.Sphere(q[0] + R[:, 1] * (hz * H * 0.50) + nrm[0] * 0.0075, 0.0028)
            extras += [(nm + "_pocket", box, 0.0015), (nm + "_flap", flap, 0.0012), (nm + "_snap", snap, 0.0008)]
        mats.update({nm + "_pocket": self.mat, nm + "_flap": self.flap, nm + "_snap": self.snap})
        # binding along the opening edges
        for sx in (-1.0, 1.0):
            pts = [np.array([sx * (ow + 0.12 * max(z - L.z_chest, 0)), 0.4, z]) for z in np.linspace(L.z_sh + 0.02 * H, z_hem + 0.005 * H, 10)]
            pts[0] = _neck_ring_point(L, sx * 40, 1.8, 0.03)
            bd, Q, N = ribbon(sk, pts, [np.array([0, -1.0, 0.0])] * len(pts), tk + 0.0015, 0.010 * H, 0.0035, smooth=2)
            extras.append((nm + "_binding", bd, 0.002))
        mats[nm + "_binding"] = self.flap
        res = dict(layers=[lay], extras=extras, materials=mats)
        return _extras_to_shell(res, nm + "_details", [nm + "_pocket", nm + "_flap", nm + "_snap", nm + "_binding"],
                                voxel=0.0012, budget=1150)


class Belt(Garment):
    """Leather belt at the jeans waistband with a buckle."""

    def __init__(self, mat="leather_brown", buckle="metal_silver", big=False, name="belt"):
        self.mat, self.buckle, self.big, self.name = mat, buckle, big, name

    def build(self, L, Hh, spec):
        H, bp = L.H, L.bp
        nm = self.name
        z = L.z_waist - 0.024 * H
        reg = S.Max([below(z + 0.009 * H, tilt_y=-0.12), above(z - 0.009 * H, tilt_y=-0.12), xabs_below((bp.pelvis_w + 0.05) * H),
                     bound_box((-0.4 * H, -0.3 * H, z - 0.05 * H), (0.4 * H, 0.3 * H, z + 0.05 * H))])
        lay = S.Layer(nm, reg, 0.0105 + bp.belly * 0.0, round_k=0.0015, amp=0.02)
        sk = L_skin(L)
        q, nrm = surface_path(sk, [np.array([0, 0.4, z - 0.004 * H])], [np.array([0, -1.0, 0])], 0.0135)
        R = frame_from(nrm[0], (1.0, 0, 0))
        size = (0.030 if self.big else 0.018) * H
        buckle = S.Subtract(S.RoundBox(q[0], [size, size * 0.75, 0.0035], 0.003, R),
                            S.RoundBox(q[0], [size * 0.6, size * 0.40, 0.01], 0.002, R), 0.001) if not self.big else \
            S.RoundBox(q[0], [size, size * 0.72, 0.0045], 0.004, R)
        res = dict(layers=[lay], extras=[(nm + "_buckle", buckle, 0.001)], materials={nm: self.mat, nm + "_buckle": self.buckle})
        return _extras_to_shell(res, nm + "_details", [nm + "_buckle"], voxel=0.0007, budget=220)


class Apron(Garment):
    """Bib apron from the chest to the knees with a neck strap, waist ties
    and a front pocket (vendor)."""

    def __init__(self, mat="cloth_apron_red", strap="fabric_white", name="apron"):
        self.mat, self.strap, self.name = mat, strap, name

    def build(self, L, Hh, spec):
        H, bp = L.H, L.bp
        nm = self.name
        z_top = L.z_chest + 0.03 * H
        z_bot = L.z_knee + 0.04 * H

        def reg(X, Y, Z):
            w = np.where(Z > L.z_waist, 0.075 * H, 0.105 * H + 0.03 * (L.z_waist - Z))
            return np.maximum.reduce([np.abs(X) - w, -Y, Z - z_top, z_bot - Z]).astype(np.float32)
        lay = S.Layer(nm, S.Func(reg), 0.016, round_k=0.004, amp=0.03)
        sk = L_skin(L)
        extras = []
        mats = {nm: self.mat}
        q, nrm = surface_path(sk, [np.array([0, 0.4, L.z_waist - 0.06 * H])], [np.array([0, -1.0, 0])], 0.013)
        Rf = frame_from(nrm[0], (1.0, 0, 0))
        extras.append((nm + "_pocket", S.RoundBox(q[0], [0.07 * H, 0.035 * H, 0.004], 0.003, Rf), 0.002))
        mats[nm + "_pocket"] = self.mat
        pts, inward = [], []
        for ang in np.linspace(-60, 60, 11) + 180:
            pts.append(_neck_ring_point(L, ang, 1.5, 0.02))
            d = L.neck_a - pts[-1]
            d[2] = 0
            inward.append(d)
        for sx in (-1.0, 1.0):
            a = _neck_ring_point(L, sx * 60, 1.6, 0.012)
            b = np.array([sx * 0.070 * H, 0.4, z_top - 0.005 * H])
            st, Q, N = ribbon(sk, [a, (a + b) * 0.5, b], [np.array([-sx * 0.3, -1.0, -0.2])] * 3, 0.003, 0.012 * H, 0.003, smooth=1)
            extras.append((nm + "_strap", st, 0.002))
        band, Q, N = ribbon(sk, pts, inward, 0.003, 0.012 * H, 0.003)
        extras.append((nm + "_strap", band, 0.002))
        wpts = [np.array([math.sin(a) * 0.4, math.cos(a) * 0.4, L.z_waist + 0.005 * H]) for a in np.linspace(math.radians(70), math.radians(290), 13)]
        winw = [np.array([-p[0], -p[1], 0]) for p in wpts]
        tie, Q, N = ribbon(sk, wpts, winw, 0.004, 0.012 * H, 0.003)
        extras.append((nm + "_strap", tie, 0.002))
        mats[nm + "_strap"] = self.strap
        res = dict(layers=[lay], extras=extras, materials=mats)
        return _extras_to_shell(res, nm + "_details", [nm + "_strap", nm + "_pocket"], voxel=0.0011, budget=700)


class Hoodie(Garment):
    """Hooded sweatshirt: loose long sleeves with ribbed cuffs and hem, a
    kangaroo pocket and the hood lying on the back of the neck."""

    def __init__(self, mat="cloth_grey", rib=None, name="hoodie", zip_mat=None):
        self.mat, self.rib, self.name, self.zip_mat = mat, rib or mat, name, zip_mat

    def build(self, L, Hh, spec):
        H, bp = L.H, L.bp
        nm = self.name
        res = TShirt(mat=self.mat, rib=self.rib, sleeve_len=0.88, loose=1.3, neck="crew", name=nm, hem=0.04).build(L, Hh, spec)
        sk = L_skin(L)
        q, nrm = surface_path(sk, [np.array([0, 0.4, L.z_waist - 0.035 * H])], [np.array([0, -1.0, 0])], 0.016)
        Rf = frame_from(nrm[0], (1.0, 0, 0))
        res["extras"].append((nm + "_pocket", S.RoundBox(q[0], [0.08 * H, 0.04 * H, 0.004], 0.006, Rf), 0.002))
        res["materials"][nm + "_pocket"] = self.mat
        back = np.array([0, L.neck_a[1] - bp.neck_r * H * 1.7, L.z_sh + 0.03 * H])
        hood = S.Union([(S.Ellipsoid(back + np.array([0, -0.025 * H, -0.005 * H]), [0.095 * H, 0.035 * H, 0.06 * H]), 0.0),
                        (S.Torus(_neck_ring_point(L, 0, 1.6, 0.03) * np.array([1, 1, 1]) + np.array([0, -bp.neck_r * H * 1.6, 0]),
                                 bp.neck_r * H * 1.75, 0.012 * H, frame_from((0, 0.25, 1.0), (1, 0, 0))), 0.01 * H)])
        hood = S.Subtract(hood, S.Cylinder(L.neck_a, (0, 0, 1.0), bp.neck_r * H * 1.35), 0.004 * H)
        res["extras"].append((nm + "_hood", hood, 0.004))
        res["materials"][nm + "_hood"] = self.mat
        for sx in (-1.0, 1.0):
            a = _neck_ring_point(L, sx * 25, 1.6, 0.02)
            cord = S.Capsule(a + np.array([0, 0.008, 0]), a + np.array([sx * 0.004, 0.02, -0.09 * H]), 0.0025)
            res["extras"].append((nm + "_cord", cord, 0.0))
        res["materials"][nm + "_cord"] = "fabric_white"
        return _extras_to_shell(res, nm + "_details", [nm + "_pocket", nm + "_hood", nm + "_cord"], voxel=0.0013, budget=800)


class Badge(Garment):
    """Police badge, name bar and shoulder patches on a shirt."""

    def __init__(self, badge="gold", patch="fabric_navy", name="badge"):
        self.badge, self.patch, self.name = badge, patch, name

    def build(self, L, Hh, spec):
        H = L.H
        sk = L_skin(L)
        nm = self.name
        extras = []
        q, nrm = surface_path(sk, [np.array([-0.06 * H, 0.4, L.z_chest + 0.035 * H])], [np.array([0, -1.0, 0])], 0.010)
        Rf = frame_from(nrm[0], (1.0, 0, 0))
        star = S.Union([(S.RoundBox(q[0], [0.014 * H, 0.016 * H, 0.0022], 0.004, Rf), 0.0),
                        (S.Sphere(q[0] + nrm[0] * 0.001, 0.008 * H), 0.002)])
        extras.append((nm + "_badge", star, 0.001))
        q2, n2 = surface_path(sk, [np.array([0.06 * H, 0.4, L.z_chest + 0.03 * H])], [np.array([0, -1.0, 0])], 0.010)
        extras.append((nm + "_bar", S.RoundBox(q2[0], [0.018 * H, 0.004 * H, 0.0018], 0.001, frame_from(n2[0], (1.0, 0, 0))), 0.001))
        for sx in (-1.0, 1.0):
            S0 = L.j["shoulder_" + ("l" if sx < 0 else "r")]
            p = S0 + L.j["arm_dir_" + ("l" if sx < 0 else "r")] * 0.05 * H
            q3, n3 = surface_path(sk, [p + np.array([sx * 0.2, 0, 0])], [np.array([-sx, 0, 0])], 0.010)
            extras.append((nm + "_patch", S.Ellipsoid(q3[0], [0.004, 0.022 * H, 0.026 * H], frame_from(n3[0], (0, 0, 1.0))), 0.001))
        res = dict(layers=[], extras=extras, materials={nm + "_badge": self.badge, nm + "_bar": "metal_silver", nm + "_patch": self.patch})
        return _extras_to_shell(res, nm + "_details", [nm + "_badge", nm + "_bar", nm + "_patch"], voxel=0.0008, budget=400)
