"""Vehicles: nose +Y, origin at the ground centre, wheels as child objects wheel_fl / wheel_fr / wheel_rl /
wheel_rr with origins at the hubs (they spin about local X). Facing +Y, the car's left is -X, so the
_fl / _rl wheels sit at negative X. Clearcoat paint (``carpaint_*``), chrome,
glass, rubber; head and tail lights are ``neon_*`` so Godot can light them at night. Budget 12k.

Bodies are lofted from rounded (superellipse) cross-sections, so they read soft and toy-like.
"""

import math

from mathutils import Vector

from .core import rng
from . import facade as F


def _section(hw, zb, zt, n=16, p=3.2, top_hw=None):
    """Closed rounded section in (x, z): superellipse, optionally narrower at the top (tumblehome)."""
    zc = (zb + zt) / 2
    hh = (zt - zb) / 2
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n - math.pi / 2
        ca, sa = math.cos(a), math.sin(a)
        x = math.copysign(abs(ca) ** (2 / p), ca)
        z = math.copysign(abs(sa) ** (2 / p), sa)
        w = hw
        if top_hw is not None and z > 0:
            w = hw + (top_hw - hw) * z
        pts.append((x * w, zc + z * hh))
    return pts


def loft(b, stations, mat, n=16, p=3.2, cap=True):
    """stations: [(y, hw, zb, zt[, top_hw]), ...] from back to front."""
    bm = b.bm
    rings = []
    for st in stations:
        y, hw, zb, zt = st[:4]
        thw = st[4] if len(st) > 4 else None
        sec = _section(hw, zb, zt, n, p, thw)
        rings.append([bm.verts.new((x, y, z)) for x, z in sec])
    for a, c in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], c[j], c[i]))
    if cap:
        f0 = bm.faces.new(list(reversed(rings[0])))
        f1 = bm.faces.new(rings[-1])
        import bmesh
        bmesh.ops.triangulate(bm, faces=[f0, f1], quad_method="BEAUTY", ngon_method="BEAUTY")
    import bmesh
    vs = [v for r in rings for v in r]
    bmesh.ops.recalc_face_normals(bm, faces=list({f for v in vs for f in v.link_faces}))
    return b._finish(vs, mat)


def wheel(b, name, x, y, r, w, rim="chrome_bright", style="spokes", white_wall=False, side=1):
    """Child wheel object with its origin at the hub; the tyre axis is local X."""
    wb = b.child(name, (x, y, r))
    prof = [(r * 0.62, -w / 2), (r * 0.9, -w / 2), (r * 0.98, -w * 0.4), (r, -w * 0.15), (r, w * 0.15),
            (r * 0.98, w * 0.4), (r * 0.9, w / 2), (r * 0.62, w / 2)]
    wb.lathe(prof, (0, 0, 0), "rubber_black", n=18, rot=(0, math.pi / 2, 0), loop=True)
    sx = side
    if white_wall:
        wb.ring(r * 0.66, r * 0.84, -0.006, 0.006, (sx * (w / 2 + 0.002), 0, 0), "paint_white", n=18,
                rot=(0, math.pi / 2, 0))
    wb.lathe([(0.0, -w / 2 + 0.03), (r * 0.64, -w / 2 + 0.03), (r * 0.64, w / 2 - 0.04), (r * 0.58, w / 2 - 0.01),
              (r * 0.3, w / 2 + 0.005), (0.0, w / 2 + 0.01)], (0, 0, 0), rim, n=14,
             rot=(0, math.pi / 2 * sx, 0))
    if style == "spokes":
        for k in range(5):
            a = k * 2 * math.pi / 5
            wb.box((0.02, r * 0.5, 0.05), (sx * (w / 2 + 0.008), math.cos(a) * r * 0.32, math.sin(a) * r * 0.32),
                   "metal_galvdark", bevel=0, rot=(a, 0, 0))
    wb.lathe([(0.0, w / 2 + 0.03), (r * 0.22, w / 2 + 0.028), (r * 0.42, w / 2 + 0.012), (r * 0.5, w / 2 - 0.005)],
             (0, 0, 0), "chrome_bright", n=14, rot=(0, math.pi / 2 * sx, 0), close_bottom=False)
    wb.cyl(r * 0.1, 0.02, (sx * (w / 2 + 0.03), 0, 0), "chrome_smoked", n=8, axis="X",
           rot=(0, 0, 0) if sx > 0 else (0, 0, math.pi), bevel=0)
    return wb


