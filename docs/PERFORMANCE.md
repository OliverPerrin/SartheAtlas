# Performance

Measured on 23 December 2026 in a desktop browser at 1440 × 900, from a production build served
locally with Brotli, with an empty cache, 8 seconds after opening the page. They are transfer
sizes, not frame rates, and say nothing about a particular phone or network.

## What each page downloads

| Page | Before | After | Requests |
| --- | ---: | ---: | ---: |
| Home, before the film | 1,283 KB | 468 KB | 26 → 10 |
| Car | 1,616 KB | 1,381 KB | 36 → 36 |
| Field | 484 KB | 546 KB | 33 → 30 |
| Circuit | 1,503 KB | 5,115 KB | 85 → 79 |

"Before" is the site as of `14da5ca`. Its fonts came from Google and are missing from its totals
(about 120 to 170 KB); they are included afterwards. The circuit grew because it is a different
thing: 2.3 MB of measured ground, road, trees and buildings and 1.8 MB of pictures of them replace a
flat map with drawn-up blocks.

The home film is streamed after the page has settled and only while it is on screen. It is 2560 by
1440 and weighs 9.3 MB as AV1, which most browsers play, 13.3 MB as HEVC for Apple devices without
AV1, or 14.7 MB as H.264 at 1080p. The upright film for phones is 4.4, 5.9 or 9.7 MB. It lasts forty
seconds. Nobody who asks for reduced motion or data saving downloads it.

## Start

The first page needs 295 KB of JavaScript, 94 KB gzipped. Three.js, MapLibre, the car scene, the
catalogue and the sources are loaded when a page needs them. `npm run build` runs
`scripts/check-startup.mjs`, which fails above 120 KiB gzipped or when a 3D viewer slips into the
first load.

Fonts are three variable WOFF2 files in `src/fonts`, served with the site. The two that appear in
the first screen are preloaded, so no other server is involved in the first paint.

## Files that ship packed

| Files | How | Before | After |
| --- | --- | ---: | ---: |
| 18 cars, four files each | 16-bit positions, 8-bit normals, meshopt, gzip | 58.6 MB | 30.3 MB |
| Circuit geometry | columns of small integers, gzip | 3.93 MB | 1.89 MB |
| Tree sheets | AVIF, outlines at a lower quality than colour | 3.55 MB | 2.88 MB |

**Cars.** Meshopt arranges its output for a general compressor to finish, but hosts do not compress
`.glb` files, so `tools/blender/pack.mjs` gzips them and `src/three/carGlb.ts` unpacks them with the
browser's own `DecompressionStream`. Reading the largest file takes about 25 ms on a laptop. A car
opens with its exterior and cockpit; what is under the skin is fetched when the car is opened, or
when the pointer rests on something that will need it.

**Circuit.** The Rust tool in `tools/circuit-twin` does the work once so that no visitor's browser
has to. Every column is stored as whole steps (4 cm for the ground, 16 cm for trees), then as the
difference from a neighbour or a prediction, then with low and high bytes apart. Roofs and walls are
sent as outlines and refer back to faces already seen; `src/data/twin.ts` raises them again. Undoing
all of it takes 17 to 27 ms. The largest error is 2 cm in the ground and 8 cm in the place of a
tree; buildings come out identical. `ts-rs` writes the TypeScript types from the Rust ones, so the
two sides cannot drift apart.

`vercel.json` keeps film, models, stills and pictures in the browser for a day and lets it show a
stored copy for a month while it looks for a newer one.

## Drawing

- Scenes draw on demand. Nothing is drawn off screen, in a hidden tab, or while nothing moves.
- Trees near the camera are solid; farther ones are pictures that turn to the camera, drawn in one
  call per kind. The circuit has 120,023 of them.
- Interior views open with a path-traced still, 135 KB on a desktop and 32 KB on a phone, and hand
  over to the live model when it is dragged.
- The pixel ratio is capped. While a lap plays, the scale model lowers it by itself if frames take
  too long, and draws a sharp picture again when the lap stops (`src/three/KeepPace.tsx`).

## Measure again

```sh
npm test
npm run lint
npm run build
npm run preview
```

Use a private window with the network panel open and the cache off. For frame rates use a real phone:
a desktop browser that pretends to be one still has a desktop's graphics card.
