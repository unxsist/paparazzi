"""Decals for Godot to project onto the street, sidewalks and walls (docs/art/ASSET_SPEC.md "Decals"):
RGBA PNGs with soft alpha edges in godot/assets/decals/, some with a ``_normal.png``.

Stains, cracks, gum, petals, leaves, tyre marks, the drain stain and the puddle are painted with numpy
(seamless noise from textures.Tex). Posters, flyers and graffiti carry type and are rendered as tiny flat
Cycles scenes (emission shaders, transparent film, orthographic camera). All parody: no real brands or people.
"""

import math
import os

import numpy as np

from .textures import Tex, blur, colorize, normal_from_height, smoothstep, srgb, write_png


def _rgba(col, alpha):
    return np.dstack([np.clip(col, 0, 1), np.clip(alpha, 0, 1)])


def _radial(T, cx, cy, rx, ry, warp=0.0, wf=6):
    du = (T.u - cx) / rx
    dv = (T.v - cy) / ry
    d = np.sqrt(du * du + dv * dv)
    if warp:
        d = d + T.fbm(wf, 3) * warp
    return d


# --------------------------------------------------------------------------- #
# numpy decals
# --------------------------------------------------------------------------- #

def oil(seed):
    T = Tex(100 + seed, 512)
    d = _radial(T, 0.5, 0.5, 0.34, 0.28 + 0.05 * seed, warp=0.4, wf=5)
    core = 1 - smoothstep(0.78, 0.98, d)
    blobs = 1 - smoothstep(0.75, 0.95, _radial(T, 0.66, 0.36, 0.11, 0.09, 0.4, 9))
    drips = 1 - smoothstep(0.7, 0.95, _radial(T, 0.3, 0.68, 0.07, 0.06, 0.4, 11))
    shape = np.maximum(np.maximum(core, blobs), drips)
    inner = 0.82 + 0.18 * T.fbm(14, 3)
    a = shape * inner * 0.92
    ring = np.exp(-((d - 0.86) / 0.05) ** 2) * core
    col = colorize(T.fbm(10, 3) * 0.5 + 0.5, [(0.0, "#0c0b0a"), (0.5, "#16130f"), (1.0, "#211c17")])
    sheen = colorize(T.fbm(7, 2) * 0.5 + 0.5, [(0.0, "#3d3560"), (0.35, "#245252"), (0.7, "#5a4d22"), (1.0, "#4d2442")])
    col = col + (sheen - col) * (ring * 0.45)[..., None]
    return _rgba(col, np.clip(a + ring * 0.1, 0, 1)), None


def crack(seed):
    T = Tex(200 + seed, 1024)
    n = T.n
    field = np.zeros((n, n), np.float32)
    # a main crack with branches
    x, y = n * 0.12, n * (0.35 + 0.1 * seed)
    a = T.rng.uniform(-0.3, 0.3)
    pts = []
    for i in range(int(n * 0.85)):
        a += T.rng.normal(0, 0.12)
        a = max(-0.8, min(0.8, a))
        x += math.cos(a)
        y += math.sin(a)
        pts.append((x, y))
    _stamp_line(field, pts, 2.6)
    for k in range(6):
        j = int(T.rng.uniform(0.1, 0.9) * len(pts))
        bx, by = pts[j]
        ba = T.rng.choice([-1, 1]) * T.rng.uniform(0.6, 1.3)
        bp = []
        for i in range(int(T.rng.uniform(80, 260))):
            ba += T.rng.normal(0, 0.15)
            bx += math.cos(ba)
            by += math.sin(ba)
            bp.append((bx, by))
        _stamp_line(field, bp, 1.6)
    field = np.clip(field, 0, 1)
    edge = blur(field, 3)
    a = np.clip(edge * 1.4, 0, 1) * (1 - _edge_fade(T, 0.08))
    col = colorize(field, [(0.0, "#3a3532"), (0.6, "#1d1a18"), (1.0, "#0f0d0c")])
    hgt = 1.0 - blur(field, 1) * 0.9
    nrm = normal_from_height(hgt, 6.0)
    nrm_a = np.dstack([nrm, a])
    return _rgba(col, a), nrm_a


