"""backdrop_hills: the far distance seen down the boulevard and in the viewfinder.

A ring of low chaparral hills about 330 to 520 m out, a band of distant low city between 200 and 330 m
with a downtown cluster behind the -X end of the street, palm silhouettes on the ridges, and a parody
"SUNSET BAY" sign in big white letters on the hillside straight down the boulevard (+X). Origin at the
centre of the boulevard at road level; Godot's fog does the aerial perspective.
"""

import math

from mathutils import Vector, noise

from .core import rng
from . import facade as F

R_IN, R_OUT = 330.0, 520.0
SIGN_AZ = 0.0                        # on the boulevard axis toward +X, so it shows down the street corridor


def _ang(theta, centre):
    return ((theta - centre + math.pi) % (2 * math.pi)) - math.pi


def hill_h(theta, rr):
    """Hill height at bearing theta and radius rr: rolling ridges with spurs and saddles, a broad peak behind
    the sign, lower in front so the slope faces the street."""
    u = Vector((math.cos(theta) * 3.0, math.sin(theta) * 3.0, 0.0))
    base = 34 + 22 * noise.noise(u * 0.9 + Vector((1.3, 0, 0))) + 12 * noise.noise(u * 2.4 + Vector((0, 4.1, 0)))
    base += 6 * noise.noise(u * 6.0 + Vector((2.2, 1.1, 0.4)))
    # ridged crags so the skyline reads as hills, not a slab: sharp crests, soft saddles
    base += 9 * (1.0 - abs(noise.noise(u * 4.5 + Vector((0.7, 3.3, 1.9))))) ** 2
    base += 3 * abs(noise.noise(u * 14.0 + Vector((5.1, 0.2, 2.6))))
    base += 52 * math.exp(-_ang(theta, SIGN_AZ) ** 2 / 0.1)      # the peak the sign sits on
    base += 16 * math.exp(-_ang(theta, math.pi) ** 2 / 0.3)
    t = min(1.0, max(0.0, (rr - R_IN) / (R_OUT - R_IN)))
    # concave foothills rising to the crest at about 70 % of the depth, then a gentle back slope
    prof = (t / 0.7) ** 1.6 if t < 0.7 else 1.0 - 0.5 * ((t - 0.7) / 0.3) ** 2
    spur = 4 * noise.noise(Vector((math.cos(theta) * 9, math.sin(theta) * 9, t * 3.0)))
    return max(0.0, base * prof + spur * prof) - 0.5


