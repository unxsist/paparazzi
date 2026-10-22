# Flash! Design

*Start on a bike with a cheap camera. End up running the agency that makes and breaks celebrities.*

This is the design as of 2026-10-11, and what was added since. Settled decisions are marked **[D]**; everything
else is open to change. `docs/PLAN.md` has the milestones.

## 1. Vision

**Genre.** A growth game (the *Schedule I* shape: a tiny hustle that keeps scaling into an
operation) about celebrity photography, with stealth heists, vehicle chases and a photo-selling
economy. **[D]** Commercial release on Steam.

**Pillars.**

1. **The shot is the game.** Every system funnels into one moment: raising the camera, framing,
   focusing, pressing the shutter. The viewfinder has to feel incredible.
2. **Everything grows.** Gear, vehicles, access, contacts, crew, the city you can reach, and Lou
   himself. The player should feel a step up every session.
3. **The city is alive and gossiping.** Celebrities have schedules, relationships and arcs. Rumours
   are true or false. Your photos change the story.
4. **Satire with a conscience. [D]** Funny on the surface; underneath, the world remembers whether
   you were a sleaze or the photographer stars secretly trust.

**Perspective. [D]** Roaming, sneaking and driving happen in a tilted top-down 3D view (a stylized
3D rebirth of the GTA 1/2 camera: orbiting, zooming, pitch about 55 degrees, 15 to 30 m out). The
moment Lou raises the camera, the view snaps into a **first-person viewfinder** with real lens
zoom, focus, shutter speed and flash. Chases stay top-down. One unique hook, two camera modes.

## 2. The world

**City. [D]** A fictional Hollywood-style city on a sunny coast, "Sunset Bay" (working name),
and its county: about 8 by 6 km, GTA VI style (decided 2026-10-22, sketch in `docs/map/county.png`).
City blocks in neighbourhoods that each run at their own angle (Downtown tilted, Eastside the other
way, Pier Town along the coast), stitched together by curving freeways, Sunset Boulevard cutting
across the grid, a concrete river (the Wash), the coast highway, a harbour bridge and ferries. Around
the city: the Hills with the Valley and the film studios behind them, the coast (Seacliff, the Pier,
the Marina, Isla Dorada, Point Ventura), the Port, Pine Ridge's mountains and lake, and the desert
(Palm Mirage, the festival grounds, a dry lake). The four districts of the original design are its
regions:

| Region | Vibe | Story act | Gameplay |
|---|---|---|---|
| **Starlight and Eastside** | walk-of-fame strip, boutiques, cafes, premieres, tourists; Lou's home turf | 1, bike era | street-level shots, learning the camera, first outlets |
| **The Hills and the Valley** | gated mansions, pool parties, winding roads; the studios | 2 | walls, guards, long lenses, first real operations |
| **The coast** | beach, pier, canals, yachts, an island resort | 3 | boats, water escapes, yacht parties |
| **Downtown and the Basin** | towers, the tabloids, courthouse, hospital, stadium, airport, port | 4 | professional access, trials, arrivals, the endgame |

**Open from the start. [D]** Nothing is locked by district. What keeps the early game in Starlight
is practical: a BMX, no money, and who will talk to a fifteen-year-old. The story (`docs/STORY.md`)
is what spreads Lou across the county.

**Generated per playthrough, stable within it. [D]** Each new game generates its county from a seed
kept in the save; the same seed always gives the same county, so coming back to a place finds it
as you left it. To feel familiar from one playthrough to the next, the skeleton is fixed and
authored (`content/world/`): the coast and terrain, the regions, each neighbourhood's outline, grid
angle and block size, the freeways, Sunset Boulevard, the Wash, the metro, and the landmarks (the
Grand, the sign, the observatory, the Pier, Point Light, the Awards Hall and the rest). The seed
fills in the detail: the side streets and how blocks split, which buildings and shops stand where
and what they are called, which mansion is whose, alley shortcuts, ladders and holes in fences,
informant posts, the venues star arcs use, parked cars. What the player changes (properties
bought, gates broken, crew posted) is saved on top. The generator is versioned: a save keeps the
version it was made with. Missions name places by role ("Aria's mansion", "a rooftop over the hotel
pool"), resolved once from the seed (`docs/MISSIONS.md`). Lou's home (mum's flat above the
laundromat) is in Eastside.

**Time. [D]** A continuous clock. Days pass; sleeping skips to morning. Celebrities follow daily
schedules (gym at 8, brunch at 11, boutique at 14, club at 23) with randomness. A calendar carries
events: premieres, award nights, secret weddings, court dates, a festival at the pier. Outlets have
deadlines (the glossy closes Thursday night). One in-game day is about 24 real minutes at default
speed; the player can wait, nap or sleep.

