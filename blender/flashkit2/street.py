"""Road and sidewalk pieces (16 m along X). Cross-section in docs/art/ASSET_SPEC.md.

blvd_road_16m: y in [-15, 15], road surface z = 0 (with a gentle camber and wheel ruts that are periodic
over the 16 m, so pieces tile), the median |y| < 2 raised and planted.
blvd_sidewalk_16m: y in [-3, 3] local, kerb face at +3 (toward the road), building line at -3, top at
z = 0.15. Tree pits at x = -4 and +4, 1.2 m from the kerb face (Godot plants palms there).
"""

import math

from mathutils import Vector, noise

from .core import Builder, circle, rng, rounded_rect, star_points
from . import plants

L = 16.0
HALF = L / 2
KERB_Y = 15.0
MEDIAN = 2.0
SW_TOP = 0.15


# --------------------------------------------------------------------------- #
# Height of the road surface (periodic in x over 16 m)
# --------------------------------------------------------------------------- #

def _pnoise(x, y, freq, seed):
    """Noise periodic in x with period L: x is mapped onto a circle."""
    a = 2 * math.pi * x / L
    R = freq * L / (2 * math.pi)
    return noise.noise(Vector((math.cos(a) * R + seed, math.sin(a) * R - seed, y * freq + seed * 0.5)))


def road_z(x, y):
    ay = abs(y)
    if ay < MEDIAN:
        return 0.0
    z = 0.006 * _pnoise(x, y, 0.22, 3.1) + 0.0025 * _pnoise(x, y, 0.8, 7.7)
    # wheel ruts: two shallow grooves per lane
    for lane_c in (3.75, 7.25, 10.75):
        for off in (-0.85, 0.85):
            d = ay - (lane_c + off)
            z -= 0.005 * math.exp(-(d / 0.35) ** 2)
    # gutter pan falls toward the kerb
    if ay > 14.55:
        z -= 0.028 * ((ay - 14.55) / 0.45) ** 1.3
    return z


def lane_grime(x, y):
    """Authored grime on the asphalt: oily lane centres, dirt near kerbs and the median."""
    ay = abs(y)
    g = 0.0
    for lane_c in (3.75, 7.25, 10.75):
        d = ay - lane_c
        g += 0.28 * math.exp(-(d / 0.35) ** 2) * (0.6 + 0.4 * _pnoise(x, y, 0.5, 2.0))
    g += 0.15 * math.exp(-((ay - 13.75) / 0.9) ** 2) * (0.5 + 0.5 * _pnoise(x, y, 0.4, 5.0))   # parking lane
    g += 0.5 * math.exp(-max(0.0, 15.0 - ay) / 0.35)                                            # gutter
    g += 0.35 * math.exp(-max(0.0, ay - 2.0) / 0.3)                                             # median kerb
    return min(1.0, g)


# --------------------------------------------------------------------------- #
# Decals
# --------------------------------------------------------------------------- #

def paint_line(b, x0, x1, y, width, seed, mat="paint_white", worn="paint_whiteworn", lift=0.005, wear=0.35,
               along=0.3, zfn=None):
    """A painted line along X, broken into worn stretches with ragged edges."""
    zfn = zfn or road_z
    r = rng(seed)
    x = x0
    while x < x1 - 0.05:
        seg = min(x1 - x, r.uniform(0.6, 2.2))
        m = worn if r.random() < wear else mat
        n = max(2, int(seg / along))
        top, bot = [], []
        for i in range(n + 1):
            xx = x + seg * i / n
            top.append((xx, y + width / 2 + r.uniform(-0.012, 0.008)))
            bot.append((xx, y - width / 2 + r.uniform(-0.008, 0.012)))
        pts = bot + list(reversed(top))
        vs = b.decal(b.poly([(px, py) for px, py in pts], m, z=0.0))
        for v in vs:
            v.co.z = zfn(v.co.x, v.co.y) + lift
        gap = r.uniform(0.02, 0.18) if r.random() < 0.5 else 0.01
        x += seg + gap


def paint_bar(b, cx, cy, sx, sy, seed, mat="paint_white", worn="paint_whiteworn", lift=0.005, wear=0.3):
    """A painted rectangle (crosswalk bars, stop lines) with ragged edges and worn bites."""
    r = rng(seed)
    nx = max(2, int(sx / 0.35))
    ny = max(2, int(sy / 0.35))
    pts = []
    for i in range(nx):
        pts.append((cx - sx / 2 + sx * i / nx, cy - sy / 2 + r.uniform(-0.01, 0.015)))
    for j in range(ny):
        pts.append((cx + sx / 2 + r.uniform(-0.015, 0.01), cy - sy / 2 + sy * j / ny))
    for i in range(nx):
        pts.append((cx + sx / 2 - sx * i / nx, cy + sy / 2 + r.uniform(-0.015, 0.01)))
    for j in range(ny):
        pts.append((cx - sx / 2 + r.uniform(-0.01, 0.015), cy + sy / 2 - sy * j / ny))
    vs = b.decal(b.poly(pts, mat, z=0.0))
    for v in vs:
        v.co.z = road_z(v.co.x, v.co.y) + lift
    # worn bites: patches of the worn colour on top
    for k in range(r.randint(1, 3)):
        bx = cx + r.uniform(-sx / 2, sx / 2) * 0.8
        by = cy + r.uniform(-sy / 2, sy / 2) * 0.8
        rad = r.uniform(0.08, 0.25) * min(1.0, min(sx, sy) * 2)
        bp = [(bx + px * r.uniform(0.7, 1.3), by + py * r.uniform(0.7, 1.3)) for px, py in circle(9, rad)]
        bp = [(min(max(px, cx - sx / 2 + 0.01), cx + sx / 2 - 0.01), min(max(py, cy - sy / 2 + 0.01), cy + sy / 2 - 0.01))
              for px, py in bp]
        vs = b.decal(b.poly(bp, worn if r.random() < 0.7 else "asphalt_road", z=0.0))
        for v in vs:
            v.co.z = road_z(v.co.x, v.co.y) + lift + 0.0015


