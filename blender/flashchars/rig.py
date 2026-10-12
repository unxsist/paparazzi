"""Shared humanoid armature for every Flash! character.

Bone names are a hard contract with the game code.  Rest pose: standing
A-pose, facing +Y.  Rolls are set so that every bone's local Z axis points
backwards (-Y) except the feet (Z up) so that animation code can reason in
armature space (see anims.py, which applies rotations in the rest frame).
"""
import bpy
from mathutils import Matrix, Vector

from . import common

DEFORM_BONES = [
    "root", "hips", "spine", "chest", "neck", "head",
    "shoulder_l", "upper_arm_l", "forearm_l", "hand_l",
    "shoulder_r", "upper_arm_r", "forearm_r", "hand_r",
    "thigh_l", "shin_l", "foot_l", "thigh_r", "shin_r", "foot_r",
]
ALL_BONES = DEFORM_BONES + ["camera_hold"]

# (name, parent, head key, tail key, connected)
_CHAIN = [
    ("hips", "root", "hips", "spine", False),
    ("spine", "hips", "spine", "chest", True),
    ("chest", "spine", "chest", "neck", True),
    ("neck", "chest", "neck", "head", True),
    ("head", "neck", "head", "head_top", True),
]
for _s in ("l", "r"):
    _CHAIN += [
        ("shoulder_" + _s, "chest", "clavicle_" + _s, "upper_arm_" + _s, False),
        ("upper_arm_" + _s, "shoulder_" + _s, "upper_arm_" + _s, "forearm_" + _s, True),
        ("forearm_" + _s, "upper_arm_" + _s, "forearm_" + _s, "hand_" + _s, True),
        ("hand_" + _s, "forearm_" + _s, "hand_" + _s, "hand_tip_" + _s, True),
        ("thigh_" + _s, "hips", "thigh_" + _s, "shin_" + _s, False),
        ("shin_" + _s, "thigh_" + _s, "shin_" + _s, "foot_" + _s, True),
        ("foot_" + _s, "shin_" + _s, "foot_" + _s, "toe_" + _s, True),
    ]


def build_armature(name, layout):
    """Create the armature object `name` from a joint layout (dict of
    Vector positions, see body.compute_layout)."""
    arm = bpy.data.armatures.new(name)
    obj = bpy.data.objects.new(name, arm)
    common.link(obj)
    arm.display_type = "OCTAHEDRAL"
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.edit_bones

    root = eb.new("root")
    root.head = Vector((0, 0, 0))
    root.tail = Vector((0, 0.25, 0))
    root.align_roll(Vector((0, 0, 1)))

    for bname, parent, hk, tk, connected in _CHAIN:
        b = eb.new(bname)
        b.head = Vector(layout[hk])
        b.tail = Vector(layout[tk])
        b.parent = eb[parent]
        b.use_connect = connected
        if bname.startswith("foot"):
            b.align_roll(Vector((0, 0, 1)))
        else:
            b.align_roll(Vector((0, -1, 0)))
        b.use_deform = True

    # camera_hold: helper bone in the right hand (orientation refined later
    # by orient_camera_hold once the aim pose exists).
    ch = eb.new("camera_hold")
    hand = eb["hand_r"]
    ch.head = hand.head.lerp(hand.tail, 0.45)
    ch.tail = ch.head + Vector((0, 0, 0.08))
    ch.parent = hand
    ch.use_connect = False
    ch.use_deform = False
    ch.align_roll(Vector((0, -1, 0)))

    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return obj


def orient_camera_hold(arm_obj, world_matrix, length=0.08):
    """Re-orient the camera_hold edit bone so that, with the armature in
    its *current pose*, the bone's armature-space matrix equals
    `world_matrix` (4x4: translation = grip point, Y axis = camera up,
    -Z axis = lens direction)."""
    bpy.context.view_layer.update()
    hand = arm_obj.pose.bones["hand_r"]
    hand_pose = hand.matrix.copy()          # armature space, current pose
    hand_rest = hand.bone.matrix_local.copy()
    rest = hand_rest @ hand_pose.inverted() @ world_matrix
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_obj.data.edit_bones["camera_hold"]
    head = rest.translation
    y_axis = Vector(rest.col[1][:3]).normalized()
    z_axis = Vector(rest.col[2][:3]).normalized()
    eb.head = head
    eb.tail = head + y_axis * length
    eb.align_roll(z_axis)
    bpy.ops.object.mode_set(mode="OBJECT")


def clear_pose(arm_obj):
    for pb in arm_obj.pose.bones:
        pb.location = (0, 0, 0)
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.rotation_euler = (0, 0, 0)
        pb.scale = (1, 1, 1)
