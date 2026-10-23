"""Boulevard buildings (v3 detail pass): facade along X facing +Y, 12 m deep (y in [-6, 6]), origin at the
ground centre. Road level is z = 0; the sidewalk in front is at z = 0.15, so thresholds sit at 0.15.

v3: every shop is one big opening with a storefront assembly (gold, lacquer or chrome frames, marble or
glazed-tile bulkheads, see-through glass_shop panes) in front of a furnished interior; upper windows have
glass_window panes with a small room behind; sconces, plaques, posters, menus, door mats, topiaries,
flower boxes, drip stains and wet zones (COLOR_0.A); party walls carry ghost signs and exposed brick;
backs have fire escapes, ACs and service doors.
"""

import math

from mathutils import Vector

from .core import rng
from . import facade as F
from . import facade3 as G
from . import plants
from . import roofs as R

D = 12.0
FY = D / 2
SW = 0.15          # sidewalk level at the facade

WIN_BACKS = ("window_warm", "window_warm", "window_amber", "window_dim", "window_cool")
ROOM_BACKS = ("window_room", "window_room", "window_warm", "window_amber", "window_roomcool", "window_dim")


def win_back(r):
    return r.choice(WIN_BACKS)


def row(face, xs, z0, z1, w, depth=0.22, r=None, **opts):
    """Opaque lit-at-night windows for backs and far faces (window_* panes, no interior)."""
    out = []
    for x in xs:
        out.append(F.Opening(face, x - w / 2, x + w / 2, z0, z1, depth=depth, back=win_back(r) if r else "window_warm",
                             kind="window", opts=dict(opts)))
    return out


def upper(face, xs, z0, z1, w, r, depth=0.24, deep=0.9, **opts):
    """Street-side windows: a room behind a glass_window pane (filled by facade3.window)."""
    out = []
    for x in xs:
        back = r.choice(ROOM_BACKS)
        o = dict(deep=deep, interior=back, interior_floor="wood_floor", interior_ceiling="window_ceiling")
        o.update(opts)
        out.append(F.Opening(face, x - w / 2, x + w / 2, z0, z1, depth=depth, back=back, kind="window", opts=o))
    return out


def shop(face, a0, a1, z1, deep, back="window_shopwall", floor="marble_white", ceiling="window_ceiling", depth=0.34,
         z0=SW):
    return F.Opening(face, a0, a1, z0, z1, depth=depth, back=back, kind="shop",
                     opts=dict(deep=deep, interior=back, interior_floor=floor, interior_ceiling=ceiling, soft=True))


def plinth(b, spans, h, mat, depth=0.05, z0=0.0):
    """Polished base band on the wall pieces between openings (frame space)."""
    for a0, a1 in spans:
        if a1 - a0 > 0.05:
            b.span(a0, a1, -0.01, depth, z0, z0 + h, mat, bevel=0.015, seg=1)
            b.span(a0, a1, -0.01, depth + 0.02, z0 + h, z0 + h + 0.04, mat, bevel=0.012, seg=1)


def pilaster(b, a, z0, z1, w, mat, cap=None, base=None, depth=0.12):
    """Flat pilaster with a moulded base and capital (frame space)."""
    b.span(a - w / 2, a + w / 2, -0.01, depth, z0, z1, mat, bevel=0.02, seg=1, sub=(0, 0, 2.0))
    bm_ = base or mat
    b.span(a - w / 2 - 0.05, a + w / 2 + 0.05, -0.01, depth + 0.05, z0, z0 + 0.35, bm_, bevel=0.02, seg=1)
    cm = cap or mat
    b.span(a - w / 2 - 0.04, a + w / 2 + 0.04, -0.01, depth + 0.04, z1 - 0.12, z1, cm, bevel=0.02, seg=1)
    b.span(a - w / 2 - 0.08, a + w / 2 + 0.08, -0.01, depth + 0.08, z1, z1 + 0.08, cm, bevel=0.02, seg=1)


def awning_drip(b, a0, a1, y_edge, wet=0.75):
    """Damp sidewalk band under an awning's front edge (frame space; the sidewalk is at SW)."""
    G.wet_strip(b, a0, a1, y_edge + 0.05, 0.35, SW + 0.007, wet=wet)
def corner_pilasters(b, W, H, mat, w=0.42, d=0.1, cap="cornice", base_h=0.6, base_mat=None, z0=0.0):
    for sx in (-1, 1):
        x = sx * (W / 2 - w / 2 + 0.01)
        b.span(x - w / 2, x + w / 2, FY - 0.02, FY + d, z0, H, mat, bevel=0.03, seg=2, sub=(0, 0, 3.0))
        b.span(x - w / 2 - 0.04, x + w / 2 + 0.04, FY - 0.02, FY + d + 0.04, z0, z0 + base_h, base_mat or mat,
               bevel=0.03, seg=2)


def back_wall_life(b, W, H, wall, seed, door_a=None, pipes=(), condensers=(), meter=True, lamp=True):
    """Service details on the back (frame: back face)."""
    r = rng(seed)
    with F.face_frame(b, "back", W, D):
        for a in pipes:
            F.drainpipe(b, a, 0.0, H + 0.3)
        for (a, z) in condensers:
            # condenser on a wall bracket
            b.box((0.9, 0.08, 0.06), (a, 0.25, z - 0.05), "metal_galvdark", bevel=0)
            for sx in (-1, 1):
                b.box((0.05, 0.5, 0.05), (a + sx * 0.38, 0.25, z - 0.05), "metal_galvdark", bevel=0)
            with b.at((a, 0.3, z)):
                R.condenser(b, 0, 0, 0, rot=0.0, s=0.75, seed=f"{seed}c{a}")
            b.tube([(a + 0.3, 0.1, z + 0.3), (a + 0.6, 0.05, z + 0.3), (a + 0.6, 0.05, z + 1.2)], 0.02, "metal_black",
                   sides=5)
        if meter:
            ma = r.uniform(-W / 2 + 1.0, W / 2 - 1.0)
            b.box((0.6, 0.18, 0.8), (ma, 0.09, 1.4), "metal_galvdark", bevel=0.02, seg=1)
            b.box((0.5, 0.04, 0.3), (ma, 0.19, 1.5), "glass_window", bevel=0)
            b.tube([(ma, 0.08, 1.8), (ma, 0.08, H - 0.5)], 0.03, "metal_galvdark", sides=6)
        if lamp and door_a is not None:
            F.wall_lamp(b, door_a + 0.8, 2.6, mat="metal_black", style="cage")


def fire_escape(b, a0, a1, levels, H, seed, mat="metal_black"):
    """Fire escape on the back (frame: back face): platforms at each level with railings and ladders."""
    r = rng(seed)
    dep = 1.0
    for i, z in enumerate(levels):
        b.span(a0, a1, 0.05, dep, z - 0.05, z, mat, bevel=0)
        for k in range(int((a1 - a0) / 0.35)):
            b.box((0.03, dep - 0.1, 0.012), (a0 + 0.1 + k * 0.35, dep / 2 + 0.02, z + 0.005), mat, bevel=0)
        rail = [(a0, 0.05, z + 1.0), (a0, dep, z + 1.0), (a1, dep, z + 1.0), (a1, 0.05, z + 1.0)]
        b.tube(rail, 0.02, mat, sides=4)
        b.tube([(p[0], p[1], z + 0.5) for p in rail], 0.012, mat, sides=3)
        for x in (a0, a1):
            b.cyl(0.018, 1.0, (x, dep, z), mat, n=4, bevel=0, cap=False)
        for k in range(1, int((a1 - a0) / 1.4)):
            b.cyl(0.015, 1.0, (a0 + k * (a1 - a0) / int((a1 - a0) / 1.4), dep, z), mat, n=4, bevel=0, cap=False)
        for sx in (a0 + 0.1, a1 - 0.1):
            b.tube([(sx, 0.05, z - 0.6), (sx, dep - 0.05, z - 0.05)], 0.02, mat, sides=4)
        # stair to the level below
        if i > 0:
            zb = levels[i - 1]
            xs, xe = (a1 - 0.3, a0 + 0.9) if i % 2 else (a0 + 0.3, a1 - 0.9)
            for sy in (0.25, 0.7):
                b.tube([(xs, sy, zb + 0.02), (xe, sy, z - 0.02)], 0.02, mat, sides=3)
            n = int(abs(z - zb) / 0.3)
            for k in range(1, n):
                t = k / n
                b.box((0.18, 0.5, 0.02), (xs + (xe - xs) * t, 0.47, zb + (z - zb) * t), mat, bevel=0)
    # drop ladder at the bottom
    z = levels[0]
    for sx in (a1 - 0.6, a1 - 0.25):
        b.cyl(0.015, 1.6, (sx, dep - 0.08, z - 1.6), mat, n=4, bevel=0)
    for k in range(6):
        b.box((0.37, 0.025, 0.025), (a1 - 0.425, dep - 0.08, z - 1.5 + k * 0.27), mat, bevel=0)


def topiary_pot(b, x, y, z, seed, h=1.5, pot="concrete_planter", subdiv=2):
    """Tall cone-and-ball topiary in a rounded stone pot (for building entrances)."""
    b.lathe([(0.0, 0.0), (0.24, 0.0), (0.27, 0.05), (0.3, 0.45), (0.34, 0.52), (0.34, 0.58), (0.0, 0.58)], (x, y, z),
            pot, n=14)
    b.cyl(0.28, 0.02, (x, y, z + 0.55), "soil_pot", n=12, bevel=0)
    b.cyl(0.03, h * 0.5, (x, y, z + 0.55), "bark_brown", n=5, bevel=0)
    for k, (zz, rr) in enumerate(((0.55 + h * 0.28, 0.3), (0.55 + h * 0.55, 0.24), (0.55 + h * 0.78, 0.17))):
        vs = b.blob((x, y, z + zz), rr, "foliage_topiary", seed=f"{seed}{k}", subdiv=subdiv, amp=0.1, freq=4.5)
        b.sway(vs, lambda co: 0.15)


def bulb(b, p, mat="neon_bulb", r=0.04):
    return b.octa(p, r * 1.15, mat)


def bulb_line(b, p0, p1, spacing=0.34, r=0.035, mat="neon_bulb"):
    p0, p1 = Vector(p0), Vector(p1)
    n = max(1, int((p1 - p0).length / spacing))
    for i in range(n + 1):
        bulb(b, tuple(p0.lerp(p1, i / n)), mat, r)


def poster_case(b, a, z, w, h, title, colours, seed, frame="gold_trim"):
    """Framed film poster with chaser bulbs (frame space)."""
    b.box((w + 0.16, 0.12, h + 0.16), (a, 0.06, z), frame, bevel=0.03, seg=1)
    b.box((w, 0.02, h), (a, 0.125, z), colours[0], bevel=0)
    b.box((w * 0.9, 0.02, h * 0.45), (a, 0.13, z + h * 0.12), colours[1], bevel=0)
    b.cyl(w * 0.22, 0.02, (a + w * 0.15, 0.135, z + h * 0.25), colours[2], n=10, axis="Y", bevel=0)
    F.text(b, title, w * 0.13, 0.0, "paint_white", at=(a, 0.142, z - h * 0.32), font=F.FONT_SANS)
    for k in range(5):
        bulb(b, (a - w / 2 - 0.04, 0.15, z - h / 2 + h * k / 4), r=0.03)
        bulb(b, (a + w / 2 + 0.04, 0.15, z - h / 2 + h * k / 4), r=0.03)


def marquee(b, a0, a1, z0, z1, depth, lines, seed, crown=None, wall_y=0.0):
    """Cinema marquee (frame space): a projecting box with rounded front corners, white letter boards
    on three sides, neon edge tubes, a bulb-studded soffit, support rods back to the facade."""
    w = a1 - a0
    ac = (a0 + a1) / 2
    h = z1 - z0
    poly = []
    rr = 0.6
    for (cx, cy, st) in ((a1 - rr, depth - rr, 0), (a0 + rr, depth - rr, 90)):
        for i in range(5):
            ang = math.radians(st + 90 * i / 4)
            poly.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    poly = [(a1, wall_y)] + poly + [(a0, wall_y)]
    b.ext(poly, z0, z1, "metal_red", axis="Z", bevel=0.04, seg=2)
    # top cap and soffit
    cap = [(x + (0.06 if x > ac else -0.06) * (1 if abs(x - ac) > 0.1 else 0), y + (0.06 if y > depth / 2 else 0)) for x, y in poly]
    b.ext(cap, z1, z1 + 0.12, "metal_red", axis="Z", bevel=0.03, seg=1)
    # letter boards: front and both cheeks
    bh = h * 0.62
    bz = z0 + h * 0.5
    b.span(a0 + rr, a1 - rr, depth - 0.01, depth + 0.04, bz - bh / 2, bz + bh / 2, "paint_white", bevel=0.01, seg=1)
    for sx in (-1, 1):
        x = a0 - 0.02 if sx < 0 else a1 + 0.02
        b.span(x - 0.025, x + 0.025, 0.25, depth - rr, bz - bh / 2, bz + bh / 2, "paint_white", bevel=0.01, seg=1)
    for i, line in enumerate(lines[:2]):
        zz = bz + bh * 0.25 - i * bh * 0.5
        F.text(b, line, bh * (0.3 if i == 0 else 0.46), 0.0, "metal_black", at=(ac, depth + 0.045, zz),
               font=F.FONT_SANS, spacing=1.25)
    for sx in (-1, 1):
        x = a0 - 0.051 if sx < 0 else a1 + 0.051
        with b.at((x, (depth - rr + 0.25) / 2, bz), rz=-sx * math.pi / 2):
            F.text(b, lines[-1].split()[0][:9], bh * 0.28, 0.0, "metal_black", at=(0, 0, 0.0), font=F.FONT_SANS)
    # neon edges
    for zz, m in ((z1 + 0.14, "neon_pink"), (z0 - 0.02, "neon_teal")):
        pts = [(x, y, zz) for x, y in poly[1:-1]]
        b.tube(pts, 0.03, m, sides=5)
    # chaser bulbs along the board edges and studded soffit
    bulb_line(b, (a0 + rr, depth + 0.06, bz + bh / 2 + 0.06), (a1 - rr, depth + 0.06, bz + bh / 2 + 0.06), 0.25)
    bulb_line(b, (a0 + rr, depth + 0.06, bz - bh / 2 - 0.06), (a1 - rr, depth + 0.06, bz - bh / 2 - 0.06), 0.25)
    for row in range(3):
        y = 0.6 + row * (depth - 1.0) / 2
        for k in range(int((w - 0.6) / 0.7) + 1):
            bulb(b, (a0 + 0.3 + k * 0.7, y, z0 - 0.03), r=0.045)
    # rods to the facade
    for sx in (-1, 1):
        b.tube([(ac + sx * w * 0.35, depth - 0.3, z1 + 0.1), (ac + sx * w * 0.38, wall_y + 0.05, z1 + 2.2)], 0.03,
               "metal_black", sides=5)
    if crown:
        crown(b)


