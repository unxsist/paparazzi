"""Separate wearable meshes: shoes, glasses, jewellery, earpieces, watches,
belts and bags.  Each builder returns a list of (obj, tag, weight_spec)
where weight_spec is a bone name (rigid) or a set of skinning labels."""
import math

import numpy as np

from . import meshops as MO
from . import sdf as S
from . import util as U
from .body import _n, frame_from


def foot_frame(L, side):
    j = L.j
    heel, ball, toe, ankle = j["heel_" + side], j["ball_" + side], j["toe_" + side], j["ankle_" + side]
    f = toe - heel
    f[2] = 0.0
    f = _n(f)
    up = np.array([0, 0, 1.0])
    side_v = np.cross(f, up)
    R = np.stack([side_v, f, up], axis=1)      # x = lateral (right), y = forward, z = up
    Lf = np.linalg.norm((toe - heel)[:2])
    origin = np.array([ankle[0], heel[1], 0.0])
    return origin, R, Lf


def _classify_parts(obj, parts, default):
    C = U.face_centers(obj)
    best = np.full(len(C), np.inf)
    mats = np.array([default] * len(C), dtype=object)
    for node, mat, slack in parts:
        d = np.abs(S.eval_points(node, C)) - slack
        m = d < best
        mats[m] = mat
        best = np.minimum(best, d)
    return mats


