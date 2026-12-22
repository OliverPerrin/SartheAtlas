import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync, statSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { buildTrack, pointAt } from "../src/data/trackGeo.ts";
import { assemble, groundHeights, readColumns, roadHeight } from "../src/data/twin.ts";

const data = (name) => readFileSync(new URL(`../public/data/${name}`, import.meta.url));
const twin = JSON.parse(data("twin/twin.json"));
const unpack = (pack) => {
  const bytes = gunzipSync(data(`twin/${pack.file}`));
  return readColumns(pack, bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength));
};
const model = assemble(twin, {
  ground: unpack(twin.ground), road: unpack(twin.road), trees: unpack(twin.trees), buildings: unpack(twin.buildings),
});
const track = buildTrack(JSON.parse(data("sarthe.geojson")).features, JSON.parse(data("circuit-context.json")));

test("the packed circuit refuses a file of another length", () => {
  assert.throws(() => readColumns(twin.ground, new ArrayBuffer(twin.ground.bytes - 2)), /not/);
});

test("runs cover every tree and triangle once, and indices stay inside their tile", () => {
  const { tiles, tree_runs, building_runs, corner_runs } = model;
  const { trees, buildings } = model.data;
  assert.equal(tree_runs.length, tiles.columns * tiles.rows);
  for (const [runs, total] of [
    [tree_runs, trees.x.length],
    [building_runs, buildings.index.length],
    [corner_runs, buildings.place.length / 4],
  ]) {
    let next = 0;
    for (const { start, count } of runs) {
      if (count) assert.equal(start, next);
      next += count;
    }
    assert.equal(next, total);
  }
  building_runs.forEach(({ start, count }, tile) => {
    for (let i = start; i < start + count; i++)
      if (buildings.index[i] >= corner_runs[tile].count) assert.fail(`tile ${tile} points outside itself`);
  });
  assert.ok(trees.x.length > 50_000, "the scan found the woods along the Hunaudières");
});

test("the scanned road follows the mapped lap, at the height the altitude service gives", () => {
  const { place } = model.data.road;
  const n = twin.lap.parts * twin.lap.stations;
  let worst = 0;
  const off = [];
  for (let i = 0; i < n; i += 25) {
    const fraction = i / n;
    const at = pointAt(track, fraction);
    worst = Math.max(worst, Math.hypot(place[i * 4] - at.x, place[i * 4 + 1] - at.z));
    off.push(Math.abs(roadHeight(model, fraction) - (at.elevation - track.elevationBase)));
  }
  assert.ok(worst < 6, `the road strays ${worst.toFixed(1)} m from the outline`);
  off.sort((a, b) => a - b);
  // Two surveys of the same ground; bridges and cuttings may differ by metres.
  assert.ok(off[Math.floor(off.length / 2)] < 0.5);
  assert.ok(off[Math.floor(off.length * 0.95)] < 2);
  assert.equal(roadHeight(model, 1.25), roadHeight(model, 0.25));
});

test("the road never falls into what passes beneath it", () => {
  const n = twin.lap.parts * twin.lap.stations;
  const step = twin.lap.length / n;
  for (let i = 0; i < n; i++) {
    const [a, b, c] = [i, i + 1, i + 2].map((k) => roadHeight(model, k / n));
    assert.ok(Math.abs(b - a) / step < 0.12, `${Math.round(i * step)} m: ${(((b - a) / step) * 100).toFixed(0)} % steep`);
    // At 250 km/h a car would leave the ground over anything sharper.
    assert.ok(Math.abs(c - 2 * b + a) < 0.2, `${Math.round(i * step)} m: a step in the road`);
  }
});

test("ground heights unpack to a whole, plausible landscape", () => {
  const heights = groundHeights(model);
  const { tiles } = twin;
  assert.equal(heights.length, (tiles.columns * tiles.cells + 1) * (tiles.rows * tiles.cells + 1));
  const [low, high] = heights.reduce(([a, b], h) => [Math.min(a, h), Math.max(b, h)], [Infinity, -Infinity]);
  assert.ok(low > -30 && high < 80 && high - low > 30);
});

test("every picture the model asks for exists and stays small", () => {
  const pictures = [
    "ground", "around", "grain", "facades-colour", "facades-glow", "trees-far-colour", "trees-far-shape",
    ...["", "-small"].flatMap((size) => [`trees-side-colour${size}`, `trees-side-shape${size}`]),
    ...twin.tiles.sharp.map((t) => `ground-${t}`),
    ...Array.from({ length: twin.lap.parts }, (_, p) => `road-${p}`),
  ];
  for (const name of pictures) {
    const file = new URL(`../public/data/twin/${name}.avif`, import.meta.url);
    assert.ok(existsSync(file), name);
    assert.ok(statSync(file).size < 2_000_000, name);
  }
});
