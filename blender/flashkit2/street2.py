"""LA street furniture that reads from the high game camera (docs/art/ASSET_SPEC.md). Metres, origin at the
ground centre, z = 0 the surface it stands on (road or sidewalk), +Y the front unless noted.

signal_mast (6k tris): a galvanised mast-arm signal. The pole stands at the origin (the street corner); the
    arm reaches 7 m out along +X over the road at about 6 m; two signal heads hang from it at x = 3.5 and
    6.5 facing +Y (toward the approaching traffic). Lamps are child meshes named ``red``, ``amber``, ``green``
    (each holds that colour's lens on both heads plus a flat lit cap on top of each of those visors, so the
    state reads from above), and ``dont_walk`` / ``walk`` on the pedestrian head, which faces +X. Only the
    lamp children carry neon_* materials.
streetlight_cobra (2.5k): a 9 m tapered steel pole, an upswept arm out along +X, a cobra head with its
    neon_bulb lens underneath.
manhole_cover (600), storm_drain (800), tree_grate (1.2k): flush castings (tops at z = 0.01) that overlay
    the road or sidewalk; their dark voids sit a few millimetres above z = 0 so nothing needs cutting.
curb_bins (3k): black, blue and green wheeled carts in a row, lids opening toward +Y (the street).
lamp_banner (1.5k): a pair of festival banners on brackets for the lamp_ornate column (origin = its axis).
parking_sign (600): a 2.6 m post with a NO PARKING and a 2 HR sign facing +Y.
"""

import math

import bmesh
from mathutils import Vector

from .core import _m, rng, rounded_rect
from . import facade as F
from .avenue import Art, BLACK, BOLD

SANS = F.FONT_SANS    # the cheapest glyphs (about 12 triangles a letter): small print on budget props

GALV = "metal_galv"
GALV_DK = "metal_galvdark"
HOUSING = "plastic_black"

_m("plastic_signalyellow", "#f9bb0f", 0.42)
_m("plastic_signgreen", "#1d6c46", 0.42)
_m("plastic_signred", "#c2161d", 0.42)
_m("rubber_void", "#121010", 0.95)
_m("metal_castiron", "#3c3835", 0.6, 0.6)
_m("metal_ironworn", "#7c766e", 0.35, 0.8)
_m("metal_cobra", "#a9afb2", 0.45, 0.4)
_m("fabric_festnavy", "#1f2b58", 0.9, double=True)
_m("fabric_festgold", "#f2b83a", 0.9, double=True)
_m("fabric_festcream", "#fcf1d8", 0.9, double=True)
for key, hexc in {"binblack": "#2c2d31", "binblacklid": "#232428", "binblue": "#2c62bb", "binbluelid": "#2f6fd0",
                  "bingreen": "#38893f", "bingreenlid": "#3f9a47"}.items():
    _m("plastic_" + key, hexc, 0.5)


def _view(target, dist, yaw_deg, pitch=62.0, lens=40, suffix="game"):
    """A preview camera like the game's: ``pitch`` degrees down, from the side ``yaw_deg`` (0 = from +Y)."""
    p, y = math.radians(pitch), math.radians(yaw_deg)
    d = Vector((math.sin(y) * math.cos(p), math.cos(y) * math.cos(p), math.sin(p)))
    eye = Vector(target) + d * dist
    return dict(eye=tuple(eye), target=tuple(target), lens=lens, suffix=suffix)


def _bump(b, pts, z0, z1, mat):
    """A raised flat-topped boss: the top polygon (x, y, CCW from above) at z1 and its walls down to z0. No
    bottom: it sits on (or in) the surface below."""
    bm = b.bm
    lo = [bm.verts.new((x, y, z0)) for x, y in pts]
    hi = [bm.verts.new((x, y, z1)) for x, y in pts]
    n = len(pts)
    top = bm.faces.new(hi)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    if n > 4:
        bmesh.ops.triangulate(bm, faces=[top], quad_method="BEAUTY", ngon_method="EAR_CLIP")
    return b._finish(lo + hi, mat, smooth=False)


def _rib(b, a, r0, r1, w, z0, z1, mat):
    """A radial rib from r0 to r1 at angle a."""
    c, s = math.cos(a), math.sin(a)
    pts = [(r0, -w / 2), (r1, -w / 2), (r1, w / 2), (r0, w / 2)]
    return _bump(b, [(x * c - y * s, x * s + y * c) for x, y in pts], z0, z1, mat)


def _band(b, r_in, r_out, z0, z1, mat, n=24):
    """A raised ring with walls and a flat top (no floor)."""
    return b.lathe([(r_in, z0), (r_in, z1), (r_out, z1), (r_out, z0)], (0, 0, 0), mat, n=n, close_top=False,
                   close_bottom=False)


def _ground_art(b, loc, reader=1):
    """Frame for Art lying flat on a horizontal surface at ``loc``: faces up; Art's u runs to the reader's right
    and v away from them, for a reader standing at +Y looking toward -Y (``reader`` 1) or at -Y (-1).
    Art at (u, v) lands at world (-u, -v) for reader 1 and (u, v) for reader -1, offset by ``loc``."""
    return b.at(loc, rx=math.pi / 2, rz=0.0 if reader > 0 else math.pi)


# --------------------------------------------------------------------------- #
# signal_mast
# --------------------------------------------------------------------------- #

POLE_H = 7.0
ARM_X0, ARM_X1 = 0.16, 7.0
ARM_Z0, ARM_RISE = 6.0, 0.3
ARM_R0, ARM_TAPER = 0.115, 0.43
HEAD_X = (3.5, 6.5)
SEC = 0.38            # one section of a head (12 inch lenses)
LENS_R = 0.15
VIS_R = 0.175         # visor radius and length
VIS_L = 0.27
FACE_Y = 0.165        # the front of the doors (lens rims)


def _pole_r(z):
    return 0.172 - 0.047 * z / POLE_H


def _arm_t(x):
    return (x - ARM_X0) / (ARM_X1 - ARM_X0)


def _arm_z(x):
    return ARM_Z0 + ARM_RISE * _arm_t(x)


def _arm_r(x):
    return ARM_R0 * (1 - ARM_TAPER * _arm_t(x))