def blob_decal(b, cx, cy, rad, mat, seed, lift=0.004, n=12, squash=1.0, zfn=road_z):
    r = rng(seed)
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        rr = rad * (0.75 + 0.5 * r.random())
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr * squash))
    vs = b.decal(b.poly(pts, mat))
    for v in vs:
        v.co.z = zfn(v.co.x, v.co.y) + lift
    return vs


def patch(b, x0, y0, x1, y1, seed, mat="asphalt_patch", seal=True, lift=0.006):
    """Repair patch: a slightly raised asphalt rectangle with a ragged outline and a tar-sealed edge."""
    r = rng(seed)
    pts = []
    step = 0.4
    w, h = x1 - x0, y1 - y0
    nx, ny = max(2, int(w / step)), max(2, int(h / step))
    for i in range(nx):
        pts.append((x0 + w * i / nx, y0 + r.uniform(-0.03, 0.03)))
    for j in range(ny):
        pts.append((x1 + r.uniform(-0.03, 0.03), y0 + h * j / ny))
    for i in range(nx):
        pts.append((x1 - w * i / nx, y1 + r.uniform(-0.03, 0.03)))
    for j in range(ny):
        pts.append((x0 + r.uniform(-0.03, 0.03), y1 - h * j / ny))
    # build as a small grid so it follows the road height
    vs = b.decal(b.poly(pts, mat))
    for v in vs:
        v.co.z = road_z(v.co.x, v.co.y) + lift
    if seal and r.random() < 0.6:
        ring = pts + [pts[0]]
        sw = [r.uniform(0.025, 0.05) for _ in ring]
        vs = b.decal(b.ribbon([(px, py, road_z(px, py) + lift + 0.002) for px, py in ring], 0.07, "asphalt_seal",
                              widths=sw))
    return vs


def tar_snake(b, start, heading, length, seed, width=0.07, lift=0.007, clamp_y=None, turn=0.25):
    r = rng(seed)
    x, y = start
    a = heading
    pts = [(x, y)]
    step = 0.25
    for i in range(int(length / step)):
        a += r.gauss(0, turn)
        a = heading + max(-0.9, min(0.9, a - heading))
        x += math.cos(a) * step
        y += math.sin(a) * step
        if abs(x) > HALF - 0.05:
            break
        if clamp_y and not (clamp_y[0] < abs(y) < clamp_y[1]):
            break
        pts.append((x, y))
    if len(pts) < 3:
        return
    ws = [width * r.uniform(0.7, 1.4) for _ in pts]
    ws[0] *= 0.4
    ws[-1] *= 0.4
    b.decal(b.ribbon([(px, py, road_z(px, py) + lift) for px, py in pts], width, "asphalt_seal", widths=ws))


def manhole(b, cx, cy, seed, z=None, r_cover=0.34, kind="round"):
    """Cast-iron cover with a raised pattern, sitting in a concrete collar, flush with the surface."""
    zz = road_z(cx, cy) if z is None else z
    rr = rng(seed)
    with b.at((cx, cy, zz), rz=rr.uniform(0, math.pi)):
        if kind == "round":
            b.cyl(r_cover + 0.16, 0.02, (0, 0, -0.012), "concrete_grey", n=16, bevel=0)
            b.cyl(r_cover + 0.03, 0.02, (0, 0, -0.008), "metal_iron", n=18, bevel=0.006, seg=1)
            for k, rad in enumerate((0.12, 0.24)):
                b.ring(rad - 0.014, rad + 0.014, 0.0, 0.02, (0, 0, 0), "metal_iron", n=14)
            for i in range(8):
                a = i * math.pi / 4
                b.box((0.3, 0.02, 0.01), (math.cos(a) * 0.17, math.sin(a) * 0.17, 0.016), "metal_iron", bevel=0,
                      rot=(0, 0, a))
            b.cyl(0.05, 0.012, (0, 0, 0.012), "metal_iron", n=8, bevel=0)
        else:
            b.box((0.9, 0.62, 0.02), (0, 0, -0.006), "concrete_grey", bevel=0.006, seg=1)
            b.box((0.72, 0.46, 0.02), (0, 0, -0.002), "metal_iron", bevel=0.005, seg=1)
            for i in range(6):
                b.box((0.66, 0.022, 0.008), (0, -0.19 + i * 0.076, 0.012), "metal_iron", bevel=0)


def storm_drain(b, cx, cy, side, seed):
    """Grated inlet in the gutter pan."""
    z = road_z(cx, cy)
    with b.at((cx, cy, z)):
        b.box((1.1, 0.5, 0.02), (0, 0, -0.012), "concrete_grey", bevel=0.006, seg=1)
        b.box((0.92, 0.36, 0.02), (0, 0, -0.008), "metal_iron", bevel=0.004, seg=1)
        for i in range(8):
            b.box((0.04, 0.32, 0.012), (-0.385 + i * 0.11, 0, 0.004), "metal_iron", bevel=0)


# --------------------------------------------------------------------------- #
# Median planting
# --------------------------------------------------------------------------- #

