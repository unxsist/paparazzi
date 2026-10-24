"""Where a Meshy character's face is on its texture, so the game can make it blink and talk.

Meshy paints the eyes and the mouth into the colour map. To animate them, the game draws eyelids
over the eyes and an opening mouth over the lips (surface.gdshaderinc, MESHYFACE), driven by
Npc/Face.cs. This finds them: the head is rendered from the front twice, once in its flat colours
and once with its texture coordinates as colours, so every pixel of the face maps to its place on
the texture. The eye whites (bright, colourless, at eye height, left and right of the nose) give
the eye openings; the lips (redder than the skin, or a dark line where a closed smile is drawn) the
mouth. Characters behind sunglasses have no eyes to find and do not blink.

The face's texture is split down the middle and stretched in places, so a feature is not one
shape on it: each pixel of the front view is placed in its feature (where in the eye or the mouth,
-1.5..1.5 across and up) and that is written where the pixel lands on the texture, into a small
control map beside the model (<name>_face.png: R, G where across and up, B inside a feature,
A which feature: 0.25 left eye, 0.5 right eye, 1 mouth). The colours and the map's path go on the
mesh as glTF extras ("meshy_face"); a debug image with what was found goes to build/tmp/meshy_face/.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Vector

RES = 512


def _emission(name, colour_from):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    if isinstance(colour_from, bpy.types.Image):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = colour_from
        nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    else:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(tc.outputs["UV"], em.inputs["Color"])
    return mat


def _render(obj, mat, path, centre, size, exr):
    scene = bpy.context.scene
    saved = [s.material for s in obj.material_slots]
    for s in obj.material_slots:
        s.material = mat
    cam = scene.camera
    if cam is None:
        cam = bpy.data.objects.new("face_cam", bpy.data.cameras.new("face_cam"))
        scene.collection.objects.link(cam)
        scene.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = size
    cam.location = Vector((centre[0], centre[1] + 5.0, centre[2]))
    cam.rotation_euler = (Vector(centre) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    scene.cycles.device = "CPU"
    scene.render.resolution_x = scene.render.resolution_y = RES
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = path
    fs = scene.render.image_settings
    if exr:
        fs.file_format, fs.color_depth, fs.color_mode = "OPEN_EXR", "32", "RGBA"
    else:
        fs.file_format, fs.color_depth, fs.color_mode = "PNG", "8", "RGBA"
    bpy.ops.render.render(write_still=True)
    for s, m in zip(obj.material_slots, saved):
        s.material = m
    img = bpy.data.images.load(path, check_existing=False)
    px = np.array(img.pixels[:], np.float32).reshape(RES, RES, 4)[::-1]     # row 0 at the top
    bpy.data.images.remove(img)
    return px


def _hsv(rgb):
    mx = rgb.max(-1)
    mn = rgb.min(-1)
    s = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0)
    return s, mx


def _components(mask, min_size=4):
    """The connected blobs of a mask (4-neighbours), each an array of (row, col)."""
    seen = np.zeros_like(mask, bool)
    out = []
    for r0, c0 in zip(*np.nonzero(mask)):
        if seen[r0, c0]:
            continue
        stack = [(r0, c0)]
        seen[r0, c0] = True
        blob = []
        while stack:
            r, c = stack.pop()
            blob.append((r, c))
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                rr, cc = r + dr, c + dc
                if 0 <= rr < mask.shape[0] and 0 <= cc < mask.shape[1] and mask[rr, cc] and not seen[rr, cc]:
                    seen[rr, cc] = True
                    stack.append((rr, cc))
        if len(blob) >= min_size:
            out.append(np.array(blob))
    return out


def _box(mask, lo=4, hi=96):
    ys, xs = np.nonzero(mask)
    if len(xs) < 6:
        return None
    return (np.percentile(xs, lo), np.percentile(ys, lo), np.percentile(xs, hi), np.percentile(ys, hi))


def save_map(fmap, path):
    """The control map as an 8-bit PNG (row 0 the top of the texture, as glTF's v)."""
    N = fmap.shape[0]
    img = bpy.data.images.new(os.path.basename(path), N, N, alpha=True)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.clip(fmap[::-1], 0, 1).astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def features(obj, m, name, out_dir, blink=True):
    """The face's features for the game (a dict; "map" the control map as an array), from the
    posed, front-facing mesh and the head's measurements (meshy_import.measure)."""
    mat = obj.material_slots[0].material
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    base = bsdf.inputs["Base Color"].links[0].from_node.image
    zc = (m["chin"] + m["top"]) * 0.5
    size = max(m["top"] - m["chin"], 2.0 * m["head_half"]) * 1.12
    centre = (0.0, 0.0, zc)
    os.makedirs(out_dir, exist_ok=True)
    col = _render(obj, _emission("face_colour", base), os.path.join(out_dir, name + "_colour.png"), centre, size, False)
    uvp = _render(obj, _emission("face_uv", None), os.path.join(out_dir, name + "_uv.exr"), centre, size, True)

    def px(x, z):          # a front point (our frame: +x the character's right) to image pixels
        return (0.5 - x / size) * RES, (0.5 - (z - zc) / size) * RES

    hh, hw, z_eye, chin = m["hh"], m["head_half"], m["z_eye"], m["chin"]
    rgb, alpha = col[..., :3], col[..., 3]
    sat, val = _hsv(rgb)
    rows = np.arange(RES)[:, None].repeat(RES, 1)
    cols = np.arange(RES)[None, :].repeat(RES, 0)
    zz = zc + (0.5 - (rows + 0.5) / RES) * size
    xx = -((cols + 0.5) / RES - 0.5) * size
    on = alpha > 0.5

    # the skin: the cheeks under the eyes
    cheek = on & (np.abs(zz - (z_eye - 0.13 * hh)) < 0.05 * hh) & (np.abs(xx) > 0.12 * hw) & (np.abs(xx) < 0.45 * hw)
    skin = np.median(rgb[cheek], 0) if cheek.sum() > 20 else np.array([0.85, 0.65, 0.55])

    # the eyes: a pupil each side of the nose: a compact dark blob with eye white round it (brows,
    # nostrils and hair have skin or hair round them), searched across most of the face (a bun or a
    # hat makes the head's top a poor guide); the eye around it as wide as its white reaches along
    # the pupil's row and a little taller than the iris. A big dark patch where an eye should be is
    # a sunglasses lens: no eyes to blink.
    px_per_m = RES / size
    wide = on & (zz > chin + 0.2 * hh) & (zz < chin + 0.78 * hh) & (np.abs(xx) < 0.6 * hw)
    whiteish = (val > 0.72) & (sat < 0.22)
    max_area = (0.2 * hw * px_per_m) ** 2
    def find_pupils(dark_max):
        found, lens_seen = {}, False
        for side, sx in (("l", -1.0), ("r", 1.0)):
            half = wide & (xx * sx > 0.06 * hw)
            best, best_score = None, 0
            one, one_score = None, 0     # white on one side only (a glasses frame over the other)
            for blob in _components(half & (val < dark_max)):
                ys, xs = blob.T
                cx_, cy_ = xs.mean(), ys.mean()
                near_eye = (abs(abs(-((cx_ + 0.5) / RES - 0.5) * size) - 0.33 * hw) < 0.25 * hw
                            and abs((zc + (0.5 - (cy_ + 0.5) / RES) * size) - z_eye) < 0.25 * hh)
                # white on both sides along its own row (a brow or a liner has white only below it)
                r_ = min(max(np.ptp(xs), np.ptp(ys), 2) / 2, 0.14 * hw * px_per_m)
                band_rows = (np.abs(rows - cy_) < max(r_ * 0.6, 1.5))
                left = band_rows & (cols > cx_ - 4.0 * r_ - 2) & (cols < cx_ - 0.9 * r_) & whiteish & on
                right = band_rows & (cols < cx_ + 4.0 * r_ + 2) & (cols > cx_ + 0.9 * r_) & whiteish & on
                score = int(min(left.sum(), right.sum()))
                if os.environ.get("MESHY_DEBUG"):
                    print("  blob %s (<%.2f) at %.0f,%.0f size %d r %.1f score %d near %s" % (side, dark_max, cx_, cy_, len(blob), r_, score, near_eye), flush=True)
                if len(blob) > max_area and score < 3:
                    # a lens covers where the eye should be (hair beside the face does not)
                    ex, ez = px(sx * 0.33 * hw, z_eye)
                    win = (np.abs(cols - ex) < 0.07 * hw * px_per_m) & (np.abs(rows - ez) < 0.07 * hw * px_per_m)
                    covered = np.zeros_like(win)
                    covered[ys, xs] = True
                    if (covered & win).sum() > 0.6 * win.sum():
                        lens_seen = True
                        lens_z.append(zc + (0.5 - (cy_ + 0.5) / RES) * size)
                    continue
                if score > best_score:
                    best, best_score = blob, score
                if near_eye and len(blob) <= max_area and max(left.sum(), right.sum()) > one_score:
                    one, one_score = blob, int(max(left.sum(), right.sum()))
            if (best is None or best_score < 3) and one_score >= 8:
                best, best_score = one, 3
            if best is None or best_score < 3:
                return {}, lens_seen
            found[side] = best
        return found, lens_seen

    eyes = {}
    pupils = {}
    lens_z = []
    if blink:
        # the pupil's dark core first (glasses' frames and heavy liners join a lighter threshold's blob)
        for dark_max in (0.09, 0.16):
            pupils, lens = find_pupils(dark_max)
            if pupils or lens:
                break
        if lens:
            pupils = {}
    for side, best in pupils.items():
        ys, xs = best.T
        pcx, pcy = xs.mean(), ys.mean()
        win = (np.abs(cols - pcx) < 0.16 * hw * px_per_m) & (np.abs(rows - pcy) < 0.13 * hh * px_per_m)
        iris = on & win & (val < 0.55 * max(skin.max(), 0.3)) & (np.linalg.norm(rgb - skin, axis=-1) > 0.18)
        ib = _box(iris, 5, 95)
        r_i = max((ib[2] - ib[0]) / 2, (ib[3] - ib[1]) / 2, 2.0) if ib else 0.05 * hw * px_per_m
        r_i = min(r_i, 0.12 * hw * px_per_m)
        row = int(round(pcy))
        white_or_iris = whiteish | iris
        x0 = x1 = int(round(pcx))
        while x0 > 0 and white_or_iris[row, x0 - 1] and pcx - x0 < 0.3 * hw * px_per_m:
            x0 -= 1
        while x1 < RES - 1 and white_or_iris[row, x1 + 1] and x1 - pcx < 0.3 * hw * px_per_m:
            x1 += 1
        w = max(x1 - x0, 2.4 * r_i) * 1.12
        h = 2.25 * r_i
        mid = (x0 + x1) / 2
        # the eye's middle by its whites (a heavy liner pulls a dark blob's middle up)
        wh = whiteish & on & (cols >= x0) & (cols <= x1) & (np.abs(rows - pcy) < 1.6 * r_i)
        cy_eye = float(np.nonzero(wh)[0].mean()) if wh.sum() > 4 else pcy
        eyes[side] = (mid - w / 2, cy_eye - h / 2, mid + w / 2, cy_eye + h / 2)
    if len(eyes) == 2:
        # the mouth is looked for under the eyes found, not under the guess
        z_eye = float(np.mean([zc + (0.5 - ((b_[1] + b_[3]) / 2 + 0.5) / RES) * size for b_ in eyes.values()]))
    else:
        eyes = {}
        if lens_z:
            z_eye = float(np.mean(lens_z))     # behind sunglasses: the lenses are where the eyes are
    # the mouth: lips redder than the skin, else the darkest line where a smile is drawn
    mband = on & (zz > max(chin + 0.03 * hh, z_eye - 0.62 * hh)) & (zz < z_eye - 0.17 * hh) & (np.abs(xx) < 0.32 * hw)
    red = mband & (rgb[..., 0] - rgb[..., 1] > (skin[0] - skin[1]) + 0.12) & (rgb[..., 0] > rgb[..., 2])
    mouth = None
    # a grin first: a row of teeth, white and wide, in the mouth's band
    teeth = _components(mband & (val > 0.8) & (sat < 0.2) & (np.abs(xx) < 0.3 * hw))
    if teeth:
        ys, xs = max(teeth, key=len).T
        if (xs.max() - xs.min()) > 0.18 * hw * RES / size:
            cxm, cym = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
            hwm, hhm = (xs.max() - xs.min()) / 2 * 1.1, max((ys.max() - ys.min()) / 2 * 1.2, 1.0)
            mouth = (cxm - hwm, cym - hhm, cxm + hwm, cym + hhm)
    if mouth is None and red.sum() > 8:
        # the red blob nearest where the mouth should be (red glasses or a collar are elsewhere)
        mx_, mz_ = px(0.0, z_eye - 0.38 * hh)
        blobs = [b for b in _components(red, 6) if np.ptp(b[:, 1]) < 0.6 * hw * RES / size]
        if blobs:
            b = min(blobs, key=lambda b: math.hypot(b[:, 1].mean() - mx_, b[:, 0].mean() - mz_))
            ys, xs = b.T
            cxm, cym = xs.mean(), ys.mean()
            hwm = max((np.percentile(xs, 95) - np.percentile(xs, 5)) / 2, 2.0)
            hhm = max((np.percentile(ys, 95) - np.percentile(ys, 5)) / 2, 1.0)
            mouth = (cxm - hwm, cym - hhm, cxm + hwm, cym + hhm)
    if mouth is None or (mouth[2] - mouth[0]) * size / RES < 0.1 * hw:
        lum = rgb @ np.array([0.3, 0.59, 0.11])
        near = mband & (np.abs(zz - m["mouth"][2]) < 0.08 * hh) & (np.abs(xx) < 0.22 * hw)
        dark = near & (lum < np.percentile(lum[near], 12) if near.sum() > 20 else near)
        mouth = _box(dark, 3, 97)
    if mouth is None:
        x, z = px(0.0, m["mouth"][2])
        w = 0.18 * hw / size * RES
        mouth = (x - w, z - w * 0.3, x + w, z + w * 0.3)

    data = {"eyes": 1.0 if eyes else 0.0}
    if eyes:
        lids = []
        for b in eyes.values():
            above = on & (rows > b[1] - (b[3] - b[1]) * 0.9) & (rows < b[1] - 1) & (cols > b[0]) & (cols < b[2])
            if above.sum() > 4:
                lids.append(np.median(rgb[above], 0))
        lid = np.median(lids, 0) if lids else skin
        # a lid a touch darker than the brow skin reads as a lid, not a hole
        data["lid"] = [float(c) for c in lid * 0.94]
    data["skin"] = [float(c) for c in skin]
    data["lash"] = [0.07, 0.05, 0.05]
    data["inner"] = [0.36, 0.09, 0.1]
    data["mouth"] = 1.0

    # the control map: the features' coordinates scattered onto the texture from a close front view
    feats = []
    for side, kind in (("l", 0.25), ("r", 0.5)):
        if side in eyes:
            x0, y0, x1, y1 = eyes[side]
            feats.append(((x0 + x1) / 2, (y0 + y1) / 2, max((x1 - x0) / 2, 1.5), max((y1 - y0) / 2, 1.5), kind))
    x0, y0, x1, y1 = mouth
    hx = max((x1 - x0) / 2, 1.5)
    feats.append(((x0 + x1) / 2, (y0 + y1) / 2, hx, max((y1 - y0) / 2, 0.32 * hx), 1.0))
    # the close view: the features' box, padded, at four times the density
    fx0 = min(f[0] - 1.6 * f[2] for f in feats); fx1 = max(f[0] + 1.6 * f[2] for f in feats)
    fy0 = min(f[1] - 1.6 * f[3] for f in feats); fy1 = max(f[1] + 1.6 * f[3] for f in feats)
    span = max(fx1 - fx0, fy1 - fy0)
    cx_px, cy_px = (fx0 + fx1) / 2, (fy0 + fy1) / 2
    close_size = span / RES * size
    close_centre = (-(cx_px / RES - 0.5) * size, 0.0, zc + (0.5 - cy_px / RES) * size)
    uvc = _render(obj, _emission("face_uv2", None), os.path.join(out_dir, name + "_uv_close.exr"), close_centre, close_size, True)
    # each close pixel back in the first view's pixels
    k = span / RES
    gx = fx0 + (cols + 0.5) * k + (cx_px - span / 2 - fx0)
    gy = fy0 + (rows + 0.5) * k + (cy_px - span / 2 - fy0)
    N = 512
    acc = np.zeros((N, N, 4), np.float64)
    cnt = np.zeros((N, N), np.float64)
    ok = uvc[..., 3] > 0.5
    for fcx, fcy, ax, ay, kind in feats:
        qx = (gx - fcx) / ax
        qy = -(gy - fcy) / ay
        inside = ok & (np.abs(qx) < 1.5) & (np.abs(qy) < 1.5) & (qx * qx + qy * qy < 2.1)
        u = uvc[..., 0][inside]
        v = uvc[..., 1][inside]
        tx = np.clip((u % 1.0) * N, 0, N - 1).astype(int)
        ty = np.clip((1.0 - v % 1.0) * N, 0, N - 1).astype(int)       # glTF's v runs down the texture
        vals = np.stack([(qx[inside] + 1.5) / 3.0, (qy[inside] + 1.5) / 3.0, np.ones(inside.sum()), np.full(inside.sum(), kind)], -1)
        np.add.at(acc, (ty, tx), vals)
        np.add.at(cnt, (ty, tx), 1)
    got = cnt > 0
    fmap = np.zeros((N, N, 4), np.float64)
    fmap[got] = acc[got] / cnt[got][:, None]
    # close the pinholes where no pixel landed: the average of the filled neighbours, a few times
    for _ in range(3):
        empty = ~got
        nb = np.zeros_like(fmap)
        nc = np.zeros((N, N))
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            sh = np.roll(np.roll(fmap, dy, 0), dx, 1)
            sg = np.roll(np.roll(got, dy, 0), dx, 1)
            nb += sh * sg[..., None]
            nc += sg
        fill = empty & (nc >= 2)
        fmap[fill] = nb[fill] / nc[fill][:, None]
        got = got | fill
    data["map"] = fmap
    # what was found, drawn on the face
    dbg = (np.clip(rgb, 0, 1) * 255).astype(np.uint8).copy()
    for b, colour in [(eyes.get("l"), (0, 255, 0)), (eyes.get("r"), (0, 255, 255)), (mouth, (255, 0, 255))]:
        if b is None:
            continue
        x0, y0, x1, y1 = [int(v) for v in b]
        dbg[max(0, y0):y1 + 1, [max(0, x0), min(RES - 1, x1)]] = colour
        dbg[[max(0, y0), min(RES - 1, y1)], max(0, x0):x1 + 1] = colour
    img = bpy.data.images.new(name + "_face_debug", RES, RES, alpha=False)
    flat = np.concatenate([dbg[::-1].astype(np.float32) / 255.0, np.ones((RES, RES, 1), np.float32)], -1)
    img.pixels.foreach_set(flat.ravel())
    img.filepath_raw = os.path.join(out_dir, name + "_found.png")
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return data
