"""Signed distance fields in numpy, meshed with OpenVDB.

Every body part, garment, hair clump and accessory is a tree of SDF nodes:
primitives (spheres, ellipsoids, round cones, round boxes, tori ...) joined
by smooth unions / subtractions so the result reads as one sculpted surface.
Evaluation is culled by axis aligned bounds: a union only evaluates a child
on the slice of the sample lattice its bounds touch, so hundreds of small
primitives (hair clumps, fingers) stay cheap.

Distances are float32 metres, negative inside.  FAR is the value used for
"far outside" where a node was culled.
"""
import math

import numpy as np

F32 = np.float32
FAR = F32(1.0)
_STATE = {"margin": 0.01}


def set_margin(m):
    _STATE["margin"] = float(m)


def margin():
    return _STATE["margin"]


def _v3(a):
    return np.asarray(a, dtype=np.float64).reshape(3)


# ---------------------------------------------------------------------------
# smooth booleans (Inigo Quilez, quadratic polynomial)
# ---------------------------------------------------------------------------
def smin(a, b, k):
    if k <= 0.0:
        return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * (k * 0.25)


def smax(a, b, k):
    if k <= 0.0:
        return np.maximum(a, b)
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.maximum(a, b) + h * h * (k * 0.25)


def _slice(vals, lo, hi):
    i0 = int(np.searchsorted(vals, lo, "left"))
    i1 = int(np.searchsorted(vals, hi, "right"))
    return i0, i1


def _bcast(xs, ys, zs):
    return xs[:, None, None], ys[None, :, None], zs[None, None, :]


class Node:
    lo = np.full(3, -1e9)
    hi = np.full(3, 1e9)

    def ev(self, X, Y, Z):
        raise NotImplementedError

    def box(self, xs, ys, zs):
        X, Y, Z = _bcast(xs, ys, zs)
        r = self.ev(X, Y, Z)
        shape = (len(xs), len(ys), len(zs))
        r = np.asarray(r, F32)
        if r.shape != shape:
            r = np.broadcast_to(r, shape).copy()
        return r

    # composition sugar
    def __or__(self, other):
        return Union([self, other])

    def offset(self, t):
        return Offset(self, t)

    def bounds(self):
        return self.lo.copy(), self.hi.copy()


def _mask(node, X, Y, Z, e):
    return ((X >= node.lo[0] - e) & (X <= node.hi[0] + e) & (Y >= node.lo[1] - e) &
            (Y <= node.hi[1] + e) & (Z >= node.lo[2] - e) & (Z <= node.hi[2] + e))


# ---------------------------------------------------------------------------
# primitives
# ---------------------------------------------------------------------------
class Sphere(Node):
    def __init__(self, c, r):
        self.c = _v3(c)
        self.r = float(r)
        self.lo = self.c - self.r
        self.hi = self.c + self.r

    def ev(self, X, Y, Z):
        c = self.c
        return np.sqrt((X - c[0]) ** 2 + (Y - c[1]) ** 2 + (Z - c[2]) ** 2) - self.r


def rot_matrix(R):
    if R is None:
        return None
    return np.asarray(R, dtype=np.float64).reshape(3, 3)


def _local(X, Y, Z, c, R):
    """Coordinates relative to centre c in the frame whose axes are the
    columns of R (q = R^T (p - c))."""
    dx, dy, dz = X - c[0], Y - c[1], Z - c[2]
    if R is None:
        return dx, dy, dz
    return (R[0, 0] * dx + R[1, 0] * dy + R[2, 0] * dz,
            R[0, 1] * dx + R[1, 1] * dy + R[2, 1] * dz,
            R[0, 2] * dx + R[1, 2] * dy + R[2, 2] * dz)


def _rot_bounds(c, ext, R):
    """World AABB of a box with local half extents ext rotated by R."""
    if R is None:
        return c - ext, c + ext
    w = np.abs(R) @ ext
    return c - w, c + w


