# Changelog

## 2026-10-24 (5)

Up close the Meshy characters' arms and hands were crinkled and streaked, and the new fists folded like
paper.
- The cause was ours, not Meshy's: since v0.1.33 the conversion halved every Meshy texture and saved
  the normal map as JPEG. On Meshy's atlases (hundreds of small pieces packed edge to edge) that
  blended neighbouring pieces and garbled the normal map's directions, so every seam showed as a
  streak and the low-poly facets the normal map hides came back as crinkles. The textures are kept
  at Meshy's full size now, the unused space between the pieces is filled with each piece's edge
  colour (no black or a far piece bleeding into a seam in the mipmaps), the normal map stays
  lossless; Godot compresses them on import (BC7 colour, BC5 normals, with mipmaps).
- The Meshy models are glTF files with their textures beside them (one copy each: the .glb files
  embedded them and Godot extracted a second copy of every texture next to them).
- Meshy's four fingers are one piece on most of these models: curling them one by one pulled the
  fused fingers apart and showed the webbing between them, untextured. Their hands now move as a
  mitten (the four fingers together, bending mostly at the knuckle, the thumb on its own), with wide,
  soft blends over the joints.
- The crowd's outfit variants are made by whichever of two ways reads clean on each model in a new
  full-body review (the face studio's --body, --clip): the colours' thresholds, or clustering the
  clothes' colours (for a navy tee over dark denim and the jogger's printed tank top).
- Still visible up close: Meshy's geometry is about 10,000 triangles a character, so silhouettes and
  grazing light show facets on arms and legs; a few crowd variants keep small blotches (the local
  woman's coral dress, the vendor's yellow apron).

## 2026-10-24 (4)

The Meshy rigs stop at the wrist, so every hand stayed open and flat: no
fist when running, no grip on the camera, the phone or the selfie stick, no pointing. The
conversion now finds the fingers on each character's mesh (blender/meshy_hands.py, with scipy): the
hand seen flat in its palm's plane, the thumb as what rises past the fingers' edge on the thumb's
side, the four fingers where the silhouette parts into strips (or in equal bands where they are
drawn together), the knuckles a little behind the gaps. Our finger bones go along them and each
finger's vertices get weights down its three bones, blended at the knuckle and shared with the next
finger near the gap; the animations curl them about the hand's own axes. All twenty Meshy
characters have working fingers.

## 2026-10-24 (3)

Phase 1 of the plan: faces that blink and talk again, turning wheels, the crowd and the BMX as
Meshy models.
- The Meshy faces blink and talk. Meshy paints the eyes and the mouth into the colour map, so the
  game now draws over them: lids come down over the eyes (half way for a smug look, closed with a
  lash line for a kiss) and a mouth opens over the lips while someone talks or cheers, teeth and
  tongue in it. The conversion finds the eyes and the mouth on each character's texture (the head
  is rendered from the front in its colours and in its texture coordinates; the pupils are the dark
  blobs with eye white beside them, the mouth the lips, a grin or a drawn line) and writes a small
  control map beside the model; the faces are scattered over many pieces of the texture, the map
  says for every texel where in an eye or the mouth it is. Characters behind sunglasses (Aria, Dirk,
  the bodyguard, the cop, the hustler, the tourist dad) only talk.
- The SUV's wheels turn now (its arch flares had been cut out with them); the taco truck's and the
  tour bus's stay in their bodies (their tyres are moulded into the bodywork).
- The crowd is Meshy too: eleven people (the tourist dad and the tourist, two fans, the locals, the
  jogger, the dog walker, the cop, the vendor, the hustler), each in the look of Lou, rigged and
  animated like the cast with their own manner, at about 9,300 triangles. Each kind comes in three
  outfits: the same person with the shirt and the trousers recoloured from the county's palette,
  their shading and patterns kept (blender/meshy_variants.py; the game draws a variant on its base
  model with the other texture, Kit.Variant).
- Fixed in play: Lou ran with his arms out, an old photo came back at Benny's after the first mission, and there
  was a crackle under the music.
  - The run and the jog had always thrown the forearms out sideways (the elbow bend was stacked on
    the arms' A-pose rest); Lou's big cartoon hands made it plain. The arms are now posed by
    direction: upper arms close to the body swinging fore and aft, elbows at about a right angle,
    the forearms in line with the body, for everyone who runs.
  - The album picked its photo only the first time it opened, so it stayed on the first photo,
    already sold. It opens on the newest photo not sold yet now, scrolled to it in the film strip,
    and the arrows (the d-pad) step through the photos.
  - The hiss and crackle were the synthesised ambience: the people's murmur was filtered noise
    (played loud now the sidewalks are busy), the crickets switched a tone on and off thirty times
    a second, the traffic hum was brown noise. The beds are recorded loops now (ElevenLabs: a
    sidewalk crowd, distant traffic, wind, crickets, surf, a car engine), crossfaded into seamless
    Ogg loops; a limiter on the master keeps many sounds at once from clipping.
- The BMX is a Meshy model, with the anchors Lou's ride is fitted to (the seat, the grips, the
  pedals, the crank's axle) found on it, its wheels and its crank (pedals on it) turning; Lou's
  ride animation is made again for it, and the wheels turn by their real size.

## 2026-10-24 (2)

A quality pass on the characters: Lou, every important character and the vehicles are Meshy models now.
- Lou is a Meshy model now. Meshy rigs it (its auto-rig: 24 bones and skin weights), and a new
  step (blender/meshy_import.py) puts it on the game's skeleton: the model turns to face forward,
  its arms come down from the T-pose into the rig's rest, the body layout is fitted to its joints
  (feet, hands, eyes, ears and mouth measured on the mesh), Meshy's weights move to our bones, and
  the procedural animation set is made for this body: all 25 clips, feet planted, the camera and
  the phone in his hands, the bike's grips and pedals. His camera stays on its strap (it is part
  of the model).
- Aria Vale, Dirk Steelman, Kiki Belmont, Vic Castellano and the bodyguard are new Meshy models,
  and Mum, Benny and Dolores have models of their own at last (they wore crowd bodies). Each began
  as a reference image in the look of Lou (Meshy's image to image, Lou as the style
  reference), then a 3D model and the rig; each keeps its personality in the animations (Aria's
  catwalk, Dirk's swagger, the bodyguard's weight). The faces are painted into the models' colour
  maps, so they no longer blink or talk.
