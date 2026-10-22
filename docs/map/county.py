"""Design sketch, not game code: python3 docs/map/county.py, then rsvg-convert county.svg -o county.png (with the game fonts on FONTCONFIG_FILE).
Sunset Bay and its county, GTA VI style: grid neighbourhoods at their own angles, stitched together by
curving freeways, a river, coast, bridges, hills, mountains and desert (build/map/county.svg)."""
import math
import random

S = 0.16                       # px per metre
MW, MH = 8000, 6000            # metres (x east, z south)
OX, OY = 30, 150
W, H = 2000, 1250
rng = random.Random(21)
out = []


def P(x, z):
    return OX + x * S, OY + z * S


def catmull(ctrl, step=20.0, closed=False):
    pts = ([ctrl[-1]] + ctrl + [ctrl[0], ctrl[1]]) if closed else ([ctrl[0]] + ctrl + [ctrl[-1]])
    res = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        n = max(2, int(math.dist(p1, p2) / step))
        for k in range(n):
            t = k / n
            res.append(tuple(0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t ** 3) for j in (0, 1)))
    res.append(res[0] if closed else ctrl[-1])
    return res


def d_of(seq, close=False):
    return "M" + " L".join(f"{P(x, z)[0]:.1f},{P(x, z)[1]:.1f}" for x, z in seq) + (" Z" if close else "")


def inside(pt, poly):
    x, z = pt
    c = False
    for i in range(len(poly)):
        (x1, z1), (x2, z2) = poly[i], poly[i - 1]
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / (z2 - z1 + 1e-9) + x1:
            c = not c
    return c


def fill(poly, col, stroke="none", sw=0, extra=""):
    out.append(f'<path d="{d_of(poly, True)}" fill="{col}" stroke="{stroke}" stroke-width="{sw}" {extra}/>')


def stroke(seq, col, sw, extra=""):
    out.append(f'<path d="{d_of(seq)}" stroke="{col}" stroke-width="{sw}" fill="none" stroke-linecap="round" stroke-linejoin="round" {extra}/>')


def ellipse(cx, cz, rx, rz, wob=0.0, n=16, rot=0.0, seed=0):
    r = random.Random(seed)
    res = []
    for i in range(n):
        a = i / n * math.tau
        k = 1 + r.uniform(-wob, wob)
        x, z = math.cos(a) * rx * k, math.sin(a) * rz * k
        res.append((cx + x * math.cos(rot) - z * math.sin(rot), cz + x * math.sin(rot) + z * math.cos(rot)))
    return res


def switchback(a, b, amp, n, seed=0):
    r = random.Random(seed)
    dx, dz = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dz)
    nx, nz = -dz / L, dx / L
    ctrl = [a] + [(a[0] + dx * i / n + nx * (amp if i % 2 else -amp) * r.uniform(0.7, 1.1),
                   a[1] + dz * i / n + nz * (amp if i % 2 else -amp) * r.uniform(0.7, 1.1)) for i in range(1, n)] + [b]
    return catmull(ctrl, 15)


# ------------------------------------------------------------------ geography
coast = catmull([(-60, 1450), (600, 1560), (1200, 1700), (1700, 1850), (2050, 1980), (2280, 2250), (2340, 2600), (2380, 2950),
                 (2420, 3250), (2460, 3520), (2500, 3800), (2520, 4150), (2450, 4500), (2250, 4750), (1950, 4950), (1750, 5250),
                 (1800, 5450), (2100, 5650), (2600, 5700), (3000, 5560), (3500, 5650), (4100, 5720), (4700, 5680), (5300, 5800),
                 (5800, 5900), (6300, 6080)], 25)
land = coast + [(MW + 60, MH + 80), (MW + 60, -60), (-60, -60)]
hills = catmull([(-60, 560), (800, 680), (1600, 820), (2400, 780), (3200, 880), (4000, 930), (4700, 1080), (5200, 1300), (5320, 1700),
                 (4950, 2060), (4400, 2150), (3800, 2140), (3200, 2090), (2700, 2030), (2250, 1930), (1700, 1780), (1200, 1640),
                 (600, 1500), (-60, 1400)], 30, closed=True)
peaks = catmull([(5850, -60), (MW + 60, -60), (MW + 60, 2650), (7400, 2880), (6800, 2700), (6300, 2280), (6000, 1700),
                 (5800, 1000), (5700, 400)], 30, closed=True)
desert = catmull([(6800, 2700), (7400, 2880), (MW + 60, 2650), (MW + 60, MH + 60), (6500, MH + 60), (6650, 5000), (6950, 4000),
                  (6650, 3300)], 30, closed=True)
