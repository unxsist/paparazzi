"""Meshy vehicles into the game.

A Meshy model (one mesh, one baked material) becomes a kit vehicle like the ones it replaces:

  1. turned so its nose points +Y (Meshy leaves the image's three-quarter view side-on, nose -X),
     mirrored when its kerb-side details are on the wrong side;
  2. scaled uniformly to the old model's length unless that makes it more than 1.2 times the old
     height (the cartoon vehicles are chunkier: matching the length made the sedan two metres
     tall), wheels on the ground, centred; --stretch lengthens a stubby body (not its wheels);
  3. the wheels cut out as wheel_fl, wheel_fr, wheel_rl, wheel_rr (wheel_rl2/rr2 for a tandem),
     each with its origin on its axle, so the game spins and steers them. Each side's axles are
     where it touches the ground; a tyre's radius comes from the curve of its lower edge (for a
     point dy from the contact at height z on a circle: r = (dy^2 + z^2) / 2z), whatever colour the
     tyres are; every face inside the circle and outboard of the tyre's inner sidewall goes with it;
  4. the baked colour, normal and roughness/metal maps made smaller, the material named
     meshyvehicle_* (Surfaces.cs: the roughness map read, a light clearcoat);
  5. exported to godot/assets/models/<name>.glb.

  blender --background --python blender/meshy_vehicle.py -- <name> <meshy.glb> --length 4.7 --height 1.5
        [--front -x] [--mirror] [--no-wheels] [--tex 1024] [--out <dir>]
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
from flashchars2 import util as U  # noqa: E402


def log(msg):
    print(msg, flush=True)


def parse():
    a = sys.argv[sys.argv.index("--") + 1:]
    opt = lambda f, d=None: a[a.index(f) + 1] if f in a else d  # noqa: E731
    return dict(name=a[0], glb=a[1], length=float(opt("--length")), height=float(opt("--height")), front=opt("--front", "-x"),
                stretch=float(opt("--stretch", "1")),
                mirror="--mirror" in a, wheels="--no-wheels" not in a, tex=int(opt("--tex", "1024")),
                out=opt("--out", os.path.join(ROOT, "godot", "assets", "models")))


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    mesh = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.polygons))
    mesh.data.transform(mesh.matrix_world)
    mesh.parent = None
    mesh.matrix_world = Matrix.Identity(4)
    for o in list(bpy.data.objects):
        if o is not mesh:
            bpy.data.objects.remove(o)
    bpy.context.view_layer.update()
    return mesh


def orient(obj, front, mirror):
    turn = {"-x": -90, "+x": 90, "-y": 180, "+y": 0}[front]
    obj.data.transform(Matrix.Rotation(math.radians(turn), 4, "Z"))
    if mirror:
        obj.data.transform(Matrix.Scale(-1, 4, (1, 0, 0)))
        obj.data.flip_normals()
    obj.data.update()


def fit(obj, length, height):
    P = np.array([v.co[:] for v in obj.data.vertices])
    mn, mx = P.min(0), P.max(0)
    L, H = mx[1] - mn[1], mx[2] - mn[2]
    s = min(length / L, 1.2 * height / H)
    centre = Vector(((mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2]))
    obj.data.transform(Matrix.Scale(s, 4) @ Matrix.Translation(-centre))
    obj.data.update()
    log("  %.2f x %.2f x %.2f m (was asked %.2f long, %.2f high)" % ((mx[0] - mn[0]) * s, L * s, H * s, length, height))


def base_image(obj):
    mat = obj.material_slots[0].material
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    link = bsdf.inputs["Base Color"].links[0]
    img = link.from_node.image
    _ = img.pixels[0]
    w, h = img.size
    px = np.array(img.pixels[:], np.float32).reshape(h, w, 4)
    return px


def face_data(obj):
    """Per face: centroid, base-colour luminance (sampled at its corners' UVs)."""
    me = obj.data
    px = base_image(obj)
    h, w = px.shape[:2]
    uv = me.uv_layers.active.data
    C = np.zeros((len(me.polygons), 3))
    lum = np.zeros(len(me.polygons))
    for f in me.polygons:
        C[f.index] = f.center[:]
        acc = 0.0
        for li in f.loop_indices:
            u, v = uv[li].uv
            x = min(w - 1, max(0, int(u % 1.0 * w)))
            y = min(h - 1, max(0, int(v % 1.0 * h)))
            r, g, b = px[y, x, :3]
            acc += 0.2126 * r + 0.7152 * g + 0.0722 * b
        lum[f.index] = acc / len(f.loop_indices)
    return C, lum


def wheels(obj, name):
    """Cuts the wheels out as their own objects (origin on the axle). Returns them, or [] when the
    axles cannot be found (the wheels then stay in the body and do not turn)."""
    me = obj.data
    P = np.array([v.co[:] for v in me.vertices])
    W, L, H = np.ptp(P[:, 0]), np.ptp(P[:, 1]), P[:, 2].max()
    step = 0.03
    found = []
    sides = []
    for side, sx in (("l", -1.0), ("r", 1.0)):
        S = P[P[:, 0] * sx > 0.22 * W]
        y0 = S[:, 1].min()
        bins = ((S[:, 1] - y0) / step).astype(int)
        zmin = np.full(bins.max() + 1, np.inf)
        np.minimum.at(zmin, bins, S[:, 2])
        ys = y0 + (np.arange(len(zmin)) + 0.5) * step
        touch = np.nonzero(zmin < 0.025 * H + 0.01)[0]
        if len(touch) == 0:
            log("  wheels: nothing touches the ground on the %s side" % side)
            return []
        clusters = np.split(touch, np.nonzero(np.diff(touch) > int(0.06 * L / step))[0] + 1)
        axles = []
        for c in clusters:
            cy = ys[c].mean()
            k0 = int(round((cy - y0) / step))
            radii = []
            for direction in (-1, 1):
                last = 0.0
                for k in range(k0, k0 + direction * int(0.9 / step), direction):
                    if k < 0 or k >= len(zmin):
                        break
                    if not np.isfinite(zmin[k]):
                        continue
                    z = zmin[k]
                    if z > last + 0.07 and last > 0.04:   # up onto the body's skirt: past the tyre
                        break
                    last = max(last, z)
                    dy = abs(ys[k] - cy)
                    if z > 0.05 and dy > 0.04:
                        radii.append((dy * dy + z * z) / (2 * z))
            if os.environ.get("MESHY_DEBUG"):
                log("  debug %s cluster y %.2f..%.2f radii %s" % (side, ys[c[0]], ys[c[-1]], ["%.2f" % r for r in radii]))
            if radii:
                axles.append((cy, radii))
        sides.append((side, sx, axles))
    # a tyre whose curve is mostly hidden (behind a bumper) takes the size of the others
    pool = [r for _, _, axles in sides for _, radii in axles for r in radii]
    if not pool:
        return []
    r_all = float(np.median(pool))
    for side, sx, axles in sides:
        axles = [(cy, float(np.median(radii)) if len(radii) >= 3 and 0.12 < np.median(radii) < 0.9 else r_all) for cy, radii in axles]
        if len(axles) not in (2, 3):
            log("  wheels: %d axles on the %s side, the wheels stay in the body" % (len(axles), side))
            return []
        axles.sort(key=lambda a: -a[0])                     # front (+Y) first
        for i, (cy, r) in enumerate(axles):
            # the tyre's outer face, from its lower half (a wheel-arch flare reaches over the top half
            # in a side view, and sticks out further)
            disc = (P[:, 0] * sx > 0) & ((P[:, 1] - cy) ** 2 + (P[:, 2] - r) ** 2 < (r * 0.98) ** 2) & (P[:, 2] < 0.75 * r)
            outer = float(np.abs(P[disc, 0]).max()) if disc.any() else W / 2
            inner = outer - max(0.16, 0.62 * r)
            label = ("f" if i == 0 else "r") + side + ("2" if i == 2 else "")
            found.append((label, sx, cy, r, r, inner, outer))
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    uvl = bm.loops.layers.uv.active
    out = []
    taken = set()
    for label, sx, cy, cz, r, inner, outer in found:
        sel = []
        for f in bm.faces:
            if f.index in taken:
                continue
            # wholly inside the wheel (a face reaching out to the body would swing round with it)
            if all((v.co.y - cy) ** 2 + (v.co.z - cz) ** 2 < (r * 1.05) ** 2 and inner < v.co.x * sx < outer + 0.02 for v in f.verts):
                sel.append(f)
        if len(sel) < 10:
            log("  wheels: wheel_%s came out empty, the wheels stay in the body" % label)
            return []
        taken.update(f.index for f in sel)
        xc = sx * (inner + outer) / 2
        wb = bmesh.new()
        wuv = wb.loops.layers.uv.new("UVMap")
        vmap = {}
        for f in sel:
            vs = []
            for v in f.verts:
                if v not in vmap:
                    vmap[v] = wb.verts.new(v.co - Vector((xc, cy, cz)))
                vs.append(vmap[v])
            try:
                nf = wb.faces.new(vs)
            except ValueError:
                continue
            nf.material_index = f.material_index
            nf.smooth = f.smooth
            for l_new, l_old in zip(nf.loops, f.loops):
                l_new[wuv].uv = l_old[uvl].uv
        wme = bpy.data.meshes.new("wheel_" + label)
        wb.to_mesh(wme)
        wb.free()
        for m in me.materials:
            wme.materials.append(m)
        wo = bpy.data.objects.new("wheel_" + label, wme)
        U.link(wo)
        wo.location = (xc, cy, cz)
        out.append(wo)
        log("  wheel_%s: axle at y %.2f, radius %.2f, %d faces" % (label, cy, r, len(sel)))
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index in taken], context="FACES")
    bm.to_mesh(me)
    bm.free()
    me.update()
    return out


