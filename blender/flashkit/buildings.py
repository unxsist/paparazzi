"""Boulevard buildings: facade along X facing +Y, 8 m deep, flat roof with parapet.

Layout in local space (metres):
    x in [-W/2, W/2], y in [-4, 4] with the facade plane at y = +4, z = 0 ground.
Ground-floor storefronts are recessed 0.35 m behind the facade plane; upper
floors are flush.  Every piece is its own beveled shell; pieces either butt or
penetrate each other, never share a coplanar visible face (no z-fighting).
"""

import math

from .common import rng

DEPTH = 8.0
FRONT = DEPTH / 2            # facade plane y
RECESS = 0.35                # storefront recess
GROUND_H = 4.2
FLOOR_H = 3.2
PARAPET_H = 0.6
PIER_W = 0.42


class Face:
    """Helper to place boxes relative to a facade plane.

    side 'front': plane is y = plane, 'along' runs over X.
    side 'right': plane is x = plane, 'along' runs over Y.
    Depths are measured from the plane, positive = into the building.
    """

    def __init__(self, b, side="front", plane=FRONT):
        self.b, self.side, self.plane = b, side, plane

    def box(self, along, back, front, h, c_along, cz, mat, **kw):
        """Box spanning [plane-back, plane-front] in depth, ``along`` wide, ``h`` tall."""
        th = back - front
        d = self.plane - (back + front) / 2
        if self.side == "front":
            return self.b.box((along, th, h), (c_along, d, cz), mat, **kw)
        return self.b.box((th, along, h), (d, c_along, cz), mat, **kw)

    def cylinder(self, r, back, front, c_along, cz, mat, **kw):
        d = self.plane - (back + front) / 2
        axis = "Y" if self.side == "front" else "X"
        if self.side == "front":
            return self.b.cylinder(r, back - front, (c_along, d, cz), mat, axis=axis, **kw)
        return self.b.cylinder(r, back - front, (d, c_along, cz), mat, axis=axis, **kw)


# --------------------------------------------------------------------------- #
# Generic pieces
# --------------------------------------------------------------------------- #

def masses(b, width, floors, color, trim="white", ground_h=GROUND_H, floor_h=FLOOR_H,
           corner=False, chamfer=0.0):
    """Plinth, recessed ground-floor mass, upper mass, cornice ledge and parapet.
    ``corner`` also recesses the +X face; ``chamfer`` cuts the +X+Y ground corner.
    Returns the roof height."""
    hw = width / 2
    total_h = ground_h + (floors - 1) * floor_h
    gx1 = hw - (RECESS if corner else 0.0)
    gy1 = FRONT - RECESS
    if chamfer > 0:
        poly = [(-hw, -FRONT), (gx1, -FRONT), (gx1, gy1 - chamfer), (gx1 - chamfer, gy1), (-hw, gy1)]
        b.prism(poly, 0.0, ground_h, color, bevel=0.05, segments=2)
        b.prism([(x + (0.03 if x > 0 else -0.03), y + (0.03 if y > 0 else -0.03)) for x, y in poly],
                0.0, 0.35, "curb", bevel=0.012, segments=1)
    else:
        b.box((gx1 + hw, gy1 + FRONT, ground_h), ((gx1 - hw) / 2, (gy1 - FRONT) / 2, ground_h / 2),
              color, bevel=0.05, segments=2)
        b.box((gx1 + hw + 0.06, gy1 + FRONT + 0.06, 0.35), ((gx1 - hw) / 2, (gy1 - FRONT) / 2, 0.175),
              "curb", bevel=0.012, segments=1)
    if floors > 1:
        b.box((width, DEPTH, total_h - ground_h), (0, 0, ground_h + (total_h - ground_h) / 2),
              color, bevel=0.05, segments=2)
        # cornice ledge wrapping the front (and the +X side for corner shops)
        b.box((width + 0.2, 0.55, 0.22), (0, FRONT - 0.1, ground_h + 0.02), trim, bevel=0.04, segments=2)
        if corner:
            y0, y1 = -FRONT + 0.2, FRONT - 0.375
            b.box((0.55, y1 - y0, 0.22), (hw - 0.1, (y0 + y1) / 2, ground_h + 0.02), trim, bevel=0.04, segments=2)
    _parapet(b, width, total_h, color, trim)
    return total_h


