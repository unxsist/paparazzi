"""Mid City mid-rise blocks (v3 detail level): 3-5 storey mixed-use buildings along the avenues.

Same contract as buildings.py: facade along X facing +Y, 12 m deep (y in [-6, 6]), origin at the ground
centre, road z = 0, the sidewalk in front at z = 0.15 (thresholds sit there). Budget: at most 30k triangles
each (Godot makes the LODs), so interiors and ornaments are built lean: flat lettering, low-poly fruit,
boxes without bevels for the small parts.

- bldg_deco_16m: The Calloway, four floors of art deco in peach and cream with teal spandrels, fins, a
  chevron frieze and a ziggurat crown; Sugar Moon Bakery and the Velvet Hour lounge (neon blade sign).
- bldg_loft_16m: The Foundry Lofts, a brick warehouse with steel multi-pane windows, a fire escape, the
  Bean & Anvil coffee roaster behind a half-raised roll-up door, a ghost sign and a timber water tank.
- bldg_office_20m: Sunset Bay Savings, a 1960s office: ribbon windows behind a brise-soleil, a breeze-block
  screen tower, the bank behind glass under a column arcade, a mechanical penthouse and a cooling tower.
- bldg_market_12m: Delgado's Market, two pink floors: a green awning over tiered crates of produce,
  hand-painted window signs, a ristra of chillies, the family's flat and roof garden upstairs.
"""

import math

from mathutils import Vector

from .core import _m, rng
from . import facade as F
from . import facade3 as G
from . import plants
from . import roofs as R
from .buildings import (D, FY, SW, ROOM_BACKS, awning_drip, back_wall_life, bulb, blade_sign, chevrons,
                        plinth, row, shop, topiary_pot, upper)

# a few colours the kit did not have (existing surface prefixes, so Godot picks the right shader)
_m("stucco_decoteal", "#4aa39c", 0.86)
_m("fabric_burlap", "#b8996b", 0.95, double=True)
_m("plastic_kraft", "#b98d5c", 0.6)
_m("plastic_avocado", "#4b6b2e", 0.45)
_m("plastic_grape", "#6c3f86", 0.4)
_m("paint_ghostbrick", "#dcb39a", 0.92)      # old paint gone pink where the brick shows through


# --------------------------------------------------------------------------- #
# Ornament helpers (frame space: x along the face, y out of it, z up)
# --------------------------------------------------------------------------- #

def zigzag(b, a0, a1, zc, amp, t, n, mat, y0=-0.01, y1=0.03):
    """Chevron frieze: a zigzag strip of thickness t with n teeth, extruded out of the wall."""
    low, up = [], []
    for i in range(2 * n + 1):
        x = a0 + (a1 - a0) * i / (2 * n)
        s = amp if i % 2 == 0 else -amp
        low.append((x, zc + s - t / 2))
        up.append((x, zc + s + t / 2))
    return b.ext(low + list(reversed(up)), y0, y1, mat, axis="Y", bevel=0)


def sunburst(b, a, z, r, n, mat, r0=0.14, y0=-0.01, y1=0.035, spread=0.34):
    """Half sunburst fanning up from (a, z): n tapered rays and a half disc hub."""
    for k in range(n):
        ang = math.pi * (k + 0.5) / n
        da = math.pi / n * spread
        rr = r * (1.0 if k % 2 == 0 else 0.78)
        pts = [(a + math.cos(ang - da) * r0, z + math.sin(ang - da) * r0),
               (a + math.cos(ang - da * 0.45) * rr, z + math.sin(ang - da * 0.45) * rr),
               (a + math.cos(ang + da * 0.45) * rr, z + math.sin(ang + da * 0.45) * rr),
               (a + math.cos(ang + da) * r0, z + math.sin(ang + da) * r0)]
        b.ext(pts, y0, y1, mat, axis="Y", bevel=0)
    hub = [(a + math.cos(math.pi * k / 8) * r0 * 1.1, z + math.sin(math.pi * k / 8) * r0 * 1.1) for k in range(9)]
    b.ext(hub, y0, y1 + 0.01, mat, axis="Y", bevel=0)


def a_frame(b, x, y, z, lines, board="lacquer_black", frame="wood_dark", rot=0.0, ink="paint_white"):
    """Chalkboard sandwich sign on the sidewalk, lettered on the street side."""
    with b.at((x, y, z), rz=rot):
        for s in (1, -1):
            with b.at((0, s * 0.12, 0), rx=s * 0.125):
                b.box((0.62, 0.035, 0.95), (0, 0, 0.5), frame, bevel=0.01, seg=1)
                b.box((0.52, 0.02, 0.8), (0, s * 0.012, 0.52), board, bevel=0)
                if s > 0:
                    for i, line in enumerate(lines):
                        F.text(b, line, 0.085, 0.0, ink, at=(0, 0.024, 0.78 - i * 0.16))


def crescent(b, a, z, r, mat, cover, y=0.0):
    """A crescent moon: a disc partly covered by a disc in the background colour."""
    b.cyl(r, 0.03, (a, y, z), mat, n=16, axis="Y", bevel=0)
    b.cyl(r * 0.86, 0.03, (a + r * 0.38, y + 0.012, z + r * 0.2), cover, n=16, axis="Y", bevel=0)


def pendant_bulb(b, x, y, z, drop=0.55):
    b.cyl(0.006, drop, (x, y, z - drop), "rubber_black", n=3, bevel=0, cap=False)
    b.octa((x, y, z - drop - 0.05), 0.05, "neon_bulb")


def lattice(b, x0, x1, z0, z1, pitch, mat, y0=0.0, depth=0.16, bar=0.06):
    """Mid-century breeze-block screen as a diamond lattice: two families of diagonal bars clipped to the
    rectangle (the second family stands 1 cm proud so the crossings never share a plane)."""
    step = pitch * math.sqrt(2.0)
    for fam, sgn in enumerate((1, -1)):
        c = x0 - (z1 - z0) - step if sgn > 0 else x0
        cmax = x1 if sgn > 0 else x1 + (z1 - z0) + step
        yy = y0 + depth / 2 + fam * 0.01
        while c <= cmax:
            if sgn > 0:
                za, zb = max(z0, z0 + (x0 - c)), min(z1, z0 + (x1 - c))
            else:
                za, zb = max(z0, z0 + (c - x1)), min(z1, z0 + (c - x0))
            if zb - za > 0.05:
                xa, xb = c + sgn * (za - z0), c + sgn * (zb - z0)
                L = math.hypot(xb - xa, zb - za)
                b.box((L, depth, bar), ((xa + xb) / 2, yy, (za + zb) / 2), mat, bevel=0, rot=(0, -sgn * math.pi / 4, 0))
            c += step
    # frame round the screen
    fw = 0.16
    b.span(x0 - fw, x1 + fw, y0 - 0.01, y0 + depth + 0.04, z0 - fw, z0, mat, bevel=0.02, seg=1)
    b.span(x0 - fw, x1 + fw, y0 - 0.01, y0 + depth + 0.04, z1, z1 + fw, mat, bevel=0.02, seg=1)
    for x in (x0 - fw, x1):
        b.span(x, x + fw, y0 - 0.01, y0 + depth + 0.04, z0, z1, mat, bevel=0.02, seg=1, sub=(0, 0, 3.0))


def arch_header(b, a0, a1, z1, mat, rise=0.22, band=0.24, key="concrete_coping"):
    """Segmental brick arch over a flat-topped window, with a stone keystone (frame space)."""
    ac = (a0 + a1) / 2
    half = (a1 - a0) / 2 + 0.1
    rad = (half ** 2 + rise ** 2) / (2 * rise)
    cz = z1 + 0.02 + rise - rad
    th = math.asin(min(1.0, half / rad))
    pts = [(ac + rad * math.sin(-th + 2 * th * k / 8), 0.0, cz + rad * math.cos(-th + 2 * th * k / 8)) for k in range(9)]
    b.sweep([(0.0, -0.02), (band, -0.02), (band, 0.05), (0.0, 0.05)], pts, mat, up=(0, 1, 0))
    b.box((0.2, 0.09, band + 0.08), (ac, 0.03, z1 + 0.02 + rise + band / 2), key, bevel=0, taper=(1.3, 1.0))


def ghost(b, face, W, H, words, seed, neighbour=7.5, a=None, wall=None, base="paint_ghost"):
    """Faded painted advertisement high on a party wall (above a typical neighbour), in sans letters sized
    to fit the panel (cheaper than facade3's serif ghost signs)."""
    r = rng(seed)
    L = D if face in ("left", "right") else W
    gh = min(H - neighbour - 1.0, 3.2)
    if gh < 1.0:
        return
    w = L * 0.66
    a = r.uniform(-0.6, 0.6) if a is None else a
    z = neighbour + 0.6 + gh / 2
    with F.face_frame(b, face, W, D):
        b.box((w, 0.008, gh), (a, 0.004, z), base, bevel=0, sub=(1.2, 0, 1.0))
        b.box((w, 0.01, gh * 0.14), (a, 0.006, z + gh * 0.37), "paint_ghostblue", bevel=0)
        b.box((w, 0.01, gh * 0.05), (a, 0.006, z - gh * 0.42), "paint_ghostblue", bevel=0)
        lines = words.split("\n")
        for i, line in enumerate(lines):
            size = min(gh * (0.27 if i == 0 else 0.12), w * 0.92 / (max(1, len(line)) * 0.64))
            F.text(b, line, size, 0.0, "paint_ghostred", at=(a, 0.011, z + gh * 0.07 - i * gh * 0.3),
                   font=F.FONT_SANS)
        if wall:
            # paint flaked off down to the wall: bites out of the edges and a corner
            bites = [(a - w / 2, z + gh * r.uniform(-0.3, 0.3)), (a + w / 2, z + gh * r.uniform(-0.3, 0.3)),
                     (a + w * r.uniform(-0.4, -0.1), z + gh / 2), (a + w * r.uniform(0.1, 0.4), z - gh / 2),
                     (a + w / 2, z + gh / 2), (a + w * r.uniform(-0.3, 0.3), z - gh / 2)]
            for k, (cx, cz) in enumerate(bites):
                rx, rz = r.uniform(0.35, 0.8), r.uniform(0.2, 0.45)
                pts = []
                for j in range(9):
                    ang = 2 * math.pi * j / 9
                    rr = r.uniform(0.6, 1.0)
                    px = min(a + w / 2, max(a - w / 2, cx + math.cos(ang) * rx * rr))
                    pz = min(z + gh / 2, max(z - gh / 2, cz + math.sin(ang) * rz * rr))
                    pts.append((px, pz))
                b.decal(b.ext(pts, 0.004, 0.0125, wall, axis="Y", bevel=0))


# --------------------------------------------------------------------------- #
# Windows and doors
# --------------------------------------------------------------------------- #

def lean_window(b, op, seed, trim, frame="lacquer_white", mullions="cross", life=None, curtain=None, sill=True):
    """An upper window at a third of facade3.window's cost: frame, mullions, a glass_window pane, one sill,
    flat curtains or a blind behind the glass, a glowing lamp in some rooms."""
    r = rng(seed)
    life = r.random() if life is None else life
    a0, a1, z0, z1, rd = op.a0, op.a1, op.z0, op.z1, op.depth
    w, h = a1 - a0, z1 - z0
    ac = (a0 + a1) / 2
    fd0, fd1 = -rd + 0.015, -rd + 0.075
    fw = 0.055
    b.span(a0, a1, fd0, fd1, z0, z0 + fw, frame, bevel=0)
    b.span(a0, a1, fd0, fd1, z1 - fw, z1, frame, bevel=0)
    b.span(a0, a0 + fw, fd0, fd1, z0, z1, frame, bevel=0)
    b.span(a1 - fw, a1, fd0, fd1, z0, z1, frame, bevel=0)
    zt = z0 + h * 0.62
    if mullions in ("cross", "vertical"):
        b.span(ac - 0.022, ac + 0.022, fd0 + 0.01, fd1 - 0.01, z0, z1, frame, bevel=0)
    if mullions in ("cross", "transom"):
        b.span(a0, a1, fd0 + 0.01, fd1 - 0.01, zt - 0.022, zt + 0.022, frame, bevel=0)
    if mullions == "grid":
        for k in (1, 2, 3):
            zz = z0 + h * k / 4
            b.span(a0, a1, fd0 + 0.01, fd1 - 0.01, zz - 0.016, zz + 0.016, frame, bevel=0)
        b.span(ac - 0.016, ac + 0.016, fd0 + 0.01, fd1 - 0.01, z0, z1, frame, bevel=0)
    b.pane(a0 + fw, a1 - fw, z0 + fw, z1 - fw, -rd + 0.05, "glass_window")
    if sill:
        b.span(a0 - 0.1, a1 + 0.1, -0.06, 0.11, z0 - 0.1, z0 + 0.005, trim, bevel=0.02, seg=1)
    cz = -rd - 0.05
    if life < 0.55 or curtain:
        cm = curtain or r.choice(("fabric_curtain", "fabric_curtain", "fabric_curtainred", "fabric_curtainblue",
                                  "fabric_white", "fabric_pink"))
        cw = w * r.uniform(0.22, 0.3)
        for sx, xa in ((1, a0 + fw), (-1, a1 - fw)):
            xb = xa + sx * cw
            b.sheet(lambda u, v, xa=xa, xb=xb: Vector((xa + (xb - xa) * u, cz + 0.02 * math.sin(u * 9.0),
                                                       z0 + 0.03 + (h - 0.07) * v)), 3, 1, cm)
    elif life < 0.8:
        bh = (h - 2 * fw) * r.uniform(0.3, 0.6)
        b.span(a0 + fw, a1 - fw, cz - 0.004, cz + 0.004, z1 - fw - bh, z1 - fw, "fabric_blind", bevel=0)
    deep = op.opts.get("deep", 0.0)
    if deep > 0.3 and 0.3 < life < 0.75:
        lx = a0 + w * r.choice((0.25, 0.75))
        b.lathe([(0.08, 0.0), (0.14, -0.2), (0.0, -0.2)], (lx, -rd - deep * 0.6, z0 + 0.45), "neon_bulb", n=6,
                close_top=True, close_bottom=False)
        b.cyl(0.02, 0.3, (lx, -rd - deep * 0.6, z0), "brass_aged", n=4, bevel=0)



def steel_window(b, op, seed, cols=4, rows=4, frame="lacquer_black", sill="concrete_coping", arch="brick_red",
                 open_cell=None, life=None):
    """Industrial steel window: a grid of small panes, one hopper tilted open, a concrete sill, a brick arch,
    and a loft behind (Edison bulbs, a fig tree, a bookcase, a half-drawn blind)."""
    r = rng(seed)
    life = r.random() if life is None else life
    a0, a1, z0, z1, rd = op.a0, op.a1, op.z0, op.z1, op.depth
    w, h = a1 - a0, z1 - z0
    ac = (a0 + a1) / 2
    fd0, fd1 = -rd + 0.02, -rd + 0.075
    ym = -rd + 0.045
    fw = 0.065
    b.span(a0, a1, fd0, fd1, z0, z0 + fw, frame, bevel=0)
    b.span(a0, a1, fd0, fd1, z1 - fw, z1, frame, bevel=0)
    b.span(a0, a0 + fw, fd0, fd1, z0, z1, frame, bevel=0)
    b.span(a1 - fw, a1, fd0, fd1, z0, z1, frame, bevel=0)
    for i in range(1, cols):
        x = a0 + w * i / cols
        b.span(x - 0.02, x + 0.02, fd0 + 0.005, fd1 - 0.005, z0, z1, frame, bevel=0)
    for j in range(1, rows):
        zz = z0 + h * j / rows
        b.span(a0, a1, fd0 + 0.005, fd1 - 0.005, zz - 0.02, zz + 0.02, frame, bevel=0)
    # panes: one big quad with the open hopper cell left out
    if open_cell is None:
        open_cell = (r.randrange(cols), rows - 2) if life > 0.55 else None
    if open_cell:
        ci, rj = open_cell
        cx0, cx1 = a0 + w * ci / cols, a0 + w * (ci + 1) / cols
        cz0, cz1 = z0 + h * rj / rows, z0 + h * (rj + 1) / rows
        b.pane(a0 + fw, a1 - fw, cz1, z1 - fw, ym, "glass_window")
        b.pane(a0 + fw, a1 - fw, z0 + fw, cz0, ym, "glass_window")
        if cx0 > a0 + 0.1:
            b.pane(a0 + fw, cx0, cz0, cz1, ym, "glass_window")
        if cx1 < a1 - 0.1:
            b.pane(cx1, a1 - fw, cz0, cz1, ym, "glass_window")
        with b.at(((cx0 + cx1) / 2, ym + 0.01, cz1 - 0.02), rx=0.3):
            cw, chh = cx1 - cx0 - 0.04, cz1 - cz0 - 0.04
            b.span(-cw / 2, cw / 2, -0.015, 0.015, -chh, -chh + 0.035, frame, bevel=0)
            b.span(-cw / 2, cw / 2, -0.015, 0.015, -0.035, 0.0, frame, bevel=0)
            for sx in (-1, 1):
                b.span(sx * cw / 2 - 0.0175, sx * cw / 2 + 0.0175, -0.015, 0.015, -chh, 0.0, frame, bevel=0)
            b.pane(-cw / 2, cw / 2, -chh, 0.0, 0.0, "glass_window")
    else:
        b.pane(a0 + fw, a1 - fw, z0 + fw, z1 - fw, ym, "glass_window")
    b.span(a0 - 0.12, a1 + 0.12, -0.06, 0.1, z0 - 0.14, z0 + 0.004, sill, bevel=0.02, seg=1)
    if arch:
        arch_header(b, a0, a1, z1, arch)
    # the loft behind
    deep = op.opts.get("deep", 0.0)
    if deep > 0.3:
        yr = -rd - deep * 0.5
        if life < 0.45:
            for k in range(2):
                pendant_bulb(b, a0 + w * (0.3 + 0.4 * k), yr, z1 + 0.25, drop=0.45 + 0.15 * k)
        if 0.3 < life < 0.75:
            px = a0 + w * r.choice((0.2, 0.8))
            b.cyl(0.16, 0.32, (px, -rd - 0.35, z0 - 0.55), "brick_terracotta", n=8, r2=0.19, bevel=0)
            b.cyl(0.02, 0.6, (px, -rd - 0.35, z0 - 0.25), "bark_brown", n=4, bevel=0)
            vs = b.blob((px, -rd - 0.35, z0 + 0.55), 0.38, "foliage_shrub", seed=f"{seed}fig", subdiv=0, amp=0.3,
                        freq=2.4, scale=(1.0, 0.8, 1.25))
            b.sway(vs, lambda co: 0.2)
        if life > 0.6:
            bx = a0 + w * (0.25 if life > 0.8 else 0.7)
            b.span(bx - 0.5, bx + 0.5, -rd - deep + 0.02, -rd - deep + 0.32, z0 - 0.7, z0 + 1.2, "wood_dark", bevel=0)
            cols_ = ("plastic_red", "plastic_navy", "plastic_mustard", "plastic_teal", "plastic_cream")
            for k in range(3):
                b.span(bx - 0.45, bx + 0.45, -rd - deep + 0.33, -rd - deep + 0.34, z0 - 0.3 + k * 0.5,
                       z0 - 0.05 + k * 0.5, cols_[(k + int(life * 10)) % 5], bevel=0)
        if 0.15 < life < 0.35 or life > 0.9:
            bh = h * r.uniform(0.2, 0.45)
            b.span(a0 + fw, a1 - fw, -rd - 0.02, -rd - 0.01, z1 - fw - bh, z1 - fw, "fabric_blind", bevel=0)


