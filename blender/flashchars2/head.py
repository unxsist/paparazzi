"""Parametric Pixar-style head.

The head is a smooth union of many SDF parts (cranium, face mass, jaw,
chin, cheeks, cheekbones, brow ridge, nose bridge/tip/wings, lips, ears)
with smooth subtractions for eye sockets, nostrils, the mouth slit and the
mouth cavity, then eyelid shells concentric with the eyeballs so blinks are
clean rotations over the eye.  Head-local units are the head height hh
(chin to crown); the local origin is the cranium centre on the eye line,
+Y forward, +Z up, +X the character's right.

Also builds the separate meshes that live with the face: eyeballs (sclera,
iris, pupil), corneas, teeth, tongue, eyebrows and lashes, and computes the
face shape keys as displacement fields.
"""
import math
from dataclasses import dataclass, field

import numpy as np

from . import sdf as S
from . import util as U


@dataclass
class FaceParams:
    hh: float = 0.29             # chin to crown, metres
    eye_line: float = 0.40       # eye line height above the chin (fraction of hh)
    cranium_w: float = 0.80      # widths are in hh units
    cranium_d: float = 0.92
    cranium_h: float = 0.46      # radius above the eye line... used for the top
    forehead: float = 0.0        # forward bulge of the forehead
    face_w: float = 0.64         # lower face (cheek/jaw) width
    jaw_w: float = 0.40
    jaw_drop: float = 0.0        # extra jaw depth (big square jaw)
    jaw_square: float = 0.0      # 0 round .. 1 square
    chin_w: float = 0.17
    chin_fwd: float = 0.0
    chin_size: float = 1.0
    chin_cleft: float = 0.0
    cheek: float = 1.1           # cheek fullness
    cheekbone: float = 0.0
    eye_r: float = 0.100
    eye_x: float = 0.172
    eye_fwd: float = 0.0         # how much further the eyeballs stand out of the face (hh; negative: deeper set)
    lid_up: float = 31.0         # degrees: front elevation of the upper lid margin
    lid_low: float = -33.0       # front elevation of the lower lid margin
    lid_corner: float = 62.0     # azimuth of the eye corners
    lid_tilt: float = 4.0        # canthal tilt (outer corner up), degrees
    lid_t: float = 0.012         # lid thickness (hh)
    brow_ridge: float = 0.4
    brow_fwd: float = 0.0
    nose_len: float = 1.0
    nose_size: float = 0.78
    nose_w: float = 1.0
    nose_bridge: float = 1.0
    nose_up: float = 0.4         # upturned tip
    nose_hook: float = 0.0
    mouth_w: float = 0.85
    mouth_z: float = -0.22      # mouth line (relative to eye line)
    lip_up: float = 1.0
    lip_low: float = 1.0
    lip_fwd: float = 0.0
    mouth_curve: float = 0.15    # >0 corners up (resting smile)
    ear: float = 0.85
    ear_out: float = 1.0
    neck_r: float = 0.17
    nasolabial: float = 0.15
    eye_bags: float = 0.0
    wrinkles: float = 0.0
    female: bool = False
    lashes: float = 0.0          # 0 none (lash line only), 1 full flared lashes
    lash_from: float = 0.0       # lash flicks only from here along the lid (0 inner corner .. 1 outer)
    iris: str = "brown"
    iris_size: float = 0.47      # iris radius as a fraction of the eye radius (projected)
    pupil: float = 0.36          # pupil radius as a fraction of the iris radius
    limbal: float = 0.92         # inner edge of the dark limbal ring (fraction of the iris radius)
    brow_thick: float = 0.75
    brow_arch: float = 0.5
    brow_tilt: float = 0.0       # inner end up (+) / down (-)
    brow_len: float = 1.0
    brow_gap: float = 1.0
    brow_z: float = 0.0          # extra brow height (hh); negative sits the brows lower over the eyes
    brow_colour: str = "hair_brown"
    brow_paint: bool = False     # brows painted onto the skin (flush) instead of thin raised sheets
    skin: str = "light"
    lipstick: str = ""


