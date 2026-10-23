"""Downtown towers: deep (24 m) high-rises for the business district.

Same contract as buildings.py and midrise.py: facade along X facing +Y toward the main street, origin at the
ground centre, road z = 0, the sidewalk in front at z = 0.15 (thresholds sit there). These are DEEP: the
footprint is 24 x 24 m (y in [-12, 12]), so the front face is at y = 12. Budget: at most 40k triangles each
(Godot makes the LODs). The detail sits where the game camera (62 degrees down from about 30 m over the street)
looks: the street level and the lower facade, and, for the far views, the roofs. The shafts repeat, but with
bands, fins, setbacks and lit floors so they never read flat.

- tower_glass_24m: 1200 Meridian, a blue-green glass office tower of twelve floors over a double-height lobby
  (security desk, a mural, a red ribbon sculpture, elevators) behind a glass wall with a revolving door, under a
  steel canopy; notched corners, deep fins every fourth mullion, a louvred plant floor, three lit office floors;
  a glass crown screen round the roof plant, a window-washing crane, and a helipad on the penthouse.
- tower_deco_24m: The Halcyon, a 1931 art-deco skyscraper in cream terracotta stepping back in three setbacks to
  a lit crown and a spire: piers, gold spandrels, chevrons, zigzag friezes, a grand stepped arch with brass doors
  and a sunburst grille, Gilt & Co. jewellers and the Skyline Cafe either side, terrace gardens, a water tank.
- tower_hotel_24m: The Grand Lumiere, a 1960s hotel: a slab of balconies with pastel panels on a podium with a
  breeze-block screen, a kidney-shaped porte-cochere canopy lined with bulbs over the drop-off, the lobby, the
  Copa Room lounge and a florist; a rooftop pool deck with umbrellas and loungers under a giant neon name.
"""

import math
import os

import bmesh
from mathutils import Vector

from .core import _m, rng
from . import facade as F
from . import facade3 as G
from . import plants
from . import roofs as R
from .buildings import SW, bulb, topiary_pot
from .midrise import cooling_tower, lattice, mast, sunburst, zigzag

W = 24.0
D = 24.0
FY = D / 2

_GS = "/usr/share/fonts/gsfonts"
GOTHIC = os.path.join(_GS, "URWGothic-Demi.otf") if os.path.exists(os.path.join(_GS, "URWGothic-Demi.otf")) \
    else F.FONT_SANS
SCRIPT = os.path.join(_GS, "Z003-MediumItalic.otf") if os.path.exists(os.path.join(_GS, "Z003-MediumItalic.otf")) \
    else F.FONT_SERIF

# colours the kit did not have (existing surface prefixes, so Godot picks the right shader)
_m("glass_curtain", "#4c8f95", 0.04, 0.3)        # opaque reflective curtain-wall glass (no night glow)
_m("glass_spandrel", "#2b5660", 0.06, 0.45)      # the darker opaque glass over the slab edges
_m("metal_mullion", "#c3cacc", 0.3, 0.85)        # brushed aluminium
_m("metal_louvre", "#8e979b", 0.45, 0.7)
_m("marble_granite", "#4f4b49", 0.14)            # polished dark granite
_m("concrete_granite2", "#bdb5aa", 0.55)         # honed light granite paving
_m("fabric_carpet", "#6d7380", 0.95, double=True)
_m("fabric_orange", "#ef7d32", 0.9, double=True)
_m("stucco_terracream", "#eddcb9", 0.86)         # glazed terracotta, matt
_m("stucco_terrashade", "#dcc59c", 0.86)
_m("metal_decogold", "#c99d45", 0.36, 0.75)      # satin gold spandrels
_m("lacquer_aqua", "#7fcfcb", 0.12)
_m("lacquer_lemon", "#f2da82", 0.12)
_m("lacquer_peach", "#f3b597", 0.12)
_m("lacquer_lavender", "#bfaee0", 0.12)
_m("stucco_hotel", "#f4efe4", 0.86)
_m("glaze_aquatile", "#5fbfc0", 0.08)


# --------------------------------------------------------------------------- #
# Small geometry helpers
# --------------------------------------------------------------------------- #

def quad(b, pts, mat):
    """One flat polygon through 3D points (current frame), counter-clockwise seen from the side it faces."""
    bm = b.bm
    vs = [bm.verts.new(p) for p in pts]
    bm.faces.new(vs)
    return b._finish(vs, mat, smooth=False)


def wall(b, x0, x1, z0, z1, y, mat, out=1, sub=None):
    """Upright quad in the frame's XZ plane at y, facing +Y (out=1) or -Y (out=-1)."""
    if out > 0:
        return b.pane(x0, x1, z0, z1, y, mat, sub=sub)
    with b.at((0, 0, 0), rz=math.pi):
        return b.pane(-x1, -x0, z0, z1, -y, mat, sub=sub)


def xwall(b, y0, y1, z0, z1, x, mat, out=1):
    """Upright quad in the YZ plane at x, facing +X (out=1) or -X (out=-1)."""
    if out > 0:
        return quad(b, [(x, y1, z0), (x, y1, z1), (x, y0, z1), (x, y0, z0)], mat)
    return quad(b, [(x, y0, z0), (x, y0, z1), (x, y1, z1), (x, y1, z0)], mat)


def ceiling(b, x0, x1, y0, y1, z, mat):
    """Downward-facing horizontal quad."""
    return quad(b, [(x0, y0, z), (x0, y1, z), (x1, y1, z), (x1, y0, z)], mat)


def floor_quad(b, x0, x1, y0, y1, z, mat):
    return quad(b, [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], mat)


def notched(h=12.0, n=1.2):
    """Counter-clockwise outline of a square with notched corners (building space)."""
    a = h - n
    return [(a, -h), (a, -a), (h, -a), (h, a), (a, a), (a, h), (-a, h), (-a, a), (-h, a), (-h, -a), (-a, -a), (-a, -h)]


def views(b, H, extra=()):
    """Preview renders (build_environment2 reads b.meta["views"] and adds its own roof and street views): the
    game camera over the street, a far high view that shows the roof, the base close up, the back corner."""
    p = math.radians(62.0)
    dist = 30.0 / math.sin(p)
    v = [dict(eye=(3.0, 15.0 + math.cos(p) * dist, 30.0), target=(0.0, 15.0, 0.0), lens=24, suffix="game"),
         dict(eye=(46.0, 78.0, H + 34.0), target=(0.0, 0.0, H * 0.55), lens=40, suffix="far"),
         dict(eye=(10.0, 27.0, 5.5), target=(-1.0, 11.0, 4.0), lens=26, suffix="base"),
         dict(eye=(-44.0, -52.0, H * 0.45), target=(0.0, 0.0, H * 0.3), lens=34, suffix="back")]
    v += list(extra)
    b.meta["views"] = v


def planter_box(b, x0, x1, y0, y1, z, seed, h=0.6, mat="concrete_granite", greens="boxwood", flowers=None,
                agaves=0, tree=False, cap="marble_granite"):
    """Granite planter: a box with a polished cap, soil, rounded shrubs, agaves, maybe an olive tree."""
    r = rng(seed)
    b.span(x0, x1, y0, y1, z, z + h, mat, bevel=0.02, seg=1, sub=(1.5, 1.5, 0))
    for (a0, a1, c0, c1) in ((x0 - 0.03, x1 + 0.03, y0 - 0.03, y0 + 0.09), (x0 - 0.03, x1 + 0.03, y1 - 0.09, y1 + 0.03),
                             (x0 - 0.03, x0 + 0.09, y0 + 0.09, y1 - 0.09), (x1 - 0.09, x1 + 0.03, y0 + 0.09, y1 - 0.09)):
        b.span(a0, a1, c0, c1, z + h, z + h + 0.05, cap, bevel=0)
    b.span(x0 + 0.09, x1 - 0.09, y0 + 0.09, y1 - 0.09, z + h - 0.06, z + h + 0.01, "soil_mulch", bevel=0)
    zt = z + h
    e = 0.85 if agaves else 0.1
    hedge(b, x0 + e, x1 - e, y0 + 0.1, y1 - 0.1, zt, seed, greens=greens, flowers=flowers)
    for k in range(agaves):
        px = x0 + 0.45 if k % 2 == 0 else x1 - 0.45
        plants.agave(b, px, (y0 + y1) / 2 + r.uniform(-0.05, 0.05), zt, 0.45, f"{seed}a{k}", n=9)
    if tree:
        tx = (x0 + x1) / 2
        ty = (y0 + y1) / 2
        b.tube([(tx, ty, zt), (tx + 0.05, ty, zt + 1.1), (tx - 0.08, ty + 0.05, zt + 1.9)], 0.06, "bark_grey", sides=5,
               taper=lambda t: 1 - 0.4 * t)
        for k in range(3):
            a = k * 2.1 + 0.4
            vs = b.blob((tx + math.cos(a) * 0.45, ty + math.sin(a) * 0.35, zt + 2.1 + 0.25 * (k % 2)), 0.6,
                        "foliage_agave" if k % 2 else "foliage_shrub", seed=f"{seed}t{k}", subdiv=1, amp=0.3,
                        scale=(1.1, 0.95, 0.75))
            b.sway(vs, lambda co, z0=zt: min(1.0, (co.z - z0) / 2.6) * 0.35)


def hedge(b, x0, x1, y0, y1, z, seed, greens="boxwood", flowers=None, h=0.55):
    """A continuous mounded hedge of overlapping lumpy cushions along a planter, flowers dotted over the top."""
    r = rng(seed + "hg")
    light, dark = plants.GREENS.get(greens, (greens, greens))
    L, dep = x1 - x0, y1 - y0
    n = max(1, int(round(L / 0.8)))
    seg = L / n
    tops = []
    for k in range(n):
        cx = x0 + seg * (k + 0.5) + r.uniform(-0.06, 0.06)
        cy = (y0 + y1) / 2 + r.uniform(-0.05, 0.05)
        rad = max(seg, dep) * 0.5
        vs = b.blob((cx, cy, z + h * 0.35), rad, light if k % 3 else dark, seed=f"{seed}h{k}", subdiv=1, amp=0.2,
                    freq=2.4, scale=(seg * 0.75 / rad, dep * 0.6 / rad, h / rad), flat_bottom=-h * 0.35 + 0.02)
        b.sway(vs, lambda co, z0=z: min(1.0, (co.z - z0) / 0.8) * 0.25)
        tops.append((cx, cy))
    if flowers:
        for k in range(int(L * 1.8)):
            cx, cy = tops[r.randrange(len(tops))]
            b.blob((cx + r.uniform(-seg * 0.45, seg * 0.45), cy + r.uniform(-dep * 0.3, dep * 0.3),
                    z + h * 0.95 + r.uniform(-0.05, 0.05)), r.uniform(0.05, 0.075), flowers, seed=f"{seed}f{k}",
                   subdiv=0, amp=0.25)


def bench(b, x, y, z, L=1.8, rot=0.0, seat="wood_bench", base="concrete_granite"):
    """Plaza bench: a granite block with a timber slat top."""
    with b.at((x, y, z), rz=rot):
        b.box((L, 0.5, 0.36), (0, 0, 0.18), base, bevel=0.02, seg=1)
        for k in range(4):
            b.box((L - 0.04, 0.1, 0.05), (0, -0.18 + k * 0.12, 0.385), seat, bevel=0)


def trash_bin(b, x, y, z, mat="metal_mullion"):
    b.cyl(0.24, 0.85, (x, y, z), mat, n=10, bevel=0.02, seg=1)
    b.cyl(0.26, 0.06, (x, y, z + 0.85), "metal_black", n=10, bevel=0)


def bollard(b, x, y, z, mat="metal_yellow"):
    b.cyl(0.11, 0.95, (x, y, z), mat, n=8, bevel=0.02, seg=1)
    b.cyl(0.115, 0.06, (x, y, z + 0.75), "metal_black", n=8, bevel=0)


def rollup(b, a0, a1, z0, z1, mat="metal_galv", hood="metal_galvdark", y=0.0):
    """Roll-up service door closed on the face (frame space) with its hood and guides."""
    b.span(a0, a1, y - 0.02, y + 0.03, z0, z1, mat, bevel=0)
    n = max(2, int((z1 - z0) / 0.2))
    for k in range(n):
        zz = z0 + 0.1 + k * (z1 - z0 - 0.15) / n
        b.span(a0 + 0.02, a1 - 0.02, y + 0.03, y + 0.045, zz, zz + 0.025, "metal_galvdark", bevel=0)
    b.span(a0 - 0.12, a1 + 0.12, y - 0.02, y + 0.32, z1, z1 + 0.34, hood, bevel=0.02, seg=1)
    for x in (a0 - 0.06, a1 + 0.06):
        b.span(x - 0.06, x + 0.06, y - 0.02, y + 0.09, z0, z1, hood, bevel=0)


def service_door(b, a, z0, w=1.0, h=2.2, leaf="metal_green", y=0.0, lamp=True, sign=None):
    b.span(a - w / 2 - 0.08, a + w / 2 + 0.08, y - 0.02, y + 0.06, z0, z0 + h + 0.08, "metal_dark", bevel=0)
    b.span(a - w / 2, a + w / 2, y + 0.06, y + 0.1, z0, z0 + h, leaf, bevel=0.01, seg=1)
    b.cyl(0.02, 0.14, (a + w / 2 - 0.12, y + 0.1, z0 + 1.0), "chrome_bright", n=6, axis="Y", bevel=0)
    b.span(a - w / 2, a + w / 2, y + 0.1, y + 0.12, z0, z0 + 0.25, "metal_galv", bevel=0)
    if lamp:
        b.box((0.16, 0.12, 0.12), (a, y + 0.06, z0 + h + 0.35), "metal_black", bevel=0)
        b.box((0.12, 0.1, 0.06), (a, y + 0.1, z0 + h + 0.27), "neon_bulb", bevel=0)
    if sign:
        b.box((0.5, 0.02, 0.22), (a, y + 0.11, z0 + 1.6), "plastic_red", bevel=0)
        F.text(b, sign, 0.08, 0.0, "paint_white", at=(a, y + 0.122, z0 + 1.6))


def louvre_grille(b, a, z, w, h, y=0.0, mat="metal_louvre"):
    b.span(a - w / 2, a + w / 2, y - 0.01, y + 0.06, z - h / 2, z + h / 2, "metal_black", bevel=0)
    for k in range(int(h / 0.14)):
        b.box((w - 0.06, 0.03, 0.08), (a, y + 0.07, z - h / 2 + 0.08 + k * 0.14), mat, bevel=0, rot=(0.6, 0, 0))
    b.span(a - w / 2 - 0.05, a + w / 2 + 0.05, y - 0.01, y + 0.1, z - h / 2 - 0.05, z - h / 2, mat, bevel=0)
    b.span(a - w / 2 - 0.05, a + w / 2 + 0.05, y - 0.01, y + 0.1, z + h / 2, z + h / 2 + 0.05, mat, bevel=0)


def pipe_run(b, a, z0, z1, y=0.08, r=0.07, mat="metal_galvdark"):
    b.cyl(r, z1 - z0, (a, y, z0), mat, n=8, bevel=0)
    for zz in range(int(z0) + 2, int(z1), 3):
        b.box((0.2, 0.1, 0.05), (a, y - 0.04, zz), mat, bevel=0)


def nav_light(b, x, y, z):
    b.cyl(0.04, 0.3, (x, y, z), "metal_dark", n=5, bevel=0)
    b.octa((x, y, z + 0.38), 0.09, "neon_red")


# --------------------------------------------------------------------------- #
# Curtain wall (frame space: the face spans a0..a1 at y = 0, z from z0, floors of fh)
# --------------------------------------------------------------------------- #

SPD = (0.4, 0.8)            # spandrel band: from 0.4 m under the floor (the ceiling line) to 0.8 m over it


def curtain_face(b, a0, a1, z0, nfl, fh, seed, lit=(), mech=None, rooms=0.0, module=1.35, fin_every=4,
                 top=0.0, fins=True, y=0.0, transoms=True):
    """A unitised curtain wall: per floor a dark spandrel band and a band of vision glass, aluminium mullions on the
    module with a deep fin every ``fin_every``, transoms at the band edges. Floors in ``lit`` are see-through
    glass_window (the ring office behind is built by office_ring); ``rooms`` is the chance that a single module
    elsewhere is a lit office bay (a small room behind a glass_window pane); ``mech`` is a louvred plant floor;
    ``top`` adds that much screen above the last floor (the crown parapet)."""
    r = rng(seed)
    L = a1 - a0
    n = max(1, int(round(L / module)))
    m = L / n
    zt = z0 + nfl * fh
    yg = y - 0.06
    for k in range(nfl):
        zf = z0 + k * fh
        b.pane(a0, a1, max(z0, zf - SPD[0]), zf + SPD[1], yg, "glass_spandrel")
        v0, v1 = zf + SPD[1], zf + fh - SPD[0]
        if k == mech:
            b.pane(a0, a1, v0, v1, yg - 0.3, "metal_black")
            nb = int((v1 - v0) / 0.32)
            for j in range(nb):
                zz = v0 + 0.16 + j * (v1 - v0 - 0.2) / nb
                b.box((L, 0.05, 0.24), ((a0 + a1) / 2, yg - 0.08, zz), "metal_louvre", bevel=0, rot=(0.7, 0, 0))
            continue
        if k in lit:
            b.pane(a0, a1, v0, v1, yg, "glass_window")
            for i in range(n):
                if r.random() < 0.55:
                    bh = (v1 - v0) * r.choice((0.12, 0.25, 0.4, 0.4, 0.6, 0.85))
                    b.pane(a0 + i * m + 0.05, a0 + (i + 1) * m - 0.05, v1 - bh, v1 - 0.02, yg - 0.07, "fabric_blind")
            continue
        run = 0
        for i in range(n):
            xa, xb = a0 + i * m, a0 + (i + 1) * m
            if run == 0 and r.random() < rooms:
                run = r.randint(1, 4)
            if run > 0:
                run -= 1
                b.pane(xa, xb, v0, v1, yg, "glass_window")
                office_bay(b, xa + 0.04, xb - 0.04, zf, fh, yg - 0.02, r)
            else:
                b.pane(xa, xb, v0, v1, yg, "glass_curtain")
    b.pane(a0, a1, zt - SPD[0], zt, yg, "glass_spandrel")
    if top > 0:
        b.pane(a0, a1, zt, zt + top, yg, "glass_curtain")
        # the crown screen's back, seen from the roof
        wall(b, a0, a1, zt - 0.05, zt + top, yg - 0.12, "metal_galvdark", out=-1)
    zm = zt + top
    for i in range(n + 1):
        x = a0 + i * m
        deep = fins and i % fin_every == 0 and 0 < i < n
        b.span(x - 0.045, x + 0.045, yg, y + (0.36 if deep else 0.1), z0, zm, "metal_mullion", bevel=0)
    for k in range(nfl if transoms else 0):
        zf = z0 + k * fh
        for zz in (zf + SPD[1], zf + fh - SPD[0]):
            b.span(a0, a1, yg, y + 0.05, zz - 0.035, zz + 0.035, "metal_mullion", bevel=0)
    b.span(a0 - 0.02, a1 + 0.02, yg - 0.14, y + 0.14, zm, zm + 0.16, "metal_mullion", bevel=0.02, seg=1)


