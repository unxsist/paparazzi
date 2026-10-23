"""Beach-town buildings (Pier Town, Venice, South Bay): a surf shop, a taco stand, an ice-cream parlour, a wooden
beach cottage and a two-storey motel strip.

Same contract as buildings.py: facade along X facing +Y, 12 m deep (y in [-6, 6]), origin at the ground centre,
road level z = 0, the sidewalk in front at z = 0.15 (thresholds sit at 0.15). Fronts that stand back from the
street (the taco patio, the cottage yard, the motel walk) are paved or planted inside the footprint at sidewalk
level, so the street runs straight in.

Beach towns are wood and paint more than stucco and marble: clapboards and board-and-batten are real geometry
(the Godot wood surface is a plain colour), boards and wetsuits hang on the walls, umbrellas, decks and string
lights make the roofs and yards read from the high game camera.
"""

import math
import os

from mathutils import Vector

from .core import _m, rng, rounded_rect
from . import facade as F
from . import facade3 as G
from . import plants
from . import roofs as R
from .buildings import awning_drip, back_wall_life, bulb_line, corner_pilasters, row, shop, upper
from .props3 import bird_of_paradise

D = 12.0
FY = D / 2
SW = 0.15          # sidewalk level at the facade

# beach colours (existing surface prefixes; the keys are unique to this module)
_m("wood_surfteal", "#5faea4", 0.72)
_m("wood_cottageblue", "#a6cde3", 0.68)
_m("wood_driftwood", "#bcae99", 0.85)
_m("wood_cedar", "#a8794f", 0.75)
_m("stucco_tacored", "#c8452f", 0.88)
_m("stucco_tacoyellow", "#efb02c", 0.88)
_m("stucco_scoopmint", "#a9dfc9", 0.88)
_m("stucco_motelpeach", "#f4c6a0", 0.88)
_m("metal_cottageroof", "#7c8e99", 0.42, 0.35)
_m("metal_solarpanel", "#22304d", 0.2, 0.5)
_m("soil_beachsand", "#e2d0a6", 0.95)
_m("rubber_wetsuitnavy", "#28324a", 0.75)
_m("brick_saltillo", "#cf7f56", 0.8)
_m("plastic_scoopmint", "#93d9c2", 0.5)
_m("plastic_scooppink", "#f4a6c0", 0.5)
_m("plastic_chocolate", "#6b4230", 0.5)
_m("glaze_waffle", "#d9a25e", 0.3)

BOARDS = ("glaze_coral", "glaze_yellow", "glaze_sky", "glaze_white", "lacquer_mint", "lacquer_pink", "glaze_teal",
          "lacquer_mustard", "glaze_red", "glaze_cream", "lacquer_sky")
NOSES = ("glaze_white", "glaze_navy", "glaze_red", "glaze_yellow", "glaze_teal", "glaze_black")


# --------------------------------------------------------------------------- #
# Shared beach pieces
# --------------------------------------------------------------------------- #

def closeups(b, views):
    """Extra preview views for close inspection, only with BEACH_VIEWS=1 in the environment."""
    if os.environ.get("BEACH_VIEWS"):
        b.meta["views"] = [dict(eye=e, target=t, lens=l, suffix=f"close{i}") for i, (e, t, l) in enumerate(views)]


def surfboard(b, base, L, w, mat, rx=0.0, ry=0.0, rz=0.0, t=0.065, kind="short", nose=None, stringer="wood_light",
              fins=None, n=8, lite=False):
    """A surfboard in its local XZ plane, deck facing +Y, tail at ``base``, nose up +Z. ``kind`` short (pointed
    nose) or long (round nose); ``nose`` paints the nose a second colour."""
    if lite:
        n, stringer, nose = 5, None, None
    c, p = (0.42, 0.85) if kind == "short" else (0.5, 0.42)
    k_tail = 0.8 if kind == "short" else 0.9

    def hw(s):
        x = (s - c) / (1 - c) if s >= c else (c - s) / c * k_tail
        return w / 2 * max(0.0, 1.0 - x * x) ** p

    with b.at(base, rx=rx, ry=ry, rz=rz):
        ss = [i / n for i in range(n)]
        poly = [(hw(s), s * L) for s in ss] + [(0.0, L)] + [(-hw(s), s * L) for s in reversed(ss)]
        b.ext(poly, -t / 2, t / 2, mat, axis="Y", bevel=t * 0.3, seg=1)
        if stringer:
            b.box((0.012, 0.004, L * 0.9), (0, t / 2 + 0.0015, L * 0.47), stringer, bevel=0)
        if nose:
            s0, k = 0.8, 4
            tip = [(hw(s0 + (1 - s0) * i / k) * 0.84, (s0 + (1 - s0) * i / k) * L) for i in range(k)]
            pn = tip + [(0.0, L * 0.99)] + [(-x, z) for x, z in reversed(tip)]
            b.ext(pn, t / 2 - 0.004, t / 2 + 0.003, nose, axis="Y", bevel=0)
        if fins:
            for fx, fz, s in ((0.0, 0.07, 1.0), (-w * 0.24, 0.16, 0.8), (w * 0.24, 0.16, 0.8)):
                b.box((0.012, 0.1 * s, 0.13 * s), (fx, -t / 2 - 0.05 * s, fz * L + 0.06), fins, bevel=0)


def lean_board(b, x, wall_y, z, L, w, mat, theta=0.12, t=0.065, **kw):
    """A board standing on its tail at height z, its nose resting against a wall at y = wall_y (frame space, the
    board in front of the wall at +y)."""
    y = wall_y + t / 2 * math.cos(theta) + L * math.sin(theta) + 0.01
    surfboard(b, (x, y, z), L, w, mat, rx=theta, t=t, **kw)


def rack_board(b, x, z, z_rail, y_rail, L, w, mat, theta=0.12, t=0.065, **kw):
    """A board standing on its tail at height z, its back resting on a rail at (y_rail, z_rail) (frame space)."""
    s = (z_rail - z + t / 2 * math.sin(theta)) / math.cos(theta)
    y = y_rail + t / 2 * math.cos(theta) + s * math.sin(theta)
    surfboard(b, (x, y, z), L, w, mat, rx=theta, t=t, **kw)


def wetsuit(b, x, y, z, mat="rubber_black", accent="plastic_teal", rot=0.0, s=1.0):
    """A wetsuit on a hanger hanging from z (frame space, facing +Y): torso, sleeves, legs, a coloured chest band."""
    with b.at((x, y, z), rz=rot, scale=s):
        b.tube([(-0.2, 0, -0.12), (0, 0, -0.03), (0.2, 0, -0.12)], 0.007, "chrome_bright", sides=3, cap=False)
        b.box((0.42, 0.07, 0.62), (0, 0, -0.43), mat, bevel=0.025, seg=1)
        for sx in (-1, 1):
            b.box((0.1, 0.06, 0.66), (sx * 0.265, 0, -0.47), mat, bevel=0, rot=(0, sx * 0.07, 0))
            b.box((0.17, 0.06, 0.82), (sx * 0.1, 0, -1.13), mat, bevel=0)
        b.box((0.44, 0.08, 0.13), (0, 0.0, -0.3), accent, bevel=0)
        b.box((0.06, 0.07, 0.55), (0.24, 0.0, -1.0), accent, bevel=0)
        b.box((0.12, 0.066, 0.1), (0, 0.0, -0.09), mat, bevel=0)


def _intervals(x0, x1, z0, z1, holes):
    """Free x-intervals of [x0, x1] in the band z0..z1 (holes = [(a0, a1, h0, h1)])."""
    cuts = sorted((a0, a1) for a0, a1, h0, h1 in holes if h0 < z1 - 1e-4 and h1 > z0 + 1e-4)
    out, x = [], x0
    for a0, a1 in cuts:
        if a1 <= x:
            continue
        if a0 > x:
            out.append((x, min(a0, x1)))
        x = max(x, a1)
        if x >= x1:
            break
    if x < x1:
        out.append((x, x1))
    return [(a, c) for a, c in out if c - a > 0.05]


def holes_of(ops, face, pad=0.11):
    return [(o.a0 - pad, o.a1 + pad, o.z0 - pad - 0.06, o.z1 + pad + 0.06) for o in ops if o.face == face]


def lap_siding(b, x0, x1, z0, z1, holes=(), mat="wood_cottageblue", course=0.22, t=0.028, seg=1.7, width_at=None):
    """Clapboards in frame space: each course a board face leaning back to the wall with a shadowed lip under it,
    skipping the holes (openings with their casings). ``width_at(z)`` clips the courses (gables)."""
    n = max(1, int(round((z1 - z0) / course)))
    c = (z1 - z0) / n
    for k in range(n):
        zb, zt = z0 + k * c, z0 + (k + 1) * c
        xa, xb = (x0, x1) if width_at is None else width_at((zb + zt) / 2)
        if xb - xa < 0.1:
            continue
        for a, e in _intervals(xa, xb, zb, zt, holes):
            nu = max(1, int(math.ceil((e - a) / seg)))

            def fn(u, v, a=a, e=e, zb=zb, zt=zt):
                x = a + (e - a) * u
                if v < 0.25:
                    return Vector((x, 0.004, zt))
                if v < 0.75:
                    return Vector((x, t, zb + 0.004))
                return Vector((x, 0.004, zb))
            b.sheet(fn, nu, 2, mat)


def battens(b, x0, x1, z0, z1, holes=(), mat="wood_white", step=0.4, w=0.06, d=0.03):
    """Board-and-batten: vertical battens every ``step`` (frame space), broken around the holes."""
    n = max(1, int(round((x1 - x0) / step)))
    for k in range(n + 1):
        x = x0 + (x1 - x0) * k / n
        zs = [(z0, z1)]
        for a0, a1, h0, h1 in holes:
            if a0 - w / 2 < x < a1 + w / 2:
                nz = []
                for p, q in zs:
                    if h1 <= p or h0 >= q:
                        nz.append((p, q))
                        continue
                    if h0 > p:
                        nz.append((p, h0))
                    if h1 < q:
                        nz.append((h1, q))
                zs = nz
        for p, q in zs:
            if q - p > 0.08:
                b.span(x - w / 2, x + w / 2, -0.005, d, p, q, mat, bevel=0)


def casing(b, op, mat="wood_white", w=0.1, d=0.045, sill=True, head=0.15, base=None):
    """Flat board trim round an opening (frame space): jambs, a head with a drip cap, a sill and apron."""
    a0, a1, z0, z1 = op.a0, op.a1, op.z0, op.z1
    zb = z0 if base is None else base
    b.span(a0 - w, a0, -0.01, d, zb, z1, mat, bevel=0)
    b.span(a1, a1 + w, -0.01, d, zb, z1, mat, bevel=0)
    b.span(a0 - w - 0.02, a1 + w + 0.02, -0.01, d + 0.01, z1, z1 + head, mat, bevel=0)
    b.span(a0 - w - 0.05, a1 + w + 0.05, -0.01, d + 0.05, z1 + head, z1 + head + 0.04, mat, bevel=0)
    if sill:
        b.span(a0 - w - 0.04, a1 + w + 0.04, -0.01, d + 0.07, z0 - 0.05, z0, mat, bevel=0)
        b.span(a0 - w + 0.02, a1 + w - 0.02, -0.01, d, z0 - 0.17, z0 - 0.05, mat, bevel=0)


def railing(b, p0, p1, z, h=1.0, mat="wood_white", step=0.17, bal=0.04, post=0.1, posts=(True, True), cap=0.12):
    """Wooden railing from p0 to p1 (x, y in the current frame) on a floor at z: posts, cap rail, balusters."""
    p0, p1 = Vector((p0[0], p0[1], 0)), Vector((p1[0], p1[1], 0))
    d = p1 - p0
    L = d.length
    with b.at((p0.x, p0.y, z), rz=math.atan2(d.y, d.x)):
        for x, on in zip((0.0, L), posts):
            if on:
                b.box((post, post, h + 0.06), (x, 0, (h + 0.06) / 2), mat, bevel=0)
                b.box((post + 0.05, post + 0.05, 0.05), (x, 0, h + 0.085), mat, bevel=0)
        b.box((L, cap, 0.045), (L / 2, 0, h - 0.0225), mat, bevel=0.012, seg=1)
        b.box((L, 0.055, 0.06), (L / 2, 0, h - 0.08), mat, bevel=0)
        b.box((L, 0.055, 0.05), (L / 2, 0, 0.1), mat, bevel=0)
        n = max(1, int(round(L / step)))
        for k in range(1, n):
            b.box((bal, bal, h - 0.23), (L * k / n, 0, 0.125 + (h - 0.23) / 2), mat, bevel=0)


def metal_railing(b, p0, p1, z, h=1.0, mat="lacquer_teal", step=0.16, r=0.011, posts=(True, True)):
    """Steel pipe railing: top and bottom rails, round bars."""
    p0, p1 = Vector((p0[0], p0[1], 0)), Vector((p1[0], p1[1], 0))
    d = p1 - p0
    L = d.length
    with b.at((p0.x, p0.y, z), rz=math.atan2(d.y, d.x)):
        b.tube([(0, 0, h), (L, 0, h)], 0.028, mat, sides=6)
        b.tube([(0, 0, 0.1), (L, 0, 0.1)], 0.016, mat, sides=4)
        for x, on in zip((0.0, L), posts):
            if on:
                b.cyl(0.03, h, (x, 0, 0), mat, n=6, bevel=0)
        n = max(1, int(round(L / step)))
        for k in range(1, n):
            b.cyl(r, h - 0.1, (L * k / n, 0, 0.1), mat, n=4, bevel=0, cap=False)


def picket_fence(b, x0, x1, y, z, h=0.95, mat="wood_white", step=0.18):
    """White picket fence along x at y (current frame)."""
    L = x1 - x0
    for zz in (z + 0.22, z + h - 0.28):
        b.span(x0, x1, y - 0.045, y - 0.01, zz, zz + 0.07, mat, bevel=0)
    n = max(1, int(round(L / step)))
    poly = [(-0.04, 0.0), (0.04, 0.0), (0.04, h - 0.07), (0.0, h), (-0.04, h - 0.07)]
    for k in range(n + 1):
        x = x0 + L * k / n
        with b.at((x, 0, z)):
            b.ext(poly, y - 0.01, y + 0.012, mat, axis="Y", bevel=0)
    for x in (x0, x1):
        b.box((0.09, 0.09, h + 0.05), (x, y - 0.03, z + (h + 0.05) / 2), mat, bevel=0.01, seg=1)


def adirondack(b, x, y, z, rot=0.0, mat="lacquer_coral"):
    """Adirondack chair facing +Y in its own frame: slatted sloping seat, fan back, broad arms."""
    with b.at((x, y, z), rz=rot):
        for k in range(4):
            b.box((0.58, 0.13, 0.03), (0, 0.3 - k * 0.15, 0.36 - k * 0.035), mat, bevel=0)
        for k in range(5):
            xx = (k - 2) * 0.115
            b.box((0.09, 0.03, 0.82), (xx * 1.05, -0.38, 0.72), mat, bevel=0, rot=(-0.4, xx * 0.5, 0))
        b.box((0.62, 0.05, 0.06), (0, -0.29, 0.52), mat, bevel=0)
        for sx in (-1, 1):
            b.box((0.13, 0.78, 0.03), (sx * 0.36, 0.1, 0.62), mat, bevel=0)
            b.box((0.05, 0.05, 0.62), (sx * 0.36, 0.42, 0.31), mat, bevel=0)
            b.box((0.05, 0.62, 0.06), (sx * 0.3, 0.05, 0.25), mat, bevel=0, rot=(0.16, 0, 0))


def side_table(b, x, y, z, top="wood_white", r=0.24, h=0.48):
    b.cyl(r, 0.035, (x, y, z + h - 0.035), top, n=12, bevel=0.01, seg=1)
    b.cyl(0.025, h - 0.03, (x, y, z), "metal_black", n=5, bevel=0)
    b.cyl(r * 0.6, 0.02, (x, y, z), "metal_black", n=8, bevel=0)


def pot_plant(b, x, y, z, seed, r=0.18, h=0.32, pot="brick_terracotta", greens="shrub", flowers=None, n=3):
    b.cyl(r, h, (x, y, z), pot, n=10, r2=r * 1.2, bevel=0.012, seg=1)
    b.cyl(r * 1.1, 0.02, (x, y, z + h - 0.035), "soil_pot", n=8, bevel=0)
    plants.puff_bush(b, (x, y, z + h - 0.03), r * 1.35, r * 2.1, seed, greens=greens, flowers=flowers, n=n)


def towel(b, x, y, z, mats, w=0.7, drop=0.55, rot=0.0):
    """A striped beach towel folded over a rail at (x, y, z): two hanging panels."""
    with b.at((x, y, z), rz=rot):
        n = len(mats)
        for i, m in enumerate(mats):
            xa, xb = -w / 2 + w * i / n, -w / 2 + w * (i + 1) / n
            for sy in (-1, 1):
                b.sheet(lambda u, v, xa=xa, xb=xb, sy=sy: Vector((xa + (xb - xa) * u, sy * (0.035 + 0.015 * v),
                                                                  0.01 - drop * v * (0.85 if sy < 0 else 1.0))),
                        1, 2, m)
            b.sheet(lambda u, v, xa=xa, xb=xb: Vector((xa + (xb - xa) * u, -0.035 + 0.07 * v,
                                                       0.012 + 0.01 * math.sin(math.pi * v))), 1, 2, m)


def tile_band(b, x0, x1, z0, z1, mats=("glaze_white", "glaze_navy"), tile=0.2, y=0.014, border=None, grout=None):
    """Glazed wall tiles (frame space): one +Y quad per tile, grout showing between them."""
    nx = max(1, int(round((x1 - x0) / tile)))
    nz = max(1, int(round((z1 - z0) / tile)))
    tw, th = (x1 - x0) / nx, (z1 - z0) / nz
    if grout:
        b.decal(b.pane(x0, x1, z0, z1, y - 0.008, grout))
    for i in range(nx):
        for j in range(nz):
            m = border if (border and j == nz - 1) else mats[(i + j) % len(mats)]
            b.decal(b.pane(x0 + i * tw + 0.007, x0 + (i + 1) * tw - 0.007, z0 + j * th + 0.007,
                           z0 + (j + 1) * th - 0.007, y, m))


