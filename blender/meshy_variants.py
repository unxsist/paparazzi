"""Crowd variety from one Meshy model: the same person in other clothes.

The crowd asks for three of each kind (crowd_tourist_m_a, _b, _c). A Meshy model is the first; the
others are its texture with the clothes recoloured, the top and the bottom each to a colour of the
county's palette, their shading and patterns kept (a floral shirt stays floral). A garment is its
colour: the top's is the main colour painted on the torso (from the skin weights: the texels of the
triangles the torso and upper arms move), the bottom's the main colour on the hips and legs once
the top is taken; every texel of that colour on the body is the garment (a dress or an apron runs
down the legs, a hood up the head; for white, grey and black cloth not on the head, where hair and
hats are). Skin (near the face's skin colour) is never touched.

The variants' textures go to godot/assets/models/variants/<name>.jpg; World/Kit.cs draws a name with
no model of its own but such a texture on the model of the same name ending in _a.
"""
import colorsys
import os

import bpy
import numpy as np

TORSO = ("Spine", "Chest", "UpperChest")
ARMS = ("LeftShoulder", "RightShoulder", "LeftUpperArm", "RightUpperArm", "LeftLowerArm", "RightLowerArm")
HANDS = ("LeftHand", "RightHand")
BOTTOM = ("Hips", "LeftUpperLeg", "RightUpperLeg", "LeftLowerLeg", "RightLowerLeg")
# the county's clothes (warm, sunny, a little faded)
PALETTE = {
    "coral": (0.93, 0.45, 0.38), "teal": (0.16, 0.6, 0.6), "mustard": (0.9, 0.7, 0.22), "lilac": (0.7, 0.58, 0.85),
    "navy": (0.15, 0.2, 0.38), "white": (0.93, 0.92, 0.88), "red": (0.8, 0.18, 0.18), "sky": (0.45, 0.68, 0.9),
    "olive": (0.45, 0.48, 0.24), "pink": (0.95, 0.55, 0.7), "black": (0.12, 0.12, 0.13), "khaki": (0.72, 0.64, 0.45),
    "denim": (0.28, 0.4, 0.62), "mint": (0.55, 0.85, 0.72), "orange": (0.95, 0.55, 0.2), "grey": (0.55, 0.55, 0.56),
}


def _regions(obj, size):
    """A texel map of which part each texel is painted on: 0 none (head, feet), 1 torso, 2 hips and legs, 4 arms, 5 hands."""
    me = obj.data
    gi = {g.index: g.name for g in obj.vertex_groups}
    part = np.zeros(len(me.vertices), np.int8)
    for v in me.vertices:
        torso = sum(g.weight for g in v.groups if gi[g.group] in TORSO)
        arms = sum(g.weight for g in v.groups if gi[g.group] in ARMS)
        bot = sum(g.weight for g in v.groups if gi[g.group] in BOTTOM)
        hand = sum(g.weight for g in v.groups if gi[g.group] in HANDS)
        part[v.index] = 1 if torso > 0.5 else 4 if arms > 0.5 else 2 if bot > 0.5 else 5 if hand > 0.6 else 0
    uv = me.uv_layers.active.data
    lab = np.zeros((size, size), np.int8)
    for f in me.polygons:
        p = np.bincount(part[list(f.vertices)], minlength=6)
        label = int(np.argmax(p[1:]) + 1) if p[1:].max() * 2 > len(f.vertices) else 0
        if label == 0:
            continue
        pts = np.array([uv[li].uv[:] for li in f.loop_indices]) * size
        x0, y0 = np.floor(pts.min(0)).astype(int)
        x1, y1 = np.ceil(pts.max(0)).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, size - 1), min(y1, size - 1)
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        inside = np.zeros(gx.shape, bool)
        for k in range(1, len(pts) - 1):           # the polygon as a fan of triangles
            a, b, c = pts[0], pts[k], pts[k + 1]
            d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(d) < 1e-12:
                continue
            w1 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / d
            w2 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / d
            inside |= (w1 >= -0.02) & (w2 >= -0.02) & (w1 + w2 <= 1.02)
        lab[y0:y1 + 1, x0:x1 + 1][inside] = label
    return lab


