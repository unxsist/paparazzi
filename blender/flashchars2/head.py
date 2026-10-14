"""Parametric Pixar-style head.

The head is a smooth union of SDF parts: the cranium, the face mass (cheeks,
jaw and chin as one loft of superellipse sections whose outlines are monotone
curves, so they never read as lumps), the brow ridge, the nose bridge, tip and
wings, the muzzle and lips (wrapped around the dental arch), the ears; smooth
subtractions for eye sockets, nostrils, the mouth slit, the mouth cavity and
the folds and grooves laid on the surface; then eyelid shells concentric with
the eyeballs so blinks are clean rotations over the eye.  Head-local units are the head height hh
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
    nasolabial: float = 0.0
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
    brow_paint: bool = True      # brows painted onto the skin (flush, crisp) instead of thin raised sheets
    blush: float = 0.30          # painted rosy cheeks (a warm tint in the skin's vertex colours)
    liner: float = 1.0           # weight of the dark upper lash line
    skin: str = "light"
    lipstick: str = ""
    style: str = "painted"       # painted (bean head, the game draws the eyes, brows and mouth: facepaint.py) | bean | classic (modelled eyes and lips)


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
        bean = f.style in ("bean", "painted")
        painted = f.style == "painted"
        self.painted = painted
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
        self.add(self.E((0, 0.16 + 0.03 * f.forehead, 0.17), (cw * 0.80, 0.26, 0.24)), 0.12)
        self.skull_parts += self.parts[-2:]
        self.lm["cz"] = cz
        self.lm["cw"] = cw
        self.lm["cd"] = cd

        # --- face mass: cheeks, jaw and chin as one lofted form ----------
        # (a smooth union of separate cheek, jaw and chin blobs reads as lumps; the loft's
        # front, side and top outlines are monotone curves through a few key heights)
        prof = bean_profiles(f) if bean else face_profiles(f)
        self.loft = FaceLoft(self, prof)
        self.add(self.loft, 0.10)
        # the jaw line in side view (head-local y, z): from under the ear to under the chin
        lf = self.loft
        zj = prof["z"][1]
        ybj, ybc, ywc = float(lf.cv["yb"](zj)[0]), float(lf.cv["yb"](lf.zlo)[0]), float(lf.cv["yw"](lf.zlo)[0])
        self.lm["jaw_line"] = ([ybj - 0.05, ybj, ybc, ywc], [zj + 0.03, zj, lf.zlo, chin])
        if f.chin_cleft > 0:
            # a shallow vertical groove just under the chin's surface (deeper, it reads as a hole)
            chin_y = self.front(0.0, chin + 0.07)
            self.cut(self.RC((0, chin_y + 0.004, chin + 0.035), (0, chin_y + 0.003, chin + 0.10),
                             0.010 * f.chin_cleft, 0.006 * f.chin_cleft), 0.010)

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
        if painted:            # painted eyes lie on the face: the "eyeball" is just under the surface
            ey = front(f.eye_x, 0.0) - er
        self.lm["eye_y"] = ey
        self.lm["eye_rad"] = self.L(er)
        for side, sx in (("l", -1), ("r", 1)):
            c = self.P(sx * f.eye_x, ey, 0.0)
            self.lm["eye_" + side] = c
            if not painted:
                self.cuts.append((S.Sphere(c, self.L(er) + 0.0006), self.L(0.006)))
        for sx in (-1, 1) if not bean else ():
            self.add(self.E((sx * (f.eye_x + 0.005), ey + 0.02 + 0.03 * f.brow_fwd, er + 0.035),
                            (0.125, 0.085, 0.05 + 0.02 * f.brow_ridge)), 0.07)
        if f.brow_ridge > 0.5 and not bean:
            br = f.brow_ridge - 0.5
            for sx in (-1, 1):
                self.add(self.E((sx * (f.eye_x + 0.005), ey + 0.06 + 0.03 * f.brow_fwd, er + 0.05),
                                (0.12, 0.07, 0.045 * br + 0.01)), 0.08)
            self.add(self.E((0, ey + 0.08, er * 0.6), (0.06, 0.05, 0.06 * br + 0.02)), 0.06)

        # --- nose ----------------------------------------------------
        nl, ns, nw = f.nose_len, f.nose_size, f.nose_w
        tip_z = -0.10 * nl
        tip_y = 0.455 + 0.05 * (ns - 1)
        if bean:
            # a ball nose: one round shape stuck on the face, big on the men (hypercasual style)
            rn = (0.040 + 0.032 * min(max(ns - 0.6, 0.0), 0.8)) * (0.9 + 0.1 * nw)
            nz = -0.075 * nl
            ny = front(0.0, nz) + rn * 0.30
            tip_c = (0, ny, nz)
            self.add(S.Ellipsoid(self.P(*tip_c), [self.L(rn * (1.0 + 0.15 * (nw - 1))), self.L(rn), self.L(rn * 0.92)]), 0.022)
            tip_z, tip_y = nz, ny + rn
            self.lm["nose_tip"] = self.P(0, ny + rn, nz)
        else:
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
        if painted:
            self._painted_mouth_landmarks()
        else:
            # The lips wrap around the muzzle like the teeth behind them (the mouth line bends back
            # toward the corners), the upper lip's two halves make the cupid's bow, the fuller lower
            # lip sits over a soft groove above the chin, and the corners tuck into small pockets.
            mz = f.mouth_z
            mw = f.mouth_w
            cv = f.mouth_curve
            cx = 0.105 * mw
            lu, ll = f.lip_up, f.lip_low
            if bean:       # a soft muzzle only
                self.add(self.E((0, 0.25, mz + 0.02), (0.14 * mw, 0.11, 0.11)), 0.10)
            else:
                self.add(self.E((0, 0.27, mz + 0.02), (0.15 * mw, 0.115, 0.115)), 0.09)    # muzzle
            surf = front(0.0, mz)
            arch = max(0.0, surf - front(cx, mz)) + 0.004       # how far back the corners sit
            my = surf + 0.008 + f.lip_fwd * 0.02
            ox, hh = self.o[0], self.hh
            bend = cv * 2.0 / hh
            ka, kc = arch * hh, cx * hh

            def unroll(X, Y, Z):                 # world -> the mouth frame, where the lip line is straight
                u = (X - ox) / kc
                return X, Y + ka * u * u, Z - bend * (X - ox) ** 2

            def mouth_part(node, amp=0.0):
                return Unit(S.Warp(node, unroll, self.L(arch + 0.03 + amp)), self.L(0.002))
            self.lm["mouth"] = self.P(0, my, mz)
            corner_z = mz + cv * 2.0 * cx * cx
            self.lm["mouth_corner_l"] = self.P(-cx, my - arch - 0.012, corner_z)
            self.lm["mouth_corner_r"] = self.P(cx, my - arch - 0.012, corner_z)
            upper = [mouth_part(self.E((sx * 0.032 * mw, my - 0.016, mz + 0.013), (0.067 * mw, 0.024 * lu, 0.016 * lu)))
                     for sx in (-1, 1)]
            lower = [mouth_part(self.E((0, my - 0.019, mz - 0.019), (0.093 * mw, 0.028 * ll, 0.021 * ll)))]
            for p in upper + lower:
                self.add(p, 0.012)
            # the lip colour: the lips' outline seen from the front (deep along y), so its border
            # crosses the surface cleanly instead of following the soft lip-to-skin blend
            self.lips = [mouth_part(self.E((sx * 0.032 * mw, my - 0.005, mz + 0.012), (0.056 * mw, 0.08, 0.0145 * lu)))
                         for sx in (-1, 1)]
            self.lips.append(mouth_part(self.E((0, my - 0.005, mz - 0.017), (0.082 * mw, 0.08, 0.020 * ll))))
            self.lip_edge = 0.0
            phil_y = front(0.0, mz + 0.055)
            self.cut(self.E((0, phil_y + 0.004, mz + 0.055), (0.011, 0.008, 0.024)), 0.010)   # philtrum
            slit = mouth_part(_slit(self.P(0, my - 0.02, mz), self.L(0.088 * mw), self.L(0.17), self.L(0.0040)))
            cav = self.E((0, my - 0.20, mz - 0.012), (0.095 * mw, 0.14, 0.05))
            self.cut(slit, 0.003)
            self.cut(cav, 0.02)
            self.mouth_cav = [slit, cav]
            self.lm["jaw_pivot"] = self.P(0, -0.02, -0.12)
            for sx in (-1, 1):   # the corners tuck in: a soft dent, not a hole
                kx = sx * 0.100 * mw
                kz = mz + cv * 2.0 * kx * kx
                self.cut(self.Sp((kx, front(kx, kz) - 0.008, kz), 0.012), 0.016)
            # the groove between the lower lip and the chin, laid on the surface (rising a little
            # toward the ends, under the lower lip's curve)
            gz = mz - 0.056 - 0.008 * (ll - 1.0)
            gw = 0.070 * mw
            pts, rs = [], []
            for i in range(7):
                x = gw * (i / 3.0 - 1.0)
                z = gz + 0.012 * (x / gw) ** 2
                r = 0.0045 + 0.0035 * (1.0 - abs(i / 3.0 - 1.0))
                pts.append((x, front(x, z) + 0.5 * r, z))       # half its radius deep
                rs.append(r)
            if not bean:
                self.cut(S.Union([self.RC(pts[i], pts[i + 1], rs[i], rs[i + 1]) for i in range(6)]), 0.02)
            if f.nasolabial > 0 and not bean:
                # the fold from the nose wing around the muzzle to beside the mouth corner, laid on the
                # surface (a straight capsule only grazes the curved cheek and breaks into islands);
                # deepest by the nose and fading out to nothing at its lower end
                kf = 0.03
                for sx in (-1, 1):
                    x0, x1, z0, z1 = 0.085 * nw, cx + 0.028, tip_z, mz - 0.025
                    pts, rs = [], []
                    for i in range(7):
                        t = i / 6.0
                        x = sx * (x0 + (x1 - x0) * t + 0.016 * math.sin(math.pi * t))
                        z = z0 + (z1 - z0) * t
                        r = 0.012 - 0.004 * t
                        rs.append(r)
                        pts.append((x, front(x, z) + r - _cut_depth(0.010 * f.nasolabial * (1.0 - t * t), kf), z))
                    self.cut(S.Union([self.RC(pts[i], pts[i + 1], rs[i], rs[i + 1]) for i in range(6)]), kf)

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
        if f.eye_bags > 0 and not bean:
            # soft crescents under the lower lids, laid on the surface (a blob stands out as a knob
            # where the cheek turns back), fullest under the pupil and fading into the corners
            for sx in (-1, 1):
                pts, rs = [], []
                for i in range(7):
                    u = i / 3.0 - 1.0
                    x = sx * (f.eye_x + er * (0.10 + 0.75 * u))
                    z = -er * 0.62 - 0.018 * (1.0 - u * u)
                    w = 1.0 - u * u
                    r = 0.006 + 0.010 * w * min(f.eye_bags, 1.2)
                    rs.append(r)
                    pts.append((x, front(x, z) - r + 0.004 * f.eye_bags * w, z))
                self.add(S.Union([self.RC(pts[i], pts[i + 1], rs[i], rs[i + 1]) for i in range(6)]), 0.025)

        # --- eyelid shells ---------------------------------------------
        # one lid shell wraps each eyeball except for the almond opening, and the face in front
        # of the opening is cut away, so the socket edge never shows (no crater rim)
        self.lids = {}
        for side, sx in (("l", -1), ("r", 1)):
            lid = EyeLids(self, side)
            self.lids[side] = lid
            if painted:        # (kept for the face rig; nothing to model)
                continue
            self.cuts.append((lid.aperture(), self.L(0.004)))
            for n in lid.nodes():
                self.adds.append((n, self.L(0.018)))

    # ------------------------------------------------------------------
    def _painted_mouth_landmarks(self):
        """Landmarks for a painted mouth (nothing sculpted: the face is smooth there)."""
        f = self.fp
        mz, cx = f.mouth_z, 0.105 * f.mouth_w
        my = self.front(0.0, mz)
        self.lm["mouth"] = self.P(0, my, mz)
        cz = mz + f.mouth_curve * 2.0 * cx * cx
        for side, sx in (("l", -1), ("r", 1)):
            self.lm["mouth_corner_" + side] = self.P(sx * cx, self.front(sx * cx, mz) - 0.004, cz)
        self.lm["jaw_pivot"] = self.P(0, -0.02, -0.12)
        self.lips, self.mouth_cav, self.lip_edge = [], [], 0.0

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


def _slit(c, rx, ry, t):
    """The mouth line cutter: an elliptic sheet (rx along the mouth, ry deep) whose half thickness t
    tapers to nothing at the corners.  (A very flat ellipsoid's distance estimate is far too small
    just past its tips, so it would carve and paint on past the lip corners.)"""
    c = np.asarray(c, np.float64)

    def fn(X, Y, Z):
        qx, qy, qz = X - c[0], Y - c[1], Z - c[2]
        k0 = np.sqrt((qx / rx) ** 2 + (qy / ry) ** 2)
        k1 = np.sqrt((qx / (rx * rx)) ** 2 + (qy / (ry * ry)) ** 2)
        e2 = np.where(k1 > 1e-6, k0 * (k0 - 1.0) / np.maximum(k1, 1e-6), -min(rx, ry))
        tz = t * np.sqrt(np.clip(1.0 - (qx / rx) ** 2, 0.0, 1.0))
        return np.maximum(e2, np.abs(qz) - tz).astype(np.float32)
    ext = np.array([rx, ry, t]) + 0.001
    return S.Func(fn, lo=c - ext, hi=c + ext)


def _cut_depth(depth, k):
    """How far a smooth-subtracted cutter (blend k) must reach under the surface to carve a dent
    `depth` deep: the blend alone carves k/4 where a cutter just touches, and nothing once the
    cutter stands k clear (negative: the cutter stays out of the surface)."""
    if depth >= k * 0.25:
        return depth - k * 0.25
    return -(k - math.sqrt(4.0 * k * max(depth, 0.0)))


class _Pchip:
    """Monotone cubic through (xs, ys) (Fritsch-Carlson): no overshoot between the points, so a
    profile never wobbles.  Clamped outside the range.  __call__ returns values and slopes."""

    def __init__(self, xs, ys, flat_ends=False):
        x = np.asarray(xs, np.float64)
        y = np.asarray(ys, np.float64)
        h = np.diff(x)
        dlt = np.diff(y) / h
        m = np.zeros_like(y)
        for i in range(1, len(x) - 1):
            if dlt[i - 1] * dlt[i] > 0:
                w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
                m[i] = (w1 + w2) / (w1 / dlt[i - 1] + w2 / dlt[i])
        if flat_ends:      # level at the ends, where the loft's rounded caps take over (no crease)
            m[0], m[-1] = 0.0, 0.0
        else:              # ease into the end points
            m[0], m[-1] = dlt[0] * 0.5, dlt[-1] * 0.5
        self.x, self.y, self.m, self.h = x, y, m, h

    def __call__(self, t):
        x, y, m, h = self.x, self.y, self.m, self.h
        t = np.clip(np.asarray(t, np.float64), x[0], x[-1])
        i = np.clip(np.searchsorted(x, t, "right") - 1, 0, len(x) - 2)
        hi = h[i]
        s = (t - x[i]) / hi
        s2, s3 = s * s, s * s * s
        v = ((2 * s3 - 3 * s2 + 1) * y[i] + (s3 - 2 * s2 + s) * hi * m[i] + (-2 * s3 + 3 * s2) * y[i + 1]
             + (s3 - s2) * hi * m[i + 1])
        dv = ((6 * s2 - 6 * s) * y[i] / hi + (3 * s2 - 4 * s + 1) * m[i] + (-6 * s2 + 6 * s) * y[i + 1] / hi
              + (3 * s2 - 2 * s) * m[i + 1])
        return v, dv


def face_profiles(f):
    """Key heights (head-local z) and the face outlines there: a half width (front view), yf the
    front and yb the back (side view), yw where the section is widest, nf the squareness of the
    front half of the section (2 round .. 3 boxy)."""
    C = -f.eye_line
    cw = f.cranium_w * 0.5
    fw, jw, chw = f.face_w * 0.5, f.jaw_w * 0.5, f.chin_w * 0.5
    sq, jd, cs, cf = f.jaw_square, f.jaw_drop, f.chin_size, f.chin_fwd
    rc = 0.055 * cs + 0.02 * (1.0 - min(sq, 1.0))      # the chin's and jaw's underside: rounder on soft faces
    zc = C + rc
    zj = C + 0.135 + 0.03 * jd
    zs = [zc, zj, -0.15, -0.06, 0.01]
    return dict(
        z0=C, rc=rc, z1=0.12, rt=0.11, z=zs,
        a=[0.035 + 0.8 * chw * cs, jw * (0.95 + 0.05 * sq), fw * (0.96 + 0.08 * (f.cheek - 1.0)), fw + 0.015 * f.cheekbone, 0.93 * cw],
        yf=[0.36 + 0.04 * cf, 0.37, 0.39, 0.395, 0.38],
        yb=[0.13, -0.05 - 0.03 * jd, -0.16, -0.22, -0.26],
        yw=[0.24, 0.04, 0.08, 0.05, 0.03],
        nf=[2.0 + 0.6 * sq, 2.1 + 0.9 * sq, 2.2 + 0.5 * (f.cheek - 0.8), 2.4 + 0.4 * f.cheekbone, 2.4],
    )


def bean_profiles(f):
    """The face mass of an egg or bean head (style references): no cheekbones and no jaw, the
    sides run down from the cranium and the big rounded cap under them makes the whole chin, an
    egg for narrow jaws (the women, kids), a bean for wide ones (the men). The outlines are level
    where they meet the cap, so there is no crease across the lower face."""
    C = -f.eye_line
    cw = f.cranium_w * 0.5
    jr = min(max(f.jaw_w / max(f.face_w, 1e-3), 0.5), 1.0)      # 0.5 egg .. 1 bean
    cs, cf = f.chin_size, f.chin_fwd
    rc = 0.18 + 0.05 * jr
    zc = C + rc
    zm = 0.5 * (zc - 0.06)
    return dict(
        z0=C, rc=rc, z1=0.12, rt=0.11, z=[zc, zm, -0.06, 0.01], flat_ends=True,
        a=[cw * (0.52 + 0.40 * jr) * cs, cw * (0.80 + 0.12 * jr), cw * 0.93, cw * 0.93],
        yf=[0.335 + 0.03 * cf, 0.375, 0.395, 0.385],
        yb=[-0.02, -0.12, -0.22, -0.26],
        yw=[0.12, 0.08, 0.05, 0.03],
        nf=[2.2, 2.3, 2.3, 2.3],
    )


class FaceLoft(S.Node):
    """The face mass: horizontal superellipse sections lofted along z, with rounded end caps
    (the chin underneath, inside the cranium on top).  Distance is the first-order estimate
    (rho - 1) / |grad rho| of the section norm rho, accurate near the surface."""

    def __init__(self, head, prof):
        self.o, self.hh = head.o, head.hh
        self.z0, self.rc, self.z1, self.rt = prof["z0"], prof["rc"], prof["z1"], prof["rt"]
        zs = prof["z"]
        self.zlo, self.zhi = self.z0 + self.rc, self.z1 - self.rt
        assert abs(zs[0] - self.zlo) < 1e-9 and zs[-1] <= self.zhi + 1e-9
        zs = list(zs[:-1]) + [self.zhi]
        self.cv = {k: _Pchip(zs, prof[k], prof.get("flat_ends", False)) for k in ("a", "yf", "yb", "yw", "nf")}
        a_max = max(prof["a"])
        self.lo = head.P(-a_max, min(prof["yb"]), self.z0) - 0.002
        self.hi = head.P(a_max, max(prof["yf"]), self.z1) + 0.002

    def _sections(self, lz):
        zc = np.clip(lz, self.zlo, self.zhi)
        inside = (lz > self.zlo) & (lz < self.zhi)
        (a, da), (yf, dyf), (yb, dyb), (yw, dyw), (n, _) = (self.cv[k](zc) for k in ("a", "yf", "yb", "yw", "nf"))
        da, dyf, dyb, dyw = (np.where(inside, d, 0.0) for d in (da, dyf, dyb, dyw))
        # end caps: rho3 = sqrt(rho^2 + w^2), w the fraction into the cap
        w = np.where(lz < self.zlo, (self.zlo - lz) / self.rc, np.where(lz > self.zhi, (lz - self.zhi) / self.rt, 0.0))
        dw = np.where(lz < self.zlo, -1.0 / self.rc, np.where(lz > self.zhi, 1.0 / self.rt, 0.0))
        return a, da, yf, dyf, yb, dyb, yw, dyw, n, w, dw

    def _field(self, lx, ly, lz):
        a, da, yf, dyf, yb, dyb, yw, dyw, n, w, dw = self._sections(lz)
        frontside = ly > yw
        b = np.where(frontside, yf - yw, yw - yb)
        db = np.where(frontside, dyf - dyw, dyw - dyb)
        n = np.where(frontside, n, 2.0)
        u = np.abs(lx) / a
        v = (ly - yw) / b
        au, av = np.maximum(u, 1e-9), np.maximum(np.abs(v), 1e-9)
        rho = (au ** n + av ** n) ** (1.0 / n)
        r1 = np.maximum(rho, 1e-9) ** (1.0 - n)
        ru = r1 * au ** (n - 1.0)                    # d rho / d|u|
        rv = r1 * av ** (n - 1.0) * np.sign(v)       # d rho / dv
        gx = ru / a * np.sign(lx)
        gy = rv / b
        gz = ru * (-u * da / a) + rv * (-(dyw + v * db) / b)
        rho3 = np.sqrt(rho * rho + w * w)
        inv = 1.0 / np.maximum(rho3, 1e-9)
        gx, gy, gz = gx * rho * inv, gy * rho * inv, (gz * rho + w * dw) * inv
        g = np.maximum(np.sqrt(gx * gx + gy * gy + gz * gz), 1e-6)
        return (rho3 - 1.0) / g, gx / g, gy / g, gz / g

    def ev(self, X, Y, Z):
        o, hh = self.o, self.hh          # broadcastable inputs: the sections are computed per z only
        lx, ly, lz = ((np.asarray(A, np.float64) - c) / hh for A, c in zip((X, Y, Z), o))
        d, nx, ny, nz = self._field(lx, ly, lz)
        # Off the surface the first-order estimate falls short where the outline changes fast
        # (under the jaw it reads a third of the true distance, so anything offset from the skin,
        # a beard or a collar, bulges out there): step onto the surface twice along the gradient
        # and measure the way back.
        # (from the surface out: switching at a small distance put a step inside the band the
        # mesher reads, which showed as ripples along the voxel rows)
        m = (d > 0.0) & (d < 0.30)
        if m.any():
            P = np.stack([np.broadcast_to(A, d.shape)[m] for A in (lx, ly, lz)], axis=1)
            Q = P.copy()
            dq, N = d[m], np.stack([nx[m], ny[m], nz[m]], axis=1)
            for _ in range(2):
                Q = Q - N * dq[:, None]
                dq, qx, qy, qz = self._field(Q[:, 0], Q[:, 1], Q[:, 2])
                N = np.stack([qx, qy, qz], axis=1)
            d = np.array(d, np.float64, copy=True)
            d[m] = np.linalg.norm(P - Q, axis=1) + dq
        return (d * hh).astype(np.float32)


class Unit(S.Node):
    """A field divided by its gradient length, so a warped shape keeps true distances (the smooth
    unions and the material borders stay as wide as intended)."""

    def __init__(self, node, h):
        self.node, self.h = node, float(h)
        self.lo, self.hi = node.lo, node.hi

    def ev(self, X, Y, Z):
        X, Y, Z = (np.asarray(a, np.float64) for a in np.broadcast_arrays(X, Y, Z))
        f, h = self.node.ev, self.h
        d = np.asarray(f(X, Y, Z), np.float64)
        gx = np.asarray(f(X + h, Y, Z), np.float64) - np.asarray(f(X - h, Y, Z), np.float64)
        gy = np.asarray(f(X, Y + h, Z), np.float64) - np.asarray(f(X, Y - h, Z), np.float64)
        gz = np.asarray(f(X, Y, Z + h), np.float64) - np.asarray(f(X, Y, Z - h), np.float64)
        g = np.sqrt(gx * gx + gy * gy + gz * gz) / (2 * h)
        return (d / np.clip(g, 0.5, 4.0)).astype(np.float32)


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
        w = head.L((0.006 + 0.004 * flare) * (0.8 + 0.6 * f.liner) * (0.85 + 0.3 * u))    # a bold line, fuller outward
        out.append((S.FlatCone(a, b, w, w, up, 0.35), head.L(0.003)))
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
