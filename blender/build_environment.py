"""Generate the Flash! "Boulevard" environment kit as one .glb per asset.

Usage (headless, from the repo root):
    blender --background --python blender/build_environment.py -- \
        --out godot/assets/models [--only name1,name2] [--preview] [--samples 32]

Prints a table (name, verts, tris, bounds in m).  With --preview also renders a
1024x768 PNG per asset and a combined "kit" street-block preview into
blender/previews/ using Cycles on the CPU.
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

import flashkit  # noqa: E402
from flashkit import common as C  # noqa: E402
from flashkit import kit  # noqa: E402

TRI_BUDGET_DEFAULT = 6000
TRI_BUDGET_PROPS = 1500


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=os.path.join(HERE, "..", "godot", "assets", "models"))
    ap.add_argument("--only", default="", help="comma separated asset names (add 'kit' for the block preview)")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--previews-dir", default=os.path.join(HERE, "previews"))
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--no-kit", action="store_true", help="skip the combined kit preview")
    return ap.parse_args(argv)


def fmt_bounds(lo, hi):
    return "[%6.2f %6.2f %6.2f] .. [%6.2f %6.2f %6.2f]" % (lo.x, lo.y, lo.z, hi.x, hi.y, hi.z)


def main():
    args = parse_args()
    out_dir = os.path.abspath(args.out)
    prev_dir = os.path.abspath(args.previews_dir)
    registry = flashkit.registry()
    wanted = [n for n in args.only.split(",") if n] if args.only else list(registry)
    do_kit = args.preview and not args.no_kit and (not args.only or "kit" in wanted)
    wanted = [n for n in wanted if n != "kit"]
    unknown = [n for n in wanted if n not in registry]
    if unknown:
        print("ERROR unknown asset(s):", ", ".join(unknown))
        print("known:", ", ".join(registry))
        sys.exit(2)

    scene = C.reset_scene()
    rig = cam = None
    if args.preview:
        rig, cam = C.setup_preview_lighting(scene)

    rows = []
    warnings = []
    t_start = time.time()
    for name in wanted:
        t0 = time.time()
        col = C.new_collection(name)
        builder = C.AssetBuilder(name)
        registry[name](builder)
        root = builder.build(col)
        verts, tris, (lo, hi) = C.mesh_stats(root)
        path = C.export_glb(root, out_dir)
        budget = TRI_BUDGET_PROPS if name in flashkit.props.GENERATORS else TRI_BUDGET_DEFAULT
        if tris > budget:
            warnings.append(f"{name}: {tris} tris exceeds budget {budget}")
        if abs(lo.z) > 0.08 and not name.startswith("road"):
            warnings.append(f"{name}: lowest point z={lo.z:.3f}, origin not on the ground?")
        mean = None
        if args.preview:
            C.frame_camera(cam, lo, hi)
            png = os.path.join(prev_dir, name + ".png")
            mean, std = C.render_to(png, samples=args.samples)
            if mean < 0.05 or std < 0.01:
                warnings.append(f"{name}: preview looks black/blank (mean={mean:.3f} std={std:.3f})")
        rows.append((name, verts, tris, lo, hi, mean, time.time() - t0, os.path.getsize(path)))
        C.remove_collection(col)
        print(f"  built {name}: {tris} tris in {time.time() - t0:.1f}s")

    if do_kit:
        t0 = time.time()
        col = C.new_collection("kit")
        lo, hi = kit.assemble(col, registry)
        C.frame_camera(cam, lo, hi, pitch_deg=50, yaw_deg=24, fill=0.95)
        png = os.path.join(prev_dir, "kit.png")
        mean, std = C.render_to(png, samples=args.samples, size=(1600, 1000))
        if mean < 0.05 or std < 0.01:
            warnings.append(f"kit: preview looks black/blank (mean={mean:.3f})")
        print(f"  kit preview rendered in {time.time() - t0:.1f}s -> {png}")
        C.remove_collection(col)

    print()
    print("%-26s %7s %7s  %-47s %6s %7s" % ("asset", "verts", "tris", "bounds (m, Blender Z-up)", "kB", "render"))
    print("-" * 104)
    for name, verts, tris, lo, hi, mean, dt, size in rows:
        rr = "" if mean is None else "%.2f" % mean
        print("%-26s %7d %7d  %-47s %6.1f %7s" % (name, verts, tris, fmt_bounds(lo, hi), size / 1024, rr))
    print("-" * 104)
    print(f"{len(rows)} assets -> {out_dir}  ({time.time() - t_start:.1f}s total)")
    if args.preview:
        print(f"previews -> {prev_dir}")
    for w in warnings:
        print("WARNING", w)


if __name__ == "__main__":
    main()
