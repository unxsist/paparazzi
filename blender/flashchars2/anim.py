"""Procedural animation on the shared skeleton.

Pose: per-bone local quaternions (relative to the rest pose, Blender pose
bone convention) plus a Hips offset.  Forward kinematics runs in Python on
the rest matrices (fast, no depsgraph).  Authoring helpers work in armature
space: rotations about armature axes applied in a bone's rest frame (so a
child turns with its parent), two-bone IK for limbs, look/aim helpers,
finger curls, and prop placement through camera_hold.

Actions are written straight into fcurves (every frame, linear), each kept
on its own muted NLA track so the glTF exporter writes one animation per
action, named exactly as the spec."""
import math

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

from . import skeleton as SK

FPS = 30


def V(v):
    return Vector((float(v[0]), float(v[1]), float(v[2])))


def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def ease(a, b, t):
    return a + (b - a) * smooth(t)


def lerp(a, b, t):
    return a + (b - a) * t


def ss(e0, e1, x):
    if e1 == e0:
        return 1.0 if x >= e1 else 0.0
    return smooth((x - e0) / (e1 - e0))


def pulse(t, a, b, c, d):
    """0 before a, ramps to 1 by b, holds until c, back to 0 by d."""
    return ss(a, b, t) * (1.0 - ss(c, d, t))


def wave(u, k=1.0, ph=0.0):
    return math.sin(2 * math.pi * (u * k + ph))