def kerb_sweep(b, x0, x1, prof_yz, mat_runs, seed, step=1.0):
    """Sweep a kerb cross-section (closed polygon in (y, z)) along X from x0 to x1.
    ``mat_runs`` = [(xa, xb, material), ...] covering [x0, x1]; each run is its own closed piece."""
    out = []
    for xa, xb, mat in mat_runs:
        xa, xb = max(xa, x0), min(xb, x1)
        if xb - xa < 0.02:
            continue
        n = max(1, int(round((xb - xa) / step)))
        path = [(xa + (xb - xa) * i / n, 0.0, 0.0) for i in range(n + 1)]
        # sweep side vector for a +X path is -Y, so s = -y
        prof = [(-y, z) for y, z in prof_yz]
        out.append(b.sweep(prof, path, mat))
    return out


def bullnose(y_back, y_front, z_bot, z_top, r=0.05, batter=0.012, n=4):
    """Kerb section: back-bottom, front-bottom, battered face, rounded nose, flat top back."""
    sgn = 1 if y_front > y_back else -1
    pts = [(y_back, z_bot), (y_front, z_bot), (y_front - sgn * batter, z_top - r)]
    cy, cz = y_front - sgn * (batter + r), z_top - r
    for i in range(1, n + 1):
        a = (math.pi / 2) * i / n
        pts.append((cy + sgn * r * math.cos(a), cz + r * math.sin(a)))
    pts.append((y_back, z_top))
    if sgn < 0:
        pts.reverse()
    return pts


def median(b, x0, x1, seed, gap=None):
    """Raised planted median between x0 and x1 (|y| < 2): kerbs, mounded mulch, groundcover mats,
    rounded flowering shrubs, agaves, grasses and river stones. The centre line stays low for palms."""
    r = rng(seed)
    ktop = 0.17
    for side in (-1, 1):
        prof = bullnose(side * 1.72, side * 2.0, -0.03, ktop, r=0.05)
        kerb_sweep(b, x0, x1, prof, [(x0, x1, "concrete_kerb")], seed + str(side))

    def mound(xx, yy):
        k = max(0.0, 1 - (abs(yy) / 1.75) ** 2)
        return 0.14 + 0.07 * k + 0.012 * _pnoise(xx, yy, 1.3, 4.0)

    nx = max(1, int(round((x1 - x0) / 0.5)))
    xs = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)]
    ys = [-1.74 + 3.48 * j / 7 for j in range(8)]
    vs = b.grid_lines(xs, ys, 0.0, "soil_mulch", zfn=mound)
    b.grime(vs, 0.3)
    # groundcover cushions along both planting bands
    x = x0 + r.uniform(0.4, 0.9)
    while x < x1 - 0.5:
        side = r.choice((-1, 1))
        y = side * r.uniform(0.9, 1.3)
        plants.cushion(b, (x, y, mound(x, y) - 0.03), r.uniform(0.42, 0.58), f"{seed}gc{x:.1f}",
                       greens=r.choice(("ivy", "ivy", "shrub")),
                       flowers=r.choice((None, None, "foliage_flowerpurple", "foliage_flowerwhite")))
        x += r.uniform(0.9, 1.4)
    # rounded flowering shrubs, agaves and grasses, alternating sides; the centre stays low for palms
    x = x0 + r.uniform(0.5, 1.0)
    i = 0
    while x < x1 - 0.5:
        side = 1 if i % 2 == 0 else -1
        y = side * r.uniform(0.85, 1.2)
        z = mound(x, y) - 0.03
        kind = r.random()
        if kind < 0.55:
            rad = r.uniform(0.45, 0.6)
            plants.puff_bush(b, (x, y, z), rad, rad * r.uniform(1.0, 1.4), f"{seed}s{i}",
                             greens=r.choice(("shrub", "boxwood")),
                             flowers=r.choice((None, "foliage_flowerred", "foliage_floweryellow", "foliage_bougpink",
                                               "foliage_flowerorange")))
        elif kind < 0.78:
            plants.agave(b, x, y, z, r.uniform(0.42, 0.55), f"{seed}a{i}",
                         mat=r.choice(("foliage_agave", "foliage_succulent")))
        else:
            plants.grass_tuft(b, x, y, z, f"{seed}g{i}", n=7, h=0.45)
        if r.random() < 0.3:
            sx, sy = x + r.uniform(-0.5, 0.5), -side * r.uniform(0.3, 1.0)
            b.blob((sx, sy, mound(sx, sy) - 0.03), r.uniform(0.08, 0.14), "concrete_grey", seed=f"{seed}r{i}",
                   subdiv=0, amp=0.25, scale=(1.3, 1.0, 0.6))
        x += r.uniform(1.3, 1.9)
        i += 1


# --------------------------------------------------------------------------- #
# Road
# --------------------------------------------------------------------------- #

def _road_surface(b, seed, crosswalk=False):
    xs = [-HALF + i * 0.5 for i in range(int(L / 0.5) + 1)]
    for side in (-1, 1):
        ys = [2.0, 2.15, 2.3, 2.5, 2.75]
        y = 3.0
        while y < 14.5:
            ys.append(y)
            y += 0.5
        ys += [14.55, 14.75, 14.9, 15.05]
        ys = sorted(set(round(v, 3) for v in ys))
        ys_side = [side * v for v in ys]
        if side < 0:
            ys_side = list(reversed(ys_side))
        asph = [v for v in ys_side if abs(v) <= 14.551]
        gut = [v for v in ys_side if abs(v) >= 14.549]
        vs = b.grid_lines(xs, asph, 0.0, "asphalt_road", zfn=road_z)
        for v in vs:
            v[b.l_gadd] = lane_grime(v.co.x, v.co.y)
        vs = b.grid_lines(xs, gut, 0.0, "concrete_gutter", zfn=road_z)
        for v in vs:
            v[b.l_gadd] = 0.55 + 0.4 * max(0.0, (abs(v.co.y) - 14.55) / 0.5)


