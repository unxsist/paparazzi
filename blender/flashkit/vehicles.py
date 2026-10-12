"""Parked stylized cars: 4.4 m long, nose +Y, origin at ground centre.

Body = side-profile polygon (YZ) extruded along X with a big soft bevel, a
glass cabin band, a roof slab, lights and bumpers.  Wheels are separate child
objects named wheel_fl / wheel_fr / wheel_rl / wheel_rr (origin at the hub,
spin about local X).
"""

TIRE_SEGMENTS = 16


def _wheels(b, track, base, radius, width=0.24):
    for name, sx, sy in (("wheel_fl", -1, 1), ("wheel_fr", 1, 1), ("wheel_rl", -1, -1), ("wheel_rr", 1, -1)):
        w = b.child(name, (sx * track / 2, sy * base / 2, radius))
        w.cylinder(radius, width, (0, 0, 0), "dark_metal", segments=TIRE_SEGMENTS, axis="X",
                   bevel=radius * 0.16, bevel_segments=2)
        w.cylinder(radius * 0.58, width + 0.03, (0, 0, 0), "chrome", segments=12, axis="X",
                   bevel=0.02, bevel_segments=1)
        w.cylinder(radius * 0.22, width + 0.06, (0, 0, 0), "dark_metal", segments=8, axis="X", bevel=0.01, bevel_segments=1)


def _car(b, color, width, lower, cabin, roof, wheels, lights_z, tail_z, mirrors_at, extras=None, cabin_inset=0.09):
    hw = width / 2
    # soft lower body
    b.profile_x(lower, -hw, hw, color, bevel=0.13, segments=3, profile=0.6)
    # glass cabin band, a little narrower than the body
    b.profile_x(cabin, -hw + cabin_inset, hw - cabin_inset, "glass", bevel=0.05, segments=2)
    # roof slab in the body colour sitting on the glass
    rx, ry, rz, rl = roof
    b.box((width - 2 * cabin_inset + 0.04, rl, 0.09), (0, ry, rz), color, bevel=0.04, segments=2)
    # bumpers, grille, lights, plate
    nose = lower[0][0] if lower[0][0] > 0 else max(y for y, _ in lower)
    tail = min(y for y, _ in lower)
    zb = lower[0][1] + 0.12
    b.box((width - 0.1, 0.22, 0.2), (0, nose - 0.06, zb), "dark_metal", bevel=0.06, segments=2)
    b.box((width - 0.1, 0.22, 0.2), (0, tail + 0.06, zb), "dark_metal", bevel=0.06, segments=2)
    b.box((0.9, 0.08, 0.14), (0, nose - 0.02, lights_z - 0.02), "dark_metal", bevel=0.015, segments=1)
    for sx in (-1, 1):
        b.box((0.36, 0.16, 0.16), (sx * (hw - 0.32), nose - 0.05, lights_z), "white", bevel=0.03, segments=2)
        b.box((0.34, 0.14, 0.14), (sx * (hw - 0.30), tail + 0.05, tail_z), "red", bevel=0.03, segments=2)
        # mirrors sit on the beltline (top of the lower body) so they touch the body
        mx, my, mz = mirrors_at
        belt = max(z for _, z in lower)
        b.box((0.20, 0.10, 0.09), (sx * (hw + 0.04), my, belt - 0.005), "dark_metal", bevel=0.02, segments=1)
    b.box((0.42, 0.03, 0.12), (0, tail - 0.06, zb + 0.02), "white", bevel=0)
    if extras:
        extras(b)
    _wheels(b, *wheels)


def car_sedan(b):
    _car(
        b, "lilac", 1.85,
        lower=[(2.2, 0.30), (2.2, 0.62), (2.12, 0.82), (1.0, 0.90), (-1.3, 0.90), (-2.15, 0.84), (-2.2, 0.60), (-2.2, 0.30)],
        cabin=[(1.05, 0.86), (0.45, 1.40), (-0.80, 1.40), (-1.35, 0.86)],
        roof=(0, -0.18, 1.42, 1.30),
        wheels=(1.64, 2.8, 0.34),
        lights_z=0.66, tail_z=0.70, mirrors_at=(0, 0.9, 1.0),
    )


def car_hatch(b):
    _car(
        b, "mustard", 1.80,
        lower=[(2.2, 0.32), (2.2, 0.66), (2.1, 0.86), (1.1, 0.94), (-2.0, 0.94), (-2.2, 0.80), (-2.2, 0.32)],
        cabin=[(1.15, 0.90), (0.50, 1.50), (-1.60, 1.50), (-2.05, 0.90)],
        roof=(0, -0.55, 1.52, 2.0),
        wheels=(1.60, 2.7, 0.33),
        lights_z=0.70, tail_z=0.86, mirrors_at=(0, 1.0, 1.06),
    )


def car_suv(b):
    def extras(b):
        for sx in (-1, 1):
            b.box((0.07, 2.2, 0.07), (sx * 0.72, -0.55, 1.90), "dark_metal", bevel=0.015, segments=1)
        b.box((1.7, 0.2, 0.12), (0, -2.22, 0.95), "dark_metal", bevel=0.03, segments=1)   # rear step
    _car(
        b, "mint", 1.95,
        lower=[(2.2, 0.42), (2.2, 0.82), (2.1, 1.04), (1.3, 1.10), (-2.1, 1.10), (-2.2, 0.92), (-2.2, 0.42)],
        cabin=[(1.35, 1.06), (0.75, 1.76), (-1.95, 1.76), (-2.15, 1.06)],
        roof=(0, -0.60, 1.78, 2.6),
        wheels=(1.72, 2.9, 0.40, 0.28),
        lights_z=0.86, tail_z=1.0, mirrors_at=(0, 1.2, 1.22),
        extras=extras,
    )


def car_sports_low(b):
    def extras(b):
        b.box((1.7, 0.32, 0.05), (0, -1.95, 0.98), "red", bevel=0.015, segments=1)        # spoiler
        for sx in (-1, 1):
            b.box((0.08, 0.2, 0.25), (sx * 0.7, -1.95, 0.84), "dark_metal", bevel=0.01, segments=1)
        b.box((0.8, 0.06, 0.12), (0, 2.19, 0.33), "dark_metal", bevel=0.01, segments=1)   # low intake
    _car(
        b, "red", 2.0,
        lower=[(2.2, 0.22), (2.2, 0.44), (2.0, 0.58), (0.6, 0.70), (-1.4, 0.74), (-2.1, 0.74), (-2.2, 0.56), (-2.2, 0.22)],
        cabin=[(0.70, 0.68), (0.0, 1.10), (-1.10, 1.10), (-1.55, 0.72)],
        roof=(0, -0.55, 1.12, 0.95),
        wheels=(1.80, 2.9, 0.33, 0.28),
        lights_z=0.52, tail_z=0.62, mirrors_at=(0, 0.55, 0.82),
        extras=extras,
    )


GENERATORS = {
    "car_sedan": car_sedan,
    "car_hatch": car_hatch,
    "car_suv": car_suv,
    "car_sports_low": car_sports_low,
}
