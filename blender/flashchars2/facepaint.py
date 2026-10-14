"""Painted cartoon faces (the "painted" face style, the default): the eyes, brows and mouth are
not modelled or cut into the mesh, the game draws them on the skin so they animate
(godot/assets/shaders/face_paint.gdshaderinc, animated by godot/src/Npc/Face.cs).

The build gives every skin vertex its head-local face coordinates (UV map "face": x across the
face, z up it, in head units with the eye line at 0; UV map "face_mask": x how far the vertex is
in front of the face's back, negative on the back of the head) and stores the character's
shapes as the shader's fp_ uniforms on the mesh object (glTF extras "face_paint").

`draw` is the shader's drawing in numpy, for the Blender previews (a texture on the skin):
keep the two the same."""
import math

import numpy as np

from . import util as U

FRONT_Y = 0.15          # head-local y behind which nothing is painted (the back of the head)

# the shader's fd_ uniforms by name (Face.cs drives the same values in the game)
STATE_KEYS = ("blink_l", "blink_r", "gaze_x", "gaze_y", "happy", "wide", "angry", "sad",
              "open", "smile", "round", "asym", "raise_l", "raise_r")

# the preview expressions (the game's are in Face.cs)
EXPRESSIONS = {
    "neutral": {},
    "smile": {"smile": 0.85, "happy": 0.35, "open": 0.08, "raise_l": 0.15, "raise_r": 0.15},
    "cheer": {"smile": 1.0, "happy": 1.0, "open": 0.75, "raise_l": 0.5, "raise_r": 0.5},
    "shock": {"wide": 1.0, "open": 0.85, "round": 0.85, "smile": -0.2, "raise_l": 0.9, "raise_r": 0.9},
    "anger": {"angry": 1.0, "smile": -0.7, "open": 0.22},
    "sad": {"sad": 1.0, "smile": -0.85, "blink_l": 0.15, "blink_r": 0.15, "gaze_y": -0.12},
    "talk": {"open": 0.4, "smile": 0.1, "round": 0.2, "raise_l": 0.15, "raise_r": 0.15},
    "blink": {"blink_l": 1.0, "blink_r": 1.0},
    "smug": {"smile": 0.5, "asym": 0.35, "blink_l": 0.3, "blink_r": 0.3, "raise_l": 0.15, "raise_r": 0.35, "gaze_x": 0.2},
    "kiss": {"round": 1.0, "open": 0.3, "blink_l": 1.0, "blink_r": 1.0},
}


def _hex(h):
    return [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]


def brow_hex(fp):
    name = fp.brow_colour
    k = name.replace("hair_", "", 1)
    return U.HAIR_COLOURS.get("brow_" + k, U.HAIR_COLOURS.get(k, "45291A"))


def params(fp):
    """The character's fp_ uniforms (colours as sRGB, the shader's source_color decodes them)."""
    lip = U.material_spec("skin_lipstick_" + fp.lipstick)[0] if fp.lipstick else "000000"
    return {
        "fp_eye": [fp.eye_x, fp.eye_r, math.radians(fp.lid_tilt), 0.66 * min(max(fp.iris_size / 0.47, 0.85), 1.2)],
        "fp_eye2": [0.78, 0.86, 0.085 + 0.035 * fp.liner, fp.lashes],
        "fp_iris": _hex(U.IRIS_COLOURS.get(fp.iris, "9C6A38")),
        "fp_lash": _hex(U.HAIR_COLOURS["lash"]),
        "fp_brow": [0.045 * fp.brow_gap, 0.24 * fp.brow_len, fp.eye_r + 0.045 + fp.brow_z, fp.brow_thick],
        "fp_brow2": [fp.brow_arch, fp.brow_tilt, 0.0, 0.0],
        "fp_brow_col": _hex(brow_hex(fp)),
        "fp_mouth": [fp.mouth_z, 0.090 * fp.mouth_w, 0.18 * fp.mouth_curve, 0.0055],
        "fp_lips": [1.0 if fp.lipstick else 0.0, fp.lip_up, fp.lip_low, 0.0],
        "fp_lip_col": _hex(lip),
    }


