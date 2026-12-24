// Use the viewer's own decoder and assembly coordinates, including the wheels.
import { readFileSync, writeFileSync } from "node:fs";
import { loadCarMesh } from "../../src/three/carGlb.ts";
import { Body } from "../../src/three/body.ts";
import { shapes } from "../../src/three/shapes.ts";

const [, , id, output] = process.argv;
globalThis.fetch = async (path) => new Response(readFileSync(path));
const skin = await loadCarMesh(`public/models/${id}.glb.gz`);
const cabin = await loadCarMesh(`public/models/${id}.cabin.glb.gz`);
if (!skin || !cabin) throw Error(`No model for ${id}`);
// The tub closes the underside behind a raised nose. Without it the air would
// pile up inside the hollow bodywork and press on the floor from the front.
const tub = Object.entries(cabin).filter(([name]) => name.startsWith("chassis/"));
const body = new Body(shapes[id].body);
const r = body.spec.wheelR;
const values = [body.frontX, body.rearX, r, body.wheelZ, body.spec.length];
for (const [name, geo] of [...Object.entries(skin), ...tub]) {
  const part = name.split("/")[0];
  const corner = part === "brakes" || part === "wheel";
  for (const x of corner ? [body.frontX, body.rearX] : [0]) {
    const p = geo.attributes.position;
    for (let t = 0; t < geo.index.count; t += 3) {
      values.push(part === "wheel" ? 4 : part === "wing" ? 3 : part === "floor" ? 2 : 1);
      for (let j = 0; j < 3; j++) {
        const i = geo.index.getX(t + j);
        values.push(p.getX(i) + x, p.getY(i) + (corner ? r : 0), p.getZ(i) + (corner ? body.wheelZ : 0));
      }
    }
  }
}
writeFileSync(output, new Float32Array(values));
