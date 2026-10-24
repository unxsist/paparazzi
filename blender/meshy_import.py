"""Meshy characters into the game.

A Meshy model with its auto-rig (Mixamo-style, 24 bones, skin weights) becomes a game character on
the shared humanoid skeleton (flashchars2/skeleton.py) with the whole procedural animation set:

  1. it turns to face +Y (the game characters' front) and its arms come down from Meshy's T-pose
     into the rig's relaxed A-pose (its own skin weights bend it there);
  2. the body layout of the role's cast spec (flashchars2/cast.py) is fitted to it: every joint is
     Meshy's (made symmetric), toes and heels are measured on the feet, eyes, ears and mouth on the
     head, the hand frame follows the forearm;
  3. our armature is built on those joints and Meshy's weights move over to its bones by name;
     the fingers, which Meshy's rig does not have, are found on the mesh and get our finger bones
     and weights (meshy_hands.py);
  4. clips.build_all writes the animations for this body (planted feet, props in the hands, the
     bike's grips and pedals), with the role's personality;
  5. the textures shrink, the eyes and the mouth are found on them (meshy_face.py: the game draws
     blinks and talking over them) and it is exported to godot/assets/models/<name>.glb.

  blender --background --python blender/meshy_import.py -- <name> <rigged.glb> [--role <cast name>] [--tex 1024] [--out <dir>]
        [--no-blink]   (eyes behind sunglasses the face finder does not see as such)
        [--variants crowd_x_b=coral/khaki,crowd_x_c=navy/-]   (the same model in other clothes: meshy_variants.py)
"""
import copy
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from flashchars2 import body as B  # noqa: E402
from flashchars2 import cast  # noqa: E402
from flashchars2 import character as CH  # noqa: E402
from flashchars2 import clips  # noqa: E402
from flashchars2 import hands as HN  # noqa: E402
from flashchars2 import head as HD  # noqa: E402
from flashchars2 import skeleton as SK  # noqa: E402
from flashchars2 import util as U  # noqa: E402
import meshy_face  # noqa: E402
import meshy_variants  # noqa: E402
import meshy_hands  # noqa: E402

# Meshy's bones -> ours (several of Meshy's head bones fold into Head)
MAP = {"Hips": "Hips", "Spine02": "Spine", "Spine01": "Chest", "Spine": "UpperChest", "neck": "Neck",
       "Head": "Head", "head_end": "Head", "headfront": "Head"}
for _S in ("Left", "Right"):
    MAP.update({_S + "Shoulder": _S + "Shoulder", _S + "Arm": _S + "UpperArm", _S + "ForeArm": _S + "LowerArm",
                _S + "Hand": _S + "Hand", _S + "UpLeg": _S + "UpperLeg", _S + "Leg": _S + "LowerLeg",
                _S + "Foot": _S + "Foot", _S + "ToeBase": _S + "Toes"})

TURN = Matrix.Rotation(math.pi, 4, "Z")      # Meshy's front is -Y (glTF +Z); ours is +Y


def log(msg):
    print(msg, flush=True)


def parse():
    a = sys.argv[sys.argv.index("--") + 1:]
    opt = lambda f, d=None: a[a.index(f) + 1] if f in a else d  # noqa: E731
    # --variants crowd_x_b=coral/khaki,crowd_x_c=navy/-   (top/bottom palette colours, - keeps one)
    variants = {}
    for item in filter(None, (opt("--variants", "") or "").split(",")):
        vname, cols = item.split("=")
        top, bottom = (c if c != "-" else None for c in cols.split("/"))
        variants[vname] = (top, bottom)
    return dict(name=a[0], glb=a[1], role=opt("--role", a[0]), tex=int(opt("--tex", "1024")), blink="--no-blink" not in a, variants=variants,
                hands_only="--hands-only" in a,
                out=opt("--out", os.path.join(ROOT, "godot", "assets", "models")))


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    mesh = max((o for o in bpy.data.objects if o.type == "MESH" and o.vertex_groups), key=lambda o: len(o.data.vertices))
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o is not mesh:
            bpy.data.objects.remove(o)
    for act in list(bpy.data.actions):     # Meshy's own walk and run (ours replace them)
        bpy.data.actions.remove(act)
    if arm.animation_data:
        arm.animation_data_clear()
    bpy.context.view_layer.update()
    return arm, mesh


