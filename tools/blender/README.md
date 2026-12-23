# Car models

Every car is written as Python, built headless in Blender 5 and packed into four files in
`public/models`:

| File | Holds | Loaded |
| --- | --- | --- |
| `<id>.glb.gz` | Exterior | With the car |
| `<id>.cabin.glb.gz` | Chassis and cockpit, which show through the glass | With the car |
| `<id>.inside.glb.gz` | Engine, gearbox, suspension, cooling, fuel, hybrid | When the car is first opened |
| `<id>.lod.glb.gz` | A light exterior | In the aerial view |

```sh
node tools/blender/build.mjs              # all cars
node tools/blender/build.mjs porsche      # one
```

`build.mjs` exports each car's layout from the app (`layouts.mjs`: axles, seat, engine and
gearbox positions), runs `make.py` once per car, then `pack.mjs` welds, quantises, compresses and
gzips the result. A car takes about 15 seconds. To look at a car without the app:

```sh
Blender -b -P tools/blender/make.py -- porsche --render /tmp/porsche --views f34,r34,side,hi
```

Views: `f34 r34 side front rear top hi nose tail`. `--shell 1` skips the details (about a
second), `--cams file.json` adds cameras as `{id: [[name, [x,y,z], fov, [tx,ty,tz]], …]}` in
Blender coordinates.

| File | Holds |
| --- | --- |
| `models/<id>.py` | One car: `SPEC` (the surface) and `details(b)` (everything cut from it or bolted to it) |
| `kit/surface.py` | Turns a `SPEC` into a smooth half body |
| `kit/build.py` | `Kit` (solids) and `Body` (the shell and the knife) |
| `kit/parts.py` | Wings, splitters, mirrors, lamps, exhausts and other shared parts |
| `kit/wheels.py` | Tyre, rim, brake |
| `kit/shapes2d.py` | Outlines to cut with |
| `kit/output.py` | Preview renders, baked occlusion, the light version, export |
| `kit/finish.py` | Materials for the stills: carbon weave, cast, machined and heat-stained metal |
| `stills.py`, `stills_avif.py` | The path-traced pictures of the insides |
| `insides.py` | Each car's engine and running gear: bore, stroke, turbos, colours |
| `kit/engine.py` | Engines: blocks, heads, crank train, turbos, headers, looms |
| `kit/drive.py` | Gearbox, suspension, cooling, fuel, hybrid, and `Fit`, which keeps it all under the skin |
| `kit/cabin.py` | Roll cage, body-in-white or carbon tub, seat, belts, dash, wheel, pedals |

## Coordinates

Stations: `s` metres back from the nose, `y` up from the ground, `z` out from the centreline.
Only the right half (`z > 0`) is built; it is mirrored on export. `b.xyz(s, y, z)` turns a
station into the point that `Kit` solids want.

## The surface

`SPEC["outline"]` is the plan outline from the middle of the nose to the middle of the tail,
at its widest height. Rows of points then wrap round it:

- `lower` rows go from the bottom edge up to the shoulder. Each has `inset` (how far inside
  the outline) and `y`, keyed along the outline by station, or by `("f", z)` on the nose face
  and `("r", z)` on the tail face.
- `upper` rows go from the shoulder to the centreline. Each has `z` and `y` keyed by station.
  The last one has `z` 0. A prototype wants: wing crest outside, crest inside, valley, cabin
  foot, roof edge, roof, centre.

Curves run smoothly through the keys without overshooting. `sigma` is the blur in metres
(lower for a tight screen line) and `sharp` (0 to 1) makes a row a crease. Keep the rows in
order across the car: `z` must fall from one upper row to the next at every station.

## Cutting

An outline is drawn on a view and projected through the body: `"side"` takes `(s, y)`, `"top"`
`(s, z)`, `"front"` and `"rear"` `(z, y)`. `b.frame(origin, look)` makes a plane anywhere, for
lamps that wrap round a corner: `u` runs outboard, or rearward when that is ambiguous. `span`
limits the depth, as a range of the axis looked along; give it whenever the outline would
also hit something behind, such as the far side of the roof.

| Call | Does |
| --- | --- |
| `opening` | A hole with a rolled lip, walls and a floor (`mesh`, `dark`, …, or `None` for a through hole). `depth` may be a function of the view's coordinates: ramps and NACA ducts |
| `panel`, `seam` | Shut lines, round a panel or along a line |
| `recolour` | Another material, flush |
| `emboss` | Raises or sinks an area |
| `glass` | Window, black border and seal. `pane` is the clear part. `seal=False` for bonded glass that meets other glass |
| `decal` | A film on top, without cutting |
| `arch` | Wheel opening with a liner. `roof=False` when the wing is open over the tyre |
| `cut` | Removes an area and returns it |

Order matters only where areas overlap: later cuts go through earlier ones. `sym` completes
an outline that starts and ends on the centreline, and `half_smooth` smooths one first.
`WARNING … cut hits nothing` means the outline or `span` missed the body.
`Warning: No intersections found` is Blender's and is harmless.

## Materials

Names are the contract with `src/three/modelMaterials.ts`, which gives them their look. Each
mesh is named `part/material`. Parts: `body wing lights floor engine wheel brakes`. `shell` is
painted with the entry's livery; its UVs are metric (see `src/three/livery.ts`), so
anything built as `shell` is painted wherever it stands. `wheel` and `brakes` are one corner
about its own axle, outboard `+z`.

## Insides

`insides.py` holds one line per car: published figures where there are any, and the kit's
defaults for that kind of car where there are not. Everything is placed from the layout and
then checked against the car's own skin through `drive.Fit` (`top`, `side`, `under`), so a
radiator narrows to its sidepod and a cage stays below its roof.

Parts that come off are separate: `engine.cover1`, `engine.cover2` (cam covers), `engine.intake`,
`engine.sump`, `engine.hot1`, `engine.hot2` (exhausts and turbos). `engine.core` is the crank
train, shown once a cover lifts, and `engine.cut` and `gearbox.cut` replace the castings in the
section view. `suspension.*` is the right-hand corner; the app mirrors it.

`k.mark(system, word, point)` names a point on the model. The app puts the callout for that
word there instead of its own estimate (`src/three/calloutAnchors.ts`).

## Stills

The five views inside each car open with a path-traced picture (`public/stills`), which gives way to
the live model once it is dragged. `src/three/InspectionStill.tsx` places it, so the camera in
`stills.py` and the one in `src/three/inspectionCamera.ts` have to agree; `layouts.mjs` hands the
app's camera to Blender.

```sh
Blender -b -P tools/blender/stills.py -- <folder> aston genesis --size 2560x1440 --samples 96
python tools/blender/stills_avif.py <folder>     # needs Pillow; writes public/stills
```

A picture takes about half a minute on a laptop with a recent graphics chip. `--views` picks some of
`cockpit`, `pedals`, `powertrain`, `running` and `engine`. Render a car again whenever its insides change,
or the picture and the model under it no longer match. `art/` holds the drawn textures: tyre
lettering, screens and labels.

## References

Overall size comes from published dimensions. Outlines and the placing of lamps, intakes and
wings were read by eye from side, front, rear and top screenshots of the creator-hosted
exteriors credited in `src/data/references.ts`, with race photographs and video frames as a
second check. The surfaces are then written from scratch; nothing is imported or traced
automatically. Some of those uploads carry non-commercial or editorial labels, or none at all
(`src/data/modelMetadata.ts`), so look at them, credit them and take nothing from them: no
reference picture, and no mesh or texture from a game or model site, goes in the repository.