def office_bay(b, xa, xb, zf, fh, y, r):
    """A lit office bay behind one glass_window module: a small closed room (floor, ceiling, sides, back) with a
    light panel, a desk and a monitor (frame space; the glass is at y)."""
    dep = 2.4
    yb = y - dep
    zc = zf + fh - SPD[0]
    floor_quad(b, xa, xb, yb, y, zf + 0.02, "fabric_carpet")
    ceiling(b, xa, xb, yb, y, zc, "window_ceiling")
    wall(b, xa, xb, zf, zc, yb, r.choice(("window_roomcool", "window_roomcool", "window_room")))
    xwall(b, yb, y, zf, zc, xa, "stucco_interior", out=1)
    xwall(b, yb, y, zf, zc, xb, "stucco_interior", out=-1)
    b.span(xa + 0.2, xb - 0.2, y - 1.3, y - 1.1, zc - 0.02, zc, "neon_white", bevel=0)
    xm = (xa + xb) / 2
    b.span(xm - 0.5, xm + 0.5, yb + 0.5, yb + 1.25, zf, zf + 0.75, "wood_light", bevel=0)
    b.box((0.5, 0.04, 0.32), (xm, yb + 0.7, zf + 0.95), "metal_black", bevel=0)


def office_ring(b, zf, fh, seed, half=12.0, notch=1.2, core=6.0, fronts=("front", "right", "back", "left")):
    """The open office behind a lit floor's glass: carpet, a ceiling with light strips, the core walls, rows of desks
    with monitors and chairs, a few plants (building space)."""
    r = rng(seed)
    zc = zf + fh - SPD[0]
    b.poly(notched(half - 0.08, notch), "fabric_carpet", z=zf + 0.02)
    ring = notched(half - 0.08, notch)
    bm = b.bm
    vs = [bm.verts.new((x, y, zc)) for x, y in reversed(ring)]
    f = bm.faces.new(vs)
    bmesh.ops.triangulate(bm, faces=[f], quad_method="BEAUTY", ngon_method="EAR_CLIP")
    b._finish(vs, "window_ceiling", smooth=False)
    b.span(-core, core, -core, core, zf, zc, "wood_cherry", bevel=0)
    for face in fronts:
        with F.face_frame(b, face, 2 * core, 2 * core):
            for k in (-1, 1):
                b.span(k * 2.0 - 0.6, k * 2.0 + 0.6, 0.0, 0.05, zf, zf + 2.4, "chrome_smoked", bevel=0)
    for face in fronts:
        with F.face_frame(b, face, 2 * half, 2 * half):
            a = half - notch - 0.6
            for yy in (-1.3, -3.6):
                b.span(-a, a, yy - 0.07, yy + 0.07, zc - 0.03, zc, "neon_white", bevel=0)
            n = 6
            for i in range(n):
                x = -a + 2 * a * (i + 0.5) / n
                yy = -2.6
                b.span(x - 0.75, x + 0.75, yy - 0.4, yy + 0.4, zf, zf + 0.75, "wood_light", bevel=0)
                b.box((0.55, 0.04, 0.34), (x - 0.3, yy - 0.15, zf + 0.97), "metal_black", bevel=0)
                b.box((0.5, 0.5, 0.55), (x + 0.2, yy + 0.75, zf + 0.28), r.choice(("fabric_navy", "fabric_black",
                                                                                     "fabric_teal")), bevel=0)
            px = r.choice((-a + 0.4, a - 0.4))
            b.cyl(0.22, 0.45, (px, -1.0, zf), "glaze_white", n=8, bevel=0)
            vs = b.blob((px, -1.0, zf + 0.95), 0.4, "foliage_shrub", seed=f"{seed}{face}p", subdiv=1, amp=0.3,
                        scale=(1.0, 1.0, 1.3))
            b.sway(vs, lambda co: 0.1)


# --------------------------------------------------------------------------- #
# tower_glass_24m: 1200 Meridian
# --------------------------------------------------------------------------- #

def revolving_door(b, x, y, z, r=1.3, h=2.5):
    """Revolving door straddling the glass line at y (building space, +Y out): a chrome drum canopy, curved glass
    cheeks, four glass wings, a floor disc."""
    b.cyl(r + 0.12, 0.04, (x, y, z), "metal_galv", n=20, bevel=0)
    b.cyl(r + 0.14, 0.32, (x, y, z + h), "chrome_bright", n=20, bevel=0.02, seg=1)
    b.cyl(r + 0.16, 0.05, (x, y, z + h + 0.32), "metal_mullion", n=20, bevel=0)
    for side in (0.0, math.pi):
        a0, a1 = side - math.radians(55), side + math.radians(55)

        def arc(u, v, a0=a0, a1=a1):
            a = a0 + (a1 - a0) * u
            return Vector((x + math.cos(a) * r, y + math.sin(a) * r, z + 0.04 + (h - 0.04) * v))

        b.sheet(arc, 8, 1, "glass_shop")
        b.sheet(arc, 8, 1, "glass_shop", flip=True)
        for a in (a0, a1):
            b.cyl(0.035, h, (x + math.cos(a) * r, y + math.sin(a) * r, z), "chrome_bright", n=6, bevel=0)
    b.cyl(0.07, h, (x, y, z), "chrome_bright", n=8, bevel=0)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        with b.at((x, y, z), rz=a):
            b.span(0.07, r - 0.04, -0.025, 0.025, 0.04, 0.1, "chrome_bright", bevel=0)
            b.span(0.07, r - 0.04, -0.025, 0.025, h - 0.08, h, "chrome_bright", bevel=0)
            b.span(r - 0.08, r - 0.02, -0.025, 0.025, 0.04, h, "chrome_bright", bevel=0)
            b.pane(0.08, r - 0.08, 0.1, h - 0.08, 0.0, "glass_shop")
            with b.at((0, 0, 0), rz=math.pi):
                b.pane(-(r - 0.08), -0.08, 0.1, h - 0.08, 0.0, "glass_shop")
            b.span(r * 0.45, r * 0.75, -0.03, 0.03, 1.0, 1.04, "metal_mullion", bevel=0)


def swing_doors(b, x0, x1, z0, h, y, frame="chrome_bright"):
    """A pair of frameless glass doors with tall pulls in a chrome frame (building space, glass line at y)."""
    xm = (x0 + x1) / 2
    for (a, c) in ((x0, xm - 0.01), (xm + 0.01, x1)):
        b.span(a, c, y - 0.04, y + 0.02, z0, z0 + 0.12, frame, bevel=0)
        b.span(a, c, y - 0.04, y + 0.02, z0 + h - 0.1, z0 + h, frame, bevel=0)
        b.pane(a + 0.02, c - 0.02, z0 + 0.12, z0 + h - 0.1, y, "glass_shop")
        hx = c - 0.12 if a < xm else a + 0.12
        b.cyl(0.02, 1.1, (hx, y + 0.08, z0 + 0.6), "chrome_bright", n=6, bevel=0)
        for zz in (z0 + 0.7, z0 + 1.6):
            b.box((0.03, 0.08, 0.03), (hx, y + 0.04, zz), "chrome_bright", bevel=0)


def lobby_meridian(b, x0, x1, y0, y1, z0, h, y_side=None):
    """The double-height lobby of 1200 Meridian (building space; glass at y0, the back wall at y1 < y0):
    granite and marble floor, marble walls, the security desk, an elevator bank under a big mural, a red
    ribbon sculpture, turnstiles, a lounge with leather sofas and fig trees, light slots in the ceiling."""
    r = rng("mer_lobby")
    zc = z0 + h
    G.checker_floor(b, x0 + 0.02, x1 - 0.02, y0 - 0.02, y1 + 0.02, z0, mats=("marble_white", "marble_grey"), tile=1.2)
    b.decal(b.span(-1.6, 1.6, y1 + 0.5, y0 - 0.1, z0 + 0.003, z0 + 0.007, "marble_granite", bevel=0))
    ceiling(b, x0, x1, y1, y0, zc, "window_ceiling")
    wall(b, x0, x1, z0, zc, y1, "marble_cream", sub=2.0)
    ys = y0 if y_side is None else y_side
    xwall(b, y1, ys, z0, zc, x0, "marble_cream", out=1)
    xwall(b, y1, ys, z0, zc, x1, "marble_cream", out=-1)
    for k in range(3):
        yy = y1 + (y0 - y1) * (k + 0.5) / 3
        b.span(x0 + 0.8, x1 - 0.8, yy - 0.1, yy + 0.1, zc - 0.03, zc, "neon_white", bevel=0)
    # the elevator bank: six brass-framed steel doors with lit indicators, a granite surround
    b.span(-7.4, 7.4, y1, y1 + 0.12, z0, z0 + 3.4, "marble_granite", bevel=0.01, seg=1)
    for k in range(6):
        ex = -6.0 + k * 2.4
        b.span(ex - 0.72, ex + 0.72, y1 + 0.12, y1 + 0.18, z0, z0 + 2.6, "brass_polished", bevel=0)
        b.span(ex - 0.6, ex - 0.005, y1 + 0.18, y1 + 0.21, z0, z0 + 2.45, "chrome_smoked", bevel=0)
        b.span(ex + 0.005, ex + 0.6, y1 + 0.18, y1 + 0.21, z0, z0 + 2.45, "chrome_smoked", bevel=0)
        b.span(ex - 0.25, ex + 0.25, y1 + 0.13, y1 + 0.19, z0 + 2.8, z0 + 2.95, "neon_white", bevel=0)
        b.box((0.1, 0.04, 0.2), (ex + 0.95, y1 + 0.14, z0 + 1.2), "brass_polished", bevel=0)
    # the mural above: a sunset over the bay in big colour fields
    mz0, mz1 = z0 + 4.0, z0 + 7.6
    b.span(-8.2, 8.2, y1 + 0.01, y1 + 0.08, mz0 - 0.12, mz1 + 0.12, "brass_aged", bevel=0.01, seg=1)
    wall(b, -8.0, 8.0, mz0, mz1, y1 + 0.085, "plastic_cream")
    wall(b, -8.0, 8.0, mz0, mz0 + 1.3, y1 + 0.09, "plastic_navy")
    b.cyl(1.4, 0.02, (2.6, y1 + 0.09, mz0 + 1.7), "plastic_orange", n=24, axis="Y", bevel=0)
    b.cyl(0.95, 0.02, (2.6, y1 + 0.1, mz0 + 1.7), "plastic_yellow", n=20, axis="Y", bevel=0)
    wall(b, -8.0, 8.0, mz0 + 1.3, mz0 + 1.75, y1 + 0.115, "plastic_teal")
    with b.at((0, y1 + 0.12, 0)):
        zigzag(b, -8.0, 8.0, mz0 + 0.95, 0.12, 0.12, 14, "plastic_white", y0=0.0, y1=0.012)
        zigzag(b, -8.0, 8.0, mz0 + 0.45, 0.1, 0.1, 18, "glaze_sky", y0=0.0, y1=0.012)
    for k, (cx, cw, ch, m) in enumerate(((-6.6, 0.5, 2.0, "plastic_pink"), (-5.6, 0.7, 1.4, "plastic_mustard"),
                                          (-4.5, 0.5, 2.3, "plastic_teal"), (-3.6, 0.6, 1.1, "plastic_red"),
                                          (6.3, 0.6, 1.6, "plastic_pink"), (7.2, 0.45, 2.1, "plastic_mustard"))):
        wall(b, cx - cw / 2, cx + cw / 2, mz0 + 1.75, mz0 + 1.75 + ch, y1 + 0.1, m)
    # turnstiles in front of the elevators
    ty = y1 + 3.2
    for k in range(6):
        tx = -3.0 + k * 1.2
        b.span(tx - 0.12, tx + 0.12, ty - 0.6, ty + 0.6, z0, z0 + 1.0, "metal_mullion", bevel=0.02, seg=1)
        b.span(tx - 0.12, tx + 0.12, ty - 0.55, ty + 0.55, z0 + 1.0, z0 + 1.02, "marble_granite", bevel=0)
        b.box((0.06, 0.04, 0.06), (tx, ty + 0.6, z0 + 0.9), "neon_green", bevel=0)
        if k < 5:
            b.pane(tx + 0.12, tx + 1.08, z0 + 0.5, z0 + 1.15, ty, "glass_shop")
    # the security desk: a curved cherry front, a white marble top, monitors, a brass name band
    cy = y1 + 5.4
    outer = [(math.sin(t) * 3.2, cy - 0.9 + math.cos(t) * 1.3) for t in [(-1.0 + 2.0 * i / 12) for i in range(13)]]
    inner = [(math.sin(t) * 2.5, cy - 1.25 + math.cos(t) * 0.9) for t in [(1.0 - 2.0 * i / 12) for i in range(13)]]
    # the outline must be CCW seen from above: the outer arc runs left to right along the front
    poly = outer + inner
    b.ext(poly, z0, z0 + 1.05, "wood_cherry", axis="Z", bevel=0)
    b.ext([(px, py) for px, py in poly], z0 + 1.05, z0 + 1.1, "marble_white", axis="Z", bevel=0)
    b.ext([(math.sin(t) * 3.22, cy - 0.9 + math.cos(t) * 1.32) for t in [(-1.0 + 2.0 * i / 12) for i in range(13)]] +
          [(math.sin(t) * 3.17, cy - 0.9 + math.cos(t) * 1.27) for t in [(1.0 - 2.0 * i / 12) for i in range(13)]],
          z0 + 0.82, z0 + 0.9, "brass_polished", axis="Z", bevel=0)
    for sx in (-0.8, 0.8):
        b.box((0.55, 0.05, 0.36), (sx, cy - 0.05, z0 + 1.35), "metal_black", bevel=0, rot=(-0.15, 0, 0))
        b.box((0.5, 0.01, 0.3), (sx, cy - 0.08, z0 + 1.36), "neon_teal", bevel=0, rot=(-0.15, 0, 0))
    F.text(b, "1200 MERIDIAN", 0.13, 0.0, "brass_polished", at=(0.0, cy + 0.415, z0 + 0.6), font=GOTHIC, resolution=2)
    b.box((0.5, 0.5, 0.55), (0.0, cy - 1.05, z0 + 0.28), "leather_black", bevel=0.04, seg=1)
    # the ribbon sculpture on a black plinth (left), the lounge (right)
    sx_, sy_ = -6.6, y0 - 3.2
    b.span(sx_ - 1.1, sx_ + 1.1, sy_ - 1.1, sy_ + 1.1, z0, z0 + 0.45, "marble_black", bevel=0.02, seg=1)
    pts = []
    for i in range(41):
        t = 2 * math.pi * i / 40
        pts.append((sx_ + math.sin(t) * 0.85, sy_ + math.sin(2 * t) * 0.45, z0 + 0.5 + 1.6 + math.cos(t) * 1.45))
    b.tube(pts, 0.17, "lacquer_red", sides=8, cap=False)
    b.tube([(sx_ - 0.1, sy_, z0 + 0.45), (sx_ - 0.1, sy_, z0 + 0.75)], 0.08, "chrome_bright", sides=6)
    G.plaque(b, sx_, z0 + 0.25, "HORIZON", w=0.5, h=0.18, y=sy_ + 1.1, font=GOTHIC)
    lx, ly = 6.2, y0 - 2.6
    b.decal(b.span(lx - 2.0, lx + 2.0, ly - 1.4, ly + 1.4, z0 + 0.004, z0 + 0.01, "fabric_rug", bevel=0))
    for sy in (-1, 1):
        with b.at((lx, ly + sy * 1.0, z0), rz=0 if sy < 0 else math.pi):
            b.box((2.2, 0.85, 0.42), (0, 0, 0.21), "leather_tan", bevel=0.06, seg=1)
            b.box((2.2, 0.22, 0.42), (0, -0.33, 0.62), "leather_tan", bevel=0.05, seg=1)
            for ex in (-1.0, 1.0):
                b.box((0.16, 0.8, 0.22), (ex, 0, 0.5), "leather_tan", bevel=0.04, seg=1)
    b.cyl(0.55, 0.04, (lx, ly, z0 + 0.42), "glass_shop", n=14, bevel=0)
    b.cyl(0.04, 0.42, (lx, ly, z0), "chrome_bright", n=6, bevel=0)
    b.box((0.3, 0.22, 0.05), (lx + 0.15, ly, z0 + 0.465), "plastic_red", bevel=0)
    for k, (px, py) in enumerate(((x1 - 1.2, y0 - 1.0), (x1 - 1.2, y1 + 1.4), (x0 + 1.2, y1 + 1.4), (x0 + 1.4, y0 - 1.2))):
        b.lathe([(0.0, 0.0), (0.4, 0.0), (0.48, 0.7), (0.0, 0.7)], (px, py, z0), "glaze_black", n=12)
        b.tube([(px, py, z0 + 0.7), (px + 0.05, py, z0 + 1.8)], 0.05, "bark_brown", sides=5)
        for j in range(3):
            a = j * 2.2 + k
            vs = b.blob((px + math.cos(a) * 0.35, py + math.sin(a) * 0.35, z0 + 2.1 + j * 0.35), 0.62, "foliage_shrubdark"
                        if j % 2 else "foliage_shrub", seed=f"mer_fig{k}{j}", subdiv=1, amp=0.32, scale=(1.0, 1.0, 1.1))
            b.sway(vs, lambda co: 0.12)


