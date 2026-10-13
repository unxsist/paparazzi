"""Rooftop kit: the high game camera sees roofs more than anything, so they carry as much detail as the
facades. Everything here is in building space (z = roof surface height passed in)."""

import math

from mathutils import Vector

from .core import circle, rng
from . import plants


def decal_patch(b, cx, cy, z, w, h, mat, seed, rot=0.0, lift=0.004, edge=None):
    """Membrane patch: a slightly raised sheet with a ragged outline (and a darker sealed edge)."""
    r = rng(seed)
    pts = []
    n = 5
    c, s = math.cos(rot), math.sin(rot)
    corners = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    for k in range(4):
        p0, p1 = corners[k], corners[(k + 1) % 4]
        for i in range(n):
            t = i / n
            x = p0[0] + (p1[0] - p0[0]) * t + r.uniform(-0.03, 0.03)
            y = p0[1] + (p1[1] - p0[1]) * t + r.uniform(-0.03, 0.03)
            pts.append((cx + x * c - y * s, cy + x * s + y * c))
    vs = b.decal(b.poly(pts, mat, z=z + lift))
    if edge:
        ring = [(x, y, z + lift + 0.002) for x, y in pts] + [(pts[0][0], pts[0][1], z + lift + 0.002)]
        b.decal(b.ribbon(ring, 0.05, edge))
    return vs