- The vehicles are Meshy models too: sedan, SUV, convertible, taxi, limousine, delivery van, taco
  truck, city bus, tour bus and the parked scooter, in the county's colours. A second step
  (blender/meshy_vehicle.py) turns and sizes them and cuts the wheels out so they spin and steer
  (found where each side touches the ground, the tyre's radius from the curve of its lower edge);
  the SUV, the taco truck and the tour bus keep theirs in the body. The cartoon vehicles are
  chunkier and a little shorter than the old ones; traffic, parking and colliders use their real
  sizes from one table (Kit.Vehicles).
- The surface shader takes the models' normal maps and, on the vehicles, their roughness and metal
  maps (paint shines, tyres do not); the title's polaroids and the mission screen's portraits frame
  each head by its size.
- The background crowd and the BMX stay procedural for now (the BMX fits Lou's ride animation).

## 2026-10-24 (1)

A new direction for the in-game UI and the mission overviews (docs/art/concept/12_game_ui.png):
a minimal exploration HUD, the mission details on their own screen, the title's and settings' look.
- The HUD keeps the screen for the county. Top left, a dark warm card with the sun (or the moon),
  the time and a gold DAY pill, and under them a stack of green notes and the money in gold; the
  card steps in under the shorter row, as drawn. Top right, the minimap: a dark rim with a gold
  ring, N on a dark disc, a gold kite for Lou, gold badges with a camera for the stars about, dark
  ones for the day's sightings, teal ones for the story's people (Mum's is a shirt: the Wash &
  Fold), the objective's red pin with how far on a little tag; the neighbourhood's name on a pill
  with a red pin over the map's foot (it pops when you ride into another, instead of the big NOW
  ENTERING title). Bottom left TAB Camera and B Bike, bottom right M Map: dark pills with a thin
  gold edge and cream keycaps, the pad's buttons once a pad is used. The mission tracker, the job
  list, the reputation bars, the photo count and the speed are gone from the screen.
- No mission details in play: a new objective shows for a few seconds at the top (the mission's
  name in gold over it), and what Space does is a pill at the foot of the screen. The edge arrow
  toward the objective stays clear of the card and the minimap.
- M (or the pad's View button, or MISSIONS in the pause menu) opens the mission screen over the
  paused county: tabs along the top (Missions, Map, Photos, Collectibles; Q and E or the shoulder
  buttons step through them, the open one on a torn scrap of cream paper), ESC Close bottom right,
  the county dimmed on the right, never blurred. Missions is a dark spiral notebook: the day on a
  gold tag (respect and sleaze beside it), MAIN MISSION over a torn paper card with a taped
  polaroid of whose mission it is (rendered from their model), a red pushpin, the title, the
  objective, a red pin and the distance, a thin red line for how far along, what the mission is
  about (new for all ten act 1 missions, English and Dutch) and the tip. SIDE JOBS lists the day's
  briefs and sightings: the star's face, the outlet or the sighting, what to shoot, the bonus, how
  far and until when; pick one (its radio fills gold) and the GPS, the minimap's route, the marker
  and the bus lead there; pick the main card to go back to the story.
- Map is the county map (click to go there closes the screen), Photos the album (P opens it there
  directly), Collectibles new: every moment each star can be caught in, with the best photo of the
  ones you have and a lock on the rest, and the county's landmarks, named once you have been there.
- Keys: Tab raises the camera (hold, or tap to keep it up; right mouse and Ctrl still work), B gets
  on and off the bike (R still works), M the mission screen, P the photos. The pad's View button
  used to open the map and the album at once; it opens the mission screen now.
- Keycaps everywhere are set in the bold rounded type of the title's hints.

## 2026-10-23 (11)

After playing: Space did nothing on the phone, streets clipped near St Mercy, the shutter would not fire with Ctrl or
on a trackpad, overpasses hid the street, traffic lights were missing, and the first mission's address was far more
decorated than the way there.
- The Wash (the concrete channel) was drawn over every street crossing it in Eastside: the streets
  cut through it at grade and it lay on their asphalt and sidewalks (people walked on its floor).
  It stops at each crossing now.
- Clipping, at the source: the generator kept buildings off the carriageways only, so 316 of them
  stood on the districts' sidewalks (lamps, benches and shelters ended up in their walls); every
  road now reserves its sidewalks, and a test keeps every building and landmark off them. Deep
  canopies (the hotel's, the hotel tower's, the glass tower's) stand back so they stay over the
  sidewalk, and no lamp, tree or shelter is put under an awning. Rosa's and Benny's and five other
  landmarks moved clear (Rosa's had cut its own street off). Street props are solid now (Lou bumps
  into lamps, trees, benches, shelters, carts, parked cars and signal poles instead of riding
  through them), and people step round them on the sidewalk.
- The whole map dressed: a new district, Sunset Junction, fills the empty land between Starlight,
  Eastside and Downtown where the first mission's ride runs. Every shopping street is laid out as the
  Boulevard is: a lamp every 16 m (bannered on the avenues), a tree in an iron grate between each
  two, parking meters every 6 m where cars park, bins, news boxes, hydrants, benches, bike racks,
  planters, no-parking signs; storm drains at the kerb and manhole covers in the road; parked taco
  trucks with a queue at the hatch on the avenues. House streets get a street tree every 12 m,
  cobra-head street lights, hydrants. The roads outside the districts (the freeways at grade, the
  Coast Highway, the county roads) have the districts' asphalt and paving textures instead of flat
  colour, the freeways solid edge lines and concrete shoulders.
- Traffic lights you can see: LA mast arms reaching over the lanes, their lit lamps on top of the
  heads too, a painted stop line on every signalled approach (the cars stopped on the crosswalk:
  the line is behind it now). The lit lamps no longer sit exactly on the dark ones (they flickered).
- Crosswalks at every junction: their stripes had been wound the wrong way round and were culled from
  above (they never showed); they stop at the crossing road's asphalt, sit past a slanted crossing's
  sidewalk, and appear at T-junctions too. People turn corners where the sidewalks end instead of
  walking out to the middle of a big junction.
- Overpasses see-through again (the cars on the part cut open go with it).
- The camera: a quick tap of the right button or Ctrl keeps it raised (tap again to lower it), so a
  trackpad can raise it and click; Space fires the shutter too, and so does a click with Ctrl held
  (macOS sends that as the right button).
- The phone: Space goes straight to the next message (it finished the hidden typing first, so the
  first press seemed to do nothing).

## 2026-10-23 (10)

After playing: artifacts and flicker at street corners, buildings in the streets, clipping cars, bland avenues, the
see-through circle on cars and buses, the first mission far too far, no traffic lights, the phone stopping the
steering, cars vanishing, a trackpad-unfriendly camera.
- Traffic lights: at every junction in the districts where an avenue or the boulevard meets two or
  more roads (350 of them), a light on the near right of each approach; the two crossing directions
  take turns (green 14 s, amber 3 s, all red 1 s), each junction at its own point in the cycle. Cars
  stop at the line on red, run an amber only when too close to stop, and cross together on the
  green when they go straight on (turning cars still take turns).
- The bus: at any bus stop with the objective more than 450 m off, Space takes the bus there: the
  screen goes dark (the doors sigh), the clock moves on a few minutes, Lou steps off at the stop
  nearest the objective. Rosa's to the Grand, the first mission's 2.2 km, is an 8-minute ride. The
  first mission's tip says so.
- The see-through circle opens buildings and trees only: cars, buses, bikes, the parked cars and the
  street's props stay whole (merged onto copies of their materials without the cut). Overpasses
  are no longer cut open either: a cut deck showed its cars floating, and hiding them made cars
  vanish; passing under one, Lou is out of sight for a moment.
- Corners: where two sidewalks overlapped at a junction (with a red kerb strip on one) they were
  drawn twice at almost one height and flickered; the wider road's sidewalk now owns the corner and
  the other stops at it, in finer pieces near junctions so no sidewalk juts into the crossing road.
- Buildings in the street: seven landmarks stood on roads (the Hotel Coronado on Isla Dorada, the
  Daily Exposure between the 101 and Sunset, the cruise terminal on the 110...): moved clear, and a
  test keeps every landmark off the roads. Grid streets stop at a landmark's own rectangle now,
  not a circle round it.
- Avenues: 24 m wide with a planted median (lawn, palms and jacarandas), solid yellow lines along it,
  white dashes between the lanes. Parked cars only where they are clear of the traffic lanes (on
  some roads the cars drove through them). People cross the short way at a corner, never diagonally
  through the middle of a big junction. Fewer billboards in a row.
- Cars vanishing: a car is taken away only well out of sight (its middle leaving the view was enough).
- The phone: a call no longer takes the controls; Lou rides on, steering and braking, while it
  plays. When a talk or a cutscene does take them, the bike brakes to a stop instead of coasting.
- Trackpad: two fingers sideways turn the street camera, up and down or a pinch zoom it (and the
  viewfinder's lens); Ctrl raises the camera as the right button does.
- The beach towns' empty lots are city ground (concrete, lawns, asphalt lots), not plain sand.

## 2026-10-23 (9)

- Downtown built out too: three towers (blender/flashkit2/towers.py): 1200 Meridian, blue-green glass
  over a double-height lobby with a helipad on top; The Halcyon, a 1931 art-deco skyscraper stepping
  back three times to a gold spire, a jeweller and a cafe either side of its brass doors; The Grand
  Lumiere, a 60s hotel with a balcony on every floor, a bulb-lit drop-off canopy and a rooftop pool.
  Mid-rise offices, the art-deco block and lofts between them. Every neighbourhood is detailed now.
- Palm Mirage less empty: shorter setbacks and gaps, more of its lots built on.
- The crowd's shadows only within 32 m of Lou (the view reaches about 23 m to either side): on the
  busiest street they were the largest cost of the frame (469 shadow draws).

## 2026-10-23 (8)

The other districts built out and alive, the avenues too, with new models for variety.
- Every neighbourhood but Downtown is a detailed district now (Starlight and Eastside were the only
  ones): Mid City, Pier Town, Venice, South Bay, the Basin, the Valley, Palm Mirage and Dorada Town
  get real streets with kerbs and sidewalks, kit buildings close up, their people and dressing.
- Eighteen new kit models (blender/flashkit2: beach.py, midrise.py, houses.py, avenue.py,
  vehicles2.py). The beach towns: Salt & Swell surf shop, Tacos El Pato with its patio, Scoops ice
  cream with the giant cone, a clapboard beach cottage, the Sea Breeze Motel. Mid City: The
  Calloway (art deco, a bakery and a cocktail lounge), The Foundry Lofts (brick, a coffee roaster
  behind the roll-up door), Sunset Bay Savings (a 1960s bank and offices), Delgado's Market (fruit
  stands under the awning). The houses: a Craftsman bungalow, a Spanish revival with a barrel-tile
  roof, a mid-century ranch with a carport and a basketball hoop, a colonial two-storey; their
  roofs laid course by course for the high camera. The avenues: three rooftop billboards, a fruit
  cart, a bus bench, the 12 Sunset Blvd city bus and a taco truck.
- The house streets: houses with side yards and back yards (no parking lot in the middle of a
  residential block), a mailbox at each path, now and then a car in the drive or the carport;
  quieter sidewalks (joggers, dog walkers) than the shopping streets.
- The avenues: a double yellow centre line and white lane dashes (stopping short of every crossing,
  as paint does), a bus shelter every 120 m with people waiting under it, billboards on a third of
  the low buildings facing them, fruit carts with customers, busier traffic with buses (on the
  avenues and the boulevard) and taco trucks, the busiest sidewalks in the county.
- People wait at bus stops, carts, kiosks and flower stands for a minute or two, then walk on.
- Fixes: a freeway at grade through a detailed district (the 10 through Mid City) was drawn by
  neither the county nor the district: traffic drove over sand. Parking lots in the middle of a
  block are kept off the roads. Window and shopfront frames no longer overlap at their joints (the
  overlapping faces' baked shading differed: small dark squares that could flicker), on every
  building. Rosa's and Benny's floating names show only from further off now that their fronts
  carry the signs. Streets build faster (arrays, not a call per vertex; crosswalks only test the
  roads they could cross): the detail for six times the area builds in about two seconds.

## 2026-10-23 (7)

The city in play did not look as good as the title screen yet. Side by side, the title is golden hour on the hand-built
boulevard, dense with people, shopfronts and props; play began at noon at Rosa's, a bare box under the freeway by an
empty lot, and the county's streets had nobody on screen (measured: 22 people and 48 cars round Lou, 0 people and at
most one car in view: the pools were spread over a few hundred metres for a view 45 by 25 m).
- Life in view: the people walk within 46 m of Lou (they appear out of sight, 24 m out) and stop at
  shop windows now and then; up to 64 on High; the cars within 95 m, up to 64. After a jump (the game
  starting at home, a save, a cutscene's end, the map) both fill round the new place at once, in
  view too, instead of trickling in from the edges. At Rosa's: 3 to 5 people and a few cars in view
  from the first second (0 before).
- The shopfronts' sidewalks: what the Boulevard has in front of each kind of shop, on every district
  building: cafe tables under umbrellas with string lights and a heater, boutiques' topiaries and
  bougainvillea, the record shop's bike rack and scooter, a kiosk, a flower stand, a hot-dog cart or
  an ATM at corners, hotels' potted palms and ropes, benches, planters, mailboxes; never on the road
  or on a tree. Red-painted kerbs at the corners, oil, cracks and drain stains on the asphalt, gum
  and cracks on the sidewalks, fallen leaves under the trees.
- Daylight art-directed like golden hour: a warm sun and fill, the noon sun no higher than 52 degrees
  (long shadows all day), mauve shadows, more colour. Golden hour and night are as they were.
- Rosa's Wash & Fold and Benny's Pawn & Photo are real buildings now (new kit models: the laundromat
  with its washers, striped awning, the family's washing strung upstairs; the pawn shop behind its
  grille with the three gold balls and a camera sign), moved off the freeway onto the avenue a
  hundred metres west, facing their street; no street tree in front of their doors.
- Settings, Game: a camera choice. High (as before) or Low: nearer the title's framing (47 degrees,
  a longer lens), more shopfronts and faces, less roof.

## 2026-10-23 (6)

A frame report from an M4 Pro: 19 to 42 ms a frame at half resolution, 53 million triangles and 2,250 draws a frame in
Eastside. Halving the resolution again saved 2 ms: the frame went on geometry, not pixels.
- The detailed districts (Eastside, Starlight) drew their kit buildings in 256 m batches, one
  MultiMesh per model per chunk: the renderer culls a MultiMesh whole, so a view a hundred metres
  across drew every building of up to four chunks, at full detail (a building is 18,000 to 47,000
  triangles), again for each shadow split, each building as 27 surfaces. Where they stood that was 46
  of the 48 million triangles. Now: batches of 64 m; simpler versions of every model for the
  distance (LODs); one welded, simplified shadow mesh per model drawn only into the shadow maps
  (one draw per split, not 27, with the cheapest shader); and past 150 m a far version that keeps
  the colours, the lit windows, the neon and the glass in a few surfaces. Where they stood: 2,065
  draws and 47.7 million triangles became about 330 draws and 1.4 million. A wide shot over
  Starlight: 1,500 draws and 32.7 million triangles became 1,140 draws and under 2.4 million; the
  viewfinder looking down a street there: 7,300 draws (64 m batches, no far versions) became 3,100.
- The traffic draws only the cars in view (and near enough its edge to throw a shadow into it),
  each with the same one-surface shadow.
- Dynamic resolution on a Mac: Metal has no GPU timer, so the scale could only ever go down (theirs
  stood at the 50% floor). Without a timer it now climbs back a step after a few seconds with no
  slow frame, waiting longer each time a climb has to be undone.
- GI (SDFGI) is off once in an existing settings file, as in every preset since it turned the
  county's shade near-black; theirs was still on from the old Ultra (it re-voxelised the districts as
  the camera moved, slow on Apple GPUs). The toggle stays.
- Junctions in the districts: a side street's sidewalks were drawn straight across the road it
  meets, and Sunset's planted median ran through every junction at the very height of the
  sidewalks crossing it (they flickered against each other). Sidewalks and the median now stop at
  the crossing road, with a kerb at their ends; the centre lines stop short as paint does.
- F8: the script column was Godot's worst process time of each second including rendering (so it
  read more than the frame); it is now the time from the first node's _Process to the last's. The
  GPU column says n/a where the driver has no timer (Metal). New columns: the shadow maps' draws
  and triangles, how far Lou moved during the test (stand still); new steps: no GI, no district
  detail; the camera-raised step is the viewfinder; a setting already off is skipped.

## 2026-10-23 (5)

A pass on what was broken: flicker, cars on the overpass seen from below, see-through overpasses, colour banding,
jitter, models that popped up, and a poor frame rate on a Mac.
- Jitter: the cars, the people walking the county, the cutscene camera and the mission marker were
  moved every frame but smoothed on the 60 Hz physics clock, so on a fast screen they stuttered,
  and a car or a walker coming back from the pool somewhere else slid across the street for a
  moment. They are drawn where they are now. The shadows and the haze no longer follow the street
  camera's height (they crawled and pulsed whenever the road climbed); only a cutscene's wide shot
  widens them, once per shot.
- Flicker: the soft shades round the buildings lay at exactly the streets' height (gone); the
  streets' centre lines ran into the junctions at the very height of the road they met (they stop
  short now, as paint does); two neighbourhoods' grounds overlapped at one height (each has its
  own); the lamps' pools of light sit clear of the asphalt.
