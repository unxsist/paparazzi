"""Shared humanoid skeleton: Godot SkeletonProfileHumanoid bone names plus a
non-deforming `camera_hold` under RightHand (see ASSET_SPEC.md).

The rest pose is a relaxed A-pose facing +Y (arms about 42 degrees from
vertical, slight elbow and finger bends, feet flat).  Bone joint positions
come from the body layout (body.Layout.joints)."""
import bpy
from mathutils import Matrix, Vector

from . import util as U

FINGERS = ("Thumb", "Index", "Middle", "Ring", "Little")
FINGER_SEGS = {"Thumb": ("Metacarpal", "Proximal", "Distal")}
for _f in FINGERS[1:]:
    FINGER_SEGS[_f] = ("Proximal", "Intermediate", "Distal")


def bone_parents():
    """Ordered list of (bone, parent)."""
    out = [("Root", None), ("Hips", "Root"), ("Spine", "Hips"), ("Chest", "Spine"),
           ("UpperChest", "Chest"), ("Neck", "UpperChest"), ("Head", "Neck"),
           ("LeftEye", "Head"), ("RightEye", "Head"), ("Jaw", "Head")]
    for s in ("Left", "Right"):
        out += [(s + "Shoulder", "UpperChest"), (s + "UpperArm", s + "Shoulder"),
                (s + "LowerArm", s + "UpperArm"), (s + "Hand", s + "LowerArm")]
        for f in FINGERS:
            prev = s + "Hand"
            for seg in FINGER_SEGS[f]:
                n = s + f + seg
                out.append((n, prev))
                prev = n
    for s in ("Left", "Right"):
        out += [(s + "UpperLeg", "Hips"), (s + "LowerLeg", s + "UpperLeg"),
                (s + "Foot", s + "LowerLeg"), (s + "Toes", s + "Foot")]
    out.append(("camera_hold", "RightHand"))
    return out


BONES = [b for b, _ in bone_parents()]
PARENT = dict(bone_parents())
DEFORM = [b for b in BONES if b not in ("camera_hold", "Root")]


def finger_bones(side):
    s = "Left" if side == "l" else "Right"
    return [s + f + seg for f in FINGERS for seg in FINGER_SEGS[f]]


def build_armature(name, joints):
    """joints: bone -> (head Vector, tail Vector, z_axis_hint Vector)."""
    arm = bpy.data.armatures.new(name)
    obj = bpy.data.objects.new(name, arm)
    U.link(obj)
    arm.display_type = "OCTAHEDRAL"
    U.select_only([obj], obj)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.edit_bones
    for b, parent in bone_parents():
        h, t, zh = joints[b]
        e = eb.new(b)
        e.head = Vector(h)
        e.tail = Vector(t)
        if parent:
            e.parent = eb[parent]
        e.use_connect = False
        e.align_roll(Vector(zh))
        e.use_deform = b in DEFORM
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return obj


def set_camera_hold_rest(arm_obj, rest_matrix, length=0.06):
    """Give camera_hold the armature-space rest matrix `rest_matrix`
    (translation = grip, Y axis = bone direction, Z = roll axis)."""
    U.select_only([arm_obj], arm_obj)
    bpy.ops.object.mode_set(mode="EDIT")
    e = arm_obj.data.edit_bones["camera_hold"]
    m = Matrix(rest_matrix)
    head = m.translation
    y = Vector(m.col[1][:3]).normalized()
    z = Vector(m.col[2][:3]).normalized()
    e.head = head
    e.tail = head + y * length
    e.align_roll(z)
    bpy.ops.object.mode_set(mode="OBJECT")
