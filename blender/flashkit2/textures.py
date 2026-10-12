"""Seamless 1024 px tiling textures for the big surfaces (asphalt, sidewalk, roof, gravel, stucco).

Everything is generated with periodic noise in numpy (lattices that wrap at the tile edge), so each
texture tiles exactly. Godot maps them in world space (see godot/assets/shaders/surface.gdshaderinc):
the albedo is divided by its own mean colour and multiplied by the material's base colour, so these
are full-colour albedos and the material colour stays in charge of the hue.

Normal maps: the Godot triplanar treats the texture's green channel as the slope along +V (image
rows going down), so green = -dh/drow here. Height maps for the Blender previews (bump) are written
to the preview cache, not to the game.
"""

import math
import os
import struct
import zlib

import numpy as np

SIZE = 1024


# --------------------------------------------------------------------------- #
# PNG writer (no colour management surprises)
# --------------------------------------------------------------------------- #

def write_png(path, arr):
    """arr: HxW (grey), HxWx3 or HxWx4, float 0..1 or uint8. Row 0 is the top of the image."""
    a = np.asarray(arr)
    if a.dtype != np.uint8:
        a = (np.clip(a, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
    if a.ndim == 2:
        ctype, ch = 0, 1
        a = a[:, :, None]
    else:
        ch = a.shape[2]
        ctype = {1: 0, 3: 2, 4: 6}[ch]
    h, w = a.shape[:2]
    raw = b"".join(b"\x00" + a[y].tobytes() for y in range(h))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, ctype, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 6))
    png += chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


# --------------------------------------------------------------------------- #
# Periodic noise
# --------------------------------------------------------------------------- #

def _fade(t):
    return t * t * t * (t * (t * 6 - 15) + 10)


