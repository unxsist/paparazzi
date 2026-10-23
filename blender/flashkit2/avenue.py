"""Avenue life: rooftop billboards, a fruit vendor's cart and a bus-stop bench (docs/art/ASSET_SPEC.md).
Origin at the ground centre, +Y is the front. Budgets: billboards 8k triangles, fruit_cart 6k, bus_bench 3k.

Painted artwork (billboard faces, bench and bus ads) is drawn with ``Art``: flat shapes facing +Y in the
current frame, each on its own layer a few millimetres proud of the one below, so no two surfaces ever
share a plane (no z-fighting flicker at the game camera's distance). The ads are fictional brands.

billboard_rooftop_8m (_b, _c): the frame stands on a flat roof on three steel sleepers (the feet, z = 0)
running along Y at x = -3, 0, +3 from y = -2.5 to y = -0.17; the 8 x 3.5 m face (front plane y = 0)
spans z = 2.0 .. 5.5; the catwalk runs in front of it at z = 1.86 out to y = +0.9, the lamps reach
y = +1.6. The ladder rises at the +X end (x = +4.4).
"""

import math
import os

import bmesh
from mathutils import Matrix, Vector

from .core import _m, rng, rounded_rect
from . import facade as F
from .props3 import wet_rect

NOTO = "/usr/share/fonts/noto"


def _font(name, fallback=F.FONT_SANS):
    p = os.path.join(NOTO, name)
    return p if os.path.exists(p) else fallback


BLACK = _font("NotoSans-Black.ttf")
BLACK_IT = _font("NotoSans-BlackItalic.ttf")
BOLD = _font("NotoSans-Bold.ttf")
DISPLAY_IT = _font("NotoSerifDisplay-BlackItalic.ttf", F.FONT_SERIF)

# ad palette (plastic: Godot's plain painted surface; vinyl faces read matte-satin)
for key, hexc in {
    "adcoral": "#ea573f", "adtangerine": "#f4801f", "adgold": "#f6b324", "adsun": "#ffe07a", "adsea": "#0f8d9e",
    "adshadow": "#9e2f22", "adpalm": "#46284e", "adnight": "#161d47", "adnight2": "#25347c", "adfire": "#ff6a1f",
    "adfireyellow": "#ffc02e", "adsteel": "#93a9bc", "adsteeldark": "#556b82", "adsteellight": "#e3ebf1",
    "adsunny": "#f6bb1c", "adsunny2": "#fbd665", "adorange": "#f2650c", "adorangedark": "#b9420d",
    "adteal": "#0a918f", "admagenta": "#d42c76", "adskin": "#f2c19c", "adcream": "#fff4dc",
}.items():
    _m("plastic_" + key, hexc, 0.55)
# fruit (glossy, juicy), the cart's clear cups and the cooler
for key, hexc in {
    "fruitmango": "#f8a62c", "fruitmelon": "#ec4659", "fruitpine": "#f5d659", "fruitcuke": "#a6d36c",
    "fruitrind": "#2f7a3c", "cupclear": "#e6eef0", "cooler": "#2f78c9",
}.items():
    _m("plastic_" + key, hexc, 0.35)

PALE = "plastic_white"


# --------------------------------------------------------------------------- #
# Flat artwork
# --------------------------------------------------------------------------- #

def clip_rect(pts, u0, u1, v0, v1):
    """Sutherland-Hodgman: clip a polygon [(u, v)] to the rectangle."""
    for axis, val, keep_ge in ((0, u0, True), (0, u1, False), (1, v0, True), (1, v1, False)):
        if not pts:
            return []
        out = []
        n = len(pts)
        for i in range(n):
            cur, prev = pts[i], pts[i - 1]
            ci = cur[axis] >= val if keep_ge else cur[axis] <= val
            pi = prev[axis] >= val if keep_ge else prev[axis] <= val
            if ci != pi:
                t = (val - prev[axis]) / (cur[axis] - prev[axis])
                out.append((prev[0] + (cur[0] - prev[0]) * t, prev[1] + (cur[1] - prev[1]) * t))
            if ci:
                out.append(cur)
        pts = out
    clean = []
    for p in pts:
        if not clean or abs(p[0] - clean[-1][0]) + abs(p[1] - clean[-1][1]) > 1e-5:
            clean.append(p)
    if len(clean) > 1 and abs(clean[0][0] - clean[-1][0]) + abs(clean[0][1] - clean[-1][1]) < 1e-5:
        clean.pop()
    return clean


def _orient(faces, axis=1):
    for f in faces:
        f.normal_update()
        if f.normal[axis] < 0:
            f.normal_flip()


class Art:
    """Flat artwork on a board facing +Y in the current frame. ``u`` runs to the viewer's right (frame -X),
    ``v`` up from ``v0``; shapes sit on layer ``lay`` at y = y0 + (lay + 1) * step. ``bounds`` (u0, u1, v0, v1)
    clips shapes drawn with ``clip=True``."""

    def __init__(self, b, y0=0.0, v0=0.0, step=0.005, u0=0.0, bounds=None):
        self.b, self.y0, self.v0, self.step, self.u0, self.bounds = b, y0, v0, step, u0, bounds

    def co(self, u, v, lay):
        return Vector((-(u + self.u0), self.y0 + (lay + 1) * self.step, self.v0 + v))

    @staticmethod
    def _rot(pts, rot, about):
        if not rot:
            return pts
        if about is None:
            about = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        c, s = math.cos(rot), math.sin(rot)
        cu, cv = about
        return [(cu + (u - cu) * c - (v - cv) * s, cv + (u - cu) * s + (v - cv) * c) for u, v in pts]

    def poly(self, pts, mat, lay=0, rot=0.0, about=None, clip=False):
        pts = self._rot(list(pts), rot, about)
        if clip and self.bounds:
            pts = clip_rect(pts, *self.bounds)
        if len(pts) < 3:
            return []
        bm = self.b.bm
        vs = [bm.verts.new(self.co(u, v, lay)) for u, v in pts]
        f = bm.faces.new(vs)
        _orient([f])
        if len(vs) > 4:
            bmesh.ops.triangulate(bm, faces=[f], quad_method="BEAUTY", ngon_method="EAR_CLIP")
        out = self.b._finish(vs, mat, smooth=False)
        self.b.decal(out)
        return out

    def rect(self, u0, u1, v0, v1, mat, lay=0, sub=None):
        bm = self.b.bm
        nu = max(1, int(math.ceil((u1 - u0) / sub))) if sub else 1
        nv = max(1, int(math.ceil((v1 - v0) / sub))) if sub else 1
        rows = [[bm.verts.new(self.co(u0 + (u1 - u0) * i / nu, v0 + (v1 - v0) * j / nv, lay)) for i in range(nu + 1)]
                for j in range(nv + 1)]
        fs = [bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
              for j in range(nv) for i in range(nu)]
        _orient(fs)
        out = self.b._finish([v for r in rows for v in r], mat, smooth=False)
        self.b.decal(out)
        return out

    def rrect(self, cu, cv, w, h, r, mat, lay=0, rot=0.0, n=3):
        pts = [(cu + x, cv + y) for x, y in rounded_rect(w, h, r, n)]
        return self.poly(pts, mat, lay, rot=rot, about=(cu, cv))

    def disc(self, cu, cv, r, mat, lay=0, n=24, a0=0.0, a1=None, sy=1.0, clip=False, rot=0.0):
        """Full disc, or a sector a0..a1 (radians, CCW from the viewer's right) closed through the centre."""
        if a1 is None:
            pts = [(cu + r * math.cos(2 * math.pi * k / n), cv + sy * r * math.sin(2 * math.pi * k / n))
                   for k in range(n)]
        else:
            m = max(2, int(n * (a1 - a0) / (2 * math.pi)) + 1)
            pts = [(cu, cv)] + [(cu + r * math.cos(a0 + (a1 - a0) * k / m), cv + sy * r * math.sin(a0 + (a1 - a0) * k / m))
                                for k in range(m + 1)]
        return self.poly(pts, mat, lay, clip=clip, rot=rot, about=(cu, cv))

    def ring(self, cu, cv, r0, r1, mat, lay=0, n=24):
        bm = self.b.bm
        inner = [bm.verts.new(self.co(cu + r0 * math.cos(2 * math.pi * k / n), cv + r0 * math.sin(2 * math.pi * k / n),
                                      lay)) for k in range(n)]
        outer = [bm.verts.new(self.co(cu + r1 * math.cos(2 * math.pi * k / n), cv + r1 * math.sin(2 * math.pi * k / n),
                                      lay)) for k in range(n)]
        fs = [bm.faces.new((inner[k], outer[k], outer[(k + 1) % n], inner[(k + 1) % n])) for k in range(n)]
        _orient(fs)
        out = self.b._finish(inner + outer, mat, smooth=False)
        self.b.decal(out)
        return out

    def burst(self, cu, cv, r, n, mat, lay=0, phase=0.0, frac=0.5):
        """Sunburst: n wedges (each ``frac`` of its slot) clipped to the bounds."""
        for k in range(n):
            a0 = phase + 2 * math.pi * k / n
            a1 = a0 + 2 * math.pi / n * frac
            self.poly([(cu, cv), (cu + r * math.cos(a0), cv + r * math.sin(a0)),
                       (cu + r * math.cos(a1), cv + r * math.sin(a1))], mat, lay, clip=True)

    def star(self, cu, cv, r0, r1, n, mat, lay=0, phase=math.pi / 2):
        pts = []
        for i in range(2 * n):
            rr = r0 if i % 2 == 0 else r1
            a = phase + math.pi * i / n
            pts.append((cu + rr * math.cos(a), cv + rr * math.sin(a)))
        return self.poly(pts, mat, lay)

    def stroke(self, pts, w, mat, lay=0, widths=None):
        """A painted line along a polyline [(u, v)] (constant width or per-point ``widths``)."""
        bm = self.b.bm
        L, Rr = [], []
        for i, p in enumerate(pts):
            a = pts[max(i - 1, 0)]
            c = pts[min(i + 1, len(pts) - 1)]
            tu, tv = c[0] - a[0], c[1] - a[1]
            ln = math.hypot(tu, tv) or 1.0
            nu, nv = -tv / ln, tu / ln
            ww = (widths[i] if widths else w) / 2
            L.append(bm.verts.new(self.co(p[0] + nu * ww, p[1] + nv * ww, lay)))
            Rr.append(bm.verts.new(self.co(p[0] - nu * ww, p[1] - nv * ww, lay)))
        fs = [bm.faces.new((Rr[i], Rr[i + 1], L[i + 1], L[i])) for i in range(len(pts) - 1)]
        _orient(fs)
        out = self.b._finish(L + Rr, mat, smooth=False)
        self.b.decal(out)
        return out

    def text(self, body, u, v, h, mat, lay=0, font=None, align="CENTER", max_w=None, res=2, spacing=1.0, rot=0.0,
             shadow=None):
        """Flat lettering: ``h`` is the height of the letters' bounding box, ``max_w`` caps the width.
        ``shadow`` = (mat, du, dv) paints a drop shadow one layer below."""
        if shadow:
            self.text(body, u + shadow[1], v + shadow[2], h, shadow[0], lay - 1, font, align, max_w, res, spacing, rot)
        b = self.b
        b.stack.append(Matrix.Identity(4))
        try:
            vs = F.text(b, body, 1.0, 0.0, mat, at=(0, 0, 0), font=font or BLACK, resolution=res, spacing=spacing)
        finally:
            b.stack.pop()
        vs = [p for p in vs if p.is_valid]
        if not vs:
            return []
        xs = [p.co.x for p in vs]
        zs = [p.co.z for p in vs]
        cx, cz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
        w, hh = max(xs) - min(xs), max(zs) - min(zs)
        k = h / max(hh, 1e-6)
        if max_w and w * k > max_w:
            k = max_w / w
        off = {"CENTER": 0.0, "LEFT": w * k / 2, "RIGHT": -w * k / 2}[align]
        c, s = math.cos(rot), math.sin(rot)
        for p in vs:
            du = -(p.co.x - cx) * k + off
            dv = (p.co.z - cz) * k
            p.co = self.co(u + du * c - dv * s, v + du * s + dv * c, lay)
        _orient({f for p in vs for f in p.link_faces})
        b.place(vs)
        b.decal(vs)
        return vs