peninsula = catmull([(1900, 4950), (2350, 4650), (2750, 5050), (3000, 5450), (2600, 5620), (2000, 5550), (1800, 5300)], 30, closed=True)
island = catmull([(150, 4420), (900, 4290), (1500, 4440), (1420, 4720), (700, 4820), (120, 4660)], 30, closed=True)
lake = ellipse(7120, 1150, 470, 170, 0.15, 18, -0.15, 2)
reservoir = ellipse(4650, 1830, 170, 90, 0.2, 14, 0.4, 3)
dry_lake = ellipse(7250, 5250, 520, 300, 0.12, 18, 0.2, 4)
marina = catmull([(2470, 3330), (2750, 3300), (2860, 3420), (2780, 3600), (2500, 3610)], 15, closed=True)
river = catmull([(5000, -60), (5150, 300), (5500, 850), (5720, 1600), (5620, 2400), (5560, 3200), (5420, 4000), (5230, 4800),
                 (4950, 5450), (4900, 5720)], 15)

ZONES = {
    "valley": ([(1700, -60), (5650, -60), (5650, 880), (4700, 1030), (4000, 880), (3200, 830), (2400, 730), (1700, 760)], 0, 260, 160, "#e9e1c4", 5),
    "starlight": ([(2950, 2170), (4300, 2210), (4520, 2500), (4320, 2860), (3600, 2900), (2960, 2800)], 0, 150, 100, "#f6c9d4", 4),
    "piertown": ([(2400, 2520), (2560, 2810), (2960, 2810), (3020, 3170), (2470, 3180)], 22, 120, 90, "#a9ddd5", 4),
    "venice": ([(2480, 3180), (3020, 3170), (3080, 3620), (2880, 3640)], 15, 90, 70, "#c4e6e0", 4),
    "midcity": ([(3010, 2860), (4320, 2870), (4640, 2920), (4560, 3300), (4780, 3760), (3330, 3660), (3060, 3170)], 0, 190, 110, "#f1d9b4", 4),
    "downtown": ([(4660, 2860), (5260, 2860), (5520, 3220), (5410, 3720), (4800, 3760), (4560, 3300)], 36, 105, 105, "#6a5888", 3),
    "eastside": ([(5260, 2420), (6210, 2360), (6300, 3300), (5560, 3510), (5520, 3220), (5260, 2860)], -18, 95, 95, "#f3cf86", 4),
    "basin": ([(3330, 3660), (4780, 3760), (5410, 3720), (5560, 3510), (6300, 3300), (6520, 4300), (6320, 5200), (5400, 5480),
               (4600, 5380), (3520, 5380), (3360, 4600), (3360, 4130)], 0, 210, 125, "#ead8bc", 5),
    "southbay": ([(2560, 4160), (3360, 4130), (3360, 4600), (3520, 5380), (3020, 5440), (2700, 5000), (2430, 4600)], 12, 150, 110, "#d6e6e8", 4),
    "mirage": ([(7020, 3520), (7820, 3500), (7900, 4120), (7120, 4220)], 0, 170, 170, "#f4dcb0", 3),
    "dorada": ([(1050, 4380), (1420, 4450), (1380, 4680), (1060, 4660)], 10, 70, 60, "#fbf4e8", 3),
}
AIRPORT = [(2560, 3700), (3320, 3650), (3360, 4110), (2580, 4150)]
STADIUM = ellipse(4700, 4200, 120, 85, 0.0, 24, 0.0, 5)
TRACK = ellipse(3700, 4320, 230, 110, 0.0, 28, 0.2, 6)
GOLF = ellipse(3650, 2620, 260, 150, 0.2, 16, 0.3, 7)
PARK = ellipse(4250, 1720, 330, 200, 0.2, 14, -0.2, 8)      # Starview park in the hills
MIRAGE_GOLF = ellipse(7450, 3300, 260, 120, 0.2, 14, 0.1, 9)
OILFIELD = ellipse(4050, 4950, 330, 200, 0.2, 14, 0.3, 10)
PORT = [(3050, 5380), (5300, 5480), (5300, 5760), (4700, 5680), (4100, 5720), (3500, 5650), (3020, 5540)]
NOGRID = [AIRPORT, STADIUM, TRACK, GOLF, OILFIELD, PORT, marina, reservoir]

