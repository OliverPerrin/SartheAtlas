#!/usr/bin/env node
// Downloads the laser scan and the aerial photograph of the circuit into
// tools/circuit-twin/cache (about 1 GB, never committed).
//
//   node tools/circuit-twin/fetch.mjs
//
// Source: IGN, LiDAR HD (heights above ground, surface, terrain) and BD ORTHO,
// Licence Ouverte 2.0, over the public WMS of data.geopf.fr.
import { existsSync, mkdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { buildTrack, unprojectXZ } from "../../src/data/trackGeo.ts";
import { lambert93 } from "./lambert.mjs";

const root = new URL("./cache/", import.meta.url);
mkdirSync(root, { recursive: true });
const read = (name) => JSON.parse(readFileSync(new URL(`../../public/data/${name}`, import.meta.url)));
const track = buildTrack(read("sarthe.geojson").features, read("circuit-context.json"));
// Metres east and south of the track's origin.
const [west, north, east, south] = [-1698, -2961, 2262, 3666];
const at = (x, z) => lambert93(...unprojectXZ(track, x, z));

const corners = [at(west, north), at(east, north), at(east, south), at(west, south)];
const TILE = 500;
const x0 = Math.floor(Math.min(...corners.map((c) => c[0])) / TILE) * TILE,
  x1 = Math.ceil(Math.max(...corners.map((c) => c[0])) / TILE) * TILE,
  y0 = Math.floor(Math.min(...corners.map((c) => c[1])) / TILE) * TILE,
  y1 = Math.ceil(Math.max(...corners.map((c) => c[1])) / TILE) * TILE;
const near = track.points.map(([x, z]) => at(x, z));
const distance = (x, y, size) =>
  Math.min(...near.map(([a, b]) => Math.hypot(Math.max(x - a, 0, a - x - size), Math.max(y - b, 0, b - y - size))));

const height = (what) => `IGNF_LIDAR-HD_${what}_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93`;
const jobs = [];
const job = (layer, name, x, y, size, pixels, format) => {
  const query = new URLSearchParams({
    SERVICE: "WMS", VERSION: "1.3.0", REQUEST: "GetMap", LAYERS: layer, STYLES: "", CRS: "EPSG:2154",
    BBOX: [x, y, x + size, y + size].join(), WIDTH: pixels, HEIGHT: pixels, FORMAT: format,
  });
  jobs.push({ name, url: `https://data.geopf.fr/wms-r/wms?${query}`, bytes: format.includes("bil") ? pixels * pixels * 4 : 0 });
};
for (let y = y0; y < y1; y += TILE)
  for (let x = x0; x < x1; x += TILE) {
    job(height("MNH"), `mnh-${x}-${y}.f32`, x, y, TILE, 1000, "image/x-bil;bits=32");
    job(height("MNS"), `mns-${x}-${y}.f32`, x, y, TILE, 1000, "image/x-bil;bits=32");
    job(height("MNT"), `mnt-${x}-${y}.f32`, x, y, TILE, 500, "image/x-bil;bits=32");
    job("HR.ORTHOIMAGERY.ORTHOPHOTOS", `photo-${x}-${y}.png`, x, y, TILE, 1000, "image/png");
  }
// The photograph again at 20 cm, only where the road runs.
for (let y = y0; y < y1; y += 200)
  for (let x = x0; x < x1; x += 200)
    if (distance(x, y, 200) < 60) job("HR.ORTHOIMAGERY.ORTHOPHOTOS", `close-${x}-${y}.png`, x, y, 200, 1000, "image/png");

// And once more, coarse, for the 24 km around, as far as anybody can see.
const WIDE = 24000;
job("HR.ORTHOIMAGERY.ORTHOPHOTOS", "around.png", (x0 + x1 - WIDE) / 2, (y0 + y1 - WIDE) / 2, WIDE, 2048, "image/png");

writeFileSync(new URL("index.json", root), JSON.stringify({ x0, y0, x1, y1, tile: TILE, close: 200 }));
let done = 0,
  bytes = 0;
const wanting = jobs.filter(({ name, bytes }) => {
  const file = new URL(name, root);
  return !existsSync(file) || (bytes ? statSync(file).size !== bytes : statSync(file).size < 2000);
});
console.log(`${jobs.length} tiles, ${wanting.length} to fetch`);
await Promise.all(
  Array.from({ length: 8 }, async () => {
    for (let next; (next = wanting.pop()); ) {
      for (let attempt = 1; ; attempt++) {
        try {
          const response = await fetch(next.url, { signal: AbortSignal.timeout(60000) });
          const body = Buffer.from(await response.arrayBuffer());
          if (!response.ok || (next.bytes && body.length !== next.bytes)) throw new Error(`${response.status} ${body.length} bytes`);
          writeFileSync(new URL(next.name, root), body);
          bytes += body.length;
          break;
        } catch (error) {
          if (attempt === 5) throw new Error(`${next.name}: ${error.message}`);
          await new Promise((resolve) => setTimeout(resolve, 1500 * attempt));
        }
      }
      if (++done % 50 === 0) console.log(`${done}, ${Math.round(bytes / 1e6)} MB`);
    }
  }),
);
console.log(`done: ${done} tiles, ${Math.round(bytes / 1e6)} MB`);

// Building footprints (BD TOPO) and mapped woods (BD Forêt), and the lap itself
// in the site's own metres.
async function features(type) {
  const all = [];
  const [a, b] = [unprojectXZ(track, west - 40, south + 40), unprojectXZ(track, east + 40, north - 40)];
  for (let start = 0; ; start += 5000) {
    const query = new URLSearchParams({
      SERVICE: "WFS", VERSION: "2.0.0", REQUEST: "GetFeature", TYPENAMES: type, OUTPUTFORMAT: "application/json",
      SRSNAME: "EPSG:4326", BBOX: [...a, ...b, "CRS:84"].join(), COUNT: 5000, STARTINDEX: start,
      ...(type.startsWith("BDTOPO") && { SORTBY: "cleabs" }),
    });
    const response = await fetch(`https://data.geopf.fr/wfs/ows?${query}`, { signal: AbortSignal.timeout(120000) });
    if (!response.ok) throw new Error(`${type}: ${response.status}`);
    const page = (await response.json()).features;
    all.push(...page);
    if (page.length < 5000) return all;
  }
}
const keep = (name, list, properties) =>
  writeFileSync(new URL(name, root), JSON.stringify({
    type: "FeatureCollection",
    features: list.map((f) => ({ type: "Feature", geometry: f.geometry, properties: properties(f.properties) })),
  }));
const buildings = (await features("BDTOPO_V3:batiment")).filter((f) => f.properties.etat_de_l_objet === "En service");
keep("buildings.geojson", buildings, (p) => ({ usage: p.usage_1, type: p.nature, height: p.hauteur }));
const woods = await features("LANDCOVER.FORESTINVENTORY.V2:formation_vegetale");
keep("woods.geojson", woods, (p) => ({ tfv: p.tfv }));
writeFileSync(new URL("track.json", root), JSON.stringify({
  origin: [track.origin.longitude, track.origin.latitude], points: track.points, cum: track.cum, length: track.length,
  base: track.elevationBase, box: [west, north, east, south],
}));
console.log(`${buildings.length} buildings, ${woods.length} woods`);