def _lane_paint(b, seed, skip=None):
    """Lane markings; ``skip`` = (xa, xb) range left clear (crosswalk)."""

    def runs(x0, x1):
        if not skip:
            return [(x0, x1)]
        out = []
        if x0 < skip[0]:
            out.append((x0, min(x1, skip[0])))
        if x1 > skip[1]:
            out.append((max(x0, skip[1]), x1))
        return out

    for side in (-1, 1):
        # double yellow beside the median kerb
        for k, yy in enumerate((2.22, 2.42)):
            for a, c in runs(-HALF, HALF):
                paint_line(b, a, c, side * yy, 0.1, f"{seed}y{side}{k}{a}", "paint_yellow", "paint_yellowworn",
                           wear=0.4)
        # dashed lane lines: 3 m dash, 5 m gap, period 8 m
        for k, yy in enumerate((5.5, 9.0)):
            for cx in (-4.0, 4.0):
                for a, c in runs(cx - 1.5, cx + 1.5):
                    paint_line(b, a, c, side * yy, 0.12, f"{seed}d{side}{k}{cx}{a}", wear=0.5)
        # parking lane edge and stall ticks every 16/3 m
        for a, c in runs(-HALF, HALF):
            paint_line(b, a, c, side * 12.5, 0.1, f"{seed}p{side}{a}", wear=0.45)
        for i, tx in enumerate((-L / 3, 0.0, L / 3)):
            if skip and skip[0] - 0.3 < tx < skip[1] + 0.3:
                continue
            paint_bar(b, tx, side * 13.2, 0.1, 1.3, f"{seed}t{side}{i}", wear=0.5)


def _road_wear(b, seed, avoid=None):
    r = rng(seed)
    # repair patches: a utility trench across two lanes, pothole fills, one big overlay
    side = r.choice((-1, 1))
    tx = r.uniform(-5, 3)
    if not (avoid and avoid[0] - 1 < tx < avoid[1] + 1):
        y0, y1 = sorted((side * 3.4, side * 10.2))
        patch(b, tx, y0, tx + 0.75, y1, f"{seed}tr", "asphalt_patch")
    for i in range(5):
        px = r.uniform(-7.3, 6.5)
        py = r.choice((-1, 1)) * r.uniform(3.0, 13.8)
        if avoid and avoid[0] - 1.2 < px < avoid[1] + 0.5:
            continue
        w, h = r.uniform(0.5, 1.4), r.uniform(0.4, 1.0)
        patch(b, px, py - h / 2, px + w, py + h / 2, f"{seed}p{i}", r.choice(("asphalt_patch", "asphalt_patchold")))
    bx = r.uniform(-6, 1)
    by = r.choice((-1, 1))
    y0, y1 = sorted((by * 6.2, by * 8.6))
    if not (avoid and avoid[0] - 4 < bx < avoid[1] + 1):
        patch(b, bx, y0, bx + 4.2, y1, f"{seed}big", "asphalt_patchold", lift=0.0055)
    # tar snakes: mostly along the lanes, some wandering
    for i in range(14):
        sx = r.uniform(-7.5, 7.0)
        sy = r.choice((-1, 1)) * r.uniform(2.8, 14.2)
        head = r.choice((0.0, math.pi)) + r.gauss(0, 0.5) if r.random() < 0.7 else r.uniform(0, 2 * math.pi)
        tar_snake(b, (sx, sy), head, r.uniform(1.2, 4.5), f"{seed}ts{i}", width=r.uniform(0.05, 0.1),
                  clamp_y=(2.6, 14.4))
    # long sealed joint along the lane line (where paving passes met)
    js = r.choice((-1, 1))
    tar_snake(b, (-HALF + 0.05, js * 9.25), 0.0, L - 0.2, f"{seed}joint", width=0.06, turn=0.04, clamp_y=(2.6, 14.4))
    # oil drips in the parking lane and lane centres
    for i in range(12):
        ox = r.uniform(-7.5, 7.5)
        if avoid and avoid[0] - 0.5 < ox < avoid[1] + 0.5:
            continue
        lane = r.choice((3.75, 7.25, 10.75, 13.75, 13.75))
        oy = r.choice((-1, 1)) * (lane + r.uniform(-0.3, 0.3))
        blob_decal(b, ox, oy, r.uniform(0.12, 0.32), "asphalt_oil", f"{seed}o{i}", squash=r.uniform(0.5, 0.9))
    # manholes and drains
    mx1 = -5.6 if avoid else r.uniform(-5, -2)
    mx2 = 6.1 if avoid else r.uniform(2, 6)
    my1 = r.choice((-1, 1)) * 7.25
    manhole(b, mx1, my1, f"{seed}mh1")
    ring = [(mx1 + math.cos(2 * math.pi * k / 14) * r.uniform(0.62, 0.72),
             my1 + math.sin(2 * math.pi * k / 14) * r.uniform(0.62, 0.72)) for k in range(14)]
    vs = b.decal(b.poly(ring, "asphalt_patchold"))
    for v in vs:
        v.co.z = road_z(v.co.x, v.co.y) + 0.004
    manhole(b, mx2, r.choice((-1, 1)) * r.choice((3.75, 10.75)), f"{seed}mh2", kind="rect")
    drains = []
    for side in (-1, 1):
        dx = r.uniform(-6, 6) if not avoid else 6.0
        storm_drain(b, dx, side * 14.78, side, f"{seed}sd{side}")
        drains.append((dx, side * 14.78))
    # v3: more varied repairs: an L-shaped utility cut, sealed sawcuts, fresh pothole fills, a ring round a manhole
    lx = -6.5 if not avoid else -7.0
    ly = r.choice((-1, 1))
    y0, y1 = sorted((ly * 11.4, ly * 13.9))
    patch(b, lx, y0, lx + 2.6, y0 + 0.55, f"{seed}L1", "asphalt_fresh")
    patch(b, lx + 2.05, y0, lx + 2.6, y1, f"{seed}L2", "asphalt_fresh")
    for i in range(4):
        px = r.uniform(-7.2, 6.8)
        if avoid and avoid[0] - 0.8 < px < avoid[1] + 0.3:
            continue
        py = r.choice((-1, 1)) * r.uniform(3.0, 13.5)
        s_ = r.uniform(0.3, 0.55)
        patch(b, px, py - s_ / 2, px + s_ * r.uniform(0.9, 1.4), py + s_ / 2, f"{seed}ph{i}", "asphalt_fresh", seal=False)
    for i in range(3):
        sx = r.uniform(-7.0, 4.0)
        if avoid and avoid[0] - 3.5 < sx < avoid[1]:
            continue
        sy = r.choice((-1, 1)) * r.uniform(3.2, 13.0)
        L_ = r.uniform(1.5, 3.5)
        b.decal(b.ribbon([(sx, sy, road_z(sx, sy) + 0.0065), (sx + L_, sy, road_z(sx + L_, sy) + 0.0065)], 0.025,
                         "asphalt_seal"))
    for i in range(12):
        sx = r.uniform(-7.5, 7.0)
        sy = r.choice((-1, 1)) * r.uniform(2.8, 14.2)
        if avoid and avoid[0] - 0.5 < sx < avoid[1] + 0.5:
            continue
        tar_snake(b, (sx, sy), r.uniform(0, 2 * math.pi), r.uniform(0.8, 2.8), f"{seed}tx{i}",
                  width=r.uniform(0.04, 0.07), clamp_y=(2.6, 14.4), turn=0.45)
    return drains