def _parapet(b, width, z, color, trim):
    hw = width / 2
    t = 0.35
    b.box((width + 0.1, t, PARAPET_H), (0, FRONT + 0.05 - t / 2, z + PARAPET_H / 2), color, bevel=0.04, segments=1)
    b.box((width + 0.1, t, PARAPET_H), (0, -FRONT - 0.05 + t / 2, z + PARAPET_H / 2), color, bevel=0.04, segments=1)
    for sx in (-1, 1):
        b.box((t, DEPTH + 0.1 - 2 * t, PARAPET_H), (sx * (hw + 0.05 - t / 2), 0, z + PARAPET_H / 2), color, bevel=0.04, segments=1)
    c = 0.5
    zc = z + PARAPET_H + 0.06
    b.box((width + 0.3, c, 0.12), (0, FRONT + 0.15 - c / 2, zc), trim, bevel=0.03, segments=1)
    b.box((width + 0.3, c, 0.12), (0, -FRONT - 0.15 + c / 2, zc), trim, bevel=0.03, segments=1)
    for sx in (-1, 1):
        b.box((c, DEPTH + 0.3 - 2 * c, 0.12), (sx * (hw + 0.15 - c / 2), 0, zc), trim, bevel=0.03, segments=1)


def storefront(b, a0, a1, ground_h=GROUND_H, door_at=None, door_w=1.3, trim="white",
               bulkhead_h=0.65, mullions=1, side="front", plane=FRONT):
    """Glass shop front between a0 and a1 (along the face) inside the ground-floor recess."""
    F = Face(b, side, plane)
    win_top = ground_h - 0.55
    deep = RECESS + 0.05                          # reaches 5 cm into the mass behind
    pier_cs = [a0 + PIER_W / 2, a1 - PIER_W / 2]
    if door_at is not None:
        pier_cs += [door_at - door_w / 2 - PIER_W / 2, door_at + door_w / 2 + PIER_W / 2]
        bays = [(a0 + PIER_W, door_at - door_w / 2 - PIER_W), (door_at + door_w / 2 + PIER_W, a1 - PIER_W)]
    else:
        bays = [(a0 + PIER_W, a1 - PIER_W)]
    for pc in pier_cs:
        F.box(PIER_W, deep, -0.03, ground_h - 0.3, pc, (ground_h - 0.3) / 2, trim, bevel=0.04, segments=2)
    F.box(a1 - a0, deep, -0.02, ground_h - win_top, (a0 + a1) / 2, (win_top + ground_h) / 2, trim,
          bevel=0.03, segments=1)
    for b0, b1 in bays:
        bw = b1 - b0
        if bw < 0.6:
            continue
        bc = (b0 + b1) / 2
        gh = win_top - bulkhead_h
        F.box(bw, deep, 0.08, bulkhead_h, bc, bulkhead_h / 2, trim, bevel=0.03, segments=1)
        F.box(bw, 0.30, 0.22, gh + 0.02, bc, bulkhead_h + gh / 2, "dark_metal", bevel=0.01, segments=1)
        F.box(bw - 0.12, 0.24, 0.20, gh - 0.1, bc, bulkhead_h + gh / 2, "glass", bevel=0)
        for i in range(mullions):
            mc = b0 + bw * (i + 1) / (mullions + 1)
            F.box(0.07, 0.21, 0.17, gh - 0.1, mc, bulkhead_h + gh / 2, "dark_metal", bevel=0)
    if door_at is not None:
        door(b, door_at, door_w, win_top, side=side, plane=plane, back=0.30)


def door(b, c, w, h, side="front", plane=FRONT, mat="wood", back=0.30, z0=0.0):
    """Door with frame slab, leaf, glass and a chrome handle; ``back`` = depth of the frame slab."""
    F = Face(b, side, plane)
    F.box(w, back, back - 0.08, h, c, z0 + h / 2, "dark_metal", bevel=0.01, segments=1)
    F.box(w - 0.2, back - 0.065, back - 0.115, h - 0.2, c, z0 + (h - 0.1) / 2, mat, bevel=0.015, segments=1)
    F.box(w - 0.36, back - 0.11, back - 0.14, (h - 0.2) * 0.45, c, z0 + h * 0.62, "glass", bevel=0)
    F.box(0.05, back - 0.13, back - 0.18, 0.3, c + w * 0.28, z0 + h * 0.4, "chrome", bevel=0)


