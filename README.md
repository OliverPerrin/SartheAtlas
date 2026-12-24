# Sarthe Atlas

[![Check](https://github.com/OliverPerrin/SartheAtlas/actions/workflows/check.yml/badge.svg)](https://github.com/OliverPerrin/SartheAtlas/actions/workflows/check.yml)

An independent, open-source Le Mans car and circuit explorer. Take apart 18 car families from the 2026 24 Hours of Le Mans in interactive 3D, with the parts of each system labelled, then explore a Circuit de la Sarthe built from the national laser scan, tree by tree. Built with React, TypeScript, Three.js, React Three Fiber and MapLibre.

**[Open the live site →](https://sartheatlas.vercel.app)**

[![The home page at dusk: a Ferrari 499P at speed, with a clock that follows the race](docs/media/home.jpg)](https://sartheatlas.vercel.app)

| Inside every car | Every engine |
| --- | --- |
| [![The Ferrari 499P opened up at the back: V6, gearbox, dampers and radiators, with numbered parts](docs/media/engineering-study.jpg)](https://sartheatlas.vercel.app/?page=car&car=ferrari&inside=powertrain) | [![Renders of the engines of the field, each on a stand](docs/media/engines.jpg)](https://sartheatlas.vercel.app/?page=field&view=engines) |
| **The circuit from the air** | **A lap along the road** |
| [![The Circuit de la Sarthe with its woods and towns in 3D and three cars on their lap](docs/media/circuit-atlas.jpg)](https://sartheatlas.vercel.app/?page=circuit) | [![Following the Ferrari down the Mulsanne straight between measured trees](docs/media/circuit-ride.jpg)](https://sartheatlas.vercel.app/?page=circuit&view=3d) |

<sub>Car models are original work made for this project, not manufacturer CAD. Ground, trees and buildings © IGN LiDAR HD, BD ORTHO and BD TOPO, track © OpenStreetMap contributors.</sub>

[Contribute](CONTRIBUTING.md) · [Report a bug](https://github.com/OliverPerrin/SartheAtlas/issues/new/choose) · [License](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)

## Background

I love F1 and WEC, so I decided to make a full WEC site, based on similar things people had done for F1. I had agents do all the 3D modelling, as I was using it as a benchmark for how well models were improving and which could help me most with my other work. The [Rust additions](docs/PERFORMANCE.md) were my idea: I told the models what needed doing to make it faster.

## Run locally

Requires Node.js 24 or newer.

```sh
git clone https://github.com/OliverPerrin/SartheAtlas.git
cd SartheAtlas
npm ci
npm run dev
```

```sh
npm test
npm run lint
npm run build
npm run preview
```

The production output is `dist/`. It is a static site suitable for Vercel, Netlify or any static host. Navigation uses query parameters, so deep links need no server rewrites. No API keys or backend are required. The Sketchfab exterior viewers and IGN's wider aerial and map tiles are third-party requests; everything else is served from the site itself.

## Contributing

Source corrections, accessibility improvements, rendering fixes and documentation are welcome. Start with [the contribution guide](CONTRIBUTING.md) for setup, project structure, checks and evidence requirements. Please discuss large changes in an issue first.

The catalogue is a dated provisional snapshot, not a live entry list. Keep source dates and uncertainty visible when contributing corrections. Original code contributions use the MIT license; third-party assets and geographic data retain their own terms.

## Included

- 18 car-family records across Hypercar, LMP2 and LMGT3, using the official 5 May 2026 provisional entry-list V2 snapshot.
- An original 3D model of every car, inside and out, that opens up: component selection, animated exploded view, removable / transparent bodywork, turntable and camera presets.
- 14 engineering assemblies with component-level roles, interfaces and evidence from 28 primary sources. The hybrid system is excluded for non-hybrid cars.
- Detailed cockpit, pedal box, powertrain and running-gear close views; removable bodywork and wheels expose the mechanical assemblies.
- Numbered on-model callouts name the parts of the selected system and match the numbered component list beside the viewer.
- Teardown studio, linkable with `view=garage`, `view=build` or `view=tunnel`:
  - **Laid out** puts every mounted assembly in primer on a taped pit-garage floor, grouped and labelled by system.
  - **Build** plays a scrubbable nine-step assembly in build order (structure → corners → powertrain → energy → cooling → driver station → bodywork → wing → wheels) into an empty bay, with a caption per step; the livery goes on with the panels.
  - **Wind tunnel** shows smoke following the time-averaged flow and a pressure map on the body. Each study is [computed offline from the exterior mesh](tools/tunnel/README.md). The coarse grid and simplified geometry limit the results to qualitative comparisons. The smoke holds still when reduced motion is requested.
- Open housings cuts the engine and gearbox castings in half to show pistons, rods, crank, cams, valves, water jackets, shafts and gear pairs. Internal dimensions, ratios and timing are illustrative.
- Team-inspired colour studies and Ferrari number / palette options.
- 18 attributed creator-hosted exteriors on Sketchfab as a second view for comparison, with explicit year and variant caveats.
- 90 path-traced pictures: every engine on a stand, and every cockpit, pedal box, powertrain and front corner from the same place as the live view, which takes over when it is dragged.
- Aerial map of the Circuit de la Sarthe with IGN photography, real ground, 120,000 trees and every building in 3D, selectable corners and an interactive elevation profile. The sourced pit route includes entry and exit, with overhead inspection and close-up controls. "Ride along" follows a car round the lap in either view. Both share one clock, with the whole lap drawn as a speed trace to scrub through.
- A scale model of the same circuit, at any hour of the race.
- Lap model per class built from grip, downforce, power, drag and braking along an illustrative driving line, so top speeds and corner speeds are close to real figures (`npm run lap:table` prints them). It is a model, not telemetry.
- Responsive layout, accessible HTML alternatives for component and corner selection, WebGL fallback, source notes and asset provenance.
- Data-integrity tests and GitHub Actions build / lint / test checks.

## Accuracy and unfinished scope

**The built-in cars are hand-made models, not scans or manufacturer CAD.**

Every car has its own exterior, modelled by hand to published dimensions, using screenshots of the credited creator-hosted exteriors and race photographs as visual references: outline, glass, lamps, intakes, vents, wings, wheels and floor. Expect it to look right beside a photograph, not to measure right to the millimetre. The insides follow each car's published layout (engine type, bank angle and position, turbos, hybrid system, gearbox and tank location) with parts drawn from common racing practice where teams keep them private. Liveries use the entry's colours and number, and do not reproduce sponsor artwork. Hosted exteriors retain the source model’s own decals and race number. Sketchfab references can depict earlier bodywork, different series or unverified variants; their availability depends on the original host.

The engineering layer has car-specific architecture notes, individual component roles, assembly interfaces and 28 primary-source records. [Engineering sources](docs/ENGINEERING-SOURCES.md) distinguish documented architecture from representative parts. Known exceptions are kept: the turbos in the valley of the Ferrari V6s, the front motors of the LMH hybrids, the Aston V12 without a hybrid, the Porsche flat-six behind the axle and the motor in the LMDh gearbox casing. Static instrument graphics are labelled as studies, and no proprietary telemetry or setup values are inferred.

Race-entry liveries and team-verified internals remain outstanding. The repository contains no third-party car meshes. See [the asset register](docs/ASSET-REGISTER.md) for candidate sources and the validation gate.

The circuit is built from IGN's LiDAR HD scan and aerial photographs: ground, road, rails, trees and roofs are measured, walls and windows are drawn. The scan leaves bridge decks out, so where the lap crosses another road its surface is carried across from both sides. Temporary race buildings appear only if they stood on the day of the scan. The aerial mosaic's capture date is unverified; it is not live satellite imagery. The lap animation is a model, not telemetry. See [circuit data and precision](docs/CIRCUIT-DATA.md).

## Experience and rendering

- A race film on the home page: fifteen shots of the site's own cars at real places on the scanned circuit, from the start to the flag, in the dry and in the rain, rendered in Blender (`tools/film`), with the race's own captions and, for those who turn it on, its sound. It plays round and round and carries the site's clock with it; dragging the clock winds the film. The same clock lights the map, the scale model and the cars.
- Aerial lap: a chase camera over IGN imagery follows the site's own cars drawn inside the map at real speed from the start line, with brake lights, headlight beams and a lit circuit after dark.
- One interface system across every page: pictures and type first, plain controls, Saira and Geist, and red, blue and orange kept for the three classes.
- All 18 cars are written as Python and built headless in Blender (`tools/blender`, `npm run models:build`): a smooth body with real openings cut through it, a cabin, and a full set of parts underneath. Each car ships as four compressed meshes, so opening a page loads the exterior and cabin (about 0.6 MB) and the rest (about 0.9 MB) arrives when the car is first opened up.
- Consistent car stills: every car family and race entry is path-traced from the built-in models in the same studio (`tools/film/portraits.py`), from the front, from the side and as a wide portrait.
- No 3D model loads on the home page until someone asks to turn a car around; creator-hosted exteriors wait for a click as well.
- Stable exterior camera framing, fullscreen, fit/reset/zoom controls and optional turntable. Local engineering views also offer day/night modes.
- Physical lighting and verified model-bound corrections for the hosted exteriors. Standard textures load first; High detail enables HD textures and richer lighting effects.
- Shareable catalog search, class filters, entry/model views and sorting.
- Accessible system controls, mobile layouts and clear separation of engineering tools from creator-hosted exterior viewers.
- Lazy-loaded routes, viewers and hidden engineering assemblies; idle scenes use demand frames and rendering pauses outside the viewport and in hidden tabs. Production builds enforce a 120 KiB gzip startup-JavaScript budget.

The circuit's heavy work is done ahead of time by a Rust tool, so the browser receives columns of numbers it can hand to the graphics card. See [performance](docs/PERFORMANCE.md) for measurements.

`npm test` covers catalogue/entry integrity, complete exterior metadata, reference provenance, model-bound material recipes, hybrid-system visibility, and the size, dimensions, parts and materials of all 18 car models, plus coordinate round-trips, measured heights, missing data and the packed circuit model.

To refresh the public exterior metadata snapshot without downloading any mesh files:

```sh
node scripts/refresh-exterior-metadata.mjs
```

The car explorer opens on this project's own model in the chosen entry's colours; `view=hosted` opens the creator-hosted exterior, which keeps its own race number and livery and loads from its original host. The Aston interactive reference is the related Valkyrie LM customer variant, with an optional artist-hosted film of a 2026 LMH.

The pit lane is a separate OpenStreetMap snapshot, refreshed with `node scripts/fetch-circuit-pitlane.mjs`. Its six connected ways retain all original vertices and real main-track junctions. The approximately 1.20 km figure includes the full entry and exit approaches. See [pit-lane provenance](docs/PITLANE-DATA.md).

To build the circuit again from IGN's public data (about 1.6 GB to download, needs Rust):

```sh
npm run twin:fetch
npm run twin:build
```

[tools/circuit-twin](tools/circuit-twin/README.md) explains the steps.

## Sources and licensing

- [FIA WEC 2026 provisional entry list V2](https://www.fiawec.com/umbrella_media/2026-fia-wec-24-hours-of-le-mans-provisional-entry-list-v2-69faef62f3d33722462224.pdf)
- [Ferrari 499P](https://www.ferrari.com/en-US/magazine/articles/ferrari-499p-the-comeback)
- [Toyota TR010 Hybrid](https://toyota-racing.com/toyota-racing-wec/)
- [Oreca 07 media kit](https://www.oreca.com/wp-content/uploads/2017/04/ORECA07_MediaKit_EN.pdf)
- [ACO circuit guide](https://www.24h-lemans.com/fr/actualites/virage-apres-virage-on-vous-decrypte-le-circuit-des-24-heures-du-mans-60667)
- [track-atlas](https://github.com/tobi/track-atlas) and © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL.
- [Poly Haven](https://polyhaven.com): trees and ground textures, CC0.
- © [IGN Géoplateforme](https://geoservices.ign.fr): LiDAR HD, BD ORTHO, BD TOPO, BD Forêt, RGE ALTI and Plan IGN, [Open Licence 2.0](https://github.com/etalab/licence-ouverte/blob/master/LO.md).

Original code is MIT. The OSM track outline and IGN geography retain their separate data licences: [attribution](docs/TRACK-ATTRIBUTION.md). Creator-hosted models retain their own rights and are embedded, not redistributed. Brand and vehicle names identify the subjects; this project is not affiliated with the ACO, FIA WEC, manufacturers or teams.
