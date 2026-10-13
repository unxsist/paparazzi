"""v3 detail-pass props (docs/art/ASSET_SPEC.md "Detail pass additions"). Origin at the ground centre,
+Y is the front; wall-mounted pieces (wall_sconce, awning_scalloped_4m) have the origin at the wall
attachment point with +Y pointing away from the wall. Budget 8k triangles each."""

import math

from mathutils import Vector

from .core import rng
from . import facade as F
from . import facade3 as G
from . import plants
from . import roofs as R

IRON = "metal_green"


def wet_ring(b, r_in, r_out, wet=0.6, mat="concrete_sidewalk", n=20):
    """Damp sidewalk ring round a planter's foot (sidewalk material a few mm proud, A falls toward the pot)."""
    bm = b.bm
    inner = [bm.verts.new((math.cos(2 * math.pi * k / n) * r_in, math.sin(2 * math.pi * k / n) * r_in, 0.004))
             for k in range(n)]
    mid = [bm.verts.new((math.cos(2 * math.pi * k / n) * (r_in + (r_out - r_in) * 0.4),
                         math.sin(2 * math.pi * k / n) * (r_in + (r_out - r_in) * 0.4), 0.004)) for k in range(n)]
    outer = [bm.verts.new((math.cos(2 * math.pi * k / n) * r_out * (0.85 + 0.3 * ((k * 7) % 5) / 4),
                           math.sin(2 * math.pi * k / n) * r_out * (0.85 + 0.3 * ((k * 3) % 5) / 4), 0.004))
             for k in range(n)]
    for k in range(n):
        k2 = (k + 1) % n
        bm.faces.new((inner[k], inner[k2], mid[k2], mid[k]))
        bm.faces.new((mid[k], mid[k2], outer[k2], outer[k]))
    vs = b._finish(inner + mid + outer, mat)
    for v in inner:
        v[b.l_wet] = wet
    for v in mid:
        v[b.l_wet] = wet * 0.55
    b.decal(vs)


def wet_rect(b, w, l, wet=0.55, mat="concrete_sidewalk", margin=0.35):
    bm = b.bm
    xs = (-w / 2 - margin, -w / 2, w / 2, w / 2 + margin)
    ys = (-l / 2 - margin, -l / 2, l / 2, l / 2 + margin)
    rows = [[bm.verts.new((x, y, 0.004)) for x in xs] for y in ys]
    for j in range(3):
        for i in range(3):
            if i == 1 and j == 1:
                continue
            bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
    vs = b._finish([v for r in rows for v in r], mat)
    for j in (1, 2):
        for i in (1, 2):
            rows[j][i][b.l_wet] = wet
    b.decal(vs)


# --------------------------------------------------------------------------- #
# Street furniture
# --------------------------------------------------------------------------- #

def bollard(b):
    b.meta["bake"] = dict(ao_dist=0.3)
    b.lathe([(0.0, 0.0), (0.15, 0.0), (0.15, 0.06), (0.12, 0.1), (0.1, 0.75), (0.12, 0.8), (0.12, 0.86), (0.1, 0.88),
             (0.11, 0.95), (0.06, 1.02), (0.0, 1.04)], (0, 0, 0), IRON, n=14)
    b.ring(0.1, 0.125, -0.02, 0.02, (0, 0, 0.62), "brass_polished", n=14)
    b.ellipsoid(0.04, (0, 0, 1.05), "brass_polished", n=8, rings=5)


def _bike(b, x, y, rot, frame, seed):
    r = rng(seed)
    with b.at((x, y, 0), rz=rot):
        R_ = 0.34
        for wy in (-0.52, 0.52):
            b.ring(R_ - 0.03, R_, -0.02, 0.02, (0, wy, R_), "rubber_black", n=20, rot=(0, math.pi / 2, 0))
            b.ring(R_ - 0.05, R_ - 0.03, -0.012, 0.012, (0, wy, R_), "chrome_bright", n=20, rot=(0, math.pi / 2, 0))
            for k in range(6):
                a = k * math.pi / 6
                b.box((0.004, 2 * (R_ - 0.05), 0.004), (0, wy, R_), "chrome_smoked", bevel=0, rot=(a, 0, 0))
            b.cyl(0.03, 0.06, (-0.03, wy, R_), "chrome_bright", n=6, axis="X", bevel=0)
        pts = {"bb": (0, -0.05, 0.3), "seat": (0, -0.22, 0.86), "head": (0, 0.38, 0.85), "rear": (0, -0.52, 0.34),
               "front": (0, 0.52, 0.34)}
        tube = 0.02
        for a_, b_ in (("bb", "seat"), ("seat", "head"), ("bb", "head"), ("bb", "rear"), ("seat", "rear"),
                       ("head", "front")):
            b.tube([pts[a_], pts[b_]], tube, frame, sides=6)
        b.tube([(0, -0.25, 0.86), (0, -0.25, 0.93)], 0.014, "chrome_bright", sides=5)
        b.box((0.13, 0.26, 0.05), (0, -0.27, 0.95), "leather_tan", bevel=0.02, seg=1)
        b.tube([(0, 0.36, 0.85), (0, 0.33, 1.0)], 0.014, "chrome_bright", sides=5)
        b.tube([(-0.28, 0.27, 1.02), (-0.1, 0.33, 1.0), (0.1, 0.33, 1.0), (0.28, 0.27, 1.02)], 0.014, "chrome_bright",
               sides=5)
        for sx in (-1, 1):
            b.cyl(0.02, 0.1, (sx * 0.3, 0.26, 1.02), "rubber_black", n=6, axis="X", bevel=0,
                  rot=(0, 0, 0) if sx > 0 else (0, 0, math.pi))
        b.cyl(0.08, 0.02, (0.04, -0.05, 0.3), "chrome_smoked", n=10, axis="X", bevel=0)
        if r.random() < 0.6:
            b.box((0.32, 0.22, 0.2), (0, 0.6, 0.95), "wood_light", bevel=0.01, seg=1)
            plants.puff_bush(b, (0, 0.6, 1.02), 0.1, 0.12, seed + "bk", greens="shrub", flowers="foliage_flowerred",
                             n=2, flower_n=4)


