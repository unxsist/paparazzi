"""Generate the Flash! v2 environment kit: tiling textures and one .glb per asset.

Usage (headless, from the repo root; scripts/gen-environment2.sh wraps this):
    blender --background --threads 2 --python blender/build_environment2.py -- \
        --out godot/assets/models --textures-dir godot/assets/textures \
        [--only name1,name2] [--preview] [--samples 32] [--previews-dir blender/previews/v2]

--only takes asset names plus the pseudo names ``textures`` (the tiling textures), ``decals`` (the decal PNGs in
godot/assets/decals) and ``blvd_block``
(the assembled 48 m boulevard renders; it builds whatever kit pieces it needs). Without --only
everything is built; with --preview every asset gets a Cycles CPU preview and the block is rendered.
Prints a table (asset, tris, budget, bounds).
"""

import argparse
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import flashkit2  # noqa: E402
from flashkit2 import core as C  # noqa: E402
from flashkit2 import preview as P  # noqa: E402
from flashkit2 import textures as T  # noqa: E402
from flashkit2 import vcol  # noqa: E402

BUDGET = {"street": 25000, "building": 80000, "prop": 8000, "vehicle": 30000, "backdrop": 60000}
CACHE = os.path.join(HERE, "..", "build", "tmp", "fk2cache")
STATE = {}


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=os.path.join(HERE, "..", "godot", "assets", "models"))
    ap.add_argument("--textures-dir", default=os.path.join(HERE, "..", "godot", "assets", "textures"))
    ap.add_argument("--decals-dir", default=os.path.join(HERE, "..", "godot", "assets", "decals"))
    ap.add_argument("--only", default="")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--previews-dir", default=os.path.join(HERE, "previews", "v2"))
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--no-export", action="store_true", help="build and preview without writing .glb files")
    ap.add_argument("--block-from-glb", action="store_true",
                    help="only re-render the blvd_block views from the exported .glb files (fast, no rebuild)")
    ap.add_argument("--look", default="", help="AgX look for the block renders, e.g. 'AgX - Punchy'")
    return ap.parse_args(argv)


def bake_settings(kind, meta):
    s = dict(ground_z=0.0, proxies=(), ao_dist=1.0, samples=48, ground=True, drip=True, base_height=0.9)
    if kind == "building":
        s.update(ao_dist=1.6, samples=40)
    elif kind == "prop":
        s.update(ao_dist=0.5, base_height=0.35)
    elif kind == "vehicle":
        s.update(ao_dist=0.6, drip=False, base_height=0.25)
    elif kind == "street":
        s.update(drip=False, base_height=0.1)
    elif kind == "backdrop":
        s.update(ao_dist=20.0, samples=16, drip=False, ground=False, base_height=0.1)
    s.update(meta.get("bake", {}))
    return s


def build_asset(name, fn, kind, keep_col):
    col = C.new_collection(name, keep_col)
    b = C.Builder(name)
    fn(b)
    meta = dict(b.meta)
    root = C.Builder.build(b, col)
    s = bake_settings(kind, meta)
    if STATE.get("rig") is not None:
        C.set_excluded(STATE["rig"], True)
    vcol.bake_masks(root, ground_z=s["ground_z"], proxies=s["proxies"], ao_dist=s["ao_dist"], samples=s["samples"],
                    ground=s["ground"], drip=s["drip"], base_height=s["base_height"],
                    seed=(sum(map(ord, name)) % 997) * 0.01)
    if STATE.get("rig") is not None:
        C.set_excluded(STATE["rig"], False)
    return root, col, meta


def _instance(src_root, col, loc, rz):
    mapping = {}
    for src in C.hierarchy(src_root):
        dup = src.copy()
        col.objects.link(dup)
        mapping[src] = dup
    for src, dup in mapping.items():
        if src.parent in mapping:
            dup.parent = mapping[src.parent]
            dup.matrix_parent_inverse = src.matrix_parent_inverse.copy()
    mapping[src_root].location = loc
    mapping[src_root].rotation_euler = (0, 0, rz)
    return list(mapping.values())


def preview_asset(scene, root, kind, path, samples, meta, built=None):
    verts, tris, (lo, hi) = C.mesh_stats(root)
    context = []
    if kind == "building" and built and "blvd_sidewalk_stars_16m" in built:
        # judge facades in context: the sidewalk (with stars) in front of the building line
        tmp = C.new_collection("_pv_context")
        W = hi.x - lo.x
        n = max(1, int(math.ceil((W + 4) / 16.0)))
        for i in range(n):
            x = (i - (n - 1) / 2) * 16.0
            context += _instance(built["blvd_sidewalk_stars_16m"][0], tmp, (x, 9.0, 0.0), math.pi)
        context.append(tmp)
    cam = P.camera(scene)
    view = meta.get("view")
    if view:
        P.look_at(cam, view["eye"], view["target"], lens=view.get("lens", 35))
    elif kind == "street":
        P.frame_box(cam, lo, hi, pitch_deg=52, yaw_deg=70 if hi.y - lo.y > 10 else 20, fill=1.05, lens=35)
    elif kind == "building":
        P.frame_box(cam, lo, hi, pitch_deg=34, yaw_deg=32, fill=0.95, lens=40)
    elif kind == "vehicle":
        P.frame_box(cam, lo, hi, pitch_deg=24, yaw_deg=38, fill=0.9, lens=50)
    else:
        P.frame_box(cam, lo, hi, pitch_deg=22, yaw_deg=32, fill=0.88, lens=50)
    P.render(scene, path, samples=samples)
    views = list(meta.get("views", []))
    if kind == "building":
        W = hi.x - lo.x
        views.append(dict(eye=(W * 0.15, -6.0, hi.z + 26.0), target=(0.0, 0.5, hi.z * 0.6), lens=30, suffix="roof"))
        views.append(dict(eye=(W * 0.42, 15.5, 1.7), target=(-W * 0.05, 6.0, hi.z * 0.42), lens=22, suffix="street"))
    for i, v in enumerate(views):
        P.look_at(cam, v["eye"], v["target"], lens=v.get("lens", 35))
        P.render(scene, path.replace(".png", "_" + v.get("suffix", f"view{i}") + ".png"), samples=samples)
    if context:
        tmp = context.pop()
        for o in context:
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(tmp)


