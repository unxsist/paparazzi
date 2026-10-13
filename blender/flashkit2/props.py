"""Street furniture and props. Origin at the ground centre (Godot places them at sidewalk level),
+Y is the front. Budget 3k triangles each."""

import math

from mathutils import Vector

from .core import circle, rng
from . import facade as F
from . import plants
from . import roofs as R
from . import facade3 as G

IRON = "metal_green"


# --------------------------------------------------------------------------- #
# lamp_ornate: dark green cast-iron double lamp, 5 m
# --------------------------------------------------------------------------- #

def lamp_ornate(b):
    b.meta["bake"] = dict(ao_dist=0.4)
    b.meta["views"] = [dict(eye=(3.0, 0.6, 2.6), target=(0.0, 0.34, 2.6), lens=50, suffix="banner_px"),
                       dict(eye=(-3.0, 0.6, 2.6), target=(0.0, 0.34, 2.6), lens=50, suffix="banner_nx")]
    # octagonal base with mouldings
    b.lathe([(0.0, 0.0), (0.3, 0.0), (0.3, 0.08), (0.26, 0.12), (0.25, 0.3), (0.21, 0.36), (0.2, 0.62),
             (0.24, 0.66), (0.24, 0.72), (0.16, 0.8), (0.13, 1.05), (0.15, 1.1), (0.15, 1.16), (0.0, 1.16)],
            (0, 0, 0), IRON, n=8, phase=math.pi / 8)
    # fluted column (12 sides) with rings
    b.lathe([(0.105, 1.15), (0.085, 1.3), (0.075, 3.75), (0.0, 3.75)], (0, 0, 0), IRON, n=12, close_bottom=False)
    for z in (1.3, 2.6, 3.7):
        b.ring(0.07, 0.11, -0.025, 0.025, (0, 0, z), IRON, n=12)
    # capital
    b.lathe([(0.0, 3.72), (0.09, 3.72), (0.14, 3.85), (0.17, 3.95), (0.17, 4.0), (0.08, 4.04), (0.0, 4.06)],
            (0, 0, 0), IRON, n=12)
    # cross arm with scrolls
    arm = 0.58
    b.tube([(-arm, 0, 4.12), (-arm * 0.6, 0, 4.0), (0, 0, 3.98), (arm * 0.6, 0, 4.0), (arm, 0, 4.12)], 0.035, IRON,
           sides=6)
    for sx in (-1, 1):
        pts = []
        for i in range(14):
            t = i / 13
            a = t * 1.7 * math.pi
            rr = 0.16 * (1 - 0.65 * t)
            pts.append((sx * (0.12 + arm * 0.45 * t + 0.0) + sx * math.sin(a) * rr * 0.4, 0.0,
                        3.62 + t * 0.32 + (1 - math.cos(a)) * rr * 0.5))
        b.tube(pts, 0.018, IRON, sides=5)
        # lantern: cap, frosted glowing globe, finial, and a little collar
        x = sx * arm
        b.lathe([(0.0, 4.1), (0.06, 4.1), (0.075, 4.16), (0.05, 4.22), (0.0, 4.22)], (x, 0, 0), IRON, n=10)
        b.lathe([(0.05, 4.2), (0.13, 4.28), (0.17, 4.42), (0.16, 4.58), (0.1, 4.68), (0.0, 4.7)], (x, 0, 0),
                "neon_bulb", n=12)
        b.lathe([(0.0, 4.66), (0.12, 4.66), (0.15, 4.71), (0.06, 4.8), (0.03, 4.9), (0.0, 4.98)], (x, 0, 0), IRON,
                n=10)
        b.ellipsoid(0.03, (x, 0, 5.0), IRON, n=6, rings=4)
    # centre finial
    b.lathe([(0.0, 4.02), (0.05, 4.04), (0.03, 4.3), (0.06, 4.36), (0.0, 4.5)], (0, 0, 0), IRON, n=8)
    # banner arm with a small pennant
    b.tube([(0.0, 0.07, 3.3), (0.0, 0.6, 3.3)], 0.016, IRON, sides=5)
    b.tube([(0.0, 0.07, 2.2), (0.0, 0.6, 2.2)], 0.016, IRON, sides=5)
    b.sheet(lambda u, v: Vector((0.012 * math.sin(v * 6), 0.1 + 0.48 * u, 2.25 + 1.0 * v - 0.04 * math.sin(math.pi * u))),
            2, 3, "fabric_red")
    b.box((0.012, 0.14, 0.14), (0.012, 0.34, 2.95), "fabric_cream", bevel=0, rot=(math.pi / 4, 0, 0))
    b.box((0.012, 0.14, 0.14), (-0.012, 0.34, 2.95), "fabric_cream", bevel=0, rot=(math.pi / 4, 0, 0))
    for s_ in (1, -1):
        # F.text faces +Y in its frame; turn it so each side's lettering faces outward (+X / -X)
        with b.at((s_ * 0.016, 0.34, 2.55), rz=-s_ * math.pi / 2):
            F.text(b, "SUNSET", 0.075, 0.0, "fabric_cream", at=(0, 0, 0.06), font=F.FONT_SANS)
            F.text(b, "BAY", 0.1, 0.0, "fabric_cream", at=(0, 0, -0.07), font=F.FONT_SANS)