def fire_escape_lean(b, a0, a1, levels, seed, mat="metal_black", dep=1.05):
    """Street-side fire escape (frame space) like buildings.fire_escape_front, with sparser slats and
    balusters: slatted landings, railings, switchback stairs, a drop ladder, a pot and a chair."""
    for i, z in enumerate(levels):
        b.span(a0, a1, 0.05, dep, z - 0.05, z, mat, bevel=0)
        for k in range(int((a1 - a0) / 0.4)):
            b.box((0.03, dep - 0.1, 0.012), (a0 + 0.15 + k * 0.4, dep / 2 + 0.02, z + 0.005), mat, bevel=0)
        rail = [(a0, 0.05, z + 1.0), (a0, dep, z + 1.0), (a1, dep, z + 1.0), (a1, 0.05, z + 1.0)]
        b.tube(rail, 0.02, mat, sides=4)
        b.tube([(p[0], p[1], z + 0.5) for p in rail], 0.012, mat, sides=3)
        nb = int((a1 - a0) / 0.2)
        for k in range(nb + 1):
            b.cyl(0.009, 1.0, (a0 + k * (a1 - a0) / nb, dep, z), mat, n=3, bevel=0, cap=False)
        for x in (a0, a1):
            b.cyl(0.009, 1.0, (x, dep * 0.5, z), mat, n=3, bevel=0, cap=False)
            b.tube([(x, 0.05, z - 0.55), (x, dep - 0.05, z - 0.05)], 0.02, mat, sides=4)
        if i > 0:
            zb = levels[i - 1]
            xs, xe = (a1 - 0.3, a0 + 0.8) if i % 2 else (a0 + 0.3, a1 - 0.8)
            for sy in (0.25, 0.75):
                b.tube([(xs, sy, zb + 0.02), (xe, sy, z - 0.02)], 0.02, mat, sides=3)
            n = int(abs(z - zb) / 0.28)
            for k in range(1, n):
                t = k / n
                b.box((0.2, 0.52, 0.02), (xs + (xe - xs) * t, 0.5, zb + (z - zb) * t), mat, bevel=0)
    b.cyl(0.12, 0.22, (a0 + 0.3, 0.6, levels[1]), "brick_terracotta", n=8, r2=0.14, bevel=0)
    plants.puff_bush(b, (a0 + 0.3, 0.6, levels[1] + 0.2), 0.18, 0.3, seed + "pot", greens="shrub",
                     flowers="foliage_flowerred", n=2, subdiv=0)
    G.bistro_chair(b, a1 - 0.4, 0.55, levels[2], rot=0.4)
    z = levels[0]
    for sx in (a1 - 0.6, a1 - 0.25):
        b.cyl(0.015, 1.8, (sx, dep - 0.08, z - 1.8), mat, n=4, bevel=0)
    for k in range(7):
        b.box((0.37, 0.025, 0.025), (a1 - 0.425, dep - 0.08, z - 1.7 + k * 0.27), mat, bevel=0)