def ours(v):
    """A Meshy-frame world point (or direction) in our frame."""
    return np.array([-v[0], -v[1], v[2]], np.float64)


def theirs(v):
    return Vector((-v[0], -v[1], v[2]))


# ---------------------------------------------------------------------------
# 1. into the A-pose
# ---------------------------------------------------------------------------
def head_w(arm, b):
    return arm.matrix_world @ arm.pose.bones[b].head


def turn_bone(arm, b, q_world):
    """Rotates a pose bone about its head by a world-space rotation (its children follow)."""
    pb = arm.pose.bones[b]
    R = arm.matrix_world.to_quaternion()
    q = R.inverted() @ q_world @ R
    h = pb.head.copy()
    pb.matrix = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h) @ pb.matrix
    bpy.context.view_layer.update()


def a_pose(arm, bp):
    """The arms from Meshy's T-pose to the rig's rest: upper arms bp.arm_angle from vertical and
    bp.arm_fwd forward, the elbows bent bp.elbow_bend (as body.Layout._arms lays them out)."""
    a, f = math.radians(bp.arm_angle), math.radians(bp.arm_fwd)
    for S_, sx in (("Left", -1.0), ("Right", 1.0)):
        d = B._n((sx * math.sin(a), math.sin(f), -math.cos(a)))
        cur = (head_w(arm, S_ + "ForeArm") - head_w(arm, S_ + "Arm")).normalized()
        turn_bone(arm, S_ + "Arm", cur.rotation_difference(theirs(d)))
        axis = B._n(np.cross(d, np.array([0, 1.0, 0])))
        d2 = B.rot_about(axis, -sx * math.radians(bp.elbow_bend)) @ d
        if d2[1] < d[1]:
            d2 = B.rot_about(axis, sx * math.radians(bp.elbow_bend)) @ d
        cur = (head_w(arm, S_ + "Hand") - head_w(arm, S_ + "ForeArm")).normalized()
        turn_bone(arm, S_ + "ForeArm", cur.rotation_difference(theirs(d2)))


def posed_mesh(arm, mesh):
    """The mesh as the pose bends it, in our frame (world metres, facing +Y)."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(mesh.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    me.transform(TURN @ mesh.matrix_world)
    me.update()
    return me


def weights(mesh):
    """Meshy's skin weights: vertex x group, and the group names."""
    names = [g.name for g in mesh.vertex_groups]
    W = np.zeros((len(mesh.data.vertices), len(names)), np.float32)
    for v in mesh.data.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    return W, names


# ---------------------------------------------------------------------------
# 2. the layout fitted to the model
# ---------------------------------------------------------------------------
def symmetric(J):
    """Left and right joints mirrored onto each other (the rig and the hands assume symmetry)."""
    out = dict(J)
    for k in J:
        if k.startswith("Left"):
            r = "Right" + k[4:]
            if r in J:
                lft, rgt = J[k], J[r]
                avg = (np.array([-lft[0], lft[1], lft[2]]) + rgt) * 0.5
                out[r] = avg
                out[k] = np.array([-avg[0], avg[1], avg[2]])
        elif k in ("Hips", "Spine02", "Spine01", "Spine", "neck", "Head", "head_end", "headfront"):
            out[k] = np.array([0.0, J[k][1], J[k][2]])
    return out