class Sneaker:
    """Chunky canvas sneaker; high=True makes a high-top with a padded collar."""

    def __init__(self, upper="fabric_black", sole="rubber_white", cap="rubber_white", lace="fabric_white",
                 stripe="fabric_red", high=True, scale=1.10, chunk=1.0, collar=None, name="shoe", budget=1000):
        self.upper, self.sole, self.cap, self.lace, self.stripe = upper, sole, cap, lace, stripe
        self.budget = budget
        self.high, self.scale, self.chunk, self.collar = high, scale, chunk, collar or upper
        self.name = name

    def node(self, L, side):
        o, R, Lf = foot_frame(L, side)
        s = self.scale
        H = L.H
        sx = -1.0 if side == "l" else 1.0
        A = L.j["ankle_" + side]

        def P(x, y, z):   # foot units: x lateral (mirrored), y forward from the heel, z up
            return o + R @ np.array([x * sx * Lf, y * Lf, z * Lf])
        sole_t = 0.085 * self.chunk
        parts = {}
        # sole: rounded footprint (heel circle to forefoot circle), extruded
        heel_c = P(0.0, 0.14 * s - 0.05, 0.0)
        fore_c = P(0.02, 0.80 * s - 0.05, 0.0)
        rh, rf = 0.185 * s, 0.225 * s

        def sole_f(X, Y, Z, z0=0.0, z1=sole_t, grow=0.0):
            q = S._local(X, Y, Z, o, R)
            qx, qy, qz = q[0] / Lf * sx, q[1] / Lf, q[2] / Lf
            qz = qz - 0.35 * np.maximum(qy - 0.78 * s, 0.0) ** 2
            hx, hy = 0.0, 0.14 * s - 0.05
            fx, fy = 0.02, 0.80 * s - 0.05
            # 2D round-cone footprint
            bx, by = fx - hx, fy - hy
            l2 = bx * bx + by * by
            t = np.clip(((qx - hx) * bx + (qy - hy) * by) / l2, 0, 1)
            cx, cy = hx + bx * t, hy + by * t
            rr = rh + (rf - rh) * t + grow
            d2 = np.sqrt((qx - cx) ** 2 + (qy - cy) ** 2) - rr
            dz = np.abs(qz - (z0 + z1) * 0.5) - (z1 - z0) * 0.5
            out = np.sqrt(np.maximum(d2, 0) ** 2 + np.maximum(dz, 0) ** 2) + np.minimum(np.maximum(d2, dz), 0)
            return ((out - 0.012) * Lf).astype(np.float32)
        lo = P(-0.4, -0.3, -0.05) - 0.05
        hi = P(0.4, 1.3, 0.7) + 0.05
        lo, hi = np.minimum(lo, hi), np.maximum(lo, hi)
        sole = S.Func(sole_f, lo=lo, hi=hi)
        parts["sole"] = sole
        # upper: toe box, vamp, heel counter, ankle
        toe_box = S.Ellipsoid(P(0.015, 0.78 * s - 0.05, sole_t + 0.06), [0.205 * s * Lf, 0.27 * s * Lf, 0.115 * Lf])
        vamp = S.Ellipsoid(P(0.0, 0.50 * s - 0.04, sole_t + 0.10), [0.19 * s * Lf, 0.33 * s * Lf, 0.17 * Lf])
        heel_ctr = S.Ellipsoid(P(0.0, 0.15 * s - 0.04, sole_t + 0.14), [0.172 * s * Lf, 0.18 * s * Lf, 0.20 * Lf])
        items = [(toe_box, 0.0), (vamp, 0.06 * Lf), (heel_ctr, 0.06 * Lf)]
        if self.high:
            top_z = A[2] + 0.16 * Lf
            ank = S.RoundCone(P(0.0, 0.20, sole_t + 0.10), np.array([A[0], A[1] - 0.01 * Lf, top_z]), 0.19 * Lf, 0.155 * Lf)
            items.append((ank, 0.05 * Lf))
            rim_c = np.array([A[0], A[1] - 0.012 * Lf, top_z + 0.01 * Lf])
            rim = S.Torus(rim_c, 0.150 * Lf, 0.030 * Lf, frame_from((0, -0.15, 1.0), (1, 0, 0)))
        else:
            top_z = A[2] - 0.02 * Lf
            rim_c = np.array([A[0], A[1] + 0.03 * Lf, top_z])
            rim = S.Torus(rim_c, 0.15 * Lf, 0.026 * Lf, frame_from((0, -0.35, 1.0), (1, 0, 0)))
        upper = S.Union(items)
        # opening for the leg
        hole = S.RoundCone(rim_c - np.array([0, 0, 0.05 * Lf]), rim_c + np.array([0, 0, 0.5 * Lf]), 0.13 * Lf, 0.13 * Lf)
        upper = S.Subtract(upper, hole, 0.02 * Lf)
        upper = S.Union([upper, (rim, 0.02 * Lf)])
        upper = S.Intersect(upper, S.Plane((0, 0, -1.0), point=P(0, 0, sole_t * 0.6)), 0.0)
        upper.lo, upper.hi = lo, hi
        parts["upper"] = upper
        parts["rim"] = rim
        # toe cap
        cap = S.Intersect(S.Offset(toe_box, 0.011 * Lf), S.Plane((0, -1.0, 0), point=P(0, 0.80 * s - 0.05, 0)), 0.006 * Lf)
        cap.lo, cap.hi = toe_box.lo - 0.01, toe_box.hi + 0.01
        cap = S.Intersect(cap, S.Plane((0, 0, -1.0), point=P(0, 0, sole_t * 0.6)), 0.0)
        cap.lo, cap.hi = toe_box.lo - 0.01, toe_box.hi + 0.01
        parts["cap"] = cap
        # tongue
        tongue = S.FlatCone(P(0.0, 0.52 * s - 0.04, sole_t + 0.24), np.array([A[0], A[1] + 0.10 * Lf, top_z + 0.03 * Lf]),
                            0.075 * Lf, 0.085 * Lf, R @ np.array([0, 0.5, 1.0]), 0.25)
        parts["tongue"] = tongue
        # laces: crossings over the vamp
        laces = []
        n_x = 5 if self.high else 4
        y0, y1 = 0.42 * s - 0.04, 0.70 * s - 0.05
        for i in range(n_x):
            u = i / (n_x - 1)
            y = y1 + (y0 - y1) * u
            zz = sole_t + 0.25 + 0.06 * u
            a = P(-0.085, y - 0.03, zz)
            b = P(0.085, y + 0.03, zz)
            laces.append((S.FlatCone(a, b, 0.018 * Lf, 0.018 * Lf, R @ np.array([0, 0.3, 1.0]), 0.45), 0.004 * Lf))
            a = P(-0.085, y + 0.03, zz)
            b = P(0.085, y - 0.03, zz)
            laces.append((S.FlatCone(a, b, 0.018 * Lf, 0.018 * Lf, R @ np.array([0, 0.3, 1.0]), 0.45), 0.004 * Lf))
        lace = S.Union(laces)
        # push laces onto the upper surface
        parts["lace"] = lace
        node = S.Union([sole, (upper, 0.012 * Lf), (cap, 0.004 * Lf), (tongue, 0.02 * Lf), (lace, 0.004 * Lf)])
        node.lo, node.hi = lo, hi
        self.sole_t = sole_t * Lf
        return node, parts, Lf

    def build(self, built):
        out = []
        L = built.layout
        hero = built.spec.hero
        for side in ("l", "r"):
            node, parts, Lf = self.node(L, side)
            vox = 0.0011 * (Lf / 0.24) / (1.0 if hero else 0.72)
            o = MO.from_sdf("%s_%s_%s" % (built.spec.name, self.name, side), node, node.lo, node.hi, vox,
                            int(self.budget * U.ps(built.spec, 0.4)))
            mats = _classify_parts(o, [(parts["upper"], self.upper, 0.0), (parts["rim"], self.collar, 0.0),
                                       (parts["tongue"], self.upper, 0.0), (parts["cap"], self.cap, 0.0006),
                                       (parts["lace"], self.lace, 0.0008), (parts["sole"], self.sole, 0.0008)], self.upper)
            if self.stripe:
                z0, z1 = self.sole_t * 0.50, self.sole_t * 0.70
                U.set_face_materials(o, list(mats))
                for zc in (z0, z1):
                    U.bisect(o, (0, 0, zc), (0, 0, 1.0), geom_filter=lambda V, zc=zc: np.abs(V[:, 2] - zc) < 0.02)
                C = U.face_centers(o)
                mats = np.array(U.face_material_names(o), dtype=object)
                band = (C[:, 2] > z0) & (C[:, 2] < z1) & (mats == self.sole)
                mats[band] = self.stripe
            U.set_face_materials(o, list(mats))
            out.append((o, "shoe", {"foot_" + side, "leg_" + side}))
        built.shoe_nodes = getattr(built, "shoe_nodes", []) + [S.Union([p for p in [node]])]
        return out


