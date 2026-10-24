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
from scipy import ndimage

TORSO = ("Spine", "Chest", "UpperChest")
ARMS = ("LeftShoulder", "RightShoulder", "LeftUpperArm", "RightUpperArm", "LeftLowerArm", "RightLowerArm")
HANDS = ("LeftHand", "RightHand")
BOTTOM = ("Hips", "LeftUpperLeg", "RightUpperLeg", "LeftLowerLeg", "RightLowerLeg")
# the county's clothes (warm, sunny, a little faded)
PALETTE = {
    "coral": (0.93, 0.45, 0.38), "teal": (0.16, 0.6, 0.6), "mustard": (0.9, 0.7, 0.22), "lilac": (0.62, 0.45, 0.86),
    "navy": (0.15, 0.2, 0.38), "white": (0.93, 0.92, 0.88), "red": (0.8, 0.18, 0.18), "sky": (0.45, 0.68, 0.9),
    "olive": (0.45, 0.48, 0.24), "pink": (0.95, 0.55, 0.7), "black": (0.12, 0.12, 0.13), "khaki": (0.72, 0.64, 0.45),
    "denim": (0.28, 0.4, 0.62), "mint": (0.38, 0.8, 0.62), "orange": (0.95, 0.55, 0.2), "grey": (0.55, 0.55, 0.56),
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
        mask = (dh < 0.06) & (s > 0.4 * ms) & (v > 0.4 * mv) & (v < 1.45 * mv + 0.06) & reach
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


def _opponent(px):
    """A crude opponent colour space: lightness and two colour axes (shading moves L, not a/b much)."""
    r, g, b = px[..., 0], px[..., 1], px[..., 2]
    L = (r + g + b) / 3.0
    return np.stack([L * 0.45, (r - g), (r + g) * 0.5 - b], -1)


def _kmeans(X, k, iters=25, seed=3):
    rng = np.random.default_rng(seed)
    C = X[rng.choice(len(X), k, replace=False)]
    for _ in range(iters):
        d = ((X[:, None, :] - C[None]) ** 2).sum(-1)
        lab = d.argmin(1)
        for j in range(k):
            sel = lab == j
            if sel.any():
                C[j] = X[sel].mean(0)
    return C


def _segment(base, lab, cand, debug=None, name="x"):
    """The top and the bottom garments' texel masks (and their typical colours), by clustering the
    clothes' colours: the cluster that covers most of the torso is the top (with the clusters of the
    same colour in other light), the one that covers most of the legs and is not the top the bottom
    (none when the top covers the legs too: a dress, an apron). Each mask is cleaned in texture space
    (specks out, small holes in) and grown into its seams' padding."""
    X = _opponent(base)
    idx = np.nonzero(cand.ravel())[0]
    if len(idx) < 500:
        return None, None, None, None
    rng = np.random.default_rng(1)
    sample = X.reshape(-1, 3)[rng.choice(idx, min(40000, len(idx)), replace=False)]
    C = _kmeans(sample, 8)
    full = X.reshape(-1, 3)
    cl = np.full(full.shape[0], -1, np.int32)
    d = ((full[idx][:, None, :] - C[None]) ** 2).sum(-1)
    cl[idx] = d.argmin(1)
    cl = cl.reshape(base.shape[:2])
    torso, legs = (lab == 1), (lab == 2)
    n_t = np.array([(torso & (cl == j)).sum() for j in range(8)])
    n_l = np.array([(legs & (cl == j)).sum() for j in range(8)])

    def same_colour(i, j):
        return np.linalg.norm(C[i, 1:] - C[j, 1:]) < 0.07 and abs(C[i, 0] - C[j, 0]) < 0.2

    t0 = int(np.argmax(n_t))
    top_set = [j for j in range(8) if same_colour(j, t0) and n_t[j] >= 0.25 * n_l[j]]
    if t0 not in top_set:
        top_set.append(t0)
    leg_total = max(1, sum(n_l))
    rest = [j for j in range(8) if j not in top_set]
    b0 = max(rest, key=lambda j: n_l[j]) if rest else None
    dress = sum(n_l[j] for j in top_set) > 0.5 * leg_total
    bot_set = []
    if b0 is not None and not dress and n_l[b0] > 0.15 * leg_total:
        bot_set = [j for j in rest if same_colour(j, b0) and n_l[j] >= n_t[j]]
        if b0 not in bot_set:
            bot_set.append(b0)

    def clean(mask, region):
        m = mask & region
        m = ndimage.binary_opening(m, iterations=1)
        m = ndimage.binary_closing(m, iterations=3) & cand
        lab_, n = ndimage.label(m)
        if n:
            sizes = ndimage.sum(m, lab_, range(1, n + 1))
            keep = np.zeros(n + 1, bool)
            keep[1:] = sizes >= 30
            m = keep[lab_]
        return m

    top = clean(np.isin(cl, top_set), np.isin(lab, (1, 2, 4)) if dress else np.isin(lab, (1, 4)) | (legs & np.isin(cl, top_set) & ~np.isin(cl, bot_set)))
    bot = clean(np.isin(cl, bot_set), np.isin(lab, (2,))) & ~top if bot_set else None
    top_med = np.median(base[top], 0) if top.sum() > 50 else None
    bot_med = np.median(base[bot], 0) if bot is not None and bot.sum() > 50 else None

    def grow(m):
        out = m.copy()
        for _ in range(3):
            out = out | (ndimage.binary_dilation(out) & ~cand & ~np.isin(lab, (1, 2, 4, 5)))
        return out

    if debug:
        os.makedirs(debug, exist_ok=True)
        img = base.copy() * 0.35
        img[top] = (1.0, 0.25, 0.25)
        if bot is not None:
            img[bot] = (0.25, 0.4, 1.0)
        t = bpy.data.images.new("seg", img.shape[1], img.shape[0], alpha=False)
        t.pixels.foreach_set(np.concatenate([img, np.ones(img.shape[:2] + (1,), np.float32)], -1).astype(np.float32).ravel())
        t.filepath_raw = os.path.join(debug, name + "_seg.png")
        t.file_format = "PNG"
        t.save()
        bpy.data.images.remove(t)
    return (grow(top) if top_med is not None else None), top_med, (grow(bot) if bot_med is not None else None), bot_med


def _by_threshold(base, lab, hsv, body, not_skin):
    """The garments by their colours' thresholds: the top's main colour on the torso followed over
    the body, the bottom's on the legs once the top is taken. Clean for most outfits; colours that
    sit close to each other (a navy tee over dark denim, a tank top's print) need the clustering."""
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
        top_mask = top_mask & ~(lab == 2)
    elif top_mask is not None and not same and bc is not None:
        nearer_bottom = np.linalg.norm(base - bc, axis=-1) < np.linalg.norm(base - tc, axis=-1)
        top_mask = top_mask & ~((lab == 2) & nearer_bottom)
    taken = top_mask if top_mask is not None else np.zeros_like(not_skin)
    bot_mask, bot_med = (None, None) if same else _garment(base, hsv, (lab == 2) & not_skin & ~taken, body & not_skin & ~taken, body & not_skin & ~taken)
    top_grown = _grow(top_mask, base, hsv, top_med) & not_skin if top_mask is not None else None
    bot_grown = _grow(bot_mask, base, hsv, bot_med) & not_skin & ~(top_grown if top_grown is not None else False) if bot_mask is not None else None
    return top_grown, top_med, bot_grown, bot_med


def make(obj, variants, skin, models_dir, seg="threshold"):
    """variants: {name: (top colour, bottom colour)} (palette names, or None to keep). Writes their
    textures. seg: "threshold" (_by_threshold) or "cluster" (_segment), whichever reads clean for the
    model in the full-body review (FaceStudio --body)."""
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
    if seg == "cluster":
        top_grown, top_med, bot_grown, bot_med = _segment(base, lab, body & not_skin, debug=os.path.join(models_dir, "..", "..", "..", "build", "tmp", "meshy_variants"), name=next(iter(variants), "x"))
        top_mask, bot_mask = top_grown, bot_grown
    else:
        top_grown, top_med, bot_grown, bot_med = _by_threshold(base, lab, hsv, body, not_skin)
        top_mask, bot_mask = top_grown, bot_grown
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
        tex.save(quality=95)
        import meshy_out
        meshy_out.write_import(path)
        bpy.data.images.remove(tex)
        print("  variant %s: top %s, bottom %s" % (name, top, bottom), flush=True)