# ------------------------------------------------------------------ draw: sea, land, terrain
out.append(f'<rect width="{W}" height="{H}" fill="#2a1a14"/>')
a, b = P(0, 0); c, d = P(MW, MH)
out.append(f'<defs><clipPath id="map"><rect x="{a}" y="{b}" width="{c - a}" height="{d - b}" rx="12"/></clipPath></defs><g clip-path="url(#map)">')
out.append(f'<rect x="{a}" y="{b}" width="{c - a}" height="{d - b}" fill="#4fa9c8"/>')
for i in range(90):
    x, z = rng.uniform(0, 2400), rng.uniform(1500, 6000)
    if not inside((x, z), land):
        stroke([(x, z), (x + 60, z - 18), (x + 120, z)], "#86cfe4", 1)
fill(land, "#efe3c8", "#f4d896", 5)
fill(hills, "#c4bd86")
fill(peninsula, "#cdc48e")
for k in range(5):
    seq = [(x, z) for (x, z) in catmull([(0, 900 + k * 110), (1200, 1050 + k * 110), (2400, 1100 + k * 100), (3600, 1250 + k * 90),
                                         (4800, 1400 + k * 80)], 40) if inside((x, z), hills)]
    if len(seq) > 2:
        for j in range(0, len(seq) - 1, 1):
            pass
        stroke(seq, "#a69e66", 0.9, 'stroke-dasharray="1 0"')
fill(peaks, "#a99d78")
for k in range(7):
    cx, cz = 6300 + k * 260, 300 + (k % 3) * 600 + 200
    a_, b_ = P(cx, cz)
    out.append(f'<path d="M{a_ - 22:.1f},{b_ + 14:.1f} L{a_:.1f},{b_ - 16:.1f} L{a_ + 22:.1f},{b_ + 14:.1f} Z" fill="#8f8462" stroke="#7a6f50" stroke-width="0.8"/>')
    out.append(f'<path d="M{a_ - 7:.1f},{b_ - 6:.1f} L{a_:.1f},{b_ - 16:.1f} L{a_ + 7:.1f},{b_ - 6:.1f} Z" fill="#f6f2ea"/>')
for i in range(60):
    x, z = rng.uniform(5900, 8000), rng.uniform(0, 2600)
    if inside((x, z), peaks) and not inside((x, z), lake):
        a_, b_ = P(x, z)
        out.append(f'<circle cx="{a_:.1f}" cy="{b_:.1f}" r="2.2" fill="#5f8a4a"/>')     # pines
fill(desert, "#ecd3a0")
for i in range(140):
    x, z = rng.uniform(6500, 8000), rng.uniform(2700, 6000)
    if inside((x, z), desert):
        a_, b_ = P(x, z)
        out.append(f'<circle cx="{a_:.1f}" cy="{b_:.1f}" r="1.2" fill="#b99a5a"/>')
fill(island, "#d3e3a6", "#f4d896", 4)
fill(lake, "#5fb4d0", "#e8dcc0", 2)
fill(reservoir, "#6cc2d8", "#e8dcc0", 2)
fill(dry_lake, "#f4ead6", "#d8c8a0", 1.5)
# parks, golf, the oil field, the airport, the stadium, the racetrack
for poly, col in ((GOLF, "#a9d68a"), (PARK, "#b2cf8c"), (MIRAGE_GOLF, "#a9d68a")):
    fill(poly, col, "#6b8f4f", 1)
fill(OILFIELD, "#d9c9a6", "#8a7a5a", 1)
for i in range(40):
    x, z = 4050 + rng.uniform(-300, 300), 4950 + rng.uniform(-180, 180)
    if inside((x, z), OILFIELD):
        a_, b_ = P(x, z)
        out.append(f'<path d="M{a_ - 3:.1f},{b_ + 2:.1f} L{a_:.1f},{b_ - 3:.1f} L{a_ + 3:.1f},{b_ + 2:.1f}" stroke="#3a2c20" stroke-width="1" fill="none"/>')
fill(AIRPORT, "#dcd6ca", "#7d6e5c", 1)
for (a1, a2) in (((2620, 3790), (3300, 3770)), ((2640, 4020), (3320, 4000))):
    stroke([a1, a2], "#5f5b63", 7)
    stroke([a1, a2], "#ffffff", 0.8, 'stroke-dasharray="6 6"')
fill([(2800, 3860), (3150, 3850), (3150, 3930), (2800, 3940)], "#f4ece0", "#7d6e5c", 1)
fill(STADIUM, "#e8e2d4", "#7d6e5c", 1.4)
fill(ellipse(4700, 4200, 70, 45, 0, 20, 0, 1), "#7cc062")
fill(TRACK, "#c9a77a", "#7d6e5c", 1)
fill(ellipse(3700, 4320, 170, 60, 0, 24, 0.2, 2), "#a9d68a")
# the port: slips of water between terminals, cranes, the bridge
fill(PORT, "#cfcac2", "#7d6e5c", 1)
for x0 in (3300, 3700, 4150, 4600):
    fill([(x0, 5450), (x0 + 120, 5450), (x0 + 140, 5760), (x0 - 10, 5760)], "#4fa9c8")
