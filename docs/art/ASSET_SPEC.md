# Flash! Asset spec (v2)

The contract between the Blender generators (`blender/`) and the game (`godot/`). People
follow this exactly; if something here is wrong, change this file first.

## Conventions

- Metres. Blender Z-up; glTF export with +Y up. One `.glb` per asset in `godot/assets/models/`,
  the root object named exactly like the file. Never delete or overwrite files you did not generate.
- **+Y in Blender is the front** (a facade, a car's nose, a character's face). It becomes -Z in
  Godot, Godot's forward.
- Origin at the ground centre of the footprint; characters between the feet at the sole.
- Apply modifiers in the script before export; add shape keys after (the exporter drops shape keys
  when it applies modifiers).

## Materials

Godot replaces every imported material with its own surface shader, chosen by the material name.
Name materials `<surface>_<colour>` where `<colour>` is a free descriptive key, for example
`stucco_coral`, `asphalt`, `concrete_sidewalk`, `terrazzo_star`, `brass`, `glass_shop`, `chrome`,
`carpaint_teal`, `skin_tan`, `hair_blonde`, `cloth_denim`, `neon_pink`.

Surfaces Godot understands: `stucco`, `concrete`, `asphalt`, `tile`, `terrazzo`, `brick`, `roof`
(tar/membrane), `gravel`, `metal`, `brass`, `gold`, `chrome`, `glass`, `carpaint`, `rubber`,
`plastic`, `wood`, `fabric`, `cloth`, `leather`, `foliage`, `bark`, `soil`, `skin`, `hair`, `eye`,
`neon` (emissive), `window` (lit window, emissive at night), `paint` (road markings).

Reflective surfaces (v3, 2026-10-13). Godot gives these screen-space and probe reflections, so make
them where the concept shines: `chrome_*` (mirror metal: bumpers, grilles, trims, door handles,
lamp details), `gold_*` and `brass_*` (polished, door frames, plaques, railings), `mirror`,
`marble_*` (polished stone bases, lobby floors), `glaze_*` (glossy glazed tiles), `lacquer_*`
(gloss-painted doors, shutters, trim), `carpaint_*` (clearcoat). Glass:
- `glass_shop`: shopfront panes as separate thin meshes in front of the interior. Godot renders them
  see-through with a fresnel reflection, so the interior behind must be modelled and lit-looking.
- `glass_window`: upper-floor panes, reflective, a hint of interior (curtains, a lamp) behind.
- `glass_car`: car windows, tinted, reflective; model a simple interior (seats, wheel, dash).
- `window_*` stays the opaque lit-at-night pane for distant or back windows.

The material's base colour, roughness and metallic carry over. Emission strength for `neon` and
`window` is driven by the time of day in Godot. A base-colour texture is allowed for hero details
(signage, star plaques, posters); keep it under 1024 px and name it in the material.

## Vertex colours (COLOR_0)

Bake into the colour attribute and export it (glTF "Use Vertex Color: Active"):
- R: ambient occlusion, 1 = open, 0 = fully occluded (crevices, under ledges, ground contact).
- G: edge wear / convexity, 1 = worn convex edge (catches a highlight), 0 = flat.
- B: grime, 1 = dirty (wall bases, under window sills, drip streaks, kerb gutters).
- A: on foliage, wind sway weight (0 at the trunk, 1 at leaf tips). On everything else, dryness:
  1 dry, 0 soaked. Bake damp gutters along the kerb (about 0.4 m of road), puddle hollows in
  patches and dips, wet rings around tree pits and planters, drip zones under AC units and awnings.
  Godot turns low A into dark, glossy, reflective wet surface and adds scattered puddles on asphalt.