def bike_rack(b):
    b.meta["bake"] = dict(ao_dist=0.5)
    for k in range(3):
        x = -0.9 + k * 0.9
        b.tube([(x, -0.35, 0.0), (x, -0.35, 0.65), (x, -0.25, 0.8), (x, 0.25, 0.8), (x, 0.35, 0.65), (x, 0.35, 0.0)],
               0.03, "metal_galv", sides=8)
        for y in (-0.35, 0.35):
            b.cyl(0.06, 0.02, (x, y, 0), "metal_galvdark", n=8, bevel=0)
    _bike(b, -0.45, 0.0, 0.0, "lacquer_mint", "bk1")
    _bike(b, 0.48, 0.05, 0.05, "lacquer_red", "bk2")


def scooter_parked(b):
    """Retro scooter on its centre stand: lacquered body shell, chrome trim, a cream saddle, a basket."""
    b.meta["bake"] = dict(ao_dist=0.4)
    body = "lacquer_mint"
    R_ = 0.2
    for wy, nm in ((0.55, "f"), (-0.55, "r")):
        b.lathe([(R_ * 0.55, -0.05), (R_ * 0.92, -0.05), (R_, -0.02), (R_, 0.02), (R_ * 0.92, 0.05), (R_ * 0.55, 0.05)],
                (0, wy, R_), "rubber_black", n=16, rot=(0, math.pi / 2, 0), loop=True)
        b.cyl(R_ * 0.56, 0.08, (-0.04, wy, R_), "chrome_bright", n=12, axis="X", bevel=0.01, seg=1)
    # rear body shell, floorboard, leg shield, front mudguard
    b.ellipsoid(0.3, (0, -0.45, 0.45), body, scale=(0.85, 1.35, 0.75), n=14, rings=8)
    b.box((0.36, 0.7, 0.06), (0, 0.05, 0.2), body, bevel=0.03, seg=2)
    b.box((0.3, 0.12, 0.7), (0, 0.42, 0.55), body, bevel=0.05, seg=2, rot=(0.25, 0, 0))
    b.ellipsoid(0.17, (0, 0.55, 0.42), body, scale=(0.9, 1.2, 0.7), n=10, rings=6)
    b.box((0.26, 0.55, 0.09), (0, -0.38, 0.78), "leather_cream", bevel=0.04, seg=2)
    b.tube([(0, 0.48, 0.9), (0, 0.5, 1.05)], 0.025, "chrome_bright", sides=6)
    b.tube([(-0.32, 0.47, 1.06), (0, 0.5, 1.08), (0.32, 0.47, 1.06)], 0.018, "chrome_bright", sides=6)
    for sx in (-1, 1):
        b.cyl(0.022, 0.1, (sx * 0.34, 0.47, 1.06), "rubber_black", n=6, axis="X", bevel=0,
              rot=(0, 0, 0) if sx > 0 else (0, 0, math.pi))
        b.tube([(sx * 0.2, 0.5, 1.08), (sx * 0.25, 0.52, 1.2)], 0.008, "chrome_bright", sides=4)
        b.ellipsoid(0.04, (sx * 0.26, 0.53, 1.23), "mirror", n=6, rings=4, scale=(1, 0.4, 1))
    b.ellipsoid(0.09, (0, 0.6, 1.02), "chrome_bright", n=10, rings=6, scale=(1, 0.8, 0.9))
    b.cyl(0.07, 0.02, (0, 0.67, 1.02), "neon_white", n=10, axis="Y", bevel=0)
    b.box((0.16, 0.05, 0.06), (0, -0.88, 0.5), "neon_red", bevel=0.02, seg=1)
    for sx in (-1, 1):
        b.box((0.03, 0.75, 0.03), (sx * 0.18, -0.3, 0.32), "chrome_bright", bevel=0)
    # centre stand and a wicker basket at the front
    b.tube([(-0.12, -0.1, 0.18), (-0.15, -0.05, 0.0), (0.15, -0.05, 0.0), (0.12, -0.1, 0.18)], 0.012,
           "chrome_smoked", sides=4)
    b.box((0.32, 0.22, 0.2), (0, 0.72, 0.78), "wood_light", bevel=0.03, seg=1)
    plants.puff_bush(b, (0, 0.72, 0.86), 0.1, 0.12, "sc_fl", greens="shrub", flowers="foliage_floweryellow", n=2,
                     flower_n=5)
    b.box((0.22, 0.02, 0.1), (0, -0.9, 0.38), "paint_white", bevel=0.005, seg=1)


def sandwich_board(b):
    b.meta["bake"] = dict(ao_dist=0.3)
    for sy in (-1, 1):
        with b.at((0, sy * 0.16, 0), rx=sy * 0.17):
            b.box((0.62, 0.035, 0.95), (0, 0, 0.472), "wood_dark", bevel=0.012, seg=1)
            b.box((0.52, 0.01, 0.82), (0, sy * 0.022, 0.5), "lacquer_black", bevel=0)
            with b.at((0, sy * 0.029, 0), rz=0 if sy > 0 else math.pi):
                F.text(b, "TODAY", 0.08, 0.0, "paint_white", at=(0, 0.0, 0.84), font=F.FONT_SERIF)
                for k, (txt, m) in enumerate((("LATTE  4", "paint_white"), ("CROISSANT  3", "paint_yellow"),
                                              ("ICED TEA  3", "paint_white"), ("PIE  5", "foliage_bougpink"))):
                    F.text(b, txt, 0.045, 0.0, m, at=(0, 0.0, 0.68 - k * 0.1), font=F.FONT_SANS)
                b.ellipsoid(0.05, (0.15, 0.0, 0.25), "paint_white", n=8, rings=5, scale=(1, 0.05, 0.8))
                b.box((0.12, 0.004, 0.012), (-0.1, 0.0, 0.25), "paint_white", bevel=0)
    b.tube([(-0.28, 0.0, 0.925), (0.28, 0.0, 0.925)], 0.012, "brass_aged", sides=4)