class Ellipsoid(Node):
    """Approximate ellipsoid distance (IQ); R columns = local axes."""

    def __init__(self, c, radii, R=None):
        self.c = _v3(c)
        self.r = _v3(radii)
        self.R = rot_matrix(R)
        self.lo, self.hi = _rot_bounds(self.c, self.r, self.R)

    def ev(self, X, Y, Z):
        qx, qy, qz = _local(X, Y, Z, self.c, self.R)
        rx, ry, rz = self.r
        k0 = np.sqrt((qx / rx) ** 2 + (qy / ry) ** 2 + (qz / rz) ** 2)
        k1 = np.sqrt((qx / (rx * rx)) ** 2 + (qy / (ry * ry)) ** 2 + (qz / (rz * rz)) ** 2)
        k1 = np.maximum(k1, 1e-9)
        return k0 * (k0 - 1.0) / k1


class RoundCone(Node):
    """Capsule with different end radii (exact, IQ)."""

    def __init__(self, a, b, ra, rb):
        self.a = _v3(a)
        self.b = _v3(b)
        self.ra = float(ra)
        self.rb = float(rb)
        if np.linalg.norm(self.b - self.a) < 1e-6:
            self.b = self.a + np.array([0, 0, 1e-5])
        rmax = max(self.ra, self.rb)
        self.lo = np.minimum(self.a - self.ra, self.b - self.rb)
        self.hi = np.maximum(self.a + self.ra, self.b + self.rb)
        del rmax

    def ev(self, X, Y, Z):
        a, b, r1, r2 = self.a, self.b, self.ra, self.rb
        ba = b - a
        l2 = float(ba @ ba)
        rr = r1 - r2
        a2 = l2 - rr * rr
        il2 = 1.0 / l2
        px, py, pz = X - a[0], Y - a[1], Z - a[2]
        y = px * ba[0] + py * ba[1] + pz * ba[2]
        z = y - l2
        qx = px * l2 - ba[0] * y
        qy = py * l2 - ba[1] * y
        qz = pz * l2 - ba[2] * y
        x2 = qx * qx + qy * qy + qz * qz
        y2 = y * y * l2
        z2 = z * z * l2
        k = math.copysign(1.0, rr) * rr * rr * x2 if rr != 0 else 0.0 * x2
        if a2 <= 0:  # one sphere swallows the other
            return np.minimum(np.sqrt(px * px + py * py + pz * pz) - r1,
                              np.sqrt((X - b[0]) ** 2 + (Y - b[1]) ** 2 + (Z - b[2]) ** 2) - r2)
        c1 = np.sign(z) * a2 * z2 > k
        c2 = np.sign(y) * a2 * y2 < k
        d_mid = (np.sqrt(np.maximum(x2 * a2 * il2, 0.0)) + y * rr) * il2 - r1
        d1 = np.sqrt(x2 + z2) * il2 - r2
        d2 = np.sqrt(x2 + y2) * il2 - r1
        return np.where(c1, d1, np.where(c2, d2, d_mid))


def Capsule(a, b, r):
    return RoundCone(a, b, r, r)


class FlatCone(Node):
    """Round cone whose cross section is squashed along `nvec` by `flat`
    (0 < flat <= 1): flat ribbons for hair clumps, brows, straps."""

    def __init__(self, a, b, ra, rb, nvec, flat=0.5):
        self.a = _v3(a)
        self.b = _v3(b)
        t = self.b - self.a
        L = np.linalg.norm(t)
        if L < 1e-6:
            t = np.array([0, 0, 1e-5])
            self.b = self.a + t
            L = 1e-5
        t = t / L
        n = _v3(nvec)
        n = n - t * (n @ t)
        if np.linalg.norm(n) < 1e-6:
            n = np.array([1.0, 0, 0]) if abs(t[0]) < 0.9 else np.array([0, 1.0, 0])
            n = n - t * (n @ t)
        n = n / np.linalg.norm(n)
        bvec = np.cross(t, n)
        self.R = np.stack([bvec, n, t], axis=1)  # local x = binormal, y = flat axis, z = tangent
        self.L = L
        self.ra = float(ra)
        self.rb = float(rb)
        self.flat = float(flat)
        self._cone = RoundCone((0, 0, 0), (0, 0, L), ra, rb)
        r = max(ra, rb)
        ext = np.array([r, r * self.flat, L * 0.5 + r])
        cen = (self.a + self.b) * 0.5
        self.lo, self.hi = _rot_bounds(cen, ext, self.R)

    def ev(self, X, Y, Z):
        qx, qy, qz = _local(X, Y, Z, self.a, self.R)
        return self._cone.ev(qx, qy / self.flat, qz) * self.flat