def keyframes(t, keys):
    """Piecewise smooth interpolation through (time, value) keys; values
    may be numbers or tuples."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            k = smooth((t - t0) / max(t1 - t0, 1e-9))
            if isinstance(v0, (int, float)):
                return v0 + (v1 - v0) * k
            return tuple(a + (b - a) * k for a, b in zip(v0, v1))
    return keys[-1][1]


class Rig:
    def __init__(self, arm, built):
        self.arm = arm
        self.built = built
        bones = arm.data.bones
        self.order = [b for b in SK.BONES]
        self.rest = {b.name: b.matrix_local.copy() for b in bones}
        self.R = {n: m.to_3x3() for n, m in self.rest.items()}
        self.Rinv = {n: m.inverted() for n, m in self.R.items()}
        self.parent = SK.PARENT
        self.rel = {}
        for n in self.order:
            p = self.parent[n]
            self.rel[n] = (self.rest[p].inverted() @ self.rest[n]) if p else self.rest[n].copy()
        self.length = {b.name: b.length for b in bones}
        L = built.layout
        self.L = L
        self.H = L.H
        # finger curl axes (armature space, rest)
        self.curl_axis = {}
        for s in ("l", "r"):
            h = built.hands[s]
            palmar = Vector(h.R[:, 0])
            side_dir = Vector(h.R[:, 1])
            for f in SK.FINGERS:
                for seg in SK.FINGER_SEGS[f]:
                    n = ("Left" if s == "l" else "Right") + f + seg
                    d = (self.rest[n].col[1].to_3d()).normalized()
                    tgt = palmar if f != "Thumb" else (palmar * 0.55 - side_dir * 0.85).normalized()
                    ax = d.cross(tgt)
                    if ax.length < 1e-6:
                        ax = Vector((1, 0, 0))
                    self.curl_axis[n] = ax.normalized()
            self.spread_axis = getattr(self, "spread_axis", {})
            self.spread_axis[s] = palmar.normalized()
        self.grip_rel = None
        self.curl_scale = getattr(built, "curl_scale", 1.0)
        self.mitten = getattr(built, "mitten", False)

    def new_pose(self):
        return Pose(self)


class Pose:
    def __init__(self, rig):
        self.rig = rig
        self.q = {b: Quaternion() for b in rig.order}
        self.hips = Vector((0, 0, 0))
        self._G = None

    # ---- local edits ----------------------------------------------------
    def _dirty(self):
        self._G = None

    def axis(self, b, axis, deg):
        """Compose a rotation about an armature-space axis (rest frame)."""
        if not deg:
            return
        R = Matrix.Rotation(math.radians(deg), 3, V(axis))
        local = (self.rig.Rinv[b] @ R @ self.rig.R[b]).to_quaternion()
        self.q[b] = self.q[b] @ local
        self._dirty()

    def rot(self, b, rx=0.0, ry=0.0, rz=0.0):
        """Rotate about armature X, then Y, then Z (degrees), composed."""
        if rx:
            self.axis(b, (1, 0, 0), rx)
        if ry:
            self.axis(b, (0, 1, 0), ry)
        if rz:
            self.axis(b, (0, 0, 1), rz)

    def limb(self, base, side, rx=0.0, out=0.0, tw=0.0):
        """Mirrored limb rotation; base like 'UpperArm'.  rx swings forward,
        out raises sideways (away from the body), tw twists (out = +)."""
        s = "Left" if side == "l" else "Right"
        sx = -1.0 if side == "l" else 1.0
        b = s + base
        if rx:
            self.axis(b, (1, 0, 0), rx)
        if out:
            self.axis(b, (0, 1, 0), -out * sx)
        if tw:
            self.axis(b, (0, 0, 1), tw * sx)

    def move(self, v):
        self.hips = self.hips + V(v)
        self._dirty()

    # ---- forward kinematics --------------------------------------------
    def fk(self):
        if self._G is not None:
            return self._G
        r = self.rig
        G = {}
        for n in r.order:
            basis = self.q[n].to_matrix().to_4x4()
            if n == "Hips":
                basis = Matrix.Translation(r.Rinv["Hips"] @ self.hips) @ basis
            p = r.parent[n]
            G[n] = (G[p] @ r.rel[n] @ basis) if p else (r.rel[n] @ basis)
        self._G = G
        return G

    def head(self, b):
        return self.fk()[b].translation.copy()

    def tail(self, b):
        G = self.fk()[b]
        return G.translation + G.col[1].to_3d().normalized() * self.rig.length[b]

    def set_global_rot(self, b, M3):
        """Set bone b's armature-space rotation to M3 (parents fixed)."""
        r = self.rig
        G = self.fk()
        p = r.parent[b]
        base = (G[p] @ r.rel[b]).to_3x3() if p else r.rel[b].to_3x3()
        self.q[b] = (base.inverted() @ M3).to_quaternion()
        self._dirty()

    def set_dir(self, b, direction, z_hint):
        y = V(direction).normalized()
        z = V(z_hint)
        z = z - y * z.dot(y)
        if z.length < 1e-5:
            z = Vector((0, 1, 0)) if abs(y.y) < 0.9 else Vector((0, 0, 1))
            z = z - y * z.dot(y)
        z.normalize()
        x = y.cross(z).normalized()
        self.set_global_rot(b, Matrix((x, y, z)).transposed())

    def aim(self, b, target_dir, weight=1.0):
        """Rotate bone b (minimal rotation) so its Y axis turns toward a
        direction, by `weight`."""
        G = self.fk()
        cur = G[b].col[1].to_3d().normalized()
        tgt = V(target_dir).normalized()
        q = cur.rotation_difference(tgt)
        if weight != 1.0:
            q = Quaternion().slerp(q, weight)
        M = q.to_matrix() @ G[b].to_3x3()
        self.set_global_rot(b, M)

    def ik2(self, b1, b2, target, pole, keep_end=None):
        """Two-bone IK: the tail of b2 reaches `target`, the middle joint
        bends toward `pole` (direction).  The bone roll keeps each bone's
        rest Z axis as close as possible to its current one."""
        r = self.rig
        G = self.fk()
        head = G[b1].translation.copy()
        L1, L2 = r.length[b1], r.length[b2]
        d = V(target) - head
        dist = max(abs(L1 - L2) + 1e-4, min(d.length, (L1 + L2) * 0.9995))
        dn = d.normalized()
        ca = max(-1.0, min(1.0, (L1 * L1 + dist * dist - L2 * L2) / (2 * L1 * dist)))
        a = math.acos(ca)
        p = V(pole)
        p = p - dn * p.dot(dn)
        if p.length < 1e-6:
            p = Vector((0, 1, 0)) - dn * dn.y
        p.normalize()
        d1 = dn * math.cos(a) + p * math.sin(a)
        mid = head + d1 * L1
        d2 = (head + dn * dist - mid).normalized()
        z1 = G[b1].col[2].to_3d()
        self.set_dir(b1, d1, -p if z1.dot(-p) > z1.dot(p) else p)
        G = self.fk()
        z2 = G[b2].col[2].to_3d()
        self.set_dir(b2, d2, -p if z2.dot(-p) > z2.dot(p) else p)
        return mid

    # ---- fingers --------------------------------------------------------
    def curl(self, side, finger, a1, a2=None, a3=None):
        s = "Left" if side == "l" else "Right"
        segs = SK.FINGER_SEGS[finger]
        vals = (a1, a1 if a2 is None else a2, a1 if a3 is None else a3)
        k = self.rig.curl_scale                      # (less for hands whose fingers cannot bend far: the Meshy ones)
        for seg, a in zip(segs, vals):
            n = s + finger + seg
            self.axis(n, self.rig.curl_axis[n], a * k)

    def spread(self, side, deg):
        if self.rig.mitten:
            return
        s = "Left" if side == "l" else "Right"
        ax = self.rig.spread_axis[side]
        for f, k in (("Index", 1.0), ("Middle", 0.15), ("Ring", -0.7), ("Little", -1.4)):
            self.axis(s + f + "Proximal", ax, deg * k * (1 if side == "r" else -1))

    def hand_shape(self, side, kind, amt=1.0):
        """relaxed | fist | grip | point | open | flat | peace | pinch"""
        if self.rig.mitten:
            return self._mitten_shape(side, kind, amt)
        c = lambda f, a, b=None, d=None: self.curl(side, f, a * amt, (b if b is not None else a) * amt,  # noqa: E731
                                                   (d if d is not None else a) * amt)
        if kind == "relaxed":
            for f, k in (("Index", 0.6), ("Middle", 0.8), ("Ring", 1.0), ("Little", 1.2)):
                c(f, 6 * k, 8 * k, 5 * k)
        elif kind == "fist":
            for f in ("Index", "Middle", "Ring", "Little"):
                c(f, 72, 95, 55)
            c("Thumb", 18, 35, 30)
        elif kind == "grip":
            for f, k in (("Index", 0.85), ("Middle", 1.0), ("Ring", 1.05), ("Little", 1.1)):
                c(f, 42 * k, 58 * k, 38 * k)
            c("Thumb", 12, 22, 18)
        elif kind == "point":
            c("Index", -8, -12, -6)
            for f in ("Middle", "Ring", "Little"):
                c(f, 70, 95, 50)
            c("Thumb", 15, 30, 20)
        elif kind == "open":
            for f in ("Index", "Middle", "Ring", "Little"):
                c(f, -8, -14, -8)
            c("Thumb", -10, -8, -5)
            self.spread(side, 7 * amt)
        elif kind == "flat":
            for f in ("Index", "Middle", "Ring", "Little"):
                c(f, -10, -16, -9)
            c("Thumb", -4, -4, -2)
        elif kind == "peace":
            c("Index", -8, -12, -6)
            c("Middle", -8, -12, -6)
            for f in ("Ring", "Little"):
                c(f, 70, 95, 50)
            c("Thumb", 15, 30, 20)
            self.spread(side, 9 * amt)
        elif kind == "pinch":
            c("Index", 35, 45, 25)
            c("Thumb", 10, 25, 20)
            for f in ("Middle", "Ring", "Little"):
                c(f, 20, 30, 20)

    # the shapes of a mitten-like hand (the Meshy characters: four fingers modelled as one piece): the
    # four curl together, no spreading (pulling the fused fingers apart stretched the hidden webbing
    # into view), the bend mostly at the knuckle so the hand cups instead of clawing; the thumb apart
    MITTEN = {
        "relaxed": ((10, 6, 2), (4, 4, 2)),
        "fist": ((62, 34, 10), (16, 26, 20)),
        "grip": ((44, 26, 8), (12, 20, 14)),
        "point": ((16, 8, 2), (10, 16, 12)),
        "open": ((-4, -4, -2), (-8, -6, -4)),
        "flat": ((-6, -6, -3), (-4, -4, -2)),
        "peace": ((16, 8, 2), (10, 16, 12)),
        "pinch": ((30, 18, 6), (10, 24, 18)),
    }

    def _mitten_shape(self, side, kind, amt=1.0):
        fingers, thumb = self.MITTEN.get(kind, self.MITTEN["relaxed"])
        k = self.rig.curl_scale
        s = "Left" if side == "l" else "Right"
        for f in ("Index", "Middle", "Ring", "Little"):
            for seg, a in zip(SK.FINGER_SEGS[f], fingers):
                n = s + f + seg
                self.axis(n, self.rig.curl_axis[n], a * amt * k)
        for seg, a in zip(SK.FINGER_SEGS["Thumb"], thumb):
            n = s + "Thumb" + seg
            self.axis(n, self.rig.curl_axis[n], a * amt * k)

    # ---- props through camera_hold ---------------------------------------
    def place_hand_for_prop(self, side, prop_matrix, pole):
        """Solve the arm so that the right hand's camera_hold (or the mirrored
        grip on the left hand) sits at prop_matrix (4x4, armature space,
        the prop's Blender-space frame).  pole: elbow direction."""
        r = self.rig
        rel = r.grip_rel if side == "r" else r.grip_rel_l
        Hm = Matrix(prop_matrix) @ rel.inverted()
        s = "Left" if side == "l" else "Right"
        wrist = Hm.translation
        self.ik2(s + "UpperArm", s + "LowerArm", wrist, pole)
        self.set_global_rot(s + "Hand", Hm.to_3x3())


