# Flash! Art direction (v2, 2026-10-12)

**Target:** `docs/art/concept/01_boulevard_golden_hour.png`. Pixar-like: warm golden-hour light,
long soft shadows, rich lived-in materials, appealing expressive characters. The first look (flat
pastel primitives) was rejected; this replaces it.

**The concept is key art, not framing.** The game camera stays the high tilted top-down view
(pitch about 65 degrees, boom about 34 m, FOV zoom). The concept guides colour, light, materials,
character design and density. Anything the camera sees most (roofs, the road, sidewalks from above)
must be as rich as what the concept shows on facades.

## Priorities

1. **Light and colour.** Every time of day is art-directed; golden hour is the hero.
2. **Material richness.** Cracked asphalt with patches and oil stains, faded lane paint, tiled
   sidewalks with joints and brass walk-of-fame stars, red-painted kerbs, stucco with grime at the
   base, gold doors, chrome, glass, car paint with clearcoat.
3. **The characters' Pixar appeal.** Concept proportions (head about 1/5 of height), sculpted-looking
   faces, hair, outfits with folds, five fingers, expressive poses. Pixar-level detail on everyone.

Greenery (palms, bougainvillea, topiary) supports but is not the lead.

## Light (src/Look/TimeOfDay.cs)

- Golden hour: sun about 26 degrees up from the west-south-west (it lights the shopfronts and the
  north sidewalk, palm shadows striping it), warm peach light, pink-mauve fill, long clean-edged
  shadows; graded to the title picture (concept/10_title.png): overall brightness about 0.42,
  saturation about 0.63, peach highlights, mauve shadows. Neon is lit from late afternoon. Warmth comes from the light and a gentle grade, not a wash: local colours survive.
  Value range from the concept: shadows warm brown around #41271a, highlights cream around #f6d09c.
- Noon: bright, slightly cool blue-violet shadows, never flat or harsh.
- Blue hour: cool sky, warm windows and lamps.
- Night: neon-soaked. Cinema marquees, club signs and shop neon in pink, teal and gold glow on the
  pavement; lamp pools; flash photography rules.
- Crisp and clean. No grain, dither, depth of field or volumetric fog in the roaming view; every texture is
  mipmapped; shadows have a clean edge; characters move smoothly between physics ticks (physics
  interpolation). Post: AgX tonemap, full-resolution SSAO, glow, a per-time colour grade, haze
  only in the distance (none over the play area). Weather comes later (sunny now).
- Wet street (src/Look/PlanarReflection.cs): dry by day, damp once the city lights come on. A
  mirror camera under the road plane gives real reflections that read from the high camera: damp
  asphalt stays dark under what stands on it (lights, cars, people, streaked down the screen),
  standing water also mirrors the sky. High and ultra quality only.
- Backdrop: the hills and the SUNSET BAY sign take no scene fog; they get their own fixed haze,
  cool lavender away from the sun and a warm glow a shade darker than the sky looking into it,
  so they always read as layered silhouettes.

## Street

A grand boulevard with a palm median: three lanes each way, kerbside parking, 6-metre sidewalks,
a planted 4-metre median with palms. Exact cross-section in `docs/art/ASSET_SPEC.md`. Moderate
crowds (10 to 20 people in view): tourists and fans, vendors and hustlers, locals. Moving traffic.

## Rooftops

From the high camera roofs fill a big part of the frame, so they are a feature: tar membrane
patches, gravel, parapets with copings, AC units and ducts, water tanks, skylights, stair
housings, satellite dishes, rooftop pools and gardens with string lights, billboards. Later they
are heist routes.

## Occlusion

A see-through hole about 5 m across at Lou: only what stands between the camera and him dissolves,
fully in the middle and fading back in over the outer half, so the rim is soft and blended, never
a hard border and never dithered (that read as grain). The ground under him never goes; the rest of
the city stays solid. (assets/shaders/cutaway.gdshaderinc, src/Look/Cutaway.cs)

## Characters

Concept looks are canon: Lou (15, brown hair under a blue cap, red t-shirt, jeans, camera strap,
teal BMX), Aria Vale (blonde, pink dress, oversized sunglasses), Dirk Steelman, Kiki Belmont, the
bodyguard (huge, bald, beard, black suit, sunglasses), Vic the rival (khaki vest, cap, telephoto).
Faces are painted (since 2026-10-14): egg and bean heads
with a ball nose, and cartoon eyes, brows and mouth drawn on the skin by the game, so they blink,
glance about, look at whoever they notice, squint into a smile, widen in shock, scowl, droop,
gasp and talk, on everyone, crowds included. Big eyes with a bold upper lash line (a flick for
the lashed), a two-tone iris with two catch lights, crisp tapered brows a shade darker than the
hair, a mouth line that opens into a D when happy and an O in shock, lipstick for the glamorous.
`blender/head_preview.py --exprs neutral,smile,shock` and the game's face studio
(`--faces`) show them.

Faces must be appealing, never uncanny. What that took (the modelled faces before the painted
style, still the rules for head shapes):
- Eyes sit in the face, not on it: the eyeball's front stands only slightly proud of the face, and
  one lid shell wraps it with an almond opening and a strong upper lid line. No socket rim, no
  goggles.