def face(b, pts, mat, out):
    """One flat polygon from 3D points (current frame), its normal turned toward ``out``."""
    bm = b.bm
    vs = [bm.verts.new(p) for p in pts]
    f = bm.faces.new(vs)
    f.normal_update()
    if f.normal.dot(Vector(out)) < 0:
        f.normal_flip()
    if len(vs) > 4:
        bmesh.ops.triangulate(bm, faces=[f], quad_method="BEAUTY", ngon_method="EAR_CLIP")
    return b._finish(vs, mat, smooth=False)


def beam(b, p0, p1, w, mat, h=None, bevel=0.0):
    """A square steel member from p0 to p1."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    z = d.normalized()
    ref = Vector((0, 0, 1)) if abs(z.z) < 0.95 else Vector((1, 0, 0))
    x = ref.cross(z).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = (p0 + p1) / 2
    with b.at(matrix=m):
        return b.box((w, h or w, d.length), (0, 0, 0), mat, bevel=bevel, seg=1)


def aim(origin, direction):
    """A frame at ``origin`` whose local +Z points along ``direction``."""
    z = Vector(direction).normalized()
    ref = Vector((0, 0, 1)) if abs(z.z) < 0.95 else Vector((1, 0, 0))
    x = ref.cross(z).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(origin)
    return m


def pigeon(b, x, y, z, yaw=0.0, grey="plastic_lightgrey", dark="metal_dark"):
    """A plump pigeon sitting on a ledge (feet at z)."""
    with b.at((x, y, z), rz=yaw):
        b.ellipsoid(0.085, (0, 0, 0.09), grey, scale=(0.85, 1.35, 0.9), n=8, rings=5)
        b.ellipsoid(0.05, (0, 0.1, 0.17), grey, n=6, rings=4)
        b.box((0.02, 0.04, 0.015), (0, 0.15, 0.165), dark, bevel=0)
        b.box((0.07, 0.12, 0.02), (0, -0.15, 0.08), dark, bevel=0, rot=(0.4, 0, 0))


# --------------------------------------------------------------------------- #
# Rooftop billboard
# --------------------------------------------------------------------------- #

W_BB, H_BB, Z_FACE = 8.0, 3.5, 2.0


def billboard_frame(b, art, seed, extension=None, trim="lacquer_white", frame="metal_dark", plate="BAYSIDE OUTDOOR"):
    """An 8 x 3.5 m billboard on a steel A-frame lattice standing on three roof sleepers. ``art(Art)`` paints
    the face (u -4..4, v 0..3.5). ``extension`` = [(u, v), ...] outline of a cut-out rising over the top edge
    (v > 3.5), built as a shaped panel behind the art."""
    b.meta["bake"] = dict(ao_dist=0.7)
    b.meta["views"] = [dict(eye=(3.4, 13.0, 26.0), target=(0.0, -0.4, 2.6), lens=40, suffix="game"),
                       dict(eye=(-9.0, -12.0, 6.5), target=(0.0, -0.8, 2.6), lens=35, suffix="back"),
                       dict(eye=(7.5, 6.5, 2.5), target=(2.5, 0.3, 2.2), lens=35, suffix="close")]
    r = rng(seed)
    W, H, zf = W_BB, H_BB, Z_FACE
    zt = zf + H
    cols = (-3.0, 0.0, 3.0)
    yF, yR = -0.42, -2.25
    zs = 0.2                                     # top of the sleepers
    galv, galvd = "metal_galv", "metal_galvdark"

    # ---- feet: steel sleepers on rubber pads, base plates with bolts
    for x in cols:
        b.span(x - 0.1, x + 0.1, yR - 0.25, yF + 0.25, 0.05, zs - 0.03, galvd, bevel=0.012, seg=1, sub=(0, 0.8, 0))
        b.span(x - 0.13, x + 0.13, yR - 0.25, yF + 0.25, zs - 0.03, zs, galvd, bevel=0.006, seg=1)
        for yy in (yR - 0.1, (yR + yF) / 2, yF + 0.12):
            b.box((0.36, 0.3, 0.05), (x, yy, 0.025), "rubber_black", bevel=0)
        for yy in (yF, yR):
            b.box((0.3, 0.3, 0.025), (x, yy, zs + 0.0125), frame, bevel=0.005, seg=1)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    b.cyl(0.018, 0.03, (x + sx * 0.11, yy + sy * 0.11, zs + 0.02), galv, n=6, bevel=0)

    # ---- columns, rear kickers and the lattice between them
    for x in cols:
        b.span(x - 0.08, x + 0.08, yF - 0.08, yF + 0.08, zs + 0.02, zt - 0.15, frame, bevel=0.012, seg=1,
               sub=(0, 0, 1.2))
        top = Vector((x, yF - 0.06, zf + H * 0.62))
        foot = Vector((x, yR, zs + 0.03))
        beam(b, foot, top, 0.13, frame)

        def ky(z, foot=foot, top=top):
            return foot.y + (top.y - foot.y) * (z - foot.z) / (top.z - foot.z)
        for z in (0.95, 1.9, 2.95):
            beam(b, (x, yF - 0.07, z), (x, ky(z) + 0.05, z), 0.07, frame)
        beam(b, (x, yF - 0.07, 0.95), (x, ky(1.9) + 0.05, 1.9), 0.055, frame)
        beam(b, (x, yF - 0.07, 1.9), (x, ky(2.95) + 0.05, 2.95), 0.055, frame)
        beam(b, (x, yF - 0.07, zs + 0.1), (x, ky(0.95) + 0.05, 0.95), 0.055, frame)
    # longitudinal girts and X bracing: under the face (front plane) and between the kickers
    yk = lambda z: yR + (yF - 0.06 - yR) * (z - zs) / (zf + H * 0.62 - zs)
    for z in (0.95, 1.9):
        beam(b, (cols[0], yk(z), z), (cols[-1], yk(z), z), 0.07, frame)
    for xa, xb in zip(cols, cols[1:]):
        for (za, zb) in ((zs + 0.15, 1.75),):
            beam(b, (xa + 0.08, yF, za), (xb - 0.08, yF, zb), 0.055, frame)
            beam(b, (xa + 0.08, yF, zb), (xb - 0.08, yF, za), 0.055, frame)
        beam(b, (xa + 0.08, yk(0.95), 0.95), (xb - 0.08, yk(1.9), 1.9), 0.05, frame)
        beam(b, (xa + 0.08, yk(1.9), 1.9), (xb - 0.08, yk(0.95), 0.95), 0.05, frame)
    b.span(-W / 2 + 0.6, W / 2 - 0.6, yF - 0.05, yF + 0.05, 0.92, 1.0, frame, bevel=0.01, seg=1)

    # ---- the face: steel panel on stringers, a trim moulding round it, a drip cap
    for z in (zf + 0.35, zf + H / 2, zt - 0.35):
        b.span(-W / 2 + 0.05, W / 2 - 0.05, -0.34, -0.14, z - 0.09, z + 0.09, frame, bevel=0)
    b.span(-W / 2, W / 2, -0.14, 0.0, zf, zt, galvd, bevel=0.0, sub=(1.0, 0, 0.9))
    for k in range(1, 8):
        b.span(-W / 2 + k - 0.025, -W / 2 + k + 0.025, -0.155, -0.14, zf + 0.04, zt - 0.04, galv, bevel=0)
    tw = 0.15
    b.span(-W / 2 - tw, W / 2 + tw, -0.17, 0.075, zt, zt + tw, trim, bevel=0.03, seg=1, sub=(2.0, 0, 0))
    b.span(-W / 2 - tw, W / 2 + tw, -0.17, 0.075, zf - tw, zf, trim, bevel=0.03, seg=1, sub=(2.0, 0, 0))
    for sx in (-1, 1):
        b.span(sx * W / 2, sx * (W / 2 + tw), -0.17, 0.075, zf, zt, trim, bevel=0.03, seg=1)
    b.span(-W / 2 - 0.25, W / 2 + 0.25, -0.3, 0.16, zt + tw, zt + tw + 0.05, frame, bevel=0.015, seg=1)
    if extension:
        # a cut-out panel mounted proud of the face and the cap on two standoffs; its art is drawn on it
        outline, ext_art = extension
        b.ext([(-u, zf + v) for u, v in outline], 0.17, 0.26, "plastic_adsteeldark", axis="Y", bevel=0.02, seg=1)
        us = [p[0] for p in outline]
        for u in (min(us) + 0.3, max(us) - 0.3):
            b.span(-u - 0.04, -u + 0.04, 0.0, 0.17, zt - 0.62, zt - 0.54, frame, bevel=0.005, seg=1)
            b.span(-u - 0.04, -u + 0.04, 0.09, 0.17, zt - 0.62, zt + 0.42, frame, bevel=0.005, seg=1)
    # ---- the artwork
    art(Art(b, y0=0.0, v0=zf, step=0.006, bounds=(-W / 2, W / 2, 0.0, H)))
    if extension:
        extension[1](Art(b, y0=0.26, v0=zf, step=0.006))

    # ---- catwalk: brackets off the columns, a plate deck with cross bars, toe board, railing
    zc = zf - tw - 0.01
    y0c, y1c = 0.1, 0.9
    for x in cols + (-W / 2 + 0.1, W / 2 - 0.1):
        xb = x
        b.span(xb - 0.05, xb + 0.05, yF, y1c - 0.03, zc - 0.17, zc - 0.05, frame, bevel=0)
        if x in cols:
            beam(b, (xb, yF + 0.06, zc - 0.75), (xb, y1c - 0.15, zc - 0.12), 0.06, frame)
    b.span(-W / 2 - 0.25, W / 2 + 0.25, y0c, y1c, zc - 0.05, zc, galvd, bevel=0.01, seg=1, sub=(1.4, 0, 0))
    for k in range(int((W + 0.4) / 0.42) + 1):
        x = -W / 2 - 0.2 + k * 0.42
        b.span(x - 0.02, x + 0.02, y0c + 0.03, y1c - 0.03, zc, zc + 0.012, galv, bevel=0)
    b.span(-W / 2 - 0.25, W / 2 + 0.25, y1c - 0.02, y1c + 0.01, zc - 0.06, zc + 0.12, frame, bevel=0.005, seg=1)
    yr_ = y1c - 0.04
    for k in range(7):
        x = -W / 2 - 0.2 + (W + 0.4) * k / 6
        b.cyl(0.022, 1.0, (x, yr_, zc), frame, n=6, bevel=0)
    b.tube([(-W / 2 - 0.2, y0c + 0.05, zc + 1.0), (-W / 2 - 0.2, yr_, zc + 1.0), (W / 2 + 0.2, yr_, zc + 1.0)], 0.026,
           frame, sides=6)
    b.tube([(-W / 2 - 0.2, y0c + 0.05, zc + 0.52), (-W / 2 - 0.2, yr_, zc + 0.52), (W / 2 + 0.2, yr_, zc + 0.52)], 0.02,
           frame, sides=6)
    b.cyl(0.022, 1.0, (-W / 2 - 0.2, y0c + 0.05, zc), frame, n=6, bevel=0)

    # ---- gooseneck lamps along the catwalk, aimed back at the face; conduit and junction boxes
    for x in (-3.0, -1.0, 1.0, 3.0):
        base = Vector((x, y1c - 0.02, zc + 0.05))
        pts = [base, base + Vector((0, 0.2, 0.25)), base + Vector((0, 0.55, 0.55)), base + Vector((0, 0.68, 0.95)),
               base + Vector((0, 0.62, 1.2))]
        b.tube([tuple(p) for p in pts], 0.024, frame, sides=6)
        head = pts[-1] + Vector((0, -0.04, 0.06))
        with b.at(matrix=aim(head, Vector((x, 0.0, zf + H * 0.62)) - head)):
            b.cyl(0.075, 0.24, (0, 0, -0.18), frame, n=10, r2=0.19, bevel=0.0)
            b.cyl(0.16, 0.01, (0, 0, 0.06), "neon_bulb", n=10, bevel=0)
            b.cyl(0.05, 0.1, (0, 0, -0.26), frame, n=6, bevel=0)
        b.box((0.14, 0.08, 0.14), (x, y1c - 0.04, zc - 0.12), galvd, bevel=0.01, seg=1)
    b.tube([(-W / 2 + 0.3, y1c - 0.06, zc - 0.16), (W / 2 - 0.1, y1c - 0.06, zc - 0.16), (W / 2 - 0.1, yF + 0.12, zc - 0.16),
            (W / 2 - 0.1, yF + 0.12, 0.6)], 0.022, galv, sides=5)
    b.box((0.28, 0.16, 0.38), (W / 2 - 0.1, yF + 0.2, 1.1), galv, bevel=0.02, seg=1)
    b.box((0.04, 0.05, 0.14), (W / 2 - 0.1 + 0.16, yF + 0.2, 1.12), frame, bevel=0)
    b.box((0.12, 0.012, 0.08), (W / 2 - 0.1, yF + 0.285, 1.2), "plastic_white", bevel=0)

    # ---- ladder at the +X end with goosenecked grab rails over the catwalk
    lx = W / 2 + 0.42
    for yy in (0.28, 0.72):
        b.tube([(lx, yy, 0.0), (lx, yy, zc + 0.85), (lx - 0.06, yy, zc + 1.05), (lx - 0.2, yy, zc + 1.08)], 0.024,
               frame, sides=6)
        b.box((0.12, 0.12, 0.02), (lx, yy, 0.01), frame, bevel=0)
    for k in range(int(zc / 0.3)):
        b.span(lx - 0.018, lx + 0.018, 0.28, 0.72, 0.3 + k * 0.3 - 0.018, 0.3 + k * 0.3 + 0.018, galv, bevel=0)
    b.span(W / 2 + 0.2, lx, 0.25, 0.75, zc - 0.05, zc - 0.01, galvd, bevel=0)

    # ---- the operator's plate on the bottom trim, a pair of pigeons on the cap
    b.span(-0.5, 0.5, 0.075, 0.087, zf - tw / 2 - 0.05, zf - tw / 2 + 0.05, frame, bevel=0)
    Art(b, y0=0.087, v0=zf - tw / 2, step=0.003).text(plate, 0.0, 0.0, 0.045, PALE, 0, font=BOLD, max_w=0.9)
    pigeon(b, r.uniform(-3.4, -2.2), -0.05, zt + tw + 0.05, yaw=0.3)
    pigeon(b, r.uniform(1.2, 2.6), -0.08, zt + tw + 0.05, yaw=-0.5)


def art_solara(a):
    """Sunscreen: a painted sunset over the sea, a giant bottle, SOLARA in big letters."""
    W, H = W_BB, H_BB
    hz = 1.15                                     # horizon
    bands = ((3.5, 2.55, "plastic_adcoral"), (2.55, 1.85, "plastic_adtangerine"), (1.85, hz, "plastic_adgold"))
    for v1, v0, m in bands:
        a.rect(-W / 2, W / 2, v0, v1, m, 0, sub=0.9)
    a.rect(-W / 2, W / 2, 0.0, hz, "plastic_adsea", 0, sub=0.9)
    sc = (-0.7, hz)
    # thin sun beams, the half-set sun, its reflection on the water, waves
    for k in range(11):
        ang = math.radians(8 + k * 16.4)
        a.poly([sc, (sc[0] + 6 * math.cos(ang - 0.035), sc[1] + 6 * math.sin(ang - 0.035)),
                (sc[0] + 6 * math.cos(ang + 0.035), sc[1] + 6 * math.sin(ang + 0.035))], "plastic_adsun", 1, clip=True)
    a.disc(sc[0], sc[1], 1.42, "plastic_adsun", 2, n=28, a0=0.0, a1=math.pi)
    a.disc(sc[0], sc[1], 1.2, "plastic_adgold", 3, n=28, a0=0.0, a1=math.pi)
    for k, (wd, vv) in enumerate(((2.3, 0.98), (1.8, 0.8), (1.4, 0.62), (1.0, 0.45), (0.6, 0.29))):
        a.rrect(sc[0], vv, wd, 0.085, 0.04, "plastic_adgold", 1, n=2)
    for k, (u0, vv) in enumerate(((-3.7, 0.55), (-3.1, 0.22), (1.3, 0.42), (0.8, 0.12), (-2.4, 0.85))):
        pts = [(u0 + 0.12 * i, vv + 0.04 * math.sin(i * 1.4)) for i in range(7)]
        a.stroke(pts, 0.05, "plastic_white", 1)
    # a palm leaning in from the left
    trunk = [(-3.45 + 0.05 * t * t - 0.22 * t, 0.35 + 2.55 * t) for t in (i / 8 for i in range(9))]
    a.stroke(trunk, 0.16, "plastic_adpalm", 4, widths=[0.2 - 0.1 * i / 8 for i in range(9)])
    crown = trunk[-1]
    for k in range(8):
        ang = math.radians(-20 + k * 28 + (6 if k % 2 else 0))
        ln = 0.95 + 0.25 * (k % 3) / 2
        tip = (crown[0] + ln * math.cos(ang), crown[1] + ln * math.sin(ang) * 0.75 - 0.25 * (abs(math.cos(ang))))
        mid = ((crown[0] + tip[0]) / 2 - 0.1 * math.sin(ang), (crown[1] + tip[1]) / 2 + 0.12)
        a.poly([crown, (mid[0] + 0.1 * math.sin(ang), mid[1] - 0.1), tip, (mid[0] - 0.06 * math.sin(ang), mid[1] + 0.08)],
               "plastic_adpalm", 5, clip=True)
    # the bottle: drop shadow, body with a shaded side, cap, label, SPF 50
    bc = (2.6, 1.55)
    rot = math.radians(-9)
    a.rrect(bc[0] + 0.16, bc[1] - 0.14, 1.1, 2.3, 0.3, "plastic_adshadow", 1, rot=rot)
    a.rrect(bc[0], bc[1], 1.1, 2.3, 0.3, "plastic_white", 2, rot=rot)
    a.poly([(bc[0] + 0.25, bc[1] - 1.1), (bc[0] + 0.52, bc[1] - 1.1), (bc[0] + 0.52, bc[1] + 1.0), (bc[0] + 0.25, bc[1] + 1.05)],
           "plastic_adsun", 3, rot=rot, about=bc)
    a.rrect(bc[0], bc[1] + 1.32, 0.72, 0.42, 0.1, "plastic_adtangerine", 2, rot=rot)
    a.rrect(bc[0], bc[1] + 1.56, 0.36, 0.14, 0.05, "plastic_adtangerine", 2, rot=rot)
    a.poly([(bc[0] - 0.55, bc[1] - 0.55), (bc[0] + 0.55, bc[1] - 0.55), (bc[0] + 0.55, bc[1] + 0.55), (bc[0] - 0.55, bc[1] + 0.55)],
           "plastic_adcoral", 4, rot=rot, about=bc)
    a.poly([(bc[0] - 0.55, bc[1] - 0.55), (bc[0] + 0.55, bc[1] - 0.55), (bc[0] + 0.55, bc[1] - 0.36), (bc[0] - 0.55, bc[1] - 0.36)],
           "plastic_adgold", 5, rot=rot, about=bc)
    def P(u, v):
        c, s_ = math.cos(rot), math.sin(rot)
        return (bc[0] + u * c - v * s_, bc[1] + u * s_ + v * c)
    a.disc(*P(0.0, 0.25), 0.2, "plastic_adgold", 5, n=16)
    a.text("SPF 50", *P(0.0, -0.16), 0.24, "plastic_white", 6, rot=rot, max_w=0.9)
    a.stroke([P(-0.38, -0.95), P(-0.38, 0.95)], 0.08, "plastic_white", 3)
    # the name and the line
    a.text("SOLARA", -1.15, 2.62, 1.05, "plastic_white", 7, max_w=4.6, shadow=("plastic_adshadow", 0.08, -0.08))
    a.text("STAY GOLDEN.", -1.15, 1.5, 0.36, "plastic_adnight", 6, max_w=3.8, font=BLACK_IT)
    a.text("SUN CARE  ·  WATER RESISTANT", -1.15, 0.62, 0.16, "plastic_white", 6, max_w=3.4, font=BOLD, res=1)


def art_steelman(a):
    """Movie premiere: a night-blue burst, a fireball, the caped armoured hero with folded arms; his helmet is
    a cut-out breaking out over the top edge (art_steelman_head)."""
    W, H = W_BB, H_BB
    steel, dark, light = "plastic_adsteel", "plastic_adsteeldark", "plastic_adsteellight"
    a.rect(-W / 2, W / 2, 0.0, H, "plastic_adnight", 0, sub=0.9)
    x0 = 2.05
    a.burst(x0, 2.0, 9.0, 18, "plastic_adnight2", 1, phase=0.08, frac=0.5)
    a.disc(x0, 2.0, 2.0, "plastic_adfire", 2, n=30, clip=True)
    a.disc(x0, 2.1, 1.5, "plastic_adfireyellow", 3, n=28, clip=True)
    a.disc(x0, 2.2, 0.95, "plastic_adsun", 4, n=24)
    # cape, V-shaped torso with a shaded half, belt, pauldrons, folded forearms, the chest emblem
    a.poly([(x0 - 1.0, 2.25), (x0 + 1.0, 2.25), (x0 + 1.8, 0.0), (x0 - 1.8, 0.0)], "plastic_red", 5, clip=True)
    a.poly([(x0 + 0.45, 2.25), (x0 + 1.0, 2.25), (x0 + 1.8, 0.0), (x0 + 1.0, 0.0)], "plastic_adshadow", 6, clip=True)
    torso = [(x0 - 0.72, 0.0), (x0 + 0.72, 0.0), (x0 + 0.7, 0.6), (x0 + 1.12, 2.15), (x0 + 0.88, 2.42), (x0 - 0.88, 2.42),
             (x0 - 1.12, 2.15), (x0 - 0.7, 0.6)]
    a.poly(torso, steel, 7)
    a.poly([(x0 + 0.12, 0.0), (x0 + 0.72, 0.0), (x0 + 0.7, 0.6), (x0 + 1.12, 2.15), (x0 + 0.88, 2.42), (x0 + 0.28, 2.42)],
           dark, 8)
    a.stroke([(x0 - 0.9, 2.12), (x0, 1.28), (x0 + 0.9, 2.12)], 0.07, light, 9)
    a.rect(x0 - 0.71, x0 + 0.71, 0.36, 0.56, "plastic_adfireyellow", 9)
    a.rrect(x0, 0.46, 0.3, 0.3, 0.06, "plastic_adfire", 10)
    for sx in (-1, 1):
        a.disc(x0 + sx * 1.06, 2.12, 0.42, steel if sx < 0 else dark, 9, n=20)
        a.disc(x0 + sx * 1.06 - 0.13, 2.25, 0.13, light, 10, n=12)
    a.rrect(x0, 0.98, 1.95, 0.36, 0.17, steel, 10, rot=0.2)
    a.rrect(x0, 0.98, 1.95, 0.36, 0.17, dark, 11, rot=-0.2)
    for sx in (-1, 1):
        a.disc(x0 + sx * 0.98 * math.cos(0.2), 0.98 + sx * 0.98 * math.sin(0.2 * sx) * sx, 0.24,
               "plastic_adsteellight" if sx < 0 else "plastic_adsteel", 12, n=14)
    a.disc(x0, 1.8, 0.36, "plastic_red", 10, n=22)
    a.text("4", x0, 1.8, 0.44, "plastic_adfireyellow", 11)
    # title block
    a.text("STEELMAN", -1.75, 2.65, 0.95, light, 6, max_w=4.3, shadow=("plastic_red", 0.07, -0.08))
    a.text("RETIREMENT PLAN", -1.75, 1.78, 0.3, "plastic_adfireyellow", 6, max_w=3.4)
    a.rect(-3.85, 0.25, 0.36, 1.2, "plastic_adfireyellow", 2)
    a.text("PREMIERE FRIDAY", -1.8, 0.92, 0.34, "plastic_adnight", 3, max_w=3.8)
    a.text("THE GRAND  ·  SUNSET BAY BLVD", -1.8, 0.56, 0.12, "plastic_adnight", 3, max_w=3.4, font=BOLD, res=1)


def art_steelman_head(a):
    """The hero's helmet on the cut-out panel: dome and jaw, shaded half, an angry glowing visor, a crest, a glint."""
    x0 = 2.05
    dome = [(x0 + 0.56 * math.cos(t), 3.45 + 0.62 * math.sin(t)) for t in (math.pi * i / 14 for i in range(15))]
    a.poly([(x0 - 0.25, 2.5), (x0 + 0.25, 2.5), (x0 + 0.5, 2.82)] + dome + [(x0 - 0.5, 2.82)], "plastic_adsteel", 0)
    a.poly([(x0 + 0.06, 2.5), (x0 + 0.25, 2.5), (x0 + 0.5, 2.82)] + dome[:8] + [(x0 + 0.06, 4.06)],
           "plastic_adsteeldark", 1)
    a.poly([(x0 - 0.48, 3.42), (x0 - 0.1, 3.2), (x0 + 0.1, 3.2), (x0 + 0.48, 3.42), (x0 + 0.46, 3.56), (x0 - 0.46, 3.56)],
           "lacquer_black", 2)
    a.poly([(x0 - 0.4, 3.43), (x0 - 0.1, 3.26), (x0 + 0.1, 3.26), (x0 + 0.4, 3.43), (x0 + 0.38, 3.5), (x0 - 0.38, 3.5)],
           "neon_teal", 3)
    a.stroke([(x0, 3.62), (x0, 4.05)], 0.12, "plastic_red", 2)
    a.stroke([(x0 - 0.34, 2.84), (x0 - 0.12, 2.62)], 0.04, "plastic_adsteeldark", 2)
    a.stroke([(x0 - 0.42, 3.75), (x0 - 0.3, 3.9), (x0 - 0.16, 3.98)], 0.06, "plastic_adsteellight", 2)


