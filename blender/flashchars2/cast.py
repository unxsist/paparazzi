"""The Flash! cast (heroes, crowd archetypes) as CharSpecs."""
from .body import BodyParams
from .character import CharSpec
from .head import FaceParams
from . import hair as HR
from . import outfits as OF
from . import wear as WR


def lou():
    bp = BodyParams(H=1.55, head_ratio=0.205, sh=0.748, chest_z=0.668, waist_z=0.568)
    fp = FaceParams(iris="brown", brow_colour="hair_brown", mouth_curve=0.16, iris_size=0.54, blush=0.35)
    return CharSpec(
        name="lou", body=bp, face=fp, skin="light",
        outfit=[OF.TShirt(mat="cloth_red", rib="cloth_red", logo=None, loose=1.0),
                OF.Jeans(mat="cloth_denim_light", cuff=True, cuff_mat="cloth_denim_light", loose=1.1),
                OF.Strap(mat="fabric_black", side="r")],
        hair=HR.CapShaggy(mat="hair_chestnut", cap_mat="fabric_blue", cap_under="fabric_blue_dark"),
        wear=[WR.Sneaker(upper="fabric_black", sole="rubber_white", cap="rubber_white", lace="fabric_white",
                         stripe="fabric_red", high=True)],
        hero=True, budget=40000,
        style=dict(energy=1.1, swagger=0.0, weight=0.9, age="teen"),
        anims=None,
    )


def celeb_aria():
    bp = BodyParams(H=1.60, head_ratio=0.198, sh=0.742, leg=0.470, knee=0.270, waist_z=0.590, chest_z=0.668,
                    shoulder_w=0.090, hip_w=0.050, chest_w=0.070, chest_d=0.052, waist_w=0.050, waist_d=0.044,
                    pelvis_w=0.076, pelvis_d=0.056, bust=0.85, butt=1.05, pecs=0.0, traps=0.6,
                    upper_len=0.150, fore_len=0.132, hand_len=0.098, arm_r=0.0215, fore_r=0.0185, wrist_r=0.0125,
                    thigh_r=0.046, knee_r=0.026, calf_r=0.029, ankle_r=0.0155, neck_r=0.0215, foot_len=0.140,
                    foot_w=0.034, heel=0.075, female=True, finger_r=1.0, knuckles=0.4, nails="plastic_nail_pink")
    fp = FaceParams(eye_line=0.42, cranium_w=0.78, face_w=0.60, jaw_w=0.34, chin_w=0.13, chin_size=0.92, chin_fwd=0.2,
                    cheek=1.0, cheekbone=0.6, eye_r=0.104, eye_x=0.176, lid_up=27.0, lid_low=-31.0, lid_corner=62.0,
                    lid_tilt=9.0, brow_ridge=0.2, nose_size=0.64, nose_up=0.9, nose_w=0.9, mouth_w=0.80, mouth_z=-0.228,
                    lip_up=1.10, lip_low=1.22, lip_fwd=0.08, mouth_curve=0.20, ear=0.80, female=True, lashes=1.0,
                    iris="blue", iris_size=0.55, brow_thick=0.45, brow_arch=0.95, brow_len=0.95, brow_tilt=-0.2,
                    brow_colour="hair_honey", lipstick="pink", nasolabial=0.0, blush=0.45)
    return CharSpec(
        name="celeb_aria", body=bp, face=fp, skin="fair",
        outfit=[OF.Dress(mat="cloth_pink", hem=0.075, flare=1.18, belt="leather_pink", buckle="gold")],
        hair=HR.Updo(mat="hair_platinum"),
        wear=[WR.Heels(mat="leather_pink", heel_mat="gold", sole="leather_pink"),
              WR.Sunglasses(kind="round", frame="plastic_black", lens="plastic_lens_black", size=1.05),
              WR.Earrings(kind="hoop", mat="gold", size=0.9), WR.Necklace(mat="gold", pendant=True),
              WR.Bracelet(side="l", mat="gold")],
        hero=True, budget=40000,
        style=dict(energy=1.0, swagger=0.3, weight=0.8, fem=1.0, age="adult", posture=1.0, stride=0.78 * 1.60),
    )


