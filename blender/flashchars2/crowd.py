"""Crowd archetypes (ASSET_SPEC.md), three variants each (<name>_a/_b/_c):
built from the same parametric body, face, hair and garment kit as the
heroes at the crowd budget (10k triangles), with the crowd shape keys."""
import numpy as np

from .body import BodyParams
from .character import CharSpec
from .head import FaceParams
from . import hair as HR
from . import outfits as OF
from . import wear as WR

COMMON = ["idle", "idle_bored", "walk", "run", "wave", "point", "cheer", "phone", "phone_photo", "stumble", "sit",
          "argue", "sip_coffee"]


def body(kind, H=None, **kw):
    presets = {
        "avg_m": dict(H=1.76, head_ratio=0.188),
        "dad": dict(H=1.78, head_ratio=0.186, belly=0.065, waist_w=0.080, chest_w=0.084, pelvis_w=0.082, arm_r=0.027),
        "big_m": dict(H=1.84, head_ratio=0.180, belly=0.085, shoulder_w=0.115, chest_w=0.095, chest_d=0.068, waist_w=0.090,
                      waist_d=0.066, pelvis_w=0.088, arm_r=0.031, fore_r=0.026, thigh_r=0.058, calf_r=0.036, neck_r=0.034),
        "slim_m": dict(H=1.80, head_ratio=0.188, shoulder_w=0.096, chest_w=0.074, chest_d=0.054, waist_w=0.062,
                       pelvis_w=0.072, arm_r=0.023, fore_r=0.020, thigh_r=0.046, calf_r=0.030, neck_r=0.026),
        "athletic_m": dict(H=1.80, head_ratio=0.186, shoulder_w=0.110, chest_w=0.086, chest_d=0.062, waist_w=0.066,
                           pelvis_w=0.076, arm_r=0.029, fore_r=0.025, muscle=0.6, neck_r=0.030),
        "old_m": dict(H=1.72, head_ratio=0.190, belly=0.045, neck_fwd=0.022, chest_w=0.080, waist_w=0.078),
        "teen_m": dict(H=1.66, head_ratio=0.200, shoulder_w=0.094, chest_w=0.074, arm_r=0.024, fore_r=0.021),
        "avg_f": dict(H=1.65, head_ratio=0.196, female=True, shoulder_w=0.090, chest_w=0.070, chest_d=0.052, waist_w=0.056,
                      waist_d=0.046, pelvis_w=0.078, pelvis_d=0.058, bust=0.80, butt=1.08, pecs=0.0, traps=0.6,
                      arm_r=0.022, fore_r=0.019, wrist_r=0.0128, thigh_r=0.049, knee_r=0.028, calf_r=0.030,
                      ankle_r=0.016, neck_r=0.0225, foot_len=0.142, foot_w=0.035, hand_len=0.098, knuckles=0.5),
    }
    f = dict(presets["avg_f"])
    presets["curvy_f"] = dict(f, H=1.63, waist_w=0.064, pelvis_w=0.088, bust=1.0, butt=1.25, thigh_r=0.056, belly=0.02, arm_r=0.025)
    presets["slim_f"] = dict(f, H=1.70, waist_w=0.050, pelvis_w=0.072, bust=0.65, thigh_r=0.044, arm_r=0.020)
    presets["athletic_f"] = dict(f, H=1.68, waist_w=0.052, pelvis_w=0.074, bust=0.6, muscle=0.3, thigh_r=0.050, calf_r=0.032)
    presets["teen_f"] = dict(f, H=1.58, head_ratio=0.205, bust=0.5, pelvis_w=0.072, waist_w=0.054)
    presets["old_f"] = dict(f, H=1.60, belly=0.03, waist_w=0.064, neck_fwd=0.020, bust=0.8)
    p = dict(presets[kind])
    if H:
        p["H"] = H
    p.update(kw)
    female = p.get("female", False)
    if female:
        p.setdefault("sh", 0.745)
    return BodyParams(**p)