def wave_stripe(b, x0, x1, z, y, mat, amp=0.05, waves=3.0, width=0.06):
    """A painted wave line on a wall (frame space): a flat ribbon following a sine."""
    n = int(waves * 8)
    pts = [(x0 + (x1 - x0) * i / n, y, z + amp * math.sin(2 * math.pi * waves * i / n)) for i in range(n + 1)]
    b.sweep([(-width / 2, 0.0), (width / 2, 0.0), (width / 2, 0.006), (-width / 2, 0.006)], pts, mat,
            up=(0, 1, 0))


def tile_floor(b, x0, x1, y0, y1, z, mats, tile=0.5, gap=0.012, wet=None):
    """Square floor tiles laid on a slab that stops a centimetre lower (the slab shows as the grout lines);
    ``wet(co)`` authors damp zones on the tiles."""
    nx = max(1, int(round((x1 - x0) / tile)))
    ny = max(1, int(round((y1 - y0) / tile)))
    allv = []
    for i in range(nx):
        for j in range(ny):
            xa, xb = x0 + (x1 - x0) * i / nx + gap / 2, x0 + (x1 - x0) * (i + 1) / nx - gap / 2
            ya, yb_ = y0 + (y1 - y0) * j / ny + gap / 2, y0 + (y1 - y0) * (j + 1) / ny - gap / 2
            allv += b.poly([(xa, ya), (xb, ya), (xb, yb_), (xa, yb_)], mats[(i + j) % len(mats)], z=z)
    if wet:
        b.wet(allv, wet)
    return allv


def solar_array(b, x0, y0, z, nx, ny, tilt=0.22, pw=1.0, pl=1.6, rot=0.0):
    """Racked solar panels on a flat roof (building space), tilted toward +Y."""
    with b.at((x0, y0, z), rz=rot):
        for j in range(ny):
            for i in range(nx):
                cx, cy = i * (pw + 0.06), j * (pl * math.cos(tilt) + 0.7)
                zc = 0.25 + pl / 2 * math.sin(tilt)
                b.box((pw, pl, 0.04), (cx, cy, zc), "metal_solarpanel", bevel=0, rot=(tilt, 0, 0))
                b.box((pw + 0.03, pl + 0.03, 0.03), (cx, cy, zc - 0.022), "metal_galv", bevel=0, rot=(tilt, 0, 0))
                for k in (1, 2):
                    b.box((pw, 0.012, 0.045), (cx, cy + (k / 3 - 0.5) * pl * math.cos(tilt),
                                               zc + (k / 3 - 0.5) * pl * math.sin(tilt)), "metal_galv", bevel=0,
                          rot=(tilt, 0, 0))
                for sy in (-1, 1):
                    hz = zc + sy * pl / 2 * math.sin(tilt) * 0.9
                    b.box((0.05, 0.05, hz), (cx, cy + sy * pl * 0.42 * math.cos(tilt), hz / 2), "metal_galvdark",
                          bevel=0)
            b.box((nx * (pw + 0.06), 0.08, 0.06), ((nx - 1) * (pw + 0.06) / 2, j * (pl * math.cos(tilt) + 0.7), 0.03),
                  "concrete_grey", bevel=0)


def mini_condenser(b, x, y, z, rot=0.0, s=0.8):
    """A small rooftop condenser: a pad, a soft white cabinet, a round fan grille on the front (+y local)."""
    with b.at((x, y, z), rz=rot):
        b.box((s * 1.1, s * 0.5, 0.06), (0, 0, 0.03), "concrete_grey", bevel=0)
        b.box((s, s * 0.4, s * 0.75), (0, 0, 0.06 + s * 0.375), "metal_white", bevel=0.03, seg=1)
        b.cyl(s * 0.28, 0.02, (-s * 0.12, s * 0.2, 0.06 + s * 0.375), "metal_black", n=10, axis="Y", bevel=0)
        for k in range(2):
            b.box((s * 0.6, 0.012, 0.015), (-s * 0.12, s * 0.225, 0.06 + s * 0.375), "metal_galvdark", bevel=0,
                  rot=(0, k * math.pi / 2, 0))


def simple_parapet(b, W, D, z, h, wall, coping="concrete_coping", t=0.26):
    """Plain parapet walls round a flat roof with a coping (cheaper than facade.parapet for long low runs)."""
    hw, hd = W / 2, D / 2
    for x0, x1, y0, y1 in ((-hw, hw, -hd, -hd + t), (-hw, hw, hd - t, hd), (-hw, -hw + t, -hd + t, hd - t),
                           (hw - t, hw, -hd + t, hd - t)):
        b.span(x0, x1, y0, y1, z - 0.05, z + h, wall, bevel=0.02, seg=1, sub=(3.0, 3.0, 0))
    o = 0.05
    for x0, x1, y0, y1 in ((-hw - o, hw + o, -hd - o, -hd + t + o), (-hw - o, hw + o, hd - t - o, hd + o),
                           (-hw - o, -hw + t + o, -hd + t + o, hd - t - o), (hw - t - o, hw + o, -hd + t + o, hd - t - o)):
        b.span(x0, x1, y0, y1, z + h, z + h + 0.08, coping, bevel=0.02, seg=1)


def water_heater(b, x, y, z, r=0.3, h=1.4, mat="metal_white"):
    b.box((r * 2.6, r * 2.6, 0.08), (x, y, z + 0.04), "concrete_grey", bevel=0.01, seg=1)
    b.cyl(r, h, (x, y, z + 0.08), mat, n=12, bevel=0.04, seg=1)
    b.cyl(r * 0.92, 0.08, (x, y, z + h + 0.08), "metal_galvdark", n=12, r2=r * 0.4, bevel=0)
    b.tube([(x, y, z + h + 0.15), (x, y, z + h + 0.55), (x + 0.1, y, z + h + 0.62)], 0.04, "metal_galvdark", sides=6)
    b.tube([(x + r, y, z + 0.4), (x + r + 0.3, y, z + 0.4), (x + r + 0.3, y, z + 0.06)], 0.02, "metal_galv", sides=4)


def picnic_table(b, x, y, z, rot=0.0, top="wood_bench", frame="wood_dark", L=1.8):
    with b.at((x, y, z), rz=rot):
        for k in range(4):
            b.box((L, 0.165, 0.04), (0, -0.27 + k * 0.18, 0.76), top, bevel=0.008, seg=1)
        for sy in (-1, 1):
            b.box((L, 0.27, 0.04), (0, sy * 0.66, 0.45), top, bevel=0.008, seg=1)
            for sx in (-1, 1):
                b.box((0.06, 0.06, 0.92), (sx * (L / 2 - 0.28), sy * 0.43, 0.38), frame, bevel=0,
                      rot=(sy * 0.6, 0, 0))
        for sx in (-1, 1):
            b.box((0.06, 1.55, 0.06), (sx * (L / 2 - 0.28), 0, 0.42), frame, bevel=0)


def bench_seat(b, x, y, z, rot=0.0, L=1.5, seat="wood_bench", frame="metal_black"):
    with b.at((x, y, z), rz=rot):
        for k in range(3):
            b.box((L, 0.1, 0.035), (0, -0.12 + k * 0.12, 0.44), seat, bevel=0.006, seg=1)
        for k in range(2):
            b.box((L, 0.09, 0.03), (0, -0.24, 0.62 + k * 0.14), seat, bevel=0.006, seg=1, rot=(-0.2, 0, 0))
        for sx in (-1, 1):
            b.box((0.05, 0.45, 0.05), (sx * (L / 2 - 0.15), 0, 0.41), frame, bevel=0)
            b.box((0.05, 0.05, 0.42), (sx * (L / 2 - 0.15), 0.18, 0.21), frame, bevel=0)
            b.box((0.05, 0.05, 0.8), (sx * (L / 2 - 0.15), -0.22, 0.4), frame, bevel=0, rot=(-0.12, 0, 0))


# --------------------------------------------------------------------------- #
# Interiors (frame space: x along, the room from y = y0 back to y0 - depth, floor at z0)
# --------------------------------------------------------------------------- #

def interior_surf():
    def fn(b, a0, a1, z0, y0, depth, h):
        r = rng("surf_in")
        yb = y0 - depth
        w = a1 - a0
        b.decal(b.span(a0 + w * 0.3, a0 + w * 0.7, y0 - depth * 0.75, y0 - depth * 0.3, z0 + 0.002, z0 + 0.006,
                       "fabric_rug", bevel=0))
        # wetsuits on a chrome rail along the left of the back wall
        xs, xm = a0 + 0.3, a0 + w * 0.42
        b.tube([(xs, yb + 0.28, z0 + 2.25), (xm, yb + 0.28, z0 + 2.25)], 0.015, "chrome_bright", sides=5)
        for sx in (xs, xm):
            b.tube([(sx, yb + 0.28, z0 + 2.25), (sx, yb + 0.02, z0 + 2.25)], 0.012, "chrome_bright", sides=4)
        accents = ("plastic_teal", "plastic_pink", "plastic_yellow", "plastic_blue", "plastic_orange")
        nws = int((xm - xs) / 0.47)
        for k in range(nws):
            wetsuit(b, xs + 0.26 + k * 0.47, yb + 0.28, z0 + 2.25,
                    mat="rubber_wetsuitnavy" if k % 3 == 1 else "rubber_black", accent=accents[k % 5],
                    rot=r.uniform(-0.12, 0.12))
        F.text(b, "WETSUITS", 0.14, 0.0, "paint_white", at=((xs + xm) / 2, yb + 0.02, z0 + 2.42), font=F.FONT_SANS)
        # a rack of boards standing on end against the right of the back wall
        b.span(xm + 0.1, a1 - 0.12, yb + 0.02, yb + 0.6, z0, z0 + 0.1, "wood_light", bevel=0.01, seg=1)
        b.span(xm + 0.1, a1 - 0.12, yb + 0.02, yb + 0.1, z0 + 1.7, z0 + 1.78, "wood_light", bevel=0)
        x, k = xm + 0.36, 0
        while x < a1 - 0.3:
            L = r.uniform(1.85, 2.55)
            lean_board(b, x, yb + 0.1, z0 + 0.1, L, r.uniform(0.46, 0.56), BOARDS[(k * 3 + 1) % len(BOARDS)],
                       theta=0.1, kind="long" if L > 2.35 else "short", lite=True)
            x += 0.42
            k += 1
        F.text(b, "SURF", 0.42, 0.0, "neon_teal", at=(xm + (a1 - xm) / 2, yb + 0.03, z0 + 2.55), font=F.FONT_SANS,
               spacing=1.2)
        # skateboard decks on the back wall over the wetsuits
        for k, m in enumerate(("plastic_red", "plastic_yellow", "plastic_teal")):
            b.box((0.8, 0.02, 0.2), (xs + 0.5 + k * 0.85, yb + 0.03, z0 + 2.75), m, bevel=0.06, seg=1)
        # t-shirts and boardshorts on a rack, a counter with a till by the door
        G.clothes_rack(b, a0 + 0.9, a0 + 1.75, y0 - depth * 0.45, z0, ("fabric_sky", "fabric_coral", "fabric_white",
                                                                       "fabric_mustard", "fabric_teal", "fabric_navy"),
                       "sf_rack", h=1.35, kind="coat")
        cx = a1 - 1.9
        b.span(cx - 0.65, cx + 0.65, y0 - 1.9, y0 - 1.3, z0, z0 + 0.98, "wood_surfteal", bevel=0.02, seg=1)
        b.span(cx - 0.7, cx + 0.7, y0 - 1.95, y0 - 1.25, z0 + 0.98, z0 + 1.03, "wood_light", bevel=0.01, seg=1)
        b.box((0.34, 0.28, 0.2), (cx + 0.3, y0 - 1.6, z0 + 1.13), "metal_dark", bevel=0.02, seg=1)
        for k, m in enumerate(("plastic_pink", "plastic_yellow", "plastic_teal", "plastic_white")):
            b.box((0.07, 0.07, 0.09), (cx - 0.4 + k * 0.09, y0 - 1.5, z0 + 1.075), m, bevel=0.01, seg=1)
        # the window display: three boards on a low stand, tails down, decks to the street
        b.span(a0 + 0.3, a0 + w * 0.62, y0 - 0.75, y0 - 0.3, z0, z0 + 0.22, "wood_driftwood", bevel=0.015, seg=1)
        for k, (dx, L, m) in enumerate(((0.75, 2.2, "glaze_yellow"), (1.45, 2.5, "glaze_sky"), (2.15, 2.05, "glaze_coral"))):
            surfboard(b, (a0 + dx, y0 - 0.55, z0 + 0.22), L, 0.54, m, rx=0.07, kind="long" if L > 2.3 else "short",
                      nose=("glaze_white", "glaze_navy", "glaze_white")[k], n=8)
        for k in range(3):
            G.pendant(b, a0 + w * (k + 0.5) / 3, y0 - depth * 0.5, z0 + h, drop=0.5, shade="glaze_white")
    return fn


def interior_loft(sofa="fabric_teal"):
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        cx = (a0 + a1) / 2
        b.decal(b.span(a0 + 0.15, a1 - 0.15, yb + 0.3, y0 - 0.15, z0 + 0.002, z0 + 0.006, "fabric_rug", bevel=0))
        sw = min(1.9, w - 0.3)
        b.box((sw, 0.75, 0.42), (cx, yb + 0.45, z0 + 0.21), sofa, bevel=0.08, seg=1)
        b.box((sw, 0.22, 0.5), (cx, yb + 0.13, z0 + 0.62), sofa, bevel=0.07, seg=1)
        for k, m in enumerate(("fabric_coral", "fabric_mustard")):
            b.box((0.36, 0.14, 0.32), (cx - 0.5 + k * 1.0, yb + 0.32, z0 + 0.6), m, bevel=0.06, seg=1, rot=(-0.3, 0, 0))
        surfboard(b, (cx - 1.1, yb + 0.05, z0 + 1.6), 2.2, 0.5, "glaze_coral", ry=math.pi / 2, kind="long",
                  lite=True)
        b.cyl(0.18, 0.04, (a1 - 0.3, yb + 0.35, z0), "metal_black", n=8, bevel=0)
        b.cyl(0.015, 1.4, (a1 - 0.3, yb + 0.35, z0), "metal_black", n=4, bevel=0)
        b.lathe([(0.1, 0.0), (0.2, -0.26), (0.0, -0.26)], (a1 - 0.3, yb + 0.35, z0 + 1.62), "neon_bulb", n=8,
                close_top=True, close_bottom=False)
        pot_plant(b, a0 + 0.3, y0 - 0.35, z0, "loft_pp", r=0.16, h=0.3, greens="shrub")
    return fn


def interior_taqueria():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        G.checker_floor(b, a0 + 0.02, a1 - 0.02, y0, yb + 0.02, z0, mats=("glaze_white", "glaze_red"), tile=0.4)
        # the inside counter behind the window: aguas frescas in big glass jars, the till
        cy = y0 - 0.45
        b.span(a0 + 0.05, a1 - 0.05, cy - 0.3, cy + 0.3, z0, 0.98, "lacquer_yellow", bevel=0.015, seg=1)
        b.span(a0 + 0.02, a1 - 0.02, cy - 0.33, cy + 0.32, 0.98, 1.03, "chrome_smoked", bevel=0.008, seg=1)
        for k, m in enumerate(("glaze_red", "glaze_cream", "glaze_yellow")):
            x = a0 + 0.4 + k * 0.4
            b.cyl(0.15, 0.4, (x, cy, 1.03), "glass_shop", n=10, bevel=0)
            b.cyl(0.13, 0.28, (x, cy, 1.06), m, n=10, bevel=0)
            b.cyl(0.155, 0.04, (x, cy, 1.43), "chrome_bright", n=10, bevel=0)
        b.box((0.36, 0.3, 0.22), (a1 - 0.45, cy, 1.14), "metal_dark", bevel=0.02, seg=1)
        # the kitchen: plancha and hood, shelves of bottles and cans, a menu, papel picado
        b.span(a0 + 0.1, a1 - 0.1, yb + 0.05, yb + 0.65, z0, 0.95, "chrome_smoked", bevel=0.015, seg=1)
        b.span(a0 + 0.4, a0 + 1.6, yb + 0.1, yb + 0.6, 0.95, 1.0, "metal_dark", bevel=0.005, seg=1)
        b.box((1.5, 0.75, 0.45), (a0 + 1.0, yb + 0.4, 2.05), "chrome_bright", bevel=0.02, seg=1, taper=(0.75, 0.6))
        for k in range(3):
            b.blob((a0 + 0.6 + k * 0.35, yb + 0.35, 1.04), 0.08, ("plastic_brown", "foliage_shrub", "plastic_red")[k],
                   seed=f"tq{k}", subdiv=0, amp=0.25, scale=(1.2, 1.0, 0.4))
        for zz in (1.45, 1.85):
            b.span(a0 + 1.8, a1 - 0.2, yb + 0.02, yb + 0.25, zz, zz + 0.03, "wood_light", bevel=0)
            for i in range(int((a1 - a0 - 2.1) / 0.13)):
                b.cyl(0.04, 0.2, (a0 + 1.9 + i * 0.13, yb + 0.13, zz + 0.03),
                      ("plastic_red", "plastic_green", "plastic_orange", "glass_shop", "plastic_yellow")[(i + int(zz * 3)) % 5],
                      n=6, bevel=0)
        G.menu_board(b, a0 + 2.3, 2.05, w=0.9, h=0.5, y=yb + 0.01, title="HOY", lines=3)
        pts = [(a0 + 0.1, y0 - depth * 0.55, h + z0 - 0.15), (a1 - 0.1, y0 - depth * 0.55, h + z0 - 0.15)]
        b.tube(pts, 0.004, "fabric_white", sides=3, cap=False)
        flags = ("fabric_pink", "fabric_yellow", "fabric_teal", "fabric_coral", "fabric_green", "fabric_lilac")
        for k in range(int(w / 0.3)):
            x = a0 + 0.25 + k * 0.3
            b.pane(x - 0.11, x + 0.11, h + z0 - 0.42, h + z0 - 0.16, y0 - depth * 0.55, flags[k % len(flags)])
        G.pendant(b, a0 + w * 0.5, y0 - depth * 0.5, z0 + h, drop=0.35, shade="lacquer_red")
    return fn


