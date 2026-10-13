"""Face shape keys (ARKit-style names, ASSET_SPEC.md) as displacement
fields over the joined character mesh.

Lids move along their eye spheres (elevation remap in the eye frame, so a
blink never cuts through the eyeball), the jaw rotates about its hinge
below the mouth slit, the rest are smooth falloff fields around face
landmarks.  Part tags (character.PART) decide which vertices a key moves."""
import math

import numpy as np

from . import head as HD
from . import util as U

HERO_KEYS = ["eyeBlinkLeft", "eyeBlinkRight", "jawOpen", "mouthSmile", "mouthFrown", "mouthPucker",
             "browInnerUp", "browDown", "eyeWide", "cheekPuff"]
CROWD_KEYS = ["eyeBlinkLeft", "eyeBlinkRight", "jawOpen", "mouthSmile", "mouthFrown"]

T_SKIN, T_EYE, T_CORNEA, T_BROW, T_LASH, T_TUP, T_TLOW, T_TONGUE, T_HAIR, T_HAT, T_CLOTH, T_SHOE, T_ACC, T_BEARD = range(14)


def _gauss(d, r):
    return np.exp(-(d / r) ** 2)


class Fields:
    def __init__(self, Hh, V, tags):
        self.H = Hh
        self.V = np.asarray(V, np.float64)
        self.tags = tags
        self.hh = Hh.hh
        self.o = Hh.o
        self.q = (self.V - self.o) / self.hh          # head-local
        f = Hh.fp
        self.f = f
        # only the head region can move
        self.near_head = self.V[:, 2] > (Hh.o[2] - 0.62 * self.hh)
        self.face_mask = np.isin(tags, [T_SKIN, T_BEARD]) & self.near_head

    # ---- lids -----------------------------------------------------------
    def lid(self, side, d_up_deg, d_low_deg, close=False, wide=False):
        """Displacement moving the lids of one eye.  close=True ignores the
        degree args and closes the eye fully (meeting line)."""
        lid = self.H.lids[side]
        q = lid.to_local(self.V)
        r = np.linalg.norm(q, axis=1) + 1e-12
        az = np.arctan2(q[:, 0], q[:, 1])
        el = np.arcsin(np.clip(q[:, 2] / r, -1, 1))
        azc = np.clip(az, -lid.corner, lid.corner)
        phu = HD.margin_elev(lid, azc, True)
        phl = HD.margin_elev(lid, azc, False)
        mid = (phu + phl) * 0.5
        if close:
            meet = phl + 0.30 * (phu - phl)
            du = -(phu - meet) - math.radians(2.0)
            dl = (meet - phl) + math.radians(0.5)
        else:
            du = np.full_like(az, math.radians(d_up_deg))
            dl = np.full_like(az, math.radians(d_low_deg))
        rin = lid.r
        # radial falloff: lids and the skin right around the eye
        wr = 1.0 - U.smoothstep(rin + lid.t + 0.025 * self.hh, rin + lid.t + 0.075 * self.hh, r)
        wr = wr * U.smoothstep(rin * 0.5, rin * 0.9, r)
        # azimuth falloff past the corners
        wa = 1.0 - U.smoothstep(lid.corner * 0.92, lid.corner + math.radians(22), np.abs(az))
        if close:
            wa = wa * (1.0 - U.smoothstep(lid.corner * 0.75, lid.corner * 1.02, np.abs(az))) + \
                wa * U.smoothstep(lid.corner * 0.75, lid.corner * 1.02, np.abs(az)) * 0.35
        wa = wa * (q[:, 1] > -0.2 * rin)
        upper = el > mid
        # elevation falloff away from the margins
        wu = 1.0 - U.smoothstep(phu + math.radians(4), phu + math.radians(62), el)
        wl = 1.0 - U.smoothstep(-(phl - math.radians(4)), -(phl - math.radians(55)), -el)
        new_el = el.copy()
        new_el = np.where(upper, el + du * wu * wr * wa, el + dl * wl * wr * wa)
        if close:
            # never cross the meeting line
            new_el = np.where(upper, np.maximum(new_el, meet - math.radians(1.5) - 0.0 * new_el), np.minimum(new_el, meet + math.radians(0.5)))
            new_el = np.where(upper & (wu * wr * wa < 0.02), el, new_el)
            new_el = np.where(~upper & (wl * wr * wa < 0.02), el, new_el)
        cr = np.cos(new_el)
        qn = np.stack([np.sin(az) * cr, np.cos(az) * cr, np.sin(new_el)], axis=1) * r[:, None]
        P = lid.from_local(qn)
        D = P - self.V
        m = np.isin(self.tags, [T_SKIN, T_LASH]) & self.near_head
        D[~m] = 0.0
        return D

    # ---- jaw ------------------------------------------------------------
    def jaw_weight(self):
        f, q = self.f, self.q
        lx, ly, lz = q[:, 0], q[:, 1], q[:, 2]
        mz = f.mouth_z
        bend = f.mouth_curve * 2.0
        s = lz - (mz + bend * lx * lx)
        cx = 0.105 * f.mouth_w
        width = 0.006 + 0.9 * np.maximum(np.abs(lx) - cx * 0.85, 0.0)
        w = U.smoothstep(width, -width, s)
        # fade toward the ears and back of the head
        w = w * U.smoothstep(-0.22, -0.02, ly)
        # neck below the chin stays (stretch)
        chin = -f.eye_line
        throat = U.smoothstep(chin - 0.14, chin + 0.03, lz)
        w = w * np.where(ly < 0.18, throat, U.smoothstep(chin - 0.20, chin - 0.02, lz))
        # outer cheeks move less
        w = w * (1.0 - 0.6 * U.smoothstep(0.20, 0.36, np.abs(lx)))
        return w

    def jaw(self, deg=19.0):
        w = self.jaw_weight()
        piv = self.H.lm["jaw_pivot"]
        a = math.radians(deg)
        tags = self.tags
        w = np.where(tags == T_TLOW, 1.0, w)
        w = np.where(tags == T_TONGUE, 0.55, w)
        w = np.where(np.isin(tags, [T_TUP, T_EYE, T_CORNEA, T_BROW, T_LASH, T_HAIR, T_HAT]), 0.0, w)
        w = np.where(np.isin(tags, [T_SKIN, T_BEARD, T_TLOW, T_TONGUE]) & self.near_head, w, 0.0)
        ang = -a * w
        p = self.V - piv
        c, s_ = np.cos(ang), np.sin(ang)
        y2 = p[:, 1] * c - p[:, 2] * s_
        z2 = p[:, 1] * s_ + p[:, 2] * c
        D = np.zeros_like(self.V)
        D[:, 1] = y2 - p[:, 1]
        D[:, 2] = z2 - p[:, 2]
        # the lower lip drops a little more than the rigid rotation
        lipw = _gauss(np.linalg.norm(self.V - (self.H.lm["mouth"] + np.array([0, 0, -0.03 * self.hh])), axis=1), 0.05 * self.hh)
        D[:, 2] -= 0.010 * self.hh * lipw * w
        return D

    # ---- mouth ----------------------------------------------------------
    def _corner_field(self, dvec, radius=0.10, center_falloff=True):
        D = np.zeros_like(self.V)
        for sx, key in ((-1, "mouth_corner_l"), (1, "mouth_corner_r")):
            c = self.H.lm[key]
            d = np.linalg.norm(self.V - c, axis=1)
            w = _gauss(d, radius * self.hh)
            v = np.array([dvec[0] * sx, dvec[1], dvec[2]]) * self.hh
            D += w[:, None] * v
        return D

    def smile(self):
        q = self.q
        D = self._corner_field((0.026, -0.022, 0.050), 0.10)
        # cheeks lift and fill
        for sx in (-1, 1):
            c = self.H.P(sx * 0.19, 0.30, -0.15)
            w = _gauss(np.linalg.norm(self.V - c, axis=1), 0.10 * self.hh)
            D += w[:, None] * np.array([sx * 0.006, 0.010, 0.020]) * self.hh
        # upper lip rises a touch in the middle, lower lip widens
        m = self.H.lm["mouth"]
        w = _gauss(np.linalg.norm(self.V - m, axis=1), 0.07 * self.hh)
        D[:, 2] += w * 0.006 * self.hh * np.sign(q[:, 2] - self.f.mouth_z)
        D = self._mask(D, beard=True)
        # squint: lower lids up
        D += self.lid("l", 0.0, 4.0) + self.lid("r", 0.0, 4.0)
        return D

    def frown(self):
        D = self._corner_field((0.010, -0.004, -0.030), 0.090)
        m = self.H.lm["mouth"]
        w = _gauss(np.linalg.norm(self.V - (m + np.array([0, 0, -0.035 * self.hh])), axis=1), 0.05 * self.hh)
        D += w[:, None] * np.array([0, 0.008, 0.010]) * self.hh
        chin = self.H.lm["chin"]
        w = _gauss(np.linalg.norm(self.V - (chin + np.array([0, 0.0, 0.03 * self.hh])), axis=1), 0.06 * self.hh)
        D += w[:, None] * np.array([0, 0.004, 0.010]) * self.hh
        return self._mask(D, beard=True)

    def pucker(self):
        m = self.H.lm["mouth"]
        d = np.linalg.norm((self.V - m) * np.array([1.0, 1.4, 1.2]), axis=1)
        w = _gauss(d, 0.085 * self.hh)
        D = np.zeros_like(self.V)
        D[:, 0] = -(self.V[:, 0] - m[0]) * 0.38 * w
        D[:, 1] = 0.035 * self.hh * w
        D[:, 2] = -(self.V[:, 2] - m[2]) * 0.15 * w
        for sx in (-1, 1):
            c = self.H.P(sx * 0.19, 0.27, -0.17)
            w2 = _gauss(np.linalg.norm(self.V - c, axis=1), 0.07 * self.hh)
            D += w2[:, None] * np.array([-sx * 0.008, -0.004, 0.0]) * self.hh
        return self._mask(D, beard=True)

    def cheek_puff(self):
        D = np.zeros_like(self.V)
        for sx in (-1, 1):
            c = self.H.P(sx * 0.17, 0.25, -0.20)
            p = self.V - c
            w = _gauss(np.linalg.norm(p, axis=1), 0.11 * self.hh)
            out = np.array([sx * 0.8, 0.5, -0.1])
            out /= np.linalg.norm(out)
            D += w[:, None] * out * 0.030 * self.hh
        m = self.H.lm["mouth"]
        w = _gauss(np.linalg.norm(self.V - m, axis=1), 0.06 * self.hh)
        D[:, 1] += w * 0.012 * self.hh
        return self._mask(D, beard=True)

    # ---- brows ----------------------------------------------------------
    def brow(self, inner_up=0.0, down=0.0):
        q = self.q
        D = np.zeros_like(self.V)
        f = self.f
        for sx in (-1, 1):
            # inner end of the brow
            ci = self.H.P(sx * 0.07, 0.45, f.eye_r + 0.06 + f.brow_z)
            co = self.H.P(sx * 0.25, 0.38, f.eye_r + 0.04 + f.brow_z)
            wi = _gauss(np.linalg.norm((self.V - ci) * np.array([1.0, 0.7, 1.0]), axis=1), 0.085 * self.hh)
            wo = _gauss(np.linalg.norm((self.V - co) * np.array([1.0, 0.7, 1.0]), axis=1), 0.085 * self.hh)
            D[:, 2] += (wi * 0.058 + wo * 0.004) * inner_up * self.hh
            D[:, 0] += wi * (-sx * 0.006) * inner_up * self.hh
            D[:, 2] += (wi * -0.044 + wo * -0.008) * down * self.hh
            D[:, 0] += wi * (-sx * 0.022) * down * self.hh
            D[:, 1] += wi * 0.010 * down * self.hh
        # keep the eyes and below untouched
        below_eyes = U.smoothstep(0.04, f.eye_r * 0.9, q[:, 2])
        D *= below_eyes[:, None]
        m = np.isin(self.tags, [T_SKIN, T_BROW, T_LASH]) & self.near_head
        D[~m] = 0
        # brows also push the upper lids
        if down > 0:
            D += self.lid("l", -6.0 * down, 0.0) + self.lid("r", -6.0 * down, 0.0)
        return D

    def _mask(self, D, beard=False):
        tags = [T_SKIN] + ([T_BEARD] if beard else [])
        m = np.isin(self.tags, tags) & self.near_head
        D[~m] = 0
        return D