class Head:
    """Head SDF parts and landmarks in world space."""

    def __init__(self, fp, origin):
        self.fp = fp
        self.o = np.asarray(origin, np.float64)
        self.hh = fp.hh
        self.parts = []      # (node, k) for the skin union
        self.cuts = []       # (node, k) smooth subtractions
        self.adds = []       # (node, k) added after the cuts (eyelids)
        self.lm = {}         # landmarks
        self.lips = []       # lip primitives (for the lip material)
        self.mouth_cav = []  # nodes describing the mouth interior
        self.nails = []
        self._build()

    # local (hh units) -> world
    def P(self, x, y, z):
        return self.o + self.hh * np.array([x, y, z], np.float64)

    def L(self, r):
        return self.hh * r

    def E(self, c, radii, R=None):
        return S.Ellipsoid(self.P(*c), [self.L(r) for r in radii], R)

    def Sp(self, c, r):
        return S.Sphere(self.P(*c), self.L(r))

    def RC(self, a, b, ra, rb):
        return S.RoundCone(self.P(*a), self.P(*b), self.L(ra), self.L(rb))

    def add(self, node, k):
        self.parts.append((node, self.L(k)))

    def front(self, x, z, default=0.30):
        """Head-local y of the front-most surface of the parts so far at (x, z)."""
        face = S.Union(list(self.parts))
        ys = np.linspace(0.0, 0.75, 301)
        v = S.eval_points(face, np.array([self.P(x, y, z) for y in ys]))
        inside = np.nonzero(v < 0)[0]
        return float(ys[inside.max()]) if len(inside) else default

    def cut(self, node, k):
        self.cuts.append((node, self.L(k)))

    # ------------------------------------------------------------------
    def _build(self):
        f = self.fp
        ez = f.eye_line
        top = 1.0 - ez           # crown above the eye line
        chin = -ez               # chin below the eye line
        self.lm["top"] = self.P(0, 0, top)
        self.lm["chin"] = self.P(0, 0.30, chin)

        # --- cranium: big round dome ---------------------------------
        cw, cd = f.cranium_w * 0.5, f.cranium_d * 0.5
        cz = top - cd * 0.98
        self.add(self.E((0, -0.04, cz), (cw, cd, cd * 1.0)), 0.0)
        self.skull_parts = [self.parts[-1]]
        self.lm["skull_c"] = self.P(0, -0.04, cz)
        self.lm["skull_r"] = (self.L(cw), self.L(cd), self.L(cd))
        # back of the skull rounds out above the nape
        self.add(self.E((0, -0.18, cz - 0.10), (cw * 0.86, cd * 0.70, cd * 0.70)), 0.06)
        # forehead: slightly flattened front plane, bulging for kids
        self.add(self.E((0, 0.16 + 0.03 * f.forehead, 0.17), (cw * 0.80, 0.26, 0.24)), 0.08)
        self.skull_parts += self.parts[-2:]
        self.lm["cz"] = cz
        self.lm["cw"] = cw
        self.lm["cd"] = cd

        # --- face mass, cheeks, jaw, chin ------------------------------
        fw = f.face_w * 0.5
        self.add(self.E((0, 0.12, -0.15), (fw, 0.30, 0.24)), 0.10)
        self.add(self.E((0, 0.165, -0.035), (0.39 * f.cranium_w / 0.8, 0.235, 0.20)), 0.08)   # front face plane
        jw = f.jaw_w * 0.5
        jz = chin + 0.14 - 0.04 * f.jaw_drop
        if f.jaw_square > 0:
            # a square jaw that tapers toward the chin (a block reads as a marshmallow)
            sq = f.jaw_square
            box = S.RoundBox(self.P(0, 0.10, jz + 0.01), [self.L(jw * 0.98), self.L(0.24), self.L(0.10 + 0.03 * f.jaw_drop)],
                             self.L(0.095 - 0.035 * sq))
            ox_, cy_, hy_ = self.o[0], self.o[1] + self.L(0.10), self.L(0.24)

            def taper(X, Y, Z, ox_=ox_, cy_=cy_, hy_=hy_):
                u = np.clip((Y - cy_) / hy_, -1.0, 1.0) * 0.5 + 0.5
                return ox_ + (X - ox_) / (1.0 - 0.30 * u * u), Y, Z
            self.add(S.Warp(box, taper, self.L(0.06)), 0.07)
        self.add(self.E((0, 0.10, jz), (jw, 0.25, 0.13 + 0.03 * f.jaw_drop)), 0.08)
        for sx in (-1, 1):   # jaw angles under the ears
            self.add(self.E((sx * jw * 0.85, -0.02, jz + 0.07), (0.09, 0.11, 0.11)), 0.08)
        cs = f.chin_size
        self.add(self.E((0, 0.285 + f.chin_fwd * 0.05, chin + 0.07 - 0.015 * f.jaw_drop),
                        (f.chin_w * 0.55 * cs, 0.08 * cs, 0.07 * cs)), 0.06)
        if f.chin_cleft > 0:
            # a shallow vertical groove just under the chin's surface (deeper, it reads as a hole)
            chin_y = self.front(0.0, chin + 0.07)
            self.cut(self.RC((0, chin_y + 0.004, chin + 0.035), (0, chin_y + 0.003, chin + 0.10),
                             0.010 * f.chin_cleft, 0.006 * f.chin_cleft), 0.010)
        ck = f.cheek
        for sx in (-1, 1):
            self.add(self.E((sx * 0.185, 0.275, -0.165), (0.12 * ck, 0.10 * ck, 0.10 * ck)), 0.07)
            if f.cheekbone > 0:
                self.add(self.E((sx * 0.25, 0.22, -0.05), (0.085, 0.08, 0.03 + 0.025 * f.cheekbone)), 0.07)

        # --- eyes: sockets, then lids -------------------------------
        # The eye depth follows the face: the eyeball's front stands a little proud of the face
        # (eye_fwd adds to that), but never so far that the face falls away behind its outer
        # corner (that is what shows a socket rim, or the lids as goggles).
        er = f.eye_r
        front = self.front
        ca = math.radians(f.lid_corner)
        ey_centre = front(f.eye_x, 0.0) + 0.022 + f.eye_fwd - er
        ey_corner = front(f.eye_x + er * math.sin(ca), 0.0) - 0.004 - er * math.cos(ca)
        ey = min(ey_centre, ey_corner)
        self.lm["eye_y"] = ey
        self.lm["eye_rad"] = self.L(er)
        for side, sx in (("l", -1), ("r", 1)):
            c = self.P(sx * f.eye_x, ey, 0.0)
            self.lm["eye_" + side] = c
            self.cuts.append((S.Sphere(c, self.L(er) + 0.0006), self.L(0.006)))
        for sx in (-1, 1):
            self.add(self.E((sx * (f.eye_x + 0.005), ey + 0.02 + 0.03 * f.brow_fwd, er + 0.035),
                            (0.125, 0.085, 0.05 + 0.02 * f.brow_ridge)), 0.07)
        if f.brow_ridge > 0.5:
            br = f.brow_ridge - 0.5
            for sx in (-1, 1):
                self.add(self.E((sx * (f.eye_x + 0.005), ey + 0.06 + 0.03 * f.brow_fwd, er + 0.05),
                                (0.12, 0.07, 0.045 * br + 0.01)), 0.08)
            self.add(self.E((0, ey + 0.08, er * 0.6), (0.06, 0.05, 0.06 * br + 0.02)), 0.06)

        # --- nose ----------------------------------------------------
        nl, ns, nw = f.nose_len, f.nose_size, f.nose_w
        tip_z = -0.10 * nl
        tip_y = 0.455 + 0.05 * (ns - 1)
        self.add(self.RC((0, ey + 0.05, 0.01), (0, tip_y - 0.025, tip_z + 0.025),
                         0.018 * f.nose_bridge, 0.030 * f.nose_bridge * ns), 0.03)
        tip_c = (0, tip_y, tip_z + 0.015 * f.nose_up)
        self.add(self.Sp(tip_c, 0.045 * ns), 0.025)
        if f.nose_hook > 0:
            self.add(self.Sp((0, tip_y - 0.012, tip_z - 0.03), 0.03 * ns * f.nose_hook), 0.02)
        for sx in (-1, 1):
            self.add(self.E((sx * 0.044 * nw * ns, tip_y - 0.032 * ns, tip_z - 0.016), (0.031 * nw * ns, 0.029 * ns, 0.026 * ns)), 0.02)
            self.cut(self.E((sx * 0.021 * nw * ns, tip_y - 0.016 * ns, tip_z - 0.042 * ns), (0.012 * ns, 0.016 * ns, 0.009 * ns)), 0.006)
        self.lm["nose_tip"] = self.P(*tip_c)

        # --- mouth ---------------------------------------------------
        mz = f.mouth_z
        mw = f.mouth_w
        my = 0.415 + f.lip_fwd * 0.03
        cv = f.mouth_curve
        cx = 0.105 * mw
        self.lm["mouth"] = self.P(0, my, mz)
        self.lm["mouth_corner_l"] = self.P(-cx, my - 0.06, mz + cv * 0.9 * cx * cx / 0.0121 * 0.02)
        self.lm["mouth_corner_r"] = self.P(cx, my - 0.06, mz + cv * 0.9 * cx * cx / 0.0121 * 0.02)
        lu, ll = f.lip_up, f.lip_low
        self.add(self.E((0, 0.29, mz + 0.01), (0.14 * mw, 0.105, 0.105)), 0.08)    # muzzle
        upper = [self.E((sx * 0.034 * mw, my - 0.010, mz + 0.017), (0.064 * mw, 0.036 * lu, 0.020 * lu)) for sx in (-1, 1)]
        lower = [self.E((0, my - 0.014, mz - 0.025), (0.076 * mw, 0.042 * ll, 0.027 * ll))]
        for p in upper + lower:
            self.add(p, 0.012)
        self.lips = upper + lower
        self.cut(self.E((0, my + 0.018, mz + 0.06), (0.011, 0.008, 0.026)), 0.010)   # philtrum
        ox, oz, hh = self.o[0], self.o[2] + mz * self.hh, self.hh
        bend = cv * 2.0 / hh

        def slit_warp(X, Y, Z):
            return X, Y, Z - bend * (X - ox) ** 2
        slit = S.Warp(S.Ellipsoid(self.P(0, my - 0.02, mz), [self.L(0.11 * mw), self.L(0.17), self.L(0.0062)]),
                      slit_warp, self.L(0.03))
        cav = self.E((0, 0.22, mz - 0.02), (0.10 * mw, 0.14, 0.07))
        self.cut(slit, 0.003)
        self.cut(cav, 0.02)
        self.mouth_cav = [slit, cav]
        self.lm["jaw_pivot"] = self.P(0, -0.02, -0.12)
        for sx in (-1, 1):   # mouth corner dimples
            self.cut(self.Sp((sx * (cx + 0.004), my - 0.048, mz + bend * hh * cx * cx), 0.013), 0.016)
        if f.nasolabial > 0:
            for sx in (-1, 1):
                self.cut(self.RC((sx * 0.085 * nw, tip_y - 0.06, tip_z - 0.0), (sx * (cx + 0.035), my - 0.075, mz - 0.012),
                                 0.009 * f.nasolabial, 0.006 * f.nasolabial), 0.03)

        # --- ears ----------------------------------------------------
        es, eo = f.ear, f.ear_out
        for sx in (-1, 1):
            ex = sx * (cw * 0.93)
            R = _rot_xyz(math.radians(14), 0, sx * math.radians(18 * eo))
            outer = S.Ellipsoid(self.P(ex + sx * 0.02 * eo, -0.06, -0.075), [self.L(0.045 * es), self.L(0.092 * es), self.L(0.122 * es)], R)
            bowl = S.Ellipsoid(self.P(ex + sx * (0.05 + 0.02 * eo), -0.04, -0.085), [self.L(0.03 * es), self.L(0.066 * es), self.L(0.088 * es)], R)
            ear = S.Subtract(outer, bowl, self.L(0.012))
            lobe = self.Sp((ex + sx * 0.03 * eo, -0.035, -0.18 * es), 0.028 * es)
            self.add(S.Union([ear, (lobe, self.L(0.015))]), 0.02)
            self.lm["ear_" + ("l" if sx < 0 else "r")] = self.P(ex + sx * 0.04, -0.05, -0.08)

        # --- neck (the body adds the lower part) ------------------------
        self.lm["neck_top"] = self.P(0, -0.08, chin + 0.10)

        # --- age ------------------------------------------------------
        if f.eye_bags > 0:
            # soft pouches under the lower lids, blended wide so they never read as a ledge
            for sx in (-1, 1):
                self.add(self.E((sx * (f.eye_x + 0.01), ey + er * 0.62, -er - 0.030), (0.070, 0.034, 0.012 + 0.016 * f.eye_bags)), 0.04)

        # --- eyelid shells ---------------------------------------------
        # one lid shell wraps each eyeball except for the almond opening, and the face in front
        # of the opening is cut away, so the socket edge never shows (no crater rim)
        self.lids = {}
        for side, sx in (("l", -1), ("r", 1)):
            lid = EyeLids(self, side)
            self.lids[side] = lid
            self.cuts.append((lid.aperture(), self.L(0.004)))
            for n in lid.nodes():
                self.adds.append((n, self.L(0.018)))

    # ------------------------------------------------------------------
    def wrinkle_field(self):
        """Displacement for forehead lines and crow's feet (aged faces)."""
        f = self.fp
        if f.wrinkles <= 0:
            return None
        o, hh, w = self.o, self.hh, f.wrinkles
        ez_eye = o[2]

        def fn(X, Y, Z):
            lz = (Z - ez_eye) / hh
            lx = (X - o[0]) / hh
            ly = (Y - o[1]) / hh
            # forehead: two or three soft creases between z 0.20 and 0.34, front and centre only
            front = U.smoothstep(0.20, 0.32, ly) * U.smoothstep(0.34, 0.16, np.abs(lx))
            band = U.smoothstep(0.17, 0.23, lz) * U.smoothstep(0.37, 0.30, lz)
            lines = np.maximum(0.0, np.cos((lz - 0.20) * 2 * math.pi / 0.060)) ** 2.5
            d = lines * band * front * (0.0020 * hh * w)
            # crow's feet: rays at the outer eye corners
            ex = np.abs(lx) - (f.eye_x + f.eye_r * 0.95)
            ang = np.arctan2(lz, np.maximum(ex, 1e-4))
            near = U.smoothstep(0.10, 0.02, np.sqrt(ex ** 2 + lz ** 2)) * U.smoothstep(-0.01, 0.02, ex)
            rays = np.maximum(0.0, np.cos(ang * 7.0)) ** 8
            d = d + rays * near * U.smoothstep(0.15, 0.30, ly) * (0.0016 * hh * w)
            return d.astype(np.float32)
        return fn