_dome = [(2.05 + 0.63 * math.cos(t), 3.45 + 0.69 * math.sin(t)) for t in (math.pi * i / 14 for i in range(15))]
STEELMAN_EXT = ([(1.75, 2.42), (2.35, 2.42), (2.62, 2.8)] + _dome + [(1.48, 2.8)], art_steelman_head)


def art_sunnypop(a):
    """Orange soda: sunshine yellow, a tilted bottle in a burst of rays, fizz, an orange slice."""
    W, H = W_BB, H_BB
    a.rect(-W / 2, W / 2, 0.0, H, "plastic_adsunny", 0, sub=0.9)
    bc = (-2.35, 1.7)
    a.burst(bc[0], bc[1], 9.0, 16, "plastic_adsunny2", 1, phase=0.05, frac=0.5)
    prof = [(0.36, 0.0), (0.42, 0.12), (0.45, 0.55), (0.37, 0.95), (0.35, 1.2), (0.43, 1.55), (0.44, 1.8),
            (0.3, 2.25), (0.15, 2.6), (0.14, 2.88), (0.17, 2.93), (0.17, 3.0)]

    def bottle(dx, dy, scale_w=1.0, side=None):
        pts = [(bc[0] + dx + r_ * scale_w, bc[1] - 1.5 + dy + v) for r_, v in prof]
        left = [(bc[0] + dx - r_ * scale_w, bc[1] - 1.5 + dy + v) for r_, v in prof][::-1]
        if side == "right":
            left = [(bc[0] + dx + r_ * 0.35, bc[1] - 1.5 + dy + v) for r_, v in prof][::-1]
        return pts + left
    rot = math.radians(14)
    a.poly(bottle(0.18, -0.16), "plastic_adorangedark", 2, rot=rot, about=bc)
    a.poly(bottle(0.0, 0.0), "plastic_adorange", 3, rot=rot, about=bc)
    a.poly(bottle(0.0, 0.0, side="right"), "plastic_adorangedark", 4, rot=rot, about=bc)
    a.poly([(bc[0] - 0.3, bc[1] - 1.1), (bc[0] - 0.2, bc[1] - 1.1), (bc[0] - 0.2, bc[1] + 0.0), (bc[0] - 0.29, bc[1] + 0.0)],
           "plastic_adcream", 5, rot=rot, about=bc)
    a.poly([(bc[0] - 0.26, bc[1] + 0.15), (bc[0] - 0.18, bc[1] + 0.15), (bc[0] - 0.12, bc[1] + 0.5), (bc[0] - 0.2, bc[1] + 0.5)],
           "plastic_adcream", 5, rot=rot, about=bc)
    a.poly([(bc[0] - 0.47, bc[1] - 0.72), (bc[0] + 0.47, bc[1] - 0.72), (bc[0] + 0.47, bc[1] - 0.12), (bc[0] - 0.47, bc[1] - 0.12)],
           "plastic_adteal", 6, rot=rot, about=bc)
    lc = Vector((bc[0], bc[1] - 0.42))
    a.text("POP", lc.x + 0.07, lc.y - 0.02, 0.36, "plastic_white", 7, rot=rot, max_w=0.8)
    a.rrect(bc[0], bc[1] + 1.52, 0.42, 0.12, 0.03, "plastic_red", 4, rot=rot)
    rr = rng("sunnypop_fizz")
    for k in range(14):
        u = bc[0] + rr.uniform(-1.3, 1.6)
        v = rr.uniform(0.25, 3.25)
        if abs(u - bc[0] - (v - bc[1]) * -0.25) < 0.6:
            continue
        rad = rr.uniform(0.05, 0.13)
        a.ring(u, v, rad * 0.6, rad, "plastic_white", 2, n=12)
    # an orange slice by the bottle's foot
    oc = (-0.9, 0.7)
    a.disc(oc[0], oc[1], 0.62, "plastic_adorangedark", 2, n=28)
    a.disc(oc[0], oc[1], 0.54, "plastic_adcream", 3, n=28)
    a.disc(oc[0], oc[1], 0.48, "plastic_adorange", 4, n=28)
    for k in range(8):
        ang = k * math.pi / 4 + 0.2
        a.stroke([(oc[0] + 0.06 * math.cos(ang), oc[1] + 0.06 * math.sin(ang)),
                  (oc[0] + 0.46 * math.cos(ang), oc[1] + 0.46 * math.sin(ang))], 0.035, "plastic_adcream", 5)
    # name, line, a starburst
    a.text("SUNNY POP", 1.7, 2.5, 1.0, "plastic_adteal", 7, max_w=4.4, font=BLACK_IT,
           shadow=("plastic_white", 0.07, -0.07))
    a.text("TASTE THE SUNSHINE!", 1.7, 1.55, 0.32, "plastic_admagenta", 6, max_w=3.9, font=BLACK_IT)
    a.star(3.05, 0.72, 0.62, 0.45, 14, "plastic_red", 2)
    a.text("NEW!", 3.05, 0.8, 0.28, "plastic_white", 3, rot=math.radians(10))
    a.text("ZERO SUGAR", 3.05, 0.5, 0.1, "plastic_adsunny", 3, max_w=0.7, font=BOLD, rot=math.radians(10), res=1)