def measure(J, P, W, names):
    """Joints, body proportions and head landmarks of the posed model (our frame)."""
    gi = {n: i for i, n in enumerate(names)}
    w = lambda *bones: sum(W[:, gi[b]] for b in bones if b in gi)  # noqa: E731
    m = {}
    H = float(max(J["head_end"][2], P[:, 2].max() * 0.985))
    m["H"] = H
    m["top"] = float(P[:, 2].max())
    for s, S_, sx in (("l", "Left", -1.0), ("r", "Right", 1.0)):
        foot = (w(S_ + "Foot", S_ + "ToeBase") > 0.5) & (P[:, 0] * sx > 0)
        F = P[foot]
        ball = J[S_ + "ToeBase"]
        m["toe_" + s] = np.array([ball[0], F[:, 1].max() - 0.012 * H, ball[2]])
        low = F[F[:, 2] < F[:, 2].min() + 0.03 * H]
        m["heel_" + s] = np.array([J[S_ + "Foot"][0], low[:, 1].min() + 0.02 * H, low[:, 2].min() + 0.02 * H])
        hand = w(S_ + "Hand") > 0.6
        d = B._n(J[S_ + "Hand"] - J[S_ + "ForeArm"])
        m["hand_len_" + s] = float(((P[hand] - J[S_ + "Hand"]) @ d).max())
    # the waist's half width where the hand rests on the hip
    zw = J["Spine02"][2]
    torso = (np.abs(P[:, 2] - zw) < 0.02 * H) & (w("Hips", "Spine02", "Spine01") > 0.5)
    m["waist_half"] = float(np.abs(P[torso, 0]).max()) if torso.any() else 0.08 * H
    # the head: its front, width, the eyes, ears and mouth
    head = w("Head", "head_end", "headfront") > 0.6
    Hd = P[head]
    z0, z1 = float(J["Head"][2]), float(Hd[:, 2].max())
    front = Hd[np.abs(Hd[:, 0]) < 0.1 * (z1 - z0)]
    span = z1 - z0

    def fy(z, band=0.008, wide=0.06):
        sel = Hd[(np.abs(Hd[:, 2] - z) < band) & (np.abs(Hd[:, 0]) < wide)]
        return float(sel[:, 1].max()) if len(sel) else None

    # the face's front, then down to where the front falls back to the neck: the chin
    face = [y for y in (fy(z) for z in np.linspace(z0 + 0.35 * span, z0 + 0.55 * span, 12)) if y is not None]
    face_y = float(np.median(face)) if face else float(Hd[:, 1].max())
    # the chin: the last height where the face's front is still forward before it falls back to the
    # neck and stays there (glasses, a nose or a moustache make short gaps above it)
    chin = z0
    below = 0
    last_front = None
    for z in np.arange(z0 + 0.35 * span, z0 - 0.3 * span, -0.004):
        y = fy(z)
        if y is None:
            continue
        if y >= face_y - 0.22 * span:
            last_front = float(z)
            below = 0
        else:
            below += 1
            if below >= 7 and last_front is not None:
                break
    if last_front is not None:
        chin = last_front - 0.004
    # Meshy's head joint sits a few centimetres above the chin; a "chin" above it was a pair of
    # sunglasses or a nose sticking out
    if chin > z0 - 0.015:
        chin = z0 - 0.04
    if os.environ.get("MESHY_DEBUG"):
        print("  chin %.3f, head joint %.3f, top %.3f" % (chin, z0, z1), flush=True)
    hh = z1 - chin
    z_eye = chin + 0.45 * hh
    z_mouth = chin + 0.17 * hh

    def front_y(z, band=0.03):
        sel = Hd[(np.abs(Hd[:, 2] - z) < band * hh) & (np.abs(Hd[:, 0]) < 0.18 * hh)]
        return float(sel[:, 1].max()) if len(sel) else float(Hd[:, 1].max())

    def half_w(z, band=0.05):
        sel = Hd[np.abs(Hd[:, 2] - z) < band * hh]
        return float(np.abs(sel[:, 0]).max()) if len(sel) else 0.3 * hh

    er = 0.085 * hh
    yf = front_y(z_eye)
    hw = half_w(z_eye)
    m.update(chin=chin, hh=hh, z_eye=z_eye, eye_rad=er, head_half=hw)
    for s, sx in (("l", -1.0), ("r", 1.0)):
        m["eye_" + s] = np.array([sx * 0.32 * hw, yf - er * 1.05, z_eye])
        m["ear_" + s] = np.array([sx * hw * 0.98, float(J["Head"][1]), z_eye - 0.06 * hh])
    m["mouth"] = np.array([0.0, front_y(z_mouth) - 0.01 * hh, z_mouth])
    m["jaw_pivot"] = np.array([0.0, float(J["Head"][1]) + 0.05 * hh, chin + 0.30 * hh])
    m["chin_pt"] = np.array([0.0, front_y(chin + 0.05 * hh), chin + 0.02 * hh])
    return m