- On character skin, B and A are a soft tint instead: B the amount, A which one (1 a cool five
  o'clock shadow or shaved scalp, 0 a warm blush). Stubble and blush fade into the skin this way
  instead of ending at a material edge (`tints` in blender/flashchars2/cast.py).
Large flat faces need enough vertices for the bake to read (subdivide or add edge loops where
grime and AO gradients must show). If an asset has no colour attribute Godot treats it as white.

## Tiling textures

Seamless 1024 px textures in `godot/assets/textures/` for big surfaces, generated in Blender:
`asphalt_albedo.png`, `asphalt_normal.png` (cracks, patches, aggregate, oil stains),
`sidewalk_albedo.png`, `sidewalk_normal.png` (square concrete tiles with joints and wear, 1 m
grid), `stucco_normal.png` (fine stucco relief, grey-neutral albedo not needed),
`roof_albedo.png`, `roof_normal.png` (tar membrane with seams and patches),
`gravel_albedo.png`. Godot maps them in world space (triplanar), 1 texture repeat per 4 m.

## The street cross-section

The boulevard runs along Blender X (Godot X). Across it (Blender Y), from the centre:

| Strip | Distance from centre line | Width |
|---|---|---|
| Median: raised 15 cm, kerbed, soil and low planting, palms every 12 m (placed by Godot) | 0 to 2 m | 4 m |
| Three lanes, 3.5 m each, dashed white lines between, double yellow next to the median kerb | 2 to 12.5 m | 10.5 m |
| Parking lane, white stall ticks every 6 m | 12.5 to 15 m | 2.5 m |
| Kerb, 15 cm high, red paint in stretches | at 15 m | |
| Sidewalk, 15 cm above the road | 15 to 21 m | 6 m |
| Building frontage line | 21 m | |

## Environment assets (godot/assets/models)

Road and sidewalk, all 16 m long along X unless noted:
- `blvd_road_16m`: kerb to kerb, 30 m across, the median included (with its kerb, soil, low shrubs),
  lane paint, a manhole or two, patches. Origin at the centre of the median.
- `blvd_road_crosswalk_16m`: the same with a zebra crosswalk across all lanes and a gap in the
  median planting.
- `blvd_sidewalk_16m`: one side, 6 m deep. The kerb edge is +Y (toward the road), the building
  line -Y. Tree pits at 4 m and 12 m along X, a red kerb stretch optional. Origin at the centre.
- `blvd_sidewalk_stars_16m`: the same with walk-of-fame stars (pink terrazzo with brass rims and a
  plaque) every 2 m along the centre of the sidewalk.

Buildings, facade along X facing +Y, 12 m deep, rich rooftops (see ART_DIRECTION):
- `bldg_boutique_12m` (2 floors, cream stucco, black-and-white striped awning, gold doors,
  topiary pots by the door), `bldg_cafe_8m` (2 floors, mint, terrace awning, string lights),
  `bldg_cinema_24m` (3 floors, a neon marquee over the entrance and a tall vertical sign),
  `bldg_records_8m` (3 floors, mustard, big round sign), `bldg_apartments_16m` (5 floors, lilac,
  balconies, rooftop pool), `bldg_hotel_16m` (6 floors, coral, gold canopy, rooftop sign and
  garden), `bldg_corner_12m` (3 floors, sky blue, shopfronts on +Y and +X), `bldg_diner_12m`
  (1 floor, retro, neon, roof billboard).

Street furniture and props: `palm_tall` (12 m, ringed trunk, lush fronds), `palm_medium` (8 m),
`lamp_ornate` (dark green cast-iron double lamp, 5 m), `parking_meter`, `trash_can_metal`,
`newspaper_box`, `bench_slats`, `planter_topiary`, `planter_flowers`, `fire_hydrant`,
`hotdog_cart` (with a striped umbrella), `star_map_stand`, `bus_stop_shelter`, `traffic_light`
(pole, three-lamp head and a pedestrian head; lamps as separate child objects named `red`,
`amber`, `green`, `walk`, `dont_walk` with `neon_*` materials), `velvet_rope_pair`, `cafe_set`,
`bougainvillea_wall` (a 4 m climbing plant panel for facades), `string_lights_8m`.

Vehicles (nose +Y, wheels as child objects `wheel_fl`, `wheel_fr`, `wheel_rl`, `wheel_rr` with
origins at the hubs, spinning about local X): `car_taxi`, `car_sedan`, `car_suv`,
`car_convertible` (teal, the concept's), `car_limo`, `van_delivery`, `bus_tour` (open-top
"homes of the stars" tour bus). Clearcoat paint (`carpaint_*`), chrome trim, glass, rubber.

## Characters (godot/assets/models)

Shared skeleton, bone names from Godot's `SkeletonProfileHumanoid`: `Root`, `Hips`, `Spine`,
`Chest`, `UpperChest`, `Neck`, `Head`, `LeftEye`, `RightEye`, `Jaw`, `LeftShoulder`,
`LeftUpperArm`, `LeftLowerArm`, `LeftHand`, five fingers per hand (`LeftThumbMetacarpal`,
`LeftThumbProximal`, `LeftThumbDistal`, `LeftIndexProximal`, `LeftIndexIntermediate`,
`LeftIndexDistal`, and so on for Middle, Ring, Little), the same for `Right…`, `LeftUpperLeg`,
`LeftLowerLeg`, `LeftFoot`, `LeftToes`, the same for `Right…`. Plus a non-deforming
`camera_hold` bone under `RightHand` where a handheld camera sits.

Animations (looping unless noted, in place, 30 fps): `idle`, `idle_bored`, `walk`, `walk_strut`
(Aria), `run`, `phone`, `phone_argue`, `selfie`, `pose`, `wave` (one-shot), `stumble`
(one-shot), `kiss`, `argue`, `sip_coffee`, `carry_bags`, `cry`, `cheer`, `phone_photo`
(tourists holding a phone up at a celebrity), `point`, `sit`, `aim_camera` (one-shot into a hold),
`ride` (BMX), `vend` (vendor working the cart), `jog`, `walk_dog`.

Faces (2026-10-14, the cast's style): painted. The eyes, brows and mouth are not modelled; the
game draws them on the skin and animates them (`godot/assets/shaders/face_paint.gdshaderinc`,
`godot/src/Npc/Face.cs`: blinks, gaze, happy, wide, angry, sad, open, smile, round, one corner
up, brow raises). The contract (`blender/flashchars2/facepaint.py`):
- every vertex of the character mesh carries two UV sets from its rest position, in head-local
  head units (the head's height is 1, the eye line at 0): `TEXCOORD_0` = (x across the face, +x
  the character's right; z up the face), `TEXCOORD_1`.x = head-local y minus 0.15 (positive on
  the front of the face, negative on the back of the head, where nothing is painted);
- the mesh node's glTF extras hold `face_paint`: the shader's `fp_` uniforms (eye position, size,
  tilt and iris size; white shape, lash weight and flick; iris, lash, brow and lipstick colours as
  sRGB; brow position, length, thickness, arch and tilt; mouth height, width, resting lift and
  line weight; lipstick on and lip sizes);
- no face shape keys. Surfaces.cs gives every `skin_*` surface (not the nails) of such a mesh
  the face shader with that model's shapes.

Modelled faces (`FaceParams.style` classic or bean) keep shape keys on the head mesh, ARKit-style
names, driven by the game: `eyeBlinkLeft`, `eyeBlinkRight`, `jawOpen`, `mouthSmile`,
`mouthFrown`, `mouthPucker`, `browInnerUp`, `browDown`, `eyeWide`, `cheekPuff`. Heroes get all;
crowds at least blink, smile, frown, jawOpen.

Heroes: `lou`, `celeb_aria`, `celeb_dirk`, `celeb_kiki`, `bodyguard`, `rival_vic`.
Crowd archetypes (each with 3+ colour/outfit variants as separate files `<name>_a`, `_b`, `_c`):
`crowd_tourist_m`, `crowd_tourist_f`, `crowd_fan`, `crowd_vendor`, `crowd_hustler`,
`crowd_jogger`, `crowd_dogwalker` (plus `dog` as its own rigged file), `crowd_local_m`,
`crowd_local_f`, `crowd_cop`.

Props for hands: `camera_dslr`, `phone`, `coffee_cup`, `shopping_bags`, `star_map`.

## Budgets (triangles)

v3 (2026-10-13), raised for the detail pass: hero character 40k, crowd character 15k, building
80k, road or sidewalk piece 25k, prop 8k, vehicle 30k. High-end PC first; Godot generates LODs.

## Decals (v3)

RGBA PNGs in `godot/assets/decals/`, 512 or 1024 px, soft alpha edges, optional `<name>_normal.png`.
Godot projects them onto the street, sidewalks and walls: `decal_oil_1`..`3`, `decal_crack_1`..`3`,
`decal_gum`, `decal_petals` (fallen magenta bougainvillea), `decal_leaves`, `decal_flyer_1`..`2`,
`decal_tyre_marks`, `decal_drain_stain`, `decal_puddle` (alpha = water extent), `decal_poster_1`..`4`
(parody movie and concert posters: "Steelman 4: Retirement Plan", "Aria Vale: Glitter World Tour",
no real brands or people), `decal_graffiti_1`..`2` (playful tags, nothing offensive).

## Detail pass additions (v3)

Props: `bollard`, `bike_rack` (with two bikes), `scooter_parked`, `sandwich_board`, `flower_stand`
(a florist's cart), `planter_bird_of_paradise`, `potted_palm`, `palm_skinny` (tall thin Washingtonia,
20 m, the LA classic), `jacaranda` (purple flowering tree, 7 m), `mailbox`, `phone_booth` (retro),
`atm`, `cafe_umbrella`, `patio_heater`, `street_sign` (Sunset Bay Blvd), `newsstand_kiosk`,
`fire_escape_4f` (for apartments), `wall_sconce`, `awning_scalloped_4m`.
Backdrop: `backdrop_hills`, a ring of low hills and a distant skyline about 400 m out, with a
parody "SUNSET BAY" sign in big white letters on the hills; seen down the street in the viewfinder.
