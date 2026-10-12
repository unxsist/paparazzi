"""Street tiles: 4 m x 4 m modular road and sidewalk pieces.

Origin is the tile centre at ground level (z = 0).  Road surface is z = 0,
sidewalk surface is z = 0.15.  Tile borders are never beveled so neighbouring
tiles butt without hairline grooves.
"""

from .common import star_points

TILE = 4.0
HALF = TILE / 2
ROAD_THICK = 0.06        # road slab goes from -0.06 to 0
EDGE_W = 0.28            # lane-edge inset strip width
EDGE_DROP = 0.012        # how far the inset strip sits below the asphalt
CURB_H = 0.15
CURB_W = 0.30


# --------------------------------------------------------------------------- #
# Roads
# --------------------------------------------------------------------------- #

def road_base(b):
    """Asphalt slab with a subtle lane-edge inset along both X borders."""
    inner = HALF - EDGE_W
    chamfer = 0.02
    b.profile_y(
        [(-inner, -ROAD_THICK), (inner, -ROAD_THICK), (inner, -EDGE_DROP),
         (inner - chamfer, 0.0), (-(inner - chamfer), 0.0), (-inner, -EDGE_DROP)],
        -HALF, HALF, "asphalt", bevel=0)
    for sx in (-1, 1):
        b.box((EDGE_W, TILE, ROAD_THICK - EDGE_DROP),
              (sx * (HALF - EDGE_W / 2), 0, -(ROAD_THICK + EDGE_DROP) / 2),
              "asphalt_edge", bevel=0)


def road_straight(b):
    road_base(b)


def road_lane_line(b):
    road_base(b)
    # dashed centre line, 1 m dash / 1 m gap, period matches the tile size
    for y in (-1.0, 1.0):
        b.box((0.14, 1.0, 0.03), (0, y, -0.015 + 0.008), "white", bevel=0.006, segments=1)


def road_crosswalk(b):
    road_base(b)
    # zebra stripes run along the travel direction (Y), repeat across X with a 1 m period
    for x in (-1.5, -0.5, 0.5, 1.5):
        b.box((0.5, 2.8, 0.04), (x, 0, -0.02 + 0.014), "white", bevel=0.012, segments=2)


# --------------------------------------------------------------------------- #
# Sidewalks
# --------------------------------------------------------------------------- #

def _curb_straight(b, x0=-HALF, x1=HALF):
    """Curb stone along the -Y edge (faces the road).  Beveled so it catches light."""
    b.box((x1 - x0, CURB_W, CURB_H), ((x0 + x1) / 2, -HALF + CURB_W / 2, CURB_H / 2),
          "curb", bevel=0.035, segments=2)


def _slab(b, x0, x1, y0, y1):
    b.box((x1 - x0, y1 - y0, CURB_H), ((x0 + x1) / 2, (y0 + y1) / 2, CURB_H / 2), "sidewalk", bevel=0)


def _slab_with_hole(b, hx0, hx1, hy0, hy1, y_min=-HALF + CURB_W):
    """Sidewalk slab (behind the curb) built in four pieces around a rectangular hole."""
    _slab(b, -HALF, HALF, hy1, HALF)          # north strip
    _slab(b, -HALF, HALF, y_min, hy0)         # south strip
    _slab(b, -HALF, hx0, hy0, hy1)            # west
    _slab(b, hx1, HALF, hy0, hy1)             # east


def sidewalk(b):
    _slab(b, -HALF, HALF, -HALF + CURB_W, HALF)
    _curb_straight(b)


def sidewalk_corner(b):
    """Outer block corner: curb along -Y and +X (rotate in 90 degree steps for others)."""
    _slab(b, -HALF, HALF - CURB_W, -HALF + CURB_W, HALF)
    # L-shaped curb as one prism so the outer corner gets a clean mitred bevel
    L = [(-HALF, -HALF), (HALF, -HALF), (HALF, HALF), (HALF - CURB_W, HALF),
         (HALF - CURB_W, -HALF + CURB_W), (-HALF, -HALF + CURB_W)]
    b.prism(L, 0.0, CURB_H, "curb", bevel=0.035, segments=2)


def sidewalk_star(b):
    """Walk-of-fame tile: dark terrazzo square, brass star, coral inner star, plaque."""
    cy = 0.15                       # centre of the usable sidewalk area
    sq = 0.95                       # half size of the terrazzo square
    _slab_with_hole(b, -sq, sq, cy - sq, cy + sq)
    _curb_straight(b)
    # terrazzo square sits 1 cm below the paving
    b.box((2 * sq, 2 * sq, CURB_H - 0.01), (0, cy, (CURB_H - 0.01) / 2), "asphalt_edge", bevel=0)
    # brass star flush with the paving, coral star a touch proud
    b.prism(star_points(5, 0.86, 0.36), CURB_H - 0.01, CURB_H + 0.004, "star_brass",
            bevel=0.004, segments=1, offset=(0, cy, 0))
    b.prism(star_points(5, 0.66, 0.27), CURB_H + 0.004, CURB_H + 0.012, "coral",
            bevel=0.004, segments=1, offset=(0, cy, 0))
    # small plaque in the lower half of the star
    b.box((0.30, 0.20, 0.016), (0, cy - 0.32, CURB_H + 0.012), "dark_metal", bevel=0.004, segments=1)
    b.box((0.22, 0.12, 0.012), (0, cy - 0.32, CURB_H + 0.024), "star_brass", bevel=0.003, segments=1)


def sidewalk_tree_pit(b):
    """Sidewalk with a square soil pit for a palm (pit centre at tile centre y=0.15)."""
    cy = 0.15
    h = 0.75
    rim = 0.09
    _slab_with_hole(b, -h, h, cy - h, cy + h)
    _curb_straight(b)
    # soil fill a little below the paving
    b.box((2 * h, 2 * h, 0.10), (0, cy, 0.05), "soil", bevel=0)
    # raised rim stones around the pit
    rim_h = CURB_H + 0.02
    for (sx, sy, w, d) in ((0, 1, 2 * h, rim), (0, -1, 2 * h, rim), (1, 0, rim, 2 * h - 2 * rim), (-1, 0, rim, 2 * h - 2 * rim)):
        b.box((w, d, rim_h),
              (sx * (h - rim / 2), cy + sy * (h - rim / 2), rim_h / 2), "curb", bevel=0.012, segments=2)


GENERATORS = {
    "road_straight": road_straight,
    "road_crosswalk": road_crosswalk,
    "road_lane_line": road_lane_line,
    "sidewalk": sidewalk,
    "sidewalk_corner": sidewalk_corner,
    "sidewalk_star": sidewalk_star,
    "sidewalk_tree_pit": sidewalk_tree_pit,
}
