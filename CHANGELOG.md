# Changelog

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