def blade_sign(b, a, z0, z1, letters, seed, face="metal_red", neon="neon_gold", edge="neon_pink", out=1.1, t=0.5):
    """Tall vertical sign projecting from the facade (frame space) with stacked neon letters on both sides."""
    h = z1 - z0
    prof = [(a - t / 2, 0.0), (a + t / 2, 0.0), (a + t / 2, out - 0.25), (a + t * 0.3, out - 0.05), (a, out),
            (a - t * 0.3, out - 0.05), (a - t / 2, out - 0.25)]
    b.ext(prof, z0, z1, face, axis="Z", bevel=0.04, seg=2)
    b.ext([(x + (0.04 if x > a else -0.04 if x < a else 0), y + 0.04) for x, y in prof], z1, z1 + 0.15, "metal_black",
          axis="Z", bevel=0.02, seg=1)
    n = len(letters)
    step = (h - 0.6) / n
    for i, ch in enumerate(letters):
        zz = z1 - 0.45 - step * (i + 0.5)
        for sx in (-1, 1):
            with b.at((a + sx * (t / 2 + 0.01), out * 0.5, zz), rz=-sx * math.pi / 2):
                F.text(b, ch, step * 0.72, 0.05, neon, at=(0, 0.025, 0), font=F.FONT_SANS)
    # neon outline and bulbs on the leading edge
    for sx in (-1, 1):
        x = a + sx * (t / 2 + 0.03)
        b.tube([(x, 0.15, z0 + 0.1), (x, out - 0.28, z0 + 0.1), (x, out - 0.28, z1 - 0.1), (x, 0.15, z1 - 0.1)], 0.025,
               edge, sides=5)
    bulb_line(b, (a, out + 0.04, z0 + 0.2), (a, out + 0.04, z1 - 0.2), spacing=0.3, r=0.045)
    # starburst on top
    zt = z1 + 0.15
    b.cyl(0.08, 0.6, (a, out * 0.45, zt), "metal_black", n=6, bevel=0)
    for k in range(8):
        ang = k * math.pi / 4
        b.tube([(a, out * 0.45, zt + 0.75), (a + math.cos(ang) * 0.45, out * 0.45, zt + 0.75 + math.sin(ang) * 0.45)],
               0.025, neon, sides=5)
    b.blob((a, out * 0.45, zt + 0.75), 0.12, neon, seed="star", subdiv=1, amp=0.0)


def chevrons(b, a, z, w, h, mat, n=3):
    """Art deco chevron relief panel (frame space)."""
    for k in range(n):
        zz = z - h / 2 + h * (k + 0.5) / n
        for sx in (-1, 1):
            b.box((w * 0.55, 0.05, h / n * 0.35), (a + sx * w * 0.22, 0.025, zz), mat, bevel=0,
                  rot=(0, sx * 0.45, 0))


def fruit_stand(b, a, y, z, seed):
    r = rng(seed)
    for k in range(2):
        with b.at((a + (k - 0.5) * 0.62, y, z), rx=-0.35):
            b.box((0.58, 0.42, 0.18), (0, 0, 0.6 + k * 0.0), "wood_light", bevel=0.015, seg=1)
            col = ("plastic_orange", "plastic_red", "plastic_yellow")[k]
            for i in range(4):
                for j in range(2):
                    b.blob((-0.2 + i * 0.13, -0.08 + j * 0.15, 0.72), 0.07, col, seed=f"{seed}{k}{i}{j}", subdiv=0,
                           amp=0.1)
    b.box((1.9, 0.5, 0.5), (a, y + 0.05, z + 0.25), "wood_dark", bevel=0.02, seg=1)


def rooftop_letters(b, word, x, y, z, size, neon, frame="metal_black", back="metal_red"):
    """Big rooftop sign: steel frame, catwalk, letters with neon faces (building space, facing +Y)."""
    w = len(word) * size * 0.78 + 0.6
    for k in range(int(w / 1.6) + 2):
        xx = x - w / 2 + w * k / (int(w / 1.6) + 1)
        b.box((0.12, 0.12, size + 1.2), (xx, y - 0.4, z + (size + 1.2) / 2), frame, bevel=0)
        b.box((0.1, 0.1, (size + 1.2) * 1.15), (xx, y - 1.1, z + (size + 1.2) * 0.42), frame, bevel=0, rot=(-0.55, 0, 0))
    for zz in (z + 0.9, z + size + 1.1):
        b.box((w, 0.1, 0.12), (x, y - 0.4, zz), frame, bevel=0)
    b.box((w + 0.3, 0.7, 0.05), (x, y - 0.4, z + 0.85), "metal_galvdark", bevel=0)
    with b.at((x, y, z + 1.0 + size / 2)):
        F.text(b, word, size, 0.25, back, at=(0, -0.15, 0), font=F.FONT_SANS, spacing=1.05)
        F.text(b, word, size * 0.995, 0.02, neon, at=(0, 0.0, 0), font=F.FONT_SANS, spacing=1.05)


def vinyl_sign(b, a, z, r, y_out=0.35, label="metal_red"):
    """A big record disc on stand-off brackets, flat to the facade so the high camera and the street both
    see it (frame space)."""
    for ang in (0.6, 2.5, 4.4):
        b.box((0.12, y_out, 0.12), (a + math.cos(ang) * r * 0.6, y_out / 2, z + math.sin(ang) * r * 0.6),
              "metal_black", bevel=0)
    with b.at((a, y_out, z)):
        b.cyl(r, 0.12, (0, 0, 0), "plastic_black", n=28, axis="Y", bevel=0.03, seg=2)
        for rr in (r * 0.55, r * 0.7, r * 0.85):
            b.ring(rr - 0.012, rr, 0.0, 0.125, (0, 0, 0), "metal_dark", n=28, rot=(-math.pi / 2, 0, 0))
        b.cyl(r * 0.36, 0.14, (0, 0, 0), label, n=20, axis="Y", bevel=0.01, seg=1)
        b.cyl(0.06, 0.16, (0, 0, 0), "metal_black", n=10, axis="Y", bevel=0)
        b.ring(r, r + 0.05, 0.0, 0.13, (0, 0, 0), "neon_teal", n=28, rot=(-math.pi / 2, 0, 0))
        F.text(b, "SPIN", r * 0.15, 0.0, "paint_white", at=(0, 0.145, r * 0.12), font=F.FONT_SANS)
        F.text(b, "CITY", r * 0.15, 0.0, "paint_white", at=(0, 0.145, -r * 0.16), font=F.FONT_SANS)
        # a sparkle of reflection on the grooves
        b.box((r * 0.5, 0.01, 0.05), (r * 0.35, 0.13, r * 0.55), "metal_galv", bevel=0, rot=(0, 0.6, 0))


# --------------------------------------------------------------------------- #
# bldg_boutique_12m
# --------------------------------------------------------------------------- #

def bldg_boutique_12m(b):
    """Two floors of cream stucco and marble: a gold-framed glass shopfront with a chandelier-lit boutique
    behind (checkered marble floor, racks, mannequins, mirrors), black-and-white awnings, brass lanterns,
    topiaries at the door, Juliet balconies, bougainvillea spilling over the corner."""
    r = rng("boutique")
    W, GH, FH = 12.0, 4.6, 3.4
    H = GH + FH
    wall, trim, stone = "stucco_cream", "stucco_trimwhite", "marble_cream"
    sh = shop("front", -5.3, 5.3, 3.95, 3.4)
    ups = upper("front", (-3.6, 0.0, 3.6), GH + 0.6, GH + 2.8, 1.35, r, depth=0.26)
    bdoor = F.Opening("back", 2.5, 3.5, 0.0, 2.25, depth=0.18, back="metal_dark", kind="door")
    ops = [sh] + ups + [bdoor] + row("back", (-3.0, 0.0), 1.4, 2.6, 1.0, r=r) + \
        row("back", (-3.0, 0.0, 3.0), GH + 0.9, GH + 2.4, 1.0, r=r)
    F.mass(b, W, D, H, wall, "roof_light", ops, z_cuts=(GH, 0.6), seed="boutique")
    corner_pilasters(b, W, H, stone, w=0.5, base_mat="marble_black")
    with F.face_frame(b, "front", W, D):
        G.storefront(b, sh, [(-5.3, -1.65, "window"), (-1.65, -1.25, "pier"), (-1.25, 1.25, "door2"),
                             (1.25, 1.65, "pier"), (1.65, 5.3, "window")],
                     frame="gold_trim", bulkhead="marble_black", pier="marble_cream", leaf="gold_door",
                     transom_h=0.6, interior=G.interior_boutique(), seed="bq_sf", panel="gold_trim")
        # marble surround and name band
        for x0, x1 in ((-5.6, -5.3), (5.3, 5.6)):
            b.span(x0, x1, -0.02, 0.1, 0.0, 4.25, stone, bevel=0.02, seg=1)
            b.span(x0 - 0.03, x1 + 0.03, -0.02, 0.13, 0.0, 0.45, "marble_black", bevel=0.015, seg=1)
        b.span(-5.6, 5.6, -0.02, 0.1, 3.95, 4.25, stone, bevel=0.02, seg=1)
        F.text(b, "MAISON VELOUR", 0.34, 0.03, "gold_bright", at=(0.0, 0.12, 4.42), font=F.FONT_SERIF, spacing=1.15)
        for sx in (-1, 1):
            F.awning(b, sx * 3.45 - 1.95, sx * 3.45 + 1.95, 3.9, 1.6, 0.72, ("fabric_black", "fabric_white"),
                     f"bq_aw{sx}", valance=0.32, scallop=0.0, stripe_w=0.3)
            awning_drip(b, sx * 3.45 - 1.95, sx * 3.45 + 1.95, 1.6)
            G.sconce(b, sx * 1.45, 2.75, style="lantern")
            G.sconce(b, sx * 5.45, 2.95, style="lantern")
            topiary_pot(b, sx * 1.95, 0.5, SW, f"bq_top{sx}", h=1.55, pot="glaze_white")
            G.wet_strip(b, sx * 1.95 - 0.45, sx * 1.95 + 0.45, 0.5, 0.42, SW + 0.007, wet=0.5)
        G.plaque(b, 1.45, 1.5, "MAISON\nVELOUR", w=0.3, h=0.22)
        G.door_mat(b, 0.0, 2.3, SW, text="MV")
        for i, op in enumerate(ups):
            G.window(b, op, f"bq_w{i}", trim, frame="lacquer_black",
                     style=dict(head="keystone", surround=True, mullions="cross", life=0.25 + 0.2 * i, wall=wall,
                                curtains=True, curtain_mat=("fabric_pink", "fabric_curtain", "fabric_white")[i]))
            if i != 1:
                b.span(op.a0 - 0.15, op.a1 + 0.15, -0.02, 0.38, op.z0 - 0.16, op.z0 - 0.02, trim, bevel=0.03, seg=2)
                rail = [(op.a0 - 0.1, 0.02, op.z0 + 0.85), (op.a0 - 0.1, 0.34, op.z0 + 0.85),
                        (op.a1 + 0.1, 0.34, op.z0 + 0.85), (op.a1 + 0.1, 0.02, op.z0 + 0.85)]
                b.tube(rail, 0.02, "gold_trim", sides=5)
                for k in range(11):
                    xx = op.a0 - 0.1 + (op.a1 - op.a0 + 0.2) * k / 10
                    b.cyl(0.01, 0.85, (xx, 0.34, op.z0 - 0.02), "gold_trim", n=4, bevel=0)
                b.cyl(0.13, 0.25, ((op.a0 + op.a1) / 2, 0.2, op.z0 - 0.02), "glaze_white", n=10, r2=0.16, bevel=0.01,
                      seg=1)
                plants.puff_bush(b, ((op.a0 + op.a1) / 2, 0.2, op.z0 + 0.22), 0.2, 0.32, f"bq_jp{i}",
                                 greens="boxwood", flowers="foliage_flowerwhite", n=3)
        b.sweep([(-o, u) for o, u in F.PROFILES["band"]], [(-W / 2 + 0.5, 0.0, GH - 0.02), (W / 2 - 0.5, 0.0, GH - 0.02)],
                trim)
        for k in range(int((W - 1.0) / 0.4)):
            b.box((0.14, 0.07, 0.1), (-W / 2 + 0.65 + k * 0.4, 0.035, GH - 0.08), trim, bevel=0)
        G.bougainvillea(b, -W / 2 - 0.05, -2.4, H + 0.95, GH + 0.1, "bq_boug", density=1.0, spill=0.12)
        G.bougainvillea(b, 4.3, W / 2 + 0.05, H + 0.95, H - 1.4, "bq_boug2", density=0.8, spill=0.1)
    F.cornice(b, W, D, H - 0.35, trim, kind="cornice_big", scale=0.8)
    shape = []
    for i in range(13):
        x = -W / 2 + W * i / 12
        t = max(0.0, 1 - (x / 2.8) ** 2)
        shape.append((x, H + 0.9 + 0.75 * math.sqrt(t)))
    F.parapet(b, W, D, H, 0.9, wall, front_shape=shape)
    with F.face_frame(b, "front", W, D):
        b.cyl(0.42, 0.05, (0, -0.01, H + 1.15), trim, n=18, axis="Y", bevel=0.02, seg=1)
        b.cyl(0.3, 0.05, (0, 0.01, H + 1.15), "gold_bright", n=16, axis="Y", bevel=0.015, seg=1)
    z = H
    R.membrane_wear(b, W, D, z, "bq_r", n=7, keep_out=[(0, 0, 3, 3)])
    R.skylight(b, 0.0, 0.5, z, w=2.2, l=3.4, kind="ridge")
    R.ac_unit(b, -3.6, -2.8, z, rot=0.0, w=1.8, d=1.2, h=1.05, seed="bq_ac1", fans=2)
    R.wet_patch(b, -2.4, -3.6, z, 0.6, mat="roof_light", seed="bq_wp1")
    R.ac_unit(b, 3.8, -3.6, z, rot=math.pi / 2, w=1.4, d=1.0, h=0.9, seed="bq_ac2")
    R.duct(b, [(-3.6, -2.1, z + 0.6), (-3.6, 2.4, z + 0.6), (-1.6, 2.4, z + 0.6)], w=0.5, h=0.4, stands_z=z)
    R.exhaust_fan(b, 3.6, 2.2, z, r=0.38)
    for k, (vx, vy) in enumerate(((4.6, 0.0), (4.2, 0.6), (-4.8, 4.5), (2.0, -4.6))):
        R.vent_pipe(b, vx, vy, z, h=r.uniform(0.4, 0.8), cap=r.choice(("cone", "goose", "flat")))
    R.roof_hatch(b, 2.2, -1.5, z)
    R.gravel_bed(b, -W / 2 + 0.3, -1.2, -FY + 0.3, -FY + 1.3, z)
    R.pavers(b, [(2.2, -2.2), (2.2, -4.0), (4.6, -4.8)], z, seed="bq_pv")
    R.roof_drain(b, -5.0, -4.8, z)
    R.wet_patch(b, -5.0, -4.8, z, 0.9, mat="roof_light", seed="bq_wp2")
    R.satellite_dish(b, -5.4, -5.0, z, r=0.45, yaw=math.pi * 0.85, tilt=0.6, mount="pole")
    R.planter(b, -5.3, -3.3, 4.2, 5.4, z, h=0.45, seed="bq_pl1", greens="shrub", flowers="foliage_bougpink")
    R.planter(b, 3.3, 5.3, 4.2, 5.4, z, h=0.45, seed="bq_pl2", greens="boxwood", flowers="foliage_flowerwhite")
    R.deck_chair(b, -2.4, 3.6, z, rot=2.6, lounger=False, frame="lacquer_white")
    R.clutter(b, 1.6, 4.4, z, "bq_cl", n=4, area=1.0)
    R.roof_extras(b, W, D, H, "bq_rx", keep_out=[(0, 0.5, 2.6, 3.8), (-3.6, -2.8, 2.2, 1.6), (3.8, -3.6, 1.4, 1.8),
                                                (0, 4.8, 12, 1.6)])
    G.party_wall(b, "left", W, D, H, wall, "bq_pwl")
    G.party_wall(b, "right", W, D, H, wall, "bq_pwr")
    back_wall_life(b, W, H, wall, "bq_b", door_a=3.0, pipes=(-5.6, 5.6), condensers=((-1.5, 3.0), (1.5, 3.0)))
    G.back_details(b, W, H, wall, "bq_bd", ac_units=((0.0, GH + 0.95),), vents=2, lights=((4.2, 2.6),))