class RoundBox(Node):
    def __init__(self, c, half, r=0.0, R=None):
        self.c = _v3(c)
        self.h = _v3(half)
        self.rad = float(r)
        self.R = rot_matrix(R)
        self.lo, self.hi = _rot_bounds(self.c, self.h, self.R)

    def ev(self, X, Y, Z):
        qx, qy, qz = _local(X, Y, Z, self.c, self.R)
        r = self.rad
        ax = np.abs(qx) - (self.h[0] - r)
        ay = np.abs(qy) - (self.h[1] - r)
        az = np.abs(qz) - (self.h[2] - r)
        out = np.sqrt(np.maximum(ax, 0) ** 2 + np.maximum(ay, 0) ** 2 + np.maximum(az, 0) ** 2)
        inside = np.minimum(np.maximum(np.maximum(ax, ay), az), 0)
        return out + inside - r


class Torus(Node):
    """Torus in the local XY plane of R (axis = local Z)."""

    def __init__(self, c, major, minor, R=None):
        self.c = _v3(c)
        self.M = float(major)
        self.m = float(minor)
        self.R = rot_matrix(R)
        ext = np.array([major + minor, major + minor, minor])
        self.lo, self.hi = _rot_bounds(self.c, ext, self.R)

    def ev(self, X, Y, Z):
        qx, qy, qz = _local(X, Y, Z, self.c, self.R)
        q = np.sqrt(qx * qx + qy * qy) - self.M
        return np.sqrt(q * q + qz * qz) - self.m


class CappedTorus(Node):
    """Arc of a torus: local XY plane, symmetric about +Y, half angle `ang`."""

    def __init__(self, c, major, minor, ang, R=None):
        self.c = _v3(c)
        self.M = float(major)
        self.m = float(minor)
        self.sc = (math.sin(ang), math.cos(ang))
        self.R = rot_matrix(R)
        ext = np.array([major + minor, major + minor, minor])
        self.lo, self.hi = _rot_bounds(self.c, ext, self.R)

    def ev(self, X, Y, Z):
        qx, qy, qz = _local(X, Y, Z, self.c, self.R)
        qx = np.abs(qx)
        s, c = self.sc
        k = np.where(c * qx > s * qy, qx * s + qy * c, np.sqrt(qx * qx + qy * qy))
        return np.sqrt(np.maximum(qx * qx + qy * qy + qz * qz + self.M * self.M - 2.0 * self.M * k, 0)) - self.m


class Plane(Node):
    """n . p - d  (negative on the side opposite to n)."""

    def __init__(self, n, d=None, point=None, lo=None, hi=None):
        n = _v3(n)
        self.n = n / np.linalg.norm(n)
        if point is not None:
            d = float(self.n @ _v3(point))
        self.d = float(d)
        self.lo = np.full(3, -1e9) if lo is None else _v3(lo)
        self.hi = np.full(3, 1e9) if hi is None else _v3(hi)

    def ev(self, X, Y, Z):
        n = self.n
        return X * n[0] + Y * n[1] + Z * n[2] - self.d


class Cylinder(Node):
    """Infinite cylinder around the line (a, u)."""

    def __init__(self, a, u, r, lo=None, hi=None):
        self.a = _v3(a)
        u = _v3(u)
        self.u = u / np.linalg.norm(u)
        self.r = float(r)
        self.lo = np.full(3, -1e9) if lo is None else _v3(lo)
        self.hi = np.full(3, 1e9) if hi is None else _v3(hi)

    def ev(self, X, Y, Z):
        a, u = self.a, self.u
        px, py, pz = X - a[0], Y - a[1], Z - a[2]
        t = px * u[0] + py * u[1] + pz * u[2]
        qx, qy, qz = px - u[0] * t, py - u[1] * t, pz - u[2] * t
        return np.sqrt(qx * qx + qy * qy + qz * qz) - self.r


