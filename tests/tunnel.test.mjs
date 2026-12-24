import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { test } from "node:test";
import { gunzipSync } from "node:zlib";
import { Ray, Vector3 } from "three";
import { cars } from "../src/data/cars.ts";
import { decodeAir, loadAir } from "../src/three/aeroField.ts";
import { Body } from "../src/three/body.ts";
import { loadCarMesh } from "../src/three/carGlb.ts";
import { shapes } from "../src/three/shapes.ts";

test("a single wind tunnel study ships for every car", () => {
  assert.deepEqual(readdirSync("public/air").sort(), cars.map(({ id }) => id + ".air.gz").sort());
});

test("broken tunnel downloads fail closed", () => {
  assert.throws(() => decodeAir(new ArrayBuffer(30)), /Invalid tunnel/);
  assert.throws(() => decodeAir(Uint8Array.of(65, 69, 82, 49, 1, 0, 0, 0, 0).buffer), /Invalid path/);
});

test("the tunnel reader accepts both static gzip and host decompression", async () => {
  const file = readFileSync("public/air/ferrari.air.gz");
  const original = globalThis.fetch;
  try {
    const controller = new AbortController();
    const read = (bytes) => {
      globalThis.fetch = async (path, options) => {
        assert.equal(path, "/air/ferrari.air.gz");
        assert.equal(options.signal, controller.signal);
        return new Response(bytes);
      };
      return loadAir("ferrari", controller.signal);
    };
    const a = await read(file);
    const b = await read(gunzipSync(file));
    assert.deepEqual(a.pressure, b.pressure);
    assert.deepEqual(a.lines, b.lines);
  } finally {
    globalThis.fetch = original;
  }
});

function checkPressure(pressure, edge) {
  const nose = [],
    roof = [],
    floor = [];
  pressure.forEach((value, i) => {
    const x = ((i % 110) - 54.5) * 0.05;
    const y = ((Math.floor(i / 110) % 32) + 0.5) * 0.05;
    const z = (Math.floor(i / 3520) + 0.5) * 0.05;
    if (x > 2 && y < 0.5 && z < 0.65) nose.push(value);
    if (Math.abs(x) < 0.55 && y > 1 && y < 1.4 && z < 0.3) roof.push(value);
    // The front edge of the floor itself takes the oncoming air.
    if (x > -1.5 && x < Math.min(1.5, edge - 0.5) && y < 0.04 && z < 0.5) floor.push(value);
  });
  const mean = (values) => values.reduce((a, b) => a + b, 0) / values.length;
  assert.ok(Math.max(...nose) > 152, "stagnation at the nose");
  assert.ok(mean(roof) < 128, "suction above the cabin");
  assert.ok(mean(floor) < 120, "suction beneath the floor");
}

// A spatial index over segments, independent of the solver's voxelisation.
// Intersect the exterior and chassis, including both copies of each axle.
function checkClearance(lines, mesh, body, id) {
  const cells = new Map();
  const cell = (v) => Math.floor(v * 10);
  function visit(a, b, c, fn) {
    for (let x = cell(Math.min(a.x, b.x, c.x)); x <= cell(Math.max(a.x, b.x, c.x)); x++)
      for (let y = cell(Math.min(a.y, b.y, c.y)); y <= cell(Math.max(a.y, b.y, c.y)); y++)
        for (let z = cell(Math.min(a.z, b.z, c.z)); z <= cell(Math.max(a.z, b.z, c.z)); z++)
          fn((x * 100 + y) * 100 + z);
  }
  for (const { points, kind } of lines) {
    for (let i = 3; i < points.length; i += 3) {
      const a = new Vector3().fromArray(points, i - 3);
      const b = new Vector3().fromArray(points, i);
      const ray = new Ray(a, b.clone().sub(a).normalize());
      const segment = { ray, length: a.distanceToSquared(b), kind };
      visit(a, b, b, (key) => {
        if (!cells.has(key)) cells.set(key, []);
        cells.get(key).push(segment);
      });
    }
  }
  const hit = new Vector3();
  const triangle = [new Vector3(), new Vector3(), new Vector3()];
  for (const [name, geometry] of Object.entries(mesh)) {
    const corner = /^(wheel|brakes)\//.test(name);
    for (const axle of corner ? [body.frontX, body.rearX] : [0]) {
      for (const side of corner ? [1, -1] : [1]) {
        for (let i = 0; i < geometry.index.count; i += 3) {
          for (let k = 0; k < 3; k++) {
            const v = triangle[k].fromBufferAttribute(
              geometry.attributes.position,
              geometry.index.getX(i + k),
            );
            if (corner) {
              v.x = axle + v.x * (name.startsWith("wheel") ? side : 1);
              v.y += body.spec.wheelR;
              v.z = side * (v.z + body.wheelZ);
            }
          }
          const [a, b, c] = triangle;
          visit(a, b, c, (key) => {
            const bucket = cells.get(key);
            if (!bucket) return;
            for (const { ray, length, kind } of bucket)
              if (ray.intersectTriangle(a, b, c, false, hit) && hit.distanceToSquared(ray.origin) <= length)
                assert.fail(`${id} ${kind} crosses ${name} at ${hit.toArray()}`);
          });
        }
      }
    }
  }
}