# --------------------------------------------------------------------------- #
# bldg_cafe_8m
# --------------------------------------------------------------------------- #

def bldg_cafe_8m(b):
    """Two mint floors: Café Luna with a green lacquer front, a glazed mint tile base, the counter, pastry
    case and menu boards inside, a striped terrace awning hung with string lights, shuttered windows with
    flower boxes, bougainvillea down one corner."""
    r = rng("cafe")
    W, GH, FH = 8.0, 4.4, 3.2
    H = GH + FH
    wall, trim, deep = "stucco_mint", "stucco_trimwhite", "stucco_deepmint"
    sh = shop("front", -3.55, 3.35, 3.35, 2.9, floor="glaze_white")
    ups = upper("front", (-2.0, 2.0), GH + 0.75, GH + 2.65, 1.3, r)
    bdoor = F.Opening("back", -2.9, -1.9, 0.0, 2.25, depth=0.18, back="metal_dark", kind="door")
    ops = [sh] + ups + [bdoor] + row("back", (1.2,), 1.3, 2.5, 0.9, r=r) + row("back", (-1.0, 2.2), GH + 0.9, GH + 2.3,
                                                                              0.9, r=r)
    F.mass(b, W, D, H, wall, "roof_warm", ops, z_cuts=(GH, 0.6, 3.6), seed="cafe")
    corner_pilasters(b, W, H, deep, w=0.36, base_mat="glaze_mint")
    with F.face_frame(b, "front", W, D):
        G.storefront(b, sh, [(-3.55, 1.55, "window"), (1.55, 1.95, "pier"), (1.95, 3.35, "door")],
                     frame="lacquer_green", bulkhead="glaze_mint", pier="glaze_mint", leaf="lacquer_green",
                     handle="brass_polished", kick="brass_polished", transom_h=0.5, interior=G.interior_cafe(),
                     seed="cafe_sf", sill="marble_white", mull=1.25, lettering="pâtisserie · espresso")
        plinth(b, [(-W / 2 + 0.36, -3.55)], 0.5, "glaze_mint")
        b.sweep([(-o, u) for o, u in F.PROFILES["band"]], [(-W / 2 + 0.36, 0.0, GH - 0.05), (W / 2 - 0.36, 0.0, GH - 0.05)],
                trim)
        F.sign_board(b, -0.95, 3.95, 3.6, 0.5, "CAFÉ LUNA", board="lacquer_white", letters="lacquer_green",
                     font=F.FONT_SERIF, depth=0.08)
        F.awning(b, -3.7, 3.55, 3.5, 2.1, 0.62, ("fabric_mint", "fabric_white"), "cafe_aw", valance=0.28, scallop=0.32,
                 stripe_w=0.36)
        awning_drip(b, -3.7, 3.55, 2.1)
        R.string_lights(b, [(-3.7, 2.15, 2.62), (-0.1, 2.15, 2.62), (3.55, 2.15, 2.62)], "cafe_sl", sag=0.35,
                        spacing=0.42)
        G.sconce(b, 1.75, 2.7, style="globe")
        G.menu_board(b, 1.75, 1.45, w=0.34, h=0.62, y=0.0, lines=5)
        G.plaque(b, 3.65, 1.6, "Nº 27", w=0.22, h=0.16)
        G.hanging_sign(b, 3.65, 3.05, "café", board="lacquer_cream", letters="lacquer_green", w=0.7, h=0.45)
        G.door_mat(b, 2.65, 1.2, SW)
        b.cyl(0.24, 0.5, (3.55, 0.45, SW), "brick_terracotta", n=12, r2=0.28, bevel=0.02, seg=1)
        plants.puff_bush(b, (3.55, 0.45, SW + 0.5), 0.36, 0.7, "cafe_pot", greens="boxwood", n=5, subdiv=2)
        G.wet_strip(b, 3.05, 4.05, 0.45, 0.4, SW + 0.007, wet=0.55)
        for i, op in enumerate(ups):
            G.window(b, op, f"cafe_w{i}", trim, frame="lacquer_white",
                     style=dict(flowers=True, bloom="foliage_flowerred", shutters="lacquer_white", head="keystone",
                                curtains=i == 0, life=0.5, wall=wall))
        G.bougainvillea(b, W / 2 - 1.0, W / 2 + 0.05, H + 0.6, GH + 0.3, "cafe_boug", density=0.9)
    F.cornice(b, W, D, H - 0.32, trim, kind="cornice")
    shape = F.stepped_shape(W, H + 0.75, [(1.6, 0.35), (0.8, 0.7)])
    F.parapet(b, W, D, H, 0.75, wall, front_shape=shape)
    z = H
    R.membrane_wear(b, W, D, z, "cafe_r", n=7, keep_out=[(2.2, 3.6, 3.0, 3.0)])
    R.gravel_bed(b, -W / 2 + 0.3, W / 2 - 0.3, -FY + 0.3, -FY + 1.4, z)
    R.condenser(b, -2.6, -4.3, z, rot=0.0, seed="cafe_c1")
    R.condenser(b, -1.5, -4.3, z, rot=0.0, s=0.7, seed="cafe_c2")
    R.wet_patch(b, -2.0, -3.6, z, 0.55, mat="roof_warm", seed="cafe_wp")
    R.vent_pipe(b, 2.8, 1.2, z, h=0.5)
    R.vent_pipe(b, 2.4, 1.6, z, h=0.7, cap="goose")
    R.exhaust_fan(b, -2.3, 2.6, z, r=0.32)
    R.duct(b, [(-2.3, 2.6, z + 0.55), (-2.3, 0.6, z + 0.55), (-0.5, 0.6, z + 0.55)], w=0.35, h=0.3, stands_z=z)
    R.skylight(b, 0.6, -1.0, z, w=1.2, l=1.6, kind="flat")
    R.roof_hatch(b, 2.4, -2.0, z)
    R.satellite_dish(b, 3.4, 5.4, z + 0.75, r=0.35, yaw=math.pi, tilt=0.7)
    R.roof_drain(b, -3.2, -5.0, z)
    R.deck(b, 0.8, 3.6, 2.2, 5.0, z, seed="cafe_dk")
    G.bistro_chair(b, 1.6, 3.6, z + 0.1, rot=0.4)
    G.bistro_chair(b, 2.8, 3.8, z + 0.1, rot=-0.3)
    b.cyl(0.3, 0.7, (2.2, 4.5, z + 0.1), "lacquer_green", n=10, bevel=0.01, seg=1)
    for k, (px, py) in enumerate(((0.95, 4.75), (3.4, 2.45), (3.4, 4.75))):
        b.cyl(0.18, 0.32, (px, py, z + 0.1), "brick_terracotta", n=10, r2=0.21, bevel=0.015, seg=1)
        plants.puff_bush(b, (px, py, z + 0.4), 0.24, 0.4, f"cafe_rp{k}", greens="shrub",
                         flowers="foliage_flowerred" if k == 1 else None, n=3)
    R.string_lights(b, [(0.8, 2.2, z + 1.9), (3.6, 5.0, z + 1.9)], "cafe_rsl", sag=0.3)
    for (px, py) in ((0.8, 2.2), (3.6, 5.0)):
        b.cyl(0.03, 1.9, (px, py, z + 0.06), "lacquer_black", n=5, bevel=0)
    R.clutter(b, -0.8, -3.6, z, "cafe_cl", n=4, area=1.2)
    R.roof_extras(b, W, D, H, "cafe_rx", keep_out=[(2.2, 3.6, 3.0, 3.0), (-2.0, -4.3, 2.5, 1.0), (0.6, -1.0, 1.6, 2.0)],
                  n=0.7)
    G.party_wall(b, "left", W, D, H, wall, "cafe_pwl")
    G.party_wall(b, "right", W, D, H, wall, "cafe_pwr")
    back_wall_life(b, W, H, wall, "cafe_b", door_a=-2.4, pipes=(-3.6, 3.6), condensers=((0.6, 3.2),))
    G.back_details(b, W, H, wall, "cafe_bd", vents=2, lights=((-1.5, 2.6),))


# --------------------------------------------------------------------------- #
# bldg_records_8m
# --------------------------------------------------------------------------- #

def bldg_records_8m(b):
    """Three mustard floors: Spin City Records with a black lacquer front and red glazed tiles, LP walls,
    crate bins and a counter inside, gig posters on the pier, the big vinyl disc sign, an OPEN neon
    upstairs, a window AC with a drip stain, a ghost sign on the exposed side wall."""
    r = rng("records")
    W, GH, FH = 8.0, 4.4, 3.1
    H = GH + 2 * FH
    wall, trim, deep = "stucco_mustard", "stucco_trimmustard", "stucco_deepmustard"
    sh = shop("front", -3.5, 3.25, 3.4, 3.0, floor="wood_floor")
    ups = upper("front", (-2.0, 1.4), GH + 0.7, GH + 2.45, 1.4, r)
    ups += upper("front", (-2.9, 2.5), GH + FH + 0.7, GH + FH + 2.45, 1.1, r)
    ops = [sh] + ups + [F.Opening("back", -1.0, 0.0, 0.0, 2.25, depth=0.18, back="metal_dark", kind="door")]
    ops += row("back", (-2.2, 2.2), GH + 0.9, GH + 2.2, 1.0, r=r) + row("back", (-2.2, 2.2), GH + FH + 0.9,
                                                                         GH + FH + 2.2, 1.0, r=r)
    F.mass(b, W, D, H, wall, "roof_grey", ops, z_cuts=(GH, GH + FH), seed="records")
    corner_pilasters(b, W, H, deep, w=0.36, base_mat="glaze_red")
    with F.face_frame(b, "front", W, D):
        G.storefront(b, sh, [(-3.5, 1.4, "window"), (1.4, 1.9, "pier"), (1.9, 3.25, "door")],
                     frame="lacquer_black", bulkhead="glaze_red", pier="glaze_black", leaf="lacquer_red",
                     handle="chrome_bright", kick="chrome_bright", transom_h=0.5, interior=G.interior_records(),
                     seed="rc_sf", sill="glaze_black")
        F.sign_board(b, -1.0, 3.95, 4.6, 0.6, "SPIN CITY RECORDS", board="lacquer_black", letters="neon_pink",
                     depth=0.12, letter_depth=0.03)
        vinyl_sign(b, -0.3, GH + FH + 1.55, 1.15)
        for k, (c1, c2) in enumerate((("plastic_pink", "plastic_navy"), ("plastic_yellow", "plastic_red"),
                                       ("plastic_teal", "plastic_cream"))):
            b.box((0.38, 0.015, 0.55), (1.65, 0.01, 0.9 + k * 0.62), c1, bevel=0, rot=(0, r.uniform(-0.08, 0.08), 0))
            b.box((0.3, 0.018, 0.2), (1.65, 0.012, 0.95 + k * 0.62), c2, bevel=0)
        G.sconce(b, 3.55, 2.8, mat="chrome_bright", style="globe")
        G.door_mat(b, 2.58, 1.2, SW)
        G.hanging_sign(b, -3.75, 3.2, "LPs", board="lacquer_black", letters="neon_pink", shape="rect", w=0.7, h=0.45,
                       font=F.FONT_SANS)
        for i, op in enumerate(ups):
            st = dict(head="flat", mullions="cross", life=r.random(), wall=wall)
            if i == 1:
                st.update(ac=True, life=0.97)
            if i == 3:
                st.update(flowers=True, bloom="foliage_bougpink")
            G.window(b, op, f"rc_w{i}", trim, frame="lacquer_black", style=st)
        F.text(b, "OPEN", 0.25, 0.03, "neon_red", at=(-2.0, -0.38, GH + 1.6), font=F.FONT_SANS)
        b.sweep([(-o, u) for o, u in F.PROFILES["band"]], [(-W / 2 + 0.36, 0.0, GH - 0.05), (W / 2 - 0.36, 0.0, GH - 0.05)],
                trim)
        G.wet_strip(b, 1.0, 1.6, 0.5, 0.35, SW + 0.007, wet=0.6)
    F.cornice(b, W, D, H - 0.32, trim, kind="cornice")
    F.parapet(b, W, D, H, 0.8, wall)
    z = H
    R.membrane_wear(b, W, D, z, "rc_r", n=5)
    R.water_tank(b, -1.6, -2.4, z, r=1.05, h=1.9, leg_h=2.0, seed="rc_wt")
    R.wet_patch(b, -1.0, -1.6, z, 0.8, mat="roof_grey", seed="rc_wp")
    R.antenna(b, 2.8, 3.8, z, h=2.6)
    R.condenser(b, 2.4, -4.6, z, seed="rc_c1")
    R.condenser(b, 2.4, -3.5, z, seed="rc_c2", rot=0.1)
    R.vent_pipe(b, 0.6, 1.2, z, h=0.6, cap="goose")
    R.vent_pipe(b, -2.6, 2.6, z, h=0.5)
    R.skylight(b, 1.2, 0.8, z, w=1.0, l=1.4, kind="dome")
    R.roof_hatch(b, -2.6, 4.2, z)
    R.clutter(b, 2.6, 1.6, z, "rc_cl", n=4, area=1.0)
    R.roof_extras(b, W, D, H, "rc_rx", keep_out=[(-1.6, -2.4, 3, 3), (2.4, -4, 1.2, 2), (1.2, 0.8, 1.4, 1.8)], n=0.6)
    G.party_wall(b, "left", W, D, H, wall, "rc_pwl", ghost="SPIN CITY\nRECORDS · TAPES · HI-FI")
    G.party_wall(b, "right", W, D, H, wall, "rc_pwr", ghost="LUCKY STAR\nCOLA · 5¢")
    back_wall_life(b, W, H, wall, "rc_b", door_a=-0.5, pipes=(-3.6, 3.6), condensers=((1.8, 3.0),))
    G.back_details(b, W, H, wall, "rc_bd", ac_units=((2.2, GH + FH + 0.95),), vents=1)