class Func(Node):
    """Arbitrary field function f(X, Y, Z) with given bounds."""

    def __init__(self, f, lo=None, hi=None):
        self.f = f
        self.lo = np.full(3, -1e9) if lo is None else _v3(lo)
        self.hi = np.full(3, 1e9) if hi is None else _v3(hi)

    def ev(self, X, Y, Z):
        return self.f(X, Y, Z)


# ---------------------------------------------------------------------------
# composites
# ---------------------------------------------------------------------------
class Union(Node):
    """Smooth union; items are nodes or (node, k) pairs; k blends the item
    into everything before it."""

    def __init__(self, items, k=0.0):
        self.items = []
        for it in items:
            if it is None:
                continue
            if isinstance(it, tuple):
                self.items.append((it[0], float(it[1])))
            else:
                self.items.append((it, float(k)))
        self._update()

    def _update(self):
        if not self.items:
            self.lo = np.zeros(3)
            self.hi = np.zeros(3)
            self._reach = []
            return
        self.lo = np.min([n.lo - k for n, k in self.items], axis=0)
        self.hi = np.max([n.hi + k for n, k in self.items], axis=0)
        # how far outside its bounds an item still matters: its own blend, plus the widest blend of
        # any item after it (a later wide blend mixes it in from further away; culling it there
        # made the field jump, e.g. the cranium under the forehead's blend)
        # (only the later items that overlap it count)
        LO = np.array([n.lo for n, _ in self.items], np.float64)
        HI = np.array([n.hi for n, _ in self.items], np.float64)
        K = np.array([k for _, k in self.items], np.float64)
        reach = []
        for i in range(len(K)):
            kj = K[i:]
            e = (K[i] + kj)[:, None]
            near = np.all(LO[i] - e <= HI[i:] + kj[:, None], axis=1) & np.all(LO[i:] - kj[:, None] <= HI[i] + e, axis=1)
            reach.append(float(K[i] + kj[near].max()))
        self._reach = reach

    def add(self, node, k=0.0):
        self.items.append((node, float(k)))
        self._update()
        return self

    def box(self, xs, ys, zs):
        res = np.full((len(xs), len(ys), len(zs)), FAR, F32)
        m = margin()
        for (c, k), r in zip(self.items, self._reach):
            e = r + m
            i0, i1 = _slice(xs, c.lo[0] - e, c.hi[0] + e)
            j0, j1 = _slice(ys, c.lo[1] - e, c.hi[1] + e)
            k0, k1 = _slice(zs, c.lo[2] - e, c.hi[2] + e)
            if i1 <= i0 or j1 <= j0 or k1 <= k0:
                continue
            sub = c.box(xs[i0:i1], ys[j0:j1], zs[k0:k1])
            r = res[i0:i1, j0:j1, k0:k1]
            res[i0:i1, j0:j1, k0:k1] = smin(r, sub, k)
        return res

    def ev(self, X, Y, Z):
        X, Y, Z = np.broadcast_arrays(X, Y, Z)
        res = np.full(X.shape, FAR, F32)
        m = margin()
        for (c, k), r in zip(self.items, self._reach):
            msk = _mask(c, X, Y, Z, r + m)
            if not msk.any():
                continue
            sub = np.asarray(c.ev(X[msk], Y[msk], Z[msk]), F32)
            sub = np.broadcast_to(sub, res[msk].shape)
            res[msk] = smin(res[msk], sub, k)
        return res