def lights(b, y_front, y_rear, hw, z_head, z_tail, head="round", tail_w=0.32, spread=0.62):
    for sx in (-1, 1):
        x = sx * hw * spread
        if head == "round":
            b.ring(0.085, 0.11, -0.02, 0.02, (x, y_front - 0.01, z_head), "chrome_bright", n=14, rot=(-math.pi / 2, 0, 0))
            b.cyl(0.088, 0.03, (x, y_front - 0.035, z_head), "neon_white", n=14, axis="Y", bevel=0.01, seg=1)
        else:
            b.box((0.3, 0.06, 0.12), (x, y_front - 0.02, z_head), "neon_white", bevel=0.025, seg=2)
            b.box((0.34, 0.05, 0.16), (x, y_front - 0.035, z_head), "chrome_bright", bevel=0.02, seg=1)
        b.box((tail_w, 0.06, 0.12), (sx * hw * 0.68, y_rear + 0.015, z_tail), "neon_red", bevel=0.025, seg=2)
        b.box((0.08, 0.05, 0.06), (sx * hw * 0.82, y_front - 0.01, z_head - 0.14), "neon_orange", bevel=0.01, seg=1)


def plate(b, y, z, front=True, text="FLASH"):
    s = 1 if front else -1
    b.box((0.36, 0.02, 0.13), (0, y, z), "paint_white", bevel=0.008, seg=1)
    with b.at((0, y + 0.012 * s, z), rz=0 if front else math.pi):
        F.text(b, text, 0.06, 0.0, "paint_blue", at=(0, 0.002, -0.005))


def arch(b, x, y, r, mat, side, z=None):
    """Dark wheel-arch recess and a fender lip in the body colour on the body side."""
    zc = r if z is None else z
    # dark recess: the upper part of a disc, cut flat a little above the ground
    ra = r * 1.22
    pts = []
    a0 = math.asin(max(-1.0, min(1.0, (0.04 - zc) / ra)))
    for i in range(13):
        a = a0 + (math.pi - 2 * a0) * i / 12
        pts.append((y + math.cos(a) * ra, zc + math.sin(a) * ra))
    x0 = x if side > 0 else x - 0.02
    b.ext(pts, x0, x0 + 0.02, "rubber_dark", axis="X", bevel=0)
    pts = []
    for i in range(9):
        a = math.pi * i / 8
        pts.append((x + side * 0.012, y + math.cos(a) * r * 1.26, zc + math.sin(a) * r * 1.26))
    b.tube(pts, 0.04, mat, sides=6)