def _stamp_line(field, pts, rad):
    n = field.shape[0]
    r = int(math.ceil(rad * 2)) + 1
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
    for (x, y) in pts:
        ix, iy = int(round(x)), int(round(y))
        if not (r <= ix < n - r and r <= iy < n - r):
            continue
        d = np.sqrt((xx - (x - ix)) ** 2 + (yy - (y - iy)) ** 2)
        k = np.clip(1 - d / rad, 0, 1)
        sub = field[iy - r:iy + r + 1, ix - r:ix + r + 1]
        field[iy - r:iy + r + 1, ix - r:ix + r + 1] = np.maximum(sub, k)


def _edge_fade(T, w):
    du = np.minimum(T.u, 1 - T.u)
    dv = np.minimum(T.v, 1 - T.v)
    return 1 - smoothstep(0.0, w, np.minimum(du, dv))


def gum():
    T = Tex(300, 512)
    col = np.zeros((T.n, T.n, 3), np.float32) + srgb("#3a3634")
    a = np.zeros((T.n, T.n), np.float32)
    for k in range(34):
        cx, cy = T.rng.uniform(0.08, 0.92, 2)
        rr = T.rng.uniform(0.012, 0.03)
        d = _radial(T, cx, cy, rr, rr * T.rng.uniform(0.8, 1.2), warp=0.15, wf=24)
        spot = 1 - smoothstep(0.7, 1.0, d)
        tone = T.rng.uniform(0.2, 0.55)
        a = np.maximum(a, spot * T.rng.uniform(0.6, 0.95))
        rim = np.exp(-((d - 0.85) / 0.12) ** 2) * 0.3
        col = col + ((np.zeros(3) + tone * 0.8 + rim[..., None] * 0.5) - col) * spot[..., None]
    return _rgba(col, a), None


def _scatter_cards(T, n, colours, size, shapes="petal", gravity=None):
    col = np.zeros((T.n, T.n, 3), np.float32)
    a = np.zeros((T.n, T.n), np.float32)
    N = T.n
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32) / N
    for k in range(n):
        if gravity is not None:
            cx = T.rng.uniform(0.05, 0.95)
            cy = min(0.95, max(0.05, T.rng.normal(gravity, 0.18)))
        else:
            cx, cy = T.rng.uniform(0.05, 0.95, 2)
        s = size * T.rng.uniform(0.7, 1.3)
        ang = T.rng.uniform(0, math.pi)
        c, sn = math.cos(ang), math.sin(ang)
        r0 = int(max(0, (cy - s * 1.5) * N)), int(min(N, (cy + s * 1.5) * N))
        c0 = int(max(0, (cx - s * 1.5) * N)), int(min(N, (cx + s * 1.5) * N))
        X = xx[r0[0]:r0[1], c0[0]:c0[1]] - cx
        Y = yy[r0[0]:r0[1], c0[0]:c0[1]] - cy
        u = (X * c + Y * sn) / s
        v = (-X * sn + Y * c) / s
        if shapes == "petal":      # heart-ish papery bract
            m = (u * u * 1.2 + (v - 0.15 * np.abs(u)) ** 2 * 1.6) < 0.55
            vein = np.abs(u) < 0.06
        else:                      # long leaf
            m = (u * u * 0.18 + v * v * 3.5) < 0.35
            vein = np.abs(v) < 0.04
        m = m.astype(np.float32)
        base = srgb(colours[T.rng.integers(len(colours))])
        shade = T.rng.uniform(0.75, 1.1)
        tgt = np.broadcast_to(base * shade, X.shape + (3,)).copy()
        tgt = tgt * (1 - vein[..., None] * 0.2)
        sub = col[r0[0]:r0[1], c0[0]:c0[1]]
        col[r0[0]:r0[1], c0[0]:c0[1]] = sub + (tgt - sub) * m[..., None]
        a[r0[0]:r0[1], c0[0]:c0[1]] = np.maximum(a[r0[0]:r0[1], c0[0]:c0[1]], m * T.rng.uniform(0.85, 1.0))
    return col, blur(a, 1)