def _head_body(b, hx, head_top):
    """Housing (three sections with doors), cap visors, the yellow backplate and the hanger to the arm."""
    zmid = head_top - 1.5 * SEC
    b.box((0.68, 0.028, 3 * SEC + 0.26), (hx, -0.05, zmid), "plastic_signalyellow", bevel=0.03, seg=2,
          sub=(0.35, 0, 0.3))
    for i in range(3):
        zc = head_top - SEC / 2 - i * SEC
        b.box((0.38, 0.26, SEC - 0.014), (hx, 0.01, zc), HOUSING, bevel=0.035)
        b.box((0.35, 0.03, SEC - 0.05), (hx, FACE_Y - 0.015, zc), HOUSING, bevel=0.022)

        def visor(u, v, zc=zc):
            a = math.radians(-30 + 240 * u)
            return Vector((hx + math.cos(a) * VIS_R, FACE_Y - 0.012 + VIS_L * v, zc + math.sin(a) * VIS_R))
        b.sheet(visor, 10, 1, HOUSING, thickness=0.012)
    # hub on top and a hanger pipe up to the clamp round the arm
    za, ra = _arm_z(hx), _arm_r(hx)
    b.cyl(0.075, 0.04, (hx, 0.01, head_top - 0.005), HOUSING, n=12, bevel=0.012, seg=1)
    b.cyl(0.032, za - head_top - 0.02, (hx, 0.01, head_top + 0.03), GALV_DK, n=8, bevel=0)
    b.box((0.13, 2 * ra + 0.05, 2 * ra + 0.05), (hx, 0.0, za), GALV_DK, bevel=0.018)
    b.box((0.16, 0.05, 0.05), (hx, 0.0, za - ra - 0.03), GALV_DK, bevel=0.01)


def _head_lamps(b, head_top):
    """The red/amber/green children: a domed lens on each head and a flat lit cap on each of its visors."""
    cx = sum(HEAD_X) / 2
    for i, (name, mat) in enumerate((("red", "neon_red"), ("amber", "neon_orange"), ("green", "neon_green"))):
        zc = head_top - SEC / 2 - i * SEC
        lamp = b.child(name, (cx, FACE_Y, zc))
        for hx in HEAD_X:
            lx = hx - cx
            lamp.lathe([(LENS_R, -0.006), (LENS_R * 0.93, 0.01), (LENS_R * 0.6, 0.023), (0.0, 0.029)], (lx, 0, 0),
                       mat, n=16, rot=(-math.pi / 2, 0, 0), close_bottom=False)
            # the lit cap: a thin shell over the top of the visor (its outer surface is at VIS_R)
            def cap(u, v, lx=lx):
                a = math.radians(48 + 84 * u)
                rr = VIS_R + 0.004
                return Vector((lx + math.cos(a) * rr, 0.02 + (VIS_L - 0.035) * v, math.sin(a) * rr))
            lamp.sheet(cap, 4, 1, mat, flip=True)


def _ped_head(b, z):
    """Pedestrian head facing +X: housing, two doors with hoods, the hand and the walking man as lamps."""
    x0 = _pole_r(z)
    b.box((0.1, 0.16, 0.5), (x0 + 0.03, 0, z), GALV_DK, bevel=0.02)
    hx = x0 + 0.08 + 0.12
    b.box((0.24, 0.42, 0.72), (hx, 0, z), HOUSING, bevel=0.035, seg=2)
    fx = hx + 0.12
    for i, (name, mat) in enumerate((("dont_walk", "neon_orange"), ("walk", "neon_white"))):
        zz = z + 0.175 - i * 0.35
        b.box((0.025, 0.37, 0.31), (fx + 0.004, 0, zz), HOUSING, bevel=0.012)
        b.box((0.17, 0.4, 0.014), (fx + 0.085, 0, zz + 0.163), HOUSING, bevel=0)
        for s in (-1, 1):
            b.ext([(fx, zz - 0.15), (fx + 0.17, zz + 0.156), (fx, zz + 0.156)], s * 0.193 - 0.006, s * 0.193 + 0.006,
                  HOUSING, axis="Y", bevel=0)
        lamp = b.child(name, (fx + 0.022, 0, zz))
        with lamp.at((0, 0, 0), scale=1.3):
            if name == "walk":
                lamp.box((0.01, 0.05, 0.1), (0, 0, 0.0), mat, bevel=0)
                lamp.ellipsoid(0.026, (0, 0, 0.085), mat, n=8, rings=5)
                for sy, a in ((-1, 0.4), (1, -0.4)):
                    lamp.box((0.01, 0.024, 0.095), (0, sy * 0.03, -0.085), mat, bevel=0, rot=(a, 0, 0))
                    lamp.box((0.01, 0.018, 0.075), (0, sy * 0.04, 0.01), mat, bevel=0, rot=(a * 1.3, 0, 0))
            else:
                lamp.box((0.01, 0.1, 0.12), (0, 0, -0.015), mat, bevel=0.006, seg=1)
                for k in range(4):
                    lamp.box((0.01, 0.019, 0.07 - abs(k - 1.5) * 0.008), (0, -0.04 + k * 0.027, 0.07), mat, bevel=0)
                lamp.box((0.01, 0.02, 0.06), (0, 0.062, 0.0), mat, bevel=0, rot=(-0.6, 0, 0))