def car_common(b, paint, L, hw, lower, cabin, wheel_y, r_wheel, track, z_head, z_tail, head="round", white_wall=False,
               mirrors_y=None, rim="chrome_bright", tw=0.24, bumper="chrome_bright", chassis_z=(0.16, 0.42)):
    """Shared body building: lower body loft, greenhouse, roof cap, chassis, arches, wheels, bumpers."""
    loft(b, lower, paint, n=18, p=3.0)
    if cabin:
        loft(b, cabin, "glass_car", n=14, p=3.2)
    y0, y1 = lower[0][0], lower[-1][0]
    b.box((hw * 1.6, (y1 - y0) * 0.78, chassis_z[1] - chassis_z[0]), (0, (y0 + y1) / 2, sum(chassis_z) / 2),
          "metal_black", bevel=0.05, seg=1)
    track = 2 * (hw + 0.045) - tw          # tyres stand just proud of the arch rings
    for name, sx, sy in (("wheel_fl", -1, 1), ("wheel_fr", 1, 1), ("wheel_rl", -1, -1), ("wheel_rr", 1, -1)):
        x = sx * track / 2
        y = wheel_y[0] if sy > 0 else wheel_y[1]
        wheel(b, name, x, y, r_wheel, tw, rim=rim, white_wall=white_wall, side=sx)
        arch(b, sx * (hw + 0.005), y, r_wheel, paint, sx)
    # bumpers
    zb = r_wheel * 0.9
    for yy, s in ((y1 + 0.02, 1), (y0 - 0.02, -1)):
        b.box((hw * 1.9, 0.14, 0.13), (0, yy - s * 0.05, zb), bumper, bevel=0.05, seg=2)
    lights(b, y1, y0, hw, z_head, z_tail, head=head)
    plate(b, y1 + 0.06, zb + 0.06, True)
    plate(b, y0 - 0.06, zb + 0.12, False)
    if mirrors_y is not None:
        zb_ = max(st[3] for st in lower)
        for sx in (-1, 1):
            b.box((0.16, 0.05, 0.03), (sx * (hw + 0.04), mirrors_y, zb_ + 0.04), "chrome_bright", bevel=0)
            b.box((0.12, 0.08, 0.1), (sx * (hw + 0.12), mirrors_y, zb_ + 0.09), "chrome_bright", bevel=0.03, seg=2)
            b.box((0.1, 0.01, 0.08), (sx * (hw + 0.12), mirrors_y - 0.045, zb_ + 0.09), "mirror", bevel=0)
    # door handles and a chrome belt line
    for sx in (-1, 1):
        for yy in (0.1, -0.9):
            b.box((0.02, 0.14, 0.03), (sx * (hw + 0.004), yy, z_head + 0.12), "chrome_bright", bevel=0)


def cabin_interior(b, y_rear, y_front, hw, z_belt, seat="leather_black", dash="plastic_black", rows=2, driver_x=-0.4):
    """What you see through glass_car: a dark cabin floor at the belt line, seat backs with headrests,
    the dash with gauges and a steering wheel."""
    b.span(-hw + 0.05, hw - 0.05, y_rear + 0.1, y_front - 0.05, z_belt + 0.003, z_belt + 0.012, "rubber_dark", bevel=0)
    L = y_front - y_rear
    ys = [y_front - 0.75 - k * 0.85 for k in range(rows)]
    for yy in ys:
        if yy < y_rear + 0.25:
            continue
        for sx in ((-1, 1) if hw > 0.75 else (0,)):
            x = sx * hw * 0.45
            with b.at((x, yy, z_belt), rx=-0.2):
                b.box((hw * 0.78, 0.14, 0.42), (0, 0, 0.18), seat, bevel=0.05, seg=2)
                b.box((hw * 0.42, 0.1, 0.16), (0, 0.01, 0.48), seat, bevel=0.04, seg=1)
    b.span(-hw + 0.06, hw - 0.06, y_front - 0.32, y_front - 0.05, z_belt, z_belt + 0.13, dash, bevel=0.03, seg=1)
    for k in range(2):
        b.cyl(0.04, 0.01, (driver_x - 0.06 + k * 0.12, y_front - 0.33, z_belt + 0.09), "neon_white", n=8, axis="Y",
              bevel=0, rot=(0, 0, math.pi))
    with b.at((driver_x, y_front - 0.45, z_belt + 0.12), rx=-1.0):
        b.ring(0.15, 0.18, -0.012, 0.012, (0, 0, 0), "plastic_black", n=14)
        b.box((0.3, 0.02, 0.02), (0, 0, 0), "plastic_black", bevel=0)
    b.cyl(0.02, 0.2, (driver_x, y_front - 0.4, z_belt), "plastic_black", n=5, bevel=0, rot=(-0.9, 0, 0))