def window(b, c, z, w, h, trim="white", side="front", plane=FRONT, sill=True, plain=False):
    """Upper-floor window: trim slab proud of the wall, glass proud of the slab."""
    F = Face(b, side, plane)
    F.box(w + 0.24, 0.02, -0.08, h + 0.24, c, z, trim, bevel=0 if plain else 0.02, segments=1)
    F.box(w, -0.06, -0.10, h, c, z, "glass", bevel=0)
    F.box(0.06, -0.075, -0.105, h, c, z, "dark_metal", bevel=0)
    if sill:
        F.box(w + 0.44, 0.03, -0.19, 0.1, c, z - h / 2 - 0.17, trim, bevel=0)


def round_window(b, c, z, r=0.7, trim="white", side="front", plane=FRONT):
    F = Face(b, side, plane)
    F.cylinder(r, 0.02, -0.10, c, z, trim, segments=24, bevel=0.02)
    F.cylinder(r - 0.14, -0.06, -0.12, c, z, "glass", segments=24, bevel=0)
    F.box(0.06, -0.09, -0.14, 2 * r - 0.3, c, z, "dark_metal", bevel=0)
    F.box(2 * r - 0.3, -0.09, -0.14, 0.06, c, z, "dark_metal", bevel=0)


def awning(b, x0, x1, z_top, depth, colors, stripe_w=0.6, angle_deg=22.0, valance=0.28):
    """Sloped striped awning hung from the facade plane at height z_top."""
    a = math.radians(angle_deg)
    rot = (-a, 0, 0)
    n = max(1, int(round((x1 - x0) / stripe_w)))
    sw = (x1 - x0) / n
    cy = FRONT - 0.03 + (depth / 2) * math.cos(a)
    cz = z_top - (depth / 2) * math.sin(a)
    vy = FRONT - 0.03 + depth * math.cos(a) + 0.015
    vz = z_top - depth * math.sin(a) - valance / 2 + 0.03
    for i in range(n):
        cx = x0 + sw * (i + 0.5)
        mat = colors[i % len(colors)]
        b.box((sw, depth, 0.07), (cx, cy, cz), mat, rot=rot, bevel=0.015, segments=1)
        b.box((sw, 0.05, valance), (cx, vy, vz), mat, bevel=0.012, segments=1)
    b.cylinder(0.035, x1 - x0, ((x0 + x1) / 2, FRONT + 0.02, z_top + 0.025), "dark_metal",
               segments=8, axis="X", bevel=0)


def sign_board(b, a0, a1, z0, z1, face="cream", frame="dark_metal", depth=0.14, side="front", plane=FRONT):
    F = Face(b, side, plane)
    w, h = a1 - a0, z1 - z0
    c, cz = (a0 + a1) / 2, (z0 + z1) / 2
    F.box(w, 0.02, -depth, h, c, cz, frame, bevel=0.02, segments=1)
    F.box(w - 0.16, -depth + 0.01, -depth - 0.02, h - 0.16, c, cz, face, bevel=0)