def face(seed, female=False, age="adult", skin_iris=None, **kw):
    rng = np.random.default_rng(seed)
    j = lambda a, b: float(rng.uniform(a, b))  # noqa: E731
    p = dict(eye_r=j(0.088, 0.100), eye_x=j(0.165, 0.178), nose_size=j(0.75, 1.15), nose_w=j(0.9, 1.2),
             nose_up=j(-0.1, 0.6), mouth_w=j(0.82, 1.0), lip_up=j(0.8, 1.1), lip_low=j(0.9, 1.2),
             mouth_curve=j(0.05, 0.22), jaw_w=j(0.40, 0.56), chin_size=j(0.9, 1.1), cheek=j(0.85, 1.15),
             brow_thick=j(0.7, 1.2), brow_arch=j(0.2, 0.6), ear=j(0.85, 1.05), lid_up=j(22, 30), lid_low=j(-32, -26),
             iris=["brown", "hazel", "blue", "green", "grey", "darkbrown"][int(rng.integers(0, 6))], iris_size=0.50)
    if female:
        p.update(jaw_w=j(0.34, 0.44), chin_w=0.14, lashes=j(0.5, 0.9), female=True, brow_thick=j(0.45, 0.7),
                 brow_arch=j(0.5, 0.9), lip_up=j(1.0, 1.2), lip_low=j(1.1, 1.3), nose_size=j(0.62, 0.85), nasolabial=0.0,
                 blush=j(0.35, 0.5))
    if age == "old":
        p.update(wrinkles=0.5, eye_bags=0.7, nasolabial=0.4, lid_up=19.0)
    elif age == "middle":
        p.update(wrinkles=0.2, eye_bags=0.3, nasolabial=0.2)
    p.update(kw)
    return FaceParams(**p)


def spec(name, b, f, skin, outfit, hair, wear, anims, style=None, regions=None, seed=0, tints=None):
    st = dict(energy=1.0, weight=1.0 + (b.belly * 4.0), age="adult")
    if b.female:
        st["fem"] = 0.7
    st.update(style or {})
    return CharSpec(name=name, body=b, face=f, skin=skin, outfit=outfit, hair=hair, wear=wear, hero=False, budget=15000,
                    style=st, shape_keys="crowd", skin_regions=regions or [], tints=tints or [], seed=seed,
                    anims=COMMON + anims)


def sneaker(upper="fabric_white", sole="rubber_white", stripe="fabric_red", high=False):
    return WR.Sneaker(upper=upper, sole=sole, cap=sole, lace="fabric_white", stripe=stripe, high=high, scale=1.04, chunk=0.85,
                      collar=upper, budget=520)


def oxford(upper="leather_black"):
    return WR.Sneaker(upper=upper, sole="rubber", cap=upper, lace=upper, stripe=None, high=False, scale=1.04, chunk=0.55,
                      collar=upper, name="shoe", budget=480)


def stubble(Hh):
    return HR.stubble_region(Hh, "beard", cheek_hi=-0.03)


# ---------------------------------------------------------------------------
def tourist_m(v):
    if v == "a":
        return spec("crowd_tourist_m_a", body("dad"), face(11, age="middle"), "tan",
                    [OF.TShirt(mat="cloth_floral_teal", rib="cloth_floral_teal", sleeve=0.50, loose=1.2, neck="crew", name="shirt",
                               pattern=("cloth_white", 0.035, 0.22)),
                     OF.Jeans(mat="cloth_beige", shorts=0.40, cuff=False, loose=1.2, name="shorts")],
                    HR.Styled("short", "hair_brown", hat="sunhat", hat_mat="fabric_straw", seed=11),
                    [sneaker("fabric_white"), WR.Sunglasses(kind="wayfarer")], ["carry_bags", "selfie"], seed=11)
    if v == "b":
        return spec("crowd_tourist_m_b", body("avg_m"), face(12), "fair",
                    [OF.TShirt(mat="cloth_floral_red", rib="cloth_floral_red", sleeve=0.50, loose=1.1, name="shirt",
                               pattern=("cloth_yellow", 0.035, 0.25)),
                     OF.Jeans(mat="cloth_khaki", shorts=0.45, cuff=False, loose=1.1, name="shorts")],
                    HR.Styled("short", "hair_blonde", hat="cap", hat_mat="fabric_red", seed=12),
                    [sneaker("fabric_grey", stripe="fabric_navy")], ["carry_bags", "selfie"], seed=12)
    return spec("crowd_tourist_m_c", body("big_m"), face(13, age="middle"), "brown",
                [OF.TShirt(mat="cloth_white", rib="cloth_red", sleeve=0.45, loose=1.2, logo="cloth_red", name="shirt"),
                 OF.Jeans(mat="cloth_denim", shorts=0.40, cuff=False, loose=1.2, name="shorts")],
                HR.Styled("buzz", "hair_black", hat="bucket", hat_mat="fabric_khaki_faded", band_mat="fabric_khaki_faded", seed=13),
                [sneaker("fabric_black", stripe="fabric_white")], ["carry_bags", "selfie"], seed=13)