def ribbon_window(b, op, seed, pitch=1.18, frame="metal_galv"):
    """1960s ribbon glazing: thin aluminium mullions, a hopper rail, one long pane, venetian blinds at odd
    heights, and the office behind (fluorescent strips, desks, filing cabinets, a plant)."""
    r = rng(seed)
    a0, a1, z0, z1, rd = op.a0, op.a1, op.z0, op.z1, op.depth
    w = a1 - a0
    fd0, fd1 = -rd + 0.01, -rd + 0.07
    ym = -rd + 0.04
    b.span(a0, a1, fd0, fd1, z0, z0 + 0.07, frame, bevel=0)
    b.span(a0, a1, fd0, fd1, z1 - 0.07, z1, frame, bevel=0)
    zr = z1 - 0.5
    b.span(a0, a1, fd0 + 0.005, fd1 - 0.005, zr - 0.025, zr + 0.025, frame, bevel=0)
    n = max(1, int(round(w / pitch)))
    for k in range(n + 1):
        x = a0 + w * k / n
        b.span(x - 0.03, x + 0.03, fd0, fd1 + 0.02, z0, z1, frame, bevel=0)
    b.pane(a0 + 0.03, a1 - 0.03, z0 + 0.07, z1 - 0.07, ym, "glass_window")
    deep = op.opts.get("deep", 1.2)
    yb = -rd - deep
    for k in range(n):
        xa, xb = a0 + w * k / n + 0.035, a0 + w * (k + 1) / n - 0.035
        t = r.random()
        if t < 0.78:
            bh = (z1 - z0 - 0.14) * (r.choice((0.15, 0.3, 0.3, 0.5, 0.7, 0.95)))
            b.span(xa, xb, -rd - 0.025, -rd - 0.015, z1 - 0.07 - bh, z1 - 0.07, "fabric_blind", bevel=0)
            b.span(xa, xb, -rd - 0.03, -rd - 0.01, z1 - 0.07 - bh - 0.02, z1 - 0.07 - bh, "metal_white", bevel=0)
    # the office behind: strip lights, desks, cabinets, plants
    # (the room's floor is at the sill: furniture tops poke up through it)
    yr = -rd - deep * 0.5
    for k in range(int(w / 2.4)):
        x = a0 + 1.2 + k * 2.4
        b.span(x - 0.6, x + 0.6, yr - 0.08, yr + 0.08, z1 - 0.02, z1 + 0.0, "neon_white", bevel=0)
    for k in range(n // 2):
        x = a0 + w * (2 * k + 0.5 + r.uniform(0, 1)) / n
        kind = r.random()
        if kind < 0.5:
            b.span(x - 0.55, x + 0.55, yr - 0.3, yr + 0.3, z0, z0 + 0.04, "wood_cherry", bevel=0)
            b.box((0.36, 0.3, 0.16), (x - 0.2, yr, z0 + 0.12), r.choice(("plastic_lightgrey", "plastic_cream")),
                  bevel=0)
            b.box((0.5, 0.04, 0.55), (x, yr - 0.45, z0 + 0.25), "fabric_navy", bevel=0)
        elif kind < 0.75:
            b.span(x - 0.25, x + 0.25, yb + 0.02, yb + 0.6, z0, z0 + 0.45, r.choice(("metal_beige", "metal_galv")),
                   bevel=0)
        else:
            vs = b.blob((x, yb + 0.4, z0 + 0.5), 0.32, "foliage_shrub", seed=f"{seed}p{k}", subdiv=0, amp=0.3,
                        scale=(1.0, 0.9, 1.4))
            b.sway(vs, lambda co: 0.2)


def rollup_door(b, a0, a1, z1, z_open, mat="metal_galv", hood="lacquer_green", y=0.0):
    """Roll-up shutter mounted on the face over an opening, raised to z_open; its hood sits above z1."""
    b.span(a0 + 0.02, a1 - 0.02, y + 0.03, y + 0.06, z_open, z1, mat, bevel=0)
    n = max(2, int((z1 - z_open) / 0.11))
    for k in range(n):
        zz = z_open + 0.06 + k * (z1 - z_open - 0.06) / n
        b.span(a0 + 0.02, a1 - 0.02, y + 0.055, y + 0.07, zz, zz + 0.02, "metal_galvdark", bevel=0)
    b.span(a0 + 0.02, a1 - 0.02, y + 0.02, y + 0.09, z_open - 0.06, z_open, "metal_dark", bevel=0)
    for x in (a0 + 0.6, a1 - 0.6):
        b.box((0.16, 0.05, 0.03), (x, y + 0.11, z_open - 0.05), "metal_dark", bevel=0)
    for x in (a0 - 0.05, a1 + 0.05):
        b.span(x - 0.07, x + 0.07, y - 0.01, y + 0.1, SW, z1, "metal_galvdark", bevel=0)
    b.span(a0 - 0.14, a1 + 0.14, y - 0.01, y + 0.42, z1, z1 + 0.36, hood, bevel=0.03, seg=1)


def fin_row(b, x0, x1, n, z0, z1, mat, depth=0.7, t=0.07, yaw=0.38):
    """Brise-soleil: n angled vertical fins standing out of the face."""
    for k in range(n):
        x = x0 + (x1 - x0) * k / max(1, n - 1)
        b.box((t, depth, z1 - z0), (x, depth / 2 + 0.02, (z0 + z1) / 2), mat, bevel=0.012, seg=1, rot=(0, 0, yaw),
              sub=(0, 0, 3.6))


# --------------------------------------------------------------------------- #
# Interiors (frame space: the room spans y0 .. y0 - depth, floor at z0, x from a0 to a1)
# --------------------------------------------------------------------------- #

def bakery_interior():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        G.checker_floor(b, a0 + 0.02, a1 - 0.02, y0, yb + 0.02, z0, mats=("glaze_white", "glaze_pink"), tile=0.5)
        cy = yb + 1.05
        b.span(a0 + 0.3, a1 - 0.35, cy - 0.3, cy + 0.3, z0, z0 + 0.95, "lacquer_pink", bevel=0.02, seg=1)
        for k in range(int((w - 0.7) / 0.55)):
            b.span(a0 + 0.42 + k * 0.55, a0 + 0.82 + k * 0.55, cy + 0.29, cy + 0.32, z0 + 0.15, z0 + 0.8, "lacquer_cream",
                   bevel=0)
        b.span(a0 + 0.25, a1 - 0.3, cy - 0.33, cy + 0.34, z0 + 0.95, z0 + 1.0, "marble_white", bevel=0.01, seg=1)
        cx1 = a1 - 1.5
        b.span(a0 + 0.4, cx1, cy - 0.2, cy + 0.28, z0 + 1.0, z0 + 1.42, "glass_shop", bevel=0)
        cols = ("plastic_pink", "plastic_cream", "plastic_brown", "plastic_yellow", "plastic_white")
        for k in range(int((cx1 - a0 - 0.6) / 0.36)):
            x = a0 + 0.62 + k * 0.36
            b.cyl(0.13, 0.15, (x, cy + 0.04, z0 + 1.0), cols[k % 5], n=8, bevel=0)
            b.octa((x, cy + 0.04, z0 + 1.17), 0.03, "plastic_red")
        # a tiered cake on a stand at the end of the counter, and the till
        b.cyl(0.03, 0.12, (a1 - 1.0, cy, z0 + 1.0), "chrome_bright", n=6, bevel=0)
        for k, (rr, hh) in enumerate(((0.22, 0.14), (0.16, 0.13), (0.1, 0.12))):
            zz = z0 + 1.12 + sum((0.14, 0.13, 0.12)[:k])
            b.cyl(rr, hh, (a1 - 1.0, cy, zz), ("plastic_white", "plastic_pink", "plastic_white")[k], n=12, bevel=0.015,
                  seg=1)
        b.box((0.32, 0.28, 0.2), (a1 - 0.6, cy, z0 + 1.1), "lacquer_mint", bevel=0.02, seg=1)
        # back wall: bread shelves, a menu, a mirror-pink wall clock
        for row_ in range(2):
            zz = z0 + 1.1 + row_ * 0.5
            b.span(a0 + 0.3, a1 - 0.3, yb + 0.02, yb + 0.36, zz, zz + 0.03, "wood_light", bevel=0)
            for k in range(int((w - 0.8) / 0.36)):
                b.ellipsoid(0.12, (a0 + 0.55 + k * 0.36, yb + 0.19, zz + 0.09), ("wood_light", "plastic_kraft")[(k + row_) % 2],
                            scale=(1.3, 0.75, 0.6), n=5, rings=3)
        G.menu_board(b, a0 + w * 0.5, z0 + 2.65, w=1.3, h=0.55, y=yb + 0.01, title="BAKED TODAY", lines=3)
        b.cyl(0.22, 0.04, (a1 - 0.7, yb + 0.02, z0 + 2.65), "glaze_pink", n=14, axis="Y", bevel=0)
        b.box((0.02, 0.01, 0.16), (a1 - 0.7, yb + 0.07, z0 + 2.7), "metal_black", bevel=0)
        # a little table in the window
        x = a0 + 0.9
        b.cyl(0.3, 0.03, (x, y0 - 0.7, z0 + 0.74), "marble_white", n=12, bevel=0)
        b.cyl(0.025, 0.72, (x, y0 - 0.7, z0), "lacquer_pink", n=6, bevel=0)
        for sx in (-1, 1):
            b.cyl(0.17, 0.04, (x + sx * 0.48, y0 - 0.7, z0 + 0.45), "lacquer_pink", n=10, bevel=0)
            b.cyl(0.015, 0.45, (x + sx * 0.48, y0 - 0.7, z0), "chrome_bright", n=4, bevel=0)
        for k in range(2):
            G.pendant(b, a0 + w * (k + 0.5) / 2, y0 - depth * 0.45, z0 + h, drop=0.6, shade="glaze_pink")
    return fn


def lounge_interior():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        b.decal(b.span(a0 + 0.02, a1 - 0.02, yb + 0.02, y0, z0, z0 + 0.004, "wood_cherry", bevel=0))
        b.decal(b.span(a0 + 0.5, a1 - 0.5, y0 - depth * 0.8, y0 - 0.3, z0 + 0.004, z0 + 0.008, "fabric_burgundy",
                       bevel=0))
        # back bar: mirror, brass shelves, bottles that glow a little at night
        b.span(a0 + 0.3, a1 - 0.3, yb + 0.01, yb + 0.03, z0 + 1.15, z0 + 2.7, "mirror", bevel=0)
        bott = ("glaze_green", "glaze_yellow", "glaze_red", "glaze_white", "glaze_teal", "glaze_black")
        for k, zz in enumerate((z0 + 1.45, z0 + 2.0)):
            b.span(a0 + 0.3, a1 - 0.3, yb + 0.03, yb + 0.26, zz, zz + 0.025, "brass_polished", bevel=0)
            for i in range(int((w - 0.8) / 0.22)):
                hh = 0.24 + 0.06 * ((i * 5 + k) % 3)
                b.cyl(0.04, hh, (a0 + 0.5 + i * 0.22, yb + 0.15, zz + 0.025), bott[(i + k * 2) % 6], n=4, bevel=0)
        F.text(b, "JAZZ", 0.32, 0.0, "neon_teal", at=(a0 + w * 0.5, yb + 0.04, z0 + 2.95), font=F.FONT_SANS)
        # the bar: burgundy front, brass foot rail, black marble top, stools
        cy = yb + 1.15
        b.span(a0 + 0.4, a1 - 0.6, cy - 0.28, cy + 0.28, z0, z0 + 1.05, "lacquer_burgundy", bevel=0.03, seg=1)
        b.span(a0 + 0.35, a1 - 0.55, cy - 0.32, cy + 0.34, z0 + 1.05, z0 + 1.1, "marble_black", bevel=0.01, seg=1)
        b.tube([(a0 + 0.45, cy + 0.42, z0 + 0.2), (a1 - 0.65, cy + 0.42, z0 + 0.2)], 0.025, "brass_polished", sides=6)
        for i in range(int((w - 1.2) / 0.85)):
            x = a0 + 0.8 + i * 0.85
            b.cyl(0.025, 0.72, (x, cy + 0.72, z0), "brass_polished", n=4, bevel=0)
            b.cyl(0.19, 0.1, (x, cy + 0.72, z0 + 0.72), "leather_red", n=8, bevel=0)
            if i % 2 == 0:
                b.cyl(0.035, 0.14, (x, cy, z0 + 1.1), "glass_shop", n=6, r2=0.05, bevel=0)
        # a curved banquette and little round tables with candles in the window
        for k, x in enumerate((a0 + 0.9, a1 - 0.9)):
            b.box((1.1, 0.5, 0.42), (x, y0 - 0.55, z0 + 0.21), "leather_red", bevel=0.08, seg=1)
            b.box((1.1, 0.16, 0.5), (x, y0 - 0.85, z0 + 0.65), "leather_red", bevel=0.06, seg=1)
            b.cyl(0.24, 0.03, (x, y0 - 0.25, z0 + 0.7), "brass_polished", n=10, bevel=0)
            b.cyl(0.02, 0.7, (x, y0 - 0.25, z0), "metal_black", n=4, bevel=0)
            b.octa((x, y0 - 0.25, z0 + 0.79), 0.035, "neon_bulb")
        # velvet drapes at the window edges and brass pendants
        for x0 in (a0 + 0.02, a1 - 0.42):
            b.sheet(lambda u, v, x0=x0: Vector((x0 + 0.4 * u, y0 - 0.12 + 0.03 * math.sin(u * 12), z0 + 0.05 + (h - 0.3) * v)),
                    5, 1, "fabric_burgundy")
        for k in range(2):
            G.pendant(b, a0 + w * (k + 0.5) / 2, y0 - depth * 0.5, z0 + h, drop=0.55, shade="brass_polished")
    return fn


def deco_lobby_interior():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        cx = (a0 + a1) / 2
        b.decal(b.span(a0 + 0.02, a1 - 0.02, yb + 0.02, y0, z0, z0 + 0.004, "terrazzo_charcoal", bevel=0))
        b.decal(b.cyl(0.55, 0.004, (cx, y0 - depth * 0.5, z0 + 0.004), "terrazzo_cream", n=16, bevel=0))
        b.decal(b.cyl(0.3, 0.004, (cx, y0 - depth * 0.5, z0 + 0.008), "brass_polished", n=12, bevel=0))
        b.span(cx - 0.6, cx + 0.6, yb + 0.01, yb + 0.06, z0, z0 + 2.35, "gold_trim", bevel=0.01, seg=1)
        b.span(cx - 0.5, cx - 0.01, yb + 0.06, yb + 0.09, z0, z0 + 2.2, "brass_polished", bevel=0)
        b.span(cx + 0.01, cx + 0.5, yb + 0.06, yb + 0.09, z0, z0 + 2.2, "brass_polished", bevel=0)
        b.cyl(0.22, 0.03, (cx, yb + 0.06, z0 + 2.62), "gold_trim", n=12, axis="Y", bevel=0)
        b.box((0.02, 0.01, 0.2), (cx + 0.05, yb + 0.1, z0 + 2.66), "metal_black", bevel=0, rot=(0, 0.6, 0))
        G.pendant(b, cx, y0 - depth * 0.5, z0 + h, drop=0.45, shade="brass_polished")
    return fn


def coffee_bar_interior():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        b.decal(b.span(a0 + 0.02, a1 - 0.02, yb + 0.02, y0, z0, z0 + 0.004, "wood_floor", bevel=0))
        cy = yb + 0.85
        b.span(a0 + 0.3, a1 - 0.3, cy - 0.3, cy + 0.3, z0, z0 + 1.0, "wood_dark", bevel=0.02, seg=1)
        b.span(a0 + 0.25, a1 - 0.25, cy - 0.33, cy + 0.34, z0 + 1.0, z0 + 1.05, "concrete_light", bevel=0.01, seg=1)
        ex = a0 + w * 0.32
        b.span(ex - 0.38, ex + 0.38, cy - 0.2, cy + 0.2, z0 + 1.05, z0 + 1.5, "chrome_bright", bevel=0.03, seg=1)
        b.span(ex - 0.32, ex + 0.32, cy - 0.22, cy + 0.02, z0 + 1.5, z0 + 1.55, "lacquer_red", bevel=0.01, seg=1)
        for k in range(3):
            b.cyl(0.03, 0.12, (ex - 0.22 + k * 0.22, cy + 0.2, z0 + 1.22), "lacquer_black", n=6, axis="Y", bevel=0)
            b.cyl(0.04, 0.07, (ex - 0.22 + k * 0.22, cy - 0.1, z0 + 1.55), "glaze_white", n=6, bevel=0)
        gx = ex + 0.7
        b.span(gx - 0.1, gx + 0.1, cy - 0.12, cy + 0.12, z0 + 1.05, z0 + 1.4, "metal_black", bevel=0.02, seg=1)
        b.cyl(0.08, 0.2, (gx, cy, z0 + 1.4), "glass_shop", n=8, r2=0.12, bevel=0)
        b.cyl(0.2, 0.02, (a1 - 0.9, cy, z0 + 1.05), "wood_light", n=10, bevel=0)
        b.lathe([(0.17, 0.0), (0.16, 0.12), (0.1, 0.2), (0.0, 0.23)], (a1 - 0.9, cy, z0 + 1.07), "glass_shop", n=10,
                close_bottom=False)
        for k in range(4):
            b.ellipsoid(0.05, (a1 - 0.98 + (k % 2) * 0.12, cy - 0.04 + (k // 2) * 0.09, z0 + 1.1), "wood_light",
                        scale=(1.3, 1.0, 0.6), n=6, rings=3)
        # back wall: shelf of coffee bags, a big chalk menu
        G.menu_board(b, a0 + w * 0.36, z0 + 2.35, w=1.5, h=0.8, y=yb + 0.01, title="COFFEE", lines=5)
        for zz in (z0 + 1.55, z0 + 1.95):
            b.span(a1 - 1.6, a1 - 0.3, yb + 0.02, yb + 0.28, zz, zz + 0.03, "wood_light", bevel=0)
            for i in range(6):
                b.box((0.13, 0.08, 0.22), (a1 - 1.5 + i * 0.21, yb + 0.15, zz + 0.14),
                      ("plastic_kraft", "plastic_black", "plastic_kraft", "plastic_red")[i % 4], bevel=0)
        # a window ledge with stools
        b.span(a0 + 0.2, a1 - 1.7, y0 - 0.42, y0 - 0.12, z0 + 1.02, z0 + 1.07, "wood_light", bevel=0)
        for i in range(int((w - 2.0) / 0.7)):
            x = a0 + 0.6 + i * 0.7
            b.cyl(0.02, 0.72, (x, y0 - 0.75, z0), "metal_black", n=4, bevel=0)
            b.cyl(0.17, 0.05, (x, y0 - 0.75, z0 + 0.72), "wood_light", n=10, bevel=0)
        for k in range(3):
            pendant_bulb(b, a0 + w * (k + 0.5) / 3, y0 - depth * 0.45, z0 + h, drop=0.7 + 0.1 * (k % 2))
    return fn


def roastery_interior():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        cx = (a0 + a1) / 2
        # the roaster: red enamel drum on a black body, a hopper, the cooling tray, the stack to the roof
        rx, ry = cx - 0.5, yb + 1.5
        b.span(rx - 0.6, rx + 0.6, ry - 0.45, ry + 0.45, z0, z0 + 0.95, "metal_black", bevel=0.04, seg=1)
        b.cyl(0.5, 1.0, (rx - 0.5, ry, z0 + 1.42), "lacquer_red", n=14, axis="X", bevel=0.04, seg=1)
        b.cyl(0.44, 0.06, (rx + 0.5, ry, z0 + 1.42), "brass_polished", n=14, axis="X", bevel=0.01, seg=1)
        b.cyl(0.09, 0.08, (rx + 0.55, ry + 0.15, z0 + 1.5), "glass_shop", n=8, axis="X", bevel=0)
        b.cyl(0.07, 0.3, (rx - 0.05, ry, z0 + 1.88), "chrome_smoked", n=8, bevel=0)
        b.cyl(0.08, 0.45, (rx - 0.05, ry, z0 + 2.15), "chrome_bright", n=10, r2=0.34, bevel=0.01, seg=1)
        b.tube([(rx - 0.75, ry - 0.1, z0 + 1.7), (rx - 0.9, ry - 0.1, z0 + 2.2), (rx - 0.9, ry - 0.1, z0 + h)], 0.13,
               "metal_galv", sides=8)
        tx, ty = rx + 1.25, ry + 0.45
        b.cyl(0.62, 0.55, (tx, ty, z0), "metal_black", n=14, r2=0.5, bevel=0.02, seg=1)
        b.cyl(0.66, 0.16, (tx, ty, z0 + 0.55), "metal_galv", n=16, bevel=0.01, seg=1)
        b.cyl(0.6, 0.03, (tx, ty, z0 + 0.66), "plastic_brown", n=16, bevel=0)
        b.box((1.1, 0.05, 0.05), (tx, ty, z0 + 0.72), "metal_galvdark", bevel=0, rot=(0, 0, 0.5))
        b.cyl(0.05, 0.2, (tx, ty, z0 + 0.66), "metal_galvdark", n=6, bevel=0)
        # burlap sacks on pallets
        for p, (px, py) in enumerate(((a1 - 0.85, yb + 0.75), (a0 + 0.75, y0 - 1.1))):
            b.span(px - 0.6, px + 0.6, py - 0.5, py + 0.5, z0, z0 + 0.14, "wood_light", bevel=0)
            for k in range(5 if p == 0 else 3):
                sx = px + ((k % 2) - 0.5) * 0.55
                sy = py + ((k // 2 % 2) - 0.5) * 0.45
                sz = z0 + 0.3 + (k // 4) * 0.33
                vs = b.blob((sx, sy, sz), 0.3, "fabric_burlap", seed=f"sack{p}{k}", subdiv=1, amp=0.12, freq=2.0,
                            scale=(1.0, 0.72, 0.52))
                b.box((0.3, 0.005, 0.14), (sx, sy + 0.22, sz + 0.02), "paint_red" if k % 2 else "paint_green", bevel=0)
        # shelves of bags on a side, chalk menu, Edison bulbs
        for zz in (z0 + 0.9, z0 + 1.4, z0 + 1.9):
            b.span(a0 + 0.2, a0 + 1.5, yb + 0.02, yb + 0.35, zz, zz + 0.03, "wood_dark", bevel=0)
            for i in range(5):
                b.box((0.14, 0.09, 0.24), (a0 + 0.35 + i * 0.25, yb + 0.18, zz + 0.15),
                      ("plastic_kraft", "plastic_kraft", "plastic_black", "plastic_teal")[(i + int(zz * 2)) % 4], bevel=0)
        b.box((1.2, 0.03, 0.7), (cx + 0.9, yb + 0.03, z0 + 2.4), "wood_dark", bevel=0)
        b.box((1.1, 0.01, 0.6), (cx + 0.9, yb + 0.05, z0 + 2.4), "lacquer_black", bevel=0)
        for k in range(4):
            b.box((0.7 - 0.12 * (k % 2), 0.005, 0.03), (cx + 0.8, yb + 0.056, z0 + 2.58 - k * 0.12), "paint_white",
                  bevel=0)
        for k in range(3):
            pendant_bulb(b, a0 + w * (k + 0.5) / 3, y0 - depth * 0.35, z0 + h, drop=0.8)
    return fn


def bank_interior():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        b.decal(b.span(a0 + 0.02, a1 - 0.02, yb + 0.02, y0, z0, z0 + 0.004, "terrazzo_cream", bevel=0))
        for k in range(1, int(w / 2.0)):
            b.decal(b.span(a0 + k * 2.0 - 0.012, a0 + k * 2.0 + 0.012, yb + 0.05, y0 - 0.05, z0 + 0.004, z0 + 0.007,
                           "brass_polished", bevel=0))
        b.decal(b.span(a0 + 0.3, a1 - 0.3, y0 - 0.9, y0 - 0.85, z0 + 0.004, z0 + 0.008, "terrazzo_charcoal", bevel=0))
        # the teller line: walnut counter, marble top, glass screens on chrome posts
        cy = yb + 1.1
        t0, t1 = a0 + 0.8, a1 - 3.6
        b.span(t0, t1, cy - 0.3, cy + 0.3, z0, z0 + 1.08, "wood_cherry", bevel=0.02, seg=1)
        b.span(t0 - 0.05, t1 + 0.05, cy - 0.34, cy + 0.36, z0 + 1.08, z0 + 1.13, "marble_white", bevel=0.01, seg=1)
        nt = max(2, int((t1 - t0) / 1.6))
        for k in range(nt + 1):
            x = t0 + (t1 - t0) * k / nt
            b.cyl(0.025, 0.75, (x, cy, z0 + 1.13), "chrome_bright", n=6, bevel=0)
        b.span(t0, t1, cy - 0.01, cy + 0.0, z0 + 1.15, z0 + 1.85, "glass_shop", bevel=0)
        b.span(t0, t1, cy - 0.03, cy + 0.03, z0 + 1.85, z0 + 1.9, "chrome_bright", bevel=0)
        for k in range(nt):
            x = t0 + (t1 - t0) * (k + 0.5) / nt
            b.box((0.36, 0.02, 0.12), (x, cy + 0.04, z0 + 1.98), "lacquer_navy", bevel=0)
            F.text(b, f"TELLER {k + 1}", 0.055, 0.0, "paint_white", at=(x, cy + 0.052, z0 + 1.975))
        # the mural: a sunset over the bay (60s abstract), the clock, the vault door
        mx = (t0 + t1) / 2
        mz = z0 + 2.9
        b.span(t0, t1, yb + 0.01, yb + 0.03, mz - 0.75, mz + 0.75, "plastic_cream", bevel=0)
        b.cyl(0.62, 0.02, (mx + 0.8, yb + 0.03, mz + 0.05), "plastic_orange", n=20, axis="Y", bevel=0)
        b.cyl(0.4, 0.02, (mx + 0.8, yb + 0.045, mz + 0.05), "plastic_yellow", n=18, axis="Y", bevel=0)
        for k, m in enumerate(("glaze_teal", "plastic_navy", "glaze_sky")):
            with b.at((0, yb + 0.055 + k * 0.01, 0)):
                zigzag(b, t0 + 0.05, t1 - 0.05, mz - 0.25 - k * 0.17, 0.06, 0.07, int((t1 - t0) / 0.9), m, y0=0.0, y1=0.01)
        for k in range(4):
            b.span(mx - 2.4 + k * 0.35, mx - 2.28 + k * 0.35, yb + 0.03, yb + 0.05, mz - 0.1, mz + 0.45 + 0.12 * (k % 2),
                   ("plastic_pink", "plastic_mustard", "plastic_teal", "plastic_red")[k], bevel=0)
        kx, kz = a1 - 3.0, mz + 0.15
        b.cyl(0.4, 0.05, (kx, yb + 0.03, kz), "plastic_white", n=16, axis="Y", bevel=0)
        b.ring(0.4, 0.45, 0.0, 0.07, (kx, yb + 0.02, kz), "brass_polished", n=16, rot=(-math.pi / 2, 0, 0))
        b.box((0.03, 0.01, 0.28), (kx, yb + 0.085, kz + 0.1), "metal_black", bevel=0)
        b.box((0.2, 0.01, 0.03), (kx + 0.07, yb + 0.085, kz), "metal_black", bevel=0, rot=(0, 0.5, 0))
        vx = a1 - 1.6
        b.cyl(1.05, 0.12, (vx, yb + 0.02, z0 + 1.25), "brass_aged", n=24, axis="Y", bevel=0.03, seg=1)
        b.cyl(0.9, 0.12, (vx, yb + 0.1, z0 + 1.25), "chrome_smoked", n=24, axis="Y", bevel=0.02, seg=1)
        for k in range(6):
            ang = k * math.pi / 3
            b.tube([(vx, yb + 0.26, z0 + 1.25), (vx + math.cos(ang) * 0.38, yb + 0.26, z0 + 1.25 + math.sin(ang) * 0.38)],
                   0.025, "chrome_bright", sides=4)
        b.cyl(0.09, 0.1, (vx, yb + 0.22, z0 + 1.25), "chrome_bright", n=10, axis="Y", bevel=0)
        F.text(b, "VAULT", 0.12, 0.0, "brass_polished", at=(vx, yb + 0.03, z0 + 2.55))
        # lounge chairs, a low table, a rubber plant, the check desk, sputnik lamps
        for k, x in enumerate((a0 + 1.1, a0 + 2.6)):
            b.box((0.75, 0.7, 0.12), (x, y0 - 0.9, z0 + 0.38), "leather_black", bevel=0.05, seg=1)
            b.box((0.75, 0.14, 0.5), (x, y0 - 1.25, z0 + 0.65), "leather_black", bevel=0.05, seg=1, rot=(-0.25, 0, 0))
            for sx in (-1, 1):
                b.box((0.03, 0.6, 0.03), (x + sx * 0.3, y0 - 0.95, z0 + 0.15), "chrome_bright", bevel=0, rot=(0.4, 0, 0))
        b.cyl(0.4, 0.04, (a0 + 1.85, y0 - 0.7, z0 + 0.42), "wood_cherry", n=12, bevel=0)
        b.cyl(0.03, 0.42, (a0 + 1.85, y0 - 0.7, z0), "chrome_bright", n=5, bevel=0)
        b.cyl(0.28, 0.5, (a1 - 0.6, y0 - 0.7, z0), "glaze_white", n=10, r2=0.22, bevel=0.01, seg=1)
        vs = b.blob((a1 - 0.6, y0 - 0.7, z0 + 1.25), 0.45, "foliage_shrubdark", seed="bank_plant", subdiv=1, amp=0.35,
                    scale=(1.0, 0.9, 1.5))
        b.sway(vs, lambda co: 0.15)
        dx = a0 + w * 0.55
        b.span(dx - 0.9, dx + 0.9, y0 - 2.1, y0 - 1.6, z0, z0 + 1.0, "wood_cherry", bevel=0.02, seg=1)
        b.span(dx - 0.95, dx + 0.95, y0 - 2.13, y0 - 1.57, z0 + 1.0, z0 + 1.04, "marble_black", bevel=0.01, seg=1)
        b.cyl(0.02, 0.4, (dx, y0 - 1.85, z0 + 1.04), "brass_polished", n=5, bevel=0)
        b.cyl(0.14, 0.12, (dx, y0 - 1.85, z0 + 1.4), "brass_polished", n=10, r2=0.06, bevel=0)
        for k in range(3):
            x = a0 + w * (k + 0.5) / 3
            y = y0 - depth * 0.5
            b.cyl(0.006, 0.6, (x, y, z0 + h - 0.6), "brass_polished", n=3, bevel=0, cap=False)
            b.ellipsoid(0.12, (x, y, z0 + h - 0.72), "brass_polished", n=8, rings=5)
            for j in range(8):
                ang = j * math.pi / 4
                el = 0.5 if j % 2 else -0.4
                tip = (x + math.cos(ang) * 0.42 * math.cos(el), y + math.sin(ang) * 0.42 * math.cos(el),
                       z0 + h - 0.72 + 0.42 * math.sin(el))
                b.tube([(x, y, z0 + h - 0.72), tip], 0.008, "brass_polished", sides=3, cap=False)
                b.octa(tip, 0.04, "neon_bulb")
    return fn


def office_lobby_interior():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        G.checker_floor(b, a0 + 0.02, a1 - 0.02, y0, yb + 0.02, z0, mats=("marble_white", "marble_grey"), tile=0.8)
        for k, x in enumerate((a0 + w * 0.3, a0 + w * 0.7)):
            b.span(x - 0.6, x + 0.6, yb + 0.01, yb + 0.05, z0, z0 + 2.5, "brass_aged", bevel=0.01, seg=1)
            b.span(x - 0.5, x - 0.01, yb + 0.05, yb + 0.08, z0, z0 + 2.25, "chrome_smoked", bevel=0)
            b.span(x + 0.01, x + 0.5, yb + 0.05, yb + 0.08, z0, z0 + 2.25, "chrome_smoked", bevel=0)
            b.box((0.3, 0.02, 0.08), (x, yb + 0.07, z0 + 2.38), "neon_orange", bevel=0)
        b.span(a0 + 0.05, a0 + 0.07, y0 - depth * 0.75, y0 - depth * 0.2, z0 + 1.0, z0 + 2.2, "lacquer_black", bevel=0)
        b.span(a0 + 0.6, a0 + 1.9, y0 - 1.2, y0 - 0.7, z0, z0 + 1.05, "wood_cherry", bevel=0.02, seg=1)
        b.span(a0 + 0.55, a0 + 1.95, y0 - 1.23, y0 - 0.67, z0 + 1.05, z0 + 1.1, "marble_black", bevel=0.01, seg=1)
        b.cyl(0.24, 0.5, (a1 - 0.5, y0 - 0.6, z0), "glaze_black", n=10, bevel=0.01, seg=1)
        vs = b.blob((a1 - 0.5, y0 - 0.6, z0 + 1.05), 0.36, "foliage_shrub", seed="olb", subdiv=1, amp=0.3,
                    scale=(1.0, 0.9, 1.5))
        b.sway(vs, lambda co: 0.15)
        G.downlights(b, a0, a1, y0, depth, z0 + h, n=2)
    return fn


def grocery_interior():
    goods = ("plastic_red", "plastic_yellow", "plastic_orange", "plastic_green", "plastic_white", "plastic_blue",
             "plastic_cream", "plastic_kraft")

    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        G.checker_floor(b, a0 + 0.02, a1 - 0.02, y0, yb + 0.02, z0, mats=("glaze_white", "glaze_green"), tile=0.6)
        # back wall shelves (left two thirds) and glass-door coolers (right third)
        sx1 = a0 + w * 0.62
        for k, zz in enumerate((z0 + 0.5, z0 + 1.1, z0 + 1.7)):
            b.span(a0 + 0.2, sx1, yb + 0.02, yb + 0.42, zz, zz + 0.03, "wood_light", bevel=0)
            for i in range(int((sx1 - a0 - 0.4) / 0.24)):
                hh = 0.16 + 0.1 * ((i * 7 + k * 3) % 3) / 2
                b.box((0.19, 0.25, hh), (a0 + 0.33 + i * 0.24, yb + 0.22, zz + 0.03 + hh / 2), goods[(i + k * 3) % 8],
                      bevel=0)
        b.span(sx1 + 0.1, a1 - 0.2, yb + 0.02, yb + 0.7, z0, z0 + 2.2, "metal_white", bevel=0.02, seg=1)
        nd = max(2, int((a1 - 0.2 - sx1 - 0.1) / 0.75))
        for k in range(nd):
            x0 = sx1 + 0.1 + (a1 - 0.3 - sx1) * k / nd
            x1 = sx1 + 0.1 + (a1 - 0.3 - sx1) * (k + 1) / nd
            b.span(x0 + 0.04, x1 - 0.04, yb + 0.7, yb + 0.72, z0 + 0.15, z0 + 2.0, "window_shop", bevel=0)
            for zz in (z0 + 0.6, z0 + 1.3):
                for j in range(3):
                    b.cyl(0.04, 0.24, (x0 + 0.15 + j * (x1 - x0 - 0.3) / 2, yb + 0.62, zz), goods[(k + j + int(zz * 3)) % 8],
                          n=4, bevel=0)
            b.span(x0 + 0.04, x1 - 0.04, yb + 0.73, yb + 0.74, z0 + 0.15, z0 + 2.0, "glass_shop", bevel=0)
            b.box((0.03, 0.04, 0.5), (x1 - 0.12, yb + 0.76, z0 + 1.1), "chrome_bright", bevel=0)
        b.span(sx1 + 0.1, a1 - 0.2, yb + 0.68, yb + 0.76, z0 + 2.0, z0 + 2.2, "neon_white", bevel=0)
        F.text(b, "FRÍO", 0.16, 0.0, "neon_blue", at=((sx1 + a1) / 2, yb + 0.77, z0 + 2.4))
        # a gondola down the middle (the street side faces the windows)
        g0, g1 = a0 + 1.4, a0 + w * 0.5
        gy = y0 - depth * 0.55
        b.span(g0, g1, gy - 0.25, gy + 0.25, z0, z0 + 1.4, "metal_white", bevel=0.01, seg=1)
        for k, zz in enumerate((z0 + 0.6, z0 + 1.05)):
            for i in range(int((g1 - g0 - 0.2) / 0.22)):
                hh = 0.18 + 0.08 * ((i + k) % 2)
                b.box((0.17, 0.12, hh), (g0 + 0.2 + i * 0.22, gy + 0.32, zz + hh / 2), goods[(i * 3 + k) % 8], bevel=0)
            b.span(g0, g1, gy + 0.25, gy + 0.42, zz - 0.02, zz, "metal_white", bevel=0)
        # the counter by the door: till, candy rack, a jar of lollipops
        cx = a0 + w * 0.68
        b.span(cx - 0.8, cx + 0.8, y0 - 1.3, y0 - 0.8, z0, z0 + 1.0, "lacquer_green", bevel=0.02, seg=1)
        b.span(cx - 0.85, cx + 0.85, y0 - 1.33, y0 - 0.77, z0 + 1.0, z0 + 1.04, "wood_cherry", bevel=0.01, seg=1)
        b.box((0.36, 0.3, 0.24), (cx + 0.4, y0 - 1.05, z0 + 1.16), "metal_dark", bevel=0.02, seg=1)
        b.cyl(0.1, 0.22, (cx - 0.4, y0 - 1.05, z0 + 1.04), "glass_shop", n=8, bevel=0)
        for k in range(5):
            b.octa((cx - 0.4 + (k - 2) * 0.03, y0 - 1.05, z0 + 1.32 + (k % 2) * 0.04), 0.035,
                   ("plastic_red", "plastic_yellow", "plastic_pink", "plastic_green", "plastic_orange")[k])
        # piñatas hanging in the window
        for k, (px, col) in enumerate(((a0 + 1.6, ("plastic_pink", "plastic_yellow")),
                                       (a1 - 1.8, ("plastic_blue", "plastic_orange")))):
            pz = z0 + h - 0.75
            b.cyl(0.005, 0.5, (px, y0 - 0.45, pz + 0.25), "rubber_black", n=3, bevel=0, cap=False)
            b.ellipsoid(0.2, (px, y0 - 0.45, pz), col[0], n=8, rings=5)
            for j in range(5):
                ang = j * 2 * math.pi / 5 + 0.3
                b.cyl(0.07, 0.32, (px + math.cos(ang) * 0.12, y0 - 0.45, pz + math.sin(ang) * 0.12), col[1], n=5, r2=0.0,
                      bevel=0, rot=(0, math.pi / 2 - ang, 0))
        for k in range(max(2, int(w / 2.4))):
            G.pendant(b, a0 + w * (k + 0.5) / max(2, int(w / 2.4)), y0 - depth * 0.5, z0 + h, drop=0.45,
                      shade="glaze_white")
    return fn


# --------------------------------------------------------------------------- #
# Street and roof pieces
# --------------------------------------------------------------------------- #

FRUIT = (("plastic_orange", 0.055), ("plastic_red", 0.052), ("plastic_yellow", 0.048), ("plastic_green", 0.042),
         ("plastic_avocado", 0.05), ("plastic_red", 0.048), ("plastic_grape", 0.035), ("foliage_fern", 0.09),
         ("plastic_orange", 0.06), ("plastic_yellow", 0.05), ("plastic_cream", 0.05), ("plastic_green", 0.06))


def crate(b, x, y, z, w, d, fill, seed, tilt=-0.35, h=0.2, nf=3):
    """A wooden produce crate heaped with fruit (a lumpy mound and a few loose ones on top)."""
    r = rng(seed)
    mat, fr = fill
    with b.at((x, y, z), rx=tilt):
        b.box((w, d, h), (0, 0, h / 2), "wood_light", bevel=0.012, seg=1)
        b.box((w + 0.006, d + 0.006, 0.035), (0, 0, h * 0.55), "wood_dark", bevel=0)
        vs = b.blob((0, 0, h - 0.01), 0.2, mat, seed=f"{seed}m", subdiv=1, amp=0.18, freq=5.5,
                    scale=((w - 0.06) / 0.4, (d - 0.06) / 0.4, 0.42), flat_bottom=-0.02)
        if mat.startswith("foliage"):
            b.sway(vs, lambda co: 0.1)
        for k in range(nf):
            px = r.uniform(-w / 2 + 0.08, w / 2 - 0.08)
            py = r.uniform(-d / 2 + 0.08, d / 2 - 0.08)
            vs = b.blob((px, py, h + 0.06 + r.uniform(0, 0.02)), fr, mat, seed=f"{seed}{k}", subdiv=0, amp=0.12)
            if mat.startswith("foliage"):
                b.sway(vs, lambda co: 0.1)


def produce_stand(b, x0, x1, seed, z=SW, kinds=None):
    """Two-tier wooden stand along the facade (frame space), crates tipped toward the street."""
    r = rng(seed)
    w = x1 - x0
    n = max(2, int(w / 0.62))
    cw = w / n
    # the stand: a stepped box with a green cloth skirt
    b.span(x0, x1, 0.08, 0.62, z, z + 0.82, "wood_dark", bevel=0.02, seg=1)
    b.span(x0, x1, 0.62, 1.12, z, z + 0.52, "wood_dark", bevel=0.02, seg=1)
    b.span(x0 + 0.02, x1 - 0.02, 1.12, 1.125, z + 0.08, z + 0.5, "fabric_green", bevel=0)
    for k in range(int(w / 0.5) + 1):
        b.span(x0 + 0.03 + k * (w - 0.06) / int(w / 0.5) - 0.01, x0 + 0.03 + k * (w - 0.06) / int(w / 0.5) + 0.01,
               1.125, 1.13, z + 0.08, z + 0.5, "fabric_white", bevel=0)
    kinds = kinds or list(range(len(FRUIT)))
    for tier, (yy, zz) in enumerate(((0.36, z + 0.84), (0.87, z + 0.54))):
        for i in range(n):
            fill = FRUIT[kinds[(i * 2 + tier * 5 + r.randrange(2)) % len(kinds)]]
            crate(b, x0 + cw * (i + 0.5), yy, zz, cw - 0.05, 0.44, fill, f"{seed}{tier}{i}")
            if r.random() < 0.45:
                # a little hand-written price card on a stick
                with b.at((x0 + cw * (i + 0.5) + 0.15, yy + 0.2, zz + 0.2)):
                    b.cyl(0.004, 0.18, (0, 0, 0), "wood_light", n=3, bevel=0, cap=False)
                    b.box((0.12, 0.006, 0.08), (0, 0, 0.2), "paint_white", bevel=0)
                    b.box((0.08, 0.008, 0.02), (0, 0.001, 0.2), "paint_red", bevel=0)


def banana_bunch(b, x, y, z, seed):
    r = rng(seed)
    b.cyl(0.005, 0.25, (x, y, z), "fabric_cream", n=3, bevel=0, cap=False)
    b.cyl(0.02, 0.22, (x, y, z - 0.2), "bark_brown", n=5, bevel=0)
    for k in range(6):
        ang = k * math.pi / 3 + r.uniform(-0.2, 0.2)
        c, s = math.cos(ang), math.sin(ang)
        zz = z - 0.1 - (k % 2) * 0.08
        pts = [(x + c * 0.03, y + s * 0.03, zz), (x + c * 0.1, y + s * 0.1, zz - 0.04), (x + c * 0.15, y + s * 0.15, zz + 0.03),
               (x + c * 0.16, y + s * 0.16, zz + 0.1)]
        b.tube(pts, 0.022, "plastic_yellow", sides=5, taper=lambda t: 0.6 + 0.6 * math.sin(math.pi * min(1.0, t * 1.1)))


def ristra(b, x, y, z_top, L, seed):
    """A string of dried red chillies hanging by the door."""
    r = rng(seed)
    b.cyl(0.008, L, (x, y, z_top - L), "fabric_cream", n=3, bevel=0, cap=False)
    n = int(L / 0.05)
    for k in range(n):
        zz = z_top - 0.08 - k * (L - 0.1) / n
        ang = k * 2.4
        rad = 0.05 + 0.03 * math.sin(math.pi * k / n)
        b.cyl(0.022, 0.12, (x + math.cos(ang) * rad * 0.5, y + math.sin(ang) * rad * 0.5, zz), "plastic_red", n=4,
              r2=0.004, bevel=0, rot=(math.cos(ang) * 2.6, math.sin(ang) * 2.6, 0))


def flower_buckets(b, x, y, z, seed):
    r = rng(seed)
    cols = ("foliage_flowerred", "foliage_floweryellow", "foliage_bougpink", "foliage_flowerwhite", "foliage_flowerorange",
            "foliage_flowerpurple")
    b.span(x - 0.4, x + 0.4, y - 0.35, y + 0.35, z, z + 0.3, "wood_dark", bevel=0.01, seg=1)
    for k, (dx, dy, hz) in enumerate(((-0.2, -0.15, 0.3), (0.2, -0.15, 0.3), (-0.2, 0.17, 0.0), (0.2, 0.17, 0.0))):
        bz = z + hz
        b.cyl(0.14, 0.32, (x + dx, y + dy, bz), "metal_galv", n=8, r2=0.16, bevel=0)
        for j in range(5):
            b.cyl(0.006, 0.32, (x + dx + r.uniform(-0.06, 0.06), y + dy + r.uniform(-0.06, 0.06), bz + 0.25),
                  "foliage_shrubdark", n=3, bevel=0, cap=False)
        tops = plants.puff_bush(b, (x + dx, y + dy, bz + 0.42), 0.16, 0.22, f"{seed}{k}", greens="shrub",
                                flowers=cols[(k * 2 + r.randrange(2)) % len(cols)], n=2, flower_n=5, subdiv=0)


def cooling_tower(b, x, y, z, w=2.4, l=2.4, h=2.1):
    """Rooftop cooling tower: louvred cabinet on a steel base, a fan stack with a guard, a pipe run."""
    with b.at((x, y, z)):
        for sy in (-1, 1):
            b.box((w + 0.3, 0.16, 0.2), (0, sy * (l / 2 - 0.2), 0.1), "metal_galvdark", bevel=0)
        b.box((w, l, h), (0, 0, 0.2 + h / 2), "metal_white", bevel=0.04, seg=1, sub=(1.2, 1.2, 1.1))
        for side in range(4):
            ang = side * math.pi / 2
            with b.at((0, 0, 0), rz=ang):
                half = (l if side % 2 == 0 else w) / 2
                span_w = (w if side % 2 == 0 else l) - 0.3
                for k in range(int((h - 0.5) / 0.18)):
                    b.box((span_w, 0.03, 0.06), (0, half + 0.01, 0.45 + k * 0.18), "metal_galvdark", bevel=0,
                          rot=(0.5, 0, 0))
        zt = 0.2 + h
        b.cyl(min(w, l) * 0.38, 0.55, (0, 0, zt), "metal_galv", n=16, r2=min(w, l) * 0.42, bevel=0.02, seg=1)
        b.cyl(min(w, l) * 0.36, 0.02, (0, 0, zt + 0.42), "metal_black", n=14, bevel=0)
        for k in range(4):
            b.box((min(w, l) * 0.7, 0.14, 0.015), (0, 0, zt + 0.45), "metal_galvdark", bevel=0,
                  rot=(0.3, 0, k * math.pi / 4))
        for k in range(3):
            b.box((min(w, l) * 0.86, 0.02, 0.02), (0, 0, zt + 0.56), "metal_galvdark", bevel=0, rot=(0, 0, k * math.pi / 3))
        b.tube([(w / 2 - 0.3, -l / 2, 0.5), (w / 2 - 0.3, -l / 2 - 0.5, 0.5), (w / 2 - 0.3, -l / 2 - 0.5, 0.08),
                (w / 2 - 0.3, -l / 2 - 2.4, 0.08)], 0.09, "metal_blue", sides=8)


def davit(b, x, y, z, rot=0.0):
    """Window-washing davit by the front parapet: a socket, a post, an arm reaching over the edge."""
    with b.at((x, y, z), rz=rot):
        b.box((0.4, 0.4, 0.12), (0, 0, 0.06), "concrete_grey", bevel=0.01, seg=1)
        b.cyl(0.07, 1.9, (0, 0, 0.12), "metal_yellow", n=8, bevel=0)
        b.tube([(0, 0, 1.95), (0, 0.6, 2.05), (0, 1.25, 1.95)], 0.05, "metal_yellow", sides=6)
        b.cyl(0.008, 0.7, (0, 1.25, 1.25), "metal_galvdark", n=3, bevel=0, cap=False)
        b.box((0.08, 0.08, 0.1), (0, 1.25, 1.2), "metal_dark", bevel=0)


def mast(b, x, y, z, h=5.0):
    """Radio mast on a base with guy wires and a red beacon on top."""
    b.box((0.5, 0.5, 0.08), (x, y, z + 0.04), "concrete_grey", bevel=0.01, seg=1)
    for k in range(3):
        ang = k * 2 * math.pi / 3
        b.cyl(0.025, h, (x + math.cos(ang) * 0.12, y + math.sin(ang) * 0.12, z), "metal_red" if k else "metal_white",
              n=4, bevel=0, cap=False)
    for k in range(int(h / 0.8)):
        b.ring(0.1, 0.16, 0.0, 0.03, (x, y, z + 0.6 + k * 0.8), "metal_galvdark", n=6)
    for ang in (0.4, 2.5, 4.6):
        b.tube([(x, y, z + h * 0.75), (x + math.cos(ang) * 2.2, y + math.sin(ang) * 2.2, z + 0.03)], 0.006,
               "metal_black", sides=3, cap=False)
    b.octa((x, y, z + h + 0.08), 0.09, "neon_red")
    for k, zz in enumerate((h - 1.0, h - 1.6)):
        b.box((0.9 - k * 0.2, 0.03, 0.03), (x, y, z + zz), "metal_galv", bevel=0)


def grill(b, x, y, z):
    """Kettle barbecue on three legs."""
    for k in range(3):
        ang = k * 2 * math.pi / 3
        b.tube([(x, y, z + 0.6), (x + math.cos(ang) * 0.28, y + math.sin(ang) * 0.28, z)], 0.015, "metal_black", sides=4)
    b.lathe([(0.0, 0.0), (0.2, 0.03), (0.28, 0.15), (0.28, 0.2)], (x, y, z + 0.55), "lacquer_black", n=12)
    b.lathe([(0.29, 0.0), (0.27, 0.1), (0.18, 0.2), (0.0, 0.24)], (x, y, z + 0.76), "lacquer_red", n=12)
    b.cyl(0.03, 0.05, (x, y, z + 1.0), "wood_dark", n=6, bevel=0)


def plastic_chair(b, x, y, z, rot=0.0, mat="plastic_white"):
    with b.at((x, y, z), rz=rot):
        b.box((0.46, 0.44, 0.05), (0, 0, 0.44), mat, bevel=0.02, seg=1)
        b.box((0.46, 0.05, 0.42), (0, -0.21, 0.7), mat, bevel=0.02, seg=1, rot=(-0.15, 0, 0))
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.cyl(0.02, 0.44, (sx * 0.19, sy * 0.18, 0), mat, n=4, bevel=0)


def bucket_plant(b, x, y, z, seed, mat="plastic_orange", fruit="plastic_red", h=0.7):
    b.cyl(0.17, 0.32, (x, y, z), mat, n=8, r2=0.2, bevel=0)
    b.cyl(0.01, h, (x, y, z + 0.3), "wood_light", n=3, bevel=0, cap=False)
    plants.puff_bush(b, (x, y, z + 0.3), 0.24, h, seed, greens="shrub", flowers=fruit, n=3, flower_n=4, subdiv=0)


def stack(b, x, y, z, h=3.2, r=0.17):
    """Roaster exhaust stack with a rain cap, a soot ring and guy wires."""
    b.decal(b.cyl(0.55, 0.004, (x, y, z + 0.004), "roof_dark", n=10, bevel=0))
    b.cyl(r * 1.6, 0.12, (x, y, z), "metal_galvdark", n=10, bevel=0)
    b.cyl(r, h, (x, y, z), "metal_galv", n=10, bevel=0)
    for k in range(int(h / 1.0)):
        b.ring(r, r + 0.025, -0.02, 0.02, (x, y, z + 0.6 + k * 1.0), "metal_galvdark", n=10)
    b.cyl(r * 0.4, 0.25, (x, y, z + h), "metal_galvdark", n=6, bevel=0, cap=False)
    b.cyl(r * 2.2, 0.22, (x, y, z + h + 0.2), "metal_galvdark", n=10, r2=0.02, bevel=0)
    for ang in (0.5, 2.6, 4.7):
        b.tube([(x, y, z + h * 0.7), (x + math.cos(ang) * 1.5, y + math.sin(ang) * 1.5, z + 0.02)], 0.006,
               "metal_black", sides=3, cap=False)


def roof_garden(b, x0, x1, y0, y1, z, seed, wall_side="back", chairs=2, umbrella=None, lights=True):
    """Residents' corner of a roof: a timber deck, planters, chairs, maybe an umbrella and festoon lights."""
    r = rng(seed)
    R.deck(b, x0, x1, y0, y1, z, seed=seed + "dk")
    zd = z + 0.09
    R.planter(b, x0 + 0.1, x1 - 0.1, y0 + 0.1, y0 + 0.65, zd, h=0.4, seed=seed + "pl", greens="shrub",
              flowers=r.choice(("foliage_bougpink", "foliage_flowerred", "foliage_floweryellow")), density=0.7)
    for k in range(chairs):
        R.deck_chair(b, x0 + 1.0 + k * 1.2, (y0 + y1) / 2 + 0.3, zd, rot=math.pi * 0.1 * (k - 0.5) + math.pi,
                     lounger=False, frame="lacquer_white")
    if umbrella:
        R.umbrella(b, x1 - 1.0, (y0 + y1) / 2 + 0.4, zd, r=1.0, mats=umbrella)
    if lights:
        posts = [(x0 + 0.15, y1 - 0.15), (x1 - 0.15, y1 - 0.15)]
        for px, py in posts:
            b.cyl(0.035, 2.3, (px, py, zd), "lacquer_black", n=5, bevel=0)
        R.string_lights(b, [(posts[0][0], posts[0][1], zd + 2.25), (posts[1][0], posts[1][1], zd + 2.25)], seed + "sl",
                        sag=0.3, spacing=0.45)


def preview_views(b, W, H, side=None):
    """Extra preview renders (build_environment2 reads b.meta["views"]): the game's 62 degree camera from the
    street, and optionally a side wall."""
    p = math.radians(62.0)
    dist = 46.0
    views = [dict(eye=(W * 0.12, 0.5 + math.cos(p) * dist, H * 0.65 + math.sin(p) * dist), target=(0.0, 0.5, H * 0.65),
                  lens=32, suffix="game")]
    if side:
        sx = -1 if side == "left" else 1
        views.append(dict(eye=(sx * W * 1.55, 12.0, H * 0.75), target=(sx * W / 2, 0.0, H * 0.45), lens=30, suffix=side))
    b.meta["views"] = views


# --------------------------------------------------------------------------- #
# bldg_deco_16m: The Calloway
# --------------------------------------------------------------------------- #

def bldg_deco_16m(b):
    """Four floors of art deco: peach stucco, cream fins and corner pylons, teal spandrels with cream
    chevrons, a chevron frieze and a ziggurat crown with a gold sunburst; Sugar Moon Bakery (pink lacquer,
    scalloped awning, cakes in the case) and the Velvet Hour lounge (brass, black glaze, a neon VELVET blade);
    the apartment lobby between them behind a stepped teal portal with gold doors."""
    r = rng("deco")
    W, GH, FH = 16.0, 4.8, 3.5
    H = GH + 3 * FH
    wall, trim, teal, cream = "stucco_peach", "stucco_trimcream", "stucco_decoteal", "stucco_cream"
    shL = shop("front", -7.0, -1.95, 3.7, 3.0, floor="glaze_white")
    shR = shop("front", 1.95, 7.0, 3.7, 3.0, floor="wood_cherry")
    lobby = F.Opening("front", -0.9, 0.9, SW, 3.3, depth=0.75, back="window_shopwall", kind="door",
                      opts=dict(floor="terrazzo_cream", deep=2.2, interior="window_shopwall",
                                interior_floor="terrazzo_charcoal", interior_ceiling="window_ceiling"))
    zf = [GH + 0.8 + fl * FH for fl in range(3)]
    WH = 1.95
    cols = ((-6.15, 1.5), (-3.1, 1.8), (0.0, 1.0), (3.1, 1.8), (6.15, 1.5))
    ups = []
    for z0 in zf:
        for x, w in cols:
            ups += upper("front", (x,), z0, z0 + WH, w, r, deep=0.8)
    bdoor = F.Opening("back", 3.2, 4.2, 0.0, 2.25, depth=0.18, back="metal_dark", kind="door")
    bwin = []
    for z0 in zf:
        bwin += row("back", (-5.2, -2.6, 2.6, 5.4), z0, z0 + WH, 1.1, r=r)
    ops = [shL, shR, lobby] + ups + [bdoor] + bwin + row("back", (-1.6, 0.4), 1.2, 2.25, 1.0, r=r)
    for op in ups[5:]:
        op.opts["soft"] = False
    F.mass(b, W, D, H, wall, "roof_light", ops, z_cuts=(GH,), seed="deco", step=1.6, side_step=3.0)
    base = H + 0.75
    steps = [(4.6, 0.35), (2.5, 0.8), (1.35, 1.35)]
    with F.face_frame(b, "front", W, D):
        # corner pylons with teal grooves and stepped caps
        for sx in (-1, 1):
            x = sx * (W / 2 - 0.34)
            b.span(x - 0.35, x + 0.35, -0.02, 0.18, 0.0, H + 1.05, cream, bevel=0.04, seg=1, sub=(0, 0, 3.0))
            b.span(x - 0.39, x + 0.39, -0.02, 0.22, 0.0, 0.75, "glaze_teal", bevel=0.03, seg=1)
            b.span(x - 0.27, x + 0.27, -0.02, 0.14, H + 1.05, H + 1.33, cream, bevel=0.03, seg=1)
            b.span(x - 0.16, x + 0.16, -0.02, 0.1, H + 1.33, H + 1.52, teal, bevel=0.02, seg=1)
            for dx in (-0.13, 0.13):
                b.span(x + dx - 0.025, x + dx + 0.025, 0.17, 0.19, GH + 0.2, H + 0.85, teal, bevel=0)
        # fins: cream piers rising through the frieze into the steps of the crown
        for x, top in ((-4.6, base + steps[0][1] + 0.4), (4.6, base + steps[0][1] + 0.4),
                       (-1.55, base + steps[2][1] + 0.45), (1.55, base + steps[2][1] + 0.45)):
            b.span(x - 0.17, x + 0.17, -0.02, 0.26, GH - 0.1, top, cream, bevel=0.04, seg=1, sub=(0, 0, 3.0))
            b.span(x - 0.11, x + 0.11, -0.02, 0.2, top, top + 0.22, teal, bevel=0.03, seg=1)
            b.span(x - 0.05, x + 0.05, -0.02, 0.14, top + 0.22, top + 0.42, "gold_trim", bevel=0.01, seg=1)
        # teal spandrels with cream chevrons between the window rows
        for x, w in cols:
            for fl in range(2):
                zlo, zhi = zf[fl] + WH + 0.08, zf[fl + 1] - 0.22
                b.span(x - w / 2, x + w / 2, -0.01, 0.025, zlo, zhi, teal, bevel=0)
                chevrons(b, x, (zlo + zhi) / 2, w * 0.8, (zhi - zlo) * 0.62, trim, n=2)
            b.span(x - w / 2, x + w / 2, -0.01, 0.025, zf[2] + WH + 0.08, H - 0.32, teal, bevel=0)
        b.sweep([(-o, u) for o, u in F.PROFILES["deco"]], [(-W / 2 + 0.68, 0.0, GH - 0.06), (W / 2 - 0.68, 0.0, GH - 0.06)],
                trim)
        plinth(b, [(-1.95, -1.4), (1.4, 1.95)], 0.7, "glaze_teal")
        # --- Sugar Moon Bakery
        G.storefront(b, shL, [(-7.0, -4.35, "window"), (-4.35, -3.0, "door"), (-3.0, -1.95, "window")],
                     frame="lacquer_pink", bulkhead="glaze_pink", leaf="lacquer_pink", handle="brass_polished",
                     kick="brass_polished", transom_h=0.5, sill="marble_white", interior=bakery_interior(),
                     seed="dc_bk")
        F.text(b, "CAKES · PIES · PASTRIES", 0.1, 0.0, "gold_bright", at=(-5.65, -0.27, 2.85), font=F.FONT_SANS)
        F.awning(b, -7.15, -1.8, 3.62, 1.35, 0.62, ("fabric_pink", "fabric_white"), "dc_aw", valance=0.26, scallop=0.28,
                 stripe_w=0.3)
        awning_drip(b, -7.15, -1.8, 1.35)
        F.sign_board(b, -4.3, 4.25, 4.6, 0.52, "SUGAR MOON", board="lacquer_teal", letters="neon_pink", depth=0.08)
        crescent(b, -6.2, 4.25, 0.2, "gold_bright", "lacquer_teal", y=0.075)
        G.door_mat(b, -3.67, 1.15, SW)
        a_frame(b, -2.35, 1.05, SW, ["TODAY", "LEMON PIE", "& ÉCLAIRS"], rot=0.15)
        G.wet_strip(b, -4.3, -3.0, 0.5, 0.35, SW + 0.007, wet=0.55)
        # --- the lobby: stepped portal, sunburst, gold doors, lanterns, bay trees
        for k, (e, m) in enumerate(((0.12, teal), (0.3, cream), (0.48, teal))):
            yk = 0.06 + 0.05 * k
            zt = 3.3 + e
            b.span(-0.9 - e, -0.9 - e + 0.18, -0.02, yk, SW, zt, m, bevel=0.015, seg=1)
            b.span(0.9 + e - 0.18, 0.9 + e, -0.02, yk, SW, zt, m, bevel=0.015, seg=1)
            b.span(-0.9 - e, 0.9 + e, -0.02, yk, zt - 0.18, zt, m, bevel=0.015, seg=1)
        sunburst(b, 0.0, 3.8, 0.82, 11, "gold_trim", y0=-0.01, y1=0.05)
        lop = F.Opening("front", -0.9, 0.9, SW, 3.3, depth=0.75, opts=dict(deep=2.2))
        G.storefront(b, lop, [(-0.9, 0.9, "door2")], frame="gold_trim", leaf="gold_door", transom_h=0.7,
                     kick="brass_polished", sill="terrazzo_charcoal", seed="dc_lb", interior=deco_lobby_interior())
        F.text(b, "THE CALLOWAY", 0.14, 0.0, "gold_bright", at=(0.0, -0.68, 2.98), font=F.FONT_SANS)
        F.text(b, "1931", 0.13, 0.0, "gold_bright", at=(0.0, 0.166, 3.69), font=F.FONT_SANS)
        for sx in (-1, 1):
            G.sconce(b, sx * 1.72, 2.55, style="deco", mat="brass_polished")
            topiary_pot(b, sx * 1.62, 0.45, SW, f"dc_tp{sx}", h=1.15, pot="glaze_teal", subdiv=1)
        G.door_mat(b, 0.0, 1.6, SW, text="CALLOWAY")
        # --- Velvet Hour lounge
        G.storefront(b, shR, [(1.95, 3.9, "window"), (3.9, 5.3, "door"), (5.3, 7.0, "window")],
                     frame="brass_polished", bulkhead="glaze_black", leaf="lacquer_black", handle="brass_polished",
                     kick="brass_polished", transom_h=0.55, sill="glaze_black", interior=lounge_interior(), seed="dc_lg",
                     panel="brass_polished")
        F.text(b, "COCKTAILS · JAZZ", 0.1, 0.0, "gold_bright", at=(6.15, -0.27, 2.82), font=F.FONT_SANS)
        b.span(3.75, 5.45, -0.02, 1.25, 3.72, 3.88, "lacquer_black", bevel=0.02, seg=1)
        b.tube([(3.75, 0.05, 3.7), (3.75, 1.25, 3.7), (5.45, 1.25, 3.7), (5.45, 0.05, 3.7)], 0.022, "neon_teal", sides=5)
        for i in range(4):
            for j in range(2):
                bulb(b, (3.95 + i * 0.43, 0.4 + j * 0.5, 3.69), r=0.04)
        for x in (3.9, 5.3):
            b.tube([(x, 1.15, 3.88), (x, 0.03, 4.65)], 0.015, "brass_polished", sides=5)
        F.sign_board(b, 4.45, 4.3, 4.7, 0.44, "VELVET HOUR", board="lacquer_black", letters="neon_gold", depth=0.1)
        with b.at((0, 0.24, 0)):
            blade_sign(b, 4.6, GH + 0.3, H - 0.5, "VELVET", "dc_bl", face="lacquer_black", neon="neon_pink",
                       edge="neon_teal", out=1.05, t=0.42)
        G.door_mat(b, 4.6, 1.2, SW)
        G.wet_strip(b, 3.8, 5.4, 1.3, 0.3, SW + 0.007, wet=0.6)
        # --- the flats
        for i, op in enumerate(ups):
            fl, ci = divmod(i, 5)
            st = dict(head=None, mullions="grid" if ci == 2 else "cross", life=r.uniform(0.0, 0.74), wall=wall, lite=fl > 0)
            if (fl, ci) in ((0, 1), (1, 4)):
                st.update(flowers=True, bloom=("foliage_flowerred", "foliage_bougpink", "foliage_floweryellow")[i % 3])
            if (fl, ci) == (1, 0):
                st.update(ac=True, life=0.97)
            if ci == 2:
                st.update(curtains=True, curtain_mat="fabric_curtain", life=0.5)
            if (fl == 0 and ci != 2) or st.get("flowers") or st.get("ac"):
                G.window(b, op, f"dc_w{i}", trim, frame="lacquer_teal", style=st)
            else:
                lean_window(b, op, f"dc_w{i}", trim, frame="lacquer_teal", mullions=st["mullions"], life=st["life"],
                            curtain="fabric_curtain" if ci == 2 else None)
    # cornice, the stepped parapet, the frieze and the crown
    F.cornice(b, W, D, H - 0.28, trim, kind="deco")
    F.parapet(b, W, D, H, 0.75, wall, front_shape=F.stepped_shape(W, base, steps))
    with F.face_frame(b, "front", W, D):
        zigzag(b, -7.3, 7.3, H + 0.38, 0.09, 0.075, 26, teal, y0=-0.01, y1=0.03)
        for hw_, hgt in steps[:2]:
            b.span(-hw_ + 0.05, hw_ - 0.05, -0.01, 0.03, base + hgt - 0.24, base + hgt - 0.15, teal, bevel=0)
        sunburst(b, 0.0, base + 0.02, 1.08, 9, "gold_trim", y0=-0.01, y1=0.04)
    z = H
    R.membrane_wear(b, W, D, z, "dc_r", n=7, keep_out=[(0, 3.7, 3.4, 2.8), (-5.0, -3.7, 5.2, 3.6), (4.4, -3.6, 2.4, 1.8)])
    R.stair_housing(b, 0.0, 3.6, z, 3.0, 2.4, 2.5, wall, seed="dc_sh", rot=math.pi)
    roof_garden(b, -7.5, -2.6, -5.6, -2.0, z, "dc_rg", chairs=1, umbrella=("fabric_teal", "fabric_cream"))
    R.ac_unit(b, 4.6, -3.7, z, rot=0.0, w=2.0, d=1.3, h=1.05, seed="dc_ac", fans=1)
    R.wet_patch(b, 6.0, -4.6, z, 0.6, mat="roof_warm", seed="dc_wp")
    R.duct(b, [(4.6, -2.8, z + 0.65), (4.6, 0.9, z + 0.65), (1.6, 0.9, z + 0.65)], w=0.5, h=0.4, stands_z=z)
    R.condenser(b, 6.8, -0.6, z, rot=-math.pi / 2, seed="dc_c1")
    R.exhaust_fan(b, -5.4, 2.6, z, r=0.4)
    R.wet_patch(b, -5.4, 2.6, z, 0.9, mat="roof_warm", seed="dc_wp2", wet=0.5)
    R.skylight(b, -2.4, 1.0, z, w=1.2, l=1.8, kind="ridge")
    R.satellite_dish(b, 7.0, 4.9, z, r=0.45, yaw=math.pi * 0.9, tilt=0.6, mount="pole")
    R.roof_hatch(b, 2.4, -1.8, z)
    for k, (vx, vy) in enumerate(((-3.6, 3.4), (2.6, 1.8), (-0.6, -1.2), (6.6, 2.4))):
        R.vent_pipe(b, vx, vy, z, h=r.uniform(0.4, 0.8), cap=("cone", "goose", "flat", "cone")[k])
    R.roof_drain(b, -0.8, -5.0, z)
    R.pavers(b, [(0.0, 2.1), (0.0, -0.6), (-2.3, -1.6)], z, seed="dc_pv")
    for px in (-1.6, 1.8):
        b.cyl(0.03, 1.9, (px, -4.9, z), "metal_galv", n=5, bevel=0)
        b.box((0.36, 0.04, 0.04), (px, -4.9, z + 1.85), "metal_galv", bevel=0)
    G.laundry_line(b, (-1.58, -4.9, z + 1.8), (1.78, -4.9, z + 1.8), "dc_rl", n=6)
    R.roof_extras(b, W, D, H, "dc_rx", keep_out=[(0, 3.6, 3.4, 2.8), (-5.0, -3.8, 5.2, 3.8), (4.6, -3.7, 2.4, 1.8),
                                                (3.1, 0.9, 3.6, 1.0), (-2.4, 1.0, 1.6, 2.2)], n=0.6, ladder=False)
    G.party_wall(b, "left", W, D, H, wall, "dc_pwl")
    G.party_wall(b, "right", W, D, H, wall, "dc_pwr")
    ghost(b, "right", W, H, "THE CALLOWAY\nAPARTMENTS · ELEVATOR · ROOF GARDEN", "dc_gh", wall=wall)
    back_wall_life(b, W, H, wall, "dc_b", door_a=3.7, pipes=(-7.6,), condensers=())
    G.back_details(b, W, H, wall, "dc_bd", ac_units=((5.4, zf[1] + 0.05),), vents=1)
    preview_views(b, W, H)


# --------------------------------------------------------------------------- #
# bldg_loft_16m: The Foundry Lofts
# --------------------------------------------------------------------------- #

def bldg_loft_16m(b):
    """Four floors of terracotta brick: piers, segmental arches over big steel windows (one hopper open in
    most), a green steel lintel painted BEAN & ANVIL COFFEE ROASTERS on cast-iron columns; the café, the
    roastery behind a half-raised roll-up door (red drum roaster, cooling tray, burlap sacks), the lofts'
    own door; a fire escape down the front, a ghost sign on the side, a water tank and the roaster's stack."""
    r = rng("loft")
    W, GH, FH = 16.0, 4.6, 3.4
    H = GH + 3 * FH
    wall, pier, stone = "brick_terracotta", "brick_red", "concrete_coping"
    cafe = shop("front", -7.15, -2.95, 3.75, 3.0, floor="wood_floor")
    roll = shop("front", -2.2, 2.2, 3.4, 4.0, floor="concrete_grey")
    roast = shop("front", 2.95, 5.15, 3.75, 2.6, floor="concrete_grey")
    ldoor = F.Opening("front", 5.85, 7.0, SW, 3.0, depth=0.3, back="metal_dark", kind="door")
    zf = [GH + 0.65 + fl * FH for fl in range(3)]
    WH = 2.35
    xs = (-5.65, -1.85, 1.85, 5.65)
    ups = []
    for z0 in zf:
        for x in xs:
            ups.append(F.Opening("front", x - 1.3, x + 1.3, z0, z0 + WH, depth=0.3, back="window_room", kind="window",
                                 opts=dict(deep=1.1, interior=r.choice(ROOM_BACKS), interior_floor="wood_floor",
                                           interior_ceiling="window_ceiling")))
    bdoor = F.Opening("back", 5.0, 6.0, 0.0, 2.25, depth=0.18, back="metal_dark", kind="door")
    bwin = []
    for z0 in zf:
        bwin += row("back", (-5.6, -1.9, 1.9, 5.6), z0, z0 + WH, 1.9, r=r)
    ops = [cafe, roll, roast, ldoor] + ups + [bdoor] + bwin
    for op in ups[4:]:
        op.opts["soft"] = False
    F.mass(b, W, D, H, wall, "roof_grey", ops, z_cuts=(GH, GH - 0.8), seed="loft", step=1.6, side_step=3.0,
           corner_r=0.04)
    with F.face_frame(b, "front", W, D):
        # corner piers and the upper piers between the window bays, with stone caps
        for sx in (-1, 1):
            x = sx * (W / 2 - 0.39)
            b.span(x - 0.4, x + 0.4, -0.02, 0.14, 0.0, H + 1.05, pier, bevel=0.03, seg=1, sub=(0, 0, 3.0))
            b.span(x - 0.44, x + 0.44, -0.02, 0.18, 0.0, 0.6, stone, bevel=0.02, seg=1)
            b.span(x - 0.46, x + 0.46, -0.02, 0.2, H + 1.05, H + 1.17, stone, bevel=0.02, seg=1)
        for x, wd, top in ((-3.75, 0.72, H + 0.95), (0.0, 0.58, H - 0.3), (3.75, 0.72, H + 0.95)):
            b.span(x - wd / 2, x + wd / 2, -0.02, 0.12, GH - 0.06, top, pier, bevel=0.03, seg=1, sub=(0, 0, 3.0))
            if top > H:
                b.span(x - wd / 2 - 0.04, x + wd / 2 + 0.04, -0.02, 0.16, top, top + 0.12, stone, bevel=0.02, seg=1)
        # stone string course over the ground floor, brick corbel table under the parapet
        b.span(-W / 2 + 0.8, W / 2 - 0.8, -0.02, 0.1, GH - 0.06, GH + 0.08, stone, bevel=0.02, seg=1)
        for k in range(22):
            x = -W / 2 + 1.0 + k * (W - 2.0) / 21
            if min(abs(x - p) for p in (-3.75, 0.0, 3.75)) < 0.45:
                continue
            b.box((0.18, 0.12, 0.16), (x, 0.05, H - 0.38), pier, bevel=0)
        b.span(-W / 2 + 0.8, W / 2 - 0.8, -0.02, 0.14, H - 0.3, H - 0.18, pier, bevel=0.02, seg=1)
        # the steel lintel with the painted sign, rivets, and cast-iron columns
        lz0, lz1 = GH - 0.8, GH - 0.08
        b.span(-W / 2 + 0.8, W / 2 - 0.8, -0.02, 0.1, lz0, lz1, "lacquer_green", bevel=0.01, seg=1, sub=(2.0, 0, 0))
        for zz in (lz0, lz1 - 0.06):
            b.span(-W / 2 + 0.8, W / 2 - 0.8, -0.02, 0.14, zz, zz + 0.06, "lacquer_green", bevel=0.01, seg=1)
        for k in range(20):
            x = -W / 2 + 1.0 + k * (W - 2.0) / 19
            for zz in (lz0 + 0.03, lz1 - 0.03):
                b.octa((x, 0.145, zz), 0.018, "lacquer_green")
        F.text(b, "BEAN & ANVIL  ·  COFFEE ROASTERS", 0.34, 0.0, "lacquer_cream", at=(-1.2, 0.106, (lz0 + lz1) / 2 - 0.02),
               font=F.FONT_SANS)
        for k in range(4):
            x = -5.4 + k * 3.0
            b.tube([(x, 0.1, lz1 + 0.05), (x, 0.4, lz1 + 0.35), (x, 0.55, lz1 + 0.28)], 0.014, "lacquer_green", sides=5)
            b.cyl(0.09, 0.1, (x, 0.55, lz1 + 0.16), "lacquer_green", n=8, r2=0.04, bevel=0)
            b.octa((x, 0.55, lz1 + 0.15), 0.03, "neon_bulb")
        for x in (-2.58, 2.58, 5.5):
            b.cyl(0.13, lz0 - SW, (x, 0.16, SW), "lacquer_green", n=10, bevel=0)
            b.cyl(0.2, 0.22, (x, 0.16, SW), "lacquer_green", n=10, bevel=0.02, seg=1)
            b.cyl(0.14, 0.14, (x, 0.16, lz0 - 0.14), "lacquer_green", n=10, r2=0.22, bevel=0.01, seg=1)
        # --- the café
        G.storefront(b, cafe, [(-7.15, -4.45, "window"), (-4.45, -2.95, "door")], frame="lacquer_green",
                     bulkhead="wood_dark", leaf="lacquer_green", handle="brass_aged", kick="brass_aged", transom_h=0.6,
                     sill=stone, interior=coffee_bar_interior(), seed="lf_cf", mull=1.35)
        F.text(b, "ESPRESSO · POUR-OVER · BEANS", 0.1, 0.0, "lacquer_cream", at=(-5.8, -0.27, 2.75), font=F.FONT_SANS)
        G.hanging_sign(b, -7.25, 3.0, "COFFEE", board="lacquer_cream", letters="lacquer_green", shape="rect", w=0.8,
                       h=0.42, font=F.FONT_SANS, y=0.14)
        b.box((1.6, 0.4, 0.06), (-5.8, 0.42, SW + 0.44), "wood_light", bevel=0.01, seg=1)
        for sx in (-1, 1):
            b.box((0.05, 0.36, 0.44), (-5.8 + sx * 0.7, 0.42, SW + 0.22), "metal_black", bevel=0)
        G.door_mat(b, -3.7, 1.2, SW)
        G.wet_strip(b, -4.4, -3.0, 0.45, 0.35, SW + 0.007, wet=0.5)
        # --- the roastery behind the roll-up door
        rollup_door(b, -2.2, 2.2, 3.4, 2.55, hood="lacquer_green")
        roastery_interior()(b, -2.2, 2.2, SW, -0.34, 4.0, 3.4 - SW)
        b.span(-2.22, 2.22, -0.38, 0.06, SW - 0.03, SW + 0.012, stone, bevel=0.01, seg=1)
        a_frame(b, 0.9, 1.0, SW, ["ROASTING", "TODAY:", "ETHIOPIA"], rot=-0.2)
        G.storefront(b, roast, [(2.95, 5.15, "window")], frame="lacquer_green", bulkhead="wood_dark", transom_h=0.6,
                     sill=stone, seed="lf_rw", interior=roastery_window())
        # --- the lofts' door: steel, a buzzer panel, a cage lamp, the name
        F.door_unit(b, ldoor, "lf_ld", leaf="lacquer_black", frame="metal_dark", glass="glass_shop", transom=True,
                    handle="brass_aged")
        F.sign_board(b, 6.42, 3.35, 1.3, 0.3, "FOUNDRY LOFTS", board="lacquer_black", letters="lacquer_cream",
                     depth=0.05)
        b.box((0.16, 0.03, 0.36), (5.62, 0.015, 1.5), "brass_aged", bevel=0.005, seg=1)
        for k in range(8):
            b.cyl(0.012, 0.01, (5.62 + ((k % 2) - 0.5) * 0.06, 0.03, 1.38 + (k // 2) * 0.07), "metal_black", n=5,
                  axis="Y", bevel=0)
        G.sconce(b, 7.35, 2.7, style="globe", mat="metal_black", y=0.14)
        G.door_mat(b, 6.42, 1.1, SW)
        # half-barrel planters with olive trees by the columns
        for k, x in enumerate((-2.58, 2.58)):
            b.cyl(0.32, 0.42, (x, 0.75, SW), "wood_dark", n=12, r2=0.36, bevel=0.01, seg=1)
            b.ring(0.345, 0.365, 0.3, 0.34, (x, 0.75, SW), "metal_black", n=12)
            b.cyl(0.31, 0.02, (x, 0.75, SW + 0.4), "soil_pot", n=10, bevel=0)
            b.tube([(x, 0.75, SW + 0.4), (x + 0.05, 0.75, SW + 1.2), (x - 0.04, 0.75, SW + 1.6)], 0.035, "bark_grey",
                   sides=5)
            plants.puff_bush(b, (x, 0.75, SW + 1.35), 0.5, 0.75, f"lf_ol{k}", greens="foliage_agave", n=3)
        # --- the steel windows above
        for i, op in enumerate(ups):
            steel_window(b, op, f"lf_w{i}", arch=pier, life=r.random())
        fire_escape_lean(b, 4.15, 7.15, [z0 - 0.12 for z0 in zf], "lf_fe")
        G.bougainvillea(b, -W / 2 + 0.05, -6.7, GH + 1.2, GH - 0.8, "lf_boug", density=0.32)
    F.parapet(b, W, D, H, 0.95, wall, front_shape=F.stepped_shape(W, H + 0.95, [(2.4, 0.55)]))
    with F.face_frame(b, "front", W, D):
        b.span(-1.6, 1.6, -0.01, 0.06, H + 0.62, H + 1.38, stone, bevel=0.02, seg=1)
        F.text(b, "FOUNDRY · 1912", 0.34, 0.0, "brick_red", at=(0.0, 0.066, H + 0.98), font=F.FONT_SANS)
    z = H
    R.membrane_wear(b, W, D, z, "lf_r", n=7, keep_out=[(-4.6, -2.2, 3.0, 3.0), (5.2, -3.6, 3.4, 3.2), (5.0, 3.2, 4.6, 4.6)])
    R.water_tank(b, -4.6, -2.2, z, r=1.25, h=2.2, leg_h=2.6, seed="lf_wt")
    R.wet_patch(b, -4.0, -1.6, z, 1.0, mat="roof_grey", seed="lf_wp")
    R.stair_housing(b, 5.3, -3.7, z, 2.6, 3.0, 2.6, pier, seed="lf_sh", rot=math.pi / 2)
    R.skylight(b, -1.0, 1.4, z, w=1.6, l=3.2, kind="ridge")
    R.skylight(b, 1.4, 1.4, z, w=1.6, l=3.2, kind="ridge")
    stack(b, -1.4, -3.9, z, h=3.4)
    roof_garden(b, 2.9, 7.4, 2.4, 5.5, z, "lf_rg", chairs=2, umbrella=None)
    grill(b, 6.6, 3.6, z + 0.09)
    for k, (px, py) in enumerate(((3.3, 3.0), (7.0, 5.0))):
        bucket_plant(b, px, py, z + 0.09, f"lf_bp{k}", mat=("brick_terracotta", "glaze_teal")[k], fruit=None, h=0.6)
    R.condenser(b, -6.6, 1.8, z, rot=math.pi / 2, seed="lf_c1")
    R.exhaust_fan(b, 0.6, -2.4, z, r=0.38)
    for k, (vx, vy) in enumerate(((-3.0, 1.8), (0.2, -0.4), (3.2, -1.2))):
        R.vent_pipe(b, vx, vy, z, h=r.uniform(0.4, 0.9), cap=("goose", "cone", "flat")[k])
    R.roof_hatch(b, 2.6, -2.6, z)
    R.roof_drain(b, 0.0, -5.0, z)
    R.roof_extras(b, W, D, H, "lf_rx", keep_out=[(-4.6, -2.2, 3.2, 3.2), (5.3, -3.7, 3.4, 3.0), (5.1, 3.9, 4.8, 3.4),
                                                (0.2, 1.4, 4.2, 3.6), (-1.4, -3.9, 1.0, 1.0)], n=0.6, ladder=False)
    G.party_wall(b, "left", W, D, H, wall, "lf_pwl")
    ghost(b, "left", W, H, "HARGROVE MACHINE WORKS\nPUMPS · VALVES · CASTINGS", "lf_gh", a=0.3, wall=wall,
          base="paint_ghostbrick")
    G.party_wall(b, "right", W, D, H, wall, "lf_pwr")
    ghost(b, "right", W, H, "SEABREEZE\nSARDINES · 5¢ A TIN", "lf_gh2", a=-0.4, wall=wall,
          base="paint_ghostbrick")
    back_wall_life(b, W, H, wall, "lf_b", door_a=5.5, pipes=(-7.6, 7.6), condensers=())
    G.back_details(b, W, H, wall, "lf_bd", ac_units=((1.9, zf[1] + 0.05),), vents=1, roll_door=(-3.0, 3.0))
    preview_views(b, W, H, side="left")


def roastery_window():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        b.decal(b.span(a0 + 0.02, a1 - 0.02, yb + 0.02, y0, z0, z0 + 0.004, "wood_floor", bevel=0))
        for k in range(3):
            sx = a0 + 0.45 + k * 0.62
            vs = b.blob((sx, y0 - 0.55, z0 + 0.28), 0.3, "fabric_burlap", seed=f"rw{k}", subdiv=1, amp=0.12, freq=2.0,
                        scale=(1.0, 0.72, 0.55))
            b.box((0.3, 0.005, 0.12), (sx, y0 - 0.33, z0 + 0.3), "paint_red" if k % 2 else "paint_green", bevel=0)
        b.cyl(0.28, 0.06, (a0 + 0.8, y0 - 0.6, z0 + 0.52), "wood_light", n=10, bevel=0)
        b.cyl(0.24, 0.05, (a0 + 0.8, y0 - 0.6, z0 + 0.58), "plastic_brown", n=10, bevel=0)
        for zz in (z0 + 1.1, z0 + 1.65):
            b.span(a0 + 0.2, a1 - 0.2, yb + 0.02, yb + 0.32, zz, zz + 0.03, "wood_dark", bevel=0)
            for i in range(int((w - 0.4) / 0.24)):
                b.box((0.14, 0.09, 0.24), (a0 + 0.33 + i * 0.24, yb + 0.17, zz + 0.15),
                      ("plastic_kraft", "plastic_black", "plastic_kraft", "plastic_teal", "plastic_red")[(i + int(zz * 3)) % 5],
                      bevel=0)
        pendant_bulb(b, (a0 + a1) / 2, y0 - depth * 0.5, z0 + h, drop=0.7)
    return fn


# --------------------------------------------------------------------------- #
# bldg_office_20m: Sunset Bay Savings
# --------------------------------------------------------------------------- #

def bldg_office_20m(b):
    """Five floors of 1960s modernism: four white office floors cantilevered over a black-columned arcade,
    ribbon windows with blinds behind a brise-soleil of angled fins and slab edges, sky-blue mosaic
    spandrels, a mustard stair tower behind a white breeze-block screen with a clock; the Sunset Bay Savings
    banking hall behind bronze-framed glass (teller line, sunset mural, vault door, sputnik lamps), an office
    lobby, an ATM; on the roof a penthouse with the SAVINGS sign, a cooling tower, a mast and davits."""
    r = rng("office")
    W, GH, FH = 20.0, 4.8, 3.6
    H = GH + 4 * FH
    wall, trim, tile, tower = "stucco_white", "stucco_trimwhite", "glaze_sky", "stucco_mustard"
    SB = 1.6
    Dg = D - SB
    # ground floor, set back behind the column line
    bank = shop("front", -9.3, 3.8, 4.05, 4.2, floor="terrazzo_cream", back="window_shopwall")
    olob = shop("front", 5.3, 9.3, 3.7, 2.8, floor="marble_white")
    gops = [bank, olob, F.Opening("back", 6.6, 8.2, 0.0, 2.4, depth=0.18, back="metal_dark", kind="door")]
    gops += row("back", (-6.5, -2.5, 1.5), 1.3, 2.4, 1.6, r=r)
    with b.at((0, -SB / 2, 0)):
        F.mass(b, W, Dg, GH, wall, "roof_grey", gops, seed="off_g", step=1.4, side_step=2.4, top=False)
        with F.face_frame(b, "front", W, Dg):
            G.storefront(b, bank, [(-9.3, -3.8, "window"), (-3.8, -1.6, "door2"), (-1.6, 3.8, "window")],
                         frame="brass_aged", bulkhead="marble_black", leaf="brass_aged", handle="chrome_bright",
                         kick="brass_aged", transom_h=0.75, sill="marble_black", interior=bank_interior(), seed="of_bk",
                         mull=1.8)
            F.text(b, "SUNSET BAY SAVINGS & LOAN", 0.16, 0.0, "gold_bright", at=(-2.7, -0.27, 3.66), font=F.FONT_SANS)
            G.storefront(b, olob, [(5.3, 6.85, "window"), (6.85, 8.15, "door"), (8.15, 9.3, "window")],
                         frame="chrome_bright", bulkhead="marble_black", leaf="chrome_bright", handle="chrome_bright",
                         kick="chrome_bright", transom_h=0.5, sill="marble_black", interior=office_lobby_interior(),
                         seed="of_lb")
            F.text(b, "6100", 0.2, 0.0, "chrome_bright", at=(7.5, -0.27, 3.43), font=F.FONT_SANS)
            # the pier between: black granite with the ATM, the night deposit and the address
            b.span(3.8, 5.3, -0.02, 0.08, 0.0, 4.25, "marble_black", bevel=0.02, seg=1, sub=(0, 0, 2.0))
            b.span(4.2, 4.9, 0.06, 0.32, 0.9, 1.8, "metal_galv", bevel=0.02, seg=1)
            b.span(4.28, 4.82, 0.3, 0.33, 1.35, 1.7, "neon_teal", bevel=0)
            b.span(4.3, 4.8, 0.2, 0.36, 1.08, 1.12, "metal_dark", bevel=0, rot=(0.4, 0, 0))
            b.span(4.15, 4.95, 0.06, 0.4, 1.8, 2.0, "metal_galvdark", bevel=0.01, seg=1)
            F.text(b, "CASH 24 HRS", 0.08, 0.0, "neon_orange", at=(4.55, 0.405, 1.9))
            b.span(4.3, 4.8, 0.06, 0.2, 2.5, 2.9, "brass_aged", bevel=0.01, seg=1)
            b.span(4.38, 4.72, 0.2, 0.21, 2.75, 2.8, "metal_black", bevel=0)
            F.text(b, "NIGHT DEPOSIT", 0.05, 0.0, "metal_black", at=(4.55, 0.205, 2.62))
            G.door_mat(b, -2.7, 2.1, SW, y0=0.02)
            G.door_mat(b, 7.5, 1.2, SW, y0=0.02)
    # the arcade: terrazzo with brass strips, black columns, a soffit with downlights, planters
    b.span(-9.98, 9.98, FY - SB - 0.02, FY, 0.0, SW + 0.004, "terrazzo_cream", bevel=0, sub=(2.0, 0, 0))
    for k in range(1, 10):
        b.decal(b.span(-10 + k * 2.0 - 0.012, -10 + k * 2.0 + 0.012, FY - SB, FY - 0.02, SW + 0.004, SW + 0.008,
                       "brass_polished", bevel=0))
    b.span(-9.995, 9.995, FY - SB - 0.04, FY, GH - 0.42, GH, wall, bevel=0.02, seg=1, sub=(2.0, 0, 0))
    for k in range(8):
        x = -8.75 + k * 2.5
        b.cyl(0.09, 0.012, (x, FY - SB / 2, GH - 0.433), "neon_white", n=8, bevel=0)
    for x in (-9.55, -5.0, -0.45, 4.55, 9.55):
        b.boxb((0.4, 0.4, GH - 0.42 - SW), (x, FY - 0.42, SW), "marble_black", bevel=0.02, seg=1, sub=(0, 0, 1.5))
        b.boxb((0.5, 0.5, 0.08), (x, FY - 0.42, SW), "chrome_bright", bevel=0.01, seg=1)
        b.boxb((0.46, 0.46, 0.06), (x, FY - 0.42, GH - 0.48), "chrome_bright", bevel=0.01, seg=1)
    for k, (x0, x1) in enumerate(((-8.9, -5.65), (-4.35, -3.9), (0.2, 3.9))):
        if x1 - x0 < 1.0:
            continue
        b.span(x0, x1, FY - 0.75, FY - 0.12, SW, SW + 0.45, "concrete_light", bevel=0.03, seg=1)
        b.span(x0 + 0.05, x1 - 0.05, FY - 0.7, FY - 0.17, SW + 0.4, SW + 0.455, "gravel_warm", bevel=0)
        for j in range(int((x1 - x0) / 1.1)):
            plants.agave(b, x0 + 0.55 + j * 1.1, FY - 0.43, SW + 0.45, 0.42, f"of_ag{k}{j}", n=8)
    # upper floors
    zf = [GH + k * FH for k in range(4)]
    ups = [F.Opening("front", -9.4, 4.75, fz + 0.95, fz + 3.15, depth=0.16, back="window_roomcool", kind="window",
                     opts=dict(deep=1.4, interior="window_roomcool", interior_floor="fabric_navy",
                               interior_ceiling="window_ceiling", soft=False)) for fz in zf]
    bops = []
    for fz in zf:
        bops += row("back", (-6.6, -2.2, 2.2, 6.6), fz + 0.95, fz + 3.15, 3.0, r=r, depth=0.16)
    F.mass(b, W, D, H, wall, "roof_grey", ups + bops, seed="off_u", z0=GH, step=1.4, side_step=2.4, corner_r=0.05)
    with F.face_frame(b, "front", W, D):
        for i, op in enumerate(ups):
            ribbon_window(b, op, f"of_rb{i}")
        # mosaic spandrels, slab edges, fins
        for k in range(4):
            za = GH if k == 0 else zf[k - 1] + 3.15
            zb = zf[k] + 0.95
            b.span(-9.45, 4.8, -0.01, 0.02, za + (0.02 if k == 0 else 0.006), zb - 0.006, tile, bevel=0, sub=(2.4, 0, 0))
        b.span(-9.45, 4.8, -0.01, 0.02, zf[3] + 3.156, H - 0.05, tile, bevel=0, sub=(2.4, 0, 0))
        F.text(b, "SUNSET BAY SAVINGS", 0.5, 0.0, "brass_polished", at=(-2.3, 0.03, GH + 0.47), font=F.FONT_SANS,
               spacing=1.1)
        for fz in zf[1:]:
            b.span(-9.55, 4.9, -0.02, 0.5, fz - 0.1, fz + 0.1, trim, bevel=0.02, seg=1, sub=(2.4, 0, 0))
        fin_row(b, -9.2, 4.55, 7, zf[0] + 0.85, H - 0.1, "metal_white", depth=0.55, yaw=0.42)
        # the stair tower: mustard behind a breeze-block screen, a glowing stair window per floor, a clock
        b.span(4.95, 9.98, -0.01, 0.02, GH, H, tower, bevel=0, sub=(1.6, 0, 2.4))
        for fz in zf:
            b.span(6.95, 8.05, 0.0, 0.04, fz + 1.0, fz + 2.9, "window_amber", bevel=0)
        lattice(b, 5.35, 9.6, GH + 0.25, H - 0.2, 0.42, trim, y0=0.08, depth=0.16)
        cx, cz = 7.5, GH + FH * 2 + 1.6
        b.cyl(0.78, 0.1, (cx, 0.32, cz), "brass_polished", n=24, axis="Y", bevel=0.02, seg=1)
        b.cyl(0.68, 0.04, (cx, 0.42, cz), "plastic_white", n=24, axis="Y", bevel=0)
        for k in range(12):
            ang = k * math.pi / 6
            b.box((0.05, 0.02, 0.12 if k % 3 == 0 else 0.06), (cx + math.cos(ang) * 0.56, 0.465, cz + math.sin(ang) * 0.56),
                  "metal_black", bevel=0, rot=(0, -ang + math.pi / 2, 0))
        b.box((0.04, 0.02, 0.5), (cx + 0.12, 0.475, cz + 0.2), "metal_black", bevel=0, rot=(0, -0.5, 0))
        b.box((0.04, 0.02, 0.36), (cx - 0.14, 0.48, cz - 0.07), "metal_black", bevel=0, rot=(0, 1.1, 0))
        b.cyl(0.05, 0.04, (cx, 0.47, cz), "metal_black", n=8, axis="Y", bevel=0)
        # the roof fascia
        b.span(-10.05, 10.05, -0.04, 0.32, H - 0.12, H + 0.62, trim, bevel=0.03, seg=1, sub=(2.4, 0, 0))
    F.parapet(b, W, D, H, 0.6, wall, coping="concrete_coping")
    z = H
    R.gravel_bed(b, -9.6, -4.2, -5.6, 5.6, z, mat="gravel_light")
    R.gravel_bed(b, 6.2, 9.6, -5.6, 5.0, z, mat="gravel_light")
    R.membrane_wear(b, W, D, z, "of_r", n=5, keep_out=[(-7.0, 0, 6.0, 12.0), (8.0, 0, 4.0, 12.0), (1.0, -1.0, 9.4, 5.4)])
    # the mechanical penthouse with louvres, a door and the SAVINGS sign
    px0, px1, py0, py1 = -3.6, 5.2, -3.4, 1.4
    ph = 3.0
    b.span(px0, px1, py0, py1, z, z + ph, wall, bevel=0.05, seg=2, sub=(1.6, 1.6, 1.5))
    b.span(px0 - 0.12, px1 + 0.12, py0 - 0.12, py1 + 0.12, z + ph, z + ph + 0.16, trim, bevel=0.04, seg=1)
    b.span(px0 - 0.05, px1 + 0.05, py0 - 0.05, py1 + 0.05, z + ph + 0.16, z + ph + 0.2, "roof_light", bevel=0)
    zp = z + ph + 0.2
    R.exhaust_fan(b, px0 + 1.5, (py0 + py1) / 2 - 0.4, zp, r=0.38)
    R.exhaust_fan(b, px1 - 1.8, py0 + 1.1, zp, r=0.3)
    R.vent_pipe(b, px0 + 3.6, py0 + 0.7, zp, h=0.5, cap="goose")
    R.roof_drain(b, px1 - 0.6, py0 + 0.5, zp)
    for k in range(9):
        b.box((3.2, 0.06, 0.1), (px0 + 2.2, py1 + 0.02, z + 0.5 + k * 0.24), "metal_galvdark", bevel=0, rot=(0.5, 0, 0))
    b.span(px0 + 0.55, px0 + 3.85, py1 - 0.02, py1 + 0.04, z + 0.35, z + 0.42, "metal_galvdark", bevel=0)
    b.span(px0 + 0.55, px0 + 3.85, py1 - 0.02, py1 + 0.04, z + 2.6, z + 2.67, "metal_galvdark", bevel=0)
    with b.at((px1, (py0 + py1) / 2, z), rz=-math.pi / 2):
        b.box((1.0, 0.12, 2.2), (0, 0.0, 1.12), "metal_dark", bevel=0.015, seg=1)
        b.box((0.86, 0.06, 2.05), (0, 0.05, 1.07), "metal_beige", bevel=0.015, seg=1)
        b.box((1.4, 0.8, 0.1), (0, 0.42, 0.05), "concrete_step", bevel=0.02, seg=1)
        F.wall_lamp(b, 0.75, 2.4, mat="metal_black", style="cage")
    # the sign on a steel frame above the penthouse front
    sx0, sx1 = px0 + 0.2, px1 - 0.2
    for k in range(4):
        x = sx0 + (sx1 - sx0) * k / 3
        b.box((0.12, 0.12, 1.75), (x, py1 - 0.2, z + ph + 0.2 + 0.87), "metal_dark", bevel=0)
    b.box((sx1 - sx0 + 0.2, 0.1, 0.1), ((sx0 + sx1) / 2, py1 - 0.2, z + ph + 0.4), "metal_dark", bevel=0)
    b.box((sx1 - sx0 + 0.2, 0.1, 0.1), ((sx0 + sx1) / 2, py1 - 0.2, z + ph + 1.9), "metal_dark", bevel=0)
    with b.at(((sx0 + sx1) / 2, py1 - 0.06, z + ph + 1.15)):
        F.text(b, "SAVINGS", 1.15, 0.14, "lacquer_navy", at=(0, -0.06, 0), font=F.FONT_SANS, spacing=1.05)
        F.text(b, "SAVINGS", 1.145, 0.0, "neon_white", at=(0, 0.012, 0), font=F.FONT_SANS, spacing=1.05)
    cooling_tower(b, -6.6, 1.6, z, w=2.4, l=2.4, h=2.0)
    R.wet_patch(b, -6.6, 1.6, z, 1.6, mat="roof_grey", seed="of_wp", wet=0.7)
    R.ac_unit(b, 7.6, -3.2, z, rot=math.pi / 2, w=2.0, d=1.3, h=1.05, seed="of_ac1", fans=2)
    R.ac_unit(b, 7.6, 0.4, z, rot=math.pi / 2, w=1.8, d=1.2, h=1.0, seed="of_ac2", fans=1)
    R.duct(b, [(6.9, -3.2, z + 0.7), (5.6, -3.2, z + 0.7)], w=0.6, h=0.5, stands_z=z)
    R.duct(b, [(6.9, 0.4, z + 0.7), (5.6, 0.4, z + 0.7)], w=0.5, h=0.4, stands_z=z)
    mast(b, -8.4, -4.6, z, h=5.5)
    for x in (-7.5, -1.5, 3.5):
        davit(b, x, FY - 1.0, z)
    R.pavers(b, [(-3.9, 2.4), (-9.0, 2.4)], z, seed="of_pv")
    R.pavers(b, [(5.8, -1.0), (5.8, 4.8)], z, seed="of_pv2")
    R.satellite_dish(b, 8.6, 4.4, z, r=0.6, yaw=math.pi * 0.85, tilt=0.55, mount="pole")
    R.satellite_dish(b, -9.0, -1.5, z, r=0.45, yaw=math.pi * 0.7, tilt=0.6, mount="pole")
    R.roof_hatch(b, -4.8, -4.6, z)
    for k, (vx, vy) in enumerate(((-5.0, 4.4), (2.0, 3.6), (-2.0, -4.6), (8.9, -5.2))):
        R.vent_pipe(b, vx, vy, z, h=r.uniform(0.5, 0.9), cap=("goose", "cone", "flat", "cone")[k])
    R.exhaust_fan(b, 1.4, 3.6, z, r=0.42)
    R.roof_drain(b, 0.0, -5.2, z)
    R.roof_extras(b, W, D, H, "of_rx", keep_out=[(0.8, -1.0, 9.4, 5.4), (-6.6, 1.6, 3.4, 3.4), (7.6, -1.4, 2.4, 5.6),
                                                (-8.4, -4.6, 1.5, 1.5), (0, 5.0, 20, 2.0)], n=0.7, ladder=False)
    G.party_wall(b, "left", W, D, H, wall, "of_pwl")
    G.party_wall(b, "right", W, D, H, wall, "of_pwr")
    back_wall_life(b, W, H, wall, "of_b", door_a=7.4, pipes=(-9.6, 9.6), condensers=((-4.5, 3.0),))
    G.back_details(b, W, H, wall, "of_bd", vents=3, roll_door=(4.2, 2.6))
    preview_views(b, W, H)


# --------------------------------------------------------------------------- #
# bldg_market_12m: Delgado's Market
# --------------------------------------------------------------------------- #

def bldg_market_12m(b):
    """Two floors of pink stucco: Delgado's Market, a green lacquer front with hand-painted window signs,
    tiered crates of fruit and vegetables under a green-and-white awning, bananas and a chilli ristra, a
    bucket stand of flowers, shelves, coolers and piñatas inside; the Delgados' flat upstairs (curtains,
    flower boxes, an AC) and their roof garden of tomatoes, washing and plastic chairs."""
    r = rng("market")
    W, GH, FH = 12.0, 4.2, 3.2
    H = GH + FH
    wall, trim, deep = "stucco_pink", "stucco_trimwhite", "stucco_deepmint"
    sh = shop("front", -5.35, 5.35, 3.45, 3.6, floor="glaze_white")
    ups = upper("front", (-3.7, 0.0, 3.7), GH + 0.7, GH + 2.45, 1.3, r, depth=0.26)
    ops = [sh] + ups + [F.Opening("back", 2.6, 3.6, 0.0, 2.25, depth=0.18, back="metal_dark", kind="door")]
    ops += row("back", (-3.0, 0.0), 1.3, 2.25, 1.0, r=r) + row("back", (-3.6, 0.0, 3.6), GH + 0.7, GH + 2.45, 1.0, r=r)
    F.mass(b, W, D, H, wall, "roof_light", ops, z_cuts=(GH,), seed="market")
    for sx in (-1, 1):
        x = sx * (W / 2 - 0.21)
        b.span(x - 0.22, x + 0.22, FY - 0.02, FY + 0.1, 0.0, H + 0.62, deep, bevel=0.03, seg=2, sub=(0, 0, 3.0))
        b.span(x - 0.26, x + 0.26, FY - 0.02, FY + 0.14, 0.0, 0.62, "glaze_green", bevel=0.03, seg=2)
    with F.face_frame(b, "front", W, D):
        G.storefront(b, sh, [(-5.35, -0.85, "window"), (-0.85, 0.85, "door2"), (0.85, 5.35, "window")],
                     frame="lacquer_green", bulkhead="glaze_green", leaf="lacquer_green", handle="chrome_bright",
                     kick="chrome_bright", transom_h=0.45, sill="glaze_white", interior=grocery_interior(),
                     seed="mk_sf", mull=1.5)
        # hand-painted window signs on the glass
        yg = -0.34 + 0.07
        for txt, size, mat, x, zz in (("FRUTAS Y VERDURAS", 0.2, "paint_red", -3.1, 2.62),
                                      ("aguas frescas · tortas", 0.14, "paint_green", -3.1, 2.34),
                                      ("OPEN 7 DAYS", 0.22, "paint_red", 3.1, 2.62),
                                      ("TORTILLAS · PAN DULCE", 0.14, "paint_yellow", 3.1, 2.34),
                                      ("ICE COLD DRINKS", 0.13, "paint_blue", 3.9, 1.72)):
            F.text(b, txt, size, 0.0, mat, at=(x, yg, zz), font=F.FONT_SANS)
        b.ext([(x * 0.34 - 4.3, z_ * 0.34 + 1.78) for x, z_ in
               [(math.cos(math.pi / 2 + k * math.pi / 8) * (1.0 if k % 2 == 0 else 0.72),
                 math.sin(math.pi / 2 + k * math.pi / 8) * (1.0 if k % 2 == 0 else 0.72)) for k in range(16)]],
              yg - 0.004, yg, "paint_yellow", axis="Y", bevel=0)
        F.text(b, "AVOCADOS", 0.06, 0.0, "paint_red", at=(-4.3, yg + 0.002, 1.84))
        F.text(b, "3 x $1", 0.08, 0.0, "paint_red", at=(-4.3, yg + 0.002, 1.73))
        b.ext([(math.cos(2 * math.pi * k / 14) * 0.36 + 2.0, math.sin(2 * math.pi * k / 14) * 0.17 + 1.75) for k in range(14)],
              yg - 0.004, yg, "paint_blue", axis="Y", bevel=0)
        F.text(b, "LOTTO", 0.13, 0.0, "paint_white", at=(2.0, yg + 0.002, 1.74))
        # the awning with a solid green valance lettered in white
        F.awning(b, -5.5, 5.5, 3.6, 1.5, 0.6, ("fabric_green", "fabric_white"), "mk_aw", valance=0.3, scallop=0.0,
                 stripe_w=0.38)
        b.span(-5.5, 5.5, 1.508, 1.515, 2.72, 3.0, "fabric_green", bevel=0)
        F.text(b, "FRUTAS  ·  VERDURAS  ·  ABARROTES  ·  CARNICERÍA", 0.14, 0.0, "paint_white", at=(0.0, 1.518, 2.85))
        awning_drip(b, -5.5, 5.5, 1.5, wet=0.6)
        F.sign_board(b, 0.0, 3.92, 6.4, 0.42, "DELGADO'S MARKET", board="stucco_trimcream", letters="paint_green",
                     depth=0.08)
        # the produce out front
        produce_stand(b, -5.55, -1.85, "mk_ps1", kinds=(0, 1, 2, 3, 4, 7, 8, 9))
        produce_stand(b, 1.85, 5.55, "mk_ps2", kinds=(5, 6, 10, 11, 0, 7, 2, 4))
        b.span(-1.75, -0.98, 0.15, 0.95, SW, SW + 0.38, "wood_dark", bevel=0.02, seg=1)
        for k in range(5):
            b.ellipsoid(0.17, (-1.55 + (k % 2) * 0.36, 0.35 + (k // 2) * 0.24, SW + 0.5 + (k // 4) * 0.12), "plastic_green",
                        scale=(1.25, 1.0, 0.95), n=10, rings=6)
        b.cyl(0.17, 0.02, (-1.18, 0.82, SW + 0.62), "plastic_red", n=12, axis="Y", bevel=0, rot=(0, 0, 0.3))
        flower_buckets(b, 1.38, 0.5, SW, "mk_fl")
        for x in (-3.7, 3.7):
            banana_bunch(b, x, 1.42, 2.98, f"mk_bn{x}")
        ristra(b, -1.05, 0.25, 3.52, 1.2, "mk_rs")
        ristra(b, 1.05, 0.25, 3.52, 1.0, "mk_rs2")
        G.door_mat(b, 0.0, 1.7, SW, text="BIENVENIDOS")
        G.wet_strip(b, -0.9, 0.9, 0.55, 0.4, SW + 0.007, wet=0.7)
        G.sconce(b, -5.75, 2.4, style="globe", mat="chrome_bright", y=0.1)
        # the flat upstairs
        for i, op in enumerate(ups):
            st = dict(head="hood", mullions="cross", life=(0.42, 0.85, 0.3)[i], wall=wall, curtains=True,
                      curtain_mat=("fabric_curtainred", "fabric_white", "fabric_curtainblue")[i])
            if i != 1:
                st.update(flowers=True, bloom=("foliage_flowerred", "foliage_floweryellow")[i // 2])
            else:
                st.update(ac=True)
            G.window(b, op, f"mk_w{i}", trim, frame="lacquer_white", style=st)
        b.sweep([(-o, u) for o, u in F.PROFILES["band"]], [(-W / 2 + 0.43, 0.0, GH - 0.05), (W / 2 - 0.43, 0.0, GH - 0.05)],
                trim)
        G.laundry_line(b, (-3.0, 0.35, GH + 2.72), (-0.7, 0.35, GH + 2.68), "mk_l1")
        b.tube([(-5.3, 0.0, GH + 2.9), (-5.3, 0.45, GH + 2.9)], 0.02, "metal_black", sides=4)
        b.cyl(0.005, 0.35, (-5.3, 0.45, GH + 2.55), "fabric_cream", n=3, bevel=0, cap=False)
        b.cyl(0.15, 0.2, (-5.3, 0.45, GH + 2.35), "brick_terracotta", n=8, r2=0.18, bevel=0)
        plants.puff_bush(b, (-5.3, 0.45, GH + 2.2), 0.24, 0.4, "mk_hp", greens="ivy", flowers="foliage_bougpink", n=3,
                         flower_n=5, subdiv=0)
    F.cornice(b, W, D, H - 0.3, trim, kind="cornice")
    b0 = H + 0.62
    shape = [(-W / 2, b0), (-3.8, b0), (-3.8, b0 + 0.35)]
    for k in range(1, 12):
        x = -3.8 + 7.6 * k / 12
        shape.append((x, b0 + 0.35 + 0.78 * math.cos(math.pi * x / 7.6)))
    shape += [(3.8, b0 + 0.35), (3.8, b0), (W / 2, b0)]
    F.parapet(b, W, D, H, 0.62, wall, front_shape=shape)
    with F.face_frame(b, "front", W, D):
        b.span(-3.2, 3.2, -0.01, 0.03, H + 0.35, H + 1.32, "stucco_trimcream", bevel=0.02, seg=1)
        F.text(b, "DELGADO'S", 0.74, 0.0, "paint_red", at=(0.0, 0.034, H + 0.86), font=F.FONT_SERIF)
        F.text(b, "DESDE 1978", 0.13, 0.0, "paint_green", at=(0.0, 0.034, H + 0.47), font=F.FONT_SANS)
        for sx in (-1, 1):
            b.cyl(0.14, 0.03, (sx * 2.9, 0.026, H + 0.84), "paint_red", n=10, axis="Y", bevel=0)
    # the painted mural on the right side wall
    with F.face_frame(b, "right", W, D):
        b.span(-3.6, 3.6, -0.01, 0.012, 1.0, 5.6, "stucco_trimcream", bevel=0, sub=(1.8, 0, 1.6))
        b.cyl(0.95, 0.02, (-1.8, 0.0, 3.6), "paint_yellow", n=20, axis="Y", bevel=0)
        b.cyl(0.72, 0.022, (-1.8, 0.002, 3.6), "plastic_orange", n=20, axis="Y", bevel=0)
        b.ext([(math.cos(math.pi * k / 10) * 0.9 + 1.4, -math.sin(math.pi * k / 10) * 0.9 + 4.2) for k in range(11)],
              -0.005, 0.02, "plastic_green", axis="Y", bevel=0)
        b.ext([(math.cos(math.pi * k / 10) * 0.76 + 1.4, -math.sin(math.pi * k / 10) * 0.76 + 4.2) for k in range(11)],
              0.0, 0.024, "plastic_red", axis="Y", bevel=0)
        for k in range(5):
            b.box((0.05, 0.01, 0.1), (1.4 - 0.4 + k * 0.2, 0.025, 4.0 - 0.15 * (k % 2)), "plastic_black", bevel=0)
        F.text(b, "¡FRESCO!", 0.55, 0.0, "paint_green", at=(0.0, 0.016, 2.05), font=F.FONT_SANS)
        F.text(b, "DELGADO'S · DESDE 1978", 0.2, 0.0, "paint_red", at=(0.0, 0.016, 1.45), font=F.FONT_SANS)
    z = H
    R.membrane_wear(b, W, D, z, "mk_r", n=6, keep_out=[(-2.6, 2.6, 6.0, 4.0), (2.6, -3.6, 4.0, 3.0)])
    # refrigeration condensers for the coolers, a water heater, vents
    R.ac_unit(b, 3.0, -4.2, z, rot=0.0, w=1.8, d=1.1, h=0.95, seed="mk_ac1", fans=2)
    R.condenser(b, 3.4, -2.6, z, rot=0.0, seed="mk_c2")
    R.wet_patch(b, 4.6, -4.8, z, 0.7, mat="roof_light", seed="mk_wp")
    R.condenser(b, -4.8, -4.7, z, seed="mk_c1")
    b.cyl(0.32, 1.25, (-1.6, -4.6, z), "metal_white", n=12, bevel=0.03, seg=1)
    b.cyl(0.06, 0.6, (-1.6, -4.6, z + 1.25), "metal_galvdark", n=6, bevel=0)
    b.cyl(0.14, 0.1, (-1.6, -4.6, z + 1.85), "metal_galvdark", n=6, r2=0.0, bevel=0)
    R.exhaust_fan(b, 0.6, -1.6, z, r=0.36)
    R.skylight(b, -2.2, -1.6, z, w=1.0, l=1.0, kind="dome")
    R.roof_hatch(b, 4.6, 0.6, z)
    R.satellite_dish(b, 5.0, 4.8, z, r=0.4, yaw=math.pi, tilt=0.65, mount="pole")
    R.antenna(b, -5.0, -1.8, z, h=2.4)
    for k, (vx, vy) in enumerate(((1.8, 0.4), (-4.2, 0.8), (5.0, -0.8))):
        R.vent_pipe(b, vx, vy, z, h=r.uniform(0.4, 0.8), cap=("goose", "cone", "flat")[k])
    R.roof_drain(b, -0.4, -5.0, z)
    # the family's roof garden: tomatoes and chillies in buckets, a lemon tree, washing, chairs, an umbrella
    R.pavers(b, [(-5.0, 1.6), (0.4, 1.6), (0.4, 4.6)], z, seed="mk_pv")
    for k, (px, py) in enumerate(((-5.2, 4.9), (-4.5, 4.9), (-3.8, 4.9), (-3.1, 4.9), (-5.2, 4.2))):
        bucket_plant(b, px, py, z, f"mk_bk{k}", mat=("plastic_orange", "plastic_white", "plastic_blue")[k % 3],
                     fruit="plastic_red" if k % 3 != 2 else "plastic_green", h=0.55 + 0.1 * (k % 2))
    b.cyl(0.32, 0.5, (2.0, 4.6, z), "brick_terracotta", n=10, r2=0.36, bevel=0.02, seg=1)
    b.tube([(2.0, 4.6, z + 0.5), (2.05, 4.6, z + 1.3)], 0.035, "bark_brown", sides=5)
    plants.puff_bush(b, (2.0, 4.6, z + 1.1), 0.55, 0.85, "mk_lemon", greens="shrub", flowers="plastic_yellow", n=4,
                     flower_n=10)
    for px in (-0.6, 4.4):
        b.cyl(0.03, 2.0, (px, 2.6, z), "metal_galv", n=5, bevel=0)
        b.box((0.4, 0.04, 0.04), (px, 2.6, z + 1.95), "metal_galv", bevel=0)
    G.laundry_line(b, (-0.58, 2.6, z + 1.9), (4.38, 2.6, z + 1.9), "mk_rl", n=8)
    plastic_chair(b, -2.6, 2.6, z, rot=0.4, mat="plastic_white")
    plastic_chair(b, -1.6, 3.4, z, rot=-0.8, mat="plastic_red")
    b.cyl(0.35, 0.04, (-2.2, 3.4, z + 0.7), "plastic_white", n=10, bevel=0)
    b.cyl(0.03, 0.7, (-2.2, 3.4, z), "plastic_white", n=4, bevel=0)
    R.umbrella(b, -2.2, 3.4, z, r=1.0, mats=("fabric_yellow", "fabric_white"), h=2.1)
    R.roof_extras(b, W, D, H, "mk_rx", keep_out=[(-2.6, 3.0, 6.4, 4.4), (3.1, -3.4, 2.4, 3.0), (2.0, 4.6, 1.2, 1.2),
                                                (1.7, 2.6, 6.0, 0.6)], n=0.6)
    G.party_wall(b, "left", W, D, H, wall, "mk_pwl")
    with F.face_frame(b, "right", W, D):
        b.box((0.4, 0.06, 0.3), (4.8, 0.03, 5.4), "metal_galvdark", bevel=0.01, seg=1)
        for i in range(4):
            b.box((0.34, 0.02, 0.025), (4.8, 0.065, 5.3 + i * 0.065), "metal_galv", bevel=0, rot=(0.5, 0, 0))
        G.stain(b, 4.8, 5.24, 0.3, 1.2, wall, grime=0.7)
        b.tube([(-4.6, 0.04, 0.5), (-4.6, 0.04, H - 0.4), (-4.0, 0.04, H - 0.2)], 0.025, "metal_galvdark", sides=5)
        for k, x in enumerate((-5.2, 4.2, 5.3)):
            G.stain(b, x, H - 0.1, 0.45, 2.2 + 0.6 * k, wall, grime=0.55)
    back_wall_life(b, W, H, wall, "mk_b", door_a=3.1, pipes=(-5.6, 5.6), condensers=())
    G.back_details(b, W, H, wall, "mk_bd", ac_units=((-3.6, GH + 0.75),), vents=2)
    preview_views(b, W, H)


GENERATORS = {
    "bldg_deco_16m": bldg_deco_16m,
    "bldg_loft_16m": bldg_loft_16m,
    "bldg_office_20m": bldg_office_20m,
    "bldg_market_12m": bldg_market_12m,
}