# ---------------------------------------------------------------------------
# grip frames (camera_hold)
# ---------------------------------------------------------------------------
C_INV = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))     # Blender -> glTF axis change, inverted
# camera_dslr: the eyepiece relative to the grip origin (prop space: +X right, +Y lens, +Z up)
EYEPIECE_FROM_GRIP = (-0.050, -0.042, 0.036)


def setup_grip(rig):
    """camera_hold rest: the grip point in the right palm.  A prop held
    there is authored with origin at the grip, +Y forward (lens), +Z up;
    in the hand's canonical frame (x palmar normal, y thumb, z fingers)
    the prop axes are X = -x, Y = z, Z = y.

    Because the glTF exporter writes bone frames as C @ M (no conjugation),
    the bone's armature-space frame must be (prop frame) @ C^-1 for the
    prop to appear with its authored axes."""
    built = rig.built
    out = {}
    for s in ("r", "l"):
        h = built.hands[s]
        Lh = h.Lh
        R = Matrix([list(h.R[i]) for i in range(3)])     # columns x_c, y_c, z_c
        x_c, y_c, z_c = R.col[0], R.col[1], R.col[2]
        grip = V(h.W) + V(h.R @ np.array([0.13, 0.03, 0.34]) * Lh)
        M = Matrix((-x_c, z_c, y_c)).transposed() if s == "r" else Matrix((x_c, z_c, y_c)).transposed()
        Pm = M.to_4x4()
        Pm.translation = grip
        bone = "RightHand" if s == "r" else "LeftHand"
        rest_hand = rig.rest[bone]
        out[s] = (Pm, rest_hand.inverted() @ Pm)
    rig.grip_rel = out["r"][1]
    rig.grip_rel_l = out["l"][1]
    # camera_hold bone frame = prop frame @ C^-1
    ch = out["r"][0].copy()
    rot = ch.to_3x3() @ C_INV
    M4 = rot.to_4x4()
    M4.translation = ch.translation
    SK.set_camera_hold_rest(rig.arm, M4)
    rig.rest["camera_hold"] = rig.arm.data.bones["camera_hold"].matrix_local.copy()
    return out