def flower_stand(b):
    """A florist's cart: a wooden barrow with spoked wheels, tiered zinc buckets of flowers, a striped
    canopy, a chalk price board, a watering can and a wet ring round it."""
    b.meta["bake"] = dict(ao_dist=0.5)
    r = rng("florist")
    L, Wd = 1.9, 0.9
    wet_rect(b, L + 0.4, Wd + 0.3, wet=0.55)
    with b.at((0, 0, 0.42)):
        b.box((L, Wd, 0.12), (0, 0, 0.0), "wood_planter", bevel=0.02, seg=1)
        for k in range(int(L / 0.18)):
            b.box((0.15, Wd + 0.02, 0.015), (-L / 2 + 0.09 + k * 0.18, 0, 0.065), "wood_light", bevel=0)
        for sx in (-1, 1):
            b.box((L, 0.04, 0.3), (0, sx * (Wd / 2 - 0.02), 0.2), "lacquer_green", bevel=0.01, seg=1)
        # tiers
        b.box((L - 0.1, 0.3, 0.3), (0, -0.2, 0.22), "wood_planter", bevel=0.01, seg=1)
        blooms = ("foliage_flowerred", "foliage_bougpink", "foliage_floweryellow", "foliage_flowerwhite",
                  "foliage_flowerpurple", "foliage_flowerorange", "foliage_jacaranda")
        k = 0
        for row_, (yy, zz) in enumerate(((0.22, 0.07), (-0.2, 0.37))):
            for i in range(6):
                x = -L / 2 + 0.2 + i * (L - 0.4) / 5
                b.cyl(0.11, 0.24, (x, yy, zz), "metal_galv", n=10, r2=0.13, bevel=0.01, seg=1)
                bl = blooms[k % len(blooms)]
                k += 1
                for j in range(9):
                    a = r.uniform(0, 2 * math.pi)
                    d = r.uniform(0, 0.08)
                    top = (x + math.cos(a) * d * 1.6, yy + math.sin(a) * d * 1.6, zz + r.uniform(0.42, 0.6))
                    b.tube([(x + math.cos(a) * d, yy + math.sin(a) * d, zz + 0.2), top], 0.006, "foliage_grass",
                           sides=3, cap=False)
                    vs = b.blob(top, r.uniform(0.045, 0.06), bl, seed=f"fs{row_}{i}{j}", subdiv=0, amp=0.25)
                    b.sway(vs, lambda co: 0.6)
                for j in range(3):
                    b.card((x + r.uniform(-0.1, 0.1), yy + r.uniform(-0.08, 0.08), zz + 0.3), (0.12, 0.06),
                           "foliage_shrub", (r.uniform(0, 3), r.uniform(0, 3), 0))
    for sx in (-1, 1):
        with b.at((L / 2 - 0.35, sx * (Wd / 2 + 0.05), 0.36)):
            b.ring(0.31, 0.35, -0.025, 0.025, (0, 0, 0), "wood_dark", n=20, rot=(math.pi / 2, 0, 0))
            for k in range(8):
                b.box((0.02, 0.012, 0.62), (0, 0, 0), "wood_dark", bevel=0, rot=(0, k * math.pi / 8, 0))
            b.cyl(0.05, 0.06, (0, -0.03, 0), "brass_aged", n=8, axis="Y", bevel=0)
    for sx in (-1, 1):
        b.box((0.06, 0.06, 0.42), (-L / 2 + 0.15, sx * (Wd / 2 - 0.08), 0.21), "wood_dark", bevel=0.01, seg=1)
    b.tube([(-L / 2, -0.3, 0.6), (-L / 2 - 0.6, -0.3, 0.75)], 0.02, "wood_dark", sides=5)
    b.tube([(-L / 2, 0.3, 0.6), (-L / 2 - 0.6, 0.3, 0.75)], 0.02, "wood_dark", sides=5)
    # canopy on four poles
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.cyl(0.018, 1.45, (sx * (L / 2 - 0.08), sy * (Wd / 2 - 0.05), 0.54), "lacquer_green", n=5, bevel=0)
    F.awning(b, -L / 2 - 0.15, L / 2 + 0.15, 2.05, Wd + 0.3, 0.12, ("fabric_green", "fabric_white"), "fs_aw",
             valance=0.18, scallop=0.2, stripe_w=0.28, arms=False, y0=-(Wd + 0.3) / 2, sides=False)
    with b.at((0, -(Wd / 2 + 0.03), 1.6)):
        b.box((0.9, 0.03, 0.26), (0, 0, 0), "lacquer_black", bevel=0.01, seg=1)
        with b.at((0, -0.017, 0), rz=math.pi):
            F.text(b, "FRESH FLOWERS", 0.07, 0.0, "paint_white", at=(0, 0, 0.01), font=F.FONT_SERIF)
    b.lathe([(0.0, 0.0), (0.12, 0.0), (0.12, 0.22), (0.05, 0.26), (0.0, 0.26)], (0.95, 0.65, 0), "metal_galv", n=10)
    b.tube([(1.05, 0.65, 0.12), (1.25, 0.65, 0.3), (1.3, 0.65, 0.32)], 0.012, "metal_galv", sides=4)