# --------------------------------------------------------------------------- #
# bldg_cinema_24m
# --------------------------------------------------------------------------- #

def bldg_cinema_24m(b):
    """Three floors of Art Deco: a neon marquee over a deep entrance vestibule with a gold ticket booth,
    three pairs of gold doors into a red-carpet lobby (candy counter, popcorn, posters, chandeliers), lit
    poster cases, candy and souvenir shops either side, a glazed teal tile base, the REGAL blade sign."""
    r = rng("cinema")
    W, GH, FH = 24.0, 5.2, 3.3
    H = GH + 2 * FH
    wall, trim, teal, pink = "stucco_white", "stucco_trimcream", "stucco_deepmint", "stucco_pink"
    vest = F.Opening("front", -3.6, 3.6, SW, 4.0, depth=1.6, back="window_shopwall", kind="shop",
                     opts=dict(floor="terrazzo_charcoal", deep=4.2, interior="window_shopwall",
                               interior_floor="fabric_carpetred", interior_ceiling="window_ceiling", soft=True))
    shopL = shop("front", -11.0, -6.6, 3.6, 2.6, floor="glaze_white")
    shopR = shop("front", 6.6, 11.0, 3.6, 2.6, floor="wood_floor")
    ups = []
    for fl in range(2):
        z0 = GH + 0.7 + fl * FH
        ups += upper("front", (-10.2, -7.9, -5.6, 5.6, 7.9, 10.2), z0, z0 + 1.8, 1.25, r)
    tall = [F.Opening("front", x - 0.7, x + 0.7, GH + 0.6, H - 0.8, depth=0.3, back="window_amber", kind="window",
                      opts=dict(mullions="grid", deep=0.9, interior="window_amber", interior_floor="wood_floor",
                                interior_ceiling="window_ceiling")) for x in (-2.7, 2.7)]
    ops = [vest, shopL, shopR] + ups + tall
    bdoors = [F.Opening("back", x - 0.9, x + 0.9, 0.0, 2.4, depth=0.18, back="metal_dark", kind="door") for x in (-7, 7)]
    ops += bdoors + row("back", (-3.0, 3.0), GH + 1.0, GH + 2.2, 1.0, r=r)
    F.mass(b, W, D, H, wall, "roof_grey", ops, z_cuts=(GH, GH + FH, 0.6), seed="cinema", step=1.8, side_step=2.4)
    corner_pilasters(b, W, H, teal, w=0.5, base_mat="glaze_teal")
    with F.face_frame(b, "front", W, D):
        plinth(b, [(-W / 2 + 0.5, -11.0), (-6.6, -3.6), (3.6, 6.6), (11.0, W / 2 - 0.5)], 0.6, "glaze_teal")
        for x in (-4.4, -1.4, 1.4, 4.4):
            b.span(x - 0.22, x + 0.22, -0.02, 0.22, GH, H + (2.6 if abs(x) < 2 else 1.6), teal, bevel=0.04, seg=2,
                   sub=(0, 0, 3.0))
        for x in (-2.7, 2.7):
            chevrons(b, x, GH + 0.3, 1.3, 0.5, pink, n=2)
            chevrons(b, x, H - 0.45, 1.3, 0.5, pink, n=2)
        # vestibule: terrazzo with a brass star inlay, the doors at the back, ticket booth, poster cases
        vop = F.Opening("front", -3.4, 3.4, SW, 3.4, depth=1.6, opts=dict(deep=4.2))
        G.storefront(b, vop, [(-3.4, -1.3, "door2"), (-1.3, -1.1, "pier"), (-1.1, 1.1, "door2"), (1.1, 1.3, "pier"),
                              (1.3, 3.4, "door2")], frame="gold_trim", leaf="gold_door", pier="marble_black",
                     transom_h=0.5, sill="terrazzo_charcoal", interior=G.interior_cinema_lobby(), seed="cin_sf")
        b.span(-3.6, 3.6, -1.6, -0.01, 3.4, 4.0, "glaze_black", bevel=0)
        for k in range(10):
            b.octa((-3.2 + k * 0.71, -0.8, 3.98), 0.05, "neon_bulb")
        b.lathe([(0.0, 0.0), (0.75, 0.0), (0.75, 0.9), (0.7, 0.95), (0.0, 0.95)], (0, -0.75, SW), "gold_bright", n=16)
        b.lathe([(0.66, 0.0), (0.66, 1.2), (0.0, 1.2)], (0, -0.75, SW + 0.95), "glass_shop", n=16, close_bottom=False)
        b.lathe([(0.0, 0.0), (0.8, 0.0), (0.82, 0.08), (0.5, 0.35), (0.12, 0.5), (0.0, 0.55)], (0, -0.75, SW + 2.15),
                "gold_bright", n=16)
        b.box((0.5, 0.4, 0.6), (0, -0.85, SW + 1.25), "window_shopwall", bevel=0.02, seg=1)
        b.octa((0, -0.75, SW + 2.0), 0.08, "neon_bulb")
        F.text(b, "TICKETS", 0.16, 0.0, "neon_pink", at=(0, -0.08, SW + 1.95), font=F.FONT_SANS)
        for x in (-1.9, 1.9):
            b.cyl(0.04, 0.95, (x, -0.5, SW), "brass_polished", n=8, bevel=0)
        poster_case(b, -5.1, 2.2, 1.0, 1.5, "MIDNIGHT", ("plastic_navy", "plastic_pink", "plastic_yellow"), "pc1")
        poster_case(b, 5.1, 2.2, 1.0, 1.5, "STARLIGHT", ("plastic_red", "plastic_mustard", "plastic_cream"), "pc2")
        G.poster(b, -4.1, 2.2, 0.7, 1.05, ("plastic_black", "plastic_red", "plastic_orange", "plastic_black"),
                 "STEELMAN 4", sub="RETIREMENT PLAN", frame="gold_trim", lit=True)
        G.poster(b, 4.1, 2.2, 0.7, 1.05, ("plastic_pink", "plastic_teal", "plastic_yellow", "plastic_navy"),
                 "ARIA VALE", sub="GLITTER WORLD TOUR", frame="gold_trim", lit=True)
        # side shops
        G.storefront(b, shopL, [(-11.0, -6.6, "window")], frame="lacquer_red", bulkhead="glaze_pink", leaf="lacquer_red",
                     transom_h=0.45, sill="glaze_white", seed="cin_sL",
                     interior=G.interior_shelves(("plastic_pink", "plastic_yellow", "plastic_teal", "plastic_red"),
                                                 floor=("glaze_white", "glaze_pink")))
        G.storefront(b, shopR, [(6.6, 9.4, "window"), (9.4, 9.6, "pier"), (9.6, 11.0, "door")], frame="lacquer_teal",
                     bulkhead="glaze_teal", pier="glaze_teal", leaf="lacquer_teal", transom_h=0.45, sill="glaze_white",
                     seed="cin_sR", interior=G.interior_shelves(floor=("glaze_white", "glaze_teal")))
        for sx, mats in ((-1, ("fabric_pink", "fabric_white")), (1, ("fabric_teal", "fabric_white"))):
            F.awning(b, sx * 8.8 - 2.4, sx * 8.8 + 2.4, 3.95, 1.4, 0.65, mats, f"cin_aw{sx}", valance=0.24, scallop=0.28,
                     stripe_w=0.32)
            awning_drip(b, sx * 8.8 - 2.4, sx * 8.8 + 2.4, 1.4)
        F.sign_board(b, -8.8, 4.55, 3.6, 0.55, "SWEETS", board="lacquer_white", letters="lacquer_red", depth=0.08)
        F.sign_board(b, 8.8, 4.55, 3.6, 0.55, "SOUVENIRS", board="lacquer_white", letters="lacquer_teal", depth=0.08)
        for x in (-11.6, -6.25, 6.25, 11.6):
            G.sconce(b, x, 2.9, style="deco", mat="brass_polished")
        marquee(b, -5.4, 5.4, 4.2, 5.35, 3.2, ["NOW SHOWING", "STEELMAN 4"], "cin_mq")
        G.wet_strip(b, -5.4, 5.4, 3.25, 0.35, SW + 0.007, wet=0.6)
        blade_sign(b, 0.0, 6.0, H + 3.4, "REGAL", "cin_bl")
        for i, op in enumerate(ups):
            G.window(b, op, f"cin_w{i}", trim, frame="lacquer_black",
                     style=dict(head="hood", mullions="transom", life=r.random(), wall=wall, lite=i >= 6))
        for op in tall:
            G.window(b, op, "cin_tall", trim, frame="lacquer_black", style=dict(head=None, mullions="grid", life=0.2,
                                                                               curtains=True,
                                                                               curtain_mat="fabric_burgundy"))
        for z in (GH + 0.02, GH + FH + 0.02):
            for x0, x1 in ((-W / 2 + 0.5, -4.65), (4.65, W / 2 - 0.5)):
                b.sweep([(-o, u) for o, u in F.PROFILES["band"]], [(x0, 0.0, z), (x1, 0.0, z)], pink)
    F.cornice(b, W, D, H - 0.24, teal, kind="deco")
    shape = F.stepped_shape(W, H + 0.8, [(4.65, 1.2), (2.2, 2.0), (1.2, 2.6)])
    F.parapet(b, W, D, H, 0.8, wall, front_shape=shape)
    z = H
    R.membrane_wear(b, W, D, z, "cin_r", n=10, keep_out=[(0, 3.5, 6, 3), (6.5, -1, 4, 5)])
    R.stair_housing(b, -9.0, 2.5, z, 2.4, 3.0, 2.6, wall, seed="cin_shb")
    b.box((5.0, 2.6, 2.2), (0.0, 3.6, z + 1.1), wall, bevel=0.06, seg=2, sub=(1.2, 1.2, 1.1))
    b.box((5.2, 2.8, 0.1), (0.0, 3.6, z + 2.25), "concrete_coping", bevel=0.04, seg=2)
    for x in (-1.5, 0.0, 1.5):
        R.vent_pipe(b, x, 3.6, z + 2.3, h=0.5, r=0.08, cap="flat")
    R.ac_unit(b, 6.5, 1.0, z, rot=0.0, w=2.8, d=1.7, h=1.3, seed="cin_ac1", fans=2)
    R.wet_patch(b, 8.2, 0.2, z, 0.8, mat="roof_grey", seed="cin_wp1")
    R.duct(b, [(5.0, 1.0, z + 0.9), (3.0, 1.0, z + 0.9), (3.0, -4.0, z + 0.9), (-6.0, -4.0, z + 0.9)], w=0.7, h=0.55,
           stands_z=z)
    for x in (-6.0, -2.5):
        R.skylight(b, x, -1.0, z, w=1.4, l=2.2, kind="ridge")
    R.exhaust_fan(b, -10.5, -4.5, z, r=0.42)
    R.water_tank(b, 9.0, -4.0, z, r=1.25, h=2.2, leg_h=2.4, seed="cin_wt")
    R.wet_patch(b, 9.0, -4.0, z, 1.3, mat="roof_grey", seed="cin_wp2")
    for k in range(3):
        R.vent_pipe(b, r.uniform(-11, 11), r.uniform(-5.2, 5.2), z, h=r.uniform(0.4, 0.9),
                    cap=r.choice(("cone", "goose", "flat")))
    R.gravel_bed(b, -W / 2 + 0.3, -7.0, -FY + 0.3, -FY + 1.6, z)
    R.pavers(b, [(-9.0, 0.9), (-9.0, -2.5), (2.6, -2.5), (2.6, 1.0)], z, seed="cin_pv")
    R.satellite_dish(b, -11.2, 5.3, z + 0.8, r=0.5, yaw=math.pi, tilt=0.7)
    R.roof_hatch(b, 10.5, 0.5, z)
    R.roof_drain(b, -10.8, -5.2, z)
    R.clutter(b, -6.5, 1.5, z, "cin_cl", n=2, area=1.5)
    R.roof_extras(b, W, D, H, "cin_rx", keep_out=[(-9, 2.5, 3, 3.5), (0, 3.6, 5.5, 3), (6.5, 1.0, 3.5, 2.5),
                                                 (9, -4, 3, 3), (-4, -1, 6, 3)], n=0.9, ladder=False)
    G.party_wall(b, "left", W, D, H, wall, "cin_pwl", ghost="REGAL\nTALKING PICTURES · COOLED BY REFRIGERATION")
    G.party_wall(b, "right", W, D, H, wall, "cin_pwr", ghost="SUNSET BAY\nSTARLIGHT DRIVE-IN")
    with F.face_frame(b, "back", W, D):
        fire_escape(b, -2.5, 2.5, [GH + 0.6, GH + FH + 0.6], H, "cin_fe")
    back_wall_life(b, W, H, wall, "cin_b", door_a=-7.0, pipes=(-11.6, 11.6), condensers=((4.5, 3.3),))
    G.back_details(b, W, H, wall, "cin_bd", vents=3, roll_door=(0.0, 3.2), lights=((-7.0, 2.8), (7.0, 2.8)))


# --------------------------------------------------------------------------- #
# bldg_apartments_16m
# --------------------------------------------------------------------------- #

