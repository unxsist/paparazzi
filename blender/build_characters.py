"""Generate the Flash! cast (rigged + animated), the BMX bike and the DSLR
prop as one .glb each.

Usage (headless, from the repo root):
    blender --background --python blender/build_characters.py -- \
        --out godot/assets/models [--only lou,bodyguard] [--preview] [--samples 32]

Prints a table (name, verts, tris, bones, animations with lengths), validates
every .glb by re-importing it, and with --preview renders a 1024x768 PNG per
character (walk pose) plus a line-up of the cast into blender/previews/.
"""
import argparse
import json
import math
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from flashchars import anims, bike, body, characters, preview, props, rig  # noqa: E402
from flashchars import common as C  # noqa: E402

PROP_ASSETS = ["bmx_bike", "camera_dslr"]
WALK_PREVIEW_FRAME = 8


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=os.path.join(HERE, "..", "godot", "assets", "models"))
    ap.add_argument("--only", default="", help="comma separated asset names")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--previews-dir", default=os.path.join(HERE, "previews"))
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--no-validate", action="store_true")
    ap.add_argument("--lineup-only", action="store_true",
                    help="only re-render the line-up preview from the existing .glb files")
    return ap.parse_args(argv)


# --------------------------------------------------------------------------
def build_character_in_scene(p):
    L = body.compute_layout(p)
    arm = rig.build_armature(p.name, L)
    mesh = body.build_body(p, L, arm)
    actions = anims.build_all(arm, L)
    anims.orient_camera_hold_from_aim(arm, L, actions)
    return arm, mesh, actions


def build_character(p, out_dir):
    C.reset_scene()
    arm, mesh, actions = build_character_in_scene(p)
    verts, tris = C.mesh_stats(mesh)
    path = os.path.join(out_dir, p.name + ".glb")
    C.export_glb(arm, path, animations=True)
    info = dict(name=p.name, verts=verts, tris=tris, bones=len(arm.data.bones),
                anims=[(n, f / anims.FPS) for n, (a, f) in actions.items()], path=path)
    return arm, mesh, actions, info


def build_prop(name, out_dir):
    C.reset_scene()
    if name == "bmx_bike":
        root = bike.build_bike(name)
    else:
        root = props.build_camera_dslr(name)
    verts = tris = 0
    for o in C.hierarchy(root):
        if o.type == "MESH":
            v, t = C.mesh_stats(o)
            verts += v
            tris += t
    path = os.path.join(out_dir, name + ".glb")
    C.export_glb(root, path, animations=False)
    return root, dict(name=name, verts=verts, tris=tris, bones=0, anims=[], path=path)


# --------------------------------------------------------------------------
def pose_for_preview(arm, actions, frame=WALK_PREVIEW_FRAME, anim="walk"):
    act, frames = actions[anim]
    arm.animation_data.action = act
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()


def render_character_preview(arm, mesh, actions, path, samples):
    scene = bpy.context.scene
    pose_for_preview(arm, actions)
    preview.setup_render(scene, samples=samples)
    preview.setup_environment(scene)
    lo, hi = preview.world_bounds([mesh])
    preview.place_camera(scene, lo, hi, elevation=55.0, azimuth=30.0, fill=0.85, lens=85.0, depth_margin=0.3)
    mean = preview.render_checked(scene, path)
    return mean


def render_prop_preview(root, path, samples, elevation=40.0, azimuth=35.0):
    scene = bpy.context.scene
    meshes = [o for o in C.hierarchy(root) if o.type == "MESH"]
    if root.name == "bmx_bike":
        # put Lou on the bike in the ride pose: checks seat / grips / pedals
        arm, mesh, actions = build_character_in_scene(characters.BY_NAME["lou"])
        pose_for_preview(arm, actions, frame=8, anim="ride")
        meshes.append(mesh)
        elevation, azimuth = 30.0, 60.0
    preview.setup_render(scene, samples=samples)
    preview.setup_environment(scene)
    lo, hi = preview.world_bounds(meshes)
    preview.place_camera(scene, lo, hi, elevation=elevation, azimuth=azimuth, fill=0.9, depth_margin=0.3)
    mean = preview.render_checked(scene, path)
    if root.name == "bmx_bike":
        preview.place_camera(scene, lo, hi, elevation=5.0, azimuth=90.0, fill=0.95, name="cam_side", depth_margin=0.3)
        preview.render_checked(scene, path.replace(".png", "_side.png"))
    return mean