**Years. [D]** Lou ages. The game is told in eras (see section 8): the kid on the BMX becomes a
20-something running an agency. Each era changes his look, lines, and what the city lets him do.

## 3. The cast

**Lou Marconi. [D]** Fifteen, Italian-American, working-class, big mouth, bigger heart, broke. His
late grandfather was a wedding photographer; the hand-me-down camera's cheap flash earned him the
nickname "Flash" at school. Lives with his mum above the laundromat. Wants money first, then
respect, and has to decide which one he actually wanted.

**Celebrities. [D]** A handcrafted cast of 20 to 30 **original archetypes**, never a recognisable
real person. Each has: a public persona, a private truth, a daily schedule, relationships (with
other celebs, managers, exes), a security level, a temperament (how they react to cameras) and
one or more story arcs that advance over the calendar and react to published photos. First six
(Boulevard era, used in milestone 1):

- **Aria Vale**, the pop princess. Perfect in public, feuding with her label, secretly dating her
  bodyguard.
- **Dirk Steelman**, the aging action star. Three sequels past his prime, a comeback that keeps
  not happening, a knee that gives out at the wrong moments.
- **Kiki Belmont**, the influencer. Films everything, stages her "candid" moments, which makes a
  genuinely candid shot of her worth a fortune.
- **Chef Rocco Vantaggio**, the disgraced celebrity chef. Lost his show over a tantrum; redemption
  tour; still throws plates.
- **Prince Maximilian of Lundgaard**, the royal in exile. Charming, broke, dodging the tabloids of
  two continents.
- **Tanner Blox**, the crypto bro. New money, loud cars, sure the law doesn't apply to him.

The rest of the cast (twins, a child star grown up, a reality-TV villain, a reclusive director, a
tennis prodigy, a disgraced televangelist...) is written in `content/celebs/` as the districts open.

**Security.** Bodyguards (per celeb, scaled by security level), venue security, valets and
doormen (who are also potential informants), police at high heat.

**Rivals. [D]** Several NPC paparazzi work the same city and compete for the same shots, which
drives exclusivity scoring. One of them is the **nemesis**: **Vic Castellano**, 40s, the city's
top paparazzo, who first mocks Lou, then poaches his tips, tips off security, and later tries to
poach his crew. His arc runs the whole game; its ending depends on Lou's reputation axis.

**Allies.** Mum; **Benny**, the pawn-shop owner who sells gear and buys the first photos; **Dolores**,
a veteran gossip editor who becomes a mentor; informants met along the way.

## 4. The core loop

```
LEAD  ->  HUNT  ->  SHOOT  ->  SELL  ->  GROW  ->  (bigger leads)
```

1. **Lead.** Where will someone be, doing what? Sources: street observation, gossip overheard at
   cafes, social posts (a fictional in-game feed), informant tips, outlet briefs and retainers,
   private clients. Leads have a confidence, a time window and a value estimate.
2. **Hunt.** Get there. Bike, later vehicles. Find a vantage point. Wait for the **moment**.
   Avoid security, rivals and the celeb's own eyes.
3. **Shoot.** Raise the camera. Frame, zoom, focus, choose shutter speed, flash or not. Each press
   produces a photo with a score (section 5).
4. **Sell.** Pick photos, pick an outlet (section 6), negotiate (early: take it or leave it;
   later: exclusives, bidding, retainers). Freshness decays by the hour.
5. **Grow.** Spend on gear, vehicles, access, properties, crew. Reputation changes which leads,
   outlets and celebs are open to you.

Session shape: wake up, check the feed and the inbox (leads, outlet briefs, crew reports), plan
the day around the calendar, go out, come home, sell, upgrade, sleep.

## 5. Photography

**Camera model. [D] Arcade with real terms.** Three controls plus a toggle, all readable at a glance:

- **Zoom** (focal length, limited by the lens): framing and reach. Longer lens means shakier
  (handheld shake grows with focal length, reduced by gear and by crouching or leaning on things).
- **Focus** (distance): autofocus is slowish on early gear and hunts; a manual nudge sets it
  exactly. Out of focus softens the subject and costs quality.
- **Shutter speed**: fast freezes motion but needs light; slow gathers light but blurs movement
  (subject speed times exposure time). Dusk and clubs force the trade-off.
- **Flash**: solves light, but everyone within range turns toward you, the subject may cover
  their face, security reacts, and the next shot is "aware". Also the thing that got Lou his name.

The game does not have aperture or ISO. Lenses have a "brightness" stat that stands in for them.

**Photo scoring. [D]** Four components, each 0 to 1, combined into a dollar value by the outlet.