for i in range(16):
    x = 3100 + i * 130
    a_, b_ = P(x, 5420)
    out.append(f'<rect x="{a_:.1f}" y="{b_:.1f}" width="6" height="3" fill="#c8202a"/>')
fill(marina, "#4fa9c8", "#f4d896", 2)

# ------------------------------------------------------------------ grids: each neighbourhood at its own angle
avenues = []
for name, (poly, ang, bx, bz, col, every) in ZONES.items():
    a_ = math.radians(ang)
    ux, uz = (math.cos(a_), math.sin(a_)), (-math.sin(a_), math.cos(a_))
    ox, oz = poly[0]
    us = [((x - ox) * ux[0] + (z - oz) * ux[1]) for x, z in poly]
    ws = [((x - ox) * uz[0] + (z - oz) * uz[1]) for x, z in poly]
    street = 16 if name != "downtown" else 14
    fill(poly, "#fbf5ea" if name != "downtown" else "#d9d2e4")
    for i in range(int(min(us) // bx) - 1, int(max(us) // bx) + 2):
        for j in range(int(min(ws) // bz) - 1, int(max(ws) // bz) + 2):
            u0, u1 = i * bx + street / 2, (i + 1) * bx - street / 2
            w0, w1 = j * bz + street / 2, (j + 1) * bz - street / 2
            corners = [(ox + ux[0] * u + uz[0] * w, oz + ux[1] * u + uz[1] * w) for u, w in ((u0, w0), (u1, w0), (u1, w1), (u0, w1))]
            centre = (sum(c[0] for c in corners) / 4, sum(c[1] for c in corners) / 4)
            if not all(inside(c, poly) and inside(c, land) for c in corners) or any(inside(centre, q) for q in NOGRID):
                continue
            if name == "downtown":
                fill(corners, "#4e4068")
                # towers on the block, with shadows
                for k in range(rng.randint(1, 3)):
                    su, sw_ = rng.uniform(0.1, 0.55), rng.uniform(0.1, 0.55)
                    sz = rng.uniform(0.3, 0.45)
                    q = [(ox + ux[0] * (u0 + (u1 - u0) * uu) + uz[0] * (w0 + (w1 - w0) * ww), oz + ux[1] * (u0 + (u1 - u0) * uu) + uz[1] * (w0 + (w1 - w0) * ww))
                         for uu, ww in ((su, sw_), (su + sz, sw_), (su + sz, sw_ + sz), (su, sw_ + sz))]
                    fill([(x + 14, z + 14) for x, z in q], "#000000", extra='opacity="0.25"')
                    fill(q, rng.choice(["#8a78b0", "#9a8ac0", "#7a68a0"]), "#3a2c52", 0.5)
            else:
                shade = col
                fill(corners, shade, "#b8a184", 0.4)
    # avenues every few streets
    for i in range(int(min(us) // bx) - 1, int(max(us) // bx) + 2):
        if i % every:
            continue
        seq, run = [], []
        for t in range(int(min(ws)) - 50, int(max(ws)) + 50, 15):
            p = (ox + ux[0] * i * bx + uz[0] * t, oz + ux[1] * i * bx + uz[1] * t)
            if inside(p, poly) and inside(p, land) and not any(inside(p, q) for q in NOGRID):
                run.append(p)
            elif len(run) > 3:
                avenues.append(run); run = []
            else:
                run = []
        if len(run) > 3:
            avenues.append(run)
    for j in range(int(min(ws) // bz) - 1, int(max(ws) // bz) + 2):
        if j % every:
            continue
        run = []
        for t in range(int(min(us)) - 50, int(max(us)) + 50, 15):
            p = (ox + ux[0] * t + uz[0] * j * bz, oz + ux[1] * t + uz[1] * j * bz)
            if inside(p, poly) and inside(p, land) and not any(inside(p, q) for q in NOGRID):
                run.append(p)
            elif len(run) > 3:
                avenues.append(run); run = []
            else:
                run = []
        if len(run) > 3:
            avenues.append(run)
for av in avenues:
    stroke(av, "#ffffff", 2.6)

# ------------------------------------------------------------------ organic roads: hills, coast, canyons, estates
LOCAL = []
ridge = catmull([(300, 1250), (900, 1180), (1500, 1300), (2100, 1250), (2700, 1420), (3300, 1380), (3900, 1500), (4500, 1420), (5050, 1550)], 15)
LOCAL.append(ridge)
for i, (a1, b1) in enumerate((((2250, 1930), (2100, 1250)), ((2900, 2080), (2700, 1420)), ((3500, 2150), (3300, 1380)), ((3200, 860), (3300, 1380)),
                              ((2400, 760), (2100, 1250)), ((4000, 900), (3900, 1500)), ((1500, 1720), (1500, 1300)), ((800, 1550), (900, 1180)))):
    LOCAL.append(switchback(a1, b1, 90, 7, i))
culs = []
for i in range(60):
    j = rng.randrange(20, len(ridge) - 20)
    x, z = ridge[j]
    tx, tz = ridge[j + 1][0] - x, ridge[j + 1][1] - z
    L = math.hypot(tx, tz) + 1e-9
    s_ = rng.choice((-1, 1))
    ln = rng.uniform(150, 320)
    end = (x - tz / L * s_ * ln, z + tx / L * s_ * ln)
    if inside(end, hills):
        LOCAL.append(catmull([(x, z), ((x + end[0]) / 2 + rng.uniform(-60, 60), (z + end[1]) / 2 + rng.uniform(-60, 60)), end], 12))
        culs.append(end)
# Bel Monte: curving estate streets between Starlight and the hills
for k in range(7):
    cx, cz = 2550 + rng.uniform(-150, 250), 2250 + rng.uniform(0, 450)
    LOCAL.append(ellipse(cx, cz, rng.uniform(90, 160), rng.uniform(60, 110), 0.25, 12, rng.uniform(0, 3), k) + [None])
# the peninsula and Isla Dorada: winding roads
LOCAL.append(catmull([(1950, 4980), (2150, 5200), (1900, 5350), (2150, 5500), (2600, 5560), (2900, 5420)], 12))
LOCAL.append(catmull([(2350, 4700), (2450, 5000), (2300, 5250), (2500, 5400)], 12))
LOCAL.append(catmull([(250, 4560), (600, 4420), (1000, 4500), (1350, 4620), (900, 4730), (400, 4700), (250, 4560)], 12))
# Pine Ridge: up the mountain to the lake, round it
LOCAL.append(switchback((6600, 2650), (6750, 1350), 160, 8, 30))
LOCAL.append(ellipse(7120, 1150, 560, 250, 0.12, 20, -0.15, 31) + [None])
# desert roads
LOCAL.append(catmull([(7400, 4200), (7500, 4700), (7700, 5000), (7300, 5550), (7000, 5900)], 20))
LOCAL.append(catmull([(7800, 3800), (7900, 3000), (7700, 2900)], 20))
for seq in LOCAL:
    if seq[-1] is None:
        seq = seq[:-1] + [seq[0]]
        seq = catmull(seq[:-1], 12, closed=True)
    stroke(seq, "#c8b89c", 3.2)
    stroke(seq, "#fbf3e2", 2.2)
for (x, z) in culs:
    a_, b_ = P(x, z)
    out.append(f'<rect x="{a_ - 3:.1f}" y="{b_ - 2:.1f}" width="6" height="4" fill="#ece4d6" stroke="#7d6e5c" stroke-width="0.5"/>')
    out.append(f'<rect x="{a_ - 1.5:.1f}" y="{b_ + 2.5:.1f}" width="3" height="2" fill="#7ed3e6"/>')
# beach houses along the coast road in Seacliff
for t in range(0, 2050, 45):
    x = t
    z = 1450 + (1980 - 1450) * (t / 2050) ** 1.3 - 40
    a_, b_ = P(x, z)
    out.append(f'<rect x="{a_ - 2:.1f}" y="{b_ - 1.5:.1f}" width="4" height="3" fill="{rng.choice(["#ffffff", "#f6d68e", "#a8c8ee"])}" stroke="#7d6e5c" stroke-width="0.4"/>')

# ------------------------------------------------------------------ the river, Sunset Boulevard, the freeways, the bridge
stroke(river, "#a8a297", 7)
stroke(river, "#d8d2c6", 4.6)
stroke(river, "#6cb8d0", 1, 'stroke-dasharray="4 3"')
sunset = catmull([(2060, 1990), (2350, 2200), (2650, 2330), (3000, 2420), (3400, 2380), (3800, 2470), (4150, 2600), (4450, 2760),
                  (4750, 2950), (4980, 3120)], 15)
stroke(sunset, "#8a5a48", 5.2)
stroke(sunset, "#ffe9c8", 3.8)
for k in range(0, len(sunset), 6):
    a_, b_ = P(*sunset[k])
    out.append(f'<circle cx="{a_:.1f}" cy="{b_:.1f}" r="1.6" fill="#4f9a3c"/>')
FREEWAYS = [
    [(-60, 1420), (700, 1530), (1500, 1720), (2080, 1930), (2260, 2300), (2330, 2900), (2400, 3300), (2520, 3650), (2540, 4200),
     (2420, 4580), (2100, 4880), (1880, 5150)],                                                                     # the coast highway
    [(2400, 2950), (3000, 3000), (3600, 3060), (4200, 3150), (4700, 3230), (5100, 3280), (5700, 3260), (6300, 3050), (6700, 2800),
     (7100, 3200), (7400, 3600), (8060, 3900)],                                                                     # the 10, to the desert
    [(3000, -60), (3150, 500), (3320, 1100), (3260, 1700), (3180, 2300), (3200, 3000), (3380, 3700), (3450, 4400), (3600, 5000), (3900, 5400)],  # the 405
    [(4800, -60), (4650, 700), (4480, 1500), (4560, 2300), (4800, 2850), (5000, 3200)],                              # the 101
    [(5000, 3300), (4950, 4000), (4800, 4700), (4550, 5250), (4300, 5600)],                                         # the 110 to the port
    [(5450, 700), (5650, 1700), (5800, 2600), (5950, 3500), (6150, 4400), (6250, 5300), (6350, 6060)],               # the 5
    [(1700, 600), (2600, 680), (3500, 760), (4300, 820), (5000, 830), (5600, 760), (6100, 900)],                     # the Valley freeway
]
FW = [catmull(f, 20) for f in FREEWAYS]
for f in FW:
    stroke(f, "#7a4a1e", 7)
for f in FW:
    stroke(f, "#f2a444", 4.8)
for f in FW:
    stroke(f, "#ffd28a", 0.7, 'stroke-dasharray="5 5"')
stroke([(4300, 5600), (4250, 5760), (4150, 5900)], "#7a4a1e", 7)
stroke([(4300, 5600), (4250, 5760), (4150, 5900)], "#f6f0e4", 4.6)                       # the harbour bridge
stroke(catmull([(2380, 2850), (1500, 3600), (900, 4300)], 20), "#ffffff", 1.2, 'stroke-dasharray="5 5"')     # the ferry to Isla Dorada
stroke(catmull([(3100, 5500), (2000, 5100), (1300, 4600)], 20), "#ffffff", 1.2, 'stroke-dasharray="5 5"')
# the metro
METRO = [(2450, 2800), (2950, 2900), (3500, 2700), (4050, 2560), (4500, 2800), (4950, 3250), (5600, 3000), (5050, 3600),
         (4750, 4200), (3700, 4100), (3000, 3920)]
stroke(catmull(METRO[:6], 15), "#c8202a", 2.2)
stroke(catmull(METRO[5:7], 15), "#c8202a", 2.2)
stroke(catmull([METRO[5]] + METRO[7:], 15), "#c8202a", 2.2)
for p in METRO:
    a_, b_ = P(*p)
    out.append(f'<circle cx="{a_:.1f}" cy="{b_:.1f}" r="3.2" fill="#ffffff" stroke="#c8202a" stroke-width="1.6"/>')
# the sign on the hill, the pier, the lighthouse
a_, b_ = P(3550, 1930)
out.append(f'<text x="{a_:.1f}" y="{b_:.1f}" font-family="Anton" font-size="15" fill="#fffaf0" text-anchor="middle" letter-spacing="3" stroke="#8a7a50" stroke-width="0.8" transform="rotate(-3 {a_:.1f} {b_:.1f})">SUNSET  BAY</text>')
stroke([(2330, 2780), (2150, 2780)], "#c9a97a", 4)
a_, b_ = P(2190, 2780)
out.append(f'<circle cx="{a_:.1f}" cy="{b_:.1f}" r="5" fill="none" stroke="#e55aa0" stroke-width="1.6"/>')
a_, b_ = P(1760, 5330)
out.append(f'<circle cx="{a_:.1f}" cy="{b_:.1f}" r="3.5" fill="#ffffff" stroke="#c8202a" stroke-width="1.6"/>')

# scale references: the street today, the first whole-city sketch
a_, b_ = P(3500, 2400)
out.append(f'<rect x="{a_ - 56 * S:.1f}" y="{b_ - 39 * S:.1f}" width="{112 * S:.1f}" height="{78 * S:.1f}" fill="#ffcf5a" stroke="#2b1d16" stroke-width="0.6"/>')
out.append(f'<rect x="{P(2300, 1750)[0]:.1f}" y="{P(2300, 1750)[1]:.1f}" width="{4100 * S:.1f}" height="{3100 * S:.1f}" fill="none" stroke="#ffcf5a" stroke-width="1.4" stroke-dasharray="6 5" rx="6"/>')


def label(x, z, s, size, col, rot=0, font="Anton", halo="#fff6e4", spacing=2):
    a_, b_ = P(x, z)
    t = f' transform="rotate({rot} {a_:.1f} {b_:.1f})"' if rot else ""
    out.append(f'<text x="{a_:.1f}" y="{b_:.1f}" font-family="{font}" font-weight="900" font-size="{size}" fill="{col}" text-anchor="middle" letter-spacing="{spacing}" stroke="{halo}" stroke-width="3" paint-order="stroke"{t}>{s}</text>')


for (x, z, s, size, col, rot) in (
        (3600, 420, "THE VALLEY", 18, "#6a6038", 0), (2300, 1100, "THE HILLS", 16, "#6a6038", 0), (6900, 400, "PINE RIDGE", 16, "#5a5030", 0),
        (7400, 3050, "PALM MIRAGE", 14, "#8a6a30", 0), (7300, 4700, "THE DESERT", 16, "#8a6a30", 0), (3600, 2250, "STARLIGHT", 15, "#a0285e", 0),
        (2300, 2150, "BEL MONTE", 11, "#7a4a3a", 0), (2700, 3100, "PIER TOWN", 12, "#1f6f80", 0), (5020, 2830, "DOWNTOWN", 15, "#4a2c7a", 0),
        (5850, 2520, "EASTSIDE", 14, "#8a5a10", -10), (3900, 3400, "MID-CITY", 13, "#8a5a30", 0), (5300, 4600, "THE BASIN", 15, "#8a5a30", 0),
        (2850, 4700, "SOUTH BAY", 12, "#1f6f80", 0), (3900, 5850, "THE PORT", 14, "#5a5448", 0), (2900, 4250, "SBX", 12, "#5a5448", 0),
        (800, 4950, "ISLA DORADA", 14, "#eafaff", 0), (900, 2500, "THE PACIFIC", 18, "#eafaff", 0), (900, 1800, "SEACLIFF", 11, "#1f6f80", 8),
        (2350, 5750, "POINT VENTURA", 11, "#5a5030", 0)):
    label(x, z, s, size, col, rot, halo="#2f7f98" if col == "#eafaff" else "#fff6e4")
label(5700, 1300, "THE WASH", 9, "#5a5448", -80, "Nunito", spacing=1)

ERA = {1: "#e55aa0", 2: "#4f9a3c", 3: "#2f9fc0", 4: "#8a5ad0", 0: "#b07a30"}
PLACES = [
    (1, 3500, 2420, 1), (2, 2620, 2380, 1), (3, 5800, 2800, 1), (4, 5600, 2150, 1),
    (5, 3950, 1930, 2), (6, 2700, 1250, 2), (7, 4250, 1640, 2), (8, 4650, 1830, 2), (9, 1400, 1150, 2), (10, 4080, 2150, 2),
    (11, 4300, 450, 2), (12, 5050, 380, 2),
    (13, 1100, 1700, 3), (14, 2240, 2720, 3), (15, 2760, 3420, 3), (16, 2650, 3480, 3), (17, 1200, 4540, 3), (18, 1760, 5330, 3),
    (19, 4880, 3020, 4), (20, 5230, 3620, 4), (21, 4760, 3480, 4), (22, 5320, 2990, 4), (23, 5440, 3330, 4), (24, 2950, 3900, 4),
    (25, 4700, 4200, 4), (26, 3700, 4320, 4), (27, 4050, 4950, 4), (28, 4450, 5520, 4),
    (29, 7120, 1150, 0), (30, 7450, 3800, 0), (31, 7700, 4600, 0), (32, 7250, 5250, 0),
]
# spread overlapping badges in Downtown a little
for n, x, z, e in PLACES:
    a_, b_ = P(x, z)
    out.append(f'<circle cx="{a_:.1f}" cy="{b_:.1f}" r="10.5" fill="{ERA[e]}" stroke="#fff6e4" stroke-width="2.2"/>')
    out.append(f'<text x="{a_:.1f}" y="{b_ + 4.2:.1f}" font-family="Nunito" font-weight="900" font-size="11.5" fill="#fff" text-anchor="middle">{n}</text>')
a_, b_ = P(5400, 5920)
out.append(f'<rect x="{a_:.1f}" y="{b_:.1f}" width="{2000 * S:.1f}" height="6" fill="#2b1d16"/>')
out.append(f'<rect x="{a_:.1f}" y="{b_:.1f}" width="{1000 * S:.1f}" height="6" fill="#fff4dc" stroke="#2b1d16" stroke-width="1"/>')
out.append(f'<text x="{a_ + 2000 * S + 8:.1f}" y="{b_ + 7:.1f}" font-family="Nunito" font-weight="900" font-size="13" fill="#2b1d16">2 km</text>')
out.append('</g>')

# ------------------------------------------------------------------ title and legend
out.append('<text x="30" y="62" font-family="Anton" font-size="44" fill="#fff4dc" letter-spacing="2">SUNSET BAY  ·  THE CITY AND ITS COUNTY</text>')
out.append('<text x="32" y="98" font-family="Nunito" font-weight="700" font-size="20" fill="#e8c9a0">8 by 6 km, GTA VI style: city blocks in neighbourhoods at their own angles, stitched together by curving freeways,</text>')
out.append('<text x="32" y="124" font-family="Nunito" font-weight="700" font-size="20" fill="#e8c9a0">a river, the coast and bridges, with hills, an island, mountains and desert around them. Dashed: the last sketch.</text>')
LX, LY = 1335, 150
out.append(f'<rect x="{LX - 20}" y="{LY - 8}" width="{W - LX + 4}" height="{H - LY - 4}" rx="14" fill="#3a2519"/>')
GROUPS = [
    (1, "STARLIGHT & EASTSIDE  ·  era 1, the BMX", [
        ("Sunset Strip", "the Grand's premieres, the walk of fame"), ("Bel Monte", "Via Bella's boutiques, the Hotel Marquise"),
        ("Eastside", "home, Benny's pawn shop, Vic's darkroom"), ("The Wash", "the concrete river: BMX fast lane, chases")]),
    (2, "THE HILLS & THE VALLEY  ·  era 2", [
        ("The SUNSET BAY sign", "climb it at night"), ("Ridgeline Drive", "mansions, pool parties, heists"),
        ("Starview Observatory", "a midnight meeting"), ("Silver Reservoir", "the morning break-up"),
        ("Serenity Ranch", "the rehab hideaway"), ("Evergreen Memorial", "a star's funeral"),
        ("Paragon Pictures", "the studio lot in the Valley"), ("Late-night TV", "the stage door, the green room")]),
    (3, "THE COAST  ·  era 3", [
        ("Seacliff", "beach houses on the cliffs"), ("The Pier", "the Ferris wheel kiss"),
        ("Boardwalk & canals", "Muscle Beach, a hidden house"), ("The Marina", "yacht parties, jet skis"),
        ("Isla Dorada", "the island resort: ferry or boat"), ("Point Light", "a secret cliff-top wedding")]),
    (4, "DOWNTOWN & THE BASIN  ·  era 4", [
        ("The Daily Exposure", "the tabloid tower; Voss Media"), ("Courthouse & jail", "trials; Lou's night inside"),
        ("Awards Hall", "the finale against Vic"), ("St. Mercy", "a secret birth"), ("Union Station", "the metro's hub"),
        ("SBX Airport", "arrivals, private jets"), ("Bay Stadium", "the star quarterback"), ("Golden Mile", "the racetrack's owners' box"),
        ("The oil fields", "a deal among the pumpjacks"), ("The Port", "the cruise terminal, a smuggling scoop")]),
    (0, "OUT OF TOWN", [
        ("Pine Ridge lodge", "a star's secret cabin by the lake"), ("Palm Mirage", "golf resorts, the desert motel"),
        ("The festival", "three days in the desert"), ("The dry lake", "a stunt rehearsal goes wrong")]),
]
y = LY + 22
n = 0
for era, title, items in GROUPS:
    out.append(f'<text x="{LX - 2}" y="{y}" font-family="Anton" font-size="16" fill="{ERA[era]}" letter-spacing="1.5">{title.replace("&", "&amp;")}</text>')
    y += 22
    for name, desc in items:
        n += 1
        out.append(f'<circle cx="{LX + 9}" cy="{y - 5}" r="10" fill="{ERA[era]}" stroke="#fff6e4" stroke-width="1.8"/>')
        out.append(f'<text x="{LX + 9}" y="{y - 1}" font-family="Nunito" font-weight="900" font-size="11" fill="#fff" text-anchor="middle">{n}</text>')
        out.append(f'<text x="{LX + 27}" y="{y}" font-family="Nunito" font-weight="900" font-size="14" fill="#fff4dc">{name.replace("&", "&amp;")}'
                   f'<tspan dx="8" font-weight="600" font-size="13" fill="#d9b994">{desc}</tspan></text>')
        y += 26.5
    y += 8

svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">' + "\n".join(out) + "</svg>"
open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "county.svg"), "w").write(svg)
print("ok, legend ends at", y)