def greenhouse(b, paint, y_rear, y_front, y_top0, y_top1, hw_b, hw_t, z_belt, z_roof, pillars=True,
               seat="leather_black"):
    """Glass cabin (see-through glass_car) with a body-coloured roof, pillars (A, B, C), chrome window trim
    and a simple interior."""
    cabin_interior(b, y_rear, y_front, hw_b, z_belt, seat=seat)
    for sx in (-1, 1):
        b.box((0.012, y_front - y_rear - 0.1, 0.025), (sx * (hw_b + 0.005), (y_front + y_rear) / 2, z_belt + 0.02),
              "chrome_bright", bevel=0)
    st = [(y_rear, hw_b, z_belt, z_belt + 0.06, hw_b), (y_top0, hw_b, z_belt, z_roof, hw_t),
          ((y_top0 + y_top1) / 2, hw_b, z_belt, z_roof + 0.02, hw_t), (y_top1, hw_b, z_belt, z_roof, hw_t),
          (y_front, hw_b, z_belt, z_belt + 0.05, hw_b)]
    loft(b, st, "glass_car", n=14, p=3.4)
    # roof cap
    b.box((hw_t * 2 + 0.02, (y_top1 - y_top0) + 0.08, 0.06), (0, (y_top0 + y_top1) / 2, z_roof + 0.0), paint,
          bevel=0.03, seg=2)
    if pillars:
        for sx in (-1, 1):
            # A pillar
            b.tube([(sx * (hw_b - 0.02), y_front - 0.02, z_belt + 0.02), (sx * (hw_t + 0.0), y_top1, z_roof - 0.02)],
                   0.035, paint, sides=6)
            # C pillar
            b.tube([(sx * (hw_b - 0.02), y_rear + 0.02, z_belt + 0.02), (sx * (hw_t + 0.0), y_top0, z_roof - 0.02)],
                   0.045, paint, sides=6)
            # B pillar
            yb = (y_top0 + y_top1) / 2
            b.tube([(sx * (hw_b - 0.01), yb, z_belt + 0.02), (sx * hw_t, yb, z_roof - 0.02)], 0.03, paint, sides=6)
    # wipers
    for sx in (-0.3, 0.3):
        b.box((0.45, 0.02, 0.015), (sx, y_front - 0.05, z_belt + 0.06), "metal_black", bevel=0, rot=(0.3, 0, 0.25))


def sedan_body(b, paint, L=4.6, hw=0.9, roof=1.42, extras=None, head="square", rim="chrome_bright", z_belt=0.92):
    yr, yf = -L / 2, L / 2
    lower = [(yr, hw * 0.82, 0.4, 0.78), (yr + 0.08, hw * 0.95, 0.32, 0.88), (yr + 0.5, hw, 0.28, z_belt + 0.03),
             (-0.5, hw, 0.27, z_belt + 0.02), (0.6, hw, 0.27, z_belt), (yf - 0.6, hw * 0.99, 0.28, z_belt - 0.06),
             (yf - 0.1, hw * 0.94, 0.32, z_belt - 0.14), (yf, hw * 0.82, 0.4, z_belt - 0.2)]
    car_common(b, paint, L, hw, lower, None, (yf - 0.85, yr + 0.8), 0.34, hw * 1.72, z_belt - 0.3, z_belt - 0.18,
               head=head, mirrors_y=0.55, rim=rim)
    greenhouse(b, paint, yr + 0.75, yf - 1.35, yr + 1.4, 0.35, hw - 0.05, hw - 0.2, z_belt, roof)
    # grille
    b.box((hw * 0.9, 0.04, 0.16), (0, yf + 0.0, z_belt - 0.3), "chrome_bright", bevel=0.02, seg=1)
    for k in range(4):
        b.box((hw * 0.84, 0.02, 0.018), (0, yf + 0.015, z_belt - 0.36 + k * 0.04), "metal_black", bevel=0)
    if extras:
        extras(b)


