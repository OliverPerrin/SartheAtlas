import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { Vector3 } from "three";
import { loadCarMesh } from "../src/three/carGlb.ts";
import { cars } from "../src/data/cars.ts";
import { Body } from "../src/three/body.ts";
import { shapes } from "../src/three/shapes.ts";
import { cockpitLayout } from "../src/three/cockpitLayout.ts";
import { calloutAnchors } from "../src/three/calloutAnchors.ts";
import { looks } from "../src/three/modelMaterials.ts";

function readGlb(path) {
  const zipped = readFileSync(path);
  const data = gunzipSync(zipped);
  assert.equal(data.readUInt32LE(0), 0x46546c67, `${path}: glTF magic`);
  assert.equal(data.readUInt32LE(8), data.byteLength, `${path}: declared length`);
  const jsonLength = data.readUInt32LE(12);
  const json = JSON.parse(data.subarray(20, 20 + jsonLength).toString());
  return { json, kb: zipped.byteLength / 1024 };
}

/** World-space bounds of every mesh whose name passes, from the quantised accessors. */
function bounds(json, pass) {
  const min = [Infinity, Infinity, Infinity];
  const max = [-Infinity, -Infinity, -Infinity];
  for (const node of json.nodes) {
    if (!pass(node.name)) continue;
    const position = json.accessors[json.meshes[node.mesh].primitives[0].attributes.POSITION];
    for (const k of [0, 1, 2]) {
      const at = (q) => node.translation[k] + (q / 32767) * node.scale[k];
      min[k] = Math.min(min[k], at(position.min[k]));
      max[k] = Math.max(max[k], at(position.max[k]));
    }
  }
  return { min, max };
}

const parts = (json) => new Set(json.nodes.map((node) => node.name.split("/")[0]));

/** Largest acceptable download for each file, in KB. */
const budget = { "": 480, ".lod": 160, ".cabin": 280, ".inside": 1080 };

const files = (id) =>
  Object.fromEntries(
    Object.keys(budget).map((suffix) => {
      const path = `public/models/${id}${suffix}.glb.gz`;
      assert.ok(existsSync(path), `${path} exists; run npm run models:build`);
      return [suffix, { path, ...readGlb(path) }];
    }),
  );

test("every modelled car ships its four files within budget", () => {
  for (const { id } of cars) {
    assert.ok(cars.some((car) => car.id === id), `${id} is a catalogue car`);
    for (const [suffix, { path, json, kb }] of Object.entries(files(id))) {
      assert.deepEqual([...json.extensionsRequired].sort(), ["EXT_meshopt_compression", "KHR_mesh_quantization"]);
      assert.ok(kb < budget[suffix], `${path}: ${Math.round(kb)} KB`);
      for (const node of json.nodes) {
        const [part, material, ...rest] = node.name.split("/");
        assert.ok(part && material && rest.length === 0, `${path}: ${node.name} is part/material`);
        assert.ok(material === "shell" || looks[material], `${path}: ${material} has a finish in modelMaterials`);
      }
    }
  }
  const shipped = readdirSync("public/models").filter((f) => f.endsWith(".glb.gz")).map((f) => f.split(".")[0]);
  assert.deepEqual([...new Set(shipped)].sort(), cars.map((car) => car.id).sort(), "no orphaned or missing models");
});