def road_wet(x, y, z, seed=0.0):
    """Wetness on the road (0 dry .. 1 soaked): damp gutters, puddle hollows in the parking lane and by the
    median kerb, a few in the wheel ruts."""
    ay = abs(y)
    w = 0.0
    if ay > 14.4:
        w = max(w, 0.85 * min(1.0, (ay - 14.4) / 0.45) ** 0.8)
    n = _pnoise(x, y, 0.42, 21.0 + seed)
    if 12.6 < ay < 14.5:
        w = max(w, 0.9 * max(0.0, n - 0.18) / 0.5)
    if 2.0 < ay < 3.2:
        w = max(w, 0.7 * max(0.0, n - 0.25) / 0.5 * (1.0 - (ay - 2.0) / 1.2))
    for lane_c in (3.75, 7.25, 10.75):
        for off in (-0.85, 0.85):
            d = ay - (lane_c + off)
            if abs(d) < 0.35:
                w = max(w, 0.55 * max(0.0, _pnoise(x, y, 0.6, 33.0 + seed) - 0.35) / 0.4 * (1 - abs(d) / 0.35))
    return min(1.0, w)


def apply_road_wet(b, seed=0.0, drains=()):
    for v in b.bm.verts:
        x, y, z = v.co
        if abs(y) < MEDIAN or z > 0.05:
            continue
        w = road_wet(x, y, z, seed)
        for dx, dy in drains:
            d = math.hypot(x - dx, (y - dy) * 1.5)
            w = max(w, 0.9 * max(0.0, 1.0 - d / 1.4))
        v[b.l_wet] = max(v[b.l_wet], w)


def blvd_road_16m(b):
    b.meta["bake"] = dict(ao_dist=0.6, ground=False, proxies=[((-9, 15.0, -0.05), (9, 15.6, 0.15)),
                                                              ((-9, -15.6, -0.05), (9, -15.0, 0.15))])
    b.meta["views"] = [dict(eye=(-1.0, -9.5, 4.2), target=(3.5, 0.5, 0.0), lens=28, suffix="close")]
    _road_surface(b, "road")
    _lane_paint(b, "road")
    drains = _road_wear(b, "road")
    median(b, -HALF, HALF, "med")
    apply_road_wet(b, 0.0, drains)


