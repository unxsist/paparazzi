"""Greenery: puff-cluster bushes, cushions, agaves, flowers, palms, topiary, bougainvillea.

Foliage is soft and rounded (Pixar-like): bushes are clusters of lumpy puffs with lighter tops and
darker undersides, sway weights (COLOR_0.A) rise from 0 at the stem to 1 at the tips.
"""

import math

from mathutils import Vector

from .core import rng

GREENS = {
    "shrub": ("foliage_shrub", "foliage_shrubdark"),
    "boxwood": ("foliage_boxwood", "foliage_shrubdark"),
    "topiary": ("foliage_topiary", "foliage_shrubdark"),
    "ivy": ("foliage_ivy", "foliage_shrubdark"),
    "bougleaf": ("foliage_bougleaf", "foliage_shrubdark"),
}


def puff_bush(b, c, radius, height, seed, greens="shrub", flowers=None, n=None, sway_k=0.4, flower_n=None,
              subdiv=1):
    """A rounded bush made of overlapping lumpy puffs sitting on c (ground point)."""
    r = rng(seed)
    light, dark = GREENS.get(greens, (greens, greens))
    n = n or r.randint(4, 6)
    c = Vector(c)
    tops = []
    for i in range(n):
        if i == 0:
            d = Vector((0, 0, 0.55))
        else:
            a = r.uniform(0, 2 * math.pi)
            el = r.uniform(0.05, 0.9)
            d = Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el) * 0.8 + 0.2))
        p = c + Vector((d.x * radius * 0.55, d.y * radius * 0.55, height * 0.32 + d.z * height * 0.38))
        pr = radius * r.uniform(0.42, 0.6)
        mat = light if p.z - c.z > height * 0.45 or r.random() < 0.3 else dark
        vs = b.blob(p, pr, mat, seed=f"{seed}p{i}", subdiv=subdiv, amp=0.18, freq=2.6,
                    scale=(1.0, 1.0, 0.85), flat_bottom=c.z - p.z + 0.02)
        b.sway(vs, lambda co, z0=c.z, h=height: max(0.0, min(1.0, (co.z - z0) / h)) * sway_k)
        tops.append((p, pr))
    if flowers:
        fn = flower_n or r.randint(6, 11)
        for k in range(fn):
            p, pr = tops[r.randrange(len(tops))]
            a = r.uniform(0, 2 * math.pi)
            el = r.uniform(0.2, 1.2)
            q = p + Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))) * pr * 0.95
            vs = b.blob(q, r.uniform(0.04, 0.07) * max(1.0, radius / 0.4), flowers, seed=f"{seed}f{k}", subdiv=0,
                        amp=0.25)
            b.sway(vs, lambda co: sway_k)
    return tops


def cushion(b, c, radius, seed, greens="ivy", flowers=None, height=None):
    """Low groundcover mound: two or three flat puffs."""
    r = rng(seed)
    light, dark = GREENS.get(greens, (greens, greens))
    c = Vector(c)
    h = height or radius * 0.5
    for i in range(r.randint(2, 3)):
        off = Vector((r.uniform(-1, 1) * radius * 0.5, r.uniform(-1, 1) * radius * 0.35, 0))
        pr = radius * r.uniform(0.55, 0.75)
        vs = b.blob(c + off + Vector((0, 0, h * 0.25)), pr, light if i else dark, seed=f"{seed}c{i}", subdiv=1,
                    amp=0.28, freq=3.0, scale=(1.25, 1.0, h / pr), flat_bottom=-h * 0.25 + 0.01)
        b.sway(vs, lambda co: 0.15)
    if flowers:
        for k in range(r.randint(3, 6)):
            q = c + Vector((r.uniform(-1, 1) * radius * 0.8, r.uniform(-1, 1) * radius * 0.5, h * 0.75))
            b.blob(q, r.uniform(0.035, 0.055), flowers, seed=f"{seed}f{k}", subdiv=0, amp=0.25)


def agave(b, cx, cy, z, size, seed, mat="foliage_agave", n=None):
    """Rosette of thick pointed leaves."""
    r = rng(seed)
    n = n or r.randint(9, 12)
    for i in range(n):
        a = 2 * math.pi * i / n + r.uniform(-0.2, 0.2)
        tilt = r.uniform(0.25, 1.05)
        Lf = size * r.uniform(0.75, 1.1) * (1.1 - tilt * 0.25)
        w = Lf * 0.2

        def leaf(u, v, a=a, tilt=tilt, Lf=Lf, w=w):
            t = u
            rad = Lf * t * math.sin(tilt + 0.35)
            hgt = Lf * t * math.cos(tilt + 0.35) - (t ** 2) * Lf * 0.18 * tilt
            ww = w * (1 - t) ** 0.7 * (v - 0.5) * 2
            fold = (0.5 - abs(v - 0.5)) * w * 0.5 * (1 - t)
            x = math.cos(a) * rad - math.sin(a) * ww
            y = math.sin(a) * rad + math.cos(a) * ww
            return Vector((cx + x, cy + y, z + hgt + fold))

        vs = b.sheet(leaf, 4, 2, mat)
        b.sway(vs, lambda co, z0=z, s=size: min(1.0, (co.z - z0) / (s * 0.8)) * 0.3)


