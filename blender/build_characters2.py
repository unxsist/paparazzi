"""Flash! characters v2: procedural Pixar-style cast, crowd, dog and hand
props, one .glb each (docs/art/ASSET_SPEC.md).

Usage (headless, from the repo root):
    blender --background --threads 2 --python blender/build_characters2.py -- \
        --out godot/assets/models [--only lou,celeb_aria] [--preview] [--samples 32]

Every character is built from signed distance fields (blender/flashchars2),
rigged on Godot's SkeletonProfileHumanoid names plus camera_hold, given the
face shape keys, AO vertex colours and the animation set, exported, then
validated by reading the glb back (bones, shape keys, animations, colours).
With --preview, Cycles CPU previews go to blender/previews/v2/char_*.png.
"""
import argparse
import json
import math
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402

from flashchars2 import cast as CAST  # noqa: E402
from flashchars2 import character as CH  # noqa: E402
from flashchars2 import facepaint as FP  # noqa: E402
from flashchars2 import faceshapes as FS  # noqa: E402
from flashchars2 import skeleton as SK  # noqa: E402
from flashchars2 import util as U  # noqa: E402


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=os.path.join(HERE, "..", "godot", "assets", "models"))
    ap.add_argument("--only", default="", help="comma separated asset names")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--previews-dir", default=os.path.join(HERE, "previews", "v2"))
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--quality", type=float, default=1.0)
    ap.add_argument("--face-style", default="", help="override every face's style (classic, bean, painted)")
    ap.add_argument("--no-anims", action="store_true")
    ap.add_argument("--no-validate", action="store_true")
    ap.add_argument("--no-export", action="store_true")
    ap.add_argument("--sheets", default="", help="lineup,crowd: line-up sheets rendered from the exported glbs")
    return ap.parse_args(argv)


# ---------------------------------------------------------------------------
def export_character(built, out_dir, with_anims=True):
    arm = built.armature
    path = os.path.join(out_dir, built.spec.name + ".glb")
    U.export_glb(arm, path, animations=with_anims, morph=True, extras=getattr(built, "painted", False))
    return path


def _quat_mat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def gltf_pose(path, js, anim_name=None, at_end=True):
    """Global 4x4 matrices of all nodes (glTF space), optionally with the
    last (or first) key of an animation applied."""
    nodes = js["nodes"]
    trs = []
    for n in nodes:
        t = np.array(n.get("translation", [0, 0, 0]), float)
        r = np.array(n.get("rotation", [0, 0, 0, 1]), float)
        s = np.array(n.get("scale", [1, 1, 1]), float)
        trs.append([t, r, s])
    if anim_name:
        for a in js.get("animations", []):
            if a.get("name") != anim_name:
                continue
            for ch in a["channels"]:
                smp = a["samplers"][ch["sampler"]]
                out = U.glb_accessor(path, js, smp["output"])
                val = out[-1] if at_end else out[0]
                k = {"translation": 0, "rotation": 1, "scale": 2}.get(ch["target"]["path"])
                if k is not None:
                    trs[ch["target"]["node"]][k] = np.array(val, float)
    parent = {}
    for i, n in enumerate(nodes):
        for c in n.get("children", []):
            parent[c] = i
    G = {}

    def glob(i):
        if i in G:
            return G[i]
        t, r, s = trs[i]
        M = np.eye(4)
        M[:3, :3] = _quat_mat(r) * s
        M[:3, 3] = t
        if i in parent:
            M = glob(parent[i]) @ M
        G[i] = M
        return M
    return {nodes[i].get("name"): glob(i) for i in range(len(nodes))}


def check_camera_hold(path, js, eye_y_up):
    """In the aim_camera hold, camera_hold must face the character's forward
    (glTF -Z), be upright (+Y) and sit near the eye."""
    if not any(a.get("name") == "aim_camera" for a in js.get("animations", [])):
        return []
    G = gltf_pose(path, js, "aim_camera", True)
    M = G["camera_hold"]
    fwd = -M[:3, 2]
    up = M[:3, 1]
    probs = []
    if fwd @ np.array([0, 0, -1.0]) < 0.94:
        probs.append("camera_hold lens axis %s not forward" % np.round(fwd, 2))
    if up @ np.array([0, 1.0, 0]) < 0.94:
        probs.append("camera_hold up %s not up" % np.round(up, 2))
    if abs(M[1, 3] - eye_y_up) > 0.12:
        probs.append("camera_hold height %.2f far from the eye %.2f" % (M[1, 3], eye_y_up))
    return probs


