"""The animation set (ASSET_SPEC.md): in place, 30 fps.  Loops start and
end on the same pose; one-shots are noted.  Every clip is a function of the
normalised time u in [0, 1] (and seconds t) that builds a Pose, so overlap
(delayed phases down the chains), weight shift, arcs and anticipation are
written directly into the motion.  Feet are planted with IK on the heel or
the ball; the ground check reports any sole below the floor.

Personality (CharSpec.style): energy, swagger, weight, fem (hip sway),
age; walk_strut is Aria's catwalk, Dirk's walk is a swagger, the
bodyguard's is heavy and the tourists hold phones up in phone_photo."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from . import anim as A
from .anim import V, ease, keyframes, lerp, pulse, smooth, ss, wave

TAU = 2 * math.pi
PI = math.pi


# ---------------------------------------------------------------------------
# style
# ---------------------------------------------------------------------------
class Style:
    def __init__(self, d, H):
        self.energy = d.get("energy", 1.0)
        self.swagger = d.get("swagger", 0.0)
        self.weight = d.get("weight", 1.0)
        self.fem = d.get("fem", 0.0)
        self.age = d.get("age", "adult")
        self.kid = 1.0 if self.age in ("kid", "teen") else 0.0
        self.H = H
        self.walk_period = d.get("walk_period", 1.0 + 0.12 * (self.weight - 1.0))
        self.stride = d.get("stride", 0.80 * H)            # metres per cycle (two steps)
        self.arm_swing = d.get("arm_swing", 1.0)
        self.posture = d.get("posture", 0.0)              # + chest out / chin up, - slouch
        self.bounce = d.get("bounce", 1.0)


# ---------------------------------------------------------------------------
# building blocks
# ---------------------------------------------------------------------------
class Body:
    """Rest geometry of the legs for planting feet."""

    def __init__(self, rig):
        self.rig = rig
        L = rig.L
        self.L = L
        j = L.j
        self.A0 = {s: V(j["ankle_" + s]) for s in "lr"}
        self.B0 = {s: V(j["ball_" + s]) for s in "lr"}
        self.T0 = {s: V(j["toe_" + s]) for s in "lr"}
        self.Hl0 = {s: Vector((j["ankle_" + s][0], j["heel_" + s][1], 0.0)) for s in "lr"}
        self.B0g = {s: Vector((self.B0[s].x, self.B0[s].y, 0.0)) for s in "lr"}
        self.hipz = V(j["hips"]).z
        self.leg_len = (V(j["hipj_l"]) - V(j["knee_l"])).length + (V(j["knee_l"]) - V(j["ankle_l"])).length


def foot(P, body, side, offset=(0, 0, 0), pitch=0.0, yaw=0.0, roll=0.0, pole=None, toe_bend=None):
    """Plant one foot: offset moves the foot on the ground (armature
    space), pitch > 0 lifts the toes (pivot on the heel), pitch < 0 lifts
    the heel (pivot on the ball); the toes stay flat on the ground while
    the heel is up unless toe_bend is given."""
    s = "Left" if side == "l" else "Right"
    rig = P.rig
    off = V(offset)
    th = math.radians(pitch)
    Ry = Matrix.Rotation(math.radians(yaw), 3, "Z")
    Rp = Matrix.Rotation(th, 3, "X")
    Rr = Matrix.Rotation(math.radians(roll), 3, "Y")
    A0, B0, Hl0 = body.A0[side], body.B0g[side], body.Hl0[side]
    piv = B0 if th < 0 else Hl0
    R = Ry @ Rp @ Rr
    # pivot point moved/yawed (about the rest ankle) with the foot
    piv_w = Ry @ (piv - A0) + A0 + off
    ankle = piv_w + R @ (A0 - piv)
    if pole is None:
        pole = Ry @ Vector((0.0, 1.0, 0.0))
    P.ik2(s + "UpperLeg", s + "LowerLeg", ankle, pole)
    P.set_global_rot(s + "Foot", R @ rig.R[s + "Foot"])
    if toe_bend is not None:
        P.set_global_rot(s + "Toes", Ry @ Matrix.Rotation(math.radians(toe_bend), 3, "X") @ Rr @ rig.R[s + "Toes"])
    elif th < 0:
        P.set_global_rot(s + "Toes", Ry @ rig.R[s + "Toes"])
    return ankle


def relax_arms(P, st, u=0.0, down=33.0, bend=12.0, sway=1.0, fwd=4.0, hand="relaxed"):
    for side, ph in (("l", 0.0), ("r", 0.5)):
        P.limb("UpperArm", side, rx=fwd + 1.5 * sway * wave(u, 1, ph), out=-down)
        P.limb("LowerArm", side, rx=bend + 2.0 * sway * wave(u, 1, ph + 0.1))
        P.limb("Hand", side, rx=3.0)
        P.hand_shape(side, hand)


def breathe(P, st, u, amt=1.0, cycles=1):
    b = 0.5 + 0.5 * wave(u, cycles, -0.25)
    P.rot("Chest", rx=-0.8 * amt * b)
    P.rot("UpperChest", rx=-1.2 * amt * b)
    for side in "lr":
        P.limb("Shoulder", side, out=1.2 * amt * b)
    return b


def posture(P, st, extra=0.0):
    p = st.posture + extra
    P.rot("Spine", rx=-1.5 * p)
    P.rot("Chest", rx=2.5 * p)
    P.rot("UpperChest", rx=2.0 * p)
    P.rot("Neck", rx=-1.0 * p)
    P.rot("Head", rx=-2.0 * p)


def look(P, yaw=0.0, pitch=0.0, roll=0.0, neck=0.4):
    """Head turn split between neck and head; yaw + = to the character's
    left, pitch + = look up."""
    P.rot("Neck", rx=pitch * neck, rz=yaw * neck, ry=roll * neck)
    P.rot("Head", rx=pitch * (1 - neck), rz=yaw * (1 - neck), ry=roll * (1 - neck))


def stand(P, st, body, u, sway=1.0, weight_shift=0.0, width=0.0):
    """Idle stance with feet planted, gentle hip sway over one leg."""
    H = st.H
    w = TAU * u
    sh = weight_shift
    P.move((0.010 * H * sway * math.sin(w) + sh * 0.018 * H, 0.0, -0.004 * H - abs(sh) * 0.006 * H + 0.002 * H * math.cos(2 * w)))
    P.rot("Hips", ry=(2.0 * sway * math.sin(w) + sh * 4.0), rz=1.2 * sway * math.sin(w + 0.4))
    P.rot("Spine", ry=-(1.2 * sway * math.sin(w + 0.3) + sh * 2.5))
    P.rot("Chest", ry=-(0.6 * sway * math.sin(w + 0.6) + sh * 1.2), rz=-0.8 * sway * math.sin(w + 0.7))
    foot(P, body, "l", (-width, 0, 0), yaw=-4.0)
    foot(P, body, "r", (width, 0, 0), yaw=4.0)


# ---------------------------------------------------------------------------
# locomotion
# ---------------------------------------------------------------------------
def gait(P, st, body, u, kind="walk"):
    """Walk-family cycle in place.  kind: walk | strut | run | jog | bags | dog"""
    H = st.H
    run = kind in ("run", "jog")
    stance = 0.38 if kind == "run" else (0.44 if kind == "jog" else 0.62)
    L = st.stride * (2.6 if kind == "run" else (1.9 if kind == "jog" else 1.0))
    if kind == "strut":
        L *= 1.08
    lift = (0.11 if kind == "run" else 0.085 if kind == "jog" else 0.055) * H
    sw = st.swagger
    fem = st.fem
    bob = (0.030 if run else 0.014 * st.bounce) * H
    w = TAU * u
    # hips: lowest just after heel strike, highest at mid stance
    zb = -bob * 0.5 - bob * 0.5 * math.cos(2 * w + (0.6 if not run else -0.2))
    if run:
        zb = -bob * 0.4 + bob * 0.6 * math.cos(2 * w - 0.9) - 0.025 * H
    sway_x = (0.010 + 0.020 * fem + 0.010 * sw) * H * math.sin(w + 0.35)
    if kind == "strut":
        sway_x = 0.030 * H * math.sin(w + 0.35)
    P.move((sway_x, 0.0, zb - (0.012 if not run else 0.0) * H))
    yaw_h = (5.0 + 3.0 * sw + (2.0 if kind == "strut" else 0)) * math.sin(w)
    roll_h = (3.0 + 4.0 * fem + (5.0 if kind == "strut" else 0) + 1.5 * sw) * math.sin(w + 0.3)
    lean = -(10.0 if kind == "run" else 6.0 if kind == "jog" else 2.0) - (1.5 * st.kid if not run else 0)
    P.rot("Hips", rx=lean * 0.25, ry=roll_h, rz=-yaw_h)
    P.rot("Spine", rx=lean * 0.4 + 1.2 * math.cos(2 * w), ry=-roll_h * 0.5, rz=yaw_h * 0.55)
    chest_yaw = (yaw_h * (1.2 + 0.9 * sw)) if kind != "strut" else yaw_h * 0.4
    P.rot("Chest", rx=lean * 0.25 + 0.8 * math.cos(2 * w + 0.5), ry=-roll_h * 0.35 - sw * 2.0 * math.sin(w + 0.4),
          rz=chest_yaw * 0.6)
    P.rot("UpperChest", rz=chest_yaw * 0.4, ry=-sw * 2.5 * math.sin(w + 0.5))
    posture(P, st, extra=(0.8 if kind == "strut" else 0.0) + 0.6 * sw)
    # head steady with a small delayed nod
    P.rot("Neck", rx=-lean * 0.35 + 0.8 * math.cos(2 * w + 1.2), rz=-yaw_h * 0.35)
    P.rot("Head", rx=-lean * 0.35 + 1.0 * math.cos(2 * w + 1.5), rz=-yaw_h * 0.45 - (chest_yaw - yaw_h) * 0.3,
          ry=roll_h * -0.4)
    # legs
    for side, ph in (("l", 0.0), ("r", 0.5)):
        sx = -1.0 if side == "l" else 1.0
        p = (u + ph) % 1.0
        cross = 0.0
        if kind == "strut":
            cross = -sx * 0.045 * H       # feet land on (across) the centre line
        elif sw > 0:
            cross = sx * 0.012 * H * sw
        if p < stance:
            k = p / stance
            y = L * 0.5 * (stance) * (1 - 2 * k)       # +front to -back
            z = 0.0
            # heel strike -> flat -> heel off -> toe off
            pitch = keyframes(k, [(0.0, 14.0 if not run else 4.0), (0.12, 0.0), (0.62, 0.0), (1.0, -42.0 if run else -36.0)])
            if run:
                pitch = keyframes(k, [(0.0, 2.0), (0.2, 0.0), (0.55, -6.0), (1.0, -45.0)])
        else:
            k = (p - stance) / (1 - stance)
            y = -L * 0.5 * stance + L * stance * smooth(k) * 1.0
            y = L * 0.5 * stance * (2 * smooth(k) - 1)
            z = lift * math.sin(PI * min(1.0, k * 1.08)) ** 1.3
            pitch = keyframes(k, [(0.0, -40.0 if not run else -50.0), (0.35, -12.0), (0.75, 4.0), (1.0, 14.0 if not run else 4.0)])
        yaw = sx * (6.0 + 6.0 * sw) if kind != "strut" else sx * 8.0
        foot(P, body, side, (cross, y, z), pitch=pitch, yaw=yaw)
    # arms: opposite the legs, overlapping behind the shoulders
    bags = kind == "bags"
    dog = kind == "dog"
    for side, ph in (("l", 0.0), ("r", 0.5)):
        p = (u + ph) % 1.0
        swing = -math.sin(TAU * p - 0.25)
        amp = (34.0 if run else 22.0) * st.arm_swing * (0.5 if bags else 1.0)
        if kind == "strut":
            amp = 12.0
        if st.weight > 1.25 and not run:
            amp *= 0.6
        out = -(28.0 if not run else 18.0) + 6.0 * sw + 4.0 * st.weight
        if kind == "strut":
            out = -24.0
        bend = (78.0 if kind == "run" else 62.0 if kind == "jog" else 14.0) + (10.0 if run else 6.0) * (0.5 + 0.5 * swing)
        if dog and side == "r":
            P.limb("UpperArm", side, rx=26.0, out=-26.0)
            P.limb("LowerArm", side, rx=32.0 + 3.0 * math.sin(TAU * u * 2))
            P.limb("Hand", side, rx=-10.0)
            P.hand_shape(side, "fist", 0.9)
            continue
        if bags:
            P.limb("UpperArm", side, rx=4.0 + 8.0 * swing, out=-30.0)
            P.limb("LowerArm", side, rx=6.0 + 4.0 * swing)
            P.limb("Hand", side, rx=0.0)
            P.hand_shape(side, "grip")
            continue
        if run:
            # running: upper arms close to the body swinging fore and aft, elbows at about a right
            # angle, the forearms in line with the body and the loose fists coming in a little in
            # front (posed by direction: the elbow bend stacked on the A-pose rest threw the
            # forearms out sideways)
            sx = -1.0 if side == "l" else 1.0
            P.limb("Shoulder", side, rx=3.0 * swing, out=1.0 * abs(swing))
            a = math.radians(amp * swing * 0.9 + 4.0)
            upper = Matrix.Rotation(a, 3, "X") @ Vector((sx * 0.2, 0.0, -1.0)).normalized()
            fold = math.radians(84.0 if kind == "run" else 76.0) + math.radians(8.0) * (0.5 + 0.5 * swing)
            fore = Matrix.Rotation(a + fold, 3, "X") @ Vector((-sx * 0.16, 0.0, -1.0)).normalized()
            s_ = "Left" if side == "l" else "Right"
            P.aim(s_ + "UpperArm", upper)
            P.aim(s_ + "LowerArm", fore)
            P.limb("Hand", side, rx=4.0 + 6.0 * math.sin(TAU * p - 0.9))
            P.hand_shape(side, "fist", 0.55)
            continue
        P.limb("UpperArm", side, rx=amp * swing + 2.0, out=out, tw=4.0 * sw)
        P.limb("LowerArm", side, rx=bend)
        P.limb("Hand", side, rx=6.0 + 8.0 * math.sin(TAU * p - 0.9), out=(6.0 if kind == "strut" else 0.0))
        P.hand_shape(side, "open" if kind == "strut" else "relaxed", 1.0)
        P.limb("Shoulder", side, rx=3.0 * swing, out=1.5 * abs(swing))


# ---------------------------------------------------------------------------
# clips
# ---------------------------------------------------------------------------
def c_idle(P, st, b, u, t):
    stand(P, st, b, u, sway=1.0 / max(st.weight, 0.7))
    breathe(P, st, u, 1.2)
    posture(P, st)
    relax_arms(P, st, u)
    look(P, yaw=5.0 * math.sin(TAU * u + 0.8) * st.energy, pitch=1.0 * math.sin(TAU * u * 2 + 0.3))


def c_idle_bored(P, st, b, u, t):
    """Weight on one leg, slumped, a sigh and a look around, toe tap."""
    sigh = pulse(u, 0.15, 0.32, 0.40, 0.62)
    P.move((0, 0, -0.010 * st.H * sigh))
    stand(P, st, b, 0.0, sway=0.3, weight_shift=-1.0, width=0.0)
    P.rot("Spine", rx=4.0 + 3.0 * sigh)
    P.rot("Chest", rx=3.0 + 4.0 * sigh)
    breathe(P, st, u, 0.8 + 1.8 * sigh)
    P.rot("UpperChest", rx=-3.0 * sigh)
    relax_arms(P, st, u, down=36.0, bend=16.0, sway=0.6)
    look(P, yaw=keyframes(u, [(0, 0.0), (0.55, 0.0), (0.68, 28.0), (0.86, 28.0), (1.0, 0.0)]),
         pitch=-6.0 - 4.0 * sigh + 6.0 * pulse(u, 0.6, 0.7, 0.85, 0.95), roll=-6.0)
    # toe tap on the free (right) foot
    tap = max(0.0, math.sin(TAU * u * 4)) * pulse(u, 0.05, 0.1, 0.45, 0.5)
    foot(P, b, "r", (0.02 * st.H, 0.03 * st.H, 0), pitch=14.0 * tap, yaw=14.0)


def c_walk(P, st, b, u, t):
    gait(P, st, b, u, "walk")


def c_walk_strut(P, st, b, u, t):
    gait(P, st, b, u, "strut")


def c_run(P, st, b, u, t):
    gait(P, st, b, u, "run")


def c_jog(P, st, b, u, t):
    gait(P, st, b, u, "jog")


def c_carry_bags(P, st, b, u, t):
    gait(P, st, b, u, "bags")
    P.rot("Chest", rx=-2.0)


def c_walk_dog(P, st, b, u, t):
    gait(P, st, b, u, "dog")
    look(P, yaw=-6.0, pitch=-10.0)


def c_wave(P, st, b, u, t):
    """One-shot: anticipation dip, arm up with overshoot, three waves, settle."""
    T = 1.6
    up = keyframes(t, [(0.0, 0.0), (0.12, -0.08), (0.42, 1.06), (0.52, 1.0), (1.28, 1.0), (1.6, 0.0)])
    stand(P, st, b, t / T, sway=0.3, weight_shift=0.4 * min(up, 1.0))
    breathe(P, st, t / T, 1.0)
    posture(P, st, 0.6 * up)
    w = math.sin(TAU * 2.4 * max(0.0, t - 0.42)) * pulse(t, 0.42, 0.5, 1.15, 1.3)
    P.limb("UpperArm", "l", rx=4.0, out=-33.0)
    P.limb("LowerArm", "l", rx=14.0)
    P.hand_shape("l", "relaxed")
    P.limb("Shoulder", "r", out=12.0 * up)
    P.limb("UpperArm", "r", rx=20.0 * up, out=-33.0 + 150.0 * up)
    P.limb("LowerArm", "r", rx=35.0 * up)
    P.limb("Hand", "r", out=18.0 * w * up - 8.0 * up, rx=-10.0 * up)
    P.hand_shape("r", "open", min(1.0, up))
    P.rot("Chest", ry=-5.0 * up, rz=6.0 * up)
    look(P, yaw=6.0 * up, pitch=5.0 * up, roll=-6.0 * up)


def c_point(P, st, b, u, t):
    """Point at something with emphasis beats (loop)."""
    beat = 0.5 + 0.5 * math.cos(TAU * u * 2)
    stand(P, st, b, u, sway=0.4, weight_shift=0.5)
    breathe(P, st, u, 1.0)
    P.rot("Chest", rz=12.0, ry=-3.0)
    P.limb("Shoulder", "r", rx=6.0, out=6.0)
    P.limb("UpperArm", "r", rx=70.0 + 6.0 * beat, out=-8.0)
    P.limb("LowerArm", "r", rx=8.0 + 6.0 * beat)
    P.limb("Hand", "r", rx=-6.0)
    P.hand_shape("r", "point")
    P.limb("UpperArm", "l", rx=6.0, out=-30.0)
    P.limb("LowerArm", "l", rx=40.0)
    P.hand_shape("l", "relaxed")
    look(P, yaw=10.0, pitch=4.0 + 2.0 * beat)


def c_cheer(P, st, b, u, t):
    """Two fist-pump jumps per loop with squash, stretch and overlap."""
    ph = (u * 2) % 1.0
    H = st.H
    crouch = keyframes(ph, [(0.0, 0.0), (0.18, 1.0), (0.32, -0.6), (0.55, -0.9), (0.72, 0.5), (0.86, 0.15), (1.0, 0.0)])
    air = max(0.0, math.sin(PI * min(1.0, max(0.0, (ph - 0.30) / 0.42))))
    P.move((0, 0, -0.050 * H * max(crouch, 0) + 0.07 * H * air - 0.02 * H * max(-crouch, 0) * 0.0))
    P.rot("Hips", rx=10.0 * max(crouch, 0))
    P.rot("Spine", rx=-8.0 * max(crouch, 0) + 4.0 * air)
    P.rot("Chest", rx=-6.0 * max(crouch, 0) + 6.0 * air)
    for side in "lr":
        foot(P, b, side, (0, 0, 0.07 * H * air * 0.85), pitch=-18.0 * air, yaw=(-6 if side == "l" else 6))
    arm = keyframes(ph, [(0.0, 0.2), (0.18, 0.0), (0.38, 1.0), (0.6, 1.0), (0.85, 0.4), (1.0, 0.2)])
    for side in "lr":
        P.limb("Shoulder", side, out=14.0 * arm)
        P.limb("UpperArm", side, rx=25.0 * arm, out=-30.0 + 150.0 * arm)
        P.limb("LowerArm", side, rx=60.0 - 30.0 * arm)
        P.hand_shape(side, "fist")
    look(P, pitch=10.0 * arm + 4.0 * air)


def c_stumble(P, st, b, u, t):
    """One-shot: toe catches, lurch forward with flailing arms, catch step,
    recover; the planted foot never slides."""
    H = st.H
    lurch = keyframes(t, [(0.0, 0.0), (0.18, 1.0), (0.45, 0.85), (0.75, 0.15), (1.0, -0.12), (1.4, 0.0)])
    P.move((0.0, 0.10 * H * lurch, -0.06 * H * max(lurch, 0)))
    P.rot("Hips", rx=-10.0 * lurch)
    P.rot("Spine", rx=-14.0 * lurch)
    P.rot("Chest", rx=-10.0 * lurch, rz=6.0 * math.sin(TAU * t * 1.5) * pulse(t, 0.1, 0.2, 0.6, 0.8))
    look(P, pitch=12.0 * lurch, yaw=-8.0 * pulse(t, 0.2, 0.4, 0.6, 0.9))
    # left foot planted; right foot catches the fall with a big step
    foot(P, b, "l", (0, 0, 0), pitch=-24.0 * ss(0.1, 0.4, t) * (1 - ss(0.8, 1.1, t)), yaw=-4)
    step = keyframes(t, [(0.0, 0.0), (0.12, -0.05), (0.42, 0.36), (1.0, 0.36), (1.3, 0.0)])
    liftr = 0.07 * H * math.sin(PI * min(1, max(0, (t - 0.08) / 0.34))) + 0.05 * H * math.sin(PI * min(1, max(0, (t - 0.95) / 0.35)))
    pitch_r = keyframes(t, [(0.0, 0.0), (0.12, -25.0), (0.32, 10.0), (0.45, 0.0), (0.95, 0.0), (1.1, -20.0), (1.3, 0.0)])
    foot(P, b, "r", (0, step * st.stride * 0.5, liftr), pitch=pitch_r, yaw=6)
    fl = math.sin(TAU * t * 2.2) * pulse(t, 0.12, 0.25, 0.7, 0.95)
    for side, sg in (("l", 1), ("r", -1)):
        P.limb("UpperArm", side, rx=40.0 * lurch + 18.0 * fl * sg, out=-30.0 + 55.0 * lurch)
        P.limb("LowerArm", side, rx=25.0 + 20.0 * lurch)
        P.hand_shape(side, "open", lurch)


def c_aim_camera(P, st, b, u, t, rig=None):
    """One-shot into a hold: lift the camera to the right eye; the last
    frame is the hold pose with the camera at the eye (camera_hold)."""
    k = keyframes(u, [(0.0, 0.0), (0.25, 0.30), (0.75, 1.03), (1.0, 1.0)])
    kk = min(1.0, k)
    P.move((0, 0, -0.008 * st.H * kk))
    stand(P, st, b, 0.0, sway=0.0, weight_shift=-0.3 * kk)
    P.rot("Spine", rx=-3.0 * kk, rz=4.0 * kk)
    P.rot("Chest", rx=-2.0 * kk, rz=4.0 * kk)
    look(P, pitch=-2.0 * kk, yaw=-6.0 * kk)
    rig = P.rig
    Hh = rig.built.head
    eye = V(Hh.lm["eye_r"])
    # camera: the viewfinder at the right eye, lens along the head's forward
    G = P.fk()
    head_m = G["Head"] @ rig.rest["Head"].inverted()
    eye_w = head_m @ eye
    fwd = (head_m.to_3x3() @ Vector((0, 1, 0))).normalized()
    up = (head_m.to_3x3() @ Vector((0, 0, 1))).normalized()
    right = fwd.cross(up)
    e2g = A.EYEPIECE_FROM_GRIP
    front = Hh.lm["eye_rad"] + 0.014          # the eyepiece rests just in front of the eye
    grip = eye_w - right * e2g[0] - fwd * (e2g[1] - front) - up * e2g[2]
    target = A.prop_frame(grip, fwd, up)
    rest_r = rig.rest["RightHand"]
    # interpolate the right hand from its relaxed place to the grip
    P0 = rig.new_pose()
    stand(P0, st, b, 0.0, sway=0.0)
    relax_arms(P0, st, 0.0)
    G0 = P0.fk()
    grip0 = G0["RightHand"] @ rig.grip_rel
    Mt = Matrix(target)
    pos = grip0.translation.lerp(Mt.translation, kk) + Vector((0, 0.05 * st.H * math.sin(PI * kk), 0))
    q = grip0.to_quaternion().slerp(Mt.to_quaternion(), kk)
    Mi = q.to_matrix().to_4x4()
    Mi.translation = pos
    P.place_hand_for_prop("r", Mi, Vector((1.0, -0.6, -1.0)))
    P.hand_shape("r", "grip", 0.9 * kk)
    # left hand cradles the lens
    lens = Mt.translation + fwd * 0.075 - right * 0.050 - up * 0.045
    G0l = G0["LeftHand"] @ rig.grip_rel_l
    pos_l = G0l.translation.lerp(lens, kk)
    Ml = A.prop_frame(pos_l, Vector((0.6, 0.6, 0.0)).normalized().lerp(Vector((1, 0.3, 0.4)).normalized(), kk), Vector((0, 0, 1)))
    ql = G0l.to_quaternion().slerp(Ml.to_quaternion(), kk)
    Mlm = ql.to_matrix().to_4x4()
    Mlm.translation = pos_l
    P.place_hand_for_prop("l", Mlm, Vector((-1.0, -0.5, -1.0)))
    P.hand_shape("l", "grip", 0.6 * kk)


# ---------------------------------------------------------------------------
# hand placement helpers
# ---------------------------------------------------------------------------
def orient_hand(P, side, a_rest, a_world, s_rest, s_world):
    """Rotate the hand so the rest-space vector a_rest points along a_world
    and s_rest as close as possible to s_world."""
    def frame(a, s):
        a = V(a).normalized()
        s = V(s)
        s = (s - a * s.dot(a)).normalized()
        return Matrix((a, s, a.cross(s))).transposed()
    M = frame(a_world, s_world) @ frame(a_rest, s_rest).inverted()
    b = ("Left" if side == "l" else "Right") + "Hand"
    P.set_global_rot(b, M @ P.rig.R[b])


def hand_to(P, side, wrist, pole):
    s = "Left" if side == "l" else "Right"
    P.ik2(s + "UpperArm", s + "LowerArm", wrist, pole)


def head_frame(P):
    """Armature-space transform of the head now relative to rest (4x4)."""
    rig = P.rig
    return P.fk()["Head"] @ rig.rest["Head"].inverted()


def prop_at(P, side, pos, forward, up, pole, blend=1.0, P0=None):
    """Put the hand's grip (camera_hold frame) at a prop frame; blend from
    the relaxed hand (P0 pose) when blend < 1."""
    Mt = A.prop_frame(pos, forward, up)
    if blend < 1.0 and P0 is not None:
        rel = P.rig.grip_rel if side == "r" else P.rig.grip_rel_l
        G0 = P0.fk()[("Right" if side == "r" else "Left") + "Hand"] @ rel
        q = G0.to_quaternion().slerp(Mt.to_quaternion(), blend)
        M = q.to_matrix().to_4x4()
        M.translation = G0.translation.lerp(Mt.translation, blend)
        Mt = M
    P.place_hand_for_prop(side, Mt, V(pole))


def prop_at_xy(P, side, pos, x_axis, y_axis, pole):
    """Grip frame from its X and Y axes (Z = X x Y).  Phones and maps:
    X = the back of the phone (the screen faces -X), Y = the long axis."""
    x = V(x_axis).normalized()
    y = V(y_axis)
    y = (y - x * y.dot(x)).normalized()
    z = x.cross(y)
    M = Matrix((x, y, z)).transposed().to_4x4()
    M.translation = V(pos)
    P.place_hand_for_prop(side, M, V(pole))


def relaxed_pose(rig, st, b):
    P0 = rig.new_pose()
    stand(P0, st, b, 0.0, sway=0.0)
    relax_arms(P0, st, 0.0)
    return P0


def ear_point(P, side, out=0.02, fwd=0.03, down=-0.01):
    Hh = P.rig.built.head
    hf = head_frame(P)
    e = V(Hh.lm["ear_" + side])
    sx = -1.0 if side == "l" else 1.0
    return hf @ (e + Vector((sx * out, fwd, down))), hf


def mouth_point(P, fwd=0.05):
    Hh = P.rig.built.head
    hf = head_frame(P)
    return hf @ (V(Hh.lm["mouth"]) + Vector((0, fwd, -0.01))), hf


def phone_at_ear(P, st, side="r", wobble=0.0):
    p, hf = ear_point(P, side, out=0.020, fwd=0.030)
    R = hf.to_3x3()
    sx = -1.0 if side == "l" else 1.0
    x_w = R @ Vector((sx * 1.0, 0.0, 0.0))            # back of the phone away from the head
    y_w = R @ Vector((0.0, -0.55, 1.0))               # long axis from the mouth up past the ear
    prop_at_xy(P, side, p + R @ Vector((0, 0.02, -0.045)) + Vector((0, 0, wobble)), x_w, y_w, (sx * 1.0, -0.2, -1.0))
    P.hand_shape(side, "grip", 0.7)


def phone_in_front(P, st, side="r", dist=0.30, height=-0.10, tilt=0.35, lateral=0.05, both=False):
    Hh = P.rig.built.head
    hf = head_frame(P)
    R = hf.to_3x3()
    eye = hf @ V((Hh.lm["eye_l"] + Hh.lm["eye_r"]) * 0.5)
    sx = -1.0 if side == "l" else 1.0
    pos = eye + R @ Vector((sx * lateral, dist, height))
    x_w = (pos - eye).normalized()                    # the screen faces the eyes
    y_w = R @ Vector((0, -tilt, 1.0))
    prop_at_xy(P, side, pos, x_w, y_w, (sx * 0.8, -0.5, -1.0))
    P.hand_shape(side, "grip", 0.6)
    if both:
        o = "l" if side == "r" else "r"
        osx = -sx
        z_w = x_w.cross((y_w - x_w * y_w.dot(x_w)).normalized())
        tgt = pos - z_w * 0.07 + Vector((0, 0, -0.01))
        hand_to(P, o, tgt - x_w * 0.02 - Vector((0, 0, 0.05)), (osx * 1.0, -0.4, -1.0))
        h = P.rig.built.hands[o]
        orient_hand(P, o, h.R[:, 2], y_w * 0.6 + z_w * 0.5 * osx * sx, h.R[:, 0], -x_w)
        P.hand_shape(o, "grip", 0.5)
    return pos


def hip_hand(P, st, side):
    """Hand on the hip, elbow out."""
    L = P.rig.L
    sx = -1.0 if side == "l" else 1.0
    H = st.H
    tgt = Vector((sx * (L.bp.pelvis_w * 1.15 + 0.012) * H, 0.012 * H, L.z_waist - 0.015 * H))
    hand_to(P, side, tgt + Vector((sx * 0.02 * H, 0.0, 0.035 * H)), (sx * 1.0, -0.6, 0.1))
    h = P.rig.built.hands[side]
    orient_hand(P, side, h.R[:, 2], Vector((-sx * 0.3, 0.25, -1.0)), h.R[:, 0], Vector((-sx * 1.0, 0.0, 0.0)))
    P.hand_shape(side, "flat", 0.8)


# ---------------------------------------------------------------------------
# phone, selfie, photo, coffee
# ---------------------------------------------------------------------------
def c_phone(P, st, b, u, t):
    stand(P, st, b, u, sway=0.6, weight_shift=0.35 * math.sin(TAU * u))
    breathe(P, st, u, 1.0)
    posture(P, st)
    look(P, yaw=-8.0 + 10.0 * math.sin(TAU * u + 0.5), pitch=-4.0 + 3.0 * math.sin(TAU * u * 2), roll=8.0)
    phone_at_ear(P, st, "r", wobble=0.003 * math.sin(TAU * u * 2))
    P.limb("UpperArm", "l", rx=6.0, out=-30.0)
    P.limb("LowerArm", "l", rx=40.0 + 22.0 * pulse(u, 0.25, 0.35, 0.55, 0.7))
    P.limb("Hand", "l", rx=-8.0 * pulse(u, 0.25, 0.35, 0.55, 0.7))
    P.hand_shape("l", "open", pulse(u, 0.25, 0.35, 0.55, 0.7))


def c_phone_argue(P, st, b, u, t):
    """Shouting into the phone: jabbing free hand, pacing weight shifts, head
    pushes forward on each beat."""
    beat = max(0.0, math.sin(TAU * u * 3)) ** 2
    turn = math.sin(TAU * u)
    stand(P, st, b, u, sway=1.2, weight_shift=0.7 * turn)
    breathe(P, st, u, 1.5, cycles=3)
    P.rot("Spine", rx=-4.0 * beat, rz=6.0 * turn)
    P.rot("Chest", rx=-5.0 * beat, rz=6.0 * turn)
    look(P, yaw=-6.0 * turn, pitch=-6.0 * beat + 4.0, roll=10.0)
    phone_at_ear(P, st, "r", wobble=0.006 * beat)
    jab = keyframes((u * 3) % 1.0, [(0.0, 0.2), (0.25, 1.0), (0.4, 0.85), (0.7, 0.3), (1.0, 0.2)])
    P.limb("Shoulder", "l", rx=6.0 * jab)
    P.limb("UpperArm", "l", rx=35.0 + 35.0 * jab, out=-25.0 + 12.0 * jab)
    P.limb("LowerArm", "l", rx=70.0 - 40.0 * jab)
    P.limb("Hand", "l", rx=-15.0 * jab)
    P.hand_shape("l", "point" if jab > 0.6 else "open", 1.0)


def c_selfie(P, st, b, u, t):
    """Arm up and out to the right holding the phone (or Kiki's stick), head
    tilted toward it, a pout and a peace sign; a few pose changes per loop."""
    k = keyframes(u, [(0.0, 0.0), (0.33, 1.0), (0.66, -1.0), (1.0, 0.0)])
    stand(P, st, b, u, sway=0.5, weight_shift=-0.6)
    breathe(P, st, u, 1.0)
    posture(P, st, 0.6)
    P.rot("Chest", rz=-6.0 + 3.0 * k, ry=-3.0)
    look(P, yaw=-10.0 + 4.0 * k, pitch=8.0, roll=12.0 + 4.0 * k)
    rig = P.rig
    Hh = rig.built.head
    G = P.fk()
    C = (G["UpperChest"] @ rig.rest["UpperChest"].inverted()).to_3x3()
    hf = head_frame(P)
    eye = hf @ V((Hh.lm["eye_l"] + Hh.lm["eye_r"]) * 0.5)
    stick = rig.built.spec.style.get("holds") == "stick"
    if stick:
        wrist = eye + C @ Vector((0.24, 0.26, 0.08 + 0.02 * k))
        hand_to(P, "r", wrist, (1.0, -0.2, -1.0))
        h = rig.built.hands["r"]
        a_rest = (Vector(h.R[:, 1]) + Vector(h.R[:, 2]) * 0.25).normalized()
        orient_hand(P, "r", a_rest, (wrist - eye).normalized() + Vector((0, 0, 0.30)), h.R[:, 0], Vector((-1.0, 0.3, 0.0)))
        P.hand_shape("r", "grip", 1.0)
    else:
        pos = eye + C @ Vector((0.26, 0.40, 0.12 + 0.02 * k))
        x_w = (pos - eye).normalized()
        y_w = C @ Vector((0.0, 0.25, 1.0))
        prop_at_xy(P, "r", pos, x_w, y_w, (1.0, -0.3, -1.0))
        P.hand_shape("r", "grip", 0.6)
    # peace sign by the cheek
    pk = pulse(u, 0.1, 0.25, 0.85, 0.97)
    cheek = hf @ V(Hh.P(-0.34, 0.15, -0.08))
    rest_w = V(P.rig.L.j["wrist_l"])
    hand_to(P, "l", rest_w.lerp(cheek + Vector((-0.03, 0.02, -0.07)), pk), (-1.0, -0.3, -1.0))
    h = rig.built.hands["l"]
    if pk > 0.01:
        orient_hand(P, "l", h.R[:, 2], Vector((0.2, 0.1, 1.0)), h.R[:, 0], Vector((0.0, -1.0, 0.0)))
    P.hand_shape("l", "peace", pk)
    P.hand_shape("l", "relaxed", 1 - pk)


def c_phone_photo(P, st, b, u, t):
    """Tourist holding a phone up with both hands at a celebrity: framing,
    zoom pinch, taps."""
    tap = max(0.0, math.sin(TAU * u * 2)) ** 6
    stand(P, st, b, u, sway=0.4, weight_shift=0.2)
    breathe(P, st, u, 0.8)
    P.rot("Spine", rx=2.0)
    P.rot("Chest", rx=-2.0, rz=2.0 * math.sin(TAU * u))
    look(P, yaw=2.0 * math.sin(TAU * u), pitch=6.0)
    phone_in_front(P, st, "r", dist=0.36, height=-0.02 + 0.006 * tap, tilt=0.0, lateral=-0.02, both=True)
    P.curl("r", "Thumb", 12.0 * tap, 18.0 * tap, 10.0 * tap)


def c_sip_coffee(P, st, b, u, t):
    sip = keyframes(u, [(0.0, 0.0), (0.30, 0.0), (0.45, 1.0), (0.62, 1.0), (0.78, 0.0), (1.0, 0.0)])
    stand(P, st, b, u, sway=0.6, weight_shift=0.3)
    breathe(P, st, u, 1.0)
    posture(P, st)
    look(P, yaw=4.0 * math.sin(TAU * u), pitch=-2.0 + 10.0 * sip)
    rig = P.rig
    P0 = relaxed_pose(rig, st, b)
    hold = Vector((0.07 * st.H, 0.11 * st.H, rig.L.z_chest - 0.01 * st.H))
    m, hf = mouth_point(P, fwd=0.07)
    pos = hold.lerp(m + Vector((0.01, 0.0, -0.06)), sip)
    up = Vector((0, 0, 1)).lerp(Vector((0, -0.9, 0.6)).normalized(), sip * 0.8)
    prop_at(P, "r", pos, (0, 1, 0), up, (1.0, -0.4, -1.0))
    P.hand_shape("r", "grip", 0.9)
    P.limb("UpperArm", "l", rx=4.0, out=-30.0)
    P.limb("LowerArm", "l", rx=20.0)
    P.hand_shape("l", "relaxed")


# ---------------------------------------------------------------------------
# celebrity moments
# ---------------------------------------------------------------------------
def c_pose(P, st, b, u, t):
    """Red-carpet pose: hand on hip, weight on the back leg, chin up, a turn
    of the shoulders toward the cameras, holding with small shifts."""
    k = keyframes(u, [(0.0, 0.0), (0.45, 1.0), (0.55, 1.0), (1.0, 0.0)])
    H = st.H
    P.move((0.012 * H, 0, -0.008 * H))
    P.rot("Hips", ry=5.0, rz=-10.0 - 4.0 * k)
    P.rot("Spine", ry=-3.0, rz=8.0 + 3.0 * k)
    P.rot("Chest", rz=10.0 + 3.0 * k, ry=-4.0)
    posture(P, st, 1.2)
    breathe(P, st, u, 0.8)
    foot(P, b, "l", (0.02 * H, 0.05 * H, 0), pitch=-10.0, yaw=-20.0)
    foot(P, b, "r", (0.0, -0.01 * H, 0), yaw=18.0)
    look(P, yaw=-12.0 - 5.0 * k, pitch=7.0, roll=6.0)
    hip_hand(P, st, "r")
    P.limb("UpperArm", "l", rx=8.0, out=-26.0)
    P.limb("LowerArm", "l", rx=18.0 + 10.0 * k)
    P.limb("Hand", "l", rx=-10.0, out=12.0)
    P.hand_shape("l", "open", 0.6)


def c_kiss(P, st, b, u, t):
    """Leaning in to kiss someone in front: arms around their shoulders, head
    tilted, swaying together."""
    H = st.H
    sway = math.sin(TAU * u)
    P.move((0, 0.03 * H, 0.0))
    stand(P, st, b, u, sway=0.5, weight_shift=0.2 * sway)
    P.rot("Spine", rx=-8.0)
    P.rot("Chest", rx=-8.0, rz=2.0 * sway)
    breathe(P, st, u, 0.8)
    look(P, yaw=3.0 * sway, pitch=-2.0, roll=16.0)
    L = P.rig.L
    for side, sx in (("l", -1.0), ("r", 1.0)):
        tgt = Vector((sx * 0.13 * H, 0.15 * H, L.z_sh - 0.05 * H + 0.006 * H * sway))
        hand_to(P, side, tgt, (sx * 0.8, -0.3, -1.0))
        h = P.rig.built.hands[side]
        orient_hand(P, side, h.R[:, 2], Vector((-sx * 0.6, 0.6, 0.2)), h.R[:, 0], Vector((0, 1.0, 0)))
        P.hand_shape(side, "relaxed", 1.0)


def c_argue(P, st, b, u, t):
    """Face to face argument: hands thrown out, pointing, hands on hips;
    head jutting forward on the beats."""
    ph = (u * 2) % 1.0
    beat = keyframes(ph, [(0.0, 0.0), (0.15, 1.0), (0.35, 0.7), (0.55, 0.1), (0.75, 0.8), (1.0, 0.0)])
    H = st.H
    stand(P, st, b, u, sway=1.0, weight_shift=0.5 * math.sin(TAU * u))
    breathe(P, st, u, 1.6, cycles=2)
    P.rot("Spine", rx=-5.0 * beat)
    P.rot("Chest", rx=-4.0 * beat, rz=6.0 * math.sin(TAU * u))
    look(P, pitch=-5.0 * beat, yaw=-4.0 * math.sin(TAU * u))
    if u < 0.5:
        for side, sx in (("l", -1.0), ("r", 1.0)):
            P.limb("UpperArm", side, rx=30.0 + 20.0 * beat, out=-20.0 + 25.0 * beat)
            P.limb("LowerArm", side, rx=60.0 - 30.0 * beat)
            P.limb("Hand", side, rx=-20.0 * beat, out=10.0 * beat)
            P.hand_shape(side, "open", beat)
    else:
        P.limb("UpperArm", "r", rx=55.0 + 15.0 * beat, out=-15.0)
        P.limb("LowerArm", "r", rx=30.0 - 10.0 * beat)
        P.hand_shape("r", "point")
        hip_hand(P, st, "l")


def c_cry(P, st, b, u, t):
    """Sobbing: hands to the face, shoulders heaving, head bowed, knees soft."""
    sob = max(0.0, math.sin(TAU * u * 3)) ** 3
    wipe = pulse(u, 0.55, 0.65, 0.80, 0.92)
    H = st.H
    P.move((0, 0, -0.012 * H - 0.004 * H * sob))
    stand(P, st, b, u, sway=0.4)
    P.rot("Spine", rx=6.0 + 3.0 * sob)
    P.rot("Chest", rx=6.0 + 4.0 * sob)
    for side in "lr":
        P.limb("Shoulder", side, out=4.0 * sob, rx=-3.0)
    look(P, pitch=-16.0 + 4.0 * sob, roll=4.0)
    Hh = P.rig.built.head
    hf = head_frame(P)
    for side, sx in (("l", -1.0), ("r", 1.0)):
        eye = hf @ V(Hh.lm["eye_" + side])
        tgt = eye + (hf.to_3x3() @ Vector((sx * 0.01, 0.07, -0.07)))
        if side == "r":
            tgt = tgt.lerp(hf @ V(Hh.P(0.30, 0.25, -0.05)), wipe)
        hand_to(P, side, tgt - Vector((0, 0.03, 0.07)), (sx * 0.5, -0.4, -1.0))
        h = P.rig.built.hands[side]
        orient_hand(P, side, h.R[:, 2], Vector((-sx * 0.25, 0.25, 1.0)), h.R[:, 0], Vector((0, -1.0, 0.0)))
        P.hand_shape(side, "relaxed", 1.4)


def c_sit(P, st, b, u, t):
    """Seated on a bench/chair (seat 0.46 m), hands on the thighs, breathing,
    a glance around."""
    H = st.H
    rig = P.rig
    L = rig.L
    seat = 0.46
    hip_z = rig.L.j["hips"][2]
    drop = (hip_z - (seat + 0.05 * H))
    P.move((0, -0.06 * H, -drop))
    P.rot("Hips", rx=-6.0)
    P.rot("Spine", rx=4.0)
    P.rot("Chest", rx=2.0)
    breathe(P, st, u, 1.0)
    look(P, yaw=14.0 * keyframes(u, [(0, 0.0), (0.4, 0.0), (0.5, 1.0), (0.7, 1.0), (0.8, 0.0), (1, 0.0)]), pitch=-2.0)
    for side, sx in (("l", -1.0), ("r", 1.0)):
        knee_y = 0.18 * H
        ank = Vector((sx * (L.bp.hip_w + 0.012) * H, knee_y + 0.03 * H, L.z_ankle))
        P.ik2(("Left" if side == "l" else "Right") + "UpperLeg", ("Left" if side == "l" else "Right") + "LowerLeg",
              ank, (0, 1.0, 0.3))
        P.set_global_rot(("Left" if side == "l" else "Right") + "Foot", rig.R[("Left" if side == "l" else "Right") + "Foot"])
        G = P.fk()
        knee = P.tail(("Left" if side == "l" else "Right") + "UpperLeg")
        thigh_mid = P.head(("Left" if side == "l" else "Right") + "UpperLeg").lerp(knee, 0.65)
        hand_to(P, side, thigh_mid + Vector((sx * 0.01 * H, -0.02 * H, 0.04 * H)), (sx * 1.0, -0.5, -0.2))
        h = rig.built.hands[side]
        orient_hand(P, side, h.R[:, 2], Vector((0, 1.0, -0.5)), h.R[:, 0], Vector((0, 0, -1.0)))
        P.hand_shape(side, "relaxed", 1.0)


def c_vend(P, st, b, u, t):
    """Vendor at the cart (counter in front at 0.92 m): reach into the cart,
    tongs and bun, turn, hand it over, wipe the counter."""
    H = st.H
    ph = keyframes(u, [(0.0, 0.0), (0.18, 1.0), (0.32, 1.0), (0.45, 2.0), (0.62, 2.0), (0.72, 3.0), (0.9, 3.0), (1.0, 0.0)])
    stand(P, st, b, u, sway=0.5, weight_shift=0.3 * math.sin(TAU * u))
    breathe(P, st, u, 1.0)
    reach = min(1.0, ph)
    serve = max(0.0, min(1.0, ph - 1.0))
    hand_over = max(0.0, min(1.0, ph - 2.0)) * (1 - max(0.0, min(1.0, ph - 2.6)) * 0)
    wipe = pulse(u, 0.72, 0.76, 0.88, 0.95)
    P.rot("Spine", rx=-6.0 * reach * (1 - serve) - 2.0, rz=-10.0 * hand_over)
    P.rot("Chest", rx=-6.0 * reach * (1 - serve), rz=-8.0 * hand_over)
    look(P, pitch=-18.0 * (1 - hand_over) + 2.0, yaw=-14.0 * hand_over)
    counter = 0.92
    w = math.sin(TAU * u * 6) * wipe
    for side, sx in (("l", -1.0), ("r", 1.0)):
        base = Vector((sx * 0.10 * H, 0.22 * H, counter + 0.05))
        if side == "r":
            tgt = base + Vector((0.0, 0.06 * H * reach, -0.04 * reach + 0.08 * serve))
            tgt = tgt.lerp(Vector((0.18 * H, 0.30 * H, counter + 0.20)), hand_over)
            tgt += Vector((0.04 * w, 0, 0))
        else:
            tgt = base + Vector((0.02, 0.03 * H * reach, -0.03 * reach + 0.06 * serve)) + Vector((-0.03 * w, 0, 0))
        hand_to(P, side, tgt, (sx * 1.0, -0.6, -0.6))
        h = P.rig.built.hands[side]
        orient_hand(P, side, h.R[:, 2], Vector((-sx * 0.2, 1.0, -0.35)), h.R[:, 0], Vector((0, 0, -1.0)))
        P.hand_shape(side, "grip" if (side == "r" and ph < 2.8) else "flat", 0.8)


# ---------------------------------------------------------------------------
# the BMX
# ---------------------------------------------------------------------------
BIKE = None


def bike_geometry():
    """Read the anchors from godot/assets/models/bmx_bike.glb (glTF Y-up ->
    Blender Z-up: (x, y, z) -> (x, -z, y))."""
    global BIKE
    if BIKE is not None:
        return BIKE
    import os
    from . import util as U
    base = os.path.join(os.path.dirname(__file__), "..", "..", "godot", "assets", "models", "bmx_bike")
    path = base + ".gltf" if os.path.exists(base + ".gltf") else base + ".glb"
    js = U.glb_json(path)
    pts = {}
    for n in js["nodes"]:
        t = n.get("translation")
        if t is not None:
            pts[n.get("name")] = Vector((t[0], -t[2], t[1]))
    pl, pr = pts["pedal_l"], pts["pedal_r"]
    bb = (pl + pr) * 0.5 - Vector((0, 0, 0.0125))
    bb.x = 0.0
    crank = ((pr - pl).yz.length) * 0.5
    BIKE = dict(seat=pts["seat_anchor"], grip_l=pts["grip_l"], grip_r=pts["grip_r"], bb=bb, crank=crank,
                pedal_x=abs(pr.x), crank_node=pts.get("crank"))
    return BIKE


def pedal_pos(side, angle):
    B = bike_geometry()
    a = angle + (math.pi if side == "l" else 0.0)
    sx = -1.0 if side == "l" else 1.0
    return Vector((sx * B["pedal_x"], B["bb"].y + B["crank"] * math.cos(a), B["bb"].z - B["crank"] * math.sin(a) + 0.0125))


def _ride_body(P, st, lean, w):
    B = bike_geometry()
    L = P.rig.L
    H = st.H
    push = math.sin(2 * w)
    seat = B["seat"]
    hips0 = V(L.j["hips"])
    P.move(Vector((0.004 * H * math.sin(w), seat.y + 0.035 - hips0.y, seat.z + 0.050 * H + 0.005 * H * abs(push) - hips0.z)))
    P.rot("Hips", rx=-lean * 0.45, ry=3.0 * math.sin(w), rz=-2.0 * math.sin(w))
    P.rot("Spine", rx=-lean * 0.30, ry=-2.0 * math.sin(w))
    P.rot("Chest", rx=-lean * 0.25, rz=2.0 * math.sin(w), ry=-1.5 * math.sin(w))
    look(P, pitch=lean * 0.85 + 2.0 * math.sin(2 * w + 0.6), yaw=1.5 * math.sin(w))


def ride_lean(rig, st):
    B = bike_geometry()
    L = rig.L
    reach = (L.bp.upper_len + L.bp.fore_len) * L.H * 0.93
    for lean in range(10, 60, 2):
        P = rig.new_pose()
        _ride_body(P, st, lean, 0.0)
        sh = P.head("RightUpperArm")
        if (B["grip_r"] - sh).length <= reach:
            return lean
    return 58


def c_ride(P, st, b, u, t):
    """Riding the BMX: one crank revolution per loop (the game scales the
    speed), hips on the seat, hands on the grips, the balls of the feet on
    the pedals, the body rocking with each push."""
    B = bike_geometry()
    rig = P.rig
    L = rig.L
    H = st.H
    w = TAU * u
    if not hasattr(rig, "_ride_lean"):
        rig._ride_lean = ride_lean(rig, st)
    _ride_body(P, st, rig._ride_lean, w)
    for side, sx in (("l", -1.0), ("r", 1.0)):
        g = B["grip_" + side]
        hand_to(P, side, g + Vector((sx * 0.004, -0.040, 0.020)), (sx * 1.0, -0.4, -0.6))
        h = rig.built.hands[side]
        orient_hand(P, side, h.R[:, 2], Vector((-sx * 0.15, 0.80, -0.55)), h.R[:, 0], Vector((-sx * 0.2, -0.3, -1.0)))
        P.hand_shape(side, "fist", 0.85)
    for side, sx in (("l", -1.0), ("r", 1.0)):
        s_ = "Left" if side == "l" else "Right"
        ped = pedal_pos(side, w)
        a = w + (math.pi if side == "l" else 0.0)
        ball_r = V(L.j["ball_" + side])
        ank_r = V(L.j["ankle_" + side])
        fv = ball_r - ank_r
        # heel drops on the push (front of the stroke), lifts at the back
        pitch = math.radians(-12.0 - 14.0 * math.sin(a))
        rest_pitch = math.atan2(fv.z, fv.y)
        Rx = Matrix.Rotation(pitch - rest_pitch, 3, "X")
        fv2 = Rx @ fv
        top = ped + Vector((0, 0, 0.012 * H))
        ank = top - fv2
        ank.x = sx * max(abs(ped.x) - 0.012, L.bp.hip_w * H * 0.9)
        P.ik2(s_ + "UpperLeg", s_ + "LowerLeg", ank, (sx * 0.12, 1.0, 0.3))
        P.set_global_rot(s_ + "Foot", Rx @ rig.R[s_ + "Foot"])


# ---------------------------------------------------------------------------
CLIPS = [
    ("idle", 3.0, True, c_idle),
    ("idle_bored", 4.0, True, c_idle_bored),
    ("walk", None, True, c_walk),
    ("walk_strut", None, True, c_walk_strut),
    ("run", 0.66, True, c_run),
    ("jog", 0.80, True, c_jog),
    ("phone", 3.0, True, c_phone),
    ("phone_argue", 3.0, True, c_phone_argue),
    ("selfie", 3.0, True, c_selfie),
    ("pose", 3.0, True, c_pose),
    ("wave", 1.6, False, c_wave),
    ("stumble", 1.4, False, c_stumble),
    ("kiss", 3.0, True, c_kiss),
    ("argue", 3.0, True, c_argue),
    ("sip_coffee", 4.0, True, c_sip_coffee),
    ("carry_bags", None, True, c_carry_bags),
    ("cry", 3.0, True, c_cry),
    ("cheer", 1.6, True, c_cheer),
    ("phone_photo", 2.5, True, c_phone_photo),
    ("point", 1.6, True, c_point),
    ("sit", 4.0, True, c_sit),
    ("aim_camera", 0.6, False, c_aim_camera),
    ("ride", 1.0, True, c_ride),
    ("vend", 4.0, True, c_vend),
    ("walk_dog", None, True, c_walk_dog),
]
ALL_NAMES = [c[0] for c in CLIPS]


def ground_report(rig, poses, name):
    """Lowest sole point over a clip and how far planted feet slide."""
    L = rig.L
    low = 1e9
    marks = {}
    for s in "lr":
        S_ = "Left" if s == "l" else "Right"
        for key in ("heel_", "ball_", "toe_"):
            p = V(L.j[key + s])
            p.z = 0.0
            bone = S_ + ("Toes" if key == "toe_" else "Foot")
            marks[(s, key)] = (bone, rig.rest[bone].inverted() @ p)
    paths = {k: [] for k in marks}
    for P in poses:
        G = P.fk()
        for k, (bone, lp) in marks.items():
            q = G[bone] @ lp
            paths[k].append(q)
            low = min(low, q.z)
    slide = 0.0
    for k, pts in paths.items():
        for a_, b_ in zip(pts, pts[1:]):
            if a_.z < 0.01 and b_.z < 0.01:
                slide = max(slide, (b_.xy - a_.xy).length)
    return low, slide


def build_all(built, names=None, log=print):
    arm = built.armature
    rig = A.Rig(arm, built)
    A.setup_grip(rig)
    st = Style(built.spec.style, built.layout.H)
    body = Body(rig)
    out = []
    report = []
    if names is None:
        names = built.spec.anims or [n for n in ALL_NAMES if n != "ride"]
    for name, secs, loop, fn in CLIPS:
        if name not in names:
            continue
        if secs is None:
            secs = st.walk_period * (1.1 if name == "walk_strut" else 1.0)
        frames = int(round(secs * A.FPS))
        poses = []
        for f in range(frames + 1):
            u = f / frames
            t = f / A.FPS
            P = rig.new_pose()
            fn(P, st, body, u if not (loop and f == frames) else 1.0, t)
            if built.spec.style.get("holds") == "stick":
                for fb in [b_ for b_ in rig.order if b_.startswith("Right") and any(fg in b_ for fg in ("Thumb", "Index", "Middle", "Ring", "Little"))]:
                    P.q[fb] = Quaternion()
                P._dirty()
                P.hand_shape("r", "grip", 1.0)
            poses.append(P)
        if loop:
            poses[-1] = poses[0]
        A.write_action(arm, name, frames, poses, loop)
        low, slide = ground_report(rig, poses, name)
        report.append((name, low, slide))
        out.append((name, frames / A.FPS))
    built.rig = rig
    built.ground = report
    log("  animations: %s" % ", ".join(n for n, _ in out))
    bad = ["%s %.3f/%.3f" % (n, lo, sl) for n, lo, sl in report if lo < -0.012]
    log("  ground check (lowest sole m / max planted slide m): %s" % "  ".join("%s %.3f/%.3f" % r for r in report))
    if bad:
        log("  WARNING feet below the ground in: %s" % ", ".join(bad))
    return out