def main():
    args = parse_args()
    out_dir = os.path.abspath(args.out)
    tex_dir = os.path.abspath(args.textures_dir)
    prev_dir = os.path.abspath(args.previews_dir)
    cache = os.path.abspath(CACHE)
    os.makedirs(cache, exist_ok=True)
    reg = flashkit2.registry()
    wanted = [n for n in args.only.split(",") if n] if args.only else ["textures", "decals"] + list(reg) + ["blvd_block"]
    unknown = [n for n in wanted if n not in reg and n not in ("textures", "decals", "blvd_block")]
    if unknown:
        print("ERROR unknown asset(s):", ", ".join(unknown))
        print("known:", ", ".join(["textures", "blvd_block"] + list(reg)))
        sys.exit(2)
    t_start = time.time()
    scene = C.reset_scene()
    if args.block_from_glb:
        from flashkit2 import block
        P.set_texture_dirs(tex_dir, cache)
        block.render_block_from_glb(scene, out_dir, prev_dir, args.samples, look=args.look or "AgX - Punchy")
        print(f"  blvd_block renders from glb in {time.time() - t_start:.1f}s", flush=True)
        return
    if "textures" in wanted or not os.path.exists(os.path.join(tex_dir, "asphalt_albedo.png")):
        T.build_all(tex_dir, cache)
    elif not os.path.exists(os.path.join(cache, "asphalt_height.png")):
        T.build_all(tex_dir, cache)
    P.set_texture_dirs(tex_dir, cache)
    if "decals" in wanted:
        from flashkit2 import decals
        decals.build_all(os.path.abspath(args.decals_dir))
    keep = C.new_collection("_kit")
    rig = C.new_collection("_preview_rig")
    STATE["rig"] = rig
    if args.preview:
        P.setup_golden_hour(scene, sun_elev=14.0, sun_az=118.0)
        P.preview_ground(rig, z=-0.002)
    rows, warnings = [], []
    built = {}
    for name in [n for n in wanted if n in reg]:
        fn, kind = reg[name]
        t0 = time.time()
        root, col, meta = build_asset(name, fn, kind, keep)
        verts, tris, (lo, hi) = C.mesh_stats(root)
        size = 0
        if not args.no_export:
            path = C.export_glb(root, out_dir)
            size = os.path.getsize(path)
        budget = BUDGET[kind]
        if tris > budget:
            warnings.append(f"{name}: {tris} tris exceeds the {kind} budget {budget}")
        if lo.z < -0.06 or lo.z > 0.02:
            warnings.append(f"{name}: lowest point z={lo.z:.3f} (origin not on the ground?)")
        P.apply_preview_materials(root)
        if args.preview:
            g = bpy.data.objects.get("_pv_ground")
            if g is not None:
                g.location.z = -0.06 if kind == "street" else 0.0
            for other in built.values():
                C.set_excluded(other[1], True)
            preview_asset(scene, root, kind, os.path.join(prev_dir, name + ".png"), args.samples, meta, built)
        C.set_excluded(col, True)
        built[name] = (root, col)
        rows.append((name, kind, verts, tris, budget, lo, hi, size, time.time() - t0))
        print(f"  built {name}: {tris} tris in {time.time() - t0:.1f}s", flush=True)

    if "blvd_block" in wanted and args.preview:
        from flashkit2 import block
        t0 = time.time()
        g = bpy.data.objects.get("_pv_ground")
        if g is not None:
            g.location.z = -0.07
        block.render_block(scene, reg, built, keep, prev_dir, args.samples, build_asset, look=args.look or None)
        print(f"  blvd_block renders in {time.time() - t0:.1f}s", flush=True)

    print()
    print("%-26s %-8s %7s %7s %7s  %-44s %7s" % ("asset", "kind", "verts", "tris", "budget", "bounds (m)", "kB"))
    print("-" * 112)
    for name, kind, verts, tris, budget, lo, hi, size, dt in rows:
        b = "[%6.2f %6.2f %5.2f]..[%6.2f %6.2f %5.2f]" % (lo.x, lo.y, lo.z, hi.x, hi.y, hi.z)
        print("%-26s %-8s %7d %7d %7d  %-44s %7.1f" % (name, kind, verts, tris, budget, b, size / 1024))
    print("-" * 112)
    print(f"{len(rows)} assets -> {out_dir}  ({time.time() - t_start:.1f}s total)")
    for w in warnings:
        print("WARNING", w)


if __name__ == "__main__":
    main()