def face_uvs(obj, Hh):
    """UV maps "face" and "face_mask" from the rest positions (head-local, head units)."""
    me = obj.data
    for uv in list(me.uv_layers):
        me.uv_layers.remove(uv)
    V = U.mesh_verts(obj).astype(np.float64)
    q = (V - Hh.o) / Hh.hh
    li = np.zeros(len(me.loops), np.int64)
    me.loops.foreach_get("vertex_index", li)
    face = me.uv_layers.new(name="face")
    face.data.foreach_set("uv", np.stack([q[li, 0], q[li, 2]], axis=1).astype(np.float32).ravel())
    mask = me.uv_layers.new(name="face_mask")
    mask.data.foreach_set("uv", np.stack([q[li, 1] - FRONT_Y, np.zeros(len(li))], axis=1).astype(np.float32).ravel())
    me.uv_layers.active = face


# ---------------------------------------------------------------------------
# the drawing (face_paint.gdshaderinc in numpy; X, Z grids of face coordinates)
# ---------------------------------------------------------------------------
def _lin(c):
    c = np.asarray(c, np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _cov(d):
    gy, gx = np.gradient(d)
    return np.clip(0.5 - d / np.maximum(np.abs(gx) + np.abs(gy), 1e-9), 0.0, 1.0)


def _ellipse(qx, qy, a, bt, bb):
    b = np.where(qy > 0, bt, bb)
    k0 = np.sqrt((qx / a) ** 2 + (qy / b) ** 2)
    k1 = np.sqrt((qx / (a * a)) ** 2 + (qy / (b * b)) ** 2)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)


def _smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _mix(a, b, t):
    return a + (b - a) * t


class _Canvas:
    def __init__(self, shape):
        self.rgb = np.zeros(shape + (3,))
        self.a = np.zeros(shape)
        self.rough = np.zeros(shape)
        self.glow = np.zeros(shape)

    def over(self, c, k, r):
        c = np.asarray(c, np.float64)
        if c.ndim == 1:
            c = c[None, None, :]
        self.rgb = c * k[..., None] + self.rgb * (1 - k[..., None])
        self.a = k + self.a * (1 - k)
        self.rough = r * k + self.rough * (1 - k)


def _lids(s, bt, bb, blink, st):
    c = np.sqrt(np.maximum(1 - s * s, 0.0))
    up = (bt * c - st["angry"] * bt * (0.62 * (0.5 - 0.5 * s) + 0.12)
          - st["sad"] * bt * (0.50 * (0.5 + 0.5 * s) + 0.10))
    shut = -0.32 * bb * c
    arc = 0.42 * bt * c
    lo = -bb * c
    up = _mix(_mix(up, shut, blink), arc, st["happy"])
    lo = _mix(_mix(lo, shut, blink), arc, st["happy"])
    return up, lo