def validate(path, name, keys, anims, bones=True, eye_height=None, painted=False):
    js = U.glb_json(path)
    problems = []
    nodes = [n.get("name") for n in js.get("nodes", [])]
    roots = [js["nodes"][i].get("name") for i in js["scenes"][0]["nodes"]]
    if name not in roots:
        problems.append("root node is %s, not %s" % (roots, name))
    if bones:
        missing = [b for b in SK.BONES if b not in nodes]
        if missing:
            problems.append("missing bones %s" % missing)
    tris = 0
    targets = set()
    has_col = True
    for m in js.get("meshes", []):
        tn = (m.get("extras") or {}).get("targetNames", [])
        targets.update(tn)
        for p in m["primitives"]:
            tris += js["accessors"][p["indices"]]["count"] // 3
            if "COLOR_0" not in p["attributes"]:
                has_col = False
    if not has_col:
        problems.append("a primitive has no COLOR_0")
    if painted:
        # the face the game draws: its shapes on the mesh node, face coordinates in two UV sets
        faced = [n for n in js.get("nodes", []) if "face_paint" in (n.get("extras") or {})]
        if not faced:
            problems.append("no node carries face_paint extras")
        elif not all("TEXCOORD_1" in p["attributes"] for p in js["meshes"][faced[0]["mesh"]]["primitives"]):
            problems.append("the painted mesh has no face UVs")
    for k in keys:
        if k not in targets:
            problems.append("shape key %s missing" % k)
    got = {}
    for a in js.get("animations", []):
        tmax = max(js["accessors"][s["input"]]["max"][0] for s in a["samplers"])
        got[a.get("name")] = round(tmax, 3)
    for n, secs in anims:
        if n not in got:
            problems.append("animation %s missing" % n)
        elif abs(got[n] - secs) > 0.05:
            problems.append("animation %s is %.2fs, expected %.2fs" % (n, got[n], secs))
    if eye_height is not None:
        problems += check_camera_hold(path, js, eye_height)
    # re-import in Blender: armature, bones, shape keys survive
    U.reset_scene()
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    objs = [o for o in bpy.data.objects if o not in before]
    arms = [o for o in objs if o.type == "ARMATURE"]
    meshes = [o for o in objs if o.type == "MESH"]
    if bones:
        if not arms:
            problems.append("re-import: no armature")
        else:
            bn = {b.name for b in arms[0].data.bones}
            if set(SK.BONES) - bn:
                problems.append("re-import: missing bones %s" % sorted(set(SK.BONES) - bn))
    sk_names = set()
    for m in meshes:
        if m.data.shape_keys:
            sk_names.update(kb.name for kb in m.data.shape_keys.key_blocks)
    for k in keys:
        if k not in sk_names:
            problems.append("re-import: shape key %s missing" % k)
    return dict(name=name, ok=not problems, problems=problems, tris=tris, bones=len([n for n in nodes if n in SK.BONES]),
                targets=sorted(targets), anims=got)


# ---------------------------------------------------------------------------
PROPS = ["camera_dslr", "camera_telephoto", "phone", "coffee_cup", "shopping_bags", "star_map"]
POSE_SHOTS = {
    "lou": [("walk", 8), ("run", 6), ("ride", 6), ("aim_camera", 18), ("stumble", 12), ("cheer", 9)],
    "celeb_aria": [("walk_strut", 8), ("pose", 45), ("kiss", 30), ("wave", 20)],
    "bodyguard": [("walk", 8), ("argue", 18), ("point", 10)],
    "celeb_dirk": [("walk", 8), ("phone_argue", 20), ("sip_coffee", 66)],
    "celeb_kiki": [("selfie", 40), ("phone", 30), ("walk", 8)],
    "rival_vic": [("aim_camera", 18), ("walk", 8), ("idle_bored", 60)],
    "crowd_tourist_m_a": [("phone_photo", 20)], "crowd_tourist_f_a": [("carry_bags", 8)],
    "crowd_vendor_a": [("vend", 30)], "crowd_jogger_a": [("jog", 6)], "crowd_dogwalker_b": [("walk_dog", 8)],
    "crowd_fan_a": [("cheer", 9)], "crowd_local_f_b": [("sit", 30)], "crowd_fan_c": [("cry", 30)],
    "crowd_cop_a": [("point", 10)], "crowd_hustler_a": [("phone_argue", 20)],
}
PROP_FOR = {("lou", "aim_camera"): "camera_dslr", ("rival_vic", "aim_camera"): "camera_telephoto",
            ("celeb_kiki", "phone"): "phone", ("celeb_dirk", "phone_argue"): "phone", ("crowd_tourist_m_a", "phone_photo"): "phone",
            ("celeb_dirk", "sip_coffee"): "coffee_cup", ("crowd_tourist_f_a", "carry_bags"): "shopping_bags",
            ("crowd_hustler_a", "phone_argue"): "phone"}