def _hsv_image(px):
    mx = px.max(-1)
    mn = px.min(-1)
    d = mx - mn
    s = np.where(mx > 1e-4, d / np.maximum(mx, 1e-4), 0)
    r, g, b = px[..., 0], px[..., 1], px[..., 2]
    h = np.zeros_like(mx)
    safe = d > 1e-5
    rm = safe & (mx == r)
    gm = safe & (mx == g) & ~rm
    bm = safe & ~rm & ~gm
    h[rm] = ((g - b)[rm] / d[rm]) % 6
    h[gm] = (b - r)[gm] / d[gm] + 2
    h[bm] = (r - g)[bm] / d[bm] + 4
    return h / 6.0, s, mx


def _garment(px, hsv, where, allowed, saturated_reach):
    """The texels of the main colour in `where`, followed through `allowed` (saturated reach for coloured cloth)."""
    h, s, v = hsv
    sel = where
    if sel.sum() < 50:
        return None, None
    med = np.median(px[sel], 0)
    mh, ms, mv = _hsv_image(med[None, None, :])
    mh, ms, mv = float(mh[0, 0]), float(ms[0, 0]), float(mv[0, 0])
    if ms > 0.2:
        dh = np.abs(((h - mh) + 0.5) % 1.0 - 0.5)
        # a hood is the garment's colour up on the head; red and orange cloth stays off the head (lips)
        reach = allowed if (mh < 0.1 or mh > 0.92) else saturated_reach
        # the same hue and about the same brightness (folds shade it; navy and denim are apart)
        mask = (dh < 0.06) & (s > 0.45 * ms) & (v > 0.55 * mv) & (v < 1.3 * mv + 0.04) & reach
    else:
        mask = (s < 0.22) & (np.abs(v - mv) < 0.3) & allowed
    return mask, med


def _grow(mask, px, hsv, med, steps=3):
    """The garment's mask grown a few texels into texels of its colour: the bleed round the texture's
    islands (the seams) is painted with it but lies outside the triangles."""
    h, s, v = hsv
    mh, ms, mv = (float(x[0, 0]) for x in _hsv_image(med[None, None, :]))
    if ms > 0.2:
        like = (np.abs(((h - mh) + 0.5) % 1.0 - 0.5) < 0.08) & (s > 0.35 * ms)
    else:
        like = (s < 0.25) & (np.abs(v - mv) < 0.3)
    out = mask.copy()
    for _ in range(steps):
        n = out.copy()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n |= np.roll(np.roll(out, dy, 0), dx, 1)
        out = out | (n & like)
    return out


def _recolour(px, mask, med, target):
    """The masked texels moved to the target colour, their light and pattern kept."""
    sel = px[mask]
    if len(sel) < 50:
        return
    ml = max(0.05, float(np.dot(med, (0.3, 0.59, 0.11))))
    tl = max(0.05, float(np.dot(target, (0.3, 0.59, 0.11))))
    _, ms, _ = colorsys.rgb_to_hsv(*med)
    if ms < 0.2:
        # white, grey, black: no hue to turn; the target in the texel's own light
        lum = sel @ np.array([0.3, 0.59, 0.11])
        out = np.clip(np.outer(lum / ml, target), 0, 1)
    else:
        th, ts, tv = colorsys.rgb_to_hsv(*target)
        mh, _, mv = colorsys.rgb_to_hsv(*med)
        hsv = np.array([colorsys.rgb_to_hsv(*c) for c in sel])
        hsv[:, 0] = (hsv[:, 0] + (th - mh)) % 1.0
        hsv[:, 1] = np.clip(hsv[:, 1] * (ts / max(ms, 0.05)), 0, 1)
        hsv[:, 2] = np.clip(hsv[:, 2] * (tv / max(mv, 0.05)), 0, 1)
        out = np.array([colorsys.hsv_to_rgb(*c) for c in hsv])
    px[mask] = out


