"""Street props for the Boulevard.  Origin at ground centre, +Y is the front."""

import math

from mathutils import Vector

from .common import rng

# --------------------------------------------------------------------------- #
# Palms
# --------------------------------------------------------------------------- #

def _palm(b, height, trunk_r, frond_len, fronds, seed, lean=(0.45, 0.2)):
    r = rng(seed)
    # trunk: swept tube along a gently curved path with alternating ring bulges
    rings = max(10, int(height / 0.32))
    pts = []
    for i in range(rings + 1):
        t = i / rings
        # ease-in curve so the base is vertical and the top leans
        lx = lean[0] * t * t
        ly = lean[1] * t * t
        pts.append(Vector((lx, ly, t * height)))
    top = pts[-1]

    def taper(t):
        k = int(round(t * rings))
        bulge = 1.0 if k % 2 == 0 else 0.84
        return (1.0 - 0.38 * t) * bulge

    b.tube(pts, trunk_r, "palm_trunk", sides=8, cap=True, taper=taper)
    # crown knob the fronds grow from
    b.sphere(trunk_r * 1.35, top + Vector((0, 0, 0.05)), "palm_trunk", segments=10, rings=6)
    # fronds: V-folded tapered strips along a drooping arc
    n = fronds
    base_yaw = r.uniform(0, math.pi * 2)
    for i in range(n):
        yaw = base_yaw + 2 * math.pi * i / n + r.uniform(-0.15, 0.15)
        length = frond_len * r.uniform(0.85, 1.1)
        rise = r.uniform(0.25, 0.55)                     # how much it points up first
        droop = r.uniform(0.35, 0.65)                    # tip droop below the crown
        w_max = frond_len * r.uniform(0.20, 0.26)
        fold = w_max * 0.35
        segs = 7
        grid = []
        for k in range(segs + 1):
            t = k / segs
            # quadratic bezier in the frond's vertical plane: out and up, then down
            p0 = Vector((0, 0, 0))
            p1 = Vector((length * 0.5, 0, length * rise))
            p2 = Vector((length * 0.98, 0, -length * droop))
            p = (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t * t * p2
            w = w_max * math.sin(math.pi * (0.12 + 0.88 * t)) ** 0.8
            w *= 1.0 + (0.18 if k % 2 == 0 else -0.18) * (t > 0.1)   # serrated edge
            w = max(w, 0.06)
            # local frame rotated by yaw; the V fold keeps the spine above the edges
            c, s = math.cos(yaw), math.sin(yaw)
            def W(x, y, z):
                return top + Vector((x * c - y * s, x * s + y * c, z + 0.1))
            grid.append([W(p.x, -w / 2, p.z - fold), W(p.x, 0, p.z), W(p.x, w / 2, p.z - fold)])
        b.mesh_from_grid(grid, "palm_leaf")
    # a few coconuts tucked under the crown
    for i in range(3):
        a = base_yaw + 2.1 * i + 0.4
        b.sphere(trunk_r * 0.55, top + Vector((math.cos(a) * trunk_r * 1.1, math.sin(a) * trunk_r * 1.1, -0.05)),
                 "wood", segments=8, rings=5)


def palm_tree_tall(b):
    _palm(b, height=7.1, trunk_r=0.26, frond_len=3.4, fronds=9, seed="palm_tall", lean=(0.55, 0.25))


def palm_tree_short(b):
    _palm(b, height=3.1, trunk_r=0.30, frond_len=2.3, fronds=8, seed="palm_short", lean=(0.3, -0.15))


# --------------------------------------------------------------------------- #
# Street furniture
# --------------------------------------------------------------------------- #

def street_lamp(b):
    """4.5 m double headed lamp: arms reach out along +X and -X."""
    b.cylinder(0.24, 0.10, (0, 0, 0.05), "dark_metal", segments=12, bevel=0.02)
    b.cylinder(0.17, 0.5, (0, 0, 0.10 + 0.25), "dark_metal", segments=12, radius2=0.10, bevel=0.02)
    b.cylinder(0.065, 3.5, (0, 0, 0.6 + 1.75), "dark_metal", segments=10, bevel=0.0)
    b.cylinder(0.09, 0.14, (0, 0, 4.1 + 0.07), "dark_metal", segments=10, bevel=0.02)
    b.sphere(0.09, (0, 0, 4.42), "dark_metal", segments=10, rings=6)
    for sx in (-1, 1):
        # curved arm from the pole top out to the lamp head
        pts = []
        for k in range(6):
            t = k / 5
            pts.append(Vector((sx * 1.0 * math.sin(t * math.pi / 2), 0, 4.0 + 0.32 * math.sin(t * math.pi / 2) ** 0.5 if k else 4.0)))
        pts[0] = Vector((0, 0, 4.0))
        pts[-1] = Vector((sx * 1.0, 0, 4.32))
        b.tube(pts, 0.035, "dark_metal", sides=8, cap=True)
        # hanging lantern head
        hx = sx * 1.0
        b.box((0.34, 0.34, 0.08), (hx, 0, 4.28), "dark_metal", bevel=0.02, segments=2)
        b.box((0.28, 0.28, 0.28), (hx, 0, 4.10), "white", bevel=0.05, segments=2)
        b.box((0.22, 0.22, 0.05), (hx, 0, 3.94), "dark_metal", bevel=0.012, segments=1)


def bench(b):
    """1.8 m park bench facing +Y (back rest on the -Y side)."""
    tilt = math.radians(12)
    for sx in (-1, 1):
        b.box((0.08, 0.52, 0.42), (sx * 0.78, 0.0, 0.21), "dark_metal", bevel=0.02, segments=2)
        b.box((0.08, 0.06, 0.52), (sx * 0.78, -0.28, 0.42 + 0.26), "dark_metal", rot=(tilt, 0, 0), bevel=0.012, segments=1)
    for y in (-0.16, 0.0, 0.16):
        b.box((1.8, 0.13, 0.05), (0, y, 0.445), "wood", bevel=0.015, segments=1)
    for z in (0.60, 0.79):
        dy = -0.28 - (z - 0.42) * math.tan(tilt)
        b.box((1.8, 0.05, 0.13), (0, dy, z), "wood", rot=(tilt, 0, 0), bevel=0.015, segments=1)


def cafe_table_set(b):
    """Round bistro table with two chairs facing each other along X."""
    b.cylinder(0.42, 0.04, (0, 0, 0.72), "white", segments=20, bevel=0.012)
    b.cylinder(0.035, 0.66, (0, 0, 0.04 + 0.33), "chrome", segments=8, bevel=0)
    b.cylinder(0.24, 0.04, (0, 0, 0.02), "chrome", segments=16, radius2=0.18, bevel=0.01)
    for sx in (-1, 1):
        cx = sx * 0.72
        b.box((0.44, 0.44, 0.05), (cx, 0, 0.45), "red", bevel=0.02, segments=2)
        for dx in (-0.18, 0.18):
            for dy in (-0.18, 0.18):
                b.cylinder(0.018, 0.43, (cx + dx, dy, 0.215), "dark_metal", segments=6, bevel=0)
        # back rest on the outer side, leaning away from the table
        bx = cx + sx * 0.2
        lean = (0, -sx * math.radians(10), 0)
        b.box((0.05, 0.42, 0.42), (bx + sx * 0.02, 0, 0.47 + 0.22), "red", rot=lean, bevel=0.02, segments=2)
        for dy in (-0.18, 0.18):
            b.cylinder(0.018, 0.26, (bx - sx * 0.01, dy, 0.47 + 0.12), "dark_metal", segments=6, rot=lean, bevel=0)


def trash_can(b):
    b.cylinder(0.30, 0.82, (0, 0, 0.41), "dark_metal", segments=16, bevel=0.03)
    b.cylinder(0.315, 0.07, (0, 0, 0.30), "chrome", segments=16, bevel=0.01)
    b.cylinder(0.33, 0.06, (0, 0, 0.82 + 0.03), "chrome", segments=16, bevel=0.015)
    b.cylinder(0.31, 0.12, (0, 0, 0.88 + 0.06), "dark_metal", segments=16, radius2=0.26, bevel=0.02)
    b.cylinder(0.17, 0.03, (0, 0, 1.0), "asphalt_edge", segments=12, bevel=0.0)


def planter_box(b):
    b.box((1.2, 0.5, 0.48), (0, 0, 0.24), "wood", bevel=0.03, segments=2)
    b.box((1.26, 0.56, 0.06), (0, 0, 0.48), "cream", bevel=0.015, segments=1)
    b.box((1.12, 0.42, 0.04), (0, 0, 0.49), "soil", bevel=0)
    r = rng("planter")
    for i, (x, y, rad) in enumerate(((-0.32, 0.0, 0.30), (0.05, 0.05, 0.34), (0.38, -0.04, 0.28))):
        b.sphere(rad, (x, y, 0.5 + rad * 0.75), "bush", segments=10, rings=6,
                 scale=(1.0 + r.uniform(-0.1, 0.15), 0.85, 0.75))


def fire_hydrant(b):
    b.cylinder(0.18, 0.07, (0, 0, 0.035), "dark_metal", segments=12, bevel=0.015)
    b.cylinder(0.145, 0.56, (0, 0, 0.07 + 0.28), "red", segments=12, bevel=0.02)
    b.cylinder(0.175, 0.10, (0, 0, 0.63 + 0.05), "red", segments=12, radius2=0.13, bevel=0.015)
    b.cylinder(0.13, 0.17, (0, 0, 0.73 + 0.085), "red", segments=12, radius2=0.05, bevel=0.015)
    b.cylinder(0.155, 0.05, (0, 0, 0.36), "chrome", segments=12, bevel=0.01)
    for sx in (-1, 1):
        b.cylinder(0.06, 0.16, (sx * 0.19, 0, 0.42), "red", segments=8, axis="X", bevel=0.012)
        b.cylinder(0.068, 0.045, (sx * 0.28, 0, 0.42), "chrome", segments=8, axis="X", bevel=0.01)
    b.cylinder(0.08, 0.17, (0, 0.20, 0.40), "red", segments=8, axis="Y", bevel=0.012)
    b.cylinder(0.088, 0.05, (0, 0.30, 0.40), "chrome", segments=8, axis="Y", bevel=0.012)


def newspaper_box(b):
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box((0.06, 0.06, 0.22), (sx * 0.2, sy * 0.17, 0.11), "dark_metal", bevel=0.01, segments=1)
    b.box((0.50, 0.44, 0.80), (0, 0, 0.22 + 0.40), "sky", bevel=0.03, segments=2)
    b.box((0.52, 0.46, 0.06), (0, 0, 1.02 + 0.03), "dark_metal", bevel=0.015, segments=1)
    # window with a frame on the front, coin slot beside it
    b.box((0.40, 0.04, 0.46), (0, 0.22, 0.72), "dark_metal", bevel=0.008, segments=1)
    b.box((0.34, 0.03, 0.40), (0, 0.245, 0.72), "glass", bevel=0)
    b.box((0.12, 0.03, 0.08), (0.12, 0.23, 0.36), "chrome", bevel=0.006, segments=1)


def velvet_rope_stanchion(b):
    """Two chrome posts 1.5 m apart along X with a sagging red rope."""
    tops = []
    for sx in (-1, 1):
        x = sx * 0.75
        b.cylinder(0.19, 0.03, (x, 0, 0.015), "chrome", segments=14, bevel=0.008)
        b.cylinder(0.12, 0.07, (x, 0, 0.03 + 0.035), "chrome", segments=14, radius2=0.045, bevel=0.01)
        b.cylinder(0.028, 0.86, (x, 0, 0.10 + 0.43), "chrome", segments=10, bevel=0)
        b.cylinder(0.05, 0.04, (x, 0, 0.96 + 0.02), "chrome", segments=10, bevel=0.01)
        b.sphere(0.055, (x, 0, 1.03), "chrome", segments=10, rings=6)
        tops.append(Vector((x, 0, 0.98)))
    pts = []
    for k in range(13):
        t = k / 12
        x = tops[0].x + (tops[1].x - tops[0].x) * t
        z = 0.98 - 0.26 * math.sin(math.pi * t) + 0.0
        pts.append(Vector((x - (0.05 if k == 0 else -0.05 if k == 12 else 0) * 0, 0, z)))
    pts[0] = Vector((-0.69, 0, 0.97))
    pts[-1] = Vector((0.69, 0, 0.97))
    b.tube(pts, 0.035, "red", sides=8, cap=True)
    for sx in (-1, 1):
        b.cylinder(0.045, 0.06, (sx * 0.70, 0, 0.97), "chrome", segments=8, axis="X", bevel=0.01)


def bus_stop_shelter(b):
    """4 m shelter: open towards +Y (the road), glass back wall on -Y, bench inside."""
    L, D, H = 4.0, 1.5, 2.5
    for sx in (-1, 1):
        for y in (-D / 2 + 0.05, D / 2 - 0.05):
            b.box((0.09, 0.09, H - 0.08), (sx * (L / 2 - 0.08), y, (H - 0.08) / 2), "dark_metal", bevel=0.012, segments=1)
    b.box((L, D, 0.10), (0, 0, H - 0.05), "dark_metal", bevel=0.02, segments=2)
    b.box((L + 0.1, D + 0.1, 0.06), (0, 0, H + 0.03), "white", bevel=0.015, segments=1)
    b.box((L, 0.05, 0.28), (0, D / 2 + 0.0, H - 0.1 - 0.14), "sky", bevel=0.01, segments=1)     # fascia
    # back and side glass walls with frames
    b.box((L - 0.3, 0.06, 1.55), (0, -D / 2 + 0.05, 0.62 + 0.775), "dark_metal", bevel=0.008, segments=1)
    b.box((L - 0.4, 0.03, 1.45), (0, -D / 2 + 0.09, 0.62 + 0.775), "glass", bevel=0)
    for sx in (-1, 1):
        b.box((0.06, D - 0.3, 1.55), (sx * (L / 2 - 0.08), 0, 0.62 + 0.775), "dark_metal", bevel=0.008, segments=1)
        b.box((0.03, D - 0.4, 1.45), (sx * (L / 2 - 0.08 - 0.04 * sx * sx), 0, 0.62 + 0.775), "glass", bevel=0)
    # ad panel on the -X side (empty white) and a stop sign on the +X front post
    b.box((0.05, 1.1, 1.6), (-L / 2 - 0.02, 0, 0.6 + 0.8), "dark_metal", bevel=0.008, segments=1)
    b.box((0.03, 0.95, 1.45), (-L / 2 - 0.06, 0, 0.6 + 0.8), "white", bevel=0)
    b.box((0.44, 0.05, 0.44), (L / 2 - 0.08, D / 2 + 0.03, 2.05), "sky", bevel=0.01, segments=1)
    b.box((0.36, 0.02, 0.36), (L / 2 - 0.08, D / 2 + 0.065, 2.05), "white", bevel=0)
    # bench
    b.box((2.4, 0.42, 0.07), (0, -0.25, 0.47), "wood", bevel=0.015, segments=1)
    for sx in (-1, 1):
        b.box((0.08, 0.36, 0.44), (sx * 1.05, -0.25, 0.22), "dark_metal", bevel=0.01, segments=1)


def billboard_roof(b):
    """Angled billboard on a rooftop frame.  Face material is pal_billboard with a 0..1 UV."""
    W, H = 4.0, 2.0
    tilt = math.radians(10)
    rot = (tilt, 0, 0)
    cz = 1.3 + H / 2
    cy = -0.2
    b.box((W + 0.2, 0.12, H + 0.2), (0, cy - 0.1, cz), "dark_metal", rot=rot, bevel=0.02, segments=2)
    faces = b.box((W, 0.05, H), (0, cy + 0.0, cz), "billboard", rot=rot, bevel=0)
    # UV for the +Y face (the one you look at): u along X, v up the tilted panel
    front = [f for f in faces if f.normal.y > 0.7]
    up = Vector((0, -math.sin(tilt), math.cos(tilt)))
    centre = Vector((0, cy, cz))
    b.set_face_uvs(front, lambda co: (co.x / W + 0.5, (co - centre).dot(up) / H + 0.5))
    # posts, braces and a catwalk with lamps
    for sx in (-1, 1):
        x = sx * (W / 2 - 0.4)
        b.box((0.12, 0.12, 1.4), (x, cy + 0.15, 0.7), "dark_metal", bevel=0.012, segments=1)
        b.box((0.08, 0.08, 2.9), (x, cy - 1.0, 1.45), "dark_metal", rot=(math.radians(-35), 0, 0), bevel=0.01, segments=1)
    b.box((W + 0.2, 0.5, 0.06), (0, cy + 0.35, 1.25), "dark_metal", bevel=0.012, segments=1)
    for x in (-1.3, 0.0, 1.3):
        b.box((0.12, 0.12, 0.12), (x, cy + 0.55, 1.34), "dark_metal", bevel=0.01, segments=1)
        b.box((0.22, 0.10, 0.16), (x, cy + 0.55, 1.49), "white", bevel=0.015, segments=1)


def sidewalk_sign_a(b):
    """A-frame pavement sign, 1 m tall, front board faces +Y."""
    tilt = math.radians(16)
    for sy in (-1, 1):
        rot = (-sy * tilt, 0, 0)
        y = sy * 0.23
        z = 0.5
        b.box((0.62, 0.035, 0.96), (0, y, z), "dark_metal", rot=rot, bevel=0.008, segments=1)
        b.box((0.52, 0.02, 0.80), (0, y + sy * 0.022, z - 0.03), "cream", rot=rot, bevel=0)
    b.cylinder(0.025, 0.66, (0, 0, 0.98), "dark_metal", segments=8, axis="X", bevel=0)


GENERATORS = {
    "palm_tree_tall": palm_tree_tall,
    "palm_tree_short": palm_tree_short,
    "street_lamp": street_lamp,
    "bench": bench,
    "cafe_table_set": cafe_table_set,
    "trash_can": trash_can,
    "planter_box": planter_box,
    "fire_hydrant": fire_hydrant,
    "newspaper_box": newspaper_box,
    "velvet_rope_stanchion": velvet_rope_stanchion,
    "bus_stop_shelter": bus_stop_shelter,
    "billboard_roof": billboard_roof,
    "sidewalk_sign_a": sidewalk_sign_a,
}