- Shimmer far off: the window grids of distant blocks, the roofs' ridges and eaves, the city's lots
  and lawns now soften where they would be finer than a pixel instead of crawling as you move; the
  sea is less mirror-like, so its ripples no longer sparkle pixel by pixel.
- Banding: debanding is on (it was off in every preset), also for an existing settings file.
- Overpasses: when the see-through hole opens a deck over Lou, the cars on that deck go with it
  instead of floating in the air.
- A stutter every second: the game made about 7 MB of garbage a second (the traffic's lists rebuilt
  every frame, the street's traffic lights searched for their lamps every frame, the mission
  tracker's words formatted every frame, names made anew for every shader parameter, animation and
  key press), and collecting it stopped a frame for 10 to 18 ms about once a second. Now about 1 MB
  a second: a short collection every several seconds. The sky's reflections are re-rendered only
  when the light has moved on, not every frame.
- Frame rate: the car models are culled to where their cars are (traffic was two thirds of every
  frame's draws); trees, props, the hills' plants, the blocks and the terrain are drawn only as far
  as play needs (a cutscene stretches them while it runs).
- F8: a performance test. It measures a few seconds where Lou stands, then the same with SSAO,
  reflections, the street mirror, glow, shadows, MSAA, traffic, the crowd, the trees, half the
  resolution switched off one at a time and with the camera raised, and puts the report (frame,
  GPU, renderer and script times, draws) on the clipboard.

## 2026-10-23 (4)

The whole world had to look good, and the distance was empty and bland.
- The distance shots were empty because the films' camera stopped drawing at 1.6 km (a
  conversation's setting overrode the cutscene's): they now see the whole county to the horizon, and
  so does the viewfinder. The haze starts further out the higher the camera is, and the county's
  ground, blocks and trees are drawn that far. The shadows reach as far too: from high up every
  block stands in its own shade.