class Tex:
    """Noise helpers bound to one seed; coordinates are in tile units (0..1 wraps)."""

    def __init__(self, seed, size=SIZE):
        self.rng = np.random.default_rng(seed)
        self.n = size
        c = (np.arange(size, dtype=np.float32) + 0.5) / size
        self.u, self.v = np.meshgrid(c, c)     # u along columns, v along rows (row 0 = top)

    # gradient noise evaluated at arbitrary (u, v) in tile units, period 1
    def perlin_at(self, u, v, freq):
        ang = self.rng.uniform(0, 2 * math.pi, (freq, freq)).astype(np.float32)
        gx, gy = np.cos(ang), np.sin(ang)
        x = (u % 1.0) * freq
        y = (v % 1.0) * freq
        x0 = np.floor(x).astype(np.int32)
        y0 = np.floor(y).astype(np.int32)
        fx = x - x0
        fy = y - y0
        x0 %= freq
        y0 %= freq
        x1 = (x0 + 1) % freq
        y1 = (y0 + 1) % freq

        def g(ix, iy, dx, dy):
            return gx[iy, ix] * dx + gy[iy, ix] * dy

        n00 = g(x0, y0, fx, fy)
        n10 = g(x1, y0, fx - 1, fy)
        n01 = g(x0, y1, fx, fy - 1)
        n11 = g(x1, y1, fx - 1, fy - 1)
        a = _fade(fx)
        b = _fade(fy)
        nx0 = n00 + (n10 - n00) * a
        nx1 = n01 + (n11 - n01) * a
        return (nx0 + (nx1 - nx0) * b) * 1.41

    def perlin(self, freq):
        return self.perlin_at(self.u, self.v, freq)

    def fbm_at(self, u, v, freq, octaves=5, gain=0.5, lac=2):
        total = np.zeros_like(u)
        amp, norm, f = 1.0, 0.0, freq
        for _ in range(octaves):
            total += amp * self.perlin_at(u, v, int(f))
            norm += amp
            amp *= gain
            f *= lac
        return total / norm

    def fbm(self, freq, octaves=5, gain=0.5):
        return self.fbm_at(self.u, self.v, freq, octaves, gain)

    def warp(self, freq, amount, octaves=3):
        """Domain-warped coordinates (still periodic)."""
        du = self.fbm(freq, octaves) * amount
        dv = self.fbm(freq, octaves) * amount
        return self.u + du, self.v + dv

    def voronoi_at(self, u, v, cells, jitter=0.9):
        """F1, F2 (in tile units) and the cell id, periodic with ``cells`` per axis."""
        pts = self.rng.uniform(0.5 - jitter / 2, 0.5 + jitter / 2, (cells, cells, 2)).astype(np.float32)
        x = (u % 1.0) * cells
        y = (v % 1.0) * cells
        cx = np.floor(x).astype(np.int32)
        cy = np.floor(y).astype(np.int32)
        f1 = np.full(u.shape, 9.0, np.float32)
        f2 = np.full(u.shape, 9.0, np.float32)
        ident = np.zeros(u.shape, np.int32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                nx = cx + dx
                ny = cy + dy
                wx = nx % cells
                wy = ny % cells
                px = nx + pts[wy, wx, 0]
                py = ny + pts[wy, wx, 1]
                d = np.sqrt((px - x) ** 2 + (py - y) ** 2)
                closer = d < f1
                f2 = np.where(closer, f1, np.minimum(f2, d))
                ident = np.where(closer, wy * cells + wx, ident)
                f1 = np.where(closer, d, f1)
        return f1 / cells, f2 / cells, ident

    def voronoi(self, cells, jitter=0.9):
        return self.voronoi_at(self.u, self.v, cells, jitter)

    def cell_values(self, ident, cells):
        vals = self.rng.uniform(0, 1, cells * cells).astype(np.float32)
        return vals[ident]

    # stamping soft discs along polylines (cracks, seams); wraps at the edges
    def stamp_path(self, field, pts_px, radius, value=1.0, mode="max"):
        n = self.n
        r = int(math.ceil(radius * 2.2)) + 1
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
        for (x, y) in pts_px:
            ix, iy = int(round(x)), int(round(y))
            fx, fy = x - ix, y - iy
            d = np.sqrt((xx - fx) ** 2 + (yy - fy) ** 2)
            k = np.clip(1.0 - d / max(radius, 0.5), 0.0, 1.0)
            k = k * k * (3 - 2 * k) * value
            rows = (np.arange(iy - r, iy + r + 1)) % n
            cols = (np.arange(ix - r, ix + r + 1)) % n
            sub = field[np.ix_(rows, cols)]
            if mode == "max":
                field[np.ix_(rows, cols)] = np.maximum(sub, k)
            else:
                field[np.ix_(rows, cols)] = sub + k
        return field

    def random_walk(self, start, length_px, step=1.5, turn=0.25, heading=None):
        r = self.rng
        x, y = start
        a = r.uniform(0, 2 * math.pi) if heading is None else heading
        pts = []
        for _ in range(int(length_px / step)):
            a += r.normal(0, turn)
            x += math.cos(a) * step
            y += math.sin(a) * step
            pts.append((x, y))
        return pts


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def blur(a, passes=1):
    """Cheap periodic box blur (3x3), ``passes`` times."""
    for _ in range(passes):
        a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0)) / 3.0
        a = (a + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 3.0
    return a


def normal_from_height(h, strength):
    """h in metres-ish units scaled by strength; green = -dh/drow (see module doc)."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * strength
    nx, ny, nz = -dx, -dy, np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    return np.dstack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5])


def srgb(hexstr):
    h = hexstr.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)


def colorize(t, stops):
    """Map a 0..1 field through colour stops [(pos, '#hex'), ...] -> HxWx3."""
    pos = np.array([p for p, _ in stops], np.float32)
    cols = np.stack([srgb(c) for _, c in stops])
    out = np.empty(t.shape + (3,), np.float32)
    for ch in range(3):
        out[..., ch] = np.interp(t, pos, cols[:, ch])
    return out


def lerp3(a, b, t):
    return a + (b - a) * t[..., None]


# --------------------------------------------------------------------------- #
# Asphalt: aggregate, cracks, ravelling, small oil stains (tar snakes and patches are geometry)
# --------------------------------------------------------------------------- #

def asphalt():
    T = Tex(11)
    n = T.n
    # large-scale tone (sun-bleached vs fresher), mid mottling
    tone = T.fbm(3, 4) * 0.5 + 0.5
    mott = T.fbm(12, 4)
    # aggregate: two voronoi scales -> stones; per-stone brightness
    f1, f2, ident = T.voronoi(260, 0.95)
    stone_v = T.cell_values(ident, 260)
    stone_edge = smoothstep(0.0, 0.0012, f2 - f1)           # 0 in the binder gaps
    g1, g2, gid = T.voronoi(110, 0.9)
    big_v = T.cell_values(gid, 110)
    big_mask = (T.cell_values(gid, 110) > 0.82).astype(np.float32) * smoothstep(0.0, 0.002, g2 - g1)
    # binder (dark) vs exposed aggregate (lighter where worn)
    wear = smoothstep(-0.25, 0.55, T.fbm(6, 4))             # worn areas show more stone
    exposed = stone_edge * smoothstep(0.35, 0.9, stone_v * (0.55 + 0.6 * wear))
    # cracks: warped voronoi edges, masked to patches, plus long meandering cracks
    wu, wv = T.warp(4, 0.06)
    c1, c2, _ = T.voronoi_at(wu, wv, 7, 0.85)
    crack_net = 1.0 - smoothstep(0.0006, 0.0026, c2 - c1)
    crack_mask = smoothstep(0.05, 0.35, T.fbm(3, 3))
    au, av = T.warp(9, 0.03)
    a1, a2, _ = T.voronoi_at(au, av, 22, 0.8)                # alligator cracking
    allig = (1.0 - smoothstep(0.0003, 0.0012, a2 - a1)) * smoothstep(0.35, 0.6, T.fbm(4, 3))
    cracks = np.maximum(crack_net * crack_mask, allig * 0.85)
    long_cr = np.zeros((n, n), np.float32)
    for i in range(14):
        pts = T.random_walk((T.rng.uniform(0, n), T.rng.uniform(0, n)), T.rng.uniform(60, 220), step=1.0,
                            turn=0.3)
        T.stamp_path(long_cr, pts, radius=0.85, value=T.rng.uniform(0.5, 0.9))
    cracks = np.maximum(cracks, long_cr)
    # oil stains: small soft dark blobs (big distinctive features would repeat every 4 m)
    oil = np.zeros((n, n), np.float32)
    for i in range(9):
        cx, cy = T.rng.uniform(0, 1), T.rng.uniform(0, 1)
        du = (T.u - cx + 0.5) % 1.0 - 0.5
        dv = (T.v - cy + 0.5) % 1.0 - 0.5
        rr = T.rng.uniform(0.012, 0.03)
        d = np.sqrt((du * T.rng.uniform(0.7, 1.3)) ** 2 + dv ** 2) / rr
        d = d + T.fbm(16, 2) * 0.45
        oil = np.maximum(oil, (1.0 - smoothstep(0.3, 1.0, d)) * T.rng.uniform(0.25, 0.55))
    # ravelled spots: binder lost, stones loose (lighter, rough)
    ravel = smoothstep(0.42, 0.62, T.fbm(14, 4)) * smoothstep(0.1, 0.5, T.fbm(3, 2))
    # ---- albedo
    binder = colorize(tone * 0.6 + mott * 0.15 + 0.2,
                      [(0.0, "#4a4644"), (0.5, "#5a5552"), (1.0, "#6b6560")])
    stone_col = colorize(stone_v, [(0.0, "#77716b"), (0.5, "#8f8880"), (0.8, "#a59c92"), (1.0, "#b8b0a6")])
    big_col = colorize(big_v, [(0.0, "#6f6a66"), (1.0, "#a29a90")])
    col = lerp3(binder, stone_col, exposed * 0.75)
    col = lerp3(col, big_col, big_mask * 0.6)
    col = lerp3(col, stone_col * 1.05, ravel * 0.35)
    col = lerp3(col, srgb("#423e3d"), oil)
    col = lerp3(col, srgb("#2f2b29"), cracks * 0.75)
    # dusty fine speckle
    speck = T.perlin(400) * 0.03
    col = col + speck[..., None]

    # ---- height (0..1 ~ 1 cm)
    hgt = exposed * 0.35 + big_mask * 0.4 + stone_edge * 0.12
    hgt += T.fbm(48, 3) * 0.06
    hgt -= cracks * 0.7
    hgt += ravel * (stone_v - 0.5) * 0.3
    hgt -= oil * 0.05
    nrm = normal_from_height(blur(hgt, 1), 2.2)
    return col, nrm, hgt


# --------------------------------------------------------------------------- #
# Sidewalk: square concrete tiles on a 1 m grid (4 x 4 per tile) with joints and wear
# --------------------------------------------------------------------------- #

def sidewalk():
    T = Tex(23)
    n = T.n
    tiles = 4
    tu = T.u * tiles
    tv = T.v * tiles
    iu = np.floor(tu).astype(np.int32) % tiles
    iv = np.floor(tv).astype(np.int32) % tiles
    fu = tu - np.floor(tu)
    fv = tv - np.floor(tv)
    tid = iv * tiles + iu
    tile_tone = T.rng.uniform(-1, 1, tiles * tiles).astype(np.float32)[tid]
    tile_hue = T.rng.uniform(-1, 1, tiles * tiles).astype(np.float32)[tid]
    # slightly irregular joints: wobble the joint position (not its width) with low noise
    fu = (fu + T.fbm(6, 2) * 0.01) % 1.0
    fv = (fv + T.fbm(6, 2) * 0.01) % 1.0
    du = np.minimum(fu, 1 - fu) / tiles
    dv = np.minimum(fv, 1 - fv) / tiles
    dj = np.minimum(du, dv)                                   # distance to the nearest joint (tile units)
    jw = 1.3 / n
    joint = 1.0 - smoothstep(jw * 0.6, jw * 1.8, dj)
    bevel = 1.0 - smoothstep(jw * 1.6, jw * 5.0, dj)           # rounded tile edges
    # chipped corners / edges
    chips = smoothstep(0.55, 0.8, T.fbm(64, 3)) * (1 - smoothstep(jw * 2, jw * 9, dj))
    # concrete body: mottling, aggregate flecks, broom finish
    mott = T.fbm(10, 5)
    fine = T.fbm(90, 3)
    fu1, fu2, fid = T.voronoi(300, 0.9)
    fleck = T.cell_values(fid, 300)
    fleck = smoothstep(0.93, 0.995, fleck) * smoothstep(0.0, 0.0008, fu2 - fu1)
    pores = (T.cell_values(fid, 300) > 0.96).astype(np.float32) * (1 - smoothstep(0.0, 0.0009, fu1))
    blotch = smoothstep(0.1, 0.6, T.fbm(4, 5)) * smoothstep(-0.3, 0.4, T.fbm(9, 3))
    # directional broom lines along u: high frequency in v only
    bl = np.sin(T.v * 2 * math.pi * 260 + T.fbm(20, 2) * 6.0) * 0.5 + 0.5
    broom = bl * smoothstep(-0.2, 0.4, T.fbm(5, 2))
    # stains: chewing gum spots, drips, darker dirt near joints
    gum = np.zeros((n, n), np.float32)
    for i in range(45):
        cx, cy = T.rng.uniform(0, n, 2)
        T.stamp_path(gum, [(cx, cy)], radius=T.rng.uniform(1.4, 3.0), value=T.rng.uniform(0.25, 0.7))
    stains = smoothstep(0.2, 0.75, T.fbm(5, 4)) * 0.6
    dirt_joint = 1.0 - smoothstep(jw, jw * 14, dj)
    # hairline cracks on a few tiles
    cr = np.zeros((n, n), np.float32)
    for i in range(4):
        pts = T.random_walk((T.rng.uniform(0, n), T.rng.uniform(0, n)), T.rng.uniform(90, 240), step=1.0, turn=0.09)
        T.stamp_path(cr, pts, radius=0.8, value=0.8)

    base = colorize(0.5 + 0.09 * tile_tone + 0.2 * mott,
                    [(0.0, "#bcae99"), (0.5, "#cdc1ad"), (1.0, "#dbd0bd")])
    warm = np.dstack([tile_hue * 0.008, tile_hue * 0.002, -tile_hue * 0.006])
    col = base + warm + (fine * 0.03)[..., None]
    col = lerp3(col, srgb("#e4dacb"), fleck * 0.35)
    col = lerp3(col, srgb("#8f8270"), pores * 0.5)
    col = lerp3(col, srgb("#d8cdbb") * 0.97, broom * 0.06)
    col = lerp3(col, srgb("#a99a85"), blotch * 0.35)
    col = lerp3(col, srgb("#9a8c79"), stains * 0.25)
    col = lerp3(col, srgb("#93846f"), dirt_joint * 0.3)
    col = lerp3(col, srgb("#665a4c"), gum * 0.6)
    col = lerp3(col, srgb("#8a7c69"), chips * 0.45)
    col = lerp3(col, srgb("#7b6d5c"), joint * 0.85)
    col = lerp3(col, srgb("#7d705f"), cr * 0.6)

    hgt = 0.6 + tile_tone * 0.02 + fine * 0.015 + broom * 0.01
    hgt -= bevel * 0.25
    hgt -= joint * 0.45
    hgt -= chips * 0.2
    hgt -= cr * 0.15
    hgt -= pores * 0.08
    hgt += gum * 0.06
    nrm = normal_from_height(blur(hgt, 1), 3.0)
    return col, nrm, hgt


# --------------------------------------------------------------------------- #
# Roof: granulated membrane rolls (1 m wide), lapped seams, patches, ponding stains
# --------------------------------------------------------------------------- #

def roof():
    T = Tex(37)
    n = T.n
    rolls = 4
    rv = T.v * rolls
    roll_id = np.floor(rv).astype(np.int32) % rolls
    fv = rv - np.floor(rv)
    # end laps: one per roll at a random u
    lap_u = T.rng.uniform(0, 1, rolls).astype(np.float32)[roll_id]
    du = (T.u - lap_u) % 1.0
    seg = (du > 0.5).astype(np.int32)                         # two sheets per roll row
    sheet = roll_id * 2 + seg
    sheet_tone = T.rng.uniform(-1, 1, rolls * 2).astype(np.float32)[sheet]
    # side lap: the upper sheet overlaps ~6 cm at the roll boundary (fv near 0)
    lap_w = 0.06
    side_lap = smoothstep(0.0, 0.012, fv) * (1 - smoothstep(lap_w - 0.01, lap_w, fv))
    lap_edge = 1 - smoothstep(0.0, 0.01, np.abs(fv - lap_w))   # the visible seam line
    end_d = np.minimum(np.abs(du - 0.5), 0.5 - np.abs(du - 0.5))
    end_lap = 1 - smoothstep(0.002, 0.005, end_d)
    # granules
    gran = T.perlin(420) * 0.5 + T.perlin(260) * 0.5
    g1, g2, gid = T.voronoi(330, 0.95)
    grain_v = T.cell_values(gid, 330)
    mott = T.fbm(6, 5)
    # ponding stains: rings of dried dirt
    pond = np.zeros((n, n), np.float32)
    ring = np.zeros((n, n), np.float32)
    for i in range(4):
        cx, cy = T.rng.uniform(0, 1, 2)
        dU = (T.u - cx + 0.5) % 1.0 - 0.5
        dV = (T.v - cy + 0.5) % 1.0 - 0.5
        r = T.rng.uniform(0.06, 0.13)
        d = np.sqrt(dU ** 2 * T.rng.uniform(0.5, 1.5) + dV ** 2) / r + T.fbm(10, 3) * 0.4
        pond = np.maximum(pond, 1 - smoothstep(0.6, 1.0, d))
        ring = np.maximum(ring, (1 - smoothstep(0.0, 0.08, np.abs(d - 0.95))))
    # patches: cut sheets with rounded corners
    patch = np.zeros((n, n), np.float32)
    patch_edge = np.zeros((n, n), np.float32)
    for i in range(3):
        x0, y0 = T.rng.uniform(0, 1, 2)
        w, h = T.rng.uniform(0.08, 0.18), T.rng.uniform(0.06, 0.14)
        dU = (T.u - x0 + 0.5) % 1.0 - 0.5
        dV = (T.v - y0 + 0.5) % 1.0 - 0.5
        qx = np.abs(dU) - w / 2
        qy = np.abs(dV) - h / 2
        rad = 0.02
        sd = np.sqrt(np.maximum(qx + rad, 0) ** 2 + np.maximum(qy + rad, 0) ** 2) + np.minimum(np.maximum(qx, qy) + rad, 0) - rad
        sd = sd + T.fbm(24, 3) * 0.006
        patch = np.maximum(patch, 1 - smoothstep(-0.002, 0.002, sd))
        patch_edge = np.maximum(patch_edge, 1 - smoothstep(0.0, 0.0035, np.abs(sd + 0.001)))
    # small blisters
    b1, b2, bid = T.voronoi(40, 0.9)
    blist = (T.cell_values(bid, 40) > 0.93).astype(np.float32) * (1 - smoothstep(0.0, 0.006, b1))

    t = 0.5 + 0.16 * sheet_tone + 0.18 * mott
    base = colorize(t, [(0.0, "#8d8781"), (0.5, "#a39d95"), (1.0, "#b9b2a8")])
    col = base + ((grain_v - 0.5) * 0.09 + gran * 0.03)[..., None]
    col = lerp3(col, srgb("#8e8780"), patch * 0.45)
    col = lerp3(col, srgb("#6c655f"), patch_edge * 0.45)
    col = lerp3(col, srgb("#c4bdb3"), side_lap * 0.22)
    col = lerp3(col, srgb("#77706a"), lap_edge * 0.35)
    col = lerp3(col, srgb("#7e776f"), end_lap * 0.25)
    streak = smoothstep(0.2, 0.8, T.fbm(5, 4)) * smoothstep(-0.2, 0.5, T.fbm_at(T.u, T.v, 2, 2))
    col = lerp3(col, srgb("#8a8177"), streak * 0.2)
    col = lerp3(col, srgb("#8c8378"), pond * 0.18)
    col = lerp3(col, srgb("#776d62"), ring * 0.22)
    col = lerp3(col, srgb("#c8c1b6"), blist * 0.4)

    hgt = 0.5 + gran * 0.05 + (grain_v - 0.5) * 0.06 + side_lap * 0.3 - lap_edge * 0.1 + end_lap * 0.15
    hgt += patch * 0.25 + patch_edge * 0.1 + blist * 0.4 - pond * 0.03
    hgt += T.fbm(14, 3) * 0.08                                  # membrane wrinkles
    nrm = normal_from_height(blur(hgt, 1), 2.5)
    return col, nrm, hgt


# --------------------------------------------------------------------------- #
# Gravel: rounded pebbles (Godot repeats it every 2 m, so pebbles are ~1.5-3 cm)
# --------------------------------------------------------------------------- #

def gravel():
    """Rounded river-rock ballast. No normal map for gravel in Godot, so the pebbles carry a soft
    baked top light (dome shading, darker gaps) in the albedo."""
    T = Tex(41)
    wu, wv = T.warp(24, 0.003)
    f1, f2, ident = T.voronoi_at(wu, wv, 70, 1.0)
    val = T.cell_values(ident, 70)
    kind = T.cell_values(ident, 70)
    size = T.cell_values(ident, 70)
    edge = (f2 - f1) * 70                                  # ~0 on the boundary, ~0.5+ in the middle
    gapw = 0.07 + 0.06 * size
    e = np.clip((edge - gapw) / 0.42, 0.0, 1.0)
    dome = np.sqrt(e * (2 - e))                            # rounded profile rising from the gap
    dome = blur(dome, 1)
    inside = smoothstep(0.0, 0.08, e)
    gy, gx = np.gradient(dome)
    light = np.clip(0.88 + (-gx - gy) * 3.2, 0.6, 1.18)
    pal = [(0.0, "#8a837b"), (0.3, "#a49b90"), (0.55, "#bdb3a4"), (0.75, "#cfc6b6"), (0.9, "#ddd6ca"), (1.0, "#e9e4da")]
    col = colorize(val, pal)
    rust = kind > 0.9
    col[rust] = col[rust] * np.array([1.04, 0.9, 0.78], np.float32)
    dark = kind < 0.08
    col[dark] = col[dark] * 0.7
    col = col * (light * (0.86 + 0.14 * dome))[..., None]
    col = col + (T.perlin(420) * 0.03)[..., None]
    gap = srgb("#5a5047")
    dust = smoothstep(0.1, 0.7, T.fbm(6, 3))
    gapc = lerp3(np.broadcast_to(gap, col.shape).copy(), np.broadcast_to(srgb("#9a8e7d"), col.shape).copy(), dust * 0.5)
    col = lerp3(gapc, col, inside)
    hgt = dome * inside
    return col, normal_from_height(hgt, 3.0), hgt


# --------------------------------------------------------------------------- #
# Stucco relief: sand-float finish with soft trowel undulations (Godot repeats it every 2 m)
# --------------------------------------------------------------------------- #

def stucco():
    T = Tex(53)
    # trowel swirls: warped low frequency
    wu, wv = T.warp(6, 0.05)
    trowel = T.fbm_at(wu, wv, 10, 4) * 0.5
    # sand float: pits and grains
    f1, f2, ident = T.voronoi(220, 0.95)
    grain = T.cell_values(ident, 220)
    pits = (grain > 0.9).astype(np.float32) * (1 - smoothstep(0.0, 0.0018, f1))
    bumps = smoothstep(0.0, 0.002, f2 - f1) * (grain - 0.5) * 0.6
    fine = T.fbm(160, 3)
    hgt = trowel * 0.6 + bumps * 0.25 + fine * 0.2 - pits * 0.5
    hgt = blur(hgt, 1)
    nrm = normal_from_height(hgt, 5.0)
    return None, nrm, hgt


GENERATORS = {
    "asphalt": asphalt,
    "sidewalk": sidewalk,
    "roof": roof,
    "gravel": gravel,
    "stucco": stucco,
}


def build_all(out_dir, cache_dir, only=None):
    """Write <name>_albedo.png / <name>_normal.png into out_dir and heights into cache_dir.
    Returns {name: mean sRGB of the albedo}."""
    means = {}
    for name, fn in GENERATORS.items():
        if only and name not in only:
            continue
        col, nrm, hgt = fn()
        if col is not None:
            col = np.clip(col, 0, 1)
            write_png(os.path.join(out_dir, f"{name}_albedo.png"), col)
            means[name] = tuple(float(x) for x in col.reshape(-1, 3).mean(0))
        if nrm is not None and name != "gravel":
            write_png(os.path.join(out_dir, f"{name}_normal.png"), nrm)
        h = hgt - hgt.min()
        h = h / max(h.max(), 1e-6)
        write_png(os.path.join(cache_dir, f"{name}_height.png"), h)
        if col is not None:
            write_png(os.path.join(cache_dir, f"{name}_albedo_2x2.png"), np.tile(col, (2, 2, 1))[::2, ::2])
        print(f"  texture {name}: done" + (f" mean {means[name]}" if name in means else ""))
    return means