# ---------------------------------------------------------------------------
# heels
# ---------------------------------------------------------------------------
class Heels:
    """Pointed pumps on stilettos with an ankle strap (needs BodyParams.heel)."""

    def __init__(self, mat="leather_pink", heel_mat="gold", sole="leather_pink", strap=True, name="heel"):
        self.mat, self.heel_mat, self.sole, self.strap, self.name = mat, heel_mat, sole, strap, name

    def node(self, L, side):
        j = L.j
        H = L.H
        A, ball, toe, heel = j["ankle_" + side], j["ball_" + side], j["toe_" + side], j["heel_" + side]
        hh = L.bp.heel * 0.92
        fd = _n(toe - ball)
        sx = -1.0 if side == "l" else 1.0
        lat = np.array([sx, 0, 0.0])
        # sole: from the heel cup (raised) down along the arch to the ball and a pointed toe
        heel_c = np.array([A[0], heel[1] + 0.012 * H, hh + 0.004 * H])
        ball_c = np.array([ball[0], ball[1], 0.006 * H])
        toe_c = toe + fd * 0.03 * H + np.array([0, 0, 0.004 * H])
        sole = S.Union([(S.FlatCone(heel_c, ball_c, 0.016 * H, 0.024 * H, (0, 0, 1.0), 0.18), 0.0),
                        (S.FlatCone(ball_c, toe_c, 0.024 * H, 0.006 * H, (0, 0, 1.0), 0.18), 0.01 * H)])
        # vamp: a shell over the toes and the sides of the forefoot
        vamp_hull = S.FlatCone(ball_c - fd * 0.022 * H + np.array([0, 0, 0.010 * H]), toe_c + np.array([0, 0, 0.004 * H]),
                               0.024 * H, 0.006 * H, (0, 0, 1.0), 0.62)
        vamp = S.Intersect(S.Shell(vamp_hull, 0.0016 * H), S.Plane(_n(-fd + np.array([0, 0, 0.9])), point=ball_c + np.array([0, 0, 0.022 * H])), 0.002 * H)
        vamp.lo, vamp.hi = vamp_hull.lo - 0.01, vamp_hull.hi + 0.01
        # heel cup around the heel
        cup = S.Intersect(S.Shell(S.Ellipsoid(heel_c + np.array([0, 0.008 * H, 0.014 * H]), [0.024 * H, 0.030 * H, 0.020 * H]), 0.0015 * H),
                          S.Plane((0, 0, 1.0), point=heel_c + np.array([0, 0, 0.022 * H])), 0.002 * H)
        cup.lo, cup.hi = heel_c - 0.05, heel_c + 0.05
        stil = S.RoundCone(heel_c - np.array([0, 0.004 * H, 0.004 * H]), np.array([A[0], heel[1] + 0.004 * H, 0.004]), 0.008 * H, 0.0035 * H)
        items = [(sole, 0.0), (vamp, 0.004 * H), (cup, 0.004 * H), (stil, 0.004 * H)]
        parts = {"sole": sole, "vamp": vamp, "cup": cup, "stiletto": stil}
        if self.strap:
            st = S.Torus(A + np.array([0, -0.004 * H, 0.004 * H]), L.bp.ankle_r * H * 1.12, 0.0022 * H, frame_from((0, -0.2, 1.0), (1, 0, 0)))
            items.append((st, 0.002 * H))
            parts["strap"] = st
        node = S.Union(items)
        return node, parts

    def build(self, built):
        out = []
        L = built.layout
        hero = built.spec.hero
        for side in ("l", "r"):
            node, parts = self.node(L, side)
            o = MO.from_sdf("%s_%s_%s" % (built.spec.name, self.name, side), node, node.lo - 0.01, node.hi + 0.01,
                            0.0008 / (1.0 if hero else 0.75), int(560 * U.ps(built.spec, 0.4)))
            mats = _classify_parts(o, [(parts["sole"], self.sole, 0.0), (parts["vamp"], self.mat, 0.0), (parts["cup"], self.mat, 0.0),
                                       (parts["stiletto"], self.heel_mat, 0.0005)] +
                                   ([(parts["strap"], self.heel_mat, 0.0)] if "strap" in parts else []), self.mat)
            U.set_face_materials(o, list(mats))
            out.append((o, "shoe", {"foot_" + side, "leg_" + side}))
        return out


