"""Parametric stylized body: joint layout (rest A-pose) and labelled SDF
parts for the torso, neck, arms, legs and feet.

All lengths are fractions of H (the height to the top of the skull) unless
noted.  The character faces +Y, its right is +X.  Every SDF part carries a
skinning label (torso, neck, arm_l, leg_r, foot_l ...); skin.py turns those
into weights."""
import math
from dataclasses import dataclass, field

import numpy as np

from . import sdf as S


@dataclass
class BodyParams:
    H: float = 1.55
    head_ratio: float = 0.19      # head height / H, as the body's proportions were designed
    head_scale: float = 1.15      # toon heads: the head grows by this, the body under the chin shortens to keep H
    sh: float = 0.765             # shoulder joint height / H
    leg: float = 0.415            # crotch height / H
    knee: float = 0.240
    ankle: float = 0.045
    waist_z: float = 0.575
    chest_z: float = 0.680
    shoulder_w: float = 0.098     # shoulder joint half width
    hip_w: float = 0.050          # hip joint half width
    chest_w: float = 0.078        # ribcage half width
    chest_d: float = 0.060        # ribcage half depth
    waist_w: float = 0.068
    waist_d: float = 0.055
    pelvis_w: float = 0.080
    pelvis_d: float = 0.058
    belly: float = 0.0            # forward belly (fraction of H)
    bust: float = 0.0
    butt: float = 1.0
    pecs: float = 0.2
    traps: float = 1.0
    upper_len: float = 0.150
    fore_len: float = 0.128
    hand_len: float = 0.108
    arm_r: float = 0.028
    fore_r: float = 0.024
    wrist_r: float = 0.0150
    thigh_r: float = 0.052
    knee_r: float = 0.030
    calf_r: float = 0.033
    ankle_r: float = 0.019
    neck_r: float = 0.028
    neck_fwd: float = 0.010       # head forward of the spine
    foot_len: float = 0.150
    foot_w: float = 0.040
    arm_angle: float = 42.0       # degrees from vertical
    arm_fwd: float = 6.0          # degrees forward
    elbow_bend: float = 12.0
    stance: float = 0.008         # extra half distance between the ankles
    heel: float = 0.0             # heel height in metres (high heels)
    female: bool = False
    muscle: float = 0.0
    finger_r: float = 1.22
    knuckles: float = 1.0
    nails: str = ""               # nail material override (polish)


def _n(v):
    v = np.asarray(v, np.float64)
    return v / np.linalg.norm(v)


def frame_from(z_axis, x_hint):
    """Rotation matrix (columns x, y, z) with z along z_axis and x as close
    as possible to x_hint."""
    z = _n(z_axis)
    x = np.asarray(x_hint, np.float64)
    x = x - z * (x @ z)
    if np.linalg.norm(x) < 1e-6:
        x = np.array([1.0, 0, 0]) - z * z[0]
    x = _n(x)
    y = np.cross(z, x)
    return np.stack([x, y, z], axis=1)


def rot_about(axis, ang):
    a = _n(axis)
    c, s = math.cos(ang), math.sin(ang)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + s * K + (1 - c) * (K @ K)


class Part:
    __slots__ = ("node", "k", "label")

    def __init__(self, node, k, label):
        self.node, self.k, self.label = node, float(k), label


