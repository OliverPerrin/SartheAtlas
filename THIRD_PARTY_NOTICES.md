# Licenses and third-party notices

The [MIT license](LICENSE) applies to original Sarthe Atlas code and original
documentation. It does not replace the licenses or rights of third-party data,
models, images, fonts, dependencies or trademarks.

## Geographic data

- **OpenStreetMap contributors — ODbL 1.0:** circuit geometry and corner locations
  in `public/data/sarthe.geojson`, and the pit route in
  `public/data/circuit-pitlane.geojson`. The circuit snapshot comes through
  [track-atlas](https://github.com/tobi/track-atlas).
  [Attribution and data terms](docs/TRACK-ATTRIBUTION.md) ·
  [ODbL](https://opendatacommons.org/licenses/odbl/1-0/).
- **IGN — Open Licence 2.0:** locally prepared RGE ALTI elevation tiles,
  BD TOPO geography and derived building meshes. BD ORTHO and Plan IGN layers
  are requested from IGN services. Preserve dataset attribution and source dates.
  [Source manifests and precision](docs/CIRCUIT-DATA.md) ·
  [Open Licence 2.0](https://github.com/etalab/licence-ouverte/blob/master/LO.md).
- **Upstream corner metadata:** track-atlas credits Lovely Sim Racing and
  Racing Circuits. Its upstream reuse terms are not established by Sarthe
  Atlas's MIT license. See the explicit uncertainty in
  [the attribution record](docs/TRACK-ATTRIBUTION.md).

The source manifests, geometry, terrain tiles and prepared meshes are included
in `public/data/`; preparation scripts are in `scripts/` and `tools/`.

## Hosted models, previews and films

Sketchfab exteriors, their preview images and linked artist films remain on
their original hosts and retain their creators' rights. Embedding or linking
is not a grant to download, extract or redistribute source meshes or artwork.
Creator attribution, model IDs and variant caveats are maintained in
`src/data/references.ts`, `src/data/modelMetadata.ts`, the site's Sources page
and [the asset register](docs/ASSET-REGISTER.md). Some upstream provenance is
unverified; no blanket open-source asset license is claimed.

## Race photography

The photographs in `public/photos/` are resized and recompressed copies of
Wikimedia Commons files, with no other changes. Each keeps its author and
Creative Commons license (CC BY 2.0, CC BY 4.0, CC BY-SA 2.0 or CC BY-SA 4.0);
the MIT license does not apply to them. Captions, authors, licenses and source
pages are listed in `src/data/photos.ts`, beside each photo on the site and on
the Sources page. Files derived from CC BY-SA originals stay under the same
CC BY-SA license.

## Study renders

The stills in `public/studies/` are rendered from Sarthe Atlas's own car
models by `scripts/study-renders/render.mjs`. They are original
work under the project's terms, not images of the creator-hosted exterior
models. Each entry's colours are a study based on its team, not official
artwork.

## Home page scene and moon

The pictures in `public/hero/` are rendered from Sarthe Atlas's own car models and an
original scene (`tools/hero`), under this repository's MIT license. The lettering on the
bridge is set in Saira (SIL Open Font License).

`public/hero/moon.webp` and `moon-small.webp` are rendered from the colour and height maps
of the [CGI Moon Kit](https://science.nasa.gov/svs/cgi-moon-kit/) by **NASA's Scientific Visualization
Studio**, made from Lunar Reconnaissance Orbiter data. NASA material is generally not
under copyright in the United States; NASA does not endorse this project.
[NASA media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/).

## Fonts and software dependencies

Saira, Saira Condensed, Geist, Barlow Condensed and DM Sans are requested from Google Fonts. Their upstream
font distributions carry the SIL Open Font License; preserve the supplied
license if self-hosting them. JavaScript and Rust dependencies retain their own
licenses. `package-lock.json` and `tools/circuit-mesh/Cargo.lock` record versions;
consult each distribution's license when redistributing dependencies.

## Names and marks

Vehicle, manufacturer, team, championship and circuit names identify the
subjects. No trademark rights or endorsement are granted. Sarthe Atlas is not
affiliated with the ACO, FIA, FIA WEC, IMSA, manufacturers or teams.

## Car models

The meshes in `public/models` are authored by the scripts in `tools/blender`
and released under this repository's MIT licence. Blender (GPL) is the
authoring tool only; nothing from it is redistributed.

Proportions and the placing of details were judged by eye from screenshots of
the creator-hosted exteriors listed above and in `src/data/references.ts`, whose
creators are credited there, and from race photographs. Those exteriors carry
different licence labels, some of them non-commercial, editorial or unspecified;
see `src/data/modelMetadata.ts`. None of the screenshots is stored in the
repository, and no mesh or texture from a game, a model site or a manufacturer
is included.