def car_taxi(b):
    """Yellow cab with a roof sign, checker band and chrome bits."""
    b.meta["bake"] = dict(ao_dist=0.6)

    def extras(b):
        b.box((0.65, 0.3, 0.2), (0, -0.25, 1.55), "plastic_yellow", bevel=0.05, seg=2)
        b.box((0.5, 0.31, 0.12), (0, -0.25, 1.55), "neon_white", bevel=0.01, seg=1)
        for s in (1, -1):
            with b.at((0, -0.25 + s * 0.16, 1.55), rz=0 if s > 0 else math.pi):
                F.text(b, "TAXI", 0.09, 0.008, "metal_black", at=(0, 0.0, 0.0))
        for sx in (-1, 1):
            for k in range(14):
                b.box((0.004, 0.1, 0.05), (sx * 0.903, -1.3 + k * 0.2, 0.7 + (k % 2) * 0.05), "metal_black" if k % 2
                      else "paint_white", bevel=0)
        b.cyl(0.006, 0.5, (0.7, -1.9, 0.9), "metal_black", n=4, bevel=0)

    sedan_body(b, "carpaint_yellow", extras=extras, head="round")


def car_sedan(b):
    b.meta["bake"] = dict(ao_dist=0.6)
    sedan_body(b, "carpaint_coral", head="square", rim="metal_galv")


def car_convertible(b):
    """The concept's teal cruiser: long, low, open top, tan seats, tail fins, lots of chrome, white walls."""
    b.meta["bake"] = dict(ao_dist=0.6)
    paint = "carpaint_teal"
    L, hw = 5.4, 0.98
    yr, yf = -L / 2, L / 2
    zb = 0.86
    lower = [(yr, hw * 0.9, 0.36, zb + 0.08), (yr + 0.12, hw, 0.3, zb + 0.1), (yr + 0.8, hw, 0.26, zb + 0.02),
             (-0.6, hw, 0.25, zb), (0.6, hw, 0.25, zb - 0.01), (yf - 0.7, hw * 0.99, 0.26, zb - 0.05),
             (yf - 0.12, hw * 0.94, 0.3, zb - 0.1), (yf, hw * 0.86, 0.36, zb - 0.16)]
    car_common(b, paint, L, hw, lower, None, (yf - 1.0, yr + 1.05), 0.36, hw * 1.68, zb - 0.26, zb - 0.1,
               head="round", white_wall=True, mirrors_y=0.6)
    # cockpit tub: dark inside, tan seats, dashboard, wheel
    b.span(-hw + 0.1, hw - 0.1, -1.55, 0.75, zb - 0.25, zb + 0.005, "leather_black", bevel=0.05, seg=1)
    for yy in (-1.15, -0.1):
        b.box((hw * 1.7, 0.6, 0.2), (0, yy, zb - 0.1), "leather_cream", bevel=0.09, seg=3)
        b.box((hw * 1.7, 0.22, 0.48), (0, yy - 0.32, zb + 0.12), "leather_cream", bevel=0.1, seg=3, rot=(-0.22, 0, 0))
        for sx in (-1, 1):
            b.box((hw * 0.78, 0.04, 0.36), (sx * hw * 0.43, yy - 0.2, zb + 0.15), "leather_tan", bevel=0.02, seg=1,
                  rot=(-0.22, 0, 0))
    b.box((hw * 1.75, 0.3, 0.16), (0, 0.85, zb + 0.06), paint, bevel=0.06, seg=2)
    b.ring(0.16, 0.19, -0.012, 0.012, (0.4, 0.6, zb + 0.25), "chrome_bright", n=14, rot=(1.2, 0, 0))
    # windshield with a chrome frame
    b.box((hw * 1.75, 0.03, 0.42), (0, 1.0, zb + 0.28), "glass_car", bevel=0.01, seg=1, rot=(-0.45, 0, 0))
    b.tube([(-hw * 0.88, 0.95, zb + 0.02), (-hw * 0.88, 1.1, zb + 0.48), (hw * 0.88, 1.1, zb + 0.48),
            (hw * 0.88, 0.95, zb + 0.02)], 0.025, "chrome_bright", sides=6)
    # tail fins and the chrome spear
    for sx in (-1, 1):
        with b.at((sx * (hw - 0.07), 0, zb + 0.02)):
            b.ext([(yr - 0.02, 0.0), (yr + 1.6, 0.0), (yr + 0.9, 0.06), (yr + 0.1, 0.17)], -0.06, 0.06, paint,
                  axis="X", bevel=0.025, seg=2)
        b.box((0.03, 2.6, 0.04), (sx * (hw + 0.012), 0.2, zb - 0.2), "chrome_bright", bevel=0.01, seg=1)
        b.box((0.06, 0.1, 0.18), (sx * hw * 0.7, yr - 0.0, zb + 0.15), "neon_red", bevel=0.02, seg=1)
    # big chrome grille
    b.box((hw * 1.6, 0.06, 0.2), (0, yf + 0.01, zb - 0.35), "chrome_bright", bevel=0.03, seg=1)
    for k in range(6):
        b.box((0.02, 0.03, 0.17), (-hw * 0.7 + k * hw * 0.28, yf + 0.03, zb - 0.35), "metal_black", bevel=0)


