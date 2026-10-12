"""The Flash! cast: one BodyParams per character, same skeleton."""
from .body import BodyParams

CAST = [
    BodyParams(
        name="lou", height=1.55, head_scale=1.12, shoulder_width=0.95, chest=1.0,
        limb_thickness=1.0, hair="short", hair_colour="hair_black", skin="skin_tan",
        top="shirt_red", bottom="denim", shoes="shirt_white", sleeves="short",
        cap_colour="cap_blue", accessories=("cap", "strap"),
    ),
    BodyParams(
        name="bodyguard", height=1.95, head_scale=0.92, shoulder_width=1.45, chest=1.25,
        belly=0.15, limb_thickness=1.3, hair="bald", skin="skin_dark",
        top="suit_black", bottom="suit_black", shoes="rubber", sleeves="long",
        accessories=("sunglasses_band", "earpiece", "shirt_v", "tie"),
    ),
    BodyParams(
        name="rival_pap", height=1.75, head_scale=0.98, shoulder_width=0.85, chest=0.85,
        limb_thickness=0.72, hair="stubble", hair_colour="hair_grey", skin="skin_light",
        top="vest_khaki", bottom="denim", shoes="rubber", sleeves="long",
        sleeve_colour="shirt_white", cap_colour="hair_grey",
        accessories=("cap", "vest_pockets"),
    ),
    BodyParams(
        name="celeb_pop", height=1.68, head_scale=1.02, shoulder_width=0.85, chest=0.9,
        limb_thickness=0.85, hair="ponytail", hair_colour="hair_pink", skin="skin_light",
        top="dress_pink", bottom="dress_pink", shoes="gold", sleeves="none",
        legs_bare=True, accessories=("sunglasses_big", "necklace", "dress", "belt", "bracelet"),
    ),
    BodyParams(
        name="celeb_action", height=1.85, head_scale=1.0, shoulder_width=1.25, chest=1.2,
        belly=0.6, limb_thickness=1.2, hair="slicked", hair_colour="hair_grey",
        skin="skin_light", top="shirt_white", bottom="suit_black", shoes="leather",
        sleeves="long", sleeve_colour="leather", accessories=("leather_jacket", "jaw"),
    ),
    BodyParams(
        name="celeb_influencer", height=1.65, head_scale=1.02, shoulder_width=0.88, chest=0.9,
        limb_thickness=0.85, hair="long", hair_colour="hair_blonde", skin="skin_light",
        top="shirt_white", bottom="denim", shoes="shirt_white", sleeves="none",
        midriff_bare=True, accessories=("phone",),
    ),
]

BY_NAME = {p.name: p for p in CAST}