def tourist_f(v):
    if v == "a":
        return spec("crowd_tourist_f_a", body("avg_f"), face(21, True), "fair",
                    [OF.Dress(mat="cloth_coral", hem=0.17, flare=1.30, belt=None, straps=True, name="sundress")],
                    HR.Styled("bob", "hair_auburn", hat="sunhat", hat_mat="fabric_straw", band_mat="fabric_pink", seed=21),
                    [sneaker("fabric_white", stripe=None), WR.Sunglasses(kind="cateye", frame="plastic_red", size=0.95)],
                    ["carry_bags", "selfie"], seed=21)
    if v == "b":
        return spec("crowd_tourist_f_b", body("curvy_f"), face(22, True, age="middle"), "peach",
                    [OF.TShirt(mat="cloth_lilac", rib="cloth_lilac", sleeve=0.40, loose=0.8, name="tee"),
                     OF.Jeans(mat="cloth_white", hem=0.12, cuff=False, loose=1.0, name="capris")],
                    HR.Styled("bob", "hair_darkbrown", seed=22, length=0.8),
                    [sneaker("fabric_pink", stripe="fabric_white"), WR.Sunglasses(kind="round", size=0.95)],
                    ["carry_bags", "selfie"], seed=22)
    return spec("crowd_tourist_f_c", body("slim_f"), face(23, True), "deep",
                [OF.TShirt(mat="cloth_yellow", rib="cloth_yellow", sleeveless=True, loose=0.6, name="tank"),
                 OF.Jeans(mat="cloth_denim_light", shorts=0.55, cuff=True, loose=0.9, name="shorts")],
                HR.Styled("ponytail", "hair_black", hat="cap", hat_mat="fabric_white", seed=23),
                [sneaker("fabric_white", stripe="fabric_yellow")], ["carry_bags", "selfie"], seed=23)


def fan(v):
    if v == "a":
        return spec("crowd_fan_a", body("teen_f"), face(31, True, lashes=0.6), "light",
                    [OF.TShirt(mat="cloth_hotpink", rib="cloth_white", sleeve=0.40, loose=0.9, logo="cloth_white", name="tee"),
                     OF.Jeans(mat="cloth_denim", cuff=True, loose=0.9)],
                    HR.Styled("ponytail", "hair_chestnut", seed=31),
                    [sneaker("fabric_white", stripe="fabric_pink", high=True)], ["selfie", "cry"],
                    style=dict(energy=1.4, age="teen"), seed=31)
    if v == "b":
        return spec("crowd_fan_b", body("teen_m"), face(32, age="teen"), "olive",
                    [OF.Hoodie(mat="cloth_purple", rib="cloth_purple"), OF.Jeans(mat="cloth_denim_dark", cuff=False, loose=1.1)],
                    HR.Styled("short", "hair_black", hat="cap_back", hat_mat="fabric_black", seed=32),
                    [sneaker("fabric_red", stripe="fabric_white", high=True)], ["selfie", "cry"],
                    style=dict(energy=1.3, age="teen"), seed=32)
    return spec("crowd_fan_c", body("avg_f", H=1.62), face(33, True), "brown",
                [OF.TShirt(mat="cloth_sky", rib="cloth_white", sleeve=0.30, loose=0.5, crop=0.05, tucked=True, name="croptee"),
                 OF.Dress(mat="cloth_black", hem=0.06, flare=1.25, belt=None, straps=False, name="skirt", skirt_only=True)],
                HR.Styled("curly", "hair_black", seed=33),
                [sneaker("fabric_black", stripe="fabric_white", high=True)], ["selfie", "cry"],
                style=dict(energy=1.3), seed=33)