- Mountains beyond the county's edges inland, ridges up to a kilometre high, so every wide shot and
  long lens ends on a skyline instead of the edge of the world.
- A sky with clouds: soft banks low over the horizon and thin streaks high up, gold-lit edges and
  violet bellies at golden hour, stars at night.
- The sea moves: waves catch the light, turquoise shallows run up to the beach, and surf foam washes
  in and out along the whole coast; far off the sea goes calm rather than into a moire. Lakes, the
  marina and the pools ripple too.
- The Coast Highway runs along a beach now, not in the sea (the shore moved out; the county's
  generator is version 5). The pier runs from the beach out over the water (it used to lie across
  the highway) and its Ferris wheel is a real wheel now, pink, with coloured gondolas. Beach
  umbrellas over their towels, busy stretches and quiet ones, and a lifeguard's hut every quarter
  kilometre.
- Trees everywhere: street trees and palms along the sidewalks (purple jacarandas among them),
  palms down the boulevards and the beach towns, trees in the parks and back gardens, pines in the
  cemetery; the hills have live oaks and lumpy scrub instead of cones and balls, twice as many, and
  the open land between the neighbourhoods has scrub and the odd oak.
- Roofs: clay tiles, slate and shingle on the houses, each roof's two slopes, one in the sun; pale
  gravel or dark tar decks on the flat roofs, air conditioners on them, here and there a water tower.
