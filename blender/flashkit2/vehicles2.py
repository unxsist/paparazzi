"""Avenue traffic: a city bus and a taco truck (docs/art/ASSET_SPEC.md "Vehicles").

As vehicles.py: nose +Y, origin at the ground centre, wheels as child objects wheel_fl / wheel_fr / wheel_rl /
wheel_rr with their origins at the hubs (they spin about local X); facing +Y the left is -X. Traffic drives on
the right, so the kerb side is +X: the bus doors and the taco truck's serving hatch open on +X.

Bodies are built from side profiles (wheel arches cut into the outline) extruded across the width, so the
arches are real openings with dark liners; windows are ``glass_car`` panes in front of a modelled interior.
Painted ads and lettering use avenue.Art (flat, layered a few millimetres apart).
"""

import math

import bmesh
from mathutils import Matrix, Vector

from .core import _m, rng
from . import roofs as R
from .vehicles import loft, plate
from .avenue import Art, BLACK, BLACK_IT, BOLD, aim, face

_m("carpaint_marigold", "#f3a51c", 0.3)
_m("carpaint_tacomagenta", "#d6367c", 0.3)
_m("fabric_busseat", "#3c5da6", 0.9, double=True)
_m("plastic_meatpastor", "#c4532a", 0.6)
_m("plastic_tortilla", "#f0d9a0", 0.7)


# --------------------------------------------------------------------------- #
# Shared pieces
# --------------------------------------------------------------------------- #

def arch_outline(yc, r, hub, z0, n=12):
    """(y, z) points of a wheel-arch opening from its rear foot over the top to its front foot. Arches whose
    body bottom sits below the hub get short vertical sides (no undercut)."""
    if z0 >= hub:
        a0 = math.asin(min(1.0, (z0 - hub) / r))
        return [(yc + r * math.cos(a), hub + r * math.sin(a))
                for a in ((math.pi - a0) + (2 * a0 - math.pi) * k / n for k in range(n + 1))]
    arc = [(yc + r * math.cos(a), hub + r * math.sin(a)) for a in (math.pi - math.pi * k / n for k in range(n + 1))]
    return [(yc - r - 0.012, z0)] + arc + [(yc + r + 0.012, z0)]