def billboard_rooftop_8m(b):
    """Rooftop billboard, sunscreen ad (SOLARA, a painted sunset and a giant bottle)."""
    billboard_frame(b, art_solara, "bb8a")


def billboard_rooftop_8m_b(b):
    """Rooftop billboard, movie premiere (STEELMAN 4: the hero's helmet breaks out over the top)."""
    billboard_frame(b, art_steelman, "bb8b", extension=STEELMAN_EXT, trim="lacquer_black")


def billboard_rooftop_8m_c(b):
    """Rooftop billboard, orange soda (SUNNY POP)."""
    billboard_frame(b, art_sunnypop, "bb8c", trim="lacquer_cream")


# --------------------------------------------------------------------------- #
# Fruit cart
# --------------------------------------------------------------------------- #

def umbrella(b, base, h, r, mats, tilt=(0.0, 0.0), pole="chrome_bright", n=8, drop=0.4):
    """Market umbrella: a pole from ``base``, n panels sagging between ribs, a scalloped valance, ribs below."""
    with b.at(base, rx=tilt[0], ry=tilt[1]):
        b.cyl(0.022, h + 0.12, (0, 0, 0), pole, n=6, bevel=0)
        b.cyl(0.04, 0.1, (0, 0, h * 0.62), pole, n=6, bevel=0)
        for i in range(n):
            a0 = 2 * math.pi * i / n
            a1 = 2 * math.pi * (i + 1) / n
            m = mats[i % len(mats)]

            def panel(u, v, a0=a0, a1=a1):
                a = a0 + (a1 - a0) * u
                rr = r * v
                sag = 0.05 * math.sin(math.pi * u) * v
                return Vector((math.cos(a) * rr, math.sin(a) * rr, h + 0.1 - drop * v ** 1.3 - sag))
            b.sheet(panel, 2, 3, m)
            b.sheet(lambda u, v, a0=a0, a1=a1: Vector((math.cos(a0 + (a1 - a0) * u) * r, math.sin(a0 + (a1 - a0) * u) * r,
                                                       h + 0.1 - drop - (0.1 + 0.06 * math.sin(math.pi * u)) * v)), 3, 1, m)
            b.tube([(0, 0, h * 0.62 + 0.05), (math.cos(a0) * r * 0.55, math.sin(a0) * r * 0.55, h + 0.1 - drop * 0.4 - 0.02)],
                   0.008, pole, sides=3, cap=False)
        b.ellipsoid(0.045, (0, 0, h + 0.15), pole, n=6, rings=4)