def vendor(v):
    if v == "a":
        return spec("crowd_vendor_a", body("dad"), face(41, age="middle"), "olive",
                    [OF.TShirt(mat="cloth_stripe_white", rib="cloth_white", sleeve=0.50, loose=0.8, tucked=True, name="tee",
                               pattern=("cloth_navy", 0.02, 0.18)),
                     OF.Jeans(mat="cloth_charcoal", cuff=False, loose=1.1, name="trousers"), OF.Apron(mat="cloth_apron_red")],
                    HR.Combo(HR.Styled("short", "hair_black", hat="paper", hat_mat="plastic_cup_white", seed=41),
                             HR.Beard(mat="hair_black", thick=0.035, moustache_only=True, budget=420)),
                    [sneaker("fabric_black", stripe=None)], ["vend"], seed=41)
    if v == "b":
        return spec("crowd_vendor_b", body("curvy_f"), face(42, True, age="middle"), "tan",
                    [OF.TShirt(mat="cloth_white", rib="cloth_white", sleeve=0.45, loose=0.7, tucked=True, name="tee"),
                     OF.Jeans(mat="cloth_denim_dark", cuff=False, loose=1.0), OF.Apron(mat="cloth_yellow", strap="fabric_red")],
                    HR.Styled("ponytail", "hair_brown", hat="cap", hat_mat="fabric_red", seed=42),
                    [sneaker("fabric_white", stripe=None)], ["vend"], seed=42)
    return spec("crowd_vendor_c", body("old_m"), face(43, age="old"), "light",
                [OF.TShirt(mat="cloth_white", rib="cloth_white", sleeve=0.50, loose=0.8, tucked=True, name="tee"),
                 OF.Jeans(mat="cloth_navy", cuff=False, loose=1.1, name="trousers"), OF.Apron(mat="cloth_white", strap="fabric_navy")],
                HR.Combo(HR.Styled("bald", hat="paper", hat_mat="plastic_cup_white", seed=43),
                         HR.Beard(mat="hair_white", thick=0.030, chin=0.05, budget=900)),
                [oxford("leather_brown")], ["vend"], style=dict(energy=0.8, posture=-0.6), seed=43)


def hustler(v):
    if v == "a":
        return spec("crowd_hustler_a", body("athletic_m"), face(51), "deep",
                    [OF.TShirt(mat="cloth_tracksuit_red", rib="cloth_stripe_white", sleeve_len=0.9, loose=1.0, name="trackjacket"),
                     OF.Jeans(mat="cloth_tracksuit_red", cuff=False, pockets=False, loose=1.2, name="trackpants")],
                    HR.Styled("buzz", "hair_black", hat="cap_back", hat_mat="fabric_black", seed=51),
                    [sneaker("fabric_white", stripe="fabric_red", high=True), WR.Necklace(mat="gold", pendant=True, chain=0.004, thick=True),
                     WR.Sunglasses(kind="wayfarer")], ["phone_argue"], style=dict(swagger=0.8), seed=51)
    if v == "b":
        return spec("crowd_hustler_b", body("slim_m"), face(52, age="middle"), "light",
                    [OF.TShirt(mat="cloth_black", rib="cloth_black", sleeve=0.4, loose=0.6, tucked=True, name="tee"),
                     OF.Jeans(mat="cloth_denim_dark", cuff=False, loose=0.9),
                     OF.Jacket(mat="leather_black", open_front=True, lapel=True, lapel_w=0.045, buttons=None, pockets=True,
                               zip_mat="metal_silver", hem=0.06, thick=0.012)],
                    HR.Styled("short", "hair_black", seed=52),
                    [oxford("leather_black"), WR.Necklace(mat="gold", pendant=False, chain=0.003, thick=True)],
                    ["phone_argue"], style=dict(swagger=0.9), tints=[(stubble, 0.6, 0.03, "stubble")], seed=52)
    return spec("crowd_hustler_c", body("avg_m"), face(53), "brown",
                [OF.Hoodie(mat="cloth_black", rib="cloth_black"), OF.Jeans(mat="cloth_grey", cuff=False, pockets=False, loose=1.3, name="sweatpants")],
                HR.Styled("curly", "hair_black", hat="cap", hat_mat="fabric_navy", seed=53),
                [sneaker("fabric_white", stripe="fabric_black", high=True), WR.Necklace(mat="gold", pendant=True, chain=0.0035)],
                ["phone_argue"], style=dict(swagger=0.7), seed=53)