class Subtract(Node):
    """base minus cutter, smooth by k."""

    def __init__(self, base, cutter, k=0.0):
        self.base = base
        self.cutters = [(cutter, float(k))] if not isinstance(cutter, list) else [(c, float(k)) for c in cutter]
        self.lo, self.hi = base.lo.copy(), base.hi.copy()

    def add(self, cutter, k=0.0):
        self.cutters.append((cutter, float(k)))
        return self

    def box(self, xs, ys, zs):
        res = self.base.box(xs, ys, zs)
        if not res.flags.writeable:
            res = res.copy()
        m = margin()
        for c, k in self.cutters:
            e = k + m
            i0, i1 = _slice(xs, c.lo[0] - e, c.hi[0] + e)
            j0, j1 = _slice(ys, c.lo[1] - e, c.hi[1] + e)
            k0, k1 = _slice(zs, c.lo[2] - e, c.hi[2] + e)
            if i1 <= i0 or j1 <= j0 or k1 <= k0:
                continue
            sub = c.box(xs[i0:i1], ys[j0:j1], zs[k0:k1])
            r = res[i0:i1, j0:j1, k0:k1]
            res[i0:i1, j0:j1, k0:k1] = smax(r, -sub, k)
        return res

    def ev(self, X, Y, Z):
        X, Y, Z = np.broadcast_arrays(X, Y, Z)
        res = np.asarray(self.base.ev(X, Y, Z), F32)
        res = np.broadcast_to(res, X.shape).copy()
        m = margin()
        for c, k in self.cutters:
            msk = _mask(c, X, Y, Z, k + m)
            if not msk.any():
                continue
            sub = np.asarray(c.ev(X[msk], Y[msk], Z[msk]), F32)
            res[msk] = smax(res[msk], -sub, k)
        return res


class Intersect(Node):
    def __init__(self, a, b, k=0.0):
        self.a, self.b, self.k = a, b, float(k)
        self.lo = np.maximum(a.lo, b.lo)
        self.hi = np.minimum(a.hi, b.hi)

    def ev(self, X, Y, Z):
        return smax(self.a.ev(X, Y, Z), self.b.ev(X, Y, Z), self.k)

    def box(self, xs, ys, zs):
        return smax(self.a.box(xs, ys, zs), self.b.box(xs, ys, zs), self.k)


class Neg(Node):
    """Complement: -child (unbounded)."""

    def __init__(self, node):
        self.node = node
        self.lo = np.full(3, -1e9)
        self.hi = np.full(3, 1e9)

    def ev(self, X, Y, Z):
        return -np.asarray(self.node.ev(X, Y, Z), F32)

    def box(self, xs, ys, zs):
        return -self.node.box(xs, ys, zs)


class Max(Node):
    """Sharp/smooth intersection of many nodes; bounds = intersection."""

    def __init__(self, nodes, k=0.0):
        self.nodes = list(nodes)
        self.k = float(k)
        self.lo = np.max([n.lo for n in self.nodes], axis=0)
        self.hi = np.min([n.hi for n in self.nodes], axis=0)

    def ev(self, X, Y, Z):
        r = self.nodes[0].ev(X, Y, Z)
        for n in self.nodes[1:]:
            r = smax(r, n.ev(X, Y, Z), self.k)
        return r


class Min(Node):
    """Sharp/smooth union evaluated everywhere (for unbounded regions)."""

    def __init__(self, nodes, k=0.0):
        self.nodes = list(nodes)
        self.k = float(k)
        self.lo = np.min([n.lo for n in self.nodes], axis=0)
        self.hi = np.max([n.hi for n in self.nodes], axis=0)

    def ev(self, X, Y, Z):
        r = self.nodes[0].ev(X, Y, Z)
        for n in self.nodes[1:]:
            r = smin(r, n.ev(X, Y, Z), self.k)
        return r


class Clip(Node):
    """max(base, fn(X, Y, Z)): cut a region out of a (culled) base node."""

    def __init__(self, base, fn):
        self.base, self.fn = base, fn
        self.lo, self.hi = base.lo.copy(), base.hi.copy()

    def ev(self, X, Y, Z):
        return np.maximum(np.asarray(self.base.ev(X, Y, Z), F32), np.asarray(self.fn(X, Y, Z), F32))

    def box(self, xs, ys, zs):
        X, Y, Z = _bcast(xs, ys, zs)
        return np.maximum(self.base.box(xs, ys, zs), np.asarray(self.fn(X, Y, Z), F32))


class Offset(Node):
    def __init__(self, node, t):
        self.node, self.t = node, float(t)
        e = max(self.t, 0.0)
        self.lo, self.hi = node.lo - e, node.hi + e

    def ev(self, X, Y, Z):
        return self.node.ev(X, Y, Z) - self.t

    def box(self, xs, ys, zs):
        return self.node.box(xs, ys, zs) - F32(self.t)