class Layout:
    """Joint positions, chains and SDF parts for one body."""

    def __init__(self, bp, face_eye_line=0.40):
        self.bp = bp
        H = self.H = bp.H
        self.hh = bp.head_ratio * bp.head_scale * H
        # the landmarks were designed for the unscaled head: the neck keeps its length and everything
        # from the shoulders down shortens into what is left (a shorter neck leaves no bare-skin seam)
        neck = (1.0 - bp.head_ratio) - bp.sh
        kb = (1.0 - bp.head_ratio * bp.head_scale - neck) / bp.sh
        self.parts = []
        self.j = {}            # named points
        self.chains = {}       # label -> (bones, joints, blend widths)
        lift = bp.heel * 0.92  # high heels lift the whole body
        self.lift = lift
        z = lambda f: f * kb * H + lift  # noqa: E731
        self.z_top = H + lift
        self.z_chin = self.z_top - self.hh
        self.z_sh = z(bp.sh)
        self.z_neck = self.z_sh + 0.016 * H
        self.z_chest = z(bp.chest_z)
        self.z_waist = z(bp.waist_z)
        self.z_crotch = z(bp.leg)
        self.z_hipj = self.z_crotch + 0.032 * H
        self.z_knee = z(bp.knee)
        self.z_ankle = bp.ankle * H + bp.heel * 0.92
        y_head = bp.neck_fwd * H
        self.head_origin = np.array([0.0, y_head, self.z_chin + self.hh * face_eye_line])
        self.neck_front = self.z_chin - self.z_sh
        if self.neck_front < 0.17 * self.hh:
            print("  WARNING short neck: %.3f m from shoulders to chin (head %.3f)" % (self.neck_front, self.hh))
        self._torso()
        self._arms()
        self._legs()

    def add(self, node, k, label):
        self.parts.append(Part(node, k * self.H if k < 1 else k, label))

    # ------------------------------------------------------------------
    def _torso(self):
        bp, H = self.bp, self.H
        E = lambda c, r, R=None: S.Ellipsoid(c, [x * H for x in r], R)  # noqa: E731
        zc, zw, zh, zs = self.z_chest, self.z_waist, self.z_hipj, self.z_sh
        fem = 1.0 if bp.female else 0.0
        self.add(E((0, -0.004 * H, zh + 0.012 * H), (bp.pelvis_w, bp.pelvis_d, 0.062)), 0.0, "torso")
        self.add(E((0, 0.004 * H, zw - 0.038 * H), (bp.waist_w * 1.06, bp.waist_d, 0.06)), 0.045, "torso")
        self.add(E((0, 0.0, zw), (bp.waist_w, bp.waist_d, 0.06)), 0.05, "torso")
        self.add(E((0, -0.004 * H, zc - 0.004 * H), (bp.chest_w, bp.chest_d, 0.098)), 0.05, "torso")
        self.add(E((0, -0.004 * H, zs - 0.03 * H), (bp.chest_w * 1.05, bp.chest_d * 0.92, 0.055)), 0.04, "torso")
        if bp.pecs > 0 and not bp.female:
            for sx in (-1, 1):
                self.add(E((sx * 0.046 * H, bp.chest_d * 0.50 * H, zc + 0.014 * H),
                           (0.050, 0.020 + 0.02 * bp.pecs, 0.038)), 0.03, "torso")
        if bp.bust > 0:
            for sx in (-1, 1):
                self.add(S.Sphere((sx * 0.040 * H, (bp.chest_d * 0.55 + 0.008) * H, zc + 0.002 * H), 0.040 * H * bp.bust),
                         0.022, "torso")
        if bp.belly > 0:
            b = bp.belly
            self.add(E((0, (bp.waist_d * 0.45 + b * 0.55) * H, zw - 0.03 * H),
                       (bp.waist_w * 0.92 + b * 0.35, bp.waist_d * 0.62 + b * 0.75, 0.072 + b * 0.35)), 0.05, "torso")
        for sx in (-1, 1):
            # shoulder blades
            self.add(E((sx * 0.048 * H, -bp.chest_d * 0.62 * H, zc + 0.03 * H), (0.048, 0.024, 0.058)), 0.04, "torso")
            # buttocks
            self.add(E((sx * 0.040 * H, -bp.pelvis_d * 0.50 * H, zh - 0.016 * H),
                       (0.050 * bp.butt + 0.006 * fem, 0.044 * bp.butt, 0.056)), 0.035, "torso")
            # flank / love handles for the female waist curve
            if bp.female:
                self.add(E((sx * (bp.pelvis_w - 0.012) * H, 0.0, zh + 0.03 * H), (0.03, 0.045, 0.05)), 0.04, "torso")
        # trapezius
        for sx in (-1, 1):
            a = (sx * 0.028 * H, -0.016 * H, self.z_neck - 0.018 * H)
            b = (sx * (bp.shoulder_w - 0.024) * H, -0.008 * H, zs + 0.002 * H)
            self.add(S.RoundCone(a, b, 0.021 * H * bp.traps ** 0.5, 0.021 * H), 0.03, "torso")
        # neck
        ho = self.head_origin
        nb = np.array([0, -0.008 * H, zs - 0.01 * H])
        nt = ho + self.hh * np.array([0.0, -0.06, -0.30])
        self.neck_a, self.neck_b = nb, nt
        self.add(S.RoundCone(nb, nt, bp.neck_r * H * 1.22, bp.neck_r * H), 0.035, "neck")
        self.j["neck_base"] = np.array([0, -0.010 * H, self.z_neck])
        self.j["neck_top"] = ho + self.hh * np.array([0.0, -0.10, -0.12])
        self.j["head_top"] = np.array([0, ho[1] - 0.04 * self.hh, self.z_top])
        self.j["hips"] = np.array([0, -0.004 * H, zh + 0.012 * H])
        self.j["spine"] = np.array([0, -0.008 * H, zw - 0.022 * H])
        self.j["chest"] = np.array([0, -0.012 * H, zc - 0.032 * H])
        self.j["upper_chest"] = np.array([0, -0.012 * H, zc + 0.022 * H])
        self.chains["torso"] = (["Hips", "Spine", "Chest", "UpperChest", "Neck"],
                                [self.z_crotch - 0.06 * H, self.j["spine"][2], self.j["chest"][2],
                                 self.j["upper_chest"][2], self.j["neck_base"][2], self.z_chin],
                                [0.035 * H, 0.04 * H, 0.04 * H, 0.03 * H])
        self.chains["neck"] = (["UpperChest", "Neck", "Head"],
                               [self.z_sh - 0.04 * H, self.j["neck_base"][2], self.j["neck_top"][2], self.z_top],
                               [0.012 * H, 0.025 * H])

    # ------------------------------------------------------------------
    def _arms(self):
        bp, H = self.bp, self.H
        a = math.radians(bp.arm_angle)
        f = math.radians(bp.arm_fwd)
        for side, sx in (("l", -1.0), ("r", 1.0)):
            S0 = np.array([sx * bp.shoulder_w * H, -0.006 * H, self.z_sh])
            d = _n((sx * math.sin(a), math.sin(f), -math.cos(a)))
            Ee = S0 + d * bp.upper_len * H
            # elbow bends forward about the axis perpendicular to d and Y
            axis = _n(np.cross(d, np.array([0, 1.0, 0])))
            d2 = rot_about(axis, -sx * math.radians(bp.elbow_bend) * 1.0) @ d
            if d2[1] < d[1]:
                d2 = rot_about(axis, sx * math.radians(bp.elbow_bend)) @ d
            W = Ee + d2 * bp.fore_len * H
            clav = np.array([sx * 0.018 * H, 0.012 * H, self.z_sh + 0.012 * H])
            self.j["clav_" + side] = clav
            self.j["shoulder_" + side] = S0
            self.j["elbow_" + side] = Ee
            self.j["wrist_" + side] = W
            self.j["arm_dir_" + side] = d
            self.j["fore_dir_" + side] = d2
            lab = "arm_" + side
            # deltoid cap
            self.add(S.Ellipsoid(S0 + np.array([sx * 0.012 * H, 0.0, -0.004 * H]),
                                 [(bp.arm_r * 1.10 + 0.004 * bp.muscle) * H, (bp.arm_r * 1.05 + 0.003 * bp.muscle) * H,
                                  (bp.arm_r * 1.02) * H]), 0.03, lab)
            self.add(S.RoundCone(S0, Ee, bp.arm_r * H, bp.arm_r * 0.80 * H), 0.03, lab)
            R = frame_from(d, (0, 1.0, 0))
            # biceps (front) and triceps (back)
            self.add(S.Ellipsoid(S0 + d * 0.50 * bp.upper_len * H + R[:, 0] * 0.30 * bp.arm_r * H,
                                 [bp.arm_r * (0.72 + 0.2 * bp.muscle) * H, bp.arm_r * 0.70 * H, 0.27 * bp.upper_len * H], R), 0.02, lab)
            self.add(S.Ellipsoid(S0 + d * 0.38 * bp.upper_len * H - R[:, 0] * 0.28 * bp.arm_r * H,
                                 [bp.arm_r * 0.72 * H, bp.arm_r * 0.74 * H, 0.30 * bp.upper_len * H], R), 0.02, lab)
            self.add(S.Sphere(Ee, bp.arm_r * 0.76 * H), 0.012, lab)
            self.add(S.RoundCone(Ee, W, bp.fore_r * H, bp.wrist_r * H), 0.02, lab)
            R2 = frame_from(d2, (0, 1.0, 0))
            self.add(S.Ellipsoid(Ee + d2 * 0.30 * bp.fore_len * H + R2[:, 1] * 0.1 * bp.fore_r * H,
                                 [bp.fore_r * 1.00 * H, bp.fore_r * 0.86 * H, 0.32 * bp.fore_len * H], R2), 0.02, lab)

    # ------------------------------------------------------------------
    def _legs(self):
        bp, H = self.bp, self.H
        for side, sx in (("l", -1.0), ("r", 1.0)):
            hipj = np.array([sx * bp.hip_w * H, 0.0, self.z_hipj])
            x_ankle = sx * (bp.hip_w + bp.stance) * H
            K = np.array([(hipj[0] + x_ankle) * 0.5, 0.006 * H, self.z_knee])
            A = np.array([x_ankle, -0.004 * H, self.z_ankle])
            fl = bp.foot_len * H
            if bp.heel > 0:
                # plantarflexed foot standing on the ball
                ball = np.array([x_ankle + sx * 0.004 * H, A[1] + fl * 0.50, 0.012 * H])
            else:
                ball = np.array([x_ankle + sx * 0.006 * H, A[1] + fl * 0.58, 0.012 * H])
            toe = ball + np.array([sx * 0.002 * H, fl * 0.26, 0.0])
            heelp = np.array([x_ankle, A[1] - fl * 0.18, (bp.heel * 0.92 + 0.02 * H) if bp.heel > 0 else 0.022 * H])
            self.j["hipj_" + side] = hipj
            self.j["knee_" + side] = K
            self.j["ankle_" + side] = A
            self.j["ball_" + side] = ball
            self.j["toe_" + side] = toe
            self.j["heel_" + side] = heelp
            lab = "leg_" + side
            d = _n(K - hipj)
            R = frame_from(d, (0, 1.0, 0))
            self.add(S.RoundCone(hipj + np.array([0, 0, 0.01 * H]), K, bp.thigh_r * H, bp.knee_r * 1.06 * H), 0.045, lab)
            self.add(S.Ellipsoid(hipj + d * 0.40 * (self.z_hipj - self.z_knee) + R[:, 0] * 0.0,
                                 [bp.thigh_r * 0.95 * H, bp.thigh_r * 0.92 * H, 0.33 * (self.z_hipj - self.z_knee)], R), 0.03, lab)
            # inner thigh softness
            self.add(S.Ellipsoid(hipj + d * 0.32 * (self.z_hipj - self.z_knee) - np.array([sx * 0.25 * bp.thigh_r * H, 0, 0]),
                                 [bp.thigh_r * 0.70 * H, bp.thigh_r * 0.75 * H, 0.25 * (self.z_hipj - self.z_knee)], R), 0.03, lab)
            self.add(S.Sphere(K + np.array([0, 0.004 * H, 0]), bp.knee_r * H), 0.015, lab)
            self.add(S.Ellipsoid(K + np.array([0, bp.knee_r * 0.70 * H, 0.004 * H]), [bp.knee_r * 0.62 * H, bp.knee_r * 0.45 * H, bp.knee_r * 0.70 * H]), 0.012, lab)
            d2 = _n(A - K)
            R2 = frame_from(d2, (0, 1.0, 0))
            self.add(S.RoundCone(K, A, bp.calf_r * 0.88 * H, bp.ankle_r * H), 0.02, lab)
            shin = np.linalg.norm(A - K)
            self.add(S.Ellipsoid(K + d2 * 0.30 * shin - R2[:, 0] * 0.0 + np.array([0, -0.32 * bp.calf_r * H, 0]),
                                 [bp.calf_r * 0.92 * H, bp.calf_r * 0.86 * H, 0.26 * shin], R2), 0.02, lab)
            # foot
            flab = "foot_" + side
            fd = _n(ball - heelp)
            Rf = frame_from(fd, (0, 0, 1.0))
            mid = (heelp + ball) * 0.5 + np.array([0, 0, 0.010 * H])
            self.add(S.Ellipsoid(mid + fd * 0.006 * H, [0.020 * H, bp.foot_w * H * 0.62, np.linalg.norm(ball - heelp) * 0.50], Rf), 0.016, flab)
            self.add(S.Sphere(heelp + np.array([0, 0.016 * H, 0.004 * H]), 0.017 * H), 0.016, flab)
            Rt = frame_from(fd, (0, 0, 1.0))
            self.add(S.Ellipsoid(ball + fd * 0.010 * H + np.array([0, 0, 0.002 * H]),
                                 [0.013 * H, bp.foot_w * 0.66 * H, 0.028 * H], Rt), 0.014, flab)
            self.add(S.Sphere(A, bp.ankle_r * 1.02 * H), 0.02, flab)
            self.chains[lab] = (["%sUpperLeg" % _S(side), "%sLowerLeg" % _S(side), "%sFoot" % _S(side)],
                                [hipj + np.array([0, 0, 0.06 * H]), K, A, ball], [0.03 * H, 0.025 * H])
            self.chains[flab] = (["%sLowerLeg" % _S(side), "%sFoot" % _S(side), "%sToes" % _S(side)],
                                 [A + np.array([0, 0, 0.05 * H]), A, ball, toe], [0.012 * H, 0.012 * H])

    # ------------------------------------------------------------------
    def arm_chain(self, side, mcp):
        s = _S(side)
        H = self.H
        self.chains["arm_" + side] = ([s + "Shoulder", s + "UpperArm", s + "LowerArm", s + "Hand"],
                                      [self.j["clav_" + side], self.j["shoulder_" + side], self.j["elbow_" + side],
                                       self.j["wrist_" + side], mcp],
                                      [0.035 * H, 0.022 * H, 0.012 * H])

    def nodes(self, labels=None, exclude=()):
        items = [(p.node, p.k) for p in self.parts
                 if (labels is None or p.label in labels) and p.label not in exclude]
        return items


def _S(side):
    return "Left" if side == "l" else "Right"