def fruit_cup(b, x, y, z, r, seed):
    """A clear cup of cut fruit spears (mango, watermelon, pineapple, cucumber, jicama), a lime wedge on top."""
    kinds = ("plastic_fruitmango", "plastic_fruitmelon", "plastic_fruitpine", "plastic_fruitcuke", "plastic_white")
    b.cyl(0.04, 0.12, (x, y, z), "plastic_cupclear", n=6, r2=0.05, bevel=0)
    for k in range(5):
        a = k * 2 * math.pi / 5 + r.uniform(-0.3, 0.3)
        d = 0.022
        m = kinds[(k + seed) % 5]
        b.box((0.022, 0.022, 0.15), (x + math.cos(a) * d, y + math.sin(a) * d, z + 0.13 + r.uniform(-0.02, 0.02)), m,
              bevel=0, rot=(0, 0.24, a))
    if r.random() < 0.6:
        b.box((0.05, 0.02, 0.025), (x + 0.02, y - 0.02, z + 0.215), "plastic_fruitcuke", bevel=0, rot=(0, 0.3, r.uniform(0, 3)))


def fruit_cart(b):
    """LA street fruit cart: a stainless cart on two wheels with a glass case of cut-fruit cups on ice, mango
    flowers on sticks, a cutting board and a whole watermelon, chili and lime, a blue cooler, a hand-painted
    sign and a big rainbow umbrella. The customer side is +Y, the vendor stands at -Y."""
    b.meta["bake"] = dict(ao_dist=0.45)
    b.meta["views"] = [dict(eye=(1.0, 5.2, 8.4), target=(0.0, 0.1, 1.0), lens=40, suffix="game"),
                       dict(eye=(2.2, 3.0, 1.5), target=(0.0, 0.0, 0.95), lens=45, suffix="close")]
    r = rng("fruitcart")
    L, D = 1.5, 0.76
    zb, zt = 0.3, 0.95
    steel = "metal_galv"
    wet_rect(b, L + 0.5, D + 0.4, wet=0.6)
    # body, skirt rails, counter rim
    b.box((L, D, zt - zb), (0, 0, (zb + zt) / 2), steel, bevel=0.04, seg=2, sub=(0.5, 0.4, 0.4))
    b.box((L + 0.08, D + 0.08, 0.04), (0, 0, zt + 0.02), "chrome_bright", bevel=0.015, seg=1)
    for z in (zb + 0.03, zb + 0.25):
        b.box((L + 0.02, D + 0.02, 0.025), (0, 0, z), "metal_galv", bevel=0.008, seg=1)
    b.box((0.5, 0.012, 0.3), (-0.35, -D / 2 - 0.006, 0.62), "metal_galv", bevel=0.005, seg=1)
    b.box((0.08, 0.03, 0.03), (-0.35, -D / 2 - 0.02, 0.72), "chrome_bright", bevel=0)
    # glass display case: chrome frame, panes facing out, an ice bed with rows of fruit cups
    x0, x1, y0, y1, z0, z1 = -0.72, 0.42, -0.3, 0.32, zt + 0.04, zt + 0.46
    yf_top = y1 - 0.1
    b.span(x0, x1, y0, y1, zt + 0.04, zt + 0.07, "plastic_white", bevel=0.01, seg=1)
    vs = b.span(x0 + 0.03, x1 - 0.03, y0 + 0.03, y1 - 0.03, zt + 0.07, zt + 0.09, "plastic_white", bevel=0.01, seg=1)
    b.jitter(vs, 0.006, freq=9.0, seed=2.0, axes=(0, 0, 1))
    for i in range(6):
        for j in range(3):
            fruit_cup(b, x0 + 0.1 + i * 0.188, y0 + 0.12 + j * 0.16 + (0.02 if i % 2 else 0), zt + 0.08, r, i + j * 2)
    face(b, [(x0, y1, z0 + 0.04), (x1, y1, z0 + 0.04), (x1, yf_top, z1), (x0, yf_top, z1)], "glass_shop", (0, 1, 0.5))
    face(b, [(x0, y0, z1), (x1, y0, z1), (x1, yf_top, z1), (x0, yf_top, z1)], "glass_shop", (0, 0, 1))
    face(b, [(x0, y0, z0 + 0.04), (x1, y0, z0 + 0.04), (x1, y0, z1), (x0, y0, z1)], "glass_shop", (0, -1, 0))
    for xx, s in ((x0, -1), (x1, 1)):
        face(b, [(xx, y0, z0 + 0.04), (xx, y1, z0 + 0.04), (xx, yf_top, z1), (xx, y0, z1)], "glass_shop", (s, 0, 0))
    edges = [((x0, y1, z0 + 0.04), (x1, y1, z0 + 0.04)), ((x0, yf_top, z1), (x1, yf_top, z1)), ((x0, y0, z1), (x1, y0, z1)),
             ((x0, y0, z0 + 0.04), (x1, y0, z0 + 0.04))]
    for xx in (x0, x1, (x0 + x1) / 2):
        edges += [((xx, y1, z0 + 0.04), (xx, yf_top, z1)), ((xx, y0, z0 + 0.04), (xx, y0, z1)), ((xx, y0, z1), (xx, yf_top, z1))]
    for p, q in edges:
        b.tube([p, q], 0.012, "chrome_bright", sides=4)
    b.box((0.08, 0.03, 0.02), (-0.4, y0 - 0.012, z0 + 0.2), "plastic_black", bevel=0)
    # mango flowers on sticks in a holder by the case
    b.cyl(0.05, 0.1, (0.55, -0.22, zt + 0.04), "plastic_cooler", n=8, bevel=0)
    for k in range(3):
        a = k * 2.1
        top = Vector((0.55 + math.cos(a) * 0.05, -0.22 + math.sin(a) * 0.05, zt + 0.42 + 0.04 * k))
        b.tube([(0.55, -0.22, zt + 0.1), tuple(top)], 0.006, "wood_light", sides=3)
        with b.at(tuple(top + Vector((0, 0, 0.07))), rz=a):
            b.ellipsoid(0.05, (0, 0, 0), "plastic_fruitmango", n=6, rings=4, scale=(0.85, 0.85, 1.4))
            for p in range(5):
                pa = p * 2 * math.pi / 5
                b.box((0.018, 0.04, 0.07), (math.cos(pa) * 0.045, math.sin(pa) * 0.045, 0.01), "plastic_fruitmango",
                      bevel=0, rot=(0, 0.5, pa))
    # cutting board, knife, watermelon half, a pineapple, limes, chili shakers, chamoy, a paper roll
    with b.at((0.6, 0.1, zt + 0.04)):
        b.box((0.3, 0.42, 0.025), (0, 0, 0.0125), "wood_light", bevel=0.008, seg=1)
        b.box((0.04, 0.2, 0.006), (0.05, 0.05, 0.03), "chrome_bright", bevel=0, rot=(0, 0, 0.3))
        b.box((0.03, 0.1, 0.02), (0.02, -0.1, 0.034), "plastic_black", bevel=0, rot=(0, 0, 0.3))
        b.ellipsoid(0.13, (-0.06, 0.08, 0.03), "plastic_fruitrind", n=12, rings=6, scale=(1.0, 1.1, 0.7))
        b.cyl(0.118, 0.012, (-0.06, 0.08, 0.098), "plastic_fruitmelon", n=12, bevel=0)
        for k in range(4):
            b.box((0.012, 0.012, 0.004), (-0.06 + math.cos(k * 1.6) * 0.06, 0.08 + math.sin(k * 1.6) * 0.06, 0.112),
                  "plastic_black", bevel=0)
    b.ellipsoid(0.07, (0.5, -0.05, zt + 0.16), "wood_light", n=8, rings=5, scale=(1, 1, 1.5))
    for k in range(6):
        a = k * math.pi / 3
        b.box((0.035, 0.012, 0.14), (0.5 + math.cos(a) * 0.035, -0.05 + math.sin(a) * 0.035, zt + 0.31),
              "plastic_fruitrind", bevel=0, rot=(0, 0.4, a))
    for k in range(4):
        b.ellipsoid(0.025, (0.66 + (k % 2) * 0.045, -0.24 + (k // 2) * 0.05, zt + 0.065), "plastic_fruitcuke", n=6,
                    rings=3)
    for k, m in enumerate(("plastic_red", "plastic_red")):
        b.cyl(0.022, 0.12, (-0.62 + k * 0.06, y1 + 0.02, zt + 0.04), "plastic_fruitmango", n=6, bevel=0)
        b.cyl(0.024, 0.03, (-0.62 + k * 0.06, y1 + 0.02, zt + 0.16), m, n=6, bevel=0)
    b.cyl(0.028, 0.16, (-0.48, y1 + 0.02, zt + 0.04), "plastic_red", n=6, bevel=0)
    b.cyl(0.008, 0.05, (-0.48, y1 + 0.02, zt + 0.2), "plastic_white", n=4, r2=0.002, bevel=0)
    b.cyl(0.006, 0.36, (-0.75, -0.36, zt + 0.12), "chrome_bright", n=4, bevel=0)
    b.cyl(0.055, 0.22, (-0.75, -0.36, zt + 0.13), "plastic_white", n=10, bevel=0)
    # hand-painted plywood sign on the customer side
    with b.at((0.0, D / 2 + 0.035, 0.0), ry=0.03):
        b.box((1.16, 0.02, 0.5), (0.0, -0.01, 0.62), "wood_white", bevel=0.006, seg=1)
        a = Art(b, y0=0.001, v0=0.62, step=0.003)
        a.text("FRUTA", -0.16, 0.11, 0.13, "plastic_red", 0, font=BLACK_IT, rot=0.04, max_w=0.55, res=1)
        a.text("FRESCA", -0.15, -0.05, 0.1, "plastic_fruitrind", 0, font=BLACK_IT, rot=0.02, max_w=0.55, res=1)
        a.disc(0.38, 0.05, 0.13, "plastic_fruitmango", 0, n=14)
        a.text("$5", 0.38, 0.05, 0.1, "plastic_red", 1, font=BLACK, res=1)
        a.disc(-0.47, -0.12, 0.09, "plastic_fruitrind", 0, n=12, a0=math.pi, a1=2 * math.pi)
        a.disc(-0.47, -0.12, 0.075, "plastic_fruitmelon", 1, n=12, a0=math.pi, a1=2 * math.pi)
        a.text("MANGO · PIÑA · SANDÍA", 0.02, -0.18, 0.04, "plastic_black", 0, max_w=0.7, font=BOLD, res=1)
    # cardboard sign tied to the umbrella pole
    with b.at((-0.5, -0.42, 1.7)):
        b.box((0.34, 0.01, 0.22), (0, 0, 0), "wood_light", bevel=0)
        a2 = Art(b, y0=0.005, v0=0.0, step=0.003)
        a2.text("MANGO", 0, 0.045, 0.06, "plastic_black", 0, font=BLACK, max_w=0.28, res=1)
        a2.text("CON CHILE", 0, -0.045, 0.045, "plastic_red", 0, font=BLACK, max_w=0.28, res=1)
    b.tube([(-0.575, -0.42, 1.81), (-0.5, -0.45, 1.92), (-0.425, -0.42, 1.81)], 0.004, "wood_light", sides=3)
    # wheels at -X, legs at +X, push handle
    for sy in (-1, 1):
        with b.at((-0.5, sy * (D / 2 + 0.05), 0.28)):
            b.ring(0.25, 0.28, -0.025, 0.025, (0, 0, 0), "rubber_black", n=16, rot=(math.pi / 2, 0, 0))
            b.ring(0.22, 0.25, -0.015, 0.015, (0, 0, 0), "chrome_bright", n=16, rot=(math.pi / 2, 0, 0))
            for k in range(4):
                b.box((0.44, 0.008, 0.008), (0, 0, 0), "metal_galv", bevel=0, rot=(0, k * math.pi / 4, 0))
            b.cyl(0.035, 0.06, (0, -0.03, 0), "chrome_bright", n=8, axis="Y", bevel=0)
    b.cyl(0.015, D + 0.1, (-0.5, -(D + 0.1) / 2, 0.28), "metal_galv", n=5, axis="Y", bevel=0)
    for sy in (-1, 1):
        b.tube([(0.62, sy * (D / 2 - 0.06), zb + 0.02), (0.66, sy * (D / 2 - 0.02), 0.03)], 0.016, "chrome_bright", sides=5)
        b.cyl(0.03, 0.03, (0.66, sy * (D / 2 - 0.02), 0.0), "rubber_black", n=6, bevel=0)
    b.tube([(-L / 2, -0.25, zt - 0.08), (-L / 2 - 0.28, -0.25, zt + 0.05), (-L / 2 - 0.28, 0.25, zt + 0.05),
            (-L / 2, 0.25, zt - 0.08)], 0.018, "chrome_bright", sides=6)
    for sy in (-0.17, 0.17):
        b.cyl(0.024, 0.1, (-L / 2 - 0.32, sy - 0.05, zt + 0.05), "rubber_black", n=6, axis="Y", bevel=0)
    # the blue cooler on the ground at the +X end, a bag of ice on it
    with b.at((1.02, -0.1, 0.0), rz=0.12):
        b.box((0.62, 0.4, 0.38), (0, 0, 0.19), "plastic_cooler", bevel=0.04, seg=2)
        b.box((0.64, 0.42, 0.08), (0, 0, 0.42), "plastic_white", bevel=0.03, seg=2)
        for sx in (-1, 1):
            b.box((0.04, 0.16, 0.05), (sx * 0.33, 0, 0.32), "plastic_white", bevel=0.01, seg=1)
        b.box((0.3, 0.012, 0.06), (0, 0.205, 0.26), "plastic_white", bevel=0)
        vs = b.blob((0.05, 0.0, 0.53), 0.14, "plastic_cupclear", seed="ice", subdiv=1, amp=0.15, scale=(1.3, 0.9, 0.5))
    # a bucket of ice water and a stool on the vendor's side
    b.cyl(0.14, 0.3, (0.35, -0.68, 0.0), "plastic_white", n=10, r2=0.16, bevel=0.01, seg=1)
    b.cyl(0.145, 0.01, (0.35, -0.68, 0.26), "plastic_cupclear", n=10, bevel=0)
    b.cyl(0.17, 0.03, (-0.3, -0.78, 0.45), "plastic_red", n=10, bevel=0.01, seg=1)
    for k in range(3):
        a_ = k * 2 * math.pi / 3
        b.tube([(-0.3 + math.cos(a_) * 0.12, -0.78 + math.sin(a_) * 0.12, 0.45), (-0.3 + math.cos(a_) * 0.16,
                -0.78 + math.sin(a_) * 0.16, 0.0)], 0.012, "metal_galv", sides=4)
    # the big umbrella, clamped to the vendor's corner of the cart
    b.box((0.06, 0.06, 0.16), (-0.62, -0.41, zt - 0.1), "metal_galv", bevel=0.01, seg=1)
    umbrella(b, (-0.62, -0.41, zt - 0.15), 1.62, 1.22,
             ("fabric_red", "fabric_yellow", "fabric_green", "fabric_sky"), tilt=(0.05, 0.14))


# --------------------------------------------------------------------------- #
# Bus bench
# --------------------------------------------------------------------------- #

def art_realtor(a, w, h):
    """The classic bus-bench ad: a smiling realtor, her name, her number."""
    a.rect(-w / 2, w / 2, -h / 2, h / 2, "plastic_adcoral", 0, sub=0.5)
    pc = (-w / 2 + 0.36, -0.01)
    a.disc(pc[0], pc[1], 0.27, "plastic_white", 1, n=20)
    a.poly([(pc[0] - 0.2, -h / 2 + 0.02), (pc[0] + 0.2, -h / 2 + 0.02), (pc[0] + 0.15, pc[1] - 0.1), (pc[0] - 0.15, pc[1] - 0.1)],
           "plastic_adnight", 2, clip=False)
    a.disc(pc[0], pc[1] + 0.07, 0.15, "plastic_adgold", 2, n=16, sy=1.05)
    a.disc(pc[0], pc[1] + 0.05, 0.105, "plastic_adskin", 3, n=14, sy=1.15)
    a.poly([(pc[0] - 0.12, pc[1] + 0.12), (pc[0] + 0.13, pc[1] + 0.16), (pc[0] + 0.09, pc[1] + 0.21), (pc[0] - 0.08, pc[1] + 0.21)],
           "plastic_adgold", 4)
    for s in (-1, 1):
        a.disc(pc[0] + s * 0.04, pc[1] + 0.07, 0.013, "plastic_adnight", 4, n=6)
    a.disc(pc[0], pc[1] + 0.005, 0.045, "plastic_red", 4, n=10, a0=math.pi, a1=2 * math.pi)
    a.text("SANDY", 0.42, 0.1, 0.2, "plastic_white", 2, max_w=0.85, shadow=("plastic_adnight", 0.015, -0.015), res=1)
    a.text("SELLS SUNSET BAY!", 0.42, -0.07, 0.055, "plastic_white", 2, max_w=0.85, font=BOLD, res=1)
    a.rrect(0.42, -0.19, 0.6, 0.1, 0.05, "plastic_adgold", 1)
    a.text("555-0142", 0.42, -0.19, 0.065, "plastic_adnight", 2, max_w=0.5, res=1)


def art_radio(a, w, h):
    a.rect(-w / 2, w / 2, -h / 2, h / 2, "plastic_adnight2", 0, sub=0.5)
    a.rect(-w / 2, w / 2, -h / 2, -h / 2 + 0.12, "plastic_red", 1)
    for k in range(3):
        a.ring(-0.62, 0.02, 0.06 + k * 0.07, 0.09 + k * 0.07, "plastic_adfireyellow", 1, n=16)
    a.disc(-0.62, 0.02, 0.04, "plastic_adfireyellow", 1, n=10)
    a.text("KBAY 101.5", 0.2, 0.05, 0.18, "plastic_white", 1, max_w=1.1, res=1)


def bus_bench(b):
    """Bus-stop bench: steel ends, wooden slats, a big ad on the backrest (a realtor on the front, a radio
    station on the back), a middle armrest, and a bus-stop sign post for route 12 at the +X end."""
    b.meta["bake"] = dict(ao_dist=0.4)
    b.meta["views"] = [dict(eye=(0.8, 4.6, 6.2), target=(0.2, 0.0, 0.8), lens=40, suffix="game"),
                       dict(eye=(-2.5, -3.6, 1.6), target=(0.0, 0.0, 0.8), lens=40, suffix="back")]
    L = 1.95
    frame = "lacquer_green"
    for sx in (-1, 1):
        x = sx * (L / 2 - 0.08)
        beam(b, (x, 0.24, 0.0), (x, 0.2, 0.44), 0.05, frame)
        beam(b, (x, -0.2, 0.0), (x, -0.17, 0.44), 0.05, frame)
        beam(b, (x, 0.27, 0.44), (x, -0.27, 0.44), 0.05, frame)
        beam(b, (x, -0.29, 0.42), (x, -0.36, 1.1), 0.05, frame)
        for yy in (0.24, -0.2):
            b.box((0.12, 0.12, 0.012), (x, yy, 0.006), frame, bevel=0)
    for k in range(4):
        b.box((L, 0.11, 0.035), (0, 0.2 - k * 0.13, 0.48), "wood_bench", bevel=0.012, seg=1, sub=(0.5, 0, 0))
    # backrest ad panel (tilted back), a printed face front and back
    tilt = 0.1
    with b.at((0, -0.27, 0.8), rx=tilt):
        b.box((L + 0.06, 0.05, 0.66), (0, 0, 0), frame, bevel=0.015, seg=1)
        b.box((L - 0.04, 0.056, 0.58), (0, 0, 0), "plastic_white", bevel=0)
        art_realtor(Art(b, y0=0.028, v0=0.0, step=0.003), L - 0.06, 0.56)
        with b.at((0, 0, 0), rz=math.pi):
            art_radio(Art(b, y0=0.028, v0=0.0, step=0.003), L - 0.06, 0.56)
    # middle armrest
    b.tube([(0.0, 0.18, 0.5), (0.0, 0.16, 0.66), (0.0, 0.0, 0.7), (0.0, -0.18, 0.68)], 0.022, "chrome_bright", sides=6)
    # bus-stop sign post: a blue BUS plate with a bus pictogram, the route plate (both faces, facing along the kerb)
    px, py = L / 2 + 0.32, 0.12
    b.cyl(0.045, 0.06, (px, py, 0.0), "metal_galv", n=8, bevel=0)
    b.cyl(0.03, 2.75, (px, py, 0.0), "metal_galv", n=8, bevel=0)
    b.cyl(0.035, 0.03, (px, py, 2.75), "metal_galv", n=8, bevel=0)
    for s in (1, -1):
        with b.at((px + s * 0.03, py, 0.0), rz=-s * math.pi / 2):
            b.box((0.5, 0.02, 0.56), (0, 0.0, 2.38), "lacquer_navy", bevel=0.015, seg=1)
            a = Art(b, y0=0.011, v0=2.38, step=0.003)
            a.rrect(0.0, 0.07, 0.34, 0.2, 0.04, "plastic_white", 0, n=2)
            a.rect(-0.14, 0.14, 0.1, 0.15, "lacquer_navy", 1)
            for su in (-0.09, 0.09):
                a.disc(su, -0.03, 0.035, "plastic_white", 0, n=10)
            a.text("BUS STOP", 0.0, -0.18, 0.07, "plastic_white", 0, max_w=0.42, res=1)
            b.box((0.46, 0.02, 0.24), (0, 0.0, 1.96), "plastic_white", bevel=0.01, seg=1)
            a = Art(b, y0=0.011, v0=1.96, step=0.003)
            a.rect(-0.21, -0.03, -0.1, 0.1, "plastic_adcoral", 0)
            a.text("12", -0.12, 0.0, 0.12, "plastic_white", 1, max_w=0.16, res=1)
            a.text("SUNSET", 0.08, 0.04, 0.05, "plastic_adnight", 0, max_w=0.2, font=BOLD, res=1)
            a.text("BLVD", 0.08, -0.04, 0.05, "plastic_adnight", 0, max_w=0.2, font=BOLD, res=1)
    # a schedule holder on the post
    b.box((0.2, 0.05, 0.32), (px, py + 0.055, 1.45), "metal_galv", bevel=0.01, seg=1)
    b.box((0.16, 0.01, 0.26), (px, py + 0.082, 1.45), "plastic_white", bevel=0)
    for k in range(5):
        b.box((0.12, 0.004, 0.012), (px, py + 0.088, 1.54 - k * 0.04), "plastic_adnight", bevel=0)


GENERATORS = {
    "billboard_rooftop_8m": billboard_rooftop_8m,
    "billboard_rooftop_8m_b": billboard_rooftop_8m_b,
    "billboard_rooftop_8m_c": billboard_rooftop_8m_c,
    "fruit_cart": fruit_cart,
    "bus_bench": bus_bench,
}
