"""The Meshy models' textures, prepared for the game without losing quality.

Meshy bakes each model into tightly packed atlases: hundreds of small pieces with a few texels of
padding and black (unused) space between them. The first conversions halved them and saved them as
JPEG to keep the files small; on these atlases that blended neighbouring pieces into each other and
JPEG garbled the normal map's directions, so every seam showed as a streak and the low-poly facets
the normal map is there to hide came back as crinkles. Now:

  - full resolution, as Meshy made them;
  - every texel no triangle uses takes the colour of the nearest used one (the triangles are drawn
    into a mask in texture space), so the game's mipmaps never blend black or a far piece into a
    seam at a distance;
  - the normal map lossless (PNG), the colour map JPEG at quality 95 (pieces padded, so its chroma
    blocks stay inside one piece's colour), the vehicles' roughness-metal map PNG.

Needs scipy in Blender's Python (python3.11 -m pip install scipy).
"""
import os

import bpy
import numpy as np
from scipy import ndimage


def used_mask(me, w, h, grow=2):
    """The texels the mesh's triangles cover (grown a little), row 0 at the bottom (Blender's pixels)."""
    uv = me.uv_layers.active.data
    n = len(me.loops)
    co = np.zeros(n * 2, np.float32)
    uv.foreach_get("uv", co)
    co = co.reshape(-1, 2)
    mask = np.zeros((h, w), bool)
    for f in me.polygons:
        li = list(f.loop_indices)
        pts = co[li] * np.array([w, h])
        for k in range(1, len(li) - 1):
            a, b, c = pts[0], pts[k], pts[k + 1]
            x0, y0 = np.floor(np.minimum(np.minimum(a, b), c)).astype(int)
            x1, y1 = np.ceil(np.maximum(np.maximum(a, b), c)).astype(int)
            x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, w - 1), min(y1, h - 1)
            if x1 < x0 or y1 < y0:
                continue
            d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(d) < 1e-9:
                mask[y0:y1 + 1, x0:x1 + 1] = True
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            w1 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / d
            w2 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / d
            mask[y0:y1 + 1, x0:x1 + 1] |= (w1 >= -0.02) & (w2 >= -0.02) & (w1 + w2 <= 1.02)
    if grow:
        mask = ndimage.binary_dilation(mask, iterations=grow)
    return mask


def fill(px, mask):
    """Every texel outside the mask takes the nearest texel inside it."""
    if mask.all() or not mask.any():
        return px
    idx = ndimage.distance_transform_edt(~mask, return_distances=False, return_indices=True)
    return px[idx[0], idx[1]]


def prepare(obj, name, out_dir, material_name):
    """The object's material renamed for the game and its textures made full-size, padded and
    saved (base JPEG 95, normal and roughness-metal PNG), loaded back into the material so the
    glTF export (images "AUTO") keeps each one's format."""
    os.makedirs(out_dir, exist_ok=True)
    mat = obj.material_slots[0].material
    mat.name = material_name
    masks = {}
    for node in [n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image is not None]:
        img = node.image
        _ = img.pixels[0]                                  # a packed image reports 0 x 0 until read
        w, h = img.size
        links = [l.to_node.type for l in node.outputs["Color"].links]
        kind = "base" if img.colorspace_settings.name == "sRGB" else "normal" if "NORMAL_MAP" in links else "orm"
        if (w, h) not in masks:
            masks[(w, h)] = used_mask(obj.data, w, h)
        px = np.array(img.pixels[:], np.float32).reshape(h, w, 4)
        px = fill(px, masks[(w, h)])
        px[..., 3] = 1.0
        ext, fmt = ("jpg", "JPEG") if kind == "base" else ("png", "PNG")
        path = os.path.join(out_dir, "%s_%s.%s" % (name, kind, ext))
        tmp = bpy.data.images.new("%s_%s_tmp" % (name, kind), w, h, alpha=False)
        tmp.colorspace_settings.name = img.colorspace_settings.name
        tmp.pixels.foreach_set(px.ravel())
        tmp.filepath_raw = path
        tmp.file_format = fmt
        bpy.context.scene.render.image_settings.quality = 95
        tmp.save(quality=95) if fmt == "JPEG" else tmp.save()
        bpy.data.images.remove(tmp)
        loaded = bpy.data.images.load(path, check_existing=False)
        loaded.colorspace_settings.name = "sRGB" if kind == "base" else "Non-Color"
        loaded.name = "%s_%s" % (name, kind)
        node.image = loaded
    return mat
