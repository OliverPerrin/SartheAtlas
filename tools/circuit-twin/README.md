# Circuit model

Turns the national laser scan and aerial photograph of the circuit into the files in
`public/data/twin`.

```sh
npm run twin:fetch     # once: about 1.6 GB from IGN into cache/, which is never committed
npm run twin:build     # Rust 1.99; run it from anywhere in the repository
npm run twin:test
```

`fetch.mjs` cuts the area into 500 m squares of height above ground, surface, terrain and
photograph, takes the photograph again at 20 cm where the road runs, and adds building footprints
and mapped woods. It skips what is already in `cache/`.

| File | Does |
| --- | --- |
| `raster.rs`, `geo.rs` | Read the squares as one picture; site metres to Lambert-93 and back |
| `ground.rs` | Heights of 8 × 13 tiles and their photographs, sharp where the lap comes near |
| `lap.rs` | The road: a strip 64 m wide with its own heights and photograph, track edges, kerbs, rails |
| `buildings.rs` | Roofs fitted to the scan over each footprint; stands and bridges the map lacks |
| `trees.rs` | Peaks of the canopy, one tree each: place, height, width, kind, colour |
| `pack.rs` | Columns of numbers in one gzipped file each; writes `src/data/twin.gen.ts` too |

Every number is stored as a count of steps: 4 cm for the ground, 16 cm for a tree. `pack.rs` then
writes the difference from the neighbour, or from what the neighbours predict, and keeps the low
and the high bytes apart, so that gzip finds more to repeat. Buildings are sent as faces, and one
that has the shape of an earlier one says so. `src/data/twin.ts` undoes all this in about 20 ms.
The types in
`src/data/twin.gen.ts` are generated from the Rust structs with `ts-rs`: do not edit them.

`twin:build` without arguments also writes the photographs, which takes most of the time. To work
on the geometry alone pass any other word, for example `npm run twin:build -- geometry`. To replace
the tree and wall pictures made by [tools/scenery](../scenery/README.md), use
`npm run twin:build -- sheets <folder of PNGs>`.