- The ground is not paper any more: broad patches lighter and darker, greener and drier; golden
  grass and olive scrub on the hills; concrete broken up by parking lots and lawns in the city; each
  neighbourhood its own ground (lawns in the suburbs, warm paving downtown).
- Lane lines on the avenues and boulevards, a yellow centre line on the streets.
- Every building and landmark has a soft shade round its foot.
- Street lamps along every road: a post, an arm, a head out over the kerb. After dark they glow and
  throw pools of light on the road (they come on as the sun goes down, not in the golden hour).
- The opening's first shot flies up the coast with the sun at its side: the sea, the beach, the
  city, the hills behind.

## 2026-10-23 (3)

From a prototype to something that feels like a game: cutscenes, music and spoken lines.
- A soundtrack (ElevenLabs music): the main theme on the title screen, two day
  grooves taking turns, a night track after dark, a stakeout track when a star the story wants is
  near, warm piano at home, the opening's own piece, stings when a mission starts and when it is
  done, a finale at the end of act 1. Tracks crossfade; the music steps back under voices and the
  raised camera. New settings: music volume, voice volume.
- Every line spoken (ElevenLabs voices), in English and in Dutch: Lou (Liam),
  Mum (Matilda), Benny (Bill), Dolores (Lily), Vic (Callum); the words come as they are said and
  the line moves on by itself.
- Cutscenes: a new game opens on a golden-hour flight over Sunset Bay, Lou telling who he is, down
  to Mum's laundromat and the title; the premiere's red carpet; midnight at Starview; the end of
  act 1. Black bars, subtitles, title cards; hold Space to skip.
- Conversations are filmed: Lou steps up, the bars come in, the camera opens on the two of them and
  cuts over the shoulder to each speaker.
- Barks: Lou on a great shot or a blurry one and when he sells; Aria, Dirk and Kiki when the
  camera is on them (their own voices: Laura, Adam, Jessica); Mum and Benny calling him over.
- Missions open with a title card (the act, the mission's number) and a sting, and close with a
  fanfare and the till; tips under the objective teach the camera, selling, the map, waiting.
- Sounds (ElevenLabs sound effects): a real shutter, the phone, the till, the
  album's stamp, clicks, whooshes, the premiere crowd; surf and gulls along the coast.

Then the game's UI, its dialogues and its audio:
- One look for the whole HUD: warm dark glass cards with a coloured accent, soft shadows, keys drawn
  as keycaps beside their gamepad buttons. The status card: the clock with the sun or the moon, the
  day, the cash counting up, Respect and Sleaze as segmented gauges that light up when they grow,
  the photos still to sell and the lens. The mission tracker: the mission, its act and number, the
  objective (it flashes in when it changes), how far, a tip.
- Messages come on Lou's phone: it slides in, the sender's face live in a round avatar, a typing
  "…", then a voice note with its waveform playing and the words under it.
- Choices are cards with their number and which way they push his reputation (+2 SLEAZE).
- MISSION COMPLETE is a tabloid stamp slammed onto the screen with the money under it; a mission
  opens on a title card across a dark band. Every photo flies in as a polaroid with what it fetches.
- The minimap has a shadow, a gold rim, compass ticks, a glowing route.
- Subtitles in the films sit in the black bar, each name in its speaker's colour.
- Every line was listened to (ElevenLabs speech to text) and held against its
  words; the few read wrong were rewritten or given a spoken form and made again.

## 2026-10-23 (2)

Since the map grew the frame rate had been bad and new places felt empty. So: people and cars everywhere, cars that no
longer vanish, a pleasant ride from one place to the next, a minimap and the first missions.
- Frame rate: the street's static kit pieces (buildings, palms, lamps, benches, the distant
  stretch) are batched into one MultiMesh per model; the detailed districts stream in 512 m cells
  (four times fewer draws) and their small street furniture casts no shadow; the wet street's
  mirror only runs over the hand-built street and leaves the county out; collision is built one
  chunk at a time while riding; the kit models are merged on the title screen, not mid-ride.
- Traffic everywhere: cars drive the whole county's road network round Lou, in their lanes,
  following each other, slowing for bends, taking junctions in turn, stopping for people and the
  street's red light, turning round at dead ends, headlights and tail lights after dark. They
  appear and go out of sight; the hand-built street's cars no longer vanish at its ends (they are
  the county's cars now, driving through), nor do the stars' limousines.
- People everywhere: sidewalks busy in the detailed districts, quieter elsewhere, joggers up the
  hills; they cross at corners, step round Lou, and cars stop for them.
- The road network: the county's roads joined where they meet at one height (a freeway deck over a
  street is no junction); streets that stopped short of the next neighbourhood carry on to meet it
  and the desert, Pine Ridge and the observatory are linked in (the generator is version 4).
- A new HUD: a status card (the clock with the sun or the moon, the day, the cash counting up,
  Respect and Sleaze); a minimap that turns with the camera and zooms out with speed, with the
  GPS route to the objective along the roads, the objective (on the rim when it is far), the
  story's people and the stars nearby; the neighbourhood's name under it, big when Lou rides into a
  new one; the speed when riding.