def tower_glass_24m(b):
    """1200 Meridian: twelve office floors of blue-green glass (dark spandrels, aluminium mullions, a deep fin every
    fourth, notched corners, a louvred plant floor, three lit floors and scattered lit bays) over a double-height
    glass lobby set back behind steel columns; a revolving door under a steel canopy, glass doors either side,
    granite planters and benches in the arcade; a loading dock at the back; on the roof a crown screen with the
    MERIDIAN name, cooling towers, a window-washing crane, a mast and a helipad on the plant penthouse."""
    r = rng("meridian")
    b.meta["bake"] = dict(ao_dist=1.4, samples=24)
    H0, FH, NF = 9.0, 4.0, 12
    ZR = H0 + NF * FH                  # main roof
    TOP = 3.6                          # crown screen above the roof
    YG = 9.0                           # lobby glass line
    NOTCH = 1.2
    LIT = (1, 4, 10)
    MECH = 7
    # ---------------- the shaft
    for face in F.FACES:
        with F.face_frame(b, face, W, D):
            curtain_face(b, -12 + NOTCH, 12 - NOTCH, H0, NF, FH, f"mer_{face}", lit=LIT, mech=MECH, rooms=0.035,
                         top=TOP)
            for sx in (-1, 1):
                a0, a1 = (12 - NOTCH, 12) if sx > 0 else (-12, -12 + NOTCH)
                with b.at((0, -NOTCH, 0)):
                    curtain_face(b, a0, a1, H0, NF, FH, f"mer_{face}{sx}", lit=LIT, mech=MECH, module=NOTCH,
                                 fins=False, top=TOP, transoms=False)
    for k in LIT:
        office_ring(b, H0 + k * FH, FH, f"mer_ring{k}")
    # floor plates hidden behind the spandrels are not needed; the roof and the plant floor's back are
    b.poly(notched(12.0, NOTCH), "roof_light", z=ZR)
    # ---------------- the base: transfer slab, soffit, columns, lobby, plaza
    zs = 8.3
    for (x0, x1, y0, y1) in ((-12.08, 12.08, 11.86, 12.08), (-12.08, 12.08, -12.08, -11.86),
                             (-12.08, -11.86, -11.86, 11.86), (11.86, 12.08, -11.86, 11.86)):
        b.span(x0, x1, y0, y1, zs, H0 + 0.06, "metal_mullion", bevel=0.02, seg=1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            floor_quad(b, 12 - NOTCH if sx > 0 else -12, 12 if sx > 0 else -12 + NOTCH,
                       12 - NOTCH if sy > 0 else -12, 12 if sy > 0 else -12 + NOTCH, H0 + 0.065, "roof_light")
    ceiling(b, -11.86, 11.86, YG, 11.86, zs, "metal_white")
    for sx in (-1, 1):
        ceiling(b, min(sx * 11.6, sx * 11.86), max(sx * 11.6, sx * 11.86), 3.0, YG, zs, "metal_white")
    for k in range(8):
        for yy in (YG + 0.9, YG + 2.2):
            b.cyl(0.11, 0.012, (-10.5 + k * 3.0, yy, zs - 0.012), "neon_white", n=8, bevel=0)
    # plaza strip under the overhang (sidewalk level), granite with joints
    b.span(-12, 12, YG - 0.02, 12, 0.0, SW, "concrete_granite2", bevel=0, sub=(2.0, 1.5, 0))
    for k in range(1, 12):
        b.decal(b.span(-12 + k * 2.0 - 0.012, -12 + k * 2.0 + 0.012, YG, 11.98, SW, SW + 0.004, "concrete_granite",
                       bevel=0))
    # columns
    for cx in (-10.3, -5.4, 5.4, 10.3):
        b.span(cx - 0.36, cx + 0.36, 10.94, 11.66, SW, zs, "metal_mullion", bevel=0.03, seg=1, sub=(0, 0, 2.5))
        b.span(cx - 0.42, cx + 0.42, 10.88, 11.72, SW, SW + 0.5, "marble_granite", bevel=0.02, seg=1)
    # lobby walls outside: the glass front at YG, glass returns at the sides, granite behind
    lobby_meridian(b, -11.6, 11.6, YG, -1.0, SW, zs - SW, y_side=3.0)
    xs = [-11.6, -9.0, -6.5, -4.2, -2.6, 2.6, 4.2, 6.5, 9.0, 11.6]
    for xa, xb in zip(xs, xs[1:]):
        if xa == -2.6:
            continue
        if (xa, xb) in ((-4.2, -2.6), (2.6, 4.2)):
            swing_doors(b, xa + 0.05, xb - 0.05, SW, 2.7, YG)
            b.pane(xa, xb, SW + 2.85, zs, YG, "glass_shop")
        else:
            b.pane(xa, xb, SW, zs, YG, "glass_shop")
    b.pane(-2.6, 2.6, SW + 2.9, zs, YG, "glass_shop")
    for sx in (-1, 1):
        b.pane(min(sx * 1.3, sx * 2.6), max(sx * 1.3, sx * 2.6), SW, SW + 2.9, YG, "glass_shop")
    for x in xs:
        b.span(x - 0.05, x + 0.05, YG - 0.12, YG + 0.08, SW, zs, "chrome_smoked", bevel=0)
    for zz in (SW + 2.9, 4.6):
        b.span(-11.6, 11.6, YG - 0.1, YG + 0.06, zz - 0.04, zz + 0.04, "chrome_smoked", bevel=0)
    b.span(-11.6, 11.6, YG - 0.12, YG + 0.1, SW - 0.02, SW + 0.1, "marble_granite", bevel=0)
    revolving_door(b, 0.0, YG, SW, r=1.3, h=2.45)
    for sx in (-1, 1):
        x = sx * 11.6
        with b.at((0, 0, 0)):
            for ya, yb_ in ((3.0, 6.0), (6.0, YG)):
                if sx > 0:
                    xwall(b, ya, yb_, SW, zs, x, "glass_shop", out=1)
                else:
                    xwall(b, ya, yb_, SW, zs, x, "glass_shop", out=-1)
            for yy in (3.0, 6.0, YG):
                b.span(x - 0.08, x + 0.08, yy - 0.05, yy + 0.05, SW, zs, "chrome_smoked", bevel=0)
        # the granite side wall behind the glass return, with its reveal
        xo = sx * 12.0
        with F.face_frame(b, "right" if sx > 0 else "left", W, D):
            a_lo, a_hi = (-3.0, 12.0) if sx > 0 else (-12.0, 3.0)
            # frame "right": a = -y; "left": a = y
            if sx > 0:
                wall(b, -3.0, 12.0, 0.0, zs, 0.0, "marble_granite", sub=1.8)
            else:
                wall(b, -12.0, 3.0, 0.0, zs, 0.0, "marble_granite", sub=1.8)
            ad = 9.0 if sx > 0 else -9.0
            service_door(b, ad, 0.0, w=1.1, h=2.3, leaf="metal_dark", sign="EXIT")
            louvre_grille(b, ad + (-3.0 if sx > 0 else 3.0), 4.5, 2.4, 1.6)
            for k in range(1, 8):
                aa = a_lo + k * (a_hi - a_lo) / 8
                b.span(aa - 0.01, aa + 0.01, -0.005, 0.004, 0.6, zs, "marble_black", bevel=0)
            b.span(a_lo, a_hi, -0.02, 0.06, 0.0, 0.6, "marble_black", bevel=0.01, seg=1)
        quad(b, [(sx * 11.6, 3.0, 0.0), (xo, 3.0, 0.0), (xo, 3.0, zs), (sx * 11.6, 3.0, zs)][::(-1 if sx > 0 else 1)],
             "marble_granite")
    # the canopy over the revolving door, hung from the overhang
    cz = 4.45
    cy1 = FY + 2.6
    for x in (-4.3, 4.3):
        b.span(x - 0.12, x + 0.12, YG, cy1 - 0.2, cz, cz + 0.34, "metal_white", bevel=0.02, seg=1)
    b.span(-4.45, 4.45, cy1 - 0.26, cy1, cz - 0.04, cz + 0.4, "metal_white", bevel=0.02, seg=1)
    b.span(-4.3, 4.3, YG, YG + 0.2, cz, cz + 0.34, "metal_white", bevel=0)
    for k in range(1, 6):
        yy = YG + 0.2 + (cy1 - 0.26 - YG - 0.2) * k / 6
        b.span(-4.18, 4.18, yy - 0.05, yy + 0.05, cz + 0.12, cz + 0.3, "metal_white", bevel=0)
    floor_quad(b, -4.18, 4.18, YG + 0.2, cy1 - 0.26, cz + 0.31, "glass_shop")
    ceiling(b, -4.18, 4.18, YG + 0.2, cy1 - 0.26, cz + 0.3, "glass_shop")
    b.span(-4.2, 4.2, cy1 - 0.3, cy1 - 0.26, cz - 0.03, cz + 0.0, "neon_white", bevel=0)
    for x in (-4.3, 4.3):
        b.span(x - 0.03, x + 0.03, YG + 0.3, cy1 - 0.4, cz - 0.02, cz, "neon_white", bevel=0)
    F.text(b, "1200 MERIDIAN", 0.42, 0.08, "chrome_bright", at=(0.0, cy1 - 0.13, cz + 0.6), font=GOTHIC,
           spacing=1.1, resolution=3)
    for sx in (-1, 1):
        b.tube([(sx * 4.0, cy1 - 0.2, cz + 0.22), (sx * 4.0, 11.9, zs - 0.05)], 0.025, "chrome_bright", sides=6)
        b.tube([(sx * 4.0, YG + 0.3, cz + 0.22), (sx * 4.0, YG + 0.3, zs)], 0.025, "chrome_bright", sides=6)
    G.wet_strip(b, -4.3, 4.3, cy1 + 0.05, 0.35, SW + 0.007, wet=0.5)
    G.door_mat(b, 0.0, 2.8, SW, mat="rubber_mat", y0=YG + 1.35, depth=1.0)
    # planters, benches, bins, the address monolith
    for sx in (-1, 1):
        planter_box(b, sx * 6.0 if sx > 0 else -9.8, sx * 9.8 if sx > 0 else -6.0, 10.85, 11.75, SW, f"mer_pl{sx}",
                    greens="boxwood", flowers="foliage_flowerwhite", agaves=2)
        bench(b, sx * 7.9, YG + 0.9, SW, L=2.2)
        trash_bin(b, sx * 4.9, YG + 1.0, SW)
    planter_box(b, -11.7, -10.9, 9.2, 10.6, SW, "mer_plc1", greens="shrub", tree=True)
    planter_box(b, 10.9, 11.7, 9.2, 10.6, SW, "mer_plc2", greens="shrub", tree=True)
    b.span(-12.0, -11.0, 11.0, 11.9, SW, SW + 1.6, "marble_granite", bevel=0.02, seg=1)
    with b.at((-11.5, 11.9, 0)):
        F.text(b, "1200", 0.22, 0.0, "chrome_bright", at=(0, 0.002, SW + 1.25), font=GOTHIC, resolution=2)
        F.text(b, "MERIDIAN", 0.11, 0.0, "chrome_bright", at=(0, 0.002, SW + 1.0), font=GOTHIC, resolution=2)
    # ---------------- the back: loading dock, service doors, a transformer, pipes
    with F.face_frame(b, "back", W, D):
        wall(b, -12.0, 12.0, 0.0, zs, 0.0, "marble_granite", sub=2.0)
        b.span(-12.0, 12.0, -0.02, 0.06, 0.0, 0.6, "marble_black", bevel=0.01, seg=1)
        for a in (-6.2, -2.2):
            rollup(b, a - 1.6, a + 1.6, 0.0, 3.6)
            b.span(a - 1.75, a + 1.75, -0.02, 0.45, 0.0, 0.2, "rubber_black", bevel=0)
        b.span(-9.0, 1.0, 0.0, 1.6, 4.2, 4.4, "metal_galvdark", bevel=0.02, seg=1)
        for a in (-8.8, 0.8):
            b.tube([(a, 1.5, 4.3), (a, 0.05, 6.2)], 0.03, "metal_dark", sides=5)
        for k in range(4):
            b.cyl(0.1, 0.012, (-7.5 + k * 2.6, 1.2, 4.188), "neon_white", n=8, bevel=0)
        service_door(b, 3.6, 0.0, w=1.1, h=2.3, sign="NO PARKING")
        service_door(b, 9.4, 0.0, w=1.0, h=2.2, leaf="metal_dark")
        louvre_grille(b, 6.4, 5.2, 3.0, 2.0)
        louvre_grille(b, -10.6, 5.6, 1.4, 1.2)
        for a in (5.0, 11.2):
            pipe_run(b, a, 0.2, zs - 0.1)
        b.span(-0.2, 1.6, 0.0, 0.5, 0.0, 1.6, "metal_green", bevel=0.02, seg=1)
        b.box((0.6, 0.02, 0.3), (0.7, 0.51, 1.2), "paint_yellow", bevel=0)
    for x in (-8.0, -4.4, -4.0, -0.4):
        bollard(b, x, -12.25, 0.0)
    # ---------------- the roof: plant penthouse with the helipad, crown name, crane, cooling towers
    z = ZR
    R.membrane_wear(b, 21.0, 21.0, z, "mer_r", n=6, keep_out=[(0, -1.0, 14, 14)])
    px0, px1, py0, py1 = -6.5, 6.5, -7.6, 5.4
    ph = 4.0
    b.span(px0, px1, py0, py1, z, z + ph, "metal_galvdark", bevel=0.03, seg=1, sub=(2.5, 2.5, 0))
    for face, (L_, cx_, cy_, rot_) in (("front", (px1 - px0, 0.0, py1, 0.0)), ("back", (px1 - px0, 0.0, py0, math.pi)),
                                         ("right", (py1 - py0, px1, (py0 + py1) / 2, -math.pi / 2)),
                                         ("left", (py1 - py0, px0, (py0 + py1) / 2, math.pi / 2))):
        with b.at((cx_, cy_, z), rz=rot_):
            for k in range(11):
                b.box((L_ - 0.3, 0.06, 0.22), (0, 0.05, 0.4 + k * 0.32), "metal_louvre", bevel=0, rot=(0.6, 0, 0))
            if face == "back":
                service_door(b, 2.0, 0.0, w=1.0, h=2.2, leaf="metal_blue", y=0.05)
    hz = z + ph
    b.span(px0 - 1.0, px1 + 1.0, py0 - 1.0, py1 + 1.0, hz, hz + 0.32, "concrete_grey", bevel=0.03, seg=1,
           sub=(3.0, 3.0, 0))
    hcx, hcy = 0.0, (py0 + py1) / 2
    zt = hz + 0.322
    b.decal(b.ring(5.0, 5.45, zt - 0.002, zt + 0.004, (hcx, hcy, 0), "paint_yellow", n=32))
    vs = F.text(b, "H", 5.6, 0.0, "paint_white", at=(hcx, hcy, zt + 0.005), face_y=False, font=F.FONT_SANS)
    b.decal(vs)
    for (a0, a1, c0, c1) in ((-7.2, 7.2, -7.2, -6.9), (-7.2, 7.2, 6.9, 7.2), (-7.2, -6.9, -6.9, 6.9), (6.9, 7.2, -6.9, 6.9)):
        b.decal(b.span(hcx + a0, hcx + a1, hcy + c0, hcy + c1, zt - 0.002, zt + 0.004, "paint_white", bevel=0))
    for k in range(28):
        t = k / 28
        per = 4 * 15.0
        s = t * per
        side, off = divmod(s, 15.0)
        ex, ey = [(-7.5 + off, -7.5), (7.5, -7.5 + off), (7.5 - off, 7.5), (-7.5, 7.5 - off)][int(side)]
        b.octa((hcx + ex * 0.97, hcy + ey * 0.97, zt + 0.06), 0.07, "neon_green" if k % 2 else "neon_white")
    # the safety net round the deck
    for (p0, p1) in (((-8.0, -8.0), (8.0, -8.0)), ((8.0, 8.0), (-8.0, 8.0)), ((-8.0, 8.0), (-8.0, -8.0))):
        q0 = Vector((hcx + p0[0], hcy + p0[1], hz + 0.2))
        q1 = Vector((hcx + p1[0], hcy + p1[1], hz + 0.2))
        out = Vector((p0[0] + p1[0], p0[1] + p1[1], 0)).normalized() * 1.2
        b.tube([tuple(q0 + out + Vector((0, 0, 0.25))), tuple(q1 + out + Vector((0, 0, 0.25)))], 0.03, "metal_galv",
               sides=4)
        for fl in (False, True):
            b.sheet(lambda u, v, q0=q0, q1=q1, out=out: q0.lerp(q1, u) + out * v + Vector((0, 0, 0.25 * v)), 4, 1,
                    "metal_galvdark", flip=fl)
    # windsock and the stair up to the pad
    wx, wy = px1 + 0.6, py1 + 0.6
    b.cyl(0.05, 3.2, (wx, wy, hz + 0.32), "metal_white", n=6, bevel=0)
    for k, m in enumerate(("fabric_orange", "fabric_white", "fabric_orange")):
        b.lathe([(0.32 - 0.05 * k, 0.4 * k), (0.27 - 0.05 * k, 0.4 * k + 0.4)], (wx, wy, hz + 3.3), m, n=8,
                close_top=False, close_bottom=False, rot=(0, math.radians(80), 0.6))
    sx0 = px1 + 1.25
    b.span(px1 + 1.0, sx0 + 1.1, py0 + 5.6, py0 + 6.9, hz + 0.1, hz + 0.3, "metal_galvdark", bevel=0)
    for k in range(13):
        t = k / 12
        b.box((1.0, 0.28, 0.05), (sx0 + 0.55, py0 + 0.6 + t * 5.6, z + 0.3 + t * (ph - 0.1)), "metal_galvdark",
              bevel=0)
    for dx in (0.03, 1.07):
        b.tube([(sx0 + dx, py0 + 0.4, z), (sx0 + dx, py0 + 6.4, hz)], 0.04, "metal_yellow", sides=4)
        b.tube([(sx0 + dx, py0 + 0.4, z + 1.0), (sx0 + dx, py0 + 6.4, hz + 1.0)], 0.025, "metal_yellow", sides=4)
    # the window-washing crane on its rail round the penthouse
    for off in (0.6, 1.0):
        pts = [(px0 - off, py0 - off, z + 0.12), (px1 + off, py0 - off, z + 0.12), (px1 + off, py1 + off, z + 0.12),
               (px0 - off, py1 + off, z + 0.12)]
        b.sweep([(-0.06, -0.12), (0.06, -0.12), (0.06, 0.04), (-0.06, 0.04)], pts, "metal_galv", closed=True)
    with b.at((-3.6, py1 + 0.8, z)):
        b.box((2.4, 1.6, 1.0), (0, 0, 0.7), "metal_white", bevel=0.05, seg=1)
        b.box((1.1, 0.9, 1.2), (-0.4, 0, 1.8), "metal_white", bevel=0.04, seg=1)
        b.box((0.6, 0.05, 0.4), (-0.4, 0.46, 1.95), "glass_window", bevel=0)
        b.box((0.45, 0.45, 1.9), (0.6, 0, 2.15), "metal_yellow", bevel=0.02, seg=1)
        b.box((0.34, 4.2, 0.34), (0.6, 1.7, 3.1), "metal_yellow", bevel=0.02, seg=1, rot=(-0.05, 0, 0))
        b.box((0.26, 0.26, 0.5), (0.6, -0.6, 3.0), "concrete_grey", bevel=0.01, seg=1)
        b.cyl(0.012, 2.0, (0.6, 3.7, 0.9), "metal_black", n=3, bevel=0, cap=False)
        for k in range(4):
            b.cyl(0.14, 0.12, (-1.0 + (k % 2) * 2.0, -0.6 + (k // 2) * 1.2, 0.08), "rubber_black", n=8, axis="X",
                  bevel=0)
        # the cradle parked on the roof beside it
        b.span(1.6, 4.2, 1.6, 2.5, 0.0, 0.5, "metal_white", bevel=0.02, seg=1)
        b.span(1.6, 4.2, 1.6, 2.5, 0.5, 1.1, "metal_galv", bevel=0)
        for k in range(4):
            b.cyl(0.08, 0.1, (1.8 + (k % 2) * 2.2, 1.7 + (k // 2) * 0.7, 0.0), "rubber_black", n=6, bevel=0)
    for sx in (-1, 1):
        with b.at((sx * 9.2, -9.4, z), rz=math.pi):
            cooling_tower(b, 0.0, 0.0, 0.0, w=2.6, l=2.6, h=2.1)
    R.duct(b, [(-7.8, -9.4, z + 0.8), (-6.4, -9.4, z + 0.8)], w=0.6, h=0.5, stands_z=z)
    R.duct(b, [(7.8, -9.4, z + 0.8), (6.4, -9.4, z + 0.8)], w=0.6, h=0.5, stands_z=z)
    R.wet_patch(b, -9.2, -9.4, z, 1.8, mat="roof_light", seed="mer_wp1", wet=0.7)
    R.wet_patch(b, 9.2, -9.4, z, 1.8, mat="roof_light", seed="mer_wp2", wet=0.7)
    mast(b, 9.6, 8.6, z, h=6.5)
    R.satellite_dish(b, -9.4, 8.4, z, r=0.7, yaw=math.pi * 0.85, tilt=0.55, mount="pole")
    R.exhaust_fan(b, -9.4, -2.0, z, r=0.42)
    R.exhaust_fan(b, 9.4, 1.6, z, r=0.42)
    for k, (vx, vy) in enumerate(((-9.6, 3.2), (9.6, -4.4), (3.0, 9.8), (-1.4, -10.0))):
        R.vent_pipe(b, vx, vy, z, h=0.6 + 0.1 * k, cap=("goose", "cone", "flat", "cone")[k])
    for (dx, dy) in ((0.0, -10.4), (0.0, 10.4), (-10.4, 0.0), (10.4, 0.0)):
        R.roof_drain(b, dx * 0.95, dy * 0.95, z)
    zc = ZR + TOP + 0.16
    for sx in (-1, 1):
        for sy in (-1, 1):
            nav_light(b, sx * 12.0, sy * 10.4, zc)
    # the crown name on the front screen
    with F.face_frame(b, "front", W, D):
        zn = ZR + TOP * 0.5
        vs = F.text(b, "MERIDIAN", 2.0, 0.0, "neon_white", at=(-1.2, 0.52, zn - 0.08), font=GOTHIC, spacing=1.1, resolution=3)
        tx0, tx1 = min(v.co.x for v in vs) - 0.25, max(v.co.x for v in vs) + 0.25
        lx = tx1 + 1.75
        b.cyl(1.05, 0.06, (lx, 0.46, zn), "neon_gold", n=20, axis="Y", bevel=0)
        b.ring(1.24, 1.4, 0.0, 0.06, (lx, 0.46, zn), "neon_gold", n=20, rot=(-math.pi / 2, 0, 0))
        for zz in (zn - 0.55, zn + 0.5):
            b.span(tx0, tx1, 0.42, 0.47, zz - 0.04, zz + 0.04, "metal_dark", bevel=0)
        for xx in (lx, tx0, (tx0 + tx1) / 2, tx1):
            b.span(xx - 0.04, xx + 0.04, 0.0, 0.47, zn - 0.7, zn + 0.7, "metal_dark", bevel=0)
    views(b, ZR + TOP)


# --------------------------------------------------------------------------- #
# tower_deco_24m: The Halcyon
# --------------------------------------------------------------------------- #

DECO_WINDOWS = ("window_warm", "window_amber", "window_dim", "window_cool", "window_warm", "window_room", "window_dim")


def zigzag_flat(b, a0, a1, zc, amp, t, n, mat, y=0.0):
    """A flat zigzag ribbon facing +Y (frame space): 4n triangles, a quarter of midrise.zigzag's extrusion."""
    pts = [(a0 + (a1 - a0) * i / (2 * n), zc + (amp if i % 2 == 0 else -amp)) for i in range(2 * n + 1)]
    bm = b.bm
    lo = [bm.verts.new((x, y, z - t / 2)) for x, z in pts]
    up = [bm.verts.new((x, y, z + t / 2)) for x, z in pts]
    for i in range(2 * n):
        bm.faces.new((lo[i], up[i], up[i + 1], lo[i + 1]))
    return b._finish(lo + up, mat, smooth=False)


def spandrel(b, xa, xb, y0, y1, z0, z1, mat):
    """A panel standing proud of a recessed window plane, between piers: front, sill and underside only."""
    wall(b, xa, xb, z0, z1, y1, mat)
    floor_quad(b, xa, xb, y0, y1, z1, mat)
    ceiling(b, xa, xb, y0, y1, z0, mat)


def deco_room(b, xa, xb, w0, w1, y, seed, dep=1.1):
    """A shallow lit room behind a glass_window pane at y (frame space): floor, ceiling, sides, a back wall."""
    r = rng(seed)
    yb = y - dep
    floor_quad(b, xa, xb, yb, y, w0 - 0.9, "wood_floor")
    ceiling(b, xa, xb, yb, y, w1 + 0.3, "window_ceiling")
    wall(b, xa, xb, w0 - 0.9, w1 + 0.3, yb, r.choice(("window_room", "window_room", "window_warm", "window_roomcool")))
    xwall(b, yb, y, w0 - 0.9, w1 + 0.3, xa, "stucco_interior", out=1)
    xwall(b, yb, y, w0 - 0.9, w1 + 0.3, xb, "stucco_interior", out=-1)


def deco_bays(b, a0, a1, z0, nfl, fh, nb, seed, pw=0.55, rec=0.42, chev=(), mull=False, band=0.95, pier_rise=0.8,
              rooms=(), gold="metal_decogold", stone="stucco_terracream", shade="stucco_terrashade", frieze=True,
              skip=()):
    """Piers and bays (frame space, the face plane at y = 0 spans a0..a1): ``nb`` bays between ``nb - 1`` piers
    standing ``rec`` proud of the window plane, per bay and floor a gold spandrel under a window, chevron reliefs on
    the floors in ``chev``, glass windows with a room behind on the floors in ``rooms``; a parapet band with a gold
    zigzag frieze and stepped pier tops. ``skip`` = (bay, floor) cells left out (filled by something else)."""
    r = rng(seed)
    bw = (a1 - a0) / nb
    zt = z0 + nfl * fh
    zp = zt + band + pier_rise
    for i in range(1, nb):
        x = a0 + i * bw
        b.span(x - pw / 2, x + pw / 2, -rec - 0.02, 0.0, z0, zp, stone, bevel=0)
        b.span(x - pw / 2 + 0.08, x + pw / 2 - 0.08, -rec + 0.04, -0.06, zp, zp + 0.32, shade, bevel=0)
        b.span(x - 0.08, x + 0.08, -rec + 0.14, -0.15, zp + 0.32, zp + 0.62, "gold_trim", bevel=0)
    for i in range(nb):
        xa = a0 + i * bw + (pw / 2 if i > 0 else 0.0)
        xb = a0 + (i + 1) * bw - (pw / 2 if i < nb - 1 else 0.0)
        xm = (xa + xb) / 2
        for k in range(nfl):
            if (i, k) in skip:
                continue
            zf = z0 + k * fh
            s0, s1 = max(z0, zf - 0.6), zf + 0.95
            w0, w1 = s1, zf + fh - 0.6
            spandrel(b, xa, xb, -rec - 0.04, -rec + 0.1, s0, s1, gold)
            if k in chev:
                with b.at((0, -rec + 0.1, 0)):
                    G_chevrons(b, xm, (s0 + s1) / 2, (xb - xa) * 0.78, (s1 - s0) * (0.62 if k == 0 else 0.4), stone,
                               n=2 if k == 0 else 1)
            if k in rooms:
                deco_glass(b, xa, xb, w0, w1, -rec, f"{seed}w{i}{k}")
            else:
                b.pane(xa, xb, w0, w1, -rec, r.choice(DECO_WINDOWS))
                if mull:
                    b.span(xm - 0.03, xm + 0.03, -rec, -rec + 0.05, w0, w1, gold, bevel=0)
        spandrel(b, xa, xb, -rec - 0.04, -rec + 0.1, zt - 0.6, zt, gold)
    b.span(a0, a1, -rec - 0.08, -0.03, zt, zt + band, stone, bevel=0)
    b.span(a0 - 0.02, a1 + 0.02, -rec - 0.14, -0.01, zt + band, zt + band + 0.1, shade, bevel=0)
    if frieze:
        zigzag_flat(b, a0 + 0.05, a1 - 0.05, zt + band * 0.5, 0.14, 0.15, max(4, int((a1 - a0) / 0.6)), "gold_trim",
                    y=-0.025)
    return zt


def G_chevrons(b, a, z, w, h, mat, n=2):
    """Art deco chevron relief (frame space), as buildings.chevrons."""
    for k in range(n):
        zz = z - h / 2 + h * (k + 0.5) / n
        for sx in (-1, 1):
            b.box((w * 0.55, 0.05, h / n * 0.35), (a + sx * w * 0.22, 0.025, zz), mat, bevel=0, rot=(0, sx * 0.45, 0))


def deco_mass(b, cx, cy, Wm, Dm, z0, nfl, fh, nbx, nby, seed, corner=1.1, corner_rise=1.9, faces=F.FACES, **kw):
    """One setback of the tower: square corner piers with stepped caps, the bays on every face, the roof slab."""
    zt = z0 + nfl * fh
    band = kw.get("band", 0.95)
    stone = kw.get("stone", "stucco_terracream")
    shade = kw.get("shade", "stucco_terrashade")
    per_face = kw.pop("per_face", {})
    with b.at((cx, cy, 0)):
        zc = zt + band + corner_rise
        for sx in (-1, 1):
            for sy in (-1, 1):
                x0, x1 = (Wm / 2 - corner, Wm / 2) if sx > 0 else (-Wm / 2, -Wm / 2 + corner)
                y0, y1 = (Dm / 2 - corner, Dm / 2) if sy > 0 else (-Dm / 2, -Dm / 2 + corner)
                b.span(x0, x1, y0, y1, z0, zc, stone, bevel=0.03, seg=1)
                xc, yc = (x0 + x1) / 2, (y0 + y1) / 2
                for k, (sh, hh, m) in enumerate(((0.16, 0.42, shade), (0.32, 0.36, stone), (0.44, 0.3, "gold_trim"))):
                    zz = zc + sum((0.42, 0.36, 0.3)[:k])
                    b.span(x0 + sh, x1 - sh, y0 + sh, y1 - sh, zz, zz + hh, m, bevel=0)
                # grooves down the corner faces
                for (gx, gy) in ((x1 if sx > 0 else x0, yc), (xc, y1 if sy > 0 else y0)):
                    if gx in (x0, x1):
                        b.span(gx - 0.03, gx + 0.03, yc - 0.06, yc + 0.06, z0 + 0.4, zc - 0.2, shade, bevel=0)
                    else:
                        b.span(xc - 0.06, xc + 0.06, gy - 0.03, gy + 0.03, z0 + 0.4, zc - 0.2, shade, bevel=0)
        for face in faces:
            L = Wm if face in ("front", "back") else Dm
            nb = nbx if face in ("front", "back") else nby
            fk = dict(kw)
            fk.update(per_face.get(face, {}))
            with F.face_frame(b, face, Wm, Dm):
                deco_bays(b, -L / 2 + corner, L / 2 - corner, z0, nfl, fh, nb, f"{seed}{face}", **fk)
        b.grid(-Wm / 2 + 0.2, Wm / 2 - 0.2, -Dm / 2 + 0.2, Dm / 2 - 0.2, zt + 0.002, "roof_light", step=4.0)
    return zt


def jeweller_interior():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        G.checker_floor(b, a0 + 0.02, a1 - 0.02, y0, yb + 0.02, z0, mats=("marble_black", "marble_white"), tile=0.6)
        # back wall: walnut panels, a gilt mirror, a display niche
        wall(b, a0 + 0.05, a1 - 0.05, z0, z0 + h, yb + 0.02, "wood_cherry")
        G.mirror_panel(b, a0 + w * 0.5, yb + 0.06, z0 + 1.9, 1.2, 1.8)
        for k in range(2):
            x = a0 + w * (0.18 + 0.64 * k)
            b.span(x - 0.7, x + 0.7, yb + 0.05, yb + 0.5, z0 + 1.1, z0 + 2.4, "fabric_black", bevel=0)
            b.span(x - 0.75, x + 0.75, yb + 0.05, yb + 0.55, z0 + 2.4, z0 + 2.48, "brass_polished", bevel=0)
            b.span(x - 0.75, x + 0.75, yb + 0.05, yb + 0.55, z0 + 1.02, z0 + 1.1, "brass_polished", bevel=0)
            for j in range(3):
                b.octa((x - 0.4 + j * 0.4, yb + 0.3, z0 + 1.6), 0.05, ("gold_bright", "glaze_red", "glaze_teal")[j])
        # glass counters along the sides and down the middle, rings and necklaces on black velvet
        for (cx0, cx1, cy) in ((a0 + 0.4, a0 + 0.4 + w * 0.35, y0 - depth * 0.62), (a1 - 0.4 - w * 0.35, a1 - 0.4,
                                                                                   y0 - depth * 0.62)):
            b.span(cx0, cx1, cy - 0.3, cy + 0.3, z0, z0 + 0.85, "wood_cherry", bevel=0.015, seg=1)
            b.span(cx0, cx1, cy - 0.3, cy + 0.3, z0 + 0.85, z0 + 0.88, "brass_polished", bevel=0)
            b.span(cx0 + 0.04, cx1 - 0.04, cy - 0.26, cy + 0.26, z0 + 0.88, z0 + 0.9, "fabric_black", bevel=0)
            b.span(cx0, cx1, cy - 0.3, cy + 0.3, z0 + 0.9, z0 + 1.2, "glass_shop", bevel=0)
            for k in range(int((cx1 - cx0) / 0.25)):
                b.octa((cx0 + 0.15 + k * 0.25, cy, z0 + 0.93), 0.035, ("gold_bright", "glaze_red", "gold_bright",
                                                                     "glaze_teal")[k % 4])
        # velvet busts with necklaces in the window
        for k in range(3):
            x = a0 + w * (k + 0.5) / 3
            yy = y0 - 0.45
            b.span(x - 0.25, x + 0.25, yy - 0.2, yy + 0.2, z0, z0 + 0.9, "marble_black", bevel=0.01, seg=1)
            b.lathe([(0.0, 0.0), (0.16, 0.0), (0.14, 0.25), (0.08, 0.45), (0.06, 0.6), (0.0, 0.62)], (x, yy, z0 + 0.9),
                    "fabric_black", n=8, scale_xy=(1.0, 0.6))
            pts = [(x + math.cos(t) * 0.11, yy + 0.07 + math.sin(t) * 0.04, z0 + 1.32 - abs(math.cos(t)) * -0.0 -
                    math.sin(t) * 0.08) for t in [math.pi * (j / 8) for j in range(9)]]
            b.tube(pts, 0.01, "gold_bright", sides=3, cap=False)
            b.octa((x, yy + 0.12, z0 + 1.22), 0.025, "glaze_red" if k != 1 else "glaze_teal")
        G.chandelier(b, a0 + w * 0.5, y0 - depth * 0.5, z0 + h, r=0.45, tiers=2)
    return fn


def skyline_interior():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        G.checker_floor(b, a0 + 0.02, a1 - 0.02, y0, yb + 0.02, z0, mats=("glaze_white", "glaze_black"), tile=0.6)
        # the soda counter: aqua tile front, chrome rail, black top, red stools
        cy = yb + 1.25
        b.span(a0 + 0.4, a1 - 0.4, cy - 0.3, cy + 0.3, z0, z0 + 1.0, "glaze_aquatile", bevel=0)
        b.span(a0 + 0.35, a1 - 0.35, cy - 0.34, cy + 0.36, z0 + 1.0, z0 + 1.05, "marble_black", bevel=0)
        b.span(a0 + 0.4, a1 - 0.4, cy + 0.3, cy + 0.34, z0 + 0.12, z0 + 0.2, "chrome_bright", bevel=0)
        for i in range(int((w - 1.0) / 0.75)):
            x = a0 + 0.8 + i * 0.75
            b.cyl(0.03, 0.7, (x, cy + 0.72, z0), "chrome_bright", n=5, bevel=0)
            b.cyl(0.19, 0.08, (x, cy + 0.72, z0 + 0.7), "leather_red", n=8, bevel=0)
        b.span(a0 + 0.8, a0 + 2.2, cy - 0.22, cy + 0.22, z0 + 1.05, z0 + 1.45, "glass_shop", bevel=0)
        for k in range(3):
            b.cyl(0.15, 0.07, (a0 + 1.05 + k * 0.45, cy, z0 + 1.08), ("plastic_yellow", "plastic_pink", "plastic_brown")[k],
                  n=8, bevel=0)
        for k in range(2):
            b.cyl(0.14, 0.5, (a1 - 1.2 - k * 0.5, cy - 0.05, z0 + 1.05), "chrome_bright", n=8, bevel=0)
            b.cyl(0.06, 0.08, (a1 - 1.2 - k * 0.5, cy - 0.05, z0 + 1.55), "lacquer_black", n=6, bevel=0)
        # the back bar: mirror, a shelf of cups, the menu
        wall(b, a0 + 0.3, a1 - 0.3, z0 + 1.2, z0 + 2.2, yb + 0.03, "mirror")
        b.span(a0 + 0.3, a1 - 0.3, yb + 0.02, yb + 0.3, z0 + 2.2, z0 + 2.24, "wood_cherry", bevel=0)
        for i in range(int((w - 0.8) / 0.32)):
            b.cyl(0.045, 0.09, (a0 + 0.5 + i * 0.32, yb + 0.16, z0 + 2.24), "glaze_white", n=6, bevel=0)
        G.menu_board(b, a0 + w * 0.5, z0 + 2.85, w=1.8, h=0.6, y=yb + 0.01, title="SKYLINE", lines=3)
        # a booth in the window
        bx = a0 + w * 0.28
        by = y0 - 0.9
        for sy in (-1, 1):
            b.box((1.3, 0.5, 0.45), (bx, by + sy * 0.6, z0 + 0.22), "leather_red", bevel=0.04, seg=1)
            b.box((1.3, 0.14, 0.55), (bx, by + sy * 0.82, z0 + 0.7), "leather_red", bevel=0.04, seg=1)
        b.span(bx - 0.6, bx + 0.6, by - 0.3, by + 0.3, z0 + 0.72, z0 + 0.76, "marble_white", bevel=0)
        b.cyl(0.04, 0.72, (bx, by, z0), "chrome_bright", n=5, bevel=0)
        b.cyl(0.05, 0.1, (bx + 0.25, by, z0 + 0.76), "glaze_white", n=6, bevel=0)
        for k in range(3):
            G.pendant(b, a0 + w * (k + 0.5) / 3, y0 - depth * 0.5, z0 + h, drop=0.55, shade="glaze_teal")
    return fn


def halcyon_lobby(b, a0, a1, z0, y0, depth, h):
    """The lobby behind the brass doors (frame space): black terrazzo with a brass sunburst, gold elevator doors,
    murals of the bay on the side walls, three chandeliers."""
    yb = y0 - depth
    cx = (a0 + a1) / 2
    w = a1 - a0
    b.decal(b.span(a0 + 0.02, a1 - 0.02, yb + 0.02, y0, z0, z0 + 0.004, "terrazzo_charcoal", bevel=0))
    b.decal(b.cyl(1.6, 0.004, (cx, y0 - depth * 0.45, z0 + 0.004), "terrazzo_cream", n=24, bevel=0))
    for k in range(12):
        a = k * math.pi / 6
        pts = [(cx + math.cos(a - 0.12) * 0.3, y0 - depth * 0.45 + math.sin(a - 0.12) * 0.3),
               (cx + math.cos(a) * 1.5, y0 - depth * 0.45 + math.sin(a) * 1.5),
               (cx + math.cos(a + 0.12) * 0.3, y0 - depth * 0.45 + math.sin(a + 0.12) * 0.3)]
        b.decal(b.poly(pts, "brass_polished", z=z0 + 0.009))
    # elevators: three gold door pairs in a black marble wall with sunburst heads
    wall(b, a0 + 0.02, a1 - 0.02, z0, z0 + h, yb + 0.02, "marble_black")
    for k in range(3):
        x = cx + (k - 1) * 2.2
        b.span(x - 0.75, x + 0.75, yb + 0.02, yb + 0.1, z0, z0 + 2.6, "gold_bright", bevel=0.01, seg=1)
        b.span(x - 0.6, x - 0.01, yb + 0.1, yb + 0.13, z0, z0 + 2.45, "brass_polished", bevel=0)
        b.span(x + 0.01, x + 0.6, yb + 0.1, yb + 0.13, z0, z0 + 2.45, "brass_polished", bevel=0)
        with b.at((0, yb + 0.1, 0)):
            sunburst(b, x, z0 + 2.62, 0.62, 7, "gold_bright", r0=0.12, y0=0.0, y1=0.03)
    # murals: the bay and the hills in colour fields, gold frames
    for sx in (-1, 1):
        x = a0 + 0.02 if sx < 0 else a1 - 0.02
        with b.at((x, y0 - depth * 0.5, z0 + 3.6), rz=sx * math.pi / 2):
            b.span(-depth * 0.4, depth * 0.4, 0.0, 0.04, -1.3, 1.3, "gold_trim", bevel=0)
            wall(b, -depth * 0.38, depth * 0.38, -1.25, 1.25, 0.045, "plastic_cream")
            wall(b, -depth * 0.38, depth * 0.38, -1.25, -0.4, 0.05, "plastic_teal")
            b.cyl(0.45, 0.01, (depth * 0.12, 0.05, 0.1), "plastic_orange", n=16, axis="Y", bevel=0)
            wall(b, -depth * 0.38, -depth * 0.05, -0.4, 0.25, 0.055, "plastic_mustard")
    G.chandelier(b, cx, y0 - depth * 0.45, z0 + h, r=0.55, tiers=2)


def face_toward(b, pts, mat, toward):
    """A polygon through ``pts`` wound so that its normal points along ``toward`` (current frame)."""
    a, c, d = Vector(pts[0]), Vector(pts[1]), Vector(pts[-1])
    nrm = (c - a).cross(d - a)
    if nrm.dot(Vector(toward)) < 0:
        pts = list(reversed(pts))
    return quad(b, pts, mat)


def arch_fill(b, cx, X, rx, rz, spring, z0, top, y0, y1, mat, n=8):
    """Fill between a rectangular opening (cx +- X, z0..top) and an elliptic arched opening (cx +- rx, jambs from z0
    to the spring, rise rz) as quad strips (frame space): the front face at y1 facing +Y in two rows (so the AO bake
    has vertices across it) and the soffit from y1 back to y0 facing into the opening."""
    for sx in (-1, 1):
        inner = [(cx + sx * rx, z0), (cx + sx * rx, spring)]
        outer = [(cx + sx * X, z0), (cx + sx * X, spring)]
        corner_after = None
        for j in range(1, n + 1):
            t = math.pi / 2 * j / n
            px, pz = cx + sx * rx * math.cos(t), spring + rz * math.sin(t)
            inner.append((px, pz))
            if t <= math.pi / 4 + 1e-6:
                outer.append((cx + sx * X, pz))
            else:
                if corner_after is None:
                    corner_after = len(inner) - 2
                outer.append((px, top))
        for i in range(len(inner) - 1):
            p0, p1 = Vector((inner[i][0], y1, inner[i][1])), Vector((inner[i + 1][0], y1, inner[i + 1][1]))
            q0, q1 = Vector((outer[i][0], y1, outer[i][1])), Vector((outer[i + 1][0], y1, outer[i + 1][1]))
            m0, m1 = (p0 + q0) / 2, (p1 + q1) / 2
            face_toward(b, [p0, p1, m1, m0], mat, (0, 1, 0))
            face_toward(b, [m0, m1, q1, q0], mat, (0, 1, 0))
            if i == corner_after:
                face_toward(b, [q0, Vector((cx + sx * X, y1, top)), q1], mat, (0, 1, 0))
            # soffit toward the opening's centre line
            pb0, pb1 = Vector((inner[i][0], y0, inner[i][1])), Vector((inner[i + 1][0], y0, inner[i + 1][1]))
            mid = (p0 + p1) / 2
            face_toward(b, [p0, p1, pb1, pb0], mat, (cx - mid.x, 0, spring - mid.z if mid.z > spring else 0.0))


def deco_glass(b, xa, xb, w0, w1, y, seed):
    """A lean street-side window: a glass_window pane in a brass cross, curtains, sometimes a lamp, a room behind."""
    r = rng(seed)
    xm = (xa + xb) / 2
    zt = w0 + (w1 - w0) * 0.64
    b.pane(xa, xb, w0, w1, y, "glass_window")
    b.span(xm - 0.03, xm + 0.03, y - 0.01, y + 0.04, w0, w1, "brass_aged", bevel=0)
    b.span(xa, xb, y - 0.01, y + 0.04, zt - 0.03, zt + 0.03, "brass_aged", bevel=0)
    cm = r.choice(("fabric_curtain", "fabric_curtain", "fabric_curtainred", "fabric_curtainblue", "fabric_pink"))
    cw = (xb - xa) * r.uniform(0.18, 0.3)
    b.pane(xa, xa + cw, w0 + 0.02, w1 - 0.02, y - 0.08, cm)
    b.pane(xb - cw, xb, w0 + 0.02, w1 - 0.02, y - 0.08, cm)
    if r.random() < 0.45:
        b.octa((xa + (xb - xa) * r.choice((0.3, 0.7)), y - 0.6, w0 + 0.35), 0.12, "neon_bulb")
    deco_room(b, xa, xb, w0, w1, y - 0.02, seed)


def deco_portal(b, x0, x1, spring, z0, top, depth):
    """The stepped portal (frame space): three receding orders with elliptic heads (cream, shade, cream) and a gold
    edge, filling a rectangular opening x0..x1 x z0..top that is ``depth`` deep."""
    orders = ((0.0, 0.5, 0.42, 2.05, "stucco_terrashade"), (0.5, 1.0, 0.75, 1.85, "stucco_terracream"),
              (1.0, depth, 1.05, 1.65, "stucco_terrashade"))
    X = (x1 - x0) / 2
    cx = (x0 + x1) / 2
    for (d0, d1, inset, rz, mat) in orders:
        rx = X - inset
        n = 8
        arc = [(cx - rx * math.cos(math.pi / 2 * j / n), spring + rz * math.sin(math.pi / 2 * j / n)) for j in range(n + 1)]
        arch_fill(b, cx, X, rx, rz, spring, z0, top, -d1, -d0, mat, n=n)
        path = [(cx - rx, -d0 + 0.02, z0 + 0.02)] + [(px, -d0 + 0.02, pz) for px, pz in arc] + \
               [(2 * cx - px, -d0 + 0.02, pz) for px, pz in reversed(arc[:-1])] + [(cx + rx, -d0 + 0.02, z0 + 0.02)]
        b.sweep([(-0.035, -0.035), (0.035, -0.035), (0.035, 0.035), (-0.035, 0.035)], path, "gold_trim", up=(0, 1, 0))
    return top, X - orders[-1][2], spring + orders[-1][3]


def tower_deco_24m(b):
    """The Halcyon, 1931: cream terracotta piers rising unbroken through three setbacks, gold spandrels with
    chevrons, zigzag friezes, stepped pier tops; a lit crown of tall arched windows between neon-edged piers,
    stepped to a gold-banded spire with a beacon; a stepped elliptic portal with brass doors under a sunburst
    grille and a gilded lobby; Gilt & Co. jewellers and the Skyline Cafe either side under neon sign bands; terrace
    gardens, a water tank and floodlights on the setbacks; a projecting clock, lanterns and a granite plinth."""
    r = rng("halcyon")
    b.meta["bake"] = dict(ao_dist=1.4, samples=24)
    GH, FH = 7.0, 3.6
    stone, shade, gold = "stucco_terracream", "stucco_terrashade", "metal_decogold"
    # ---------------- the ground floor (shops, the portal, mezzanine windows), with F.mass
    shL = F.Opening("front", -11.0, -4.3, SW, 4.4, depth=0.36, back="window_shopwall", kind="shop",
                    opts=dict(deep=4.2, interior="window_shopwall", interior_floor="marble_white",
                              interior_ceiling="window_ceiling", soft=True))
    shR = F.Opening("front", 4.3, 11.0, SW, 4.4, depth=0.36, back="window_shopwall", kind="shop",
                    opts=dict(deep=4.2, interior="window_shopwall", interior_floor="glaze_white",
                              interior_ceiling="window_ceiling", soft=True))
    PX = 3.1                                 # portal half width
    portal = F.Opening("front", -PX, PX, SW, 6.75, depth=1.6, back="window_shopwall", kind="door",
                       opts=dict(floor="terrazzo_charcoal", deep=6.5, interior="marble_cream",
                                 interior_floor="terrazzo_charcoal", interior_ceiling="gold_trim"))
    mez = []
    for x in (-9.75, -7.65, -5.55, 5.55, 7.65, 9.75):
        mez.append(F.Opening("front", x - 0.8, x + 0.8, 5.45, 6.5, depth=0.22, back=r.choice(DECO_WINDOWS), kind="window"))
    side = []
    for face in ("left", "right"):
        side.append(F.Opening(face, 8.0, 9.1, 0.0, 2.3, depth=0.18, back="metal_dark", kind="door"))
        for a in (-8.0, -4.0, 0.0, 4.0):
            side.append(F.Opening(face, a - 0.7, a + 0.7, 4.6, 6.2, depth=0.2, back=r.choice(DECO_WINDOWS), kind="window"))
    back = [F.Opening("back", -9.0, -8.0, 0.0, 2.3, depth=0.18, back="metal_dark", kind="door")]
    for a in (-4.0, 0.0, 4.0, 8.0):
        back.append(F.Opening("back", a - 0.7, a + 0.7, 4.6, 6.2, depth=0.2, back=r.choice(DECO_WINDOWS), kind="window"))
    ops = [shL, shR, portal] + mez + side + back
    F.mass(b, W, D, 6.8, stone, "roof_light", ops, z_cuts=(1.0, 4.4), seed="halcyon_g", step=3.0,
           side_step=4.0, top=False, corner_r=0.0)
    # belt course over the ground floor, all round
    for (x0, x1, y0, y1) in ((-12.15, 12.15, 11.4, 12.15), (-12.15, 12.15, -12.15, -11.4), (-12.15, -11.4, -11.4, 11.4),
                             (11.4, 12.15, -11.4, 11.4)):
        b.span(x0, x1, y0, y1, 6.75, 7.2, shade, bevel=0.03, seg=1, sub=(3.0, 3.0, 0))
    with F.face_frame(b, "front", W, D):
        zigzag_flat(b, -11.9, 11.9, 6.975, 0.1, 0.08, 40, "gold_trim", y=0.155)
        # granite plinth and corner pilasters
        for (a0, a1) in ((-12.0, -11.0), (-4.3, -PX - 0.95), (PX + 0.95, 4.3), (11.0, 12.0)):
            b.span(a0, a1, -0.01, 0.08, 0.0, 1.0, "marble_black", bevel=0.015, seg=1)
        for sx in (-1, 1):
            b.span(sx * 11.5 - 0.5, sx * 11.5 + 0.5, -0.01, 0.12, 1.0, 6.75, stone, bevel=0.02, seg=1, sub=(0, 0, 2.0))
            for k in range(3):
                b.span(sx * 11.5 - 0.3 + k * 0.3 - 0.025, sx * 11.5 - 0.3 + k * 0.3 + 0.025, 0.11, 0.135, 1.2, 6.5,
                       shade, bevel=0)
        # the pylons either side of the portal, with lanterns and stepped tops
        for sx in (-1, 1):
            x = sx * (PX + 0.48)
            b.span(x - 0.48, x + 0.48, -0.01, 0.32, 0.0, 10.4, stone, bevel=0.03, seg=1)
            b.span(x - 0.52, x + 0.52, -0.01, 0.36, 0.0, 1.0, "marble_black", bevel=0.02, seg=1)
            for k, (hw, hh, m) in enumerate(((0.36, 0.4, shade), (0.24, 0.4, stone), (0.1, 0.5, "gold_trim"))):
                zz = 10.4 + 0.4 * k
                b.span(x - hw, x + hw, -0.01, 0.32 - 0.08 * (k + 1), zz, zz + hh, m, bevel=0.015, seg=1)
            for dx in (-0.22, 0.0, 0.22):
                b.span(x + dx - 0.03, x + dx + 0.03, 0.31, 0.34, 1.3, 7.4, shade, bevel=0)
            G.sconce(b, x, 3.4, style="lantern", mat="brass_polished", y=0.32)
            b.span(x - 0.3, x + 0.3, 0.3, 0.335, 7.6, 9.4, gold, bevel=0)
            with b.at((0, 0.335, 0)):
                sunburst(b, x, 8.0, 0.55, 5, "gold_trim", r0=0.1, y0=0.0, y1=0.02)
        top, ix, iapex = deco_portal(b, -PX, PX, 4.6, SW, 6.75, 1.6)
        # the screen at the back of the portal: three pairs of brass doors, the lintel, the sunburst grille
        ys = -1.6
        dz = 3.15
        b.span(-ix, ix, ys, ys + 0.12, SW, SW + 0.06, "brass_polished", bevel=0)
        for k in range(3):
            xa = -ix + 2 * ix * k / 3
            xb = -ix + 2 * ix * (k + 1) / 3
            b.span(xa, xa + 0.08, ys, ys + 0.14, SW, dz, "brass_polished", bevel=0)
            xm = (xa + xb) / 2
            for (la, lb) in ((xa + 0.08, xm - 0.005), (xm + 0.005, xb - (0.08 if k == 2 else 0.0))):
                b.span(la, lb, ys + 0.02, ys + 0.1, SW, SW + 0.35, "brass_polished", bevel=0)
                b.span(la, lb, ys + 0.02, ys + 0.1, dz - 0.25, dz, "brass_polished", bevel=0)
                b.span(la, la + 0.08, ys + 0.02, ys + 0.1, SW, dz, "brass_polished", bevel=0)
                b.span(lb - 0.08, lb, ys + 0.02, ys + 0.1, SW, dz, "brass_polished", bevel=0)
                b.pane(la + 0.08, lb - 0.08, SW + 0.35, dz - 0.25, ys + 0.06, "glass_shop")
                b.span(la + 0.08, lb - 0.08, ys + 0.06, ys + 0.09, 1.4, 1.46, "brass_polished", bevel=0)
                for j in range(3):
                    b.box((0.2, 0.02, 0.02), ((la + lb) / 2, ys + 0.09, 2.0 + j * 0.18), "brass_polished", bevel=0,
                          rot=(0, 0.6 * (1 if j % 2 else -1), 0))
            b.cyl(0.018, 0.7, (xm - 0.06, ys + 0.14, 1.05), "brass_polished", n=6, bevel=0)
            b.cyl(0.018, 0.7, (xm + 0.06, ys + 0.14, 1.05), "brass_polished", n=6, bevel=0)
        b.span(ix - 0.08, ix, ys, ys + 0.14, SW, dz, "brass_polished", bevel=0)
        b.span(-ix, ix, ys, ys + 0.16, dz, dz + 0.5, "marble_black", bevel=0.01, seg=1)
        F.text(b, "THE HALCYON", 0.3, 0.0, "gold_bright", at=(0.0, ys + 0.165, dz + 0.24), font=GOTHIC, spacing=1.2, resolution=3)
        # the grille above the lintel: glass behind brass bars and a gold sunburst
        zg0, zg1 = dz + 0.5, iapex
        b.pane(-ix, ix, zg0, zg1, ys + 0.04, "glass_shop")
        for k in range(1, 8):
            x = -ix + 2 * ix * k / 8
            b.span(x - 0.02, x + 0.02, ys + 0.05, ys + 0.09, zg0, zg1, "brass_polished", bevel=0)
        with b.at((0, ys + 0.09, 0)):
            sunburst(b, 0.0, zg0 + 0.05, min(1.7, zg1 - zg0 - 0.1), 13, "gold_bright", r0=0.3, y0=0.0, y1=0.035)
        halcyon_lobby(b, -PX, PX, SW, -1.6, 6.5, 6.75 - SW)
        G.door_mat(b, 0.0, 2 * ix - 0.4, SW, text="HALCYON", y0=-1.5, depth=1.2)
        # --- Gilt & Co. jewellers (left)
        G.storefront(b, shL, [(-11.0, -8.6, "window"), (-8.6, -7.15, "door"), (-7.15, -4.3, "window")],
                     frame="brass_polished", bulkhead="marble_black", leaf="lacquer_black", handle="brass_polished",
                     kick="brass_polished", transom_h=0.6, sill="marble_black", interior=jeweller_interior(),
                     seed="hc_jw", panel="brass_polished", mull=1.4)
        b.span(-11.05, -4.25, -0.01, 0.1, 4.52, 5.28, "marble_black", bevel=0.02, seg=1)
        F.text(b, "GILT & CO.", 0.42, 0.0, "neon_gold", at=(-6.3, 0.106, 4.9), font=GOTHIC, spacing=1.15, resolution=3)
        F.text(b, "JEWELERS", 0.17, 0.0, "gold_bright", at=(-9.75, 0.106, 4.9), font=GOTHIC, spacing=1.3, resolution=2)
        G.door_mat(b, -7.87, 1.3, SW)
        for x in (-11.25, -4.05):
            F.wall_lamp(b, x, 3.7, mat="brass_polished", style="cage")
        # --- Skyline Cafe (right), under a striped awning
        G.storefront(b, shR, [(4.3, 7.15, "window"), (7.15, 8.6, "door"), (8.6, 11.0, "window")],
                     frame="lacquer_black", bulkhead="glaze_aquatile", leaf="lacquer_black", handle="chrome_bright",
                     kick="chrome_bright", transom_h=0.6, sill="marble_black", interior=skyline_interior(), seed="hc_cf",
                     mull=1.4)
        b.span(4.25, 11.05, -0.01, 0.1, 4.52, 5.28, "marble_black", bevel=0.02, seg=1)
        F.text(b, "SKYLINE", 0.42, 0.0, "neon_teal", at=(8.7, 0.106, 4.9), font=GOTHIC, spacing=1.15, resolution=3)
        F.text(b, "CAFE", 0.42, 0.0, "neon_pink", at=(5.75, 0.106, 4.9), font=GOTHIC, spacing=1.15, resolution=3)
        F.awning(b, 4.2, 11.1, 4.45, 1.35, 0.6, ("fabric_teal", "fabric_cream"), "hc_aw", valance=0.24, scallop=0.0,
                 stripe_w=0.34)
        G.wet_strip(b, 4.2, 11.1, 1.4, 0.35, SW + 0.007, wet=0.6)
        G.door_mat(b, 7.87, 1.3, SW)
        # mezzanine window frames (gold) and the projecting clock
        for op in mez:
            b.span(op.a0 - 0.08, op.a1 + 0.08, -0.02, 0.06, op.z0 - 0.1, op.z0, "gold_trim", bevel=0)
            b.span(op.a0 - 0.08, op.a1 + 0.08, -0.02, 0.06, op.z1, op.z1 + 0.1, "gold_trim", bevel=0)
            xm = (op.a0 + op.a1) / 2
            b.span(xm - 0.025, xm + 0.025, -0.2, -0.16, op.z0, op.z1, "gold_trim", bevel=0)
        cxk = -(PX + 0.48)
        b.span(cxk - 0.06, cxk + 0.06, 0.3, 1.05, 5.95, 6.08, "brass_polished", bevel=0)
        b.tube([(cxk, 0.32, 5.6), (cxk, 0.7, 5.75), (cxk, 1.0, 5.98)], 0.025, "brass_polished", sides=5)
        with b.at((cxk, 1.12, 5.45), rz=math.pi / 2):
            b.cyl(0.46, 0.16, (0, -0.08, 0), "brass_polished", n=20, axis="Y", bevel=0.02, seg=1)
            for s_ in (1, -1):
                with b.at((0, 0, 0), rz=0 if s_ > 0 else math.pi):
                    b.cyl(0.4, 0.02, (0, 0.08, 0), "plastic_white", n=20, axis="Y", bevel=0)
                    for k in range(4):
                        a = k * math.pi / 2
                        b.box((0.035, 0.01, 0.12), (math.cos(a) * 0.32, 0.102, math.sin(a) * 0.32), "metal_black",
                              bevel=0, rot=(0, -a + math.pi / 2, 0))
                    b.box((0.025, 0.01, 0.26), (0.06, 0.106, 0.1), "metal_black", bevel=0, rot=(0, -0.5, 0))
                    b.box((0.025, 0.01, 0.18), (-0.07, 0.11, -0.03), "metal_black", bevel=0, rot=(0, 1.2, 0))
        b.cyl(0.08, 0.3, (cxk, 1.12, 4.82), "brass_polished", n=8, r2=0.02, bevel=0)
        # topiaries by the portal
        for sx in (-1, 1):
            topiary_pot(b, sx * (PX - 0.55), 0.5, SW, f"hc_tp{sx}", h=1.3, pot="marble_black", subdiv=1)
    # the ground floor back and sides: service door, a roll-up, pipes, a meter, lamps
    with F.face_frame(b, "back", W, D):
        rollup(b, 1.0, 4.4, 0.0, 3.4)
        b.span(-12.0, 12.0, -0.01, 0.06, 0.0, 0.8, "marble_black", bevel=0.01, seg=1)
        for a in (-11.3, 11.3):
            pipe_run(b, a, 0.3, 6.7)
        b.box((0.6, 0.18, 0.8), (-5.5, 0.09, 1.4), "metal_galvdark", bevel=0.02, seg=1)
        b.box((0.16, 0.12, 0.12), (-8.5, 0.06, 2.75), "metal_black", bevel=0)
        b.box((0.12, 0.1, 0.06), (-8.5, 0.1, 2.67), "neon_bulb", bevel=0)
        b.span(-9.3, -7.7, -0.02, 0.9, 2.6, 2.75, "metal_galvdark", bevel=0)
        louvre_grille(b, 7.6, 5.4, 1.8, 1.2)
    for face in ("left", "right"):
        with F.face_frame(b, face, W, D):
            b.span(-12.0, 12.0, -0.01, 0.06, 0.0, 0.8, "marble_black", bevel=0.01, seg=1)
            louvre_grille(b, -10.0, 2.0, 1.2, 0.9)
            b.box((0.16, 0.12, 0.12), (8.55, 0.06, 2.75), "metal_black", bevel=0)
            b.box((0.12, 0.1, 0.06), (8.55, 0.1, 2.67), "neon_bulb", bevel=0)
    # ---------------- the shaft: three setbacks
    zA = deco_mass(b, 0.0, 0.0, 24.0, 24.0, GH, 6, FH, 9, 9, "hc_A", corner=1.1, corner_rise=1.9,
                   per_face={"front": dict(chev=(0, 5), mull=True, rooms=(0, 1), skip=((3, 0), (4, 0), (5, 0)))})
    with F.face_frame(b, "front", W, D):
        # over the portal: a gold relief panel instead of the three central first-floor windows
        bw = 21.8 / 9
        xa, xb = -10.9 + 3 * bw + 0.275, -10.9 + 6 * bw - 0.275
        b.span(xa, xb, -0.46, -0.3, GH, GH + FH - 0.6, gold, bevel=0)
        with b.at((0, -0.3, 0)):
            sunburst(b, 0.0, GH + 0.35, 2.2, 15, "gold_bright", r0=0.45, y0=0.0, y1=0.04)
        F.text(b, "MCMXXXI", 0.26, 0.0, "gold_bright", at=(0.0, -0.255, GH + FH - 0.82), font=GOTHIC, spacing=1.3, resolution=2)
    zB = deco_mass(b, 0.0, -1.75, 19.0, 18.5, zA, 5, FH, 7, 7, "hc_B", corner=1.0, corner_rise=1.7,
                   per_face={"front": dict(chev=(4,))})
    zC = deco_mass(b, 0.0, -3.25, 14.0, 13.5, zB, 4, FH, 5, 5, "hc_C", corner=1.0, corner_rise=1.5,
                   per_face={"front": dict(chev=(3,))})
    # ---------------- the lit crown and the spire
    ccx, ccy, cw = 0.0, -3.25, 9.0
    z0 = zC
    zc1 = z0 + 5.8
    with b.at((ccx, ccy, 0)):
        for sx in (-1, 1):
            for sy in (-1, 1):
                x0, x1 = (cw / 2 - 1.0, cw / 2) if sx > 0 else (-cw / 2, -cw / 2 + 1.0)
                y0, y1 = (cw / 2 - 1.0, cw / 2) if sy > 0 else (-cw / 2, -cw / 2 + 1.0)
                b.span(x0, x1, y0, y1, z0, zc1 + 1.2, stone, bevel=0.03, seg=1)
                b.span(x0 + 0.2, x1 - 0.2, y0 + 0.2, y1 - 0.2, zc1 + 1.2, zc1 + 1.9, shade, bevel=0.02, seg=1)
                b.span(x0 + 0.38, x1 - 0.38, y0 + 0.38, y1 - 0.38, zc1 + 1.9, zc1 + 2.6, "gold_trim", bevel=0.02, seg=1)
        for face in F.FACES:
            with F.face_frame(b, face, cw, cw):
                a0, a1 = -cw / 2 + 1.0, cw / 2 - 1.0
                n = 3
                bw = (a1 - a0) / n
                for i in range(n + 1):
                    x = a0 + i * bw
                    if 0 < i < n:
                        b.span(x - 0.28, x + 0.28, -0.5, 0.0, z0, zc1 + 0.6, stone, bevel=0)
                        b.span(x - 0.1, x + 0.1, -0.3, -0.1, zc1 + 0.6, zc1 + 1.5, "gold_trim", bevel=0)
                    for e in ((0.08,) if i == n else (-0.08,) if i == 0 else (-0.2, 0.2)):
                        b.span(x + e - 0.025, x + e + 0.025, 0.0, 0.04, z0 + 0.3, zc1 + 0.4, "neon_gold", bevel=0)
                for i in range(n):
                    xa = a0 + i * bw + (0.28 if i > 0 else 0.0)
                    xb = a0 + (i + 1) * bw - (0.28 if i < n - 1 else 0.0)
                    xm = (xa + xb) / 2
                    rx = (xb - xa) / 2
                    spandrel(b, xa, xb, -0.55, -0.4, z0, z0 + 0.9, gold)
                    zs_ = zc1 - rx * 1.2
                    b.pane(xa, xb, z0 + 0.9, zs_, -0.5, "window_amber")
                    arc = [(xm + rx * math.cos(math.pi * j / 8), zs_ + rx * 1.2 * math.sin(math.pi * j / 8))
                           for j in range(9)]
                    b.ext([(xb, zs_)] + arc[1:-1] + [(xa, zs_)], -0.52, -0.5, "window_amber", axis="Y", bevel=0)
                    pts = [(xa + 0.06, -0.38, z0 + 0.9)] + [(xm + (rx - 0.06) * math.cos(math.pi * (8 - j) / 8), -0.38,
                                                             zs_ + (rx - 0.06) * 1.2 * math.sin(math.pi * (8 - j) / 8))
                                                            for j in range(9)] + [(xb - 0.06, -0.38, z0 + 0.9)]
                    b.tube(pts, 0.035, "neon_gold", sides=3, cap=False)
                    for k in range(1, 3):
                        zz = z0 + 0.9 + (zs_ - z0 - 0.9) * k / 3
                        b.span(xa, xb, -0.5, -0.46, zz - 0.025, zz + 0.025, "brass_aged", bevel=0)
                    b.span(xm - 0.025, xm + 0.025, -0.5, -0.46, z0 + 0.9, zc1 - 0.1, "brass_aged", bevel=0)
                    # the stone over each arch
                    b.ext([(xb, zc1 + 0.6), (xb, zs_)] + arc[1:-1] + [(xa, zs_), (xa, zc1 + 0.6)], -0.5, 0.0, stone,
                          axis="Y", bevel=0)
                b.span(a0, a1, -0.5, 0.0, zc1 + 0.6, zc1 + 1.0, shade, bevel=0.02, seg=1)
                zigzag_flat(b, a0 + 0.05, a1 - 0.05, zc1 + 0.8, 0.1, 0.08, 10, "gold_trim", y=0.005)
        # stepped top and the spire
        zz = zc1 + 1.0
        b.grid(-cw / 2 + 0.3, cw / 2 - 0.3, -cw / 2 + 0.3, cw / 2 - 0.3, zz, "roof_light", step=4.5)
        for k, (hw, hh, m) in enumerate(((3.6, 1.0, stone), (2.8, 0.9, shade), (2.0, 1.0, stone), (1.25, 1.2, gold),
                                         (0.8, 1.0, stone), (0.5, 0.6, "gold_bright"))):
            b.span(-hw, hw, -hw, hw, zz, zz + hh, m, bevel=0.03, seg=1)
            if k in (0, 2):
                for face in (("front", "back") if k == 0 else ("front",)):
                    with F.face_frame(b, face, 2 * hw, 2 * hw):
                        sunburst(b, 0.0, zz + 0.05, hh * 0.85, 9, "gold_trim", r0=0.18, y0=0.0, y1=0.04)
            zz += hh
        b.cyl(0.42, 3.0, (0, 0, zz), "gold_bright", n=8, r2=0.05, bevel=0)
        for k in range(3):
            b.ring(0.3 - k * 0.08, 0.46 - k * 0.1, 0.0, 0.08, (0, 0, zz + 0.5 + k * 0.75), "chrome_bright", n=8)
        b.octa((0, 0, zz + 3.12), 0.14, "neon_red")
        spire_top = zz + 3.3
    # ---------------- terraces
    # A: the penthouse garden on the front setback (z = zA), gravel on the sides
    z = zA
    R.deck(b, -11.4, 11.4, 7.6, 11.45, z, seed="hc_dkA")
    zd = z + 0.09
    for k, (x0, x1) in enumerate(((-10.6, -5.6), (5.6, 10.6))):
        b.span(x0, x1, 10.8, 11.4, zd, zd + 0.5, "wood_planter", bevel=0)
        b.span(x0 + 0.05, x1 - 0.05, 10.85, 11.35, zd + 0.45, zd + 0.505, "soil_pot", bevel=0)
        hedge(b, x0 + 0.1, x1 - 0.1, 10.85, 11.35, zd + 0.5, f"hc_plA{k}", greens="boxwood",
              flowers=("foliage_bougpink", "foliage_flowerwhite")[k], h=0.5)
    for x in (-10.6, -5.2, 5.2, 10.6):
        b.cyl(0.32, 0.5, (x, 8.4, zd), "glaze_white", n=10, r2=0.36, bevel=0)
        vs = b.blob((x, 8.4, zd + 1.5), 0.5, "foliage_topiary", seed=f"hc_cyp{x}", subdiv=1, amp=0.12,
                    scale=(0.7, 0.7, 2.2))
        b.sway(vs, lambda co, z0=zd: min(1.0, (co.z - z0) / 2.6) * 0.2)
    for k, x in enumerate((-2.2, 2.2)):
        b.cyl(0.5, 0.04, (x, 9.3, zd + 0.72), "marble_white", n=12, bevel=0)
        b.cyl(0.03, 0.72, (x, 9.3, zd), "metal_black", n=5, bevel=0)
        R.umbrella(b, x, 9.3, zd, r=1.3, mats=(("fabric_cream", "fabric_coral"), ("fabric_cream", "fabric_teal"))[k],
                   h=2.4)
    R.deck_chair(b, -9.0, 9.6, zd, rot=math.pi, fabric="fabric_cream", frame="wood_light")
    R.deck_chair(b, 8.4, 9.4, zd, rot=math.pi * 0.95, fabric="fabric_teal", frame="wood_light")
    for sx in (-1, 1):
        R.gravel_bed(b, sx * 9.55 if sx > 0 else -11.45, 11.45 if sx > 0 else -9.55, -10.9, 7.5, z, mat="gravel_light")
        R.vent_pipe(b, sx * 10.5, -2.0, z, h=0.7, cap="goose")
        b.box((0.9, 0.7, 0.8), (sx * 10.5, -6.0, z + 0.4), "metal_white", bevel=0.03, seg=1)
        b.cyl(0.26, 0.02, (sx * 10.5, -6.0, z + 0.8), "metal_black", n=10, bevel=0)
    R.skylight(b, 10.5, 3.5, z, w=1.0, l=1.6, kind="ridge")
    # B: the water tank and floodlights on the second setback
    z = zB
    R.water_tank(b, -5.0, 5.0, z, r=1.2, h=2.0, leg_h=2.2, seed="hc_wt")
    with b.at((0, 5.25, 0)):
        R.membrane_wear(b, 17.0, 3.4, z, "hc_rB", n=3)
    for x in (-3.4, 3.4):
        flood(b, x, 6.4, z, aim=(0.0, -0.45))
    R.roof_hatch(b, 3.2, 5.0, z)
    R.exhaust_fan(b, 6.6, 4.9, z, r=0.36)
    for sx in (-1, 1):
        R.vent_pipe(b, sx * 8.3, -4.0, z, h=0.6, cap="cone")
    # C: floodlights round the crown
    z = zC
    for (x, y, aim) in ((-2.8, 2.2, (0.0, -0.5)), (2.8, 2.2, (0.0, -0.5)), (-5.6, -3.25, (0.5, 0.0)), (5.6, -3.25, (-0.5, 0.0)),
                        (-5.6, 1.4, (0.4, -0.3)), (5.6, 1.4, (-0.4, -0.3))):
        flood(b, x, y, z, aim=aim)
    views(b, spire_top, extra=[dict(eye=(12.0, 40.0, 40.0), target=(0.0, 4.0, 30.0), lens=30, suffix="setbacks")])


def flood(b, x, y, z, aim=(0.0, -0.5)):
    """A floodlight on a stand, tilted up toward the crown (building space)."""
    b.box((0.4, 0.4, 0.1), (x, y, z + 0.05), "concrete_grey", bevel=0)
    b.cyl(0.03, 0.45, (x, y, z + 0.1), "metal_dark", n=5, bevel=0)
    ax, ay = aim
    with b.at((x, y, z + 0.6), rx=-ay * 1.2, ry=ax * 1.2):
        b.cyl(0.2, 0.3, (0, 0, -0.1), "metal_dark", n=8, r2=0.24, bevel=0, cap=False)
        b.cyl(0.22, 0.02, (0, 0, 0.19), "neon_white", n=8, bevel=0)


# --------------------------------------------------------------------------- #
# tower_hotel_24m: The Grand Lumiere
# --------------------------------------------------------------------------- #

PASTELS = ("lacquer_aqua", "lacquer_pink", "lacquer_lemon", "lacquer_mint", "lacquer_peach", "lacquer_lavender")


def hotel_room(b, xa, xb, zf, zd, y, seed, dep=3.0, bed=True):
    """A sliding glass door with a room behind (frame space; the wall plane at y): chrome frame and mullion, curtains
    drawn to different widths, a bed with a pastel headboard, a lamp in some rooms."""
    r = rng(seed)
    yg = y - 0.06
    b.pane(xa, xb, zf + 0.04, zd, yg, "glass_window")
    xm = xa + (xb - xa) * r.choice((0.5, 0.5, 0.33))
    b.span(xa - 0.04, xb + 0.04, yg - 0.02, y + 0.03, zd, zd + 0.07, "chrome_smoked", bevel=0)
    b.span(xm - 0.03, xm + 0.03, yg - 0.02, yg + 0.03, zf, zd, "chrome_smoked", bevel=0)
    zc = zd + 0.45
    yb = y - dep
    floor_quad(b, xa, xb, yb, yg, zf + 0.01, "fabric_carpet")
    ceiling(b, xa, xb, yb, yg, zc, "window_ceiling")
    wall(b, xa, xb, zf, zc, yb, r.choice(("window_room", "window_room", "window_warm", "window_roomcool")))
    xwall(b, yb, yg, zf, zc, xa, "stucco_interior", out=1)
    xwall(b, yb, yg, zf, zc, xb, "stucco_interior", out=-1)
    cm = r.choice(("fabric_curtain", "fabric_white", "fabric_curtain", "fabric_curtainblue", "fabric_pink", "fabric_white"))
    w = xb - xa
    lw, rw = w * r.uniform(0.12, 0.45), w * r.uniform(0.12, 0.45)
    b.pane(xa, xa + lw, zf + 0.06, zd - 0.02, yg - 0.1, cm)
    b.pane(xb - rw, xb, zf + 0.06, zd - 0.02, yg - 0.1, cm)
    bx = (xa + xb) / 2 + r.uniform(-0.3, 0.3)
    if bed:
        b.span(bx - 0.8, bx + 0.8, yb + 0.05, yb + 2.0, zf, zf + 0.5, "fabric_white", bevel=0)
        b.span(bx - 0.85, bx + 0.85, yb + 0.02, yb + 0.1, zf, zf + 1.1, r.choice(PASTELS), bevel=0)
    if r.random() < 0.5:
        b.octa((bx + r.choice((-1.1, 1.1)), yb + 0.3, zf + 0.75), 0.13, "neon_bulb")


def balcony_life(b, xa, xb, zf, y0, y1, seed):
    """Something on a hotel balcony (frame space; the balcony spans y0..y1 out of the wall): chairs and a table, a
    potted plant, a towel over the rail, a sun lounger."""
    r = rng(seed)
    k = r.random()
    xm = (xa + xb) / 2 + r.uniform(-0.6, 0.6)
    ym = (y0 + y1) / 2
    if k < 0.2:
        for sx in (-1, 1):
            with b.at((xm + sx * 0.45, ym, zf), rz=sx * 1.2):
                b.box((0.44, 0.42, 0.05), (0, 0, 0.42), "metal_white", bevel=0)
                b.box((0.44, 0.04, 0.4), (0, -0.2, 0.66), "metal_white", bevel=0)
                for lx in (-0.18, 0.18):
                    b.box((0.03, 0.4, 0.42), (lx, 0, 0.21), "metal_white", bevel=0)
        b.cyl(0.25, 0.03, (xm, ym, zf + 0.6), "glass_shop", n=8, bevel=0)
        b.cyl(0.02, 0.6, (xm, ym, zf), "chrome_bright", n=4, bevel=0)
    elif k < 0.36:
        b.cyl(0.2, 0.4, (xm, y0 + 0.35, zf), r.choice(("brick_terracotta", "glaze_white", "glaze_teal")), n=8, r2=0.24,
              bevel=0)
        vs = b.blob((xm, y0 + 0.35, zf + 0.75), 0.36, "foliage_shrub", seed=f"{seed}p", subdiv=1, amp=0.3,
                    scale=(1.0, 1.0, 1.2))
        b.sway(vs, lambda co: 0.2)
    elif k < 0.52:
        from .beach import towel
        towel(b, xm, y1 - 0.05, zf + 1.02, r.choice((("fabric_white", "fabric_sky"), ("fabric_pink", "fabric_white"),
                                                     ("fabric_yellow", "fabric_teal"))), w=0.7, drop=0.6)
    elif k < 0.56:
        R.deck_chair(b, xm, ym + 0.05, zf, rot=math.pi / 2, fabric=r.choice(("fabric_white", "fabric_teal", "fabric_pink")),
                     frame="metal_white")


def palm_pot(b, x, y, z, seed, h=2.2, pot="glaze_aquatile"):
    """A potted palm for the terraces: a glazed pot, a curved trunk, a crown of arching fronds."""
    r = rng(seed)
    b.lathe([(0.0, 0.0), (0.26, 0.0), (0.34, 0.1), (0.38, 0.5), (0.4, 0.6), (0.0, 0.6)], (x, y, z), pot, n=10)
    b.cyl(0.36, 0.02, (x, y, z + 0.58), "soil_pot", n=8, bevel=0)
    top = Vector((x + r.uniform(-0.2, 0.2), y + r.uniform(-0.2, 0.2), z + 0.6 + h))
    vs = b.tube([(x, y, z + 0.6), ((x + top.x) / 2 + 0.08, (y + top.y) / 2, z + 0.6 + h * 0.55), tuple(top)], 0.07,
                "bark_palm", sides=6, taper=lambda t: 1 - 0.35 * t)
    b.sway(vs, lambda co, z0=z: 0.1 * max(0.0, (co.z - z0) / (h + 0.6)))
    for i in range(6):
        plants._frond(b, top, i * 2 * math.pi / 6 + r.uniform(-0.2, 0.2), r.uniform(1.25, 1.55), r.uniform(0.15, 0.35),
                      r.uniform(0.15, 0.4), 0.15, f"{seed}f{i}", mat="foliage_palm" if i % 2 else "foliage_palmdark",
                      leaflets=5)


def porte_cochere(b, x0, x1, y0, y1, z, R_=2.4, bow=0.5, th=0.36):
    """The kidney-shaped 1960s canopy (building space): straight along the facade at y0, a bowed front at y1 with
    big rounded corners, a white slab with a gold fascia, a ceiling of bulbs, tension rods to the wall."""
    pts = [(x0, y0), (x1, y0)]
    for j in range(7):
        t = math.pi / 2 * j / 6
        pts.append((x1 - R_ + R_ * math.cos(t), y1 - R_ + R_ * math.sin(t)))
    n = 10
    for i in range(1, n):
        u = i / n
        x = x1 - R_ - (x1 - x0 - 2 * R_) * u
        pts.append((x, y1 + bow * math.sin(math.pi * u)))
    for j in range(7):
        t = math.pi / 2 + math.pi / 2 * j / 6
        pts.append((x0 + R_ + R_ * math.cos(t), y1 - R_ + R_ * math.sin(t)))
    b.ext(pts, z, z + th, "stucco_hotel", axis="Z", bevel=0)
    # an aqua field on top inside a white rim (what the high camera sees)
    cxm, cym = (x0 + x1) / 2, (y0 + y1) / 2
    inset = [(cxm + (px - cxm) * (1 - 0.5 / ((x1 - x0) / 2)), y0 + 0.35 + (py - y0) * (1 - 0.7 / (y1 + bow - y0)))
             for px, py in pts]
    b.poly(inset, "lacquer_aqua", z=z + th + 0.008)
    for k in range(5):
        xx = cxm + (k - 2) * (x1 - x0 - 2.0) / 5
        b.decal(b.span(xx - 0.05, xx + 0.05, y0 + 0.4, y1 - 0.2, z + th + 0.009, z + th + 0.013, "stucco_hotel", bevel=0))
    edge = [(px, py, z + th * 0.5) for px, py in pts[2:]]
    b.sweep([(-0.03, -th * 0.55), (0.06, -th * 0.55), (0.06, th * 0.55), (-0.03, th * 0.55)], edge, "gold_bright")
    # a field of bulbs under it
    for j in range(4):
        yy = y0 + 0.8 + j * (y1 - y0 - 1.0) / 3
        for i in range(13):
            xx = x0 + 1.0 + i * (x1 - x0 - 2.0) / 12
            inside = (abs(xx - (x0 + x1) / 2) < (x1 - x0) / 2 - R_ * 0.4) or yy < y1 - R_ * 0.6
            if inside:
                bulb(b, (xx, yy, z - 0.03), r=0.05)
    for sx in (-1, 1):
        xx = (x0 + x1) / 2 + sx * ((x1 - x0) / 2 - 1.4)
        b.tube([(xx, y1 - 0.5, z + th), (xx, y0 + 0.05, z + 4.4)], 0.03, "chrome_bright", sides=5)
        b.tube([(xx, y0 + 1.6, z + th), (xx, y0 + 0.05, z + 2.4)], 0.03, "chrome_bright", sides=5)
    return pts


def tower_hotel_24m(b):
    """The Grand Lumiere: nine floors of balconies (pastel panels, chrome rails, privacy fins, glass doors to rooms
    with beds and curtains, life on the balconies) on a two-storey podium with a breeze-block screen; the kidney
    porte-cochere lined with bulbs over the drop-off, THE GRAND LUMIERE in neon on it; the lobby, the Copa Room and
    the Bloom florist behind gold and chrome shopfronts; a podium terrace of loungers and palms; on the roof a pool
    deck with umbrellas, loungers, a cabana bar and the giant neon name."""
    r = rng("lumiere")
    b.meta["bake"] = dict(ao_dist=1.4, samples=24)
    PZ, FH, NF = 10.0, 3.2, 9
    TY0, TY1 = -9.0, 7.0                 # the tower slab's back and front
    TD = TY1 - TY0
    TCY = (TY0 + TY1) / 2
    ZR = PZ + NF * FH
    wall_m, trim = "stucco_hotel", "stucco_trimwhite"
    # ---------------- the podium (F.mass): lobby, lounge, florist, the ballroom band, sides and back
    lob = F.Opening("front", -6.6, 6.6, SW, 4.4, depth=0.36, back="window_shopwall", kind="shop",
                    opts=dict(deep=6.0, interior="window_shopwall", interior_floor="marble_cream",
                              interior_ceiling="window_ceiling", soft=True))
    lng = F.Opening("front", -11.3, -7.6, SW, 4.2, depth=0.34, back="window_shopwall", kind="shop",
                    opts=dict(deep=3.8, interior="window_shopwall", interior_floor="wood_cherry",
                              interior_ceiling="window_ceiling", soft=True))
    flo = F.Opening("front", 7.6, 11.3, SW, 4.2, depth=0.34, back="window_shopwall", kind="shop",
                    opts=dict(deep=3.4, interior="window_shopwall", interior_floor="glaze_white",
                              interior_ceiling="window_ceiling", soft=True))
    band = F.Opening("front", -11.2, 11.2, 6.4, 9.4, depth=0.7, back="window_warm", kind="window",
                     opts=dict(soft=False))
    ops = [lob, lng, flo, band]
    for face in ("left", "right"):
        ops.append(F.Opening(face, -7.0, -6.0, 0.0, 2.3, depth=0.18, back="metal_dark", kind="door"))
        for a in (-4.0, 0.0, 4.0, 8.0):
            ops.append(F.Opening(face, a - 0.9, a + 0.9, 6.8, 9.0, depth=0.2, back=r.choice(DECO_WINDOWS),
                                 kind="window", opts=dict(soft=False)))
    for a in (-8.0, -3.0, 2.0, 7.0):
        ops.append(F.Opening("back", a - 0.9, a + 0.9, 6.8, 9.0, depth=0.2, back=r.choice(DECO_WINDOWS), kind="window",
                             opts=dict(soft=False)))
    F.mass(b, W, D, PZ, wall_m, "roof_light", ops, z_cuts=(0.8, 4.4, 6.0), seed="lum_p", step=3.0, side_step=4.0,
           corner_r=0.06)
    with F.face_frame(b, "front", W, D):
        # terrazzo plinth, aqua-tiled piers, the band over the shops
        for (a0, a1) in ((-12.0, -11.3), (-7.6, -6.6), (6.6, 7.6), (11.3, 12.0)):
            b.span(a0, a1, -0.01, 0.06, 0.0, 0.8, "terrazzo_charcoal", bevel=0.01, seg=1)
            b.span(a0 + 0.05, a1 - 0.05, -0.01, 0.05, 0.8, 4.4, "glaze_aquatile", bevel=0)
        b.span(-12.0, 12.0, -0.02, 0.1, 5.85, 6.1, trim, bevel=0.02, seg=1)
        b.span(-12.0, 12.0, -0.02, 0.1, 4.4, 4.5, "gold_trim", bevel=0)
        # the lobby
        G.storefront(b, lob, [(-6.6, -3.0, "window"), (-3.0, -1.6, "pier"), (-1.6, 1.6, "door2"), (1.6, 3.0, "pier"),
                              (3.0, 6.6, "window")],
                     frame="gold_trim", bulkhead="terrazzo_charcoal", pier="marble_white", leaf="gold_door",
                     transom_h=0.8, sill="terrazzo_charcoal", interior=lumiere_lobby(), seed="lum_lb",
                     panel="gold_trim", mull=1.2)
        b.decal(b.span(-1.0, 1.0, 0.0, 4.6, SW + 0.002, SW + 0.012, "fabric_carpetred", bevel=0))
        b.span(-1.05, 1.05, -0.02, 4.62, SW + 0.0, SW + 0.006, "brass_polished", bevel=0)
        for sx in (-1, 1):
            palm_pot(b, sx * 2.35, 0.55, SW, f"lum_dp{sx}", h=1.6, pot="glaze_white")
        # the Copa Room
        G.storefront(b, lng, [(-11.3, -9.0, "window"), (-9.0, -7.6, "door")], frame="brass_polished",
                     bulkhead="glaze_black", leaf="lacquer_burgundy", handle="brass_polished", kick="brass_polished",
                     transom_h=0.5, sill="glaze_black", interior=lounge_interior_lean(), seed="lum_cp", mull=1.2)
        F.text(b, "Copa Room", 0.62, 0.0, "neon_pink", at=(-9.45, 0.12, 5.15), font=SCRIPT, resolution=2)
        b.span(-11.25, -7.65, -0.01, 0.1, 4.6, 5.75, "lacquer_burgundy", bevel=0.02, seg=1)
        # the Bloom florist, buckets out front
        G.storefront(b, flo, [(7.6, 9.0, "door"), (9.0, 11.3, "window")], frame="chrome_bright", bulkhead="glaze_mint",
                     leaf="lacquer_mint", handle="chrome_bright", kick="chrome_bright", transom_h=0.5, sill="glaze_white",
                     interior=florist_interior(), seed="lum_fl", mull=1.2)
        b.span(7.65, 11.25, -0.01, 0.1, 4.6, 5.75, "lacquer_mint", bevel=0.02, seg=1)
        F.text(b, "BLOOM", 0.55, 0.0, "neon_white", at=(9.45, 0.12, 5.2), font=GOTHIC, spacing=1.25, resolution=3)
        F.text(b, "FLOWERS", 0.16, 0.0, "lacquer_pink", at=(9.45, 0.12, 4.78), font=GOTHIC, spacing=1.6, resolution=2)
        from .midrise import flower_buckets
        flower_buckets(b, 10.4, 0.45, SW, "lum_fb")
        # the ballroom band: a breeze-block screen in front of lit windows
        lattice(b, -11.0, 11.0, 6.55, 9.25, 0.46, trim, y0=0.04, depth=0.14)
        # the podium parapet and terrace rail
        b.span(-12.0, 12.0, -0.3, 0.06, PZ - 0.05, PZ + 0.5, wall_m, bevel=0.02, seg=1)
        b.span(-12.05, 12.05, -0.34, 0.1, PZ + 0.5, PZ + 0.58, trim, bevel=0.01, seg=1)
    for (x0, x1, y0, y1) in ((-12.0, -11.7, TY1, 11.7), (11.7, 12.0, TY1, 11.7)):
        b.span(x0, x1, y0, y1, PZ - 0.05, PZ + 0.5, wall_m, bevel=0.02, seg=1)
        b.span(x0 - 0.04, x1 + 0.04, y0, y1 + 0.04, PZ + 0.5, PZ + 0.58, trim, bevel=0)
    rail = [(-11.85, TY1, PZ + 1.05), (-11.85, 11.85, PZ + 1.05), (11.85, 11.85, PZ + 1.05), (11.85, TY1, PZ + 1.05)]
    b.tube(rail, 0.03, "chrome_bright", sides=6)
    for (px, py) in ([(-11.85, TY1 + 1.0 + k * 1.6) for k in range(3)] + [(-11.85 + k * 2.37, 11.85) for k in range(11)] +
                     [(11.85, TY1 + 1.0 + k * 1.6) for k in range(3)]):
        b.cyl(0.02, 0.5, (px, py, PZ + 0.55), "chrome_bright", n=4, bevel=0)
    # the canopy over the drop-off
    cz = 4.62
    porte_cochere(b, -7.2, 7.2, FY, FY + 4.3, cz, R_=2.4, bow=0.45, th=0.36)
    b.span(-4.4, 4.4, FY + 4.12, FY + 4.24, cz + 0.36, cz + 0.42, "metal_dark", bevel=0)
    for x in (-3.6, -1.2, 1.2, 3.6):
        b.span(x - 0.025, x + 0.025, FY + 4.15, FY + 4.21, cz + 0.36, cz + 1.2, "metal_dark", bevel=0)
    F.text(b, "The Grand Lumi\u00e8re", 1.35, 0.0, "neon_pink", at=(0.0, FY + 4.24, cz + 0.36 + 0.72), font=SCRIPT,
           resolution=2)
    G.wet_strip(b, -6.5, 6.5, FY + 4.85, 0.35, SW + 0.007, wet=0.5)
    b.decal(b.span(-1.0, 1.0, FY, FY + 4.4, SW + 0.002, SW + 0.012, "fabric_carpetred", bevel=0))
    # ---------------- the podium terrace (z = PZ) in front of the tower
    z = PZ
    G.checker_floor(b, -11.7, 11.7, 11.7, TY1 + 0.02, z, mats=("terrazzo_cream", "terrazzo_poolblue"), tile=1.3)
    for k, (x0, x1) in enumerate(((-11.6, -7.2), (-2.0, 2.0), (7.2, 11.6))):
        b.span(x0, x1, 11.0, 11.65, z, z + 0.45, "lacquer_white", bevel=0)
        b.span(x0 + 0.05, x1 - 0.05, 11.05, 11.6, z + 0.4, z + 0.455, "soil_pot", bevel=0)
        hedge(b, x0 + 0.1, x1 - 0.1, 11.05, 11.6, z + 0.45, f"lum_th{k}", greens="shrub",
              flowers=("foliage_bougpink", "foliage_floweryellow", "foliage_flowerred")[k], h=0.45)
    for k, x in enumerate((-9.6, 9.6)):
        R.deck_chair(b, x, 9.4, z, rot=math.pi, fabric=("fabric_sky", "fabric_pink")[k], frame="metal_white")
    for k, x in enumerate((-7.7, 7.7)):
        R.umbrella(b, x, 9.0, z, r=1.3, mats=(("fabric_white", "fabric_sky"), ("fabric_white", "fabric_pink"))[k], h=2.3)
    for x in (-4.3, 4.3):
        palm_pot(b, x, 10.2, z, f"lum_tp{x}", h=1.9)
    b.cyl(0.4, 0.04, (0.0, 9.3, z + 0.7), "glass_shop", n=10, bevel=0)
    b.cyl(0.03, 0.7, (0.0, 9.3, z), "chrome_bright", n=5, bevel=0)
    # ---------------- the tower slab
    rooms = (-10.0, -6.0, -2.0, 2.0, 6.0, 10.0)
    hw = 1.5
    with b.at((0, TCY, 0)):
        with F.face_frame(b, "front", W, TD):
            for f in range(NF):
                zf = PZ + f * FH
                zd = zf + 2.55
                edges = [-12.0]
                for x in rooms:
                    edges += [x - hw, x + hw]
                edges.append(12.0)
                for xa, xb in zip(edges[0::2], edges[1::2]):
                    wall(b, xa, xb, zf, zd, 0.0, wall_m)
                wall(b, -12.0, 12.0, zd, zf + FH, 0.0, wall_m)
                for i, x in enumerate(rooms):
                    hotel_room(b, x - hw, x + hw, zf, zd, 0.0, f"lum_rm{f}{i}", bed=f < 3)
                if f == 0:
                    continue
                # the balcony: slab, privacy fins, pastel fronts, a chrome rail
                bd = 1.6
                b.span(-12.0, 12.0, 0.0, bd, zf - 0.22, zf, trim, bevel=0.03, seg=1)
                for x in (-12.0, -8.0, -4.0, 0.0, 4.0, 8.0, 12.0):
                    xa, xb = max(-12.0, x - 0.06), min(12.0, x + 0.06)
                    b.span(xa, xb, 0.0, bd - 0.05, zf, zf + 2.75, trim, bevel=0)
                for i, x in enumerate(rooms):
                    m = PASTELS[(i + f * 2) % len(PASTELS)]
                    b.span(x - 1.94, x + 1.94, bd - 0.1, bd - 0.02, zf, zf + 0.62, m, bevel=0)
                    balcony_life(b, x - 1.8, x + 1.8, zf, 0.1, bd - 0.12, f"lum_bl{f}{i}")
                b.tube([(-12.0, bd - 0.06, zf + 1.0), (12.0, bd - 0.06, zf + 1.0)], 0.03, "chrome_bright", sides=6)
                for k in range(13):
                    x = -11.9 + k * 23.8 / 12
                    b.cyl(0.016, 0.38, (x, bd - 0.06, zf + 0.62), "chrome_bright", n=4, bevel=0, cap=False)
        # the back: windows with eyebrow shades
        with F.face_frame(b, "back", W, TD):
            for f in range(NF):
                zf = PZ + f * FH
                w0, w1 = zf + 0.9, zf + 2.5
                edges = [-12.0]
                for x in rooms:
                    edges += [x - 1.0, x + 1.0]
                edges.append(12.0)
                for xa, xb in zip(edges[0::2], edges[1::2]):
                    wall(b, xa, xb, w0, w1, 0.0, wall_m)
                wall(b, -12.0, 12.0, zf, w0, 0.0, wall_m)
                b.span(-12.0, 12.0, 0.0, 0.12, w0 - 0.08, w0, trim, bevel=0)
                wall(b, -12.0, 12.0, w1, zf + FH, 0.0, wall_m)
                for i, x in enumerate(rooms):
                    b.pane(x - 1.0, x + 1.0, w0, w1, 0.0, r.choice(DECO_WINDOWS))
                    if r.random() < 0.06:
                        G.ac_window_unit(b, x + 0.4, w0 + 0.02, wall=wall_m, seed=f"lum_ac{f}{i}")
                b.span(-12.0, 12.0, 0.0, 0.7, w1 + 0.05, w1 + 0.15, trim, bevel=0)
        # the end walls: white with a tall aqua tile stripe, stair windows and starbursts
        for face in ("left", "right"):
            with F.face_frame(b, face, W, TD):
                wall(b, -TD / 2, TD / 2, PZ, ZR, 0.0, wall_m, sub=3.2)
                b.span(-1.6, 1.6, -0.01, 0.06, PZ, ZR - 0.3, "glaze_aquatile", bevel=0)
                for f in range(NF):
                    zf = PZ + f * FH
                    b.pane(-0.45, 0.45, zf + 1.0, zf + 2.3, 0.065, r.choice(DECO_WINDOWS))
                    b.span(-0.55, 0.55, 0.06, 0.12, zf + 0.92, zf + 1.0, "metal_white", bevel=0)
                for zz in (PZ + 4.0, PZ + 16.8):
                    for sx in (-1, 1):
                        from .houses import starburst
                        starburst(b, sx * 4.6, zz, r=0.7, mat="brass_polished", y=0.0)
                for k in range(NF):
                    b.span(-TD / 2, -TD / 2 + 0.25, -0.01, 0.04, PZ + k * FH - 0.22, PZ + k * FH, trim, bevel=0)
    # ---------------- the roof: pool deck, loungers, umbrellas, a cabana bar, the machine room and the sign
    z = ZR
    b.grid(-12.0, 12.0, TY0, TY1, z, "terrazzo_cream", step=3.0)
    for k in range(1, 8):
        b.decal(b.span(-11.9, 11.9, TY0 + k * 2.0 - 0.012, TY0 + k * 2.0 + 0.012, z, z + 0.004, "terrazzo_charcoal",
                       bevel=0))
    for (x0, x1, y0, y1) in ((-12.0, 12.0, TY1 - 0.3, TY1), (-12.0, 12.0, TY0, TY0 + 0.3), (-12.0, -11.7, TY0, TY1),
                             (11.7, 12.0, TY0, TY1)):
        b.span(x0, x1, y0, y1, z - 0.05, z + 0.3, trim, bevel=0.02, seg=1)
    for face in F.FACES:
        with b.at((0, TCY, 0)):
            with F.face_frame(b, face, W - 0.3, TD - 0.3):
                L = W - 0.3 if face in ("front", "back") else TD - 0.3
                b.pane(-L / 2, L / 2, z + 0.3, z + 1.2, 0.0, "glass_shop")
                wall(b, -L / 2, L / 2, z + 0.3, z + 1.2, -0.01, "glass_shop", out=-1)
                b.tube([(-L / 2, 0.0, z + 1.22), (L / 2, 0.0, z + 1.22)], 0.035, "chrome_bright", sides=6)
    px0, px1, py0, py1 = -6.8, 4.2, -4.6, 1.4
    R.pool(b, px0, px1, py0, py1, z, "lum_pool", coping="terrazzo_cream", tile="glaze_aquatile", wall_h=0.5)
    R.deck(b, -11.6, 11.6, 2.4, 5.2, z, seed="lum_dk")
    zd = z + 0.09
    for k, x in enumerate((-9.6, -7.0, -3.2, -0.6, 3.0)):
        R.deck_chair(b, x, 3.9, zd, rot=0.0, fabric=("fabric_white", "fabric_pink", "fabric_white", "fabric_sky",
                                                      "fabric_yellow")[k], frame="metal_white")
    for k, x in enumerate((-8.3, -1.9, 4.3)):
        R.umbrella(b, x, 4.0, zd, r=1.45, mats=(("fabric_white", "fabric_pink"), ("fabric_white", "fabric_sky"),
                                                ("fabric_white", "fabric_yellow"))[k], h=2.45)
    for (x, y) in ((-11.0, 6.0), (10.9, -8.0)):
        palm_pot(b, x, y, z, f"lum_rp{x}{y}", h=2.4)
    # the cabana bar
    bx, by = 8.2, -0.8
    b.span(bx - 1.6, bx + 1.6, by - 0.4, by + 0.4, z, z + 1.1, "lacquer_aqua", bevel=0.02, seg=1)
    b.span(bx - 1.7, bx + 1.7, by - 0.5, by + 0.5, z + 1.1, z + 1.16, "wood_cherry", bevel=0)
    for k in range(4):
        x = bx - 1.2 + k * 0.8
        b.cyl(0.025, 0.75, (x, by + 0.9, z), "chrome_bright", n=4, bevel=0)
        b.cyl(0.18, 0.07, (x, by + 0.9, z + 0.75), "lacquer_pink", n=8, bevel=0)
    for k in range(6):
        b.cyl(0.04, 0.26, (bx - 1.0 + k * 0.4, by - 0.1, z + 1.16), ("glaze_green", "glaze_yellow", "glaze_red", "glaze_white",
                                                                      "glaze_teal", "glaze_green")[k], n=5, bevel=0)
    for (px, py) in ((bx - 1.7, by - 0.45), (bx + 1.7, by - 0.45), (bx - 1.7, by + 1.4), (bx + 1.7, by + 1.4)):
        b.cyl(0.04, 2.5, (px, py, z), "wood_light", n=5, bevel=0)
    with b.at((0, 0, 0)):
        F.awning(b, bx - 1.9, bx + 1.9, z + 2.55, 1.9, 0.3, ("fabric_pink", "fabric_white"), "lum_cb", valance=0.22,
                 scallop=0.24, stripe_w=0.38, arms=False, y0=by - 0.45)
    F.text(b, "BAR", 0.32, 0.0, "neon_teal", at=(bx, by + 0.405, z + 0.7), font=GOTHIC, spacing=1.3, resolution=3)
    # the machine room and stair house at the back
    mx0, mx1, my0, my1 = -11.4, -5.6, TY0 + 0.4, TY0 + 3.6
    b.span(mx0, mx1, my0, my1, z, z + 3.0, wall_m, bevel=0.04, seg=1, sub=(2.0, 2.0, 0))
    b.span(mx0 - 0.1, mx1 + 0.1, my0 - 0.1, my1 + 0.1, z + 3.0, z + 3.15, trim, bevel=0.02, seg=1)
    service_door(b, mx1 - 1.2, z, w=1.0, h=2.2, leaf="lacquer_aqua", y=my1, lamp=True)
    louvre_grille(b, mx0 + 1.6, z + 1.8, 1.6, 1.2, y=my1)
    ac_box(b, -8.5, TY0 + 2.0, z + 3.15, w=1.8, d=1.2, h=0.9)
    R.vent_pipe(b, -6.2, TY0 + 1.0, z + 3.15, h=0.7, cap="goose")
    R.roof_drain(b, 1.0, TY0 + 1.0, z)
    # the giant neon name on the front edge
    sy = TY1 - 0.9
    zl = z + 1.0
    vs = F.text(b, "Lumi\u00e8re", 4.8, 0.2, "lacquer_white", at=(0.6, sy - 0.03, zl + 2.2), font=SCRIPT, resolution=2)
    F.text(b, "Lumi\u00e8re", 4.8, 0.0, "neon_pink", at=(0.6, sy + 0.08, zl + 2.2), font=SCRIPT, resolution=2)
    tx0, tx1 = min(v.co.x for v in vs), max(v.co.x for v in vs)
    F.text(b, "THE GRAND", 1.0, 0.12, "lacquer_white", at=(tx1 - 2.4, sy - 0.02, zl + 5.1), font=GOTHIC, spacing=1.3, resolution=3)
    F.text(b, "THE GRAND", 1.0, 0.0, "neon_teal", at=(tx1 - 2.4, sy + 0.05, zl + 5.1), font=GOTHIC, spacing=1.3, resolution=3)
    # the steel frame behind it
    for k in range(6):
        x = tx0 + 0.4 + (tx1 - tx0 - 0.8) * k / 5
        b.span(x - 0.07, x + 0.07, sy - 0.55, sy - 0.41, z, zl + 5.0, "metal_dark", bevel=0)
        b.tube([(x, sy - 0.48, zl + 4.2), (x, sy - 2.0, z + 0.05)], 0.04, "metal_dark", sides=4)
    for zz in (zl + 0.4, zl + 2.4, zl + 4.6):
        b.span(tx0, tx1, sy - 0.55, sy - 0.41, zz - 0.06, zz + 0.06, "metal_dark", bevel=0)
    b.tube([(tx0 + 0.5, sy + 0.12, zl + 0.15), (tx1 - 0.5, sy + 0.12, zl + 0.15)], 0.05, "neon_teal", sides=4)
    # an atomic starburst at the end of the name
    stx, stz = tx0 - 0.9, zl + 3.6
    b.cyl(0.05, stz - z, (stx, sy - 0.48, z), "metal_dark", n=5, bevel=0)
    for k in range(12):
        a = k * math.pi / 6
        L = 1.1 if k % 2 == 0 else 0.7
        b.tube([(stx, sy, stz), (stx + math.cos(a) * L, sy, stz + math.sin(a) * L)], 0.035, "neon_gold", sides=4)
        b.octa((stx + math.cos(a) * L, sy, stz + math.sin(a) * L), 0.09, "neon_white")
    b.ellipsoid(0.18, (stx, sy, stz), "neon_gold", n=8, rings=5)
    for sx in (-1, 1):
        nav_light(b, sx * 11.6, TY0 + 0.4, z + 0.3)
    # ---------------- the podium's back and sides, the strip roof behind the tower
    with F.face_frame(b, "back", W, D):
        rollup(b, -9.6, -6.4, 0.0, 3.4)
        service_door(b, -4.0, 0.0, w=1.1, h=2.3, sign="DELIVERIES")
        louvre_grille(b, 2.4, 4.4, 2.6, 1.6)
        b.box((1.0, 0.6, 0.9), (6.0, 0.3, 4.4), "metal_galv", bevel=0.02, seg=1)
        b.tube([(6.0, 0.35, 4.85), (6.0, 0.35, PZ + 0.6)], 0.16, "metal_galv", sides=8)
        for a in (-11.4, 11.4):
            pipe_run(b, a, 0.3, PZ - 0.1)
        b.span(-12.0, 12.0, -0.01, 0.06, 0.0, 0.8, "terrazzo_charcoal", bevel=0.01, seg=1)
    for face in ("left", "right"):
        with F.face_frame(b, face, W, D):
            b.span(-12.0, 12.0, -0.01, 0.06, 0.0, 0.8, "terrazzo_charcoal", bevel=0.01, seg=1)
            louvre_grille(b, 3.0, 2.2, 1.4, 1.0)
    ac_box(b, -7.0, -10.6, PZ, w=2.0, d=1.2, h=1.0, fans=2)
    ac_box(b, 5.0, -10.6, PZ, w=1.6, d=1.1, h=0.9)
    R.exhaust_fan(b, 0.0, -10.6, PZ, r=0.36)
    views(b, ZR + 6.0, extra=[dict(eye=(14.0, 34.0, 26.0), target=(0.0, 6.0, 12.0), lens=30, suffix="podium"),
                              dict(eye=(8.0, -26.0, ZR + 18.0), target=(0.0, -1.0, ZR), lens=30, suffix="pool")])


def ac_box(b, x, y, z, w=1.6, d=1.1, h=0.9, fans=1, rot=0.0):
    """A cheap rooftop package unit: a cabinet on rails, fan discs on top, a louvre band."""
    with b.at((x, y, z), rz=rot):
        for sy in (-1, 1):
            b.box((w + 0.2, 0.1, 0.1), (0, sy * (d / 2 - 0.15), 0.05), "metal_galvdark", bevel=0)
        b.box((w, d, h), (0, 0, 0.1 + h / 2), "metal_beige", bevel=0.03, seg=1)
        for i in range(fans):
            fx = (i - (fans - 1) / 2) * w / max(1, fans)
            b.cyl(min(d, w / fans) * 0.36, 0.04, (fx, 0, 0.1 + h), "metal_black", n=10, bevel=0)
        b.box((w * 0.7, 0.02, h * 0.45), (-w * 0.1, d / 2 + 0.005, 0.1 + h * 0.45), "metal_galvdark", bevel=0)


def lumiere_lobby():
    """The hotel lobby behind the gold shopfront: cream marble, a brass reception desk under a key wall, a pink
    sofa pair, an abstract wall piece, a luggage cart, a chandelier, ferns."""
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        cx = (a0 + a1) / 2
        G.checker_floor(b, a0 + 0.02, a1 - 0.02, y0, yb + 0.02, z0, mats=("marble_cream", "marble_white"), tile=1.1)
        dy = yb + 1.0
        b.span(cx - 2.0, cx + 2.0, dy - 0.3, dy + 0.3, z0, z0 + 1.05, "brass_polished", bevel=0.02, seg=1)
        b.span(cx - 2.1, cx + 2.1, dy - 0.35, dy + 0.38, z0 + 1.05, z0 + 1.1, "marble_black", bevel=0)
        F.text(b, "RECEPTION", 0.16, 0.0, "metal_black", at=(cx, dy + 0.31, z0 + 0.8), font=GOTHIC, spacing=1.3, resolution=2)
        b.span(cx - 1.7, cx + 1.7, yb + 0.02, yb + 0.07, z0 + 1.3, z0 + 2.5, "wood_cherry", bevel=0)
        for i in range(6):
            for j in range(2):
                b.box((0.14, 0.03, 0.18), (cx - 1.4 + i * 0.56, yb + 0.09, z0 + 1.6 + j * 0.5), "brass_polished", bevel=0)
        b.octa((cx + 1.2, dy + 0.1, z0 + 1.15), 0.06, "gold_bright")
        # the wall piece: pastel discs on a gold field
        for sx in (-1, 1):
            ax = cx + sx * w * 0.33
            b.span(ax - 1.0, ax + 1.0, yb + 0.02, yb + 0.06, z0 + 1.6, z0 + 3.4, "gold_trim", bevel=0)
            for k, m in enumerate(("lacquer_aqua", "lacquer_pink", "lacquer_lemon")):
                b.cyl(0.32 - 0.06 * k, 0.03, (ax - 0.5 + k * 0.5, yb + 0.06, z0 + 2.5 + 0.25 * (k % 2)), m, n=12,
                      axis="Y", bevel=0)
            # a sofa and a fern
            with b.at((ax, y0 - depth * 0.5, z0), rz=0.0):
                b.box((1.8, 0.8, 0.42), (0, 0, 0.21), "lacquer_pink" if sx < 0 else "lacquer_aqua", bevel=0.06, seg=1)
                b.box((1.8, 0.2, 0.42), (0, -0.32, 0.6), "lacquer_pink" if sx < 0 else "lacquer_aqua", bevel=0.05, seg=1)
            b.cyl(0.35, 0.03, (ax, y0 - depth * 0.5 + 1.0, z0 + 0.42), "glass_shop", n=10, bevel=0)
            b.cyl(0.03, 0.42, (ax, y0 - depth * 0.5 + 1.0, z0), "chrome_bright", n=4, bevel=0)
            px = cx + sx * (w / 2 - 0.5)
            b.cyl(0.3, 0.5, (px, y0 - 0.8, z0), "glaze_white", n=8, r2=0.34, bevel=0)
            vs = b.blob((px, y0 - 0.8, z0 + 0.95), 0.5, "foliage_fern", seed=f"lumlb{sx}", subdiv=1, amp=0.35,
                        scale=(1.1, 1.1, 0.9))
            b.sway(vs, lambda co: 0.2)
        # a brass luggage cart with cases
        lx = cx + w * 0.16
        ly = y0 - depth * 0.78
        b.box((0.9, 0.5, 0.04), (lx, ly, z0 + 0.25), "brass_polished", bevel=0)
        for sx in (-1, 1):
            b.tube([(lx + sx * 0.42, ly, z0 + 0.25), (lx + sx * 0.42, ly, z0 + 1.6)], 0.02, "brass_polished", sides=4)
        b.tube([(lx - 0.42, ly, z0 + 1.6), (lx, ly, z0 + 1.8), (lx + 0.42, ly, z0 + 1.6)], 0.02, "brass_polished", sides=4)
        for k, m in enumerate(("leather_tan", "leather_red", "fabric_navy")):
            b.box((0.5, 0.25, 0.32), (lx - 0.15 + k * 0.15, ly, z0 + 0.43 + k * 0.3), m, bevel=0)
        G.chandelier(b, cx, y0 - depth * 0.5, z0 + h, r=0.65, tiers=2)
    return fn


def lounge_interior_lean():
    """The Copa Room behind its window: a burgundy bar with a mirror, brass stools, banquettes, a neon in the back."""
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        b.decal(b.span(a0 + 0.02, a1 - 0.02, yb + 0.02, y0, z0, z0 + 0.004, "fabric_carpetred", bevel=0))
        wall(b, a0 + 0.2, a1 - 0.2, z0 + 1.15, z0 + 2.5, yb + 0.02, "mirror")
        cy = yb + 1.1
        b.span(a0 + 0.3, a1 - 0.3, cy - 0.28, cy + 0.28, z0, z0 + 1.05, "lacquer_burgundy", bevel=0)
        b.span(a0 + 0.25, a1 - 0.25, cy - 0.32, cy + 0.34, z0 + 1.05, z0 + 1.1, "marble_black", bevel=0)
        for i in range(int((w - 0.6) / 0.8)):
            x = a0 + 0.6 + i * 0.8
            b.cyl(0.025, 0.72, (x, cy + 0.7, z0), "brass_polished", n=4, bevel=0)
            b.cyl(0.19, 0.09, (x, cy + 0.7, z0 + 0.72), "leather_red", n=8, bevel=0)
        for k in range(5):
            b.cyl(0.04, 0.26, (a0 + 0.6 + k * 0.5, yb + 0.15, z0 + 1.6), ("glaze_green", "glaze_yellow", "glaze_red",
                                                                          "glaze_white", "glaze_teal")[k], n=5, bevel=0)
        b.span(a0 + 0.3, a1 - 0.3, yb + 0.02, yb + 0.3, z0 + 1.58, z0 + 1.6, "brass_polished", bevel=0)
        F.text(b, "COPA", 0.32, 0.0, "neon_teal", at=(a0 + w * 0.5, yb + 0.05, z0 + 2.8), font=GOTHIC, resolution=3)
        bx = a0 + w * 0.5
        b.box((1.4, 0.5, 0.42), (bx, y0 - 0.55, z0 + 0.21), "leather_red", bevel=0.05, seg=1)
        b.cyl(0.3, 0.03, (bx, y0 - 0.25, z0 + 0.7), "brass_polished", n=10, bevel=0)
        b.cyl(0.02, 0.7, (bx, y0 - 0.25, z0), "metal_black", n=4, bevel=0)
        b.octa((bx, y0 - 0.25, z0 + 0.78), 0.04, "neon_bulb")
        for k in range(2):
            G.pendant(b, a0 + w * (k + 0.5) / 2, y0 - depth * 0.5, z0 + h, drop=0.5, shade="brass_polished")
    return fn


def florist_interior():
    """Bloom: buckets of flowers on tiered stands, a work counter, a cooler, a hanging basket."""
    def fn(b, a0, a1, z0, y0, depth, h):
        from .midrise import flower_buckets
        yb = y0 - depth
        w = a1 - a0
        G.checker_floor(b, a0 + 0.02, a1 - 0.02, y0, yb + 0.02, z0, mats=("glaze_white", "glaze_mint"), tile=0.6)
        flower_buckets(b, a0 + w * 0.62, yb + 0.85, z0, "lum_fi2")
        b.span(a0 + 0.3, a0 + 1.6, yb + 0.3, yb + 0.9, z0, z0 + 0.95, "wood_light", bevel=0)
        b.span(a1 - 1.3, a1 - 0.2, yb + 0.05, yb + 0.7, z0, z0 + 2.1, "metal_white", bevel=0)
        b.span(a1 - 1.25, a1 - 0.25, yb + 0.7, yb + 0.72, z0 + 0.2, z0 + 2.0, "window_shop", bevel=0)
        b.span(a1 - 1.25, a1 - 0.25, yb + 0.73, yb + 0.74, z0 + 0.2, z0 + 2.0, "glass_shop", bevel=0)
        for k in range(2):
            G.pendant(b, a0 + w * (k + 0.5) / 2, y0 - depth * 0.5, z0 + h, drop=0.5, shade="glaze_white")
    return fn


GENERATORS = {
    "tower_glass_24m": tower_glass_24m,
    "tower_deco_24m": tower_deco_24m,
    "tower_hotel_24m": tower_hotel_24m,
}