# --------------------------------------------------------------------------
def import_glb(path):
    before = set(bpy.data.objects)
    before_actions = set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=path)
    objs = [o for o in bpy.data.objects if o not in before]
    acts = [a for a in bpy.data.actions if a not in before_actions]
    return objs, acts


def glb_json(path):
    """The JSON chunk of a .glb (what Godot's importer reads)."""
    with open(path, "rb") as f:
        data = f.read()
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        raise ValueError("%s is not a glb" % path)
    chunk_len, chunk_type = struct.unpack_from("<I4s", data, 12)
    return json.loads(data[20:20 + chunk_len])


def validate_glb(info):
    """Re-import the glb into a fresh scene and report bones / animations;
    cross-check the names in the raw glb JSON."""
    js = glb_json(info["path"])
    js_anims = {}
    for a in js.get("animations", []):
        tmax = max(js["accessors"][smp["input"]]["max"][0] for smp in a["samplers"])
        js_anims[a.get("name")] = round(tmax, 3)
    js_nodes = [n.get("name") for n in js.get("nodes", [])]
    C.reset_scene()
    objs, acts = import_glb(info["path"])
    objs = [o for o in objs if not any(c.name == "glTF_not_exported" for c in o.users_collection)]
    arms = [o for o in objs if o.type == "ARMATURE"]
    meshes = [o for o in objs if o.type == "MESH"]
    roots = [o for o in objs if o.parent is None]
    report = dict(name=info["name"], roots=[o.name for o in roots], ok=True, problems=[],
                  glb_anims=js_anims, glb_nodes=js_nodes)
    if info["name"] not in [o.name for o in roots]:
        report["problems"].append("root object not named %s (roots: %s)" % (info["name"], report["roots"]))
    for n, secs in info["anims"]:
        if n not in js_anims:
            report["problems"].append("glb JSON has no animation named %s" % n)
        elif abs(js_anims[n] - secs) > 0.05:
            report["problems"].append("glb animation %s is %.2fs, expected %.2fs" % (n, js_anims[n], secs))
    if info["bones"]:
        for b in rig.ALL_BONES:
            if b not in js_nodes:
                report["problems"].append("glb JSON has no node %s" % b)
    if info["bones"]:
        if not arms:
            report["problems"].append("no armature")
        else:
            names = [b.name for b in arms[0].data.bones]
            report["bones"] = names
            missing = [b for b in rig.ALL_BONES if b not in names]
            if missing:
                report["problems"].append("missing bones %s" % missing)
            skinned = [m for m in meshes if any(mod.type == "ARMATURE" for mod in m.modifiers)]
            if not skinned:
                report["problems"].append("mesh is not skinned")
        fps = bpy.context.scene.render.fps
        found = {}
        for a in acts:
            base = a.name.split(".")[0]
            f0, f1 = a.frame_range
            found[base] = round((f1 - f0) / fps, 3)
        report["anims"] = found
        for n, secs in info["anims"]:
            if n not in found:
                report["problems"].append("animation %s missing" % n)
            elif abs(found[n] - secs) > 0.05:
                report["problems"].append("animation %s length %.2f != %.2f" % (n, found[n], secs))
    else:
        report["children"] = [o.name for o in objs if o.parent is not None and o.parent.name == info["name"]]
    tris = 0
    for m in meshes:
        v, t = C.mesh_stats(m)
        tris += t
    report["tris"] = tris
    report["ok"] = not report["problems"]
    return report


def render_lineup(infos, path, samples):
    """Import every character glb, pose them in the walk cycle and render."""
    C.reset_scene()
    scene = bpy.context.scene
    x = 0.0
    all_meshes = []
    spacing = 1.15
    for info in infos:
        objs, acts = import_glb(info["path"])
        arms = [o for o in objs if o.type == "ARMATURE"]
        if not arms:
            continue
        arm = arms[0]
        arm.location.x = x
        x += spacing
        walk = [a for a in acts if a.name.split(".")[0] == "walk"]
        if walk:
            if arm.animation_data is None:
                arm.animation_data_create()
            arm.animation_data.action = walk[0]
            try:
                arm.animation_data.action_slot = walk[0].slots[0]
            except Exception:
                pass
        all_meshes += [o for o in objs if o.type == "MESH"
                       and not any(c.name == "glTF_not_exported" for c in o.users_collection)]
    # the importer runs at 24 fps by default; frame 8/30 s -> same time
    scene.frame_set(int(round(WALK_PREVIEW_FRAME / 30.0 * scene.render.fps)))
    bpy.context.view_layer.update()
    preview.setup_render(scene, samples=samples)
    preview.setup_environment(scene, ground_size=60.0)
    lo, hi = preview.world_bounds(all_meshes)
    preview.place_camera(scene, lo, hi, elevation=52.0, azimuth=6.0, fill=1.0, lens=70.0, depth_margin=0.25)
    return preview.render_checked(scene, path)


