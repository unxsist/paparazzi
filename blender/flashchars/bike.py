"""Chunky stylized BMX bike (bmx_bike.glb) and the geometry constants the
ride animation uses to match seat, grips and pedals.

Nose = +Y, origin at ground centre between the wheels.  Direct children of
the root: wheel_front, wheel_rear (origins at the axles), crank (origin at
the bottom bracket; rotate about local X, pedal_r is forward at angle 0 and
the ride loop is one revolution per second), handlebar (origin on the
steering axis at the head tube top; local Z = steering axis), plus empties
seat_anchor, grip_l, grip_r, pedal_l, pedal_r.
"""
import math

import bpy
from mathutils import Matrix, Vector

from . import common as C

BIKE = dict(
    wheel_r=0.25,                 # 20 inch
    wheel_y=0.53,                 # half wheelbase
    bb=Vector((0.0, -0.12, 0.30)),  # bottom bracket (crank axle)
    crank=0.165,
    pedal_x=0.135,
    seat=Vector((0.0, -0.30, 0.85)),
    steer_top=Vector((0.0, 0.40, 0.78)),
    bar_h=0.12,                   # stem height above steer_top (along the axis)
    bar_rise=0.14,                # riser height above the crossbar
    grip_x=0.275,
)
# steering axis: from steer_top down to the front axle (top tilts towards -Y)
_FRONT_AXLE = Vector((0.0, BIKE["wheel_y"], BIKE["wheel_r"]))
_STEER_DOWN = (_FRONT_AXLE - BIKE["steer_top"])
BIKE["fork_len"] = _STEER_DOWN.length
BIKE["steer_tilt"] = math.degrees(math.atan2(_STEER_DOWN.y, -_STEER_DOWN.z))  # positive = top towards -Y


def steer_matrix():
    """Handlebar object matrix: origin at steer_top, local Z = steering axis (up)."""
    return Matrix.Translation(BIKE["steer_top"]) @ Matrix.Rotation(math.radians(BIKE["steer_tilt"]), 4, "X")


def grip_local(side):
    sx = -1.0 if side == "l" else 1.0
    return Vector((sx * BIKE["grip_x"], -0.02, BIKE["bar_h"] + BIKE["bar_rise"]))


def grip_positions():
    """Grip positions in bike space (world of the bike root)."""
    m = steer_matrix()
    return {s: m @ grip_local(s) for s in ("l", "r")}

FRAME_COL = "teal"
TUBE_R = 0.03


def pedal_position(side, angle):
    """World position of a pedal for crank `angle` (radians, 0 = right pedal
    forward, positive = pedalling forward: the front pedal goes down)."""
    a = angle + (math.pi if side == "l" else 0.0)
    sx = -1.0 if side == "l" else 1.0
    bb = BIKE["bb"]
    return Vector((sx * BIKE["pedal_x"], bb.y + BIKE["crank"] * math.cos(a),
                   bb.z - BIKE["crank"] * math.sin(a)))


def _tube(name, a, b, r=TUBE_R, mat=FRAME_COL):
    return C.cylinder(name, a, b, r, segments=8, material=mat)


def _joint(name, at, r=TUBE_R * 1.15, mat=FRAME_COL):
    return C.sphere(name, r, at, segments=10, rings=6, material=mat)


def _wheel(name, centre):
    r = BIKE["wheel_r"]
    rot = Matrix.Rotation(math.radians(90), 3, "Y")  # torus axis -> X
    parts = [
        C.torus("tyre", r - 0.055, 0.055, (0, 0, 0), rotation=rot, segments=20, rings=8,
                material="rubber"),
        C.torus("rim", r - 0.095, 0.02, (0, 0, 0), rotation=rot, segments=18, rings=6,
                material="chrome"),
        C.cylinder("hub", (-0.05, 0, 0), (0.05, 0, 0), 0.03, segments=10, material="dark_metal"),
    ]
    for i in range(5):
        a = 2 * math.pi * i / 5
        end = Vector((0, math.cos(a) * (r - 0.09), math.sin(a) * (r - 0.09)))
        parts.append(C.cylinder("spoke", (0, 0, 0), end, 0.016, segments=5, material="chrome"))
    obj = C.join_objects(parts, name)
    C.recalc_normals(obj)
    obj.location = Vector(centre)
    return obj