# --------------------------------------------------------------------------- #
# traffic_light: pole, three-lamp head, pedestrian head; lamps as child objects
# --------------------------------------------------------------------------- #

def traffic_light(b):
    b.meta["bake"] = dict(ao_dist=0.4)
    pole = "metal_galvdark"
    b.lathe([(0.0, 0.0), (0.2, 0.0), (0.2, 0.06), (0.14, 0.12), (0.12, 0.35), (0.0, 0.35)], (0, 0, 0), pole, n=10)
    b.cyl(0.085, 4.05, (0, 0, 0.3), pole, n=10, r2=0.07, bevel=0)
    b.cyl(0.09, 0.08, (0, 0, 4.33), pole, n=10, r2=0.04, bevel=0.01, seg=1)
    # vehicle head on top, facing +Y: housing, back plate, visors
    hz = 3.55
    with b.at((0, 0.22, hz)):
        b.box((0.36, 0.28, 1.05), (0, 0, 0.0), "metal_yellow", bevel=0.04, seg=2)
        b.box((0.56, 0.03, 1.25), (0, -0.16, 0.0), "metal_black", bevel=0.02, seg=1)
        for i, (name, mat) in enumerate((("red", "neon_red"), ("amber", "neon_orange"), ("green", "neon_green"))):
            z = 0.33 - i * 0.33
            b.cyl(0.13, 0.04, (0, 0.14, z), "metal_black", n=12, axis="Y", bevel=0)
            # visor: open half tube
            b.sheet(lambda u, v, z=z: Vector((math.cos(math.pi * u) * 0.145, 0.16 + 0.22 * v,
                                              z + math.sin(math.pi * u) * 0.145)), 6, 1, "metal_black", thickness=0.012)
            lamp = b.child(name, (0, 0.22 + 0.17, hz + z))
            lamp.cyl(0.11, 0.025, (0, -0.012, 0), mat, n=14, axis="Y", bevel=0.006, seg=1)
    # bracket to the pole
    b.box((0.12, 0.25, 0.12), (0, 0.08, hz + 0.3), pole, bevel=0.01, seg=1)
    b.box((0.12, 0.25, 0.12), (0, 0.08, hz - 0.3), pole, bevel=0.01, seg=1)
    # pedestrian head, facing +X at 2.7 m
    pz = 2.6
    with b.at((0.24, 0, pz)):
        b.box((0.3, 0.34, 0.62), (0, 0, 0), "metal_yellow", bevel=0.03, seg=2)
        for i, (name, mat) in enumerate((("dont_walk", "neon_orange"), ("walk", "neon_white"))):
            z = 0.14 - i * 0.29
            b.box((0.02, 0.28, 0.25), (0.16, 0, z), "metal_black", bevel=0)
            b.sheet(lambda u, v, z=z: Vector((0.17 + 0.12 * v, -0.15 + 0.3 * u, z + 0.14)), 1, 1, "metal_black",
                    thickness=0.012)
            lamp = b.child(name, (0.24 + 0.175, 0, pz + z))
            if name == "walk":
                # a little walking figure
                lamp.box((0.01, 0.05, 0.1), (0, 0, 0.0), mat, bevel=0)
                lamp.ellipsoid(0.025, (0, 0, 0.08), mat, n=6, rings=4)
                lamp.box((0.01, 0.025, 0.09), (0, -0.03, -0.08), mat, bevel=0, rot=(0.4, 0, 0))
                lamp.box((0.01, 0.025, 0.09), (0, 0.03, -0.08), mat, bevel=0, rot=(-0.4, 0, 0))
            else:
                lamp.box((0.01, 0.1, 0.12), (0, 0, -0.01), mat, bevel=0.005, seg=1)
                for k in range(4):
                    lamp.box((0.01, 0.018, 0.06), (0, -0.04 + k * 0.027, 0.07), mat, bevel=0)
    b.box((0.2, 0.08, 0.08), (0.12, 0, pz), pole, bevel=0.01, seg=1)
    # push button and street name blade
    b.box((0.1, 0.08, 0.16), (0, 0.11, 1.1), "metal_yellow", bevel=0.015, seg=1)
    b.cyl(0.025, 0.02, (0, 0.15, 1.12), "metal_black", n=8, axis="Y", bevel=0)
    with b.at((0, 0, 4.45)):
        b.box((1.3, 0.03, 0.26), (0.0, 0, 0.0), "paint_green", bevel=0.01, seg=1)
        F.text(b, "Sunset Bay Bl", 0.13, 0.0, "paint_white", at=(0, 0.017, 0.0), font=F.FONT_SANS)
        with b.at((0, 0, 0), rz=math.pi):
            F.text(b, "Sunset Bay Bl", 0.13, 0.0, "paint_white", at=(0, 0.017, 0.0), font=F.FONT_SANS)