def prop_frame(pos, forward=(0, 1, 0), up=(0, 0, 1)):
    """Prop matrix (Blender space): +Y = forward, +Z = up."""
    y = V(forward).normalized()
    z = V(up)
    z = (z - y * z.dot(y)).normalized()
    x = y.cross(z)
    M = Matrix((x, y, z)).transposed().to_4x4()
    M.translation = V(pos)
    return M


# ---------------------------------------------------------------------------
# writing actions
# ---------------------------------------------------------------------------
def write_action(arm, name, frames, poses, loop=True):
    """poses: list of Pose (len frames+1, frame 0..frames)."""
    act = bpy.data.actions.new(name)
    act.use_frame_range = True
    act.frame_start = 0
    act.frame_end = frames
    act.use_cyclic = loop
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = act
    n = len(poses)
    fr = np.arange(n, dtype=np.float32)
    bones = [b for b in SK.BONES if b != "camera_hold"]
    for b in bones:
        Q = np.array([[p.q[b].w, p.q[b].x, p.q[b].y, p.q[b].z] for p in poses], np.float32)
        for i in range(1, n):
            if np.dot(Q[i], Q[i - 1]) < 0:
                Q[i] = -Q[i]
        dp = 'pose.bones["%s"].rotation_quaternion' % b
        for c in range(4):
            fc = act.fcurves.new(dp, index=c, action_group=b)
            fc.keyframe_points.add(n)
            co = np.stack([fr, Q[:, c]], axis=1).ravel()
            fc.keyframe_points.foreach_set("co", co)
            fc.keyframe_points.foreach_set("interpolation", np.full(n, 1, np.int32))   # LINEAR
            fc.update()
    rig = poses[0].rig
    Lh = np.array([list(rig.Rinv["Hips"] @ p.hips) for p in poses], np.float32)
    for c in range(3):
        fc = act.fcurves.new('pose.bones["Hips"].location', index=c, action_group="Hips")
        fc.keyframe_points.add(n)
        fc.keyframe_points.foreach_set("co", np.stack([fr, Lh[:, c]], axis=1).ravel())
        fc.keyframe_points.foreach_set("interpolation", np.full(n, 1, np.int32))
        fc.update()
    ad = arm.animation_data
    ad.action = None
    track = ad.nla_tracks.new()
    track.name = name
    strip = track.strips.new(name, 0, act)
    strip.name = name
    track.mute = True
    act.use_fake_user = True
    return act


def apply_pose(arm, pose):
    """Set the Blender pose bones from a Pose (for previews)."""
    for b in SK.BONES:
        pb = arm.pose.bones[b]
        pb.rotation_quaternion = pose.q[b]
        pb.location = (0, 0, 0)
    arm.pose.bones["Hips"].location = pose.rig.Rinv["Hips"] @ pose.hips
    bpy.context.view_layer.update()


def set_action_frame(arm, act, frame):
    ad = arm.animation_data or arm.animation_data_create()
    ad.action = act
    try:
        if act.slots:
            ad.action_slot = act.slots[0]
    except Exception:
        pass
    bpy.context.scene.frame_set(int(frame))
    bpy.context.view_layer.update()
