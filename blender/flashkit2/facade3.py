"""v3 facade detail: real shop interiors behind see-through ``glass_shop`` panes, upper windows with
``glass_window`` panes and a shallow room behind (curtains, blinds, lamps), sconces with ``neon_bulb``,
brass plaques, posters and menus, door mats, drip stains and wet zones (COLOR_0.A), balconies with
plants, chairs and laundry, and bougainvillea built from many small bract cards with soft normals.

Everything is authored in a facade frame (see facade.face_frame): x along the face, y outward
(+ toward the street), z up. An opening's recess runs from y = 0 to -op.depth; a deep opening's
interior continues to -(op.depth + op.opts["deep"]).
"""

import math

from mathutils import Vector

from .core import rng
from . import facade as F
from . import plants

GLASS = "glass_shop"


# --------------------------------------------------------------------------- #
# Small wall furniture
# --------------------------------------------------------------------------- #

def sconce(b, a, z, mat="brass_polished", style="lantern", y=0.0):
    """Wall lantern: back plate, scrolled arm, glowing glass (neon_bulb) under a cap with a finial."""
    with b.at((a, y, z)):
        b.box((0.16, 0.04, 0.26), (0, 0.02, 0), mat, bevel=0.012, seg=1)
        b.tube([(0, 0.03, -0.05), (0, 0.14, -0.04), (0, 0.22, 0.04), (0, 0.24, 0.12)], 0.016, mat, sides=6)
        cy = 0.27
        if style == "lantern":
            b.lathe([(0.0, -0.2), (0.05, -0.2), (0.07, -0.16), (0.075, -0.12)], (0, cy, 0.08), mat, n=8)
            b.lathe([(0.075, -0.12), (0.095, 0.0), (0.09, 0.12), (0.0, 0.12)], (0, cy, 0.08), "neon_bulb", n=8,
                    close_top=False)
            for k in range(4):
                ang = k * math.pi / 2 + math.pi / 4
                b.box((0.012, 0.012, 0.26), (math.cos(ang) * 0.092, cy + math.sin(ang) * 0.092, 0.08), mat, bevel=0)
            b.lathe([(0.0, 0.12), (0.12, 0.12), (0.1, 0.16), (0.04, 0.24), (0.015, 0.3), (0.0, 0.32)], (0, cy, 0.08),
                    mat, n=8)
        elif style == "globe":
            b.ellipsoid(0.11, (0, cy, 0.12), "neon_bulb", n=10, rings=6)
            b.cyl(0.05, 0.06, (0, cy, 0.0), mat, n=8, bevel=0)
            b.cyl(0.035, 0.05, (0, cy, 0.22), mat, n=8, bevel=0)
        else:   # deco up-light shell
            b.lathe([(0.0, 0.0), (0.06, 0.0), (0.16, 0.12), (0.16, 0.14), (0.0, 0.05)], (0, 0.08, -0.05), mat, n=10,
                    scale_xy=(1.0, 0.5))
            b.ellipsoid(0.06, (0, 0.1, 0.06), "neon_bulb", n=8, rings=5, scale=(1.4, 0.6, 0.6))


def plaque(b, a, z, text, w=0.42, h=0.26, mat="brass_polished", ink="metal_black", y=0.0, font=F.FONT_SERIF):
    with b.at((a, y, z)):
        b.box((w, 0.025, h), (0, 0.0125, 0), mat, bevel=0.008, seg=1)
        lines = text.split("\n")
        for i, line in enumerate(lines):
            zz = (len(lines) - 1) * 0.5 * h * 0.34 - i * h * 0.34
            F.text(b, line, h * (0.26 if len(lines) > 1 else 0.36), 0.0, ink, at=(0, 0.0262, zz - h * 0.04), font=font)
        for sx in (-1, 1):
            for sz in (-1, 1):
                b.cyl(0.008, 0.006, (sx * (w / 2 - 0.03), 0.025, sz * (h / 2 - 0.03)), ink, n=5, axis="Y", bevel=0)


def poster(b, a, z, w, h, cols, title, frame="gold_trim", y=0.0, sub=None, lit=False):
    """Framed poster (colour blocks, a disc, a silhouette, a title)."""
    with b.at((a, y, z)):
        b.box((w + 0.1, 0.05, h + 0.1), (0, 0.025, 0), frame, bevel=0.012, seg=1)
        b.box((w, 0.01, h), (0, 0.055, 0), cols[0], bevel=0)
        b.box((w, 0.012, h * 0.42), (0, 0.06, -h * 0.29), cols[1], bevel=0)
        b.cyl(w * 0.24, 0.012, (w * 0.18, 0.06, h * 0.18), cols[2], n=14, axis="Y", bevel=0)
        # a hero silhouette: head and shoulders
        b.ellipsoid(w * 0.11, (-w * 0.14, 0.068, h * 0.06), cols[3] if len(cols) > 3 else "plastic_black",
                    scale=(1, 0.2, 1.2), n=8, rings=5)
        b.box((w * 0.42, 0.01, h * 0.22), (-w * 0.14, 0.068, -h * 0.1), cols[3] if len(cols) > 3 else "plastic_black",
              bevel=0)
        F.text(b, title, w * 0.12, 0.0, "paint_white", at=(0, 0.072, -h * 0.36), font=F.FONT_SANS)
        if sub:
            F.text(b, sub, w * 0.06, 0.0, "paint_white", at=(0, 0.072, -h * 0.44), font=F.FONT_SANS)
        if lit:
            for k in range(4):
                for sx in (-1, 1):
                    b.octa((sx * (w / 2 + 0.03), 0.07, -h / 2 + h * (k + 0.5) / 4), 0.025, "neon_bulb")


def menu_board(b, a, z, w=0.6, h=0.85, frame="wood_dark", y=0.0, title="MENU", lines=6):
    with b.at((a, y, z)):
        b.box((w, 0.04, h), (0, 0.02, 0), frame, bevel=0.012, seg=1)
        b.box((w - 0.08, 0.01, h - 0.08), (0, 0.042, 0), "lacquer_black", bevel=0)
        F.text(b, title, w * 0.14, 0.0, "paint_white", at=(0, 0.049, h * 0.33), font=F.FONT_SERIF)
        for k in range(lines):
            ww = (w - 0.2) * (0.55 + 0.4 * ((k * 7) % 5) / 4)
            b.box((ww, 0.004, 0.018), (-(w - 0.2 - ww) / 2, 0.048, h * 0.18 - k * h * 0.09), "paint_white", bevel=0)
            b.box((0.08, 0.004, 0.018), ((w - 0.2) / 2 - 0.04, 0.048, h * 0.18 - k * h * 0.09), "paint_yellow",
                  bevel=0)


def door_mat(b, a, w, z, text=None, mat="rubber_mat", y0=0.02, depth=0.62):
    b.decal(b.span(a - w / 2, a + w / 2, y0, y0 + depth, z, z + 0.012, mat, bevel=0.004, seg=1))
    if text:
        F.text(b, text, depth * 0.3, 0.0, "fabric_cream", at=(a, y0 + depth / 2, z + 0.0125), face_y=False)


def stain(b, a, z_top, w, L, mat, grime=0.85, wet=0.0, y=0.004, n=5):
    """A vertical drip/rust streak on a wall: a thin panel in the wall's own material whose vertex colours
    carry the stain (grime fading downward, optional damp)."""
    bm = b.bm
    rows = []
    for j in range(n + 1):
        t = j / n
        z = z_top - L * t
        ww = w * (1.0 - 0.6 * t)
        rows.append([bm.verts.new((a - ww / 2, y, z)), bm.verts.new((a, y + 0.001, z)),
                     bm.verts.new((a + ww / 2, y, z))])
    for j in range(n):
        for i in range(2):
            bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
    vs = [v for r in rows for v in r]
    vs = b._finish(vs, mat)
    for j, r in enumerate(rows):
        t = j / n
        for k, v in enumerate(r):
            edge = 0.35 if k != 1 else 1.0
            v[b.l_gadd] = max(v[b.l_gadd], grime * (1 - t) ** 0.8 * edge)
            v[b.l_wet] = max(v[b.l_wet], wet * (1 - t) * edge)
    b.decal(vs)
    return vs


def wet_strip(b, a0, a1, y_mid, half, z, wet=0.7, mat="concrete_sidewalk", step=0.5):
    """A damp band on the sidewalk in front of the facade (drip line under an awning, a hosed-down step):
    sidewalk material a few mm proud, its A (dryness) dropping toward y_mid."""
    nx = max(1, int(math.ceil((a1 - a0) / step)))
    ys = [y_mid - half, y_mid - half * 0.4, y_mid, y_mid + half * 0.4, y_mid + half]
    bm = b.bm
    rows = [[bm.verts.new((a0 + (a1 - a0) * i / nx, y, z)) for i in range(nx + 1)] for y in ys]
    for j in range(len(ys) - 1):
        for i in range(nx):
            bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
    vs = b._finish([v for r in rows for v in r], mat)
    r = rng(f"ws{a0:.1f}{y_mid:.1f}")
    for j, row_ in enumerate(rows):
        k = (1.0, 0.45, 0.0, 0.45, 1.0)[j]
        for i, v in enumerate(row_):
            ends = 1.0 if 0 < i < nx else 0.0
            v[b.l_wet] = wet * (1.0 - k) * ends * r.uniform(0.6, 1.0)
    b.decal(vs)
    return vs