def car_suv(b):
    b.meta["bake"] = dict(ao_dist=0.6)
    paint = "carpaint_white"
    L, hw = 4.8, 0.97
    yr, yf = -L / 2, L / 2
    zb = 1.05
    lower = [(yr, hw * 0.9, 0.5, zb), (yr + 0.08, hw, 0.42, zb + 0.03), (-0.5, hw, 0.4, zb + 0.02),
             (yf - 0.9, hw, 0.4, zb), (yf - 0.15, hw * 0.97, 0.44, zb - 0.08), (yf, hw * 0.88, 0.5, zb - 0.14)]
    car_common(b, paint, L, hw, lower, None, (yf - 0.9, yr + 0.85), 0.4, hw * 1.72, zb - 0.28, zb - 0.12,
               head="square", mirrors_y=0.85, rim="metal_galv", tw=0.28, bumper="plastic_black", chassis_z=(0.25, 0.55))
    greenhouse(b, paint, yr + 0.15, yf - 1.2, yr + 0.3, 0.55, hw - 0.04, hw - 0.12, zb, 1.82)
    # roof rails, spare wheel, grille
    for sx in (-1, 1):
        b.box((0.05, 2.6, 0.06), (sx * (hw - 0.18), -0.3, 1.88), "metal_black", bevel=0.01, seg=1)
    b.cyl(0.36, 0.22, (0, yr - 0.02, 0.95), "rubber_black", n=16, axis="Y", rot=(0, 0, math.pi), bevel=0.04, seg=1)
    b.box((hw * 1.3, 0.04, 0.22), (0, yf + 0.0, zb - 0.32), "metal_black", bevel=0.02, seg=1)
    for k in range(3):
        b.box((hw * 1.2, 0.02, 0.02), (0, yf + 0.02, zb - 0.4 + k * 0.07), "chrome_bright", bevel=0)


def car_limo(b):
    """Black stretch limousine with an extra-long glass band, chrome and a little flag holder."""
    b.meta["bake"] = dict(ao_dist=0.6)
    paint = "carpaint_black"
    L, hw = 7.6, 0.95
    yr, yf = -L / 2, L / 2
    zb = 0.9
    lower = [(yr, hw * 0.84, 0.4, zb - 0.1), (yr + 0.1, hw * 0.96, 0.32, zb - 0.02), (yr + 0.6, hw, 0.28, zb + 0.02),
             (0.0, hw, 0.27, zb + 0.02), (yf - 0.7, hw, 0.28, zb - 0.04), (yf - 0.12, hw * 0.95, 0.32, zb - 0.12),
             (yf, hw * 0.84, 0.4, zb - 0.18)]
    car_common(b, paint, L, hw, lower, None, (yf - 0.95, yr + 0.9), 0.35, hw * 1.72, zb - 0.28, zb - 0.16,
               head="square", mirrors_y=1.65, white_wall=True)
    greenhouse(b, paint, yr + 0.85, yf - 1.6, yr + 1.5, 1.1, hw - 0.05, hw - 0.18, zb, 1.42, seat="leather_cream")
    b.box((hw * 1.0, 0.05, 0.18), (0, yf + 0.0, zb - 0.3), "chrome_bright", bevel=0.02, seg=1)
    for k in range(5):
        b.box((0.02, 0.03, 0.15), (-hw * 0.4 + k * hw * 0.2, yf + 0.02, zb - 0.3), "metal_black", bevel=0)
    for sx in (-1, 1):
        b.box((0.025, L * 0.8, 0.03), (sx * (hw + 0.01), 0, zb - 0.12), "chrome_bright", bevel=0)


