"""Parametric chunky humanoid body built from primitives.

compute_layout(params) -> joint positions and dimensions (used by the rig
and the animations).  build_body(params, layout, armature) -> one mesh
object, every part rigidly weighted to one bone, parented to the armature.
"""
import math
from dataclasses import dataclass, field

import bpy
from mathutils import Matrix, Vector

from . import common as C


@dataclass
class BodyParams:
    name: str
    height: float = 1.70
    head_scale: float = 1.0       # 1.0 -> head diameter = 0.2 * height
    shoulder_width: float = 1.0   # multiplier
    chest: float = 1.0            # chest depth multiplier
    belly: float = 0.0            # 0..1
    limb_thickness: float = 1.0   # multiplier
    hair: str = "short"           # short | ponytail | slicked | stubble | long | bald
    hair_colour: str = "hair_black"
    skin: str = "skin_light"
    top: str = "shirt_white"      # chest + abdomen colour
    bottom: str = "denim"         # pelvis + legs colour
    shoes: str = "rubber"
    sleeves: str = "short"        # long | short | none
    sleeve_colour: str = ""       # defaults to top
    cap_colour: str = "cap_blue"
    legs_bare: bool = False
    midriff_bare: bool = False
    arm_angle: float = 18.0       # A-pose: degrees from vertical, outwards
    accessories: tuple = field(default_factory=tuple)


def compute_layout(p):
    """All joint positions (Vector, armature space, Z up, +Y front) and
    the dimensions the body builder and animations need."""
    H = p.height
    hs = p.head_scale
    lt = p.limb_thickness
    L = {"H": H}

    head_rad = 0.100 * H * hs
    z_head_c = H - head_rad * 1.02
    z_head_base = z_head_c - head_rad * 0.72
    neck_len = 0.035 * H
    z_neck = z_head_base - neck_len
    torso_len = 0.30 * H
    z_hip = z_neck - torso_len
    z_spine = z_hip + 0.09 * H
    z_chest = z_hip + 0.17 * H

    L.update(head_rad=head_rad, z_head_c=z_head_c, z_eye=z_head_c + 0.012 * H,
             z_neck=z_neck, z_hip=z_hip, z_spine=z_spine, z_chest=z_chest)
    L["hips"] = Vector((0, 0, z_hip))
    L["spine"] = Vector((0, 0, z_spine))
    L["chest"] = Vector((0, 0, z_chest))
    L["neck"] = Vector((0, 0, z_neck))
    L["head"] = Vector((0, 0, z_head_base))
    L["head_top"] = Vector((0, 0, H))

    # shoulders / arms (A-pose in the XZ plane)
    z_sh = z_neck - 0.03 * H
    sw_half = (0.115 * p.shoulder_width + 0.015) * H
    upper_len = 0.165 * H
    fore_len = 0.145 * H
    hand_len = 0.085 * H
    a = math.radians(p.arm_angle)
    L.update(sw_half=sw_half, z_sh=z_sh, upper_len=upper_len, fore_len=fore_len,
             hand_len=hand_len)
    for s, sx in (("l", -1.0), ("r", 1.0)):
        d = Vector((sx * math.sin(a), 0.0, -math.cos(a)))
        shoulder = Vector((sx * sw_half, 0.0, z_sh))
        elbow = shoulder + d * upper_len
        wrist = elbow + d * fore_len
        tip = wrist + d * hand_len
        L["clavicle_" + s] = Vector((sx * 0.02 * H, 0.0, z_sh + 0.005 * H))
        L["upper_arm_" + s] = shoulder
        L["forearm_" + s] = elbow
        L["hand_" + s] = wrist
        L["hand_tip_" + s] = tip
        L["arm_dir_" + s] = d

    # legs
    hip_x = 0.065 * H
    z_ankle = 0.055 * H
    z_knee = z_ankle + (z_hip - z_ankle) * 0.48
    L.update(hip_x=hip_x, z_ankle=z_ankle, z_knee=z_knee,
             thigh_len=z_hip - z_knee, shin_len=z_knee - z_ankle)
    for s, sx in (("l", -1.0), ("r", 1.0)):
        L["thigh_" + s] = Vector((sx * hip_x, 0.0, z_hip))
        L["shin_" + s] = Vector((sx * hip_x, 0.0, z_knee))
        L["foot_" + s] = Vector((sx * hip_x, 0.0, z_ankle))
        L["toe_" + s] = Vector((sx * hip_x, 0.11 * H, 0.012 * H))

    # radii
    L.update(
        neck_rad=0.045 * H,
        upper_rad=0.046 * H * lt, fore_rad=0.041 * H * lt, wrist_rad=0.037 * H * lt,
        hand_rad=0.052 * H * lt, shoulder_rad=0.060 * H * lt, elbow_rad=0.040 * H * lt,
        thigh_rad=0.056 * H * lt, knee_rad=0.050 * H * lt, shin_rad=0.047 * H * lt,
        ankle_rad=0.040 * H * lt,
        foot_size=(0.090 * H * lt, 0.165 * H, 0.068 * H),
        chest_w=2 * sw_half * 0.80 * p.chest, chest_d=0.150 * H * p.chest,
        abdo_w=2 * sw_half * 0.62 * (1 + 0.25 * p.belly), abdo_d=0.145 * H * (1 + 0.75 * p.belly),
        pelvis_w=2 * hip_x + 2 * 0.056 * H * lt, pelvis_d=0.150 * H,
    )
    return L