def backdrop_hills(b):
    b.meta["bake"] = dict(ao_dist=25.0, samples=16, ground=False, drip=False)
    r = rng("backdrop")
    bm = b.bm
    nt, nr = 512, 24
    rows = []
    for j in range(nr + 1):
        rr = R_IN - 20 + (R_OUT + 40 - (R_IN - 20)) * j / nr
        rows.append([bm.verts.new((math.cos(2 * math.pi * i / nt) * rr, math.sin(2 * math.pi * i / nt) * rr,
                                   hill_h(2 * math.pi * i / nt, rr))) for i in range(nt)])
    faces = []
    for j in range(nr):
        for i in range(nt):
            i2 = (i + 1) % nt
            faces.append(bm.faces.new((rows[j][i], rows[j][i2], rows[j + 1][i2], rows[j + 1][i])))
    vs = [v for row_ in rows for v in row_]
    b._finish(vs, "soil_hill")
    # chaparral and ravines by face: greener on the lower slopes and in hollows, dusty on the crests
    mi_ch = b.mi("foliage_chaparral")
    mi_dk = b.mi("soil_hilldark")
    for f in faces:
        c = f.calc_center_median()
        n = noise.noise(Vector((c.x * 0.02, c.y * 0.02, 0.5)))
        if n > 0.05 and c.z < 70:
            f.material_index = mi_ch
        elif n < -0.35:
            f.material_index = mi_dk
    # a flat dusty floor under the far city so the horizon never shows through
    ring_in, ring_out = 190.0, R_IN - 20
    inner = [bm.verts.new((math.cos(2 * math.pi * i / 64) * ring_in, math.sin(2 * math.pi * i / 64) * ring_in, -0.4))
             for i in range(64)]
    outer = [bm.verts.new((math.cos(2 * math.pi * i / 64) * ring_out, math.sin(2 * math.pi * i / 64) * ring_out, -0.3))
             for i in range(64)]
    for i in range(64):
        i2 = (i + 1) % 64
        bm.faces.new((inner[i], inner[i2], outer[i2], outer[i]))
    b._finish(inner + outer, "soil_hilldark")
    # distant low city: blocks of flat roofs in warm stucco tones, taller downtown toward -X
    cols = ("stucco_back", "stucco_backwarm", "stucco_peach", "stucco_cream", "stucco_pink", "stucco_sky",
            "concrete_tower")
    for k in range(260):
        th = r.uniform(0, 2 * math.pi)
        rr = r.uniform(205, 320)
        # keep the street corridor clear (|y| small along x) for a clean view down the boulevard
        x, y = math.cos(th) * rr, math.sin(th) * rr
        if abs(y) < 45:
            continue
        down = math.exp(-((th - math.pi + math.pi) % (2 * math.pi) - math.pi) ** 2 / 0.06)
        h = r.uniform(5, 14) + down * r.uniform(20, 90)
        w = r.uniform(10, 26)
        d = r.uniform(10, 24)
        mat = "concrete_tower" if h > 30 else r.choice(cols)
        b.box((w, d, h), (x, y, h / 2 - 0.3), mat, bevel=0, rot=(0, 0, th + r.uniform(-0.2, 0.2)))
        if h > 30:
            for z in range(4, int(h) - 2, 4):
                b.box((w + 0.2, d + 0.2, 0.9), (x, y, z), r.choice(("window_dim", "window_warm", "window_cool")),
                      bevel=0, rot=(0, 0, th))
        elif r.random() < 0.3:
            b.box((2.0, 1.5, 1.2), (x + r.uniform(-3, 3), y + r.uniform(-3, 3), h + 0.3), "metal_galv", bevel=0)
    # a few water towers and a radio mast on the near ridge for scale
    for k in range(3):
        th = r.uniform(0, 2 * math.pi)
        rr = r.uniform(230, 300)
        x, y = math.cos(th) * rr, math.sin(th) * rr
        if abs(y) < 45:
            continue
        b.cyl(4.0, 6.0, (x, y, 14.0), "wood_dark", n=10, bevel=0)
        b.cyl(4.2, 2.0, (x, y, 20.0), "wood_dark", n=10, r2=0.5, bevel=0)
        for i in range(4):
            a = i * math.pi / 2 + 0.7
            b.cyl(0.4, 14.0, (x + math.cos(a) * 3, y + math.sin(a) * 3, 0.0), "metal_rust", n=4, bevel=0)
    # palm silhouettes along the ridges
    for k in range(70):
        th = r.uniform(0, 2 * math.pi)
        if abs(((th - SIGN_AZ + math.pi) % (2 * math.pi)) - math.pi) < 0.2:
            continue                     # keep the sign clear
        rr = r.uniform(R_IN + 10, R_IN + 70)
        x, y = math.cos(th) * rr, math.sin(th) * rr
        z = hill_h(th, rr)
        hgt = r.uniform(14, 24)
        b.cyl(0.35, hgt, (x, y, z - 0.5), "bark_grey", n=4, bevel=0)
        b.blob((x, y, z + hgt), 2.4, "foliage_palmdark", seed=f"bp{k}", subdiv=0, amp=0.5, scale=(1.4, 1.4, 0.6))
    # the sign: SUNSET BAY in big white letters on struts, high on the slope below the crest so it
    # clears the median palms seen down the boulevard
    rr = R_IN + 0.5 * (R_OUT - R_IN)
    th = SIGN_AZ
    gz = hill_h(th, rr)
    sx, sy = math.cos(th) * rr, math.sin(th) * rr
    face_rot = th + math.pi / 2          # the frame's +Y points back at the boulevard
    with b.at((sx, sy, gz + 2.0), rz=face_rot):
        with b.at((0, 0, 0), rx=-0.25):
            F.text(b, "SUNSET BAY", 20.0, 1.2, "paint_white", at=(0.0, 0.0, 10.0), font=F.FONT_SANS, spacing=1.2)
            for k in range(26):
                x = -96 + k * 7.6
                b.box((0.6, 0.6, 12.0), (x, -1.0, 5.0), "metal_galvdark", bevel=0)
        # a scrubby ledge under the letters
        b.box((210.0, 7.0, 3.0), (0.0, 1.0, -1.0), "foliage_chaparral", bevel=0)


GENERATORS = {
    "backdrop_hills": backdrop_hills,
}
