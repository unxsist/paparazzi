# Changelog

## 2026-10-13 (2)

- Street mirror: a second camera mirrored in the road plane renders the scene from below every
  frame (high and ultra), so the wet street shows real reflections from the high game camera.
  For the roaming view it mirrors the street as a lower viewer would see it, so the road carries
  the shopfronts, signs and neon across it; lights streak down from their bases, puddles mirror
  the sky. The viewfinder gets the exact mirror.
- The hills and the SUNSET BAY sign no longer vanish in the golden-hour haze: the backdrop skips
  the scene fog and fades into a cooler lavender instead; the viewfinder keeps everything past
  the hyperfocal distance sharp.
- Cast polish: Vic is a weathered pap in his fifties (adult proportions, stocky, heavy jaw, big
  nose, bags, stubble, greying temples), Dirk has a styled silver pompadour instead of a hair cap,
  Kiki has smaller Pixar eyes (muted sage iris, dark limbal ring, lower lids, short lashes).
- GitHub Actions: every run on main checks, builds Linux and Windows, tags `v<VERSION>.<run>` and
  publishes a release with both builds. `scripts/export.sh`, `scripts/checkin.sh`.

## 2026-10-13

- Fidelity: quality presets (ultra: SDFGI bounce light; high: SSR, box-projected reflection probes
  that follow the light, volumetric haze and sun shafts; low: the Compatibility renderer here).
  Damp glossy asphalt, see-through reflective shop and car glass, mirror chrome, gold, brass,
  marble, glaze, lacquer, metallic clearcoat paint. Decals, cart steam, tourists' phone flashes.
  The boulevard continues visually to 184 m each way.
- v3 environment detail pass: furnished shop interiors, dressed facades (balconies, fire escape,
  sconces, plaques, posters), chrome-trimmed cars with interiors, 19 new props, jacarandas and
  skinny Washingtonia palms, hills backdrop with the SUNSET BAY sign, 20 decals, baked wetness.
- v2 cast: six heroes, 30 crowd variants, a dog; 57-bone rig, animated faces, speed-matched walk,
  jog and run. Photos are measured on the captured frame; a blocked shot says who blocked it.

## 2026-10-12

- Milestone 1 scaffold playable in captures: Boulevard test block from the kit (stand-ins where
  the Blender assets are not generated yet), Lou on foot and on a stand-in BMX, roaming camera
  (orbit, FOV zoom, buildings fade when they block the view), first-person viewfinder (lens zoom,
  autofocus and manual focus, shutter speeds, flash, handheld shake, depth of field), photos
  captured, measured and scored by the sim, HUD, album/review screen with sell buttons.
- Cast on the block: Aria Vale (with bodyguard), Dirk Steelman, Kiki Belmont, rival Vic.
- Sun, sky and street lamps follow the clock (sunrise 6:00, sunset 20:00); shutter blink and synthesised shutter and flash sounds; rival Vic clicks audibly.
- `scripts/play.sh` runs the game on this VM (Compatibility renderer on virgl); `scripts/tour.sh` captures five review views.

## 2026-10-11

- First design (36 decisions), engine switch from Unreal to Godot 4.7 .NET, repo scaffold,
  design docs, sim with scoring, pricing, routines, content and 32 tests.