def membrane_wear(b, W, D, z, seed, n=6, mats=("roof_patch", "roof_dark", "roof_white", "roof_dark"), keep_out=()):
    r = rng(seed)
    for i in range(n):
        for _ in range(8):
            cx = r.uniform(-W / 2 + 1.0, W / 2 - 1.0)
            cy = r.uniform(-D / 2 + 1.0, D / 2 - 1.0)
            w, h = r.uniform(0.6, 2.4), r.uniform(0.5, 1.6)
            if not any(abs(cx - kx) < (w + kw) / 2 and abs(cy - ky) < (h + kh) / 2 for kx, ky, kw, kh in keep_out):
                break
        m = r.choice(mats)
        decal_patch(b, cx, cy, z, w, h, m, f"{seed}{i}", rot=r.choice((0, 0, math.pi / 2, r.uniform(-0.2, 0.2))),
                    edge="asphalt_seal" if m != "roof_white" and r.random() < 0.6 else None)
    # tar-sealed seams and cracks
    for i in range(n // 2 + 1):
        x0 = r.uniform(-W / 2 + 0.6, W / 2 - 3)
        y0 = r.uniform(-D / 2 + 0.6, D / 2 - 0.6)
        pts = [(x0, y0, z + 0.006)]
        a = r.choice((0.0, math.pi / 2)) + r.gauss(0, 0.15)
        for k in range(int(r.uniform(4, 12))):
            a += r.gauss(0, 0.3)
            p = pts[-1]
            q = (p[0] + math.cos(a) * 0.3, p[1] + math.sin(a) * 0.3, z + 0.006)
            if abs(q[0]) > W / 2 - 0.5 or abs(q[1]) > D / 2 - 0.5:
                break
            pts.append(q)
        if len(pts) > 2:
            b.decal(b.ribbon(pts, 0.05, "asphalt_seal"))


def gravel_bed(b, x0, x1, y0, y1, z, mat="gravel_light"):
    vs = b.span(x0, x1, y0, y1, z - 0.01, z + 0.035, mat, bevel=0.025, seg=1, sub=(2.0, 2.0, 0))
    return vs


def pavers(b, pts, z, size=0.6, mat="concrete_light", seed="pv"):
    """A walkway of square pavers along a polyline (x, y)."""
    r = rng(seed)
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        L = math.hypot(xb - xa, yb - ya)
        n = max(1, int(L / (size + 0.06)))
        a = math.atan2(yb - ya, xb - xa)
        for i in range(n):
            t = (i + 0.5) / n
            x, y = xa + (xb - xa) * t, ya + (yb - ya) * t
            b.box((size, size, 0.05), (x, y, z + 0.025 + r.uniform(-0.004, 0.004)), mat, bevel=0,
                  rot=(0, 0, a + r.uniform(-0.04, 0.04)))


def ac_unit(b, x, y, z, rot=0.0, w=1.6, d=1.1, h=1.0, body="metal_beige", seed="ac", fans=1):
    """Rooftop package unit on rails: louvred cabinet, round fan grilles on top, service panels,
    refrigerant lines running off to the roof."""
    r = rng(seed)
    with b.at((x, y, z), rz=rot):
        for sy in (-1, 1):
            b.box((w + 0.2, 0.12, 0.12), (0, sy * (d / 2 - 0.15), 0.06), "metal_galvdark", bevel=0.01, seg=1)
        b.box((w, d, h), (0, 0, 0.12 + h / 2), body, bevel=0.035, seg=2, sub=(1.3, 1.3, 0))
        # louvres on the long sides
        for sy in (-1, 1):
            for k in range(int((h - 0.3) / 0.16)):
                b.box((w * 0.62, 0.025, 0.04), (-w * 0.12, sy * (d / 2 + 0.006), 0.3 + k * 0.16), "metal_galvdark",
                      bevel=0, rot=(sy * 0.4, 0, 0))
            b.box((w * 0.22, 0.02, h * 0.7), (w * 0.33, sy * (d / 2 + 0.006), 0.12 + h * 0.45), body, bevel=0.01, seg=1)
        # fans on top
        for i in range(fans):
            fx = (-w / 4 + (w / 2) * i / max(1, fans - 1)) if fans > 1 else -w * 0.12
            zt = 0.12 + h
            rr = min(d, w / fans) * 0.38
            b.ring(rr, rr + 0.05, 0.0, 0.07, (fx, 0, zt), "metal_galvdark", n=12)
            b.cyl(rr, 0.02, (fx, 0, zt - 0.01), "metal_black", n=12, bevel=0)
            for k in range(3):
                a = k * 2 * math.pi / 3 + r.uniform(0, 0.4)
                b.box((rr * 0.85, 0.12, 0.012), (fx + math.cos(a) * rr * 0.45, math.sin(a) * rr * 0.45, zt + 0.025),
                      "metal_galv", bevel=0, rot=(0.35, 0, a))
            b.cyl(0.05, 0.05, (fx, 0, zt + 0.01), "metal_galvdark", n=8, bevel=0)
            for k in range(3):
                a = k * math.pi / 3
                b.box((2 * rr + 0.08, 0.015, 0.015), (fx, 0, zt + 0.065), "metal_galvdark", bevel=0, rot=(0, 0, a))
        # pipes off the end
        b.tube([(w / 2 - 0.1, -d / 2 + 0.15, 0.4), (w / 2 + 0.25, -d / 2 + 0.15, 0.4), (w / 2 + 0.3, -d / 2 + 0.15, 0.04),
                (w / 2 + 1.4, -d / 2 + 0.15, 0.04)], 0.025, "metal_black", sides=6)
        b.tube([(w / 2 - 0.1, -d / 2 + 0.25, 0.5), (w / 2 + 0.32, -d / 2 + 0.25, 0.5), (w / 2 + 0.37, -d / 2 + 0.25, 0.04),
                (w / 2 + 1.4, -d / 2 + 0.25, 0.04)], 0.02, "metal_galv", sides=6)


def condenser(b, x, y, z, rot=0.0, s=0.8, seed="cd"):
    """Small split-system condenser: a box with a round grille on the front."""
    with b.at((x, y, z), rz=rot):
        b.box((s * 1.1, s * 0.45, 0.06), (0, 0, 0.03), "concrete_grey", bevel=0.01, seg=1)
        b.box((s, s * 0.38, s * 0.75), (0, 0, 0.06 + s * 0.375), "metal_white", bevel=0.03, seg=2)
        rr = s * 0.28
        b.ring(rr, rr + 0.03, 0.0, 0.03, (-s * 0.12, s * 0.19, 0.06 + s * 0.375), "metal_galvdark", n=16,
               rot=(-math.pi / 2, 0, 0))
        b.cyl(rr, 0.01, (-s * 0.12, s * 0.185, 0.06 + s * 0.375), "metal_black", n=14, axis="Y", bevel=0)
        for k in range(3):
            b.box((2 * rr, 0.01, 0.012), (-s * 0.12, s * 0.205, 0.06 + s * 0.375), "metal_galvdark", bevel=0,
                  rot=(0, k * math.pi / 3, 0))


def duct(b, pts, w=0.5, h=0.4, mat="metal_galv", stands=True, stands_z=None):
    """Rectangular duct along a polyline (building space), with flanges at the joints and stands."""
    prof = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    b.sweep(prof, pts, mat, bevel=0.02, seg=1)
    if stands_z is None:
        stands_z = min(p[2] for p in pts) - h / 2 - 0.3
    for (p, q) in zip(pts, pts[1:]):
        p, q = Vector(p), Vector(q)
        L = (q - p).length
        n = max(1, int(L / 1.2))
        for i in range(1, n + 1):
            c = p.lerp(q, i / (n + 1))
            t = (q - p).normalized()
            if abs(t.z) > 0.7:
                continue
            a = math.atan2(t.y, t.x)
            b.box((0.05, w + 0.08, h + 0.08), tuple(c), mat, bevel=0, rot=(0, 0, a))
            if stands and c.z - h / 2 > 0.12:
                zb = c.z - h / 2
                for sx in (-1, 1):
                    off = Vector((-math.sin(a), math.cos(a), 0)) * (w / 2 - 0.04) * sx
                    b.cyl(0.02, zb - stands_z, (c.x + off.x, c.y + off.y, stands_z), "metal_galvdark", n=5, bevel=0)


def exhaust_fan(b, x, y, z, r=0.35, mat="metal_galv"):
    b.box((r * 2.2, r * 2.2, 0.3), (x, y, z + 0.15), "metal_galvdark", bevel=0.03, seg=1)
    b.lathe([(r * 0.7, 0.3), (r * 1.2, 0.34), (r * 1.25, 0.42), (r * 0.9, 0.62), (r * 0.4, 0.7), (0.0, 0.72)],
            (x, y, z), mat, n=14)
    b.cyl(r * 0.75, 0.12, (x, y, z + 0.3), "metal_black", n=12, bevel=0)


def vent_pipe(b, x, y, z, h=0.6, r=0.05, mat="metal_galvdark", cap="cone"):
    b.cyl(r * 1.8, 0.05, (x, y, z), "roof_dark", n=6, bevel=0)
    b.cyl(r, h, (x, y, z), mat, n=6, bevel=0, cap=False)
    if cap == "cone":
        b.cyl(r * 2.6, 0.12, (x, y, z + h + 0.04), mat, n=6, r2=0.0, bevel=0)
    elif cap == "goose":
        b.tube([(x, y, z + h - 0.05), (x, y, z + h + 0.12), (x + 0.12, y, z + h + 0.18), (x + 0.2, y, z + h + 0.08)],
               r, mat, sides=6)
    else:
        b.cyl(r * 1.5, 0.08, (x, y, z + h), mat, n=6, bevel=0)


def water_tank(b, x, y, z, r=1.2, h=2.2, leg_h=2.4, seed="wt", wood="wood_dark"):
    """Classic timber water tank on a braced steel stand, conical roof, ladder."""
    with b.at((x, y, z)):
        n_legs = 4
        lr = r * 0.82
        for i in range(n_legs):
            a = math.pi / 4 + i * math.pi / 2
            px, py = math.cos(a) * lr, math.sin(a) * lr
            b.box((0.14, 0.14, leg_h), (px, py, leg_h / 2), "metal_rust", bevel=0.01, seg=1)
            b.box((0.3, 0.3, 0.08), (px, py, 0.04), "concrete_grey", bevel=0.01, seg=1)
        # bracing: horizontal ring and diagonals
        for i in range(n_legs):
            a0 = math.pi / 4 + i * math.pi / 2
            a1 = a0 + math.pi / 2
            p0 = Vector((math.cos(a0) * lr, math.sin(a0) * lr, 0))
            p1 = Vector((math.cos(a1) * lr, math.sin(a1) * lr, 0))
            b.tube([tuple(p0 + Vector((0, 0, leg_h * 0.5))), tuple(p1 + Vector((0, 0, leg_h * 0.5)))], 0.035,
                   "metal_rust", sides=4)
            b.tube([tuple(p0 + Vector((0, 0, 0.2))), tuple(p1 + Vector((0, 0, leg_h - 0.1)))], 0.025, "metal_rust",
                   sides=4)
        # platform beams
        b.box((2 * lr + 0.3, 0.16, 0.16), (0, 0, leg_h + 0.08), "metal_rust", bevel=0.01, seg=1)
        b.box((0.16, 2 * lr + 0.3, 0.16), (0, 0, leg_h + 0.08), "metal_rust", bevel=0.01, seg=1)
        zt = leg_h + 0.16
        # staves (subtle vertical rhythm via 16-gon), hoops
        b.cyl(r, h, (0, 0, zt), wood, n=16, bevel=0.03, seg=1)
        for k in range(2):
            b.ring(r + 0.0, r + 0.035, -0.025, 0.025, (0, 0, zt + 0.35 + k * (h - 0.7)), "metal_black", n=16)
        # roof
        b.lathe([(r + 0.12, 0.0), (r + 0.12, 0.06), (0.15, h * 0.4), (0.08, h * 0.42), (0.0, h * 0.45)],
                (0, 0, zt + h), wood, n=16)
        b.cyl(0.05, 0.25, (0, 0, zt + h + h * 0.43), "metal_black", n=6, bevel=0)
        b.ellipsoid(0.09, (0, 0, zt + h + h * 0.43 + 0.28), "metal_black", n=8, rings=5)
        # ladder
        lx = -r - 0.12
        ztop = zt + h + 0.2
        for sy in (-0.2, 0.2):
            b.cyl(0.02, ztop, (lx, sy, 0.0), "metal_black", n=5, bevel=0)
        for k in range(int(ztop / 0.5)):
            b.box((0.03, 0.4, 0.03), (lx, 0, 0.3 + k * 0.5), "metal_black", bevel=0)
        b.tube([(r * 0.6, 0, zt + 0.2), (r * 0.6, 0, 0.3), (r * 0.6 + 0.3, 0.0, 0.05)], 0.05, "metal_rust", sides=6)


def skylight(b, x, y, z, **kw):
    """Skylight on a curb: ``kind`` ridge (glass prism with glazing bars), dome, or flat."""
    with b.at((x, y, z)):
        w = kw.get("w", 1.6)
        l = kw.get("l", 2.4)
        rot = kw.get("rot", 0.0)
        kind = kw.get("kind", "ridge")
        with b.at((0, 0, 0), rz=rot):
            b.box((w + 0.2, l + 0.2, 0.32), (0, 0, 0.16), kw.get("curb", "metal_white"), bevel=0.04, seg=2)
            with b.at((0, 0, 0.32)):
                if kind == "ridge":
                    pts = [(-w / 2, 0.0), (w / 2, 0.0), (0.0, w * 0.32)]
                    b.ext(pts, -l / 2, l / 2, "glass_skylight", axis="Y", bevel=0.015, seg=1)
                    nb = max(2, int(l / 0.6))
                    for k in range(nb + 1):
                        yy = -l / 2 + l * k / nb
                        b.ext([(-w / 2 - 0.02, -0.01), (w / 2 + 0.02, -0.01), (0.0, w * 0.32 + 0.03)], yy - 0.025,
                              yy + 0.025, "metal_dark", axis="Y", bevel=0)
                elif kind == "dome":
                    b.lathe([(min(w, l) / 2, 0.0), (min(w, l) / 2 * 0.9, 0.18), (min(w, l) / 2 * 0.55, 0.32), (0.0, 0.38)],
                            (0, 0, 0), "glass_skylight", n=16, scale_xy=(w / min(w, l), l / min(w, l)))
                else:
                    b.box((w, l, 0.1), (0, 0, 0.05), "glass_skylight", bevel=0.04, seg=2)
                    for k in range(1, int(l / 0.7) + 1):
                        b.box((w + 0.02, 0.04, 0.12), (0, -l / 2 + k * l / (int(l / 0.7) + 1), 0.05), "metal_dark",
                              bevel=0)


def stair_housing(b, x, y, z, w, l, h, wall, roof="roof_dark", coping="concrete_coping", door_side="+y",
                  rot=0.0, seed="sh"):
    """Stair bulkhead: a small rounded box with its own coping, a door, a lamp and a vent."""
    from .facade import Opening, door_unit, wall_lamp
    with b.at((x, y, z), rz=rot):
        b.box((w, l, h), (0, 0, h / 2), wall, bevel=0.05, seg=2, sub=(1.6, 1.6, 0))
        b.box((w + 0.12, l + 0.12, 0.12), (0, 0, h + 0.04), coping, bevel=0.04, seg=2)
        b.box((w - 0.2, l - 0.2, 0.04), (0, 0, h + 0.1), roof, bevel=0.01, seg=1)
        # door on the +y face
        with b.at((0, l / 2, 0)):
            b.box((1.1, 0.12, 2.25), (0, 0.0, 1.12 + 0.02), "metal_dark", bevel=0.015, seg=1)
            b.box((0.9, 0.06, 2.05), (0, 0.05, 1.08), "metal_blue" if seed.endswith("b") else "metal_green",
                  bevel=0.015, seg=1)
            b.cyl(0.02, 0.12, (0.32, 0.08, 1.05), "chrome_bright", n=6, axis="Y", bevel=0)
            b.box((0.5, 0.04, 0.3), (0, 0.09, 1.7), "glass_window", bevel=0)
            wall_lamp(b, 0.8, 2.4, mat="metal_black", style="cage")
            b.box((1.4, 0.8, 0.1), (0, 0.4, 0.05), "concrete_step", bevel=0.02, seg=1)
        vent_pipe(b, -w / 2 + 0.3, -l / 2 + 0.3, h + 0.12, h=0.4, cap="goose")


def satellite_dish(b, x, y, z, r=0.45, yaw=0.0, tilt=0.6, mount="wall"):
    with b.at((x, y, z), rz=yaw):
        if mount == "pole":
            b.box((0.4, 0.4, 0.06), (0, 0, 0.03), "concrete_grey", bevel=0.01, seg=1)
            b.cyl(0.03, 0.9, (0, 0, 0.06), "metal_galvdark", n=6, bevel=0)
            hz = 0.96
        else:
            hz = 0.0
        with b.at((0, 0, hz), rx=-tilt):
            # dish: one open curved sheet (double-sided material), feed arm, LNB, back bracket
            def dish(u, v):
                a = 2 * math.pi * u
                rr = r * v
                return Vector((math.cos(a) * rr, 0.05 + 0.28 * r * v * v, math.sin(a) * rr))
            b.sheet(dish, 12, 3, "plastic_dish")
            b.tube([(0, 0.06, -r * 0.92), (0, r * 0.75, -0.1), (0, r * 0.8, 0.0)], 0.012, "metal_galvdark", sides=5)
            b.box((0.08, 0.1, 0.08), (0, r * 0.82, 0.0), "plastic_grey", bevel=0.01, seg=1)
            b.box((0.12, 0.08, 0.12), (0, -0.0, 0), "metal_galvdark", bevel=0.01, seg=1)


def antenna(b, x, y, z, h=3.0):
    b.box((0.35, 0.35, 0.06), (x, y, z + 0.03), "concrete_grey", bevel=0.01, seg=1)
    b.cyl(0.025, h, (x, y, z), "metal_galv", n=6, bevel=0)
    for k, wdt in enumerate((1.2, 1.0, 0.8, 0.6)):
        zz = z + h - 0.25 - k * 0.32
        b.box((wdt, 0.02, 0.02), (x, y, zz), "metal_galv", bevel=0)
        for sx in (-1, 1):
            b.box((0.02, 0.18, 0.02), (x + sx * wdt / 2, y, zz), "metal_galv", bevel=0)
    for a in (0, 2.1, 4.2):
        b.tube([(x, y, z + h * 0.7), (x + math.cos(a) * 1.4, y + math.sin(a) * 1.4, z + 0.02)], 0.006, "metal_black",
               sides=4, cap=False)


def roof_hatch(b, x, y, z, s=0.9, rot=0.0):
    with b.at((x, y, z), rz=rot):
        b.box((s + 0.12, s + 0.12, 0.3), (0, 0, 0.15), "metal_galvdark", bevel=0.03, seg=1)
        b.box((s + 0.2, s + 0.2, 0.06), (0, 0, 0.33), "metal_galv", bevel=0.025, seg=2)
        b.cyl(0.02, 0.15, (s / 2 + 0.1, 0, 0.33), "metal_black", n=6, axis="X", bevel=0)


def roof_drain(b, x, y, z):
    b.cyl(0.32, 0.01, (x, y, z), "roof_dark", n=10, bevel=0)
    b.lathe([(0.16, 0.0), (0.16, 0.04), (0.12, 0.1), (0.0, 0.12)], (x, y, z), "metal_iron", n=10)


def scupper(b, W, D, z, side, a, wall, mat="metal_galv"):
    """Opening through the parapet with a downspout box on the outside (building space)."""
    if side == "back":
        y = -D / 2
        b.box((0.32, 0.4, 0.22), (a, y - 0.05, z + 0.12), mat, bevel=0.01, seg=1)
        b.box((0.36, 0.3, 0.42), (a, y - 0.22, z - 0.12), mat, bevel=0.02, seg=1, taper=(0.5, 0.5))


def string_lights(b, pts, seed, sag=0.25, bulb="neon_bulb", wire="rubber_black", spacing=0.5, z_off=0.0):
    """Festoon lights between successive anchor points (building / frame space), sagging catenaries."""
    r = rng(seed)
    for p, q in zip(pts, pts[1:]):
        p, q = Vector(p), Vector(q)
        L = (q - p).length
        n = max(4, int(L / 0.35))
        path = []
        for i in range(n + 1):
            t = i / n
            c = p.lerp(q, t)
            c.z -= sag * L / 4 * 4 * t * (1 - t)
            path.append(tuple(c))
        b.tube(path, 0.007, wire, sides=3, cap=False)
        nb = max(1, int(L / spacing))
        for i in range(nb):
            t = (i + 0.5) / nb
            c = p.lerp(q, t)
            c.z -= sag * L / 4 * 4 * t * (1 - t) + 0.05
            vs = b.octa(tuple(c), 0.035, bulb)
            b.sway(vs, lambda co: 0.5)


def deck(b, x0, x1, y0, y1, z, mat="wood_deck", plank=0.22, along="x", seed="dk"):
    r = rng(seed)
    b.span(x0, x1, y0, y1, z, z + 0.06, "wood_dark", bevel=0.01, seg=1)
    if along == "x":
        n = int((y1 - y0) / (plank + 0.012))
        for i in range(n):
            yy = y0 + (i + 0.5) * (y1 - y0) / n
            b.box((x1 - x0, plank, 0.03), ((x0 + x1) / 2, yy, z + 0.075 + r.uniform(-0.002, 0.002)), mat,
                  bevel=0)
    else:
        n = int((x1 - x0) / (plank + 0.012))
        for i in range(n):
            xx = x0 + (i + 0.5) * (x1 - x0) / n
            b.box((plank, y1 - y0, 0.03), (xx, (y0 + y1) / 2, z + 0.075), mat, bevel=0)


def deck_chair(b, x, y, z, rot=0.0, fabric="fabric_white", frame="metal_white", lounger=True):
    with b.at((x, y, z), rz=rot):
        if lounger:
            L, W = 1.9, 0.65
            for sx in (-1, 1):
                b.tube([(sx * W / 2, -L / 2, 0.0), (sx * W / 2, -L / 2, 0.32), (sx * W / 2, L / 2 - 0.5, 0.32),
                        (sx * W / 2, L / 2 - 0.1, 0.85), (sx * W / 2, L / 2, 0.88)], 0.02, frame, sides=5)
                b.tube([(sx * W / 2, L / 2 - 0.55, 0.32), (sx * W / 2, L / 2 - 0.55, 0.0)], 0.02, frame, sides=5)
            b.sheet(lambda u, v: Vector((-W / 2 + W * u, -L / 2 + 0.05 + (L - 0.65) * v, 0.34 + 0.02 * math.sin(math.pi * u))),
                    2, 3, fabric)
            b.sheet(lambda u, v: Vector((-W / 2 + W * u, L / 2 - 0.55 + 0.45 * v, 0.34 + 0.52 * v)), 2, 2, fabric)
            b.box((W * 0.7, 0.25, 0.08), (0, L / 2 - 0.25, 0.75), "fabric_cream", bevel=0.03, seg=1, rot=(0.9, 0, 0))
        else:
            b.box((0.5, 0.5, 0.06), (0, 0, 0.45), frame, bevel=0.02, seg=1)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    b.cyl(0.018, 0.45, (sx * 0.21, sy * 0.21, 0), frame, n=5, bevel=0)
            b.box((0.5, 0.05, 0.4), (0, -0.23, 0.7), frame, bevel=0.02, seg=1, rot=(-0.15, 0, 0))


def umbrella(b, x, y, z, r=1.2, mats=("fabric_white", "fabric_coral"), pole="metal_white", tilt=0.0, h=2.3,
             base="concrete_grey"):
    with b.at((x, y, z)):
        b.cyl(0.25, 0.08, (0, 0, 0), base, n=10, bevel=0.02, seg=1)
        b.cyl(0.025, h, (0, 0, 0.08), pole, n=6, bevel=0)
        n = 8
        for i in range(n):
            a0 = 2 * math.pi * i / n
            a1 = 2 * math.pi * (i + 1) / n
            m = mats[i % len(mats)]

            def panel(u, v, a0=a0, a1=a1):
                a = a0 + (a1 - a0) * u
                rr = r * v
                sag = 0.05 * math.sin(math.pi * u) * v
                return Vector((math.cos(a) * rr, math.sin(a) * rr, h + 0.1 - 0.42 * v ** 1.3 - sag))
            b.sheet(panel, 2, 3, m)
            # scallop flap
            b.sheet(lambda u, v, a0=a0, a1=a1: Vector((math.cos(a0 + (a1 - a0) * u) * r, math.sin(a0 + (a1 - a0) * u) * r,
                                                       h + 0.1 - 0.42 - (0.1 + 0.05 * math.sin(math.pi * u)) * v)), 2, 1, m)
        b.ellipsoid(0.05, (0, 0, h + 0.14), pole, n=6, rings=4)


def pool(b, x0, x1, y0, y1, z, seed, coping="terrazzo_cream", tile="terrazzo_poolblue", wall_h=0.55):
    """Raised rooftop pool: tiled basin walls, a rounded coping, turquoise water, a chrome ladder."""
    t = 0.3
    # outer basin walls (box ring)
    b.span(x0, x1, y0, y0 + t, z, z + wall_h, coping, bevel=0.04, seg=1, sub=(2.0, 0, 0))
    b.span(x0, x1, y1 - t, y1, z, z + wall_h, coping, bevel=0.04, seg=1, sub=(2.0, 0, 0))
    b.span(x0, x0 + t, y0 + t - 0.01, y1 - t + 0.01, z, z + wall_h, coping, bevel=0.04, seg=1, sub=(0, 2.0, 0))
    b.span(x1 - t, x1, y0 + t - 0.01, y1 - t + 0.01, z, z + wall_h, coping, bevel=0.04, seg=1, sub=(0, 2.0, 0))
    # inner tile band visible above the water line
    b.span(x0 + t - 0.01, x1 - t + 0.01, y0 + t - 0.01, y1 - t + 0.01, z + wall_h - 0.22, z + wall_h - 0.06, tile,
           bevel=0.0)
    # water
    vs = b.grid(x0 + t - 0.005, x1 - t + 0.005, y0 + t - 0.005, y1 - t + 0.005, z + wall_h - 0.14, "glass_water", step=1.0)
    # coping cap
    cap = [(-0.2, -0.02), (0.2, -0.02), (0.21, 0.03), (0.18, 0.06), (-0.18, 0.06), (-0.21, 0.03)]
    zc = z + wall_h
    b.sweep(cap, [(x0 + t / 2, y0 + t / 2, zc), (x1 - t / 2, y0 + t / 2, zc), (x1 - t / 2, y1 - t / 2, zc),
                  (x0 + t / 2, y1 - t / 2, zc)], "concrete_light", closed=True)
    # ladder
    lx = x1 - t - 0.3
    for sy in (-0.25, 0.25):
        yy = (y0 + y1) / 2 + sy
        b.tube([(lx, yy, z + wall_h - 0.5), (lx + 0.12, yy, z + wall_h + 0.05), (lx + 0.28, yy, z + wall_h + 0.35),
                (lx + 0.5, yy, z + wall_h + 0.2), (lx + 0.55, yy, z + wall_h - 0.2)], 0.022, "chrome_bright", sides=6)


def planter(b, x0, x1, y0, y1, z, h=0.5, mat="wood_planter", seed="pl", greens="shrub", flowers=None, trees=0,
            density=1.0):
    """Raised planter box filled with soil, rounded bushes and flowers (and small lollipop trees)."""
    r = rng(seed)
    b.span(x0, x1, y0, y1, z, z + h, mat, bevel=0.03, seg=2, sub=(1.0, 1.0, 0))
    b.span(x0 + 0.06, x1 - 0.06, y0 + 0.06, y1 - 0.06, z + h - 0.06, z + h + 0.005, "soil_pot", bevel=0)
    w, l = x1 - x0, y1 - y0
    n = max(1, int(w * l * 0.9 * density))
    for i in range(n):
        px = r.uniform(x0 + 0.25, x1 - 0.25)
        py = r.uniform(y0 + 0.25, y1 - 0.25)
        rad = r.uniform(0.22, 0.36)
        plants.puff_bush(b, (px, py, z + h - 0.02), rad, rad * 1.2, f"{seed}{i}", greens=greens,
                         flowers=flowers if r.random() < 0.7 else None, n=r.randint(2, 4), flower_n=5)
    for k in range(trees):
        px = x0 + w * (k + 0.5) / trees
        py = (y0 + y1) / 2
        b.tube([(px, py, z + h - 0.05), (px + r.uniform(-0.1, 0.1), py, z + h + 1.2)], 0.05, "bark_brown", sides=6)
        plants.puff_bush(b, (px, py, z + h + 1.0), 0.55, 0.9, f"{seed}t{k}", greens="topiary", n=4)


def pergola(b, x0, x1, y0, y1, z, h=2.5, mat="wood_light", lights=True, seed="pg"):
    for x in (x0, x1):
        for y in (y0, y1):
            b.box((0.14, 0.14, h), (x, y, z + h / 2), mat, bevel=0.02, seg=1)
            b.box((0.3, 0.3, 0.1), (x, y, z + 0.05), "concrete_grey", bevel=0.02, seg=1)
    for y in (y0, y1):
        b.box((x1 - x0 + 0.5, 0.1, 0.22), ((x0 + x1) / 2, y, z + h + 0.05), mat, bevel=0.02, seg=1)
    n = int((x1 - x0) / 0.7)
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        b.box((0.07, y1 - y0 + 0.5, 0.14), (x, (y0 + y1) / 2, z + h + 0.22), mat, bevel=0)
    if lights:
        pts = [(x0, y0, z + h - 0.05), (x1, y1, z + h - 0.05)]
        string_lights(b, pts, seed + "a", sag=0.25)
        if lights != "one":
            string_lights(b, [(x0, y1, z + h - 0.05), (x1, y0, z + h - 0.05)], seed + "b", sag=0.25)


def billboard(b, x, y, z, w=6.0, h=3.0, rot=0.0, art=None, legs=2.6, seed="bb", frame="metal_dark"):
    """Rooftop billboard: steel legs and braces, a catwalk with railing, gooseneck lamps, the board.
    ``art(b, w, h)`` draws the poster in board space (x along, z up, y = face plane)."""
    r = rng(seed)
    with b.at((x, y, z), rz=rot):
        nl = 3 if w > 5 else 2
        for i in range(nl):
            lx = -w / 2 + 0.4 + (w - 0.8) * i / (nl - 1)
            b.box((0.2, 0.2, legs + h * 0.6), (lx, -0.5, (legs + h * 0.6) / 2), frame, bevel=0.01, seg=1)
            b.box((0.16, 0.16, legs * 1.2), (lx, -1.2, legs * 0.45), frame, bevel=0.01, seg=1, rot=(-0.55, 0, 0))
            b.box((0.5, 0.5, 0.1), (lx, -0.5, 0.05), "concrete_grey", bevel=0.02, seg=1)
        # board frame and face
        zc = legs + h / 2
        b.box((w + 0.25, 0.25, h + 0.25), (0, -0.25, zc), frame, bevel=0.03, seg=1, sub=(1.5, 0, 1.5))
        face = b.box((w, 0.05, h), (0, -0.1, zc), "paint_white", bevel=0, sub=(1.0, 0, 1.0))
        if art:
            with b.at((0, -0.075, legs)):
                art(b, w, h)
        # catwalk with railing
        b.box((w + 0.4, 0.8, 0.06), (0, 0.35, legs - 0.05), "metal_galvdark", bevel=0.01, seg=1)
        for i in range(int(w / 0.15)):
            b.box((0.03, 0.78, 0.02), (-w / 2 + i * 0.15, 0.35, legs - 0.01), "metal_galv", bevel=0)
        b.tube([(-w / 2 - 0.2, 0.75, legs + 0.9), (w / 2 + 0.2, 0.75, legs + 0.9)], 0.02, frame, sides=5)
        for i in range(int(w / 1.0) + 1):
            xx = -w / 2 - 0.2 + (w + 0.4) * i / int(w / 1.0)
            b.cyl(0.015, 0.9, (xx, 0.75, legs), frame, n=5, bevel=0)
        # lamps
        for i in range(int(w / 2.0) + 1):
            xx = -w / 2 + 0.5 + (w - 1.0) * i / max(1, int(w / 2.0))
            b.tube([(xx, 0.7, legs + 0.0), (xx, 1.2, legs + 0.3), (xx, 1.0, legs + 0.55)], 0.02, frame, sides=5)
            b.cyl(0.13, 0.12, (xx, 1.0, legs + 0.5), frame, n=10, r2=0.06, bevel=0.01, seg=1, rot=(0.9, 0, 0))


def clutter(b, x, y, z, seed, n=5, area=1.6):
    """Odds and ends: buckets, a crate, a folded chair, bricks, a coiled hose, a paint can."""
    r = rng(seed)
    for i in range(n):
        px = x + r.uniform(-area / 2, area / 2)
        py = y + r.uniform(-area / 2, area / 2)
        k = r.random()
        if k < 0.25:
            b.cyl(0.14, 0.32, (px, py, z), r.choice(("plastic_white", "plastic_orange", "plastic_blue")), n=10,
                  r2=0.16, bevel=0.01, seg=1)
        elif k < 0.5:
            b.box((0.5, 0.4, 0.32), (px, py, z + 0.16), "wood_light", bevel=0.02, seg=1, rot=(0, 0, r.uniform(0, 3)))
        elif k < 0.65:
            for j in range(3):
                b.box((0.22, 0.1, 0.07), (px + j * 0.02, py, z + 0.035 + j * 0.07), "brick_red", bevel=0.01, seg=1,
                      rot=(0, 0, r.uniform(-0.3, 0.3)))
        elif k < 0.8:
            b.ring(0.18, 0.24, 0.0, 0.05, (px, py, z), "plastic_green", n=12)
            b.ring(0.12, 0.18, 0.05, 0.09, (px, py, z), "plastic_green", n=12)
        else:
            b.cyl(0.09, 0.2, (px, py, z), "metal_white", n=10, bevel=0.01, seg=1)


def roof_extras(b, W, D, z, seed, keep_out=(), n=1.0, ladder=True):
    """Generic lived-in roof layer: conduit runs on little blocks, pitch pans, extra vents, water stains,
    a ladder hook over the back parapet. ``keep_out`` = [(x, y, w, l), ...] areas already in use."""
    r = rng(seed)

    def free(x, y, m=0.6):
        return all(abs(x - kx) > (kw / 2 + m) or abs(y - ky) > (kl / 2 + m) for kx, ky, kw, kl in keep_out)

    # conduit along the back parapet, then out across the roof on blocks
    yb = -D / 2 + 0.55
    xa, xb = -W / 2 + 0.6, W / 2 - 0.6
    pts = [(xa, yb, z + 0.08), (xb * 0.3, yb, z + 0.08)]
    if free(xb * 0.3, yb + 1.5):
        pts.append((xb * 0.3, yb + r.uniform(1.0, 2.5), z + 0.08))
    b.tube(pts, 0.022, "metal_galv", sides=4)
    for (p0, p1) in zip(pts, pts[1:]):
        L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        for k in range(int(L / 1.5) + 1):
            t = k / max(1, int(L / 1.5))
            b.box((0.14, 0.12, 0.06), (p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t, z + 0.03),
                  "concrete_grey", bevel=0)
    # pitch pans and small vents
    for i in range(int(3 * n)):
        for _ in range(10):
            x, y = r.uniform(-W / 2 + 0.8, W / 2 - 0.8), r.uniform(-D / 2 + 0.8, D / 2 - 0.8)
            if free(x, y):
                break
        if r.random() < 0.5:
            b.box((0.3, 0.3, 0.1), (x, y, z + 0.05), "metal_galvdark", bevel=0)
            b.cyl(0.04, 0.35, (x, y, z + 0.1), "metal_black", n=6, bevel=0)
        else:
            vent_pipe(b, x, y, z, h=r.uniform(0.3, 0.7), r=0.045, cap=r.choice(("cone", "goose", "flat")))
    # dark water stains / ponding marks
    for i in range(int(3 * n)):
        x, y = r.uniform(-W / 2 + 1, W / 2 - 1), r.uniform(-D / 2 + 1, D / 2 - 1)
        if not free(x, y, 0.2):
            continue
        pts = []
        rad = r.uniform(0.4, 1.0)
        for k in range(10):
            a = 2 * math.pi * k / 10
            rr = rad * r.uniform(0.7, 1.2)
            pts.append((x + math.cos(a) * rr, y + math.sin(a) * rr * r.uniform(0.6, 1.0)))
        b.decal(b.poly(pts, "roof_patch", z=z + 0.003))
    # access ladder hooks over the back parapet
    lx = r.uniform(-W / 2 + 1.2, W / 2 - 1.2)
    for sx in ((-0.22, 0.22) if ladder else ()):
        b.tube([(lx + sx, -D / 2 + 0.6, z), (lx + sx, -D / 2 + 0.6, z + 1.4), (lx + sx, -D / 2 + 0.1, z + 1.55),
                (lx + sx, -D / 2 - 0.15, z + 1.3)], 0.02, "metal_galvdark", sides=4)


def wet_patch(b, x, y, z, rad, mat="roof_light", wet=0.85, seed="wp"):
    """Damp spot on the roof (under a condenser drain, a ponding hollow): roof material a few mm proud with
    its A (dryness) falling toward the middle."""
    r = rng(seed)
    bm = b.bm
    c = bm.verts.new((x, y, z + 0.004))
    ring = []
    n = 12
    for k in range(n):
        a = 2 * math.pi * k / n
        rr = rad * r.uniform(0.7, 1.2)
        ring.append(bm.verts.new((x + math.cos(a) * rr, y + math.sin(a) * rr * r.uniform(0.6, 1.0), z + 0.004)))
    mid = [bm.verts.new(c.co.lerp(v.co, 0.55)) for v in ring]
    for k in range(n):
        k2 = (k + 1) % n
        bm.faces.new((c, mid[k], mid[k2]))
        bm.faces.new((mid[k], ring[k], ring[k2], mid[k2]))
    vs = b._finish([c] + ring + mid, mat)
    c[b.l_wet] = wet
    for v in mid:
        v[b.l_wet] = wet * 0.7
    b.decal(vs)
    return vs