# ---------------------------------------------------------------------------
# glasses
# ---------------------------------------------------------------------------
WRAP = math.radians(6.0)      # lens yaw: the outer edges a little further back than the inner


def _lens_frame(sx):
    yaw = -sx * WRAP
    return np.array([[math.cos(yaw), -math.sin(yaw), 0], [math.sin(yaw), math.cos(yaw), 0], [0, 0, 1.0]])


def _clear_face(built, W, Hgt, bulge, lift, clearance=0.014, slope=0.20):
    """World y of the glasses' front plane so that both lenses (their centres set back by
    `slope` toward the temples, yawed by WRAP, curved by `bulge`) clear the skin everywhere inside
    their outline: brow, cheekbones and the nose."""
    Hh = built.head
    hh = Hh.hh
    skin = built.skin_node
    need = -1e9
    ys = Hh.o[1] + hh * np.linspace(0.0, 0.85, 171)
    for side, sx in (("l", -1.0), ("r", 1.0)):
        e = Hh.lm["eye_" + side]
        cx, cz = e[0] + sx * 0.012 * hh, e[2] + lift
        R = _lens_frame(sx)
        for u in np.linspace(-1.0, 1.0, 9):
            for v in np.linspace(-1.0, 1.0, 7):
                qx, qz = u * W, v * Hgt
                qy = -bulge * (qx * qx + qz * qz)
                d = R @ np.array([qx, qy, qz])
                x, z = cx + d[0], cz + d[2]
                P = np.stack([np.full_like(ys, x), ys, np.full_like(ys, z)], axis=1)
                inside = np.nonzero(S.eval_points(skin, P) < 0)[0]
                if not len(inside):
                    continue
                # lens point y = front - |cx - ox| * slope + d_y; it must stay `clearance` in front of the skin
                need = max(need, ys[inside.max()] + clearance * hh + abs(cx - Hh.o[0]) * slope - d[1])
    if need < -1e8:
        need = max(Hh.lm["eye_l"][1], Hh.lm["eye_r"][1]) + Hh.lm["eye_rad"] + 0.06 * hh
    return need


