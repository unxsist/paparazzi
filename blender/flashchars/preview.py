"""Headless preview rendering (Cycles CPU, low samples; Workbench fallback)."""
import math
import os

import bpy
from mathutils import Vector

from . import common as C


def setup_render(scene, samples=32, size=(1024, 768), engine="CYCLES"):
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Filmic"
    scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = 0.0
    if engine == "CYCLES":
        scene.render.engine = "CYCLES"
        for o in bpy.data.objects:   # low-poly smooth spheres: avoid terminator artifacts
            if o.type == "MESH":
                o.cycles.shadow_terminator_offset = 0.6
                o.cycles.shadow_terminator_geometry_offset = 0.15
        scene.cycles.device = "CPU"
        scene.cycles.samples = samples
        scene.cycles.preview_samples = samples
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.use_denoising = True
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.denoising_use_gpu = False
        scene.cycles.max_bounces = 4
        scene.cycles.diffuse_bounces = 2
        scene.cycles.glossy_bounces = 2
        scene.cycles.transparent_max_bounces = 2
        scene.cycles.caustics_reflective = False
        scene.cycles.caustics_refractive = False
        scene.render.threads_mode = "AUTO"
    else:
        scene.render.engine = "BLENDER_WORKBENCH"
        sh = scene.display.shading
        sh.light = "STUDIO"
        sh.color_type = "MATERIAL"
        sh.show_shadows = True
        sh.show_cavity = True


def setup_environment(scene, ground_size=40.0, ground=True):
    """Sky-blue world, warm sun, soft fill, light ground plane."""
    world = bpy.data.worlds.get("preview_world") or bpy.data.worlds.new("preview_world")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.42, 0.62, 0.92, 1.0)
    bg.inputs[1].default_value = 0.9

    sun_data = bpy.data.lights.new("preview_sun", "SUN")
    sun_data.energy = 3.2
    sun_data.color = (1.0, 0.95, 0.85)
    sun_data.angle = math.radians(5)
    sun = bpy.data.objects.new("preview_sun", sun_data)
    C.link(sun)
    # sun from the front-right and high, like the game's warm key light
    sun.rotation_euler = sun_direction(elevation=58.0, azimuth=45.0).to_track_quat("Z", "Y").to_euler()

    fill_data = bpy.data.lights.new("preview_fill", "SUN")
    fill_data.energy = 0.8
    fill_data.color = (0.8, 0.9, 1.0)
    fill_data.angle = math.radians(40)
    fill = bpy.data.objects.new("preview_fill", fill_data)
    C.link(fill)
    fill.rotation_euler = sun_direction(elevation=40.0, azimuth=-120.0).to_track_quat("Z", "Y").to_euler()

    if ground:
        import bmesh
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=ground_size * 0.5)
        me = bpy.data.meshes.new("preview_ground")
        bm.to_mesh(me)
        bm.free()
        g = bpy.data.objects.new("preview_ground", me)
        C.link(g)
        mat = bpy.data.materials.new("preview_ground_mat")
        mat.use_nodes = True
        mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.55, 0.52, 0.48, 1)
        mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
        me.materials.append(mat)
    return sun


def sun_direction(elevation, azimuth):
    """Unit vector pointing from the scene towards a light/camera at
    `elevation` degrees above the horizon and `azimuth` degrees around +Y."""
    el, az = math.radians(elevation), math.radians(azimuth)
    return Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))


def world_bounds(objs):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        if o.type != "MESH":
            continue
        eo = o.evaluated_get(depsgraph)
        for corner in eo.bound_box:
            w = eo.matrix_world @ Vector(corner)
            lo.x, lo.y, lo.z = min(lo.x, w.x), min(lo.y, w.y), min(lo.z, w.z)
            hi.x, hi.y, hi.z = max(hi.x, w.x), max(hi.y, w.y), max(hi.z, w.z)
    return lo, hi


def place_camera(scene, lo, hi, elevation=50.0, azimuth=28.0, fill=0.78, lens=85.0,
                 name="preview_cam", depth_margin=1.0):
    """Camera looking at the centre of [lo,hi] from `elevation` degrees above
    the horizon, `azimuth` degrees around +Y (the front)."""
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.sensor_width = 36.0
    cam = bpy.data.objects.new(name, cam_data)
    C.link(cam)
    centre = (lo + hi) * 0.5
    size = hi - lo
    aspect = scene.render.resolution_x / scene.render.resolution_y
    fov_h = 2 * math.atan(cam_data.sensor_width / (2 * cam_data.lens))
    fov_v = 2 * math.atan(math.tan(fov_h / 2) / aspect)
    el, az = math.radians(elevation), math.radians(azimuth)
    d = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    # screen-space extents of the box: horizontal along the camera's right
    # axis, vertical along its up axis (plus depth so nothing clips)
    right = Vector((math.cos(az), -math.sin(az), 0.0))
    up = d.cross(right).normalized()
    half_w = half_h = 0.0
    for cx in (lo.x, hi.x):
        for cy in (lo.y, hi.y):
            for cz in (lo.z, hi.z):
                v = Vector((cx, cy, cz)) - centre
                half_w = max(half_w, abs(v.dot(right)))
                half_h = max(half_h, abs(v.dot(up)))
    depth = max(size.x, size.y, size.z) * 0.5 * depth_margin
    dist = max(half_w / (math.tan(fov_h / 2) * fill), half_h / (math.tan(fov_v / 2) * fill)) + depth
    cam.location = centre + d * dist
    cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    return cam


def render(scene, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


def image_mean(path):
    img = bpy.data.images.load(path)
    px = img.pixels[:]
    n = len(px) // 4
    if n == 0:
        return 0.0
    mean = sum(px[i] + px[i + 1] + px[i + 2] for i in range(0, len(px), 4)) / (3.0 * n)
    bpy.data.images.remove(img)
    return mean


def render_checked(scene, path, engine="CYCLES"):
    try:
        render(scene, path)
        mean = image_mean(path)
        if mean < 0.02:
            raise RuntimeError("render is black (mean %.4f)" % mean)
        return mean
    except Exception as exc:  # fall back to Workbench
        if engine == "CYCLES":
            print("preview: Cycles failed (%s), retrying with Workbench" % exc, flush=True)
            setup_render(scene, engine="WORKBENCH",
                         size=(scene.render.resolution_x, scene.render.resolution_y))
            render(scene, path)
            mean = image_mean(path)
            if mean < 0.02:
                raise RuntimeError("Workbench render is black too (mean %.4f)" % mean)
            return mean
        raise
