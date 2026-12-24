# Flash!

![The title screen: a boulevard at golden hour, with three polaroids of the stars](docs/screenshots/title.jpg)

*Start on a bike with a cheap camera. End up running the agency that makes and breaks celebrities.*

Flash! is a 3D game seen from above, about Lou Marconi, 15 years old, from the wrong side of a sunny, made-up film
city. Lou finds out that a photo of the right person at the wrong moment pays better than any paper route. You roam
the streets on foot and by bike; raise the camera and the view snaps to a viewfinder, with zoom, focus, shutter speed
and flash. The game measures the picture you took (what happens in it, how sharp, how close, who else has it) and the
magazines make their offers.

It is meant to become a growth game in the spirit of *Schedule I*: from a bike to a scooter, a car, a drone and a boat;
from one camera to an agency with photographers of its own. It is satire, and the city remembers how you behave.

All stars, magazines and places are made up.

## How it grew

- **11 and 12 October 2026, the photo toy.** One street, three stars with their own routines, a rival, and a camera
  whose pictures get a score.
- **13 October, a cast.** Six main characters and thirty passers-by, built by Python scripts in Blender, and see-through
  shop windows with real interiors.

  ![The first cast: Lou, Aria, the bodyguard, Dirk, Kiki and Vic](docs/screenshots/2026-10-13-cast.jpg)
- **14 and 15 October, faces and golden hour.** Realistic heads made way for simple ones with painted faces. A title
  screen, settings, and light that suits the hour.

  ![The boulevard at golden hour](docs/screenshots/2026-10-14-boulevard.jpg)
  ![Through the viewfinder](docs/screenshots/2026-10-15-viewfinder.jpg)
- **22 October, from a street to a county.** A map of 8 by 6 kilometres, drawn from a seed: coast, hills, freeways,
  neighbourhoods. First as grey boxes, then street by street in detail.

  ![The map of the county](docs/screenshots/2026-10-22-county.jpg)
- **23 October, a story.** The first act with ten missions, in English and Dutch, with cutscenes, spoken lines, music,
  traffic and people everywhere. And a hard look at the frame rate, which had dropped with every kilometre.

  ![A neighbourhood by the bay](docs/screenshots/2026-10-23-district.jpg)
- **24 October, a new cast.** The characters and the vehicles became models made with Meshy, put on the game's own
  skeleton and animations. A lot of work went into their hands. The screen became calmer, and the missions got a page
  of their own.

  ![The cast at the end of October](docs/screenshots/2026-10-24-cast.jpg)
  ![The mission page](docs/screenshots/2026-10-24-missions.jpg)

[CHANGELOG.md](CHANGELOG.md) tells it step by step, including what went wrong. The design is in
[docs/DESIGN.md](docs/DESIGN.md), the story in [docs/STORY.md](docs/STORY.md) and the plan in
[docs/PLAN.md](docs/PLAN.md).

## What works, and what doesn't yet

Works: walking and cycling through the whole county, traffic and people, day and night, the camera with its lenses, the
score of a photo, selling to magazines, ten missions from start to finish, saving.

Not there yet: being chased, cars and boats to drive, the metro, buying better gear, and the agency itself. Many
neighbourhoods are still thin when you look closely, and it asks a lot of the graphics card. Last worked on in October
2026.

## Play it

The [releases page](../../releases) has a build for Windows, Linux and macOS (the macOS app is not notarised: open it
once, then allow it under System Settings, Privacy & Security).

From source you need Godot 4.7.2 with .NET and the .NET 10 SDK. Open `godot/` in the editor and press F5, or:

```sh
scripts/check.sh                       # build the simulation, run its tests, check the content
GODOT=godot scripts/export.sh linux    # a build in dist/
```

| | Keyboard and mouse | Gamepad |
|---|---|---|
| Move | W A S D | left stick |
| Turn the view, zoom | Q E, wheel | right stick, d-pad |
| Raise the camera | Tab or right mouse button | left trigger |
| Take the picture | left mouse button | right trigger |
| Bike | B | Y |
| Talk, continue | Space | A |
| Map and missions | M | |

`sim/` holds the rules of the game, with tests and without an engine; `godot/` shows them; `content/` is the data
(stars, missions, map, text); `blender/` makes most of the models.

## About the sound

Music, effects and voices were made with ElevenLabs. Its terms allow them inside a finished game but not as loose files,
so they are in the releases and not in this repository. Played from source, the game has only the few sounds it
computes itself.

## Credits and licence

Characters and vehicles made with [Meshy](https://www.meshy.ai) and reworked in Blender. Fonts: Anton, IBM Plex Mono and
Nunito (SIL Open Font License, see `godot/assets/fonts`). Engine: [Godot](https://godotengine.org). No licence chosen
yet: all rights reserved.

The history was tidied before publishing: times, generated audio and working notes were left out.