- Jobs every day: the outlets send briefs (a kind of photo of a star by a time, a bonus on top) and
  Benny hears of sightings (a star somewhere in the county for an hour: a gold star on the minimap
  and the map). The same day offers the same jobs.
- The county's buildings have facades: floors of windows, shopfronts, parapets; at night windows
  light up across the city.
- Sound: wind as Lou speeds up, the freewheel ticking, the nearest cars' engines, the traffic's hum,
  people talking, birds by day, crickets at night (all synthesised for now).
- Harness: --perf (frame times, spikes and their causes), --drawscan (draw calls by part).

## 2026-10-23

The size of the county is right. Steps 1 and 2, terrain and overpasses:
- The land has height (`Flash.Sim.World.Terrain`): the Hills rise to about 150 m, Pine Ridge to
  420 m with snow on the tops, the headland and the island a little; a smooth rise from their
  edges with rolling ground on top, the same in every playthrough. Lakes in the hills lie level
  with their shores sloping down to them.
- Every road is graded to its kind's steepest slope (freeways 6%, boulevards 8%, streets 14%),
  cutting and filling, the land beside it graded to it; a road that meets one already graded takes
  its height, and where two ends cannot both be met on the grade it climbs evenly between them.
- Freeways are overpasses: over every street they cross (7.5 m clear), stacked over each other,
  ramping down to the ground where nothing crosses; through the hills they run low in cuts and the
  hill roads bridge over them. Raised roads are decks with girders, railings and pillars that miss
  the streets below; the see-through hole cuts them, and Lou can ride on them.
- Buildings stand on the slope; pines on Pine Ridge, bushes and oaks on the Hills.
- The coast highway is an ordinary highway with junctions (the canyon roads meet it).
- The generator is version 2: a save from v0.1.17 keeps its seed but gets the new county (before
  1.0 the county may change between builds).

Step 3, Starlight and Eastside in full detail:
- Their blocks are built from the Blender kit: shops, cafes, record stores, diners, hotels and
  apartments wall to wall in their real widths, corner buildings on the corners, every side of a
  block lined, a parking lot with painted stalls and parked cars behind them.
- Their streets are real: asphalt with lane lines, raised sidewalks with kerbs (Lou steps up),
  crosswalks at the junctions, Sunset's planted median with palms; palms, jacarandas, lamps, bins,
  news boxes and hydrants along them, cars parked at the kerb.
- Near Lou (190 m) it all streams in as batched meshes (a kit model's surfaces merged by kind, its
  colours per vertex: a building is 28 draws instead of 75); further off the blocks stand in.
- The generator is version 3.

Step 4, the missions and act 1:
- Missions are content (`content/missions/act1.jsonc`, the people in `content/contacts.jsonc`,
  every word in `content/strings/story.csv`, English and Dutch): chains of steps (talk, a phone
  message, go somewhere, a photo of someone doing something, sell it, have the money, pay, wait,
  choose), places by role, time windows ("the carpet from 18:30"), stars staged where a step needs
  them. The sim's mission book runs them in story order, keeps the flags the choices set and the
  two reputation bars, and is saved with the game (and where Lou was).
- Act 1, all ten: Rent Day, Benny Buys, Spotted!, Premiere Night, Stolen, Downtown, Creature of
  Habit, Midnight at Starview, Front Page, Nonno's Bag. A new game starts at home, in front of Mum.
- In the game: the objective under the status chip with how far it is, a gold marker over it and
  an arrow at the screen's edge when it is out of view, a pin on the map; Space talks to people,
  turns the pages of a conversation or a phone message, and waits for a window that has not opened
  yet; choices; banners for a new and a finished mission.
- Benny's buys over his counter (only there, and for less); every sale tells the missions who
  bought it.
- Ultra no longer turns on SDFGI by default: it made the county's shade near-black (and photos
  taken in it); the setting is still there. The walking and coffee captions no longer name a place.
- Simplified for now: no chase after Dirk, no metro to Downtown, no guard round at the observatory;
  the stars still live on the hand-built street and are put at a mission's place while its step
  is on. Mum, Benny and Dolores wear crowd models until their own exist.

## 2026-10-22 (2)

The story and the mission catalog are decided. The first step of the county is in: a drivable blockout of the whole
8 by 6 km map.
- The skeleton is content: `content/world/county.jsonc` (the coast, hills, mountains, desert, the
  island and the peninsula, lakes and the marina, eleven neighbourhoods each with its grid angle,
  block size and style, the freeways, Sunset Boulevard, the Wash, Ridgeline Drive and the canyon
  switchbacks, 36 landmarks, the places the seed assigns).
- The generator is in the sim (`Flash.Sim.World.CountyGenerator`): jittered grids with merged
  blocks, lots and buildings per style, estates with a mansion at the end of each cul-de-sac,
  houses along the curving streets, the stars' homes picked per seed. About 10,000 buildings and
  270 km of road in under a second; the same seed always gives the same county (tests), a new
  game a new one, and the save keeps it (save version 2; older saves get a new county).
- In the game it is a blockout round the hand-built street: ground and water, roads with
  sidewalks and freeway dashes, buildings and landmarks as coloured blocks (named), the soft
  see-through hole on them too, collision near Lou, and the shore stops him.
- M opens the county map: zoom, drag, click to go there. T is a turbo for the bike (a car's
  speed) until there are cars.
- `flash county svg` draws a generated county as a map in a second, for checking the skeleton.

## 2026-10-22

A bigger map first. Three sketches later the direction is a county, not a grid: Sunset Bay and its surroundings, about 8 by 6 km, grid
neighbourhoods at their own angles stitched together by curving freeways, a river, the coast,
bridges, hills, an island, mountains and desert (`docs/map/county.png`, drawn by
`docs/map/county.py`). It is open from the start and generated per playthrough, the
same every time you come back (`docs/DESIGN.md` section 2). A storyline and a mission catalog to fit: first drafts in `docs/STORY.md` (Nonno Enzo's undeveloped roll, Vic as his old
assistant, the vanished star Celeste Moreau and the mogul Harlan Voss, four acts, three endings)
and `docs/MISSIONS.md` (40 story missions, 13 star arcs, operations, timed jobs, surprise
appearances, business, side work). `docs/PLAN.md` has the order of work.

## 2026-10-15 (2)

After playing: a weird camera roll at the bottom of the title, dogs not walking and not on a leash, the camera switch and
targeting a bit wonky, the camera held weirdly, and the see-through circle too small with a hard border.
- The title loses the film strip under the press pass (it read as a dark bar); the one down the
  left edge stays.
