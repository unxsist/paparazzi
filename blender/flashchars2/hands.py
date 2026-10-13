"""Five-finger stylized hands as SDF parts.

Canonical hand frame (units of hand length Lh): +z from the wrist to the
fingertips, +x the palm normal (palmar side), +y the thumb side.  The right
hand frame comes from the forearm direction; the left hand is its mirror.
The relaxed rest curl matches a hand hanging by the thigh."""
import math

import numpy as np

from . import sdf as S
from .body import Part, frame_from, rot_about, _n, _S

# finger: (mcp (x, y, z), spread deg, lengths, radii mcp/pip/dip/tip, rest curl deg)
FINGER_DEF = {
    "Index": ((0.000, 0.132, 0.445), 6.0, (0.215, 0.140, 0.112), (0.060, 0.054, 0.048, 0.042), (8, 14, 8)),
    "Middle": ((0.000, 0.044, 0.455), 0.0, (0.232, 0.155, 0.118), (0.062, 0.056, 0.050, 0.043), (11, 17, 9)),
    "Ring": ((0.004, -0.044, 0.443), -6.0, (0.220, 0.146, 0.112), (0.058, 0.052, 0.046, 0.040), (13, 20, 10)),
    "Little": ((0.012, -0.124, 0.418), -13.0, (0.168, 0.110, 0.098), (0.050, 0.045, 0.040, 0.035), (16, 24, 13)),
}