def blvd_road_crosswalk_16m(b):
    b.meta["bake"] = dict(ao_dist=0.6, ground=False, proxies=[((-9, 15.0, -0.05), (9, 15.6, 0.15)),
                                                              ((-9, -15.6, -0.05), (9, -15.0, 0.15))])
    _road_surface(b, "xwalk")
    cw = (-2.6, 2.6)
    _lane_paint(b, "xwalk", skip=(cw[0] - 1.2, cw[1] + 1.2))
    # continental crosswalk: bars along the traffic, 0.6 m wide, 1.2 m pitch, across all lanes
    for side in (-1, 1):
        y = 2.3
        i = 0
        while y + 0.6 < 14.6:
            paint_bar(b, 0.0, side * (y + 0.3), cw[1] - cw[0], 0.6, f"cw{side}{i}", wear=0.35)
            y += 1.2
            i += 1
        # stop lines before the crossing
        for sx in (-1, 1):
            paint_bar(b, sx * (cw[1] + 1.0), side * 7.15, 0.45, 9.7, f"stop{side}{sx}", wear=0.3)
    drains = _road_wear(b, "xwalk", avoid=(cw[0] - 0.4, cw[1] + 0.4))
    # median with a paved cut-through at road level
    median(b, -HALF, cw[0] - 0.6, "medw")
    median(b, cw[1] + 0.6, HALF, "mede")
    for sx in (-1, 1):
        # rounded kerb noses closing the median ends
        xe = sx * (cw[1] + 0.6 + 0.125)
        b.box((0.25, 4.0, 0.2), (xe, 0, 0.07), "concrete_kerb", bevel=0.06, seg=2)
    b.grid(cw[0] - 0.6, cw[1] + 0.6, -2.0, 2.0, 0.008, "concrete_light", step=0.5)
    for sy in (-1, 1):
        # tactile warning pads at both refuge edges
        b.box((2.4, 0.6, 0.012), (0, sy * 1.55, 0.012), "plastic_yellow", bevel=0.003, seg=1)
        for j in range(4):
            b.box((2.3, 0.05, 0.008), (0, sy * 1.55 - 0.21 + j * 0.14, 0.02), "plastic_yellow", bevel=0)
    # crosswalk bars through the refuge
    for i, yy in enumerate((-1.5, -0.3, 0.9)):
        paint_bar(b, 0, yy + 0.3, cw[1] - cw[0], 0.6, f"cwm{i}", lift=0.013, wear=0.3)
    apply_road_wet(b, 5.0, drains)


# --------------------------------------------------------------------------- #
# Sidewalk
# --------------------------------------------------------------------------- #

PIT_X = (-4.0, 4.0)
PIT_Y = 1.8
PIT_HALF = 0.65


def _heave(x, y):
    """Root heave around the tree pits plus a little unevenness."""
    z = 0.0
    for px in PIT_X:
        d = math.hypot(x - px, (y - PIT_Y) * 1.2)
        z += 0.018 * math.exp(-max(0.0, d - 0.7) ** 2 / 0.35)
    return z + 0.003 * _pnoise(x, y, 0.6, 9.0)


def tree_grate(b, cx, cy, seed):
    """Cast-iron tree grate in a granite frame, soil below the centre opening."""
    with b.at((cx, cy, SW_TOP)):
        h = PIT_HALF
        for sy in (-1, 1):
            b.box((2 * h + 0.2, 0.1, 0.07), (0, sy * (h + 0.05), -0.031), "concrete_granite", bevel=0.02, seg=1)
            b.box((0.1, 2 * h, 0.07), (sy * (h + 0.05), 0, -0.031), "concrete_granite", bevel=0.02, seg=1)
        vs = b.box((2 * h, 2 * h, 0.04), (0, 0, -0.05), "soil_mulch", bevel=0, sub=0.3)
        b.grime(vs, 0.5)
        # grate: square rim, three slotted rings, radial ribs, centre hole
        b.box((2 * h - 0.04, 0.06, 0.02), (0, h - 0.05, 0.004), "metal_iron", bevel=0.006, seg=1)
        b.box((2 * h - 0.04, 0.06, 0.02), (0, -h + 0.05, 0.004), "metal_iron", bevel=0.006, seg=1)
        b.box((0.06, 2 * h - 0.16, 0.02), (h - 0.05, 0, 0.004), "metal_iron", bevel=0.006, seg=1)
        b.box((0.06, 2 * h - 0.16, 0.02), (-h + 0.05, 0, 0.004), "metal_iron", bevel=0.006, seg=1)
        for rad in (0.3, 0.44):
            b.ring(rad - 0.03, rad + 0.03, -0.006, 0.012, (0, 0, 0), "metal_iron", n=16)
        b.ring(0.56, 0.6, -0.006, 0.012, (0, 0, 0), "metal_iron", n=16)
        for i in range(10):
            a = i * math.pi / 5
            b.box((0.36, 0.022, 0.016), (math.cos(a) * 0.48, math.sin(a) * 0.48, 0.003), "metal_iron", bevel=0,
                  rot=(0, 0, a))
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.box((0.2, 0.2, 0.016), (sx * (h - 0.16), sy * (h - 0.16), 0.003), "metal_iron", bevel=0,
                      rot=(0, 0, math.pi / 4))


def kerb(b, x0, x1, seed, red=None):
    """Kerb along the road edge (y = 2.66 .. 3.0, bullnose toward +Y), red paint in ``red`` stretches
    (alternating fresh and sun-worn paint), plus a few chips knocked out of the nose."""
    r = rng(seed)
    runs = []
    cuts = sorted(set([x0, x1] + [v for a, c in (red or []) for v in (a, c)]))
    for xa, xb in zip(cuts, cuts[1:]):
        mid = (xa + xb) / 2
        painted = red and any(a <= mid <= c for a, c in red)
        if not painted:
            runs.append((xa, xb, "concrete_kerb"))
            continue
        x = xa
        while x < xb - 0.01:
            seg = min(xb - x, r.uniform(1.0, 3.0))
            runs.append((x, x + seg, r.choice(("paint_kerbred", "paint_kerbred", "paint_kerbredworn"))))
            x += seg
    prof = bullnose(2.66, 3.0, -0.045, SW_TOP + 0.004, r=0.055)
    for vs in kerb_sweep(b, x0, x1, prof, runs, seed):
        b.wear(vs, 0.0)