class Displace(Node):
    """node + f(X, Y, Z); amp bounds |f|."""

    def __init__(self, node, f, amp):
        self.node, self.f, self.amp = node, f, float(amp)
        self.lo, self.hi = node.lo - self.amp, node.hi + self.amp

    def ev(self, X, Y, Z):
        return self.node.ev(X, Y, Z) + self.f(X, Y, Z)

    def box(self, xs, ys, zs):
        X, Y, Z = _bcast(xs, ys, zs)
        return self.node.box(xs, ys, zs) + np.asarray(self.f(X, Y, Z), F32)


class Warp(Node):
    """Evaluate node at warped coordinates fn(X, Y, Z) -> (X', Y', Z');
    amp bounds the displacement."""

    def __init__(self, node, fn, amp):
        self.node, self.fn, self.amp = node, fn, float(amp)
        self.lo, self.hi = node.lo - self.amp, node.hi + self.amp

    def ev(self, X, Y, Z):
        X2, Y2, Z2 = self.fn(X, Y, Z)
        X2, Y2, Z2 = np.broadcast_arrays(X2, Y2, Z2)
        return self.node.ev(X2, Y2, Z2)

    def box(self, xs, ys, zs):
        X, Y, Z = _bcast(xs, ys, zs)
        X2, Y2, Z2 = np.broadcast_arrays(*self.fn(X, Y, Z))
        shape = (len(xs), len(ys), len(zs))
        r = np.asarray(self.node.ev(X2, Y2, Z2), F32)
        return np.broadcast_to(r, shape).copy()


class Shell(Node):
    def __init__(self, node, t):
        self.node, self.t = node, float(t)
        self.lo, self.hi = node.lo - self.t, node.hi + self.t

    def ev(self, X, Y, Z):
        return np.abs(self.node.ev(X, Y, Z)) - self.t

    def box(self, xs, ys, zs):
        return np.abs(self.node.box(xs, ys, zs)) - F32(self.t)


class Bounded(Node):
    """Wrap a node with tighter explicit bounds (for Func-like children)."""

    def __init__(self, node, lo, hi):
        self.node = node
        self.lo, self.hi = _v3(lo), _v3(hi)

    def ev(self, X, Y, Z):
        return self.node.ev(X, Y, Z)

    def box(self, xs, ys, zs):
        return self.node.box(xs, ys, zs)


# ---------------------------------------------------------------------------
# layered garments over a base (skin) field
# ---------------------------------------------------------------------------
class Layer:
    """A garment layer over the base field S:
        g = smax(S - t(p) - fold(p), region(p), round)
    t is a constant or a function of (X, Y, Z); region is an SDF node
    (negative inside the covered area); fold returns outward displacement
    (metres).  `amp` bounds t + fold."""

    def __init__(self, name, region, t, fold=None, round_k=0.004, amp=None, extra=None):
        self.name = name
        self.region = region
        self.t = t
        self.fold = fold
        self.round_k = float(round_k)
        tmax = t if not callable(t) else 0.03
        self.amp = float(amp) if amp is not None else float(tmax) + 0.01
        self.extra = extra   # optional node unioned to this layer (cuffs, pockets ...)
        self.hull = None     # optional drape hull (loose garments hang off the body)
        self.hull_k = 0.02
        self.lo, self.hi = region.lo.copy(), region.hi.copy()

    def value(self, S, X, Y, Z):
        X, Y, Z = np.broadcast_arrays(X, Y, Z)
        S = np.broadcast_to(S, X.shape)
        t = self.t(X, Y, Z) if callable(self.t) else self.t
        g = np.asarray(S - t, F32)
        if getattr(self, "hull", None) is not None:
            g = smin(g, np.asarray(self.hull.ev(X, Y, Z), F32), self.hull_k)
        band = margin() * 1.2 + 0.004
        if self.fold is not None:
            m = np.abs(g) < band + 0.006
            if m.any():
                g = np.array(g, F32, copy=True)
                g[m] = g[m] - np.asarray(self.fold(X[m], Y[m], Z[m]), F32)
        reg = np.asarray(self.region.ev(X, Y, Z), F32)
        g = smax(g, reg, self.round_k)
        return g