def van_delivery(b):
    """Boxy delivery van with a cab, a tall cargo box and a painted logo panel."""
    b.meta["bake"] = dict(ao_dist=0.7)
    paint = "carpaint_cream"
    L, hw = 5.6, 1.0
    yr, yf = -L / 2, L / 2
    # cargo box
    b.box((hw * 2, 3.6, 2.0), (0, yr + 1.8, 0.45 + 1.0), paint, bevel=0.08, seg=2, sub=(1.0, 1.0, 1.0))
    # cab
    lower = [(yr + 3.5, hw, 0.42, 1.25), (yf - 0.9, hw, 0.42, 1.15), (yf - 0.2, hw * 0.96, 0.46, 1.0),
             (yf, hw * 0.86, 0.5, 0.9)]
    car_common(b, paint, L, hw, [(yr, hw, 0.45, 0.6)] + lower, None, (yf - 0.85, yr + 1.1), 0.38, hw * 1.7, 0.8,
               0.7, head="square", mirrors_y=yf - 1.1, bumper="plastic_black", chassis_z=(0.22, 0.5))
    greenhouse(b, paint, yr + 3.55, yf - 0.85, yr + 3.65, yf - 1.6, hw - 0.04, hw - 0.1, 1.2, 2.3, pillars=True)
    # logo panel on both sides: a bunch of flowers and the name
    for sx in (-1, 1):
        with b.at((sx * (hw + 0.005), yr + 1.8, 1.55), rz=sx * math.pi / 2 * -1):
            b.box((2.8, 0.01, 1.0), (0, 0, 0), "paint_white", bevel=0)
            F.text(b, "FLORA & CO", 0.26, 0.01, "metal_teal", at=(0.2, 0.01, 0.1), font=F.FONT_SERIF)
            for k, m in enumerate(("foliage_flowerred", "foliage_bougpink", "foliage_floweryellow")):
                b.cyl(0.12, 0.01, (-1.0 + k * 0.15, 0.01, -0.15 + (k % 2) * 0.12), m, n=10, axis="Y", bevel=0)
    # rear doors
    b.box((hw * 1.9, 0.04, 1.8), (0, yr - 0.01, 1.42), paint, bevel=0.02, seg=1)
    b.box((0.02, 0.05, 1.7), (0, yr - 0.02, 1.42), "metal_dark", bevel=0)
    for sx in (-1, 1):
        b.box((0.03, 0.06, 0.3), (sx * 0.12, yr - 0.03, 1.3), "chrome_bright", bevel=0)