def petals():
    T = Tex(400, 1024)
    col, a = _scatter_cards(T, 260, ("#b0126f", "#d42a93", "#c21a7e", "#e04aa0", "#8f0f5a"), 0.022, "petal",
                            gravity=0.5)
    leaf_c, leaf_a = _scatter_cards(T, 30, ("#3a6e2f", "#4f7a3a", "#8a7a3a"), 0.03, "leaf")
    col = col + (leaf_c - col) * (leaf_a * (1 - a))[..., None]
    a = np.maximum(a, leaf_a)
    return _rgba(col, a), None


def leaves():
    T = Tex(450, 1024)
    col, a = _scatter_cards(T, 70, ("#8a6a34", "#a8823f", "#6e7a35", "#b39a5a", "#7a5a2a"), 0.06, "leaf")
    p_c, p_a = _scatter_cards(T, 50, ("#8a6fd6", "#6c4fbd"), 0.018, "petal")
    col = col + (p_c - col) * (p_a * (1 - a * 0.5))[..., None]
    return _rgba(col, np.maximum(a, p_a)), None


def tyre_marks():
    T = Tex(500, 1024)
    n = T.n
    field = np.zeros((n, n), np.float32)
    for k, off in enumerate((-0.13, 0.13)):
        pts = []
        for i in range(n):
            t = i / n
            x = 0.5 + off + 0.12 * math.sin(t * 2.2 + 0.4) * t
            pts.append((x * n, t * n))
        _stamp_line(field, pts, n * 0.045)
    tread = 0.8 + 0.2 * np.sin(T.v * 2 * math.pi * 60)
    a = blur(field, 4) * tread * (0.45 + 0.45 * smoothstep(0.0, 0.8, T.v)) * (1 - _edge_fade(T, 0.06))
    a = a * (0.7 + 0.3 * T.fbm(30, 2))
    col = np.zeros((n, n, 3), np.float32) + srgb("#141313")
    return _rgba(col, np.clip(a * 0.9, 0, 1)), None


def drain_stain():
    T = Tex(600, 512)
    u = T.u - 0.5
    v = T.v
    fan = np.exp(-(u / (0.12 + 0.35 * v)) ** 2) * (1 - smoothstep(0.55, 1.0, v))
    streak = (0.6 + 0.4 * np.sin(u * 60 + T.fbm(8, 2) * 4)) * (0.7 + 0.3 * T.fbm(16, 3))
    a = np.clip(fan * streak * 1.1, 0, 1) * (1 - _edge_fade(T, 0.05))
    col = colorize(v, [(0.0, "#1e1a16"), (0.5, "#3a3026"), (1.0, "#4a3e30")])
    return _rgba(col, a * 0.85), None


def puddle():
    T = Tex(700, 1024)
    d = _radial(T, 0.5, 0.5, 0.42, 0.3, warp=0.3, wf=4)
    lob = _radial(T, 0.68, 0.62, 0.18, 0.14, warp=0.3, wf=7)
    m = np.minimum(d, lob * 1.1)
    a = 1 - smoothstep(0.82, 1.0, m)
    damp = (1 - smoothstep(0.95, 1.25, m)) * 0.35
    a = np.maximum(a, damp)
    col = np.zeros((T.n, T.n, 3), np.float32) + srgb("#262a2c")
    return _rgba(col, a), None


# --------------------------------------------------------------------------- #
# Cycles 2D renders (type)
# --------------------------------------------------------------------------- #