def laundry_interior():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        G.checker_floor(b, a0 + 0.02, a1 - 0.02, y0, yb + 0.02, z0, mats=("glaze_white", "glaze_sky"), tile=0.3)
        n = int((w - 0.4) / 0.72)
        for i in range(n):
            x = a0 + 0.5 + i * 0.72
            for k in range(2):
                zz = z0 + k * 0.85
                b.box((0.66, 0.62, 0.8), (x, yb + 0.35, zz + 0.4), "lacquer_white", bevel=0.02, seg=1)
                b.cyl(0.22, 0.03, (x, yb + 0.66, zz + 0.42), "chrome_bright", n=12, axis="Y", bevel=0)
                b.cyl(0.17, 0.035, (x, yb + 0.67, zz + 0.42), "glass_car", n=12, axis="Y", bevel=0)
                b.box((0.5, 0.02, 0.08), (x, yb + 0.665, zz + 0.74), "chrome_smoked", bevel=0)
        b.span(a0 + 0.3, a1 - 0.3, y0 - 0.65, y0 - 0.25, z0, z0 + 0.45, "lacquer_sky", bevel=0.02, seg=1)
        b.span(a0 + w * 0.6, a0 + w * 0.6 + 0.5, y0 - 1.0, y0 - 0.5, z0, z0 + 0.8, "plastic_blue", bevel=0.03, seg=1)
        for k in range(max(1, int(w / 1.6))):
            b.span(a0 + w * (k + 0.5) / max(1, int(w / 1.6)) - 0.6, a0 + w * (k + 0.5) / max(1, int(w / 1.6)) + 0.6,
                   y0 - depth * 0.5 - 0.1, y0 - depth * 0.5 + 0.1, z0 + h - 0.06, z0 + h - 0.02, "neon_white", bevel=0)
    return fn