def signal_mast(b):
    b.meta["bake"] = dict(ao_dist=0.5)
    b.meta["views"] = [_view((3.6, 0.0, 3.6), 26.0, 25, suffix="game"),
                       _view((3.6, 0.0, 3.6), 26.0, 200, suffix="game_back"),
                       _view((3.6, 0.0, 3.6), 26.0, 110, suffix="game_side"),
                       _view((5.0, 0.3, 5.2), 7.5, 20, pitch=35, lens=45, suffix="heads")]
    # concrete footing, a base cover over the anchor bolts, the tapered pole and its cap
    b.cyl(0.36, 0.05, (0, 0, 0), "concrete_grey", n=16, bevel=0.015, seg=1)
    b.lathe([(0.27, 0.05), (0.27, 0.085), (0.245, 0.105), (0.205, 0.25), (0.182, 0.34), (0.176, 0.38), (0.0, 0.38)],
            (0, 0, 0), GALV_DK, n=16, close_bottom=False)
    zs = (0.37, 0.8, 1.6, 2.5, 3.5, 4.5, 5.4, 5.75, 6.25, 6.6, POLE_H)
    b.lathe([(_pole_r(z), z) for z in zs], (0, 0, 0), GALV, n=16, close_bottom=False, close_top=False)
    rt = _pole_r(POLE_H)
    b.lathe([(rt - 0.004, POLE_H - 0.03), (rt + 0.012, POLE_H - 0.03), (rt + 0.012, POLE_H + 0.02),
             (rt * 0.7, POLE_H + 0.08), (0.0, POLE_H + 0.11)], (0, 0, 0), GALV_DK, n=16, close_bottom=False)
    b.box((0.04, 0.13, 0.24), (-_pole_r(0.7) - 0.004, 0, 0.7), GALV_DK, bevel=0.012)
    # mast arm: flange plate with bolts on the pole, a collar, the tapered arm with a slight rise, end cap
    xf = _pole_r(ARM_Z0)
    b.box((0.05, 0.38, 0.5), (xf + 0.01, 0, ARM_Z0), GALV_DK, bevel=0.015)
    for sy in (-1, 1):
        for sz in (-1, 1):
            b.cyl(0.022, 0.03, (xf + 0.035, sy * 0.14, ARM_Z0 + sz * 0.19), GALV_DK, n=6, axis="X", bevel=0)
    b.cyl(ARM_R0 + 0.022, 0.09, (xf + 0.03, 0, ARM_Z0), GALV_DK, n=14, axis="X", bevel=0.012, seg=1)
    n = 7
    b.tube([(ARM_X0 + (ARM_X1 - ARM_X0) * i / n, 0, _arm_z(ARM_X0 + (ARM_X1 - ARM_X0) * i / n)) for i in range(n + 1)],
           ARM_R0, GALV, sides=14, taper=lambda t: 1 - ARM_TAPER * t)
    re = _arm_r(ARM_X1)
    b.lathe([(re + 0.006, -0.01), (re + 0.006, 0.02), (re * 0.7, 0.045), (0.0, 0.055)], (ARM_X1 - 0.01, 0, _arm_z(ARM_X1)),
            GALV_DK, n=14, rot=(0, math.pi / 2, 0), close_bottom=False)
    # the two heads, level, and their lamps
    head_top = _arm_z(HEAD_X[0]) - _arm_r(HEAD_X[0]) - 0.2
    for hx in HEAD_X:
        _head_body(b, hx, head_top)
    _head_lamps(b, head_top)
    # street name sign hung under the arm (both faces lettered)
    sx, sw, sh = 1.95, 1.9, 0.42
    top = _arm_z(sx) - _arm_r(sx) - 0.07
    zc = top - sh / 2
    b.box((sw, 0.035, sh), (sx, 0, zc), "plastic_signgreen", bevel=0.022, seg=2, sub=(0.4, 0, 0))
    for s in (1, -1):
        with b.at((sx, s * 0.0175, zc), rz=0 if s > 0 else math.pi):
            a = Art(b, y0=0.0, step=0.003)
            for v0, v1 in ((sh / 2 - 0.04, sh / 2 - 0.028), (-sh / 2 + 0.028, -sh / 2 + 0.04)):
                a.rect(-sw / 2 + 0.028, sw / 2 - 0.028, v0, v1, "plastic_white", 0)
            for u0 in (-sw / 2 + 0.028, sw / 2 - 0.04):
                a.rect(u0, u0 + 0.012, -sh / 2 + 0.028, sh / 2 - 0.028, "plastic_white", 0)
            a.text("MAIN ST", -0.1, -0.005, 0.2, "plastic_white", 0, font=BOLD, max_w=1.35, res=1)
            a.text("200", 0.74, 0.07, 0.075, "plastic_white", 0, font=BOLD, max_w=0.24, res=1)
    for dx in (-0.62, 0.62):
        x = sx + dx
        za, ra = _arm_z(x), _arm_r(x)
        b.box((0.05, 0.055, za - zc - sh / 2 + 0.01), (x, 0, (za + zc + sh / 2) / 2), GALV_DK, bevel=0.008)
        b.box((0.07, 2 * ra + 0.04, 0.05), (x, 0, za + ra - 0.005), GALV_DK, bevel=0.01)
    # a NO U TURN sign between the heads
    ux = 5.0
    top = _arm_z(ux) - _arm_r(ux) - 0.06
    zu = top - 0.25
    b.box((0.06, 0.05, _arm_z(ux) - top + 0.02), (ux, 0, (top + _arm_z(ux)) / 2), GALV_DK, bevel=0.008)
    b.box((0.48, 0.02, 0.48), (ux, 0, zu), GALV, bevel=0.015)
    with b.at((ux, 0.01, zu)):
        a = Art(b, step=0.003)
        a.rect(-0.225, 0.225, -0.225, 0.225, "plastic_white", 0)
        pts = [(0.07, -0.13), (0.07, 0.03)] + [(0.07 * math.cos(math.pi * k / 6), 0.03 + 0.07 * math.sin(math.pi * k / 6))
                                              for k in range(1, 6)] + [(-0.07, 0.03), (-0.07, -0.02)]
        a.stroke(pts, 0.036, "plastic_black", 1)
        a.poly([(-0.125, -0.02), (-0.015, -0.02), (-0.07, -0.1)], "plastic_black", 1)
        a.ring(0, 0, 0.165, 0.2, "plastic_red", 2, n=20)
        c, s_ = math.cos(math.pi / 4), math.sin(math.pi / 4)
        a.poly([(x * c - y * s_, x * s_ + y * c) for x, y in ((-0.17, -0.018), (0.17, -0.018), (0.17, 0.018), (-0.17, 0.018))],
               "plastic_red", 2)
    # a video detection camera on the arm, looking down the approach
    cxm = 4.25
    za, ra = _arm_z(cxm), _arm_r(cxm)
    b.cyl(0.025, 0.2, (cxm, 0, za + ra - 0.02), GALV_DK, n=8, bevel=0)
    b.box((0.1, 2 * ra + 0.03, 0.04), (cxm, 0, za + ra - 0.01), GALV_DK, bevel=0.01)
    with b.at((cxm, 0.02, za + ra + 0.24), rx=-0.45):
        b.box((0.13, 0.34, 0.12), (0, 0, 0), "metal_white", bevel=0.03)
        b.box((0.16, 0.38, 0.02), (0, 0.02, 0.07), "metal_white", bevel=0.008)
        b.cyl(0.04, 0.012, (0, 0.17, 0), "plastic_black", n=10, axis="Y", bevel=0)
    # pedestrian head and the push button with its sign
    _ped_head(b, 2.85)
    yb = _pole_r(1.1)
    b.box((0.12, 0.07, 0.19), (0, yb + 0.03, 1.08), HOUSING, bevel=0.02)
    b.cyl(0.04, 0.02, (0, yb + 0.065, 1.06), "chrome_bright", n=12, axis="Y", bevel=0.006, seg=1)
    b.box((0.15, 0.012, 0.21), (0, yb + 0.01, 1.33), "plastic_white", bevel=0.006)
    with b.at((0, yb + 0.016, 1.33)):
        a = Art(b, step=0.002)
        a.text("PUSH", 0, 0.065, 0.028, "plastic_black", 0, font=BLACK, max_w=0.11, res=1)
        a.stroke([(0.045, -0.03), (-0.025, -0.03)], 0.016, "plastic_black", 0)
        a.poly([(-0.02, -0.0), (-0.055, -0.03), (-0.02, -0.06)], "plastic_black", 0)
        a.disc(0.0, 0.025, 0.012, "plastic_black", 0, n=8)