class Layered(Node):
    """Base field plus garment layers; the surface is the min of all.
    classify() names the layer each point lies on."""

    def __init__(self, base, layers=(), extras=()):
        self.base = base
        self.layers = list(layers)
        self.extras = list(extras)    # (name, node, k) unioned at the end
        self.lo, self.hi = base.lo.copy(), base.hi.copy()
        for L in self.layers:
            self.lo = np.minimum(self.lo, base.lo - L.amp)
            self.hi = np.maximum(self.hi, base.hi + L.amp)
        for _, n, k in self.extras:
            self.lo = np.minimum(self.lo, n.lo - k)
            self.hi = np.maximum(self.hi, n.hi + k)

    def box(self, xs, ys, zs):
        S = self.base.box(xs, ys, zs)
        res = S.copy()
        m = margin()
        X, Y, Z = _bcast(xs, ys, zs)
        for L in self.layers:
            e = L.amp + m
            i0, i1 = _slice(xs, max(L.lo[0], self.base.lo[0]) - e, min(L.hi[0], self.base.hi[0]) + e)
            j0, j1 = _slice(ys, max(L.lo[1], self.base.lo[1]) - e, min(L.hi[1], self.base.hi[1]) + e)
            k0, k1 = _slice(zs, max(L.lo[2], self.base.lo[2]) - e, min(L.hi[2], self.base.hi[2]) + e)
            if i1 <= i0 or j1 <= j0 or k1 <= k0:
                continue
            sl = (slice(i0, i1), slice(j0, j1), slice(k0, k1))
            g = L.value(S[sl], X[i0:i1], Y[:, j0:j1], Z[:, :, k0:k1])
            res[sl] = np.minimum(res[sl], g)
        for name, n, k in self.extras:
            e = k + m
            i0, i1 = _slice(xs, n.lo[0] - e, n.hi[0] + e)
            j0, j1 = _slice(ys, n.lo[1] - e, n.hi[1] + e)
            k0, k1 = _slice(zs, n.lo[2] - e, n.hi[2] + e)
            if i1 <= i0 or j1 <= j0 or k1 <= k0:
                continue
            sl = (slice(i0, i1), slice(j0, j1), slice(k0, k1))
            sub = n.box(xs[i0:i1], ys[j0:j1], zs[k0:k1])
            res[sl] = smin(res[sl], sub, k)
        return res

    def layer_values(self, P):
        """Per-layer distances at points P (N,3): dict name -> (N,)."""
        X, Y, Z = P[:, 0].astype(F32), P[:, 1].astype(F32), P[:, 2].astype(F32)
        S = np.asarray(self.base.ev(X, Y, Z), F32)
        out = {"skin": S}
        for L in self.layers:
            out[L.name] = np.asarray(L.value(S, X, Y, Z), F32)
        for name, n, k in self.extras:
            v = np.asarray(n.ev(X, Y, Z), F32)
            out[name] = np.minimum(out[name], v) if name in out else v
        return out

    def ev(self, X, Y, Z):
        X, Y, Z = np.broadcast_arrays(X, Y, Z)
        P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], axis=1)
        vals = self.layer_values(P)
        res = vals["skin"]
        for k, v in vals.items():
            res = np.minimum(res, v)
        return res.reshape(X.shape)


# ---------------------------------------------------------------------------
# noise for organic variation
# ---------------------------------------------------------------------------
def _hash3(ix, iy, iz, seed):
    h = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761)
    h = (h ^ (h >> 13)) * 1274126177
    h = h ^ (h >> 16)
    return (h & 0xFFFF).astype(F32) / F32(65535.0)


