// Writes public/data/circuit-ground.json: the woods, hedges and roads round the
// circuit, cut to the area of the scale model and thinned to whole metres, so
// the page loads a few dozen kilobytes in place of two 4 MB source files.
//
//   node scripts/circuit-ground.mjs
//
// Source: circuit-landuse.geojson and circuit-roads.geojson (IGN BD TOPO).
import { readFileSync, writeFileSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { buildTrack, projectLngLat } from "../src/data/trackGeo.ts";

const read = (name) => JSON.parse(readFileSync(new URL(`../public/data/${name}`, import.meta.url)));
const track = buildTrack(read("sarthe.geojson").features, read("circuit-context.json"));
const MARGIN = 620;
const { minX, maxX, minZ, maxZ } = track.bounds;
const box = [minX - MARGIN, minZ - MARGIN, maxX + MARGIN, maxZ + MARGIN].map(Math.round);
const [west, north, east, south] = box;

function simplify(line, tolerance) {
  if (line.length < 3) return line;
  const a = line[0],
    b = line.at(-1);
  const long = Math.hypot(b[0] - a[0], b[1] - a[1]);
  let far = 0,
    index = 0;
  line.forEach((p, i) => {
    const d = long
      ? Math.abs((b[0] - a[0]) * (a[1] - p[1]) - (a[0] - p[0]) * (b[1] - a[1])) / long
      : Math.hypot(p[0] - a[0], p[1] - a[1]);
    if (d > far) [far, index] = [d, i];
  });
  return far > tolerance
    ? [...simplify(line.slice(0, index + 1), tolerance).slice(0, -1), ...simplify(line.slice(index), tolerance)]
    : [a, b];
}
const metres = (line) => line.map(([lng, lat]) => projectLngLat(track, lng, lat));
/** First point, then steps, all in whole metres. */
const pack = (line) => {
  const flat = [];
  let px = 0,
    pz = 0;
  for (const [x, z] of line) {
    const rx = Math.round(x),
      rz = Math.round(z);
    if (flat.length && rx === px && rz === pz) continue;
    flat.push(rx - px, rz - pz);
    [px, pz] = [rx, rz];
  }
  return flat;
};
const touches = (line) => line.some(([x, z]) => x > west && x < east && z > north && z < south);
const area = (ring) =>
  Math.abs(ring.reduce((sum, [x, z], i) => {
    const [nx, nz] = ring[(i + 1) % ring.length];
    return sum + x * nz - nx * z;
  }, 0)) / 2;

const kinds = {
  "Forêt fermée de conifères": "pine",
  "Forêt fermée de feuillus": "broad",
  "Forêt fermée mixte": "mixed",
  Bois: "mixed",
  Peupleraie: "broad",
  "Forêt ouverte": "broad",
  "Lande ligneuse": "heath",
  Haie: "hedge",
};
const woods = { pine: [], broad: [], mixed: [], heath: [], hedge: [] };
const hectares = {};
for (const feature of read("circuit-landuse.geojson").features) {
  const kind = kinds[feature.properties.nature];
  if (!kind) continue;
  for (const polygon of feature.geometry.coordinates) {
    const rings = polygon.map(metres);
    if (!touches(rings[0]) || area(rings[0]) < (kind === "hedge" ? 60 : 250)) continue;
    hectares[kind] = (hectares[kind] ?? 0) + area(rings[0]) / 1e4;
    woods[kind].push(
      rings
        .filter((ring, i) => i === 0 || area(ring) > 400)
        .map((ring) => pack(simplify(ring.slice(0, -1), kind === "hedge" ? 2.2 : 4)))
        .filter((ring) => ring.length > 5),
    );
  }
}
// Roads by how wide they are drawn, in metres; paths are left out.
const roads = {};
for (const feature of read("circuit-roads.geojson").features) {
  const { nature, width } = feature.properties;
  if (["Sentier", "Escalier", "Chemin"].includes(nature)) continue;
  const line = metres(feature.geometry.coordinates);
  if (!touches(line)) continue;
  const drawn = nature === "Route empierrée" ? 3 : Math.max(4, Math.min(16, Math.round((width || 5) / 2) * 2));
  (roads[drawn] ??= []).push(pack(simplify(line, 1.6)));
}
const out = {
  source: "IGN BD TOPO V3, zone_de_vegetation and troncon_de_route, Licence Ouverte 2.0",
  units: "metres east and south of the circuit origin, each point as a step from the last",
  origin: [track.origin.longitude, track.origin.latitude],
  box,
  woods,
  roads,
};
const text = JSON.stringify(out);
writeFileSync(new URL("../public/data/circuit-ground.json", import.meta.url), text);
console.log({ box, hectares, kB: Math.round(text.length / 1024), gzip: Math.round(gzipSync(text).length / 1024) });