def _rot_xyz(rx, ry, rz):
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


# ---------------------------------------------------------------------------
class EyeLids:
    """Upper and lower lid shells around one eye.

    Eye frame: origin at the eye centre, local y forward, z up, x outward
    for the right eye (mirrored for the left), rotated by the canthal tilt.
    A lid margin is the intersection of the eye sphere with a plane through
    both eye corners and the margin's front point."""

    def __init__(self, head, side):
        f = head.fp
        self.head = head
        self.side = side
        self.sx = -1.0 if side == "l" else 1.0
        self.c = head.lm["eye_" + side]
        self.r = head.lm["eye_rad"]
        self.t = head.L(f.lid_t)
        t = math.radians(f.lid_tilt)                     # outer corner up
        xw = np.array([self.sx * math.cos(t), 0.0, math.sin(t)])
        yw = np.array([0.0, 1.0, 0.0])
        zw = np.array([-self.sx * math.sin(t), 0.0, math.cos(t)])
        self.R = np.stack([xw, yw, zw], axis=1)
        self.corner = math.radians(f.lid_corner)
        self.up = math.radians(f.lid_up)
        self.low = math.radians(f.lid_low)

    def plane(self, phi, upper=True, r=None):
        """Plane (normal n, offset d) in eye-local coordinates through the
        corners (+-sin a, cos a, 0)*r and the front point (0, cos phi, sin phi)*r."""
        r = self.r if r is None else r
        a = self.corner
        ny = -math.sin(phi)
        nz = math.cos(phi) - math.cos(a)
        n = np.array([0.0, ny, nz])
        n /= np.linalg.norm(n)
        d = n[1] * r * math.cos(a)
        if not upper:
            n, d = -n, -d
        return n, d

    def to_local(self, P):
        q = np.asarray(P, np.float64) - self.c
        return q @ self.R

    def from_local(self, q):
        return q @ self.R.T + self.c

    def _cover(self, qx, qy, qz, rr):
        """> 0 where a lid covers the eye (above the upper margin plane or below the lower one),
        < 0 inside the almond opening; both margins meet at the corners, so everything behind
        the corners is covered."""
        nu, du = self.plane(self.up, True, r=1.0)
        nl, dl = self.plane(self.low, False, r=1.0)
        mu = (qx * nu[0] + qy * nu[1] + qz * nu[2]) / rr - du
        ml = (qx * nl[0] + qy * nl[1] + qz * nl[2]) / rr - dl
        return mu, ml

    def nodes(self):
        """The lid shell: a sphere shell over the eyeball, open at the almond, thin at the
        margins and thickening away from them so the lids flow into the brow and the cheek; the
        upper lid is the heavier one."""
        rin = self.r + 0.0004
        t0 = self.t
        hh = self.head.hh
        c, R = self.c, self.R
        kr = t0 * 0.8
        up_t, low_t = t0 * 1.3, t0 * 0.75           # margin thickness: a strong upper lid line
        far_t = t0 * 1.1 + 0.002 * hh               # away from the margins both lids end the same (no step behind the corners)
        up_a = far_t - up_t

        def lid_f(X, Y, Z):
            qx, qy, qz = S._local(X, Y, Z, c, R)
            rr = np.sqrt(qx * qx + qy * qy + qz * qz) + 1e-9
            mu, ml = self._cover(qx, qy, qz, rr)
            w = U.smoothstep(-0.06, 0.06, mu - ml)
            tu = up_t + (far_t - up_t) * U.smoothstep(0.02, 0.35, mu)
            tl = low_t + (far_t - low_t) * U.smoothstep(0.02, 0.35, ml)
            thick = tl + (tu - tl) * w
            shell = np.maximum(rr - (rin + thick), rin - rr)
            cover = np.maximum(mu, ml)
            return S.smax(shell, -cover * rin, kr).astype(np.float32)   # the opening, with rounded margins
        ext = rin + max(up_t, far_t)
        return [S.Func(lid_f, lo=self.c - ext * 1.15, hi=self.c + ext * 1.15)]

    def aperture(self):
        """Cutter: the cone from the eye centre through the almond opening (out to twice the eye
        radius), so no face mass sits in front of the open eye."""
        c, R, r = self.c, self.R, self.r

        def ap_f(X, Y, Z):
            qx, qy, qz = S._local(X, Y, Z, c, R)
            rr = np.sqrt(qx * qx + qy * qy + qz * qz) + 1e-9
            mu, ml = self._cover(qx, qy, qz, rr)
            # a touch narrower than the lids' opening, so it never runs out of the corners as a slit
            return np.maximum((np.maximum(mu, ml) + 0.05) * rr, rr - reach).astype(np.float32)
        # only as far out as the lids reach (further, it would carve slits toward the nose)
        reach = self.r + max(1.6 * self.t, self.head.L(0.03))
        ext = reach * 1.05
        return S.Func(ap_f, lo=self.c - ext, hi=self.c + ext)


