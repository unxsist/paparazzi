"""The dog (dog.glb): a scruffy little terrier mix with big ears, its own
rig (not humanoid) and procedural animations: idle, walk, run, sit, sniff.

Front = +Y, origin between the paws on the ground."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from . import anim as A
from . import bake as BK
from . import meshops as MO
from . import sdf as S
from . import util as U
from .body import frame_from

BONES = [("Root", None), ("Hips", "Root"), ("Spine", "Hips"), ("Chest", "Spine"), ("Neck", "Chest"), ("Head", "Neck"),
         ("Jaw", "Head"), ("EarL", "Head"), ("EarR", "Head"), ("Tail1", "Hips"), ("Tail2", "Tail1"), ("Tail3", "Tail2")]
for _leg, _par in (("FrontL", "Chest"), ("FrontR", "Chest"), ("BackL", "Hips"), ("BackR", "Hips")):
    BONES += [(_leg + "Upper", _par), (_leg + "Lower", _leg + "Upper"), (_leg + "Paw", _leg + "Lower")]
NAMES = [b for b, _ in BONES]
PARENT = dict(BONES)

FUR = "hair_dogtan"
FUR2 = "hair_dogcream"


def layout(scale=1.0):
    s = scale
    J = {}
    J["hips"] = np.array([0, -0.13, 0.27]) * s
    J["spine"] = np.array([0, -0.02, 0.29]) * s
    J["chest"] = np.array([0, 0.10, 0.29]) * s
    J["neck"] = np.array([0, 0.17, 0.33]) * s
    J["head"] = np.array([0, 0.22, 0.42]) * s
    J["snout"] = np.array([0, 0.33, 0.40]) * s
    J["jaw"] = np.array([0, 0.25, 0.39]) * s
    for sx, side in ((-1, "L"), (1, "R")):
        J["ear" + side] = np.array([sx * 0.045, 0.20, 0.47]) * s
        J["earTip" + side] = np.array([sx * 0.085, 0.18, 0.56]) * s
        J["FrontUpper" + side] = np.array([sx * 0.055, 0.12, 0.25]) * s
        J["FrontLower" + side] = np.array([sx * 0.055, 0.13, 0.13]) * s
        J["FrontPaw" + side] = np.array([sx * 0.055, 0.13, 0.03]) * s
        J["FrontToe" + side] = np.array([sx * 0.055, 0.18, 0.012]) * s
        J["BackUpper" + side] = np.array([sx * 0.055, -0.14, 0.24]) * s
        J["BackLower" + side] = np.array([sx * 0.055, -0.10, 0.13]) * s
        J["BackPaw" + side] = np.array([sx * 0.055, -0.15, 0.03]) * s
        J["BackToe" + side] = np.array([sx * 0.055, -0.10, 0.012]) * s
    J["tail1"] = np.array([0, -0.22, 0.30]) * s
    J["tail2"] = np.array([0, -0.27, 0.36]) * s
    J["tail3"] = np.array([0, -0.29, 0.42]) * s
    J["tailTip"] = np.array([0, -0.28, 0.48]) * s
    return J


def joints(J):
    up, fwd = (0, 0, 1.0), (0, 1.0, 0)
    out = {"Root": ((0, 0, 0), (0, 0.1, 0), up),
           "Hips": (J["hips"], J["spine"], up), "Spine": (J["spine"], J["chest"], up),
           "Chest": (J["chest"], J["neck"], up), "Neck": (J["neck"], J["head"], fwd),
           "Head": (J["head"], J["snout"], up), "Jaw": (J["jaw"], J["snout"] + np.array([0, 0, -0.03]), up),
           "EarL": (J["earL"], J["earTipL"], fwd), "EarR": (J["earR"], J["earTipR"], fwd),
           "Tail1": (J["tail1"], J["tail2"], fwd), "Tail2": (J["tail2"], J["tail3"], fwd), "Tail3": (J["tail3"], J["tailTip"], fwd)}
    for side in ("L", "R"):
        for leg in ("Front", "Back"):
            n = leg + side
            out[n + "Upper"] = (J[leg + "Upper" + side], J[leg + "Lower" + side], fwd)
            out[n + "Lower"] = (J[leg + "Lower" + side], J[leg + "Paw" + side], fwd)
            out[n + "Paw"] = (J[leg + "Paw" + side], J[leg + "Toe" + side], up)
    return out


def parts(J):
    """(node, k, bone, material) parts of the dog."""
    P = []
    E = S.Ellipsoid
    P.append((E(J["hips"] + np.array([0, 0.01, 0.0]), [0.072, 0.085, 0.075]), 0.0, "Hips", FUR))
    P.append((E((J["spine"] + J["hips"]) * 0.5, [0.070, 0.10, 0.072]), 0.04, "Spine", FUR))
    P.append((E(J["chest"] + np.array([0, 0.0, -0.005]), [0.080, 0.085, 0.088]), 0.04, "Chest", FUR))
    P.append((E(J["chest"] + np.array([0, 0.045, -0.035]), [0.055, 0.05, 0.07]), 0.03, "Chest", FUR2))
    P.append((S.RoundCone(J["neck"] - np.array([0, 0.02, 0.02]), J["head"] - np.array([0, 0.01, 0.02]), 0.055, 0.050), 0.03, "Neck", FUR))
    # head: skull, cheeks, muzzle, nose, brows, eyes sockets
    P.append((E(J["head"] + np.array([0, 0.0, 0.010]), [0.062, 0.062, 0.058]), 0.02, "Head", FUR))
    for sx in (-1, 1):
        P.append((E(J["head"] + np.array([sx * 0.035, 0.035, -0.012]), [0.035, 0.035, 0.032]), 0.02, "Head", FUR2))
        P.append((E(J["head"] + np.array([sx * 0.030, 0.050, 0.030]), [0.025, 0.018, 0.014]), 0.015, "Head", FUR))   # brows
    muzzle = S.RoundCone(J["head"] + np.array([0, 0.04, -0.008]), J["snout"] + np.array([0, 0.0, -0.005]), 0.040, 0.030)
    P.append((muzzle, 0.025, "Head", FUR2))
    P.append((E(J["snout"] + np.array([0, 0.012, 0.012]), [0.018, 0.013, 0.013]), 0.006, "Head", "plastic_black"))
    P.append((E(J["jaw"] + np.array([0, 0.05, -0.012]), [0.030, 0.045, 0.016]), 0.015, "Jaw", FUR2))
    # ears: big floppy triangles
    for sx, side in ((-1, "L"), (1, "R")):
        a, b = J["ear" + side], J["earTip" + side]
        P.append((S.FlatCone(a, b, 0.030, 0.014, (0, 1.0, 0.2), 0.32), 0.012, "Ear" + side, FUR))
    # legs
    for side in ("L", "R"):
        for leg, r0, r1 in (("Front", 0.030, 0.019), ("Back", 0.040, 0.020)):
            u, l, p, t = (J[leg + k + side] for k in ("Upper", "Lower", "Paw", "Toe"))
            n = leg + side
            P.append((S.RoundCone(u + np.array([0, 0, 0.02]), l, r0, r1 * 1.1), 0.03, n + "Upper", FUR))
            P.append((S.RoundCone(l, p, r1 * 1.05, r1 * 0.85), 0.012, n + "Lower", FUR2 if leg == "Front" else FUR))
            P.append((E((p + t) * 0.5 + np.array([0, 0, 0.004]), [0.024, 0.034, 0.016]), 0.012, n + "Paw", FUR2))
    # tail
    for a, b, bn, r0, r1 in (("tail1", "tail2", "Tail1", 0.022, 0.018), ("tail2", "tail3", "Tail2", 0.018, 0.016),
                             ("tail3", "tailTip", "Tail3", 0.016, 0.008)):
        P.append((S.RoundCone(J[a], J[b], r0, r1), 0.012, bn, FUR))
    return P


def fur_displace(node, J, amp=0.004):
    def f(X, Y, Z):
        n = S.noise3(X, Y, Z * 0.6, 60.0, 21)
        n2 = S.noise3(X, Y, Z, 140.0, 5)
        return (amp * (np.abs(n) * 0.8 + 0.3 * n2)).astype(np.float32)
    return S.Displace(node, lambda X, Y, Z: -f(X, Y, Z), amp)


def build(name="dog", scale=1.0, fur="tan"):
    U.MATERIALS.setdefault("hair_dogtan", ("B98653", 0.6, 0.0))
    U.MATERIALS.setdefault("hair_dogcream", ("EAD8B8", 0.6, 0.0))
    J = layout(scale)
    P = parts(J)
    node = fur_displace(S.Union([(n, k) for n, k, b, m in P]), J)
    body = MO.from_sdf(name + "_mesh", node, node.lo - 0.01, node.hi + 0.01, 0.0016 * scale, 7200)
    C = U.face_centers(body)
    D = np.stack([S.eval_points(n, C) for n, k, b, m in P], axis=1)
    mats = [P[i][3] for i in np.argmin(D, axis=1)]
    U.set_face_materials(body, mats)
    # eyes: glossy dark beads with a highlight-friendly cornea
    from . import head as HD
    eyes = []
    for sx in (-1, 1):
        c = J["head"] + np.array([sx * 0.034, 0.055, 0.016])
        eb, co = HD.eyeball_mesh(name + "_eye", c, 0.014, 0.80, "eye_iris_darkbrown", segs=14)
        eyes += [eb] + ([co] if co is not None else [])
    tongue = MO.from_sdf(name + "_tongue", S.Ellipsoid(J["jaw"] + np.array([0, 0.07, -0.004]), [0.016, 0.022, 0.004]),
                         J["jaw"] - 0.2, J["jaw"] + 0.2, 0.001, 120)
    U.assign_material(tongue, "skin_tongue")
    collar_c = J["neck"] + np.array([0, 0.012, -0.004])
    collar = MO.from_sdf(name + "_collar", S.Torus(collar_c, 0.054, 0.007, frame_from(J["head"] - J["neck"], (1, 0, 0))),
                         collar_c - 0.1, collar_c + 0.1, 0.0012, 300)
    U.assign_material(collar, "fabric_dog_collar")
    tag = MO.from_sdf(name + "_tag", S.Ellipsoid(collar_c + np.array([0, 0.055, -0.03]), [0.010, 0.003, 0.012]),
                      collar_c - 0.15, collar_c + 0.15, 0.0008, 80)
    U.assign_material(tag, "gold")
    # weights: soft-min over the part bones, smoothed
    allp = [body, tongue, collar, tag] + eyes
    Ws = []
    bone_index = {b: i for i, b in enumerate(NAMES)}
    for o in allp:
        V = U.mesh_verts(o).astype(np.float64)
        if o is body:
            per = {}
            for n, k, b, m in P:
                d = S.eval_points(n, V)
                per[b] = np.minimum(per[b], d) if b in per else d
            names = list(per)
            Dm = np.stack([per[n] for n in names], axis=1)
            Wl = np.exp(-(Dm - Dm.min(axis=1, keepdims=True)) / 0.008)
            Wl[Wl < 0.04] = 0
            Wl /= Wl.sum(axis=1, keepdims=True)
            W = np.zeros((len(V), len(NAMES)))
            for i, n in enumerate(names):
                W[:, bone_index[n]] = Wl[:, i]
            from . import skin as SKN
            E = U.edges(o)
            a, b_ = E[:, 0], E[:, 1]
            for _ in range(3):
                acc = np.zeros_like(W)
                np.add.at(acc, a, W[b_])
                np.add.at(acc, b_, W[a])
                deg = (np.bincount(a, minlength=len(W)) + np.bincount(b_, minlength=len(W)))[:, None]
                W = 0.5 * W + 0.5 * acc / np.maximum(deg, 1)
        else:
            W = np.zeros((len(V), len(NAMES)))
            bone = "Jaw" if o is tongue else ("Neck" if o in (collar, tag) else "Head")
            W[:, bone_index[bone]] = 1.0
        W = np.where(W < 0.01, 0, W)
        idx = np.argsort(-W, axis=1)[:, 4:]
        np.put_along_axis(W, idx, 0.0, axis=1)
        W /= W.sum(axis=1, keepdims=True)
        Ws.append((o, W))
    for o, W in Ws:
        o.vertex_groups.clear()
        Wq = np.round(W * 1000).astype(int)
        for j, bn in enumerate(NAMES):
            nz = np.nonzero(Wq[:, j])[0]
            if len(nz) == 0:
                continue
            vg = o.vertex_groups.new(name=bn)
            for val in np.unique(Wq[nz, j]):
                ids = nz[Wq[nz, j] == val].tolist()
                vg.add(ids, float(val) / 1000.0, "REPLACE")
    mesh = U.join(allp, name + "_mesh")
    U.shade_smooth(mesh)
    MO.apply_normals(mesh)
    ao = BK.bake_ao([mesh], samples=32, distance=0.08)
    BK.write_colours(mesh, ao[mesh.name], np.full(len(mesh.data.vertices), 0.06, np.float32))
    # armature
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    U.link(ob)
    U.select_only([ob], ob)
    bpy.ops.object.mode_set(mode="EDIT")
    Jn = joints(J)
    for b, par in BONES:
        h, t, zh = Jn[b]
        e = arm.edit_bones.new(b)
        e.head, e.tail = Vector(h), Vector(t)
        if par:
            e.parent = arm.edit_bones[par]
        e.align_roll(Vector(zh))
        e.use_deform = b != "Root"
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in ob.pose.bones:
        pb.rotation_mode = "QUATERNION"
    mesh.parent = ob
    m = mesh.modifiers.new("Armature", "ARMATURE")
    m.object = ob
    clips = animate(ob, J)
    return ob, mesh, clips


class DPose:
    def __init__(self, rig):
        self.rig = rig
        self.q = {b: Quaternion() for b in NAMES}
        self.hips = Vector((0, 0, 0))

    def rot(self, b, rx=0.0, ry=0.0, rz=0.0):
        R = self.rig["R"][b]
        for ax, d in (((1, 0, 0), rx), ((0, 1, 0), ry), ((0, 0, 1), rz)):
            if d:
                M = Matrix.Rotation(math.radians(d), 3, Vector(ax))
                self.q[b] = self.q[b] @ (R.inverted() @ M @ R).to_quaternion()


def animate(ob, J):
    bones = ob.data.bones
    rig = {"R": {b.name: b.matrix_local.to_3x3() for b in bones}, "rest": {b.name: b.matrix_local.copy() for b in bones}}
    TAU = 2 * math.pi
    out = []

    def leg(P, n, swing, lift, phase_knee):
        P.rot(n + "Upper", rx=swing)
        P.rot(n + "Lower", rx=-phase_knee if n.startswith("Front") else phase_knee)
        P.rot(n + "Paw", rx=-swing * 0.6 + lift)

    def clip(name, secs, fn, loop=True):
        frames = int(round(secs * A.FPS))
        poses = []
        for f in range(frames + 1):
            u = (f / frames) if not (loop and f == frames) else 1.0
            P = DPose(rig)
            fn(P, u)
            poses.append(P)
        if loop:
            poses[-1] = poses[0]
        act = bpy.data.actions.new(name)
        act.use_frame_range = True
        act.frame_start, act.frame_end = 0, frames
        if ob.animation_data is None:
            ob.animation_data_create()
        ob.animation_data.action = act
        fr = np.arange(len(poses), dtype=np.float32)
        for b in NAMES:
            Q = np.array([[p.q[b].w, p.q[b].x, p.q[b].y, p.q[b].z] for p in poses], np.float32)
            for i in range(1, len(Q)):
                if np.dot(Q[i], Q[i - 1]) < 0:
                    Q[i] = -Q[i]
            for c in range(4):
                fc = act.fcurves.new('pose.bones["%s"].rotation_quaternion' % b, index=c, action_group=b)
                fc.keyframe_points.add(len(poses))
                fc.keyframe_points.foreach_set("co", np.stack([fr, Q[:, c]], 1).ravel())
                fc.keyframe_points.foreach_set("interpolation", np.full(len(poses), 1, np.int32))
                fc.update()
        Rh = rig["R"]["Hips"].inverted()
        Lh = np.array([list(Rh @ p.hips) for p in poses], np.float32)
        for c in range(3):
            fc = act.fcurves.new('pose.bones["Hips"].location', index=c, action_group="Hips")
            fc.keyframe_points.add(len(poses))
            fc.keyframe_points.foreach_set("co", np.stack([fr, Lh[:, c]], 1).ravel())
            fc.keyframe_points.foreach_set("interpolation", np.full(len(poses), 1, np.int32))
            fc.update()
        ob.animation_data.action = None
        tr = ob.animation_data.nla_tracks.new()
        tr.name = name
        st = tr.strips.new(name, 0, act)
        st.name = name
        tr.mute = True
        act.use_fake_user = True
        out.append((name, frames / A.FPS))

    def idle(P, u):
        w = TAU * u
        P.hips = Vector((0, 0, 0.002 * math.sin(2 * w)))
        P.rot("Chest", rx=1.5 * math.sin(2 * w))
        P.rot("Neck", rx=4.0 * math.sin(w + 0.4), rz=10.0 * math.sin(w))
        P.rot("Head", ry=8.0 * math.sin(w * 2 + 1.0), rz=6.0 * math.sin(w + 0.8))
        for i, t in enumerate(("Tail1", "Tail2", "Tail3")):
            P.rot(t, ry=25.0 * math.sin(TAU * u * 4 - i * 0.7))
        for e, s in (("EarL", 1), ("EarR", -1)):
            P.rot(e, rx=4.0 * math.sin(w * 2 + s))
        P.rot("Jaw", rx=6.0 + 4.0 * math.sin(TAU * u * 6))   # panting

    def gait(P, u, run=False):
        w = TAU * u
        amp = 34.0 if run else 22.0
        P.hips = Vector((0, 0, (0.012 if run else 0.006) * math.sin(2 * w)))
        P.rot("Hips", rx=(6.0 if run else 2.0) * math.sin(w))
        P.rot("Chest", rx=-(6.0 if run else 2.0) * math.sin(w), ry=3.0 * math.sin(w))
        P.rot("Neck", rx=3.0 * math.sin(2 * w + 0.5))
        P.rot("Head", rx=-3.0 * math.sin(2 * w + 0.8))
        # trot: diagonal pairs (walk), bound (run)
        phases = {"FrontL": 0.0, "BackR": 0.0, "FrontR": 0.5, "BackL": 0.5} if not run else \
            {"FrontL": 0.0, "FrontR": 0.1, "BackL": 0.5, "BackR": 0.6}
        for n, ph in phases.items():
            p = TAU * (u + ph)
            swing = amp * math.sin(p)
            knee = (40.0 if run else 30.0) * max(0.0, math.sin(p + 1.4))
            leg(P, n, swing, 10.0 * max(0.0, -math.sin(p)), knee)
        for i, t in enumerate(("Tail1", "Tail2", "Tail3")):
            P.rot(t, ry=18.0 * math.sin(TAU * u * 2 - i * 0.8), rx=-10.0 if not run else 15.0)
        for e in ("EarL", "EarR"):
            P.rot(e, rx=8.0 * math.sin(2 * w + 1.0) - (20.0 if run else 0.0))
        P.rot("Jaw", rx=10.0 if run else 4.0)

    def sit(P, u):
        w = TAU * u
        P.hips = Vector((0, 0.02, -0.11))
        P.rot("Hips", rx=38.0)
        P.rot("Spine", rx=-12.0)
        P.rot("Chest", rx=-14.0)
        P.rot("Neck", rx=-8.0 + 3.0 * math.sin(w), rz=8.0 * math.sin(w))
        for s in ("L", "R"):
            P.rot("Back" + s + "Upper", rx=-85.0)
            P.rot("Back" + s + "Lower", rx=125.0)
            P.rot("Back" + s + "Paw", rx=-40.0)
            P.rot("Front" + s + "Upper", rx=-14.0)
            P.rot("Front" + s + "Paw", rx=14.0)
        for i, t in enumerate(("Tail1", "Tail2", "Tail3")):
            P.rot(t, ry=20.0 * math.sin(TAU * u * 3 - i * 0.6), rx=30.0)
        P.rot("Jaw", rx=6.0 + 4.0 * math.sin(TAU * u * 6))

    def sniff(P, u):
        w = TAU * u
        P.hips = Vector((0, 0, -0.01))
        P.rot("Chest", rx=8.0)
        P.rot("Neck", rx=30.0, rz=12.0 * math.sin(w))
        P.rot("Head", rx=20.0 + 4.0 * math.sin(TAU * u * 8), rz=6.0 * math.sin(w + 0.5))
        for s in ("L", "R"):
            P.rot("Front" + s + "Upper", rx=10.0)
            P.rot("Front" + s + "Lower", rx=-14.0)
        for i, t in enumerate(("Tail1", "Tail2", "Tail3")):
            P.rot(t, ry=30.0 * math.sin(TAU * u * 5 - i * 0.7), rx=-20.0)

    clip("idle", 2.0, idle)
    clip("walk", 0.6, lambda P, u: gait(P, u, False))
    clip("run", 0.4, lambda P, u: gait(P, u, True))
    clip("sit", 3.0, sit)
    clip("sniff", 2.0, sniff)
    return out