def bodega_interior():
    def fn(b, a0, a1, z0, y0, depth, h):
        G.interior_shelves(("plastic_red", "plastic_yellow", "plastic_orange", "plastic_green", "plastic_white",
                            "plastic_blue"), floor=("glaze_white", "glaze_red"))(b, a0, a1, z0, y0, depth, h)
        cx = a1 - 1.0
        b.span(cx - 0.7, cx + 0.7, y0 - 0.9, y0 - 0.4, z0, z0 + 1.0, "lacquer_green", bevel=0.02, seg=1)
        b.span(cx - 0.75, cx + 0.75, y0 - 0.95, y0 - 0.35, z0 + 1.0, z0 + 1.04, "wood_cherry", bevel=0.01, seg=1)
        b.box((0.35, 0.3, 0.25), (cx + 0.3, y0 - 0.65, z0 + 1.17), "metal_dark", bevel=0.02, seg=1)
        b.span(a0 + 0.3, a0 + 1.2, y0 - depth + 0.1, y0 - depth + 0.75, z0, z0 + 1.9, "chrome_bright", bevel=0.03, seg=1)
        b.span(a0 + 0.35, a0 + 1.15, y0 - depth + 0.75, y0 - depth + 0.77, z0 + 0.1, z0 + 1.8, "glass_shop", bevel=0)
        for k in range(8):
            b.cyl(0.04, 0.2, (a0 + 0.45 + (k % 4) * 0.2, y0 - depth + 0.5, z0 + 0.5 + (k // 4) * 0.6),
                  ("plastic_red", "plastic_orange", "plastic_green", "plastic_blue")[k % 4], n=6, bevel=0)
    return fn


def bldg_apartments_16m(b):
    """Five lilac floors: the Lilac with a laundromat and a bodega (furnished, behind glass), a canopied
    lobby with lanterns and topiaries, balconies with plants, chairs and washing, window ACs dripping,
    flower boxes and curtains, a fire escape on the front, a rooftop pool deck."""
    r = rng("apartments")
    W, GH, FH = 16.0, 4.2, 3.1
    H = GH + 4 * FH
    wall, trim, deep = "stucco_lilac", "stucco_trimlilac", "stucco_deeplilac"
    lobby = F.Opening("front", -0.95, 0.95, SW, 3.0, depth=0.55, back="window_shopwall", kind="door",
                      opts=dict(floor="marble_white", deep=2.2, interior="window_shopwall",
                                interior_floor="marble_white", interior_ceiling="window_ceiling"))
    laund = shop("front", -7.2, -2.0, 3.2, 2.6, back="window_roomcool", floor="glaze_white")
    bodega = shop("front", 2.0, 7.2, 3.2, 2.6, floor="glaze_white")
    ops = [lobby, laund, bodega]
    ups = []
    for fl in range(4):
        z0 = GH + 0.75 + fl * FH
        ups += upper("front", (-6.0, -3.0, 0.0, 3.0, 6.0), z0, z0 + 1.75, 1.3, r, deep=0.8)
    ops += ups
    bdoor = F.Opening("back", 4.5, 5.5, 0.0, 2.25, depth=0.18, back="metal_dark", kind="door")
    bwins = []
    for fl in range(4):
        z0 = GH + 0.8 + fl * FH
        bwins += row("back", (-3.5, 3.5) if fl % 2 else (-1.0, 5.5), z0, z0 + 1.5, 1.1, r=r)
    ops += [bdoor] + bwins + row("back", (1.0,), 1.2, 2.5, 1.0, r=r)
    F.mass(b, W, D, H, wall, "roof_light", ops, z_cuts=(GH,) + tuple(GH + k * FH for k in range(1, 4)), seed="apt",
           step=2.0, side_step=2.6)
    for sx in (-1, 1):
        for k in range(int(H / 0.6)):
            wq = 0.55 if k % 2 == 0 else 0.38
            x = sx * (W / 2 - wq / 2 + 0.01)
            b.span(x - wq / 2, x + wq / 2, FY - 0.02, FY + 0.06, k * 0.6 + 0.04, k * 0.6 + 0.56, trim, bevel=0)
    with F.face_frame(b, "front", W, D):
        plinth(b, [(-W / 2 + 0.56, -7.2), (-2.0, -0.95), (0.95, 2.0), (7.2, W / 2 - 0.56)], 0.55, "marble_grey")
        # lobby: lacquered double door, transom, canopy, lanterns, intercom, a brass number
        lop = F.Opening("front", -0.95, 0.95, SW, 3.0, depth=0.55, opts=dict(deep=2.2))
        G.storefront(b, lop, [(-0.95, 0.95, "door2")], frame="lacquer_navy", leaf="lacquer_navy", transom_h=0.55,
                     kick="brass_polished", sill="marble_white", seed="apt_lb")
        b.decal(b.span(-0.9, 0.9, -2.7, -0.6, SW + 0.004, SW + 0.008, "fabric_rug", bevel=0))
        b.span(-0.4, 0.4, -2.7, -2.66, SW, SW + 2.4, "mirror", bevel=0)
        G.pendant(b, 0.0, -1.6, SW + 2.85, drop=0.4, shade="brass_polished")
        b.span(-1.5, 1.5, 0.0, 1.6, 3.35, 3.5, "lacquer_navy", bevel=0.03, seg=1)
        b.span(-1.45, 1.45, 0.05, 1.55, 3.5, 3.62, "fabric_navy", bevel=0.02, seg=1)
        F.text(b, "THE LILAC", 0.16, 0.0, "gold_trim", at=(0, 1.611, 3.42), font=F.FONT_SANS)
        for sx in (-1, 1):
            b.tube([(sx * 1.4, 1.5, 3.42), (sx * 1.4, 0.05, 4.4)], 0.02, "brass_polished", sides=5)
            G.sconce(b, sx * 1.25, 2.3, style="lantern")
            topiary_pot(b, sx * 1.6, 0.45, SW, f"apt_tp{sx}", h=1.1, subdiv=1, pot="glaze_navy")
        G.plaque(b, 1.15, 1.45, "1927", w=0.24, h=0.14)
        b.box((0.16, 0.04, 0.28), (-1.15, 0.02, 1.45), "brass_polished", bevel=0.01, seg=1)
        for k in range(6):
            b.cyl(0.012, 0.01, (-1.15 + (k % 2) * 0.05 - 0.025, 0.045, 1.38 + (k // 2) * 0.06), "metal_black", n=5,
                  axis="Y", bevel=0)
        G.door_mat(b, 0.0, 1.6, SW, text="WELCOME")
        G.storefront(b, laund, [(-7.2, -2.0, "window")], frame="lacquer_white", bulkhead="glaze_sky",
                     leaf="lacquer_white", transom_h=0.5, sill="glaze_white", interior=laundry_interior(), seed="apt_l",
                     lettering="wash · dry · fold", letter_mat="lacquer_navy")
        G.storefront(b, bodega, [(2.0, 5.6, "window"), (5.6, 5.8, "pier"), (5.8, 7.2, "door")], frame="lacquer_green",
                     bulkhead="glaze_green", pier="glaze_green", leaf="lacquer_green", transom_h=0.5, sill="glaze_white",
                     interior=bodega_interior(), seed="apt_b")
        F.sign_board(b, -4.6, 3.7, 4.4, 0.6, "SUDS LAUNDRY", board="lacquer_sky", letters="lacquer_white", depth=0.1)
        F.awning(b, 1.8, 7.4, 3.45, 1.5, 0.7, ("fabric_green", "fabric_white"), "apt_aw", valance=0.26, scallop=0.0,
                 stripe_w=0.4)
        awning_drip(b, 1.8, 7.4, 1.5)
        F.text(b, "MERCADO", 0.2, 0.0, "paint_white", at=(4.6, 1.52, 2.6), font=F.FONT_SANS)
        fruit_stand(b, 4.0, 0.55, SW, "apt_fs")
        # upper floors
        for i, op in enumerate(ups):
            col_i = i % 5
            fl = i // 5
            x = (op.a0 + op.a1) / 2
            bal = (col_i == 1 and fl in (0, 2)) or (col_i == 3 and fl in (1, 3))
            life = r.random()
            st = dict(head="flat", mullions="cross", life=life, wall=wall, lite=fl >= 2 and not bal)
            if bal:
                st.update(flowers=False, ac=False)
            if (i * 7) % 11 == 3 and not bal:
                st.update(ac=True, life=0.97)
            G.window(b, op, f"apt_w{i}", trim, frame="lacquer_white", style=st)
            if bal:
                G.balcony(b, x, op.z0 - 0.05, 2.2, 1.1, slab=trim, rail="lacquer_black", seed=f"apt_bal{i}",
                          plants_mat=r.choice(("foliage_flowerred", "foliage_bougpink", "foliage_floweryellow")),
                          chairs=1 if fl % 2 else 2, laundry=fl in (1, 2))
                G.wet_strip(b, x - 1.0, x + 1.0, 1.15, 0.25, SW + 0.007, wet=0.35)
            if st.get("ac"):
                G.wet_strip(b, op.a0, op.a1, 0.45, 0.3, SW + 0.007, wet=0.7)
        for k in range(1, 5):
            z = GH + (k - 1) * FH
            b.sweep([(-o, u) for o, u in F.PROFILES["thin"]], [(-W / 2 + 0.56, 0.0, z), (W / 2 - 0.56, 0.0, z)], trim)
        # fire escape down the right column of windows
        fire_escape_front(b, 4.85, 7.25, [GH + k * FH + 0.7 for k in range(4)], "apt_fef")
        G.bougainvillea(b, -7.6, -5.0, GH + 0.15, 3.0, "apt_boug", density=0.8)
    F.cornice(b, W, D, H - 0.4, trim, kind="cornice_big", scale=0.85)
    F.parapet(b, W, D, H, 1.1, wall)
    z = H
    R.membrane_wear(b, W, D, z, "apt_r", n=6, keep_out=[(-2.0, 1.6, 12.0, 7.5)])
    R.deck(b, -7.6, 3.6, -2.2, 5.6, z, seed="apt_dk")
    zd = z + 0.09
    R.pool(b, -6.2, 1.2, -0.6, 3.2, zd, "apt_pool")
    for k, x in enumerate((-5.4, -3.6)):
        R.deck_chair(b, x, -1.5, zd, rot=math.pi, fabric=("fabric_coral", "fabric_teal")[k], frame="lacquer_white")
    R.umbrella(b, -4.75, -1.4, zd, r=1.1, mats=("fabric_white", "fabric_coral"))
    R.deck_chair(b, 2.2, 1.6, zd, rot=-math.pi / 2, fabric="fabric_mustard", lounger=True)
    G.wet_strip(b, -6.4, 1.4, -0.85, 0.3, zd + 0.006, wet=0.8, mat="wood_deck")
    for k, (px, py) in enumerate(((-7.1, 5.1), (3.1, -1.7), (-7.1, -1.7), (1.9, 5.1))):
        b.cyl(0.24, 0.45, (px, py, zd), "brick_terracotta", n=10, r2=0.28, bevel=0.015, seg=1)
        plants.puff_bush(b, (px, py, zd + 0.45), 0.36, 0.6, f"apt_rp{k}", greens="shrub",
                         flowers="foliage_bougpink" if k % 2 else None, n=3)
    R.stair_housing(b, 5.8, 3.0, z, 2.6, 3.2, 2.7, wall, seed="apt_sh", rot=math.pi / 2)
    for (px, py) in ((-7.4, 5.4), (-7.4, -2.0), (3.4, -2.0)):
        b.cyl(0.04, 2.6, (px, py, zd), "lacquer_black", n=6, bevel=0)
    R.string_lights(b, [(-7.4, 5.4, zd + 2.55), (-7.4, -2.0, zd + 2.55), (3.4, -2.0, zd + 2.55), (4.5, 3.0, z + 2.6)],
                    "apt_sl", sag=0.3)
    R.ac_unit(b, 3.6, -4.4, z, rot=0.0, w=1.8, d=1.2, h=1.0, seed="apt_ac1")
    R.wet_patch(b, 4.9, -4.9, z, 0.6, mat="roof_light", seed="apt_wp")
    R.condenser(b, -5.0, -4.8, z, seed="apt_c1")
    R.satellite_dish(b, -7.2, -5.6, z + 1.1, r=0.45, yaw=0.3, tilt=0.6)
    for k in range(2):
        R.vent_pipe(b, r.uniform(-7, 7), r.uniform(-5.4, -3.0), z, h=r.uniform(0.4, 0.9), cap=r.choice(("cone", "goose")))
    R.roof_extras(b, W, D, H, "apt_rx", keep_out=[(-2, 1.7, 11.5, 8), (5.8, 3, 3.4, 3), (3.6, -4.4, 2.2, 1.6)], n=0.4,
                  ladder=False)
    G.party_wall(b, "left", W, D, H, wall, "apt_pwl", ghost="THE LILAC\nROOMS BY THE WEEK · TELEPHONE")
    G.party_wall(b, "right", W, D, H, wall, "apt_pwr", ghost="DR. FIZZ\nTHE DRINK OF THE STARS")
    with F.face_frame(b, "back", W, D):
        fire_escape(b, -6.2, -0.8, [GH + k * FH + 0.75 for k in range(4)], H, "apt_fe")
    back_wall_life(b, W, H, wall, "apt_b", door_a=5.0, pipes=(-7.6, 7.6), condensers=())
    G.back_details(b, W, H, wall, "apt_bd", ac_units=((3.5, GH + FH + 0.85), (-1.0, GH + 2 * FH + 0.85)), vents=2,
                   lights=((5.8, 2.6),))


def fire_escape_front(b, a0, a1, levels, seed, mat="metal_black", dep=1.05):
    """Street-side fire escape (frame space): slatted landings with railings, stairs, a drop ladder."""
    for i, z in enumerate(levels):
        b.span(a0, a1, 0.05, dep, z - 0.05, z, mat, bevel=0)
        for k in range(int((a1 - a0) / 0.3)):
            b.box((0.03, dep - 0.1, 0.012), (a0 + 0.1 + k * 0.3, dep / 2 + 0.02, z + 0.005), mat, bevel=0)
        rail = [(a0, 0.05, z + 1.0), (a0, dep, z + 1.0), (a1, dep, z + 1.0), (a1, 0.05, z + 1.0)]
        b.tube(rail, 0.02, mat, sides=4)
        b.tube([(p[0], p[1], z + 0.5) for p in rail], 0.012, mat, sides=3)
        for k in range(int((a1 - a0) / 0.12) + 1):
            b.cyl(0.008, 1.0, (a0 + k * (a1 - a0) / int((a1 - a0) / 0.12), dep, z), mat, n=3, bevel=0, cap=False)
        for x in (a0, a1):
            b.tube([(x, 0.05, z - 0.55), (x, dep - 0.05, z - 0.05)], 0.02, mat, sides=4)
        if i > 0:
            zb = levels[i - 1]
            xs, xe = (a1 - 0.3, a0 + 0.8) if i % 2 else (a0 + 0.3, a1 - 0.8)
            for sy in (0.25, 0.75):
                b.tube([(xs, sy, zb + 0.02), (xe, sy, z - 0.02)], 0.02, mat, sides=3)
            n = int(abs(z - zb) / 0.25)
            for k in range(1, n):
                t = k / n
                b.box((0.2, 0.52, 0.02), (xs + (xe - xs) * t, 0.5, zb + (z - zb) * t), mat, bevel=0)
    # a pot of geraniums and a folded chair on the landings
    b.cyl(0.12, 0.22, (a0 + 0.3, 0.6, levels[1]), "brick_terracotta", n=8, r2=0.14, bevel=0)
    plants.puff_bush(b, (a0 + 0.3, 0.6, levels[1] + 0.2), 0.18, 0.3, seed + "pot", greens="shrub",
                     flowers="foliage_flowerred", n=2)
    G.bistro_chair(b, a1 - 0.4, 0.55, levels[2], rot=0.4)
    z = levels[0]
    for sx in (a1 - 0.6, a1 - 0.25):
        b.cyl(0.015, 1.8, (sx, dep - 0.08, z - 1.8), mat, n=4, bevel=0)
    for k in range(7):
        b.box((0.37, 0.025, 0.025), (a1 - 0.425, dep - 0.08, z - 1.7 + k * 0.27), mat, bevel=0)


# --------------------------------------------------------------------------- #
# bldg_hotel_16m
# --------------------------------------------------------------------------- #

def bldg_hotel_16m(b):
    """Six coral floors: Hotel Coronado with a marble and gold ground floor (one long lobby behind
    glass: checkered marble, brass reception desk, red sofas, palms, chandeliers), a gold canopy with
    bulbs and a red carpet, striped awnings, curtained windows, the rooftop HOTEL sign and garden."""
    r = rng("hotel")
    W, GH, FH = 16.0, 5.0, 3.1
    H = GH + 5 * FH
    wall, trim, deep = "stucco_coral", "stucco_trimcoral", "stucco_deepcoral"
    sh = shop("front", -7.2, 7.2, 4.0, 3.6, floor="marble_cream")
    ops = [sh]
    ups = []
    for fl in range(5):
        z0 = GH + 0.7 + fl * FH
        ups += upper("front", (-6.4, -3.8, -1.3, 1.3, 3.8, 6.4), z0, z0 + 1.8, 1.25, r, deep=0.8)
    ops += ups
    bwins = []
    for fl in range(5):
        z0 = GH + 0.8 + fl * FH
        bwins += row("back", (-6.0, -1.5, 3.5) if fl % 2 else (-4.0, 0.0), z0, z0 + 1.5, 1.1, r=r)
    ops += bwins + [F.Opening("back", -5.0, -3.6, 0.0, 2.6, depth=0.18, back="metal_dark", kind="door")]
    F.mass(b, W, D, H, wall, "roof_warm", ops, z_cuts=(GH,) + tuple(GH + k * FH for k in range(1, 5)), seed="hotel",
           step=1.6, side_step=2.4)
    corner_pilasters(b, W, H, trim, w=0.5, base_mat="marble_black")
    with F.face_frame(b, "front", W, D):
        G.storefront(b, sh, [(-7.2, -2.7, "window"), (-2.7, -1.55, "pier"), (-1.55, 1.55, "door2"),
                             (1.55, 2.7, "pier"), (2.7, 7.2, "window")],
                     frame="gold_trim", bulkhead="marble_black", pier="marble_cream", leaf="gold_door", transom_h=0.7,
                     sill="marble_black", interior=G.interior_hotel_lobby(), seed="ht_sf", panel="gold_trim")
        plinth(b, [(-W / 2 + 0.5, -7.2), (7.2, W / 2 - 0.5)], 0.6, "marble_black")
        for x in (-7.45, 7.45):
            pilaster(b, x, 0.0, GH - 0.3, 0.42, "marble_cream", cap="gold_trim", base="marble_black")
        # gold canopy with bulbs, brass posts and a red carpet
        b.span(-2.3, 2.3, 0.0, 4.2, 3.75, 4.05, "gold_bright", bevel=0.05, seg=2, sub=(1.5, 1.5, 0))
        b.span(-2.2, 2.2, 0.05, 4.1, 3.7, 3.76, "window_ceiling", bevel=0)
        for k in range(5):
            for j in range(3):
                bulb(b, (-1.6 + k * 0.8, 0.9 + j * 1.2, 3.68), r=0.05)
        F.text(b, "HOTEL CORONADO", 0.2, 0.0, "metal_black", at=(0, 4.21, 3.9), font=F.FONT_SANS)
        for sx in (-1, 1):
            b.cyl(0.05, 3.6, (sx * 2.15, 4.0, SW), "brass_polished", n=10, bevel=0)
            b.cyl(0.09, 0.08, (sx * 2.15, 4.0, SW), "brass_polished", n=10, bevel=0.01, seg=1)
            b.tube([(sx * 2.0, 3.9, 4.05), (sx * 2.0, 0.05, 5.6)], 0.02, "brass_polished", sides=5)
            G.sconce(b, sx * 2.1, 2.7, style="lantern")
            topiary_pot(b, sx * 2.55, 0.5, SW, f"ht_top{sx}", h=1.5, pot="glaze_white")
        b.decal(b.span(-0.8, 0.8, 0.0, 4.0, SW + 0.002, SW + 0.012, "fabric_carpetred", bevel=0))
        b.span(-0.85, 0.85, -0.02, 4.02, SW + 0.0, SW + 0.006, "brass_polished", bevel=0)
        F.text(b, "CORONADO", 0.55, 0.03, "gold_bright", at=(0, 0.06, 4.55), font=F.FONT_SERIF, spacing=1.2)
        G.plaque(b, 2.1, 1.6, "HOTEL\nCORONADO", w=0.4, h=0.3)
        G.wet_strip(b, -2.3, 2.3, 4.25, 0.35, SW + 0.007, wet=0.6)
        for i, op in enumerate(ups):
            fl = i // 6
            st = dict(head="flat" if fl else "hood", mullions="cross", life=r.random(), wall=wall,
                      lite=fl >= 2 and i % 6 not in (0, 5))
            if fl == 0 and i in (0, 2, 3, 5):
                st["awning"] = ("fabric_coral", "fabric_white")
                st["flowers"] = False
            if fl == 1 and i % 6 in (1, 4):
                st.update(flowers=True, bloom="foliage_bougpink")
            if fl == 3 and i % 6 == 2:
                st.update(ac=True, life=0.97)
            G.window(b, op, f"ht_w{i}", trim, frame="lacquer_white", style=st)
        for x in (-5.1, -2.55, 0.0, 2.55, 5.1):
            b.span(x - 0.18, x + 0.18, -0.02, 0.1, GH, H - 0.6, trim, bevel=0.03, seg=1, sub=(0, 0, 3.0))
        b.sweep([(-o, u) for o, u in F.PROFILES["band"]], [(-W / 2 + 0.5, 0.0, GH - 0.05), (W / 2 - 0.5, 0.0, GH - 0.05)],
                deep)
        G.bougainvillea(b, -7.7, -5.0, GH + 0.25, 2.5, "ht_boug", density=0.9)
    F.cornice(b, W, D, H - 0.45, trim, kind="cornice_big")
    F.parapet(b, W, D, H, 1.0, wall)
    z = H
    rooftop_letters(b, "HOTEL", 0.0, 5.0, z, 2.0, "neon_red")
    R.membrane_wear(b, W, D, z, "ht_r", n=5, keep_out=[(0, 0, 12, 7)])
    R.gravel_bed(b, -6.5, 6.5, -2.8, 3.6, z, mat="gravel_warm")
    R.pavers(b, [(-6.0, 0.4), (6.0, 0.4)], z + 0.03, seed="ht_pv")
    R.pavers(b, [(0.0, -2.5), (0.0, 3.3)], z + 0.03, seed="ht_pv2")
    R.planter(b, -7.4, -4.4, 1.6, 3.4, z, h=0.55, seed="ht_pl1", greens="shrub", flowers="foliage_bougpink", trees=1)
    R.planter(b, 4.4, 7.4, 1.6, 3.4, z, h=0.55, seed="ht_pl2", greens="boxwood", flowers="foliage_flowerwhite", trees=1)
    R.planter(b, -7.4, -4.4, -2.6, -1.2, z, h=0.5, seed="ht_pl3", greens="shrub", flowers="foliage_flowerred")
    R.planter(b, 4.4, 7.4, -2.6, -1.2, z, h=0.5, seed="ht_pl4", greens="shrub", flowers="foliage_floweryellow")
    R.pergola(b, -3.2, 3.2, -1.6, 2.4, z + 0.03, h=2.4, seed="ht_pg")
    for k, x in enumerate((-2.0, 0.0, 2.0)):
        R.deck_chair(b, x, 0.4, z + 0.05, rot=math.pi, fabric=("fabric_cream", "fabric_coral", "fabric_cream")[k],
                     frame="wood_light")
    R.stair_housing(b, 5.6, -4.2, z, 3.0, 2.4, 2.8, wall, seed="ht_sh", rot=math.pi)
    R.ac_unit(b, -4.0, -4.6, z, rot=0.0, w=2.2, d=1.3, h=1.1, seed="ht_ac1", fans=2)
    R.wet_patch(b, -2.5, -5.0, z, 0.6, mat="roof_warm", seed="ht_wp")
    R.antenna(b, 7.0, -5.3, z, h=3.2)
    R.roof_extras(b, W, D, H, "ht_rx", keep_out=[(0, 0.4, 15, 7), (5.6, -4.2, 3.4, 3), (-4, -4.6, 2.6, 1.6),
                                                (0, 5, 10, 2)], n=0.4, ladder=False)
    G.party_wall(b, "left", W, D, H, wall, "ht_pwl", ghost="HOTEL CORONADO\nFIREPROOF · 200 ROOMS · RADIO")
    G.party_wall(b, "right", W, D, H, wall, "ht_pwr", ghost="SUNSET BAY\nTHE BRIGHTEST CITY BY THE SEA")
    with F.face_frame(b, "back", W, D):
        fire_escape(b, 1.2, 6.8, [GH + k * FH + 0.75 for k in range(4)], H, "ht_fe")
    back_wall_life(b, W, H, wall, "ht_b", door_a=-4.3, pipes=(-7.6, 7.6), condensers=())
    G.back_details(b, W, H, wall, "ht_bd", ac_units=((-1.5, GH + FH + 0.9), (-4.0, GH + 3 * FH + 0.9)), vents=2,
                   lights=((-2.8, 2.9),))


# --------------------------------------------------------------------------- #
# bldg_corner_12m
# --------------------------------------------------------------------------- #

def bldg_corner_12m(b):
    """Three sky-blue floors on a corner: a drugstore with a soda fountain behind chrome-framed glass on
    the front, a soda-and-sandwich bar on the side, awnings both ways, a neon DRUGS blade on the corner."""
    r = rng("corner")
    W, GH, FH = 12.0, 4.4, 3.2
    H = GH + 2 * FH
    wall, trim, deep = "stucco_sky", "stucco_trimsky", "stucco_deepsky"
    shF = shop("front", -5.2, 4.9, 3.4, 2.5, floor="glaze_white")
    shR = shop("right", -4.4, 3.8, 3.4, 2.4, floor="glaze_white")
    ups = []
    for fl in range(2):
        z0 = GH + 0.7 + fl * FH
        ups += upper("front", (-4.0, -1.3, 1.4, 4.1), z0, z0 + 1.8, 1.3, r)
        ups += upper("right", (-4.1, -1.4, 1.3, 4.0), z0, z0 + 1.8, 1.3, r)
    ops = [shF, shR] + ups
    ops += [F.Opening("back", -4.0, -3.0, 0.0, 2.25, depth=0.18, back="metal_dark", kind="door")]
    ops += row("back", (-1.0, 2.0, 4.5), GH + 0.9, GH + 2.3, 1.0, r=r)
    F.mass(b, W, D, H, wall, "roof_light", ops, z_cuts=(GH, GH + FH), seed="corner")
    corner_pilasters(b, W, H, trim, w=0.44, base_mat="glaze_navy")
    for face in ("front", "right"):
        with F.face_frame(b, face, W, D):
            if face == "front":
                G.storefront(b, shF, [(-5.2, 2.9, "window"), (2.9, 3.4, "pier"), (3.4, 4.9, "door")],
                             frame="chrome_bright", bulkhead="glaze_navy", pier="glaze_white", leaf="chrome_bright",
                             handle="chrome_bright", kick="chrome_bright", transom_h=0.5, sill="glaze_white",
                             interior=G.interior_shelves(fountain=True), seed="cn_sf", lettering="prescriptions · soda")
                F.awning(b, -5.4, 3.1, 3.8, 1.5, 0.6, ("fabric_sky", "fabric_white"), "cn_awf", valance=0.25,
                         scallop=0.3, stripe_w=0.34)
                awning_drip(b, -5.4, 3.1, 1.5)
                F.sign_board(b, -1.2, 4.1, 5.0, 0.5, "CORNER DRUGS & SODA", board="lacquer_white",
                             letters="lacquer_navy", depth=0.08)
                G.sconce(b, 3.15, 2.7, mat="chrome_bright", style="globe")
                G.door_mat(b, 4.15, 1.3, SW)
                G.hanging_sign(b, -5.55, 3.3, "Rx", board="lacquer_white", letters="lacquer_red", w=0.6, h=0.6,
                               font=F.FONT_SERIF)
            else:
                G.storefront(b, shR, [(-4.4, 3.8, "window")], frame="chrome_bright", bulkhead="glaze_navy",
                             leaf="chrome_bright", transom_h=0.5, sill="glaze_white",
                             interior=G.interior_cafe(), seed="cn_sr")
                F.awning(b, -4.6, 4.0, 3.8, 1.5, 0.6, ("fabric_sky", "fabric_white"), "cn_awr", valance=0.25,
                         scallop=0.3, stripe_w=0.34)
                awning_drip(b, -4.6, 4.0, 1.5)
                F.sign_board(b, 0.0, 4.1, 4.0, 0.5, "SODA FOUNTAIN", board="lacquer_white", letters="lacquer_red",
                             depth=0.08)
                G.poster(b, -5.0, 1.9, 0.55, 0.8, ("plastic_red", "plastic_cream", "plastic_yellow", "plastic_navy"),
                         "COLA", frame="chrome_bright")
            for i, op in enumerate([o for o in ups if o.face == face]):
                st = dict(head="hood", mullions="cross", life=r.random(), wall=wall)
                if i == 2:
                    st.update(flowers=True, bloom="foliage_floweryellow")
                if i == 5:
                    st.update(ac=True, life=0.97)
                G.window(b, op, f"cn_w{face}{i}", trim, frame="lacquer_white", style=st)
            b.sweep([(-o, u) for o, u in F.PROFILES["band"]],
                    [(-(W if face == "front" else D) / 2 + 0.44, 0.0, GH - 0.05),
                     ((W if face == "front" else D) / 2 - 0.44, 0.0, GH - 0.05)], trim)
    with F.face_frame(b, "front", W, D):
        with b.at((W / 2 + 0.2, 0.2, 0), rz=-math.pi / 4):
            blade_sign(b, 0.0, 5.2, H + 1.4, "DRUGS", "cn_bl", face="lacquer_navy", neon="neon_white",
                       edge="neon_red", out=0.9, t=0.45)
    hw, hd = W / 2, D / 2
    prof = [(-o, u) for o, u in F.PROFILES["cornice"]]
    b.sweep(prof, [(-hw, hd, H - 0.32), (hw, hd, H - 0.32), (hw, -hd, H - 0.32)], trim)
    F.parapet(b, W, D, H, 0.85, wall)
    z = H
    R.membrane_wear(b, W, D, z, "cn_r", n=6)
    R.ac_unit(b, -3.0, -3.0, z, rot=0.0, w=1.8, d=1.2, h=1.0, seed="cn_ac", fans=2)
    R.wet_patch(b, -1.7, -3.9, z, 0.6, mat="roof_light", seed="cn_wp")
    R.duct(b, [(-3.0, -2.2, z + 0.6), (-3.0, 1.8, z + 0.6), (-0.8, 1.8, z + 0.6)], w=0.45, h=0.38, stands_z=z)
    R.skylight(b, 2.0, 0.6, z, w=1.6, l=2.4, kind="ridge")
    R.skylight(b, 2.0, -3.0, z, w=1.2, l=1.2, kind="dome")
    R.exhaust_fan(b, -4.4, 3.8, z, r=0.36)
    R.satellite_dish(b, 5.2, -5.2, z + 0.85, r=0.45, yaw=-0.6, tilt=0.6)
    R.roof_hatch(b, 4.4, 3.6, z)
    for k in range(3):
        R.vent_pipe(b, r.uniform(-5, 5), r.uniform(-5, 5), z, h=r.uniform(0.4, 0.8), cap=r.choice(("cone", "goose")))
    R.gravel_bed(b, -W / 2 + 0.3, W / 2 - 0.3, -hd + 0.3, -hd + 1.2, z)
    R.roof_extras(b, W, D, H, "cn_rx", keep_out=[(-3, -3, 2.5, 1.8), (-3, 0, 1, 5), (2, 0.6, 2, 3), (2, -3, 1.5, 1.5)],
                  n=1.2)
    G.party_wall(b, "left", W, D, H, wall, "cn_pwl", ghost="CORNER DRUGS\nMALTS · SUNDAES · TONICS")
    back_wall_life(b, W, H, wall, "cn_b", door_a=-3.5, pipes=(-5.6,), condensers=((1.0, 3.0),))
    G.back_details(b, W, H, wall, "cn_bd", ac_units=((2.0, GH + 0.95),), vents=2, lights=((-2.8, 2.6),))


# --------------------------------------------------------------------------- #
# bldg_diner_12m
# --------------------------------------------------------------------------- #

def diner_interior():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        G.checker_floor(b, a0 + 0.02, a1 - 0.02, y0, yb + 0.02, z0, mats=("glaze_black", "glaze_white"), tile=0.35)
        b.span(a0 + 0.4, a1 - 0.4, yb + 0.4, yb + 0.95, z0, z0 + 1.05, "chrome_bright", bevel=0.03, seg=1)
        b.span(a0 + 0.35, a1 - 0.35, yb + 0.35, yb + 1.0, z0 + 1.05, z0 + 1.1, "glaze_red", bevel=0.02, seg=1)
        for i in range(int((w - 1.0) / 0.7)):
            x = a0 + 0.8 + i * 0.7
            b.cyl(0.03, 0.7, (x, yb + 1.3, z0), "chrome_bright", n=6, bevel=0)
            b.cyl(0.18, 0.1, (x, yb + 1.3, z0 + 0.7), "leather_red", n=10, bevel=0.03, seg=1)
        for i in range(int((w - 0.6) / 1.8)):
            x = a0 + 1.1 + i * 1.8
            b.box((1.2, 0.5, 0.42), (x, y0 - 0.5, z0 + 0.21), "leather_red", bevel=0.08, seg=2)
            b.box((1.2, 0.16, 0.7), (x, y0 - 0.8, z0 + 0.6), "leather_red", bevel=0.06, seg=2)
            b.box((0.8, 0.5, 0.04), (x, y0 - 0.3, z0 + 0.74), "glaze_white", bevel=0.01, seg=1)
            b.box((0.82, 0.52, 0.02), (x, y0 - 0.3, z0 + 0.72), "chrome_bright", bevel=0)
            b.cyl(0.04, 0.12, (x - 0.25, y0 - 0.3, z0 + 0.76), "glaze_red", n=6, bevel=0)
            b.cyl(0.04, 0.12, (x + 0.25, y0 - 0.3, z0 + 0.76), "glaze_yellow", n=6, bevel=0)
        b.span(a0 + 0.3, a1 - 0.3, yb + 0.01, yb + 0.04, z0 + 1.6, z0 + 2.4, "chrome_smoked", bevel=0)
        for k in range(5):
            G.menu_board(b, a0 + w * (k + 0.5) / 5, z0 + 2.7, w=0.9, h=0.45, frame="chrome_bright", y=yb + 0.02,
                         title=("BURGERS", "SHAKES", "PIE", "EGGS", "FRIES")[k], lines=3)
        for k in range(int(w / 1.8)):
            G.pendant(b, a0 + 0.9 + k * 1.8, y0 - 0.6, z0 + h, drop=0.6, shade="lacquer_red")
        b.box((0.8, 0.5, 1.5), (a1 - 0.7, yb + 0.5, z0 + 0.75), "lacquer_red", bevel=0.1, seg=2)
        b.box((0.6, 0.06, 0.6), (a1 - 0.7, yb + 0.76, z0 + 1.1), "glass_shop", bevel=0.02, seg=1)
        b.box((0.5, 0.05, 0.08), (a1 - 0.7, yb + 0.77, z0 + 1.45), "neon_pink", bevel=0.01, seg=1)
    return fn


def bldg_diner_12m(b):
    """One-storey retro diner: wraparound chrome-framed glass with booths, counter, stools, a checkered
    floor and a jukebox behind it, teal glazed tiles, chrome bands, a neon DINER sign and a billboard."""
    r = rng("diner")
    W, H = 12.0, 4.8
    wall, trim = "stucco_white", "stucco_coral"
    sh = shop("front", -5.4, 5.3, 3.5, 3.0, floor="glaze_white")
    ops = [sh, F.Opening("back", 2.0, 3.0, 0.0, 2.25, depth=0.18, back="metal_dark", kind="door")]
    ops += row("back", (-3.0, 0.0), 1.4, 2.5, 1.0, r=r)
    F.mass(b, W, D, H, wall, "roof_grey", ops, z_cuts=(1.0, 3.9), seed="diner")
    with F.face_frame(b, "front", W, D):
        G.storefront(b, sh, [(-5.4, 3.4, "window"), (3.4, 3.9, "pier"), (3.9, 5.3, "door")], frame="chrome_bright",
                     bulkhead="glaze_teal", pier="glaze_teal", leaf="chrome_bright", handle="chrome_bright",
                     kick="chrome_bright", transom_h=0.0, bulk_h=0.6, sill="glaze_white", interior=diner_interior(),
                     seed="dn_sf", mull=1.0)
        for z, m, hh in ((0.62, "chrome_bright", 0.06), (3.55, "chrome_bright", 0.1), (4.05, "lacquer_coral", 0.4)):
            b.span(-W / 2 - 0.02, W / 2 + 0.02, -0.01, 0.06, z, z + hh, m, bevel=0.02, seg=1)
        b.span(-W / 2, W / 2, -0.01, 0.04, 0.0, 0.62, "glaze_teal", bevel=0.02, seg=1)
        b.sheet(lambda u, v: Vector((3.4 + 2.4 * u, 1.8 * v, 3.65 + 0.35 * v + 0.15 * math.sin(math.pi * u))), 4, 3,
                "lacquer_teal", thickness=0.06)
        b.tube([(5.6, 1.7, 3.95), (5.6, 1.7, SW)], 0.05, "chrome_bright", sides=8)
        G.sconce(b, -5.75, 2.6, mat="chrome_bright", style="globe")
        G.sconce(b, 3.65, 2.6, mat="chrome_bright", style="globe")
        G.door_mat(b, 4.6, 1.2, SW)
        G.poster(b, 3.65, 1.4, 0.36, 0.5, ("plastic_yellow", "plastic_red", "plastic_cream", "plastic_red"), "PIE",
                 frame="chrome_bright")
        G.wet_strip(b, 3.4, 5.8, 1.85, 0.3, SW + 0.007, wet=0.6)
    F.parapet(b, W, D, H, 0.6, wall)
    z = H
    with F.face_frame(b, "front", W, D):
        b.box((5.2, 0.25, 1.5), (-1.4, -0.1, H + 1.4), "lacquer_teal", bevel=0.12, seg=3)
        b.box((5.4, 0.15, 1.7), (-1.4, -0.2, H + 1.4), "lacquer_red", bevel=0.12, seg=2)
        F.text(b, "DINER", 1.0, 0.06, "neon_pink", at=(-1.4, 0.06, H + 1.45), font=F.FONT_SANS, spacing=1.1)
        bulb_line(b, (-3.9, 0.07, H + 2.2), (1.1, 0.07, H + 2.2), spacing=0.3)
        bulb_line(b, (-3.9, 0.07, H + 0.6), (1.1, 0.07, H + 0.6), spacing=0.3)
        pts = [(1.6, 0.1, H + 2.6), (2.6, 0.1, H + 2.2), (3.2, 0.1, H + 1.2), (3.6, 0.1, H + 0.3)]
        b.tube(pts, 0.08, "lacquer_red", sides=6)
        b.tube([(p[0], p[1] + 0.06, p[2]) for p in pts], 0.035, "neon_gold", sides=5)
        for k in range(2):
            b.box((0.12, 0.1, 1.0), (-3.6 + k * 4.4, -0.3, H + 0.3), "metal_black", bevel=0)

    def art(b, w, h):
        b.box((w, 0.02, h), (0, 0.0, h / 2), "plastic_navy", bevel=0)
        b.box((w, 0.025, h * 0.35), (0, 0.003, h * 0.175), "plastic_pink", bevel=0)
        b.cyl(h * 0.28, 0.03, (w * 0.28, 0.006, h * 0.62), "plastic_yellow", n=20, axis="Y", bevel=0)
        F.text(b, "MIDNIGHT KISS", h * 0.16, 0.0, "paint_white", at=(-w * 0.12, 0.012, h * 0.62), font=F.FONT_SERIF)
        F.text(b, "IN THEATRES FRIDAY", h * 0.07, 0.0, "paint_white", at=(-w * 0.12, 0.012, h * 0.42))
        for k in range(5):
            b.box((0.18, 0.03, h * (0.12 + 0.05 * (k % 3))), (-w * 0.4 + k * 0.32, 0.012, h * 0.2), "metal_black",
                  bevel=0)
    R.billboard(b, 1.0, -2.0, z, w=7.0, h=3.2, rot=0.0, art=art, legs=2.4)
    R.ac_unit(b, -3.8, -4.2, z, rot=0.0, w=1.6, d=1.1, h=1.0, seed="dn_ac")
    R.wet_patch(b, -2.6, -4.7, z, 0.6, mat="roof_grey", seed="dn_wp")
    R.exhaust_fan(b, 4.4, -4.6, z, r=0.5)
    R.exhaust_fan(b, 3.0, -4.6, z, r=0.4)
    R.duct(b, [(4.4, -3.6, z + 0.5), (4.4, 0.8, z + 0.5)], w=0.5, h=0.4, stands_z=z)
    R.membrane_wear(b, W, D, z, "dn_r", n=5)
    R.vent_pipe(b, -5.0, 1.0, z, h=0.6, cap="goose")
    R.roof_drain(b, -5.2, -5.2, z)
    R.roof_extras(b, W, D, H, "dn_rx", keep_out=[(1, -2.5, 8, 2.5), (-3.8, -4.2, 2, 1.6), (4, -3, 2.5, 4)], n=0.8)
    G.party_wall(b, "left", W, D, H, wall, "dn_pwl")
    G.party_wall(b, "right", W, D, H, wall, "dn_pwr")
    back_wall_life(b, W, H, wall, "dn_b", door_a=2.5, pipes=(-5.6, 5.6), condensers=((-1.5, 2.7),))
    G.back_details(b, W, H, wall, "dn_bd", vents=3, lights=((1.0, 2.6),))
    # kitchen exhaust grease stain down the back wall and a hosed-down puddle by the back door
    with F.face_frame(b, "back", W, D):
        G.stain(b, -4.4, H - 0.2, 0.6, 2.4, wall, grime=0.9, wet=0.3)
        G.wet_strip(b, 1.5, 3.5, 0.8, 0.6, 0.006, wet=0.85, mat="concrete_grey")


# --------------------------------------------------------------------------- #
# bldg_laundromat_12m: Rosa's Wash & Fold, Lou's home (the flat upstairs)
# --------------------------------------------------------------------------- #

def bldg_laundromat_12m(b):
    """Two floors of sky-blue stucco: Rosa's Wash & Fold, a white-framed laundromat front with two rows of
    washers and a folding counter behind the glass, a striped sky awning, the name on a navy board in teal
    neon, OPEN 24 HRS in the window, a WASH hanging sign; the family's flat upstairs with flower boxes,
    curtains and washing strung between the windows."""
    r = rng("laundromat")
    W, GH, FH = 12.0, 4.4, 3.2
    H = GH + FH
    wall, trim, deep = "stucco_sky", "stucco_trimsky", "stucco_deepsky"
    sh = shop("front", -5.3, 5.3, 3.6, 3.4, floor="glaze_white")
    ups = upper("front", (-3.8, 0.0, 3.8), GH + 0.65, GH + 2.5, 1.3, r, depth=0.26)
    ops = [sh] + ups + [F.Opening("back", 2.5, 3.5, 0.0, 2.25, depth=0.18, back="metal_dark", kind="door")]
    ops += row("back", (-3.0, 0.0), 1.4, 2.6, 1.0, r=r) + row("back", (-3.0, 0.0, 3.0), GH + 0.9, GH + 2.4, 1.0, r=r)
    F.mass(b, W, D, H, wall, "roof_light", ops, z_cuts=(GH, 0.6), seed="laundromat")
    corner_pilasters(b, W, H, deep, w=0.42, base_mat="glaze_white")
    with F.face_frame(b, "front", W, D):
        G.storefront(b, sh, [(-5.3, 2.4, "window"), (2.4, 2.8, "pier"), (2.8, 4.4, "door"), (4.4, 5.3, "window")],
                     frame="lacquer_white", bulkhead="glaze_sky", pier="glaze_white", leaf="lacquer_white",
                     handle="chrome_bright", kick="chrome_bright", transom_h=0.5, sill="glaze_white",
                     interior=laundry_interior(), seed="rw_sf", lettering="wash · dry · fold", letter_mat="lacquer_navy")
        F.sign_board(b, -0.6, 4.05, 7.4, 0.62, "ROSA'S WASH & FOLD", board="lacquer_navy", letters="neon_teal",
                     depth=0.12, letter_depth=0.03)
        F.awning(b, -5.2, 2.3, 3.65, 1.3, 0.6, ("fabric_sky", "fabric_white"), "rw_aw", valance=0.28, scallop=0.25,
                 stripe_w=0.34)
        awning_drip(b, -5.2, 2.3, 1.3)
        F.text(b, "OPEN 24 HRS", 0.2, 0.03, "neon_pink", at=(-3.4, -0.4, 2.55), font=F.FONT_SANS)
        G.hanging_sign(b, 5.75, 3.25, "WASH", board="lacquer_white", letters="lacquer_navy", shape="oval", w=0.8,
                       h=0.5, font=F.FONT_SANS)
        G.sconce(b, 2.6, 2.75, mat="chrome_bright", style="globe")
        G.door_mat(b, 3.6, 1.3, SW, text="ROSA")
        G.poster(b, -5.7, 1.9, 0.42, 0.6, ("plastic_cream", "plastic_teal", "plastic_navy", "plastic_pink"), "SOAP",
                 frame="lacquer_white")
        for i, op in enumerate(ups):
            st = dict(head="flat", mullions="cross", life=0.4 + 0.25 * i, wall=wall, curtains=True,
                      curtain_mat=("fabric_curtainblue", "fabric_pink", "fabric_curtain")[i])
            if i != 1:
                st.update(flowers=True, bloom=("foliage_flowerred", "foliage_bougpink")[i // 2])
            G.window(b, op, f"rw_w{i}", trim, frame="lacquer_white", style=st)
        # the washing strung between the upstairs windows (frame space: out from the wall)
        G.laundry_line(b, (-3.1, 0.3, GH + 2.75), (-0.7, 0.3, GH + 2.7), "rw_l1")
        G.laundry_line(b, (0.7, 0.3, GH + 2.75), (3.1, 0.3, GH + 2.7), "rw_l2")
        b.sweep([(-o, u) for o, u in F.PROFILES["band"]], [(-W / 2 + 0.42, 0.0, GH - 0.03), (W / 2 - 0.42, 0.0, GH - 0.03)],
                trim)
        G.wet_strip(b, 2.9, 4.3, 0.6, 0.4, SW + 0.007, wet=0.7)
        G.bougainvillea(b, W / 2 - 1.6, W / 2 + 0.05, H + 0.6, GH + 0.4, "rw_boug", density=0.7, spill=0.1)
    F.cornice(b, W, D, H - 0.3, trim, kind="cornice")
    F.parapet(b, W, D, H, 0.8, wall)
    z = H
    R.membrane_wear(b, W, D, z, "rw_r", n=6)
    R.water_tank(b, -3.4, -2.6, z, r=1.0, h=1.8, leg_h=1.8, seed="rw_wt")
    R.exhaust_fan(b, 2.6, -3.0, z, r=0.42)
    R.exhaust_fan(b, 3.8, -3.0, z, r=0.42)
    R.duct(b, [(3.2, -2.4, z + 0.5), (3.2, 1.6, z + 0.5)], w=0.5, h=0.4, stands_z=z)
    R.ac_unit(b, -2.0, 2.6, z, rot=0.0, w=1.4, d=1.0, h=0.9, seed="rw_ac")
    R.vent_pipe(b, 4.6, 3.6, z, h=0.7, cap="goose")
    R.vent_pipe(b, -4.8, 4.2, z, h=0.5)
    R.roof_hatch(b, 0.8, 3.8, z)
    R.planter(b, -5.2, -3.6, 4.0, 5.2, z, h=0.45, seed="rw_pl", greens="shrub", flowers="foliage_flowerred")
    R.deck_chair(b, -1.0, 4.4, z, rot=2.8, lounger=False, frame="lacquer_white")
    R.clutter(b, 1.8, 0.4, z, "rw_cl", n=4, area=1.0)
    R.roof_extras(b, W, D, H, "rw_rx", keep_out=[(-3.4, -2.6, 2.6, 2.6), (3.2, -1.0, 2.0, 4.4), (-2.0, 2.6, 1.8, 1.4)],
                  n=0.6)
    G.party_wall(b, "left", W, D, H, wall, "rw_pwl", ghost="ROSA'S\nWASH · DRY · FOLD")
    G.party_wall(b, "right", W, D, H, wall, "rw_pwr")
    back_wall_life(b, W, H, wall, "rw_b", door_a=3.0, pipes=(-5.6, 5.6), condensers=((-1.5, 3.0),))
    G.back_details(b, W, H, wall, "rw_bd", ac_units=((0.0, GH + 0.95),), vents=3)


# --------------------------------------------------------------------------- #
# bldg_pawnshop_12m: Benny's Pawn & Photo (Lou's fence for pictures and gear)
# --------------------------------------------------------------------------- #

def bldg_pawnshop_12m(b):
    """Two floors of mustard stucco: Benny's Pawn & Photo, a black front behind a steel security grille,
    shelves of cameras, radios and guitars inside, the three gold balls on a bracket, BENNY'S in gold neon
    over the door, WE BUY GOLD and CAMERAS in the window, a big camera sign with a flash on the upper wall."""
    r = rng("pawnshop")
    W, GH, FH = 12.0, 4.3, 3.1
    H = GH + FH
    wall, trim, deep = "stucco_mustard", "stucco_trimmustard", "stucco_deepmustard"
    sh = shop("front", -5.3, 5.3, 3.5, 3.2, floor="wood_floor")
    ups = upper("front", (-3.6, 3.6), GH + 0.7, GH + 2.4, 1.3, r, depth=0.26)
    ops = [sh] + ups + [F.Opening("back", -1.0, 0.0, 0.0, 2.25, depth=0.18, back="metal_dark", kind="door")]
    ops += row("back", (-3.0, 3.0), GH + 0.9, GH + 2.2, 1.0, r=r)
    F.mass(b, W, D, H, wall, "roof_grey", ops, z_cuts=(GH, 0.6), seed="pawnshop")
    corner_pilasters(b, W, H, deep, w=0.4, base_mat="glaze_black")
    with F.face_frame(b, "front", W, D):
        G.storefront(b, sh, [(-5.3, -0.8, "window"), (-0.8, -0.4, "pier"), (-0.4, 1.2, "door"), (1.2, 1.6, "pier"),
                             (1.6, 5.3, "window")],
                     frame="lacquer_black", bulkhead="glaze_black", pier="glaze_black", leaf="lacquer_black",
                     handle="brass_polished", kick="brass_polished", transom_h=0.5, sill="glaze_black",
                     interior=G.interior_shelves(("plastic_black", "chrome_bright", "plastic_red", "wood_cherry",
                                                  "plastic_black", "gold_bright"), floor=("glaze_black", "glaze_cream")),
                     seed="bp_sf")
        # the security grille: steel bars over the two windows
        for a0, a1 in ((-5.25, -0.85), (1.65, 5.25)):
            n = int((a1 - a0) / 0.16)
            for k in range(n + 1):
                b.box((0.025, 0.03, 2.75), (a0 + (a1 - a0) * k / n, 0.06, SW + 0.55 + 1.375), "metal_black", bevel=0)
            for zz in (SW + 0.6, SW + 1.9, SW + 3.25):
                b.box((a1 - a0, 0.035, 0.05), ((a0 + a1) / 2, 0.075, zz), "metal_black", bevel=0)
        F.sign_board(b, 0.4, 3.95, 4.2, 0.62, "BENNY'S", board="lacquer_black", letters="neon_gold", depth=0.12,
                     letter_depth=0.035)
        F.sign_board(b, 0.4, 3.45, 3.4, 0.3, "PAWN & PHOTO", board="lacquer_red", letters="lacquer_cream", depth=0.08)
        F.text(b, "WE BUY GOLD", 0.2, 0.03, "neon_gold", at=(-3.0, -0.4, 2.6), font=F.FONT_SANS)
        F.text(b, "CAMERAS", 0.2, 0.03, "neon_red", at=(3.4, -0.4, 2.6), font=F.FONT_SANS)
        # the pawnbroker's three gold balls on a scrolled bracket
        b.tube([(-5.75, 0.0, 3.55), (-5.75, 0.9, 3.55)], 0.035, "metal_black", sides=6)
        for k, (dx, dz) in enumerate(((-0.22, 0.0), (0.22, 0.0), (0.0, -0.34))):
            b.cyl(0.008, 0.3, (-5.75 + dx * 0.4, 0.8, 3.2 + dz * 0.3), "metal_black", n=4, bevel=0)
            b.ellipsoid(0.17, (-5.75 + dx, 0.8, 3.12 + dz), "gold_bright", n=12, rings=8)
        # the camera sign on the upper wall: body, lens, flash (lit at night)
        cx, cz = 0.0, GH + 1.55
        b.box((2.0, 0.24, 1.2), (cx, 0.14, cz), "lacquer_black", bevel=0.08, seg=2)
        b.box((0.6, 0.24, 0.3), (cx - 0.55, 0.14, cz + 0.72), "lacquer_black", bevel=0.05, seg=1)
        b.box((0.42, 0.06, 0.22), (cx + 0.6, 0.29, cz + 0.4), "neon_white", bevel=0.02, seg=1)
        b.cyl(0.42, 0.26, (cx, 0.26, cz - 0.05), "chrome_bright", n=24, axis="Y", bevel=0.03, seg=2)
        b.cyl(0.3, 0.06, (cx, 0.52, cz - 0.05), "glass_car", n=24, axis="Y", bevel=0)
        b.ring(0.42, 0.48, 0.25, 0.53, (cx, 0.0, cz - 0.05), "neon_gold", n=24, rot=(-math.pi / 2, 0, 0))
        for i, op in enumerate(ups):
            G.window(b, op, f"bp_w{i}", trim, frame="lacquer_black",
                     style=dict(head="flat", mullions="cross", life=0.3 + 0.4 * i, wall=wall, blinds=i == 0))
        G.sconce(b, -0.8, 2.75, mat="brass_polished", style="lantern")
        G.door_mat(b, 0.4, 1.3, SW, text="BENNY")
        G.plaque(b, 1.4, 1.5, "SINCE\n1979", w=0.28, h=0.2)
        b.sweep([(-o, u) for o, u in F.PROFILES["band"]], [(-W / 2 + 0.4, 0.0, GH - 0.03), (W / 2 - 0.4, 0.0, GH - 0.03)],
                trim)
        G.wet_strip(b, -0.3, 1.1, 0.6, 0.4, SW + 0.007, wet=0.6)
    F.cornice(b, W, D, H - 0.3, trim, kind="cornice")
    F.parapet(b, W, D, H, 0.8, wall)
    z = H
    R.membrane_wear(b, W, D, z, "bp_r", n=5)
    R.ac_unit(b, -3.2, -2.8, z, rot=0.0, w=1.6, d=1.1, h=1.0, seed="bp_ac1", fans=2)
    R.condenser(b, 3.0, -4.2, z, seed="bp_c1")
    R.antenna(b, 4.4, 3.6, z, h=2.8)
    R.satellite_dish(b, -4.8, 4.0, z, r=0.5, yaw=math.pi * 0.8, tilt=0.6, mount="pole")
    R.vent_pipe(b, 1.2, 1.4, z, h=0.6, cap="cone")
    R.skylight(b, 0.6, -1.0, z, w=1.2, l=1.6, kind="dome")
    R.roof_hatch(b, -1.6, 3.6, z)
    R.clutter(b, 2.4, 2.0, z, "bp_cl", n=5, area=1.2)
    R.roof_extras(b, W, D, H, "bp_rx", keep_out=[(-3.2, -2.8, 2.2, 1.8), (3.0, -4.2, 1.2, 1.2), (0.6, -1.0, 1.4, 1.8)],
                  n=0.6)
    G.party_wall(b, "left", W, D, H, wall, "bp_pwl", ghost="BENNY'S\nLOANS · CAMERAS · GOLD")
    G.party_wall(b, "right", W, D, H, wall, "bp_pwr")
    back_wall_life(b, W, H, wall, "bp_b", door_a=-0.5, pipes=(-5.6, 5.6), condensers=((1.8, 3.0),))
    G.back_details(b, W, H, wall, "bp_bd", ac_units=((2.2, GH + 0.95),), vents=2)


GENERATORS = {
    "bldg_boutique_12m": bldg_boutique_12m,
    "bldg_cafe_8m": bldg_cafe_8m,
    "bldg_cinema_24m": bldg_cinema_24m,
    "bldg_apartments_16m": bldg_apartments_16m,
    "bldg_hotel_16m": bldg_hotel_16m,
    "bldg_records_8m": bldg_records_8m,
    "bldg_corner_12m": bldg_corner_12m,
    "bldg_diner_12m": bldg_diner_12m,
    "bldg_laundromat_12m": bldg_laundromat_12m,
    "bldg_pawnshop_12m": bldg_pawnshop_12m,
}