def stretch(body, parts, k):
    """A stubby body made longer (the wheels keep their shape; they move with their axles)."""
    if abs(k - 1) < 1e-3:
        return
    body.data.transform(Matrix.Scale(k, 4, (0, 1, 0)))
    body.data.update()
    for w in parts:
        w.location.y *= k


def shrink_textures(obj, name, size):
    """Colour and normal maps at `size`, the roughness/metal map at half; the material named meshyvehicle_<name>."""
    out = os.path.join(ROOT, "build", "tmp", "meshy_tex", name)
    os.makedirs(out, exist_ok=True)
    mat = obj.material_slots[0].material
    mat.name = "meshyvehicle_" + name
    for node in mat.node_tree.nodes:
        if node.type != "TEX_IMAGE" or node.image is None:
            continue
        img = node.image
        _ = img.pixels[0]
        links = [l.to_node.type for l in node.outputs["Color"].links]
        kind = "base" if img.colorspace_settings.name == "sRGB" else "normal" if "NORMAL_MAP" in links else "orm"
        target = size if kind != "orm" else max(256, size // 2)
        if img.size[0] > target:
            img.scale(target, target)
        fresh = bpy.data.images.new("%s_%s" % (name, kind), img.size[0], img.size[1], alpha=False)
        fresh.colorspace_settings.name = img.colorspace_settings.name
        fresh.pixels.foreach_set(np.array(img.pixels[:], np.float32))
        fresh.filepath_raw = os.path.join(out, "%s_%s.png" % (name, kind))
        fresh.file_format = "PNG"
        fresh.save()
        node.image = fresh


def main():
    o = parse()
    name = o["name"]
    log("meshy vehicle %s from %s" % (name, o["glb"]))
    body = load(o["glb"])
    orient(body, o["front"], o["mirror"])
    fit(body, o["length"], o["height"])
    shrink_textures(body, name, o["tex"])
    parts = wheels(body, name) if o["wheels"] else []
    stretch(body, parts, o["stretch"])
    body.name = name
    body.data.name = name
    for w in parts:
        w.parent = body
    path = os.path.join(o["out"], name + ".glb")
    U.export_glb(body, path, animations=False, morph=False, extras=False, images="JPEG", quality=90)
    tris = sum(len(p.vertices) - 2 for ob in [body] + parts for p in ob.data.polygons)
    log("meshy vehicle %s: %s (%d tris, %d wheels, %d KB)" % (name, path, tris, len(parts), os.path.getsize(path) // 1024))


if __name__ == "__main__":
    main()