def interior_dining():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        G.checker_floor(b, a0 + 0.02, a1 - 0.02, y0, yb + 0.02, z0, mats=("brick_saltillo", "brick_terracotta"),
                        tile=0.4)
        x = (a0 + a1) / 2
        ty = y0 - depth * 0.55
        b.cyl(0.38, 0.04, (x, ty, z0 + 0.74), "glaze_teal", n=12, bevel=0.01, seg=1)
        b.cyl(0.03, 0.74, (x, ty, z0), "metal_black", n=5, bevel=0)
        for sx in (-1, 1):
            b.box((0.4, 0.4, 0.05), (x + sx * 0.6, ty, z0 + 0.45), "lacquer_red", bevel=0.01, seg=1)
            b.box((0.4, 0.05, 0.45), (x + sx * 0.6, ty - 0.2, z0 + 0.7), "lacquer_red", bevel=0.01, seg=1)
        G.poster(b, x, z0 + 1.7, 0.6, 0.8, ("plastic_yellow", "plastic_red", "plastic_teal", "plastic_black"), "LUCHA",
                 frame="wood_dark", y=yb + 0.01)
        G.pendant(b, x, ty, z0 + h, drop=0.45, shade="glaze_yellow")
    return fn


def interior_scoops():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        G.checker_floor(b, a0 + 0.02, a1 - 0.02, y0, yb + 0.02, z0, mats=("glaze_white", "glaze_pink"), tile=0.4)
        # the dipping cabinet: mint front, pink panels, a glass hood over tubs of every colour
        cy = yb + 1.45
        ca, cb = a0 + 0.5, a1 - 1.7
        b.span(ca, cb, cy - 0.35, cy + 0.35, z0, z0 + 0.95, "lacquer_mint", bevel=0.02, seg=1)
        for k in range(int((cb - ca) / 0.6)):
            b.span(ca + 0.08 + k * 0.6, ca + 0.52 + k * 0.6, cy + 0.35, cy + 0.37, z0 + 0.15, z0 + 0.8, "lacquer_pink",
                   bevel=0)
        b.span(ca - 0.03, cb + 0.03, cy - 0.38, cy + 0.38, z0 + 0.95, z0 + 1.0, "chrome_bright", bevel=0.008, seg=1)
        flav = ("plastic_scooppink", "plastic_cream", "plastic_chocolate", "plastic_scoopmint", "plastic_yellow",
                "plastic_brown", "plastic_scooppink", "plastic_white", "plastic_orange", "plastic_scoopmint")
        n = int((cb - ca - 0.2) / 0.3)
        for i in range(n):
            for j in range(2):
                x = ca + 0.2 + i * 0.3
                b.cyl(0.12, 0.06, (x, cy - 0.12 + j * 0.26, z0 + 0.95), flav[(i * 2 + j) % len(flav)], n=8, bevel=0)
        b.span(ca, cb, cy - 0.05, cy + 0.38, z0 + 1.28, z0 + 1.31, "glass_shop", bevel=0)
        b.span(ca, cb, cy + 0.36, cy + 0.38, z0 + 1.0, z0 + 1.28, "glass_shop", bevel=0)
        # the soda fountain and a shake mixer on the back counter, cones stacked on a shelf, menus over all
        b.span(a0 + 0.2, a1 - 0.2, yb + 0.03, yb + 0.6, z0, z0 + 0.92, "lacquer_white", bevel=0.015, seg=1)
        b.span(a0 + 0.18, a1 - 0.18, yb + 0.02, yb + 0.62, z0 + 0.92, z0 + 0.96, "marble_pink", bevel=0.008, seg=1)
        for k in range(4):
            b.tube([(a0 + 1.0 + k * 0.18, yb + 0.15, z0 + 0.96), (a0 + 1.0 + k * 0.18, yb + 0.15, z0 + 1.35),
                    (a0 + 1.0 + k * 0.18, yb + 0.32, z0 + 1.3)], 0.02, "chrome_bright", sides=5)
        b.box((0.22, 0.2, 0.42), (a1 - 0.9, yb + 0.3, z0 + 1.17), "lacquer_mint", bevel=0.03, seg=1)
        b.cyl(0.07, 0.18, (a1 - 0.9, yb + 0.4, z0 + 0.98), "chrome_bright", n=8, bevel=0)
        b.span(a0 + 0.3, a1 - 0.3, yb + 0.02, yb + 0.22, z0 + 1.55, z0 + 1.58, "wood_white", bevel=0)
        for k in range(int((w - 0.8) / 0.22)):
            b.cyl(0.0, 0.2, (a0 + 0.45 + k * 0.22, yb + 0.12, z0 + 1.58), "glaze_waffle", n=6, r2=0.05, bevel=0)
        for k, (t, m) in enumerate((("SCOOPS", "lacquer_pink"), ("SUNDAES", "lacquer_mint"), ("SHAKES", "lacquer_sky"))):
            x = a0 + w * (k + 0.5) / 3
            b.box((w / 3 - 0.3, 0.03, 0.6), (x, yb + 0.02, z0 + 2.15), m, bevel=0.01, seg=1)
            F.text(b, t, 0.13, 0.0, "paint_white", at=(x, yb + 0.037, z0 + 2.33), font=F.FONT_SANS)
            for j in range(3):
                b.box((w / 3 - 0.8, 0.004, 0.025), (x - 0.1, yb + 0.037, z0 + 2.17 - j * 0.11), "paint_white", bevel=0)
        # a neon cone on the back wall
        cxn = a1 - 0.9
        b.tube([(cxn - 0.22, yb + 0.06, z0 + 2.55), (cxn, yb + 0.06, z0 + 1.95), (cxn + 0.22, yb + 0.06, z0 + 2.55)],
               0.02, "neon_orange", sides=4)
        b.ring(0.18, 0.21, 0.0, 0.03, (cxn, yb + 0.05, z0 + 2.7), "neon_pink", n=14, rot=(-math.pi / 2, 0, 0))
        # a window counter with stools, facing the street
        b.span(a0 + 0.15, a0 + w * 0.6, y0 - 0.45, y0 - 0.12, z0 + 1.0, z0 + 1.05, "marble_white", bevel=0.008, seg=1)
        for k in range(2):
            b.box((0.04, 0.2, 0.25), (a0 + 0.4 + k * (w * 0.6 - 0.5), y0 - 0.25, z0 + 0.86), "chrome_bright", bevel=0)
        for k in range(4):
            x = a0 + 0.55 + k * (w * 0.6 - 0.8) / 3
            b.cyl(0.025, 0.72, (x, y0 - 0.75, z0), "chrome_bright", n=6, bevel=0)
            b.cyl(0.17, 0.02, (x, y0 - 0.75, z0), "chrome_bright", n=8, bevel=0)
            b.cyl(0.19, 0.09, (x, y0 - 0.75, z0 + 0.72), ("lacquer_pink", "lacquer_mint")[k % 2], n=12, bevel=0.03,
                  seg=1)
        for k in range(3):
            G.pendant(b, a0 + w * (k + 0.5) / 3, y0 - depth * 0.45, z0 + h, drop=0.55, shade="glaze_pink")
    return fn