def slab(b, x0, x1, y0, y1, z0, z1, mat, arches=(), r=0.6, hub=0.5, step=0.4, nz=3, top=None, bevel=0.06, seg=2):
    """A body block x0..x1, y0..y1, z0..z1 with wheel arches cut up into its bottom (hubs at y in ``arches``),
    lofted along Y from rectangular sections so its sides are clean quad strips (no long ear-clipped slivers
    for the shading and the baked masks to streak along). ``top`` = [(y, z), ...] breakpoints of a varying top."""
    bot = [(y0, z0)]
    for yc in sorted(arches):
        ol = arch_outline(yc, r, hub, z0)
        if ol[0][0] > y0 + 0.02 and ol[-1][0] < y1 - 0.02:
            bot += ol
    bot.append((y1, z0))
    pts = []
    for (ya, za), (yb, zb_) in zip(bot, bot[1:]):
        pts.append((ya, za))
        if abs(za - z0) < 1e-6 and abs(zb_ - z0) < 1e-6 and yb - ya > step:
            n = int(math.ceil((yb - ya) / step))
            pts += [(ya + (yb - ya) * k / n, z0) for k in range(1, n)]
    pts.append(bot[-1])
    if top:
        for yt, _ in top:
            if y0 < yt < y1 and all(abs(yt - p[0]) > 0.01 for p in pts):
                pts.append((yt, z0))
        pts.sort(key=lambda p: p[0])

    def ztop(y):
        if not top:
            return z1
        for (ya, za), (yb, zb_) in zip(top, top[1:]):
            if ya - 1e-6 <= y <= yb + 1e-6:
                return za + (zb_ - za) * (y - ya) / max(1e-6, yb - ya)
        return top[0][1] if y < top[0][0] else top[-1][1]

    bm = b.bm
    rings = []
    for y, zl in pts:
        zt = ztop(y)
        sec = [(x0, zl), (x1, zl)] + [(x1, zl + (zt - zl) * k / nz) for k in range(1, nz)] + [(x1, zt), (x0, zt)] + \
              [(x0, zl + (zt - zl) * k / nz) for k in range(nz - 1, 0, -1)]
        rings.append([bm.verts.new((x, y, z)) for x, z in sec])
    m = len(rings[0])
    for ra_, rb_ in zip(rings, rings[1:]):
        for k in range(m):
            bm.faces.new((ra_[k], ra_[(k + 1) % m], rb_[(k + 1) % m], rb_[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    vs = [v for rg in rings for v in rg]
    bmesh.ops.recalc_face_normals(bm, faces=list({f for v in vs for f in v.link_faces}))
    return b._finish(vs, mat, bevel, seg)


def arch_well(b, yc, r_arch, hub_z, z0, x_in, x_out, liner="rubber_dark", lip="rubber_black"):
    """Wheel-well dressing for one side: the dark arch roof from x_in to x_out, the inner wall at x_in (facing
    the wheel) and a rubber lip round the opening at x_out."""
    s = 1 if x_out > x_in else -1
    ol = arch_outline(yc, r_arch - 0.004, hub_z, z0)
    bm = b.bm
    A = [bm.verts.new((x_in, y, z)) for y, z in ol]
    B = [bm.verts.new((x_out, y, z)) for y, z in ol]
    for k in range(len(ol) - 1):
        f = bm.faces.new((A[k], A[k + 1], B[k + 1], B[k]))
        f.normal_update()
        mid = (A[k].co + B[k + 1].co) / 2
        if f.normal.dot(Vector((0, yc, hub_z)) - Vector((0, mid.y, mid.z))) < 0:
            f.normal_flip()
    b._finish(A + B, liner, smooth=True)
    face(b, [(x_in, y, z) for y, z in arch_outline(yc, r_arch - 0.01, hub_z, z0)], liner, (s, 0, 0))
    lip_pts = [(x_out + s * 0.012, y, z) for y, z in arch_outline(yc, r_arch + 0.03, hub_z, z0)]
    b.tube(lip_pts, 0.035, lip, sides=5)


def big_wheel(b, name, x, y, r, w, side, dual=False, rim="chrome_bright"):
    """Truck/bus wheel as a child object at the hub: tyre(s) with sidewall shoulders, a deep polished rim, a
    hub with lug nuts. ``dual`` reads as twin tyres (a groove between them)."""
    wb = b.child(name, (x, y, r))
    tyres = [(-w / 4, w / 2 - 0.01), (w / 4, w / 2 - 0.01)] if dual else [(0.0, w)]
    for cx, tw in tyres:
        prof = [(r * 0.62, cx - tw / 2), (r * 0.88, cx - tw / 2), (r * 0.98, cx - tw * 0.38), (r, cx - tw * 0.18),
                (r, cx + tw * 0.18), (r * 0.98, cx + tw * 0.38), (r * 0.88, cx + tw / 2), (r * 0.62, cx + tw / 2)]
        wb.lathe(prof, (0, 0, 0), "rubber_black", n=20, rot=(0, math.pi / 2, 0), loop=True)
    o = side * (w / 2)
    rotx = (0, math.pi / 2 * side, 0)
    wb.lathe([(0.0, -w / 2 + 0.03), (r * 0.64, -w / 2 + 0.03), (r * 0.64, w / 2 - 0.03), (r * 0.6, w / 2 - 0.01),
              (r * 0.42, w / 2 - 0.05), (r * 0.2, w / 2 - 0.04), (0.0, w / 2 - 0.03)], (0, 0, 0), rim, n=16, rot=rotx)
    wb.cyl(r * 0.2, 0.09, (side * (w / 2 - 0.07), 0, 0), "metal_galv", n=10, axis="X",
           rot=(0, 0, 0) if side > 0 else (0, 0, math.pi), bevel=0.01, seg=1)
    for k in range(8):
        a = k * math.pi / 4
        wb.cyl(0.018, 0.04, (side * (w / 2 - 0.05), math.cos(a) * r * 0.3, math.sin(a) * r * 0.3), "chrome_bright", n=6,
               axis="X", rot=(0, 0, 0) if side > 0 else (0, 0, math.pi), bevel=0)
    for k in range(10):
        a = k * math.pi / 5 + 0.3
        wb.box((0.012, 0.08, 0.05), (o - side * 0.03, math.cos(a) * r * 0.5, math.sin(a) * r * 0.5), "metal_galvdark",
               bevel=0, rot=(a, 0, 0))
    return wb


def side_art(b, x, yc, zc, side):
    """An Art frame on the body side at x facing outward (side = +1: +X, -1: -X), centred at (yc, zc); u runs
    to the viewer's right."""
    return b.at((x, yc, zc), rz=-side * math.pi / 2)


# --------------------------------------------------------------------------- #
# City bus
# --------------------------------------------------------------------------- #

def seat(b, x, y, z, fabric="fabric_busseat", shell="metal_white", w=0.44):
    b.box((w, 0.44, 0.1), (x, y, z + 0.05), fabric, bevel=0.03, seg=1)
    with b.at((x, y - 0.2, z + 0.08), rx=-0.12):
        b.box((w, 0.08, 0.6), (0, 0, 0.3), shell, bevel=0.03, seg=1)
        b.box((w - 0.06, 0.03, 0.5), (0, 0.045, 0.3), fabric, bevel=0)
        b.box((w * 0.5, 0.04, 0.04), (0, -0.04, 0.6), "chrome_bright", bevel=0)


def bus_city(b):
    """A 12 m low-floor city bus of Sunset Bay Transit on route 12 SUNSET BLVD: cream with a sunset band, two
    glass doors on the kerb side (+X), a lit destination sign, seats and yellow poles inside the windows,
    a folded bike rack, big mirrors on horns, a CNG fairing, an AC pod, hatches and a roof number on top,
    and ads on the sides (STEELMAN 4 on the street side, KBAY 101.5 and SOLARA on the kerb side)."""
    b.meta["bake"] = dict(ao_dist=0.8)
    b.meta["views"] = [dict(eye=(-9.0, 14.0, 23.0), target=(0.0, 0.5, 1.4), lens=40, suffix="game"),
                       dict(eye=(-13.5, -9.0, 4.2), target=(0.0, 0.0, 1.4), lens=40, suffix="left"),
                       dict(eye=(7.0, -14.0, 4.5), target=(0.0, -2.0, 1.5), lens=40, suffix="rear")]
    paint, band, skirt = "carpaint_cream", "carpaint_orange", "carpaint_teal"
    L, hw = 12.0, 1.275
    yf, yr = L / 2, -L / 2
    zb, belt, zw, zr = 0.3, 1.12, 2.48, 2.95          # body bottom, belt line, window top, roof
    hub, ra = 0.5, 0.6
    yfa, yra = 3.5, -2.75
    xs = 0.55                                          # split between the solid left body and the kerb-side strip
    dF = (4.35, 5.62)                                  # front door (y range)
    dR = (-1.25, 0.0)                                  # rear door
    notches = (yfa, yra)

    # ---- lower body: left/centre block and the kerb-side strip between the doors
    top_front = [(yr, belt), (yf - 0.64, belt), (yf - 0.6, 0.98), (yf, 0.98)]
    slab(b, -hw, xs, yr, yf, zb, belt, paint, arches=notches, r=ra, hub=hub, top=top_front, bevel=0.07)
    for y0, y1, z1 in ((dF[1], yf, 0.98), (dR[1], dF[0], belt), (yr, dR[0], belt)):
        slab(b, xs, hw, y0, y1, zb, z1, paint, arches=notches, r=ra, hub=hub, bevel=0.07)
    for yc in notches:
        tw = 0.3 if yc > 0 else 0.48
        xi = hw - 0.02 - tw - 0.05
        for s in (-1, 1):
            arch_well(b, yc, ra, hub, zb, s * xi, s * (hw + 0.002))
    # skirt and sunset band along both sides (painted on, clear of arches and doors)
    for s in (-1, 1):
        runs = [(yr + 0.12, yra - 0.66), (yra + 0.66, yfa - 0.66), (yfa + 0.66, yf - 0.12)]
        if s > 0:
            runs = [(yr + 0.12, yra - 0.66), (yra + 0.66, dR[0] - 0.04), (dR[1] + 0.04, yfa - 0.66),
                    (yfa + 0.66, dF[0] - 0.04)]
        with side_art(b, s * (hw + 0.001), 0.0, 0.0, s):
            a = Art(b, y0=0.0, v0=0.0, step=0.004)
            for y0, y1 in runs:
                u0, u1 = sorted((s * y0, s * y1))
                a.rect(u0, u1, 0.38, 0.44, skirt, 0)
                a.rect(u0, u1, 0.97, 1.04, band, 0)
    # front fascia, bumpers, the folded bike rack
    b.span(-hw + 0.03, hw - 0.03, yf - 0.06, yf + 0.06, zb + 0.06, 1.0, paint, bevel=0.06, seg=2, sub=(0.8, 0, 0.4))
    b.span(-hw + 0.05, hw - 0.05, yf + 0.02, yf + 0.16, zb - 0.02, zb + 0.2, "rubber_black", bevel=0.05, seg=1)
    b.span(-hw + 0.05, hw - 0.05, yr - 0.16, yr - 0.02, zb - 0.02, zb + 0.22, "rubber_black", bevel=0.05, seg=1)
    with b.at((0, yf + 0.24, 0.0)):
        b.tube([(-0.62, 0.0, 0.42), (-0.62, 0.0, 1.0), (0.62, 0.0, 1.0), (0.62, 0.0, 0.42)], 0.025, "chrome_bright", sides=6)
        b.tube([(-0.62, 0.0, 0.72), (0.62, 0.0, 0.72)], 0.018, "chrome_bright", sides=5)
        for x in (-0.45, 0.45):
            b.box((0.06, 0.12, 0.06), (x, -0.08, 0.45), "plastic_black", bevel=0)
        b.box((0.3, 0.08, 0.05), (0.0, 0.03, 1.0), "plastic_yellow", bevel=0)
    # headlights, turn signals, a fleet number, the front plate
    for s in (-1, 1):
        b.box((0.42, 0.05, 0.18), (s * 0.82, yf + 0.06, 0.66), "chrome_bright", bevel=0.03, seg=1)
        b.box((0.36, 0.05, 0.13), (s * 0.82, yf + 0.075, 0.66), "neon_white", bevel=0.02, seg=1)
        b.box((0.14, 0.04, 0.08), (s * 1.08, yf + 0.07, 0.86), "neon_orange", bevel=0.01, seg=1)
        b.box((0.12, 0.04, 0.06), (s * 0.48, yf + 0.07, 0.66), "neon_orange", bevel=0.01, seg=1)
    Art(b, y0=yf + 0.062, v0=0.86, step=0.003).text("4127", 0.0, 0.0, 0.09, "plastic_navy", 0, res=1)
    plate(b, yf + 0.17, 0.42, True, text="SBT 4127")

    # ---- windshield, side windows, pillars, doors
    b.pane(-hw + 0.1, hw - 0.1, 1.0, zw - 0.02, yf - 0.02, "glass_car")
    for s in (-1, 1):
        b.cyl(0.075, zw - 0.96, (s * (hw - 0.07), yf - 0.08, 0.96), "plastic_black", n=8, bevel=0)
    b.span(-hw + 0.08, hw - 0.08, yf - 0.06, yf - 0.0, 0.96, 1.02, "plastic_black", bevel=0)
    for x0 in (-0.6, 0.55):
        b.box((0.9, 0.025, 0.02), (x0, yf + 0.0, 1.08), "plastic_black", bevel=0, rot=(0, 0.35 if x0 < 0 else -0.35, 0))
    left_posts = [yf - 0.18] + [yf - 0.18 - k * (L - 0.36) / 8 for k in range(1, 8)] + [yr + 0.18]
    right_runs = [(yr + 0.18, dR[0]), (dR[1], dF[0]), (dF[1], yf - 0.12)]
    win_z0 = belt + 0.02
    for s in (-1, 1):
        x = s * (hw - 0.012)
        with side_art(b, x, 0.0, 0.0, s):
            if s < 0:
                runs = [(yr + 0.18, yf - 0.18)]
            else:
                runs = right_runs
            for y0, y1 in runs:
                xa, xb = sorted((-s * y0, -s * y1))
                b.pane(xa, xb, win_z0, zw - 0.01, 0.0, "glass_car")
        posts = left_posts if s < 0 else [yr + 0.18, yr + 0.18 + (dR[0] - yr - 0.18) / 3, yr + 0.18 + 2 * (dR[0] - yr - 0.18) / 3,
                                          dR[0] + 0.03, dR[1] - 0.03, dR[1] + (dF[0] - dR[1]) / 3,
                                          dR[1] + 2 * (dF[0] - dR[1]) / 3, dF[0] + 0.03, dF[1] - 0.03, yf - 0.18]
        for y in posts:
            b.span(s * (hw - 0.03), s * (hw + 0.004), y - 0.06, y + 0.06, belt, zw, paint, bevel=0.015, seg=1)
        # corner posts at the rear
        b.cyl(0.08, zw - belt, (s * (hw - 0.07), yr + 0.08, belt), paint, n=8, bevel=0)
    # doors: twin glass leaves in black frames, a step well, a grey lining, yellow poles
    for (y0, y1) in (dR, dF):
        yc = (y0 + y1) / 2
        lw = (y1 - y0) / 2
        for k in (-1, 1):
            ly = yc + k * lw / 2
            with b.at((hw - 0.02, ly, 0.0), rz=-math.pi / 2):
                b.pane(-lw / 2 + 0.04, lw / 2 - 0.04, 0.42, 1.12, 0.0, "glass_car")
                b.pane(-lw / 2 + 0.04, lw / 2 - 0.04, 1.2, 2.34, 0.0, "glass_car")
                for zz in (0.36, 1.16, 2.38):
                    b.span(-lw / 2, lw / 2, -0.01, 0.02, zz - 0.04, zz + 0.04, "plastic_black", bevel=0)
                for uu in (-lw / 2 + 0.02, lw / 2 - 0.02):
                    b.span(uu - 0.025, uu + 0.025, -0.01, 0.02, 0.32, 2.42, "plastic_black", bevel=0)
                b.span(k * lw / 2 - 0.015, k * lw / 2 + 0.015, -0.005, 0.025, 0.36, 2.42, "rubber_black", bevel=0)
        b.span(xs + 0.01, hw - 0.04, y0 + 0.02, y1 - 0.02, zb, zb + 0.08, "rubber_dark", bevel=0.01, seg=1)
        b.span(hw - 0.06, hw - 0.04, y0 + 0.02, y1 - 0.02, zb + 0.08, zb + 0.1, "plastic_yellow", bevel=0)
        b.span(xs - 0.004, xs + 0.008, y0, y1, zb + 0.08, belt, "metal_white", bevel=0)
        b.span(hw - 0.08, hw - 0.0, y0 - 0.02, y1 + 0.02, zw - 0.1, zw, paint, bevel=0.01, seg=1)
        for yy in (y0 + 0.1, y1 - 0.1):
            b.cyl(0.02, zw - zb - 0.12, (xs + 0.25, yy, zb + 0.08), "plastic_yellow", n=6, bevel=0)
    with side_art(b, hw - 0.016, (dF[0] + dF[1]) / 2 + 0.3, 0.75, 1):
        a = Art(b, step=0.003)
        a.rrect(0, 0, 0.16, 0.16, 0.02, "plastic_blue", 0, n=1)
        a.disc(0.01, 0.035, 0.018, "plastic_white", 1, n=6)
        a.ring(0.0, -0.02, 0.03, 0.045, "plastic_white", 1, n=10)
    # rear: wall round the rear window, engine door with louvres, tail lights, the route number
    b.span(-hw + 0.02, hw - 0.02, yr - 0.02, yr + 0.1, belt - 0.02, 1.72, paint, bevel=0.03, seg=1, sub=(0.8, 0, 0))
    for s in (-1, 1):
        b.span(s * 1.02, s * (hw - 0.02), yr - 0.02, yr + 0.1, 1.72, zw, paint, bevel=0.02, seg=1)
    with b.at((0, yr, 0), rz=math.pi):
        b.pane(-1.02, 1.02, 1.72, zw - 0.02, 0.01, "glass_car")
    b.span(-hw + 0.05, hw - 0.05, yr - 0.0, yr + 0.17, zw - 0.04, zw + 0.1, "plastic_black", bevel=0)
    b.span(-hw + 0.06, hw - 0.06, yr - 0.07, yr + 0.02, zb + 0.18, belt - 0.06, paint, bevel=0.04, seg=1, sub=(0.8, 0, 0))
    for k in range(7):
        b.span(-0.8, 0.8, yr - 0.09, yr - 0.06, 0.62 + k * 0.055, 0.645 + k * 0.055, "plastic_black", bevel=0)
    for s in (-1, 1):
        b.span(s * (hw - 0.22), s * (hw - 0.06), yr - 0.08, yr - 0.02, 0.55, 1.05, "neon_red", bevel=0.015, seg=1)
        b.span(s * (hw - 0.22), s * (hw - 0.06), yr - 0.08, yr - 0.02, 0.47, 0.54, "neon_orange", bevel=0.01, seg=1)
        b.span(s * (hw - 0.22), s * (hw - 0.06), yr - 0.075, yr - 0.02, 0.4, 0.46, "neon_white", bevel=0.01, seg=1)
    plate(b, yr - 0.1, 0.52, False, text="SBT 4127")
    with b.at((0, yr - 0.02, 0.0), rz=math.pi):
        b.span(-0.4, 0.4, 0.0, 0.03, 2.56, 2.84, "plastic_black", bevel=0.01, seg=1)
        Art(b, y0=0.03, v0=2.7, step=0.003).text("12", 0.0, 0.0, 0.18, "neon_orange", 0, res=1)
        Art(b, y0=0.002, v0=0.0, step=0.003).text("SUNSET BAY TRANSIT", 0.0, 1.4, 0.08, "plastic_navy", 0, max_w=1.6,
                                                    font=BOLD, res=1)

    # ---- roof box, destination sign, gutters, roof gear
    b.span(-hw, hw, yr, yf, zw, zr, paint, bevel=0.16, seg=3, sub=(1.0, 1.2, 0))
    b.span(-hw + 0.05, hw - 0.05, yf - 0.17, yf - 0.0, zw - 0.04, zw + 0.1, "plastic_black", bevel=0)
    b.span(-1.08, 1.08, yf - 0.12, yf + 0.02, 2.53, 2.88, "plastic_black", bevel=0.01, seg=1)
    Art(b, y0=yf + 0.02, v0=2.705, step=0.004).text("12  SUNSET BLVD", 0.0, 0.0, 0.17, "neon_orange", 0, max_w=1.95,
                                                    res=1)
    for k in range(5):
        b.box((0.1, 0.05, 0.05), (-0.6 + k * 0.3, yf - 0.06, zr - 0.02), "neon_orange", bevel=0.01, seg=1)
    for s in (-1, 1):
        with side_art(b, s * (hw + 0.001), 0.0, 0.0, s):
            Art(b, step=0.003).text("SUNSET BAY TRANSIT", s * 2.2, 2.715, 0.11, "plastic_navy", 0, max_w=2.6, font=BOLD,
                                    res=1)
            Art(b, step=0.003).text("4127", s * 4.75, 2.715, 0.11, "plastic_navy", 0, res=1)
        b.span(s * (hw - 0.02), s * (hw + 0.012), yr + 0.3, yf - 0.3, zw - 0.02, zw + 0.02, "rubber_black", bevel=0)
    # CNG fairing
    st = [(0.35, 0.8, zr - 0.05, zr + 0.06), (0.6, 1.02, zr - 0.05, zr + 0.24), (1.2, 1.06, zr - 0.05, zr + 0.3),
          (3.7, 1.06, zr - 0.05, zr + 0.3), (4.35, 1.0, zr - 0.05, zr + 0.22), (4.6, 0.75, zr - 0.05, zr + 0.05)]
    loft(b, st, paint, n=16, p=2.6)
    for y in (1.6, 2.5, 3.4):
        b.span(-1.0, 1.0, y - 0.012, y + 0.012, zr + 0.2, zr + 0.31, "metal_galvdark", bevel=0)
    # AC pod with two fans
    with b.at((0, -3.3, zr - 0.02)):
        b.box((2.05, 2.7, 0.28), (0, 0, 0.14), "metal_white", bevel=0.08, seg=2, sub=(1.0, 1.0, 0))
        for yy in (-0.65, 0.65):
            b.ring(0.36, 0.42, 0.0, 0.05, (0, yy, 0.26), "metal_galvdark", n=16)
            b.cyl(0.36, 0.02, (0, yy, 0.27), "plastic_black", n=16, bevel=0)
            for k in range(3):
                a_ = k * 2 * math.pi / 3 + yy
                b.box((0.32, 0.1, 0.01), (math.cos(a_) * 0.16, yy + math.sin(a_) * 0.16, 0.3), "metal_galv", bevel=0,
                      rot=(0.3, 0, a_))
            b.cyl(0.05, 0.04, (0, yy, 0.29), "metal_galvdark", n=8, bevel=0)
        for s in (-1, 1):
            for k in range(6):
                b.span(s * 1.02, s * 1.035, -1.1 + k * 0.4, -0.85 + k * 0.4, 0.06, 0.22, "metal_galvdark", bevel=0)
    # hatches, roof number, an exhaust stack, antennas
    for y in (5.1, -1.3):
        b.span(-0.4, 0.4, y - 0.4, y + 0.4, zr - 0.02, zr + 0.05, "metal_white", bevel=0.02, seg=1)
        b.span(-0.36, 0.36, y - 0.36, y + 0.36, zr + 0.05, zr + 0.07, "metal_white", bevel=0.01, seg=1)
        b.box((0.16, 0.05, 0.03), (0, y - 0.25, zr + 0.08), "plastic_red", bevel=0)
    _roof_number(b, "4127", (0.0, -0.22), zr, w=1.9, h=0.5)
    b.cyl(0.07, 0.3, (-0.85, yr + 0.45, zr - 0.05), "metal_galvdark", n=8, bevel=0)
    b.cyl(0.09, 0.04, (-0.85, yr + 0.45, zr + 0.25), "plastic_black", n=8, bevel=0)
    for y in (1.3, 5.6):
        b.cyl(0.02, 0.12, (0.4, y, zr - 0.02), "plastic_black", n=5, bevel=0)
        b.box((0.08, 0.16, 0.03), (0.4, y, zr + 0.1), "plastic_black", bevel=0)
    # mirrors on horns
    for s in (-1, 1):
        pts = [(s * (hw - 0.1), yf - 0.1, zr - 0.15), (s * (hw + 0.18), yf + 0.2, zr - 0.2), (s * (hw + 0.28), yf + 0.32, zr - 0.5),
               (s * (hw + 0.28), yf + 0.3, 2.15)]
        b.tube(pts, 0.03, "plastic_black", sides=6)
        b.box((0.24, 0.08, 0.42), (s * (hw + 0.3), yf + 0.3, 1.95), "plastic_black", bevel=0.03, seg=1)
        b.box((0.2, 0.012, 0.36), (s * (hw + 0.3), yf + 0.255, 1.95), "chrome_bright", bevel=0)
    # side marker lights
    for s in (-1, 1):
        for y in (yr + 0.4, -4.3, 1.5, yf - 0.4):
            if dF[0] - 0.1 < y < dF[1] + 0.1 and s > 0:
                continue
            b.box((0.03, 0.1, 0.05), (s * (hw + 0.01), y, 0.55), "neon_orange", bevel=0)

    # ---- interior: floor, seats, poles and rails, ceiling lights, the driver's place, an inner route sign
    b.span(-hw + 0.06, xs - 0.01, yr + 0.12, yf - 0.62, belt, belt + 0.012, "rubber_dark", bevel=0)
    for y0, y1 in ((dR[1], dF[0]), (yr + 0.12, dR[0])):
        b.span(xs - 0.01, hw - 0.06, y0, y1, belt, belt + 0.012, "rubber_dark", bevel=0)
    rows = [y for y in [yf - 1.6 - k * 0.82 for k in range(12)] if y > yr + 0.7]
    for y in rows:
        for x in (-0.94, -0.48, 0.48, 0.94):
            if x > 0 and (dR[0] - 0.4 < y < dR[1] + 0.5 or y > dF[0] - 0.5):
                continue
            if abs(y - yfa) < 0.55 and x > 0:
                continue
            seat(b, x, y, belt + 0.2)
    for x in (-0.94, -0.48, 0.0, 0.48, 0.94):
        seat(b, x, yr + 0.55, belt + 0.32)
    for y in [yf - 1.2 - k * 1.64 for k in range(6)]:
        for x in (-0.25, 0.25):
            b.cyl(0.02, zw - belt - 0.02, (x, y, belt), "plastic_yellow", n=6, bevel=0)
    for x in (-0.25, 0.25):
        b.cyl(0.018, L - 1.6, (x, yr + 0.6, zw - 0.15), "plastic_yellow", n=6, axis="Y", bevel=0)
    for s in (-1, 1):
        b.span(s * 0.9, s * 1.1, yr + 0.3, yf - 0.4, zw - 0.03, zw - 0.005, "neon_white", bevel=0)
    b.span(-0.85, 0.85, yr + 0.3, yf - 0.4, zw - 0.012, zw - 0.002, "window_ceiling", bevel=0)
    # the driver: seat, wheel, dash, the farebox by the front door
    seat(b, -0.7, yf - 1.05, belt + 0.15, fabric="plastic_black", shell="plastic_black", w=0.5)
    b.span(-hw + 0.08, hw - 0.08, yf - 0.58, yf - 0.06, 0.98, 1.2, "plastic_black", bevel=0.03, seg=1)
    for k in range(3):
        b.cyl(0.04, 0.01, (-0.85 + k * 0.13, yf - 0.6, 1.16), "neon_white", n=8, axis="Y", bevel=0, rot=(0, 0, math.pi))
    with b.at((-0.7, yf - 0.68, 1.42), rx=-1.15):
        b.ring(0.2, 0.24, -0.015, 0.015, (0, 0, 0), "plastic_black", n=16)
        b.box((0.4, 0.03, 0.025), (0, 0, 0), "plastic_black", bevel=0)
    b.cyl(0.04, 0.45, (-0.7, yf - 0.6, 1.0), "plastic_black", n=6, bevel=0, rot=(-0.5, 0, 0))
    b.span(0.15, 0.42, yf - 0.95, yf - 0.65, 0.98, 1.95, "metal_galvdark", bevel=0.02, seg=1)
    b.span(0.18, 0.39, yf - 0.66, yf - 0.64, 1.5, 1.7, "neon_white", bevel=0)
    with side_art(b, hw - 0.06, dF[0] - 0.7, 2.27, 1):
        b.span(-0.45, 0.45, -0.04, 0.0, -0.1, 0.1, "plastic_black", bevel=0)
        Art(b, y0=0.0, step=0.003).text("12 SUNSET", 0.0, 0.0, 0.11, "neon_orange", 0, max_w=0.82, res=1)

    # ---- ads: STEELMAN 4 on the street side, KBAY 101.5 and SOLARA on the kerb side
    with side_art(b, -(hw + 0.002), 0.4, 0.705, -1):
        ad_steelman(Art(b, step=0.004), 4.7, 0.5)
    with side_art(b, hw + 0.002, 1.5, 0.705, 1):
        ad_radio(Art(b, step=0.004), 2.7, 0.5)
    with side_art(b, hw + 0.002, -4.55, 0.705, 1):
        ad_solara(Art(b, step=0.004), 2.3, 0.5)
    with side_art(b, -(hw + 0.002), -4.5, 0.705, -1):
        for k in range(8):
            Art(b, step=0.004).rect(-0.7 + k * 0.18, -0.6 + k * 0.18, -0.25, 0.25, "plastic_black", 0)

    # ---- wheels
    for name, sx, y in (("wheel_fl", -1, yfa), ("wheel_fr", 1, yfa), ("wheel_rl", -1, yra), ("wheel_rr", 1, yra)):
        tw = 0.3 if y > 0 else 0.48
        big_wheel(b, name, sx * (hw - 0.02 - tw / 2), y, hub, tw, sx, dual=y < 0)


def _roof_number(b, txt, at, zr, w, h):
    """Big fleet number painted on the roof (read from above, across the bus)."""
    m = Matrix(((-1, 0, 0, at[0]), (0, 0, 1, at[1]), (0, 1, 0, zr), (0, 0, 0, 1)))
    with b.at(matrix=m):
        a = Art(b, y0=0.002, step=0.003)
        a.text(txt, 0.0, 0.0, h, "plastic_navy", 0, max_w=w, res=1)


def ad_steelman(a, w, h):
    a.rect(-w / 2, w / 2, -h / 2, h / 2, "plastic_navy", 0, sub=0.6)
    a.bounds = (-w / 2, w / 2, -h / 2, h / 2)
    a.burst(w / 2 - 0.7, 0.0, 3.0, 16, "plastic_blue", 1, frac=0.5)
    a.disc(w / 2 - 0.7, 0.0, 0.34, "carpaint_orange", 2, n=20, clip=True)
    a.disc(w / 2 - 0.7, 0.0, 0.24, "plastic_yellow", 3, n=18)
    a.disc(w / 2 - 0.7, -0.02, 0.17, "plastic_white", 4, n=16)
    a.poly([(w / 2 - 0.84, 0.0), (w / 2 - 0.56, 0.0), (w / 2 - 0.58, 0.05), (w / 2 - 0.82, 0.05)], "plastic_navy", 5)
    a.text("STEELMAN 4", -0.55, 0.06, 0.24, "plastic_white", 3, max_w=2.9, shadow=("plastic_red", 0.025, -0.025),
           res=1)
    a.text("RETIREMENT PLAN  ·  PREMIERE FRIDAY", -0.55, -0.18, 0.07, "plastic_yellow", 2, max_w=2.9, font=BOLD,
           res=1)


def ad_radio(a, w, h):
    a.rect(-w / 2, w / 2, -h / 2, h / 2, "plastic_blue", 0, sub=0.6)
    a.rect(-w / 2, w / 2, -h / 2, -h / 2 + 0.1, "carpaint_orange", 1)
    for k in range(3):
        a.ring(-w / 2 + 0.35, 0.03, 0.05 + k * 0.06, 0.075 + k * 0.06, "plastic_yellow", 1, n=16)
    a.disc(-w / 2 + 0.35, 0.03, 0.035, "plastic_yellow", 1, n=10)
    a.text("KBAY 101.5", 0.25, 0.07, 0.2, "plastic_white", 1, max_w=1.7, res=1)
    a.text("THE HITS OF THE BAY", 0.25, -0.13, 0.06, "plastic_yellow", 1, max_w=1.6, font=BOLD, res=1)


def ad_solara(a, w, h):
    a.rect(-w / 2, w / 2, 0.0, h / 2, "carpaint_orange", 0, sub=0.6)
    a.rect(-w / 2, w / 2, -h / 2, 0.0, "carpaint_teal", 0, sub=0.6)
    a.disc(-w / 2 + 0.45, 0.0, 0.26, "plastic_yellow", 1, n=18, a0=0.0, a1=math.pi)
    a.rrect(w / 2 - 0.3, 0.0, 0.2, 0.46, 0.06, "plastic_white", 1)
    a.rect(w / 2 - 0.4, w / 2 - 0.2, -0.08, 0.08, "plastic_red", 2)
    a.text("SOLARA", 0.0, 0.08, 0.17, "plastic_white", 2, max_w=1.3, shadow=("plastic_red", 0.02, -0.02), res=1)
    a.text("STAY GOLDEN.", 0.0, -0.14, 0.07, "plastic_white", 2, max_w=1.2, font=BLACK_IT, res=1)


# --------------------------------------------------------------------------- #
# Taco truck
# --------------------------------------------------------------------------- #

def flap_frame(hinge, theta, centre=(0.0, 0.0)):
    """The open hatch flap: local +X runs out from the hinge (tilted up by theta), +Y along the truck, +Z is the
    flap's painted face (up). ``centre`` = (x, y) offset in that frame."""
    m = Matrix.Translation(Vector(hinge)) @ Matrix.Rotation(-theta, 4, "Y")
    return m @ Matrix.Translation(Vector((centre[0], centre[1], 0.0)))


# an Art frame lying on the flap's face: u along the truck (+Y), v toward the hinge (-X), facing +Z
FLAP_ART = Matrix(((0, 0, -1, 0), (-1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


def taco_icon(a, cu, cv, s, lay):
    """A painted taco seen side-on: the folded shell, the filling heaped out of it (meat, frilly lettuce,
    tomato, cheese), a lime wedge leaning on it."""
    a.disc(cu, cv, 0.52 * s, "plastic_meatpastor", lay, n=16, a0=0.0, a1=math.pi, sy=0.42)
    for k in range(7):
        a.disc(cu - 0.42 * s + k * 0.14 * s, cv + 0.12 * s + 0.05 * s * (k % 2), 0.1 * s, "plastic_green", lay + 1,
               n=8)
    for k in range(3):
        a.disc(cu - 0.25 * s + k * 0.25 * s, cv + 0.2 * s, 0.065 * s, "plastic_red", lay + 2, n=8)
        a.rect(cu - 0.18 * s + k * 0.2 * s, cu - 0.12 * s + k * 0.2 * s, cv + 0.06 * s, cv + 0.26 * s,
               "plastic_adfireyellow", lay + 2)
    a.disc(cu, cv + 0.02 * s, 0.56 * s, "plastic_adfireyellow", lay + 3, n=18, a0=math.pi, a1=2 * math.pi, sy=0.95)
    a.disc(cu, cv - 0.02 * s, 0.44 * s, "plastic_meatpastor", lay + 4, n=16, a0=math.pi + 0.15, a1=2 * math.pi - 0.15,
           sy=0.9)



def truck_tacos(b):
    """TACOS LA ESTRELLA: a marigold-and-magenta step-van taco truck. On the kerb side (+X) the serving hatch is
    propped open as an awning (its top painted with the name and rimmed with marquee bulbs, papel picado
    fluttering from its edge), a steel counter with salsas, limes and a tip jar, a lit kitchen with a griddle
    and an al pastor trompo, a menu board; a big painted name and taco on the street side; a turbine vent and
    an AC on the roof; propane tanks and a ladder at the back."""
    b.meta["bake"] = dict(ao_dist=0.7)
    b.meta["views"] = [dict(eye=(7.5, 9.5, 17.5), target=(0.4, -0.3, 1.3), lens=40, suffix="game"),
                       dict(eye=(-10.5, -5.5, 3.2), target=(0.0, 0.0, 1.4), lens=40, suffix="left"),
                       dict(eye=(5.5, -11.0, 3.6), target=(0.0, -1.0, 1.5), lens=40, suffix="rear"),
                       dict(eye=(5.2, 1.4, 2.0), target=(1.0, -1.0, 1.7), lens=32, suffix="hatch")]
    r = rng("tacotruck")
    body, accent, roof = "carpaint_marigold", "carpaint_tacomagenta", "carpaint_white"
    galv = "metal_galv"
    hw = 1.15
    yf, yr = 3.25, -3.25
    zb, zbox = 0.62, 2.86
    hub, ra = 0.42, 0.52
    yfa, yra = 2.05, -1.55
    xs = 0.35
    w0, w1 = -2.45, 0.55
    h0, h1 = 1.32, 2.3
    ycab, ycf = 1.25, 2.72
    th = math.radians(14)

    # ---- the box: solid left part, the kerb-side strip round the hatch opening, a white roof cap
    slab(b, -hw, xs, yr, ycab, zb, zbox, body, arches=(yra,), r=ra, hub=hub, nz=5, bevel=0.06)
    slab(b, xs, hw, yr, ycab, zb, h0, body, arches=(yra,), r=ra, hub=hub, nz=2, bevel=0.05)
    b.span(xs, hw, yr, ycab, h1, zbox, body, bevel=0.05, seg=2, sub=(0, 1.1, 0))
    b.span(xs, hw, yr, w0, h0 - 0.02, h1 + 0.02, body, bevel=0.04, seg=1)
    b.span(xs, hw, w1, ycab, h0 - 0.02, h1 + 0.02, body, bevel=0.04, seg=1)
    b.span(-hw - 0.025, hw + 0.025, yr - 0.025, ycf + 0.04, zbox - 0.03, zbox + 0.07, roof, bevel=0.035, seg=2,
           sub=(1.0, 1.1, 0))
    for k in range(1, 7):
        y = yr + k * (ycf - yr) / 7
        b.span(-hw + 0.06, hw - 0.06, y - 0.014, y + 0.014, zbox + 0.065, zbox + 0.082, roof, bevel=0)
    for sx in (-1, 1):
        b.span(sx * (hw + 0.005), sx * (hw + 0.035), yr, ycf, zbox + 0.03, zbox + 0.06, "metal_galv", bevel=0)
    # ---- the cab: lower body over the front wheels, the rounded nose, windshield, door windows, the brow
    slab(b, -hw, hw, ycab - 0.02, ycf, zb, 1.45, body, arches=(yfa,), r=ra, hub=hub, step=0.3, nz=3, bevel=0.07)
    b.span(-hw + 0.05, hw - 0.05, ycf - 0.1, yf - 0.05, zb + 0.02, 1.3, body, bevel=0.17, seg=3, sub=(0.8, 0, 0))
    b.span(-hw, hw, ycab - 0.02, ycf + 0.04, h1, zbox, body, bevel=0.08, seg=2)
    for k, x0 in enumerate((-hw + 0.08, 0.03)):
        b.pane(x0, x0 + hw - 0.11, 1.47, h1 - 0.02, ycf + 0.0, "glass_car")
    b.span(-0.03, 0.03, ycf - 0.03, ycf + 0.03, 1.45, h1, "metal_black", bevel=0)
    for sx in (-1, 1):
        b.cyl(0.06, h1 - 1.45, (sx * (hw - 0.06), ycf - 0.04, 1.45), body, n=8, bevel=0)
        with side_art(b, sx * (hw - 0.01), 0.0, 0.0, sx):
            xa, xb = sorted((-sx * (ycab + 0.14), -sx * (ycf - 0.12)))
            b.pane(xa, xb, 1.5, h1 - 0.05, 0.0, "glass_car")
        b.span(sx * (hw - 0.03), sx * (hw + 0.005), ycab - 0.02, ycab + 0.12, 1.45, h1, body, bevel=0.01, seg=1)
        b.span(sx * (hw - 0.03), sx * (hw + 0.008), ycab + 0.1, ycab + 0.13, 0.7, 1.43, "metal_black", bevel=0)
        b.box((0.03, 0.14, 0.03), (sx * (hw + 0.012), ycab + 0.4, 1.3), "chrome_bright", bevel=0)
        b.span(sx * (hw - 0.03), sx * (hw + 0.008), ycf - 0.14, ycf - 0.11, 0.72, 1.43, "metal_black", bevel=0)
        b.span(sx * (hw - 0.03), sx * (hw + 0.008), ycab + 0.1, ycf - 0.11, 0.7, 0.73, "metal_black", bevel=0)
        # big mirrors on arms
        b.tube([(sx * (hw - 0.02), ycf - 0.15, 1.95), (sx * (hw + 0.2), ycf - 0.05, 1.98), (sx * (hw + 0.24), ycf, 1.9)],
               0.018, "chrome_bright", sides=5)
        b.box((0.1, 0.05, 0.3), (sx * (hw + 0.25), ycf + 0.0, 1.75), "metal_black", bevel=0.02, seg=1)
        b.box((0.08, 0.01, 0.26), (sx * (hw + 0.25), ycf - 0.028, 1.75), "chrome_bright", bevel=0)
    for k in range(3):
        b.box((0.1, 0.05, 0.05), (-0.5 + k * 0.5, ycf + 0.06, zbox + 0.0), "neon_orange", bevel=0.01, seg=1)
    with b.at((0.0, ycf + 0.04, 0.0)):
        b.span(-0.6, 0.6, 0.0, 0.03, 2.42, 2.74, "metal_black", bevel=0.01, seg=1)
        Art(b, y0=0.03, v0=2.58, step=0.003).text("TACOS", 0.0, 0.0, 0.2, "neon_orange", 0, max_w=1.0, res=1)
    for x0 in (-0.55, 0.5):
        b.box((0.7, 0.02, 0.015), (x0, ycf + 0.02, 1.52), "metal_black", bevel=0, rot=(0, 0.3 if x0 < 0 else -0.3, 0))
    # grille, round headlights, chrome bumper, plates
    b.span(-0.55, 0.55, yf - 0.08, yf - 0.02, 0.72, 1.15, "chrome_bright", bevel=0.03, seg=1)
    for k in range(5):
        b.span(-0.5, 0.5, yf - 0.03, yf - 0.01, 0.76 + k * 0.08, 0.79 + k * 0.08, "metal_black", bevel=0)
    for sx in (-1, 1):
        b.ring(0.11, 0.14, -0.025, 0.025, (sx * 0.8, yf - 0.06, 1.0), "chrome_bright", n=16, rot=(-math.pi / 2, 0, 0))
        b.cyl(0.115, 0.04, (sx * 0.8, yf - 0.09, 1.0), "neon_white", n=16, axis="Y", bevel=0.01, seg=1)
        b.box((0.12, 0.04, 0.07), (sx * 0.8, yf - 0.06, 0.78), "neon_orange", bevel=0.01, seg=1)
    b.span(-hw + 0.02, hw - 0.02, yf - 0.06, yf + 0.1, 0.5, 0.68, "chrome_bright", bevel=0.05, seg=2)
    plate(b, yf + 0.12, 0.6, True, text="ESTRELLA")
    # ---- cab interior: seats, wheel, dash, fuzzy dice
    b.span(-hw + 0.06, hw - 0.06, ycab + 0.05, ycf - 0.05, 1.45, 1.47, "rubber_dark", bevel=0)
    for x in (-0.55, 0.55):
        b.box((0.55, 0.5, 0.14), (x, ycab + 0.55, 1.6), "plastic_black", bevel=0.04, seg=1)
        with b.at((x, ycab + 0.3, 1.62), rx=-0.15):
            b.box((0.55, 0.12, 0.62), (0, 0, 0.31), "plastic_black", bevel=0.04, seg=1)
    b.span(-hw + 0.08, hw - 0.08, ycf - 0.3, ycf - 0.04, 1.45, 1.66, "plastic_black", bevel=0.03, seg=1)
    with b.at((-0.55, ycf - 0.42, 1.85), rx=-1.0):
        b.ring(0.17, 0.2, -0.014, 0.014, (0, 0, 0), "plastic_black", n=14)
        b.box((0.34, 0.03, 0.025), (0, 0, 0), "plastic_black", bevel=0)
    b.cyl(0.035, 0.35, (-0.55, ycf - 0.3, 1.5), "plastic_black", n=6, bevel=0, rot=(-0.6, 0, 0))
    b.tube([(0.1, ycf - 0.08, h1 - 0.02), (0.1, ycf - 0.1, 2.0)], 0.004, "plastic_white", sides=3)
    for k, dz in enumerate((0.0, -0.07)):
        b.box((0.06, 0.06, 0.06), (0.1 + (k - 0.5) * 0.07, ycf - 0.1, 1.97 + dz), "fabric_pink", bevel=0.015, seg=1,
              rot=(0.3, 0.4 * k, 0.5))
    b.span(-hw + 0.06, hw - 0.06, ycab, ycab + 0.015, 1.45, h1, "metal_galv", bevel=0)

    # ---- the kitchen behind the hatch: steel linings, a lit ceiling, a griddle, the trompo, shelves, tickets
    b.span(xs - 0.004, xs + 0.012, w0, w1, h0, h1, galv, bevel=0)
    b.span(xs, hw - 0.02, w0 - 0.004, w0 + 0.012, h0, h1, galv, bevel=0)
    b.span(xs, hw - 0.02, w1 - 0.012, w1 + 0.004, h0, h1, galv, bevel=0)
    b.span(xs, hw - 0.02, w0, w1, h1 - 0.012, h1 + 0.004, "window_ceiling", bevel=0)
    b.span(0.62, 0.86, w0 + 0.1, w1 - 0.1, h1 - 0.03, h1 - 0.012, "neon_white", bevel=0)
    b.span(xs, hw + 0.01, w0, w1, h0 - 0.004, h0 + 0.022, galv, bevel=0.008, seg=1)
    with b.at((0.0, 0.0, h0 + 0.022)):
        b.span(0.37, 0.8, -1.75, -0.35, 0.0, 0.09, "metal_galvdark", bevel=0.01, seg=1)
        b.span(0.39, 0.78, -1.72, -0.38, 0.09, 0.105, "metal_black", bevel=0)
        b.span(0.37, 0.4, -1.75, -0.35, 0.09, 0.2, galv, bevel=0)
        for k in range(4):
            b.cyl(0.085, 0.006, (0.5 + (k % 2) * 0.18, -1.55 + k * 0.28, 0.106), "plastic_tortilla", n=10, bevel=0)
        for k in range(3):
            vs = b.blob((0.6, -0.65 - k * 0.2, 0.13), 0.07, "plastic_meatpastor", seed=f"tm{k}", subdiv=1, amp=0.3,
                        scale=(1.0, 1.2, 0.45))
        b.blob((0.48, -0.42, 0.125), 0.05, "plastic_white", seed="onion", subdiv=1, amp=0.3, scale=(1, 1.3, 0.4))
        # the trompo: a spit of al pastor with a pineapple on top, its burner behind it
        tx, ty = 0.62, -2.15
        b.span(0.37, 0.45, ty - 0.18, ty + 0.18, 0.0, 0.62, "metal_black", bevel=0.01, seg=1)
        b.span(0.45, 0.46, ty - 0.14, ty + 0.14, 0.1, 0.55, "neon_orange", bevel=0)
        b.cyl(0.012, 0.8, (tx, ty, 0.0), "chrome_bright", n=6, bevel=0)
        b.lathe([(0.0, 0.12), (0.07, 0.12), (0.1, 0.25), (0.13, 0.45), (0.12, 0.55), (0.0, 0.58)], (tx, ty, 0.0),
                "plastic_meatpastor", n=10)
        b.ellipsoid(0.06, (tx, ty, 0.66), "plastic_adfireyellow", n=8, rings=5, scale=(1, 1, 1.3))
        for k in range(4):
            b.box((0.025, 0.012, 0.1), (tx + math.cos(k * 1.57) * 0.02, ty + math.sin(k * 1.57) * 0.02, 0.76), "plastic_green",
                  bevel=0, rot=(0, 0.35, k * 1.57))
        b.cyl(0.11, 0.18, (0.62, 0.25, 0.0), galv, n=10, bevel=0.01, seg=1)
        b.cyl(0.1, 0.01, (0.62, 0.25, 0.16), "plastic_meatpastor", n=10, bevel=0)
    b.span(xs, xs + 0.24, w0 + 0.08, w1 - 0.08, 1.93, 1.95, galv, bevel=0)
    for k in range(9):
        y = w0 + 0.25 + k * 0.3
        m = ("plastic_red", "plastic_meatpastor", "plastic_green", "plastic_red", "plastic_white")[k % 5]
        b.cyl(0.04, 0.12 + 0.03 * (k % 2), (xs + 0.12, y, 1.95), m, n=6, bevel=0)
    for k in range(3):
        b.box((0.2, 0.2, 0.08), (xs + 0.13, w1 - 0.3, 1.99 + k * 0.08), "plastic_white", bevel=0.01, seg=1)
    b.span(xs, xs + 0.03, w0 + 0.15, w1 - 0.15, h1 - 0.1, h1 - 0.08, "chrome_bright", bevel=0)
    for k in range(7):
        b.box((0.004, 0.08, 0.11), (xs + 0.035, w0 + 0.4 + k * 0.36 + r.uniform(-0.05, 0.05), h1 - 0.15), "paint_white",
              bevel=0, rot=(r.uniform(-0.1, 0.1), 0, 0))
    for k in range(4):
        y = -0.1 - k * 0.12
        b.cyl(0.006, 0.22, (xs + 0.06, y, 1.68), "metal_galv", n=4, bevel=0)
        b.ellipsoid(0.035, (xs + 0.06, y, 1.67), "metal_galv", n=6, rings=3, scale=(1, 1, 0.5))

    # ---- the hatch flap propped open as an awning, painted on top, bulbs round its rim, papel picado at its edge
    hinge = (hw + 0.012, (w0 + w1) / 2, h1 + 0.02)
    fl_w, fl_l = 1.1, (w1 - w0) + 0.24
    with b.at(matrix=flap_frame(hinge, th)):
        b.span(0.0, fl_w, -fl_l / 2, fl_l / 2, -0.05, 0.0, body, bevel=0.02, seg=1, sub=(0.6, 1.0, 0))
        b.span(0.03, fl_w - 0.03, -fl_l / 2 + 0.03, fl_l / 2 - 0.03, -0.068, -0.056, galv, bevel=0)
        b.cyl(0.02, fl_l, (0.0, -fl_l / 2, -0.02), "metal_galv", n=6, axis="Y", bevel=0)
        with b.at((fl_w / 2, 0.0, 0.0), matrix=FLAP_ART):
            a = Art(b, y0=0.0, step=0.004)
            a.rect(-fl_l / 2 + 0.04, fl_l / 2 - 0.04, -fl_w / 2 + 0.04, -fl_w / 2 + 0.16, accent, 0)
            a.rect(-fl_l / 2 + 0.04, fl_l / 2 - 0.04, fl_w / 2 - 0.12, fl_w / 2 - 0.05, accent, 0)
            a.text("TACOS", -0.15, 0.27, 0.16, "plastic_adteal", 1, max_w=1.2)
            a.text("LA ESTRELLA", -0.15, 0.0, 0.3, accent, 2, max_w=2.3, font=BLACK_IT, shadow=("plastic_white", 0.03, -0.03))
            for su in (-1.45, 1.2):
                a.star(su, 0.04, 0.24, 0.1, 5, "plastic_adfireyellow", 1)
                a.star(su, 0.04, 0.14, 0.06, 5, "plastic_white", 2)
            a.text("AL PASTOR · ASADA · POLLO · VEGGIE", -0.1, -0.38, 0.06, "plastic_white", 1, max_w=2.4, font=BOLD,
                   res=1)
        n = 15
        for k in range(n + 1):
            yy = -fl_l / 2 + 0.06 + (fl_l - 0.12) * k / n
            b.octa((fl_w - 0.04, yy, 0.03), 0.03, "neon_bulb")
        for k in range(1, 4):
            for yy in (-fl_l / 2 + 0.05, fl_l / 2 - 0.05):
                b.octa((fl_w * k / 4, yy, 0.03), 0.03, "neon_bulb")
    # papel picado hanging from the edge (world space under the rim)
    edge_x = hinge[0] + math.cos(th) * (fl_w - 0.01)
    edge_z = hinge[2] + math.sin(th) * (fl_w - 0.01) - 0.05
    cols = ("fabric_pink", "fabric_yellow", "fabric_teal")
    nf = 13
    b.tube([(edge_x + 0.01, hinge[1] - fl_l / 2 + 0.05, edge_z), (edge_x + 0.01, hinge[1] + fl_l / 2 - 0.05, edge_z)],
           0.004, "plastic_white", sides=3)
    for k in range(nf):
        yc = hinge[1] - fl_l / 2 + 0.16 + (fl_l - 0.32) * k / (nf - 1)
        zt_ = edge_z - 0.01
        pts = [(edge_x + 0.012, yc - 0.08, zt_), (edge_x + 0.012, yc + 0.08, zt_), (edge_x + 0.012, yc + 0.08, zt_ - 0.17),
               (edge_x + 0.012, yc, zt_ - 0.13), (edge_x + 0.012, yc - 0.08, zt_ - 0.17)]
        face(b, pts, cols[k % len(cols)], (1, 0, 0))
    # gas struts
    for yy in (w0 + 0.35, w1 - 0.35):
        p_body = (hw + 0.01, yy, 1.75)
        p_flap = (hinge[0] + math.cos(th) * 0.72 + math.sin(th) * 0.06, yy, hinge[2] + math.sin(th) * 0.72 - 0.07)
        b.tube([p_body, p_flap], 0.018, "chrome_bright", sides=6)
        b.box((0.03, 0.06, 0.06), (hw + 0.015, yy, 1.75), "metal_black", bevel=0)

    # ---- the counter outside the window with the salsas, limes, napkins, tip jar and bell
    with b.at((0.0, 0.0, h0 - 0.02)):
        b.span(hw, hw + 0.32, w0 + 0.05, w1 - 0.05, -0.04, 0.0, galv, bevel=0.01, seg=1)
        for yy in (w0 + 0.3, w1 - 0.3):
            b.ext([(hw, -0.04), (hw, -0.4), (hw + 0.04, -0.4), (hw + 0.28, -0.04)], yy - 0.015, yy + 0.015,
                  "metal_galvdark", axis="Y", bevel=0)
            b.span(hw - 0.02, hw + 0.005, yy - 0.04, yy + 0.04, -0.42, -0.02, "metal_galvdark", bevel=0)
        with b.at((hw, 0.0, 0.0)):
            b.box((0.12, 0.1, 0.15), (0.16, -2.1, 0.075), "chrome_bright", bevel=0.01, seg=1)
            b.box((0.005, 0.07, 0.08), (0.221, -2.1, 0.1), "paint_white", bevel=0)
            for k, m in enumerate(("plastic_red", "plastic_green", "plastic_red", "plastic_green")):
                yy = -1.85 + k * 0.08
                b.cyl(0.03, 0.15, (0.16, yy, 0.0), m, n=8, bevel=0.008, seg=1)
                b.cyl(0.012, 0.05, (0.16, yy, 0.15), "plastic_white", n=6, r2=0.002, bevel=0)
            b.lathe([(0.0, 0.0), (0.05, 0.0), (0.1, 0.05), (0.11, 0.07), (0.0, 0.03)], (0.17, -1.35, 0.0), "plastic_white",
                    n=12, close_top=False)
            for k in range(5):
                b.ellipsoid(0.03, (0.17 + math.cos(k * 1.3) * 0.045, -1.35 + math.sin(k * 1.3) * 0.045, 0.07),
                            "plastic_green", n=6, rings=3)
            for k, m in enumerate(("plastic_red", "plastic_green", "plastic_meatpastor", "plastic_white", "plastic_red")):
                b.cyl(0.03, 0.04, (0.12 + (k % 2) * 0.08, -0.95 + k * 0.08, 0.0), "plastic_white", n=7, bevel=0)
                b.cyl(0.026, 0.006, (0.12 + (k % 2) * 0.08, -0.95 + k * 0.08, 0.036), m, n=7, bevel=0)
            b.cyl(0.065, 0.16, (0.17, -0.25, 0.0), "glass_car", n=10, bevel=0)
            b.box((0.06, 0.03, 0.04), (0.17, -0.25, 0.03), "plastic_green", bevel=0, rot=(0.3, 0.2, 0.4))
            b.cyl(0.07, 0.012, (0.17, -0.25, 0.16), "metal_galvdark", n=10, bevel=0)
            b.lathe([(0.0, 0.0), (0.045, 0.0), (0.045, 0.02), (0.04, 0.05), (0.02, 0.07), (0.0, 0.075)], (0.16, 0.15, 0.0),
                    "chrome_bright", n=10)
            b.cyl(0.1, 0.06, (0.17, 0.38, 0.0), "plastic_white", n=12, bevel=0)

    # ---- menu board on the rear pillar, a painted band under the window
    with side_art(b, hw + 0.01, -2.86, 1.62, 1):
        b.span(-0.31, 0.31, -0.01, 0.03, -0.6, 0.6, "metal_black", bevel=0.01, seg=1)
        b.span(-0.28, 0.28, 0.03, 0.036, -0.57, 0.57, "metal_black", bevel=0)
        a = Art(b, y0=0.036, step=0.003)
        a.text("MENU", 0.0, 0.46, 0.09, "plastic_adfireyellow", 0, font=BLACK_IT, res=1)
        items = (("TACOS", "2.50"), ("BURRITO", "9"), ("QUESADILLA", "8"), ("TORTA", "9"), ("ELOTE", "4"),
                 ("AGUA FRESCA", "4"))
        for k, (it, pr) in enumerate(items):
            v = 0.29 - k * 0.15
            a.text(it, -0.24, v, 0.045, "plastic_white", 0, align="LEFT", max_w=0.36, font=BOLD, res=1)
            a.text(pr, 0.24, v, 0.045, "plastic_adfireyellow", 0, align="RIGHT", font=BOLD, res=1)
    with side_art(b, hw + 0.002, (w0 + w1) / 2, 0.0, 1):
        a = Art(b, step=0.004)
        a.rect(w0 - (w0 + w1) / 2, w1 - (w0 + w1) / 2, 0.78, 1.18, accent, 0)
        a.text("TACOS · BURRITOS · TORTAS · QUESADILLAS", 0.0, 0.98, 0.09, "plastic_white", 1, max_w=2.7, font=BOLD, res=1)
    # magenta skirt and a teal pinstripe along both sides, clear of the arches
    for sx in (-1, 1):
        runs = [(yr + 0.08, yra - 0.55), (yra + 0.55, yfa - 0.55), (yfa + 0.55, ycf - 0.06)]
        with side_art(b, sx * (hw + 0.001), 0.0, 0.0, sx):
            a = Art(b, step=0.004)
            for y0, y1 in runs:
                if sx > 0 and y1 > w0 and y0 < w1:
                    parts = [(y0, w0), (w1, y1)] if y0 < w0 else [(w1, y1)]
                else:
                    parts = [(y0, y1)]
                for p0, p1 in parts:
                    if p1 - p0 < 0.05:
                        continue
                    u0, u1 = sorted((sx * p0, sx * p1))
                    a.rect(u0, u1, 0.68, 0.76, accent, 0)
            u0, u1 = sorted((sx * (yr + 0.08), sx * (ycab - 0.06)))
            a.rect(u0, u1, 2.5, 2.55, "plastic_adteal", 0)

    # ---- the street side: the name big, a star, a taco
    with side_art(b, -(hw + 0.001), -1.0, 0.0, -1):
        a = Art(b, step=0.004)
        a.rect(-2.15, 2.15, 1.05, 1.45, accent, 0)
        a.text("TACOS", -0.55, 2.08, 0.42, "plastic_adteal", 1, max_w=2.4, shadow=("plastic_white", 0.03, -0.03))
        a.text("LA ESTRELLA", -0.3, 1.25, 0.3, "plastic_white", 1, max_w=3.0, font=BLACK_IT)
        a.star(-1.7, 2.1, 0.36, 0.15, 5, accent, 1)
        a.star(-1.7, 2.1, 0.24, 0.1, 5, "plastic_adfireyellow", 2)
        taco_icon(a, 1.45, 2.05, 1.2, 1)
        a.text("AL PASTOR · ASADA · POLLO · VEGGIE", -0.3, 1.66, 0.08, "plastic_adteal", 1, max_w=2.8, font=BOLD,
               res=1)

    # ---- rear: doors with windows, tail lights, a bumper step with propane tanks, the roof ladder
    with b.at((0.0, yr, 0.0), rz=math.pi):
        for sx in (-1, 1):
            b.span(sx * 0.02, sx * (hw - 0.08), 0.0, 0.03, zb + 0.1, zbox - 0.12, body, bevel=0.015, seg=1)
            b.span(sx * 0.15, sx * (hw - 0.25), 0.03, 0.035, 1.8, 2.5, "window_dim", bevel=0)
            b.box((0.03, 0.04, 0.2), (sx * 0.1, 0.05, 1.5), "chrome_bright", bevel=0)
            b.span(sx * (hw - 0.07), sx * (hw - 0.0), 0.0, 0.05, 0.85, 1.35, "neon_red", bevel=0.015, seg=1)
            b.span(sx * (hw - 0.07), sx * (hw - 0.0), 0.0, 0.05, 0.72, 0.83, "neon_orange", bevel=0.01, seg=1)
        Art(b, y0=0.035, step=0.003).text("GRACIAS!", 0.0, 1.2, 0.1, accent, 0, max_w=0.9, font=BLACK_IT, res=1)
    plate(b, yr - 0.07, 0.75, False, text="ESTRELLA")
    b.span(-hw + 0.02, hw - 0.02, yr - 0.5, yr + 0.05, 0.46, 0.52, "metal_galvdark", bevel=0.01, seg=1)
    b.span(-hw + 0.02, hw - 0.02, yr - 0.52, yr - 0.44, 0.38, 0.54, "chrome_bright", bevel=0.02, seg=1)
    for x in (-0.45, 0.45):
        b.lathe([(0.0, 0.0), (0.15, 0.0), (0.17, 0.05), (0.17, 0.72), (0.12, 0.84), (0.0, 0.87)], (x, yr - 0.24, 0.52),
                "carpaint_white", n=12)
        b.ring(0.06, 0.1, 0.84, 0.95, (x, yr - 0.24, 0.52), "metal_galvdark", n=8)
        b.cyl(0.02, 0.06, (x, yr - 0.24, 1.39), "chrome_bright", n=6, bevel=0)
    b.tube([(-0.75, yr - 0.45, 0.52), (-0.75, yr - 0.45, 1.05), (0.75, yr - 0.45, 1.05), (0.75, yr - 0.45, 0.52)], 0.018,
           "chrome_bright", sides=5)
    b.tube([(-0.2, yr - 0.24, 1.37), (-0.2, yr + 0.01, 1.45)], 0.01, "rubber_black", sides=4)
    for sx in (-0.98,):
        for dx in (-0.16, 0.16):
            b.tube([(sx + dx, yr - 0.06, 0.6), (sx + dx, yr - 0.06, zbox + 0.3), (sx + dx, yr + 0.15, zbox + 0.38)], 0.018,
                   "metal_galv", sides=5)
        for k in range(7):
            b.span(sx - 0.16, sx + 0.16, yr - 0.075, yr - 0.045, 0.9 + k * 0.3, 0.92 + k * 0.3, "metal_galv", bevel=0)
    # ---- roof: turbine vent over the griddle, an RV air conditioner, a vent hatch
    zr = zbox + 0.07
    b.box((0.56, 0.56, 0.1), (0.55, -1.05, zr + 0.05), galv, bevel=0.02, seg=1)
    b.cyl(0.16, 0.08, (0.55, -1.05, zr + 0.1), "metal_galvdark", n=10, bevel=0)
    b.lathe([(0.12, 0.0), (0.22, 0.03), (0.24, 0.1), (0.2, 0.17), (0.1, 0.21), (0.0, 0.22)], (0.55, -1.05, zr + 0.17),
            "metal_galv", n=14)
    for k in range(10):
        a_ = k * math.pi / 5
        b.box((0.012, 0.09, 0.15), (0.55 + math.cos(a_) * 0.22, -1.05 + math.sin(a_) * 0.22, zr + 0.255), "metal_galvdark",
              bevel=0, rot=(0, 0.25, a_ + 0.6))
    with b.at((-0.35, -2.25, zr)):
        b.box((0.85, 1.05, 0.08), (0, 0, 0.04), "metal_galvdark", bevel=0.01, seg=1)
        b.box((0.78, 0.98, 0.3), (0, 0, 0.2), "carpaint_white", bevel=0.09, seg=2, taper=(0.92, 0.9))
        for k in range(5):
            b.box((0.82, 0.03, 0.02), (0, -0.35 + k * 0.17, 0.24), "metal_galvdark", bevel=0)
    b.span(-0.6, -0.15, 0.1, 0.55, zr, zr + 0.12, "carpaint_white", bevel=0.03, seg=1)
    b.span(-0.56, -0.19, 0.14, 0.51, zr + 0.12, zr + 0.14, "window_dim", bevel=0)
    # ---- chassis: frame rails, fuel tank, steps
    for x in (-0.48, 0.48):
        b.span(x - 0.06, x + 0.06, yr + 0.3, yf - 0.45, 0.4, 0.6, "metal_black", bevel=0.01, seg=1)
    b.cyl(0.2, 0.9, (-0.85, -0.2, 0.42), "metal_galv", n=12, axis="Y", bevel=0.03, seg=1)
    b.span(hw - 0.35, hw - 0.02, 1.35, 1.75, 0.3, 0.36, "metal_galvdark", bevel=0.01, seg=1)

    # ---- wheels in dark wells
    for yc, tw in ((yfa, 0.26), (yra, 0.4)):
        for s in (-1, 1):
            arch_well(b, yc, ra, hub, zb, s * (hw - 0.02 - tw - 0.06), s * (hw + 0.002))
    for name, sx, y in (("wheel_fl", -1, yfa), ("wheel_fr", 1, yfa), ("wheel_rl", -1, yra), ("wheel_rr", 1, yra)):
        tw = 0.26 if y > 0 else 0.4
        big_wheel(b, name, sx * (hw - 0.02 - tw / 2), y, hub, tw, sx, dual=y < 0)


GENERATORS = {
    "bus_city": bus_city,
    "truck_tacos": truck_tacos,
}