- Dogs walk: their own clips play at the speed they move (a trot beside a walker, a run to catch
  up, sniffing and sitting when the walker stops), they keep ahead and to the right of the walker,
  and a red lead runs from the walker's fist to the collar, sagging with the slack.
- Raising the camera swoops the view from the street down to Lou's eye in a fifth of a second
  (and back out when you let go) instead of cutting, and turns him toward the nearest star in
  front of him that no wall hides. The focus bracket now sits on the lens's axis (it was drawn
  25 px above where the autofocus and the photo's centre were), walking with the viewfinder up
  goes where you look, and the stick slows over a star.
- Lou's camera hangs at the end of its strap on his left hip while he walks and rides; it is in
  his hands only with the viewfinder up (it was glued to his right palm, swinging and on the
  handlebars).
- The see-through circle is twice as big (about 5 m across at Lou) and soft: clear in the middle,
  fading back in over its outer half, blended (not dithered). The ground under Lou never goes.
  Only the meshes inside the circle get the blended rim pass, so it costs a handful of draw calls.

## 2026-10-15

Measured against the title picture, and pushed the 3D scene behind the menu, and the game's golden hour, much closer:
- The north sidewalk is palm-lined: a palm in every tree pit, a tall one with its crown at 12 m
  then a slim Washingtonia.
- Golden hour graded to the target's numbers (overall brightness 0.42, saturation 0.63, peach
  highlights, mauve shadows): the sun 26 degrees up from the west-south-west, so the north
  sidewalk is sunlit with palm-shadow stripes instead of lying in the far row's shadow, pinker
  fill, more exposure.
- The title scene is staged: Aria and her bodyguard on the cinema's red carpet, Vic with his lens
  on her, a crowd brought along the sidewalk, Lou on his BMX among them; the camera closer and
  wider, palm crowns overhead.
