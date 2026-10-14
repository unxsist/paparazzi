"""Fast face iteration: build only a character's head (skin, eyes, brows, lashes, teeth, hair and
eyewear), mesh the head at its game budget, and render close-ups (three-quarter and front) in
golden-hour portrait light. About a minute per character instead of a full rebuild.

Usage (headless, from the repo root):
    blender --background --threads 2 --python blender/head_preview.py -- \
        --only celeb_kiki,rival_vic --out build/heads [--samples 24] [--no-wear] [--size 640x640] \
        [--yaws 28,0] [--frame 1.35] [--set nasolabial=0,mouth_curve=0.1]
Writes <out>/<name>.png (three-quarter and front side by side) and <out>/heads.png (all of them).
"""
import argparse
import math
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402

from flashchars2 import cast as CAST  # noqa: E402
from flashchars2 import character as CH  # noqa: E402
from flashchars2 import meshops as MO  # noqa: E402
from flashchars2 import preview as PV  # noqa: E402
from flashchars2 import shots  # noqa: E402
from flashchars2 import bake as BK  # noqa: E402
from flashchars2 import util as U  # noqa: E402


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="celeb_kiki,celeb_dirk,rival_vic")
    ap.add_argument("--out", default="build/heads")
    ap.add_argument("--samples", type=int, default=24)
    ap.add_argument("--size", default="640x640")
    ap.add_argument("--no-wear", action="store_true")
    ap.add_argument("--no-hair", action="store_true")
    ap.add_argument("--yaws", default="28,0")
    ap.add_argument("--frame", type=float, default=1.35, help="frame height in head heights")
    ap.add_argument("--set", default="", help="face parameter overrides, e.g. nasolabial=0,mouth_curve=0.1")
    return ap.parse_args(argv)


def head_only(spec, wear=True, hair=True, log=print):
    built = CH.prepare(spec, log)
    Hh = built.head
    budgets = dict(built.budgets)
    # the head component alone, cut under the chin like the game mesh
    hlo = np.min([n.lo for n, k in Hh.parts], axis=0) - 0.01
    hhi = np.max([n.hi for n, k in Hh.parts], axis=0) + 0.01
    hlo[2] = Hh.lm["chin"][2] - 0.14 * Hh.hh
    head = MO.from_sdf(spec.name + "_headcomp", built.skin_node, hlo, hhi, built.vox[1], int(budgets["head"] * 0.9), log=log)
    CH._keep_largest(head)
    CH._classify_head(head, Hh, spec, built.skin_node)
    built.main = head
    objs = [head]
    for o, _ in CH.face_parts(built, log):
        objs.append(o)
    if hair and spec.hair is not None:
        for o, _ in spec.hair.build(built):
            objs.append(o)
    if wear:
        for w in spec.wear:
            if type(w).__name__ in ("Sunglasses", "Earrings", "Earpiece"):
                for item in w.build(built):
                    objs.append(item[0])
    for o in objs:
        MO.apply_normals(o)
    ao = BK.bake_ao(objs, samples=16)
    for o in objs:
        grime, alpha = None, None
        if o is head:
            V = U.mesh_verts(o)
            grime, alpha = CH.skin_tints(built, V, np.ones(len(V), bool), np.full(len(V), 0.03, np.float32))
            log("  tints: B max %.2f, %d verts over 0.3, %d blush" % (grime.max(), int((grime > 0.3).sum()), int((alpha < 0.5).sum())))
        BK.write_colours(o, ao[o.name], grime, alpha=alpha)
    return built, objs


def main():
    args = parse_args()
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    w, h = (int(v) for v in args.size.split("x"))
    yaws = [float(v) for v in args.yaws.split(",")]
    sheets = []
    for name in [n for n in args.only.split(",") if n]:
        t0 = time.time()
        U.reset_scene()
        spec = CAST.get(name)
        for kv in [p for p in args.set.split(",") if p]:
            k, v = kv.split("=")
            setattr(spec.face, k, type(getattr(spec.face, k))(float(v)))
        built, objs = head_only(spec, wear=not args.no_wear, hair=not args.no_hair)
        print("HEAD %s built in %.1fs" % (name, time.time() - t0), flush=True)
        PV.upgrade_materials()
        tris = sum(U.tri_count(o) for o in objs)
        paths = []
        for yaw in yaws:
            shots.portrait_scene(built, args.samples, size=(w, h), lens=135.0, yaw=yaw, frame_h=args.frame, fstop=None)
            bpy.context.scene.render.threads = 4
            p = os.path.join(out, "_%s_%d.png" % (name, int(yaw)))
            PV.render(bpy.context.scene, p)
            paths.append(p)
        sheet = os.path.join(out, name + ".png")
        subprocess.run(["magick"] + paths + ["+append", sheet], check=True)
        for p in paths:
            os.remove(p)
        sheets.append(sheet)
        print("HEAD %s: %d tris, %.1fs -> %s" % (name, tris, time.time() - t0, sheet), flush=True)
    if len(sheets) > 1:
        subprocess.run(["magick"] + sheets + ["-append", os.path.join(out, "heads.png")], check=True)


main()