for (const { id } of cars)
  test(`${id} has symmetric smoke paths outside its skin and a pressure field`, async () => {
    const file = readFileSync(`public/air/${id}.air.gz`);
    assert.ok(file.length < 150000, `${file.length} bytes`);
    const raw = gunzipSync(file);
    const { lines, pressure } = decodeAir(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.length));
    assert.ok(lines.length > 80);
    const kinds = new Set(lines.map((l) => l.kind));
    for (const kind of ["over", "side", "under", "wing", "tip", "wheel", "inlet"])
      assert.ok(kinds.has(kind), kind);
    const body = new Body(shapes[id].body);
    const roof = body.x(shapes[id].cockpit.roof);
    assert.ok(
      lines.some(
        ({ points, speed, kind }) =>
          kind === "over" &&
          points[2] < 0.2 &&
          points[2] >= 0 &&
          points[1] < 0.9 &&
          speed.some((s, k) => Math.abs(points[3 * k] - roof) < 0.06 && points[3 * k + 1] > 0.9 && s > 1.05),
      ),
      "a low jet clears the roof and accelerates",
    );
    for (const [j, line] of lines.entries()) {
      const { points, speed, time } = line;
      assert.ok(points.every(Number.isFinite));
      assert.ok(speed.every((v) => v >= 0.05 && v <= 2.55));
      for (let i = 0; i < speed.length; i++) {
        assert.ok(points[3 * i + 1] > 0);
        if (i) assert.ok(time[i] > time[i - 1]);
        if (points[2] <= 0) continue;
        const other = lines[j + 1];
        assert.equal(other.speed[i], speed[i]);
        assert.equal(other.points[3 * i], points[3 * i]);
        assert.equal(other.points[3 * i + 1], points[3 * i + 1]);
        assert.equal(other.points[3 * i + 2], -points[3 * i + 2]);
      }
    }
    const original = globalThis.fetch;
    try {
      globalThis.fetch = async (path) => new Response(readFileSync(path));
      const mesh = await loadCarMesh(`public/models/${id}.glb.gz`);
      const cabin = await loadCarMesh(`public/models/${id}.cabin.glb.gz`);
      const chassis = Object.entries(cabin).filter(([name]) => name.startsWith("chassis/"));
      assert.ok(chassis.length, "the tub is included in the clearance check");
      let edge = -Infinity;
      for (const [name, { attributes }] of Object.entries(mesh)) {
        const p = attributes.position;
        if (name.startsWith("floor/"))
          for (let i = 0; i < p.count; i++)
            if (p.getY(i) < 0.08 && Math.abs(p.getZ(i)) < 0.3) edge = Math.max(edge, p.getX(i));
      }
      checkPressure(pressure, edge);
      checkClearance(lines, { ...mesh, ...Object.fromEntries(chassis) }, body, id);
    } finally {
      globalThis.fetch = original;
    }
  });