- **Moment** (what the subject is doing): every celebrity is always in a *moment state*, from
  `walking` (0.1) and `shopping` (0.2) through `phone_argument` (0.5), `stumble` (0.6),
  `kiss` (0.8), `fight` (0.9) to arc-specific beats like `secret_meeting` (1.0). Moments have a
  window; the best frame is at the peak. Hidden states (a kiss behind a hedge) are worth more
  because they are harder.
- **Quality** (the craft): subject coverage of the frame (too small or cropped hurts), face
  visible and toward camera, in focus (focus error versus depth of field), motion blur, exposure
  (light at the subject versus shutter and lens brightness), and horizon tilt (small).
- **Exclusivity and freshness**: 1.0 if no rival got the same moment; drops per rival who shot it.
  Freshness decays with hours since the shot, steeply for news-type moments, slowly for glamour.
- **Story**: multiplier for shots that advance or prove a running storyline (Aria with the
  bodyguard is worth a lot more than Aria with a coffee), and for outlets that have asked for
  exactly this.

The Godot side builds a **shot description** (per visible subject: screen coverage, centring, face
angle, focus error, blur amount, light level, occlusion; plus flash used, lens, time) and the sim
turns it into a `PhotoScore`. The rendered picture is kept as the photo itself (a texture) for the
review screen, the album and the "front page" moments.

**Review screen.** After a burst or when opening the album: a film-strip of shots with a four-bar
breakdown (moment, quality, exclusive, story), a dollar estimate per outlet, and a one-line
caption generated from the moment ("Dirk Steelman takes a tumble outside Cafe Luna").

## 6. Economy

**Outlets. [D] Several, with different tastes.**

| Outlet | Wants | Pays | Personality |
|---|---|---|---|
| **The Daily Exposure** (tabloid) | scandal, stumbles, fights, anything embarrassing | high for moment, fast | sleazy, loyal if you feed it |
| **Glimmer** (glossy magazine) | glamour, fashion, flattering shots, exclusives | highest for quality, weekly deadline | wants exclusives, hates flash |
| **Buzzfeed-style gossip site: "Spill"** | volume, anything fresh, influencers | low, instant, buys everything | no loyalty |
| **The Bay Chronicle** (serious paper) | proof of real wrongdoing, courthouse, politics | rare, very high, slow | raises respected reputation |
| **Private clients** | whatever the client wants: proof of an affair, a rival's bad day | very high, risky, shady | raises sleaze or respected depending |

Price = base(moment, celeb fame) x quality x exclusivity x freshness x story x outlet taste x
reputation with that outlet. Selling the same shot to two outlets is possible only if neither had
an exclusive; getting caught double-selling burns the outlet.

**Retainers ("subscription jobs"). [D]** Outlets offer monthly deals: "three glamour shots of
Aria a week" for a fixed sum plus bonuses; failing a month cancels it. Later the sales editor
manages these.

**Private assignments. [D]** Arrive by the inbox from fixers, lawyers, jealous exes and rival
celebs. Often unethical; always lucrative; sometimes traps.

**Money sinks.** Gear, vehicles, repairs, fines, bribes, informant retainers, property rent and
purchase, crew wages, lawyer fees.

## 7. Heat and consequences [D]

A **heat** value per district and a **celeb-specific** anger value.

- Being noticed shooting raises awareness; trespassing, flash in faces and chases raise heat.
- Security chases on sight inside private venues; police join at high heat on the street.
- **Caught**: camera confiscated (the photos on it are lost unless already uploaded; later gear
  uploads automatically), a fine, and at high heat a night in jail (time skip, missed deadlines).
- **Restraining orders**: a celeb pushed too far locks you out of their events for a while and
  their security hunts you specifically. The lawyer/fixer shortens this.
- Heat decays with time, faster when you behave, instantly in the shower at home for the lowest
  tier (a joke the game keeps).

## 8. Growth

**Eras.** Progress is gated by money, reputation and story, and expressed in eras:

1. **The Kid** (15 to 16): BMX, grandpa's camera, Starlight and Eastside, Benny buys your photos.
2. **The Hustler** (17 to 18): scooter then hatchback, first real lens, the Hills' parties, first
   operation, first outlet retainer, Vic notices you.
3. **The Pro** (19 to 21): motorbike and a sports car, the coast, a boat, a drone, the first
   employee, your own office.
4. **The Agency** (22+): Downtown, the full crew, helicopter, media-mogul decisions, the nemesis
   endgame, and the question of what Lou became.

The story of the four eras, and its missions, is in `docs/STORY.md` and `docs/MISSIONS.md`. The
county is open in every era; the eras change what Lou can afford, reach in time and talk his way
into.