def bird_of_paradise(b, x, y, z, seed, n_leaves=9, n_flowers=4, h=1.0):
    r = rng(seed)
    for k in range(n_leaves):
        a = 2 * math.pi * k / n_leaves + r.uniform(-0.3, 0.3)
        tilt = r.uniform(0.15, 0.55)
        L = h * r.uniform(0.75, 1.1)
        base = Vector((x, y, z))
        d = Vector((math.cos(a) * math.sin(tilt), math.sin(a) * math.sin(tilt), math.cos(tilt)))
        stalk = base + d * L * 0.55
        b.tube([tuple(base), tuple(stalk)], 0.012, "foliage_birdleaf", sides=4, cap=False)
        side = Vector((-math.sin(a), math.cos(a), 0))

        def leaf(u, v, stalk=stalk, d=d, side=side, L=L):
            t = v
            p = stalk + d * L * 0.5 * t + Vector((0, 0, -0.05 * t * t))
            wv = 0.11 * L * math.sin(math.pi * min(1.0, t * 1.05))
            return p + side * (u - 0.5) * 2 * wv + Vector((0, 0, -abs(u - 0.5) * 0.04))
        vs = b.sheet(leaf, 2, 4, "foliage_birdleaf")
        b.sway(vs, lambda co, z0=z: min(1.0, (co.z - z0) / h))
    for k in range(n_flowers):
        a = r.uniform(0, 2 * math.pi)
        p = Vector((x + math.cos(a) * 0.12, y + math.sin(a) * 0.12, z + h * r.uniform(0.7, 0.9)))
        b.tube([(x, y, z), tuple(p)], 0.01, "foliage_birdleaf", sides=4, cap=False)
        with b.at(tuple(p), rz=a):
            b.box((0.2, 0.035, 0.035), (0.08, 0, 0), "foliage_birdleaf", bevel=0.01, seg=1, rot=(0, 0.25, 0))
            for i in range(3):
                b.box((0.05, 0.02, 0.14), (0.05 + i * 0.035, 0, 0.08), "foliage_flowerorange", bevel=0.008, seg=1,
                      rot=(0, -0.35 - i * 0.12, 0), taper=(0.4, 0.4))
            b.box((0.12, 0.018, 0.03), (0.08, 0, 0.04), "foliage_flowerpurple", bevel=0.008, seg=1, rot=(0, -0.2, 0))


def planter_bird_of_paradise(b):
    """Big concrete planter of birds of paradise with a spill of magenta bougainvillea, as in the concept's
    foreground."""
    b.meta["bake"] = dict(ao_dist=0.5)
    W_, L_, H_ = 2.0, 0.9, 0.62
    wet_rect(b, W_ + 0.1, L_ + 0.1, wet=0.5)
    b.box((W_, L_, 0.08), (0, 0, 0.04), "concrete_planter", bevel=0.03, seg=2)
    b.box((W_ - 0.06, L_ - 0.06, H_ - 0.14), (0, 0, 0.08 + (H_ - 0.14) / 2), "concrete_planter", bevel=0.04, seg=2,
          sub=(0.6, 0.6, 0), taper=(1.05, 1.08))
    b.box((W_ + 0.1, L_ + 0.1, 0.08), (0, 0, H_ - 0.04), "concrete_planter", bevel=0.035, seg=2)
    b.box((W_ - 0.12, L_ - 0.12, 0.02), (0, 0, H_ - 0.04), "soil_pot", bevel=0)
    for k, x in enumerate((-0.55, 0.15)):
        bird_of_paradise(b, x, -0.05, H_ - 0.03, f"bop{k}", n_leaves=10, n_flowers=4, h=1.05)
    G.boug_cluster(b, (0.75, 0.2, H_ + 0.15), 0.32, "bopb1")
    G.boug_cluster(b, (0.85, 0.42, H_ - 0.05), 0.24, "bopb2")
    G.boug_cluster(b, (0.6, 0.48, H_ - 0.25), 0.18, "bopb3")
    plants.cushion(b, (-0.85, 0.25, H_ - 0.03), 0.22, "bopc", greens="ivy", flowers="foliage_flowerwhite")


def potted_palm(b):
    """A glazed pot with a small fan palm (doorways, hotel fronts, terraces)."""
    b.meta["bake"] = dict(ao_dist=0.4)
    r = rng("ppalm")
    wet_ring(b, 0.36, 0.6, wet=0.5)
    b.lathe([(0.0, 0.0), (0.24, 0.0), (0.3, 0.08), (0.36, 0.42), (0.38, 0.55), (0.36, 0.6), (0.0, 0.6)], (0, 0, 0),
            "glaze_teal", n=16)
    b.ring(0.33, 0.39, 0.52, 0.6, (0, 0, 0), "glaze_teal", n=16)
    b.cyl(0.33, 0.02, (0, 0, 0.55), "soil_pot", n=12, bevel=0)
    for k in range(3):
        a = k * 2.1 + 0.3
        top = Vector((math.cos(a) * 0.12, math.sin(a) * 0.12, 1.2 + 0.25 * k))
        b.tube([(0, 0, 0.56), tuple(top)], 0.035, "bark_palm", sides=6, taper=lambda t: 1 - 0.3 * t)
        for f in range(7):
            yaw = f * 2 * math.pi / 7 + k
            fan_frond(b, top, yaw, r.uniform(0.5, 0.7), r.uniform(0.2, 0.6), f"pp{k}{f}", radius=0.5, segs=10,
                      droop=0.3)


def fan_frond(b, base, yaw, petiole, rise, seed, radius=0.9, segs=16, mat="foliage_washingtonia", droop=0.35,
              split=True):
    """Palmate (fan) frond: a petiole and a fan of folded leaf segments that split apart and droop at the tips."""
    r = rng(seed)
    base = Vector(base)
    d = Vector((math.cos(yaw) * math.cos(rise), math.sin(yaw) * math.cos(rise), math.sin(rise)))
    tip = base + d * petiole
    b.tube([tuple(base), tuple(tip)], 0.03, "bark_palm", sides=4, cap=False, taper=lambda t: 1 - 0.5 * t)
    side = Vector((-math.sin(yaw), math.cos(yaw), 0))
    up = side.cross(d).normalized()
    span = math.radians(200)
    if not split:
        def fan(u, v):
            ang = (u - 0.5) * span
            rr = radius * v
            fold = (0.035 if int(u * segs) % 2 == 0 else -0.035) * v
            p = tip + d * math.cos(ang) * rr + side * math.sin(ang) * rr + up * fold
            p.z -= droop * radius * v ** 2.2
            return p
        vs = b.sheet(fan, segs, 3, mat)
        b.sway(vs, lambda co, t=tip: min(1.0, (co - tip).length / radius))
        return
    for k in range(segs):
        ang = (k + 0.5) / segs * span - span / 2
        L = radius * r.uniform(0.85, 1.1)
        dd = d * math.cos(ang) + side * math.sin(ang)
        wd = radius * 0.55 * span / segs * 0.6
        perp = dd.cross(up).normalized()

        def strip(u, v, dd=dd, perp=perp, L=L, wd=wd):
            # v along the segment, u across; the outer half splits into a drooping ribbon
            rr = L * v
            w_ = wd * (1.0 - 0.75 * max(0.0, v - 0.45) / 0.55)
            p = tip + dd * rr + perp * (u - 0.5) * 2 * w_ + up * (0.02 - abs(u - 0.5) * 0.06) * v
            p.z -= droop * L * v ** 2.4 * (1.0 + 0.6 * max(0.0, v - 0.55))
            return p
        vs = b.sheet(strip, 1, 3, mat)
        b.sway(vs, lambda co, t=tip, R_=radius: min(1.0, (co - t).length / R_))


