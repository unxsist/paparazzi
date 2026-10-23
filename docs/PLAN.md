# Flash! Plan

Milestones, gates and open decisions. Design is in `docs/DESIGN.md`.

## Milestone 1: the photo toy [D] (target: 1 to 2 weeks from 2026-10-11)

*If this is fun, everything else is fun.*

Scope:
- One test street: a 3-tile Boulevard block from the Blender kit (road, sidewalks, 4 to 6 shops,
  palms, lamps, cafe tables, parked cars), midday sun, Forward+ lighting.
- Top-down camera rig: follows Lou, orbit (Q/E, right stick), zoom (wheel, d-pad), pitch ~55°.
- Lou on foot and on the BMX (toggle), simple arcade movement, animations from the glb.
- Three celebs with simple routines on the block (Aria, Dirk, Kiki): walk between points, pause
  at a cafe or boutique, and roll through moment states (walking, phone, phone_argument, kiss
  with a companion, stumble) on timers, with a bodyguard for Aria who reacts to cameras.
- One rival paparazzo who also shoots when he sees a moment (feeds exclusivity).
- Raise camera: viewfinder mode with lens zoom, autofocus plus manual nudge, shutter speed, flash;
  handheld shake; depth of field and motion blur in the viewfinder.
- Shutter: freezes the frame to a texture, builds the shot description, scores it in the sim.
- Review screen: film strip, four-bar breakdown, dollar estimate for two outlets, caption.
- Capture harness for development (`--shot`, `--frames`, `--tour`).

Status 2026-10-12: built and in the repo. Everything above exists in a first version, with the
Blender kit, the rigged cast and the BMX generated. Not yet done: a navmesh for the celebs (they walk
straight lines), the bodyguard blocking tuned, Dutch strings reviewed, a real font and UI theme.

## The look rebuild (from 2026-10-12, interleaved with gameplay)

The first look was replaced by a warmer, film-like concept (see `docs/art/ART_DIRECTION.md`).
Look and gameplay passes alternate; each pass ends with captures next to the concept.

1. **Look pass 1:** time-of-day light and grade, the surface shader (palette, vertex AO/wear/grime,
   triplanar detail, see-through hole), tilt-shift, neon nights, tabloid photo look, UI font and
   theme. The grand boulevard kit and rich rooftops from Blender.
2. **Gameplay pass 1: street life.** Moving traffic with lights and a crosswalk, 10 to 20
   pedestrians (tourists and fans who flock to celebrities and shoot phone photos, vendors, locals),
   crowds as cover and obstacles.
3. **Look pass 2:** the Pixar cast and crowd archetypes from Blender, faces with expressions.
4. **Gameplay pass 2:** the core loop (milestone 2 below).

## The county and the story (decided 2026-10-22)

A much bigger map comes before the core loop: a county (about 8 by 6 km,
`docs/map/county.png`), open from the start, generated per playthrough from a seed and stable
within it (`docs/DESIGN.md` section 2), with a storyline and a mission catalog that use all of it
(`docs/STORY.md`, `docs/MISSIONS.md`). Proposed order:

1. **The skeleton and the generator, as a blockout.** `content/world/` (coast, terrain, regions,
   neighbourhood outlines with grid angle and block size, freeways, Sunset Boulevard, the Wash, the
   metro, landmark footprints), a seeded generator (curved road meshes, junctions at any angle,
   blocks, lots, grey boxes), chunk streaming with simple far blocks. A fast debug vehicle so the
   size can be judged. Done when the size and the layout feel right.
   *Status 2026-10-22: the blockout is in (flat terrain, no metro yet, the bike's turbo as the
   fast vehicle, the county map with click-to-go). 2026-10-23: terrain height, graded roads,
   overpasses and bridges, pines and bushes; then the road network (junctions, stitched streets),
   traffic and people all over, facades with lit windows, the minimap and GPS, the sound of the
   city, the frame rate work.* Still to come in this step: the Wash sunken in its channel, freeway
   on- and off-ramps (the freeways are their own networks until then), the metro, the island's ferry.
2. **Starlight and Eastside at full quality:** today's street becomes a stretch of Sunset in
   Starlight; the kit grows intersections, side streets, alleys, curved kerbs. *2026-10-23: kit
   blocks, real streets, furniture, parked cars and lots, streamed and batched. Next for them: the
   landmarks as their own models (Rosa's, Benny's), alleys, traffic and crowds beyond the hand-built
   street.*
3. **Missions as content:** `content/missions/`, steps, place roles, triggers, the phone and feed.
   *2026-10-23: in (`Flash.Sim.Story`: the mission book, steps, windows, staged stars, choices and
   flags, saved; `godot/src/Story`: the director, contacts, the marker; the objective, dialogue and
   choices in `godot/src/Ui/StoryUi.cs`). Still to come: triggers other than story order (arcs,
   surprises, calendar dates), the feed, branching and parallel steps, failure.*
4. **Act 1** (the ten missions of `docs/MISSIONS.md`) on that slice, with the core loop of
   milestone 2 below. *2026-10-23: all ten play through, simplified: no chase (1.3), no metro
   (1.6), no guard round at Starview (1.8); stars are staged at a step's place, otherwise they
   live on the hand-built street; the contacts wear crowd models.*

## Milestone 2: the core loop slice

The whole loop, rough: the Boulevard district (one street grid), the day clock and schedules for
six celebs, Benny's pawn shop (buy gear, sell photos) and two outlets, money, a bed, the feed with
leads, heat level 1 (security pushes you away, confiscation), save/load. Gate: a 30-minute
session with upgrades felt.

## Milestone 3: wheels and heat

Scooter and hatchback, driving model, top-down chases with security cars, police at high heat,
fines and jail. Gate: a chase is exciting and readable.

## Milestone 4: the first heist

The Hills: a mansion, a pool party, guards with routes, disguise as a waiter, drone. Lead to
escape. Gate: two different successful approaches exist.

## Milestone 5: the agency

Office, first hired photographer on a beat, informants, the sales editor, retainers, Vic's arc
beat. Gate: passive income changes how a day is planned.

## Later

Beach/Marina and boats; Downtown and the courthouse; helicopter; eras and aging; the full cast
and arcs; Dutch; Steam page and Early Access.

## Open decisions

- City name ("Sunset Bay" is a placeholder).
- Difficulty options and death: none planned; the only "death" is a night in jail.
- How celebrities react to a respected Lou (posing) in detail.
- Whether the drone is a separate control mode or a camera-only tool.

## Risks

- **No GPU on the dev machine.** Forward+ is only visible on lavapipe here (slow). Mitigation:
  frame-time work waits for a GPU machine; captures are the review tool.
- **Scope.** Four districts, nine vehicle types, crew systems. Mitigation: gates per milestone;
  nothing beyond M2 is built until M1 is fun.
- **Readability of a top-down stylized city.** Mitigation: palette rules and silhouette tests in
  the art direction; test street first.