def _eye(X, Z, sx, blink, P, st, cv):
    ex, er, tilt, irr = P["fp_eye"]
    wide = st["wide"]
    sc = 1 + 0.14 * wide
    a, bt, bb = er * sc, er * P["fp_eye2"][0] * (sc + 0.08 * wide), er * P["fp_eye2"][1] * sc
    ct, s_ = math.cos(tilt), math.sin(tilt)
    qx, qy = (X - sx * ex) * sx, Z
    eu, ev = qx * ct + qy * s_, -qx * s_ + qy * ct
    s = np.clip(eu / a, -1, 1)
    up, lo = _lids(s, bt, bb, blink, st)
    d_white = np.maximum(_ellipse(eu, ev, a, bt, bb), np.maximum(ev - up, lo - ev))
    op = _cov(d_white)
    white = np.array([0.89, 0.86, 0.81])[None, None, :] * _mix(0.80, 1.0, _smooth(0.0, 0.35 * er, up - ev))[..., None]
    cv.over(white, op, 0.22)
    icx, icz = sx * (ex - 0.04 * er) + st["gaze_x"] * er, -0.03 * er + st["gaze_y"] * er
    ir = er * irr * (1 - 0.12 * wide)
    r = np.hypot(X - icx, Z - icz)
    iris = _lin(P["fp_iris"])[None, None, :] * (_mix(1.3, 0.8, _smooth(icz - ir, icz + ir, Z)) * _mix(1.0, 0.55, _smooth(0.80 * ir, ir, r)))[..., None]
    cv.over(iris, np.minimum(_cov(r - ir), op), 0.15)
    cv.over([0.004, 0.003, 0.003], np.minimum(_cov(r - ir * 0.52 * (1 - 0.45 * wide)), op), 0.12)
    gx, gz = icx + (0.30 - 0.3 * st["gaze_x"]) * er, icz + (0.30 - 0.3 * st["gaze_y"]) * er
    kg = np.maximum(_cov(np.hypot(X - gx, Z - gz) - 0.15 * er * (1 + 0.2 * wide)),
                    0.85 * _cov(np.hypot(X - icx + 0.22 * er, Z - icz + 0.24 * er) - 0.065 * er))
    kg = np.minimum(kg, op)
    cv.over([1.0, 1.0, 1.0], kg, 0.05)
    cv.glow = np.maximum(cv.glow, kg)
    tl = P["fp_eye2"][2] * er * (0.8 + 0.5 * s)
    d_lash = np.maximum(ev - (up + 0.2 * tl), (up - tl) - ev)
    d_lash = np.maximum(d_lash, _ellipse(eu, ev, a * 1.04, bt * 1.3 + tl, bb * 1.04 + tl))
    flick = P["fp_eye2"][3]
    if flick > 0:
        x0, x1 = 0.80 * a, a + 0.30 * er * flick
        l85 = _lids(np.float64(0.85), bt, bb, blink, st)[0]
        t = np.clip((eu - x0) / (x1 - x0), 0, 1)
        vf = l85 + (eu - 0.85 * a) * _mix(0.55, -0.35, max(blink, st["happy"]))
        d_lash = np.minimum(d_lash, np.maximum(np.abs(ev - vf) - tl * 0.6 * (1 - 0.7 * t), np.maximum(x0 - eu, eu - x1)))
    cv.over(_lin(P["fp_lash"]), _cov(d_lash), 0.55)


def _brow_z(t, raise_, P, st):
    bz = P["fp_brow"][2]
    arch, tilt = P["fp_brow2"][0], P["fp_brow2"][1]
    flat = 1 - 0.7 * max(st["angry"], st["sad"])
    return (bz + arch * 0.05 * flat * np.sin(math.pi * np.minimum(1.0, 1.25 * t)) + tilt * 0.03 * (1 - t) - 0.022 * t * t
            + 0.045 * raise_ + 0.03 * st["wide"]
            - st["angry"] * (0.08 * (1 - t) - 0.012)
            + st["sad"] * (0.06 * (1 - t) ** 2 - 0.008 * t))


def _brow(X, Z, sx, raise_, P, st, cv):
    gap, ln, _, thick = P["fp_brow"]
    tb = (sx * X - gap) / ln
    t = np.clip(tb, 0, 1)
    z = _brow_z(t, raise_, P, st)
    slope = (_brow_z(np.minimum(t + 0.02, 1.0), raise_, P, st) - _brow_z(np.maximum(t - 0.02, 0.0), raise_, P, st)) / (0.04 * ln)
    dv = (Z - z) / np.sqrt(1 + slope * slope)
    th = 0.021 * (1 - 0.15 * t) * (1 - _smooth(0.35, 1.0, t) * 0.78) * thick
    cv.over(_lin(P["fp_brow_col"]), _cov(np.hypot((tb - t) * ln, dv) - th), 0.6)