def make(obj, variants, skin, models_dir):
    """variants: {name: (top colour, bottom colour)} (palette names, or None to keep). Writes their textures."""
    mat = obj.material_slots[0].material
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    img = bsdf.inputs["Base Color"].links[0].from_node.image
    w, h = img.size
    base = np.array(img.pixels[:], np.float32).reshape(h, w, 4)[..., :3]
    lab = _regions(obj, w)
    # the skin's colour from the hands (bare on everyone; the cheeks can take a glasses frame's colour)
    skin = np.median(base[lab == 5], 0) if (lab == 5).sum() > 50 else np.array(skin, np.float32)
    hsv = _hsv_image(base)
    h_, s_, v_ = hsv
    sh, ss, sv = (float(x[0, 0]) for x in _hsv_image(skin[None, None, :]))
    # skin anywhere on the body: the face's hue and saturation, in any light (arms and legs are lit
    # differently from the cheeks on the texture)
    skinlike = (np.abs(((h_ - sh) + 0.5) % 1.0 - 0.5) < 0.045) & (np.abs(s_ - ss) < 0.18) & (v_ > 0.35 * sv)
    not_skin = ~skinlike
    body = np.isin(lab, (1, 2, 4))
    # the top's colour from the torso (arms are often bare), the bottom's from the hips and legs
    def main_colour(sel):
        return np.median(base[sel], 0) if sel.sum() > 50 else None
    tc, bc = main_colour((lab == 1) & not_skin), main_colour((lab == 2) & not_skin)
    same = tc is not None and bc is not None and np.linalg.norm(tc - bc) < 0.12
    top_mask, top_med = _garment(base, hsv, (lab == 1) & not_skin, body & not_skin, (body | (lab == 0)) & not_skin)
    def hue_sat(c):
        h0, s0, _ = colorsys.rgb_to_hsv(*c)
        return h0, s0
    similar = False
    if tc is not None and bc is not None:
        (th_, ts_), (bh_, bs_) = hue_sat(tc), hue_sat(bc)
        similar = ts_ > 0.2 and bs_ > 0.2 and abs(((th_ - bh_) + 0.5) % 1.0 - 0.5) < 0.08
    if top_mask is not None and not same and similar:
        # a navy tee over denim: the same hue below the waist is the jeans; the top stays above it
        top_mask = top_mask & ~(lab == 2)
    elif top_mask is not None and not same:
        # down past the waist only as one piece with the part on the torso and arms (a shirt's hem,
        # a hoodie's pocket), flooded across the texture: dark denim in the jeans' own pieces is
        # as near a navy tee's colour but not joined to it
        upper = top_mask & ~(lab == 2)
        joined = upper.copy()
        for _ in range(120):
            n = joined.copy()
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n |= np.roll(np.roll(joined, dy, 0), dx, 1)
            n &= top_mask
            if n.sum() == joined.sum():
                break
            joined = n
        top_mask = joined
    taken = top_mask if top_mask is not None else np.zeros_like(not_skin)
    bot_mask, bot_med = (None, None) if same else _garment(base, hsv, (lab == 2) & not_skin & ~taken, body & not_skin & ~taken, body & not_skin & ~taken)
    top_grown = _grow(top_mask, base, hsv, top_med) & not_skin if top_mask is not None else None
    bot_grown = _grow(bot_mask, base, hsv, bot_med) & not_skin & ~(top_grown if top_grown is not None else False) if bot_mask is not None else None
    out_dir = os.path.join(models_dir, "variants")
    os.makedirs(out_dir, exist_ok=True)
    for name, (top, bottom) in variants.items():
        px = base.copy()
        if top and top_mask is not None:
            _recolour(px, top_grown, top_med, np.array(PALETTE[top], np.float32))
        if bottom and bot_mask is not None:
            _recolour(px, bot_grown, bot_med, np.array(PALETTE[bottom], np.float32))
        tex = bpy.data.images.new(name, w, h, alpha=False)
        tex.pixels.foreach_set(np.concatenate([px, np.ones((h, w, 1), np.float32)], -1).ravel())
        path = os.path.join(out_dir, name + ".jpg")
        tex.filepath_raw = path
        tex.file_format = "JPEG"
        bpy.context.scene.render.image_settings.quality = 90
        tex.save()
        bpy.data.images.remove(tex)
        print("  variant %s: top %s, bottom %s" % (name, top, bottom), flush=True)
