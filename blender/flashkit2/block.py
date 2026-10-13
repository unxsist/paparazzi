"""Assemble a 48 m stretch of the boulevard from the kit and render it.

Layout mirrors godot/src/World/Boulevard.cs: road pieces at x = -16, 0 (crosswalk), 16; sidewalks centred
at y = +-18 (the north side, +Y, rotated 180 degrees so the kerb faces the road); buildings centred at
y = +-27 with fronts facing the road; palms in the median every 12 m; lamps 0.6 m from the kerb.

Renders (blender/previews/v2/):
  blvd_block.png        the game camera (pitch 65, 34 m boom, 35 deg vertical FOV) on Lou's start spot
                        on the north sidewalk, looking north
  blvd_block_roofs.png  the same camera on the south sidewalk: the near-side roofs fill the bottom
  blvd_block_close.png  low street-level view down the boulevard toward the sun, like the concept
"""

import math
import os

import bpy
from mathutils import Matrix, Vector

from . import core as C
from . import preview as P

NORTH = [("bldg_cafe_8m", 8), ("bldg_boutique_12m", 12), ("bldg_records_8m", 8), ("bldg_cinema_24m", 24)]
SOUTH = [("bldg_apartments_16m", 16), ("bldg_corner_12m", 12), ("bldg_hotel_16m", 16), ("bldg_diner_12m", 12)]


def _instance(src_root, col, loc, rz):
    mapping = {}
    for src in C.hierarchy(src_root):
        dup = src.copy()
        col.objects.link(dup)
        mapping[src] = dup
    for src, dup in mapping.items():
        if src.parent in mapping:
            dup.parent = mapping[src.parent]
            dup.matrix_parent_inverse = src.matrix_parent_inverse.copy()
    root = mapping[src_root]
    # compose with the source root's own transform (identity for kit builds; the importer's axis
    # conversion for assets read back from .glb)
    root.matrix_world = Matrix.Translation(Vector(loc)) @ Matrix.Rotation(rz, 4, "Z") @ src_root.matrix_world
    return root


def render_block(scene, reg, built, keep, prev_dir, samples, build_asset, look=None):
    col = C.new_collection("_block")

    def get(name):
        if name not in built:
            if name not in reg:
                return None
            fn, kind = reg[name]
            root, c, meta = build_asset(name, fn, kind, keep)
            P.apply_preview_materials(root)
            C.set_excluded(c, True)
            built[name] = (root, c)
        return built[name][0]

    _assemble(col, get)
    render_views(scene, prev_dir, samples, look)
    return col