# --------------------------------------------------------------------------
def _sleeve_colours(p):
    sleeve = p.sleeve_colour or p.top
    if p.sleeves == "long":
        return sleeve, sleeve
    if p.sleeves == "short":
        return sleeve, p.skin
    return p.skin, p.skin


def build_body(p, L, arm_obj):
    """Build all body parts, join them, parent to the armature."""
    H = L["H"]
    parts = []
    add = parts.append
    hr = L["head_rad"]
    zc = L["z_head_c"]
    acc = set(p.accessories)
    leg_col = p.skin if p.legs_bare else p.bottom
    upper_col, fore_col = _sleeve_colours(p)
    abdo_col = p.skin if p.midriff_bare else p.top
    jacket = "leather_jacket" in acc
    pad = 0.012 * H if jacket else 0.0

    # ---- head ---------------------------------------------------------
    add(C.sphere("head", hr, (0, 0, zc), scale=(1.0, 1.0, 1.06), segments=24, rings=14,
                 material=p.skin, bone="head"))
    for sx in (-1, 1):
        add(C.sphere("eye", 0.021 * H * p.head_scale,
                     (sx * 0.40 * hr, hr * 0.84, L["z_eye"]), scale=(1.0, 0.55, 1.15),
                     segments=10, rings=6, material="eye_dark", bone="head"))
        add(C.sphere("ear", 0.19 * hr, (sx * 0.96 * hr, 0.0, zc - 0.05 * hr),
                     scale=(0.5, 0.9, 1.0), segments=8, rings=5, material=p.skin, bone="head"))
    add(C.sphere("nose", 0.10 * hr, (0, hr * 0.98, zc - 0.17 * hr), scale=(0.8, 1.0, 0.8),
                 segments=8, rings=5, material=p.skin, bone="head"))
    if "jaw" in acc:
        add(C.rounded_box("jaw", (1.35 * hr, 1.05 * hr, 0.70 * hr), (0, 0.18 * hr, zc - 0.68 * hr),
                          bevel=0.28 * hr, material=p.skin, bone="head"))
    add(C.capsule("neck", (0, 0, L["z_neck"] - 0.02 * H), (0, 0, zc - 0.3 * hr), L["neck_rad"],
                  segments=12, material=p.skin, bone="neck", round_frac=0.4, bevel_segments=2))

    # ---- hair ---------------------------------------------------------
    hair_shell = None
    if p.hair in ("short", "ponytail", "long"):
        hair_shell = C.clipped_sphere("hair", hr * 1.08, (0, 0, zc),
                                      keep=lambda v: v.z > 0.08 + 0.32 * v.y, scale=(1, 1, 1.06),
                                      segments=20, rings=12, material=p.hair_colour, bone="head",
                                      solidify=0.012 * H)
    elif p.hair == "slicked":
        hair_shell = C.clipped_sphere("hair", hr * 1.08, (0, -0.06 * hr, zc),
                                      keep=lambda v: v.z > 0.18 + 0.30 * v.y, scale=(1, 1.08, 0.98),
                                      segments=20, rings=12, material=p.hair_colour, bone="head",
                                      solidify=0.016 * H)
    elif p.hair == "stubble":
        hair_shell = C.clipped_sphere("hair", hr * 1.03, (0, 0, zc),
                                      keep=lambda v: v.z > 0.32 + 0.35 * v.y, scale=(1, 1, 1.06),
                                      segments=20, rings=12, material=p.hair_colour, bone="head",
                                      solidify=0.006 * H)
    if hair_shell is not None:
        add(hair_shell)
    if p.hair == "ponytail":
        base = Vector((0, -0.78 * hr, zc + 0.72 * hr))
        add(C.sphere("hair_bun", 0.42 * hr, base, segments=12, rings=8,
                     material=p.hair_colour, bone="head"))
        add(C.sphere("hair_tie", 0.24 * hr, base + Vector((0, -0.30 * hr, 0.0)), segments=10,
                     rings=6, material="gold", bone="head"))
        add(C.capsule("ponytail", base + Vector((0, -0.25 * hr, 0)),
                      Vector((0, -1.55 * hr, zc - 0.55 * hr)), 0.34 * hr, 0.16 * hr,
                      segments=12, material=p.hair_colour, bone="head", round_frac=0.9))
    if p.hair == "long":
        add(C.rounded_box("hair_back", (1.55 * hr, 0.6 * hr, 2.1 * hr),
                          (0, -0.78 * hr, zc - 0.55 * hr), bevel=0.22 * hr,
                          taper_top=(0.85, 0.8), material=p.hair_colour, bone="head"))
        for sx in (-1, 1):
            add(C.rounded_box("hair_side", (0.5 * hr, 1.05 * hr, 1.6 * hr),
                              (sx * 0.98 * hr, -0.12 * hr, zc - 0.40 * hr), bevel=0.18 * hr,
                              taper_top=(0.8, 0.8), material=p.hair_colour, bone="head"))

    # ---- accessories on the head ---------------------------------------
    if "cap" in acc:
        add(C.clipped_sphere("cap", hr * 1.17, (0, 0, zc), keep=lambda v: v.z > 0.22 + 0.16 * v.y,
                             scale=(1, 1, 1.0), segments=20, rings=12, material=p.cap_colour,
                             bone="head", solidify=0.014 * H))
        add(C.sphere("cap_button", 0.10 * hr, (0, 0, zc + 1.18 * hr), segments=8, rings=5,
                     material=p.cap_colour, bone="head"))
        w, ln = 1.08 * hr, 0.95 * hr
        pts = [(w * math.cos(a), ln * math.sin(a)) for a in
               [math.pi - math.pi * i / 12 for i in range(13)]]
        pts.append((-w * 0.98, -0.25 * hr))
        pts.insert(0, (w * 0.98, -0.25 * hr))
        m = (Matrix.Translation((0, 0.55 * hr, zc + 0.36 * hr))
             @ Matrix.Rotation(math.radians(-8), 4, "X"))
        add(C.prism("cap_brim", pts, 0.085 * hr, m, material=p.cap_colour, bone="head",
                    bevel=0.03 * hr, segments=2))
    if "sunglasses_band" in acc:
        add(C.rounded_box("shades", (2.12 * hr, 0.55 * hr, 0.24 * hr), (0, 0.70 * hr, L["z_eye"]),
                          bevel=0.05 * hr, material="eye_dark", bone="head"))
    if "sunglasses_big" in acc:
        for sx in (-1, 1):
            add(C.sphere("shade_lens", 0.42 * hr, (sx * 0.46 * hr, 0.92 * hr, L["z_eye"] - 0.03 * hr),
                         scale=(1.0, 0.45, 0.9), segments=14, rings=8, material="eye_dark",
                         bone="head"))
        add(C.rounded_box("shade_arms", (2.10 * hr, 0.9 * hr, 0.10 * hr),
                          (0, 0.45 * hr, L["z_eye"] + 0.08 * hr), bevel=0.03 * hr,
                          material="eye_dark", bone="head"))
    if "earpiece" in acc:
        ear = Vector((1.02 * hr, -0.02 * hr, zc - 0.05 * hr))
        add(C.sphere("earpiece", 0.13 * hr, ear, segments=8, rings=5, material="eye_dark",
                     bone="head"))
        add(C.capsule("earpiece_cord", ear + Vector((0.02 * hr, -0.1 * hr, 0)),
                      Vector((0.05 * H, -0.06 * H, L["z_neck"] - 0.02 * H)), 0.006 * H,
                      segments=6, material="chrome", bone="head", round_frac=0.3,
                      bevel_segments=1))

    # ---- torso --------------------------------------------------------
    zn, zch, zsp, zh = L["z_neck"], L["z_chest"], L["z_spine"], L["z_hip"]
    chest_h = (zn + 0.012 * H) - (zch - 0.025 * H)
    chest_bottom_w = L["chest_w"] * (0.80 if p.shoulder_width > 1.15 else 0.88)
    add(C.rounded_box("torso_chest", (chest_bottom_w + pad, L["chest_d"] + pad, chest_h),
                      (0, 0, (zn + 0.012 * H + zch - 0.025 * H) * 0.5),
                      taper_top=((L["chest_w"] + pad) / (chest_bottom_w + pad), 1.0),
                      bevel=0.035 * H, material=p.top if not jacket else "leather", bone="chest"))
    abdo_h = (zch + 0.03 * H) - (zsp - 0.025 * H)
    add(C.rounded_box("torso_abdomen", (L["abdo_w"] + pad * 0.7, L["abdo_d"] + pad * 0.7, abdo_h),
                      (0, 0.025 * H * p.belly, (zch + 0.03 * H + zsp - 0.025 * H) * 0.5),
                      bevel=0.035 * H, taper_top=(1.0, 1.0 - 0.25 * p.belly),
                      material=abdo_col if not jacket else "leather", bone="spine"))
    pelvis_h = (zsp + 0.025 * H) - (zh - 0.05 * H)
    pelvis_col = p.bottom
    add(C.rounded_box("pelvis", (L["pelvis_w"], L["pelvis_d"], pelvis_h),
                      (0, 0, (zsp + 0.025 * H + zh - 0.05 * H) * 0.5), bevel=0.035 * H,
                      taper_top=(0.92, 0.95), material=pelvis_col, bone="hips"))
    if jacket or "shirt_v" in acc:
        front = (L["chest_d"] + pad) * 0.5
        tri = [(-0.055 * H, 0.0), (0.055 * H, 0.0), (0.0, 0.12 * H)]   # apex ends up pointing down
        m = (Matrix.Translation((0, front - 0.006 * H, zn - 0.005 * H))
             @ Matrix.Rotation(math.radians(-90), 4, "X"))
        add(C.prism("shirt_v", tri, 0.03 * H, m, material="shirt_white", bone="chest",
                    bevel=0.006 * H, segments=2))
    if "tie" in acc:
        add(C.rounded_box("tie", (0.026 * H, 0.014 * H, 0.15 * H),
                          (0, (L["chest_d"] + pad) * 0.5 + 0.012 * H, zn - 0.085 * H),
                          bevel=0.005 * H, taper_top=(0.6, 1.0), material=p.top, bone="chest"))
    if jacket:
        for sx in (-1, 1):
            add(C.rounded_box("lapel", (0.045 * H, 0.025 * H, 0.10 * H),
                              (sx * 0.055 * H, (L["chest_d"] + pad) * 0.5 + 0.004 * H, zch + 0.06 * H),
                              bevel=0.008 * H,
                              rotation=Matrix.Rotation(math.radians(sx * 18), 4, "Y"),
                              material="leather", bone="chest"))
    if "strap" in acc:
        strap_len = (zn - zsp) * 1.45
        add(C.rounded_box("strap", (0.035 * H, 0.022 * H, strap_len),
                          (0.0, L["chest_d"] * 0.5 + 0.004 * H, (zn + zsp) * 0.5 - 0.01 * H),
                          bevel=0.006 * H, rotation=Matrix.Rotation(math.radians(32), 4, "Y"),
                          material="leather", bone="chest"))
    if "vest_pockets" in acc:
        for sx in (-1, 1):
            add(C.rounded_box("pocket", (0.065 * H, 0.022 * H, 0.06 * H),
                              (sx * 0.062 * H, L["chest_d"] * 0.5 + 0.008 * H, zch + 0.045 * H),
                              bevel=0.007 * H, material=p.top, bone="chest"))
            add(C.rounded_box("pocket", (0.07 * H, 0.022 * H, 0.065 * H),
                              (sx * 0.062 * H, L["abdo_d"] * 0.5 + 0.008 * H, zsp + 0.02 * H),
                              bevel=0.007 * H, material=p.top, bone="spine"))
    if "necklace" in acc:
        add(C.torus("necklace", 0.062 * H, 0.009 * H, (0, 0.012 * H, zn - 0.012 * H),
                    segments=20, rings=8, material="gold", bone="chest"))
        add(C.sphere("pendant", 0.016 * H, (0, L["chest_d"] * 0.5 + 0.006 * H, zn - 0.05 * H),
                     segments=10, rings=6, material="gold", bone="chest"))
    if "belt" in acc:
        add(C.rounded_box("belt", (L["pelvis_w"] * 0.93 + 0.012 * H, L["pelvis_d"] * 0.95 + 0.012 * H, 0.03 * H),
                          (0, 0, zsp + 0.01 * H), bevel=0.008 * H, material="gold", bone="hips"))
    if "dress" in acc:
        add(C.rounded_box("skirt", (L["pelvis_w"] * 1.35, L["pelvis_d"] * 1.4, 0.19 * H),
                          (0, 0, zh - 0.035 * H), taper_top=(0.72, 0.72), bevel=0.03 * H,
                          material=p.bottom, bone="hips"))

    # ---- arms ---------------------------------------------------------
    for s in ("l", "r"):
        sh, el, wr = L["upper_arm_" + s], L["forearm_" + s], L["hand_" + s]
        d = L["arm_dir_" + s]
        add(C.sphere("shoulder", L["shoulder_rad"] + pad * 0.5, sh, segments=12, rings=8,
                     material=upper_col, bone="upper_arm_" + s))
        add(C.capsule("upper_arm", sh, el, L["upper_rad"] + pad * 0.5, L["fore_rad"] + pad * 0.5,
                      segments=12, material=upper_col, bone="upper_arm_" + s))
        add(C.sphere("elbow", L["elbow_rad"] + pad * 0.5, el, segments=10, rings=6,
                     material=fore_col, bone="upper_arm_" + s))
        add(C.capsule("forearm", el, wr, L["fore_rad"] + pad * 0.5, L["wrist_rad"], segments=12,
                      material=fore_col, bone="forearm_" + s))
        hand_c = wr + d * (L["hand_len"] * 0.45)
        add(C.sphere("hand", L["hand_rad"], hand_c, scale=(0.95, 0.72, 1.25), segments=12, rings=8,
                     material=p.skin, bone="hand_" + s, rotation=C.aim_matrix(d).to_3x3()))
        if "bracelet" in acc and s == "r":
            add(C.torus("bracelet", L["wrist_rad"] * 1.1, 0.008 * H, wr, rotation=C.aim_matrix(d).to_3x3(),
                        segments=16, rings=6, material="gold", bone="forearm_" + s))
        if "phone" in acc and s == "l":
            rot = C.aim_matrix(d).to_3x3()
            ph_c = hand_c + Vector((0.030 * H, 0.030 * H, 0.0)) + d * 0.015 * H
            add(C.rounded_box("phone", (0.012 * H, 0.042 * H, 0.085 * H), ph_c, bevel=0.004 * H,
                              rotation=rot, material="dark_metal", bone="hand_l"))
            add(C.rounded_box("phone_screen", (0.006 * H, 0.034 * H, 0.072 * H),
                              ph_c + Vector((0.005 * H, 0, 0)), bevel=0.002 * H, rotation=rot,
                              material="shirt_white", bone="hand_l"))

    # ---- legs ---------------------------------------------------------
    fsx, fsy, fsz = L["foot_size"]
    for s in ("l", "r"):
        hip, knee, ankle = L["thigh_" + s], L["shin_" + s], L["foot_" + s]
        add(C.capsule("thigh", hip + Vector((0, 0, 0.02 * H)), knee, L["thigh_rad"], L["knee_rad"],
                      segments=12, material=leg_col, bone="thigh_" + s))
        add(C.sphere("knee", L["knee_rad"], knee, segments=10, rings=6, material=leg_col,
                     bone="thigh_" + s))
        add(C.capsule("shin", knee, ankle, L["shin_rad"], L["ankle_rad"], segments=12,
                      material=leg_col, bone="shin_" + s))
        add(C.sphere("ankle", L["ankle_rad"], ankle, segments=10, rings=6, material=leg_col,
                     bone="shin_" + s))
        add(C.rounded_box("foot", (fsx, fsy, fsz), (ankle.x, 0.038 * H, fsz * 0.5),
                          bevel=0.022 * H, taper_top=(0.85, 0.85), material=p.shoes,
                          bone="foot_" + s))

    # ---- join ---------------------------------------------------------
    mesh = C.join_objects(parts, p.name + "_mesh")
    C.recalc_normals(mesh)
    mesh.parent = arm_obj
    mod = mesh.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    mod.use_vertex_groups = True
    return mesh
