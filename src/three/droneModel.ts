import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { finishFor } from "../data/carModels.ts";
import type { CarMesh } from "./carGlb.ts";
import { looks } from "./modelMaterials.ts";

/** Materials that light themselves, kept apart so they stay bright at night. */
const LAMPS = new Set(["lamp_front", "lamp_rear", "amber"]);

/**
 * A modelled car boiled down for the aerial view: the painted shell, one mesh
 * for everything else with its colours and baked shade in the vertices, and
 * one for the lamps. Three draw calls a car.
 */
export function droneModel(mesh: CarMesh, id: string, corners: { x: number; y: number; z: number }[]) {
  const shells: THREE.BufferGeometry[] = [];
  const solids: THREE.BufferGeometry[] = [];
  const lamps: THREE.BufferGeometry[] = [];
  const tints = finishFor(id);
  const colour = new THREE.Color();
  for (const [name, source] of Object.entries(mesh)) {
    const [part, material] = name.split("/");
    if (part === "brakes") continue;
    const plain = new THREE.BufferGeometry();
    plain.setAttribute("position", source.getAttribute("position"));
    plain.setAttribute("normal", source.getAttribute("normal"));
    plain.setIndex(source.getIndex());
    if (material === "shell") {
      plain.setAttribute("uv", source.getAttribute("uv"));
      shells.push(plain);
      continue;
    }
    if (looks[material]?.opacity !== undefined && material !== "glass") continue;
    colour.set(tints?.[material] ?? (material === "sidewall" || material === "carbon" || material === "mesh" ? "#17181b" : (looks[material]?.color ?? "#26282c")));
    const count = plain.getAttribute("position").count;
    const ao = source.getAttribute("_ao");
    const tone = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      const shade = LAMPS.has(material) ? 1 : 0.25 + 0.75 * ao.getX(i);
      tone[i * 3] = colour.r * shade;
      tone[i * 3 + 1] = colour.g * shade;
      tone[i * 3 + 2] = colour.b * shade;
    }
    plain.setAttribute("color", new THREE.BufferAttribute(tone, 3));
    const into = LAMPS.has(material) ? lamps : solids;
    if (part !== "wheel") {
      into.push(plain);
      continue;
    }
    for (const at of corners) {
      const wheel = plain.clone();
      if (at.z < 0) wheel.rotateY(Math.PI);
      wheel.translate(at.x, at.y, at.z);
      into.push(wheel);
    }
  }
  const join = (list: THREE.BufferGeometry[]) => (list.length ? mergeGeometries(list) : null);
  return { shell: join(shells), solid: join(solids), lamps: join(lamps) };
}