# --------------------------------------------------------------------------
def main():
    args = parse_args()
    out_dir = os.path.abspath(args.out)
    prev_dir = os.path.abspath(args.previews_dir)
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(prev_dir, exist_ok=True)
    names = [p.name for p in characters.CAST] + PROP_ASSETS
    wanted = [n for n in args.only.split(",") if n] if args.only else names
    unknown = [n for n in wanted if n not in names]
    if unknown:
        print("ERROR unknown asset(s): %s\nknown: %s" % (", ".join(unknown), ", ".join(names)))
        sys.exit(2)

    t_all = time.time()
    if args.lineup_only:
        infos = [dict(name=p.name, path=os.path.join(out_dir, p.name + ".glb"), bones=21)
                 for p in characters.CAST if os.path.exists(os.path.join(out_dir, p.name + ".glb"))]
        png = os.path.join(prev_dir, "lineup.png")
        mean = render_lineup(infos, png, args.samples)
        print("lineup preview %s (mean %.3f) from %d glb files" % (png, mean, len(infos)))
        return
    infos = []
    for name in wanted:
        t0 = time.time()
        if name in characters.BY_NAME:
            p = characters.BY_NAME[name]
            arm, mesh, actions, info = build_character(p, out_dir)
            if args.preview:
                png = os.path.join(prev_dir, name + ".png")
                mean = render_character_preview(arm, mesh, actions, png, args.samples)
                info["preview"] = (png, mean)
        else:
            root, info = build_prop(name, out_dir)
            if args.preview:
                png = os.path.join(prev_dir, name + ".png")
                mean = render_prop_preview(root, png, args.samples)
                info["preview"] = (png, mean)
        info["seconds"] = time.time() - t0
        infos.append(info)
        print("built %-16s %6d verts %6d tris %4.1fs" % (name, info["verts"], info["tris"], info["seconds"]), flush=True)

    reports = []
    if not args.no_validate:
        for info in infos:
            reports.append(validate_glb(info))

    if args.preview:
        chars = [i for i in infos if i["bones"]]
        if chars:
            png = os.path.join(prev_dir, "lineup.png")
            mean = render_lineup(chars, png, args.samples)
            print("lineup preview %s (mean %.3f)" % (png, mean), flush=True)

    # ---- table ----------------------------------------------------------
    print("")
    print("%-16s %7s %7s %6s  %s" % ("asset", "verts", "tris", "bones", "animations (s)"))
    print("-" * 96)
    for info in infos:
        an = ", ".join("%s %.1f" % (n, s) for n, s in info["anims"]) or "-"
        print("%-16s %7d %7d %6d  %s" % (info["name"], info["verts"], info["tris"], info["bones"], an))
        if "preview" in info:
            print("%-16s preview %s (mean %.3f)" % ("", info["preview"][0], info["preview"][1]))
    print("")
    if reports:
        print("validation (headless re-import):")
        for r in reports:
            status = "OK " if r["ok"] else "BAD"
            print("  %s %-16s roots=%s tris=%d" % (status, r["name"], r["roots"], r["tris"]))
            if "bones" in r:
                print("      bones: %s" % " ".join(r["bones"]))
                print("      anims: %s" % ", ".join("%s %.2f" % kv for kv in sorted(r["anims"].items())))
                print("      glb json animations: %s" % ", ".join("%s %.2fs" % kv for kv in sorted(r["glb_anims"].items())))
            if "children" in r:
                print("      children: %s" % " ".join(r["children"]))
            for pr in r["problems"]:
                print("      PROBLEM: %s" % pr)
        bad = [r for r in reports if not r["ok"]]
        if bad:
            print("VALIDATION FAILED for: %s" % ", ".join(r["name"] for r in bad))
            sys.exit(1)
    print("done in %.1fs -> %s" % (time.time() - t_all, out_dir))


if __name__ == "__main__":
    main()