def fit(spec, J, m):
    """The role's spec with its body fitted to the model; the built structures (layout, head,
    hands) with the model's joints in them."""
    H = m["H"]
    bp = copy.deepcopy(spec.body)
    bp.H = H
    bp.head_scale = 1.0
    bp.head_ratio = m["hh"] / H
    bp.sh = J["LeftArm"][2] / H
    bp.shoulder_w = abs(J["LeftArm"][0]) / H
    bp.hip_w = abs(J["LeftUpLeg"][0]) / H
    bp.pelvis_w = m["waist_half"] / 1.15 / H
    bp.upper_len = float(np.linalg.norm(J["LeftForeArm"] - J["LeftArm"])) / H
    bp.fore_len = float(np.linalg.norm(J["LeftHand"] - J["LeftForeArm"])) / H
    bp.hand_len = 0.5 * (m["hand_len_l"] + m["hand_len_r"]) / H
    bp.foot_len = float(m["toe_r"][1] - m["heel_r"][1]) / H
    bp.chest_z = J["Spine01"][2] / H
    bp.waist_z = J["Spine02"][2] / H
    bp.knee = J["LeftLeg"][2] / H
    bp.ankle = J["LeftFoot"][2] / H
    spec = copy.copy(spec)
    spec.body = bp
    fp = copy.deepcopy(spec.face)
    fp.hh = H * bp.head_ratio
    fp.skin = spec.skin
    spec.face = fp
    L = B.Layout(bp, fp.eye_line)
    # every joint the model's
    j = L.j
    j.update(hips=J["Hips"], spine=J["Spine02"], chest=J["Spine01"], upper_chest=J["Spine"], neck_base=J["neck"],
             neck_top=J["Head"], head_top=np.array([0.0, J["Head"][1], m["top"]]))
    for s, S_ in (("l", "Left"), ("r", "Right")):
        j["clav_" + s] = J[S_ + "Shoulder"]
        j["shoulder_" + s] = J[S_ + "Arm"]
        j["elbow_" + s] = J[S_ + "ForeArm"]
        j["wrist_" + s] = J[S_ + "Hand"]
        j["arm_dir_" + s] = B._n(J[S_ + "ForeArm"] - J[S_ + "Arm"])
        j["fore_dir_" + s] = B._n(J[S_ + "Hand"] - J[S_ + "ForeArm"])
        j["hipj_" + s] = J[S_ + "UpLeg"]
        j["knee_" + s] = J[S_ + "Leg"]
        j["ankle_" + s] = J[S_ + "Foot"]
        j["ball_" + s] = J[S_ + "ToeBase"]
        j["toe_" + s] = m["toe_" + s]
        j["heel_" + s] = m["heel_" + s]
    L.z_top = m["top"]
    L.z_chin = m["chin"]
    L.z_sh = float(J["LeftArm"][2])
    L.z_neck = float(J["neck"][2])
    L.z_chest = float(J["Spine01"][2])
    L.z_waist = float(J["Spine02"][2])
    L.z_hipj = float(J["LeftUpLeg"][2])
    L.z_knee = float(J["LeftLeg"][2])
    L.z_ankle = float(J["LeftFoot"][2])
    L.hh = m["hh"]
    Hh = HD.Head(fp, np.array([0.0, float(J["Head"][1]), m["chin"] + fp.eye_line * m["hh"]]))
    for k in ("eye_l", "eye_r", "ear_l", "ear_r", "mouth", "jaw_pivot"):
        Hh.lm[k] = m[k]
    Hh.lm["chin"] = m["chin_pt"]
    Hh.lm["eye_rad"] = m["eye_rad"]
    hands = {s: HN.Hand(L, s) for s in ("l", "r")}
    built = CH.Built()
    built.spec, built.layout, built.head, built.hands = spec, L, Hh, hands
    return built


