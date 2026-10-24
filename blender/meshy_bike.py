"""The Meshy BMX into the game: the bike Lou rides.

Like the old procedural one it has to carry the anchors his ride animation is fitted to
(flashchars2/clips.py bike_geometry reads them from this file): the seat, the two grips, the pedals
and the crank's axle; and the parts the game turns (Player.cs): the wheels about their axles and the
crank about the bottom bracket, pedals on it.

  1. turned nose +Y, scaled to the old bike's length (1.56 m), on the ground, centred between its
     axles;
  2. the wheels: each axle where the tyres touch the ground, the radius from the lower arc (as the
     vehicles); every face in the wheel's circle and no wider than its hub goes with it, but not the
     frame's paint (the fork and the stays meet the hubs: they stay on the frame);
  3. the pedals: the widest points low between the wheels; the bottom bracket half way between them
     (they sit half a turn apart), the crank's length half their distance; every face around it
     outboard of the frame's shell and not painted like the frame is the crank, turned to the rest
     the animation counts from (the right pedal forward, level);
  4. the grips: the widest points of the bars; the seat: the top of the saddle;
  5. exported to godot/assets/models/bmx_bike.glb (the material meshyvehicle_bmx_bike).

  blender --background --python blender/meshy_bike.py -- <meshy.glb> [--length 1.56] [--out <dir>]
After it, Lou's animations are made again (blender/meshy_import.py lou ...) so the ride fits.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import meshy_vehicle as MV  # noqa: E402
from flashchars2 import util as U  # noqa: E402


def log(msg):
    print(msg, flush=True)


def wheels_at(P, L, H):
    """(axle y, radius) for the two wheels, front first."""
    step = 0.02
    S = P[np.abs(P[:, 0]) < 0.12]
    y0 = S[:, 1].min()
    bins = ((S[:, 1] - y0) / step).astype(int)
    zmin = np.full(bins.max() + 1, np.inf)
    np.minimum.at(zmin, bins, S[:, 2])
    ys = y0 + (np.arange(len(zmin)) + 0.5) * step
    touch = np.nonzero(zmin < 0.02 * H + 0.01)[0]
    clusters = np.split(touch, np.nonzero(np.diff(touch) > 5)[0] + 1)
    out = []
    for c in clusters:
        cy = ys[c].mean()
        k0 = int(round((cy - y0) / step))
        radii = []
        for direction in (-1, 1):
            for k in range(k0, k0 + direction * int(0.5 / step), direction):
                if k < 0 or k >= len(zmin) or not np.isfinite(zmin[k]):
                    continue
                z, dy = zmin[k], abs(ys[k] - cy)
                if z > 0.03 and dy > 0.03:
                    r = (dy * dy + z * z) / (2 * z)
                    if z > 0.75 * r:
                        break
                    radii.append(r)
        if radii:
            out.append((cy, float(np.median(radii))))
    out.sort(key=lambda a: -a[0])
    if len(out) != 2:
        raise SystemExit("bike: %d wheels found" % len(out))
    return out


def cut(bm, faces, name, origin):
    """Faces out of the bike into their own object, its origin at `origin`."""
    uvl = bm.loops.layers.uv.active
    wb = bmesh.new()
    wuv = wb.loops.layers.uv.new("UVMap")
    vmap = {}
    for f in faces:
        vs = []
        for v in f.verts:
            if v not in vmap:
                vmap[v] = wb.verts.new(v.co - origin)
            vs.append(vmap[v])
        try:
            nf = wb.faces.new(vs)
        except ValueError:
            continue
        nf.smooth = f.smooth
        for l_new, l_old in zip(nf.loops, f.loops):
            l_new[wuv].uv = l_old[uvl].uv
    me = bpy.data.meshes.new(name)
    wb.to_mesh(me)
    wb.free()
    obj = bpy.data.objects.new(name, me)
    U.link(obj)
    obj.location = origin
    return obj


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    opt = lambda f, d=None: a[a.index(f) + 1] if f in a else d  # noqa: E731
    glb, length = a[0], float(opt("--length", "1.56"))
    out_dir = opt("--out", os.path.join(ROOT, "godot", "assets", "models"))
    body = MV.load(glb)
    MV.orient(body, "-x", False)
    P = np.array([v.co[:] for v in body.data.vertices])
    s = length / np.ptp(P[:, 1])
    body.data.transform(Matrix.Scale(s, 4))
    P = np.array([v.co[:] for v in body.data.vertices])
    body.data.transform(Matrix.Translation((-(P[:, 0].min() + P[:, 0].max()) / 2, 0, -P[:, 2].min())))
    P = np.array([v.co[:] for v in body.data.vertices])
    L, H = np.ptp(P[:, 1]), P[:, 2].max()
    (fy, fr), (ry, rr) = wheels_at(P, L, H)
    mid = (fy + ry) / 2
    body.data.transform(Matrix.Translation((0, -mid, 0)))
    fy, ry = fy - mid, ry - mid
    P = np.array([v.co[:] for v in body.data.vertices])
    log("  %.2f long, %.2f high, wheels at y %.2f (r %.2f) and %.2f (r %.2f)" % (L, H, fy, fr, ry, rr))
    MV.shrink_textures(body, "bmx_bike", 1024)

    # the pedals and the bottom bracket
    low = (P[:, 1] > ry + 0.25 * rr) & (P[:, 1] < fy - 0.25 * fr) & (P[:, 2] < 0.6 * H)
    pedals = {}
    for side, sx in (("l", -1.0), ("r", 1.0)):
        sel = low & (P[:, 0] * sx > 0.06)
        far = np.abs(P[sel, 0]).max()
        pts = P[sel][np.abs(P[sel, 0]) > far - 0.04]
        pedals[side] = pts.mean(0)
    bb = Vector(((0.0), (pedals["l"][1] + pedals["r"][1]) / 2, (pedals["l"][2] + pedals["r"][2]) / 2))
    crank = 0.5 * math.hypot(pedals["r"][1] - pedals["l"][1], pedals["r"][2] - pedals["l"][2])
    log("  bottom bracket y %.2f z %.2f, cranks %.3f, pedals at x %.2f / %.2f" % (bb.y, bb.z, crank, pedals["l"][0], pedals["r"][0]))

    me = body.data
    # each face's colour: the frame's paint is saturated, tyres, spokes, cranks and pedals are not
    px = MV.base_image(body)
    hpx, wpx = px.shape[:2]
    uvd = me.uv_layers.active.data
    painted = set()
    for f in me.polygons:
        c = np.mean([px[min(hpx - 1, int(uvd[li].uv[1] % 1 * hpx)), min(wpx - 1, int(uvd[li].uv[0] % 1 * wpx)), :3] for li in f.loop_indices], 0)
        if c.max() - c.min() > 0.18 and c.max() > 0.2:
            painted.add(f.index)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    centres = {f.index: f.calc_center_median() for f in bm.faces}
    taken = set()
    parts = []
    for name, cy, r in (("wheel_front", fy, fr), ("wheel_rear", ry, rr)):
        # the hub's half width: the tyre's at the ground, a little more
        tyre = P[(np.abs(P[:, 1] - cy) < 0.3 * r) & (P[:, 2] < 0.15 * r)]
        hub = max(float(np.abs(tyre[:, 0]).max()) * 1.25, 0.03)
        # only faces wholly inside the wheel: one reaching out to the frame would swing round with it
        sel = [f for f in bm.faces if f.index not in taken and f.index not in painted
               and all((v.co.y - cy) ** 2 + (v.co.z - r) ** 2 < (r * 1.04) ** 2 and abs(v.co.x) < hub for v in f.verts)]
        taken.update(f.index for f in sel)
        parts.append(cut(bm, sel, name, Vector((0.0, cy, r))))
        log("  %s: %d faces, hub %.3f" % (name, len(sel), hub))
    reach = crank + 0.08
    sel = [f for f in bm.faces if f.index not in taken and f.index not in painted
           and all((v.co - bb).yz.length < reach for v in f.verts) and abs(centres[f.index].x) > 0.03]
    taken.update(f.index for f in sel)
    crank_obj = cut(bm, sel, "crank", bb.copy())
    # turned to the animation's rest: the right pedal forward and level
    ang = math.atan2(-(pedals["r"][2] - bb.z), pedals["r"][1] - bb.y)
    crank_obj.data.transform(Matrix.Rotation(ang, 4, "X"))
    log("  crank: %d faces, turned %.0f degrees to its rest" % (len(sel), math.degrees(ang)))
    parts.append(crank_obj)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index in taken], context="FACES")
    bm.to_mesh(me)
    bm.free()
    for p in parts:
        for m in me.materials:
            p.data.materials.append(m)

    # the grips and the seat
    top = (P[:, 2] > 0.7 * H) & (P[:, 1] > bb.y)
    grips = {}
    for side, sx in (("l", -1.0), ("r", 1.0)):
        sel = top & (P[:, 0] * sx > 0)
        far = np.abs(P[sel, 0]).max()
        grips[side] = P[sel][np.abs(P[sel, 0]) > far - 0.07].mean(0)
    seat_zone = (P[:, 1] < bb.y + 0.1) & (P[:, 1] > ry) & (np.abs(P[:, 0]) < 0.12) & (P[:, 2] > 0.5 * H)
    sz = P[seat_zone]
    top_z = sz[:, 2].max()
    seat = Vector((0.0, sz[sz[:, 2] > top_z - 0.03][:, 1].mean(), top_z))
    log("  grips at y %.2f z %.2f x %.2f; seat at y %.2f z %.2f" % (grips["r"][1], grips["r"][2], grips["r"][0], seat.y, seat.z))

    root = bpy.data.objects.new("bmx_bike", None)
    U.link(root)
    body.name = "frame"
    body.parent = root
    for p in parts:
        p.parent = root
    anchors = {"grip_l": grips["l"], "grip_r": grips["r"], "seat_anchor": seat,
               "pedal_l": (-abs(pedals["l"][0]), bb.y - crank, bb.z), "pedal_r": (abs(pedals["r"][0]), bb.y + crank, bb.z)}
    for name, at in anchors.items():
        e = bpy.data.objects.new(name, None)
        U.link(e)
        e.location = Vector(at)
        e.parent = root
    import meshy_out
    path = meshy_out.path(out_dir, "bmx_bike")
    U.export_glb(root, path, animations=False, morph=False, extras=False, images="AUTO", quality=95)
    meshy_out.texture_imports(path)
    log("meshy bike: %s (%d KB)" % (path, meshy_out.size_kb(path)))


if __name__ == "__main__":
    main()
