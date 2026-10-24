"""Fingers for the Meshy characters: Meshy's rig stops at the wrist, so the hands could not grip,
point or make a fist. This finds each finger on the mesh and gives it our finger bones and weights.

The hand (the vertices Meshy weights to the hand bone) is seen flat in its palm's plane: along the
hand (wrist to fingertips), across it (toward the thumb) and through it (the palm's normal, the
thinnest way through the hand). Its triangles are filled into a silhouette there; an opening with a
disk half the palm's width keeps the palm and drops what is thinner: what is left over are the four
fingers and the thumb (the one nearest the wrist, on the thumb's side). Fingers drawn together come
out as one region: it is split into four bands across the hand.

Each finger becomes three bones (the thumb a metacarpal and two), its knuckle a little inside the
palm from where it leaves it, the phalanges in cartoon proportions; each vertex in a finger's
region gets weights down its bones, blended over the joints and at the knuckle, out of what Meshy
gave the hand bone. The hand's frame (palm normal, thumb side, along the fingers) and length go to
the rig, so the animations curl the fingers about the right axes and put props in the palm.

Needs scipy in Blender's Python (python3.11 -m pip install scipy; only for converting the models).
"""
import math
import os

import bpy
import numpy as np
from scipy import ndimage

FINGERS = ("Index", "Middle", "Ring", "Little")
PX = 0.0012          # metres per pixel of the palm-plane image


def _disk(r):
    r = max(1, int(round(r)))
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r


def _raster(tris2d, shape):
    """Fills 2D triangles (pixels) into a boolean image."""
    img = np.zeros(shape, bool)
    for a, b, c in tris2d:
        x0, y0 = np.floor(np.minimum(np.minimum(a, b), c)).astype(int)
        x1, y1 = np.ceil(np.maximum(np.maximum(a, b), c)).astype(int)
        x0, y0 = max(x0, 0), max(y0, 0)
        x1, y1 = min(x1, shape[1] - 1), min(y1, shape[0] - 1)
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-9:
            continue
        w1 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / d
        w2 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / d
        img[y0:y1 + 1, x0:x1 + 1] |= (w1 >= -0.05) & (w2 >= -0.05) & (w1 + w2 <= 1.05)
    return img