def grass_tuft(b, cx, cy, z, seed, n=6, h=0.4, mat="foliage_grass"):
    r = rng(seed)
    for k in range(n):
        a = r.uniform(0, 2 * math.pi)
        hh = h * r.uniform(0.7, 1.2)
        base = Vector((cx + r.uniform(-0.08, 0.08), cy + r.uniform(-0.08, 0.08), z - 0.01))
        tip = base + Vector((math.cos(a) * hh * 0.45, math.sin(a) * hh * 0.45, hh))
        side = Vector((-math.sin(a), math.cos(a), 0))
        vs = b.sheet(lambda u, v, base=base, tip=tip, side=side: base.lerp(tip, v) + side * (u - 0.5) * 0.07 * (1 - v)
                     + Vector((0, 0, -0.06 * v * v)), 1, 2, mat)
        b.sway(vs, lambda co, z0=z, hh=hh: min(1.0, (co.z - z0) / hh))


# --------------------------------------------------------------------------- #
# Palms
# --------------------------------------------------------------------------- #

def _frond(b, base, yaw, length, rise, droop, width, seed, mat="foliage_palm", segs=10, twist=0.0, dry=False,
           leaflets=20):
    """Pinnate frond: an arching rachis with two rows of drooping strap leaflets (a V seen end-on)."""
    r = rng(seed)
    c, s = math.cos(yaw), math.sin(yaw)
    p0 = Vector((0, 0, 0))
    p1 = Vector((length * 0.55, 0, length * rise))
    p2 = Vector((length * 0.98, 0, -length * droop))

    def spine(t):
        return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t * t * p2

    def W(p):
        return Vector(base) + Vector((p.x * c - p.y * s, p.x * s + p.y * c, p.z))

    L0 = Vector(base)
    # rachis
    pts = [W(spine(t)) for t in (0.0, 0.3, 0.6, 1.0)]
    vs = b.tube([tuple(p) for p in pts], 0.03 if not dry else 0.022, "bark_palm", sides=3,
                taper=lambda t: 1 - 0.75 * t, cap=False)
    b.sway(vs, lambda co: min(1.0, (co - L0).length / length))
    bm = b.bm
    new = []
    hang = 0.42 if not dry else 0.95
    for i in range(leaflets):
        t = 0.1 + 0.88 * (i + 0.5) / leaflets
        sp = spine(t)
        tan = (spine(min(1.0, t + 0.02)) - spine(max(0.0, t - 0.02))).normalized()
        side0 = Vector((0, 1, 0))
        down = tan.cross(side0).normalized()
        if down.z > 0:
            down = -down
        Lf = width * 4.2 * math.sin(math.pi * (0.15 + 0.8 * t)) * r.uniform(0.85, 1.1)
        wl = width * 0.42 * (1 - 0.4 * t)
        for sgn in (-1, 1):
            d = (side0 * sgn * (1 - hang * 0.5) + down * hang + tan * 0.35).normalized()
            d = Vector((d.x, d.y, d.z - 0.12 * t))
            d.normalize()
            q0 = sp
            q1 = sp + d * Lf
            nrm = d.cross(tan).normalized()
            wv = tan * wl
            quad = [q0 - wv * 0.5, q0 + wv * 0.5, q1 + wv * 0.15 + nrm * 0.0, q1 - wv * 0.15]
            mid = (q0 + q1) / 2 + Vector((0, 0, -0.04 * Lf))
            verts = [bm.verts.new(W(v)) for v in (quad[0], quad[1], mid + wv * 0.4, mid - wv * 0.4)]
            tip = bm.verts.new(W(q1 + Vector((0, 0, -0.05 * Lf))))
            f1 = bm.faces.new((verts[0], verts[1], verts[2], verts[3]))
            f2 = bm.faces.new((verts[3], verts[2], tip))
            new += verts + [tip]
    vs = b._finish(new, mat)
    b.sway(vs, lambda co: min(1.0, ((co - L0).length / length) ** 1.1))