def oxford(upper="leather_black", sole="rubber", lace="leather_black", scale=1.06):
    return WR.Sneaker(upper=upper, sole=sole, cap=upper, lace=lace, stripe=None, high=False, scale=scale, chunk=0.55,
                      collar=upper, name="shoe", budget=720)


def bodyguard():
    H = 1.98
    bp = BodyParams(H=H, head_ratio=0.168, sh=0.772, leg=0.450, knee=0.250, waist_z=0.590, chest_z=0.678,
                    shoulder_w=0.132, hip_w=0.058, chest_w=0.112, chest_d=0.078, waist_w=0.094, waist_d=0.068,
                    pelvis_w=0.088, pelvis_d=0.064, belly=0.015, pecs=0.6, traps=1.25, butt=1.0,
                    upper_len=0.150, fore_len=0.135, hand_len=0.102, arm_r=0.037, fore_r=0.031, wrist_r=0.0195,
                    thigh_r=0.058, knee_r=0.036, calf_r=0.038, ankle_r=0.022, neck_r=0.040, foot_len=0.150,
                    foot_w=0.046, arm_angle=40.0, muscle=1.0, finger_r=1.45, knuckles=1.3)
    fp = FaceParams(eye_line=0.42, cranium_w=0.80, face_w=0.72, jaw_w=0.64, jaw_square=0.8, jaw_drop=0.5, chin_w=0.26,
                    chin_size=1.15, cheek=0.9, cheekbone=0.6, eye_r=0.080, eye_x=0.170, lid_up=16.0, lid_low=-26.0,
                    lid_tilt=0.0, brow_ridge=1.5, brow_fwd=0.6, nose_size=1.05, nose_w=1.25, nose_bridge=1.3,
                    mouth_w=1.04, lip_up=0.90, lip_low=1.05, mouth_curve=-0.02, ear=0.95, nasolabial=0.2, blush=0.1,
                    iris="darkbrown", iris_size=0.50, brow_thick=1.4, brow_arch=0.12, brow_tilt=-0.4, brow_colour="hair_black")
    return CharSpec(
        name="bodyguard", body=bp, face=fp, skin="brown",
        outfit=[OF.DressShirt(mat="cloth_shirt_white", tie="cloth_black"),
                OF.Jeans(mat="cloth_suit_black", cuff=False, pockets=False, loose=1.15, name="trousers"),
                OF.Jacket(mat="cloth_suit_black", v_depth=0.62, buttons="plastic_black", n_buttons=2)],
        hair=HR.Combo(HR.Bald(), HR.Beard(mat="hair_black", thick=0.030, chin=0.062)),
        tints=[(lambda Hh: HR.stubble_region(Hh, "scalp"), 0.55, 0.03, "stubble"),
               (lambda Hh: HR.stubble_region(Hh, "beard", cheek_hi=-0.02), 0.35, 0.03, "stubble")],
        wear=[oxford(), WR.Sunglasses(kind="wayfarer", frame="plastic_black", lens="plastic_lens_black", size=1.0),
              WR.Earpiece(mat="plastic_skin", side="r")],
        hero=True, budget=40000,
        style=dict(energy=0.7, swagger=0.2, weight=1.35, age="adult", posture=0.6, stride=0.72 * H, arm_swing=0.7),
        budgets=dict(head=0.85, body=0.95),
    )


