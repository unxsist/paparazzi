"""Vertex colours (COLOR_0, ASSET_SPEC.md): R = baked ambient occlusion,
G = edge wear / convexity, B = grime (on character skin: the stubble or blush amount), A = 1
(on character skin: 1 stubble, 0 blush)."""
import bpy
import numpy as np

from . import util as U

ATTR = "Col"


def convexity(obj):
    """Per vertex: positive on convex edges, ~0 on flat, negative in creases."""
    V = U.mesh_verts(obj).astype(np.float64)
    N = U.vertex_normals(obj).astype(np.float64)
    E = U.edges(obj)
    acc = np.zeros(len(V))
    cnt = np.zeros(len(V))
    for a, b in ((E[:, 0], E[:, 1]), (E[:, 1], E[:, 0])):
        d = V[b] - V[a]
        L = np.linalg.norm(d, axis=1) + 1e-9
        c = -np.einsum("ij,ij->i", N[a], d) / L      # >0 when the neighbour falls away (convex)
        np.add.at(acc, a, c)
        np.add.at(cnt, a, 1)
    return acc / np.maximum(cnt, 1)


def bake_ao(objs, samples=48, distance=0.25):
    """Cycles AO bake into the point colour attribute of each object (R)."""
    scene = bpy.context.scene
    prev_engine = scene.render.engine
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    if scene.world is None:
        scene.world = bpy.data.worlds.new("bake_world")
    scene.world.light_settings.distance = distance
    out = {}
    for o in objs:
        U.ensure_color(o, (1, 1, 1, 1), ATTR)
        U.select_only([o], o)
        try:
            bpy.ops.object.bake(type="AO", target="VERTEX_COLORS", use_clear=True)
            a = o.data.color_attributes[ATTR]
            c = np.empty(len(o.data.vertices) * 4, np.float32)
            a.data.foreach_get("color", c)
            out[o.name] = c.reshape(-1, 4)[:, 0].copy()
        except Exception as exc:
            print("AO bake failed for %s (%s); using convexity AO" % (o.name, exc))
            cv = convexity(o)
            out[o.name] = np.clip(1.0 + cv * 2.5, 0.35, 1.0)
    scene.render.engine = prev_engine
    return out


def write_colours(obj, ao, grime=None, wear_gain=3.0, alpha=None):
    n = len(obj.data.vertices)
    cv = convexity(obj)
    wear = np.clip(cv * wear_gain, 0.0, 1.0)
    # AO: lift the floor a little and gamma it so crevices read but nothing goes black
    a = np.clip(ao, 0.0, 1.0) ** 0.85
    g = np.full(n, 0.04, np.float32) if grime is None else grime
    col = np.stack([a, wear, g, np.ones(n) if alpha is None else alpha], axis=1).astype(np.float32)
    attr = U.ensure_color(obj, (1, 1, 1, 1), ATTR)
    attr.data.foreach_set("color", col.ravel())
    return col