def _sidewalk_base(b, seed, holes, red, extra=None):
    """The paving surface with holes for pits/stars, the kerb, the building-line strip, utility lids."""
    xs = sorted(set([-HALF + i * 0.5 for i in range(int(L / 0.5) + 1)] +
                    [px + s * (PIT_HALF + 0.1) for px in PIT_X for s in (-1, 1)] +
                    [h[0] for h in holes] + [h[1] for h in holes]))
    ys = sorted(set([-3.0 + j * 0.5 for j in range(12)] + [PIT_Y - PIT_HALF - 0.1, PIT_Y + PIT_HALF + 0.1] +
                    [h[2] for h in holes] + [h[3] for h in holes]))
    ys = [y for y in ys if y <= 2.68 + 1e-6] + [2.68]
    ys = sorted(set(ys))
    vs = b.grid_lines(xs, ys, SW_TOP, "concrete_sidewalk", zfn=_heave)
    allholes = list(holes) + [(px - PIT_HALF - 0.1, px + PIT_HALF + 0.1, PIT_Y - PIT_HALF - 0.1, PIT_Y + PIT_HALF + 0.1)
                              for px in PIT_X]
    faces = {f for v in vs for f in v.link_faces}
    dead = []
    for f in faces:
        c = f.calc_center_median()
        for (a, c2, d, e) in allholes:
            if a < c.x < c2 and d < c.y < e:
                dead.append(f)
                break
    import bmesh
    bmesh.ops.delete(b.bm, geom=dead, context="FACES_ONLY")
    r = rng(seed)
    for v in vs:
        if v.is_valid:
            # grime: near the building line, near the kerb, patchy elsewhere
            gb = 0.35 * math.exp(-(v.co.y + 3.0) / 0.5) + 0.15 * math.exp(-(2.7 - v.co.y) / 0.3)
            gb += 0.18 * max(0.0, _pnoise(v.co.x, v.co.y, 0.45, 12.0))
            v[b.l_gadd] = gb
    kerb(b, -HALF, HALF, seed + "k", red=red)
    for v in b.bm.verts:
        x, y, z = v.co
        if z < 0.12:
            continue
        w = 0.0
        for px in PIT_X:
            dd = max(abs(x - px), abs(y - PIT_Y)) - (PIT_HALF + 0.1)
            if dd < 0.6:
                w = max(w, 0.6 * (1.0 - max(0.0, dd) / 0.6))
        n = _pnoise(x, y, 0.55, 41.0)
        if y > 2.2:
            w = max(w, 0.45 * max(0.0, n - 0.3) / 0.4)
        w = max(w, 0.3 * max(0.0, _pnoise(x, y, 0.9, 7.0) - 0.55) / 0.3)
        v[b.l_wet] = max(v[b.l_wet], min(1.0, w))
    for px in PIT_X:
        tree_grate(b, px, PIT_Y, f"{seed}g{px}")
    # building-line drip strip: a band of darker granite setts against the facades
    vs = b.box((L, 0.25, 0.04), (0, -2.875, SW_TOP - 0.012), "concrete_granite", bevel=0.01, seg=1, sub=(2.0, 0, 0))
    # utility lids
    ux = r.choice((-6.5, 0.5, 6.5))
    with b.at((ux, 2.1, SW_TOP + _heave(ux, 2.1))):
        b.box((0.62, 0.42, 0.02), (0, 0, -0.006), "concrete_grey", bevel=0.006, seg=1)
        b.box((0.5, 0.3, 0.02), (0, 0, -0.002), "metal_iron", bevel=0.005, seg=1)
        for i in range(6):
            for j in range(4):
                b.box((0.05, 0.05, 0.006), (-0.2 + i * 0.08, -0.105 + j * 0.07, 0.009), "metal_iron", bevel=0,
                      rot=(0, 0, math.pi / 4))
    wx = r.choice((-1.5, 2.5))
    with b.at((wx, -2.2, SW_TOP + _heave(wx, -2.2))):
        b.cyl(0.16, 0.02, (0, 0, -0.008), "metal_iron", n=14, bevel=0.005, seg=1)
        b.box((0.16, 0.03, 0.006), (0, 0, 0.012), "metal_iron", bevel=0)
    # a couple of replaced tiles (fresher concrete) on the 1 m grid
    for i in range(2):
        tx = r.randint(-7, 6) + 0.5
        ty = r.choice((-1.5, -0.5, 0.5)) if not holes else r.choice((-1.5, -2.5))
        if any(a - 0.5 < tx < c + 0.5 and d - 0.5 < ty < e + 0.5 for (a, c, d, e) in allholes):
            continue
        vs = b.decal(b.grid(tx - 0.49, tx + 0.49, ty - 0.49, ty + 0.49, 0.0, "concrete_light", step=0.49))
        for v in vs:
            v.co.z = SW_TOP + _heave(v.co.x, v.co.y) + 0.0015
    # soil kicked out of the pits
    for px in PIT_X:
        for k in range(2):
            blob_decal(b, px + r.uniform(-0.9, 0.9), PIT_Y + r.choice((-1, 1)) * r.uniform(0.8, 0.95),
                       r.uniform(0.1, 0.2), "soil_mulch", f"{seed}sp{px}{k}", lift=0.002, n=10,
                       zfn=lambda x, y: SW_TOP + _heave(x, y), squash=0.6)
    # stains: faint spills
    for i in range(5):
        sx = r.uniform(-7.5, 7.5)
        sy = r.uniform(-2.5, 2.4)
        if any(a < sx < c and d < sy < e for (a, c, d, e) in allholes):
            continue
        blob_decal(b, sx, sy, r.uniform(0.1, 0.22), "concrete_stain", f"{seed}st{i}", lift=0.0025, n=14,
                   zfn=lambda x, y: SW_TOP + _heave(x, y), squash=r.uniform(0.6, 1))