def _save(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    h, w = img.shape[:2]
    im = bpy.data.images.new(os.path.basename(path), w, h, alpha=False)
    im.pixels.foreach_set(np.concatenate([img, np.ones((h, w, 1), np.float32)], -1).ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


class Found:
    """One hand: its frame, length, the finger bones (name -> (head, tail)) and the weights."""
    pass


def detect(me, P, W, names, wrist, elbow, side, debug=None):
    """me: the posed mesh (our frame), P its vertices, W Meshy's weights (verts x groups) with
    `names`; wrist and elbow points. Returns a Found."""
    S = "Left" if side == "l" else "Right"
    sx = -1.0 if side == "l" else 1.0
    gi = {n: i for i, n in enumerate(names)}
    wh = W[:, gi[S + "Hand"]]
    d0 = (wrist - elbow) / np.linalg.norm(wrist - elbow)
    core = (wh > 0.35) & ((P - wrist) @ d0 > -0.01)
    Hp = P[core]
    proj = (Hp - wrist) @ d0
    far = Hp[proj > np.percentile(proj, 85)]
    z = far.mean(0) - wrist
    z /= np.linalg.norm(z)
    Q = Hp - wrist
    Q = Q - np.outer(Q @ z, z)
    evals, evecs = np.linalg.eigh(np.cov(Q.T))
    # (the along-the-hand direction is projected out: the smallest spread is that; the middle one is
    # through the hand, the largest across it)
    x = evecs[:, 1]                                    # through the hand: the palm's normal
    x = x - z * (x @ z)
    x /= np.linalg.norm(x)
    if x @ np.array([-sx, 0.0, -0.5]) < 0:             # the palms face in and down
        x = -x
    y = np.cross(z, x) * sx                            # across, toward the thumb (forward)
    # every vertex the hand moves, in the palm's plane
    allh = wh > 0.01
    R = P - wrist
    u, v, n = R @ z, R @ y, R @ x
    # the silhouette of the hand's triangles
    umin, umax = u[core].min() - 0.01, u[core].max() + 0.01
    vmin, vmax = v[core].min() - 0.01, v[core].max() + 0.01
    shape = (int((vmax - vmin) / PX) + 2, int((umax - umin) / PX) + 2)       # rows: across, cols: along

    def to_px(uu, vv):
        return np.stack([(uu - umin) / PX, (vv - vmin) / PX], -1)

    tris = []
    for f in me.polygons:
        vs = list(f.vertices)
        if not all(core[i] for i in vs):
            continue
        pts = to_px(u[vs], v[vs])
        for k in range(1, len(vs) - 1):
            tris.append((pts[0], pts[k], pts[k + 1]))
    sil = ndimage.binary_fill_holes(_raster(tris, shape))
    sil = ndimage.binary_closing(sil, _disk(1.5))
    dt = ndimage.distance_transform_edt(sil)
    r_palm = dt.max()
    palm = ndimage.binary_opening(sil, _disk(0.55 * r_palm))
    lab, count = ndimage.label(palm)
    if count > 1:                                       # the palm is the biggest piece
        sizes = ndimage.sum(palm, lab, range(1, count + 1))
        palm = lab == (1 + int(np.argmax(sizes)))
    rest = sil & ~ndimage.binary_dilation(palm, _disk(1.5))
    lab, count = ndimage.label(rest)
    comps = []
    min_area = (0.35 * r_palm) ** 2
    for k in range(1, count + 1):
        m = lab == k
        if m.sum() < min_area:
            continue
        rr, cc = np.nonzero(m)
        cu, cv = umin + cc * PX, vmin + rr * PX
        comps.append(dict(mask=m, u=cu, v=cv, mu=cu.mean(), mv=cv.mean(), area=m.sum()))
    if debug:
        dimg = np.zeros(shape + (3,), np.float32)
        dimg[sil] = (0.3, 0.3, 0.3); dimg[palm] = (0.5, 0.45, 0.4); dimg[rest] = (0.9, 0.3, 0.3)
        _save(dimg, debug.replace(".png", "_raw.png"))
        print("  hands debug: shape %s, palm radius %.1f px, %d leftover regions %s" % (shape, r_palm, len(comps), [int(c["area"]) for c in comps]), flush=True)
    hand_len = float(u[core].max())
    F = Found()
    F.side, F.wrist, F.R = side, wrist.copy(), np.stack([x, y, z], 1)
    F.length = hand_len
    # the thumb: what rises past the fingers' top edge on the thumb's side (the fingers' edge taken
    # near their tips, where the thumb does not reach), short of the fingertips
    col_u = umin + (np.arange(shape[1]) + 0.5) * PX
    row_v = vmin + (np.arange(shape[0]) + 0.5) * PX
    sil_cols = np.nonzero(sil.any(0))[0]
    tip_all = float(col_u[sil_cols.max()])
    edge_cols = [c for c in sil_cols if tip_all - 0.25 * (tip_all - 0.45 * hand_len) < col_u[c] < tip_all - 0.08 * (tip_all - 0.45 * hand_len)]
    tops = [row_v[np.nonzero(sil[:, c])[0].max()] for c in edge_cols]
    v_top = float(np.median(tops)) if tops else float(v[core].max())
    above = sil & ~palm & (row_v[:, None] > v_top + 3 * PX) & (col_u[None, :] < tip_all - 0.05 * hand_len)
    lab_t, n_t = ndimage.label(above)
    thumb = None
    if n_t:
        sizes = ndimage.sum(above, lab_t, range(1, n_t + 1))
        k = int(np.argmax(sizes))
        if sizes[k] >= (0.3 * r_palm) ** 2:
            m = lab_t == k + 1
            rr, cc = np.nonzero(m)
            cu, cv = umin + cc * PX, vmin + rr * PX
            thumb = dict(mask=m, u=cu, v=cv, mu=cu.mean(), mv=cv.mean(), area=m.sum())
    # the fingers: beyond the knuckles, where the silhouette splits into strips across the hand (the
    # gaps between the fingers); fingers drawn together split into equal bands
    tmask = ndimage.binary_dilation(thumb["mask"], _disk(3)) if thumb is not None else np.zeros(shape, bool)
    fr = sil & ~tmask & (col_u[None, :] > 0.4 * hand_len) & (row_v[:, None] <= v_top + 3 * PX)
    tip_u = float(col_u[np.nonzero(fr.any(0))[0].max()])

    def runs(col):
        on = np.concatenate([[False], fr[:, col], [False]])
        d = np.diff(on.astype(int))
        starts, ends = np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]
        keep = (ends - starts) >= 3
        return list(zip(starts[keep], ends[keep]))

    cols = [c for c in range(shape[1]) if 0.45 * hand_len < col_u[c] < tip_u - 0.08 * (tip_u - 0.45 * hand_len)]
    counts = {c: len(runs(c)) for c in cols}
    split = [c for c in cols if counts[c] >= 2]
    F.fused = len(split) < 3
    u_web = float(col_u[min(split)]) if split else 0.68 * hand_len
    # (cartoon knuckles sit at about three fifths of the hand; fingers pressed together part only near the tips)
    u_mcp = max(min(u_web - 0.35 * (tip_u - u_web), 0.6 * hand_len), 0.42 * hand_len)
    best = max(cols, key=lambda c: (counts[c], -c)) if cols else None
    seps = []
    if best is not None and counts[best] >= 4:
        rs = sorted(runs(best), key=lambda r: r[1] - r[0], reverse=True)[:4]
        rs.sort()
        seps = [row_v[int((rs[k][1] + rs[k + 1][0]) / 2)] for k in range(3)]
    if len(seps) < 3:
        rr, cc = np.nonzero(fr & (col_u[None, :] > u_web))
        vv = row_v[rr]
        q = list(np.percentile(vv, [25, 50, 75])) if len(vv) > 20 else [0.0, 0.0, 0.0]
        # keep the gaps that were found, fill the rest from the quartiles
        if best is not None and counts[best] >= 2:
            rs = sorted(runs(best))
            gaps = [row_v[int((rs[k][1] + rs[k + 1][0]) / 2)] for k in range(len(rs) - 1)]
            for g in gaps:
                q[int(np.argmin([abs(g - x_) for x_ in q]))] = g
        seps = sorted(q)
        # a band much thinner than the others means a gap was missed: equal quarters then
        if len(vv) > 20:
            lo, hi = np.percentile(vv, 1), np.percentile(vv, 99)
            widths = np.diff([lo] + seps + [hi])
            if widths.min() < 0.55 * widths.mean():
                seps = list(np.linspace(lo, hi, 5)[1:4])
    edges = [-1e9] + list(seps) + [1e9]
    fingers = []
    for k in range(4):                                  # bands from low v (little) to high (index)
        band = fr & (row_v[:, None] > edges[k]) & (row_v[:, None] <= edges[k + 1]) & (col_u[None, :] > u_web)
        rr, cc = np.nonzero(band)
        if len(rr) < 5:
            rr, cc = np.nonzero(fr & (row_v[:, None] > edges[k]) & (row_v[:, None] <= edges[k + 1]))
        cu, cv = col_u[cc], row_v[rr]
        m = fr & (row_v[:, None] > edges[k]) & (row_v[:, None] <= edges[k + 1]) & (col_u[None, :] > u_mcp - 0.01)
        fingers.append(dict(mask=m, u=cu, v=cv, mu=cu.mean(), mv=cv.mean(), area=len(rr)))
    fingers = fingers[::-1]                             # thumb side first: index, middle, ring, little

    def mid_n(uu, vv, reach=0.006):
        near = allh & (np.abs(u - uu) < reach) & (np.abs(v - vv) < reach)
        return float(np.median(n[near])) if near.sum() >= 3 else float(np.median(n[core]))

    def point(uu, vv):
        return wrist + uu * z + vv * y + mid_n(uu, vv) * x

    def axis_of(c, away_from):
        pts = np.stack([c["u"], c["v"]], 1)
        ctr = pts.mean(0)
        _, vecs = np.linalg.eigh(np.cov((pts - ctr).T))
        a = vecs[:, 1]
        if (ctr - away_from) @ a < 0:
            a = -a
        t = (pts - ctr) @ a
        return ctr, a, ctr + a * t.min(), ctr + a * t.max()

    palm_ctr = np.array([np.mean(u[core][u[core] < 0.45 * hand_len]), np.mean(v[core])])
    F.bones, F.chains = {}, {}
    for name, c in zip(FINGERS, fingers):
        ctr, a, b0, tip = axis_of(c, palm_ctr)
        if a[0] < 0.9:                                   # the fingers run along the hand
            a = np.array([1.0, 0.0])
        tip = ctr + a * ((np.stack([c["u"], c["v"]], 1) - ctr) @ a).max()
        mcp = ctr + a * ((u_mcp - ctr[0]) / max(a[0], 1e-3))
        span = np.linalg.norm(tip - mcp)
        j1, j2 = mcp + a * 0.45 * span, mcp + a * 0.75 * span
        pts2 = [mcp, j1, j2, tip]
        F.chains[name] = (c, a, pts2)
        segs = ("Proximal", "Intermediate", "Distal")
        for k, seg in enumerate(segs):
            F.bones[S + name + seg] = (point(*pts2[k]), point(*pts2[k + 1]))
    if thumb is not None:
        ctr, a, b0, tip = axis_of(thumb, palm_ctr)
        L = np.linalg.norm(tip - b0)
        cmc = b0 - a * 0.55 * L
        cmc[0] = max(cmc[0], 0.08 * hand_len)
        p1 = b0 + a * 0.05 * L
        p2 = b0 + a * 0.55 * L
        pts2 = [cmc, p1, p2, tip]
        F.chains["Thumb"] = (thumb, a, pts2)
    else:
        # the thumb drawn into the palm: a short one on the thumb's side, pointing ahead
        vmax_palm = v[core].max()
        cmc = np.array([0.12 * hand_len, 0.35 * vmax_palm])
        tip = np.array([0.55 * hand_len, 0.85 * vmax_palm])
        a = (tip - cmc) / np.linalg.norm(tip - cmc)
        pts2 = [cmc, cmc + (tip - cmc) * 0.35, cmc + (tip - cmc) * 0.7, tip]
        F.chains["Thumb"] = (None, a, pts2)
    for k, seg in enumerate(("Metacarpal", "Proximal", "Distal")):
        p = F.chains["Thumb"][2]
        F.bones[S + "Thumb" + seg] = (point(*p[k]), point(*p[k + 1]))
    mid = F.chains["Middle"][2]
    F.mcp_middle = point(*mid[0])
    F.palm = wrist + F.R @ np.array([0.10, 0.0, 0.28]) * hand_len
    F.thumb_found = thumb is not None

    # the weights: every vertex past the knuckle line in its finger's band (the bands run across the
    # whole hand, so the webbing between two fingers bends with them), the thumb's region to the
    # thumb; down each finger's bones by how far along it lies, blended in at the knuckle
    weights = {b: np.zeros(len(P), np.float32) for b in F.bones}
    labels = np.zeros(shape, np.int16)
    order = list(FINGERS) + ["Thumb"]
    thumb_lab = np.zeros(shape, bool)
    if F.chains["Thumb"][0] is not None:
        thumb_lab = ndimage.binary_dilation(F.chains["Thumb"][0]["mask"], _disk(2.5))
    pix = to_px(u, v)
    ci = np.clip(pix[:, 0].astype(int), 0, shape[1] - 1)
    ri = np.clip(pix[:, 1].astype(int), 0, shape[0] - 1)
    inside = (pix[:, 0] >= 0) & (pix[:, 0] < shape[1]) & (pix[:, 1] >= 0) & (pix[:, 1] < shape[0])
    in_thumb = inside & thumb_lab[ri, ci]
    uv = np.stack([u, v], 1)
    # which band: by the separators across the hand (index is the highest v), softly: a vertex near
    # a gap shares the two fingers beside it (their pivots are close, so the blend stays a smooth
    # crease; smoothing over the mesh's edges had leaked fingertip weights onto the palm along
    # Meshy's long thin triangles, and those vertices flew off as the fingers curled)
    sp = np.array(seps)
    bw_v = 0.22 * float(np.mean(np.diff(np.concatenate([[sp[0] - (sp[1] - sp[0])], sp, [sp[-1] + (sp[-1] - sp[-2])]])))) if len(sp) == 3 else 0.004
    member = np.zeros((len(P), 4), np.float32)            # 0 index .. 3 little
    edges_v = np.concatenate([[-1e9], sp, [1e9]])
    for b_ in range(4):                                   # band b_: 0 little .. 3 index
        lo, hi = edges_v[b_], edges_v[b_ + 1]
        m_ = np.clip((v - (lo - bw_v)) / (2 * bw_v), 0, 1) if lo > -1e8 else np.ones(len(P))
        m_ = m_ * (np.clip(((hi + bw_v) - v) / (2 * bw_v), 0, 1) if hi < 1e8 else 1)
        member[:, 3 - b_] = m_
    member /= np.maximum(member.sum(1, keepdims=True), 1e-6)
    spans = [np.linalg.norm(F.chains[nm][2][3] - F.chains[nm][2][0]) for nm in FINGERS]

    def ramp(t, a_, b_):
        return np.clip((t - a_) / max(b_ - a_, 1e-6), 0, 1)

    for k, name in enumerate(order):
        _, a, pts2 = F.chains[name]
        base, j1, j2, tip = pts2
        span = np.linalg.norm(tip - base)
        t = (uv - base) @ a / span                       # 0 at the knuckle, 1 at the tip
        t1 = np.linalg.norm(j1 - base) / span
        t2 = np.linalg.norm(j2 - base) / span
        if name == "Thumb":
            if F.chains[name][0] is None:
                lat = np.abs((uv - base) @ np.array([-a[1], a[0]]))
                mine = allh & (lat < 0.18 * hand_len) & (t > 0) & (t < 1.2) & (v > 0.25 * v[core].max())
            else:
                mine = allh & in_thumb
            w_on = ramp(t, -0.1, 0.35)                   # the thumb's root moves with the hand
        else:
            mine = allh & ~in_thumb & (member[:, k] > 0) & (t > -0.3)
            w_on = ramp(t, -0.3, 0.15) * member[:, k]    # the knuckle's blend into the hand, shared at the gaps
        # wide blends over the joints: Meshy's low-poly, mostly fused fingers fold like paper when a
        # joint bends at a line; spread over a stretch of the finger they curve
        bw = 0.16
        b1 = ramp(t, t1 - bw, t1 + bw)
        b2 = ramp(t, t2 - bw, t2 + bw)
        segs = ("Metacarpal", "Proximal", "Distal") if name == "Thumb" else ("Proximal", "Intermediate", "Distal")
        S_ = S + name
        weights[S_ + segs[0]] += np.where(mine, w_on * (1 - b1), 0)
        weights[S_ + segs[1]] += np.where(mine, w_on * b1 * (1 - b2), 0)
        weights[S_ + segs[2]] += np.where(mine, w_on * b2, 0)
    # out of what Meshy gave the hand bone (the hand keeps the rest)
    total = sum(weights.values())
    over = total > 1
    for b in weights:
        weights[b] = (np.where(over, weights[b] / np.maximum(total, 1e-6), weights[b]) * wh).astype(np.float32)
    F.weights = weights
    for k, name in enumerate(order):
        c = F.chains[name][0]
        if c is not None:
            labels[c["mask"]] = k + 1

    if debug:
        img = np.zeros(shape + (3,), np.float32)
        img[sil] = (0.25, 0.25, 0.25)
        img[palm] = (0.45, 0.4, 0.35)
        cols = [(0.9, 0.3, 0.3), (0.3, 0.9, 0.3), (0.3, 0.4, 0.95), (0.9, 0.85, 0.2), (0.9, 0.4, 0.9)]
        for k in range(len(order)):
            img[labels == k + 1] = np.array(cols[k]) * 0.8
        for name in order:
            for p in F.chains[name][2]:
                c_, r_ = to_px(p[0], p[1])
                img[max(0, int(r_) - 1):int(r_) + 2, max(0, int(c_) - 1):int(c_) + 2] = (1, 1, 1)
        os.makedirs(os.path.dirname(debug), exist_ok=True)
        im = bpy.data.images.new(os.path.basename(debug), shape[1], shape[0], alpha=False)
        im.pixels.foreach_set(np.concatenate([img, np.ones(shape + (1,), np.float32)], -1).ravel())
        im.filepath_raw = debug
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)
    return F