def celeb_dirk():
    H = 1.86
    bp = BodyParams(H=H, head_ratio=0.180, sh=0.772, leg=0.455, knee=0.252, waist_z=0.585, chest_z=0.675,
                    shoulder_w=0.122, hip_w=0.056, chest_w=0.100, chest_d=0.072, waist_w=0.090, waist_d=0.066,
                    pelvis_w=0.084, pelvis_d=0.062, belly=0.055, pecs=0.5, traps=1.1, upper_len=0.150, fore_len=0.132,
                    hand_len=0.102, arm_r=0.032, fore_r=0.027, wrist_r=0.0175, thigh_r=0.054, knee_r=0.033,
                    calf_r=0.035, ankle_r=0.020, neck_r=0.036, foot_len=0.150, foot_w=0.043, arm_angle=38.0,
                    muscle=0.6, finger_r=1.30, knuckles=1.2)
    # an ageing action star: lean chiselled face, high cheekbones, a square jaw with a cleft chin,
    # a straight strong nose, a confident half-smirk, dark brows that read on tan skin
    fp = FaceParams(eye_line=0.43, cranium_w=0.78, face_w=0.63, jaw_w=0.58, jaw_square=0.70, jaw_drop=0.6, chin_w=0.30,
                    chin_size=1.15, chin_fwd=0.35, chin_cleft=1.0, cheek=0.60, cheekbone=0.95, eye_r=0.080, eye_x=0.166,
                    lid_up=15.0, lid_low=-22.0, lid_tilt=-2.0, brow_ridge=1.3, brow_fwd=0.35, nose_size=1.0, nose_w=0.95,
                    nose_bridge=1.35, nose_hook=0.15, nose_up=-0.2, mouth_w=1.08, lip_up=0.85, lip_low=1.0,
                    mouth_curve=0.07, ear=0.95, nasolabial=0.3, eye_bags=0.4, wrinkles=0.3, blush=0.15, iris="blue", iris_size=0.48,
                    brow_thick=1.0, brow_arch=0.25, brow_tilt=-0.25, brow_colour="hair_pepper")
    return CharSpec(
        name="celeb_dirk", body=bp, face=fp, skin="tan",
        outfit=[OF.TShirt(mat="cloth_white", rib="cloth_white", loose=0.7, tucked=True, crop=-0.012, name="tee"),
                OF.Jeans(mat="cloth_denim_dark", cuff=False, loose=1.0),
                OF.Belt(mat="leather_brown", buckle="metal_silver", big=True),
                OF.Jacket(mat="leather_jacket_brown", open_front=True, lapel=True, lapel_w=0.050, buttons=None,
                          pockets=True, zip_mat="metal_silver", hem=0.05, sleeve_len=0.86, thick=0.012, open_w=0.060)],
        hair=HR.Pompadour(mat="hair_steel", height=1.0, part=-1.0, budget=2.4),
        tints=[(lambda Hh: HR.stubble_region(Hh, "beard", cheek_hi=-0.01), 0.45, 0.035, "stubble")],
        wear=[WR.Sneaker(upper="leather_brown", sole="rubber", cap="leather_brown", lace="leather_brown", stripe=None,
                         high=True, scale=1.06, chunk=0.6, collar="leather_brown", budget=760),
              WR.Sunglasses(kind="aviator", frame="gold", lens="plastic_lens_brown", size=1.0),
              WR.Bracelet(side="l", watch=True, face_mat="metal_silver", strap_mat="metal_silver")],
        hero=True, budget=40000,
        style=dict(energy=0.9, swagger=1.0, weight=1.15, age="adult", posture=0.9, stride=0.74 * H, arm_swing=1.1),
        budgets=dict(body=0.95),
    )


