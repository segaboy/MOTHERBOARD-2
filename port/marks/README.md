# Opening artwork

These two XPM2 sources use one symbol per pixel. A dot selects transparent
pen zero. The build packs the symbols into matching 4-bit maps for the
TurboGrafx-16 and Genesis. Keep scanlines in the display filter.

* **BootHush.xpm** preserves the three RGB colors, transparency and every
  pixel of the [official 248 × 32 sprite](https://github.com/segaboy/boothush/blob/6468846e21fc4e98c825c7107761303a7c98ecdb/docs/brand/BootHush-248x32.png).
  The source PNG has SHA-256
  `8f1d506ad0896ed040e908d64dd093f908cd15105083519069c2b861deb25595`.
  The paired board uses a 256 × 224 field, so the sprite starts at (4, 96).
* **Stingfeld.xpm** is a 192 × 88 adaptation of the project owner's
  wordmark reference. The oval, lettering and cyan accent share a
  16-entry palette. The surrounding area is transparent.

The original three publisher marks and title art still come from the
developer's private game image during the build.