# --------------------------------------------------------------------------- #
# Small street furniture
# --------------------------------------------------------------------------- #

def parking_meter(b):
    b.meta["bake"] = dict(ao_dist=0.3)
    b.cyl(0.08, 0.04, (0, 0, 0), "metal_galvdark", n=8, bevel=0.01, seg=1)
    b.cyl(0.035, 0.98, (0, 0, 0.02), "metal_dark", n=8, bevel=0)
    with b.at((0, 0, 1.0)):
        b.box((0.16, 0.13, 0.08), (0, 0, 0.04), "metal_galv", bevel=0.02, seg=1)
        b.box((0.2, 0.16, 0.24), (0, 0, 0.2), "metal_galv", bevel=0.04, seg=2)
        b.lathe([(0.1, 0.0), (0.1, 0.05), (0.06, 0.13), (0.0, 0.15)], (0, 0, 0.31), "glass_shop", n=12,
                scale_xy=(1.0, 0.8))
        b.box((0.13, 0.02, 0.07), (0, 0.08, 0.26), "glass_car", bevel=0)
        b.box((0.05, 0.02, 0.012), (0, 0.083, 0.17), "metal_black", bevel=0)
        b.box((0.11, 0.02, 0.04), (0, 0.083, 0.12), "metal_red", bevel=0.005, seg=1)
        b.box((0.06, 0.04, 0.06), (0.08, 0.04, 0.12), "metal_black", bevel=0.01, seg=1)


def trash_can_metal(b):
    """Slatted dark green steel can with a liner and a rounded lid."""
    b.meta["bake"] = dict(ao_dist=0.35)
    r0 = 0.3
    b.ring(r0 - 0.03, r0 + 0.02, 0.0, 0.08, (0, 0, 0), IRON, n=18)
    b.ring(r0 - 0.03, r0 + 0.02, 0.0, 0.06, (0, 0, 0.5), IRON, n=18)
    b.ring(r0 - 0.03, r0 + 0.03, 0.0, 0.07, (0, 0, 0.93), IRON, n=18)
    n = 18
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        b.box((0.045, 0.02, 0.88), (math.cos(a) * r0, math.sin(a) * r0, 0.5), IRON, bevel=0.006, seg=1,
              rot=(0, 0, a + math.pi / 2))
    b.cyl(r0 - 0.04, 0.9, (0, 0, 0.05), "plastic_black", n=14, bevel=0, cap=True)
    b.lathe([(0.0, 1.0), (r0 + 0.04, 1.0), (r0 + 0.04, 1.03), (r0 * 0.85, 1.1), (0.16, 1.14), (0.0, 1.16)],
            (0, 0, 0), IRON, n=18)
    b.box((0.2, 0.08, 0.06), (0, 0, 1.18), IRON, bevel=0.02, seg=1)
    # a bit of rubbish peeking out
    b.box((0.18, 0.12, 0.05), (0.08, 0.05, 0.96), "plastic_white", bevel=0.01, seg=1, rot=(0.3, 0.2, 0.5))