# ---------------------------------------------------------------------------
# eyeballs, corneas
# ---------------------------------------------------------------------------
# Godot's surface shader is opaque (no alpha path), so a transparent cornea
# would render as a white cap over the iris.  Instead the iris and pupil are
# domed like a cornea and the glossy `eye` recipe gives the corneal highlight.
# Set CORNEA = True if the game ever renders `eye_cornea` transparent.
CORNEA = False
IRIS_DOME = 0.035     # outward bulge at the pupil, in eye radii


def eyeball_mesh(name, centre, r, iris_frac, iris_mat, rings=None, segs=24, pupil=0.36, limbal=0.92):
    """UV sphere with its pole forward (+Y): pupil, iris (two tones) and
    sclera rings, a limbal ring, the iris domed like a cornea.  Returns the
    eyeball object and the cornea object (None unless CORNEA)."""
    beta_i = math.asin(min(0.95, iris_frac))          # iris angular radius
    beta_p = beta_i * pupil                             # pupil
    limbal = min(0.97, max(limbal, (1.0 + pupil) * 0.5 + 0.04))   # keep the rings in order
    pol = [0.0, beta_p * 0.5, beta_p, beta_p * 1.02, (beta_p + beta_i) * 0.5, beta_i * limbal, beta_i,
           beta_i * 1.04, beta_i + 0.25, 1.0, 1.35, 1.7, 2.05, 2.4, 2.75, math.pi]
    lim_in = beta_i * (limbal - 0.02)
    verts = []
    ring_idx = []
    for i, th in enumerate(pol):
        if i == 0 or i == len(pol) - 1:
            y = math.cos(th)
            dep = _iris_depth(th, beta_i)
            verts.append((0.0, (y - dep) * r, 0.0))
            ring_idx.append([len(verts) - 1])
            continue
        ring = []
        dep = _iris_depth(th, beta_i)
        for j in range(segs):
            a = 2 * math.pi * j / segs
            s = math.sin(th)
            x, z = s * math.cos(a), s * math.sin(a)
            y = math.cos(th) - dep
            verts.append((x * r, y * r, z * r))
            ring.append(len(verts) - 1)
        ring_idx.append(ring)
    tris, quads, fmat = [], [], []
    for i in range(len(ring_idx) - 1):
        a, b = ring_idx[i], ring_idx[i + 1]
        th = (pol[i] + pol[i + 1]) * 0.5
        m = 0 if th < beta_p * 1.01 else (4 if th < (beta_p + beta_i) * 0.5 else (1 if th < lim_in else (3 if th < beta_i else 2)))
        if len(a) == 1:
            for j in range(segs):
                tris.append((a[0], b[(j + 1) % segs], b[j]))
                fmat.append(m)
        elif len(b) == 1:
            for j in range(segs):
                tris.append((a[j], a[(j + 1) % segs], b[0]))
                fmat.append(m)
        else:
            for j in range(segs):
                quads.append((a[j], a[(j + 1) % segs], b[(j + 1) % segs], b[j]))
                fmat.append(m)
    V = np.array(verts, np.float32) + np.asarray(centre, np.float32)
    # faces: tris first then quads in mesh_from_numpy -> reorder fmat accordingly
    tri_m = [m for m, f in zip(fmat, _face_kinds(ring_idx, segs)) if f == 3]
    quad_m = [m for m, f in zip(fmat, _face_kinds(ring_idx, segs)) if f == 4]
    obj = U.mesh_from_numpy(name, V, np.array(tris), np.array(quads))
    U.set_face_material_index(obj, ["eye_pupil", iris_mat, "eye_sclera", "eye_limbal", iris_mat.replace("eye_iris_", "eye_irisin_")],
                              tri_m + quad_m)
    U.shade_smooth(obj)
    if not CORNEA:
        return obj, None
    # cornea: a cap of a smaller sphere bulging over the iris
    bc = beta_i * 1.08
    rc = r * 0.80
    # place the cornea sphere so it meets the eyeball at polar angle bc
    yb = r * math.cos(bc)
    xb = r * math.sin(bc)
    cy = yb - math.sqrt(max(rc * rc - xb * xb, 1e-12))
    cv, ct, cq = [], [], []
    cr = [0.0, 0.25, 0.5, 0.75, 1.0]
    rings_c = []
    tmax = math.asin(min(1.0, xb / rc))
    for i, u in enumerate(cr):
        th = tmax * u
        if i == 0:
            cv.append((0.0, cy + rc + 0.0002, 0.0))
            rings_c.append([0])
            continue
        ring = []
        for j in range(segs):
            a = 2 * math.pi * j / segs
            x, z = rc * math.sin(th) * math.cos(a), rc * math.sin(th) * math.sin(a)
            cv.append((x, cy + rc * math.cos(th) + 0.0002, z))
            ring.append(len(cv) - 1)
        rings_c.append(ring)
    for i in range(len(rings_c) - 1):
        a, b = rings_c[i], rings_c[i + 1]
        if len(a) == 1:
            for j in range(segs):
                ct.append((a[0], b[(j + 1) % segs], b[j]))
        else:
            for j in range(segs):
                cq.append((a[j], a[(j + 1) % segs], b[(j + 1) % segs], b[j]))
    CV = np.array(cv, np.float32) + np.asarray(centre, np.float32)
    cornea = U.mesh_from_numpy(name + "_cornea", CV, np.array(ct), np.array(cq))
    U.assign_material(cornea, "eye_cornea")
    U.shade_smooth(cornea)
    return obj, cornea


