// Writes src/data/circuitOutline.ts: a small drawing of the circuit for the
// menus, so they need neither the map nor its data.
//
//   node scripts/circuit-outline.mjs
import { readFileSync, writeFileSync } from "node:fs";
import { buildTrack } from "../src/data/trackGeo.ts";
import { sections } from "../src/data/track.ts";

const geo = JSON.parse(readFileSync(new URL("../public/data/sarthe.geojson", import.meta.url)));
const track = buildTrack(geo.features);
// Turned a quarter so the long straights lie across the drawing: north is left.
const turn = ([x, z]) => [z, -x];
const points = track.points.map(turn);
const xs = points.map((p) => p[0]),
  ys = points.map((p) => p[1]);
const width = 1000,
  pad = 24;
const k = (width - pad * 2) / (Math.max(...xs) - Math.min(...xs));
const height = Math.round((Math.max(...ys) - Math.min(...ys)) * k + pad * 2);
const place = ([x, y]) => [
  +((x - Math.min(...xs)) * k + pad).toFixed(1),
  +((y - Math.min(...ys)) * k + pad).toFixed(1),
];
/** Drops points that lie within `tolerance` of the line between their neighbours. */
function simplify(line, tolerance) {
  if (line.length < 3) return line;
  const [a, b] = [line[0], line.at(-1)];
  const length = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
  let far = 0,
    index = 0;
  line.forEach((p, i) => {
    const d = Math.abs((b[0] - a[0]) * (a[1] - p[1]) - (a[0] - p[0]) * (b[1] - a[1])) / length;
    if (d > far) [far, index] = [d, i];
  });
  return far > tolerance
    ? [...simplify(line.slice(0, index + 1), tolerance).slice(0, -1), ...simplify(line.slice(index), tolerance)]
    : [a, b];
}
const path = (line) => `M${line.map((p) => p.join(" ")).join("L")}`;
const parts = sections.map((s) => {
  const line = track.points
    .map((p, i) => [track.cum[i] / track.length, p])
    .filter(([f]) => f >= s.from - 0.002 && f <= s.to + 0.002)
    .map(([, p]) => place(turn(p)));
  if (s.to >= 1) line.push(place(points[0]));
  return { id: s.id, d: path(simplify(line, 0.6)) };
});
const seen = new Set();
const named = [1, 2, 6, 7, 8, 9, 10, 12, 14, 16, 17, 18];
const corners = track.corners
  .filter((c) => named.includes(c.number) && !seen.has(c.name) && seen.add(c.name))
  .map((c) => {
    const [x, y] = place(turn([c.x, c.z]));
    return { number: c.number, name: c.name, x, y };
  });
writeFileSync(
  new URL("../src/data/circuitOutline.ts", import.meta.url),
  `// Made by scripts/circuit-outline.mjs from the OpenStreetMap line of the circuit.
// North is to the left, so the long straights lie across the drawing.
export const outline = {
  width: ${width},
  height: ${height},
  parts: ${JSON.stringify(parts, null, 2).replace(/\n/g, "\n  ")},
  start: ${JSON.stringify(place(points[0]))},
  corners: [
${corners.map((c) => `    ${JSON.stringify(c)},`).join("\n")}
  ],
};
`,
);
console.log(height, corners.map((c) => `${c.number} ${c.name}`).join(", "));