test("modelled exteriors match the dimensional skeleton", () => {
  for (const { id } of cars) {
    const { length, width, wheelR } = new Body(shapes[id].body).spec;
    for (const suffix of ["", ".lod"]) {
      const { path, json } = files(id)[suffix];
      const names = json.nodes.map((node) => node.name);
      for (const name of ["body/shell", "body/glass", "lights/lamp_front", "lights/lamp_rear", "wheel/tyre", "wheel/rim", "brakes/caliper"])
        assert.ok(names.includes(name), `${path}: ${name}`);
      const shell = json.meshes[json.nodes.find((n) => n.name === "body/shell").mesh].primitives[0];
      assert.ok(shell.attributes.TEXCOORD_0 !== undefined, `${path}: the shell carries the livery layout`);
      // x forward, y up, z right; the origin is on the ground under the centre.
      const all = bounds(json, (n) => /^(body|wing|floor|lights)\//.test(n));
      // A wing, and lamps on its endplates, may stand behind the tail; the rest
      // keeps to the length.
      const hull = bounds(json, (n) => /^(body|floor)\//.test(n));
      const near = (a, b, tolerance, what) =>
        assert.ok(Math.abs(a - b) <= tolerance, `${path}: ${what} ${a.toFixed(3)} vs ${b.toFixed(3)}`);
      near(hull.max[0] - hull.min[0], length, 0.13, "length");
      near(hull.max[0] + hull.min[0], 0, 0.2, "centred along its length");
      near(all.max[2] + all.min[2], 0, 0.02, "symmetric");
      const skin = bounds(json, (n) => n === "body/shell");
      const across = skin.max[2] - skin.min[2];
      // Painted mirrors may stand up to 20 cm out on either side.
      assert.ok(across > width - 0.06 && across < width + 0.42, `${path}: width ${across.toFixed(3)} vs ${width}`);
      assert.ok(all.min[1] > 0.02 && all.min[1] < 0.12, `${path}: lowest point ${all.min[1].toFixed(3)}`);
      assert.ok(all.max[1] > wheelR * 2 + 0.3 && all.max[1] < 1.5, `${path}: overall height ${all.max[1].toFixed(3)}`);
    }
  }
});

test("modelled internals carry every assembly, sit inside the car and name their parts", () => {
  for (const car of cars) {
    const { id } = car;
    const { length, width } = new Body(shapes[id].body).spec;
    const { ".cabin": cabin, ".inside": inside } = files(id);
    assert.deepEqual([...parts(cabin.json)].sort(), ["chassis", "cockpit", "cockpit.wheel"]);
    const has = parts(inside.json);
    for (const part of ["engine", "engine.core", "engine.cut", "engine.cover1", "engine.intake", "engine.sump", "gearbox", "gearbox.core", "gearbox.cut", "suspension.front", "suspension.rear", "cooling", "fuel"])
      assert.ok(has.has(part), `${inside.path}: ${part}`);
    assert.equal(has.has("engine.cover2"), car.engine.config !== "I", `${inside.path}: one cam cover a bank`);
    assert.equal(has.has("hybrid"), Boolean(car.hybrid), `${inside.path}: hybrid system`);
    for (const { path, json } of [cabin, inside]) {
      const box = bounds(json, () => true);
      assert.ok(box.max[0] < length / 2 && box.min[0] > -length / 2, `${path}: within the car's length`);
      assert.ok(box.max[2] <= width / 2 + 0.01 && box.min[2] >= -width / 2 - 0.01, `${path}: within the car's width`);
      assert.ok(box.min[1] > 0, `${path}: above the road`);
      const marks = json.scenes[0].extras?.marks ?? {};
      for (const [system, points] of Object.entries(marks))
        for (const [word, p] of Object.entries(points)) {
          assert.equal(p.length, 3, `${path}: ${system} ${word}`);
          assert.ok(p.every((v, k) => v >= box.min[k] - 0.02 && v <= box.max[k] + 0.02), `${path}: ${system} "${word}" is on the model`);
        }
      assert.ok(Object.keys(marks).length > 1, `${path}: callout points`);
    }
  }
});

test("prototype cabins fit the inspection layout and carry only the wheel and rear screens", () => {
  for (const car of cars.filter((c) => c.category !== "LMGT3")) {
    const { id } = car;
    const shape = shapes[id];
    const body = new Body(shape.body);
    const layout = cockpitLayout(car, body, shape);
    const { json, kb } = readGlb(`public/models/${id}.cabin.glb.gz`);
    assert.ok(kb < 235, `${id}: ${kb.toFixed(1)} KB cabin`);
    const box = bounds(json, (name) => name.startsWith("cockpit/"));
    for (const k of [0, 1, 2]) {
      assert.ok(box.min[k] >= layout.bounds.min[k], `${id}: cockpit minimum on axis ${k}`);
      assert.ok(box.max[k] <= layout.bounds.max[k], `${id}: cockpit maximum on axis ${k}`);
    }
    // One lit face on the wheel, which turns, and one for the rear camera.
    for (const name of ["cockpit.wheel/screen", "cockpit/screen"]) {
      const screen = json.nodes.find((n) => n.name === name);
      const { attributes, indices } = json.meshes[screen.mesh].primitives[0];
      assert.equal(json.accessors[indices].count, 6, `${id}: ${name} is one quad`);
      assert.equal(json.accessors[attributes.TEXCOORD_0].count, 4);
    }
    const marks = json.scenes[0].extras.marks.cockpit;
    for (const { at, match } of calloutAnchors(car, body, shape, "cockpit")) {
      const point = marks[match[0]];
      assert.ok(point && Math.hypot(...point.map((v, i) => v - at[i])) < 0.015,
        `${id}: ${match[0]} callout within 15 mm of the model anchor`);
    }
  }
});

test("every steering wheel is a part of its own and turns about its column", () => {
  for (const { id } of cars) {
    const { json } = readGlb(`public/models/${id}.cabin.glb.gz`);
    const { hub, axis } = json.scenes[0].extras.marks.steering;
    const box = bounds(json, (name) => name.startsWith("cockpit.wheel/"));
    // The hub lies in the middle of the wheel, and the column runs forward and down.
    for (const k of [0, 1, 2]) assert.ok(hub[k] > box.min[k] && hub[k] < box.max[k], `${id}: hub on axis ${k}`);
    assert.ok(Math.abs((box.min[2] + box.max[2]) / 2 - hub[2]) < 0.02, `${id}: the wheel is centred on its column`);
    assert.ok(axis[0] > hub[0] + 0.8 && axis[1] < hub[1], `${id}: the column's direction`);
  }
});

test("prototype screens map the two atlas regions without stretching", async () => {
  for (const { id, category } of cars) {
    if (category === "LMGT3") continue;
    const file = readFileSync(`public/models/${id}.cabin.glb.gz`);
    const url = URL.createObjectURL(new Blob([file]));
    try {
      const cabin = await loadCarMesh(url);
      for (const [part, left, right] of [["cockpit.wheel", 0, 512], ["cockpit", 512, 1792]]) {
        const { position, uv } = cabin[`${part}/screen`].attributes;
        // Sort by UV because meshopt can reorder each quad's four corners.
        const face = Array.from({ length: position.count }, (_, i) => ({
          p: new Vector3().fromBufferAttribute(position, i),
          u: uv.getX(i),
          v: uv.getY(i),
        }));
        assert.equal(face.length, 4, id);
        const [a, b, c, d] = face.sort((l, r) => l.v - r.v || l.u - r.u);
        assert.deepEqual(face.map(({ u }) => Math.round(u * 1792)), [left, right, left, right]);
        assert.deepEqual(face.map(({ v }) => v), [0, 0, 1, 1]);
        assert.ok(a.p.z < b.p.z && d.p.y > b.p.y, `${id}: faces the driver upright`);
        const ratio = a.p.distanceTo(b.p) / a.p.distanceTo(c.p);
        assert.ok(Math.abs(ratio - (right - left) / 320) < 0.002, `${id}: screen aspect`);
      }
    } finally {
      URL.revokeObjectURL(url);
    }
  }
});