def _face_kinds(ring_idx, segs):
    out = []
    for i in range(len(ring_idx) - 1):
        a, b = ring_idx[i], ring_idx[i + 1]
        k = 3 if (len(a) == 1 or len(b) == 1) else 4
        out += [k] * segs
    return out


def _iris_depth(th, beta_i):
    """Inward offset (in eye radii): a shallow bowl behind a separate cornea,
    or (no cornea) a corneal dome bulging outward."""
    if th >= beta_i * 1.15:
        return 0.0
    u = min(1.0, th / (beta_i * 1.15))
    if CORNEA:
        return 0.035 * (1.0 - u * u) if th < beta_i else 0.0
    return -IRIS_DOME * (1.0 - u * u) ** 2


# ---------------------------------------------------------------------------
# eyebrows and lashes
# ---------------------------------------------------------------------------
def brow_nodes(head, side, skin_node, painted=True):
    """Eyebrow: a crisp, flat, tapered shape on the brow. Painted (the default): a volume the skin
    passes through, whose footprint is painted onto the skin (_classify_head), flush like a drawn
    brow; otherwise a thin raised sheet. Returns an SDF node."""
    f = head.fp
    sx = -1.0 if side == "l" else 1.0
    n = 11
    pts = []
    rad = []
    gap = 0.045 * f.brow_gap
    length = 0.24 * f.brow_len
    for i in range(n):
        u = i / (n - 1)
        x = gap + u * length
        arch = f.brow_arch * 0.05 * math.sin(math.pi * min(1.0, u * 1.25))
        z = f.eye_r + 0.045 + f.brow_z + arch + f.brow_tilt * 0.03 * (1 - u) - 0.022 * u * u
        pts.append((sx * x, 0.52, z))
        # full at the inner third, tapering to a point at the tail
        thick = (0.021 * (1.0 - 0.15 * u) * (1.0 - U.smoothstep(0.35, 1.0, u) * 0.78)) * f.brow_thick
        rad.append(thick)
    # project the curve onto the skin from the front
    P = np.array([head.P(*p) for p in pts])
    P[:, 1] += head.L(0.15)
    P = _project_along(skin_node, P, np.array([0, -1.0, 0]), head.L(0.4))
    nrm = S.gradient(skin_node, P)
    if not painted:
        P = P - nrm * head.L(0.0015)
    flat = 0.6 if painted else 0.20
    chain = []
    for i in range(n - 1):
        chain.append((S.FlatCone(P[i], P[i + 1], head.L(rad[i]), head.L(rad[i + 1]), nrm[i], flat), head.L(0.003)))
    return S.Union(chain)