def roof_clutter(b, width, roof_z, seed, ac=True, tank=True, hut=False, vents=2):
    r = rng(seed)
    hw = width / 2
    if ac:
        x = r.uniform(-hw + 1.5, -0.5)
        y = r.uniform(-2.5, 0.5)
        b.box((1.3, 0.9, 0.85), (x, y, roof_z + 0.425), "white", bevel=0.04)
        b.box((1.34, 0.94, 0.12), (x, y, roof_z + 0.06), "dark_metal", bevel=0.02, segments=1)
        b.cylinder(0.38, 0.06, (x - 0.1, y, roof_z + 0.88), "dark_metal", segments=16, bevel=0.01)
        b.cylinder(0.3, 0.04, (x - 0.1, y, roof_z + 0.93), "chrome", segments=12, bevel=0.0)
    if tank:
        x = r.uniform(0.6, hw - 1.4)
        y = r.uniform(-2.5, 0.0)
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.box((0.14, 0.14, 0.9), (x + sx * 0.55, y + sy * 0.55, roof_z + 0.45), "dark_metal", bevel=0.01, segments=1)
        b.cylinder(0.85, 1.5, (x, y, roof_z + 0.9 + 0.75), "wood", segments=16, bevel=0.05, bevel_segments=2)
        b.cylinder(0.9, 0.08, (x, y, roof_z + 1.2), "dark_metal", segments=16, bevel=0.01, bevel_segments=1)
        b.cylinder(0.9, 0.08, (x, y, roof_z + 2.0), "dark_metal", segments=16, bevel=0.01, bevel_segments=1)
        b.cylinder(0.9, 0.55, (x, y, roof_z + 2.4 + 0.275), "dark_metal", segments=16, radius2=0.12, bevel=0.02)
    if hut:
        hx, hy = -hw + 2.0, 1.6
        b.box((2.4, 2.2, 2.3), (hx, hy, roof_z + 1.15), "cream", bevel=0.04)
        b.box((2.6, 2.4, 0.16), (hx, hy, roof_z + 2.38), "dark_metal", bevel=0.02, segments=1)
        door(b, hx, 0.9, 2.0, plane=hy + 1.1, back=0.04, z0=roof_z)
    for _ in range(vents):
        x = r.uniform(-hw + 0.8, hw - 0.8)
        y = r.uniform(-3.0, 2.0)
        b.cylinder(0.12, 0.7, (x, y, roof_z + 0.35), "dark_metal", segments=10, bevel=0.02)
        b.cylinder(0.2, 0.12, (x, y, roof_z + 0.76), "dark_metal", segments=10, bevel=0.02)


def upper_windows(b, width, floors, ground_h=GROUND_H, floor_h=FLOOR_H, per_floor=3, w=1.2, h=1.6,
                  trim="white", side="front", plane=FRONT, skip=lambda f, i: False, margin=0.9):
    """Rows of windows on floors 1..floors-1; returns the (floor, index) -> (c, z) map."""
    hw = width / 2
    out = {}
    for f in range(1, floors):
        z = ground_h + (f - 1) * floor_h + floor_h / 2 + 0.1
        for i in range(per_floor):
            c = -hw + margin + (width - 2 * margin) * (i + 0.5) / per_floor
            out[(f, i)] = (c, z)
            if skip(f, i):
                continue
            window(b, c, z, w, h, trim=trim, side=side, plane=plane)
    return out


# --------------------------------------------------------------------------- #
# The six buildings
# --------------------------------------------------------------------------- #

def shop_boutique_8m(b):
    W = 8.0
    roof = masses(b, W, 2, "coral", trim="white")
    storefront(b, -3.6, 3.6, door_at=2.4, trim="white", mullions=2)
    awning(b, -3.7, 3.7, GROUND_H - 1.0, 1.5, ["coral", "white"], stripe_w=0.62)
    sign_board(b, -3.2, 1.6, GROUND_H - 0.85, GROUND_H - 0.25, face="cream", frame="white")
    upper_windows(b, W, 2, per_floor=3)
    roof_clutter(b, W, roof, "boutique", ac=True, tank=False, vents=2)


def shop_cafe_8m(b):
    W = 8.0
    roof = masses(b, W, 2, "mint", trim="cream")
    storefront(b, -3.6, 3.6, door_at=-2.4, trim="cream", mullions=2)
    awning(b, -3.8, 3.8, GROUND_H - 0.45, 2.3, ["mint"], stripe_w=7.6, angle_deg=18, valance=0.32)
    pos = upper_windows(b, W, 2, per_floor=3, skip=lambda f, i: i == 1, trim="cream")
    round_window(b, 0.0, pos[(1, 1)][1], r=0.75, trim="cream")
    roof_clutter(b, W, roof, "cafe", ac=False, tank=True, vents=1)


def shop_record_store_8m(b):
    W = 8.0
    roof = masses(b, W, 3, "mustard", trim="white")
    storefront(b, -3.6, 3.6, door_at=0.0, trim="white", mullions=1)
    pos = upper_windows(b, W, 3, per_floor=3, w=1.1, h=1.5, skip=lambda f, i: f == 1 and i == 2)
    # big sign board over the shop front and a giant record where a window would be
    sign_board(b, -3.9, 2.4, GROUND_H - 1.0, GROUND_H - 0.25, face="white", frame="dark_metal", depth=0.18)
    dx, dz = pos[(1, 2)]
    F = Face(b)
    F.box(0.14, 0.05, -0.30, 0.14, dx, dz, "dark_metal", bevel=0.01, segments=1)
    F.cylinder(0.95, -0.22, -0.38, dx, dz, "dark_metal", segments=24, bevel=0.03)
    F.cylinder(0.34, -0.375, -0.425, dx, dz, "red", segments=16, bevel=0.01)
    awning(b, -3.7, -1.1, GROUND_H - 1.1, 1.2, ["white", "mustard"], stripe_w=0.52)
    roof_clutter(b, W, roof, "record", ac=True, tank=True, vents=2)


