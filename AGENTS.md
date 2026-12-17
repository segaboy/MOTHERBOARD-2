# MOTHERBOARD 2

Read [README.md](README.md), [BUILD.md](BUILD.md) and the
[BootHush project guide](https://github.com/segaboy/boothush/blob/main/docs/game-development.md).
Preserve the game ID in `game.json`, the original-media requirement and the
v18 hardware pins in `project.lock.json`. Keep the game in this independent
repository. Inspect pending changes before editing.

- Use `port/` for guest code and tests, `machine/` for reviewed board
  descriptions, and `snes/` for offline reference tools. Keep the existing
  `port/build.py` entry point. Run the project check in README.md after
  changing metadata.
- Build with an upstream BootHush checkout at or after
  `minimum_boothush_revision` in `project.lock.json` (v18 paired video,
  display presentation and idle-loop profiling are upstream). Review a fresh
  board resolution and rerun the suite before changing the locks.
- Keep original media read-only outside Git. Keep generated images,
  measurements, saves, captures and test reports under the workspace's
  `Builds/` folder outside all repositories. Use synthetic fixtures for
  public checks. Preserve the last passing run.
- Run bounded headless checks after build changes. Report the actual
  output format, engine and host tested. Open a player window or publish
  only on explicit request. Never distribute private builds.