def _assemble(col, get):
    placed = []

    def place(name, x, y, rz=0.0, z=0.0):
        src = get(name)
        if src is None:
            return None
        root = _instance(src, col, (x, y, z), rz)
        placed.append(root)
        return root

    # street
    xs = (-32, -16, 0, 16, 32, 48, 64, 80)
    for x in xs:
        place("blvd_road_crosswalk_16m" if x in (0, 64) else "blvd_road_16m", x, 0)
    for i, x in enumerate(xs):
        place("blvd_sidewalk_stars_16m" if i % 2 == 0 else "blvd_sidewalk_16m", x, 18, math.pi)
        place("blvd_sidewalk_16m", x, -18, 0.0)
    # buildings: north row faces -Y (rotated), south row faces +Y; extend a little past the 48 m
    for rowdef, y, rz in ((NORTH, 27.0, math.pi), (SOUTH, -27.0, 0.0)):
        x = -42.0
        seq = rowdef[-2:] + rowdef + rowdef[1:] + rowdef[:2]
        for name, w in seq:
            if x > 88:
                break
            if get(name) is not None:
                place(name, x + w / 2, y, rz)
            x += w
    # palms in the median every 12 m, palms in the pits of every other sidewalk piece
    for x in range(-30, 90, 12):
        if abs(x) > 3.5 and abs(x - 64) > 3.5:
            place("palm_tall", x, 0.0, rz=(x * 0.37) % (2 * math.pi), z=0.15)
    for i, x in enumerate(xs):
        if i % 2 == 0:
            place("palm_medium", x + 4, 16.8, rz=1.3 + i, z=0.15)     # north pieces rotated: pit at x + 4
        else:
            place("palm_medium", x - 4, -16.2, rz=0.4 + i, z=0.15)
    # lamps, meters
    for x in range(-36, 92, 12):
        place("lamp_ornate", x + 4, 15.6, rz=math.pi, z=0.15)
        place("lamp_ornate", x + 4, -15.6, rz=0.0, z=0.15)
    for x in (-23, -14, -11, 11, 14, 23):
        place("parking_meter", x, 15.45, rz=math.pi, z=0.15)
        place("parking_meter", x + 1.5, -15.45, rz=0.0, z=0.15)
    place("traffic_light", 3.6, 15.5, rz=math.pi, z=0.15)
    place("traffic_light", -3.6, -15.5, rz=0.0, z=0.15)
    # north sidewalk life (Lou's side)
    place("trash_can_metal", -12.5, 16.0, z=0.15)
    place("trash_can_metal", 9.8, 16.0, z=0.15)
    place("newspaper_box", -9.6, 16.1, rz=math.pi, z=0.15)
    place("newspaper_box", -9.0, 16.1, rz=math.pi, z=0.15)
    place("bench_slats", 1.0 + 12.0, 16.4, rz=math.pi, z=0.15)
    place("fire_hydrant", -2.2, 15.55, z=0.15)
    place("cafe_set", -8.4, 19.2, rz=0.3, z=0.15)          # under the cafe awning (cafe spans x -10..-2)
    place("cafe_set", -5.4, 19.4, rz=-0.5, z=0.15)
    place("planter_topiary", -1.2, 20.4, z=0.15)            # boutique spans -2..10
    place("planter_topiary", 9.2, 20.4, z=0.15)
    place("planter_flowers", 14.0, 20.5, rz=math.pi, z=0.15)  # records 10..18
    place("star_map_stand", 16.4, 16.6, rz=math.pi * 0.9, z=0.15)
    place("velvet_rope_pair", 28.0, 19.6, rz=math.pi, z=0.15)  # cinema 18..42
    place("velvet_rope_pair", 32.0, 19.6, rz=math.pi, z=0.15)
    place("bougainvillea_wall", -30.0, 20.85, rz=math.pi, z=0.15)
    # v3 street life on the north sidewalk (Lou's side): building fronts at y = 21, kerb at y = 15
    for x in (-8.4, -5.4):
        place("cafe_umbrella", x, 19.3, z=0.15)
    place("patio_heater", -7.0, 20.3, z=0.15)
    place("sandwich_board", -3.2, 18.9, rz=math.pi * 0.95, z=0.15)
    place("flower_stand", 13.6, 17.4, rz=math.pi, z=0.15)
    place("bike_rack", -13.4, 16.3, rz=math.pi, z=0.15)
    place("scooter_parked", -11.4, 15.9, rz=math.pi * 0.55, z=0.15)
    for x in (24.0, 26.0, 34.0, 36.0):
        place("bollard", x, 15.7, z=0.15)
    place("planter_bird_of_paradise", -1.0, 20.25, rz=math.pi, z=0.15)
    place("planter_bird_of_paradise", 17.2, 20.25, rz=math.pi, z=0.15)
    place("mailbox", 11.0, 16.3, rz=math.pi, z=0.15)
    place("phone_booth", -17.0, 16.3, rz=math.pi * 1.5, z=0.15)
    place("street_sign", 3.9, 15.7, rz=math.pi, z=0.15)
    place("newsstand_kiosk", -28.0, 17.9, rz=math.pi, z=0.15)
    place("jacaranda", -36.0, 16.8, z=0.15)
    place("potted_palm", 29.0, 20.4, z=0.15)
    place("atm", 40.6, 20.6, rz=math.pi, z=0.15)
    # skinny Washingtonias rising behind the rows and along the far blocks, the LA skyline of the concept
    for x, y in ((-30, 37), (-6, 39), (9, 36.5), (31, 38), (52, 37), (70, 39), (-24, -38), (14, -37), (46, -39),
                 (78, -36.5), (92, 24), (100, -25)):
        place("palm_skinny", x, y, rz=(x * 0.7) % 6.28)
    place("backdrop_hills", 0.0, 0.0)
    # south sidewalk
    place("bollard", -2.0, -15.7, z=0.15)
    place("bollard", 2.0, -15.7, z=0.15)
    place("bike_rack", 22.0, -16.3, z=0.15)
    place("potted_palm", -25.0, -20.4, z=0.15)
    place("potted_palm", -9.0, -20.4, z=0.15)
    place("street_sign", -3.9, -15.7, z=0.15)
    place("hotdog_cart", 8.0, -17.2, rz=math.pi, z=0.15)
    place("bus_stop_shelter", -12.0, -16.9, rz=math.pi, z=0.15)
    place("trash_can_metal", -8.8, -16.0, z=0.15)
    place("planter_flowers", 4.0, -20.4, z=0.15)
    place("bench_slats", 16.0, -16.4, rz=0.0, z=0.15)
    place("newspaper_box", 18.6, -16.1, rz=0.0, z=0.15)
    # cars: parked along the kerbs (noses along the traffic: south side +X, north side -X) and in the lanes
    cars = [("car_taxi", -9.0, 10.75, math.pi / 2), ("car_convertible", -4.5, 13.8, math.pi / 2),
            ("car_sedan", 6.5, 13.8, math.pi / 2), ("car_suv", 18.5, 13.8, math.pi / 2),
            ("bus_tour", 13.0, 7.25, math.pi / 2), ("car_limo", -15.0, -13.8, -math.pi / 2),
            ("van_delivery", 20.0, -13.8, -math.pi / 2), ("car_taxi", 2.0, -3.75, -math.pi / 2),
            ("car_sedan", -21.0, -7.25, -math.pi / 2)]
    for name, x, y, rz in cars:
        place(name, x, y, rz=rz)

    return placed