def ac_window_unit(b, a, z, w=0.62, wall="stucco_cream", seed="ac", drip=True, y=0.0):
    """Window AC box sticking out of the wall with a drip stain and damp streak below it."""
    with b.at((a, y, z)):
        b.box((w, 0.5, 0.4), (0, 0.16, 0.2), "metal_beige", bevel=0.03, seg=1)
        for k in range(5):
            b.box((w - 0.12, 0.012, 0.025), (0, 0.415, 0.08 + k * 0.06), "metal_galvdark", bevel=0)
        b.box((0.16, 0.02, 0.16), (w * 0.28, 0.415, 0.28), "metal_galvdark", bevel=0)
        for sx in (-1, 1):
            b.tube([(sx * w * 0.4, 0.0, -0.25), (sx * w * 0.4, 0.38, 0.0)], 0.012, "metal_galvdark", sides=4)
        b.tube([(w * 0.35, 0.36, 0.0), (w * 0.35, 0.37, -0.12)], 0.01, "rubber_black", sides=4)
    if drip:
        stain(b, a + w * 0.35, z - 0.02, 0.28, 1.4, wall, grime=0.8, wet=0.75)


# --------------------------------------------------------------------------- #
# Storefront assembly
# --------------------------------------------------------------------------- #

def storefront(b, op, bays, frame="gold_trim", bulkhead="marble_black", bulk_h=0.45, transom_h=0.55, pier="marble_white",
               leaf="gold_door", handle="brass_polished", mull=1.3, kick="brass_polished", sill="marble_white",
               interior=None, seed="sf", lettering=None, letter_mat="gold_bright", panel=None):
    """Glazing set into one big shop opening. ``bays`` = [(a0, a1, kind)], kind in window | door | door2 |
    pier. Panes are separate glass_shop quads; ``interior(b, a0, a1, z0, y0, depth, h)`` furnishes the room."""
    a0, a1, z0, z1, rd = op.a0, op.a1, op.z0, op.z1, op.depth
    d0, d1 = -rd + 0.01, -rd + 0.11
    ym = -rd + 0.062
    fw = 0.07
    zt = z1 - transom_h if transom_h else z1
    b.span(a0, a1, d0, d1, z1 - fw, z1, frame, bevel=0)
    b.span(a0 - 0.02, a1 + 0.02, -rd - 0.05, 0.08, z0 - 0.04, z0 + 0.012, sill, bevel=0.01, seg=1)
    if transom_h:
        b.span(a0, a1, d0, d1, zt - 0.045, zt + 0.045, frame, bevel=0)
        n = max(1, int(round((a1 - a0) / 0.75)))
        for k in range(1, n):
            xx = a0 + (a1 - a0) * k / n
            b.span(xx - 0.02, xx + 0.02, d0 + 0.01, d1 - 0.01, zt + 0.045, z1 - fw, frame, bevel=0)
        b.pane(a0 + fw, a1 - fw, zt + 0.045, z1 - fw, ym, GLASS)
    # the bars' undersides: stiles and mullions stop there, not inside them (no coplanar overlap)
    zs = zt - 0.045 if transom_h else z1 - fw
    for ba, bb, kind in bays:
        if kind == "pier":
            b.span(ba, bb, d0 - 0.04, d1 + 0.06, z0, zt + (0.045 if transom_h else 0.0), pier, bevel=0.02, seg=1)
            continue
        b.span(ba, ba + fw, d0, d1, z0, zs, frame, bevel=0)
        b.span(bb - fw, bb, d0, d1, z0, zs, frame, bevel=0)
        if kind == "window":
            b.span(ba, bb, d0 - 0.03, d1 + 0.05, z0, z0 + bulk_h, bulkhead, bevel=0.02, seg=1)
            if panel:
                b.span(ba + 0.1, bb - 0.1, d1 + 0.05, d1 + 0.065, z0 + 0.08, z0 + bulk_h - 0.08, panel, bevel=0.005,
                       seg=1)
            b.span(ba, bb, d0, d1 + 0.02, z0 + bulk_h, z0 + bulk_h + 0.05, frame, bevel=0)
            n = max(1, int(round((bb - ba) / mull)))
            for k in range(1, n):
                xx = ba + (bb - ba) * k / n
                b.span(xx - 0.03, xx + 0.03, d0, d1, z0 + bulk_h + 0.05, zs, frame, bevel=0)
            b.pane(ba + fw, bb - fw, z0 + bulk_h + 0.05, zt - 0.045, ym, GLASS)
        else:
            nl = 2 if kind == "door2" else 1
            lw = (bb - ba - 2 * fw) / nl
            for i in range(nl):
                la = ba + fw + i * lw + 0.004
                lb = la + lw - 0.008
                zt2 = zt - 0.045
                st = 0.085
                for (x0_, x1_) in ((la, la + st), (lb - st, lb)):
                    b.span(x0_, x1_, d0 + 0.012, d1 - 0.012, z0 + 0.01, zt2, leaf, bevel=0.008, seg=1)
                b.span(la, lb, d0 + 0.012, d1 - 0.012, zt2 - 0.1, zt2, leaf, bevel=0.008, seg=1)
                b.span(la, lb, d0 + 0.012, d1 - 0.012, z0 + 0.01, z0 + 0.28, kick or leaf, bevel=0.008, seg=1)
                b.pane(la + st, lb - st, z0 + 0.28, zt2 - 0.1, ym, GLASS)
                # pull handle: tall bar on the meeting stile
                hx = lb - 0.13 if (i == 0) else la + 0.13
                if nl == 1:
                    hx = lb - 0.13
                b.cyl(0.02, 0.7, (hx, d1 + 0.06, z0 + 0.75), handle, n=8, bevel=0.006, seg=1)
                for zz in (z0 + 0.8, z0 + 1.38):
                    b.box((0.03, 0.06, 0.03), (hx, d1 + 0.03, zz), handle, bevel=0)
    if lettering:
        F.text(b, lettering, 0.12, 0.0, letter_mat, at=((a0 + a1) / 2, ym + 0.004, zt - 0.32), font=F.FONT_SERIF)
    if interior:
        interior(b, a0, a1, z0, -rd, op.opts.get("deep", 2.5), z1 - z0)


# --------------------------------------------------------------------------- #
# Interiors (frame space: x along, the room spans y0 .. y0 - depth, floor at z0)
# --------------------------------------------------------------------------- #

def checker_floor(b, a0, a1, y0, y1, z, mats=("marble_black", "marble_white"), tile=0.5, border=None):
    xs = int(math.ceil((a1 - a0) / tile))
    ys = int(math.ceil((y0 - y1) / tile))
    for i in range(xs):
        for j in range(ys):
            x0, x1 = a0 + i * tile, min(a1, a0 + (i + 1) * tile)
            yy1, yy0 = y0 - j * tile, max(y1, y0 - (j + 1) * tile)
            m = mats[(i + j) % 2]
            if border and (j == 0 or i == 0 or i == xs - 1 or j == ys - 1):
                m = border
            b.decal(b.poly([(x0, yy0), (x1, yy0), (x1, yy1), (x0, yy1)], m, z=z + 0.003))


def downlights(b, a0, a1, y0, depth, z, n=None, mat="neon_white"):
    n = n or max(1, int((a1 - a0) / 1.4))
    for i in range(n):
        x = a0 + (a1 - a0) * (i + 0.5) / n
        for yy in (y0 - depth * 0.3, y0 - depth * 0.72):
            b.cyl(0.08, 0.012, (x, yy, z - 0.012), mat, n=8, bevel=0)


def chandelier(b, x, y, z, r=0.42, tiers=2, mat="gold_bright"):
    b.cyl(0.006, 0.5, (x, y, z - 0.5), mat, n=4, bevel=0)
    for t in range(tiers):
        rr = r * (1.0 - 0.38 * t)
        zz = z - 0.75 + t * 0.22
        b.ring(rr - 0.025, rr, -0.012, 0.012, (x, y, zz), mat, n=14)
        nb = max(5, int(rr * 18))
        for k in range(nb):
            ang = 2 * math.pi * k / nb
            p = (x + math.cos(ang) * rr, y + math.sin(ang) * rr, zz + 0.07)
            b.octa(p, 0.04, "neon_bulb")
            b.octa((p[0], p[1], zz - 0.08), 0.022, GLASS)
    b.ellipsoid(0.08, (x, y, z - 0.92), mat, n=8, rings=5, scale=(1, 1, 1.4))


def pendant(b, x, y, z, drop=0.6, shade="metal_black", bulb="neon_bulb"):
    b.cyl(0.006, drop, (x, y, z - drop), "rubber_black", n=4, bevel=0)
    b.lathe([(0.03, 0.0), (0.16, -0.16), (0.17, -0.19), (0.0, -0.19)], (x, y, z - drop), shade, n=10,
            close_bottom=False)
    b.octa((x, y, z - drop - 0.16), 0.055, bulb)