def jogger(v):
    if v == "a":
        return spec("crowd_jogger_a", body("athletic_f"), face(61, True), "light",
                    [OF.TShirt(mat="cloth_teal", rib="cloth_teal", sleeveless=True, loose=0.3, tucked=True, crop=0.03, name="sportstop"),
                     OF.Jeans(mat="cloth_black", shorts=0.62, cuff=False, pockets=False, loose=0.5, name="runshorts")],
                    HR.Styled("ponytail", "hair_blonde", seed=61),
                    [sneaker("fabric_pink", stripe="fabric_white"), WR.Bracelet(side="l", watch=True, face_mat="plastic_screen", strap_mat="plastic_pink")],
                    ["jog"], style=dict(energy=1.3), seed=61)
    if v == "b":
        return spec("crowd_jogger_b", body("athletic_m"), face(62), "tan",
                    [OF.TShirt(mat="cloth_orange", rib="cloth_orange", sleeveless=True, loose=0.6, name="tank"),
                     OF.Jeans(mat="cloth_navy", shorts=0.50, cuff=False, pockets=False, loose=0.8, name="runshorts")],
                    HR.Styled("buzz", "hair_brown", seed=62),
                    [sneaker("fabric_blue", stripe="fabric_yellow")], ["jog"], style=dict(energy=1.3), seed=62)
    return spec("crowd_jogger_c", body("slim_f"), face(63, True), "deep",
                [OF.TShirt(mat="cloth_lilac", rib="cloth_lilac", sleeve_len=0.85, loose=0.3, tucked=True, name="longsleeve"),
                 OF.Jeans(mat="cloth_charcoal", cuff=False, pockets=False, loose=0.25, hem=0.06, name="leggings")],
                HR.Styled("curly", "hair_black", seed=63),
                [sneaker("fabric_white", stripe="fabric_purple")], ["jog"], style=dict(energy=1.3), seed=63)


def dogwalker(v):
    if v == "a":
        return spec("crowd_dogwalker_a", body("avg_f"), face(71, True), "peach",
                    [OF.TShirt(mat="cloth_white", rib="cloth_white", sleeve=0.4, loose=0.6, tucked=True, name="tee"),
                     OF.Jeans(mat="cloth_denim_light", cuff=True, loose=0.9),
                     OF.Jacket(mat="cloth_mint", open_front=True, lapel=False, buttons=None, pockets=False, hem=0.08, thick=0.010,
                               sleeve_len=0.84, name="cardigan")],
                    HR.Styled("bob", "hair_honey", seed=71), [sneaker("fabric_white", stripe=None)], ["walk_dog"], seed=71)
    if v == "b":
        return spec("crowd_dogwalker_b", body("avg_m"), face(72, age="middle"), "light",
                    [OF.Hoodie(mat="cloth_green", rib="cloth_green"), OF.Jeans(mat="cloth_denim", cuff=False, loose=1.0)],
                    HR.Combo(HR.Styled("short", "hair_auburn", seed=72), HR.Beard(mat="hair_auburn", thick=0.025, chin=0.045, budget=900)),
                    [sneaker("fabric_grey", stripe=None)], ["walk_dog"], seed=72)
    return spec("crowd_dogwalker_c", body("old_f"), face(73, True, age="old"), "fair",
                [OF.Dress(mat="cloth_navy", hem=0.26, flare=1.28, belt="leather_brown", straps=True, name="dress"),
                 OF.TShirt(mat="cloth_navy", rib="cloth_navy", sleeve=0.45, loose=0.4, tucked=True, name="sleeves")],
                HR.Styled("short", "hair_silver", hat="sunhat", hat_mat="fabric_straw", band_mat="fabric_navy", seed=73),
                [oxford("leather_tan")], ["walk_dog"], style=dict(energy=0.8, posture=-0.4), seed=73)


def local_m(v):
    if v == "a":
        return spec("crowd_local_m_a", body("slim_m"), face(81), "fair",
                    [OF.TShirt(mat="cloth_navy", rib="cloth_navy", sleeve=0.45, loose=0.9, name="tee"),
                     OF.Jeans(mat="cloth_denim", cuff=True, loose=1.0)],
                    HR.Styled("short", "hair_brown", seed=81), [sneaker("fabric_white", stripe="fabric_navy")], [], seed=81)
    if v == "b":
        return spec("crowd_local_m_b", body("avg_m"), face(82), "brown",
                    [OF.DressShirt(mat="cloth_sky", tie=None, sleeve_len=0.80, tucked=True, name="shirt"),
                     OF.Jeans(mat="cloth_beige", cuff=False, pockets=True, loose=1.0, name="chinos"),
                     OF.Belt(mat="leather_brown", buckle="metal_silver")],
                    HR.Styled("curly", "hair_black", seed=82), [oxford("leather_brown")], [], seed=82)
    return spec("crowd_local_m_c", body("big_m"), face(83, age="middle"), "olive",
                [OF.Hoodie(mat="cloth_maroon", rib="cloth_maroon"),
                 OF.Jeans(mat="cloth_olive", cuff=False, cargo=True, loose=1.2, name="cargos")],
                HR.Combo(HR.Styled("buzz", "hair_darkbrown", hat="cap", hat_mat="fabric_olive", seed=83),
                         HR.Beard(mat="hair_darkbrown", thick=0.030, chin=0.05, budget=900)),
                [sneaker("fabric_black", stripe=None, high=True)], [], seed=83)


