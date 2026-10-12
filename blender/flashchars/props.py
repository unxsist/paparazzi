"""Small props: the chunky DSLR camera (camera_dslr.glb).

Origin at the grip (where the right hand holds it), lens pointing +Y,
camera up = +Z.  Attach to the `camera_hold` bone with identity transform.
"""
import math

from mathutils import Matrix, Vector

from . import common as C


def build_camera_dslr(name="camera_dslr"):
    root = C.new_empty(name, (0, 0, 0), size=0.05)
    bw, bd, bh = 0.15, 0.065, 0.095          # body width (x), depth (y), height (z)
    body_c = Vector((-0.045, 0.0, 0.0))        # body centre relative to the grip origin
    parts = [
        C.rounded_box("body", (bw, bd, bh), body_c, bevel=0.012, material="dark_metal"),
        C.rounded_box("grip", (0.045, bd + 0.02, bh * 0.92), Vector((0.0, 0.004, 0.0)), bevel=0.014,
                      material="rubber"),
        C.rounded_box("prism", (0.05, 0.05, 0.03), body_c + Vector((0.0, 0.0, bh * 0.5 + 0.012)),
                      bevel=0.01, taper_top=(0.8, 0.8), material="dark_metal"),
        C.rounded_box("flash", (0.06, 0.03, 0.012), body_c + Vector((0.0, 0.004, bh * 0.5 + 0.033)),
                      bevel=0.004, material="shirt_white"),
        C.cylinder("lens", body_c + Vector((0.0, bd * 0.5 - 0.005, 0.0)), body_c + Vector((0.0, bd * 0.5 + 0.075, 0.0)),
                   0.034, segments=16, material="dark_metal", bevel=0.005),
        C.cylinder("lens_ring", body_c + Vector((0.0, bd * 0.5 + 0.045, 0.0)), body_c + Vector((0.0, bd * 0.5 + 0.06, 0.0)),
                   0.037, segments=16, material="chrome", bevel=0.003),
        C.cylinder("lens_glass", body_c + Vector((0.0, bd * 0.5 + 0.074, 0.0)), body_c + Vector((0.0, bd * 0.5 + 0.079, 0.0)),
                   0.028, segments=16, material="eye_dark"),
        C.cylinder("shutter", Vector((0.0, 0.0, bh * 0.46)), Vector((0.0, 0.0, bh * 0.46 + 0.012)), 0.008,
                   segments=10, material="gold", bevel=0.002),
        C.rounded_box("screen", (0.06, 0.006, 0.045), body_c + Vector((-0.01, -bd * 0.5 - 0.002, -0.005)),
                      bevel=0.002, material="eye_dark"),
    ]
    mesh = C.join_objects(parts, name + "_mesh")
    C.recalc_normals(mesh)
    mesh.parent = root
    return root