def garment(b, x, y, z, mat, w=0.42, h=0.9, kind="dress", rot=0.0):
    """A hanging garment seen side-on along a rail running in X: a thin soft slab."""
    with b.at((x, y, z), rz=rot):
        if kind == "dress":
            b.box((0.05, w * 0.55, h * 0.4), (0, 0, -h * 0.2), mat, bevel=0.015, seg=1, taper=(1.0, 0.7))
            b.box((0.06, w, h * 0.6), (0, 0, -h * 0.68), mat, bevel=0.02, seg=1, taper=(1.0, 0.55))
        else:
            b.box((0.06, w, h * 0.75), (0, 0, -h * 0.38), mat, bevel=0.02, seg=1)
            b.box((0.05, w * 1.35, 0.14), (0, 0, -0.08), mat, bevel=0.02, seg=1)
        b.tube([(0, -w * 0.3, -0.03), (0, 0, 0.03), (0, w * 0.3, -0.03)], 0.006, "chrome_bright", sides=3, cap=False)


def clothes_rack(b, x0, x1, y, z, mats, seed, rail="chrome_bright", h=1.5, kind=None):
    r = rng(seed)
    for x in (x0, x1):
        b.cyl(0.18, 0.03, (x, y, z), rail, n=10, bevel=0)
        b.cyl(0.015, h, (x, y, z), rail, n=6, bevel=0)
    b.tube([(x0, y, z + h), (x1, y, z + h)], 0.014, rail, sides=6)
    n = max(3, int((x1 - x0) / 0.11))
    for k in range(n):
        x = x0 + 0.08 + (x1 - x0 - 0.16) * k / max(1, n - 1)
        garment(b, x, y, z + h, r.choice(mats), w=r.uniform(0.36, 0.46), h=r.uniform(0.75, 1.05),
                kind=kind or r.choice(("dress", "dress", "coat")), rot=r.uniform(-0.15, 0.15))


def dress_form(b, x, y, z, fabric, h=1.75, stand="gold_bright", skirt=True):
    b.cyl(0.22, 0.04, (x, y, z), stand, n=10, bevel=0)
    b.cyl(0.02, h * 0.45, (x, y, z), stand, n=6, bevel=0)
    zz = z + h * 0.42
    b.lathe([(0.0, 0.0), (0.33, 0.0), (0.27, 0.3), (0.16, 0.55), (0.2, 0.78), (0.17, 0.9), (0.0, 1.0)], (x, y, zz),
            fabric, n=10, scale_xy=(1.0, 0.75))
    if skirt:
        b.lathe([(0.0, -0.45), (0.42, -0.45), (0.3, -0.2), (0.2, 0.05), (0.0, 0.05)], (x, y, zz), fabric, n=12,
                scale_xy=(1.0, 0.8))
    b.cyl(0.035, 0.12, (x, y, zz + 1.0), stand, n=6, bevel=0)
    b.ellipsoid(0.05, (x, y, zz + 1.13), stand, n=6, rings=4)


def mirror_panel(b, x, y, z, w, h, frame="gold_bright", facing_x=False):
    if facing_x:
        b.box((0.05, w + 0.1, h + 0.1), (x, y, z), frame, bevel=0.015, seg=1)
        b.box((0.012, w, h), (x + (0.03 if x < 0 else -0.03) * 0 + 0.0, y, z), "mirror", bevel=0)
    else:
        b.box((w + 0.1, 0.05, h + 0.1), (x, y, z), frame, bevel=0.015, seg=1)
        b.box((w, 0.012, h), (x, y + 0.03, z), "mirror", bevel=0)


def handbag(b, x, y, z, mat, w=0.28):
    b.box((w, 0.12, w * 0.75), (x, y, z + w * 0.375), mat, bevel=0.03, seg=1, taper=(0.85, 1.0))
    b.tube([(x - w * 0.3, y, z + w * 0.72), (x, y, z + w * 1.05), (x + w * 0.3, y, z + w * 0.72)], 0.01, "gold_bright",
           sides=4)


def interior_boutique(fabrics=("fabric_pink", "fabric_black", "fabric_cream", "fabric_coral", "fabric_white",
                               "fabric_burgundy")):
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        checker_floor(b, a0 + 0.02, a1 - 0.02, y0, yb + 0.02, z0)
        # back wall: gold-framed mirrors between shelves with folded stacks and handbags
        nm = max(2, int(w / 2.4))
        for k in range(nm):
            x = a0 + w * (k + 0.5) / nm
            mirror_panel(b, x, yb + 0.03, z0 + 1.55, 0.9, 2.1)
            for sx in (-1, 1):
                xs = x + sx * 0.85
                if a0 + 0.4 < xs < a1 - 0.4:
                    for zz in (z0 + 0.9, z0 + 1.5, z0 + 2.1):
                        b.span(xs - 0.3, xs + 0.3, yb + 0.02, yb + 0.36, zz, zz + 0.03, "gold_bright", bevel=0)
                        b.box((0.2, 0.25, 0.18), (xs - 0.12, yb + 0.2, zz + 0.12),
                              fabrics[(k + int(zz * 10)) % len(fabrics)], bevel=0.02, seg=1)
                        handbag(b, xs + 0.14, yb + 0.2, zz + 0.03, ("leather_red", "leather_black", "leather_tan",
                                                                     "leather_cream")[(k + int(zz * 3)) % 4], w=0.18)
        # racks along both side walls, dress forms in the window zone, a centre table
        clothes_rack(b, a0 + 0.5, a0 + min(2.2, w * 0.3), y0 - depth * 0.55, z0, fabrics, "brk1", rail="gold_bright")
        clothes_rack(b, a1 - min(2.2, w * 0.3), a1 - 0.5, y0 - depth * 0.55, z0, fabrics, "brk2", rail="gold_bright")
        nd = max(2, int(w / 1.8))
        for k in range(nd):
            x = a0 + w * (k + 0.5) / nd
            if abs(x - (a0 + a1) / 2) < 1.0:
                continue
            dress_form(b, x, y0 - 0.55, z0, fabrics[k % len(fabrics)], h=1.75)
        cx = (a0 + a1) / 2
        b.lathe([(0.0, 0.0), (0.5, 0.0), (0.5, 0.06), (0.12, 0.1), (0.1, 0.72), (0.0, 0.72)], (cx, y0 - depth * 0.45, z0),
                "gold_bright", n=12)
        b.cyl(0.62, 0.05, (cx, y0 - depth * 0.45, z0 + 0.72), "marble_white", n=18, bevel=0.012, seg=1)
        for k, m in enumerate(("leather_red", "leather_black", "leather_cream")):
            ang = k * 2.1
            handbag(b, cx + math.cos(ang) * 0.3, y0 - depth * 0.45 + math.sin(ang) * 0.3, z0 + 0.77, m, w=0.24)
        b.cyl(0.32, 0.4, (cx + 1.3, y0 - depth * 0.75, z0), "fabric_pink", n=12, bevel=0.06, seg=2)
        # light
        chandelier(b, cx, y0 - depth * 0.5, z0 + h, r=0.48, tiers=2)
        for k in range(max(1, int(w / 3.2))):
            x = a0 + w * (k + 0.5) / max(1, int(w / 3.2))
            if abs(x - cx) > 1.2:
                chandelier(b, x, y0 - depth * 0.5, z0 + h, r=0.32, tiers=1)
    return fn