def interior_office():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        G.checker_floor(b, a0 + 0.02, a1 - 0.02, y0, yb + 0.02, z0, mats=("glaze_white", "glaze_teal"), tile=0.4)
        cy = yb + 0.9
        b.span(a0 + 0.3, a1 - 0.3, cy - 0.25, cy + 0.25, z0, z0 + 1.05, "lacquer_teal", bevel=0.02, seg=1)
        b.span(a0 + 0.25, a1 - 0.25, cy - 0.3, cy + 0.3, z0 + 1.05, z0 + 1.1, "wood_cherry", bevel=0.01, seg=1)
        b.lathe([(0.0, 0.0), (0.06, 0.0), (0.05, 0.04), (0.0, 0.07)], (a0 + 0.6, cy + 0.1, z0 + 1.1), "gold_bright", n=8)
        F.text(b, "OFFICE", 0.12, 0.0, "paint_white", at=((a0 + a1) / 2, cy + 0.252, z0 + 0.75), font=F.FONT_SANS)
        # key board with tags
        b.span(a0 + 0.5, a1 - 0.5, yb + 0.02, yb + 0.05, z0 + 1.4, z0 + 2.1, "wood_cherry", bevel=0.01, seg=1)
        for i in range(4):
            for j in range(2):
                x = a0 + 0.7 + i * (w - 1.4) / 3
                b.box((0.05, 0.02, 0.1), (x, yb + 0.06, z0 + 1.6 + j * 0.3), "brass_polished", bevel=0)
        # brochure rack and a palm in a pot
        b.span(a0 + 0.15, a0 + 0.55, y0 - 1.0, y0 - 0.8, z0, z0 + 1.3, "metal_white", bevel=0.01, seg=1)
        for k in range(8):
            b.box((0.1, 0.02, 0.18), (a0 + 0.25 + (k % 3) * 0.12, y0 - 0.79, z0 + 0.5 + (k // 3) * 0.3),
                  ("plastic_teal", "plastic_yellow", "plastic_pink", "plastic_blue")[k % 4], bevel=0)
        pot_plant(b, a1 - 0.35, y0 - 0.5, z0, "off_pp", r=0.2, h=0.4, pot="glaze_teal", greens="shrub")
        G.pendant(b, (a0 + a1) / 2, y0 - depth * 0.5, z0 + h, drop=0.4, shade="glaze_white")
    return fn


# --------------------------------------------------------------------------- #
# bldg_surfshop_8m: Salt & Swell
# --------------------------------------------------------------------------- #

def bldg_surfshop_8m(b):
    """Salt & Swell, a two-storey surf shop: weathered teal board-and-batten with white trim, a hand-painted
    plank sign, boards racked on the facade and standing in the window, wetsuits on a rail inside; the upper floor
    stands back behind a driftwood deck with a railing, deck chairs, a towel and a striped awning; a giant SURF
    board on the roof among solar panels and boards drying."""
    r = rng("surfshop")
    closeups(b, [((0.0, 12.5, 3.9), (0.0, 6.0, 3.6), 45), ((2.2, 11.0, 11.5), (2.3, 2.8, 8.2), 40),
                 ((-2.5, 10.0, 2.2), (-1.2, 5.5, 1.6), 35)])
    W, GH, FH = 8.0, 4.2, 3.2
    H = GH + FH
    D2 = 9.4
    yc2 = -FY + D2 / 2            # the upper floor's front at y = 3.4: the deck in front of it
    yf2 = yc2 + D2 / 2
    wall, trim, wood = "stucco_white", "wood_white", "wood_surfteal"
    sh = shop("front", -2.5, 3.45, 3.2, 3.0, floor="wood_floor")
    ops = [sh, F.Opening("back", 1.8, 2.8, 0.0, 2.25, depth=0.18, back="metal_dark", kind="door")]
    ops += row("back", (-2.0,), 1.4, 2.5, 1.0, r=r)
    F.mass(b, W, D, GH, wall, "roof_light", ops, z_cuts=(0.6, 3.2), seed="surf", wall_by_face={"front": wood})
    with F.face_frame(b, "front", W, D):
        # corner boards, a kick board, battens on the piers, a white casing round the shop
        for x0, x1 in ((-4.0, -3.84), (3.84, 4.0)):
            b.span(x0, x1, -0.01, 0.05, 0.0, GH, trim, bevel=0.01, seg=1)
        b.span(-3.84, sh.a0, -0.01, 0.04, 0.0, 0.42, trim, bevel=0.01, seg=1)
        b.span(sh.a1, 3.84, -0.01, 0.04, 0.0, 0.42, trim, bevel=0.01, seg=1)
        battens(b, -3.76, sh.a0 - 0.2, 0.42, 3.3, mat=trim, step=0.4)
        b.span(sh.a0 - 0.14, sh.a0, -0.01, 0.05, 0.0, sh.z1 + 0.12, trim, bevel=0.01, seg=1)
        b.span(sh.a1, sh.a1 + 0.14, -0.01, 0.05, 0.0, sh.z1 + 0.12, trim, bevel=0.01, seg=1)
        b.span(sh.a0 - 0.14, sh.a1 + 0.14, -0.01, 0.06, sh.z1, sh.z1 + 0.12, trim, bevel=0.01, seg=1)
        G.storefront(b, sh, [(-2.5, 1.8, "window"), (1.8, 2.05, "pier"), (2.05, 3.45, "door")],
                     frame="lacquer_white", bulkhead="wood_surfteal", pier="wood_white", leaf="lacquer_teal",
                     handle="chrome_bright", kick="chrome_bright", transom_h=0.5, sill="wood_white", bulk_h=0.5,
                     interior=interior_surf(), seed="sf_sf")
        # the hand-painted plank sign on the fascia
        for k, (z0, z1, dx) in enumerate(((3.36, 3.62, 0.0), (3.64, 3.88, 0.06), (3.9, 4.08, -0.04))):
            b.span(-3.8 + dx, 3.8 + dx * 0.5, 0.0, 0.05, z0, z1, "wood_light", bevel=0.012, seg=1, sub=(1.6, 0, 0))
        F.text(b, "SALT & SWELL", 0.5, 0.0, "plastic_navy", at=(0.2, 0.058, 3.73), font=F.FONT_SANS, spacing=1.04)
        F.text(b, "SURF · RENTALS · LESSONS", 0.12, 0.0, "plastic_red", at=(0.2, 0.058, 3.44), font=F.FONT_SANS)
        b.cyl(0.22, 0.006, (-3.3, 0.052, 3.76), "glaze_yellow", n=14, axis="Y", bevel=0)
        for k in range(7):
            a = math.pi * (k + 0.5) / 7
            b.box((0.03, 0.006, 0.1), (-3.3 + math.cos(a) * 0.31, 0.054, 3.76 + math.sin(a) * 0.29),
                  "glaze_yellow", bevel=0, rot=(0, math.pi / 2 - a, 0))
        wave_stripe(b, -3.72, -2.85, 3.47, 0.052, "plastic_teal", amp=0.035, waves=1.5, width=0.05)
        wave_stripe(b, 2.75, 3.7, 3.72, 0.052, "plastic_teal", amp=0.05, waves=1.5, width=0.06)
        wave_stripe(b, 2.75, 3.7, 3.55, 0.052, "plastic_blue", amp=0.04, waves=1.5, width=0.05)
        # boards racked against the left pier on a little shelf and a rail, a chalkboard surf report, a lamp
        b.span(-3.85, -2.62, 0.0, 0.5, SW, SW + 0.12, "wood_driftwood", bevel=0.012, seg=1)
        b.span(-3.85, -2.62, 0.0, 0.12, 2.0, 2.08, "wood_driftwood", bevel=0)
        for k, (x, L, wd, m, nose, kind) in enumerate(((-3.55, 2.55, 0.56, "glaze_yellow", "glaze_white", "long"),
                                                     (-3.12, 2.1, 0.5, "glaze_coral", None, "short"),
                                                     (-2.86, 1.95, 0.48, "glaze_sky", "glaze_navy", "short"))):
            rack_board(b, x, SW + 0.12, 2.04, 0.12, L, wd, m, theta=0.1 + 0.03 * k, kind=kind, nose=nose, n=8)
        G.menu_board(b, 3.72, 1.75, w=0.42, h=0.6, frame="wood_driftwood", title="SURF", lines=4, y=0.06)
        G.hanging_sign(b, 3.72, 2.75, "SURF", board="lacquer_teal", letters="lacquer_white", shape="oval", w=0.78,
                       h=0.46, font=F.FONT_SANS)
        G.sconce(b, -3.25, 2.85, mat="chrome_bright", style="globe")
        G.door_mat(b, 2.75, 1.2, SW, text="ALOHA")
        G.wet_strip(b, -3.9, -2.6, 0.55, 0.35, SW + 0.007, wet=0.75)
        G.wet_strip(b, 2.1, 3.4, 0.5, 0.35, SW + 0.007, wet=0.5)
        # the deck's edge: a white fascia cap
        b.span(-4.02, 4.02, -0.12, 0.07, 4.1, 4.32, trim, bevel=0.015, seg=1)
    # ---- the deck on the shop roof
    zd = GH + 0.09
    R.deck(b, -W / 2 + 0.02, W / 2 - 0.02, yf2, FY - 0.04, GH, mat="wood_driftwood")
    for x0, x1, posts in ((-3.94, -1.32, (True, True)), (-1.32, 1.32, (False, True)), (1.32, 3.94, (False, True))):
        railing(b, (x0, FY - 0.12), (x1, FY - 0.12), zd, h=1.0, mat=trim, step=0.15, posts=posts)
    for sx in (-1, 1):
        railing(b, (sx * 3.94, yf2 + 0.05), (sx * 3.94, FY - 0.12), zd, h=1.0, mat=trim, step=0.15, posts=(False, False))
    adirondack(b, 0.9, 4.75, zd, rot=0.25, mat="lacquer_coral")
    adirondack(b, 2.4, 4.7, zd, rot=-0.2, mat="lacquer_yellow")
    side_table(b, 1.65, 4.9, zd, top="wood_white")
    b.cyl(0.04, 0.1, (1.62, 4.9, zd + 0.48), "glaze_white", n=6, bevel=0)
    pot_plant(b, -3.55, 5.55, zd, "sf_dp1", r=0.2, h=0.36, greens="shrub", flowers="foliage_flowerred")
    pot_plant(b, 3.55, 3.85, zd, "sf_dp2", r=0.18, h=0.32, pot="glaze_teal", greens="shrub")
    bird_of_paradise(b, -3.55, 3.85, zd + 0.3, "sf_bop", n_leaves=5, n_flowers=2, h=0.8)
    b.cyl(0.2, 0.3, (-3.55, 3.85, zd), "brick_terracotta", n=10, r2=0.24, bevel=0.01, seg=1)
    towel(b, -0.4, FY - 0.12, zd + 1.0, ("fabric_coral", "fabric_white", "fabric_sky", "fabric_white", "fabric_coral"),
          w=0.75, drop=0.6)
    for k in range(3):
        b.box((0.11, 0.25, 0.025), (-2.3 + k * 0.16, 4.3 + 0.05 * k, zd + 0.012), ("rubber_black", "plastic_pink",
                                                                                 "plastic_teal")[k], bevel=0.01, seg=1,
              rot=(0, 0, 0.3 * k))
    R.string_lights(b, [(-3.94, FY - 0.12, zd + 1.12), (-1.32, FY - 0.12, zd + 1.12)], "sf_sl0", sag=0.25)
    R.string_lights(b, [(-1.32, FY - 0.12, zd + 1.12), (1.32, FY - 0.12, zd + 1.12), (3.94, FY - 0.12, zd + 1.12)],
                    "sf_sl1", sag=0.25)
    R.string_lights(b, [(-3.94, FY - 0.12, zd + 1.12), (-0.55, yf2 + 0.05, GH + 2.9)], "sf_sl2", sag=0.2)
    R.string_lights(b, [(3.94, FY - 0.12, zd + 1.12), (2.65, yf2 + 0.05, GH + 2.85)], "sf_sl3", sag=0.2)
    # ---- the upper floor, standing back
    with b.at((0, yc2, GH)):
        dd = F.Opening("front", -3.1, -1.0, 0.12, 2.45, depth=0.2, back="window_room", kind="shop",
                       opts=dict(deep=1.8, interior="window_room", interior_floor="wood_floor",
                                 interior_ceiling="window_ceiling", soft=True))
        ups = upper("front", (1.55,), 0.95, 2.35, 1.6, r, depth=0.2)
        bwin = row("back", (-2.0, 2.0), 1.0, 2.2, 1.0, r=r)
        F.mass(b, W, D2, FH, wood, "roof_grey", [dd] + ups + bwin, z_cuts=(0.95,), seed="surf2",
               wall_by_face={"left": wall, "right": wall, "back": wall})
        with F.face_frame(b, "front", W, D2):
            for x0, x1 in ((-4.0, -3.84), (3.84, 4.0)):
                b.span(x0, x1, -0.01, 0.05, 0.0, FH, trim, bevel=0.01, seg=1)
            battens(b, -3.76, 3.76, 0.1, FH - 0.1, holes=[(dd.a0 - 0.12, dd.a1 + 0.12, -1, dd.z1 + 0.2)] +
                    holes_of(ups, "front", pad=0.16), mat=trim, step=0.4)
            casing(b, dd, trim, sill=False)
            casing(b, ups[0], trim)
            G.storefront(b, dd, [(-3.1, -1.0, "door2")], frame="lacquer_white", leaf="lacquer_white", transom_h=0.0,
                         kick="lacquer_white", sill="wood_white", interior=interior_loft(), seed="sf_dd",
                         handle="chrome_bright")
            G.window(b, ups[0], "sf_w1", trim, frame="lacquer_white",
                     style=dict(head=None, sill=False, mullions="cross", curtains=True, curtain_mat="fabric_white",
                                life=0.6, wall=wood))
            F.awning(b, -3.3, -0.8, 2.95, 0.95, 0.4, ("fabric_teal", "fabric_white"), "sf_aw", valance=0.2,
                     scallop=0.22, stripe_w=0.3)
            lean_board(b, -0.45, 0.0, 0.09, 2.35, 0.52, "glaze_teal", theta=0.12, kind="long", nose="glaze_yellow",
                       n=8)
            G.sconce(b, 0.25, 2.1, mat="chrome_bright", style="globe")
            G.plaque(b, -3.5, 1.5, "Nº 12", w=0.24, h=0.16, mat="brass_aged", y=0.035, font=F.FONT_SANS)
        F.parapet(b, W, D2, FH, 0.5, wall, front_shape=F.stepped_shape(W, FH + 0.5, [(2.4, 0.35)]))
        z = FH
        R.membrane_wear(b, W, D2, z, "sf_r", n=5, keep_out=[(-1.4, -2.6, 4.2, 3.6)])
        solar_array(b, -3.1, -3.6, z, 3, 2, tilt=0.22)
        R.ac_unit(b, 2.4, -2.9, z, rot=math.pi, w=1.4, d=1.0, h=0.85, seed="sf_ac")
        R.wet_patch(b, 2.0, -1.9, z, 0.5, mat="roof_grey", seed="sf_wp")
        water_heater(b, 2.9, 0.4, z, r=0.28, h=1.2)
        for k, (vx, vy, cap) in enumerate(((0.6, 0.9, "goose"), (-2.6, 1.6, "cone"), (3.3, -4.2, "flat"))):
            R.vent_pipe(b, vx, vy, z, h=0.55 + 0.1 * k, cap=cap)
        R.roof_hatch(b, 1.0, 2.6, z)
        R.skylight(b, -1.2, 1.0, z, w=1.0, l=1.4, kind="dome")
        # boards drying flat on foam blocks
        for k, (bx, by, rot, m) in enumerate(((-3.0, 3.0, -0.1, "glaze_yellow"), (-2.3, 3.1, 0.1, "lacquer_pink"))):
            for sy in (-0.6, 0.6):
                b.box((0.25, 0.18, 0.12), (bx - sy * math.sin(rot), by + sy, z + 0.06), "plastic_blue", bevel=0.02,
                      seg=1)
            surfboard(b, (bx + 1.05 * math.sin(rot), by + 1.05, z + 0.155), 2.1, 0.5, m, rx=math.pi / 2, rz=rot,
                      nose="glaze_white", n=6)
        # the giant SURF board on a steel frame at the front, leaning back for the cameras above
        gx, gy, th_g = 2.35, D2 / 2 - 0.9, 0.32
        for yp_ in (gy - 0.25, gy - 0.65):
            zt_ = 0.35 + (gy - yp_) / math.tan(th_g) - 0.12
            for sx in (-0.28, 0.28):
                b.box((0.08, 0.08, zt_), (gx + sx, yp_, z + zt_ / 2), "metal_black", bevel=0)
                b.box((0.3, 0.3, 0.06), (gx + sx, yp_, z + 0.03), "concrete_grey", bevel=0.01, seg=1)
            b.box((0.7, 0.06, 0.06), (gx, yp_, z + zt_ - 0.04), "metal_black", bevel=0)
        surfboard(b, (gx, gy, z + 0.35), 2.5, 0.82, "glaze_white", rx=th_g, t=0.12, kind="short", nose="glaze_coral",
                  stringer="wood_light", n=10)
        with b.at((gx, gy, z + 0.35), rx=0.32):
            for i, ch in enumerate("SURF"):
                F.text(b, ch, 0.4, 0.0, "neon_teal", at=(0, 0.07, 1.78 - i * 0.43), font=F.FONT_SANS)
            b.tube([(-0.34, 0.07, 0.25), (0.0, 0.07, 0.12), (0.34, 0.07, 0.25)], 0.02, "neon_pink", sides=4)
        R.roof_extras(b, W, D2, z, "sf_rx", keep_out=[(-1.4, -2.8, 4.2, 3.4), (2.4, -2.9, 1.8, 1.4), (2.9, 0.4, 1, 1),
                                                    (-2.6, 3.0, 2.2, 2.4), (2.35, 3.6, 1.2, 1.4)], n=0.5)
        for face in ("left", "right"):
            with F.face_frame(b, face, W, D2):
                for k, a in enumerate((-2.6, 1.4)):
                    G.stain(b, a + 0.3 * k, FH - 0.05, 0.45, 1.6 + 0.6 * k, wall, grime=0.55)
    G.party_wall(b, "left", W, D, GH, wall, "sf_pwl")
    G.party_wall(b, "right", W, D, GH, wall, "sf_pwr")
    back_wall_life(b, W, H, wall, "sf_b", door_a=2.3, pipes=(-3.6, 3.6), condensers=((-0.6, 3.0),))
    G.back_details(b, W, H, wall, "sf_bd", ac_units=((2.0, GH + 1.05),), vents=1)
    with F.face_frame(b, "back", W, D):
        lean_board(b, 0.2, 0.0, 0.0, 2.1, 0.5, "glaze_red", theta=0.12, kind="short", lite=True)
        b.cyl(0.28, 0.9, (-3.0, 0.36, 0.0), "plastic_green", n=10, r2=0.31, bevel=0.02, seg=1)


# --------------------------------------------------------------------------- #
# bldg_tacos_8m: Tacos El Pato
# --------------------------------------------------------------------------- #

def duck(b, x, y, z, s=1.0):
    """El Pato: a round yellow cartoon duck in a little chef's hat, holding up a taco (building space, facing +Y)."""
    with b.at((x, y, z), scale=s):
        for sx in (-1, 1):
            b.box((0.16, 0.24, 0.05), (sx * 0.12, 0.06, 0.025), "plastic_orange", bevel=0.02, seg=1)
            b.cyl(0.035, 0.18, (sx * 0.12, 0.0, 0.03), "plastic_orange", n=6, bevel=0)
        b.ellipsoid(0.36, (0, 0, 0.5), "glaze_yellow", scale=(1.0, 0.85, 0.95), n=14, rings=9)
        b.ellipsoid(0.12, (0, -0.32, 0.6), "glaze_yellow", scale=(0.9, 1.2, 0.7), n=8, rings=5, rot=(0.6, 0, 0))
        for sx in (-1, 1):
            b.ellipsoid(0.17, (sx * 0.33, 0.02, 0.52), "glaze_yellow", scale=(0.45, 0.9, 1.0), n=8, rings=6,
                        rot=(0, sx * 0.5, 0))
        b.ring(0.2, 0.25, -0.04, 0.04, (0, 0.02, 0.83), "fabric_red", n=12)
        b.box((0.14, 0.04, 0.14), (0.0, 0.25, 0.78), "fabric_red", bevel=0.02, seg=1, rot=(0.3, 0, 0.78))
        b.ellipsoid(0.26, (0, 0.04, 1.05), "glaze_yellow", n=14, rings=9)
        b.ellipsoid(0.15, (0, 0.27, 0.98), "plastic_orange", scale=(1.15, 1.0, 0.42), n=10, rings=6)
        for sx in (-1, 1):
            b.ellipsoid(0.075, (sx * 0.1, 0.22, 1.12), "glaze_white", scale=(0.85, 0.6, 1.1), n=8, rings=5)
            b.ellipsoid(0.038, (sx * 0.095, 0.27, 1.11), "glaze_black", n=6, rings=4)
            b.box((0.1, 0.02, 0.025), (sx * 0.1, 0.24, 1.23), "glaze_black", bevel=0, rot=(0, -sx * 0.25, 0))
        b.cyl(0.17, 0.16, (0, 0.0, 1.24), "glaze_white", n=12, bevel=0.02, seg=1)
        b.blob((0, 0.0, 1.47), 0.2, "glaze_white", seed="toque", subdiv=1, amp=0.18, freq=3.0, scale=(1.15, 1.15, 0.8))
        # the taco, held up in the left wing (toward the middle of the sign)
        with b.at((-0.42, 0.2, 0.86), rx=-0.3, ry=-0.35):
            b.sheet(lambda u, v: Vector(((u - 0.5) * 0.34, 0.12 * math.cos(math.pi * v), 0.12 * math.sin(math.pi * v))),
                    3, 6, "glaze_waffle", thickness=0.015)
            for k in range(4):
                b.blob(((k - 1.5) * 0.08, 0.0, 0.09), 0.05, ("foliage_shrub", "plastic_red", "foliage_shrub",
                                                             "plastic_cream")[k], seed=f"tf{k}", subdiv=0, amp=0.3)
        b.ellipsoid(0.1, (-0.38, 0.12, 0.82), "glaze_yellow", scale=(0.7, 0.7, 1.0), n=8, rings=5)


def bldg_tacos_8m(b):
    """Tacos El Pato: a one-storey chili-red taco stand behind a Saltillo-tiled patio, a walk-up serving window with a
    steel counter, aguas frescas in big jars, chalk menu boards, a red-and-yellow striped awning, talavera tiles at
    the base, a tall yellow false front with TACOS EL PATO and the duck himself on top; picnic tables under striped
    umbrellas and string lights in the patio, agaves in planters along the street."""
    r = rng("tacos")
    closeups(b, [((0.0, 13.0, 3.6), (0.0, 3.0, 3.4), 35), ((2.6, 9.5, 7.6), (3.4, 2.8, 5.0), 40),
                 ((-1.8, 7.0, 1.9), (-1.65, 2.6, 1.6), 35)])
    W, H = 8.0, 4.0
    Db = 8.8
    yc = -FY + Db / 2             # the stand's front at y = 2.8: the patio in front of it
    yf = yc + Db / 2
    wall, yellow = "stucco_tacored", "stucco_tacoyellow"
    win = F.Opening("front", -3.15, -0.15, SW, 2.45, depth=0.3, back="window_shopwall", kind="shop",
                    opts=dict(deep=2.4, interior="window_shopwall", interior_floor="glaze_white",
                              interior_ceiling="window_ceiling", soft=True))
    door = shop("front", 2.3, 3.4, 2.45, 2.0, floor="glaze_white")
    bdoor = F.Opening("back", -2.6, -1.6, 0.0, 2.25, depth=0.18, back="metal_dark", kind="door")
    ops = [win, door, bdoor] + row("back", (1.6,), 1.3, 2.3, 0.8, r=r)
    # the patio: Saltillo tiles at sidewalk level on a slab (its top a centimetre lower shows as the grout); damp
    # under the awning's edge and round the planters
    b.span(-W / 2, W / 2, yf - 0.02, FY, 0.0, SW - 0.012, "concrete_light", bevel=0.01, seg=1, sub=(1.6, 1.2, 0))

    def patio_wet(co):
        w = 0.0
        if -3.55 < co.x < 2.1:
            w = 0.7 * max(0.0, 1.0 - abs(co.y - (yf + 1.55)) / 0.35)
        return max(w, 0.5 * max(0.0, 1.0 - abs(co.y - (FY - 0.6)) / 0.3) * (abs(co.x) > 2.4))
    tile_floor(b, -W / 2 + 0.02, W / 2 - 0.02, yf + 0.02, FY - 0.02, SW, ("brick_saltillo", "brick_terracotta"), tile=0.5,
               wet=patio_wet)
    with b.at((0, yc, 0)):
        F.mass(b, W, Db, H, wall, "roof_warm", ops, z_cuts=(1.0, 3.3), seed="tacos")
        with F.face_frame(b, "front", W, Db):
            # talavera base and corner piers
            for x0, x1 in ((-3.8, win.a0 - 0.12), (win.a1 + 0.12, door.a0 - 0.12), (door.a1 + 0.12, 3.8)):
                tile_band(b, x0, x1, SW, 0.95, mats=("glaze_white", "glaze_navy"), tile=0.19, border="glaze_yellow",
                          grout="concrete_light")
            for sx in (-1, 1):
                b.span(sx * 4.0 - (0.18 if sx > 0 else 0), sx * 4.0 + (0.18 if sx < 0 else 0), -0.01, 0.07, 0.0, H,
                       yellow, bevel=0.02, seg=1)
            # the serving window: tiled bulkhead, a steel counter out to the patio, half open sliding panes
            a0, a1, rd = win.a0, win.a1, win.depth
            ac = (a0 + a1) / 2
            b.span(a0, a1, -rd, -rd + 0.13, SW, 0.98, "glaze_white", bevel=0.01, seg=1)
            tile_band(b, a0 + 0.04, a1 - 0.04, SW + 0.05, 0.93, mats=("glaze_white", "glaze_teal"), tile=0.19,
                      y=-rd + 0.142, border="glaze_yellow")
            b.span(a0 - 0.12, a1 + 0.12, -rd, 0.46, 0.98, 1.04, "chrome_smoked", bevel=0.01, seg=1)
            for k in range(3):
                b.box((0.04, 0.36, 0.04), (a0 + 0.3 + k * (a1 - a0 - 0.6) / 2, 0.22, 0.86), "metal_galvdark", bevel=0,
                      rot=(0.55, 0, 0))
            for x in (a0 + 0.03, ac, a1 - 0.03):
                b.span(x - 0.03, x + 0.03, -rd + 0.02, -rd + 0.1, 1.04, 2.37, "chrome_smoked", bevel=0)
            b.pane(a0 + 0.06, ac - 0.03, 1.05, 2.37, -rd + 0.06, "glass_shop")
            b.span(a0 + 0.05, ac - 0.02, -rd + 0.03, -rd + 0.09, 1.04, 1.1, "chrome_smoked", bevel=0)
            F.text(b, "ORDER HERE", 0.11, 0.0, "neon_white", at=(ac + 0.75, -rd - 0.1, 2.25), font=F.FONT_SANS)
            # on the counter: napkins, salsas, a bell, a tip jar, a basket of chips
            b.box((0.14, 0.1, 0.16), (a0 + 0.3, 0.25, 1.12), "chrome_bright", bevel=0.015, seg=1)
            for k, m in enumerate(("plastic_red", "plastic_green", "plastic_red")):
                b.cyl(0.035, 0.18, (a0 + 0.55 + k * 0.09, 0.28, 1.04), m, n=6, bevel=0)
                b.cyl(0.012, 0.05, (a0 + 0.55 + k * 0.09, 0.28, 1.22), "plastic_white", n=4, r2=0.003, bevel=0)
            b.lathe([(0.0, 0.0), (0.06, 0.0), (0.05, 0.04), (0.0, 0.07)], (ac + 0.6, 0.2, 1.04), "gold_bright", n=8)
            b.cyl(0.07, 0.16, (ac + 0.95, 0.25, 1.04), "glass_shop", n=8, bevel=0)
            b.box((0.28, 0.2, 0.08), (a1 - 0.35, 0.28, 1.08), "plastic_red", bevel=0.02, seg=1)
            for k in range(4):
                b.blob((a1 - 0.45 + k * 0.06, 0.28, 1.13), 0.04, "plastic_yellow", seed=f"chip{k}", subdiv=0, amp=0.3)
            G.storefront(b, win, [], frame="chrome_smoked", interior=interior_taqueria(), transom_h=0.0,
                         sill="chrome_smoked", seed="tc_win")
            # chalk menus, the dining-room door
            for k, t in enumerate(("TACOS", "BURRITOS", "BEBIDAS")):
                G.menu_board(b, win.a1 + 0.45 + k * 0.6, 1.85, w=0.55, h=0.9, frame="wood_dark", title=t, lines=6)
            G.storefront(b, door, [(door.a0, door.a1, "door")], frame="lacquer_yellow", leaf="lacquer_yellow",
                         handle="chrome_bright", kick="chrome_bright", transom_h=0.45, sill="glaze_yellow",
                         interior=interior_dining(), seed="tc_dr")
            casing(b, door, yellow, w=0.1, sill=False, base=SW)
            G.door_mat(b, (door.a0 + door.a1) / 2, 1.0, SW, text="HOLA")
            G.sconce(b, door.a1 + 0.28, 2.6, mat="metal_black", style="lantern")
            # the striped awning over the window and the menus, a sign band above it
            F.awning(b, -3.55, 2.1, 3.2, 1.5, 0.55, ("fabric_red", "fabric_mustard"), "tc_aw", valance=0.3,
                     scallop=0.28, stripe_w=0.32)
            F.sign_board(b, -0.7, 3.62, 5.7, 0.4, "TACOS · BURRITOS · TORTAS · AGUAS FRESCAS", board="lacquer_yellow",
                         letters="lacquer_red", depth=0.06, size=0.2)
            # the false front: TACOS EL PATO with a neon edge
            F.text(b, "TACOS", 0.82, 0.07, "lacquer_red", at=(0.0, 0.035, H + 0.93), font=F.FONT_SANS, spacing=1.08)
            F.text(b, "EL PATO", 0.4, 0.05, "lacquer_navy", at=(0.0, 0.025, H + 0.3), font=F.FONT_SANS, spacing=1.15)
            for sx in (-1, 1):
                b.ellipsoid(0.1, (sx * 2.35, 0.02, H + 0.32), "glaze_teal", scale=(1, 0.25, 1), n=8, rings=5)
                b.ellipsoid(0.07, (sx * 2.7, 0.02, H + 0.32), "glaze_red", scale=(1, 0.25, 1), n=8, rings=5)
        shape = [(-W / 2, H + 0.75), (-3.35, H + 0.75), (-3.35, H + 1.05)]
        for i in range(15):
            x = -2.95 + 5.9 * i / 14
            shape.append((x, H + 1.05 + 0.62 * math.sqrt(max(0.0, 1 - (x / 2.95) ** 2))))
        shape += [(3.35, H + 1.05), (3.35, H + 0.75), (W / 2, H + 0.75)]
        F.parapet(b, W, Db, H, 0.55, yellow, front_shape=shape)
        with F.face_frame(b, "front", W, Db):
            b.tube([(x, 0.06, zt - 0.16) for x, zt in shape[3:-3]], 0.025, "neon_pink", sides=5)
            bulb_line(b, (-3.85, 0.05, H + 0.6), (-3.45, 0.05, H + 0.6), spacing=0.2, r=0.04)
            bulb_line(b, (3.45, 0.05, H + 0.6), (3.85, 0.05, H + 0.6), spacing=0.2, r=0.04)
        duck(b, 3.62, Db / 2 - 0.16, H + 0.75 + 0.085, s=0.9)
        # the false front is braced from behind
        for x in (-2.4, 0.0, 2.4):
            b.tube([(x, Db / 2 - 0.3, H + 1.3), (x, Db / 2 - 1.6, H + 0.05)], 0.035, "metal_galvdark", sides=5)
            b.box((0.2, 0.2, 0.05), (x, Db / 2 - 1.6, H + 0.025), "metal_galvdark", bevel=0)
        z = H
        R.membrane_wear(b, W, Db, z, "tc_r", n=6, keep_out=[(-1.6, 1.8, 2.5, 2.5)])
        R.exhaust_fan(b, -1.6, 1.8, z, r=0.45)
        R.exhaust_fan(b, -0.4, 1.8, z, r=0.36)
        R.wet_patch(b, -1.1, 1.0, z, 0.7, mat="roof_warm", seed="tc_wp1", wet=0.5)
        R.duct(b, [(-1.6, 1.1, z + 0.5), (-1.6, -2.4, z + 0.5), (0.4, -2.4, z + 0.5)], w=0.45, h=0.35, stands_z=z)
        R.ac_unit(b, 2.2, -2.6, z, rot=math.pi, w=1.5, d=1.05, h=0.95, seed="tc_ac")
        water_heater(b, 3.0, 1.3, z, r=0.26, h=1.1)
        b.cyl(0.2, 1.1, (1.2, 0.0, z + 0.22), "metal_white", n=10, axis="X", bevel=0.05, seg=1)
        for sx in (1.3, 2.2):
            b.box((0.08, 0.35, 0.22), (sx, 0.0, z + 0.11), "metal_galvdark", bevel=0)
        for k, (vx, vy) in enumerate(((0.9, 0.5), (-3.0, -1.0), (3.3, -3.6))):
            R.vent_pipe(b, vx, vy, z, h=0.5 + 0.12 * k, cap=("goose", "cone", "flat")[k])
        R.gravel_bed(b, -W / 2 + 0.3, W / 2 - 0.3, -Db / 2 + 0.3, -Db / 2 + 1.2, z)
        R.satellite_dish(b, -3.2, -3.6, z, r=0.42, yaw=math.pi * 0.9, tilt=0.6, mount="pole")
        R.roof_hatch(b, 0.9, -1.0, z)
        R.roof_extras(b, W, Db, z, "tc_rx", keep_out=[(-1, 1.8, 3, 1.6), (-0.6, -2.4, 4.4, 0.8), (2.2, -2.6, 2, 1.5),
                                                    (2.5, 0.6, 1.6, 1.0), (0, 3.6, 8, 1.6)], n=0.5)
        G.party_wall(b, "left", W, Db, H, wall, "tc_pwl")
        G.party_wall(b, "right", W, Db, H, wall, "tc_pwr")
    # ---- the patio
    for k, (x, rot) in enumerate(((-1.95, 0.0), (1.85, 0.06))):
        picnic_table(b, x, 4.45, SW, rot=rot, top=("lacquer_teal", "lacquer_yellow")[k], frame="metal_black", L=1.7)
        R.umbrella(b, x, 4.45, SW, r=1.15, mats=("fabric_red", "fabric_white") if k == 0 else ("fabric_mustard", "fabric_red"),
                   pole="metal_white", h=2.35, base="concrete_grey")
    for x0, x1 in ((-W / 2 + 0.05, -2.6), (2.75, W / 2 - 0.05)):
        b.span(x0, x1, FY - 0.5, FY - 0.05, SW, SW + 0.5, "glaze_yellow", bevel=0.03, seg=1, sub=(1.0, 0, 0))
        b.span(x0 + 0.06, x1 - 0.06, FY - 0.44, FY - 0.11, SW + 0.5, SW + 0.505, "soil_pot", bevel=0)
        for k in range(int((x1 - x0) / 0.55)):
            xx = x0 + 0.3 + k * 0.55
            if k % 2 == 0:
                plants.agave(b, xx, FY - 0.28, SW + 0.5, 0.42, f"tc_ag{x0:.0f}{k}", n=8)
            else:
                b.cyl(0.07, 0.55, (xx, FY - 0.28, SW + 0.5), "foliage_succulent", n=8, bevel=0.03, seg=1)
                b.cyl(0.05, 0.25, (xx + 0.1, FY - 0.28, SW + 0.75), "foliage_succulent", n=6, bevel=0.02, seg=1,
                      rot=(0, 0.6, 0))
    for sx in (-1, 1):
        b.cyl(0.06, 3.0, (sx * 3.85, FY - 0.25, SW + 0.5), "wood_dark", n=6, bevel=0)
    R.string_lights(b, [(-3.85, FY - 0.25, SW + 3.45), (3.85, FY - 0.25, SW + 3.45)], "tc_sl0", sag=0.12)
    R.string_lights(b, [(-3.85, FY - 0.25, SW + 3.45), (0.6, yf + 0.05, H - 0.15)], "tc_sl1", sag=0.15)
    R.string_lights(b, [(3.85, FY - 0.25, SW + 3.45), (-0.6, yf + 0.05, H - 0.15)], "tc_sl2", sag=0.15)
    b.cyl(0.2, 0.85, (3.72, 3.25, SW), "plastic_blue", n=10, r2=0.22, bevel=0.02, seg=1)
    b.cyl(0.23, 0.04, (3.72, 3.25, SW + 0.85), "plastic_blue", n=10, bevel=0.01, seg=1)
    back_wall_life(b, W, H, wall, "tc_b", door_a=-2.1, pipes=(-3.6, 3.6), condensers=((1.6, 3.0),))
    with F.face_frame(b, "back", W, D):
        G.stain(b, 1.6 - 3.2, H - 0.1, 0.7, 2.6, wall, grime=0.9, wet=0.3)
        G.wet_strip(b, 1.0, 3.2, 0.45, 0.35, 0.006, wet=0.85, mat="concrete_grey")
        for k, m in enumerate(("plastic_green", "plastic_blue")):
            b.cyl(0.3, 0.95, (2.0 + k * 0.7, 0.45, 0.0), m, n=10, r2=0.33, bevel=0.02, seg=1)


# --------------------------------------------------------------------------- #
# bldg_icecream_8m: Scoops
# --------------------------------------------------------------------------- #

def giant_cone(b, x, y, z, tilt=0.06):
    """The rooftop cone: a waffle cone on a mint plinth with three glossy scoops, drips and a cherry."""
    b.box((0.9, 0.9, 0.3), (x, y, z + 0.15), "lacquer_mint", bevel=0.05, seg=1)
    b.box((1.0, 1.0, 0.06), (x, y, z + 0.33), "lacquer_white", bevel=0.02, seg=1)
    b.cyl(0.06, 0.6, (x, y, z + 0.36), "metal_galvdark", n=6, bevel=0)
    with b.at((x, y, z + 0.75), ry=tilt):
        Lc, Rc = 1.55, 0.52
        b.lathe([(0.0, 0.0), (0.05, 0.08), (Rc, Lc), (Rc + 0.05, Lc + 0.02), (Rc + 0.05, Lc + 0.1), (Rc - 0.02, Lc + 0.12)],
                (0, 0, 0), "glaze_waffle", n=16)
        for k in range(8):
            a0 = 2 * math.pi * k / 8
            for sgn in (-1, 1):
                pts = []
                for i in range(5):
                    t = 0.12 + 0.88 * i / 4
                    a = a0 + sgn * 0.9 * t
                    rr = Rc * t + 0.012
                    pts.append((math.cos(a) * rr, math.sin(a) * rr, Lc * t))
                b.tube(pts, 0.012, "plastic_brown", sides=3, cap=False)
        b.ring(Rc + 0.05, Rc + 0.08, Lc + 0.01, Lc + 0.07, (0, 0, 0), "neon_pink", n=16)
        zs = Lc + 0.12
        for k, (rad, zz, m) in enumerate(((0.6, 0.3, "glaze_mint"), (0.53, 0.82, "glaze_cream"), (0.46, 1.27, "glaze_pink"))):
            b.blob((0.0, 0.0, zs + zz), rad, m, seed=f"scoop{k}", subdiv=2, amp=0.07, freq=2.6, scale=(1.0, 1.0, 0.78))
            for i in range(7):
                a = 2 * math.pi * (i + 0.3 * k) / 7
                drip = 1.0 + 0.9 * (i % 2)
                b.ellipsoid(rad * 0.2, (math.cos(a) * rad * 0.9, math.sin(a) * rad * 0.9,
                                        zs + zz - rad * 0.42 - 0.05 * (drip - 1.0)), m, scale=(1.0, 0.9, 0.75 * drip),
                            n=8, rings=5)
        for i in range(14):
            a = i * 2.4
            el = 0.35 + 0.5 * ((i * 7) % 5) / 4
            p = (math.cos(a) * 0.46 * math.cos(el) * 1.02, math.sin(a) * 0.46 * math.cos(el) * 1.02,
                 zs + 1.27 + 0.46 * 0.78 * math.sin(el))
            b.box((0.07, 0.02, 0.02), p, ("glaze_yellow", "glaze_sky", "glaze_white", "glaze_mint")[i % 4], bevel=0,
                  rot=(0, 0, a))
        b.ellipsoid(0.12, (0.05, 0.0, zs + 1.27 + 0.4), "glaze_red", n=10, rings=7)
        b.tube([(0.05, 0.0, zs + 1.27 + 0.5), (0.1, 0.0, zs + 1.27 + 0.65), (0.2, 0.0, zs + 1.27 + 0.72)], 0.012,
               "foliage_birdleaf", sides=4)
    for sx in (-1, 1):
        b.tube([(x + sx * 0.38, y, z + 0.33), (x + sx * 0.22, y, z + 1.4)], 0.025, "metal_galvdark", sides=5)


def bldg_icecream_8m(b):
    """Scoops, a one-storey ice-cream parlour in pastel pink with mint glazed-tile piers: a scalloped pink awning, a
    glass front with a counter and stools at the window, the dipping cabinet, soda fountain and pastel menus behind,
    SCOOPS in pink neon on a mint arched parapet ringed with bulbs, and the giant three-scoop cone on the roof."""
    r = rng("icecream")
    closeups(b, [((0.0, 12.5, 3.0), (0.0, 6.0, 2.8), 35), ((-1.6, 10.5, 9.0), (-2.7, 4.6, 6.4), 40),
                 ((1.0, 9.0, 1.8), (0.0, 5.0, 1.5), 35)])
    W, H = 8.0, 4.7
    wall, trim, mint = "stucco_pink", "stucco_trimwhite", "stucco_scoopmint"
    sh = shop("front", -3.5, 3.4, 3.45, 3.2, floor="glaze_white")
    ops = [sh, F.Opening("back", -2.6, -1.6, 0.0, 2.25, depth=0.18, back="metal_dark", kind="door")]
    ops += row("back", (1.6,), 1.4, 2.5, 1.0, r=r)
    F.mass(b, W, D, H, wall, "roof_light", ops, z_cuts=(0.6, 3.45), seed="icecream")
    corner_pilasters(b, W, H, "glaze_mint", w=0.38, base_mat="glaze_white")
    with F.face_frame(b, "front", W, D):
        G.storefront(b, sh, [(-3.5, 1.6, "window"), (1.6, 1.9, "pier"), (1.9, 3.4, "door")], frame="lacquer_mint",
                     bulkhead="glaze_pink", pier="glaze_mint", leaf="lacquer_mint", handle="chrome_bright",
                     kick="chrome_bright", transom_h=0.5, sill="glaze_white", interior=interior_scoops(), seed="ic_sf",
                     lettering="ice cream · sundaes · shakes", letter_mat="lacquer_pink", panel="glaze_white")
        F.awning(b, -3.62, 3.52, 3.68, 1.3, 0.5, ("fabric_pink", "fabric_white"), "ic_aw", valance=0.3, scallop=0.3,
                 stripe_w=0.3)
        awning_drip(b, -3.62, 3.52, 1.3)
        b.sweep([(-o, u) for o, u in F.PROFILES["band"]], [(-W / 2 + 0.38, 0.0, 3.82), (W / 2 - 0.38, 0.0, 3.82)], trim)
        F.sign_board(b, 0.0, 4.25, 5.2, 0.44, "ICE CREAM · SODA FOUNTAIN", board="lacquer_white", letters="lacquer_pink",
                     depth=0.08, size=0.22, frame="glaze_mint")
        G.sconce(b, 1.75, 2.75, mat="chrome_bright", style="globe")
        G.door_mat(b, 2.65, 1.3, SW, text="SCOOPS")
        G.plaque(b, 3.62, 1.55, "Nº 3", w=0.2, h=0.15)
        G.poster(b, 1.75, 1.45, 0.24, 0.36, ("plastic_scooppink", "plastic_scoopmint", "plastic_cream", "plastic_brown"),
                 "SUNDAE", frame="lacquer_white")
        G.wet_strip(b, 1.9, 3.4, 0.6, 0.4, SW + 0.007, wet=0.55)
    shape = [(-W / 2, H + 0.5)]
    for i in range(17):
        x = -3.0 + 6.0 * i / 16
        shape.append((x, H + 0.6 + 0.85 * math.sqrt(max(0.0, 1 - (x / 3.0) ** 2))))
    shape.append((W / 2, H + 0.5))
    F.parapet(b, W, D, H, 0.5, mint, front_shape=shape)
    with F.face_frame(b, "front", W, D):
        F.text(b, "SCOOPS", 0.68, 0.07, "neon_pink", at=(0.0, 0.035, H + 0.6), font=F.FONT_SANS, spacing=1.08)
        for (x0, z0), (x1, z1) in zip(shape[1:-1], shape[2:-1]):
            bulb_line(b, (x0, 0.06, z0 - 0.1), (x1, 0.06, z1 - 0.1), spacing=0.3, r=0.04)
        # sprinkles on the pink band under the arch
        for k in range(26):
            x = -3.4 + 6.8 * (k + 0.5) / 26
            b.box((0.1, 0.012, 0.03), (x, 0.006, H + 0.12 + 0.12 * ((k * 7) % 3)),
                  ("glaze_yellow", "glaze_sky", "glaze_white", "glaze_mint", "glaze_red")[k % 5], bevel=0,
                  rot=(0, 0.5 * ((k * 5) % 3 - 1), 0))
    giant_cone(b, -2.7, 4.6, H)
    z = H
    R.membrane_wear(b, W, D, z, "ic_r", n=5, keep_out=[(-2.7, 4.6, 1.6, 1.6)])
    for k, x in enumerate((-2.8, -1.8, -0.8)):
        R.condenser(b, x, -4.9, z, rot=0.0, s=0.75, seed=f"ic_c{k}")
    R.wet_patch(b, -1.8, -4.1, z, 0.55, mat="roof_light", seed="ic_wp")
    R.ac_unit(b, 2.2, -3.0, z, rot=math.pi / 2, w=1.5, d=1.05, h=0.95, seed="ic_ac")
    R.skylight(b, 0.2, 0.6, z, w=1.1, l=1.5, kind="dome")
    R.vent_pipe(b, 2.6, 1.6, z, h=0.6, cap="goose")
    R.vent_pipe(b, -3.0, 0.8, z, h=0.5)
    R.roof_hatch(b, 2.4, 3.6, z)
    R.exhaust_fan(b, -0.6, -2.2, z, r=0.32)
    R.roof_drain(b, -3.3, -5.0, z)
    R.clutter(b, 0.6, -4.4, z, "ic_cl", n=3, area=0.8)
    R.roof_extras(b, W, D, z, "ic_rx", keep_out=[(-2.7, 4.6, 1.8, 1.8), (-1.8, -4.9, 3.2, 1.0), (2.2, -3.0, 1.6, 2.0),
                                               (0.2, 0.6, 1.4, 1.8)], n=0.6)
    G.party_wall(b, "left", W, D, H, wall, "ic_pwl")
    G.party_wall(b, "right", W, D, H, wall, "ic_pwr")
    back_wall_life(b, W, H, wall, "ic_b", door_a=-2.1, pipes=(-3.6, 3.6), condensers=((1.2, 3.1),))
    G.back_details(b, W, H, wall, "ic_bd", vents=2, lights=((-1.0, 2.6),))


# --------------------------------------------------------------------------- #
# bldg_beachhouse_10m: a wooden beach cottage behind a picket fence
# --------------------------------------------------------------------------- #

def bldg_beachhouse_10m(b):
    """A two-storey beach cottage: pale blue clapboards and white trim, a front gable with a round attic vent, a
    standing-seam metal roof with a brick chimney and solar panels, a deep front porch (haint-blue ceiling, rocking
    chairs, a longboard by the coral door) under a balcony with Adirondack chairs, shuttered windows with flower
    boxes, a sandy yard with agaves and beach grass behind a white picket fence, an outdoor shower on the side."""
    r = rng("beachhouse")
    closeups(b, [((0.0, 15.0, 3.2), (0.0, 3.0, 3.6), 35), ((-0.6, 9.5, 2.2), (-1.6, 1.6, 1.6), 35),
                 ((8.5, 0.5, 3.0), (4.3, -1.5, 2.0), 35)])
    W = 10.0
    Wb, Db = 8.6, 7.6
    yc = -FY + Db / 2             # the house front at y = 1.6
    yf = yc + Db / 2
    F0, F1, HE = 0.6, 3.45, 6.0
    PY = 2.0                      # porch depth
    yp = yf + PY                  # porch front edge
    pitch = math.atan(0.42)
    tn = math.tan(pitch)
    siding, trim = "wood_cottageblue", "wood_white"
    door = F.Opening("front", -2.1, -1.1, F0, F0 + 2.15, depth=0.16, back="lacquer_coral", kind="door")
    big = upper("front", (1.9,), F0 + 0.75, F0 + 2.2, 1.9, r, depth=0.18, deep=0.9)
    small = upper("front", (-3.35,), F0 + 0.9, F0 + 2.2, 0.75, r, depth=0.18, deep=0.6)
    french = upper("front", (-1.6,), F1 + 0.1, F1 + 2.2, 1.4, r, depth=0.18, deep=1.0)
    up_r = upper("front", (1.9,), F1 + 0.6, F1 + 2.05, 1.25, r, depth=0.18, deep=0.8)
    fronts = [door] + big + small + french + up_r
    sides = []
    for face in ("left", "right"):
        sides += upper(face, (-1.4, 1.9), F0 + 0.85, F0 + 2.15, 0.95, r, depth=0.18, deep=0.3)
        sides += upper(face, (-1.4, 1.9), F1 + 0.6, F1 + 1.9, 0.95, r, depth=0.18, deep=0.3)
    sdoor = F.Opening("right", 0.25, 1.1, F0, F0 + 2.1, depth=0.14, back="lacquer_white", kind="door")
    backs = row("back", (-2.6, 0.3), F0 + 0.9, F0 + 2.1, 1.0, r=r) + row("back", (-2.6, 0.3, 2.9), F1 + 0.6,
                                                                          F1 + 1.9, 1.0, r=r)
    bdoor = F.Opening("back", 2.3, 3.2, F0, F0 + 2.1, depth=0.14, back="lacquer_white", kind="door")
    ops = fronts + sides + [sdoor] + backs + [bdoor]
    # the lot: sand at sidewalk level, the house on a low foundation
    b.grid(-W / 2, W / 2, -FY, FY, SW, "soil_beachsand", step=1.0)
    for x0, x1, y0, y1 in ((-W / 2, W / 2, FY - 0.03, FY), (-W / 2, W / 2, -FY, -FY + 0.03),
                           (-W / 2, -W / 2 + 0.03, -FY, FY), (W / 2 - 0.03, W / 2, -FY, FY)):
        b.span(x0, x1, y0, y1, 0.0, SW - 0.002, "soil_beachsand", bevel=0)
    with b.at((0, yc, 0)):
        b.span(-Wb / 2 - 0.03, Wb / 2 + 0.03, -Db / 2 - 0.03, Db / 2 + 0.03, 0.0, F0, "concrete_grey", bevel=0.02,
               seg=1, sub=(2.2, 2.2, 0))
        F.mass(b, Wb, Db, HE, trim, "roof_light", ops, z_cuts=(F1, F0 + 0.75), z0=F0, top=False, seed="bh",
               corner_r=0.0, side_step=1.5)
        for face, L in (("front", Wb), ("back", Wb), ("left", Db), ("right", Db)):
            with F.face_frame(b, face, Wb, Db):
                fo = [o for o in ops if o.face == face]
                lap_siding(b, -L / 2 + 0.13, L / 2 - 0.13, F0 + 0.16, HE - 0.24, holes_of(fo, face), siding)
                ext_ = 0.04 if face in ("front", "back") else 0.0
                for x0, x1 in ((-L / 2 - ext_, -L / 2 + 0.14), (L / 2 - 0.14, L / 2 + ext_)):
                    b.span(x0, x1, -0.01, 0.045, F0, HE, trim, bevel=0.008, seg=1)
                b.span(-L / 2 - ext_, L / 2 + ext_, -0.01, 0.05, F0, F0 + 0.16, trim, bevel=0.01, seg=1)
                b.span(-L / 2 - ext_, L / 2 + ext_, -0.01, 0.04, HE - 0.24, HE, trim, bevel=0.008, seg=1)
                for o in fo:
                    if o.kind == "door":
                        casing(b, o, trim, sill=False)
                    else:
                        casing(b, o, trim, sill=o is not french[0], w=0.05 if o is up_r[0] else 0.1)
                # crawlspace vents in the foundation
                for k in (-1, 1):
                    b.box((0.4, 0.04, 0.18), (k * L * 0.25, 0.03, 0.38), "metal_galvdark", bevel=0)
        with F.face_frame(b, "front", Wb, Db):
            F.door_unit(b, door, "bh_door", leaf="lacquer_coral", frame="lacquer_white", glass="window_shop",
                        transom=False, handle="brass_polished", step_mat=None)
            for o, st in ((big[0], dict(mullions="grid", curtains=True, curtain_mat="fabric_white", life=0.5)),
                          (small[0], dict(mullions="transom", life=0.8, flowers=True, bloom="foliage_flowerred")),
                          (french[0], dict(mullions="grid", sill=False, curtains=True, curtain_mat="fabric_sky",
                                           life=0.5)),
                          (up_r[0], dict(mullions="sash", shutters="lacquer_teal", flowers=True,
                                         bloom="foliage_bougpink", life=0.6))):
                st.update(head=None, sill=False, wall=siding)
                G.window(b, o, f"bh_wf{o.a0:.1f}", trim, frame="lacquer_white", style=st)
            G.sconce(b, -0.85, F0 + 1.75, mat="brass_aged", style="lantern")
            G.plaque(b, -2.45, F0 + 1.55, "27", w=0.2, h=0.16, mat="lacquer_white", ink="lacquer_navy", font=F.FONT_SANS)
            G.door_mat(b, -1.6, 1.0, F0, text="SALTY", y0=0.05, depth=0.55)
            lean_board(b, -0.45, 0.04, F0, 2.6, 0.56, "glaze_yellow", theta=0.13, kind="long", nose="glaze_coral")
            # the front gable: clapboards up to the rakes, a round louvred attic vent
            zr = HE + Wb / 2 * tn
            b.ext([(-Wb / 2, HE), (Wb / 2, HE), (0.0, zr)], -0.25, 0.0, trim, axis="Y", bevel=0)
            lap_siding(b, -Wb / 2, Wb / 2, HE, zr - 0.25, holes=[(-0.42, 0.42, HE + 0.55, HE + 1.4)], mat=siding,
                       width_at=lambda zz: (-(zr - zz) / tn + 0.12, (zr - zz) / tn - 0.12))
            b.cyl(0.42, 0.06, (0, -0.01, HE + 0.97), trim, n=16, axis="Y", bevel=0.015, seg=1)
            b.cyl(0.33, 0.04, (0, 0.02, HE + 0.97), "wood_dark", n=14, axis="Y", bevel=0)
            for k in range(5):
                zz = HE + 0.97 - 0.24 + k * 0.12
                hw_ = math.sqrt(max(0.0, 0.33 ** 2 - (zz - HE - 0.97) ** 2))
                b.box((hw_ * 2, 0.025, 0.05), (0, 0.06, zz), trim, bevel=0, rot=(0.5, 0, 0))
        with F.face_frame(b, "back", Wb, Db):
            zr = HE + Wb / 2 * tn
            b.ext([(-Wb / 2, HE), (Wb / 2, HE), (0.0, zr)], -0.25, 0.0, trim, axis="Y", bevel=0)
            lap_siding(b, -Wb / 2, Wb / 2, HE, zr - 0.25, mat=siding,
                       width_at=lambda zz: (-(zr - zz) / tn + 0.12, (zr - zz) / tn - 0.12))
            F.door_unit(b, bdoor, "bh_bdoor", leaf="lacquer_white", frame="lacquer_white", transom=False, step_mat=None)
            b.span(bdoor.a0 - 0.25, bdoor.a1 + 0.25, -0.02, 0.6, 0.0, F0 - 0.02, "concrete_step", bevel=0.02, seg=1)
            b.span(bdoor.a0 - 0.25, bdoor.a1 + 0.25, 0.6, 0.78, 0.0, F0 * 0.5, "concrete_step", bevel=0.02, seg=1)
        for face in ("left", "right"):
            with F.face_frame(b, face, Wb, Db):
                for o in [s for s in sides if s.face == face]:
                    G.window(b, o, f"bh_ws{face}{o.a0:.1f}{o.z0:.1f}", trim, frame="lacquer_white",
                             style=dict(head=None, sill=False, mullions="sash", wall=siding))
        with F.face_frame(b, "right", Wb, Db):
            F.door_unit(b, sdoor, "bh_sdoor", leaf="lacquer_white", frame="lacquer_white", transom=False,
                        step_mat=None)
            b.span(sdoor.a0 - 0.1, sdoor.a1 + 0.1, -0.02, 0.4, 0.0, F0 - 0.02, "concrete_step", bevel=0.02, seg=1)
            # the outdoor shower: a slatted teak screen, a grate, the pipe and a big round head
            sa = -2.6
            b.span(sa - 0.45, sa + 0.45, 0.05, 0.7, SW, SW + 0.06, "wood_cedar", bevel=0.005, seg=1)
            for k in range(7):
                b.box((0.05, 0.62, 0.03), (sa - 0.4 + k * 0.133, 0.38, SW + 0.075), "wood_cedar", bevel=0)
            for k in range(11):
                b.box((0.07, 0.025, 1.75), (sa - 0.5 + k * 0.1, 0.68, SW + 0.15 + 0.875), "wood_cedar", bevel=0)
            for zz in (SW + 0.45, SW + 1.6):
                b.box((1.1, 0.035, 0.06), (sa, 0.66, zz), "wood_cedar", bevel=0)
            b.tube([(sa + 0.3, 0.06, F0 + 0.1), (sa + 0.3, 0.06, 2.35), (sa + 0.3, 0.35, 2.45)], 0.018, "chrome_bright",
                   sides=5)
            b.cyl(0.11, 0.04, (sa + 0.3, 0.38, 2.38), "chrome_bright", n=10, bevel=0)
            towel(b, sa - 0.1, 0.68, SW + 1.92, ("fabric_coral", "fabric_white", "fabric_coral"), w=0.5, drop=0.45,
                  rot=0.0)
            G.wet_strip(b, sa - 0.5, sa + 0.5, 0.38, 0.3, SW + 0.012, wet=0.9, mat="soil_beachsand")
        with F.face_frame(b, "left", Wb, Db):
            R.condenser(b, -1.2, 0.35, SW, rot=0.0, s=0.75, seed="bh_c")
            b.tube([(-1.4, 0.1, SW + 0.5), (-1.4, 0.03, SW + 0.5), (-1.4, 0.03, F0 + 0.4)], 0.02, "metal_black", sides=4)
            for k, m in enumerate(("plastic_navy", "plastic_green")):
                b.cyl(0.26, 0.95, (-2.75 - k * 0.6, 0.36, SW), m, n=10, r2=0.29, bevel=0.02, seg=1)
                b.box((0.58, 0.58, 0.05), (-2.75 - k * 0.6, 0.36, SW + 0.97), m, bevel=0.02, seg=1)
            b.ring(0.13, 0.2, 0.0, 0.07, (0.6, 0.04, F0 + 0.35), "plastic_green", n=12, rot=(-math.pi / 2, 0, 0))
    # ---- the roof: a front gable in standing-seam metal
    ov, ovf, ovb = 0.42, 0.45, 0.15
    xe = Wb / 2 + ov
    ze = HE - ov * tn
    zr = HE + Wb / 2 * tn
    th = 0.17
    y0r, y1r = -FY - ovb, yf + ovf
    for sx in (-1, 1):
        poly = [(0.0, zr), (sx * xe, ze), (sx * xe, ze + th), (0.0, zr + th)]
        if sx < 0:
            poly = list(reversed(poly))
        b.ext(poly, y0r, y1r, "metal_cottageroof", axis="Y", bevel=0.01, seg=1, sub=(0, 2.0, 0))
        ang = sx * pitch
        Ls = xe / math.cos(pitch)
        n = int((y1r - y0r) / 0.46)
        for k in range(n + 1):
            yy = y0r + 0.08 + (y1r - y0r - 0.16) * k / n
            b.box((Ls, 0.03, 0.035), (sx * xe / 2, yy, (zr + ze) / 2 + th + 0.016), "metal_cottageroof", bevel=0,
                  rot=(0, ang, 0))
        # fascia, gutter and a downspout at each end
        b.span(sx * xe - 0.03, sx * xe + 0.03, y0r - 0.02, y1r + 0.02, ze - 0.12, ze + th, trim, bevel=0.008, seg=1)
        b.cyl(0.07, y1r - y0r, (sx * (xe + 0.07), y0r, ze - 0.05), "metal_white", n=8, axis="Y", bevel=0)
        for yy in (y0r + 0.3, yf - 0.3):
            b.tube([(sx * (xe + 0.07), yy, ze - 0.08), (sx * (xe + 0.07), yy, ze - 0.3), (sx * (Wb / 2 + 0.06), yy, ze - 0.5),
                    (sx * (Wb / 2 + 0.06), yy, SW + 0.2), (sx * (Wb / 2 + 0.2), yy, SW + 0.05)], 0.04, "metal_white",
                   sides=6)
        # rake boards (bargeboards) front and back
        for yy, dy in ((y1r, 0.05), (y0r, -0.05)):
            rk = [(0.0, zr + th + 0.03), (sx * (xe + 0.02), ze + th + 0.01), (sx * (xe + 0.02), ze - 0.12),
                  (0.0, zr - 0.13)]
            if sx < 0:
                rk = list(reversed(rk))
            b.ext(rk, min(yy, yy + dy), max(yy, yy + dy), trim, axis="Y", bevel=0.01, seg=1)
    b.ext([(-0.17, zr + th - 0.06), (0.17, zr + th - 0.06), (0.0, zr + th + 0.07)], y0r - 0.02, y1r + 0.06,
          "metal_cottageroof", axis="Y", bevel=0.01, seg=1)
    # brick chimney on the right slope, solar panels down the left
    cx, cy = 2.3, -3.7
    zc0 = HE + (Wb / 2 - cx - 0.4) * tn
    b.span(cx - 0.38, cx + 0.38, cy - 0.38, cy + 0.38, zc0 - 0.4, zr + 1.1, "brick_old", bevel=0.02, seg=1,
           sub=(0, 0, 0.8))
    b.span(cx - 0.45, cx + 0.45, cy - 0.45, cy + 0.45, zr + 1.1, zr + 1.22, "concrete_coping", bevel=0.02, seg=1)
    b.cyl(0.12, 0.35, (cx, cy, zr + 1.22), "metal_galvdark", n=8, bevel=0)
    b.cyl(0.18, 0.06, (cx, cy, zr + 1.57), "metal_galvdark", n=8, r2=0.05, bevel=0)
    for j in range(2):
        for i in range(3):
            px = -1.0 - j * 1.75
            py = -3.6 + i * 1.12
            pz = HE + (Wb / 2 - abs(px)) * tn + th + 0.06
            b.box((1.6, 1.05, 0.04), (px, py, pz), "metal_solarpanel", bevel=0, rot=(0, -pitch, 0))
            b.box((1.64, 1.09, 0.03), (px, py, pz - 0.025), "metal_galv", bevel=0, rot=(0, -pitch, 0))
    R.vent_pipe(b, 1.2, -1.0, HE + (Wb / 2 - 1.2) * tn + th, h=0.35, cap="cone")
    # ---- the porch, the balcony over it, the steps
    R.deck(b, -Wb / 2, Wb / 2, yf, yp, F0 - 0.09, mat="wood_deck", along="y")
    b.span(-Wb / 2, Wb / 2, yf + 0.02, yp - 0.04, SW, F0 - 0.09, "wood_dark", bevel=0)
    b.span(-Wb / 2 - 0.02, Wb / 2 + 0.02, yp - 0.03, yp + 0.03, F0 - 0.3, F0 + 0.01, trim, bevel=0.01, seg=1)
    for sx in (-1, 1):
        b.span(sx * Wb / 2 - 0.03, sx * Wb / 2 + 0.03, yf, yp, F0 - 0.3, F0 + 0.01, trim, bevel=0.01, seg=1)
    b.span(-Wb / 2 + 0.05, Wb / 2 - 0.05, yp - 0.06, yp - 0.05, SW, F0 - 0.3, "wood_dark", bevel=0)
    for k in range(int(Wb / 0.46)):
        x = -Wb / 2 + 0.25 + k * 0.46
        for s in (-1, 1):
            b.box((0.03, 0.02, 0.55), (x, yp - 0.04, (SW + F0 - 0.3) / 2), trim, bevel=0, rot=(0, s * 0.62, 0))
    posts = (-Wb / 2 + 0.1, -2.55, -0.65, 1.9, Wb / 2 - 0.1)
    zpr = F1 - 0.25
    for x in posts:
        b.box((0.15, 0.15, zpr - F0), (x, yp - 0.12, (zpr + F0) / 2), trim, bevel=0.015, seg=1)
        b.box((0.22, 0.22, 0.12), (x, yp - 0.12, F0 + 0.06), trim, bevel=0)
        b.box((0.22, 0.22, 0.1), (x, yp - 0.12, zpr - 0.05), trim, bevel=0)
    zbt = F1 - 0.04                # the balcony's deck top
    b.span(-Wb / 2 - 0.04, Wb / 2 + 0.04, yf, yp + 0.05, zpr, zbt - 0.09, trim, bevel=0.015, seg=1, sub=(2.2, 0, 0))
    b.span(-Wb / 2 + 0.03, Wb / 2 - 0.03, yf + 0.02, yp - 0.02, zpr - 0.025, zpr - 0.012, "lacquer_sky", bevel=0)
    R.deck(b, -Wb / 2 + 0.01, Wb / 2 - 0.01, yf, yp + 0.02, zbt - 0.09, mat="wood_driftwood")
    railing(b, (-Wb / 2 + 0.06, yp - 0.06), (Wb / 2 - 0.06, yp - 0.06), zbt, h=0.95, mat=trim, step=0.2)
    for sx in (-1, 1):
        railing(b, (sx * (Wb / 2 - 0.06), yf + 0.05), (sx * (Wb / 2 - 0.06), yp - 0.06), zbt, h=0.95, mat=trim,
                step=0.2, posts=(False, False))
    for x0, x1 in ((posts[0], posts[1]), (posts[2], posts[3]), (posts[3], posts[4])):
        railing(b, (x0 + 0.08, yp - 0.12), (x1 - 0.08, yp - 0.12), F0, h=0.85, mat=trim, step=0.2, posts=(False, False))
    for sx in (-1, 1):
        railing(b, (sx * (Wb / 2 - 0.1), yf + 0.05), (sx * (Wb / 2 - 0.1), yp - 0.2), F0, h=0.85, mat=trim, step=0.2,
                posts=(False, False))
    # steps down to the path, with handrails
    for k, (y0s, y1s, zt) in enumerate(((yp, yp + 0.32, F0 - 0.15), (yp + 0.32, yp + 0.64, F0 - 0.3))):
        b.span(-2.4, -0.8, y0s, y1s, SW, zt - 0.03, trim, bevel=0.01, seg=1)
        b.span(-2.43, -0.77, y0s - 0.02, y1s + 0.02, zt - 0.035, zt, "wood_deck", bevel=0.008, seg=1)
    for x in (-2.45, -0.75):
        b.tube([(x, yp - 0.05, F0 + 0.85), (x, yp + 0.7, SW + 0.85)], 0.025, trim, sides=6)
        b.box((0.08, 0.08, 0.85), (x, yp + 0.7, SW + 0.425), trim, bevel=0.01, seg=1)
    # on the porch: rocking chairs, a table, a plant, a lamp, a wind chime, a towel on the rail
    for k, x in enumerate((2.75, 3.65)):
        adirondack(b, x, yf + 0.9, F0, rot=-0.1 + 0.25 * k, mat=("lacquer_white", "lacquer_mint")[k])
        for sx in (-1, 1):
            b.tube([(x + sx * 0.33 - 0.0, yf + 0.55, F0 + 0.02), (x + sx * 0.33, yf + 1.2, F0 + 0.02)], 0.02,
                   "lacquer_white", sides=4)
    side_table(b, 3.2, yf + 1.35, F0, top="wood_cedar")
    pot_plant(b, -2.75, yf + 0.35, F0, "bh_pp1", r=0.2, h=0.38, pot="glaze_teal", greens="shrub",
              flowers="foliage_flowerwhite")
    pot_plant(b, -0.25, yf + 0.3, F0, "bh_pp2", r=0.16, h=0.3, pot="brick_terracotta", greens="shrub")
    for k in range(4):
        b.cyl(0.012, 0.3 + 0.07 * k, (-0.3 + k * 0.05, yp - 0.4, zpr - 0.42 - 0.07 * k), "chrome_bright", n=4, bevel=0)
    b.cyl(0.06, 0.02, (-0.22, yp - 0.4, zpr - 0.12), "wood_cedar", n=8, bevel=0)
    b.cyl(0.004, 0.1, (-0.22, yp - 0.4, zpr - 0.1), "rubber_black", n=3, bevel=0)
    G.pendant(b, -1.6, yf + 1.0, zpr, drop=0.25, shade="glaze_white")
    towel(b, 0.6, yp - 0.12, F0 + 0.85, ("fabric_sky", "fabric_white", "fabric_yellow", "fabric_white", "fabric_sky"),
          w=0.72, drop=0.5)
    for k in range(2):
        b.box((0.1, 0.24, 0.02), (-1.25 + k * 0.13, yf + 0.75, F0 + 0.01), ("plastic_pink", "plastic_yellow")[k],
              bevel=0.008, seg=1, rot=(0, 0, 0.2 - 0.4 * k))
    # on the balcony: chairs, a table, plants, string lights, a towel
    zbb = zbt
    adirondack(b, 0.6, yf + 0.95, zbb, rot=0.2, mat="lacquer_coral")
    adirondack(b, 2.1, yf + 0.95, zbb, rot=-0.25, mat="lacquer_yellow")
    side_table(b, 1.35, yf + 1.2, zbb, top="lacquer_white")
    pot_plant(b, -3.95, yp - 0.4, zbb, "bh_bp1", r=0.2, h=0.35, greens="shrub", flowers="foliage_bougpink")
    pot_plant(b, 3.95, yp - 0.4, zbb, "bh_bp2", r=0.17, h=0.3, pot="glaze_white", greens="shrub",
              flowers="foliage_flowerred")
    towel(b, -3.0, yp - 0.06, zbb + 0.95, ("fabric_coral", "fabric_mustard", "fabric_coral"), w=0.6, drop=0.55)
    R.string_lights(b, [(-Wb / 2 + 0.06, yp - 0.06, zbb + 1.05), (0.0, yp - 0.06, zbb + 1.05),
                        (Wb / 2 - 0.06, yp - 0.06, zbb + 1.05)], "bh_sl", sag=0.22, spacing=0.45)
    # ---- the yard: a picket fence and gate, a path, a mailbox, agaves, grass, hydrangeas
    fy = FY - 0.1
    picket_fence(b, -W / 2 + 0.05, -2.35, fy, SW, h=0.9)
    picket_fence(b, -0.85, W / 2 - 0.05, fy, SW, h=0.9)
    with b.at((-2.35, fy - 0.03, SW), rz=-1.1):
        for k in range(6):
            b.box((0.08, 0.022, 0.82), (0.12 + k * 0.2, 0.0, 0.41), trim, bevel=0)
        for zz in (0.22, 0.62):
            b.box((1.2, 0.035, 0.07), (0.62, -0.02, zz), trim, bevel=0)
    R.pavers(b, [(-1.6, yp + 0.9), (-1.6, FY - 0.3)], SW, size=0.5, mat="concrete_light", seed="bh_pv")
    b.box((0.09, 0.09, 1.1), (-0.55, FY - 0.35, SW + 0.55), "wood_white", bevel=0.01, seg=1)
    b.box((0.2, 0.36, 0.04), (-0.55, FY - 0.35, SW + 1.12), "wood_white", bevel=0)
    with b.at((-0.55, FY - 0.35, SW + 1.14)):
        prof = [(-0.12, 0.0), (0.12, 0.0)] + [(0.12 * math.cos(math.pi * i / 6), 0.13 + 0.12 * math.sin(math.pi * i / 6))
                                              for i in range(7)]
        b.ext(prof, -0.23, 0.23, "lacquer_teal", axis="Y", bevel=0.01, seg=1)
        b.box((0.025, 0.04, 0.22), (0.135, -0.1, 0.22), "lacquer_red", bevel=0)
        b.box((0.025, 0.1, 0.05), (0.135, -0.05, 0.31), "lacquer_red", bevel=0)
        F.text(b, "27", 0.07, 0.0, "lacquer_white", at=(0.0, 0.235, 0.13), font=F.FONT_SANS)
    for k, (gx, gy) in enumerate(((-4.3, 5.1), (-3.4, 4.6), (0.3, 4.8), (1.4, 5.3), (3.0, 4.7), (4.4, 5.2))):
        plants.grass_tuft(b, gx, gy, SW, f"bh_gt{k}", n=7, h=0.5)
    for k, (gx, gy) in enumerate(((-4.6, 5.55), (-3.0, 5.6), (0.9, 5.55), (2.6, 5.6), (3.9, 5.55))):
        plants.grass_tuft(b, gx, gy, SW, f"bh_gf{k}", n=6, h=0.55)
    plants.cushion(b, (1.2, 4.65, SW), 0.32, "bh_cu1", greens="ivy", flowers="foliage_bougpink")
    plants.cushion(b, (-4.3, 4.75, SW), 0.28, "bh_cu2", greens="ivy", flowers="foliage_flowerwhite")
    plants.agave(b, -3.9, 4.1, SW, 0.5, "bh_ag1", n=9)
    plants.agave(b, 2.2, 5.0, SW, 0.45, "bh_ag2", n=8)
    for k, (hx, fl) in enumerate(((-3.7, "foliage_flowerpurple"), (-0.2, "foliage_flowerwhite"), (3.4, "foliage_flowerpurple"))):
        plants.puff_bush(b, (hx, yp + 0.35, SW), 0.42, 0.75, f"bh_hy{k}", greens="shrub", flowers=fl, n=3, flower_n=5)
    plants.puff_bush(b, (4.55, -5.4, SW), 0.35, 0.6, "bh_hyb", greens="shrub", n=3)
    for k in range(5):
        b.blob((-4.6 + k * 0.08, 2.6 + (k % 2) * 0.2, SW + 0.02), 0.09, "concrete_grey", seed=f"bh_st{k}", subdiv=0,
               amp=0.3, scale=(1.2, 1.0, 0.5))
    back_wall_life(b, Wb, HE, siding, "bh_b", door_a=None, pipes=(), condensers=(), meter=True, lamp=False)


# --------------------------------------------------------------------------- #
# bldg_motel_16m: the Sea Breeze Motel
# --------------------------------------------------------------------------- #

def shell_chair(b, x, y, z, rot=0.0, mat="lacquer_teal"):
    """A retro steel motel chair (frame or building space, facing +Y)."""
    with b.at((x, y, z), rz=rot):
        b.box((0.5, 0.46, 0.04), (0, 0.02, 0.42), mat, bevel=0)
        b.box((0.5, 0.05, 0.42), (0, -0.22, 0.66), mat, bevel=0, rot=(-0.18, 0, 0))
        for sx in (-1, 1):
            b.tube([(sx * 0.22, 0.24, 0.0), (sx * 0.22, 0.2, 0.42), (sx * 0.22, -0.18, 0.42), (sx * 0.22, -0.24, 0.0)],
                   0.014, "chrome_bright", sides=4)


def motel_lamp(b, a, z, mat="chrome_bright"):
    """A small globe wall lamp (frame space): back plate, a short arm, a glowing globe."""
    b.box((0.1, 0.03, 0.18), (a, 0.015, z), mat, bevel=0)
    b.box((0.03, 0.12, 0.03), (a, 0.08, z + 0.02), mat, bevel=0)
    b.cyl(0.09, 0.03, (a, 0.15, z + 0.12), mat, n=8, bevel=0)
    b.lathe([(0.0, -0.17), (0.07, -0.15), (0.1, -0.08), (0.085, 0.0), (0.0, 0.0)], (a, 0.15, z + 0.12), "neon_bulb",
            n=8)


def ice_machine(b, x, y, z, rot=0.0):
    with b.at((x, y, z), rz=rot):
        b.box((0.75, 0.7, 1.1), (0, 0, 0.55), "metal_white", bevel=0.03, seg=1)
        b.box((0.75, 0.7, 0.6), (0, 0, 1.4), "chrome_smoked", bevel=0.03, seg=1)
        b.box((0.6, 0.02, 0.4), (0, 0.355, 0.62), "metal_galv", bevel=0.01, seg=1)
        b.box((0.3, 0.05, 0.05), (0, 0.37, 0.9), "chrome_bright", bevel=0)
        F.text(b, "ICE", 0.22, 0.02, "neon_blue", at=(0, 0.36, 1.42), font=F.FONT_SANS)
        for k in range(4):
            b.box((0.6, 0.012, 0.025), (0, 0.352, 1.17 + k * 0.05), "metal_galvdark", bevel=0)


def soda_machine(b, x, y, z, rot=0.0, w=0.62):
    with b.at((x, y, z), rz=rot):
        b.box((w, 0.7, 1.8), (0, 0, 0.9), "lacquer_red", bevel=0.03, seg=1)
        b.box((w * 0.6, 0.02, 1.2), (-w * 0.14, 0.355, 1.05), "neon_white", bevel=0)
        for k in range(4):
            b.box((w * 0.56, 0.025, 0.2), (-w * 0.14, 0.37, 0.6 + k * 0.28), ("plastic_red", "plastic_orange",
                                                                            "plastic_blue", "plastic_green")[k], bevel=0)
        b.box((0.12, 0.03, 0.5), (w * 0.33, 0.36, 1.1), "metal_dark", bevel=0)
        b.box((w * 0.45, 0.04, 0.12), (0.0, 0.36, 0.2), "metal_black", bevel=0)


def motel_sign(b, x, y, zg):
    """The Sea Breeze pole sign (building space, facing +Y): two white poles, a navy board with a wave top and SEA
    BREEZE in teal neon, a coral MOTEL cabinet, a cream VACANCY box (NO unlit), a starburst, chaser bulbs."""
    for px in (x - 0.75, x + 0.75):
        b.cyl(0.24, 0.35, (px, y - 0.05, zg), "concrete_grey", n=10, bevel=0.03, seg=1)
        b.cyl(0.11, 8.25, (px, y - 0.05, zg + 0.3), "lacquer_white", n=10, bevel=0.02, seg=1)
    # VACANCY
    with b.at((x, y, zg + 4.55)):
        b.box((2.2, 0.3, 0.6), (0, 0, 0), "lacquer_cream", bevel=0.05, seg=1)
        b.box((2.26, 0.26, 0.66), (0, -0.04, 0), "lacquer_navy", bevel=0.04, seg=1)
        F.text(b, "NO", 0.2, 0.0, "metal_red", at=(0.8, 0.152, -0.01), font=F.FONT_SANS)
        F.text(b, "VACANCY", 0.3, 0.025, "neon_red", at=(-0.2, 0.155, -0.02), font=F.FONT_SANS)
    # MOTEL
    with b.at((x, y, zg + 5.55)):
        b.ext(rounded_rect(2.8, 0.95, 0.3), -0.18, 0.18, "lacquer_coral", axis="Y", bevel=0.04, seg=1)
        b.ext(rounded_rect(2.6, 0.78, 0.24), 0.17, 0.19, "lacquer_navy", axis="Y", bevel=0)
        F.text(b, "MOTEL", 0.6, 0.04, "neon_pink", at=(0, 0.2, -0.02), font=F.FONT_SANS, spacing=1.12)
        b.tube([(px_, 0.2, pz_) for px_, pz_ in rounded_rect(2.7, 0.86, 0.27)] + [(rounded_rect(2.7, 0.86, 0.27)[0][0], 0.2,
                                                                                    rounded_rect(2.7, 0.86, 0.27)[0][1])],
               0.02, "neon_teal", sides=4)
    # SEA BREEZE with a wave crest
    zb, hb = zg + 6.25, 1.5
    top = []
    n = 16
    for i in range(n + 1):
        xx = -1.5 + 3.0 * i / n
        top.append((xx, hb + 0.18 * math.sin(i / n * 2 * math.pi * 1.5) + 0.1 * (1 - abs(xx) / 1.5)))
    poly = [(-1.5, 0.0), (1.5, 0.0)] + list(reversed(top))
    poly = [poly[0], poly[1]] + poly[2:]
    with b.at((x, y, zb)):
        b.ext(poly, -0.2, 0.2, "lacquer_navy", axis="Y", bevel=0.04, seg=1)
        F.text(b, "SEA BREEZE", 0.46, 0.04, "neon_teal", at=(0, 0.215, hb * 0.42), font=F.FONT_SANS, spacing=1.05)
        b.tube([(px_, 0.22, pz_ - 0.12) for px_, pz_ in top[1:-1]], 0.025, "neon_white", sides=4)
        bulb_line(b, (-1.35, 0.22, 0.12), (1.35, 0.22, 0.12), spacing=0.22, r=0.04)
        # a neon gull over the crest
        for sx in (-1, 1):
            b.tube([(0.6, 0.22, hb + 0.45), (0.6 + sx * 0.18, 0.22, hb + 0.55), (0.6 + sx * 0.34, 0.22, hb + 0.47)],
                   0.018, "neon_white", sides=4)
    # starburst on top
    zt = zb + hb + 0.3
    b.cyl(0.05, 0.55, (x - 0.9, y, zt - 0.2), "metal_black", n=6, bevel=0)
    for k in range(10):
        a = k * math.pi / 5
        b.tube([(x - 0.9, y, zt + 0.45), (x - 0.9 + math.cos(a) * 0.4, y, zt + 0.45 + math.sin(a) * 0.4)], 0.022,
               "neon_gold", sides=4)
    b.ellipsoid(0.1, (x - 0.9, y, zt + 0.45), "neon_gold", n=8, rings=5)
    # cable braces and a service ladder
    for k in range(9):
        b.box((0.36, 0.03, 0.03), (x + 0.75, y - 0.3, zg + 0.8 + k * 0.42), "metal_galvdark", bevel=0)
    for sx in (0.57, 0.93):
        b.cyl(0.015, 3.8, (x + sx, y - 0.3, zg + 0.6), "metal_galvdark", n=4, bevel=0)


def bldg_motel_16m(b):
    """The Sea Breeze Motel: a peach two-storey strip of eight rooms with numbered doors in four pastel colours,
    curtained windows over through-wall AC units, globe lamps and steel chairs along both walks, an open upper
    walkway with a teal railing under a deep canopy, the stair at the left end with the ice and soda machines under
    its landing, the office projecting at the right end, and the tall SEA BREEZE / MOTEL / VACANCY pole sign in
    front of it; planters of agaves and birds of paradise along the front, rooftop units in a row."""
    r = rng("motel")
    closeups(b, [((6.5, 16.0, 6.6), (6.5, 5.3, 6.6), 35), ((-3.5, 9.5, 2.6), (-6.8, 3.0, 2.2), 35),
                 ((0.5, 9.0, 4.8), (-1.5, 2.5, 4.2), 35)])
    W, H = 16.0, 6.2
    wall, trim = "stucco_motelpeach", "stucco_trimwhite"
    zg, zu = 0.27, 3.25                       # the ground walk and the upper walk
    xs0, xs1 = -8.0, -6.6                     # the stair and landing
    xr0, xr1 = -6.6, 5.0                      # the rooms
    xo0, xo1 = 5.0, 8.0                       # the office
    yw0, yw1 = 2.5, 4.1                       # the walkway band
    Wr, Dr = xr1 - xr0, yw0 + FY
    xcr, ycr = (xr0 + xr1) / 2, (yw0 - FY) / 2
    Wo, Do = xo1 - xo0, yw1 + FY
    xco, yco = (xo0 + xo1) / 2, (yw1 - FY) / 2
    doors = ("lacquer_teal", "lacquer_coral", "lacquer_yellow", "lacquer_mint")
    bay = Wr / 4
    # ground: the front walk at sidewalk level, the raised room walk
    b.span(-W / 2, W / 2, yw1 - 0.02, FY, 0.0, SW, "concrete_light", bevel=0.01, seg=1, sub=(1.6, 1.0, 0))
    b.span(xs0, xr1, yw0 - 0.05, yw1, 0.0, zg, "concrete_light", bevel=0.02, seg=1, sub=(1.6, 0, 0))
    b.span(xs0, xr1, yw1 - 0.06, yw1 + 0.02, 0.0, zg + 0.02, "concrete_kerb", bevel=0.02, seg=1)
    # ---- the room block
    rops, rdoors, rwins = [], [], []
    for fl, z0 in ((0, zg), (1, zu)):
        for k in range(4):
            a0 = -Wr / 2 + k * bay
            d = F.Opening("front", a0 + 0.32, a0 + 1.27, z0, z0 + 2.1, depth=0.12, back=doors[(k + fl) % 4],
                          kind="door")
            w = upper("front", (a0 + 2.15,), z0 + 0.82, z0 + 2.0, 1.05, r, depth=0.16, deep=0.3)[0]
            rdoors.append((fl, k, d))
            rwins.append((fl, k, w))
            rops += [d, w]
    bwins = []
    for fl, z0 in ((0, zg), (1, zu)):
        bwins += row("back", tuple(-Wr / 2 + k * bay + 1.2 for k in range(4)), z0 + 1.6, z0 + 2.15, 0.6, r=r)
    lwins = row("left", (-1.5,), zu + 0.9, zu + 2.0, 0.8, r=r)
    with b.at((xcr, ycr, 0)):
        F.mass(b, Wr, Dr, H, wall, "roof_light", rops + bwins + lwins, z_cuts=(zg, zu, 3.0), seed="motel", step=1.5,
               side_step=2.6, faces=("front", "back", "left"))
        with F.face_frame(b, "front", Wr, Dr):
            b.span(-Wr / 2, Wr / 2, -0.01, 0.05, zg, zg + 0.18, trim, bevel=0.01, seg=1)
            b.span(-Wr / 2, Wr / 2, -0.01, 0.05, zu, zu + 0.18, trim, bevel=0.01, seg=1)
            for fl, k, d in rdoors:
                casing(b, d, "lacquer_white", w=0.08, d=0.035, sill=False, head=0.08)
                ac = (d.a0 + d.a1) / 2
                b.cyl(0.03, 0.06, (d.a1 - 0.14, -d.depth, d.z0 + 1.0), "chrome_bright", n=6, axis="Y", bevel=0)
                b.cyl(0.1, 0.012, (ac, -d.depth, d.z0 + 1.75), "brass_polished", n=10, axis="Y", bevel=0)
                F.text(b, f"{(fl + 1) * 100 + k + 1}", 0.075, 0.0, "metal_black", at=(ac, -d.depth + 0.013, d.z0 + 1.745),
                       font=F.FONT_SANS)
                if (fl, k) in ((0, 2), (1, 0)):
                    b.box((0.12, 0.01, 0.22), (d.a1 - 0.14, -d.depth + 0.04, d.z0 + 0.82), "plastic_red", bevel=0)
                motel_lamp(b, d.a1 + 0.2, d.z0 + 1.85)
                if fl == 0:
                    G.door_mat(b, ac, 0.8, d.z0, y0=0.03, depth=0.45)
            for fl, k, w in rwins:
                b.span(w.a0 - 0.1, w.a1 + 0.1, -0.05, 0.1, w.z0 - 0.09, w.z0 + 0.005, trim, bevel=0)
                b.span(w.a0 - 0.12, w.a1 + 0.12, -0.03, 0.07, w.z1, w.z1 + 0.14, trim, bevel=0)
                G.window(b, w, f"mt_w{fl}{k}", trim, frame="lacquer_white",
                         style=dict(head=None, sill=False, mullions="vertical", curtains=True,
                                    curtain_mat=("fabric_curtain", "fabric_coral", "fabric_curtainblue", "fabric_mint",
                                                 "fabric_curtainred", "fabric_yellow", "fabric_curtain",
                                                 "fabric_sky")[fl * 4 + k], life=0.6, wall=wall))
                wa = (w.a0 + w.a1) / 2
                zac = w.z0 - 0.62
                G.ac_window_unit(b, wa, zac, w=0.72, wall=wall, seed=f"mt_ac{fl}{k}", drip=False)
                G.stain(b, wa + 0.25, zac - 0.02, 0.28, zac - 0.07 - (zg if fl == 0 else zu), wall, grime=0.8,
                        wet=0.75)
                if (fl * 4 + k) % 3 != 1:
                    shell_chair(b, wa + 0.2, 0.8, zg if fl == 0 else zu, rot=-0.2 + 0.15 * k, mat=doors[(k + 2) % 4])
        simple_parapet(b, Wr, Dr, H, 0.5, wall)
        z = H
        R.membrane_wear(b, Wr, Dr, z, "mt_r", n=7)
        for k in range(4):
            x = -Wr / 2 + (k + 0.5) * bay
            mini_condenser(b, x - 0.4, -2.2, z, rot=math.pi, s=0.75)
            R.vent_pipe(b, x + 0.6, -3.2, z, h=0.45 + 0.08 * (k % 2), cap=("cone", "goose")[k % 2])
        R.ac_unit(b, -0.8, 0.2, z, rot=0.0, w=1.5, d=1.0, h=0.85, seed="mt_ac1")
        R.wet_patch(b, -2.2, 0.9, z, 0.6, mat="roof_light", seed="mt_wp")
        R.roof_hatch(b, 4.6, -3.0, z)
        R.satellite_dish(b, -5.2, -3.6, z, r=0.5, yaw=math.pi * 0.85, tilt=0.6, mount="pole")
        R.roof_drain(b, 0.0, -3.6, z)
        R.roof_extras(b, Wr, Dr, z, "mt_rx", keep_out=[(-0.8, 0.2, 3.6, 1.6), (0, -2.2, 12, 1.0)],
                      n=0.6, ladder=False)
        G.party_wall(b, "left", Wr, Dr, H, wall, "mt_pwl")
        with F.face_frame(b, "back", Wr, Dr):
            for k in range(4):
                a = -Wr / 2 + (k + 0.5) * bay
                b.box((0.3, 0.08, 0.3), (a - 0.6, 0.04, zu + 2.6), "metal_galv", bevel=0.01, seg=1)
                b.cyl(0.1, 0.12, (a - 0.6, 0.06, zu + 2.6), "metal_galvdark", n=8, axis="Y", bevel=0)
                G.stain(b, a - 0.6, zu + 2.44, 0.25, 0.9, wall, grime=0.6)
            for a in (-Wr / 2 + 0.3, Wr / 2 - 0.3):
                F.drainpipe(b, a, 0.0, H + 0.3)
            b.box((0.6, 0.18, 0.8), (1.0, 0.09, 1.4), "metal_galvdark", bevel=0.02, seg=1)
            b.box((0.5, 0.04, 0.3), (1.0, 0.19, 1.5), "glass_window", bevel=0)
            b.tube([(1.0, 0.08, 1.8), (1.0, 0.08, H - 0.5)], 0.03, "metal_galvdark", sides=6)
    # ---- the office
    oshop = shop("front", -1.3, 1.3, 2.9, 2.6, floor="glaze_white")
    owin = upper("front", (0.0,), zu + 0.75, zu + 2.15, 1.5, r, depth=0.2, deep=0.8)
    oside = row("left", (Do / 2 - 0.8,), zu + 0.9, zu + 2.0, 0.8, r=r)
    oback = row("back", (0.0,), 1.4, 2.4, 0.9, r=r) + row("back", (0.0,), zu + 0.9, zu + 2.1, 0.9, r=r)
    HO = H + 0.4
    with b.at((xco, yco, 0)):
        F.mass(b, Wo, Do, HO, "stucco_white", "roof_grey", [oshop] + owin + oside + oback, z_cuts=(zu, 3.0), seed="mto",
               side_step=2.0)
        with F.face_frame(b, "front", Wo, Do):
            G.storefront(b, oshop, [(-1.3, 0.05, "window"), (0.05, 1.3, "door")], frame="lacquer_teal",
                         bulkhead="glaze_teal", leaf="lacquer_teal", handle="chrome_bright", kick="chrome_bright",
                         transom_h=0.45, sill="glaze_white", interior=interior_office(), seed="mto_sf")
            F.sign_board(b, 0.0, 3.32, 2.4, 0.42, "OFFICE", board="lacquer_navy", letters="neon_teal", depth=0.1,
                         letter_depth=0.0)
            G.window(b, owin[0], "mto_w", trim, frame="lacquer_white",
                     style=dict(head="flat", mullions="cross", curtains=True, curtain_mat="fabric_pink", flowers=True,
                                bloom="foliage_flowerred", life=0.6, wall="stucco_white"))
            for sx in (-1, 1):
                b.span(sx * Wo / 2 - (0.16 if sx > 0 else 0), sx * Wo / 2 + (0.16 if sx < 0 else 0), -0.01, 0.06, 0.0, HO,
                       "glaze_teal", bevel=0.02, seg=1)
            G.door_mat(b, 0.68, 1.1, SW, text="WELCOME")
            G.plaque(b, -1.48, 1.55, "Nº 1", w=0.2, h=0.15, font=F.FONT_SANS)
        simple_parapet(b, Wo, Do, HO, 0.5, "stucco_white")
        R.membrane_wear(b, Wo, Do, HO, "mto_r", n=3)
        water_heater(b, 0.6, -2.8, HO, r=0.3, h=1.3)
        mini_condenser(b, -0.6, 0.4, HO, rot=0.0, s=0.8)
        mini_condenser(b, 0.5, 0.4, HO, rot=0.0, s=0.7)
        R.vent_pipe(b, 0.8, 2.6, HO, h=0.5, cap="goose")
        G.party_wall(b, "right", Wo, Do, HO, "stucco_white", "mto_pwr")
        with F.face_frame(b, "left", Wo, Do):
            motel_lamp(b, Do / 2 - 0.8, 2.2)
    # ---- the walkways: upper slab, posts, canopy, railing
    b.span(xs0, xr1, yw0 - 0.02, yw1 + 0.03, zu - 0.25, zu, "concrete_light", bevel=0.02, seg=1, sub=(1.6, 0, 0))
    b.span(xs0 - 0.0, xr1, yw1 + 0.01, yw1 + 0.07, zu - 0.32, zu + 0.04, trim, bevel=0.015, seg=1, sub=(2.0, 0, 0))
    b.span(xs0, xr1, yw1 + 0.06, yw1 + 0.085, zu - 0.2, zu - 0.12, "glaze_coral", bevel=0)
    b.span(xs0, xr1, yw0 - 0.1, yw1 + 0.1, H - 0.25, H - 0.08, trim, bevel=0.02, seg=1, sub=(1.6, 0, 0))
    b.span(xs0, xr1, yw0 - 0.1, yw1 + 0.1, H - 0.08, H + 0.08, "roof_light", bevel=0.02, seg=1, sub=(1.6, 0, 0))
    b.span(xs0, xr1, yw1 + 0.08, yw1 + 0.16, H - 0.35, H + 0.25, "lacquer_teal", bevel=0.02, seg=1, sub=(2.0, 0, 0))
    for zz in (H + 0.13, H - 0.27):
        b.span(xs0, xr1, yw1 + 0.15, yw1 + 0.172, zz, zz + 0.035, "lacquer_white", bevel=0)
    with b.at((0, yw1 + 0.17, 0)):
        F.text(b, "COLOR TV  ·  AIR CONDITIONED", 0.22, 0.0, "lacquer_white",
               at=((xs0 + xr1) / 2, 0.0, H - 0.05), font=F.FONT_SANS)
    pxs = (xs0 + 0.1, xr0) + tuple(xr0 + k * bay for k in range(1, 4)) + (xr1 - 0.1,)
    for px in pxs:
        b.box((0.14, 0.14, H - 0.25 - zg), (px, yw1 - 0.12, (H - 0.25 + zg) / 2), "lacquer_white", bevel=0.02, seg=1)
        b.box((0.24, 0.24, 0.08), (px, yw1 - 0.12, zg + 0.04), "lacquer_white", bevel=0.01, seg=1)
    for x0, x1 in zip(pxs, pxs[1:]):
        metal_railing(b, (x0 + 0.07, yw1 - 0.12), (x1 - 0.07, yw1 - 0.12), zu, h=1.0, mat="lacquer_teal",
                      posts=(False, False))
    metal_railing(b, (xs0 + 0.08, yw0 + 0.05), (xs0 + 0.08, yw1 - 0.2), zu, h=1.0, mat="lacquer_teal")
    # the stair up from behind the landing, along the block's end wall
    sx0, sx1 = xs0 + 0.12, xr0 - 0.12
    ys0, ys1 = -2.6, yw0
    n = 18
    run = (ys1 - ys0) / n
    for k in range(n):
        zt = zu * (k + 1) / n
        b.span(sx0, sx1, ys0 + k * run, ys0 + (k + 1) * run + 0.02, zt - 0.05, zt, "concrete_light", bevel=0)
    sl = math.atan2(zu, ys1 - ys0)
    Ls = math.hypot(zu, ys1 - ys0)
    for x in (sx0 - 0.03, sx1 + 0.03):
        b.box((0.05, Ls - 0.3, 0.24), (x, (ys0 + ys1) / 2, zu / 2 + 0.02), "lacquer_teal", bevel=0, rot=(sl, 0, 0))
    b.tube([(sx0 - 0.05, ys0 + 0.1, 0.95), (sx0 - 0.05, ys1, zu + 0.95)], 0.025, "lacquer_teal", sides=6)
    for k in range(6):
        t = (k + 0.5) / 6
        b.cyl(0.015, 0.92, (sx0 - 0.05, ys0 + 0.1 + (ys1 - ys0 - 0.1) * t, zu * t + 0.02), "lacquer_teal", n=4, bevel=0)
    b.box((0.1, 0.1, zu), (sx0 + 0.02, ys1 - 0.1, zu / 2), "lacquer_white", bevel=0.01, seg=1)
    b.tube([(sx1 + 0.04, ys0 + 0.1, 0.95), (sx1 + 0.04, ys1, zu + 0.95)], 0.02, "chrome_bright", sides=5)
    # under the landing: the ice and soda machines
    ice_machine(b, -7.6, 3.25, zg, rot=0.0)
    soda_machine(b, -6.92, 3.25, zg, rot=0.0)
    # ---- the front walk: planters, a bench, the sign
    for k, x in enumerate((xr0 + bay * 0.5 + 0.35, xr0 + bay * 1.5 + 0.35, xr0 + bay * 2.5 + 0.35, xr0 + bay * 3.5 + 0.35)):
        if k == 2:
            bench_seat(b, x, 4.75, SW, rot=0.0, L=1.4)
            continue
        b.span(x - 0.55, x + 0.55, 4.45, 5.15, SW, SW + 0.45, "concrete_planter", bevel=0.03, seg=1)
        b.span(x - 0.49, x + 0.49, 4.51, 5.09, SW + 0.45, SW + 0.455, "soil_pot", bevel=0)
        if k % 2 == 0:
            bird_of_paradise(b, x - 0.15, 4.8, SW + 0.45, f"mt_bop{k}", n_leaves=6, n_flowers=3, h=0.95)
        else:
            plants.agave(b, x - 0.15, 4.8, SW + 0.45, 0.5, f"mt_ag{k}", n=9)
    motel_sign(b, 6.5, 5.3, SW)
    for k in range(3):
        b.blob((7.7 - k * 0.25, 5.7, SW + 0.05), 0.12, "concrete_grey", seed=f"mt_st{k}", subdiv=0, amp=0.3,
               scale=(1.2, 1.0, 0.5))
    plants.cushion(b, (5.6, 5.5, SW), 0.3, "mt_scu", greens="ivy", flowers="foliage_flowerpurple")
    G.wet_strip(b, xs0 + 0.3, xr1 - 0.3, yw1 + 0.35, 0.3, SW + 0.007, wet=0.55, mat="concrete_light")


GENERATORS = {
    "bldg_surfshop_8m": bldg_surfshop_8m,
    "bldg_tacos_8m": bldg_tacos_8m,
    "bldg_icecream_8m": bldg_icecream_8m,
    "bldg_beachhouse_10m": bldg_beachhouse_10m,
    "bldg_motel_16m": bldg_motel_16m,
}