def celeb_kiki():
    H = 1.64
    bp = BodyParams(H=H, head_ratio=0.200, sh=0.745, leg=0.465, knee=0.268, waist_z=0.592, chest_z=0.668,
                    shoulder_w=0.088, hip_w=0.050, chest_w=0.068, chest_d=0.050, waist_w=0.050, waist_d=0.043,
                    pelvis_w=0.074, pelvis_d=0.055, bust=0.75, butt=1.05, pecs=0.0, traps=0.6,
                    upper_len=0.150, fore_len=0.132, hand_len=0.098, arm_r=0.021, fore_r=0.018, wrist_r=0.0122,
                    thigh_r=0.046, knee_r=0.026, calf_r=0.029, ankle_r=0.0155, neck_r=0.0215, foot_len=0.142,
                    foot_w=0.035, female=True, finger_r=1.0, knuckles=0.4, nails="plastic_nail_red")
    fp = FaceParams(eye_line=0.42, cranium_w=0.78, face_w=0.60, jaw_w=0.35, chin_w=0.14, chin_size=0.92, chin_fwd=0.15,
                    # Pixar, not anime: smaller eyes, a smaller iris in more sclera, upper lids over the top
                    # of the iris, a muted iris with a wide dark limbal ring, short lash flicks at the outer half
                    cheek=1.05, cheekbone=0.5, eye_r=0.092, eye_x=0.170, eye_fwd=0.0, lid_up=22.0, lid_low=-25.0,
                    lid_corner=62.0, lid_tilt=5.0, brow_ridge=0.25, nose_size=0.66, nose_up=1.0, nose_w=0.9, mouth_w=0.86,
                    mouth_z=-0.230, lip_up=1.05, lip_low=1.20, lip_fwd=0.05, mouth_curve=0.28, ear=0.80, female=True,
                    lashes=0.32, lash_from=0.45, iris="sage", iris_size=0.46, pupil=0.40, limbal=0.80,
                    brow_thick=0.62, brow_arch=0.8, brow_len=0.95, brow_tilt=0.1, brow_z=-0.010,
                    brow_colour="hair_honey", lipstick="coral", nasolabial=0.0)
    return CharSpec(
        name="celeb_kiki", body=bp, face=fp, skin="peach",
        outfit=[OF.TShirt(mat="cloth_white", rib="cloth_white", sleeve=0.30, loose=0.35, neck="crew", tucked=True,
                          crop=0.040, name="croptop"),
                OF.Jeans(mat="cloth_denim", cuff=True, cuff_mat="cloth_denim", loose=0.9, wb=-0.008)],
        hair=HR.LongWavy(mat="hair_blonde", length=1.55),
        tints=[(lambda Hh: _blush(Hh), 0.55, 0.05, "blush")],
        wear=[WR.Sneaker(upper="leather_white", sole="rubber_white", cap="leather_white", lace="fabric_white",
                         stripe="fabric_pink", high=False, scale=1.02, chunk=0.9, collar="leather_white", budget=700),
              WR.Earrings(kind="stud", mat="gold", size=0.9), WR.SelfieStick(side="r", case="plastic_pink"),
              WR.Necklace(mat="gold", pendant=False, chain=0.0016)],
        hero=True, budget=40000,
        style=dict(energy=1.25, swagger=0.2, weight=0.8, fem=0.8, age="young", posture=0.6, stride=0.78 * H,
                   holds="stick"),
    )


def _blush(Hh):
    from . import sdf as S
    return S.Union([S.Ellipsoid(Hh.P(sx * 0.19, 0.36, -0.12), [Hh.L(0.065), Hh.L(0.10), Hh.L(0.042)]) for sx in (-1, 1)])