def interior_cafe():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        checker_floor(b, a0 + 0.02, a1 - 0.02, y0, yb + 0.02, z0, mats=("glaze_white", "glaze_mint"), tile=0.3)
        # counter: wood front, marble top, a glass pastry case, espresso machine, cups
        cy = yb + 0.95
        b.span(a0 + 0.3, a1 - 0.3, cy - 0.3, cy + 0.3, z0, z0 + 1.0, "lacquer_green", bevel=0.02, seg=1)
        for k in range(int((w - 0.6) / 0.5)):
            b.span(a0 + 0.38 + k * 0.5, a0 + 0.78 + k * 0.5, cy + 0.3, cy + 0.32, z0 + 0.15, z0 + 0.85, "wood_cherry",
                   bevel=0)
        b.span(a0 + 0.25, a1 - 0.25, cy - 0.34, cy + 0.36, z0 + 1.0, z0 + 1.05, "marble_white", bevel=0.012, seg=1)
        px0, px1 = a0 + 0.5, a0 + 0.5 + w * 0.42
        b.span(px0, px1, cy - 0.2, cy + 0.3, z0 + 1.05, z0 + 1.08, "chrome_bright", bevel=0)
        b.span(px0, px1, cy - 0.2, cy + 0.3, z0 + 1.08, z0 + 1.5, GLASS, bevel=0)
        cols = ("plastic_pink", "wood_light", "plastic_brown", "plastic_mustard", "plastic_cream", "foliage_flowerred")
        for row_, zz in enumerate((z0 + 1.1, z0 + 1.3)):
            for k in range(int((px1 - px0) / 0.16)):
                x = px0 + 0.1 + k * 0.16
                b.blob((x, cy + 0.05 - row_ * 0.08, zz + 0.04), 0.055, cols[(k + row_ * 2) % len(cols)],
                       seed=f"pas{k}{row_}", subdiv=1, amp=0.15, scale=(1.1, 1.0, 0.65))
            b.span(px0 + 0.02, px1 - 0.02, cy - 0.18, cy + 0.28, zz - 0.005, zz, GLASS, bevel=0)
        ex = a1 - 1.3
        b.span(ex - 0.35, ex + 0.35, cy - 0.15, cy + 0.25, z0 + 1.05, z0 + 1.5, "chrome_bright", bevel=0.03, seg=1)
        b.span(ex - 0.3, ex + 0.3, cy - 0.17, cy + 0.0, z0 + 1.5, z0 + 1.56, "lacquer_red", bevel=0.01, seg=1)
        for k in range(2):
            b.cyl(0.03, 0.1, (ex - 0.12 + k * 0.24, cy + 0.27, z0 + 1.2), "lacquer_black", n=6, axis="Y", bevel=0)
        for k in range(6):
            b.cyl(0.045, 0.08, (ex - 0.25 + k * 0.1, cy + 0.0, z0 + 1.56), "glaze_white", n=8, bevel=0)
        # back wall: menu boards, shelves of jars, a clock
        nb = max(2, int(w / 1.6))
        for k in range(nb):
            menu_board(b, a0 + w * (k + 0.5) / nb, z0 + 2.3, w=0.9, h=0.6, y=yb + 0.01, title=("COFFEE", "TEA",
                                                                                                 "PASTRY", "CAKE")[k % 4])
        for k in range(int((w - 0.8) / 0.25)):
            b.cyl(0.06, 0.18, (a0 + 0.5 + k * 0.25, yb + 0.15, z0 + 1.7), ("glaze_white", GLASS, "glaze_mint",
                                                                              "brick_terracotta")[k % 4], n=8, bevel=0)
        b.span(a0 + 0.3, a1 - 0.3, yb + 0.02, yb + 0.28, z0 + 1.68, z0 + 1.7, "wood_cherry", bevel=0)
        # two little tables inside the window with chairs
        for k, x in enumerate((a0 + 0.9, a0 + w * 0.55)):
            ty = y0 - 0.7
            b.cyl(0.32, 0.03, (x, ty, z0 + 0.74), "marble_white", n=14, bevel=0.008, seg=1)
            b.cyl(0.025, 0.72, (x, ty, z0), "lacquer_black", n=6, bevel=0)
            b.cyl(0.2, 0.02, (x, ty, z0), "lacquer_black", n=8, bevel=0)
            for sx in (-1, 1):
                cx = x + sx * 0.5
                b.cyl(0.18, 0.04, (cx, ty, z0 + 0.45), "wood_cherry", n=10, bevel=0.01, seg=1)
                b.cyl(0.015, 0.45, (cx, ty, z0), "lacquer_black", n=4, bevel=0)
                b.tube([(cx + sx * 0.16, ty - 0.12, z0 + 0.47), (cx + sx * 0.2, ty, z0 + 0.88),
                        (cx + sx * 0.16, ty + 0.12, z0 + 0.47)], 0.012, "lacquer_black", sides=4)
            b.cyl(0.04, 0.08, (x + 0.1, ty, z0 + 0.77), "glaze_white", n=8, bevel=0)
        for k in range(max(2, int(w / 1.3))):
            pendant(b, a0 + w * (k + 0.5) / max(2, int(w / 1.3)), y0 - depth * 0.45, z0 + h, drop=0.7,
                    shade="brass_polished")
    return fn


def interior_records():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        b.decal(b.span(a0 + 0.02, a1 - 0.02, yb + 0.02, y0, z0, z0 + 0.004, "wood_floor", bevel=0))
        b.decal(b.span(a0 + w * 0.3, a1 - w * 0.3, yb + depth * 0.25, y0 - depth * 0.25, z0 + 0.004, z0 + 0.008,
                       "fabric_rug", bevel=0))
        cols = ("plastic_red", "plastic_teal", "plastic_mustard", "plastic_pink", "plastic_navy", "plastic_black",
                "plastic_orange", "plastic_cream", "plastic_green", "plastic_blue")
        # wall of LP covers
        for row_ in range(4):
            for k in range(int((w - 0.4) / 0.36)):
                x = a0 + 0.38 + k * 0.36
                b.box((0.31, 0.02, 0.31), (x, yb + 0.03, z0 + 1.2 + row_ * 0.38), cols[(k * 3 + row_) % 10], bevel=0)
                b.cyl(0.07, 0.022, (x + 0.05, yb + 0.032, z0 + 1.2 + row_ * 0.38), cols[(k + row_ + 4) % 10], n=8,
                      axis="Y", bevel=0)
        # crate bins with records
        nbin = max(2, int(w / 1.3))
        for k in range(nbin):
            x = a0 + w * (k + 0.5) / nbin
            by = y0 - depth * 0.5
            b.span(x - 0.5, x + 0.5, by - 0.35, by + 0.35, z0, z0 + 0.75, "wood_light", bevel=0.015, seg=1)
            for i in range(12):
                yy = by - 0.3 + i * 0.05
                b.box((0.9, 0.012, 0.32), (x, yy, z0 + 0.85), cols[(i + k * 5) % 10], bevel=0, rot=(-0.25, 0, 0))
        # counter with a till and a turntable
        cx = a1 - 1.2
        b.span(cx - 0.9, cx + 0.9, yb + 0.6, yb + 1.15, z0, z0 + 1.0, "lacquer_red", bevel=0.02, seg=1)
        b.span(cx - 0.95, cx + 0.95, yb + 0.55, yb + 1.2, z0 + 1.0, z0 + 1.05, "wood_cherry", bevel=0.01, seg=1)
        b.box((0.35, 0.3, 0.2), (cx - 0.4, yb + 0.85, z0 + 1.15), "metal_dark", bevel=0.02, seg=1)
        b.box((0.45, 0.4, 0.08), (cx + 0.35, yb + 0.85, z0 + 1.09), "wood_dark", bevel=0.01, seg=1)
        b.cyl(0.15, 0.015, (cx + 0.3, yb + 0.85, z0 + 1.13), "plastic_black", n=14, bevel=0)
        # neon sign inside and pendants
        F.text(b, "VINYL", 0.36, 0.03, "neon_pink", at=(a0 + w * 0.3, yb + 0.06, z0 + 2.85), font=F.FONT_SANS)
        for k in range(max(2, int(w / 1.8))):
            pendant(b, a0 + w * (k + 0.5) / max(2, int(w / 1.8)), y0 - depth * 0.5, z0 + h, drop=0.6,
                    shade="metal_red")
    return fn