def _render(scene, path, samples, look):
    P.setup_render(scene, samples, (960, 540))
    if look:
        scene.view_settings.look = look
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def render_views(scene, prev_dir, samples, look=None):
    # golden hour: sun 14 degrees up, from ahead-right of the game camera (south-east), long shadows
    P.setup_golden_hour(scene, sun_elev=14.0, sun_az=-32.0, sun_strength=8.5, sky_strength=0.2)
    cam = P.camera(scene)
    P.game_camera(cam, (0.0, 17.0, 0.15), pitch=65.0, dist=34.0, fov_v=35.0)
    _render(scene, os.path.join(prev_dir, "blvd_block.png"), samples, look)
    P.game_camera(cam, (2.0, -16.5, 0.15), pitch=65.0, dist=34.0, fov_v=35.0)
    _render(scene, os.path.join(prev_dir, "blvd_block_roofs.png"), samples, look)
    P.look_at(cam, (-23.0, 17.2, 1.55), (6.0, 9.0, 4.2), fov_v_deg=44.0)
    _render(scene, os.path.join(prev_dir, "blvd_block_close.png"), samples, look)
    # down the boulevard toward the hills and the SUNSET BAY sign, as through the viewfinder
    P.look_at(cam, (-20.0, 13.6, 1.6), (200.0, 0.0, 14.0), fov_v_deg=24.0)
    _render(scene, os.path.join(prev_dir, "blvd_block_far.png"), samples, look)


def render_block_from_glb(scene, models_dir, prev_dir, samples, look="AgX - Punchy"):
    """Re-render the block from the exported .glb files (no rebuild or bake): import each needed asset once,
    map its materials to the preview versions and its COLOR_0 to the "Col" attribute the previews read."""
    import re
    keep = C.new_collection("_glb_src")
    col = C.new_collection("_block")
    cache = {}

    def get(name):
        if name in cache:
            return cache[name]
        path = os.path.join(models_dir, name + ".glb")
        if not os.path.exists(path):
            cache[name] = None
            return None
        before = set(bpy.data.objects)
        lc = C.layer_col(keep)
        bpy.context.view_layer.active_layer_collection = lc
        bpy.ops.import_scene.gltf(filepath=path)
        new = [o for o in bpy.data.objects if o not in before]
        root = next((o for o in new if o.parent is None and o.name.startswith(name)), None)
        for o in new:
            if o.type != "MESH":
                continue
            me = o.data
            for ca in list(me.color_attributes):
                if ca.name != "Col":
                    ca.name = "Col"
                    break
            for i, m in enumerate(me.materials):
                if m is None:
                    continue
                base = re.sub(r"\.\d{3}$", "", m.name)
                if base in MATS_NAMES():
                    me.materials[i] = P.preview_material(base)
        cache[name] = root
        return root

    _assemble(col, get)
    C.set_excluded(keep, True)
    render_views(scene, prev_dir, samples, look)


def MATS_NAMES():
    from .core import MATS
    return MATS
