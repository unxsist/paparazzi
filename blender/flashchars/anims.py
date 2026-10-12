"""Keyframed actions for the shared Flash! skeleton.

Every action is self contained: all deform bones are keyed on every
sampled frame (rotation, plus hips location).  Poses are written as
procedural functions of time and sampled every few frames, which keeps the
motion smooth and lively (harmonic offsets, counter-rotations, foot roll).

Rotation convention (Poser.rot): degrees about the armature X / Y / Z axes
applied in the bone's rest frame, so for the character facing +Y:
  rx > 0 swings a down-pointing bone (arm, leg) forward (+Y); for an
         up-pointing bone (spine, head) rx < 0 leans forward.
  rz > 0 turns towards the left (-X).   ry > 0 rolls the top towards +X.
Left-side values are given; the right side is mirrored by Poser.limb.
"""
import math

import bpy
from mathutils import Euler, Matrix, Vector

from . import rig
from .bike import BIKE, grip_positions, pedal_position

FPS = 30
# name, seconds, loop
ANIMS = [
    ("idle", 2.0, True),
    ("walk", 1.0, True),
    ("run", 0.6, True),
    ("phone", 2.0, True),
    ("wave", 1.2, False),
    ("stumble", 1.2, False),
    ("aim_camera", 0.5, False),
    ("ride", 1.0, True),
]
TAU = 2 * math.pi


# --------------------------------------------------------------------------
# small math helpers
# --------------------------------------------------------------------------
def smoothstep(a, b, t):
    if t <= a:
        return 0.0
    if t >= b:
        return 1.0
    x = (t - a) / (b - a)
    return x * x * (3 - 2 * x)


def bump(u, centre, width):
    """Looping gaussian bump on u in [0,1)."""
    d = (u - centre + 0.5) % 1.0 - 0.5
    return math.exp(-(d / width) ** 2)


def stance(u, centre=0.5, half=0.25):
    d = (u - centre + 0.5) % 1.0 - 0.5
    if abs(d) >= half:
        return 0.0
    return 0.5 + 0.5 * math.cos(math.pi * d / half)


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_pose(pa, pb, t):
    out = {}
    for k in set(pa) | set(pb):
        a = pa.get(k, (0, 0, 0))
        b = pb.get(k, (0, 0, 0))
        out[k] = tuple(lerp(x, y, t) for x, y in zip(a, b))
    return out