def interior_cinema_lobby():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        b.decal(b.span(a0 + 0.02, a1 - 0.02, yb + 0.02, y0, z0, z0 + 0.004, "fabric_carpetred", bevel=0))
        for k in range(int(w / 0.8)):
            b.decal(b.span(a0 + 0.2 + k * 0.8, a0 + 0.3 + k * 0.8, yb + 0.1, y0 - 0.1, z0 + 0.004, z0 + 0.007,
                           "gold_trim", bevel=0))
        # candy counter: red glaze front, glass case top with candy boxes, popcorn machine
        cy = yb + 1.0
        b.span(a0 + w * 0.15, a1 - w * 0.15, cy - 0.3, cy + 0.3, z0, z0 + 0.95, "glaze_red", bevel=0.02, seg=1)
        b.span(a0 + w * 0.15 - 0.03, a1 - w * 0.15 + 0.03, cy - 0.32, cy + 0.32, z0 + 0.95, z0 + 1.0,
               "chrome_bright", bevel=0.01, seg=1)
        b.span(a0 + w * 0.17, a1 - w * 0.17, cy - 0.25, cy + 0.25, z0 + 1.0, z0 + 1.3, GLASS, bevel=0)
        cols = ("plastic_red", "plastic_yellow", "plastic_blue", "plastic_pink", "plastic_green", "plastic_orange")
        for k in range(int((w * 0.66) / 0.18)):
            b.box((0.12, 0.08, 0.18), (a0 + w * 0.18 + 0.1 + k * 0.18, cy, z0 + 1.1), cols[k % 6], bevel=0.01, seg=1)
        px = a1 - w * 0.12
        b.span(px - 0.35, px + 0.35, cy - 0.3, cy + 0.3, z0, z0 + 0.9, "lacquer_red", bevel=0.02, seg=1)
        b.span(px - 0.33, px + 0.33, cy - 0.28, cy + 0.28, z0 + 0.9, z0 + 1.6, GLASS, bevel=0)
        b.span(px - 0.36, px + 0.36, cy - 0.31, cy + 0.31, z0 + 1.6, z0 + 1.75, "lacquer_red", bevel=0.02, seg=1)
        for k in range(14):
            b.octa((px - 0.25 + (k % 5) * 0.12, cy - 0.15 + (k // 5) * 0.12, z0 + 0.98 + (k % 3) * 0.06), 0.05,
                   "plastic_yellow")
        # posters in gold frames on the back wall, gold doors to the auditorium in the middle
        cx = (a0 + a1) / 2
        F_door_pair(b, cx, yb + 0.02, z0, 2.0, 2.6)
        for k, (title, c) in enumerate((("STARLIGHT", ("plastic_navy", "plastic_pink", "plastic_yellow")),
                                        ("STEELMAN 4", ("plastic_black", "plastic_red", "plastic_orange")),
                                        ("GLITTER", ("plastic_pink", "plastic_teal", "plastic_cream")),
                                        ("MIDNIGHT", ("plastic_blue", "plastic_mustard", "plastic_cream")))):
            x = a0 + w * (0.12 + 0.25 * k) if k < 2 else a0 + w * (0.62 + 0.25 * (k - 2))
            if abs(x - cx) < 1.4:
                continue
            poster(b, x, z0 + 1.7, 0.8, 1.2, c, title, y=yb + 0.01, lit=True)
        # velvet rope line and chandeliers
        for k in range(4):
            x = cx - 1.5 + k
            b.lathe([(0.0, 0.0), (0.14, 0.0), (0.03, 0.08), (0.025, 0.95), (0.05, 1.0), (0.0, 1.04)],
                    (x, y0 - depth * 0.4, z0), "brass_polished", n=8)
            if k < 3:
                b.tube([(x + 0.04, y0 - depth * 0.4, z0 + 0.9), (x + 0.5, y0 - depth * 0.4, z0 + 0.65),
                        (x + 0.96, y0 - depth * 0.4, z0 + 0.9)], 0.02, "fabric_burgundy", sides=5)
        chandelier(b, cx, y0 - depth * 0.5, z0 + h, r=0.55, tiers=2)
        for sx in (-1, 1):
            chandelier(b, cx + sx * w * 0.32, y0 - depth * 0.5, z0 + h, r=0.35, tiers=1)
    return fn


def F_door_pair(b, x, y, z0, w, h, mat="gold_door", glass=None):
    """Double doors on a back wall (frame space, facing +Y)."""
    b.span(x - w / 2 - 0.12, x + w / 2 + 0.12, y, y + 0.06, z0, z0 + h + 0.15, "gold_trim", bevel=0.01, seg=1)
    for sx in (-1, 1):
        b.span(x + (sx < 0) * (-w / 2) + (sx > 0) * 0.01, x + (sx < 0) * (-0.01) + (sx > 0) * (w / 2), y + 0.06,
               y + 0.1, z0, z0 + h, mat, bevel=0.01, seg=1)
        for k in range(3):
            b.span(x + sx * 0.15 if sx > 0 else x - w / 2 + 0.12, x + w / 2 - 0.12 if sx > 0 else x - 0.15, y + 0.1,
                   y + 0.115, z0 + 0.3 + k * 0.75, z0 + 0.9 + k * 0.75, "leather_red", bevel=0.01, seg=1)
        b.cyl(0.02, 0.4, (x + sx * 0.08, y + 0.14, z0 + 1.0), "brass_polished", n=6, bevel=0)


def interior_hotel_lobby():
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        checker_floor(b, a0 + 0.02, a1 - 0.02, y0, yb + 0.02, z0, mats=("marble_cream", "marble_white"), tile=0.6,
                      border="marble_black")
        cx = (a0 + a1) / 2
        # brass-fronted reception desk with a marble top and a bell
        dy = yb + 0.9
        b.span(cx - 1.6, cx + 1.6, dy - 0.3, dy + 0.3, z0, z0 + 1.05, "brass_polished", bevel=0.03, seg=1)
        for k in range(8):
            b.span(cx - 1.5 + k * 0.4, cx - 1.42 + k * 0.4, dy + 0.3, dy + 0.32, z0 + 0.1, z0 + 0.95, "wood_cherry",
                   bevel=0)
        b.span(cx - 1.7, cx + 1.7, dy - 0.35, dy + 0.38, z0 + 1.05, z0 + 1.1, "marble_black", bevel=0.01, seg=1)
        b.lathe([(0.0, 0.0), (0.07, 0.0), (0.06, 0.05), (0.0, 0.09)], (cx + 0.9, dy + 0.1, z0 + 1.1), "gold_bright", n=8)
        F.text(b, "RECEPTION", 0.14, 0.0, "metal_black", at=(cx, dy + 0.322, z0 + 0.85), font=F.FONT_SERIF)
        # key wall behind the desk, a big mirror, sofas, palms, a luggage cart
        b.span(cx - 1.4, cx + 1.4, yb + 0.02, yb + 0.06, z0 + 1.3, z0 + 2.4, "wood_cherry", bevel=0.01, seg=1)
        for i in range(8):
            for j in range(3):
                b.box((0.12, 0.03, 0.16), (cx - 1.2 + i * 0.34, yb + 0.08, z0 + 1.5 + j * 0.32), "brass_polished",
                      bevel=0)
        for sx in (-1, 1):
            sx0 = cx + sx * w * 0.32
            b.box((1.4, 0.7, 0.42), (sx0, y0 - depth * 0.45, z0 + 0.21), "leather_red", bevel=0.1, seg=2)
            b.box((1.4, 0.22, 0.45), (sx0, y0 - depth * 0.45 - 0.3, z0 + 0.6), "leather_red", bevel=0.08, seg=2)
            b.cyl(0.32, 0.36, (sx0, y0 - 0.85, z0), "marble_black", n=12, bevel=0.02, seg=1)
            b.cyl(0.04, 0.5, (sx0, y0 - 0.85, z0 + 0.36), "gold_bright", n=6, bevel=0)
            plants.puff_bush(b, (sx0, y0 - 0.85, z0 + 0.8), 0.22, 0.3, f"hlf{sx}", greens="shrub",
                             flowers="foliage_flowerwhite", n=3, flower_n=6)
            px = cx + sx * (w / 2 - 0.5)
            b.lathe([(0.0, 0.0), (0.22, 0.0), (0.28, 0.5), (0.0, 0.5)], (px, yb + 0.5, z0), "glaze_teal", n=12)
            for k in range(7):
                ang = k * 0.9
                base = Vector((px, yb + 0.5, z0 + 0.5))
                tip = base + Vector((math.cos(ang) * 0.6, math.sin(ang) * 0.6, 0.9 + 0.3 * (k % 2)))
                vs = b.sheet(lambda u, v, base=base, tip=tip, ang=ang: base.lerp(tip, v) +
                             Vector((-math.sin(ang), math.cos(ang), 0)) * (u - 0.5) * 0.3 * math.sin(math.pi * v) +
                             Vector((0, 0, -0.35 * v * v)), 2, 3, "foliage_palm")
                b.sway(vs, lambda co: 0.3)
        lx = cx + w * 0.18
        b.box((0.9, 0.5, 0.04), (lx, y0 - depth * 0.7, z0 + 0.25), "brass_polished", bevel=0.01, seg=1)
        for sx in (-1, 1):
            b.tube([(lx + sx * 0.42, y0 - depth * 0.7, z0 + 0.25), (lx + sx * 0.42, y0 - depth * 0.7, z0 + 1.6)], 0.02,
                   "brass_polished", sides=6)
        b.tube([(lx - 0.42, y0 - depth * 0.7, z0 + 1.6), (lx, y0 - depth * 0.7, z0 + 1.8),
                (lx + 0.42, y0 - depth * 0.7, z0 + 1.6)], 0.02, "brass_polished", sides=6)
        for k, m in enumerate(("leather_tan", "leather_black", "fabric_navy")):
            b.box((0.5, 0.25, 0.35), (lx - 0.2 + k * 0.2, y0 - depth * 0.7, z0 + 0.45 + k * 0.08), m, bevel=0.03, seg=1,
                  rot=(0, 0, 0.2 * k))
        chandelier(b, cx, y0 - depth * 0.5, z0 + h, r=0.7, tiers=3)
        for sx in (-1, 1):
            chandelier(b, cx + sx * w * 0.32, y0 - depth * 0.5, z0 + h, r=0.4, tiers=2)
    return fn


def interior_shelves(colours=("plastic_red", "plastic_teal", "plastic_mustard", "plastic_pink", "plastic_navy",
                              "plastic_cream"), floor=("glaze_black", "glaze_white"), fountain=False):
    def fn(b, a0, a1, z0, y0, depth, h):
        yb = y0 - depth
        w = a1 - a0
        checker_floor(b, a0 + 0.02, a1 - 0.02, y0, yb + 0.02, z0, mats=floor, tile=0.4)
        for k, zz in enumerate((z0 + 0.4, z0 + 0.9, z0 + 1.4, z0 + 1.9)):
            b.span(a0 + 0.2, a1 - 0.2, yb + 0.02, yb + 0.42, zz, zz + 0.03, "wood_light", bevel=0)
            for i in range(int((w - 0.5) / 0.22)):
                hh = 0.16 + 0.12 * ((i * 7 + k * 3) % 3) / 2
                b.box((0.17, 0.25, hh), (a0 + 0.35 + i * 0.22, yb + 0.22, zz + 0.03 + hh / 2),
                      colours[(i + k * 2) % len(colours)], bevel=0)
        if fountain:
            cy = y0 - depth * 0.55
            b.span(a0 + 0.4, a1 - 0.4, cy - 0.3, cy + 0.3, z0, z0 + 1.0, "glaze_white", bevel=0.02, seg=1)
            b.span(a0 + 0.4, a1 - 0.4, cy + 0.3, cy + 0.32, z0 + 0.05, z0 + 0.15, "chrome_bright", bevel=0)
            b.span(a0 + 0.35, a1 - 0.35, cy - 0.35, cy + 0.35, z0 + 1.0, z0 + 1.05, "glaze_red", bevel=0.01, seg=1)
            for i in range(int((w - 1.0) / 0.6)):
                x = a0 + 0.8 + i * 0.6
                b.cyl(0.025, 0.72, (x, cy + 0.6, z0), "chrome_bright", n=6, bevel=0)
                b.cyl(0.19, 0.1, (x, cy + 0.6, z0 + 0.72), "leather_red", n=12, bevel=0.03, seg=1)
                b.cyl(0.2, 0.02, (x, cy + 0.6, z0 + 0.7), "chrome_bright", n=12, bevel=0)
            for k in range(3):
                b.cyl(0.03, 0.35, (a0 + 0.8 + k * 0.3, cy - 0.15, z0 + 1.05), "chrome_bright", n=6, bevel=0)
                b.cyl(0.05, 0.12, (a0 + 0.8 + k * 0.3, cy - 0.15, z0 + 1.4), "chrome_bright", n=8, bevel=0)
        for k in range(max(1, int(w / 1.6))):
            pendant(b, a0 + w * (k + 0.5) / max(1, int(w / 1.6)), y0 - depth * 0.5, z0 + h, drop=0.5,
                    shade="glaze_white")
    return fn


# --------------------------------------------------------------------------- #
# Upper-floor windows with glass_window panes and a room behind
# --------------------------------------------------------------------------- #

def window(b, op, seed, trim, frame="lacquer_white", style=None):
    """Window: frame + mullions in the recess, a glass_window pane, a sill and a head outside, and a room
    behind (curtains or blinds, a lamp, a plant, a picture). ``style`` keys: head (flat | keystone | hood |
    arch | None), mullions (cross | transom | grid | vertical), surround, shutters (material), flowers,
    bloom, ac, wall (material for drip stains), awning (materials), life (0..1 random), lite."""
    r = rng(seed)
    st = dict(op.opts)
    if style:
        st.update(style)
    a0, a1, z0, z1, rd = op.a0, op.a1, op.z0, op.z1, op.depth
    w, h = a1 - a0, z1 - z0
    ac = (a0 + a1) / 2
    fd0, fd1 = -rd + 0.015, -rd + 0.08
    ym = -rd + 0.05
    fw = 0.055
    life = st.get("life", r.random())
    # (the stiles stand between the bars: overlapping, their coplanar faces' AO differed into dark squares)
    b.span(a0, a1, fd0, fd1, z0, z0 + fw, frame, bevel=0)
    b.span(a0, a1, fd0, fd1, z1 - fw, z1, frame, bevel=0)
    b.span(a0, a0 + fw, fd0, fd1, z0 + fw, z1 - fw, frame, bevel=0)
    b.span(a1 - fw, a1, fd0, fd1, z0 + fw, z1 - fw, frame, bevel=0)
    mull = st.get("mullions", "cross" if w > 1.0 else "transom")
    zt = z0 + h * 0.62
    if mull in ("cross", "vertical", "sash"):
        b.span(ac - 0.024, ac + 0.024, fd0 + 0.01, fd1 - 0.01, z0, z1 if mull != "sash" else zt, frame, bevel=0)
    if mull in ("cross", "transom", "sash"):
        b.span(a0, a1, fd0 + 0.01, fd1 - 0.01, zt - 0.025, zt + 0.025, frame, bevel=0)
    if mull == "grid":
        for k in (1, 2):
            xx = a0 + w * k / 3
            b.span(xx - 0.016, xx + 0.016, fd0 + 0.01, fd1 - 0.01, z0, z1, frame, bevel=0)
        for k in (1, 2, 3):
            zz = z0 + h * k / 4
            b.span(a0, a1, fd0 + 0.01, fd1 - 0.01, zz - 0.016, zz + 0.016, frame, bevel=0)
    b.pane(a0 + fw, a1 - fw, z0 + fw, z1 - fw, ym, "glass_window")
    # sill and head outside
    if st.get("sill", True):
        b.span(a0 - 0.1, a1 + 0.1, -0.06, 0.11, z0 - 0.1, z0 + 0.005, trim, bevel=0.025, seg=1)
        b.span(a0 - 0.06, a1 + 0.06, -0.02, 0.06, z0 - 0.16, z0 - 0.1, trim, bevel=0.01, seg=1)
    head = st.get("head", "flat")
    if head == "flat":
        b.span(a0 - 0.12, a1 + 0.12, -0.04, 0.07, z1, z1 + 0.16, trim, bevel=0.02, seg=1)
    elif head == "keystone":
        b.span(a0 - 0.1, a1 + 0.1, -0.03, 0.05, z1, z1 + 0.13, trim, bevel=0.015, seg=1)
        b.box((0.2, 0.09, 0.28), (ac, 0.0, z1 + 0.11), trim, bevel=0.02, seg=1, taper=(1.35, 1.0))
    elif head == "hood":
        b.span(a0 - 0.16, a1 + 0.16, -0.04, 0.17, z1 + 0.05, z1 + 0.15, trim, bevel=0.03, seg=1)
        for sx in (a0 - 0.1, a1 + 0.1):
            b.box((0.06, 0.14, 0.18), (sx, 0.06, z1 - 0.03), trim, bevel=0)
    elif head == "arch":
        pts = [(ac + math.cos(math.pi * k / 10) * (w / 2 + 0.12), z1 - 0.02 + math.sin(math.pi * k / 10) * 0.32)
               for k in range(11)]
        b.tube([(x, 0.03, z) for x, z in pts], 0.05, trim, sides=6)
    if st.get("surround"):
        t = 0.09
        b.span(a0 - t, a0, -0.02, 0.035, z0, z1, trim, bevel=0.012, seg=1)
        b.span(a1, a1 + t, -0.02, 0.035, z0, z1, trim, bevel=0.012, seg=1)
    # the room behind
    room_d = op.opts.get("deep", 0.0)
    cz = -rd - 0.06
    if st.get("curtains", life < 0.5):
        cm = st.get("curtain_mat", r.choice(("fabric_curtain", "fabric_curtain", "fabric_curtainred",
                                              "fabric_curtainblue", "fabric_white", "fabric_pink")))
        cw = w * r.uniform(0.22, 0.32)
        for sx, xa in ((1, a0 + fw), (-1, a1 - fw)):
            xb = xa + sx * cw
            b.sheet(lambda u, v, xa=xa, xb=xb: Vector((xa + (xb - xa) * u, cz + 0.025 * math.sin(u * 14.0),
                                                       z0 + 0.02 + (h - 0.06) * v)), 6, 1, cm)
        b.span(a0, a1, cz - 0.02, cz + 0.01, z1 - 0.08, z1 - 0.05, "brass_aged", bevel=0)
    elif st.get("blind", life < 0.72):
        bh = (h - 2 * fw) * r.uniform(0.3, 0.65)
        n = max(2, int(bh / 0.09))
        for k in range(n):
            b.span(a0 + fw, a1 - fw, cz - 0.004, cz + 0.004, z1 - fw - bh + k * bh / n, z1 - fw - bh + k * bh / n + 0.07,
                   "fabric_blind", bevel=0)
    if room_d > 0.3 and not st.get("lite"):
        if life > 0.35:
            # a table lamp (glows) on a little table beside the window
            lx = a0 + w * r.choice((0.25, 0.75))
            ly = -rd - room_d * 0.55
            b.cyl(0.18, 0.04, (lx, ly, z0 - 0.15), "wood_cherry", n=8, bevel=0)
            b.cyl(0.03, 0.4, (lx, ly, z0 - 0.15 + 0.04), "brass_aged", n=5, bevel=0)
            b.lathe([(0.09, 0.0), (0.16, -0.22), (0.0, -0.22)], (lx, ly, z0 + 0.5), "neon_bulb", n=8,
                    close_top=True, close_bottom=False)
        if 0.2 < life < 0.6:
            b.box((0.5, 0.03, 0.4), (ac + r.uniform(-0.2, 0.2), -rd - room_d + 0.03, z0 + h * 0.62),
                  r.choice(("plastic_mustard", "plastic_teal", "plastic_pink")), bevel=0.01, seg=1)
        if life > 0.75:
            plants.puff_bush(b, (a1 - fw - 0.2, -rd - 0.25, z0 - 0.05), 0.2, 0.45, f"{seed}rp", greens="shrub", n=3)
    # life outside
    if st.get("flowers", 0.8 < life < 0.95):
        flower_box(b, a0, a1, z0, seed, st.get("bloom"), st.get("box_mat"))
    if st.get("ac", life >= 0.95 and w < 1.7):
        ac_window_unit(b, ac + r.uniform(-0.15, 0.15) * (w - 0.6), z0 + 0.05, w=min(0.62, w * 0.55),
                       wall=st.get("wall", "stucco_cream"), seed=seed)
    if st.get("shutters"):
        sm = st["shutters"]
        sw = w * 0.5
        for sx in (-1, 1):
            xc = (a0 - sw / 2 - 0.06) if sx < 0 else (a1 + sw / 2 + 0.06)
            b.box((sw, 0.04, h + 0.04), (xc, 0.03, (z0 + z1) / 2), sm, bevel=0.012, seg=1)
            for k in range(int(h / 0.14)):
                b.box((sw - 0.08, 0.02, 0.03), (xc, 0.06, z0 + 0.12 + k * 0.14), sm, bevel=0, rot=(0.5, 0, 0))
    if st.get("awning"):
        F.awning(b, a0 - 0.1, a1 + 0.1, z1 + 0.32, 0.62, 0.45, st["awning"], f"{seed}aw", valance=0.17, scallop=0.22,
                 arms=False, stripe_w=0.24)
    if st.get("wall") and life < 0.15:
        stain(b, a0 + w * r.uniform(0.3, 0.7), z0 - 0.16, 0.3, r.uniform(0.6, 1.4), st["wall"], grime=0.6)


def flower_box(b, a0, a1, z0, seed, bloom=None, box_mat=None):
    r = rng(seed + "fbx")
    w = a1 - a0
    ac = (a0 + a1) / 2
    fb = box_mat or r.choice(("wood_planter", "lacquer_green", "brick_terracotta", "lacquer_white"))
    b.span(a0 + 0.02, a1 - 0.02, 0.1, 0.36, z0 - 0.36, z0 - 0.1, fb, bevel=0.02, seg=1)
    b.span(a0 + 0.06, a1 - 0.06, 0.13, 0.33, z0 - 0.105, z0 - 0.095, "soil_pot", bevel=0)
    vs = b.blob((ac, 0.24, z0 - 0.06), 0.17, "foliage_shrub", seed=f"{seed}fb", subdiv=1, amp=0.3, freq=3.0,
                scale=((w - 0.1) / 0.34, 0.85, 0.75))
    b.sway(vs, lambda co: 0.3)
    bloom = bloom or r.choice(("foliage_flowerred", "foliage_bougpink", "foliage_floweryellow", "foliage_flowerwhite",
                               "foliage_bougainvillea"))
    n = max(4, int(w / 0.14))
    for k in range(n):
        xx = a0 + 0.08 + (w - 0.16) * (k + r.uniform(0.1, 0.9)) / n
        vs = b.blob((xx, 0.24 + r.uniform(-0.09, 0.09), z0 + 0.02 + r.uniform(-0.04, 0.05)), r.uniform(0.045, 0.07),
                    bloom, seed=f"{seed}fl{k}", subdiv=0, amp=0.25)
        b.sway(vs, lambda co: 0.5)
    # trailing ivy over the front
    for k in range(max(2, int(w / 0.35))):
        xx = a0 + 0.1 + (w - 0.2) * k / max(1, int(w / 0.35) - 1)
        pts = [(xx, 0.37, z0 - 0.12), (xx + 0.03, 0.4, z0 - 0.35), (xx - 0.02, 0.39, z0 - 0.5 - 0.1 * (k % 2))]
        for p in pts[1:]:
            b.card(p, (0.09, 0.07), "foliage_ivy", (0.3, 0.0, k * 0.7))


# --------------------------------------------------------------------------- #
# Balconies with plants, chairs and laundry
# --------------------------------------------------------------------------- #

def bistro_chair(b, x, y, z, rot=0.0, mat="lacquer_black"):
    with b.at((x, y, z), rz=rot):
        b.cyl(0.18, 0.03, (0, 0, 0.45), mat, n=10, bevel=0)
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.cyl(0.012, 0.45, (sx * 0.12, sy * 0.12, 0), mat, n=4, bevel=0)
        b.tube([(-0.15, -0.12, 0.47), (-0.16, -0.17, 0.85), (0.16, -0.17, 0.85), (0.15, -0.12, 0.47)], 0.012, mat,
               sides=4)


def laundry_line(b, p0, p1, seed, n=None):
    r = rng(seed)
    p0, p1 = Vector(p0), Vector(p1)
    L = (p1 - p0).length
    sag = 0.12
    pts = [p0.lerp(p1, t / 8) - Vector((0, 0, sag * 4 * (t / 8) * (1 - t / 8))) for t in range(9)]
    b.tube([tuple(p) for p in pts], 0.004, "fabric_white", sides=3, cap=False)
    n = n or max(2, int(L / 0.45))
    d = (p1 - p0).normalized()
    side = Vector((-d.y, d.x, 0))
    for k in range(n):
        t = (k + 0.6) / (n + 0.2)
        c = p0.lerp(p1, t) - Vector((0, 0, sag * 4 * t * (1 - t)))
        kind = r.random()
        wv = r.uniform(0.28, 0.42)
        hv = r.uniform(0.35, 0.6) if kind > 0.3 else 0.3
        mat = r.choice(("fabric_white", "fabric_sky", "fabric_pink", "fabric_mustard", "fabric_red", "fabric_mint",
                        "fabric_navy"))

        def cloth(u, v, c=c, wv=wv, hv=hv):
            p = c + d * (u - 0.5) * wv - Vector((0, 0, hv * v))
            return p + side * 0.03 * math.sin(u * 5 + v * 2)
        vs = b.sheet(cloth, 2, 2, mat)
        b.sway(vs, lambda co: 0.8)


def balcony(b, a, z, w, depth, slab="stucco_trimwhite", rail="lacquer_black", seed="b", plants_mat=None, chairs=0,
            laundry=False, style="bars"):
    """Balcony slab with a rounded edge, brackets, railing, potted plants, chairs and maybe a washing line."""
    r = rng(seed)
    b.box((w, depth + 0.05, 0.16), (a, depth / 2 - 0.025, z - 0.08), slab, bevel=0.05, seg=2)
    for sx in (-1, 1):
        b.box((0.12, 0.25, 0.2), (a + sx * (w / 2 - 0.25), 0.1, z - 0.24), slab, bevel=0.03, seg=1, taper=(1, 0.4))
    hr = 1.0
    zt = z + hr
    yr = depth - 0.06
    path = [(a - w / 2 + 0.06, 0.0, zt), (a - w / 2 + 0.06, yr, zt), (a + w / 2 - 0.06, yr, zt),
            (a + w / 2 - 0.06, 0.0, zt)]
    b.tube(path, 0.025, rail, sides=5)
    b.tube([(p[0], p[1], z + 0.12) for p in path], 0.016, rail, sides=4)
    n = int((w - 0.12) / 0.16)
    for k in range(n + 1):
        xx = a - w / 2 + 0.06 + (w - 0.12) * k / n
        b.cyl(0.012, hr, (xx, yr, z), rail, n=4, bevel=0, cap=False)
    for sx in (-1, 1):
        for k in range(1, int(yr / 0.16) + 1):
            b.cyl(0.012, hr, (a + sx * (w / 2 - 0.06), yr - k * 0.16, z), rail, n=4, bevel=0, cap=False)
    # plants in terracotta pots, some trailing over the rail
    npots = r.randint(1, 3)
    for k in range(npots):
        px = a + (-w / 2 + 0.3 + (w - 0.6) * (k / max(1, npots - 1) if npots > 1 else 0.5))
        py = yr - 0.22
        b.cyl(0.14, 0.28, (px, py, z), r.choice(("brick_terracotta", "glaze_teal", "glaze_white")), n=10, r2=0.17,
              bevel=0.015, seg=1)
        plants.puff_bush(b, (px, py, z + 0.26), 0.22, 0.38, f"{seed}p{k}", greens="shrub",
                         flowers=plants_mat if r.random() < 0.7 else None, n=3, flower_n=5)
    for k in range(chairs):
        bistro_chair(b, a - w / 2 + 0.45 + k * 0.55, yr * 0.45, z, rot=r.uniform(-0.4, 0.4))
    if laundry:
        laundry_line(b, (a - w / 2 + 0.1, 0.25, z + 1.65), (a + w / 2 - 0.1, yr - 0.1, z + 1.55), seed + "l")


# --------------------------------------------------------------------------- #
# Bougainvillea from bract cards
# --------------------------------------------------------------------------- #

BRACTS = ("foliage_bougainvillea", "foliage_bougainvillea", "foliage_bougpink")


def boug_cluster(b, c, rad, seed, density=1.0, leafy=0.24):
    """One clump: a magenta core (bracts cover the plant in bloom) with a few leaves showing, wrapped in many
    bract cards facing outward with soft normals so the clump shades like a soft papery ball."""
    r = rng(seed)
    c = Vector(c)
    core_mat = "foliage_bougainvillea" if r.random() < 0.7 else "foliage_bougleaf"
    core = b.blob(tuple(c), rad * 0.62, core_mat, seed=f"{seed}c", subdiv=1, amp=0.32, freq=3.0,
                  scale=(1.15, 0.8, 1.0))
    b.soft_normals(core, c)
    b.sway(core, lambda co: 0.5)
    n = int(38 * density * (rad / 0.25) ** 2) + 8
    for i in range(n):
        u = r.uniform(-0.85, 1.0)
        th = r.uniform(0, 2 * math.pi)
        s = math.sqrt(max(0.0, 1 - u * u))
        d = Vector((s * math.cos(th) * 1.15, s * math.sin(th) * 0.8, u))
        p = c + d * rad * r.uniform(0.7, 1.02)
        if r.random() < leafy:
            m, size = "foliage_bougleaf", (r.uniform(0.08, 0.11), r.uniform(0.05, 0.07))
        else:
            m, size = r.choice(BRACTS), (r.uniform(0.1, 0.15),) * 2
        nrm = (d.normalized() + Vector((r.uniform(-0.5, 0.5), r.uniform(-0.5, 0.5), r.uniform(-0.3, 0.6)))).normalized()
        vs = b.card_n(tuple(p), size, m, nrm, spin=r.uniform(0, math.pi))
        b.soft_normals(vs, c)
        b.sway(vs, lambda co: 0.75)


def bougainvillea(b, a0, a1, z_top, z_bot, seed, y=0.08, density=1.0, spill=0.0):
    """Draping bougainvillea in frame space: a leafy backing mat against the wall, a full top mass along the
    support, and lobes of overlapping magenta clumps that spill down, longer toward the middle of the run."""
    r = rng(seed)
    w = a1 - a0
    hgt = z_top - z_bot
    # leafy backing so the drape reads as one plant, not beads
    n_back = max(2, int(w / 0.6))
    for i in range(n_back):
        x = a0 + w * (i + 0.5) / n_back
        L = hgt * r.uniform(0.35, 0.7)
        c = Vector((x, y + 0.08, z_top - L * 0.45))
        vs = b.blob(tuple(c), 0.4, "foliage_bougleaf", seed=f"{seed}bk{i}", subdiv=2, amp=0.22, freq=2.5,
                    scale=(w / n_back / 0.7, 0.35, L / 0.8))
        b.soft_normals(vs, c - Vector((0, 0.3, 0)))
        b.sway(vs, lambda co: 0.4)
    n_top = max(2, int(w / 0.42))
    for i in range(n_top):
        x = a0 + w * (i + r.uniform(0.25, 0.75)) / n_top
        rad = r.uniform(0.3, 0.4)
        boug_cluster(b, (x, y + rad * 0.65 + spill, z_top - r.uniform(0.0, 0.12)), rad, f"{seed}t{i}", density)
    n_lobes = max(1, int(round(w / 0.55 * density)))
    for k in range(n_lobes):
        x = a0 + w * (k + r.uniform(0.3, 0.7)) / n_lobes
        mid = 1.0 - abs((x - a0) / w - 0.5) * 1.2
        L = hgt * r.uniform(0.45, 1.0) * (0.55 + 0.45 * mid)
        n = max(1, int(L / 0.3))
        for j in range(1, n + 1):
            t = j / n
            rad = (0.34 - 0.14 * t) * r.uniform(0.9, 1.15)
            c = (x + math.sin(t * 2.2 + k) * 0.1, y + rad * 0.65 + spill * (1 - t) + 0.05 * math.sin(math.pi * t),
                 z_top - 0.05 - t * L)
            boug_cluster(b, c, rad, f"{seed}l{k}_{j}", density)
        b.tube([(x, y + 0.02, z_top), (x + 0.05, y + 0.06, z_top - L * 0.6)], 0.014, "bark_brown", sides=4)


# --------------------------------------------------------------------------- #
# Party walls and backs
# --------------------------------------------------------------------------- #

def ghost_sign(b, a, z, w, h, words, seed, base="paint_ghost", ink="paint_ghostred", band="paint_ghostblue"):
    """Faded painted advertisement on a brick or stucco wall (frame space)."""
    b.box((w, 0.008, h), (a, 0.004, z), base, bevel=0, sub=(1.0, 0, 1.0))
    b.box((w, 0.01, h * 0.16), (a, 0.006, z + h * 0.36), band, bevel=0)
    lines = words.split("\n")
    for i, line in enumerate(lines):
        F.text(b, line, h * (0.26 if i == 0 else 0.13), 0.0, ink, at=(a, 0.011, z + h * 0.08 - i * h * 0.3),
               font=F.FONT_SERIF if i == 0 else F.FONT_SANS)


def brick_patch(b, a, z, w, h, seed):
    """Stucco fallen away: an exposed brick panel with a ragged outline and mortar courses."""
    r = rng(seed)
    pts = []
    for k in range(14):
        ang = 2 * math.pi * k / 14
        rr = r.uniform(0.75, 1.05)
        pts.append((a + math.cos(ang) * w / 2 * rr, z + math.sin(ang) * h / 2 * rr))
    vs = b.ext(pts, -0.004, 0.006, "brick_old", axis="Y", bevel=0)
    for k in range(int(h / 0.075)):
        zz = z - h / 2 + 0.04 + k * 0.075
        b.box((w * 0.82 * math.sqrt(max(0.05, 1 - ((zz - z) / (h / 2)) ** 2)), 0.004, 0.008), (a, 0.008, zz),
              "concrete_grey", bevel=0)


def party_wall(b, face, W, D, H, wall, seed, ghost=None, neighbour=7.5):
    """Life on an exposed side wall: an old painted sign high up, exposed brick, vents, conduit, stains."""
    r = rng(seed)
    L = D
    with F.face_frame(b, face, W, D):
        if ghost and H > neighbour + 2.5:
            gh = min(H - neighbour - 1.0, 3.2)
            ghost_sign(b, r.uniform(-0.8, 0.8), neighbour + 0.6 + gh / 2, L * 0.62, gh, ghost, seed + "g")
        for k in range(r.randint(1, 2)):
            brick_patch(b, r.uniform(-L / 2 + 1.5, L / 2 - 1.5), r.uniform(1.5, max(2.0, H - 2.0)),
                        r.uniform(0.5, 1.1), r.uniform(0.35, 0.6), f"{seed}bp{k}")
        for k in range(r.randint(1, 2)):
            vx, vz = r.uniform(-L / 2 + 1, L / 2 - 1), r.uniform(2.5, max(3.0, H - 1.5))
            b.box((0.4, 0.06, 0.3), (vx, 0.03, vz), "metal_galvdark", bevel=0.01, seg=1)
            for i in range(4):
                b.box((0.34, 0.02, 0.025), (vx, 0.065, vz - 0.1 + i * 0.065), "metal_galv", bevel=0, rot=(0.5, 0, 0))
            stain(b, vx, vz - 0.16, 0.3, 1.0, wall, grime=0.7)
        cx = r.uniform(-L / 2 + 1, L / 2 - 1)
        b.tube([(cx, 0.04, 0.6), (cx, 0.04, H - 0.4), (cx + 0.6, 0.04, H - 0.2)], 0.025, "metal_galvdark", sides=5)
        for k in range(r.randint(2, 4)):
            stain(b, r.uniform(-L / 2 + 0.6, L / 2 - 0.6), H - 0.1, r.uniform(0.3, 0.6), r.uniform(1.5, 3.5), wall,
                  grime=0.55)


def back_details(b, W, H, wall, seed, ac_units=(), vents=2, roll_door=None, lights=()):
    """Extra life on the back wall (frame: back face): window ACs with drips, vents, a roll-up door, lamps."""
    r = rng(seed)
    with F.face_frame(b, "back", W, D=12.0):
        for (a, z) in ac_units:
            ac_window_unit(b, a, z, wall=wall, seed=f"{seed}ac{a}")
        for k in range(vents):
            vx, vz = r.uniform(-W / 2 + 0.8, W / 2 - 0.8), r.uniform(2.6, max(3.0, H - 1.2))
            b.box((0.3, 0.08, 0.3), (vx, 0.04, vz), "metal_galv", bevel=0.01, seg=1)
            b.cyl(0.1, 0.12, (vx, 0.06, vz), "metal_galvdark", n=8, axis="Y", bevel=0)
            stain(b, vx, vz - 0.16, 0.25, 0.9, wall, grime=0.6)
        if roll_door:
            a, w = roll_door
            b.span(a - w / 2, a + w / 2, -0.02, 0.04, 0.0, 2.8, "metal_galv", bevel=0.01, seg=1)
            for k in range(14):
                b.span(a - w / 2 + 0.02, a + w / 2 - 0.02, 0.04, 0.05, 0.1 + k * 0.19, 0.12 + k * 0.19,
                       "metal_galvdark", bevel=0)
            b.span(a - w / 2 - 0.1, a + w / 2 + 0.1, -0.02, 0.25, 2.8, 3.1, "metal_galvdark", bevel=0.02, seg=1)
            b.decal(b.span(a - w / 2 - 0.4, a + w / 2 + 0.4, 0.02, 1.2, 0.002, 0.008, "concrete_grey", bevel=0))
        for (a, z) in lights:
            sconce(b, a, z, mat="metal_black", style="globe")


def hanging_sign(b, a, z, words, board="lacquer_cream", letters="lacquer_green", bracket="metal_black", w=0.8,
                 h=0.5, out=0.95, shape="oval", y=0.0, font=F.FONT_SERIF, lamp=False):
    """Projecting shop sign on a scrolled iron bracket, lettered on both faces (frame space)."""
    b.box((0.08, 0.06, 0.5), (a, y + 0.03, z + 0.2), bracket, bevel=0.01, seg=1)
    b.tube([(a, y + 0.04, z + 0.42), (a, y + out + 0.1, z + 0.42)], 0.018, bracket, sides=5)
    pts = []
    for i in range(16):
        t = i / 15
        ang = t * 1.6 * math.pi
        rr = 0.14 * (1 - 0.6 * t)
        pts.append((a, y + 0.1 + t * out * 0.6 + math.sin(ang) * rr * 0.4, z + 0.28 - (1 - math.cos(ang)) * rr * 0.6))
    b.tube(pts, 0.011, bracket, sides=4)
    yc = y + 0.1 + out / 2
    for sx in (-0.25, 0.25):
        b.tube([(a, yc + sx * out * 0.7, z + 0.42), (a, yc + sx * out * 0.7, z + 0.26)], 0.006, bracket, sides=3)
    with b.at((a, yc, z), rz=math.pi / 2):
        if shape == "oval":
            prof = [(math.cos(2 * math.pi * k / 20) * w / 2, math.sin(2 * math.pi * k / 20) * h / 2) for k in range(20)]
            b.ext(prof, -0.025, 0.025, board, axis="Y", bevel=0.01, seg=1)
            rim = [(x * 1.06, z_ * 1.08) for x, z_ in prof]
            b.ext(rim, -0.018, 0.018, "gold_trim", axis="Y", bevel=0.005, seg=1)
        else:
            b.box((w, 0.05, h), (0, 0, 0), board, bevel=0.015, seg=1)
            b.box((w + 0.06, 0.036, h + 0.06), (0, 0, 0), "gold_trim", bevel=0.01, seg=1)
        for s_ in (1, -1):
            with b.at((0, 0, 0), rz=0 if s_ > 0 else math.pi):
                F.text(b, words, h * 0.34, 0.0, letters, at=(0, 0.027, -h * 0.05), font=font)
    if lamp:
        sconce(b, a, z + 0.75, style="globe", mat="brass_polished", y=y)
