"""Hand props, one .glb each, built from SDF parts.

Every prop is authored in the camera_hold frame of the right hand, so the
game can attach any of them to the camera_hold bone with an identity
transform (Kit.AttachToBone).  Origin = the grip point inside the fist.
  camera_dslr, camera_telephoto: +X right, +Y lens, +Z up; the eyepiece sits
      at anim.EYEPIECE_FROM_GRIP, which aim_camera puts at the right eye.
  phone: long axis +Y, screen faces -X (away from the palm), back on the palm.
  coffee_cup: cup axis +Z through the fist.
  shopping_bags: handles along Z through the fist, bags hang along +Y (the
      finger direction, i.e. down when the arm hangs).
  star_map: folded sheet in the Y-Z plane facing -X, extending to -Z.
"""
import math

import bpy
import numpy as np

from . import anim as A
from . import bake as BK
from . import meshops as MO
from . import sdf as S
from . import util as U
from .body import frame_from

I3 = np.eye(3)


def _rx(deg):
    a = math.radians(deg)
    return np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])


def _mesh(name, parts, voxel, budget, default, limit=7900):
    """Mesh the union of the parts, cut smooth material borders, stay under
    `limit` triangles (decimating harder and retrying if the cuts add too much)."""
    node = S.Union([(n, k) for n, m, k in parts])
    cache = {}
    target = int(budget * 0.72 * 2.5)
    mat_names = sorted({m for n, m, k in parts})
    by_mat = {m: S.Union([n for n, mm, k in parts if mm == m]) for m in mat_names}
    for attempt in range(4):
        o = MO.from_sdf(name, node, node.lo - 0.01, node.hi + 0.01, voxel, target, cache=cache, key="p")
        if len(mat_names) > 1:
            for m in mat_names:
                others = [by_mat[x] for x in mat_names if x != m]

                def f(V, m=m, others=others):
                    dm = S.eval_points(by_mat[m], V)
                    do = np.min(np.stack([S.eval_points(x, V) for x in others], axis=1), axis=1)
                    return dm - do
                MO.contour_split(o, f)
        n = U.tri_count(o)
        if n <= limit or attempt == 3:
            break
        bpy.data.objects.remove(o, do_unlink=True)
        target = int(target * limit / n * 0.95)
    C = U.face_centers(o)
    if len(mat_names) > 1:
        D = np.stack([S.eval_points(by_mat[m], C) for m in mat_names], axis=1)
        mats = [mat_names[i] for i in np.argmin(D, axis=1)]
    else:
        mats = [mat_names[0]] * len(C)
    U.set_face_materials(o, mats)
    from .character import _cleanup
    _cleanup(o)
    U.shade_smooth(o)
    MO.apply_normals(o)
    return o


def _cyl_y(c, r, y0, y1, rad=0.0):
    """Cylinder along Y from y0 to y1 (relative to c), rounded edges."""
    c = np.asarray(c, float)
    h = (y1 - y0) * 0.5
    return S.Intersect(S.Cylinder(c, (0, 1.0, 0), r), S.RoundBox(c + np.array([0, (y0 + y1) * 0.5, 0]), [r * 2, h, r * 2], 0.0),
                       max(rad, 0.0025))


def _ribbed(node_c, axis_pt, r, y0, y1, n=36, depth=0.0012):
    def f(X, Y, Z):
        a = np.arctan2(X - axis_pt[0], Z - axis_pt[2])
        return (depth * (0.5 + 0.5 * np.cos(a * n))).astype(np.float32)
    return S.Displace(_cyl_y(axis_pt, r, y0, y1, 0.0015), f, depth)