- Continue works: the game saves (state as JSON, photos as PNGs in user://save) when you go back
  to the title, quit, or close the window, and Continue on the title loads it (Flash.Sim.Save,
  with tests). With a save Continue is the first choice.
- The press pass hangs lower so its red lanyard shows, running up behind the polaroids.

## 2026-10-14 (7)

A logo and target pictures for the menus:
- The logo is in: the lockup with Lou on the title (its camera flash and exclamation dot pop every
  few seconds), Lou alone as the app icon and on his press pass, the logo on the boot splash.
- The title: SNAP TODAY. FAMOUS TOMORROW.; PLAY on a slanted red banner, then
  CONTINUE (greyed until there are saved games), SETTINGS, QUIT; three polaroids of Aria, Dirk and
  Kiki that the game renders itself from their models, posed and smiling into the lens; Lou's
  PRESS pass on a red lanyard; film strips. Behind it the street from that angle: over the road,
  looking down the boulevard, the cinema's neon lit, Lou on his BMX by it.
- The settings as a camera's menu screen: film perforations, a red record dot, a mode dial, icon
  tabs, compact banded rows with gold arrows, switches and sliders, outlined buttons. The pause
  card matches.
- Golden hour is closer to the target picture: the sun round to the south-west so it lights the
  shopfronts, warmer and stronger fill so shadows stay rosy, a touch more exposure, and the neon
  signs come on in the late afternoon.

## 2026-10-14 (6)

Extensive graphics settings and a main menu.
- A title screen over the live street at golden hour, the camera turning slowly round Lou: the
  logo (a typographic stand-in until the artwork), Play (goes off like a camera flash into day one), Settings,
  Quit, and the build's version. Esc or Start in play opens a pause menu: resume, photos,
  settings, main menu (the street is rebuilt), quit.
- Settings, saved in `user://settings.cfg` and applied at once (the street stays visible beside
  the panel, so each change shows):
  - Graphics: Low, Medium, High and Ultra presets (or Custom); render resolution (dynamic, 50% to
    100%, supersampling at 150% and 200%) with the upscaler (bilinear, FSR 1, FSR 2, MetalFX on
    a Mac) and sharpness; MSAA (off to 8x), FXAA or SMAA, TAA, debanding; level of detail (mesh
    LOD), texture filtering (off to 16x), crowd density; shadows (off to ultra: resolution,
    filtering, distance), ambient occlusion, screen-space reflections, the wet-street
    reflections, reflection probes, global illumination, skin shading, glow.
  - Display: window mode (windowed, borderless, exclusive fullscreen), V-Sync, frame rate limit,
    interface size, brightness, the performance overlay (F3).
  - Audio: master and effects volume. Game: language, look sensitivity, invert look.
  Each row explains itself at the bottom; options the renderer cannot do are dimmed.
- The game's UI theme now actually reaches the HUD, the album and the menus (controls under a
  CanvasLayer never saw the window's theme), so buttons have the intended look and a gold focus
  ring for keyboard and pad.

## 2026-10-14 (5)

Crisp and clean: no more grain, and no blur when moving.
- Grain: the ground, wall and roof textures had no mipmaps, so from the high camera they sparkled
  into salt-and-pepper noise that crawled as the view moved. They are mipmapped now, with 16x
  anisotropic filtering. Also gone: the film grain on photos, the dithered see-through hole (a
  clean-edged cut now; glass fades), the jittered street-reflection taps, the noisy soft-shadow
  penumbras (clean-edged shadows with finer filtering), and the screen-space bounce light (SSIL),
  whose checkered blotches crawled over awnings. SSAO runs at full resolution.
- Blur on moving characters: everyone moves on the 60 Hz physics tick while the camera moves every
  frame, so on a 120 Hz Mac screen each character jumped every other frame and read as a double,
  smeared image. Physics interpolation draws them where they are between ticks; the cameras follow
  that.
- No tilt-shift blur, no volumetric fog (it smeared behind moving people and veiled the street),
  and no haze over the play area: the distance haze starts 55 m out.
- The street is dry by day (its mirror streaked a milky band and ghost copies of people down the
  road) and gets damp once the city lights come on, for the neon nights.

## 2026-10-14 (4)

The painted faces moved too much, too fast.
- The cause: the mouth was rigged mostly to the neck bone and the eyes to the head bone, so
  every head turn or nod sheared the painted mouth sideways under the eyes. Everything above the
  jaw line now moves with the head alone; the neck bends under the jaw. All 37 rebuilt.
- Smiles are a wide U (they were a steep V), frowns turn clearly down, the smug grin is barely
  one-sided, and talking starts from a neutral face.

## 2026-10-14 (3)

Bean heads with painted features, and the painted eyes and mouth are animated.
- Painted faces on the whole cast and crowd: egg and bean heads with a ball nose, and the eyes,
  brows and mouth drawn on the skin by the game (`face_paint.gdshaderinc`), crisp at any size.
  Nothing is modelled or cut into the face any more (no eyeballs, lids, lashes, lips, teeth or face
  shape keys): smaller files, faster builds.
- They animate (`Face.cs`): blinks (sometimes twice), glances about in quick saccades, eyes on
  whoever they notice (celebrities look at Lou when he is close or aims at them, fans at the star
  they crowd, the bodyguard glares at Lou while blocking him, Vic at his subject, Lou at the
  nearest star), smiles that squint the eyes, cheers with ^^ eyes and a big D mouth, shock with
  wide eyes and an O mouth, scowls, droops, a smug one-sided grin, and talking in phrases of mouth
  shapes with brow lifts.
- The Blender previews paint the same face (`facepaint.py`); `head_preview.py --exprs` renders
  expressions; `scripts/faces.sh` records the game's face studio (`--faces`) as a labelled MP4 and
  GIF.

## 2026-10-14 (2)

After playing v0.1.5: Lou could not get back up a kerb, running froze in mid-air, the camera was static and everything
felt slow and sluggish.
- Kerbs and low steps: Lou walks, runs and rides straight up them (up to 35 cm) without losing
  speed; the body eases up after the step instead of popping.
- Animations loop: glTF has no loop flag, so every clip played once and froze on its last frame
  (run looked like floating). Every clip now loops except wave, stumble and aim_camera.
- Livelier movement: a jog by default (3.6 m/s), a walk on a light stick push, a sprint at 6 m/s;
  quick starts, stops and turns; Lou leans into turns and into starts. The BMX is faster (12.5 m/s,
  15.6 standing on the pedals), pulls harder off the line, brakes harder and banks into turns.
- A camera that moves like GTA 1/2's: it looks ahead of where Lou is going, pulls back and tilts
  up as he speeds up, swings round behind the bike through turns (not on foot, where walking is
  camera-relative; never while orbiting by hand) and banks a touch in fast turns.
- Performance: dynamic resolution (FSR upscaling, aiming for 60 fps; Retina screens start at
  0.75) and High quality by default on macOS (SDFGI is slow on Apple GPUs; `--quality ultra`
  brings it back). F3 shows fps, GPU time and the render scale.
- Harness: `--walk x,y`, `--sprint`, `--trace` and `--quit` test movement headless.

## 2026-10-14

- A first step toward simple toon heads with painted-looking features:
  - heads are 15% bigger on every character, with the body under the shoulders shortened so
    everyone keeps their height and neck;
  - brows are painted onto the skin with crisp, smooth edges, a shade darker than the hair, so
    they read boldly;
  - a bolder upper lash line, fuller toward the outer corner;
  - soft painted blush on everyone (stronger on the women and kids);
  - fewer sculpted details: no folds by default, lighter wrinkles and folds on Dirk, Vic, the
    bodyguard and the older crowd;
  - leather is a soft sheen instead of lacquer (the jackets read as wet plastic).
- SDF fix: a smooth union no longer drops a part just outside its own blend radius when a later,
  wider blend still mixes it in. The field jumped there (between the brows the cranium vanished
  under the forehead's blend), which threw new vertices off the surface as bumps and facets.
- Colour borders (lips, mouth line, brows) are also refined where a feature is thinner than the
  mesh's triangles (thin brows used to paint whole triangles).

## 2026-10-13 (4)

- Head shapes, third pass (lumpy cheeks and jaws): the cheeks, jaw and chin are one lofted form
  whose front, side and top outlines are smooth curves through a few key heights, instead of a
  dozen overlapping blobs. Heart-shaped faces for Kiki and Aria, a round kid's face for Lou,
  square jaws for Dirk, Vic and the bodyguard, with no bumps, dents or ridges between cheek and
  chin. Eye bags are soft crescents under the lids (they stood out as knobs on the cheeks).
- Mouths: the lips wrap around the face like the teeth behind them, the upper lip is thinner with
  a cupid's bow, the fuller lower lip sits over a soft groove above the chin, and the corners tuck
  into soft dents with the lips meeting there (the mouth line used to run on past the corners as a
  slot). The lip colour has a smooth outline (the mesh is refined along it); the teeth no longer
  show through under the lower lip; nasolabial folds lie on the cheek and fade out.
- The beard grows out of the skin at its borders instead of ending in a slab edge, and follows
  the new jaw line.
- `head_preview.py --set key=value` tries face parameters without editing the cast.
- macOS build: every release now has a universal `Flash.app` (Apple Silicon and Intel), with the
  content inside the bundle, ad-hoc signed. It is not notarized: the first time, run
  `xattr -dr com.apple.quarantine Flash.app` or allow it under Privacy & Security.

## 2026-10-13 (3)

- Faces, second pass (the cast looked creepy): the eyes now sit in the face, wrapped by one lid
  shell with an almond opening and a strong upper lid, so there is no socket rim and no goggles;
  every character mesh shades with the normals of the shape it was sculpted from, so cheeks show
  no facets and lenses no shards; softer wrinkles, eye bags and cheekbones; thin flat brows;
  wider grown-up mouths; Dirk's face is leaner with a tapering square jaw; Vic's nose is smaller
  and his eyes bigger.
- Stubble and blush are soft tints in the vertex colours that fade into the skin (Vic's five
  o'clock shadow was a grey patch).
- Sunglasses: dark glossy curved lenses (their own mesh island), rounded sturdy frames, placed
  clear of the face; a lens material in the game that shows a low sun as a small glint instead of
  a lens-wide glow. The cat-eye tourist's white frames are red. Tourists' phone flashes light the
  subject, not their own face (it blew their sunglasses out into glowing eyes).
- Kiki's long hair is sculpted into broad locks that flow from a side part and wave together,
  with a swept fringe, instead of thin noodles. The bodyguard's beard is neatly trimmed.
- The fine black speckle on every lit surface in the VM's check-in captures is the software
  Vulkan driver (lavapipe) here, not the game: the same shot in the Compatibility renderer is
  clean. Harness: `--nofx` switches effects off for A/B captures, `--front m` puts Lou ahead of
  the `--aim` subject for front portraits.
- `blender/head_preview.py`: a character's head alone in portrait light in about a minute.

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
