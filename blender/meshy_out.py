"""Where a Meshy model goes: godot/assets/models/<name>.gltf with its textures beside it as their own
files (one copy each; a .glb embedded them and Godot extracted a second copy of every one next to it,
so each reconversion put twice the textures into git). The old .glb, its import and the copies
Godot extracted from it (<name>_<name>_*) are removed."""
import glob
import os


def path(out_dir, name):
    for old in [os.path.join(out_dir, name + ".glb"), os.path.join(out_dir, name + ".glb.import")] + \
            glob.glob(os.path.join(out_dir, "%s_%s_*" % (name, name))):
        if os.path.exists(old):
            os.remove(old)
    return os.path.join(out_dir, name + ".gltf")


def size_kb(gltf):
    """The model and the files it references."""
    import json
    d = os.path.dirname(gltf)
    js = json.load(open(gltf))
    files = [gltf] + [os.path.join(d, b["uri"]) for b in js.get("buffers", []) if "uri" in b] + \
            [os.path.join(d, i["uri"]) for i in js.get("images", []) if "uri" in i]
    return sum(os.path.getsize(f) for f in files if os.path.exists(f)) // 1024


IMPORT = """[remap]

importer="texture"
type="CompressedTexture2D"

[params]

compress/mode=2
compress/high_quality={hq}
compress/lossy_quality=0.7
compress/hdr_compression=1
compress/normal_map={nm}
compress/channel_pack=0
mipmaps/generate=true
mipmaps/limit=-1
roughness/mode=0
roughness/src_normal=""
process/fix_alpha_border=true
process/premult_alpha=false
process/normal_map_invert_y=false
process/hdr_as_srgb=false
process/hdr_clamp_exposure=false
process/size_limit=0
detect_3d/compress_to=0
"""


def texture_imports(gltf):
    """Godot's import settings for the model's textures, written before Godot sees them: VRAM
    compressed with mipmaps (BC7 for colour, BC5 for the normal map). Godot's defaults for a loose
    image are lossless and without mipmaps: they shimmered at a distance and full-size lossless
    textures for every Meshy model would take over a gigabyte of the GPU's memory."""
    import json
    d = os.path.dirname(gltf)
    js = json.load(open(gltf))
    normals = {t["source"] for m in js.get("materials", []) for t in [js["textures"][m["normalTexture"]["index"]]] if "normalTexture" in m}
    for i, im in enumerate(js.get("images", [])):
        if "uri" in im:
            f = os.path.join(d, im["uri"])
            if f.endswith(".png"):
                squeeze(f)
            write_import(f, normal=i in normals)


def squeeze(png):
    """The PNG recompressed losslessly (zlib 9, adaptive filters: about a fifth smaller, the same
    pixels), when ImageMagick is there."""
    import shutil
    import subprocess
    if not shutil.which("magick"):
        return
    tmp = png + ".tmp.png"
    subprocess.run(["magick", png, "-define", "png:compression-level=9", "-define", "png:compression-filter=5",
                    "-define", "png:compression-strategy=1", tmp], check=True)
    if os.path.getsize(tmp) < os.path.getsize(png):
        os.replace(tmp, png)
    else:
        os.remove(tmp)


def write_import(image_path, normal=False):
    with open(image_path + ".import", "w") as f:
        f.write(IMPORT.format(hq="false" if normal else "true", nm=1 if normal else 0))