# --------------------------------------------------------------------------
class Poser:
    """Sets pose-bone transforms from armature-space rotations, solves
    simple two-bone IK and inserts keyframes."""

    def __init__(self, arm_obj, layout):
        self.arm = arm_obj
        self.L = layout
        self.pbs = arm_obj.pose.bones
        self.rest = {b.name: b.matrix_local.to_3x3() for b in arm_obj.data.bones}
        self.rest_inv = {k: m.inverted() for k, m in self.rest.items()}

    # -- basic pose -------------------------------------------------------
    def clear(self):
        rig.clear_pose(self.arm)

    def upd(self):
        bpy.context.view_layer.update()

    def rot(self, name, rx=0.0, ry=0.0, rz=0.0):
        R = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_matrix()
        local = self.rest_inv[name] @ R @ self.rest[name]
        self.pbs[name].rotation_quaternion = local.to_quaternion()

    def add_rot(self, name, rx=0.0, ry=0.0, rz=0.0):
        R = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_matrix()
        local = self.rest_inv[name] @ R @ self.rest[name]
        q = self.pbs[name].rotation_quaternion.copy()
        self.pbs[name].rotation_quaternion = q @ local.to_quaternion()

    def limb(self, base, side, rx=0.0, out=0.0, tw=0.0):
        """Mirrored limb rotation: `out` and `tw` flip sign for the right side."""
        if side == "r":
            out, tw = -out, -tw
        self.rot(base + "_" + side, rx, out, tw)

    def loc(self, name, v):
        """Translate a bone by an armature-space offset (metres)."""
        self.pbs[name].location = self.rest_inv[name] @ Vector(v)

    def apply(self, pose):
        """pose: dict bone -> (rx, ry, rz) or 'loc:bone' -> (x, y, z)."""
        for k, v in pose.items():
            if k.startswith("loc:"):
                self.loc(k[4:], v)
            else:
                self.rot(k, *v)

    # -- world-space control ---------------------------------------------
    def set_dir(self, name, direction, z_hint):
        """Point bone `name` along `direction` (armature space) with its
        local Z axis as close as possible to z_hint.  Parent must be
        evaluated (call upd()) first."""
        pb = self.pbs[name]
        y = Vector(direction).normalized()
        z = Vector(z_hint)
        z = (z - y * z.dot(y))
        if z.length < 1e-4:
            z = Vector((0, -1, 0)) if abs(y.y) < 0.9 else Vector((0, 0, 1))
            z = (z - y * z.dot(y))
        z.normalize()
        x = y.cross(z).normalized()
        m = Matrix((x, y, z)).transposed().to_4x4()
        m.translation = pb.matrix.translation
        pb.matrix = m
        self.upd()

    def ik2(self, b1, b2, target, pole_dir, z_hint_sign=-1.0):
        """Two bone IK: the tail of b2 reaches `target` (armature space), the
        middle joint bends towards `pole_dir`.  Bone Z axes point along
        z_hint_sign * pole_dir."""
        self.upd()
        pb1, pb2 = self.pbs[b1], self.pbs[b2]
        head = pb1.matrix.translation.copy()
        L1, L2 = pb1.length, pb2.length
        d = Vector(target) - head
        dist = clamp(d.length, abs(L1 - L2) + 1e-3, (L1 + L2) * 0.995)
        dn = d.normalized()
        cos_a = clamp((L1 * L1 + dist * dist - L2 * L2) / (2 * L1 * dist), -1.0, 1.0)
        a = math.acos(cos_a)
        p = Vector(pole_dir)
        p = p - dn * p.dot(dn)
        if p.length < 1e-4:
            p = Vector((0, 1, 0)) - dn * dn.y
        p.normalize()
        dir1 = dn * math.cos(a) + p * math.sin(a)
        mid = head + dir1 * L1
        dir2 = (head + dn * dist - mid).normalized()
        zh = p * z_hint_sign
        self.set_dir(b1, dir1, zh)
        self.set_dir(b2, dir2, zh)
        return mid

    def bone_head(self, name):
        self.upd()
        return self.pbs[name].matrix.translation.copy()

    def bone_tail(self, name):
        self.upd()
        pb = self.pbs[name]
        return pb.matrix.translation + Vector(pb.matrix.col[1][:3]).normalized() * pb.length

    # -- keyframes --------------------------------------------------------
    def key_all(self, frame):
        for name in rig.DEFORM_BONES:
            pb = self.pbs[name]
            pb.keyframe_insert("rotation_quaternion", frame=frame, group=name)
            if name in ("hips", "root"):
                pb.keyframe_insert("location", frame=frame, group=name)


# --------------------------------------------------------------------------
# action plumbing
# --------------------------------------------------------------------------
def _new_action(arm_obj, name, frames):
    act = bpy.data.actions.new(name)
    act.use_frame_range = True
    act.frame_start = 0
    act.frame_end = frames
    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()
    arm_obj.animation_data.action = act
    return act


def _finish_action(arm_obj, act, loop):
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"
        if loop:
            mod = fc.modifiers.new("CYCLES")
            mod.mode_before = "REPEAT"
            mod.mode_after = "REPEAT"
    ad = arm_obj.animation_data
    ad.action = None
    track = ad.nla_tracks.new()
    track.name = act.name
    strip = track.strips.new(act.name, 0, act)
    strip.name = act.name
    track.mute = True
    track.lock = True


def _sample(P, act, frames, pose_fn, step=2, loop=True):
    """Sample pose_fn(u, t) for u in [0,1] (u = frame / frames)."""
    fr = list(range(0, frames, step)) + [frames]
    for f in fr:
        u = f / frames
        P.clear()
        pose_fn(u if (not loop or f < frames) else 0.0, f / FPS)
        P.key_all(f)
    P.clear()


# --------------------------------------------------------------------------
# shared pose fragments
# --------------------------------------------------------------------------
def relaxed_arms(P, sway=0.0, bend=14.0):
    for s, ph in (("l", 0.0), ("r", math.pi)):
        P.limb("upper_arm", s, rx=1.5 * math.sin(sway + ph), out=-7.0, tw=0.0)
        P.limb("forearm", s, rx=bend + 2.0 * math.sin(sway + ph + 0.6), out=0.0, tw=0.0)
        P.limb("hand", s, rx=4.0)