def palm(b, height, trunk_r, frond_len, n_fronds, seed, lean=(0.5, 0.15), dry=5, rings_every=0.22):
    r = rng(seed)
    # trunk: gentle S-curve and lean, flared base, ringed leaf scars
    n = max(12, int(height / rings_every))
    pts = []
    for i in range(n + 1):
        t = i / n
        lx = lean[0] * t * t + 0.12 * math.sin(t * 3.1 + 0.5) * t
        ly = lean[1] * t * t + 0.08 * math.sin(t * 2.3 + 1.0) * t
        pts.append(Vector((lx, ly, t * height)))
    top = pts[-1]

    def taper(t):
        flare = 1.0 + 0.55 * math.exp(-t * height / 0.5)
        return (1.0 - 0.32 * t) * flare

    def wob(i, k):
        ring = 1.0 if i % 2 == 0 else 0.86
        return ring * (1.0 + 0.04 * math.sin(k * 2.1 + i * 0.7))

    vs = b.tube(pts, trunk_r, "bark_palm", sides=8, cap=True, taper=taper, wobble=wob)
    b.sway(vs, lambda co, h=height: 0.15 * max(0.0, (co.z / h)) ** 3)
    # leaf-scar bands: every other ring in the darker bark, a little grime in the grooves
    dark = b.mi("bark_palmdark")
    for f in {f for v in vs for f in v.link_faces}:
        zc = sum(v.co.z for v in f.verts) / len(f.verts)
        if int(zc / (height / n)) % 2 == 1 and len(f.verts) == 4:
            f.material_index = dark
    for v in vs:
        ring = int(round(v.co.z / (height / n)))
        v[b.l_gadd] = 0.5 if ring % 2 else 0.05
    # darker band near the crown (the boot)
    boot_pts = [pts[-1] - Vector((0, 0, 0.9)), pts[-1] - Vector((0, 0, 0.3)), pts[-1] + Vector((0, 0, 0.25))]
    vs = b.tube([tuple(p) for p in boot_pts], trunk_r * 0.95, "bark_palmdark", sides=8,
                taper=lambda t: 1.0 + 0.45 * math.sin(math.pi * min(1.0, t * 1.1)))
    b.sway(vs, lambda co: 0.15)
    crown = top + Vector((0, 0, 0.2))
    # dry skirt
    for i in range(dry):
        yaw = r.uniform(0, 2 * math.pi)
        _frond(b, crown - Vector((0, 0, 0.3)), yaw, frond_len * r.uniform(0.55, 0.7), -0.3, r.uniform(0.7, 1.0),
               frond_len * 0.11, f"{seed}d{i}", mat="foliage_palmdry", dry=True, leaflets=9)
    # living fronds in two tiers
    base_yaw = r.uniform(0, 2 * math.pi)
    for i in range(n_fronds):
        tier = i % 3
        yaw = base_yaw + i * 2.39996 + r.uniform(-0.15, 0.15)          # golden angle
        if tier == 0:
            rise, droop, L = r.uniform(0.32, 0.45), r.uniform(-0.05, 0.1), frond_len * r.uniform(0.85, 1.0)
        elif tier == 1:
            rise, droop, L = r.uniform(0.2, 0.3), r.uniform(0.15, 0.3), frond_len * r.uniform(0.95, 1.1)
        else:
            rise, droop, L = r.uniform(0.08, 0.16), r.uniform(0.35, 0.5), frond_len * r.uniform(0.9, 1.05)
        mat = "foliage_palm" if r.random() < 0.6 else "foliage_palmdark"
        _frond(b, crown, yaw, L, rise, droop, frond_len * r.uniform(0.1, 0.12), f"{seed}f{i}", mat=mat,
               leaflets=16)
    # a cluster of dates under the crown
    for i in range(r.randint(2, 4)):
        a = r.uniform(0, 2 * math.pi)
        c = crown + Vector((math.cos(a) * trunk_r * 1.3, math.sin(a) * trunk_r * 1.3, -0.45))
        vs = b.blob(tuple(c), trunk_r * 0.55, "wood_light", seed=f"{seed}dt{i}", subdiv=1, amp=0.25,
                    scale=(1, 1, 1.4))
        b.sway(vs, lambda co: 0.2)


def palm_tall(b):
    b.meta["bake"] = dict(ao_dist=0.8)
    palm(b, 11.0, 0.27, 4.4, 16, "palm_tall", lean=(0.6, 0.2), dry=5, rings_every=0.3)


def palm_medium(b):
    b.meta["bake"] = dict(ao_dist=0.7)
    palm(b, 7.0, 0.25, 3.6, 14, "palm_medium", lean=(0.35, -0.25), dry=4, rings_every=0.26)


GENERATORS = {
    "palm_tall": palm_tall,
    "palm_medium": palm_medium,
}
