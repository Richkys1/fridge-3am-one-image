# The Fridge at 3 A.M.

[![make.fun](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d.svg)](https://make.fun/c/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d?ref=xmc7n7gx)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/Richkys1/fridge-3am-one-image/rank.svg)](https://make.fun/c/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d?ref=xmc7n7gx)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/Richkys1/fridge-3am-one-image/reward.svg)](https://make.fun/c/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d?ref=xmc7n7gx)

One image, drawn entirely by a program: inside the fridge at 3:00 a.m., the
chocolate cake has been caught. A slice is missing, frosting is smeared on
its face, it is still holding the fork with the bite on it — and it is
holding up a little sign that says **NOT ME** while the milk carton shines a
flashlight on it and the cheese, carrot, pickles and leftovers all stare.

`main.py` is pure Python standard library: a tiny raster canvas (rects,
ellipses, polygons, thick lines, alpha blending, a 5x7 bitmap font),
rendered at 2x and box-downsampled for smooth edges, then PNG-encoded by
hand with `zlib`. It writes one deterministic 1024x1024 PNG to
`/output/entry.png` (about 81 KB, well under the 1 MiB gate).

Run it:

```sh
python3 main.py
```