def compute(Hh, V, tags, keys):
    F = Fields(Hh, V, tags)
    out = {}
    for k in keys:
        if k == "eyeBlinkLeft":
            out[k] = F.lid("l", 0, 0, close=True)
        elif k == "eyeBlinkRight":
            out[k] = F.lid("r", 0, 0, close=True)
        elif k == "eyeWide":
            out[k] = F.lid("l", 9.0, -4.0) + F.lid("r", 9.0, -4.0)
        elif k == "jawOpen":
            out[k] = F.jaw()
        elif k == "mouthSmile":
            out[k] = F.smile()
        elif k == "mouthFrown":
            out[k] = F.frown()
        elif k == "mouthPucker":
            out[k] = F.pucker()
        elif k == "cheekPuff":
            out[k] = F.cheek_puff()
        elif k == "browInnerUp":
            out[k] = F.brow(inner_up=1.0)
        elif k == "browDown":
            out[k] = F.brow(down=1.0)
    return out


def add_shape_keys(obj, Hh, tags, keys):
    V = U.mesh_verts(obj).astype(np.float64)
    disp = compute(Hh, V, tags, keys)
    if obj.data.shape_keys is None:
        obj.shape_key_add(name="Basis", from_mix=False)
    for k in keys:
        sk = obj.shape_key_add(name=k, from_mix=False)
        sk.data.foreach_set("co", (V + disp[k]).astype(np.float32).ravel())
        sk.slider_min = 0.0
        sk.slider_max = 1.0
    return disp


EXPRESSIONS = {
    "neutral": {},
    "smile": {"mouthSmile": 1.0, "jawOpen": 0.10, "browInnerUp": 0.2},
    "shock": {"jawOpen": 0.75, "eyeWide": 1.0, "browInnerUp": 0.9, "mouthPucker": 0.25},
    "anger": {"browDown": 1.0, "mouthFrown": 0.75, "jawOpen": 0.12, "eyeWide": 0.2},
    "sad": {"browInnerUp": 1.0, "mouthFrown": 0.9, "eyeBlinkLeft": 0.3, "eyeBlinkRight": 0.3},
    "talk": {"jawOpen": 0.38, "mouthSmile": 0.3, "mouthPucker": 0.15, "browInnerUp": 0.25},
}


def set_expression(obj, name):
    sks = obj.data.shape_keys
    if sks is None:
        return
    vals = EXPRESSIONS.get(name, {})
    for kb in sks.key_blocks[1:]:
        kb.value = vals.get(kb.name, 0.0)
