# Flash! Art direction

**In one line:** *It Takes Two* meets *Fortnite*: chunky stylized proportions, a saturated sunny
palette, soft beveled edges that catch light, and realistic high-end lighting, built to read from
a tilted top-down camera.

## The camera is the brief

- Roaming camera: pitch 50 to 60°, 15 to 30 m from Lou, orbits freely, zooms. Everything must
  read from above at that range: silhouettes, colour blocks, big shapes.
- Viewfinder camera: first-person at Lou's eye, 24 to 400 mm equivalent lenses. The same assets
  are seen up close, so edges are beveled and shading is smooth; no texture work hides nothing
  because there are no textures (yet).

## Shapes

- Chunky and soft. Primitives with 2 to 3 segment bevels (3 to 6 cm) or one subdivision level.
  No knife-sharp edges anywhere; light should wrap around corners.
- Characters: heads about 1/5 of height, thick limbs, big hands and feet, small simple faces
  (two dark eyes, no mouth or a tiny one). Different body types per role so a bodyguard, a pop
  star and a kid are distinct from above.
- Buildings: 4 m grid, big ground-floor windows, awnings, parapets, roof clutter. Each facade one
  dominant colour so blocks read as a pattern from above.

## Colour

Flat base colours, no textures; lighting carries the rest. One shared palette in
`blender/flashkit/common.py` (materials named `pal_<key>`), sunny and saturated, pastel-leaning
for facades:

| Key | Role | Hex |
|---|---|---|
| asphalt | roads, warm mid grey | #6d6a66 |
| sidewalk | cream concrete | #e9dfc8 |
| curb | pale grey | #cfc8b8 |
| star_brass | walk-of-fame stars | #d9a441 |
| coral | boutique facade | #ff7a6b |
| mint | cafe facade | #7fd1b9 |
| mustard | record store | #f2c14e |
| sky | corner building | #7cc4f0 |
| lilac | apartments | #c3a6e8 |
| cream | cinema | #f6efe0 |
| palm_leaf / palm_trunk | palms | #4fae5a / #a9825a |
| glass | windows | #a7d8f0 (roughness 0.1) |
| dark_metal / chrome | lamps, car trim | #3b3b42 / #d8dde3 (metallic) |

Skin tones light/tan/dark, hair black/blonde/pink/grey, clothes red/white/denim/black suit/
leather/pink dress/khaki vest/blue cap. Lou is red shirt, denim, blue cap: the most saturated
character on screen, always findable.

## Lighting (Godot)

Forward+. One warm directional sun (energy ~1.4, soft shadows, 4096 shadow map), procedural sky,
ambient from sky, ACES-ish tonemap (Filmic) with white 6, mild glow (intensity 0.4), SSAO on,
SSIL on when affordable, SDFGI off until a GPU machine can judge it. Dusk and night use the same
assets with a cooler sky, warm lamp pools and club neon, where flash photography becomes the game.

## Blender conventions (the game code depends on these)

- Metres. Blender Z-up; glTF export with +Y up. One `.glb` per asset in `godot/assets/models/`,
  root object named like the file.
- **+Y in Blender is the front** of everything (facade, car nose, a character's face). That is -Z
  in Godot, Godot's forward.
- Origin at the ground centre of the footprint; characters between the feet at the sole.
- Street kit on a 4 m grid; buildings 8 m deep, widths in multiples of 4 m.
- Materials: flat Principled BSDF, named `pal_<key>`, shared across assets.
- Characters share one skeleton (bone names in `blender/flashchars/rig.py`) and one animation
  set: idle, walk, run, phone, wave, stumble, aim_camera, ride. Camera prop attaches to the
  `camera_hold` bone.
- Bike: wheels, crank and handlebar are separate named children; `seat_anchor`, `grip_l/r`,
  `pedal_l/r` empties for placement.
- Never hand-edit a `.glb`; change the generator and re-run `scripts/gen-*.sh`.