class Flat:
    """A tiny flat-shaded 2D scene in its own Blender scene: shapes and text with emission materials,
    rendered top-down by an orthographic camera onto a transparent film."""

    def __init__(self, w, h):
        import bpy
        self.bpy = bpy
        self.scene = bpy.data.scenes.new("_decal")
        sc = self.scene
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = 6
        sc.cycles.use_denoising = False
        sc.render.film_transparent = True
        sc.render.resolution_x, sc.render.resolution_y = w, h
        sc.render.resolution_percentage = 100
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGBA"
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
        sc.world = bpy.data.worlds.new("_decal_world")
        sc.world.use_nodes = True
        sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0
        cd = bpy.data.cameras.new("_decal_cam")
        cd.type = "ORTHO"
        self.aspect = w / h
        cd.ortho_scale = max(self.aspect, 1.0)      # spans the larger image side
        cam = bpy.data.objects.new("_decal_cam", cd)
        sc.collection.objects.link(cam)
        cam.location = (0, 0, 10)
        sc.camera = cam
        self.W, self.H = (self.aspect, 1.0) if self.aspect >= 1 else (self.aspect, 1.0)
        self.z = 0.0
        self.mats = {}

    def mat(self, hexc, alpha=1.0):
        key = (hexc, alpha)
        if key in self.mats:
            return self.mats[key]
        bpy = self.bpy
        from .core import hex_to_linear
        m = bpy.data.materials.new("_dm")
        m.use_nodes = True
        nt = m.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = hex_to_linear(hexc) + (1.0,)
        if alpha < 1.0:
            tr = nt.nodes.new("ShaderNodeBsdfTransparent")
            mx = nt.nodes.new("ShaderNodeMixShader")
            mx.inputs[0].default_value = alpha
            nt.links.new(tr.outputs[0], mx.inputs[1])
            nt.links.new(em.outputs[0], mx.inputs[2])
            nt.links.new(mx.outputs[0], out.inputs["Surface"])
        else:
            nt.links.new(em.outputs[0], out.inputs["Surface"])
        self.mats[key] = m
        return m

    def _link(self, me, hexc, alpha=1.0):
        bpy = self.bpy
        me.materials.append(self.mat(hexc, alpha))
        ob = bpy.data.objects.new("_d", me)
        self.scene.collection.objects.link(ob)
        self.z += 0.001
        ob.location.z = self.z
        return ob

    def poly(self, pts, hexc, alpha=1.0):
        import bmesh
        me = self.bpy.data.meshes.new("_d")
        bm = bmesh.new()
        vs = [bm.verts.new((x, y, 0)) for x, y in pts]
        f = bm.faces.new(vs)
        bmesh.ops.triangulate(bm, faces=[f], quad_method="BEAUTY", ngon_method="EAR_CLIP")
        bm.to_mesh(me)
        bm.free()
        return self._link(me, hexc, alpha)

    def rect(self, x0, y0, x1, y1, hexc, alpha=1.0):
        return self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], hexc, alpha)

    def circle(self, cx, cy, r, hexc, n=40, alpha=1.0):
        return self.poly([(cx + math.cos(2 * math.pi * k / n) * r, cy + math.sin(2 * math.pi * k / n) * r)
                          for k in range(n)], hexc, alpha)

    def text(self, body, size, hexc, x=0.0, y=0.0, align="CENTER", font=None, rot=0.0, outline=None, spacing=1.0,
             width=None):
        bpy = self.bpy
        import os as _os
        from . import facade as F
        font = font or F.FONT_SANS
        obs = []
        layers = [(outline, 0.06)] if outline else []
        layers.append((hexc, 0.0))
        for colr, offset in layers:
            cu = bpy.data.curves.new("_dt", "FONT")
            cu.body = body
            cu.size = size
            cu.align_x = align
            cu.align_y = "CENTER"
            cu.space_character = spacing
            if offset:
                cu.offset = size * offset
            if _os.path.exists(font):
                cu.font = bpy.data.fonts.load(font, check_existing=True)
            ob = bpy.data.objects.new("_dt", cu)
            self.scene.collection.objects.link(ob)
            cu.materials.append(self.mat(colr))
            self.z += 0.001
            ob.location = (x, y, self.z)
            ob.rotation_euler = (0, 0, rot)
            if width:
                ob.scale = (width, 1, 1)
            obs.append(ob)
        return obs

    def render(self, path):
        bpy = self.bpy
        self.scene.render.filepath = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        bpy.ops.render.render(write_still=True, scene=self.scene.name)
        # clean up
        for ob in list(self.scene.collection.objects):
            data = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            if data is not None and data.users == 0:
                if isinstance(data, bpy.types.Mesh):
                    bpy.data.meshes.remove(data)
                elif isinstance(data, bpy.types.Curve):
                    bpy.data.curves.remove(data)
                elif isinstance(data, bpy.types.Camera):
                    bpy.data.cameras.remove(data)
        for m in self.mats.values():
            bpy.data.materials.remove(m)
        bpy.data.scenes.remove(self.scene)


