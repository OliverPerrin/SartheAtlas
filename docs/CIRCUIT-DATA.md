# Circuit geography, sources and accuracy

The circuit comes from several geographic sources with different precision. The site must not
describe them as one uniform level of accuracy.

## Where each thing comes from

| Shown | Source | How to read it |
|---|---|---|
| Outline and named corners | OpenStreetMap through track-atlas, `public/data/sarthe.geojson` | A reference line, not a survey of the racing line |
| Height profile | IGN altitude service, resource `ign_rge_alti_wld`, `public/data/circuit-context.json` | Heights of the ground, not of the road surface |
| Ground and road surface | IGN LiDAR HD terrain model (MNT) | Bare ground, sampled every 7.8 m, and every 4.3 m along the road strip |
| Buildings | IGN BD TOPO footprints with roofs from the LiDAR HD surface model (MNS) | Real place, size and roof shape; the walls are drawn |
| Stands, bridges, gantries, tents | LiDAR HD, where something flat-topped stands that no map shows | Real place and height, simplified shape |
| Trees | LiDAR HD height above ground (MNH), one by one; kind guessed from BD Forêt and colour | Real place, height and width; the plant itself is one of eight models |
| Barriers, track edge, kerbs | LiDAR HD and BD ORTHO at 20 cm | Found automatically, not surveyed |
| Photograph on the ground | IGN BD ORTHO | Aerial mosaic with an unverified capture date, recoloured towards June |

Everything but the outline is © IGN under
[Licence Ouverte / Open Licence 2.0](https://github.com/etalab/licence-ouverte/blob/master/LO.md).
The outline stays © OpenStreetMap contributors, ODbL. See [attribution](TRACK-ATTRIBUTION.md).

## The circuit model

`public/data/twin` holds one model of the circuit, 4.0 km by 6.6 km, that the scale model, the
aerial map and the lap on the home page all draw (`src/three/twin.ts`). `tools/circuit-twin`
builds it; [its README](../tools/circuit-twin/README.md) explains the steps. The build of
23 December 2026 holds 120,023 trees and was made from 6,893 mapped buildings.

What to keep in mind:

- **Trees** near the road are all kept. Farther than 130 m from it some stand down and their
  neighbours spread a little, so that the wood looks as full with fewer trees. The total is
  held near 120,000. Next to a building only what is dark and green from the air counts as a
  tree: roofs reach a little past their outline on the map, and to the laser that sliver looks like
  a row of narrow trees (`eaves` in `tools/circuit-twin/src/trees.rs`).
- **Roofs** are fitted: flat, single pitch, gable or hipped where one of those matches the scan,
  otherwise a surface through the measured points.
- **Walls** are tiles chosen by kind of building (house, flats, shed, hall, stone, stand, pits).
  Windows, doors and the lights in them after dark are decoration.
- **The road** follows the ground. A terrain model has no bridge decks: where the lap crosses over
  another road the scan falls to the road below. Those gaps, up to 45 m long, are closed with the
  slope the road has on both sides (`decks` in `tools/circuit-twin/src/lap.rs`), and the elevation
  graph does the same with its own samples (`acrossBridges` in `src/data/trackGeo.ts`).
- **The photograph** was taken at noon in a dry summer. Haze is taken off, shadows are lifted and
  the parched verges get some green back, because the race is run in June.
- **The race's temporary buildings**, such as the campsites, the fairground and most of the
  hospitality, are there only if they stood on the day of the scan.

Packing the model for download rounds it by at most 2 cm in the height of the ground and 8 cm in the
place of a tree, far less than the scan's own error.

The scale model can show heights three times over; its caption says which. The aerial map always
uses true heights.

`src/data/circuitOutline.ts`, the small drawing in the menus, comes from
`node scripts/circuit-outline.mjs`.

## Height profile and vertical datum

`node scripts/fetch-circuit-elevation.mjs` writes `public/data/circuit-context.json`: 801 equally
spaced samples about 17 m apart, and 1,201 at the points of the outline. The profile spans
**44.93 to 82.61 m NGF-IGN69**; the denser samples span 44.89 to 82.65 m.

[RGE ALTI](https://cartes.gouv.fr/aide/fr/partenaires/ign/observations-regulieres-territoire/relief/rge-alti/)
is a terrain model assembled from different measurements, mostly LiDAR flown since 2010, and IGN
stopped updating it in 2024. A download made in 2026 is not a 2026 survey. The
[altitude API documentation](https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/calcul-altimetrique/)
explains why its products give different answers for the same place.

Heights are normal altitudes in NGF-IGN69, EPSG:5720. The 3D scenes use a zero of their own, the
lowest valid sample of the track (44.89 m). `pointAt.elevation` is the altitude; `pointAt.y` is the
height above that zero. Do not swap them.

A missing height stays `null`: it is neither sea level nor flat ground. Values between two valid
neighbours may be interpolated; nothing is extrapolated.

`src/components/ElevationProfile.tsx` scales distance and height separately for readability, so a
slope on screen is not a slope angle. Displayed values are rounded and make no claim of accuracy.

## Imagery

IGN's [BD ORTHO specification](https://geoservices.ign.fr/sites/default/files/2023-09/DC_BDORTHO_2-0.pdf)
describes aerial mosaics with a nominal 20 cm pixel. It says nothing about the date or the error of
a particular tile. Beyond the model, the aerial map loads the same photograph from IGN's own
servers; it needs to stay usable when they do not answer.

## Bridges

`public/data/circuit-bridge-evidence.json` records two BD TOPO bridge footprints and ten samples of
IGN's surface model near the Tertre Rouge and Porsche-curve crossings. At the four positions inside
the bridge outlines the surface stands at 64.909, 64.564, 64.499 and 52.672 m, while the ground
model gives 62.78, 59.40, 63.21 and 47.81 m. That supports a raised road above the dips. It is
evidence kept beside the profile, not a correction of it: the deck heights stay `null`.
`node scripts/inspect-circuit-bridges.mjs` fetches it again.

## Checks

`npm test` covers the projection in both directions, a closed lap, absolute against relative
heights, missing samples, and the packed circuit model (`tests/twin.test.mjs`). `npm run twin:test`
covers the geometry of the Rust tool. Neither shows that the result looks right: check changes in
the browser too, on a desktop and at phone width.