def noise3(X, Y, Z, freq, seed=0):
    """Smooth value noise in [-1, 1]."""
    x = np.asarray(X, np.float64) * freq
    y = np.asarray(Y, np.float64) * freq
    z = np.asarray(Z, np.float64) * freq
    x, y, z = np.broadcast_arrays(x, y, z)
    ix, iy, iz = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64), np.floor(z).astype(np.int64)
    fx, fy, fz = x - ix, y - iy, z - iz
    ux, uy, uz = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), fz * fz * (3 - 2 * fz)
    res = 0.0
    for dx in (0, 1):
        wx = ux if dx else 1 - ux
        for dy in (0, 1):
            wy = uy if dy else 1 - uy
            for dz in (0, 1):
                wz = uz if dz else 1 - uz
                res = res + wx * wy * wz * _hash3(ix + dx, iy + dy, iz + dz, seed)
    return (res * 2.0 - 1.0).astype(F32)


# ---------------------------------------------------------------------------
# evaluation helpers
# ---------------------------------------------------------------------------
def eval_points(node, P, chunk=200000, marg=0.01):
    old = margin()
    set_margin(marg)
    P = np.asarray(P, F32).reshape(-1, 3)
    out = np.empty(len(P), F32)
    for s in range(0, len(P), chunk):
        q = P[s:s + chunk]
        r = node.ev(q[:, 0], q[:, 1], q[:, 2])
        out[s:s + chunk] = np.broadcast_to(np.asarray(r, F32), (len(q),))
    set_margin(old)
    return out


def gradient(node, P, h=0.0005):
    P = np.asarray(P, F32)
    g = np.zeros_like(P)
    for i in range(3):
        d = np.zeros(3, F32)
        d[i] = h
        g[:, i] = (eval_points(node, P + d, marg=0.3) - eval_points(node, P - d, marg=0.3)) / (2 * h)
    n = np.linalg.norm(g, axis=1, keepdims=True)
    return g / np.maximum(n, 1e-9)


def project_to_surface(node, P, iters=4):
    """Move points onto the zero set along the gradient."""
    P = np.asarray(P, F32).copy()
    for _ in range(iters):
        d = eval_points(node, P)
        g = gradient(node, P)
        P = P - g * d[:, None]
    return P


def mesh_arrays(node, lo, hi, voxel, slab=40, adaptivity=0.0, band_vox=3.0, log=None):
    """Sample `node` on a lattice over [lo, hi] and extract the zero
    surface with OpenVDB.  Returns (verts (N,3), tris (M,3), quads (K,4)),
    outward facing."""
    import openvdb
    lo = _v3(lo)
    hi = _v3(hi)
    n = np.maximum(np.ceil((hi - lo) / voxel).astype(int) + 1, 2)
    xs = (lo[0] + voxel * np.arange(n[0])).astype(F32)
    ys = (lo[1] + voxel * np.arange(n[1])).astype(F32)
    zs = (lo[2] + voxel * np.arange(n[2])).astype(F32)
    band = F32(band_vox * voxel)
    old = margin()
    set_margin(band_vox * voxel * 1.5)
    grid = openvdb.FloatGrid(float(band))
    for k0 in range(0, n[2], slab):
        k1 = min(n[2], k0 + slab)
        vals = node.box(xs, ys, zs[k0:k1])
        np.clip(vals, -band, band, out=vals)
        grid.copyFromArray(np.ascontiguousarray(vals), (0, 0, k0), 0.0)
        del vals
    set_margin(old)
    pts, tris, quads = grid.convertToPolygons(0.0, float(adaptivity))
    pts = np.asarray(pts, np.float64) * voxel + lo
    tris = np.asarray(tris, np.int64).reshape(-1, 3)
    quads = np.asarray(quads, np.int64).reshape(-1, 4)
    if log:
        log("  vdb %s voxels -> %d verts %d quads %d tris" % ("x".join(map(str, n)), len(pts), len(quads), len(tris)))
    # orientation: make the signed volume positive
    vol = 0.0
    if len(quads):
        a, b, c, d = (pts[quads[:, i]] for i in range(4))
        vol += np.einsum("ij,ij->i", a, np.cross(b, c)).sum() + np.einsum("ij,ij->i", a, np.cross(c, d)).sum()
    if len(tris):
        a, b, c = (pts[tris[:, i]] for i in range(3))
        vol += np.einsum("ij,ij->i", a, np.cross(b, c)).sum()
    if vol < 0:
        quads = quads[:, ::-1]
        tris = tris[:, ::-1]
    return pts.astype(np.float32), tris, quads