def rival_vic():
    # a weathered rival pap in his fifties: adult head-to-body ratio, stocky and broad with a soft belly
    # and a thick neck; a wide heavy jaw, a big fleshy nose, small deep-set eyes with bags and crow's feet,
    # heavy brows, a five o'clock shadow and greying temples under the cap
    H = 1.76
    bp = BodyParams(H=H, head_ratio=0.170, sh=0.780, leg=0.442, knee=0.246, waist_z=0.580, chest_z=0.676,
                    shoulder_w=0.117, hip_w=0.057, chest_w=0.099, chest_d=0.071, waist_w=0.094, waist_d=0.072,
                    pelvis_w=0.086, pelvis_d=0.063, belly=0.066, pecs=0.40, traps=1.40, butt=1.05, upper_len=0.150,
                    fore_len=0.132, hand_len=0.104, arm_r=0.0315, fore_r=0.0272, wrist_r=0.0175, thigh_r=0.057,
                    knee_r=0.033, calf_r=0.035, ankle_r=0.0195, neck_r=0.034, neck_fwd=0.024, foot_len=0.152,
                    foot_w=0.043, arm_angle=40.0, finger_r=1.32, knuckles=1.35)
    fp = FaceParams(eye_line=0.44, cranium_w=0.80, face_w=0.74, jaw_w=0.64, jaw_square=0.55, jaw_drop=0.45, chin_w=0.24,
                    chin_size=1.10, chin_fwd=0.1, cheek=1.05, cheekbone=0.35, eye_r=0.077, eye_x=0.160, eye_fwd=-0.004,
                    lid_up=16.0, lid_low=-23.0, lid_corner=60.0, lid_tilt=-7.0, lid_t=0.014, brow_ridge=1.15, brow_fwd=0.15,
                    nose_size=1.24, nose_len=1.12, nose_w=1.15, nose_hook=0.2, nose_bridge=1.25, nose_up=0.0,
                    mouth_w=1.08, mouth_z=-0.235, lip_up=0.80, lip_low=0.98, mouth_curve=-0.07, ear=1.15, ear_out=1.2,
                    nasolabial=0.5, eye_bags=1.0, wrinkles=0.7, blush=0.2, iris="hazel", iris_size=0.50, brow_thick=1.2,
                    brow_arch=0.18, brow_tilt=-0.15, brow_len=1.0, brow_z=0.006, brow_colour="hair_pepper")
    return CharSpec(
        name="rival_vic", body=bp, face=fp, skin="olive",
        outfit=[OF.TShirt(mat="cloth_charcoal", rib="cloth_charcoal", sleeve=0.55, loose=0.5, neck="crew", name="tee",
                          tucked=True),
                OF.Jeans(mat="cloth_khaki_dark", cuff=False, loose=1.15, cargo=True, name="cargos"),
                OF.Vest(mat="cloth_khaki", flap="cloth_khaki_dark", snap="metal_dark", thick=0.012)],
        hair=HR.CapShaggy(mat="hair_darkbrown", cap_mat="fabric_khaki_faded", cap_under="fabric_olive", messy=0.55, seed=9,
                          budget=0.8, front=False, length=0.70, grey_mat="hair_steel", grey=1.0),
        # five o'clock shadow, fading into the cheek
        tints=[(lambda Hh: HR.stubble_region(Hh, "beard", cheek_hi=-0.02, ragged=0.3), 0.95, 0.05, "stubble")],
        wear=[WR.Sneaker(upper="leather_tan", sole="rubber_gum", cap="leather_tan", lace="fabric_brown", stripe=None,
                         high=False, scale=1.08, chunk=0.8, collar="leather_tan", budget=760),
              WR.Bracelet(side="l", watch=True, face_mat="metal_dark", strap_mat="leather_black")],
        hero=True, budget=40000,
        style=dict(energy=1.2, swagger=0.0, weight=1.1, age="adult", posture=-0.9, stride=0.74 * H, sneaky=1.0),
        budgets=dict(head=1.3),          # the broad face needs the triangles (no facets on the cheeks)
    )


def _lou_with_ride():
    s = lou()
    from .clips import ALL_NAMES
    s.anims = list(ALL_NAMES)
    return s


HEROES = {"lou": _lou_with_ride, "celeb_aria": celeb_aria, "bodyguard": bodyguard, "celeb_dirk": celeb_dirk,
          "celeb_kiki": celeb_kiki, "rival_vic": rival_vic}
from .crowd import ALL as CROWD  # noqa: E402
ALL = dict(HEROES)
ALL.update(CROWD)


def get(name):
    return ALL[name]()