def leg_flat_feet(P, side, thigh, shin, comp=1.0, extra=0.0):
    P.limb("thigh", side, rx=thigh)
    P.limb("shin", side, rx=shin)
    P.limb("foot", side, rx=-(thigh + shin) * comp + extra)


# --------------------------------------------------------------------------
# the animations
# --------------------------------------------------------------------------
def pose_idle(P, u, t, legs=True, arms=True):
    w = TAU * u
    P.loc("hips", (0.012 * math.sin(w), 0.0, 0.004 + 0.004 * math.cos(2 * w)))
    P.rot("hips", rx=0.0, ry=1.5 * math.sin(w), rz=2.0 * math.sin(w))
    P.rot("spine", rx=-1.5 + 1.0 * math.sin(w + 0.3), ry=-1.5 * math.sin(w), rz=-2.0 * math.sin(w))
    P.rot("chest", rx=-1.0 + 1.4 * math.sin(w - 0.6), ry=-0.5 * math.sin(w), rz=-1.5 * math.sin(w))
    P.rot("neck", rx=0.8 * math.sin(2 * w + 1.0), rz=1.0 * math.sin(w))
    P.rot("head", rx=-1.5 + 1.5 * math.sin(2 * w + 1.2), ry=-1.0 * math.sin(w), rz=2.5 * math.sin(w + 0.4))
    breathe = 0.5 + 0.5 * math.sin(w - 0.6)
    for s in ("l", "r"):
        P.limb("shoulder", s, out=0.0, tw=1.5 * breathe)
    if arms:
        relaxed_arms(P, sway=w)
    if legs:
        leg_flat_feet(P, "l", 1.0 + 1.0 * math.sin(w), -(1.5 + 1.5 * math.sin(w)))
        leg_flat_feet(P, "r", 1.0 - 1.0 * math.sin(w), -(1.5 - 1.5 * math.sin(w)))


def pose_walk(P, u, t, run=False):
    w = TAU * u
    if run:
        legA, kneeA, kneeBase, armA, bendBase, bendAmp = 46.0, 95.0, 14.0, 38.0, 70.0, 20.0
        lean, bobZ, swayX, yawH, rollH = -12.0, 0.035, 0.012, 7.0, 4.0
    else:
        legA, kneeA, kneeBase, armA, bendBase, bendAmp = 30.0, 58.0, 6.0, 26.0, 15.0, 18.0
        lean, bobZ, swayX, yawH, rollH = -4.0, 0.016, 0.015, 6.0, 3.0

    # hips / torso
    P.loc("hips", (swayX * math.cos(w), 0.0, bobZ * math.cos(2 * w) - bobZ * 0.3))
    P.rot("hips", rx=lean * 0.3, ry=rollH * math.cos(w), rz=-yawH * math.sin(w))
    P.rot("spine", rx=lean * 0.4 + 1.5 * math.cos(2 * w), ry=-rollH * 0.6 * math.cos(w), rz=yawH * 0.6 * math.sin(w))
    P.rot("chest", rx=lean * 0.3 + 1.0 * math.cos(2 * w + 0.5), ry=-rollH * 0.3 * math.cos(w), rz=yawH * 1.0 * math.sin(w))
    P.rot("neck", rx=-1.0 + 1.0 * math.cos(2 * w + 1.0), rz=-yawH * 0.3 * math.sin(w))
    P.rot("head", rx=-lean * 0.5 - 1.0 + 1.5 * math.cos(2 * w + 1.0), rz=-yawH * 0.5 * math.sin(w),
          ry=rollH * 0.3 * math.cos(w))

    for s, ph in (("l", 0.0), ("r", 0.5)):
        us = (u + ph) % 1.0
        ws = TAU * us
        thigh = legA * math.sin(ws)
        knee = -(kneeBase + kneeA * max(0.0, math.cos(ws + 0.63)) ** 1.6)
        if run:
            knee -= 18.0 * bump(us, 0.40, 0.10)      # stance cushion
        st = stance(us, 0.5, 0.25)
        comp = 0.6 + 0.4 * st
        extra = 12.0 * bump(us, 0.25, 0.06) - 28.0 * bump(us, 0.70, 0.08) - 6.0 * (1 - st)
        if run:
            extra = 6.0 * bump(us, 0.25, 0.06) - 34.0 * bump(us, 0.68, 0.09) - 10.0 * (1 - st)
        leg_flat_feet(P, s, thigh, knee, comp, extra)
        # arms opposite to the legs
        arm = -armA * math.sin(ws)
        P.limb("upper_arm", s, rx=arm, out=-6.0 if not run else -2.0, tw=0.0)
        bend = bendBase + bendAmp * (0.5 - 0.5 * math.sin(ws + 0.3))
        P.limb("forearm", s, rx=bend, out=2.0, tw=0.0)
        P.limb("hand", s, rx=5.0 - 7.0 * math.sin(ws + 0.6))
        P.limb("shoulder", s, out=0.0, tw=3.0 * math.sin(ws))