def palm_skinny(b):
    """The LA classic: a 20 m Mexican fan palm with a pencil-thin, slightly curved trunk, a crown of drooping
    split fan fronds and a shaggy skirt of dead fronds below it."""
    b.meta["bake"] = dict(ao_dist=1.2)
    r = rng("palm_skinny")
    H = 20.0
    n = 40
    pts = []
    for i in range(n + 1):
        t = i / n
        pts.append(Vector((0.55 * t * t + 0.1 * math.sin(t * 2.4), 0.25 * t * t, t * H)))

    def taper(t):
        return (1.0 - 0.3 * t) * (1.0 + 0.5 * math.exp(-t * H / 0.6))

    vs = b.tube(pts, 0.22, "bark_grey", sides=8, cap=True, taper=taper,
                wobble=lambda i, k: 1.0 + (0.05 if i % 2 else 0.0))
    b.sway(vs, lambda co: 0.25 * (co.z / H) ** 3)
    top = pts[-1]
    # skirt: shaggy dead fronds hanging around the top of the trunk
    for ring_ in range(3):
        for k in range(14):
            a_ = 2 * math.pi * (k + 0.5 * ring_) / 14
            fan_frond(b, top + Vector((0, 0, -0.35 - ring_ * 0.5)), a_, 0.25, -1.25 + ring_ * 0.1,
                      f"psd{ring_}{k}", radius=1.2 + 0.2 * ring_, segs=6, mat="foliage_skirt", droop=0.15, split=True)
    b.ellipsoid(0.24, tuple(top + Vector((0, 0, 0.05))), "bark_palmdark", n=8, rings=5, scale=(1, 1, 1.2))
    for k in range(28):
        a_ = k * 2.39996
        rise = r.uniform(-0.25, 1.05)
        fan_frond(b, top + Vector((0, 0, 0.15)), a_, r.uniform(1.2, 1.7), rise, f"psf{k}", radius=r.uniform(1.3, 1.6),
                  segs=16, mat=r.choice(("foliage_washingtonia", "foliage_washingtonia", "foliage_palm")),
                  droop=0.45)


def jacaranda(b):
    """7 m jacaranda in bloom: a forked grey trunk, spreading limbs and an umbrella of purple flower clumps
    over lacy green, a few blossoms on the ground."""
    b.meta["bake"] = dict(ao_dist=1.2)
    r = rng("jacaranda")
    wet_ring(b, 0.25, 0.9, wet=0.4, mat="soil_mulch")
    trunk = [(0, 0, 0), (0.05, 0.02, 1.0), (0.12, 0.0, 1.9)]
    vs = b.tube(trunk, 0.18, "bark_grey", sides=8, taper=lambda t: 1 - 0.3 * t)
    b.sway(vs, lambda co: 0.0)
    ends = []
    for k in range(5):
        a = k * 2 * math.pi / 5 + r.uniform(-0.3, 0.3)
        reach = r.uniform(1.8, 2.8)
        p1 = (0.12 + math.cos(a) * reach * 0.4, math.sin(a) * reach * 0.4, 1.9 + r.uniform(1.0, 1.6))
        p2 = (0.12 + math.cos(a) * reach, math.sin(a) * reach, p1[2] + r.uniform(0.8, 1.6))
        vs = b.tube([(0.12, 0.0, 1.85), p1, p2], 0.11, "bark_grey", sides=6, taper=lambda t: 1 - 0.65 * t)
        b.sway(vs, lambda co: 0.1 * max(0.0, co.z - 2.0) / 4.0)
        ends.append(Vector(p2))
        for j in range(2):
            q = Vector(p2) + Vector((r.uniform(-0.8, 0.8), r.uniform(-0.8, 0.8), r.uniform(0.2, 0.9)))
            b.tube([tuple(Vector(p1).lerp(Vector(p2), 0.6)), tuple(q)], 0.04, "bark_grey", sides=4)
            ends.append(q)
    # canopy clumps on a dome over the limb ends
    pts = []
    for k in range(38):
        a = k * 2.39996
        rr = 2.9 * math.sqrt((k + 0.5) / 38)
        z = 4.7 + 1.7 * (1 - (rr / 2.9) ** 2) + r.uniform(-0.25, 0.25)
        pts.append(Vector((0.12 + math.cos(a) * rr, math.sin(a) * rr, z)))
    for i, c in enumerate(pts):
        rad = r.uniform(0.8, 1.0)
        core = b.blob(tuple(c), rad * 0.74, "foliage_jacarandadeep" if r.random() < 0.8 else "foliage_fern",
                      seed=f"jc{i}", subdiv=1, amp=0.3, freq=2.6, scale=(1.2, 1.2, 0.8))
        b.soft_normals(core, c)
        b.sway(core, lambda co: 0.6)
        for j in range(int(40 * (rad / 0.9) ** 2)):
            u = r.uniform(-0.3, 1.0)
            th = r.uniform(0, 2 * math.pi)
            s_ = math.sqrt(max(0.0, 1 - u * u))
            d = Vector((s_ * math.cos(th) * 1.2, s_ * math.sin(th) * 1.2, u * 0.8))
            p = c + d * rad * r.uniform(0.8, 1.05)
            m = r.choice(("foliage_jacaranda", "foliage_jacaranda", "foliage_jacarandadeep"))
            nrm = (d.normalized() + Vector((r.uniform(-0.4, 0.4), r.uniform(-0.4, 0.4), 0.3))).normalized()
            vs = b.card_n(tuple(p), (r.uniform(0.1, 0.15), r.uniform(0.09, 0.13)), m, nrm, spin=r.uniform(0, 3.1))
            b.soft_normals(vs, c)
            b.sway(vs, lambda co: 0.85)
    for k in range(40):
        a = r.uniform(0, 2 * math.pi)
        d = r.uniform(0.4, 2.8)
        b.decal(b.card_n((math.cos(a) * d, math.sin(a) * d, 0.006 + k * 0.0001), (0.05, 0.05), "foliage_jacaranda",
                         (0, 0, 1), spin=r.uniform(0, 3)))


