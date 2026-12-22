// The lap as the site drives it, for Blender: where each class of car is, how
// fast and how hard on the brakes, every four metres; and where the sun stands.
//
//   node tools/film/laps.mjs <laps.json>
import { readFileSync, writeFileSync } from "node:fs";
import { brakeAt, racingLine, speedModel } from "../../src/data/lapModel.ts";
import { sunBearing, sunHeight } from "../../src/data/sky.ts";
import { buildTrack } from "../../src/data/trackGeo.ts";

const read = (name) => JSON.parse(readFileSync(new URL(`../../public/data/${name}`, import.meta.url)));
const track = buildTrack(read("sarthe.geojson").features, read("circuit-context.json"));
const line = racingLine(track);
const round = (values, k) => Array.from(values, (v) => Math.round(v * k) / k);

const cars = {};
for (const cls of ["Hypercar", "LMP2", "LMGT3"]) {
  const model = speedModel(track, cls);
  cars[cls] = {
    speed: round(model.speeds, 1000),
    time: round(model.times, 10000),
    brake: round(Array.from(model.speeds, (_, i) => brakeAt(model, i / line.n)), 100),
  };
}
const out = {
  length: track.length,
  x: round(line.x, 1000),
  z: round(line.z, 1000),
  offset: round(line.offset, 1000),
  heading: round(line.heading, 100000),
  cars,
  corners: track.corners.map((c) => ({ name: c.name, number: c.number, fraction: c.fraction, x: c.x, z: c.z })),
  // By race hour, a value every tenth of an hour.
  sun: Array.from({ length: 241 }, (_, i) => [sunBearing(i / 10), sunHeight(i / 10)].map((v) => Math.round(v * 1000) / 1000)),
};
writeFileSync(process.argv[2], JSON.stringify(out));
