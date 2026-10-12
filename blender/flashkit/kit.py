"""Assemble a demo Boulevard block from the kit for the combined preview render.

Street runs along world X.  North side (+Y) assets are rotated 180 degrees so
their +Y fronts face the road; cars are rotated so their +Y noses point along X.
"""

import math

from mathutils import Vector

from . import common as C

T = 4.0


def assemble(col, registry):
    """Nine tiles of boulevard with shops both sides.  Returns (lo, hi) bounds."""
    cache = {}

    def asset(name):
        if name not in cache:
            b = C.AssetBuilder(name)
            registry[name](b)
            root = b.build(col)
            for o in C.hierarchy(root):
                o.hide_render = True
                o.hide_viewport = True
            cache[name] = root
        return cache[name]

    placed = []

    def place(name, x, y, rot_deg=0.0, z=0.0):
        root = C.copy_hierarchy(asset(name), col, (x, y, z), math.radians(rot_deg))
        for o in C.hierarchy(root):
            o.hide_render = False
            o.hide_viewport = False
        placed.append(root)
        return root

    n = 9
    xs = [(-n / 2 + 0.5 + i) * T for i in range(n)]
    for i, x in enumerate(xs):
        for y in (-T / 2, T / 2):
            tile = "road_crosswalk" if i in (0, n - 1) else "road_straight"
            place(tile, x, y, 90)
        north = {2: "sidewalk_star", 4: "sidewalk_tree_pit", 6: "sidewalk_star"}.get(i, "sidewalk")
        south = {3: "sidewalk_tree_pit", 7: "sidewalk_star"}.get(i, "sidewalk")
        if i == n - 1:
            north, south = "sidewalk_corner", "sidewalk_corner"
        # corner tile has curbs on local -Y and +X: north-east corner is unrotated,
        # south-east corner rotated +90 so the curbs face the road (+Y) and the cross street (+X)
        place(north, x, 1.5 * T, 0)
        place(south, x, -1.5 * T, 90 if south == "sidewalk_corner" else 180)
    # buildings: footprints start behind the sidewalks (|y| = 8), 8 m deep, fronts facing the road
    yn, ys = 2 * T + 4.0, -(2 * T + 4.0)
    x0 = xs[0] - T / 2
    place("apartments_12m", x0 + 6.0, yn, 180)
    place("shop_boutique_8m", x0 + 16.0, yn, 180)
    place("shop_cafe_8m", x0 + 24.0, yn, 180)
    place("shop_record_store_8m", x0 + 32.0, yn, 180)
    place("shop_cinema_16m", x0 + 8.0, ys, 0)
    place("shop_corner_12m", x0 + 30.0, ys, 0)
    place("billboard_roof", x0 + 16.0, yn + 1.5, 180, z=7.4)      # on the boutique roof
    # props on the north sidewalk (y in [4, 8]) and south sidewalk (y in [-8, -4])
    place("palm_tree_tall", xs[4], 1.5 * T + 0.15, 0)
    place("palm_tree_short", xs[3], -1.5 * T - 0.15, 0)
    place("street_lamp", xs[1], 1.5 * T - 1.2, 0)
    place("street_lamp", xs[7], 1.5 * T - 1.2, 0)
    place("street_lamp", xs[4], -1.5 * T + 1.2, 0)
    place("bench", xs[1] + 1.2, 1.5 * T + 1.3, 180)
    place("cafe_table_set", xs[5] - 0.6, 1.5 * T + 0.9, 0)
    place("cafe_table_set", xs[5] + 1.6, 1.5 * T + 1.1, 25)
    place("trash_can", xs[2] - 1.5, 1.5 * T - 1.4, 0)
    place("planter_box", xs[6] + 1.6, 1.5 * T + 1.3, 0)
    place("fire_hydrant", xs[7] + 1.4, 1.5 * T - 1.4, 0)
    place("newspaper_box", xs[0] + 0.4, 1.5 * T - 1.3, 180)
    place("velvet_rope_stanchion", xs[1] - 0.2, -1.5 * T + 1.4, 0)
    place("velvet_rope_stanchion", xs[2] - 0.2, -1.5 * T + 1.4, 0)
    place("bus_stop_shelter", xs[6] - 1.0, -1.5 * T + 1.2, 180)
    place("sidewalk_sign_a", xs[6] - 1.0, 1.5 * T + 0.6, 160)
    place("sidewalk_sign_a", xs[8] - 1.0, -1.5 * T - 0.6, 10)
    # parked cars hugging the curbs, noses along +X / -X
    place("car_sedan", xs[2] + 0.5, T + 0.6 - T / 2, -90)
    place("car_sports_low", xs[5] + 0.5, T + 0.6 - T / 2, -90)
    place("car_hatch", xs[1] - 0.3, -(T + 0.6 - T / 2), 90)
    place("car_suv", xs[6] + 0.8, -(T + 0.6 - T / 2), 90)

    lo = Vector((math.inf,) * 3)
    hi = Vector((-math.inf,) * 3)
    for root in placed:
        _, _, (l, h) = C.mesh_stats(root)
        lo = Vector((min(lo.x, l.x), min(lo.y, l.y), min(lo.z, l.z)))
        hi = Vector((max(hi.x, h.x), max(hi.y, h.y), max(hi.z, h.z)))
    return lo, hi