def _torn(x0, y0, x1, y1, rng_, n=10, j=0.012):
    pts = []
    for i in range(n):
        pts.append((x0 + (x1 - x0) * i / n, y0 + rng_.uniform(-j, j)))
    for i in range(n):
        pts.append((x1 + rng_.uniform(-j, j), y0 + (y1 - y0) * i / n))
    for i in range(n):
        pts.append((x1 - (x1 - x0) * i / n, y1 + rng_.uniform(-j, j)))
    for i in range(n):
        pts.append((x0 + rng_.uniform(-j, j), y1 - (y1 - y0) * i / n))
    return pts


def poster_decal(path, idx):
    from .core import rng
    from . import facade as F
    r = rng(f"poster{idx}")
    f = Flat(512, 1024)
    W, H = f.W, f.H                   # 0.5 x 1.0
    x0, x1, y0, y1 = -W / 2 + 0.02, W / 2 - 0.02, -0.49, 0.49
    designs = [
        dict(bg="#1d2433", band="#c8352f", disc="#f2a63a", title="STEELMAN 4", sub="RETIREMENT PLAN",
             tag="HE'S TOO OLD FOR THIS. AGAIN.", ink="#f4efe6", hero="#0e1118"),
        dict(bg="#f08ab8", band="#2ab6c8", disc="#ffe06a", title="ARIA VALE", sub="GLITTER WORLD TOUR",
             tag="SUNSET BAY BOWL · ONE NIGHT ONLY", ink="#ffffff", hero="#5a1f6e"),
        dict(bg="#f3e3c3", band="#2f7a52", disc="#e96b4c", title="KIKI BELMONT", sub="CHEF OF HEARTS",
             tag="NEW SEASON · SUNDAYS 8", ink="#2a2420", hero="#6a3a2a"),
        dict(bg="#2a1840", band="#ff4fa6", disc="#36f0dc", title="MIDNIGHT KISS", sub="IN THEATRES FRIDAY",
             tag="A LOVE STORY AFTER DARK", ink="#fff3d9", hero="#120a1e"),
    ]
    d = designs[idx % len(designs)]
    f.poly(_torn(x0, y0, x1, y1, r, j=0.006), "#e9e4d8")            # the paper
    f.rect(x0 + 0.015, y0 + 0.015, x1 - 0.015, y1 - 0.015, d["bg"])
    f.rect(x0 + 0.015, -0.42, x1 - 0.015, -0.12, d["band"])
    f.circle(0.09, 0.13, 0.15, d["disc"])
    # hero silhouette: head, shoulders
    f.circle(-0.05, 0.05, 0.075, d["hero"])
    f.poly([(-0.2, -0.12), (0.1, -0.12), (0.07, -0.02), (-0.17, -0.02)], d["hero"])
    f.text(d["title"], 0.072, d["ink"], 0.0, 0.38, font=F.FONT_SANS, outline=d["band"], width=0.95)
    f.text(d["sub"], 0.04, d["ink"], 0.0, -0.2, font=F.FONT_SANS)
    f.text(d["tag"], 0.02, d["ink"], 0.0, -0.33, font=F.FONT_SANS)
    for k in range(5):
        f.rect(-0.2 + k * 0.08, -0.455, -0.15 + k * 0.08, -0.445, d["ink"])
    # wear: a torn corner showing the wall, a strip of tape
    f.poly([(x1 - 0.12, y1 + 0.01), (x1 + 0.01, y1 + 0.01), (x1 + 0.01, y1 - 0.09)], "#e9e4d8", alpha=0.0)
    f.rect(-0.06, y1 - 0.03, 0.06, y1 + 0.005, "#efe7c8", alpha=0.75)
    f.render(path)