class Sunglasses:
    """Separate eyewear object (so the game can take them off).
    kind: round | cateye | wayfarer | aviator.

    The lenses are their own mesh island, gently curved, so they shade as one clean glossy dark
    sheet (the field normals of a flat slab, no shards), and sturdy frames keep the glasses
    readable against any skin."""

    def __init__(self, kind="round", frame="plastic_black", lens="plastic_lens_black", size=1.0, name="sunglasses"):
        self.kind, self.frame, self.lens, self.size, self.name = kind, frame, lens, size, name

    def build(self, built):
        Hh = built.head
        hh = Hh.hh
        k = self.kind
        sz = self.size
        er = Hh.lm["eye_rad"]
        # lens shape (half sizes, local to each eye), corner rounding
        if k == "round":
            hw, hht, rr = 0.140 * sz, 0.125 * sz, 0.12 * sz
        elif k == "cateye":
            hw, hht, rr = 0.150 * sz, 0.112 * sz, 0.09 * sz
        elif k == "wayfarer":
            hw, hht, rr = 0.134 * sz, 0.096 * sz, 0.030 * sz
        else:   # aviator
            hw, hht, rr = 0.132 * sz, 0.116 * sz, 0.07 * sz
        frame_items, lens_nodes, lens_faces = [], [], []
        bulge = 1.6 * (0.30 / hh)          # lens curvature: ~3 mm forward at the centre of an adult lens
        lift = (0.012 if k != "aviator" else -0.005) * hh
        front_y = _clear_face(built, hw * hh, hht * hh, bulge, lift)
        for side, sx in (("l", -1.0), ("r", 1.0)):
            c = Hh.lm["eye_" + side].copy()
            c[0] += sx * 0.012 * hh
            c[1] = front_y - abs(c[0] - Hh.o[0]) * 0.20
            c[2] += lift
            R = _lens_frame(sx)
            W, Hgt, Rr = hw * hh, hht * hh, rr * hh

            def outline(X, Y, Z, c=c, R=R, W=W, Hgt=Hgt, Rr=Rr, sx=sx):
                qx, qy, qz = S._local(X, Y, Z, c, R)
                qy = qy + bulge * (qx * qx + qz * qz)
                if k == "aviator":
                    # teardrop: wider at the top, lower outer point
                    Hz = Hgt * (1.0 - 0.18 * np.clip(-qz / Hgt, 0, 1))
                    qx2 = qx * sx - 0.25 * np.clip(-qz, 0, None)
                    ax, az = np.abs(qx2) - (W - Rr), np.abs(qz) - (Hz - Rr)
                elif k == "cateye":
                    lift = 0.35 * np.clip(qx * sx / W, 0, 1) ** 2 * Hgt
                    ax, az = np.abs(qx) - (W - Rr), np.abs(qz - lift * 0.5) - (Hgt - Rr + lift * 0.5)
                else:
                    ax, az = np.abs(qx) - (W - Rr), np.abs(qz) - (Hgt - Rr)
                d2 = np.sqrt(np.maximum(ax, 0) ** 2 + np.maximum(az, 0) ** 2) + np.minimum(np.maximum(ax, az), 0) - Rr
                return d2, qy
            depth = 0.008 * hh

            def lens_f(X, Y, Z, outline=outline):
                d2, qy = outline(X, Y, Z)
                return np.maximum(d2 + 0.003 * hh, np.abs(qy) - depth * 0.30).astype(np.float32)

            def lens_face(X, Y, Z, outline=outline):
                return (np.abs(outline(X, Y, Z)[1]) - depth * 0.30).astype(np.float32)
            rim_t = (0.012 if k in ("wayfarer", "cateye") else 0.0085 if k == "round" else 0.0075) * hh

            rim_d = depth * (1.0 if k != "aviator" else 0.6)

            def rim_f(X, Y, Z, outline=outline):
                # a rounded cross-section: sharp box edges shade as squiggles under the field normals
                d2, qy = outline(X, Y, Z)
                ring = np.abs(d2 + rim_t * 0.25) - rim_t
                return S.smax(ring, np.abs(qy) - rim_d, min(rim_t, rim_d) * 1.2).astype(np.float32)
            ext = np.array([W, depth * 3, Hgt]) * 1.6 + 0.01
            lens_nodes.append(S.Func(lens_f, lo=c - ext, hi=c + ext))
            lens_faces.append(S.Func(lens_face, lo=c - ext, hi=c + ext))
            frame_items.append((S.Func(rim_f, lo=c - ext, hi=c + ext), 0.002 * hh))
            # temple arm from the outer corner back to over the ear
            outer = c + np.array([sx * W * 0.98, -0.01 * hh, Hgt * 0.30])
            ear = Hh.lm["ear_" + side] + np.array([sx * 0.010 * hh, 0.02 * hh, 0.06 * hh])
            frame_items.append((S.FlatCone(outer, ear, 0.013 * hh, 0.010 * hh, (0, 0, 1.0), 0.45), 0.004 * hh))
            frame_items.append((S.Sphere(outer, 0.017 * hh), 0.004 * hh))
        cl, cr = Hh.lm["eye_l"], Hh.lm["eye_r"]
        bmid = np.array([Hh.o[0], front_y + 0.004 * hh, (cl[2] + cr[2]) * 0.5 + 0.035 * hh])
        bl = np.array([cl[0] + hw * hh * 0.85, front_y - 0.012 * hh, bmid[2]])
        br = np.array([cr[0] - hw * hh * 0.85, front_y - 0.012 * hh, bmid[2]])
        bt = 0.010 * hh if k != "aviator" else 0.0065 * hh
        frame_items.append((S.FlatCone(bl, bmid, bt, bt, (0, 1.0, 0.3), 0.6), 0.003 * hh))
        frame_items.append((S.FlatCone(bmid, br, bt, bt, (0, 1.0, 0.3), 0.6), 0.003 * hh))
        if k == "aviator":
            items_top = (S.FlatCone(bl + np.array([0, 0, 0.05 * hh]), br + np.array([0, 0, 0.05 * hh]), bt, bt, (0, 1.0, 0), 0.7),
                         0.003 * hh)
            frame_items.append(items_top)
        vox = 0.0006 * (hh / 0.3) / (1.0 if built.spec.hero else 0.7)
        frame_node = S.Union(frame_items)
        frame = MO.from_sdf("%s_%s" % (built.spec.name, self.name), frame_node, frame_node.lo - 0.01, frame_node.hi + 0.01,
                            vox, int(1400 * U.ps(built.spec, 0.25)))
        U.assign_material(frame, self.frame)
        lens_node = S.Union(lens_nodes)
        lens = MO.from_sdf("%s_%s_lens" % (built.spec.name, self.name), lens_node, lens_node.lo - 0.01, lens_node.hi + 0.01,
                           vox, int(260 * U.ps(built.spec, 0.45)), normals=False)
        # shade the lenses from their curved faces only: the rim hides behind the frame, and its
        # sideways normals would smear across the big lens triangles as shards of highlight
        MO.store_normals(lens, S.Union(lens_faces), h=0.0002)
        U.assign_material(lens, self.lens)
        o = U.join([frame, lens], "%s_%s" % (built.spec.name, self.name))
        return [(o, "eyewear", "Head")]