def mailbox(b):
    b.meta["bake"] = dict(ao_dist=0.3)
    body = "lacquer_navy"
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box((0.05, 0.05, 0.25), (sx * 0.17, sy * 0.15, 0.125), body, bevel=0.01, seg=1)
    b.box((0.46, 0.42, 0.75), (0, 0, 0.62), body, bevel=0.03, seg=2)
    b.ext([(-0.23 + 0.46 * k / 10, 1.0 + 0.16 * math.sin(math.pi * k / 10)) for k in range(11)][::-1] +
          [(-0.23, 0.98), (0.23, 0.98)][::-1], -0.21, 0.21, body, axis="Y", bevel=0.02, seg=1)
    b.box((0.3, 0.02, 0.06), (0, 0.215, 0.9), "chrome_bright", bevel=0.01, seg=1)
    b.box((0.26, 0.012, 0.02), (0, 0.226, 0.9), "metal_black", bevel=0)
    F.text(b, "MAIL", 0.09, 0.0, "paint_white", at=(0, 0.212, 0.68), font=F.FONT_SANS)
    b.box((0.18, 0.012, 0.12), (0, 0.212, 0.48), "paint_white", bevel=0)
    b.ellipsoid(0.03, (0, 0.215, 0.495), "plastic_red", n=6, rings=4, scale=(1.5, 0.3, 1))