def camera(name="camera_dslr", tele=False):
    ex, ey, ez = A.EYEPIECE_FROM_GRIP
    bx = ex                          # body / lens centre x
    W, D, Hb = 0.140, 0.072, 0.098   # body
    bc = np.array([bx, 0.0, -0.004])
    parts = []
    body = S.RoundBox(bc, [W / 2, D / 2, Hb / 2], 0.012)
    grip = S.RoundBox(np.array([0.0, 0.010, -0.006]), [0.024, 0.040, 0.046], 0.016)
    prism = S.RoundBox(bc + np.array([0, -0.004, Hb / 2 + 0.010]), [0.030, 0.030, 0.020], 0.008)
    prism = S.Intersect(prism, S.Plane((0, 0.45, 1.0), point=bc + np.array([0, 0, Hb / 2 + 0.030])), 0.004)
    prism.lo, prism.hi = bc - 0.2, bc + 0.2
    parts += [(body, "plastic_black", 0.0), (grip, "rubber_grip", 0.006), (prism, "plastic_black", 0.006)]
    # viewfinder eyepiece with a rubber cup at the back
    eye = np.array([ex, ey, ez])
    parts.append((S.RoundBox(eye + np.array([0, 0.008, 0]), [0.017, 0.010, 0.013], 0.005), "rubber_grip", 0.002))
    # back screen and buttons
    parts.append((S.RoundBox(bc + np.array([-0.008, -D / 2 - 0.0005, -0.012]), [0.036, 0.0025, 0.026], 0.003), "plastic_screen", 0.001))
    for i, (x, z) in enumerate(((0.040, 0.020), (0.040, 0.000), (0.040, -0.020))):
        parts.append((S.Sphere(bc + np.array([x, -D / 2, z]), 0.004), "chrome", 0.001))
    # top: shutter, mode dial, hot shoe and a speedlight
    parts.append((S.Intersect(S.Cylinder(np.array([0.004, 0.016, 0]), (0, 0, 1.0), 0.0075),
                              S.RoundBox(np.array([0.004, 0.016, Hb / 2 + 0.040]), [0.02, 0.02, 0.004], 0.0), 0.001), "chrome", 0.002))
    dial_c = bc + np.array([-0.040, -0.006, Hb / 2 + 0.004])
    parts.append((S.Intersect(S.Cylinder(dial_c, (0, 0, 1.0), 0.013), S.RoundBox(dial_c, [0.03, 0.03, 0.006], 0.0), 0.002),
                  "plastic_black", 0.002))
    shoe = bc + np.array([0, -0.004, Hb / 2 + 0.032])
    parts.append((S.RoundBox(shoe, [0.012, 0.012, 0.004], 0.002), "plastic_black", 0.002))
    fl_c = shoe + np.array([0, 0.004, 0.034])
    parts.append((S.RoundBox(fl_c, [0.022, 0.018, 0.030], 0.006), "plastic_black", 0.003))
    head_c = fl_c + np.array([0, 0.004, 0.044])
    parts.append((S.RoundBox(head_c, [0.034, 0.024, 0.018], 0.006), "plastic_black", 0.003))
    parts.append((S.RoundBox(head_c + np.array([0, 0.024, 0]), [0.030, 0.003, 0.014], 0.003), "plastic_flash_white", 0.001))
    # strap lugs
    for sx in (-1, 1):
        parts.append((S.Torus(bc + np.array([sx * W / 2, 0, Hb / 2 - 0.018]), 0.006, 0.0018, frame_from((0, 1.0, 0), (1, 0, 0))),
                      "chrome", 0.0))
    # lens
    lc = np.array([bx, D / 2, -0.004])
    if tele:
        segs = [(0.000, 0.012, 0.034, "plastic_black"), (0.012, 0.070, 0.036, "metal_lens_white"),
                (0.070, 0.110, 0.039, "rubber_grip"), (0.110, 0.190, 0.040, "metal_lens_white"),
                (0.190, 0.230, 0.043, "rubber_grip"), (0.230, 0.300, 0.046, "metal_lens_white")]
        hood = (0.300, 0.370, 0.050)
        foot = S.RoundBox(lc + np.array([0, 0.150, -0.050]), [0.012, 0.030, 0.012], 0.004)
        parts.append((foot, "plastic_black", 0.004))
        parts.append((_cyl_y(lc, 0.047, 0.236, 0.242, 0.001), "plastic_red_ring", 0.0))
    else:
        segs = [(0.000, 0.010, 0.033, "plastic_black"), (0.010, 0.040, 0.035, "plastic_black"),
                (0.040, 0.066, 0.037, "rubber_grip"), (0.066, 0.086, 0.036, "plastic_black")]
        hood = (0.086, 0.112, 0.041)
        parts.append((_cyl_y(lc, 0.037, 0.074, 0.078, 0.0008), "plastic_red_ring", 0.0))
    for y0, y1, r, m in segs:
        node = _ribbed(None, lc, r, y0, y1) if m == "rubber_grip" else _cyl_y(lc, r, y0, y1, 0.0015)
        parts.append((node, m, 0.0015))
    y0, y1, r = hood
    hood_n = S.Subtract(_cyl_y(lc, r, y0, y1, 0.002), _cyl_y(lc, r - 0.003, y0 - 0.01, y1 + 0.01, 0.0), 0.001)
    parts.append((hood_n, "plastic_black", 0.002))
    glass_y = y0 + 0.004
    glass = S.Intersect(S.Sphere(lc + np.array([0, glass_y - r * 1.6, 0]), r * 1.6), _cyl_y(lc, r - 0.004, glass_y - 0.02, glass_y + 0.01, 0.0), 0.0)
    glass.lo, glass.hi = lc - 0.4, lc + 0.4
    parts.append((glass, "glass_lens", 0.0))
    o = _mesh(name + "_mesh", parts, 0.0009 if not tele else 0.0011, 2900, "plastic_black")
    return o