def build_bike(name="bmx_bike"):
    root = C.new_empty(name, (0, 0, 0), size=0.2)
    wy, wr = BIKE["wheel_y"], BIKE["wheel_r"]
    bb = BIKE["bb"]
    seat = BIKE["seat"]
    st = BIKE["steer_top"]
    tilt = math.radians(BIKE["steer_tilt"])
    steer_dir = Vector((0, -math.sin(tilt), math.cos(tilt)))  # up along the steering axis
    head_bottom = st - steer_dir * 0.22
    front_axle = Vector((0, wy, wr))
    rear_axle = Vector((0, -wy, wr))
    fork_len = BIKE["fork_len"]
    seat_tube_top = Vector((0, -0.27, 0.74))

    # ---- frame (static) ------------------------------------------------
    frame_parts = [
        _tube("head_tube", head_bottom - steer_dir * 0.02, st + steer_dir * 0.02, TUBE_R * 1.3),
        _joint("j_seat", seat_tube_top), _joint("j_bb", bb, TUBE_R * 1.2),
        _joint("j_head_top", st - steer_dir * 0.03, TUBE_R * 1.3), _joint("j_head_bottom", head_bottom, TUBE_R * 1.3),
        _tube("top_tube", st - steer_dir * 0.03, seat_tube_top),
        _tube("down_tube", head_bottom, bb),
        _tube("seat_tube", bb, Vector((0, -0.29, 0.80))),
        _tube("seat_post", Vector((0, -0.29, 0.78)), seat + Vector((0, 0.01, -0.03)), 0.014, "chrome"),
        C.rounded_box("saddle", (0.11, 0.24, 0.05), seat + Vector((0, -0.02, -0.025)),
                      bevel=0.02, taper_top=(0.9, 1.0), taper_front=(0.6, 0.8), material="rubber"),
        C.cylinder("bb_shell", (-0.06, bb.y, bb.z), (0.06, bb.y, bb.z), 0.04, segments=12,
                   material=FRAME_COL, bevel=0.01),
        C.rounded_box("chain", (0.012, 0.42, 0.03), (0.075, (bb.y + rear_axle.y) * 0.5, (bb.z + rear_axle.z) * 0.5 + 0.01),
                      bevel=0.004, rotation=Matrix.Rotation(math.atan2(bb.z - rear_axle.z, bb.y - rear_axle.y) - math.pi / 2, 4, "X"),
                      material="dark_metal"),
        C.cylinder("rear_cog", (0.055, rear_axle.y, rear_axle.z), (0.075, rear_axle.y, rear_axle.z), 0.045,
                   segments=12, material="dark_metal", bevel=0.004),
    ]
    for sx in (-1, 1):
        frame_parts.append(_tube("chain_stay", bb + Vector((sx * 0.045, 0, 0)), rear_axle + Vector((sx * 0.055, 0, 0)), TUBE_R * 0.75))
        frame_parts.append(_tube("seat_stay", Vector((sx * 0.02, -0.28, 0.76)), rear_axle + Vector((sx * 0.055, 0, 0)), TUBE_R * 0.75))
        frame_parts.append(C.capsule("rear_peg", rear_axle + Vector((sx * 0.055, 0, 0)), rear_axle + Vector((sx * 0.13, 0, 0)), 0.02,
                                     segments=8, material="chrome", round_frac=0.5, bevel_segments=1))
        frame_parts.append(_joint("j_dropout", rear_axle + Vector((sx * 0.055, 0, 0)), TUBE_R * 0.9))
    frame = C.join_objects(frame_parts, "frame")
    C.recalc_normals(frame)
    frame.parent = root

    # ---- handlebar + fork (steerable) -----------------------------------
    # built in local space: origin at steer_top, local Z = steering axis
    bar_h, rise = BIKE["bar_h"], BIKE["bar_rise"]
    bar_parts = [
        C.cylinder("stem", (0, 0, -0.26), (0, 0, bar_h), 0.02, segments=10, material="chrome"),
        _tube("crossbar", Vector((-0.22, -0.02, bar_h)), Vector((0.22, -0.02, bar_h)), 0.018, "chrome"),
        _tube("bar_brace", Vector((-0.13, -0.02, bar_h + rise * 0.55)), Vector((0.13, -0.02, bar_h + rise * 0.55)), 0.014, "chrome"),
    ]
    for sx, side in ((-1, "l"), (1, "r")):
        up = Vector((sx * 0.22, -0.02, bar_h))
        top = Vector((sx * 0.22, -0.02, bar_h + rise))
        gl = grip_local(side)
        bar_parts.append(_tube("riser", up, top, 0.018, "chrome"))
        bar_parts.append(_tube("bar_end", top, Vector((sx * 0.30, -0.02, bar_h + rise)), 0.018, "chrome"))
        bar_parts.append(C.capsule("grip", Vector((sx * 0.22, -0.02, bar_h + rise)), Vector((sx * 0.33, -0.02, bar_h + rise)), 0.026,
                                   segments=10, material="rubber", round_frac=0.7, bevel_segments=1))
        bar_parts.append(_joint("j_riser", top, 0.02, "chrome"))
        bar_parts.append(_joint("j_bar", up, 0.02, "chrome"))
        bar_parts.append(_tube("fork_blade", Vector((sx * 0.045, 0.0, -0.22)), Vector((sx * 0.055, 0.0, -fork_len)), 0.017, FRAME_COL))
        bar_parts.append(C.capsule("front_peg", Vector((sx * 0.055, 0.0, -fork_len)), Vector((sx * 0.13, 0.0, -fork_len)), 0.02,
                                   segments=8, material="chrome", round_frac=0.5, bevel_segments=1))
    bar_parts.append(_tube("fork_crown", Vector((-0.045, 0, -0.22)), Vector((0.045, 0, -0.22)), 0.02, FRAME_COL))
    handlebar = C.join_objects(bar_parts, "handlebar")
    C.recalc_normals(handlebar)
    handlebar.parent = root
    handlebar.matrix_basis = steer_matrix()   # local Z = steering axis (top towards -Y)

    # ---- wheels ---------------------------------------------------------
    wf = _wheel("wheel_front", front_axle)
    wf.parent = root
    wr_ = _wheel("wheel_rear", rear_axle)
    wr_.parent = root

    # ---- crank ----------------------------------------------------------
    cl, px = BIKE["crank"], BIKE["pedal_x"]
    crank_parts = [
        C.cylinder("axle", (-px, 0, 0), (px, 0, 0), 0.018, segments=10, material="dark_metal"),
        C.cylinder("chainring", (0.055, 0, 0), (0.075, 0, 0), 0.085, segments=16, material="dark_metal", bevel=0.005),
    ]
    for sx, sgn in ((1, 1.0), (-1, -1.0)):
        arm_end = Vector((sx * (px - 0.03), sgn * cl, 0))
        crank_parts.append(C.rounded_box("crank_arm", (0.028, cl + 0.03, 0.04),
                                         (sx * (px - 0.03), sgn * cl * 0.5, 0), bevel=0.01,
                                         material="dark_metal"))
        crank_parts.append(C.cylinder("pedal_axle", (sx * (px - 0.03), sgn * cl, 0), (sx * (px + 0.07), sgn * cl, 0), 0.01,
                                      segments=8, material="chrome"))
        crank_parts.append(C.rounded_box("pedal", (0.10, 0.075, 0.025), (sx * (px + 0.025), sgn * cl, 0),
                                         bevel=0.008, material="rubber"))
    crank = C.join_objects(crank_parts, "crank")
    C.recalc_normals(crank)
    crank.parent = root
    crank.location = bb

    # ---- empties --------------------------------------------------------
    C.new_empty("seat_anchor", seat, parent=root)
    grips = grip_positions()
    for side in ("l", "r"):
        C.new_empty("grip_" + side, grips[side], parent=root)
        C.new_empty("pedal_" + side, pedal_position(side, 0.0) + Vector((0, 0, 0.0125)), parent=root)
    bpy.context.view_layer.update()
    return root