- Smooth, simple forms: every mesh is shaded with the normals of the shape it was sculpted from,
  so decimated cheeks show no facets. Wrinkles, bags and cheekbones are soft and few.
- The head is one designed form, not a pile of blobs: cheeks, jaw and chin are a single loft
  whose front, side and top outlines are smooth curves through a few key heights (heart-shaped
  for the women, round for kids, square for the action men). Details that sit on the face
  (eye bags, folds, grooves) are laid on its surface; a blob or a straight capsule stands out as a
  knob or breaks into islands where the face curves away.
- Mouths wrap around the face like the teeth behind them: the mouth line bends back toward the
  corners, the upper lip is the thinner one with a cupid's bow, the fuller lower lip sits over a
  soft groove above the chin, and the corners tuck into soft dents. The lips meet at the corners
  (no slot), and the lip colour has a clean, smooth outline.
- Brows are crisp, tapered shapes painted flat on the brow, a shade darker than the hair so they
  read boldly. Grown-ups get wide mouths. Cheeks get a soft painted blush; the upper lash line is
  bold. Heads are big (toon proportions: the head grows 15% and the body under the shoulders
  shortens to keep everyone's height).
- Stubble is a soft cool tint that fades into the skin, not a grey patch.
- Sunglasses read as dark glossy lenses in sturdy frames, set clear of the face. Never white or
  skin-coloured lenses or frames.
- Long hair is a few broad sculpted locks that flow from the part and wave together, not strands.

## UI

Diegetic mix: Lou's phone holds the feed and messages; the viewfinder shows the camera's own
dials and readouts; selling lays the photo out as a tabloid front page.

The menus follow the pictures `concept/10_title.png` and `concept/11_settings.png`, with the logo `concept/09_logo.png` (godot/assets/ui/logo.png, the lockup with Lou;
emblem.png, Lou alone, is the app icon and his press-pass photo). The title floats over the live
street at golden hour, looking west-north-west down the boulevard from over the road (the
sidewalk on the diagonal, the cinema's lit neon on the right, Lou on his BMX right of centre,
the view swaying a little): on a warm dark shade at the left the logo with its flashes popping,
SNAP TODAY. FAMOUS TOMORROW., PLAY on a slanted tabloid-red banner with CONTINUE, SETTINGS and
QUIT below, three polaroids of the stars (portraits the game renders from their models), Lou's
PRESS pass on a red lanyard, film strips. Play goes off like a camera flash. The settings are a
camera's menu screen: a tall dark panel with film perforations, a red record dot, a mode dial and
a camera in the corner, icon tabs, compact banded rows with gold arrows, switches and sliders, a
gold outline on the focused row, outlined RESET TO DEFAULTS and BACK; the street on the right shows
each change as it is made. The pause card is the same panel, smaller. Everything works with
keyboard, mouse and pad.

In play the HUD follows the picture `concept/12_game_ui.png` (2026-10-24): the screen stays the
county's. Top left a dark warm card with the sun or moon, the time, a gold DAY pill and the money
(a stack of green notes, the amount in gold), its edge stepping in under the shorter row. Top
right the minimap in a dark rim with a gold ring, N on a dark disc, gold badges with a camera for
the stars, teal ones for the story's people, a red pin for the objective, Lou a gold kite; the
neighbourhood's name on a pill with a red pin over its foot (it pops on a new one). Bottom left
TAB Camera and B Bike, bottom right M Map: dark pills with a thin gold edge, cream keycaps (the
pad's buttons once a pad is used). No mission details: a new objective shows for a few seconds at
the top, what Space does shows as a pill at the foot. M opens the mission screen: tabs along the
top (Missions, Map, Photos, Collectibles; Q and E) with the open one on a torn scrap of cream
paper; a dark spiral notebook on the left with the day on a gold tag, MAIN MISSION in gold over a
torn paper card (a taped polaroid of whose mission it is, a red pushpin, the title in Anton, the
objective, a red pin and the distance, a thin red progress line, what it is about), SIDE JOBS in
teal with rows (a radio that sends the GPS there, the star's face, the job, a gold pin and the
distance); the county dimmed on the right, ESC Close bottom right. Never blur the world behind it.

## Photos

The tabloid photo look: vignette and a punchy print grade, no grain; flash shots get the harsh
flash look (bright faces, dark backgrounds).

## Platforms

High-end PC first at full look; quality presets and Steam Deck later.

## Production

The world (buildings, props) is procedural Blender Python, built from many smaller parts
(`blender/`). The characters (the cast, the contacts, the crowd), the vehicles and the BMX are Meshy
models (since 2026-10-24): each began as a reference image in the look of Lou (Meshy's image-to-image with renders of Lou as the style reference), a
3D model from it and the humanoid auto-rig; `blender/meshy_import.py` puts a character on the shared
skeleton with the procedural animation set fitted to its body (and finds its eyes and mouth so the
game can make them blink and talk, `blender/meshy_face.py`; crowd variants recolour their clothes,
`blender/meshy_variants.py`), `blender/meshy_vehicle.py` turns, sizes and cuts the wheels out of a
vehicle, `blender/meshy_bike.py` does the BMX with the anchors of Lou's ride. Conventions and the asset list are in `docs/art/ASSET_SPEC.md`. Every visual
change is judged as a capture from the gameplay camera next to the concept.