def phone(name="phone", case="plastic_blue"):
    c = np.array([0.003, 0.020, 0.0])
    Rm = np.eye(3)
    parts = []
    body = S.RoundBox(c, [0.0042, 0.075, 0.036], 0.0040)
    parts.append((body, case, 0.0))
    scr = S.RoundBox(c + np.array([-0.0040, 0, 0]), [0.0006, 0.071, 0.032], 0.0030)
    parts.append((scr, "plastic_screen", 0.0))
    cam = S.RoundBox(c + np.array([0.0045, 0.052, 0.018]), [0.0012, 0.014, 0.012], 0.004)
    parts.append((cam, "plastic_black", 0.001))
    for dy, dz in ((0.058, 0.022), (0.046, 0.022), (0.052, 0.012)):
        parts.append((S.Sphere(c + np.array([0.0058, dy, dz]), 0.0032), "glass_lens", 0.0005))
    for dy in (0.030, 0.012):
        parts.append((S.RoundBox(c + np.array([0, dy, 0.0365]), [0.0015, 0.006, 0.0012], 0.0008), "plastic_black", 0.0005))
    return _mesh(name + "_mesh", parts, 0.0006, 1800, case)


def coffee_cup(name="coffee_cup"):
    parts = []
    z0, z1 = -0.060, 0.058
    r0, r1 = 0.030, 0.041
    cup = S.RoundCone((0, 0, z0 + 0.006), (0, 0, z1 - 0.004), r0 - 0.004, r1 - 0.004)
    parts.append((S.Offset(cup, 0.0), "plastic_cup_white", 0.0))
    sleeve = S.Intersect(S.Offset(cup, 0.0025), S.Max([S.Plane((0, 0, 1.0), point=(0, 0, 0.022)), S.Plane((0, 0, -1.0), point=(0, 0, -0.030))]), 0.001)
    sleeve.lo, sleeve.hi = cup.lo - 0.01, cup.hi + 0.01
    parts.append((sleeve, "plastic_cup_brown", 0.0))
    lid = S.Union([S.Intersect(S.Cylinder((0, 0, 0), (0, 0, 1.0), r1 + 0.002),
                               S.RoundBox((0, 0, z1 + 0.002), [0.06, 0.06, 0.006], 0.0), 0.002),
                   (S.Intersect(S.Cylinder((0, 0, 0), (0, 0, 1.0), r1 - 0.006), S.RoundBox((0, 0, z1 + 0.011), [0.06, 0.06, 0.006], 0.0), 0.002), 0.003)])
    lid.lo, lid.hi = np.array([-0.06, -0.06, z1 - 0.01]), np.array([0.06, 0.06, z1 + 0.02])
    parts.append((lid, "plastic_lid_white", 0.002))
    parts.append((S.RoundBox((0, 0.026, z1 + 0.017), [0.008, 0.004, 0.0015], 0.0012), "plastic_black", 0.0005))
    return _mesh(name + "_mesh", parts, 0.0007, 1400, "plastic_cup_white")