def _mouth(X, Z, P, st, cv):
    op, smile, rnd = st["open"], st["smile"], st["round"]
    mz, hw, lift, lw = P["fp_mouth"]
    sm = max(smile, 0.0)
    W = hw * (1 + 0.18 * sm - 0.40 * rnd)
    w = np.clip(X / W, -1, 1)
    cw = np.sqrt(np.maximum(1 - w * w, 0.0))
    lift = lift * (1 - 0.8 * rnd) * (1 - max(-smile, 0.0)) + smile * (0.05 if smile > 0 else 0.065)
    zc = mz + lift * w * w + st["asym"] * 0.011 * (w * w + w)
    h = 0.12 * op
    ht, hb = h * _mix(0.35 - 0.25 * sm, 0.55, rnd), h * _mix(0.65 + 0.25 * sm, 0.55, rnd)
    zt, zb = zc + ht * cw, zc - hb * cw
    side = np.abs(X) - W
    d_line = np.maximum(np.abs(Z - zc) - lw * (0.35 + 0.65 * cw), side)
    d_open = np.maximum(np.maximum(Z - zt, zb - Z), side)
    on, lu, ll, _ = P["fp_lips"]
    if on > 0:
        up = _ellipse(np.abs(X) - 0.244 * W, Z - zt - 0.004, 0.667 * W, 0.012 * lu, 0.004)
        lo = _ellipse(X, Z - zb + 0.003, 0.822 * W, 0.004, 0.018 * ll)
        cv.over(_lin(P["fp_lip_col"]), _cov(np.minimum(up, lo)), 0.3)
    d_crease = np.ones_like(X)
    crease = float(_smooth(0.35, 0.85, sm))
    if crease > 0:
        for sx in (-1.0, 1.0):
            wz = mz + lift + st["asym"] * 0.011 * (1 + sx)
            qx, qz = X - sx * (W - 0.008), Z - (wz + 0.006)
            d_crease = np.minimum(d_crease, np.maximum(np.abs(np.hypot(qx, qz) - 0.014) - 0.0026 * crease, 0.55 * 0.014 - qx * sx))
    cv.over([0.141, 0.025, 0.027], _cov(np.minimum(np.minimum(d_line, d_open), d_crease)), 0.45)
    inner = _cov(d_open + 0.0025) * float(_smooth(0.03, 0.12, op))
    cv.over([0.06, 0.012, 0.016], inner, 0.5)
    tth = 0.017 * (1 - rnd) * float(_smooth(0.12, 0.45, op))
    if tth > 0.0005:
        kt = np.maximum(_cov((zt - tth) - Z), st["angry"] * _cov(Z - (zb + tth)))
        kt = np.minimum(np.minimum(kt, inner), _cov(np.abs(X) - 0.78 * W))
        cv.over([0.90, 0.86, 0.79], kt, 0.25)
    hb0 = max(hb, 1e-4)
    kn = np.minimum(_cov(_ellipse(X, Z - (mz - 0.7 * hb0), 0.55 * W, 0.42 * hb0, 0.42 * hb0)), inner)
    cv.over([0.53, 0.12, 0.14], kn * float(_smooth(0.2, 0.5, op)), 0.4)


def state(expression="neutral", **over):
    st = {k: 0.0 for k in STATE_KEYS}
    st.update(EXPRESSIONS.get(expression, {}))
    st.update(over)
    return st


def draw(X, Z, P, st):
    """The painted face on grids X, Z: (rgb premultiplied, linear), coverage, roughness, glow."""
    cv = _Canvas(X.shape)
    _brow(X, Z, -1.0, st["raise_l"], P, st, cv)
    _brow(X, Z, 1.0, st["raise_r"], P, st, cv)
    _eye(X, Z, -1.0, st["blink_l"], P, st, cv)
    _eye(X, Z, 1.0, st["blink_r"], P, st, cv)
    _mouth(X, Z, P, st, cv)
    return cv.rgb, cv.a, cv.rough, cv.glow


# the raster's extent in face coordinates (x0, x1, z0, z1)
RECT = (-0.42, 0.42, -0.50, 0.34)


def raster(P, st, res=1024):
    x0, x1, z0, z1 = RECT
    xs = np.linspace(x0, x1, res)
    zs = np.linspace(z0, z1, res)
    X, Z = np.meshgrid(xs, zs)
    rgb, a, _, _ = draw(X, Z, P, st)
    col = np.where(a[..., None] > 1e-4, rgb / np.maximum(a[..., None], 1e-4), 0.0)
    return np.concatenate([col, a[..., None]], axis=2).astype(np.float32)   # rows bottom-up, like Blender images