def pose_run(P, u, t):
    pose_walk(P, u, t, run=True)


def pose_phone(P, u, t):
    w = TAU * u
    pose_idle(P, u, t, legs=True, arms=False)
    # head tilts towards the phone (right ear), small nods
    P.add_rot("head", rx=-2.0 + 2.0 * math.sin(2 * w + 0.5), ry=7.0 + 1.0 * math.sin(w), rz=-6.0)
    P.add_rot("neck", ry=3.0)
    # left arm relaxed, slight gesture
    P.limb("upper_arm", "l", rx=6.0 + 4.0 * math.sin(w + 1.0), out=-4.0)
    P.limb("forearm", "l", rx=28.0 + 10.0 * math.sin(w + 1.3), out=10.0)
    P.limb("hand", "l", rx=8.0, out=5.0)
    # right hand to the ear via IK
    L = P.L
    H = L["H"]
    ear = Vector((L["head_rad"] * 0.95, 0.02 * H, L["z_head_c"] - 0.02 * H))
    wobble = Vector((0.004 * math.sin(2 * w), 0.004 * math.sin(w + 0.7), 0.006 * math.sin(w)))
    wrist = ear + Vector((0.075 * H, 0.03 * H, -0.045 * H)) + wobble
    P.limb("shoulder", "r", out=-6.0, tw=-8.0)
    P.ik2("upper_arm_r", "forearm_r", wrist, Vector((1.0, 0.1, -0.5)), z_hint_sign=+1.0)
    P.set_dir("hand_r", Vector((-0.6, -0.2, 0.9)), Vector((1.0, -0.3, 0.0)))


def pose_wave(P, u, t):
    T = 1.2
    k = smoothstep(0.0, 0.28, t) - smoothstep(0.92, T, t)      # raised amount
    wv = math.sin(TAU * 2.5 * (t - 0.25)) * smoothstep(0.2, 0.35, t) * (1 - smoothstep(0.85, 0.95, t))
    pose_idle(P, t / T, t, arms=False)
    # right arm up (explicit signs, not mirrored)
    P.rot("shoulder_r", ry=-8.0 * k, rz=6.0 * k)
    P.rot("upper_arm_r", rx=18.0 * k, ry=-138.0 * k, rz=0.0)
    P.rot("forearm_r", rx=0.0, ry=(-22.0 - 26.0 * wv) * k, rz=0.0)
    P.rot("hand_r", ry=(-8.0 - 14.0 * math.sin(TAU * 2.5 * (t - 0.30))) * k * (0.3 + 0.7 * abs(wv) if wv else 1))
    # left arm relaxed
    P.limb("upper_arm", "l", rx=3.0, out=-6.0)
    P.limb("forearm", "l", rx=16.0 + 6.0 * k)
    P.limb("hand", "l", rx=5.0)
    # body leans slightly away, head tilts to the raised arm
    P.add_rot("spine", ry=-3.0 * k, rz=-3.0 * k)
    P.add_rot("chest", ry=-3.0 * k, rz=-4.0 * k)
    P.add_rot("head", ry=5.0 * k, rz=-6.0 * k, rx=2.0 * k)
    P.loc("hips", (-0.02 * k, 0.0, 0.0))


