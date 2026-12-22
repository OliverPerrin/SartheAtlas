import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/examples/jsm/libs/meshopt_decoder.module.js";

/**
 * A modelled car: one geometry per "part/material", already in the car's frame
 * (x forward, y up, z right, origin on the ground under the centre). `wheel`
 * and `brakes` are one corner about its own axle. `body/shell` carries the
 * livery layout in its UVs. Every geometry has baked occlusion in `_ao`.
 * See tools/blender/README.md.
 */
export type CarMesh = Record<string, THREE.BufferGeometry>;

/** Points the labels lead to, by system and by the word they are found with. */
export type CarMarks = Record<string, Record<string, [number, number, number]>>;
const marks = new WeakMap<CarMesh, CarMarks>();
export const marksOf = (mesh: CarMesh | null | undefined) => (mesh ? marks.get(mesh) : undefined);

const pending = new Map<string, Promise<CarMesh | null>>();
const settled = new Map<string, CarMesh | null>();

/** Quantised attributes become plain floats so geometry can be transformed. */
function toFloat(attribute: THREE.BufferAttribute | THREE.InterleavedBufferAttribute) {
  const out = new Float32Array(attribute.count * attribute.itemSize);
  for (let i = 0; i < attribute.count; i++)
    for (let k = 0; k < attribute.itemSize; k++)
      out[i * attribute.itemSize + k] = attribute.getComponent(i, k);
  return new THREE.BufferAttribute(out, attribute.itemSize);
}

/** Materials whose pattern (weave, wire mesh) is laid on by box projection. */
const PROJECTED = new Set([
  "carbon",
  "mesh",
  "kevlar",
  "fabric",
  "belt",
  "foil",
  "goldfoil",
  "braid",
  "cast",
  "magnesium",
  "heads",
  "fins",
]);

function boxUv(geometry: THREE.BufferGeometry) {
  const p = geometry.getAttribute("position");
  const n = geometry.getAttribute("normal");
  const uv = new Float32Array(p.count * 2);
  for (let i = 0; i < p.count; i++) {
    const x = Math.abs(n.getX(i)),
      y = Math.abs(n.getY(i)),
      z = Math.abs(n.getZ(i));
    const flat = y >= x && y >= z;
    uv[i * 2] = !flat && x > z ? p.getZ(i) : p.getX(i);
    uv[i * 2 + 1] = flat ? p.getZ(i) : p.getY(i);
  }
  geometry.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
}

/** The files ship gzipped (hosts do not compress .glb); a server may already have undone that. */
async function fetchGlb(url: string) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  const data = await response.blob();
  const head = new Uint8Array(await data.slice(0, 2).arrayBuffer());
  if (head[0] !== 0x1f || head[1] !== 0x8b) return data.arrayBuffer();
  return new Response(data.stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
}

export function loadCarMesh(url: string): Promise<CarMesh | null> {
  let request = pending.get(url);
  if (!request) {
    const loader = new GLTFLoader();
    loader.setMeshoptDecoder(MeshoptDecoder);
    request = fetchGlb(url)
      .then((file) => loader.parseAsync(file, ""))
      .then((gltf) => {
        const parts: CarMesh = {};
        gltf.scene.updateMatrixWorld(true);
        for (const { node, name, extras } of nodesOf(gltf)) {
          const mesh = node as THREE.Mesh;
          if (!mesh.isMesh) continue;
          const geometry = mesh.geometry;
          for (const key of Object.keys(geometry.attributes))
            geometry.setAttribute(key, toFloat(geometry.attributes[key]));
          geometry.applyMatrix4(mesh.matrixWorld);
          const box = extras?.uv as number[] | undefined;
          const uv = geometry.getAttribute("uv");
          if (uv && box)
            for (let i = 0; i < uv.count; i++)
              uv.setXY(i, box[0] + uv.getX(i) * box[2], box[1] + uv.getY(i) * box[3]);
          if (!uv && PROJECTED.has(name.split("/").pop()!)) boxUv(geometry);
          if (!geometry.getAttribute("_ao"))
            geometry.setAttribute(
              "_ao",
              new THREE.BufferAttribute(new Float32Array(geometry.getAttribute("position").count).fill(1), 1),
            );
          parts[name] = geometry;
          (mesh.material as THREE.Material).dispose();
        }
        const noted = (gltf.parser.json as { scenes?: { extras?: { marks?: CarMarks } }[] }).scenes?.[0]?.extras?.marks;
        if (noted) marks.set(parts, noted);
        return Object.keys(parts).length ? parts : null;
      })
      .catch(() => null)
      .then((parts) => {
        settled.set(url, parts);
        return parts;
      });
    pending.set(url, request);
  }
  return request;
}

/** GLTFLoader strips "/" from node names, so read them from the file's JSON. */
function nodesOf(gltf: Awaited<ReturnType<GLTFLoader["loadAsync"]>>) {
  const json = gltf.parser.json as { nodes: { name: string; extras?: Record<string, unknown> }[] };
  const out: { node: THREE.Object3D; name: string; extras?: Record<string, unknown> }[] = [];
  gltf.scene.traverse((node) => {
    const at = gltf.parser.associations.get(node) as { nodes?: number } | undefined;
    if (at?.nodes === undefined) return;
    const source = json.nodes[at.nodes];
    out.push({ node, name: source.name, extras: source.extras });
  });
  return out;
}

/** A model file that did not arrive, as opposed to a browser without WebGL. */
export class ModelLoadError extends Error {}

/** Forgets files that failed to load, so the next read asks for them again. */
export function retryCarMeshes() {
  for (const [url, parts] of settled)
    if (!parts) {
      settled.delete(url);
      pending.delete(url);
    }
}

/**
 * For render: returns the mesh, or null when the file is missing or broken.
 * Suspends while loading.
 */
export function readCarMesh(url: string): CarMesh | null {
  if (settled.has(url)) return settled.get(url)!;
  throw loadCarMesh(url);
}

/** The materials one part of a model is made of. */
export function partOf(mesh: CarMesh, part: string) {
  const prefix = `${part}/`;
  return Object.entries(mesh)
    .filter(([name]) => name.startsWith(prefix))
    .map(([name, geometry]) => ({ material: name.slice(prefix.length), geometry }));
}