def phone_booth(b):
    """Retro phone booth: lacquered frame, glass panes, a lit TELEPHONE crown, the phone, a folding door."""
    b.meta["bake"] = dict(ao_dist=0.5)
    w, d, h = 0.9, 0.9, 2.3
    fr = "lacquer_red"
    b.box((w + 0.1, d + 0.1, 0.12), (0, 0, 0.06), "concrete_grey", bevel=0.02, seg=1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box((0.07, 0.07, h), (sx * w / 2, sy * d / 2, 0.12 + h / 2), fr, bevel=0.015, seg=1)
    b.box((w + 0.12, d + 0.12, 0.3), (0, 0, h + 0.27), fr, bevel=0.04, seg=2)
    b.box((w + 0.16, d + 0.16, 0.06), (0, 0, h + 0.45), fr, bevel=0.03, seg=1)
    for k in range(4):
        with b.at((0, 0, 0), rz=k * math.pi / 2):
            b.box((w - 0.1, 0.01, 0.16), (0, d / 2 + 0.06, h + 0.27), "neon_white", bevel=0)
            F.text(b, "TELEPHONE", 0.09, 0.0, "metal_black", at=(0, d / 2 + 0.067, h + 0.25), font=F.FONT_SANS)
            if k != 0:
                for zz in (0.12, 0.62, 1.5, h + 0.1):
                    b.box((w - 0.05, 0.05, 0.05), (0, d / 2, zz), fr, bevel=0)
                for i, (z0, z1) in enumerate(((0.65, 1.47), (1.53, h + 0.07))):
                    b.pane(-w / 2 + 0.04, w / 2 - 0.04, z0, z1, d / 2 + 0.005, "glass_shop")
                b.box((w - 0.1, 0.02, 0.5), (0, d / 2 - 0.005, 0.37), fr, bevel=0)
    # folding door on +Y
    for sx in (-1, 1):
        x = sx * w / 4
        for (z0, z1) in ((0.3, 1.2), (1.3, h - 0.05)):
            b.pane(x - w / 4 + 0.05, x + w / 4 - 0.05, z0, z1, d / 2 + 0.035, "glass_shop")
        for zz in (0.18, 1.25, h + 0.02):
            b.box((w / 2 - 0.04, 0.04, 0.06), (x, d / 2 + 0.03, zz), fr, bevel=0)
        b.box((0.04, 0.04, h - 0.1), (x - sx * w / 4 + sx * 0.02, d / 2 + 0.03, 0.17 + (h - 0.1) / 2), fr, bevel=0)
    b.cyl(0.015, 0.1, (0.0, d / 2 + 0.06, 1.1), "chrome_bright", n=6, axis="Y", bevel=0)
    # the phone on the back wall
    b.box((0.25, 0.12, 0.4), (0, -d / 2 + 0.1, 1.35), "metal_black", bevel=0.03, seg=1)
    b.box((0.06, 0.06, 0.22), (0.09, -d / 2 + 0.18, 1.38), "metal_black", bevel=0.02, seg=1)
    b.cyl(0.05, 0.02, (-0.03, -d / 2 + 0.165, 1.42), "chrome_bright", n=10, axis="Y", bevel=0)
    b.box((0.4, 0.3, 0.04), (0, -d / 2 + 0.17, 0.95), "wood_cherry", bevel=0.01, seg=1)
    b.box((0.3, 0.2, 0.06), (0, -d / 2 + 0.17, 1.0), "paint_yellow", bevel=0.01, seg=1)
    b.cyl(0.08, 0.02, (0, 0, h + 0.07), "neon_white", n=10, bevel=0)


def atm(b):
    b.meta["bake"] = dict(ao_dist=0.4)
    b.box((0.75, 0.6, 0.08), (0, 0, 0.04), "concrete_grey", bevel=0.02, seg=1)
    b.box((0.7, 0.55, 1.6), (0, 0, 0.88), "lacquer_navy", bevel=0.05, seg=2)
    b.box((0.74, 0.5, 0.12), (0, 0.03, 1.72), "chrome_bright", bevel=0.03, seg=1)
    F.text(b, "CASH", 0.08, 0.0, "paint_white", at=(0, 0.285, 1.72), font=F.FONT_SANS)
    with b.at((0, 0.28, 1.25), rx=-0.25):
        b.box((0.52, 0.04, 0.36), (0, 0, 0), "chrome_smoked", bevel=0.02, seg=1)
        b.box((0.4, 0.01, 0.26), (0, 0.022, 0.02), "neon_blue", bevel=0)
    with b.at((0, 0.36, 0.95), rx=-1.0):
        b.box((0.5, 0.2, 0.04), (0, 0, 0), "chrome_smoked", bevel=0.01, seg=1)
        for i in range(3):
            for j in range(4):
                b.box((0.05, 0.04, 0.012), (-0.07 + i * 0.07, -0.06 + j * 0.04, 0.025), "plastic_lightgrey", bevel=0)
    b.box((0.25, 0.04, 0.03), (0.12, 0.3, 1.05), "metal_black", bevel=0)
    b.box((0.3, 0.04, 0.04), (0, 0.29, 0.75), "metal_black", bevel=0)
    b.box((0.1, 0.02, 0.1), (-0.25, 0.28, 1.6), "neon_green", bevel=0)


def cafe_umbrella(b):
    b.meta["bake"] = dict(ao_dist=0.4)
    R.umbrella(b, 0.0, 0.0, 0.0, r=1.4, mats=("fabric_mint", "fabric_white"), pole="lacquer_white", h=2.35,
               base="concrete_grey")
    b.cyl(0.32, 0.12, (0, 0, 0), "concrete_grey", n=14, bevel=0.03, seg=1)


def patio_heater(b):
    b.meta["bake"] = dict(ao_dist=0.3)
    b.cyl(0.25, 0.08, (0, 0, 0), "chrome_smoked", n=14, bevel=0.02, seg=1)
    b.lathe([(0.0, 0.0), (0.2, 0.0), (0.2, 0.6), (0.06, 0.66), (0.0, 0.66)], (0, 0, 0.08), "chrome_bright", n=12)
    b.cyl(0.04, 1.4, (0, 0, 0.74), "chrome_bright", n=8, bevel=0)
    b.cyl(0.11, 0.45, (0, 0, 2.1), "neon_orange", n=10, bevel=0)
    for k in range(6):
        a = k * math.pi / 3
        b.cyl(0.008, 0.48, (math.cos(a) * 0.12, math.sin(a) * 0.12, 2.08), "chrome_bright", n=4, bevel=0)
    b.lathe([(0.0, 2.55), (0.12, 2.55), (0.42, 2.65), (0.44, 2.68), (0.12, 2.72), (0.0, 2.74)], (0, 0, 0),
            "chrome_bright", n=16)
    b.box((0.1, 0.06, 0.08), (0.2, 0, 0.8), "metal_black", bevel=0.01, seg=1)


def street_sign(b):
    b.meta["bake"] = dict(ao_dist=0.3)
    b.cyl(0.05, 0.1, (0, 0, 0), "metal_galvdark", n=8, bevel=0)
    b.cyl(0.035, 3.3, (0, 0, 0.0), "metal_galv", n=8, bevel=0)
    b.ellipsoid(0.045, (0, 0, 3.33), "metal_galv", n=6, rings=4)
    for k, (word, rot, z) in enumerate((("Sunset Bay Blvd", 0.0, 3.05), ("Vale Ave", math.pi / 2, 2.8))):
        with b.at((0, 0, z), rz=rot):
            b.box((1.2, 0.03, 0.22), (0.62, 0, 0), "paint_green", bevel=0.012, seg=1)
            b.box((1.14, 0.032, 0.18), (0.62, 0, 0), "paint_green", bevel=0)
            for s in (1, -1):
                with b.at((0.62, s * 0.017, 0), rz=0 if s > 0 else math.pi):
                    F.text(b, word, 0.1, 0.0, "paint_white", at=(0, 0.0, -0.035), font=F.FONT_SANS)
                    b.box((1.12, 0.002, 0.012), (0, 0.0, 0.085), "paint_white", bevel=0)
            b.box((0.08, 0.06, 0.08), (0.0, 0, 0), "metal_galvdark", bevel=0)
    with b.at((0, 0, 2.35)):
        b.box((0.6, 0.02, 0.6), (0, 0.04, 0), "paint_white", bevel=0.02, seg=1, rot=(0, math.pi / 4, 0))
        b.box((0.52, 0.022, 0.52), (0, 0.042, 0), "paint_red", bevel=0, rot=(0, math.pi / 4, 0))
        F.text(b, "STARS", 0.1, 0.0, "paint_white", at=(0, 0.054, 0.06), font=F.FONT_SANS)
        F.text(b, "XING", 0.1, 0.0, "paint_white", at=(0, 0.054, -0.08), font=F.FONT_SANS)
    with b.at((0, 0, 1.6)):
        b.box((0.45, 0.02, 0.6), (0, 0.04, 0), "paint_white", bevel=0.01, seg=1)
        F.text(b, "2 HR", 0.09, 0.0, "paint_red", at=(0, 0.052, 0.16), font=F.FONT_SANS)
        F.text(b, "PARKING", 0.07, 0.0, "paint_green", at=(0, 0.052, 0.02), font=F.FONT_SANS)
        F.text(b, "8AM-6PM", 0.06, 0.0, "paint_green", at=(0, 0.052, -0.12), font=F.FONT_SANS)


def newsstand_kiosk(b):
    """Green lacquered newsstand: a counter window, racks of magazines on both sides, papers in front,
    a scalloped awning, a lit sign on the roof."""
    b.meta["bake"] = dict(ao_dist=0.6)
    r = rng("kiosk")
    W_, D_, H_ = 2.4, 1.6, 2.5
    body = "lacquer_green"
    b.box((W_ + 0.2, D_ + 0.2, 0.1), (0, 0, 0.05), "concrete_grey", bevel=0.02, seg=1)
    b.box((W_, D_, H_), (0, 0, 0.1 + H_ / 2), body, bevel=0.05, seg=2, sub=(1.0, 1.0, 1.0))
    b.box((W_ + 0.3, D_ + 0.3, 0.14), (0, 0, H_ + 0.17), body, bevel=0.05, seg=2)
    b.box((W_ - 0.4, 0.06, 0.4), (0, -0.2, H_ + 0.48), "lacquer_white", bevel=0.03, seg=1)
    b.box((W_ - 0.5, 0.065, 0.3), (0, -0.2, H_ + 0.48), "neon_white", bevel=0)
    for s in (1, -1):
        with b.at((0, -0.2 + s * 0.035, H_ + 0.48), rz=0 if s > 0 else math.pi):
            F.text(b, "NEWS · MAPS · SNACKS", 0.11, 0.0, "lacquer_green", at=(0, 0.0, -0.04), font=F.FONT_SANS)
    # counter window on the front with an interior and a cashier's ledge
    b.box((1.4, 0.06, 0.9), (0, D_ / 2 + 0.01, 1.35), "window_shopwall", bevel=0)
    b.box((1.5, 0.3, 0.06), (0, D_ / 2 + 0.12, 0.92), "wood_cherry", bevel=0.01, seg=1)
    for k in range(6):
        b.box((0.22, 0.04, 0.3), (-0.55 + k * 0.22, D_ / 2 + 0.05, 1.35 + (k % 2) * 0.05),
              r.choice(("plastic_red", "plastic_yellow", "plastic_pink", "plastic_blue")), bevel=0)
    for k in range(4):
        b.box((0.32, 0.22, 0.06 + k * 0.01), (-0.5 + k * 0.33, D_ / 2 + 0.12, 0.96 + k * 0.005),
              "paint_white", bevel=0)
    F.awning(b, -W_ / 2 - 0.1, W_ / 2 + 0.1, H_ + 0.05, 0.7, 0.35, ("fabric_green", "fabric_white"), "ks_aw",
             valance=0.2, scallop=0.22, stripe_w=0.3, y0=D_ / 2 + 0.02, arms=False)
    # magazine racks on the sides
    cols = ("plastic_pink", "plastic_yellow", "plastic_teal", "plastic_red", "plastic_navy", "plastic_cream",
            "plastic_orange", "plastic_green")
    for sx in (-1, 1):
        with b.at((sx * (W_ / 2 + 0.02), 0, 0), rz=-sx * math.pi / 2):
            for row_ in range(5):
                zz = 0.55 + row_ * 0.36
                b.box((D_ - 0.1, 0.12, 0.02), (0, 0.06, zz), "chrome_smoked", bevel=0)
                for k in range(int((D_ - 0.1) / 0.24)):
                    b.box((0.21, 0.015, 0.29), (-D_ / 2 + 0.17 + k * 0.24, 0.08, zz + 0.15), cols[(k + row_ * 3) % 8],
                          bevel=0, rot=(-0.15, 0, 0))
                    b.box((0.17, 0.016, 0.07), (-D_ / 2 + 0.17 + k * 0.24, 0.083, zz + 0.23), "paint_white", bevel=0,
                          rot=(-0.15, 0, 0))
    # newspaper bundles in front
    for k in range(3):
        b.box((0.42, 0.3, 0.18), (-0.6 + k * 0.5, D_ / 2 + 0.45, 0.2), "paint_white", bevel=0.02, seg=1)
        b.box((0.43, 0.02, 0.19), (-0.6 + k * 0.5, D_ / 2 + 0.45, 0.2), "rubber_black", bevel=0)
    b.box((0.25, 0.15, 0.3), (1.0, D_ / 2 + 0.3, 0.25), "plastic_blue", bevel=0.02, seg=1)
    G.sconce(b, W_ / 2 - 0.15, 2.2, mat="brass_polished", style="globe", y=D_ / 2)


def fire_escape_4f(b):
    """Four-landing fire escape for apartment fronts and backs. Origin at the wall base, centred on the
    landings; +Y is away from the wall. Landings at 4.9, 8.0, 11.1, 14.2 m (the apartments' floors)."""
    b.meta["bake"] = dict(ao_dist=0.5, ground=False)
    from .buildings import fire_escape_front
    fire_escape_front(b, -1.2, 1.2, [4.9 + k * 3.1 for k in range(4)], "fe4f")


def wall_sconce(b):
    """Brass wall lantern with a glowing glass (neon_bulb). Origin at the wall plate, +Y out of the wall."""
    b.meta["bake"] = dict(ao_dist=0.2, ground=False)
    G.sconce(b, 0.0, 0.0, style="lantern")


def awning_scalloped_4m(b):
    """4 m striped awning with a scalloped valance, frame and arms. Origin at the centre of the wall bar
    (hang it at the top of a shop window); it projects 1.4 m along +Y and drops 0.6 m."""
    b.meta["bake"] = dict(ao_dist=0.5, ground=False)
    F.awning(b, -2.0, 2.0, 0.0, 1.4, 0.6, ("fabric_red", "fabric_white"), "aw4", valance=0.28, scallop=0.3,
             stripe_w=0.33)


GENERATORS = {
    "bollard": bollard,
    "bike_rack": bike_rack,
    "scooter_parked": scooter_parked,
    "sandwich_board": sandwich_board,
    "flower_stand": flower_stand,
    "planter_bird_of_paradise": planter_bird_of_paradise,
    "potted_palm": potted_palm,
    "palm_skinny": palm_skinny,
    "jacaranda": jacaranda,
    "mailbox": mailbox,
    "phone_booth": phone_booth,
    "atm": atm,
    "cafe_umbrella": cafe_umbrella,
    "patio_heater": patio_heater,
    "street_sign": street_sign,
    "newsstand_kiosk": newsstand_kiosk,
    "fire_escape_4f": fire_escape_4f,
    "wall_sconce": wall_sconce,
    "awning_scalloped_4m": awning_scalloped_4m,
}