def shop_corner_12m(b):
    """Corner building: shop fronts on +Y and +X, chamfered corner entrance."""
    W = 12.0
    hw = W / 2
    cut = 3.2                                   # chamfer length along each face
    roof = masses(b, W, 3, "sky", trim="white", corner=True, chamfer=cut + 0.1)
    storefront(b, -5.6, hw - cut, trim="white", mullions=2)
    storefront(b, -3.6, FRONT - cut, trim="white", mullions=2, side="right", plane=hw)
    # diagonal wall between the two shop fronts carrying the corner entrance
    rot = (0, 0, math.radians(-45))
    n = math.sqrt(0.5)
    cx, cy = hw - cut / 2 - 0.15 * n, FRONT - cut / 2 - 0.15 * n
    wl = cut * math.sqrt(2) + 0.3
    b.box((wl, 0.3, GROUND_H - 0.3), (cx, cy, (GROUND_H - 0.3) / 2), "white", rot=rot, bevel=0.04)
    for k, (w, th, h, zc, mat) in enumerate((
            (1.3, 0.08, 2.6, 1.3, "dark_metal"), (1.1, 0.05, 2.4, 1.25, "wood"), (0.8, 0.04, 1.1, 1.6, "glass"))):
        off = 0.15 + 0.02 + k * 0.045
        b.box((w, th, h), (cx + off * n, cy + off * n, zc), mat, rot=rot, bevel=0.012 if k < 2 else 0, segments=1)
    off = 0.15 + 0.6
    b.box((2.2, 1.2, 0.08), (cx + off * n, cy + off * n, GROUND_H - 0.95), "white",
          rot=(-math.radians(18), 0, math.radians(-45)), bevel=0.015, segments=1)
    upper_windows(b, W, 3, per_floor=4, trim="white", margin=1.0)
    upper_windows(b, DEPTH, 3, per_floor=3, trim="white", side="right", plane=hw, margin=0.8)
    sign_board(b, -5.2, 1.6, GROUND_H - 0.95, GROUND_H - 0.25, face="white", frame="dark_metal")
    sign_board(b, -3.2, -0.2, GROUND_H - 0.95, GROUND_H - 0.25, face="white", frame="dark_metal", side="right", plane=hw)
    roof_clutter(b, W, roof, "corner", ac=True, tank=True, hut=True, vents=2)


