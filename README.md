# Sarthe Atlas

[![Check](https://github.com/OliverPerrin/SartheAtlas/actions/workflows/check.yml/badge.svg)](https://github.com/OliverPerrin/SartheAtlas/actions/workflows/check.yml)

An independent, open-source Le Mans car and circuit explorer. Take apart 18 car families from the 2026 24 Hours of Le Mans in interactive 3D, with the parts of each system labelled, then explore the Circuit de la Sarthe over real aerial imagery and terrain. Built with React, TypeScript, Three.js, React Three Fiber and MapLibre.

**[Open the live site →](https://sartheatlas.vercel.app)**

[![The home page at dusk: a Ferrari 499P under the bridge, with a clock that runs the light through the race](docs/media/home.jpg)](https://sartheatlas.vercel.app)

| Engineering studies | Circuit atlas |
| --- | --- |
| [![Ferrari 499P powertrain study with numbered callouts matching the component list](docs/media/engineering-study.jpg)](https://sartheatlas.vercel.app/?page=car&car=ferrari&view=study) | [![Circuit de la Sarthe over aerial imagery with the lap simulation](docs/media/circuit-atlas.jpg)](https://sartheatlas.vercel.app/?page=circuit) |

<sub>Car models are original work made for this project, not manufacturer CAD. Aerial imagery © IGN BD ORTHO, terrain © IGN RGE ALTI, buildings © IGN BD TOPO, track © OpenStreetMap contributors.</sub>

[Contribute](CONTRIBUTING.md) · [Report a bug](https://github.com/OliverPerrin/SartheAtlas/issues/new/choose) · [License](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)

## Background

I love F1 and WEC, so I decided to make a full WEC site, based on similar things people had done for F1. I had agents do all the 3D modelling, as I was using it as a benchmark for how well models were improving and which could help me most with my other work. The [Rust additions](docs/RUST-PERFORMANCE.md) were my idea: I told the models what needed doing to make it faster.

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

The production output is `dist/`. It is a static site suitable for Vercel, Netlify or any static host. Navigation uses query parameters, so deep links need no server rewrites. No API keys or backend are required. Google Fonts, the detailed Sketchfab exterior viewers and IGN aerial/cartographic tiles use third-party requests. Elevation tiles, building data, the lap outline and the engineering cutaway are served locally.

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
  - **Wind tunnel** draws speed-coloured streamlines and particles around each car's shape: over the roof, past the flanks, through the underfloor and diffuser, over the wing and off its tips. It is a geometric illustration, not CFD, and becomes static when reduced motion is requested.
- Open housings cuts the engine and gearbox castings in half to show pistons, rods, crank, cams, valves, water jackets, shafts and gear pairs. Internal dimensions, ratios and timing are illustrative.
- Team-inspired colour studies and Ferrari number / palette options.
- 18 attributed creator-hosted exteriors on Sketchfab as a second view for comparison, with explicit year and variant caveats.
- Georeferenced Circuit de la Sarthe atlas with IGN aerial photography, real ground relief, mapped buildings, selectable corners and an interactive elevation profile. The sourced pit route includes entry and exit, with overhead inspection and close-up controls. "Ride along" follows a car round the lap in either view. Both share one clock, with the whole lap drawn as a speed trace to scrub through.
- A scale model of the circuit in 3D: measured ground, mapped woods, hedges, roads and buildings, at any hour of the race.
- Lap model per class built from grip, downforce, power, drag and braking along an illustrative driving line, so top speeds and corner speeds are close to real figures (`npm run lap:table` prints them). It is a model, not telemetry.
- Responsive layout, accessible HTML alternatives for component and corner selection, WebGL fallback, source notes and asset provenance.
- Data-integrity tests and GitHub Actions build / lint / test checks.

## Accuracy and unfinished scope

**The built-in cars are hand-made models, not scans or manufacturer CAD.**

Every car has its own exterior, modelled by hand to published dimensions, using screenshots of the credited creator-hosted exteriors and race photographs as visual references: outline, glass, lamps, intakes, vents, wings, wheels and floor. Expect it to look right beside a photograph, not to measure right to the millimetre. The insides follow each car's published layout (engine type, bank angle and position, turbos, hybrid system, gearbox and tank location) with parts drawn from common racing practice where teams keep them private. Liveries use the entry's colours and number, and do not reproduce sponsor artwork. Hosted exteriors retain the source model’s own decals and race number. Sketchfab references can depict earlier bodywork, different series or unverified variants; their availability depends on the original host.

The engineering layer has car-specific architecture notes, individual component roles, assembly interfaces and 28 primary-source records. [Engineering sources](docs/ENGINEERING-SOURCES.md) distinguish documented architecture from representative parts. Known exceptions are kept: the turbos in the valley of the Ferrari V6s, the front motors of the LMH hybrids, the Aston V12 without a hybrid, the Porsche flat-six behind the axle and the motor in the LMDh gearbox casing. Static instrument graphics are labelled as studies, and no proprietary telemetry or setup values are inferred.

Race-entry liveries and team-verified internals remain outstanding. The repository contains no third-party car meshes. See [the asset register](docs/ASSET-REGISTER.md) for candidate sources and the validation gate.

The circuit now uses IGN orthorectified aerial imagery, RGE ALTI ground elevation and 15,950 BD TOPO building footprints. Terrain uses true vertical scale by default; the optional 3× view is labelled. The profile spans approximately 45–83 m NGF-IGN69. Ground is not surveyed pavement or bridge-deck height, and footprint extrusions are not textured architectural reconstructions. Unknown building heights stay flat. The aerial mosaic's capture date is unverified; it is not live satellite imagery. The lap animation remains illustrative. See [circuit data and precision](docs/CIRCUIT-DATA.md).

## Experience and rendering

- A home page lit for any hour of the race. One scene is rendered light by light in Blender (`tools/hero`) and mixed in the browser, so the sun, floodlights and headlamps change smoothly from 16:00 to 16:00. The same clock lights the map, the scale model and the car stills.
- Aerial lap: a chase camera over IGN imagery follows 3D car studies drawn inside the map at real speed from the start line, with brake lights, headlight beams and a lit circuit after dark.
- One interface system across every page: Saira and Geist, class-coloured number plates, one set of buttons and toggles, and red as the only action colour.
- All 18 cars are written as Python and built headless in Blender (`tools/blender`, `npm run models:build`): a smooth body with real openings cut through it, a cabin, and a full set of parts underneath. Each car ships as four compressed meshes, so opening a page loads the exterior and cabin (about 1 MB) and the rest (about 2 MB) arrives when the car is first opened up.
- Consistent car stills: every car family and race entry is rendered from the built-in models in the same studio (`scripts/study-renders`), with lamps-on night versions.
- An explicit Start 3D viewer control on the home page and for the creator-hosted exteriors; only the selected model loads.
- Stable exterior camera framing, fullscreen, fit/reset/zoom controls and optional turntable. Local engineering views also offer day/night modes.
- Physical lighting and verified model-bound corrections for the hosted exteriors. Standard textures load first; High detail enables HD textures and richer lighting effects.
- Shareable catalog search, class filters, entry/model views and sorting.
- Accessible system controls, mobile layouts and clear separation of engineering tools from creator-hosted exterior viewers.
- Lazy-loaded routes, viewers and hidden engineering assemblies; idle scenes use demand frames and rendering pauses outside the viewport and in hidden tabs. Production builds enforce a 120 KiB gzip startup-JavaScript budget.

The performance pass reduced initial JavaScript from 757 kB to 315 kB decoded (222 kB to 98 kB gzip). Models and circuit data no longer start downloading on the initial homepage. Responsive posters reduce phone/card image downloads while retaining the original desktop hero. See [performance measurements and verification limits](docs/PERFORMANCE.md).

The driving study now loads a 785 kB Rust-prepared building mesh instead of parsing 14 MB of building GeoJSON and extruding it in the browser. See [the Rust preparation pipeline and benchmarks](docs/RUST-PERFORMANCE.md). Normal `npm` development/build commands require no Rust toolchain; regenerating the prepared assets uses `npm run mesh:build` after installing Rust.

`npm test` covers catalogue/entry integrity, complete exterior metadata, reference provenance, model-bound material recipes, hybrid-system visibility, and the size, dimensions, parts and materials of all 18 car models, plus coordinate round-trips, measured elevation, missing-data handling, building sources and terrain manifest checks.

To refresh the public exterior metadata snapshot without downloading any mesh files:

```sh
node scripts/refresh-exterior-metadata.mjs
```

The car explorer opens on this project's own model in the chosen entry's colours; `view=hosted` opens the creator-hosted exterior, which keeps its own race number and livery and loads from its original host. The Aston interactive reference is the related Valkyrie LM customer variant, with an optional artist-hosted film of a 2026 LMH.

The pit lane is a separate OpenStreetMap snapshot, refreshed with `node scripts/fetch-circuit-pitlane.mjs`. Its six connected ways retain all original vertices and real main-track junctions. The approximately 1.20 km figure includes the full entry and exit approaches. See [pit-lane provenance](docs/PITLANE-DATA.md).

To reproduce the local public IGN geography snapshot and terrain tiles:

```sh
node scripts/fetch-circuit-context.mjs
```

This fetches the public sources recorded in the context and manifest. It requires network access and can take time; cached source responses are reused. After refreshing sources, regenerate the prepared driving-study geometry with `npm run mesh:build`. The full building layer is loaded by the map worker when Buildings is enabled; the driving study loads its prepared mesh only when opened. The MapLibre worker is bundled explicitly for both development and production.

## Sources and licensing

- [FIA WEC 2026 provisional entry list V2](https://www.fiawec.com/umbrella_media/2026-fia-wec-24-hours-of-le-mans-provisional-entry-list-v2-69faef62f3d33722462224.pdf)
- [Ferrari 499P](https://www.ferrari.com/en-US/magazine/articles/ferrari-499p-the-comeback)
- [Toyota TR010 Hybrid](https://toyota-racing.com/toyota-racing-wec/)
- [Oreca 07 media kit](https://www.oreca.com/wp-content/uploads/2017/04/ORECA07_MediaKit_EN.pdf)
- [ACO circuit guide](https://www.24h-lemans.com/fr/actualites/virage-apres-virage-on-vous-decrypte-le-circuit-des-24-heures-du-mans-60667)
- [track-atlas](https://github.com/tobi/track-atlas) and © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL.
- © [IGN Géoplateforme](https://geoservices.ign.fr): BD ORTHO, RGE ALTI, BD TOPO and Plan IGN, [Open Licence 2.0](https://github.com/etalab/licence-ouverte/blob/master/LO.md).

Original code is MIT. The OSM track outline and IGN geography retain their separate data licences: [attribution](docs/TRACK-ATTRIBUTION.md). Creator-hosted models retain their own rights and are embedded, not redistributed. Brand and vehicle names identify the subjects; this project is not affiliated with the ACO, FIA WEC, manufacturers or teams.