# ---------------------------------------------------------------------------
# 3. our armature, Meshy's weights
# ---------------------------------------------------------------------------
def apply_hand(h, F):
    """The rig's hand (flashchars2.hands.Hand) moved onto the found one: frame, length, finger joints."""
    h.R = F.R.copy()
    h.W = F.wrist.copy()
    h.Lh = F.length
    for b, (a, t) in F.bones.items():
        h.joints[b] = (a.copy(), t.copy())
    h.joints["mcp_Middle"] = F.mcp_middle.copy()
    h.palm = F.palm.copy()
    h.palm_normal = F.R[:, 0].copy()


def skinned(built, me, W, names, name, found=None):
    arm = CH.make_armature(built)
    obj = bpy.data.objects.new(name + "_mesh", me)
    U.link(obj)
    for g in list(obj.vertex_groups):
        obj.vertex_groups.remove(g)
    groups = {}
    ours_w = {}
    for i, n in enumerate(names):
        b = MAP.get(n)
        if b is None:
            continue
        ours_w[b] = ours_w.get(b, 0) + W[:, i]
    # the fingers take their share out of the hand's
    for F in (found or {}).values():
        hand = ("Left" if F.side == "l" else "Right") + "Hand"
        taken = sum(F.weights.values())
        ours_w[hand] = np.maximum(ours_w.get(hand, 0) - taken, 0)
        for b, col in F.weights.items():
            ours_w[b] = col
    # four influences at most, the strongest, normalised
    bones_ = list(ours_w)
    M = np.stack([np.asarray(ours_w[b], np.float32) for b in bones_], 1)
    if M.shape[1] > 4:
        cut = np.sort(M, 1)[:, -4][:, None]
        M = np.where(M >= cut, M, 0)
    M = M / np.maximum(M.sum(1, keepdims=True), 1e-6)
    ours_w = {b: M[:, i] for i, b in enumerate(bones_)}
    for b, col in ours_w.items():
        if not np.any(col > 1e-4):
            continue
        g = obj.vertex_groups.new(name=b)
        groups[b] = g
        idx = np.nonzero(col > 1e-4)[0]
        for v in idx:
            g.add([int(v)], float(col[v]), "REPLACE")
    obj.parent = arm
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    return arm, obj


def shrink_textures(obj, name, size):
    """The model's material named for the game (Surfaces: meshy_*), its colour and normal maps made
    smaller, the metallic-roughness map dropped (the toon look wants an even, soft roughness)."""
    out = os.path.join(ROOT, "build", "tmp", "meshy_tex", name)
    os.makedirs(out, exist_ok=True)
    for slot in obj.material_slots:
        mat = slot.material
        if mat is None:
            continue
        mat.name = "meshy_" + name
        nt = mat.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        for sock in ("Metallic", "Roughness"):
            for link in list(bsdf.inputs[sock].links):
                nt.links.remove(link)
        bsdf.inputs["Metallic"].default_value = 0.0
        bsdf.inputs["Roughness"].default_value = 0.7
        for node in [n for n in nt.nodes if n.type == "SEPARATE_COLOR"]:
            nt.nodes.remove(node)
        for node in [n for n in nt.nodes if n.type == "TEX_IMAGE" and not n.outputs["Color"].links]:
            nt.nodes.remove(node)
        for node in nt.nodes:
            if node.type != "TEX_IMAGE" or node.image is None:
                continue
            img = node.image
            _ = img.pixels[0]           # a packed image reports 0 x 0 until its pixels are read
            kind = "base" if img.colorspace_settings.name == "sRGB" else "normal"
            target = size if kind == "base" else min(size, 1024)
            if img.size[0] > target:
                img.scale(target, target)
            # a fresh image from the scaled pixels (saving or packing the imported one wrote back its
            # original 2048 px file)
            fresh = bpy.data.images.new("%s_%s" % (name, kind), img.size[0], img.size[1], alpha=False)
            fresh.colorspace_settings.name = img.colorspace_settings.name
            fresh.pixels.foreach_set(np.array(img.pixels[:], np.float32))
            fresh.filepath_raw = os.path.join(out, "%s_%s.png" % (name, kind))
            fresh.file_format = "PNG"
            fresh.save()
            node.image = fresh