# ---------------------------------------------------------------------------
# jewellery and small accessories
# ---------------------------------------------------------------------------
class Earrings:
    def __init__(self, kind="hoop", mat="gold", size=1.0):
        self.kind, self.mat, self.size = kind, mat, size

    def build(self, built):
        Hh = built.head
        hh = Hh.hh
        items = []
        for side, sx in (("l", -1.0), ("r", 1.0)):
            e = Hh.lm["ear_" + side]
            lobe = e + np.array([sx * 0.006 * hh, 0.012 * hh, -0.10 * hh * Hh.fp.ear])
            if self.kind == "hoop":
                r = 0.050 * hh * self.size
                items.append((S.Torus(lobe + np.array([0, 0, -r]), r, 0.0055 * hh, frame_from((1.0, 0, 0), (0, 1, 0))), 0.0))
            elif self.kind == "stud":
                items.append((S.Sphere(lobe + np.array([sx * 0.006 * hh, 0, 0]), 0.012 * hh * self.size), 0.0))
            else:   # drop
                items.append((S.Sphere(lobe, 0.008 * hh), 0.0))
                items.append((S.RoundCone(lobe, lobe + np.array([0, 0, -0.06 * hh]), 0.003 * hh, 0.003 * hh), 0.002 * hh))
                items.append((S.Ellipsoid(lobe + np.array([0, 0, -0.08 * hh]), [0.012 * hh, 0.012 * hh, 0.022 * hh]), 0.003 * hh))
        node = S.Union(items)
        o = MO.from_sdf(built.spec.name + "_earrings", node, node.lo - 0.005, node.hi + 0.005, 0.0005, 180)
        U.assign_material(o, self.mat)
        return [(o, "acc", "Head")]