# stumble key poses: time -> values.  Feet are placed with IK so they stay
# on the ground: ankle targets are (y, z) offsets from the rest ankle.
#   hips: (x, y, z) offset; torso: (hips_rx, spine_rx, chest_rx, head_rx, roll, yaw)
#   arms: (upper_l rx, upper_l out, fore_l, upper_r rx, upper_r out, fore_r)
#   ankle_l / ankle_r: (dy, dz); pitch_l / pitch_r: foot pitch (deg, + = toes up)
_STUMBLE_KEYS = [
    (0.00, dict(hips=(0, 0, 0), torso=(0, 0, 0, 0, 0, 0), arms=(0, -7, 14, 0, -7, 14),
                ankle_l=(0, 0), ankle_r=(0, 0), pitch_l=0, pitch_r=0)),
    # toe stub: body pitches forward over the planted left foot, right foot drags
    (0.18, dict(hips=(0, 0.10, -0.05), torso=(-16, -22, -12, -12, 0, 5), arms=(60, 20, 40, 72, 28, 45),
                ankle_l=(0, 0), ankle_r=(0.06, 0.07), pitch_l=0, pitch_r=-18)),
    # catch step: right foot slams down far forward, body still falling
    (0.42, dict(hips=(0.02, 0.24, -0.11), torso=(-10, -26, -8, 10, 4, -4), arms=(32, 55, 24, 22, 60, 28),
                ankle_l=(0, 0), ankle_r=(0.36, 0), pitch_l=0, pitch_r=0)),
    # left foot comes through, body straightens with a small overshoot
    (0.72, dict(hips=(0, 0.26, -0.02), torso=(4, 6, 5, 4, -2, 0), arms=(-12, 26, 20, -8, 24, 22),
                ankle_l=(0.14, 0), ankle_r=(0.36, 0), pitch_l=0, pitch_r=0)),
    # shuffle back to the rest footprint
    (0.95, dict(hips=(0, 0.08, -0.01), torso=(0, -2, -1, -1, 0, 0), arms=(2, -4, 16, 2, -4, 16),
                ankle_l=(0.0, 0), ankle_r=(0.12, 0), pitch_l=0, pitch_r=0)),
    (1.20, dict(hips=(0, 0, 0), torso=(0, 0, 0, 0, 0, 0), arms=(0, -7, 14, 0, -7, 14),
                ankle_l=(0, 0), ankle_r=(0, 0), pitch_l=0, pitch_r=0)),
]


def _lerp_vals(a, b, k):
    if isinstance(a, (int, float)):
        return lerp(a, b, k)
    return tuple(lerp(x, y, k) for x, y in zip(a, b))


def pose_stumble(P, u, t):
    keys = _STUMBLE_KEYS
    cur = dict(keys[-1][1])
    lift_l = lift_r = 0.0
    for i in range(len(keys) - 1):
        t0, p0 = keys[i]
        t1, p1 = keys[i + 1]
        if t0 <= t <= t1:
            k = smoothstep(t0, t1, t)
            cur = {key: _lerp_vals(p0[key], p1[key], k) for key in p0}
            # feet lift in an arc while they travel
            if abs(p1["ankle_l"][0] - p0["ankle_l"][0]) > 1e-3:
                lift_l = 0.07 * math.sin(math.pi * k)
            if abs(p1["ankle_r"][0] - p0["ankle_r"][0]) > 1e-3:
                lift_r = 0.07 * math.sin(math.pi * k)
            break
    L = P.L
    hx, hy, hz = cur["hips"]
    hrx, srx, crx, nrx, roll, yaw = cur["torso"]
    P.loc("hips", (hx, hy, hz))
    P.rot("hips", rx=hrx, ry=roll, rz=yaw)
    P.rot("spine", rx=srx, ry=roll * 0.5, rz=yaw * 0.5)
    P.rot("chest", rx=crx, rz=yaw * 0.5)
    P.rot("neck", rx=nrx * 0.4)
    P.rot("head", rx=nrx, rz=-yaw)
    ul, uo, fl, ur, uro, fr = cur["arms"]
    P.limb("upper_arm", "l", rx=ul, out=uo)
    P.limb("forearm", "l", rx=fl)
    P.limb("hand", "l", rx=6.0)
    P.limb("upper_arm", "r", rx=ur, out=uro)
    P.limb("forearm", "r", rx=fr)
    P.limb("hand", "r", rx=6.0)
    P.upd()
    for side, lift in (("l", lift_l), ("r", lift_r)):
        dy, dz = cur["ankle_" + side]
        ankle = L["foot_" + side] + Vector((0.0, dy, dz + lift))
        P.ik2("thigh_" + side, "shin_" + side, ankle, Vector((0.0, 1.0, 0.25)), z_hint_sign=-1.0)
        rest_dir = (L["toe_" + side] - L["foot_" + side]).normalized()
        pitch = math.radians(cur["pitch_" + side])
        fdir = Matrix.Rotation(pitch, 3, "X") @ rest_dir
        P.set_dir("foot_" + side, fdir, Vector((0, 0, 1)))