class Hand:
    def __init__(self, layout, side, curl=1.0):
        self.layout = layout
        self.side = side
        bp, H = layout.bp, layout.H
        self.Lh = Lh = bp.hand_len * H
        sx = -1.0 if side == "l" else 1.0
        # right-hand frame then mirror for the left
        Wr = layout.j["wrist_r"]
        dr = layout.j["fore_dir_r"]
        # the hand continues the forearm, bending a touch toward the palm
        Rr = frame_from(dr, (-1.0, -0.20, 0.0))
        Rr = Rr @ _roty(math.radians(6))
        if side == "l":
            M = np.diag([-1.0, 1.0, 1.0])
            self.R = M @ Rr
            self.W = M @ Wr
        else:
            self.R = Rr
            self.W = Wr
        self.parts = []
        self.joints = {}
        self.chains = {}
        self.nail_nodes = []
        fr = bp.finger_r
        lab_hand = "hand_" + side
        s = _S(side)

        def P(c):
            return self.W + self.R @ (np.asarray(c, np.float64) * Lh)

        def D(v):
            return self.R @ _n(v)

        def add(node, k, lab):
            self.parts.append(Part(node, k * Lh, lab))

        # wrist (elliptic, matches the forearm cone near the cut) and palm
        self.wrist = S.FlatCone(P((0, 0, -0.17)), P((0, 0, 0.05)), 0.140 * Lh, 0.142 * Lh, D((1, 0, 0)), 0.74)
        add(self.wrist, 0.03, lab_hand)
        Rp = self.R
        add(S.Ellipsoid(P((0.004, -0.004, 0.25)), [0.088 * Lh, 0.205 * Lh, 0.215 * Lh], Rp), 0.05, lab_hand)
        add(S.RoundCone(P((-0.006, 0.135, 0.418)), P((0.0, -0.118, 0.395)), 0.066 * Lh * fr, 0.058 * Lh * fr), 0.04, lab_hand)
        add(S.Ellipsoid(P((0.050, 0.105, 0.175)), [0.072 * Lh, 0.098 * Lh, 0.150 * Lh], Rp), 0.05, lab_hand)      # thenar
        add(S.Ellipsoid(P((0.040, -0.140, 0.225)), [0.052 * Lh, 0.072 * Lh, 0.165 * Lh], Rp), 0.05, lab_hand)    # hypothenar
        self.joints["mcp_Middle"] = P(FINGER_DEF["Middle"][0])

        # fingers
        for fname, (mcp, spread, lens, rads, rest) in FINGER_DEF.items():
            lab = "finger_%s_%s" % (side, fname)
            p = np.asarray(mcp, np.float64)
            d = _roty(0) @ _rotx(-math.radians(spread)) @ np.array([0, 0, 1.0])
            pts = [p.copy()]
            dirs = []
            for i, L in enumerate(lens):
                d = _roty(math.radians(rest[i] * curl)) @ d if i == 0 else _rot_toward_palm(d, math.radians(rest[i] * curl))
                dirs.append(d.copy())
                p = p + d * L
                pts.append(p.copy())
            W = [P(q) for q in pts]
            r = [x * Lh * fr for x in rads]
            for i in range(3):
                add(S.RoundCone(W[i], W[i + 1], r[i], r[i + 1]), 0.012 if i else 0.05, lab)
                seg = W[i + 1] - W[i]
                Rs = frame_from(seg, self.R[:, 0])          # x = palmar
                # pad on the palm side
                add(S.Ellipsoid((W[i] + W[i + 1]) * 0.5 + Rs[:, 0] * r[i] * 0.30,
                                [r[i] * 0.66, r[i] * 0.86, np.linalg.norm(seg) * 0.40], Rs), 0.02, lab)
                # knuckle bump on the back
                if bp.knuckles > 0:
                    add(S.Sphere(W[i] - Rs[:, 0] * r[i] * 0.34, r[i] * 0.70 * (0.9 + 0.1 * bp.knuckles)), 0.016, lab)
            # nail
            seg = W[3] - W[2]
            Rs = frame_from(seg, self.R[:, 0])
            nail = S.Ellipsoid(W[2] + seg * 0.62 - Rs[:, 0] * r[3] * 0.80,
                               [r[3] * 0.26, r[3] * 0.74, np.linalg.norm(seg) * 0.40], Rs)
            add(nail, 0.004, lab)
            self.nail_nodes.append(nail)
            tip = W[3]
            segs = ("Proximal", "Intermediate", "Distal")
            for i, sg in enumerate(segs):
                self.joints[s + fname + sg] = (W[i], W[i + 1])
            self.chains[lab] = ([s + "Hand"] + [s + fname + sg for sg in segs],
                                [P((0, 0, 0.25)), W[0], W[1], W[2], tip],
                                [0.07 * Lh, 0.03 * Lh, 0.025 * Lh])

        # thumb
        lab = "finger_%s_Thumb" % side
        cmc = np.array([0.020, 0.135, 0.085])
        dm = _n((0.50, 0.58, 0.64))
        dp = _n(dm + np.array([0.26, -0.12, 0.30]) * curl)
        dd = _n(dp + np.array([0.20, -0.06, 0.12]) * curl)
        lens = (0.215, 0.170, 0.140)
        rads = (0.088, 0.074, 0.066, 0.056)
        pts = [cmc, cmc + dm * lens[0]]
        pts.append(pts[1] + dp * lens[1])
        pts.append(pts[2] + dd * lens[2])
        W = [P(q) for q in pts]
        r = [x * Lh * fr for x in rads]
        for i in range(3):
            add(S.RoundCone(W[i], W[i + 1], r[i], r[i + 1]), 0.05 if i == 0 else 0.012, lab)
            seg = W[i + 1] - W[i]
            Rs = frame_from(seg, self.R @ _n((0.6, -0.8, 0.0)))
            add(S.Ellipsoid((W[i] + W[i + 1]) * 0.5 + Rs[:, 0] * r[i] * 0.28,
                            [r[i] * 0.66, r[i] * 0.88, np.linalg.norm(seg) * 0.42], Rs), 0.02, lab)
            if i > 0 and bp.knuckles > 0:
                add(S.Sphere(W[i] - Rs[:, 0] * r[i] * 0.32, r[i] * 0.70), 0.016, lab)
        seg = W[3] - W[2]
        Rs = frame_from(seg, self.R @ _n((0.6, -0.8, 0.0)))
        nail = S.Ellipsoid(W[2] + seg * 0.62 - Rs[:, 0] * r[3] * 0.80, [r[3] * 0.26, r[3] * 0.76, np.linalg.norm(seg) * 0.40], Rs)
        add(nail, 0.004, lab)
        self.nail_nodes.append(nail)
        for i, sg in enumerate(("Metacarpal", "Proximal", "Distal")):
            self.joints[s + "Thumb" + sg] = (W[i], W[i + 1])
        self.chains[lab] = ([s + "Hand", s + "ThumbMetacarpal", s + "ThumbProximal", s + "ThumbDistal"],
                            [P((0, 0.04, 0.0)), W[0], W[1], W[2], W[3]],
                            [0.06 * Lh, 0.035 * Lh, 0.025 * Lh])
        self.chains[lab_hand] = ([_S(side) + "LowerArm", _S(side) + "Hand"],
                                 [self.W - self.R[:, 2] * 0.5 * Lh, self.W, P((0, 0, 0.45))],
                                 [0.05 * Lh])
        # stitch plane on the forearm, just above the wrist
        self.cut_point = P((0, 0, -0.075))
        self.cut_normal = self.R[:, 2].copy()          # points toward the hand
        self.palm = P((0.10, 0.0, 0.28))
        self.palm_normal = self.R[:, 0].copy()

    def bounds(self):
        lo = np.min([p.node.lo for p in self.parts], axis=0)
        hi = np.max([p.node.hi for p in self.parts], axis=0)
        return lo, hi


def _rotx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def _roty(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def _rot_toward_palm(d, a):
    """Rotate direction d toward +x (palm) by angle a in its own bending plane."""
    axis = np.cross(d, np.array([1.0, 0, 0]))
    if np.linalg.norm(axis) < 1e-6:
        return d
    return rot_about(axis, a) @ d