# ---------------------------------------------------------------------------
# Blender previews: the face as a texture on the skin materials
# ---------------------------------------------------------------------------
def _is_face_skin(name):
    n = name.split(".")[0]
    return n.startswith("skin_") and not n.startswith(("skin_nail", "skin_mouth", "skin_tongue", "skin_lips"))


def apply_preview(obj, P, st=None, res=1024):
    """Paint the face onto obj's skin materials (after preview.upgrade_materials): an image in
    the face UVs, mixed over the base colour where the face mask is in front. Call again with
    another state to change the expression."""
    import bpy
    st = st or state()
    name = "pv_face_" + obj.name
    img = bpy.data.images.get(name)
    if img is None:
        img = bpy.data.images.new(name, res, res, alpha=True, float_buffer=True)
        img.colorspace_settings.name = "Linear Rec.709"
        img.alpha_mode = "STRAIGHT"
    img.pixels.foreach_set(raster(P, st, res).ravel())
    img.update()
    uvs = [uv.name for uv in obj.data.uv_layers]
    if len(uvs) < 2:
        return
    face_uv, mask_uv = ("face", "face_mask") if "face" in uvs else (uvs[0], uvs[1])
    for slot in obj.material_slots:
        m = slot.material
        if m is None or not _is_face_skin(m.name) or not m.use_nodes:
            continue
        if m.get("pv_face") != obj.name:
            if m.get("pv_face"):          # painted for another character: give this one its own copy
                m = m.copy()
                slot.material = m
            _hook(m, img, face_uv, mask_uv)
            m["pv_face"] = obj.name


def _hook(m, img, face_uv, mask_uv):
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    if b is None:
        return
    x0, x1, z0, z1 = RECT
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = face_uv
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (-x0 / (x1 - x0), -z0 / (z1 - z0), 0)
    mp.inputs["Scale"].default_value = (1 / (x1 - x0), 1 / (z1 - z0), 1)
    nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.extension = "CLIP"
    tex.interpolation = "Linear"
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    muv = nt.nodes.new("ShaderNodeUVMap")
    muv.uv_map = mask_uv
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(muv.outputs["UV"], sep.inputs[0])
    gt = nt.nodes.new("ShaderNodeMath")
    gt.operation = "GREATER_THAN"
    gt.inputs[1].default_value = 0.0
    nt.links.new(sep.outputs["X"], gt.inputs[0])
    k = nt.nodes.new("ShaderNodeMath")
    k.operation = "MULTIPLY"
    nt.links.new(tex.outputs["Alpha"], k.inputs[0])
    nt.links.new(gt.outputs[0], k.inputs[1])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    nt.links.new(k.outputs[0], mix.inputs["Factor"])
    src = b.inputs["Base Color"].links[0].from_socket if b.inputs["Base Color"].links else None
    if src is not None:
        nt.links.new(src, mix.inputs[6])
    else:
        mix.inputs[6].default_value = b.inputs["Base Color"].default_value
    nt.links.new(tex.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    # the paint is glossier than skin and has no subsurface glow
    for inp, val in (("Roughness", 0.4), ("Subsurface Weight", 0.0)):
        rm = nt.nodes.new("ShaderNodeMix")
        rm.data_type = "FLOAT"
        nt.links.new(k.outputs[0], rm.inputs["Factor"])
        rm.inputs[2].default_value = b.inputs[inp].default_value
        rm.inputs[3].default_value = val
        nt.links.new(rm.outputs[0], b.inputs[inp])


def paint_previews(expression="neutral", **over):
    """apply_preview on every painted character in the scene (their face_paint property, from
    the build or from a re-imported glb's extras)."""
    import bpy
    for o in bpy.data.objects:
        if o.type == "MESH" and "face_paint" in o.keys():
            P = {k: [float(x) for x in v] for k, v in o["face_paint"].items()}
            apply_preview(o, P, state(expression, **over))