def shop_cinema_16m(b):
    """Cream cinema with a marquee box over the entrance and a vertical sign slab."""
    W = 16.0
    roof = masses(b, W, 3, "cream", trim="white")
    F = Face(b)
    storefront(b, -7.6, -2.0, trim="white", mullions=2)
    storefront(b, 2.0, 7.6, trim="white", mullions=2)
    for dx in (-1.4, 0.0, 1.4):
        door(b, dx, 1.3, 2.7, mat="red", back=0.30)
    F.box(4.0, RECESS + 0.05, -0.02, GROUND_H - 2.7, 0.0, (GROUND_H + 2.7) / 2, "white", bevel=0.02, segments=1)
    # marquee: chunky box hanging in front of the entrance with red bands and bulbs
    mw, md, mz = 7.0, 2.8, GROUND_H - 0.2
    b.box((mw, md, 1.0), (0, FRONT - 0.05 + md / 2, mz), "white", bevel=0.06, segments=3)
    for dz in (-0.55, 0.55):
        b.box((mw + 0.1, md + 0.1, 0.16), (0, FRONT - 0.05 + md / 2, mz + dz), "red", bevel=0.03, segments=1)
    b.box((mw - 0.6, 0.04, 0.6), (0, FRONT - 0.05 + md + 0.01, mz), "cream", bevel=0)
    for sx in (-1, 1):
        b.box((0.04, md - 0.6, 0.6), (sx * (mw / 2 + 0.01), FRONT - 0.05 + md / 2, mz), "cream", bevel=0)
    for i in range(10):
        x = -mw / 2 + 0.5 + i * (mw - 1.0) / 9
        b.cylinder(0.09, 0.1, (x, FRONT - 0.05 + md - 0.25, mz + 0.55 + 0.08 + 0.04), "white", segments=8, bevel=0)
    # vertical sign slab, proud of the facade, rising above the parapet
    sx, sw, sd = 5.4, 1.3, 0.55
    z0, z1 = GROUND_H + 0.3, roof + PARAPET_H + 1.4
    b.box((sw, sd, z1 - z0), (sx, FRONT - 0.02 + sd / 2, (z0 + z1) / 2), "red", bevel=0.06, segments=3)
    b.box((sw - 0.3, 0.04, z1 - z0 - 0.4), (sx, FRONT - 0.02 + sd + 0.01, (z0 + z1) / 2), "cream", bevel=0)
    for s in (-1, 1):
        b.box((0.04, sd - 0.3, z1 - z0 - 0.4), (sx + s * (sw / 2 + 0.01), FRONT - 0.02 + sd / 2, (z0 + z1) / 2), "cream", bevel=0)
    upper_windows(b, W, 3, per_floor=5, w=1.2, h=1.6, skip=lambda f, i: i == 4, margin=1.0)
    roof_clutter(b, W, roof, "cinema", ac=True, tank=True, hut=True, vents=3)


def apartments_12m(b):
    """Four floors of lilac apartments with chunky balconies."""
    W = 12.0
    roof = masses(b, W, 4, "lilac", trim="white")
    F = Face(b)
    # ground floor is flush (no shop): wall filling the recess, entrance with a canopy, windows
    F.box(W, RECESS + 0.05, 0.0, GROUND_H - 0.3, 0.0, (GROUND_H - 0.3) / 2, "lilac", bevel=0.04)
    door(b, 0.0, 1.5, 2.6, mat="wood", back=0.04)
    b.box((2.6, 1.1, 0.14), (0, FRONT + 0.52, 2.85), "white", bevel=0.03, segments=2)
    for x in (-4.0, -2.0, 2.0, 4.0):
        window(b, x, 2.0, 1.1, 1.5, trim="white", plain=True)
    for f in range(1, 4):
        z0 = GROUND_H + (f - 1) * FLOOR_H
        for x in (-4.2, 0.0, 4.2):
            b.box((2.6, 1.2, 0.18), (x, FRONT - 0.02 + 0.6, z0 + 0.09), "white", bevel=0.04, segments=1)
            zr = z0 + 0.18 + 0.45
            # solid railing panels in the facade colour with a white handrail on top
            b.box((2.6, 0.07, 0.9), (x, FRONT - 0.02 + 1.2 - 0.035, zr), "lilac", bevel=0.015, segments=1)
            for sx in (-1, 1):
                b.box((0.07, 1.13, 0.9), (x + sx * 1.265, FRONT - 0.02 + 0.6 - 0.035, zr), "lilac", bevel=0)
            b.box((2.7, 0.09, 0.06), (x, FRONT - 0.02 + 1.2 - 0.035, z0 + 0.18 + 0.93), "white", bevel=0.012, segments=1)
            for sx in (-1, 1):
                b.box((0.09, 1.11, 0.06), (x + sx * 1.265, FRONT - 0.02 + 0.6 - 0.045, z0 + 0.18 + 0.93), "white", bevel=0)
            window(b, x, z0 + 0.18 + 1.15, 1.1, 2.1, trim="white", sill=False)
        for x in (-2.1, 2.1):
            window(b, x, z0 + FLOOR_H / 2 + 0.1, 0.9, 1.3, trim="white", plain=True)
    roof_clutter(b, W, roof, "apartments", ac=True, tank=True, vents=3)


GENERATORS = {
    "shop_boutique_8m": shop_boutique_8m,
    "shop_cafe_8m": shop_cafe_8m,
    "shop_record_store_8m": shop_record_store_8m,
    "shop_corner_12m": shop_corner_12m,
    "shop_cinema_16m": shop_cinema_16m,
    "apartments_12m": apartments_12m,
}