class Necklace:
    """A fine chain resting around the base of the neck, dipping onto the
    chest in front, with an optional pendant."""

    def __init__(self, mat="gold", pendant=True, chain=0.0022, drop=0.0, thick=False):
        self.mat, self.pendant, self.chain, self.drop, self.thick = mat, pendant, chain, drop, thick

    def build(self, built):
        L = built.layout
        H = L.H
        bp = L.bp
        from . import outfits as OF
        n = 40
        na = L.neck_a
        rn = OF.limb_radius_at(OF.L_skin(L), na + np.array([0, 0, 0.012 * H]), (0, 0, 1.0), bp.neck_r * H)
        pts, inward = [], []
        for i in range(n):
            a = 2 * math.pi * i / n
            x, y = math.sin(a), math.cos(a)
            front = max(0.0, y) ** 1.5
            r = rn * (1.25 + 0.55 * front)
            z = L.z_sh + (0.030 - 0.020 * front - self.drop * front) * H
            pts.append((na[0] + x * r * 1.05, na[1] + y * r, z))
            inward.append((-x, -y, -0.35 - 0.3 * front))
        Q, N = OF.surface_path(built.body_field, pts, inward, self.chain + 0.0008)
        Q, N = OF.smooth_curve(Q, N, iters=3, closed=True)
        Q = np.vstack([Q, Q[:1]])
        N = np.vstack([N, N[:1]])
        rad = self.chain * (2.2 if self.thick else 1.0)
        node = OF.chain_node(Q, [rad] * len(Q), N, 0.9, 0.0015)
        items = [(node, 0.0)]
        if self.pendant:
            p = Q[0] + N[0] * 0.003 + np.array([0, 0, -0.010 * H])
            items.append((S.Ellipsoid(p, [0.0065 * H, 0.0028 * H, 0.0085 * H]), 0.002))
            items.append((S.Capsule(Q[0], p, 0.0012), 0.001))
        u = S.Union(items)
        o = MO.from_sdf(built.spec.name + "_necklace", u, u.lo - 0.005, u.hi + 0.005, max(0.0005, rad * 0.45),
                        int((500 if self.thick else 320) * U.ps(built.spec, 0.6)))
        U.assign_material(o, self.mat)
        return [(o, "acc", {"torso", "neck"})]


class Bracelet:
    def __init__(self, side="l", mat="gold", watch=False, face_mat="metal_silver", strap_mat="leather_brown"):
        self.side, self.mat, self.watch, self.face_mat, self.strap_mat = side, mat, watch, face_mat, strap_mat

    def build(self, built):
        L = built.layout
        H = L.H
        h = built.hands[self.side]
        c = h.W - h.R[:, 2] * 0.06 * h.Lh
        r = L.bp.wrist_r * H * 1.06
        items = []
        if self.watch:
            band = S.Torus(c, r * 0.98, 0.0035 * H / 1.6 * 1.6, frame_from(h.R[:, 2], h.R[:, 0]))
            dorsal = -h.R[:, 0]
            fc = c + dorsal * (r + 0.004)
            face = S.RoundBox(fc, [0.015, 0.004, 0.017], 0.004, frame_from(h.R[:, 2], dorsal) @ np.array([[1, 0, 0], [0, 0, 1], [0, 1, 0]]))
            items = [(band, 0.0), (face, 0.002)]
            node = S.Union(items)
            o = MO.from_sdf(built.spec.name + "_watch", node, node.lo - 0.01, node.hi + 0.01, 0.0006, 260)
            C = U.face_centers(o)
            d = S.eval_points(face, C)
            U.set_face_materials(o, list(np.where(d < 0.0005, self.face_mat, self.strap_mat)))
        else:
            node = S.Union([(S.Torus(c, r, 0.0022 * H / 1.0 * 1.0, frame_from(h.R[:, 2], h.R[:, 0])), 0.0),
                            (S.Torus(c - h.R[:, 2] * 0.012, r * 1.02, 0.0016, frame_from(h.R[:, 2], h.R[:, 0])), 0.0)])
            o = MO.from_sdf(built.spec.name + "_bracelet", node, node.lo - 0.01, node.hi + 0.01, 0.0005, 220)
            U.assign_material(o, self.mat)
        bone = ("Left" if self.side == "l" else "Right") + "LowerArm"
        return [(o, "acc", {"arm_" + self.side, "hand_" + self.side})]