def flyer_decal(path, idx):
    from .core import rng
    from . import facade as F
    r = rng(f"flyer{idx}")
    f = Flat(512, 512)
    if idx == 0:
        f.poly(_torn(-0.33, -0.44, 0.33, 0.44, r, j=0.01), "#f6f2e6")
        f.text("LOST", 0.13, "#1d1d1d", 0.0, 0.3, font=F.FONT_SANS)
        f.text("PARROT", 0.08, "#1d1d1d", 0.0, 0.18, font=F.FONT_SANS)
        f.circle(0.0, -0.03, 0.12, "#2a9d55")
        f.circle(0.04, 0.03, 0.03, "#f2c94a")
        f.text("ANSWERS TO 'MR. FEATHERS'", 0.026, "#1d1d1d", 0.0, -0.22, font=F.FONT_SANS)
        for k in range(5):
            f.rect(-0.3 + k * 0.125, -0.44, -0.27 + k * 0.125, -0.3, "#1d1d1d", alpha=0.7)
    else:
        f.poly(_torn(-0.4, -0.3, 0.4, 0.3, r, j=0.01), "#ffd84a")
        f.text("STAR TOURS", 0.075, "#c8302f", 0.0, 0.17, font=F.FONT_SANS)
        f.text("HOMES OF THE STARS", 0.04, "#1d1d1d", 0.0, 0.06, font=F.FONT_SANS)
        f.text("DAILY 10 · 2 · 6", 0.04, "#1d1d1d", 0.0, -0.04, font=F.FONT_SANS)
        f.circle(-0.28, -0.18, 0.06, "#c8302f")
        f.text("$15", 0.05, "#ffffff", -0.28, -0.18, font=F.FONT_SANS)
        f.text("SEE WHERE THEY LIVE!", 0.03, "#1d1d1d", 0.08, -0.18, font=F.FONT_SANS)
    f.render(path)


def graffiti_decal(path, idx):
    from . import facade as F
    f = Flat(1024, 512)
    if idx == 0:
        f.text("FLASH!", 0.62, "#ff5fa8", 0.0, 0.02, font=F.FONT_SANS, outline="#2a1840", spacing=0.95)
        for k, (x, y, s) in enumerate(((-0.82, 0.3, 0.07), (0.85, -0.28, 0.06), (0.78, 0.33, 0.045))):
            pts = []
            for i in range(10):
                rr = s if i % 2 == 0 else s * 0.45
                a = math.pi / 2 + math.pi * i / 5
                pts.append((x + math.cos(a) * rr, y + math.sin(a) * rr))
            f.poly(pts, "#ffd84a")
        f.rect(-0.8, -0.36, 0.6, -0.33, "#36d0c4", alpha=0.85)
    else:
        f.text("SMILE :)", 0.46, "#36d0c4", -0.12, 0.08, font=F.FONT_SANS, outline="#1d2433", rot=0.06)
        f.text("LOU WUZ HERE", 0.12, "#ffd84a", 0.3, -0.34, font=F.FONT_SANS, rot=-0.04)
        f.circle(0.78, 0.25, 0.12, "#ff5fa8")
        f.circle(0.74, 0.28, 0.022, "#1d2433")
        f.circle(0.82, 0.28, 0.022, "#1d2433")
    f.render(path)


NUMPY_DECALS = {
    "decal_oil_1": lambda: oil(1), "decal_oil_2": lambda: oil(2), "decal_oil_3": lambda: oil(3),
    "decal_crack_1": lambda: crack(0), "decal_crack_2": lambda: crack(1), "decal_crack_3": lambda: crack(2),
    "decal_gum": gum, "decal_petals": petals, "decal_leaves": leaves, "decal_tyre_marks": tyre_marks,
    "decal_drain_stain": drain_stain, "decal_puddle": puddle,
}


def build_all(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    for name, fn in NUMPY_DECALS.items():
        rgba, nrm = fn()
        write_png(os.path.join(out_dir, name + ".png"), rgba)
        if nrm is not None:
            write_png(os.path.join(out_dir, name + "_normal.png"), nrm)
        print(f"  decal {name}", flush=True)
    for i in range(4):
        poster_decal(os.path.join(out_dir, f"decal_poster_{i + 1}.png"), i)
        print(f"  decal decal_poster_{i + 1}", flush=True)
    for i in range(2):
        flyer_decal(os.path.join(out_dir, f"decal_flyer_{i + 1}.png"), i)
        graffiti_decal(os.path.join(out_dir, f"decal_graffiti_{i + 1}.png"), i)
        print(f"  decal flyer/graffiti {i + 1}", flush=True)