def shopping_bags(name="shopping_bags"):
    parts = []
    bags = [((0.000, 0.0), (0.12, 0.30, 0.07), "plastic_bag_pink", "fabric_ribbon_gold", 0.0),
            ((-0.020, 0.03), (0.10, 0.25, 0.06), "plastic_bag_white", "plastic_bag_black", 14.0),
            ((0.022, -0.02), (0.085, 0.22, 0.05), "plastic_bag_black", "fabric_ribbon_gold", -12.0)]
    for (dx, dz), (w, h, d), mat, han, tilt in bags:
        R = _rx(0)
        a = math.radians(tilt)
        Rz = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
        top = np.array([dx, 0.06, dz])
        c = top + Rz @ np.array([0, h * 0.5, 0])
        # bag body: hangs along +Y; the opening faces -Y (the hand)
        body = S.RoundBox(c, [d * 0.5, h * 0.5, w * 0.5], 0.006, Rz)
        body = S.Subtract(body, S.RoundBox(c - Rz @ np.array([0, h * 0.5, 0]), [d * 0.4, 0.012, w * 0.45], 0.003, Rz), 0.002)
        parts.append((body, mat, 0.0))
        # handles: two loops rising to the fist
        for side in (-1, 1):
            p0 = top + Rz @ np.array([side * d * 0.25, 0.005, -w * 0.25])
            p1 = top + Rz @ np.array([side * d * 0.25, 0.005, w * 0.25])
            mid = np.array([0.0, -0.005, 0.0])
            parts.append((S.Union([(S.Capsule(p0, mid + np.array([0, 0, -0.012]), 0.0028), 0.0),
                                   (S.Capsule(mid + np.array([0, 0, -0.012]), mid + np.array([0, 0, 0.012]), 0.0028), 0.002),
                                   (S.Capsule(mid + np.array([0, 0, 0.012]), p1, 0.0028), 0.002)]), han, 0.0))
    return _mesh(name + "_mesh", parts, 0.0012, 2600, "plastic_bag_pink")


def star_map(name="star_map"):
    """'Map to the Stars' folded map: four panels in a zig-zag, a red title
    band, a teal and yellow route printed as raised strips."""
    parts = []
    n = 4
    pw = 0.11
    h = 0.30
    for i in range(n):
        z0 = -i * pw
        x_off = 0.004 * (1 if i % 2 else -1)
        c = np.array([0.003 + x_off, 0.04, z0 - pw * 0.5])
        a = math.radians(8 if i % 2 else -8)
        R = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
        panel = S.RoundBox(c, [0.0012, h * 0.5, pw * 0.5], 0.0008, R)
        parts.append((panel, "plastic_map_cream", 0.0))
        for side in (-1.0, 1.0):
            band = S.RoundBox(c + np.array([side * 0.0010, h * 0.40, 0]), [0.0006, h * 0.06, pw * 0.46], 0.0005, R)
            parts.append((band, "plastic_map_red", 0.0))
            for k in range(3):
                y = -h * 0.30 + k * h * 0.22 + (i * 0.013)
                road = S.RoundBox(c + np.array([side * 0.0011, y, 0]), [0.0005, 0.004, pw * 0.48], 0.0003, R)
                parts.append((road, "plastic_map_yellow" if k % 2 else "plastic_map_teal", 0.0))
    return _mesh(name + "_mesh", parts, 0.0007, 1600, "plastic_map_cream")


BUILDERS = {
    "camera_dslr": lambda: camera("camera_dslr", tele=False),
    "camera_telephoto": lambda: camera("camera_telephoto", tele=True),
    "phone": phone,
    "coffee_cup": coffee_cup,
    "shopping_bags": shopping_bags,
    "star_map": star_map,
}


def build(name):
    """Root empty named like the file, the mesh as its child, AO colours."""
    root = U.new_empty(name, (0, 0, 0), size=0.05)
    o = BUILDERS[name]()
    o.parent = root
    ao = BK.bake_ao([o], samples=32, distance=0.05)
    BK.write_colours(o, ao[o.name], np.full(len(o.data.vertices), 0.05, np.float32), wear_gain=6.0)
    return root, o