class Earpiece:
    """Security earpiece in the right ear with a coiled cable to the collar."""

    def __init__(self, mat="plastic_skin", cable="plastic_skin", side="r"):
        self.mat, self.cable, self.side = mat, cable, side

    def build(self, built):
        Hh = built.head
        hh = Hh.hh
        L = built.layout
        sx = 1.0 if self.side == "r" else -1.0
        e = Hh.lm["ear_" + self.side]
        bud = S.Ellipsoid(e + np.array([sx * 0.012 * hh, 0.02 * hh, -0.01 * hh]), [0.014 * hh, 0.018 * hh, 0.016 * hh])
        items = [(bud, 0.0)]
        a = e + np.array([sx * 0.010 * hh, 0.0, -0.04 * hh])
        b = np.array([sx * 0.07 * L.H, -0.03 * L.H, L.z_sh + 0.02 * L.H])
        n = 40
        pts = []
        d = _n(b - a)
        u_ = _n(np.cross(d, [0, 1.0, 0]))
        v_ = np.cross(d, u_)
        for i in range(n + 1):
            t = i / n
            p = a + (b - a) * t + 0.0 * d
            ang = t * 2 * math.pi * 7
            rr = 0.006 * hh * (1 - abs(2 * t - 1) * 0.2)
            pts.append(p + (u_ * math.cos(ang) + v_ * math.sin(ang)) * rr)
        for i in range(n):
            items.append((S.Capsule(pts[i], pts[i + 1], 0.0022 * hh), 0.0))
        node = S.Union(items)
        o = MO.from_sdf(built.spec.name + "_earpiece", node, node.lo - 0.005, node.hi + 0.005, 0.0005, 260)
        U.assign_material(o, self.mat)
        return [(o, "acc", None)]


class SelfieStick:
    """Selfie stick with a phone, gripped in the right hand (rigid to the
    hand).  The stick leaves the fist on the thumb side."""

    def __init__(self, side="r", length=0.55, case="plastic_pink", stick="metal_dark", name="selfie_stick"):
        self.side, self.length, self.case, self.stick, self.name = side, length, case, stick, name

    def build(self, built):
        h = built.hands[self.side]
        Lh = h.Lh
        grip = h.W + h.R @ (np.array([0.13, 0.03, 0.34]) * Lh)
        ax = _n(h.R[:, 1] + 0.25 * h.R[:, 2])
        tip = grip + ax * self.length
        items = []
        handle = S.RoundCone(grip - ax * 0.045, grip + ax * 0.07, 0.0115, 0.0105)
        rod = S.RoundCone(grip + ax * 0.06, tip, 0.0062, 0.0045)
        joints = [S.Sphere(grip + ax * (0.06 + 0.16 * i), 0.0072) for i in range(1, 3)]
        clamp = S.RoundBox(tip + ax * 0.012, [0.012, 0.012, 0.010], 0.004, frame_from(ax, h.R[:, 0]))
        # phone faces the holder: screen toward -palm normal ... set facing back toward the face (handled by anims)
        Rp = frame_from(ax, h.R[:, 0])
        phone_c = tip + ax * 0.045
        phone = S.RoundBox(phone_c, [0.036, 0.0045, 0.075], 0.006, np.stack([Rp[:, 0], Rp[:, 2], Rp[:, 1]], axis=1))
        lens = S.Sphere(phone_c + Rp[:, 2] * 0.0045 + ax * 0.05 + Rp[:, 0] * 0.018, 0.0045)
        parts = [(handle, "rubber"), (rod, self.stick), (clamp, "plastic_black"), (phone, self.case), (lens, "glass_lens")]
        for jn in joints:
            parts.append((jn, "chrome"))
        node = S.Union([(n, 0.002) for n, m in parts])
        o = MO.from_sdf(built.spec.name + "_" + self.name, node, node.lo - 0.01, node.hi + 0.01, 0.0011,
                        int(700 * U.ps(built.spec, 0.5)))
        mats = _classify_parts(o, [(n, m, 0.0) for n, m in parts], self.case)
        # the screen: faces on the phone's back side opposite to the camera lens
        C = U.face_centers(o)
        N = U.face_normals(o)
        dphone = S.eval_points(phone, C)
        scr = (np.abs(dphone) < 0.001) & ((N @ (-Rp[:, 2])) > 0.8)
        mats[scr] = "plastic_screen"
        U.set_face_materials(o, list(mats))
        bone = "RightHand" if self.side == "r" else "LeftHand"
        return [(o, "acc", bone)]