def local_f(v):
    if v == "a":
        return spec("crowd_local_f_a", body("avg_f"), face(91, True), "light",
                    [OF.Dress(mat="cloth_green", hem=0.15, flare=1.25, belt="leather_tan", straps=True, name="dress")],
                    HR.Styled("bob", "hair_black", seed=91, length=0.9), [sneaker("fabric_white", stripe=None)], [], seed=91)
    if v == "b":
        return spec("crowd_local_f_b", body("slim_f"), face(92, True), "tan",
                    [OF.TShirt(mat="cloth_cream", rib="cloth_cream", sleeve_len=0.6, loose=0.7, tucked=True, name="blouse"),
                     OF.Jeans(mat="cloth_denim_dark", cuff=False, loose=0.8)],
                    HR.Styled("ponytail", "hair_red", seed=92), [oxford("leather_black")], [], seed=92)
    return spec("crowd_local_f_c", body("curvy_f"), face(93, True, age="middle"), "deep",
                [OF.TShirt(mat="cloth_white", rib="cloth_white", sleeve=0.4, loose=0.6, tucked=True, name="tee"),
                 OF.Jeans(mat="cloth_denim", cuff=False, loose=0.9),
                 OF.Jacket(mat="cloth_denim_light", open_front=True, lapel=True, lapel_w=0.035, buttons=None, pockets=True,
                           hem=0.08, thick=0.011, sleeve_len=0.80, name="denimjacket")],
                HR.Styled("curly", "hair_darkbrown", seed=93), [sneaker("fabric_white", stripe="fabric_red")], [], seed=93)


def cop(v):
    cop_outfit = [OF.TShirt(mat="cloth_navy_cop", rib="cloth_navy_cop", sleeve=0.55, loose=0.6, tucked=True, neck="crew", name="uniform"),
                  OF.Jeans(mat="cloth_navy_cop", cuff=False, pockets=False, loose=1.0, name="trousers"),
                  OF.Belt(mat="leather_black", buckle="metal_silver", big=True, name="dutybelt"), OF.Badge()]
    if v == "a":
        return spec("crowd_cop_a", body("athletic_m"), face(101, brow_tilt=-0.3), "light", cop_outfit,
                    HR.Styled("short", "hair_brown", hat="police", hat_mat="fabric_navy", seed=101),
                    [oxford(), WR.Sunglasses(kind="aviator", frame="metal_silver", lens="plastic_lens_black")], [],
                    style=dict(posture=0.6), seed=101)
    if v == "b":
        return spec("crowd_cop_b", body("athletic_f"), face(102, True, brow_tilt=-0.2), "brown", cop_outfit,
                    HR.Styled("ponytail", "hair_black", hat="police", hat_mat="fabric_navy", seed=102),
                    [oxford()], [], style=dict(posture=0.6), seed=102)
    return spec("crowd_cop_c", body("big_m"), face(103, age="middle"), "tan", cop_outfit,
                HR.Combo(HR.Styled("short", "hair_grey", hat="police", hat_mat="fabric_navy", seed=103),
                         HR.Beard(mat="hair_grey", thick=0.035, moustache_only=True, budget=420)),
                [oxford(), WR.Sunglasses(kind="aviator", frame="gold", lens="plastic_lens_brown")], [],
                style=dict(posture=0.4, weight=1.3), seed=103)


ARCHETYPES = {"crowd_tourist_m": tourist_m, "crowd_tourist_f": tourist_f, "crowd_fan": fan, "crowd_vendor": vendor,
              "crowd_hustler": hustler, "crowd_jogger": jogger, "crowd_dogwalker": dogwalker, "crowd_local_m": local_m,
              "crowd_local_f": local_f, "crowd_cop": cop}

ALL = {}
for _n, _f in ARCHETYPES.items():
    for _v in "abc":
        ALL["%s_%s" % (_n, _v)] = (lambda f=_f, v=_v: f(v))