def aim_targets(L):
    """Wrist targets and camera grip frame for the aim_camera hold pose."""
    H = L["H"]
    hr = L["head_rad"]
    zc = L["z_head_c"]
    front = hr * 1.0
    grip = Vector((0.055 * H, front + 0.075 * H, L["z_eye"] - 0.015 * H))   # right hand centre
    wrist_r = grip + Vector((0.02 * H, -0.02 * H, -0.045 * H))
    lens_hand = Vector((-0.035 * H, front + 0.14 * H, L["z_eye"] - 0.06 * H))  # left hand centre
    wrist_l = lens_hand + Vector((-0.035 * H, -0.03 * H, -0.03 * H))
    return grip, wrist_r, wrist_l


def pose_aim(P, u, t):
    L = P.L
    H = L["H"]
    k = smoothstep(0.0, 1.0, u)
    # body: slight crouch, lean into the camera, head a touch down
    P.loc("hips", (0.0, 0.0, -0.006 * k))
    P.rot("hips", rx=-2.0 * k)
    P.rot("spine", rx=-4.0 * k, rz=2.0 * k)
    P.rot("chest", rx=-3.0 * k, rz=3.0 * k)
    P.rot("neck", rx=-2.0 * k)
    P.rot("head", rx=-3.0 * k)
    for s in ("l", "r"):
        leg_flat_feet(P, s, 4.0 * k, -8.0 * k)
    P.limb("shoulder", "l", out=0.0, tw=-10.0 * k)
    P.limb("shoulder", "r", out=0.0, tw=-10.0 * k)
    P.upd()
    # interpolate the wrists from their rest positions to the hold targets
    grip, wr_r, wr_l = aim_targets(L)
    rest_r = P.bone_tail("forearm_r")
    rest_l = P.bone_tail("forearm_l")
    # arc: lift a bit higher mid way
    arc = Vector((0, 0.04 * H, 0.0)) * math.sin(math.pi * k)
    tr = rest_r.lerp(wr_r, k) + arc
    tl = rest_l.lerp(wr_l, k) + arc
    P.ik2("upper_arm_r", "forearm_r", tr, Vector((1.0, 0.2, -1.4)), z_hint_sign=+1.0)
    P.ik2("upper_arm_l", "forearm_l", tl, Vector((-1.0, 0.3, -1.4)), z_hint_sign=+1.0)
    # hands: right grips vertically (palm to -X), left supports the lens (palm up)
    dir_r = Vector((0.0, 0.0, -1.0)).lerp(Vector((-0.15, 0.25, 1.0)), k)
    dir_l = Vector((0.0, 0.0, -1.0)).lerp(Vector((0.7, 0.35, 0.6)), k)
    P.set_dir("hand_r", dir_r, Vector((-1.0, 0.0, 0.0)) if k > 0.3 else Vector((0, -1, 0)))
    P.set_dir("hand_l", dir_l, Vector((0.0, 0.0, 1.0)) if k > 0.3 else Vector((0, -1, 0)))


def camera_hold_matrix(L):
    grip, _, _ = aim_targets(L)
    m = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))  # X=+X, Y=+Z(up), Z=-Y
    m.translation = grip
    return m


def ride_lean(P, L):
    """Pick the forward lean so the hands can reach the grips."""
    grips = grip_positions()
    reach = (L["upper_len"] + L["fore_len"]) * 0.90
    best = 42.0
    for lean in range(10, 46, 2):
        P.clear()
        _ride_body(P, L, lean, 0.0)
        P.upd()
        sh = P.bone_head("upper_arm_r")
        if (grips["r"] - sh).length <= reach:
            best = lean
            break
    P.clear()
    return best