def newspaper_box(b):
    b.meta["bake"] = dict(ao_dist=0.3)
    b.box((0.36, 0.36, 0.1), (0, 0, 0.32), "metal_dark", bevel=0.01, seg=1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.cyl(0.018, 0.3, (sx * 0.14, sy * 0.14, 0.0), "metal_dark", n=6, bevel=0)
    with b.at((0, 0, 0.37)):
        b.box((0.48, 0.42, 0.62), (0, 0, 0.31), "metal_red", bevel=0.03, seg=2)
        b.box((0.5, 0.44, 0.06), (0, 0, 0.64), "metal_red", bevel=0.025, seg=2)
        b.box((0.36, 0.02, 0.3), (0, 0.21, 0.42), "glass_shop", bevel=0)
        b.box((0.4, 0.03, 0.34), (0, 0.205, 0.42), "metal_dark", bevel=0.01, seg=1)
        b.box((0.3, 0.015, 0.2), (0, 0.199, 0.42), "paint_white", bevel=0)
        F.text(b, "DAILY STAR", 0.055, 0.006, "paint_white", at=(0, 0.215, 0.16))
        b.box((0.1, 0.04, 0.12), (0.17, 0.2, 0.62), "metal_galv", bevel=0.01, seg=1)
        b.box((0.16, 0.04, 0.03), (0, 0.22, 0.24), "metal_galv", bevel=0.008, seg=1)


def bench_slats(b):
    """Cast-iron scroll ends with warm wooden slats."""
    b.meta["bake"] = dict(ao_dist=0.35)
    L = 1.8
    for sx in (-1, 1):
        x = sx * (L / 2 - 0.12)
        # leg/armrest scroll as tubes
        b.tube([(x, 0.28, 0.0), (x, 0.24, 0.2), (x, 0.22, 0.42), (x, 0.26, 0.55), (x, 0.3, 0.68), (x, 0.24, 0.72),
                (x, 0.05, 0.7)], 0.03, IRON, sides=6)
        b.tube([(x, -0.26, 0.0), (x, -0.22, 0.25), (x, -0.2, 0.44), (x, -0.24, 0.62), (x, -0.3, 0.95),
                (x, -0.34, 1.0)], 0.03, IRON, sides=6)
        b.tube([(x, 0.25, 0.42), (x, -0.22, 0.42)], 0.025, IRON, sides=6)
        b.ellipsoid(0.05, (x, 0.29, 0.69), IRON, n=8, rings=5)
        for y in (0.28, -0.26):
            b.box((0.1, 0.12, 0.03), (x, y, 0.015), IRON, bevel=0.01, seg=1)
    for i in range(5):
        y = 0.22 - i * 0.1
        b.box((L, 0.085, 0.035), (0, y, 0.45), "wood_bench", bevel=0.012, seg=2, sub=(0.6, 0, 0))
    for i in range(3):
        z = 0.6 + i * 0.12
        b.box((L, 0.035, 0.085), (0, -0.25 - (z - 0.6) * 0.25, z), "wood_bench", bevel=0.012, seg=2, rot=(0.25, 0, 0),
              sub=(0.6, 0, 0))


def _stone_planter(b, w, l, h, mat="concrete_planter"):
    b.box((w, l, 0.08), (0, 0, 0.04), mat, bevel=0.025, seg=2)
    b.box((w - 0.06, l - 0.06, h - 0.14), (0, 0, 0.08 + (h - 0.14) / 2), mat, bevel=0.03, seg=2, sub=(0.5, 0.5, 0),
          taper=(1.06, 1.06))
    b.box((w + 0.06, l + 0.06, 0.07), (0, 0, h - 0.035), mat, bevel=0.03, seg=2)
    b.box((w - 0.12, l - 0.12, 0.02), (0, 0, h - 0.04), "soil_pot", bevel=0)


def planter_topiary(b):
    b.meta["bake"] = dict(ao_dist=0.4)
    from .props3 import wet_rect
    wet_rect(b, 0.66, 0.66, wet=0.5)
    _stone_planter(b, 0.6, 0.6, 0.62)
    b.cyl(0.03, 0.55, (0, 0, 0.6), "bark_brown", n=5, bevel=0)
    for k, (zz, rr) in enumerate(((0.95, 0.28), (1.32, 0.22), (1.62, 0.15))):
        vs = b.blob((0, 0, zz), rr, "foliage_topiary", seed=f"pt{k}", subdiv=2, amp=0.1, freq=4.5)
        b.sway(vs, lambda co: 0.15)


def planter_flowers(b):
    """Long stone trough with flowering shrubs and a bird of paradise."""
    b.meta["bake"] = dict(ao_dist=0.4)
    from .props3 import wet_rect
    wet_rect(b, 1.46, 0.66, wet=0.5)
    _stone_planter(b, 1.4, 0.6, 0.52)
    r = rng("pf")
    for i, (x, fl) in enumerate(((-0.45, "foliage_flowerred"), (0.0, "foliage_bougpink"), (0.45, "foliage_flowerred"))):
        plants.puff_bush(b, (x, r.uniform(-0.05, 0.05), 0.48), 0.24, 0.32, f"pf{i}", greens="shrub", flowers=fl,
                         n=3, flower_n=7)
    # bird of paradise: blade leaves and orange beaks
    for k in range(5):
        a = -0.6 + k * 0.3
        base = Vector((0.5, -0.1, 0.5))
        tip = base + Vector((math.sin(a) * 0.35, 0.1, 0.65 + 0.1 * (k % 2)))
        side = Vector((math.cos(a), 0, -math.sin(a)))
        vs = b.sheet(lambda u, v, base=base, tip=tip, side=side: base.lerp(tip, v) +
                     side * (u - 0.5) * 0.14 * math.sin(math.pi * min(1.0, v * 1.1)), 2, 3, "foliage_palm")
        b.sway(vs, lambda co: 0.5)
    for k in range(3):
        c = Vector((0.42 + k * 0.08, 0.0, 0.95 + k * 0.05))
        b.box((0.16, 0.03, 0.04), tuple(c), "foliage_flowerorange", bevel=0.01, seg=1, rot=(0, -0.4, 0.3 * k))
        b.box((0.08, 0.02, 0.1), tuple(c + Vector((0.02, 0, 0.06))), "foliage_flowerpurple", bevel=0.01, seg=1)


def fire_hydrant(b):
    b.meta["bake"] = dict(ao_dist=0.25)
    body, cap = "metal_yellow", "chrome_bright"
    b.lathe([(0.0, 0.0), (0.17, 0.0), (0.17, 0.05), (0.13, 0.08), (0.12, 0.5), (0.14, 0.53), (0.14, 0.58),
             (0.12, 0.6), (0.0, 0.6)], (0, 0, 0), body, n=14)
    b.lathe([(0.0, 0.58), (0.13, 0.58), (0.12, 0.66), (0.08, 0.72), (0.03, 0.74), (0.0, 0.74)], (0, 0, 0), cap, n=14)
    b.cyl(0.02, 0.06, (0, 0, 0.74), cap, n=5, r2=0.025, bevel=0)
    for sx in (-1, 1):
        b.cyl(0.05, 0.08, (sx * 0.12, 0, 0.38), body, n=10, axis="X", rot=(0, 0, 0) if sx > 0 else (0, 0, math.pi),
              bevel=0.01, seg=1)
        b.cyl(0.055, 0.04, (sx * 0.2, 0, 0.38), cap, n=8, axis="X", rot=(0, 0, 0) if sx > 0 else (0, 0, math.pi),
              bevel=0)
    b.cyl(0.08, 0.09, (0, 0.11, 0.33), body, n=12, axis="Y", bevel=0.01, seg=1)
    b.cyl(0.085, 0.04, (0, 0.2, 0.33), cap, n=8, axis="Y", bevel=0)
    for k in range(6):
        a = k * math.pi / 3
        b.cyl(0.012, 0.02, (math.cos(a) * 0.15, math.sin(a) * 0.15, 0.04), cap, n=6, bevel=0)


def velvet_rope_pair(b):
    b.meta["bake"] = dict(ao_dist=0.3)
    gap = 1.5
    for sx in (-1, 1):
        x = sx * gap / 2
        b.lathe([(0.0, 0.0), (0.17, 0.0), (0.17, 0.03), (0.12, 0.06), (0.03, 0.1), (0.025, 0.9), (0.045, 0.93),
                 (0.05, 0.98), (0.03, 1.02), (0.0, 1.03)], (x, 0, 0), "brass_polished", n=12)
        b.ellipsoid(0.045, (x, 0, 1.05), "brass_polished", n=8, rings=5)
        b.ring(0.025, 0.035, -0.01, 0.01, (x - sx * 0.03, 0, 0.93), "brass_polished", n=8, rot=(math.pi / 2, 0, 0))
    pts = []
    for i in range(13):
        t = i / 12
        x = -gap / 2 + 0.05 + (gap - 0.1) * t
        pts.append((x, 0.0, 0.92 - 0.28 * math.sin(math.pi * t)))
    vs = b.tube(pts, 0.025, "fabric_burgundy", sides=8)
    b.sway(vs, lambda co: 0.3)


def cafe_set(b):
    """Round bistro table, two bentwood-style chairs, a cup and a small vase."""
    b.meta["bake"] = dict(ao_dist=0.35)
    b.cyl(0.32, 0.03, (0, 0, 0.72), "terrazzo_cream", n=16, bevel=0.01, seg=1)
    b.cyl(0.035, 0.7, (0, 0, 0.02), "metal_black", n=6, bevel=0)
    for k in range(3):
        a = k * 2 * math.pi / 3
        b.tube([(0, 0, 0.12), (math.cos(a) * 0.25, math.sin(a) * 0.25, 0.0)], 0.018, "metal_black", sides=5)
    b.cyl(0.04, 0.08, (0.1, 0.05, 0.75), "plastic_white", n=8, bevel=0)
    b.cyl(0.06, 0.008, (0.1, 0.05, 0.75), "plastic_white", n=8, bevel=0)
    b.cyl(0.03, 0.14, (-0.08, -0.06, 0.75), "glass_shop", n=6, r2=0.02, bevel=0)
    plants.puff_bush(b, (-0.08, -0.06, 0.88), 0.05, 0.06, "cs_fl", greens="shrub", flowers="foliage_flowerred", n=2,
                     flower_n=3)
    for k, a in enumerate((0.3, math.pi + 0.1)):
        cx, cy = math.cos(a) * 0.62, math.sin(a) * 0.62
        face = a + math.pi
        with b.at((cx, cy, 0), rz=face - math.pi / 2):
            b.cyl(0.21, 0.04, (0, 0, 0.45), "wood_bench", n=14, bevel=0.012, seg=1)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    b.tube([(sx * 0.13, sy * 0.13, 0.45), (sx * 0.17, sy * 0.17, 0.0)], 0.015, "metal_black", sides=5)
            b.tube([(-0.18, -0.12, 0.47), (-0.2, -0.17, 0.85), (0.0, -0.22, 0.92), (0.2, -0.17, 0.85),
                    (0.18, -0.12, 0.47)], 0.016, "metal_black", sides=5)
            b.tube([(-0.16, -0.18, 0.68), (0.0, -0.22, 0.72), (0.16, -0.18, 0.68)], 0.012, "metal_black", sides=5)


def hotdog_cart(b):
    """Steel cart with red panels, two wheels, a handle, condiments and a red-and-yellow umbrella."""
    b.meta["bake"] = dict(ao_dist=0.4)
    L, Wd = 1.6, 0.8
    with b.at((0, 0, 0.3)):
        b.box((L, Wd, 0.6), (0, 0, 0.3), "metal_red", bevel=0.04, seg=2, sub=(0.6, 0, 0))
        b.box((L + 0.06, Wd + 0.06, 0.06), (0, 0, 0.62), "chrome_bright", bevel=0.02, seg=1)
        b.box((L * 0.6, Wd * 0.7, 0.2), (-0.15, 0, 0.75), "chrome_bright", bevel=0.03, seg=2)
        for k in range(3):
            b.cyl(0.08, 0.01, (-0.4 + k * 0.25, 0, 0.86), "metal_galv", n=10, bevel=0)
        b.box((0.3, 0.3, 0.32), (0.55, 0.0, 0.81), "glass_shop", bevel=0.02, seg=1)
        for k, m in enumerate(("plastic_red", "plastic_yellow", "plastic_yellow", "plastic_red")):
            b.cyl(0.035, 0.2, (0.45 + (k % 2) * 0.1, -0.25 + (k // 2) * 0.1, 0.65), m, n=8, r2=0.025, bevel=0.005,
                  seg=1)
        # sign panel with a hot dog picture
        b.box((0.9, 0.03, 0.42), (-0.1, Wd / 2 + 0.02, 0.32), "paint_white", bevel=0.01, seg=1)
        F.text(b, "HOT DOGS", 0.12, 0.012, "metal_red", at=(-0.1, Wd / 2 + 0.04, 0.44))
        b.ellipsoid(0.12, (-0.1, Wd / 2 + 0.045, 0.24), "wood_light", scale=(2.6, 0.2, 0.55), n=10, rings=5)
        b.ellipsoid(0.1, (-0.1, Wd / 2 + 0.06, 0.25), "brick_terracotta", scale=(2.9, 0.2, 0.3), n=10, rings=5)
        b.box((0.4, 0.01, 0.02), (-0.1, Wd / 2 + 0.072, 0.28), "plastic_yellow", bevel=0, rot=(0, 0.15, 0))
        # handle
        b.tube([(-L / 2, -0.25, 0.55), (-L / 2 - 0.35, -0.25, 0.65), (-L / 2 - 0.35, 0.25, 0.65), (-L / 2, 0.25, 0.55)],
               0.022, "chrome_bright", sides=6)
    # wheels and a leg
    for sy in (-1, 1):
        b.cyl(0.26, 0.06, (0.35, sy * (Wd / 2 + 0.04), 0.26), "rubber_black", n=16, axis="Y",
              rot=(0, 0, 0) if sy > 0 else (0, 0, math.pi), bevel=0.02, seg=1)
        b.cyl(0.12, 0.08, (0.35, sy * (Wd / 2 + 0.04), 0.26), "chrome_bright", n=10, axis="Y",
              rot=(0, 0, 0) if sy > 0 else (0, 0, math.pi), bevel=0)
    b.box((0.06, 0.5, 0.3), (-0.6, 0, 0.15), "chrome_bright", bevel=0.01, seg=1)
    R.umbrella(b, -0.25, 0.0, 0.92, r=1.15, mats=("fabric_red", "fabric_yellow"), pole="chrome_bright", h=1.45,
               base="chrome_bright")


def bus_stop_shelter(b):
    """Steel frame, curved roof, glass back and sides, a bench, a lit ad panel, the route sign."""
    b.meta["bake"] = dict(ao_dist=0.6)
    L, Dp, Hh = 4.0, 1.5, 2.5
    fr = "metal_dark"
    for x in (-L / 2 + 0.05, L / 2 - 0.05):
        for y in (-Dp / 2 + 0.05, Dp / 2 - 0.15):
            b.box((0.08, 0.08, Hh), (x, y, Hh / 2), fr, bevel=0.015, seg=1)
    # curved roof
    b.sheet(lambda u, v: Vector((-L / 2 - 0.1 + (L + 0.2) * u, -Dp / 2 - 0.1 + (Dp + 0.3) * v,
                                 Hh + 0.12 * math.sin(math.pi * v))), 4, 4, "metal_galv", thickness=0.04)
    b.box((L + 0.2, 0.06, 0.12), (0, Dp / 2 + 0.17, Hh + 0.02), fr, bevel=0.01, seg=1)
    # glass back and side panels
    b.box((L - 0.1, 0.02, 2.0), (0, -Dp / 2 + 0.05, 1.15), "glass_shop", bevel=0)
    for x in (-L / 2 + 0.05, L / 2 - 0.05):
        b.box((0.02, Dp - 0.25, 1.9), (x, -0.05, 1.2), "glass_shop", bevel=0)
    # ad panel on the right end, lit
    with b.at((L / 2 - 0.05, -0.05, 0)):
        b.box((0.16, 1.2, 1.95), (0, 0, 1.15), fr, bevel=0.02, seg=1)
        b.box((0.18, 1.05, 1.75), (0, 0, 1.15), "window_shop", bevel=0)
        b.box((0.19, 0.9, 0.6), (0, 0, 1.45), "plastic_pink", bevel=0)
        b.box((0.19, 0.9, 0.3), (0, 0, 0.75), "plastic_navy", bevel=0)
    # bench
    b.box((2.4, 0.4, 0.05), (-0.4, -Dp / 2 + 0.3, 0.46), "wood_bench", bevel=0.015, seg=1, sub=(0.6, 0, 0))
    for x in (-1.4, 0.6):
        b.box((0.06, 0.35, 0.44), (x, -Dp / 2 + 0.3, 0.22), fr, bevel=0.01, seg=1)
    # route sign post
    b.cyl(0.035, 2.9, (-L / 2 - 0.35, Dp / 2 - 0.1, 0), "metal_galvdark", n=6, bevel=0)
    b.box((0.5, 0.03, 0.5), (-L / 2 - 0.35, Dp / 2 - 0.08, 2.6), "paint_blue", bevel=0.02, seg=1)
    F.text(b, "BUS", 0.18, 0.01, "paint_white", at=(-L / 2 - 0.35, Dp / 2 - 0.06, 2.62))
    b.box((0.5, 0.03, 0.18), (-L / 2 - 0.35, Dp / 2 - 0.08, 2.24), "paint_white", bevel=0.01, seg=1)
    F.text(b, "217", 0.1, 0.008, "paint_blue", at=(-L / 2 - 0.35, Dp / 2 - 0.06, 2.24))


def star_map_stand(b):
    """Tourist 'maps to the stars' homes' stand: an A-board, a folding table with maps, an umbrella."""
    b.meta["bake"] = dict(ao_dist=0.4)
    # A-frame sign
    for sy in (-1, 1):
        with b.at((0, sy * 0.18, 0), rx=sy * 0.18):
            b.box((0.7, 0.04, 1.1), (0, 0, 0.56), "wood_light", bevel=0.015, seg=1)
            b.box((0.6, 0.01, 0.95), (0, sy * 0.025, 0.58), "metal_yellow", bevel=0)
            with b.at((0, sy * 0.032, 0), rz=0 if sy > 0 else math.pi):
                F.text(b, "STAR", 0.16, 0.01, "metal_red", at=(0, 0, 0.92))
                F.text(b, "MAPS", 0.16, 0.01, "metal_red", at=(0, 0, 0.72))
                b.box((0.4, 0.008, 0.22), (0, 0.0, 0.38), "paint_white", bevel=0)
                F.text(b, "$5", 0.12, 0.008, "metal_black", at=(0, 0.006, 0.38))
    # maps fanned on a small rack
    b.box((0.5, 0.05, 0.05), (0, 0.0, 1.17), "wood_light", bevel=0.01, seg=1)
    for k in range(4):
        b.box((0.22, 0.01, 0.3), (-0.18 + k * 0.12, 0.02, 1.32), ("paint_white", "plastic_pink", "paint_blue",
                                                                  "plastic_mustard")[k], bevel=0,
              rot=(0.2, 0, -0.3 + k * 0.2))


def bougainvillea_wall(b):
    """4 m climbing bougainvillea on a trellis, for facades (stands at the wall, grows up from a pot)."""
    b.meta["bake"] = dict(ao_dist=0.5)
    # trellis
    for x in (-1.9, -0.95, 0.0, 0.95, 1.9):
        b.box((0.04, 0.03, 3.6), (x, 0.03, 1.9), "wood_white", bevel=0)
    for z in (0.8, 1.6, 2.4, 3.2):
        b.box((3.9, 0.03, 0.04), (0, 0.05, z), "wood_white", bevel=0)
    # planter trough at the foot
    b.box((4.0, 0.4, 0.4), (0, 0.22, 0.2), "concrete_planter", bevel=0.03, seg=2, sub=(1.0, 0, 0))
    b.box((3.9, 0.3, 0.02), (0, 0.22, 0.39), "soil_pot", bevel=0)
    for x in (-1.2, 0.3, 1.5):
        b.tube([(x, 0.2, 0.38), (x + 0.15, 0.1, 1.5), (x - 0.1, 0.08, 2.6), (x + 0.1, 0.08, 3.4)], 0.03,
               "bark_brown", sides=5, taper=lambda t: 1 - 0.5 * t)
    G.bougainvillea(b, -2.0, 2.0, 3.9, 0.6, "bw", y=0.06, density=0.75)
    from .props3 import wet_rect
    wet_rect(b, 4.0, 0.4, wet=0.45)


def string_lights_8m(b):
    """Festoon of warm bulbs spanning 8 m along X. Origin at the centre of the span at anchor height
    (anchors at x = -4 and +4, z = 0); the cable sags 0.6 m."""
    b.meta["bake"] = dict(ao_dist=0.2, ground=False)
    R.string_lights(b, [(-4.0, 0, 0.0), (4.0, 0, 0.0)], "sl8", sag=0.3, spacing=0.4)
    for x in (-4.0, 4.0):
        b.ring(0.02, 0.035, -0.01, 0.01, (x, 0, 0.0), "metal_black", n=8, rot=(math.pi / 2, 0, 0))


GENERATORS = {
    "lamp_ornate": lamp_ornate,
    "traffic_light": traffic_light,
    "parking_meter": parking_meter,
    "trash_can_metal": trash_can_metal,
    "planter_topiary": planter_topiary,
    "planter_flowers": planter_flowers,
    "hotdog_cart": hotdog_cart,
    "bench_slats": bench_slats,
    "newspaper_box": newspaper_box,
    "fire_hydrant": fire_hydrant,
    "bus_stop_shelter": bus_stop_shelter,
    "star_map_stand": star_map_stand,
    "velvet_rope_pair": velvet_rope_pair,
    "cafe_set": cafe_set,
    "bougainvillea_wall": bougainvillea_wall,
    "string_lights_8m": string_lights_8m,
}