def _project_along(node, P, d, dist, steps=40):
    """March points along direction d until they hit the surface."""
    P = np.asarray(P, np.float32).copy()
    d = np.asarray(d, np.float32)
    done = np.zeros(len(P), bool)
    step = dist / steps
    prev = S.eval_points(node, P)
    for _ in range(steps):
        Q = P + d * step
        v = S.eval_points(node, Q)
        hit = (~done) & (v < 0) & (prev >= 0)
        # refine linearly
        t = prev[hit] / np.maximum(prev[hit] - v[hit], 1e-9)
        P[hit] = P[hit] + d * (step * t)[:, None]
        done |= hit
        mv = ~done
        P[mv] = Q[mv]
        prev = v
        if done.all():
            break
    return P


def lash_nodes(head, side):
    """Upper lash: a dark ribbon along the upper lid margin that flares out
    (fuller and longer toward the outer corner for female characters)."""
    f = head.fp
    lid = head.lids[side]
    r = lid.r + lid.t * 1.3 + head.L(0.0012)
    n = 9
    pts, nrm = [], []
    a0, a1 = -lid.corner * 0.92, lid.corner * 0.98
    for i in range(n):
        u = i / (n - 1)
        az = a0 + (a1 - a0) * u
        phi = float(_margin_elev_scalar(lid, az, True))
        q = np.array([math.sin(az) * math.cos(phi), math.cos(az) * math.cos(phi), math.sin(phi)]) * r
        pts.append(lid.from_local(q))
        nrm.append(lid.R @ (q / np.linalg.norm(q)))
    out = []
    flare = f.lashes
    for i in range(n - 1):
        u = (i + 0.5) / (n - 1)
        L0 = head.L(0.008 + 0.040 * flare * (0.35 + 0.65 * u ** 1.5))
        a, b = np.array(pts[i]), np.array(pts[i + 1])
        nn = (nrm[i] + nrm[i + 1]) * 0.5
        # lash tips curl up and out
        up = lid.R @ np.array([0.0, 0.25, 1.0])
        tipdir = nn * 0.55 + up * 0.75
        tipdir /= np.linalg.norm(tipdir)
        out.append((S.FlatCone(a, b, head.L(0.006 + 0.004 * flare), head.L(0.006 + 0.004 * flare), up, 0.35), head.L(0.003)))
        if flare > 0 and u >= f.lash_from:
            m = (a + b) * 0.5
            out.append((S.FlatCone(m, m + tipdir * L0, head.L(0.006 + 0.003 * flare), head.L(0.0015), nn, 0.30), head.L(0.006)))
    return S.Union(out)


def _margin_elev_scalar(lid, az, upper):
    n, d = lid.plane(lid.up if upper else lid.low, upper)
    if not upper:
        n, d = -n, -d
    # solve n.(sin az cos p, cos az cos p, sin p) r = d for p
    A = n[1] * math.cos(az)
    B = n[2]
    C = d / lid.r
    rho = math.hypot(A, B)
    base = math.atan2(B, A)
    val = max(-1.0, min(1.0, C / max(rho, 1e-9)))
    cands = [base + math.acos(val), base - math.acos(val)]
    # pick the solution in (-pi/2, pi/2) closest to the front margin
    target = lid.up if upper else lid.low
    best = min(cands, key=lambda p: abs(((p + math.pi) % (2 * math.pi)) - math.pi - target))
    return ((best + math.pi) % (2 * math.pi)) - math.pi


def margin_elev(lid, az, upper):
    """Vectorised margin elevation for an array of azimuths."""
    az = np.asarray(az, np.float64)
    out = np.empty_like(az)
    flat = az.ravel()
    o = out.ravel()
    for i, a in enumerate(flat):
        o[i] = _margin_elev_scalar(lid, float(np.clip(a, -lid.corner, lid.corner)), upper)
    return out