def registry():
    reg = {}
    for n in CAST.HEROES:
        reg[n] = "hero"
    for n in CAST.CROWD:
        reg[n] = "crowd"
    reg["dog"] = "dog"
    for n in PROPS:
        reg[n] = "prop"
    return reg


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


def attach_prop(arm, prop_root):
    """Place a prop at camera_hold like Godot's BoneAttachment3D does."""
    from mathutils import Matrix
    C = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
    pb = arm.pose.bones["camera_hold"]
    prop_root.matrix_world = arm.matrix_world @ pb.matrix @ C


def render_pose_tiles(built, out_dir, prev_dir, samples, name):
    from flashchars2 import anim as A
    from flashchars2 import preview as PV
    from flashchars2 import shots
    shots_ = POSE_SHOTS.get(name, [])
    tiles = []
    if not shots_:
        return tiles
    arm = built.armature
    extra = []
    for clip, fr in shots_:
        act = bpy.data.actions.get(clip)
        if act is None:
            continue
        for o in extra:
            bpy.data.objects.remove(o, do_unlink=True)
        extra = []
        A.set_action_frame(arm, act, fr)
        prop = PROP_FOR.get((name, clip))
        if prop and os.path.exists(os.path.join(out_dir, prop + ".glb")):
            objs = import_glb(os.path.join(out_dir, prop + ".glb"))
            root = [o for o in objs if o.parent is None][0]
            attach_prop(arm, root)
            extra += objs
        if clip == "ride":
            extra += import_glb(os.path.join(HERE, "..", "godot", "assets", "models", "bmx_bike.glb"))
            for o in extra:
                if o.name.startswith("crank"):
                    o.rotation_mode = "XYZ"
                    o.rotation_euler.x = -2 * math.pi * fr / 30.0
        PV.upgrade_materials()
        FP.paint_previews()
        shots.fullbody_scene(built, max(10, samples // 2), size=(320, 380), yaw=38.0, elev=14.0, lens=50.0)
        p = os.path.join(prev_dir, "char_tmp_tile_%s_%s.png" % (name, clip))
        PV.render(bpy.context.scene, p)
        tiles.append((p, "%s %s" % (name.replace("crowd_", ""), clip)))
    for o in extra:
        bpy.data.objects.remove(o, do_unlink=True)
    act = bpy.data.actions.get("idle")
    if act:
        A.set_action_frame(arm, act, 0)
    return tiles


def restore_materials(out_dir, names):
    """Imported glTF materials multiply COLOR_0 into the base colour; for the
    previews put the plain factors back and let the preview shading use R as AO."""
    factors = {}
    for n in names:
        p = os.path.join(out_dir, n + ".glb")
        if os.path.exists(p):
            for m in U.glb_json(p).get("materials", []):
                pbr = m.get("pbrMetallicRoughness", {})
                factors[m["name"]] = (pbr.get("baseColorFactor", [1, 1, 1, 1]), pbr.get("roughnessFactor", 0.5),
                                      pbr.get("metallicFactor", 0.0))
    for m in bpy.data.materials:
        key = m.name.split(".")[0]
        if key not in factors or not m.use_nodes:
            continue
        b = next((nd for nd in m.node_tree.nodes if nd.type == "BSDF_PRINCIPLED"), None)
        if b is None:
            continue
        for l in list(b.inputs["Base Color"].links):
            m.node_tree.links.remove(l)
        col, rough, metal = factors[key]
        b.inputs["Base Color"].default_value = col
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
    for o in bpy.data.objects:
        if o.type == "MESH" and o.data.color_attributes:
            o.data.color_attributes[0].name = "Col"


def lineup(names, out_dir, path, samples, spacing=0.95, anim="idle", frame=10, per_row=99, row_gap=1.7):
    from flashchars2 import preview as PV
    U.reset_scene()
    x = 0.0
    tops = 0.0
    i = 0
    for n in names:
        p = os.path.join(out_dir, n + ".glb")
        if not os.path.exists(p):
            continue
        objs = import_glb(p)
        arms = [o for o in objs if o.type == "ARMATURE"]
        if not arms:
            continue
        arm = arms[0]
        row, col = divmod(i, per_row)
        arm.location.x = -(col * spacing + (row % 2) * spacing * 0.5)    # the camera looks down -Y: first on the left
        arm.location.y = -row * row_gap
        i += 1
        x = min(i, per_row) * spacing
        act = bpy.data.actions.get(anim) or next((a for a in bpy.data.actions if a.name.startswith(anim)), None)
        acts = [a for a in bpy.data.actions if a.name.split(".")[0] == anim and a.users >= 0]
        # pick the action belonging to this armature (the importer names them action_armature)
        mine = [a for a in bpy.data.actions if a.name.split(".")[0].startswith(anim) and arm.name in a.name] or acts
        if mine:
            ad = arm.animation_data or arm.animation_data_create()
            ad.action = mine[-1]
            try:
                ad.action_slot = mine[-1].slots[0]
            except Exception:
                pass
        for o in objs:
            if o.type == "MESH":
                tops = max(tops, max((o.matrix_world @ __import__("mathutils").Vector(c)).z for c in o.bound_box))
    sc = bpy.context.scene
    sc.frame_set(frame)
    restore_materials(out_dir, names)
    PV.upgrade_materials()
    FP.paint_previews()
    PV.setup_cycles(sc, samples=samples, size=(1600, 640))
    PV.world(sc, strength=0.55)
    PV.ground(size=80, colour=(0.50, 0.38, 0.30))
    rows = (i + per_row - 1) // per_row
    cx = -(x - spacing) * 0.5
    cy = -(rows - 1) * row_gap * 0.5
    tgt = (cx, cy, 0.85)
    dist = max(x * 1.12, 6.8) + rows * 1.0
    PV.camera(sc, (cx - 0.8, cy + dist, 1.0 + dist * 0.30), tgt, lens=45)
    PV.sun("pv_key", (-0.7, 0.8, 0.45), 6.0, (1.0, 0.70, 0.42), angle_deg=2.0)
    PV.area_light("pv_fill", (cx + 2.0, 6.0, 2.5), tgt, 6.0, 500.0, (0.7, 0.8, 1.0))
    PV.render(sc, path)
    return path


def main():
    args = parse_args()
    out_dir = os.path.abspath(args.out)
    prev_dir = os.path.abspath(args.previews_dir)
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(prev_dir, exist_ok=True)
    reg = registry()
    wanted = [n for n in args.only.split(",") if n] if args.only else list(reg)
    unknown = [n for n in wanted if n not in reg]
    if unknown:
        print("ERROR unknown asset(s): %s\nknown: %s" % (", ".join(unknown), ", ".join(reg)))
        sys.exit(2)
    sheets = [s for s in args.sheets.split(",") if s]
    if args.preview and not args.only and not sheets:
        sheets = ["lineup", "crowd"]
    # props first: the pose tiles attach them
    order = [n for n in wanted if reg[n] == "prop"] + [n for n in wanted if reg[n] != "prop"]
    t_all = time.time()
    reports, tiles = [], []
    for name in order:
        t0 = time.time()
        kind = reg[name]
        print("=== %s (%s)" % (name, kind), flush=True)
        try:
            U.reset_scene()
            if kind == "prop":
                from flashchars2 import props as PR
                root, mesh = PR.build(name)
                path = os.path.join(out_dir, name + ".glb")
                U.export_glb(root, path, animations=False, morph=False)
                js = U.glb_json(path)
                tris = sum(js["accessors"][p["indices"]]["count"] // 3 for m in js["meshes"] for p in m["primitives"])
                ok = name in [js["nodes"][i]["name"] for i in js["scenes"][0]["nodes"]] and tris <= 8000
                reports.append(dict(name=name, ok=ok, problems=[] if ok else ["root/budget"], tris=tris, bones=0, targets=[], anims={}))
                if args.preview:
                    from flashchars2 import shots
                    shots.prop_shot(root, os.path.join(prev_dir, "char_tmp_prop_%s.png" % name), args.samples)
                continue
            if kind == "dog":
                from flashchars2 import dog as DG
                arm, mesh, clips_ = DG.build("dog")
                path = os.path.join(out_dir, "dog.glb")
                U.export_glb(arm, path, animations=True, morph=False)
                nb = len(arm.data.bones)
                r = validate(path, "dog", [], clips_, bones=False)
                r["bones"] = nb
                reports.append(r)
                print("  validate dog: %s %s" % ("OK" if r["ok"] else "BAD", "; ".join(r["problems"])), flush=True)
                continue
            spec = CAST.get(name)
            if args.face_style:
                spec.face.style = args.face_style
            built = CH.assemble(spec, quality=args.quality)
            anims = []
            if not args.no_anims:
                from flashchars2 import clips as CL
                anims = CL.build_all(built)
            path = os.path.join(out_dir, name + ".glb")
            if not args.no_export:
                path = export_character(built, out_dir, with_anims=bool(anims))
                print("  exported %s (%.1fs)" % (path, time.time() - t0), flush=True)
            if args.preview:
                from flashchars2 import shots
                if kind == "hero":
                    shots.render_set(built, prev_dir, args.samples)
                tiles += render_pose_tiles(built, out_dir, prev_dir, args.samples, name)
            if not args.no_validate:
                r = validate(path, name, built.keys, anims, eye_height=float(built.head.lm["eye_r"][2]) if "aim_camera" in [a for a, _ in anims] else None,
                             painted=getattr(built, "painted", False))
                r["seconds"] = time.time() - t0
                r["ground"] = getattr(built, "ground", [])
                reports.append(r)
                print("  validate %s: %s %s" % (name, "OK" if r["ok"] else "BAD", "; ".join(r["problems"])), flush=True)
        except Exception:
            traceback.print_exc()
            reports.append(dict(name=name, ok=False, problems=["exception"], tris=0, bones=0, targets=[], anims={}))
    if args.preview and tiles:
        from flashchars2 import preview as PV
        PV.compose([p for p, l in tiles], 6, os.path.join(prev_dir, "char_anim_contact.png"), labels=[l for p, l in tiles], cell=(320, 380))
        for p, l in tiles:
            os.remove(p)
    if args.preview:
        props_tiles = [os.path.join(prev_dir, "char_tmp_prop_%s.png" % n) for n in PROPS if os.path.exists(os.path.join(prev_dir, "char_tmp_prop_%s.png" % n))]
        if props_tiles:
            from flashchars2 import preview as PV
            PV.compose(props_tiles, 3, os.path.join(prev_dir, "char_props.png"),
                       labels=[os.path.basename(p)[len("char_tmp_prop_"):-4] for p in props_tiles], cell=(480, 360))
            for p in props_tiles:
                os.remove(p)
    if "lineup" in sheets:
        lineup(list(CAST.HEROES), out_dir, os.path.join(prev_dir, "char_cast_lineup.png"), args.samples, spacing=1.0)
    if "crowd" in sheets:
        lineup(list(CAST.CROWD) + ["dog"], out_dir, os.path.join(prev_dir, "char_crowd_lineup.png"), max(12, args.samples // 2),
               spacing=0.85, per_row=11)
    print("")
    print("%-22s %7s %6s  %s" % ("asset", "tris", "bones", "shape keys / animations"))
    for r in reports:
        print("%-22s %7d %6d  %s" % (r["name"], r["tris"], r["bones"], ", ".join(r["targets"]) or "-"))
        print("%-22s %7s %6s  %s" % ("", "", "", ", ".join("%s %.2f" % kv for kv in sorted(r["anims"].items())) or "-"))
    bad = [r for r in reports if not r["ok"]]
    for r in bad:
        print("PROBLEM %s: %s" % (r["name"], "; ".join(r["problems"])))
    with open(os.path.join(prev_dir, "char_report.json"), "w") as f:
        json.dump(reports, f, indent=1, default=str)
    if bad:
        print("VALIDATION FAILED: %s" % ", ".join(r["name"] for r in bad))
        sys.exit(1)
    print("done in %.1fs" % (time.time() - t_all))


if __name__ == "__main__":
    main()
