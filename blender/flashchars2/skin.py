"""Skin weights from labelled SDF parts.

Each vertex gets label weights from the distance to every label's parts
(soft-min, so the shoulder blends torso into arm and the groin blends torso
into leg), and within a label smooth weights along the label's bone chain
(blend widths at the joints).  Fingers of one hand compete exclusively so a
finger never drags its neighbour.  The result is smoothed over the mesh and
limited to four influences."""
import numpy as np

from . import sdf as S
from . import skeleton as SK
from . import util as U

BONE_INDEX = {b: i for i, b in enumerate(SK.BONES)}


def label_distances(parts, P, labels=None):
    out = {}
    by_label = {}
    for p in parts:
        if labels is not None and p.label not in labels:
            continue
        by_label.setdefault(p.label, []).append(p.node)
    for lab, nodes in by_label.items():
        u = S.Union(nodes)
        out[lab] = S.eval_points(u, P, marg=0.05)
    return out


def _smooth01(e0, e1, x):
    return U.smoothstep(e0, e1, x)


def chain_weights(P, chain):
    """(N, len(bones)) weights along a chain.  joints are z values (floats)
    or points; widths are the blend half widths at the internal joints."""
    bones, joints, widths = chain
    n = len(bones)
    if np.isscalar(joints[0]) or np.asarray(joints[0]).ndim == 0:
        t = P[:, 2].astype(np.float64)
        T = np.asarray(joints, np.float64)
    else:
        J = np.asarray(joints, np.float64)
        seg = J[1:] - J[:-1]
        L = np.linalg.norm(seg, axis=1)
        T = np.concatenate([[0.0], np.cumsum(L)])
        best_d = np.full(len(P), np.inf)
        t = np.zeros(len(P))
        for i in range(len(seg)):
            u = np.clip(((P - J[i]) @ seg[i]) / max(L[i] ** 2, 1e-12), 0.0, 1.0)
            q = J[i] + u[:, None] * seg[i]
            d = np.linalg.norm(P - q, axis=1)
            # extend beyond the chain ends linearly
            if i == 0:
                uu = ((P - J[i]) @ seg[i]) / max(L[i] ** 2, 1e-12)
                u = np.where(uu < 0, uu, u)
            if i == len(seg) - 1:
                uu = ((P - J[i]) @ seg[i]) / max(L[i] ** 2, 1e-12)
                u = np.where(uu > 1, uu, u)
            better = d < best_d - 1e-9
            best_d = np.where(better, d, best_d)
            t = np.where(better, T[i] + u * L[i], t)
    W = np.zeros((len(P), n))
    s = [np.ones(len(P))]
    for i in range(1, n):
        s.append(_smooth01(T[i] - widths[i - 1], T[i] + widths[i - 1], t))
    s.append(np.zeros(len(P)))
    for i in range(n):
        W[:, i] = s[i] * (1.0 - s[i + 1]) if i < n - 1 else s[i]
    if n > 1:
        W[:, 0] = 1.0 - s[1]
    return W


def compute(P, parts, chains, tau, exclusive_groups=(), labels=None):
    """Bone weight matrix (N, len(SK.BONES))."""
    P = np.asarray(P, np.float64)
    dist = label_distances(parts, P, labels)
    labs = [l for l in dist if l in chains]
    if not labs:
        raise ValueError("no labels with chains")
    D = np.stack([dist[l] for l in labs], axis=1).astype(np.float64)
    for grp in exclusive_groups:
        idx = [i for i, l in enumerate(labs) if l in grp]
        if len(idx) > 1:
            sub = D[:, idx]
            win = np.argmin(sub, axis=1)
            for j, col in enumerate(idx):
                D[:, col] = np.where(win == j, D[:, col], np.inf)
    dmin = np.min(D, axis=1, keepdims=True)
    Wl = np.exp(-(D - dmin) / tau)
    Wl[Wl < 0.03] = 0.0
    Wl /= np.sum(Wl, axis=1, keepdims=True)
    out = np.zeros((len(P), len(SK.BONES)))
    for i, lab in enumerate(labs):
        m = Wl[:, i] > 0
        if not m.any():
            continue
        bones = chains[lab][0]
        cw = chain_weights(P[m], chains[lab])
        for j, b in enumerate(bones):
            out[m, BONE_INDEX[b]] += Wl[m, i] * cw[:, j]
    return out


def smooth(W, edges, iters=3, alpha=0.5, pin=None):
    """Laplacian smoothing of weights over mesh edges."""
    if len(edges) == 0:
        return W
    a, b = edges[:, 0], edges[:, 1]
    deg = np.bincount(a, minlength=len(W)) + np.bincount(b, minlength=len(W))
    deg = np.maximum(deg, 1)[:, None]
    for _ in range(iters):
        acc = np.zeros_like(W)
        np.add.at(acc, a, W[b])
        np.add.at(acc, b, W[a])
        Wn = (1 - alpha) * W + alpha * acc / deg
        if pin is not None:
            Wn[pin] = W[pin]
        W = Wn
    return W


def limit(W, k=4, eps=0.01):
    W = np.where(W < eps, 0.0, W)
    if W.shape[1] > k:
        idx = np.argsort(-W, axis=1)[:, k:]
        np.put_along_axis(W, idx, 0.0, axis=1)
    s = np.sum(W, axis=1, keepdims=True)
    bad = s[:, 0] <= 0
    if bad.any():
        W[bad, BONE_INDEX["Hips"]] = 1.0
        s = np.sum(W, axis=1, keepdims=True)
    return W / s


def rigid(n, bone):
    W = np.zeros((n, len(SK.BONES)))
    W[:, BONE_INDEX[bone]] = 1.0
    return W


def write_groups(obj, W):
    """Vertex groups from the weight matrix (quantised to 1/1000)."""
    obj.vertex_groups.clear()
    Wq = np.round(W * 1000.0).astype(np.int32)
    for j, b in enumerate(SK.BONES):
        col = Wq[:, j]
        nz = np.nonzero(col)[0]
        if len(nz) == 0:
            continue
        vg = obj.vertex_groups.new(name=b)
        vals = col[nz]
        order = np.argsort(vals)
        nz, vals = nz[order], vals[order]
        cuts = np.nonzero(np.diff(vals))[0] + 1
        for grp_idx, grp_val in zip(np.split(nz, cuts), np.split(vals, cuts)):
            vg.add(grp_idx.tolist(), float(grp_val[0]) / 1000.0, "REPLACE")