def blvd_sidewalk_16m(b):
    b.meta["bake"] = dict(ao_dist=0.8, ground=True, ground_z=0.0,
                          proxies=[((-9, -3.6, 0.0), (9, -3.0, 6.0)), ((-9, 3.0, -0.2), (9, 18, 0.0))])
    b.meta["views"] = [dict(eye=(-7.5, 6.0, 2.2), target=(-4.0, 1.0, 0.1), lens=30, suffix="close")]
    _sidewalk_base(b, "sw", holes=[], red=[(-8.0, -1.5), (5.0, 8.0)])


STAR_NAMES = ['ARIA VALE', 'DIRK STEELMAN', 'KIKI BELMONT', 'LOU MARCONI', 'VIC RAMOS', 'DOLLY SPARKS', 'RAY CORVO', 'GLORIA MAE', 'TEDDY FLASH', 'MONA LUXE']


def walk_star(b, cx, cy, seed, idx=0):
    """Walk-of-fame star (v3): charcoal terrazzo square, a big pink terrazzo star nearly filling it, a raised
    polished brass rim that catches the light, a brass emblem disc and the honoree's name in brass."""
    r = rng(seed)
    with b.at((cx, cy, SW_TOP)):
        b.box((0.97, 0.97, 0.06), (0, 0, -0.03), "terrazzo_charcoal", bevel=0.012, seg=1)
        pts = star_points(5, 0.47, 0.2, phase=-math.pi / 2)
        b.ext(pts, -0.005, 0.0018, "terrazzo_star", axis="Z", bevel=0)
        outer = star_points(5, 0.5, 0.215, phase=-math.pi / 2)
        bm = b.bm
        # raised rim: inner top, outer top, outer bottom (a little wall that catches grazing light)
        lo = [bm.verts.new((x, y, 0.005)) for x, y in pts]
        hi = [bm.verts.new((x, y, 0.005)) for x, y in outer]
        ob = [bm.verts.new((x, y, -0.002)) for x, y in outer]
        ib = [bm.verts.new((x, y, -0.0005)) for x, y in pts]
        n = len(pts)
        for k in range(n):
            k2 = (k + 1) % n
            bm.faces.new((lo[k], lo[k2], hi[k2], hi[k]))
            bm.faces.new((hi[k], hi[k2], ob[k2], ob[k]))
            bm.faces.new((ib[k], ib[k2], lo[k2], lo[k]))
        b._finish(lo + hi + ob + ib, "brass_polished")
        # emblem disc in the lower point area (the star's top points to the building line)
        b.cyl(0.1, 0.005, (0, 0.13, 0.0), "brass_polished", n=16, bevel=0)
        b.ring(0.085, 0.1, 0.004, 0.007, (0, 0.13, 0.0), "brass_aged", n=16)
        icon = r.choice(("camera", "record", "tv", "mask"))
        if icon == "camera":
            b.box((0.08, 0.05, 0.004), (0, 0.13, 0.005), "terrazzo_charcoal", bevel=0)
            b.cyl(0.02, 0.004, (0.0, 0.09, 0.005), "terrazzo_charcoal", n=8, bevel=0)
        elif icon == "record":
            b.cyl(0.07, 0.003, (0, 0.13, 0.005), "terrazzo_charcoal", n=16, bevel=0)
            b.cyl(0.018, 0.003, (0, 0.13, 0.007), "brass_polished", n=8, bevel=0)
        elif icon == "tv":
            b.box((0.085, 0.065, 0.004), (0, 0.13, 0.005), "terrazzo_charcoal", bevel=0)
        else:
            b.cyl(0.04, 0.004, (-0.022, 0.13, 0.005), "terrazzo_charcoal", n=10, bevel=0)
            b.cyl(0.04, 0.004, (0.028, 0.13, 0.005), "terrazzo_charcoal", n=10, bevel=0)
        # the name in raised brass letters, readable from the kerb side
        name = STAR_NAMES[idx % len(STAR_NAMES)]
        words = name.split(" ")
        with b.at((0, 0, 0.0035), rz=math.pi):
            for i, wd in enumerate(words[:2]):
                text_flat(b, wd, 0.055, "brass_polished", (0.0, 0.035 - i * 0.07, 0.0))


def text_flat(b, word, size, mat, at):
    from . import facade as F
    F.text(b, word, size, 0.002, mat, at=at, face_y=False, font=F.FONT_SANS)


def blvd_sidewalk_stars_16m(b):
    b.meta["bake"] = dict(ao_dist=0.8, ground=True, ground_z=0.0,
                          proxies=[((-9, -3.6, 0.0), (9, -3.0, 6.0)), ((-9, 3.0, -0.2), (9, 18, 0.0))])
    b.meta["views"] = [dict(eye=(-6.5, 5.2, 2.0), target=(-3.0, 0.6, 0.1), lens=30, suffix="close")]
    centres = [(-7.5 + 2 * k, 0.5) for k in range(8)]
    holes = [(cx - 0.5, cx + 0.5, cy - 0.5, cy + 0.5) for cx, cy in centres]
    _sidewalk_base(b, "sws", holes=holes, red=[(-3.0, 3.0)])
    for i, (cx, cy) in enumerate(centres):
        walk_star(b, cx, cy, f"star{i}", idx=i)


GENERATORS = {
    "blvd_road_16m": blvd_road_16m,
    "blvd_road_crosswalk_16m": blvd_road_crosswalk_16m,
    "blvd_sidewalk_16m": blvd_sidewalk_16m,
    "blvd_sidewalk_stars_16m": blvd_sidewalk_stars_16m,
}
