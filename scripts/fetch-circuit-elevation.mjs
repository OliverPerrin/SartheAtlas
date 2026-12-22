#!/usr/bin/env node
// Heights of the ground along the lap, from IGN's public altitude service.
//
//   node scripts/fetch-circuit-elevation.mjs
//
// Writes public/data/circuit-context.json: the origin of the site's metres and
// the height profile. Nothing is estimated: a height the source does not have
// stays null. The circuit's ground, trees and buildings come from
// tools/circuit-twin.
import { createHash } from "node:crypto";
import { readFile, rename, writeFile } from "node:fs/promises";

const data = new URL("../public/data/", import.meta.url);
const SEGMENTS = 800;
const BATCH = 400;
const RESOURCE = "ign_rge_alti_wld";

const bytes = await readFile(new URL("sarthe.geojson", data));
const outline = JSON.parse(bytes).features.find((f) => f.properties.role === "outline").geometry.coordinates;
if (Math.hypot(outline[0][0] - outline.at(-1)[0], outline[0][1] - outline.at(-1)[1]) > 1e-8)
  throw new Error("The source circuit outline is not closed");
const origin = [0, 1].map((i) => outline.reduce((sum, p) => sum + p[i], 0) / outline.length);

/** The service answers 502 now and then. */
async function ask(url, options, tries = 5) {
  for (let i = 1; ; i++) {
    const response = await fetch(url, { ...options, signal: AbortSignal.timeout(60000) }).catch((error) => ({ ok: false, error }));
    if (response.ok) return response;
    if (i === tries) throw response.error ?? new Error(`HTTP ${response.status}: ${(await response.text()).slice(0, 240)}`);
    await new Promise((resolve) => setTimeout(resolve, 1000 * 2 ** i));
  }
}

/** Heights in the order asked. The service allows five requests a second. */
async function heights(points) {
  const all = [];
  for (let i = 0; i < points.length; i += BATCH) {
    const some = points.slice(i, i + BATCH);
    await new Promise((resolve) => setTimeout(resolve, 220));
    const response = await ask("https://data.geopf.fr/altimetrie/1.0/calcul/alti/rest/elevation.json", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({
        lon: some.map((p) => p[0]).join("|"),
        lat: some.map((p) => p[1]).join("|"),
        resource: RESOURCE, delimiter: "|", indent: "false", measures: "false", zonly: "false",
      }),
    });
    const { elevations } = await response.json();
    if (elevations?.length !== some.length) throw new Error("The altitude service did not answer every point");
    elevations.forEach(({ lon, lat, z }, j) => {
      if (Math.abs(lon - some[j][0]) > 1e-7 || Math.abs(lat - some[j][1]) > 1e-7)
        throw new Error("The altitude service answered in another order");
      all.push(Number.isFinite(z) && z > -500 && z < 9000 ? z : null);
    });
  }
  return all;
}

const metre = (Math.PI * 6371000) / 180;
const flat = outline.map(([lng, lat]) => [lng * metre * Math.cos((origin[1] * Math.PI) / 180), lat * metre]);
const along = [0];
for (let i = 1; i < flat.length; i++)
  along.push(along[i - 1] + Math.hypot(flat[i][0] - flat[i - 1][0], flat[i][1] - flat[i - 1][1]));
const length = along.at(-1);
let k = 0;
const spots = Array.from({ length: SEGMENTS + 1 }, (_, i) => {
  const distance = (length * i) / SEGMENTS;
  while (k < outline.length - 2 && along[k + 1] < distance) k++;
  const u = (distance - along[k]) / (along[k + 1] - along[k] || 1);
  return [0, 1].map((axis) => outline[k][axis] + (outline[k + 1][axis] - outline[k][axis]) * u);
});
const found = await heights([...outline, ...spots]);
const profile = found.slice(outline.length);
const known = profile.filter((z) => z !== null);

const file = new URL("circuit-context.json", data);
await writeFile(new URL(`${file}.tmp`), JSON.stringify({
  schemaVersion: 2,
  fetchedAt: new Date().toISOString(),
  origin,
  source: {
    organization: "Institut national de l'information géographique et forestière (IGN)",
    attribution: "© IGN — RGE ALTI; Licence Ouverte / Open Licence 2.0",
    license: "https://www.etalab.gouv.fr/licence-ouverte-open-licence/",
    elevationResource: `https://data.geopf.fr/altimetrie/resources/${RESOURCE}`,
    trackGeometry: {
      file: "/data/sarthe.geojson",
      sha256: createHash("sha256").update(bytes).digest("hex"),
      source: "OpenStreetMap via tobi/track-atlas",
      license: "ODbL-1.0",
    },
  },
  elevation: {
    source: "IGN RGE ALTI",
    resource: RESOURCE,
    units: "m",
    verticalDatum: "NGF-IGN69",
    verticalCrs: "EPSG:5720",
    horizontalCrs: "EPSG:4326",
    accuracy: "Variable suivant la source de mesure",
    limitation:
      "Bare-earth terrain model sampled along a mapped outline; not a surveyed pavement profile, road banking, kerb or bridge-deck model. Decimal precision is not measurement accuracy.",
    sampleSpacingMetres: length / SEGMENTS,
    outlineLengthMetres: length,
    trackSamples: found.slice(0, outline.length),
    samples: profile.map((elevation, i) => ({ fraction: i / SEGMENTS, elevation })),
    minimum: Math.min(...known),
    maximum: Math.max(...known),
    missingCount: profile.length - known.length,
    bridgeEvidence: "/data/circuit-bridge-evidence.json",
  },
}));
await rename(new URL(`${file}.tmp`), file);
console.log(`${found.length} heights, ${Math.min(...known)} to ${Math.max(...known)} m`);