**Gear ladder.** Grandpa's compact (fixed lens, weak flash) -> used DSLR -> telephoto lens (reach)
-> fast lens (low light) -> stabilised lens (less shake) -> silent shutter -> remote trigger and
hidden cameras -> drone camera -> long-range night lens -> the works. Plus consumables and tools:
memory cards (capacity), disguises, lock-picks, a police scanner, a parabolic mic for leads.

**Vehicle ladder. [D]** BMX -> scooter -> beat-up hatchback -> motorbike -> sports car -> camera
drone -> boat and jet ski -> hired driver and getaway car -> helicopter. Vehicles are about reach
(getting to leads in time across districts), chases (speed, handling, where you can go) and
vantage (drone, helicopter).

**Properties.** Mum's flat -> a rented darkroom/garage -> an office on the Boulevard -> a Hills
safehouse (overlooks three mansions) -> the agency floor Downtown.

**Crew. [D]** Unlocked in the Pro era:

- **Photographers on beats**: hire paparazzi, give them gear and a beat (a zone or a celeb). They
  produce photos passively; quality depends on their skill and gear; they can get caught (heat and
  fines land on you). Train them, or lose them to Vic.
- **Informant network**: valets, waiters, hairdressers, bouncers, a nurse at the rehab clinic.
  Monthly retainers for leads; better informants give heist-grade leads.
- **Lawyer / fixer**: shortens heat and restraining orders, recovers confiscated gear, makes
  problems go away for a price and a reputation cost.
- **Sales editor / agent**: auto-sells routine shots at good prices, negotiates exclusives, runs
  the retainers, frees you from the selling screen.

**Reputation axis.** Two bars: **Sleaze** (grows with humiliating shots, flash in faces, private
clients' dirty work) and **Respected** (grows with glamour exclusives, proof of wrongdoing,
turning down dirty jobs, deals with celebs). They are not opposites; you can be high in both. The
axis gates outlets, private clients, celeb reactions (some stars will *pose* for a respected Lou),
crew who will work for you, and the ending.

## 9. Heists [D]

A heist is a lead that grows into an operation.

1. **Lead**: an informant, an overheard plan, an outlet brief ("the secret wedding is this weekend").
2. **Investigation**: tail the celeb, bribe the valet for the guest list, photograph the venue,
   learn guard routes and the schedule. Each discovered fact unlocks options in the plan.
3. **Plan**: entry (over the wall, as a waiter, in a delivery van, by drone, by boat), vantage,
   gear, timing, escape route, an accomplice (crew, later).
4. **Execute**: systemic stealth, Hitman-lite: guards with patrol routes and vision cones, noise,
   disguises that work until you do something a waiter would not, hiding spots, distractions,
   locked doors, cameras. Many ways in; replayable.
5. **Escape**: on foot, then by vehicle; the chase is top-down with the heat system live.

Heists are the structure of the mid and late game; the Boulevard era has "mini-heists" (sneak
into a premiere's back lot) to teach the loop.

## 10. Tone and writing [D]

Satire with a conscience. The celebs are affectionate parodies of *types*, never people; the
jokes are at the industry's expense. Lou is funny and a little too proud of himself. Mum is the
voice of the conscience without ever lecturing. The game never scores morality openly; it just
remembers. English first, Dutch second, every string in tables.

## 11. Art and audio [D]

See `docs/art/ART_DIRECTION.md` (v2, 2026-10-12). In one line: Pixar-like, after the concept
`docs/art/concept/01_boulevard_golden_hour.png`: warm golden-hour light, long soft shadows, rich
lived-in materials, appealing expressive characters at the concept's proportions, seen from the
high top-down camera. Every time of day art-directed; neon nights. A grand boulevard with a palm
median, moving traffic, moderate crowds of tourists, vendors and locals. Diegetic UI (phone,
camera dials, tabloid front page) and a tabloid photo look. Music: jazzy caper, Ocean's Eleven
meets lounge; brushed drums and brass escalate with heat.

## 12. Technology [D]

- **Godot 4.7.2 .NET, C#, Forward+.** Chosen over Unreal because it can be built and tested on a machine without a graphics card.
- **Sim/view split.** `sim/Flash.Sim` is plain .NET: clock, schedules, moments, scoring, heat,
  economy, save state. Deterministic, unit-tested, no Godot types. The Godot project renders it,
  reads input and submits commands and shot descriptions. This keeps **co-op possible later** (the
  sim is the authority; a second player is another command source) without a rewrite.
  Single-player ships first.
- **Content as data.** JSONC in `content/`: celebs, schedules, moments, outlets, gear, vehicles,
  strings. Validated by the `flash` CLI.
- **Assets** generated with Blender Python (`blender/`), exported as glTF, imported by Godot;
  hero assets polished by hand later.
- **Platforms.** Windows, Linux and macOS on Steam; keyboard+mouse and controller from day one; Steam
  Deck as a goal; consoles maybe later.