def bus_tour(b):
    """Open-top 'homes of the stars' tour bus: lower deck with windows, an open upper deck with seats and a
    railing, a destination sign, a big headline banner."""
    b.meta["bake"] = dict(ao_dist=0.8)
    paint = "carpaint_red"
    L, hw = 10.5, 1.25
    yr, yf = -L / 2, L / 2
    b.box((hw * 2, L - 0.3, 2.0), (0, 0, 0.4 + 1.0), paint, bevel=0.15, seg=3, sub=(1.2, 1.0, 1.0))
    b.box((hw * 2 + 0.02, L - 0.5, 0.75), (0, 0.0, 1.55), "window_dim", bevel=0.06, seg=1, sub=(0, 1.5, 0))
    for k in range(9):
        y = yr + 0.9 + k * 1.05
        for sx in (-1, 1):
            b.box((0.04, 0.08, 0.8), (sx * (hw + 0.01), y, 1.55), paint, bevel=0)
    # windshield + destination sign
    b.box((hw * 1.8, 0.05, 1.0), (0, yf - 0.1, 1.45), "window_dim", bevel=0.05, seg=1, rot=(-0.12, 0, 0))
    b.pane(-hw * 0.88, hw * 0.88, 1.0, 1.95, yf - 0.05, "glass_car")
    b.box((hw * 1.6, 0.06, 0.3), (0, yf - 0.12, 2.2), "metal_black", bevel=0.02, seg=1)
    F.text(b, "STAR TOURS", 0.18, 0.01, "neon_orange", at=(0, yf - 0.08, 2.2))
    # upper deck: floor, low wall, seats, railing, a little canopy at the front
    zd = 2.4
    b.box((hw * 2 - 0.1, L - 0.5, 0.06), (0, 0, zd), "wood_deck", bevel=0.02, seg=1, sub=(0, 1.5, 0))
    for sx in (-1, 1):
        b.box((0.08, L - 0.4, 0.6), (sx * (hw - 0.04), 0, zd + 0.3), paint, bevel=0.03, seg=2, sub=(0, 1.5, 0))
        b.tube([(sx * (hw - 0.04), yr + 0.3, zd + 1.0), (sx * (hw - 0.04), yf - 0.3, zd + 1.0)], 0.03, "chrome_bright", sides=6)
        for k in range(8):
            b.cyl(0.02, 0.4, (sx * (hw - 0.04), yr + 0.4 + k * 1.35, zd + 0.6), "chrome_bright", n=5, bevel=0)
    for k in range(7):
        y = yr + 1.0 + k * 1.2
        for sx in (-1, 1):
            b.box((0.9, 0.45, 0.12), (sx * 0.6, y, zd + 0.45), "leather_cream", bevel=0.04, seg=1)
            b.box((0.9, 0.1, 0.45), (sx * 0.6, y - 0.24, zd + 0.7), "leather_cream", bevel=0.04, seg=1,
                  rot=(-0.15, 0, 0))
            for k2 in range(2):
                b.box((0.05, 0.05, 0.45), (sx * (0.25 + k2 * 0.7), y, zd + 0.2), "chrome_bright", bevel=0)
    b.box((hw * 2 - 0.1, 0.06, 0.6), (0, yr + 0.15, zd + 0.3), paint, bevel=0.03, seg=1)
    b.box((hw * 2 - 0.1, 0.06, 0.6), (0, yf - 0.15, zd + 0.3), paint, bevel=0.03, seg=1)
    # headline banner on both sides
    for sx in (-1, 1):
        with b.at((sx * (hw + 0.012), 0.0, 0.85), rz=-sx * math.pi / 2):
            b.box((6.0, 0.01, 0.42), (0, 0, 0), "paint_yellow", bevel=0)
            F.text(b, "HOMES OF THE STARS", 0.28, 0.01, "metal_red", at=(0, 0.01, -0.01))
    # chassis + wheels (rear twin axle look via a wider rear tyre)
    b.box((hw * 1.7, L * 0.85, 0.3), (0, 0, 0.35), "metal_black", bevel=0.05, seg=1)
    for name, sx, sy in (("wheel_fl", -1, 1), ("wheel_fr", 1, 1), ("wheel_rl", -1, -1), ("wheel_rr", 1, -1)):
        y = (yf - 1.7) if sy > 0 else (yr + 2.0)
        tw = 0.32 if sy > 0 else 0.42
        wheel(b, name, sx * (hw + 0.04 - tw / 2), y, 0.5, tw, rim="metal_galv", side=sx)
        arch(b, sx * (hw + 0.005), y, 0.5, paint, sx)
    lights(b, yf - 0.02, yr + 0.15, hw, 0.85, 1.0, head="square")
    b.box((hw * 1.95, 0.16, 0.22), (0, yf + 0.02, 0.55), "metal_black", bevel=0.05, seg=1)
    b.box((hw * 1.95, 0.16, 0.22), (0, yr + 0.12, 0.55), "metal_black", bevel=0.05, seg=1)


GENERATORS = {
    "car_taxi": car_taxi,
    "car_convertible": car_convertible,
    "car_sedan": car_sedan,
    "car_suv": car_suv,
    "bus_tour": bus_tour,
    "car_limo": car_limo,
    "van_delivery": van_delivery,
}