def ensure_lossless_import(png):
    """The face's control map holds coordinates, not colours: Godot must import it uncompressed,
    without mipmaps (its defaults would make it a compressed 3D texture)."""
    imp = png + ".import"
    if os.path.exists(imp):
        return
    with open(imp, "w") as f:
        f.write('[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[params]\n\ncompress/mode=0\n'
                'compress/high_quality=false\nmipmaps/generate=false\ndetect_3d/compress_to=0\nprocess/fix_alpha_border=false\n'
                'process/premult_alpha=false\n')


def main():
    o = parse()
    name = o["name"]
    spec = cast.get(o["role"])
    log("meshy %s: role %s, from %s" % (name, o["role"], o["glb"]))
    marm, mesh = load(o["glb"])
    a_pose(marm, spec.body)
    me = posed_mesh(marm, mesh)
    W, names = weights(mesh)
    J = {pb.name: ours(marm.matrix_world @ pb.head) for pb in marm.pose.bones}
    J = symmetric(J)
    P = np.array([v.co[:] for v in me.vertices], np.float64)
    m = measure(J, P, W, names)
    log("  H %.3f m (top %.3f), head %.3f, shoulders %.3f, hands %.3f, feet %.3f" %
        (m["H"], m["top"], m["hh"], J["LeftArm"][2], m["hand_len_r"], m["toe_r"][1] - m["heel_r"][1]))
    built = fit(spec, J, m)
    # the fingers (Meshy's rig has none): found on the mesh, our finger bones placed on them
    found = {}
    for side, S_ in (("l", "Left"), ("r", "Right")):
        F = meshy_hands.detect(me, P, W, names, J[S_ + "Hand"], J[S_ + "ForeArm"], side,
                               debug=os.path.join(ROOT, "build", "tmp", "meshy_hands", "%s_%s.png" % (name, side)))
        found[side] = F
        log("  %s hand: %s fingers%s, length %.3f" % (S_.lower(), "fused" if F.fused else "4", "" if F.thumb_found else ", thumb drawn in", F.length))
        apply_hand(built.hands[side], F)
    if o["hands_only"]:
        return
    bpy.data.objects.remove(mesh)
    bpy.data.objects.remove(marm)
    bpy.context.view_layer.update()
    arm, obj = skinned(built, me, W, names, name, found)
    arm.name = name
    shrink_textures(obj, name, o["tex"])
    face = meshy_face.features(obj, m, name, os.path.join(ROOT, "build", "tmp", "meshy_face"), blink=o["blink"])
    meshy_face.save_map(face.pop("map"), os.path.join(o["out"], name + "_face.png"))
    face["map"] = "res://assets/models/%s_face.png" % name
    ensure_lossless_import(os.path.join(o["out"], name + "_face.png"))
    obj["meshy_face"] = face
    log("  face: %s" % ("eyes and mouth" if face.get("eyes") else "mouth only (no eyes to blink)"))
    if o["variants"]:
        meshy_variants.make(obj, o["variants"], face["skin"], o["out"])
    clips.build_all(built, log=log)
    path = os.path.join(o["out"], name + ".glb")
    U.export_glb(arm, path, animations=True, morph=False, extras=True, images="JPEG", quality=90)
    log("meshy %s: %s (%d tris, %d KB)" % (name, path, sum(len(p.vertices) - 2 for p in obj.data.polygons), os.path.getsize(path) // 1024))


if __name__ == "__main__":
    main()