# --------------------------------------------------------------------------- #
# streetlight_cobra
# --------------------------------------------------------------------------- #

COBRA_H = 9.0


def _cobra_r(z):
    return 0.13 - 0.062 * z / COBRA_H


def streetlight_cobra(b):
    b.meta["bake"] = dict(ao_dist=0.45)
    b.meta["views"] = [_view((1.2, 0.0, 4.5), 24.0, 25, suffix="game"),
                       _view((1.2, 0.0, 4.5), 24.0, 200, suffix="game_back"),
                       dict(eye=(4.2, 2.6, 7.6), target=(2.1, 0.0, 8.85), lens=50, suffix="head")]
    b.cyl(0.32, 0.05, (0, 0, 0), "concrete_grey", n=16, bevel=0.015, seg=1)
    b.box((0.38, 0.38, 0.03), (0, 0, 0.065), GALV_DK, bevel=0.01)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.cyl(0.03, 0.012, (sx * 0.135, sy * 0.135, 0.08), GALV_DK, n=8, bevel=0)
            b.cyl(0.024, 0.03, (sx * 0.135, sy * 0.135, 0.092), GALV_DK, n=6, bevel=0)
            b.cyl(0.011, 0.03, (sx * 0.135, sy * 0.135, 0.12), GALV, n=6, bevel=0)
    zs = (0.25, 0.9, 2.0, 3.5, 5.0, 6.5, 7.6, 8.2, 8.55, 8.88)
    b.lathe([(0.168, 0.08), (0.168, 0.105), (0.145, 0.16)] + [(_cobra_r(z), z) for z in zs], (0, 0, 0), GALV, n=12,
            close_bottom=False, close_top=False)
    rt = _cobra_r(8.88)
    b.lathe([(rt - 0.004, 8.86), (rt + 0.012, 8.86), (rt + 0.012, 8.91), (rt * 0.6, 8.97), (0.0, 8.99)], (0, 0, 0),
            GALV_DK, n=12, close_bottom=False)
    b.box((0.035, 0.11, 0.22), (-_cobra_r(0.6) - 0.004, 0, 0.6), GALV_DK, bevel=0.012)
    # pole number tag at eye level (faces -X, away from the road)
    zt = 2.4
    b.box((0.008, 0.1, 0.13), (-_cobra_r(zt) - 0.003, 0, zt), "plastic_black", bevel=0)
    with b.at((-_cobra_r(zt) - 0.0075, 0, zt), rz=math.pi / 2):
        a = Art(b, step=0.002)
        a.text("42", 0, 0.03, 0.04, "plastic_signalyellow", 0, font=BLACK, max_w=0.08, res=1)
        a.text("17", 0, -0.03, 0.04, "plastic_signalyellow", 0, font=BLACK, max_w=0.08, res=1)
    # upswept arm from a clamp collar, a slim brace below it
    zc = 8.3
    b.cyl(_cobra_r(zc) + 0.018, 0.22, (0, 0, zc - 0.11), GALV_DK, n=12, bevel=0.012, seg=1)
    p0, p1, p2 = Vector((0.06, 0, zc)), Vector((0.62, 0, 8.98)), Vector((2.02, 0, 8.99))
    path = [tuple((1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t * t * p2) for t in (k / 11 for k in range(12))]
    b.tube(path, 0.05, GALV, sides=10, taper=lambda t: 1 - 0.3 * t)
    q = (1 - 0.42) ** 2 * p0 + 2 * (1 - 0.42) * 0.42 * p1 + 0.42 * 0.42 * p2
    b.tube([(0.07, 0, 7.9), (0.35, 0, 8.2), tuple(q + Vector((0, 0, -0.03)))], 0.018, GALV, sides=6)
    b.cyl(_cobra_r(7.9) + 0.012, 0.08, (0, 0, 7.86), GALV_DK, n=12, bevel=0.008, seg=1)
    # the cobra head: slipfitter on the arm end, a smooth teardrop shell with a flat belly, lens underneath,
    # a photocell on top
    hz, hx0, L = 8.985, 1.98, 0.78
    b.cyl(0.058, 0.14, (hx0 - 0.03, 0, hz), "metal_cobra", n=12, axis="X", bevel=0.012, seg=1)
    vs = b.ellipsoid(1.0, (hx0 + L / 2, 0, hz), "metal_cobra", scale=(L / 2, 0.175, 0.1), n=18, rings=10)
    zb = hz - 0.035
    for v in vs:
        t = (v.co.x - hx0) / L
        k = 0.5 + 0.5 * math.sin(math.pi / 2 * min(1.0, t / 0.62))
        v.co.y *= k
        if v.co.z < zb:
            v.co.z = zb - 0.004                       # a flat belly
        v.co.z += 0.02 * max(0.0, 1 - t / 0.3)        # the back rises into the slipfitter
    bz = zb - 0.0055
    lc = hx0 + L * 0.6
    b.poly([(lc + x, y) for x, y in rounded_rect(0.4, 0.19, 0.06, n=3)], GALV_DK, z=bz, up=False)
    b.poly([(lc + x, y) for x, y in rounded_rect(0.36, 0.155, 0.05, n=3)], "neon_bulb", z=bz - 0.002, up=False)
    tx = hx0 + L * 0.3
    tz = hz + 0.1 * math.sqrt(max(0.0, 1 - ((tx - hx0 - L / 2) / (L / 2)) ** 2)) - 0.016
    b.cyl(0.036, 0.03, (tx, 0, tz), "plastic_black", n=10, bevel=0)
    b.lathe([(0.0, 0.0), (0.04, 0.0), (0.04, 0.035), (0.028, 0.05), (0.0, 0.054)], (tx, 0, tz + 0.03),
            "plastic_lightgrey", n=10)


# --------------------------------------------------------------------------- #
# Flush castings
# --------------------------------------------------------------------------- #

def manhole_cover(b):
    """0.9 m cast-iron cover in its frame: a sunburst of raised ribs between a bead and a centre boss, the
    raised tops polished by tyres, two pick holes. Overlays the road: z 0 .. 0.01."""
    b.meta["bake"] = dict(ao_dist=0.06)
    b.meta["views"] = [dict(eye=(0.9, 1.6, 1.5), target=(0.0, 0.0, 0.0), lens=40, suffix="close")]
    R, rc = 0.45, 0.4
    r = rng("manhole")
    b.lathe([(rc + 0.004, 0.002), (rc + 0.012, 0.0072), (R, 0.0)], (0, 0, 0), "metal_castiron",
            n=24, close_bottom=False, close_top=False)
    b.lathe([(rc, 0.0015), (rc - 0.008, 0.0055), (0.0, 0.0055)], (0, 0, 0), "metal_castiron", n=24, close_bottom=False)
    vs = b.lathe([(0.352, 0.0045), (0.368, 0.0098), (0.386, 0.0045)], (0, 0, 0), "metal_ironworn", n=24,
                 close_top=False, close_bottom=False)
    b.wear(vs, 0.6)
    vs = b.lathe([(0.13, 0.0045), (0.122, 0.0098), (0.0, 0.0098)], (0, 0, 0), "metal_ironworn", n=16, close_bottom=False)
    b.wear(vs, 0.5)
    for i in range(16):
        a = (i + 0.5) * math.pi / 8
        b.wear(_rib(b, a, 0.125, 0.358, 0.026, 0.0045, 0.0092, "metal_ironworn"), 0.4 + 0.3 * r.random())
    for x in (-0.3, 0.3):
        b.poly([(x + 0.018 * math.cos(k * math.pi / 3), 0.018 * math.sin(k * math.pi / 3)) for k in range(6)],
               "rubber_void", z=0.0058)
    with _ground_art(b, (0, 0, 0.0098)):
        a = Art(b, step=0.0006)
        a.text("SEWER", 0, 0, 0.05, "metal_castiron", 0, font=BLACK, max_w=0.2, res=1)


def storm_drain(b):
    """Kerb inlet: a 1.2 m bike-safe grate in the gutter (y 0 .. 0.3, top z 0.01) and the opening in a 0.15 m kerb
    piece behind it (face y 0.297, back y 0.45, top z 0.153: a hair proud of the street's own kerb so it can
    sit over it). The slot's dark void is at y 0.2985, in front of the street kerb, so nothing needs cutting.
    A galvanised hood shades the slot; a blue NO DUMPING medallion and stencil on the kerb top."""
    b.meta["bake"] = dict(ao_dist=0.12)
    b.meta["views"] = [dict(eye=(0.9, -1.7, 1.25), target=(0.0, 0.25, 0.05), lens=40, suffix="close"),
                       _view((0.0, 0.2, 0.0), 9.0, 180, suffix="game")]
    W, y0, y1 = 1.2, 0.0, 0.3
    # damp concrete apron round the grate, the dark pit seen through it
    for xa, xb, ya, yb, sx_, sy_ in ((-W / 2 - 0.1, W / 2 + 0.1, y0 - 0.1, y0, 0.2, 0.1),
                                     (-W / 2 - 0.1, -W / 2, y0, y1, 0.1, 0.15), (W / 2, W / 2 + 0.1, y0, y1, 0.1, 0.15)):
        vs = b.grid(xa, xb, ya, yb, 0.003, "concrete_gutter", step=sx_, stepy=sy_)
        b.wet(vs, lambda p: 0.8 - 0.5 * min(1.0, max(0.0, -p.y / 0.1, (abs(p.x) - W / 2) / 0.1)))
        b.decal(vs)
    vs = b.grid(-W / 2, W / 2, y0, y1, 0.004, "rubber_void", step=0.3)
    b.wet(vs, 1.0)
    # the grate: frame and bars across the gutter (along Y, so bike wheels roll over)
    f = 0.035
    for x0, x1, ya, yb in ((-W / 2, W / 2, y0, y0 + f), (-W / 2, W / 2, y1 - f, y1), (-W / 2, -W / 2 + f, y0, y1),
                           (W / 2 - f, W / 2, y0, y1), (-0.012, 0.012, y0, y1)):
        b.wear(_bump(b, [(x0, ya), (x1, ya), (x1, yb), (x0, yb)], 0.0, 0.01, "metal_castiron"), 0.5)
    nb = 9
    for half in (-1, 1):
        for k in range(nb):
            x = half * (0.012 + (W / 2 - f - 0.012) * (k + 0.5) / nb)
            vs = _bump(b, [(x - 0.011, y0 + f - 0.002), (x + 0.011, y0 + f - 0.002), (x + 0.011, y1 - f + 0.002),
                           (x - 0.011, y1 - f + 0.002)], 0.0035, 0.0092, "metal_ironworn")
            b.wear(vs, 0.45)
    # kerb piece with the opening (a U cut up from the gutter), its dark void, the hood and a bar across
    KF, KB, KT = 0.297, 0.45, 0.153
    L2, S2, ST = 0.8, 0.62, 0.11
    vs = b.ext([(-L2, 0.0), (-S2, 0.0), (-S2, ST), (S2, ST), (S2, 0.0), (L2, 0.0), (L2, KT), (-L2, KT)], KF, KB,
               "concrete_kerb", axis="Y", bevel=0.012, seg=1)
    b.wet(vs, lambda p: 0.7 if p.z < 0.05 else 0.0)
    b.box((2 * S2, KB - 0.2985 - 0.01, ST + 0.02), (0, (0.2985 + KB - 0.01) / 2, (ST - 0.02) / 2), "rubber_void", bevel=0)
    b.span(-S2, S2, KB - 0.01, KB, 0.0, ST, "concrete_kerb", bevel=0)      # closes the slot at the back
    # galvanised kerb armour: a face plate over the top of the slot and its leg on the kerb top
    hz0, hz1 = 0.088, KT + 0.004
    b.box((2 * S2 + 0.06, 0.04, hz1 - hz0), (0, KF - 0.016, (hz0 + hz1) / 2), GALV_DK, bevel=0.006, seg=1)
    b.box((2 * S2 + 0.06, 0.07, 0.006), (0, KF + 0.0, hz1 - 0.003), GALV_DK, bevel=0)
    b.tube([(-S2, KF + 0.004, 0.045), (S2, KF + 0.004, 0.045)], 0.011, GALV, sides=6)
    # NO DUMPING medallion and stencil on the kerb top
    # (read from the sidewalk: Art (u, v) lands at world (-u, -v))
    with _ground_art(b, (0, 0, KT + 0.0012)):
        a = Art(b, step=0.0008)
        mu, mv = -0.52, -0.395
        a.disc(mu, mv, 0.042, "plastic_blue", 0, n=14)
        a.poly([(mu - 0.03, mv), (mu - 0.005, mv + 0.014), (mu + 0.02, mv + 0.004), (mu + 0.035, mv + 0.016),
                (mu + 0.031, mv - 0.014), (mu + 0.02, mv - 0.004), (mu - 0.005, mv - 0.014)], "plastic_white", 1)
        a.text("NO DUMPING", 0.08, -0.372, 0.026, "paint_white", 0, font=SANS, max_w=0.5, res=1)
        a.text("DRAINS TO OCEAN", 0.08, -0.413, 0.022, "paint_white", 0, font=SANS, max_w=0.56, res=1)


def tree_grate(b):
    """1.5 m square cast-iron tree grate, flush with the sidewalk (top z 0.01): an angle frame, four rings and
    radial bars round a 0.4 m trunk opening, damp mulch below (z 0.002 .. 0.008) showing through."""
    b.meta["bake"] = dict(ao_dist=0.08)
    b.meta["views"] = [dict(eye=(1.2, 2.0, 1.9), target=(0.0, 0.0, 0.0), lens=40, suffix="close")]
    r = rng("treegrate")
    H, B = 0.75, 0.7
    IRON = "metal_iron"

    def mz(x, y):
        d = math.hypot(x, y)
        return 0.004 * max(0.0, 1 - d / 0.25) + 0.0015 * math.sin(x * 23 + y * 7) * math.cos(y * 19)
    vs = b.grid(-B, B, -B, B, 0.003, "soil_mulch", step=0.2, zfn=mz)
    b.wet(vs, lambda p: 0.55 - 0.3 * min(1.0, math.hypot(p.x, p.y) / 0.9))
    b.grime(vs, 0.5)
    for k in range(7):
        a = r.uniform(0, 2 * math.pi)
        d = r.uniform(0.06, 0.18)
        b.box((r.uniform(0.03, 0.05), r.uniform(0.015, 0.025), 0.006), (math.cos(a) * d, math.sin(a) * d, 0.007),
              r.choice(("wood_light", "bark_brown", "wood_dark")), bevel=0, rot=(0, 0, r.uniform(0, 3)))
    # angle frame set in the paving and the grate's square border
    for z1, w, h, mat in ((0.006, 0.05, H, "metal_castiron"), (0.0095, 0.045, B, IRON)):
        o, i_ = h, h - w
        for pts in (((-o, -o), (o, -o), (o, -i_), (-o, -i_)), ((-o, i_), (o, i_), (o, o), (-o, o)),
                    ((-o, -i_), (-i_, -i_), (-i_, i_), (-o, i_)), ((i_, -i_), (o, -i_), (o, i_), (i_, i_))):
            b.wear(_bump(b, pts, 0.0, z1, mat), 0.35)
    for r_in, r_out in ((0.2, 0.245), (0.335, 0.375), (0.47, 0.51), (0.605, 0.645)):
        b.wear(_band(b, r_in, r_out, 0.0, 0.01, IRON, n=24), 0.4)
    for i in range(24):
        a = (i + 0.5) * math.pi / 12
        reach = (B - 0.03) / max(abs(math.cos(a)), abs(math.sin(a)))
        b.wear(_rib(b, a, 0.24, reach, 0.03, 0.0, 0.0088, IRON), 0.3)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * 0.55, sy * 0.55
            b.wear(_bump(b, [(cx + 0.09, cy), (cx, cy + 0.09), (cx - 0.09, cy), (cx, cy - 0.09)], 0.0, 0.0092, IRON),
                   0.35)


# --------------------------------------------------------------------------- #
# curb_bins
# --------------------------------------------------------------------------- #

def _bin(b, x, y, rz, body, lid, seed, ajar=0.0, stuff=None):
    """One 0.6 x 0.7 x 1.1 m wheeled cart: the lid opens toward +Y (the street), wheels and handle at -Y."""
    r = rng(seed)
    zb, H = 0.05, 0.93
    with b.at((x, y, 0), rz=rz):
        vs = b.box((0.46, 0.56, H), (0, 0.02, zb + H / 2), body, bevel=0.05, seg=2, taper=(1.19, 1.16),
                   sub=(0, 0, 0.32))
        b.box((0.58, 0.68, 0.04), (0, 0.02, zb + H - 0.005), body, bevel=0.015, seg=1)
        for sx in (-1, 1):
            b.box((0.07, 0.06, 0.06), (sx * 0.15, 0.24, 0.03), body, bevel=0.012, seg=1)
        # front ledge (for the truck's arm) and a white label
        b.box((0.42, 0.04, 0.05), (0, 0.353, 0.84), body, bevel=0.012, seg=1)
        with b.at((0, 0.325, 0.55), rx=-0.048):
            a = Art(b, step=0.003)
            a.rect(-0.1, 0.1, -0.05, 0.05, "plastic_white", 0)
            a.rect(-0.1, 0.1, 0.02, 0.035, lid, 1)
        # back: hinge, handle bar, axle and wheels
        b.cyl(0.026, 0.52, (-0.26, -0.33, 1.0), body, n=8, axis="X", bevel=0)
        b.tube([(-0.22, -0.3, 0.9), (-0.22, -0.385, 0.94), (0.22, -0.385, 0.94), (0.22, -0.3, 0.9)], 0.019, body, sides=6)
        b.cyl(0.016, 0.6, (-0.3, -0.27, 0.12), GALV, n=6, axis="X", bevel=0)
        for sx in (-1, 1):
            b.cyl(0.12, 0.06, (sx * 0.25 - 0.03, -0.27, 0.12), "rubber_black", n=12, axis="X", bevel=0.014, seg=1)
            b.cyl(0.06, 0.066, (sx * 0.25 - 0.033, -0.27, 0.12), "plastic_grey", n=8, axis="X", bevel=0)
        # the lid, hinged at the back (``ajar`` lifts its front)
        with b.at((0, -0.33, 1.0), rx=ajar):
            b.box((0.6, 0.71, 0.05), (0, 0.345, 0.03), lid, bevel=0.022, seg=2, taper=(0.96, 0.97))
            b.box((0.36, 0.03, 0.05), (0, 0.69, 0.005), lid, bevel=0.01, seg=1)
            with _ground_art(b, (0, 0.33, 0.0555), reader=-1):
                a = Art(b, step=0.0015)
                a.poly([(-0.035, -0.1), (0.035, -0.1), (0.035, 0.02), (0.075, 0.02), (0.0, 0.11), (-0.075, 0.02),
                        (-0.035, 0.02)], "plastic_white", 0)
        if stuff:
            stuff(b, r)
    return vs


def _yard_waste(b, r):
    for k, (px, pz, rad) in enumerate(((-0.12, 1.06, 0.1), (0.08, 1.07, 0.11), (0.2, 1.04, 0.08))):
        vs = b.blob((px, 0.34, pz), rad, "foliage_shrub" if k != 1 else "foliage_shrubdark", seed=f"yw{k}", subdiv=1,
                    amp=0.3, scale=(1.2, 0.8, 0.7))
        b.sway(vs, lambda p: 0.3)
    b.tube([(-0.02, 0.2, 1.0), (0.05, 0.42, 1.08), (0.1, 0.5, 1.13)], 0.008, "bark_brown", sides=4)
    b.tube([(0.15, 0.2, 1.0), (0.24, 0.45, 1.05), (0.3, 0.52, 1.03)], 0.007, "bark_brown", sides=4)


def _cardboard(b, r):
    b.box((0.3, 0.12, 0.012), (0.06, 0.38, 1.035), "wood_light", bevel=0, rot=(0.25, 0, 0.12))
    b.box((0.2, 0.012, 0.1), (0.1, 0.4, 0.99), "wood_light", bevel=0, rot=(0.0, 0, 0.12))


def curb_bins(b):
    """Black (trash), blue (recycling) and green (yard waste) carts in a row along X at the kerb, lids opening
    toward +Y (the road), a little out of line; the green lid sits ajar on cuttings, cardboard pokes out of
    the blue one."""
    b.meta["bake"] = dict(ao_dist=0.35)
    b.meta["views"] = [_view((0.0, 0.0, 0.5), 10.0, 20, suffix="game")]
    _bin(b, -0.72, 0.02, 0.05, "plastic_binblack", "plastic_binblacklid", "bin_k")
    _bin(b, 0.0, -0.03, -0.03, "plastic_binblue", "plastic_binbluelid", "bin_b", stuff=_cardboard)
    _bin(b, 0.73, 0.03, 0.07, "plastic_bingreen", "plastic_bingreenlid", "bin_g", ajar=0.1, stuff=_yard_waste)


# --------------------------------------------------------------------------- #
# lamp_banner
# --------------------------------------------------------------------------- #

def _banner_print(a, w, h, side):
    """Banner A (``side`` +1, hung at -X): a big star over FILM FEST and a strip of film. Banner B (+X): SUNSET BAY under a
    smaller star, and the dates. Navy cloth, gold and cream print."""
    gold, cream, navy = "fabric_festgold", "fabric_festcream", "fabric_festnavy"
    i0, i1 = 0.03, 0.042
    for v0, v1 in ((h / 2 - i1, h / 2 - i0), (-h / 2 + i0, -h / 2 + i1)):
        a.rect(-w / 2 + i0, w / 2 - i0, v0, v1, gold, 0)
    for u0 in (-w / 2 + i0, w / 2 - i1):
        a.rect(u0, u0 + (i1 - i0), -h / 2 + i0, h / 2 - i0, gold, 0)
    font = BLACK
    if side > 0:
        a.star(0, 0.4, 0.19, 0.078, 5, gold, 0)
        for su, sv, rr in ((-0.18, 0.6, 0.04), (0.19, 0.2, 0.03)):
            a.star(su, sv, rr, rr * 0.33, 4, gold, 0, phase=0.0)
        a.text("FILM", 0, 0.0, 0.15, cream, 0, font=font, max_w=0.46, res=1)
        a.text("FEST", 0, -0.21, 0.15, cream, 0, font=font, max_w=0.46, res=1)
        a.rect(-0.22, 0.22, -0.52, -0.42, gold, 0)
        for k in range(5):
            u = -0.16 + k * 0.08
            a.rect(u - 0.022, u + 0.022, -0.495, -0.445, navy, 1)
    else:
        a.star(0, 0.52, 0.12, 0.05, 5, gold, 0)
        a.text("SUNSET", 0, 0.24, 0.1, cream, 0, font=font, max_w=0.47, res=1)
        a.text("BAY", 0, 0.07, 0.13, cream, 0, font=font, max_w=0.46, res=1)
        a.rect(-0.18, 0.18, -0.06, -0.045, gold, 0)
        a.text("OCT 24-31", 0, -0.2, 0.06, gold, 0, font=font, max_w=0.44, res=1)
        a.disc(0, -0.45, 0.11, gold, 0, n=14)
        for k in range(5):
            ang = math.pi / 2 + k * 2 * math.pi / 5
            a.disc(math.cos(ang) * 0.06, -0.45 + math.sin(ang) * 0.06, 0.026, navy, 1, n=6)
        a.disc(0, -0.45, 0.014, navy, 1, n=6)


def lamp_banner(b):
    """Two 0.6 x 1.6 m navy-and-gold festival banners on the lamp_ornate column (its axis is the origin):
    collars at z 1.95 and 3.55, arms out along +X and -X, the banners from |x| 0.16 to 0.76 printed on both
    faces (facing +Y and -Y)."""
    b.meta["bake"] = dict(ao_dist=0.4)
    b.meta["views"] = [dict(eye=(1.0, 4.5, 2.6), target=(0.0, 0.0, 2.75), lens=40, suffix="front"),
                       dict(eye=(-1.4, -4.2, 3.0), target=(0.0, 0.0, 2.75), lens=40, suffix="back"),
                       _view((0.0, 0.0, 2.6), 14.0, 25, suffix="game")]
    IRON = "metal_green"
    zb, zt = 1.95, 3.55
    w, x0 = 0.6, 0.16
    for z in (zb, zt):
        b.lathe([(0.08, z - 0.04), (0.106, z - 0.04), (0.106, z + 0.04), (0.08, z + 0.04)], (0, 0, 0), IRON, n=10,
                close_bottom=False, close_top=False)
        for s in (-1, 1):
            b.box((0.07, 0.035, 0.1), (s * 0.13, 0, z), IRON, bevel=0)
            b.tube([(s * 0.15, 0, z), (s * (x0 + w + 0.07), 0, z)], 0.016, IRON, sides=6)
            b.ellipsoid(0.03, (s * (x0 + w + 0.09), 0, z), IRON, n=6, rings=4)
    for s in (-1, 1):
        xa, xb = s * x0, s * (x0 + w)
        lo, hi = min(xa, xb), max(xa, xb)
        b.sheet(lambda u, v: Vector((lo + (hi - lo) * u, 0.0, zb + 0.03 + (zt - zb - 0.06) * v)), 2, 6,
                "fabric_festnavy")
        for z in (zb, zt):
            b.tube([(lo, 0, z), (hi, 0, z)], 0.03, "fabric_festnavy", sides=6)
        for f in (1, -1):
            with b.at(((lo + hi) / 2, f * 0.001, (zb + zt) / 2), rz=0 if f > 0 else math.pi):
                _banner_print(Art(b, step=0.0018), w, zt - zb, -s)


# --------------------------------------------------------------------------- #
# parking_sign
# --------------------------------------------------------------------------- #

def parking_sign(b):
    """A 2.6 m square galvanised post with a red NO PARKING sign over a green 2 HR sign, facing +Y."""
    b.meta["bake"] = dict(ao_dist=0.3)
    b.meta["views"] = [dict(eye=(0.5, 2.6, 2.0), target=(0.0, 0.0, 1.95), lens=40, suffix="front")]
    b.box((0.075, 0.075, 0.06), (0, 0, 0.03), GALV_DK, bevel=0)
    b.box((0.052, 0.052, 2.6), (0, 0, 1.3), GALV, bevel=0, sub=(0, 0, 0.9))
    b.box((0.06, 0.06, 0.012), (0, 0, 2.606), GALV_DK, bevel=0)
    W, Hh = 0.32, 0.46
    for zc, kind in ((2.28, "no"), (1.78, "hr")):
        b.box((W, 0.012, Hh), (0, 0.032, zc), GALV, bevel=0.006)
        for dz in (Hh / 2 - 0.035, -Hh / 2 + 0.035):
            b.octa((0, 0.044, zc + dz), 0.009, GALV)
        with b.at((0, 0.038, zc)):
            a = Art(b, step=0.0015)
            col = "plastic_signred" if kind == "no" else "plastic_signgreen"
            a.rect(-W / 2 + 0.004, W / 2 - 0.004, -Hh / 2 + 0.004, Hh / 2 - 0.004, "plastic_white", 0)
            i0, i1 = 0.014, 0.024
            for v0, v1 in ((Hh / 2 - i1, Hh / 2 - i0), (-Hh / 2 + i0, -Hh / 2 + i1)):
                a.rect(-W / 2 + i0, W / 2 - i0, v0, v1, col, 1)
            for u0 in (-W / 2 + i0, W / 2 - i1):
                a.rect(u0, u0 + (i1 - i0), -Hh / 2 + i0, Hh / 2 - i0, col, 1)
            if kind == "no":
                a.text("P", 0, 0.1, 0.1, "plastic_black", 1, font=SANS, res=1)
                a.ring(0, 0.1, 0.072, 0.088, col, 2, n=16)
                c, s_ = math.cos(math.pi / 4), math.sin(math.pi / 4)
                a.poly([(0 + x * c - y * s_, 0.1 + x * s_ + y * c) for x, y in
                        ((-0.078, -0.009), (0.078, -0.009), (0.078, 0.009), (-0.078, 0.009))], col, 3)
                a.text("NO PARKING", 0, -0.04, 0.036, col, 1, font=SANS, max_w=0.27, res=1)
                a.text("7-9AM", 0, -0.12, 0.045, col, 1, font=SANS, max_w=0.24, res=1)
            else:
                a.text("2 HR", 0, 0.1, 0.1, col, 1, font=SANS, max_w=0.26, res=1)
                a.text("PARKING", 0, -0.02, 0.04, col, 1, font=SANS, max_w=0.25, res=1)
                a.stroke([(-0.09, -0.13), (0.06, -0.13)], 0.016, col, 1)
                a.poly([(0.05, -0.1), (0.11, -0.13), (0.05, -0.16)], col, 1)


GENERATORS = {
    "signal_mast": signal_mast,
    "streetlight_cobra": streetlight_cobra,
    "manhole_cover": manhole_cover,
    "storm_drain": storm_drain,
    "tree_grate": tree_grate,
    "curb_bins": curb_bins,
    "lamp_banner": lamp_banner,
    "parking_sign": parking_sign,
}