def _ride_body(P, L, lean, w):
    seat = BIKE["seat"]
    H = L["H"]
    hips_target = Vector((0.0, seat.y + 0.03, seat.z + 0.045 * H + 0.012 * math.sin(2 * w)))
    P.loc("hips", hips_target - L["hips"])
    P.rot("hips", rx=-lean * 0.40, ry=2.5 * math.sin(w), rz=-3.0 * math.sin(w))
    P.rot("spine", rx=-lean * 0.35, ry=-1.5 * math.sin(w), rz=2.0 * math.sin(w))
    P.rot("chest", rx=-lean * 0.25, rz=2.0 * math.sin(w))
    P.rot("neck", rx=lean * 0.45)
    P.rot("head", rx=lean * 0.55 - 2.0 + 1.5 * math.sin(2 * w + 0.5), rz=1.5 * math.sin(w))


def make_pose_ride(P, L, lean):
    grips = grip_positions()
    H = L["H"]

    def pose_ride(u, t):
        w = TAU * u
        _ride_body(P, L, lean, w)
        for s in ("l", "r"):
            P.limb("shoulder", s, out=0.0, tw=-6.0)
        P.upd()
        # arms to the grips
        for s, sx in (("l", -1.0), ("r", 1.0)):
            wrist = grips[s] + Vector((sx * 0.005 * H, -0.045 * H, 0.02 * H))
            P.ik2("upper_arm_" + s, "forearm_" + s, wrist, Vector((sx * 1.0, -0.2, -0.8)), z_hint_sign=+1.0)
            P.set_dir("hand_" + s, Vector((sx * 0.1, 0.85, -0.5)), Vector((0, 0.0, 1.0)))
        # legs to the pedals
        for s, sx in (("l", -1.0), ("r", 1.0)):
            ang = w
            ped = pedal_position(s, ang)
            ankle = ped + Vector((sx * (L["hip_x"] - BIKE["pedal_x"]), -0.045 * H, 0.0125 + L["z_ankle"]))
            P.ik2("thigh_" + s, "shin_" + s, ankle, Vector((0.0, 1.0, 0.35)), z_hint_sign=-1.0)
            # foot stays roughly level, toes dip a little at the bottom of the stroke
            a = ang + (math.pi if s == "l" else 0.0)
            dip = -0.25 * math.sin(a) - 0.1
            P.set_dir("foot_" + s, Vector((0.0, 1.0, -0.38 + dip)), Vector((0, 0, 1)))

    return pose_ride


# --------------------------------------------------------------------------
def build_all(arm_obj, layout):
    """Create every action on `arm_obj`; returns {name: (action, frames)}."""
    P = Poser(arm_obj, layout)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    out = {}
    for name, seconds, loop in ANIMS:
        frames = int(round(seconds * FPS))
        act = _new_action(arm_obj, name, frames)
        if name == "idle":
            _sample(P, act, frames, lambda u, t: pose_idle(P, u, t), step=3, loop=True)
        elif name == "walk":
            _sample(P, act, frames, lambda u, t: pose_walk(P, u, t), step=2, loop=True)
        elif name == "run":
            _sample(P, act, frames, lambda u, t: pose_run(P, u, t), step=1, loop=True)
        elif name == "phone":
            _sample(P, act, frames, lambda u, t: pose_phone(P, u, t), step=3, loop=True)
        elif name == "wave":
            _sample(P, act, frames, lambda u, t: pose_wave(P, u, t), step=2, loop=False)
        elif name == "stumble":
            _sample(P, act, frames, lambda u, t: pose_stumble(P, u, t), step=2, loop=False)
        elif name == "aim_camera":
            _sample(P, act, frames, lambda u, t: pose_aim(P, u, t), step=3, loop=False)
        elif name == "ride":
            lean = ride_lean(P, layout)
            _sample(P, act, frames, make_pose_ride(P, layout, lean), step=2, loop=True)
        _finish_action(arm_obj, act, loop)
        out[name] = (act, frames)
    bpy.ops.object.mode_set(mode="OBJECT")
    return out


def orient_camera_hold_from_aim(arm_obj, layout, actions):
    """Set the camera_hold rest orientation from the aim_camera hold frame."""
    act, frames = actions["aim_camera"]
    ad = arm_obj.animation_data
    ad.action = act
    bpy.context.scene.frame_set(frames)
    bpy.context.view_layer.update()
    rig.orient_camera_hold(arm_obj, camera_hold_matrix(layout))
    ad.action = None
    bpy.context.scene.frame_set(0)
    rig.clear_pose(arm_obj)
    bpy.context.view_layer.update()
