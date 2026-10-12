"""Assemble a demo street block from the kit for the combined preview render."""

import math

from mathutils import Vector

from . import common as C

T = 4.0


def assemble(col, registry):
    """Build a 6-tile long boulevard block: shops north, apartments/corner south.
    Returns (lo, hi) bounds of the placed geometry."""
    cache = {}

    def asset(name):
        if name not in cache:
            b = C.AssetBuilder(name)
            registry[name](b)
            root = b.build(col)
            root.hide_render = True
            root.hide_viewport = True
            for c in C.hierarchy(root):
                c.hide_render = True
            cache[name] = root
        return cache[name]

    placed = []

    def place(name, x, y, rot_deg=0.0):
        if name not in registry:
            return None
        root = C.copy_hierarchy(asset(name), col, (x, y, 0), math.radians(rot_deg))
        for o in C.hierarchy(root):
            o.hide_render = False
            o.hide_viewport = False
        placed.append(root)
        return root

    n = 6                                    # tiles along the street (X)
    xs = [(-n / 2 + 0.5 + i) * T for i in range(n)]
    # road runs along X here, so tiles are rotated 90 degrees (their Y axis -> X)
    for i, x in enumerate(xs):
        for lane, y in ((0, -T / 2), (1, T / 2)):
            tile = "road_crosswalk" if i == 0 else ("road_lane_line" if (i % 2 == 1) else "road_straight")
            if tile == "road_lane_line":
                tile = "road_straight"
            place(tile, x, y, 90)
        # north sidewalk (curb faces -Y = the road), south sidewalk rotated 180
        north = {1: "sidewalk_star", 3: "sidewalk_tree_pit", 4: "sidewalk_star"}.get(i, "sidewalk")
        south = {2: "sidewalk_tree_pit", 5: "sidewalk_corner"}.get(i, "sidewalk")
        place(north, x, 1.5 * T, 0)
        place(south, x, -1.5 * T, 180)
    # centre line down the middle of the two lanes (dashes on the shared edge)
    # buildings: footprints start behind the sidewalk (y = 2T) and are 8 m deep
    by_n = 2 * T + 4.0
    place("shop_boutique_8m", xs[0] + 2, by_n, 0)
    place("shop_cafe_8m", xs[2] + 2, by_n, 0)
    place("shop_record_store_8m", xs[4] + 2, by_n, 0)
    by_s = -(2 * T + 4.0)
    place("apartments_12m", xs[1], by_s, 180)
    place("shop_corner_12m", xs[4], by_s, 180)
    place("shop_cinema_16m", xs[1], by_n + 8.0 + 8.0, 0)   # behind, for scale
    # props on the north sidewalk
    place("palm_tree_tall", xs[3], 1.5 * T + 0.15, 0)
    place("palm_tree_short", xs[2], -1.5 * T - 0.15, 0)
    place("street_lamp", xs[1] - 1.2, 1.5 * T - 1.3, 0)
    place("street_lamp", xs[4] + 1.2, -1.5 * T + 1.3, 180)
    place("bench", xs[2] - 1.0, 1.5 * T + 1.2, 180)
    place("cafe_table_set", xs[2] + 1.2, 1.5 * T + 1.0, 0)
    place("cafe_table_set", xs[3] + 1.4, 1.5 * T + 1.0, 30)
    place("trash_can", xs[0] + 0.4, 1.5 * T - 1.3, 0)
    place("planter_box", xs[5] - 0.6, 1.5 * T + 1.3, 0)
    place("fire_hydrant", xs[5] + 1.3, 1.5 * T - 1.3, 0)
    place("newspaper_box", xs[0] - 1.2, 1.5 * T - 1.2, 180)
    place("velvet_rope_stanchion", xs[4] + 0.2, 1.5 * T + 1.5, 0)
    place("bus_stop_shelter", xs[1] + 0.5, -1.5 * T + 1.0, 180)
    place("sidewalk_sign_a", xs[0] + 1.5, 1.5 * T + 0.9, 20)
    place("billboard_roof", xs[4] + 2, by_n + 1.0, 0)
    # parked cars on the north kerb lane, nose +X (so rotated -90)
    place("car_sedan", xs[1], T / 2 + 0.3, -90)
    place("car_sports_low", xs[3] - 0.5, T / 2 + 0.3, -90)
    place("car_hatch", xs[5] - 0.5, T / 2 + 0.3, -90)
    place("car_suv", xs[2] + 0.5, -T / 2 - 0.3, 90)

    lo = Vector((math.inf,) * 3)
    hi = Vector((-math.inf,) * 3)
    for root in placed:
        _, _, (l, h) = C.mesh_stats(root)
        lo = Vector((min(lo.x, l.x), min(lo.y, l.y), min(lo.z, l.z)))
        hi = Vector((max(hi.x, h.x), max(hi.y, h.y), max(hi.z, h.z)))
    # keep the back building out of the framing so the street fills the shot
    hi.y = min(hi.y, by_n + 4.0)
    return lo, hi
