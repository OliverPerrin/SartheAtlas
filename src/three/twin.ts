import * as THREE from "three";
import { groundHeights, twinUrl } from "../data/twin.ts";
import type { TwinData } from "../data/twin.ts";
import { asphalt, facades, grain, grassVertex, photo, rails, treeCover, treeVertex } from "./twinShaders.ts";

/** Height, half width and frame size of each tree in the sheets, in metres. From tools/scenery/impostors.py. */
const TREES: [number, number, number][] = [
  [14.81, 6.15, 15.26], [17.77, 5.65, 18.31], [10.58, 4.69, 10.89], [20.32, 4.46, 20.93],
  [14.79, 4.08, 15.24], [18.87, 3.56, 19.44], [4.59, 2.24, 4.73], [3.13, 2.1, 4.33],
];
const FAR = 1e9;
/** Half the side of around.avif, in metres: AROUND in tools/circuit-twin. */
const AROUND = 11000;

type Uniforms = Record<string, { value: unknown }>;
type Options = {
  /** For phones: fewer trees and smaller pictures. */
  light: boolean;
  anisotropy?: number;
  /** Called when something new has arrived and the picture should be drawn again. */
  onChange: () => void;
  /** Where to find a finer photograph of a rectangle (west, north, east, south, in metres), for looking closely from above. */
  finer?: (box: [number, number, number, number], pixels: number) => string;
};

/** Lets a built-in material keep its lighting while its colour and shape are ours. */
function patch(
  material: THREE.Material,
  key: string,
  uniforms: Uniforms,
  vertex: [string, string][],
  fragment: [string, string][],
) {
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    for (const [at, code] of vertex) shader.vertexShader = shader.vertexShader.replace(`#include <${at}>`, code);
    for (const [at, code] of fragment) shader.fragmentShader = shader.fragmentShader.replace(`#include <${at}>`, code);
  };
  material.customProgramCacheKey = () => key;
  return material;
}

/** A picture as a texture, decoded off the main thread. */
async function picture(name: string, data = false, anisotropy = 4) {
  const response = await fetch(name.startsWith("https:") ? name : twinUrl(`${name}.avif`));
  if (!response.ok) throw new Error(`${name}: ${response.status}`);
  const bitmap = await createImageBitmap(await response.blob(), {
    premultiplyAlpha: "none",
    colorSpaceConversion: data ? "none" : "default",
  });
  const texture = new THREE.Texture(bitmap as unknown as HTMLImageElement);
  texture.colorSpace = data ? THREE.NoColorSpace : THREE.SRGBColorSpace;
  texture.flipY = false;
  texture.generateMipmaps = true;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.anisotropy = anisotropy;
  texture.needsUpdate = true;
  texture.addEventListener("dispose", () => bitmap.close());
  return texture;
}

/** The wall sheets cut into layers, with what glows after dark as their alpha. */
async function wallLayers() {
  const [colour, glow] = await Promise.all(
    ["facades-colour", "facades-glow"].map(async (name) => createImageBitmap(await (await fetch(twinUrl(`${name}.avif`))).blob())),
  );
  const size = 256,
    across = colour.width / size,
    layers = across * (colour.height / size);
  const read = (image: ImageBitmap) => {
    const canvas = new OffscreenCanvas(image.width, image.height);
    const context = canvas.getContext("2d", { willReadFrequently: true })!;
    context.drawImage(image, 0, 0);
    image.close();
    return new Uint32Array(context.getImageData(0, 0, canvas.width, canvas.height).data.buffer);
  };
  const a = read(colour),
    b = read(glow),
    out = new Uint32Array(size * size * layers);
  for (let layer = 0; layer < layers; layer++)
    for (let row = 0; row < size; row++) {
      const from = (Math.floor(layer / across) * size + row) * across * size + (layer % across) * size;
      const to = (layer * size + row) * size;
      for (let i = 0; i < size; i++) out[to + i] = (a[from + i] & 0xffffff) | ((b[from + i] & 0xff) << 24);
    }
  const texture = new THREE.DataArrayTexture(new Uint8Array(out.buffer), size, size, layers);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.wrapS = texture.wrapT = THREE.ClampToEdgeWrapping;
  texture.magFilter = THREE.LinearFilter;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.generateMipmaps = true;
  texture.anisotropy = 4;
  texture.needsUpdate = true;
  return texture;
}

function grey(r: number, g: number, b: number, space: THREE.ColorSpace = THREE.SRGBColorSpace) {
  const t = new THREE.DataTexture(new Uint8Array([r, g, b, 255]), 1, 1);
  t.colorSpace = space;
  t.needsUpdate = true;
  return t;
}

/** Triangles over a square of `cells`, every `stride`th line, with a skirt to hide seams. */
function groundIndex(cells: number, stride: number) {
  const side = cells + 1,
    skirt = side * side,
    index: number[] = [];
  for (let r = 0; r < cells; r += stride)
    for (let c = 0; c < cells; c += stride) {
      const i = r * side + c,
        right = i + stride,
        down = i + stride * side;
      index.push(i, down, right, right, down, down + stride);
    }
  for (let k = 0; k < cells; k += stride)
    for (const [edge, from, step] of [[0, 0, 1], [1, side - 1, side], [2, cells * side, 1], [3, 0, side]]) {
      const a = from + k * step,
        b = from + (k + stride) * step,
        c = skirt + edge * side + k,
        d = c + stride;
      if (edge === 0 || edge === 1) index.push(a, b, c, b, d, c);
      else index.push(a, c, b, b, c, d);
    }
  return new THREE.BufferAttribute(new Uint16Array(index), 1);
}

export function createTwin(twin: TwinData, { light, anisotropy = 8, onChange, finer }: Options) {
  const { tiles, lap, data } = twin;
  const heights = groundHeights(twin);
  const across = tiles.columns * tiles.cells + 1,
    down = tiles.rows * tiles.cells + 1,
    dx = tiles.width / tiles.cells,
    dz = tiles.depth / tiles.cells;
  const count = tiles.columns * tiles.rows;
  const corner = (t: number): [number, number] => [
    tiles.west + (t % tiles.columns) * tiles.width,
    tiles.north + Math.floor(t / tiles.columns) * tiles.depth,
  ];
  let alive = true;
  const rubbish: { dispose(): void }[] = [];
  const keep = <T extends { dispose(): void }>(thing: T) => (rubbish.push(thing), thing);

  const shared: Uniforms = {
    uAll: { value: keep(grey(116, 120, 84)) },
    uAllBox: { value: new THREE.Vector4(tiles.west, tiles.north, tiles.width * tiles.columns, tiles.depth * tiles.rows) },
    uGrain: { value: keep(grey(128, 128, 128, THREE.NoColorSpace)) },
    uGrainOn: { value: 0 },
    uDark: { value: 0 },
    uSkyLight: { value: new THREE.Color() },
    uWalls: { value: null },
    uFlat: { value: 0 },
    uHeights: { value: null },
  };
  const blank = keep(grey(128, 128, 128));

  const heightAt = (x: number, z: number) => {
    const c = Math.min(Math.max((x - tiles.west) / dx, 0), across - 1.001),
      r = Math.min(Math.max((z - tiles.north) / dz, 0), down - 1.001);
    const ci = Math.floor(c),
      ri = Math.floor(r),
      u = c - ci,
      v = r - ri,
      k = ri * across + ci;
    return (
      (heights[k] * (1 - u) + heights[k + 1] * u) * (1 - v) +
      (heights[k + across] * (1 - u) + heights[k + across + 1] * u) * v
    );
  };

  // ── Ground ────────────────────────────────────────────────────────────────
  const strides = [1, 2, 4].map((s) => groundIndex(tiles.cells, s));
  const side = tiles.cells + 1;
  type Tile = {
    index: number;
    middle: THREE.Vector3;
    sharp: { on: { value: number }; map: { value: THREE.Texture } };
    state: "none" | "loading" | "ready";
    /** Pixels across of the finer photograph in use, or on its way. */
    fine: number;
    ground: THREE.Mesh<THREE.BufferGeometry, THREE.Material>;
    buildings: THREE.Mesh | null;
    trees: THREE.Mesh<THREE.InstancedBufferGeometry> | null;
    treeCount: number;
  };
  const ground = new THREE.Group(),
    buildings = new THREE.Group(),
    trees = new THREE.Group(),
    road = new THREE.Group(),
    railings = new THREE.Group();
  const seen: [string, string][] = [
    ["common", "#include <common>\nvarying vec3 vSpot;"],
    ["begin_vertex", "#include <begin_vertex>\nvSpot = (modelMatrix * vec4(transformed, 1.0)).xyz;"],
  ];
  const list: Tile[] = Array.from({ length: count }, (_, index) => {
    const [x, z] = corner(index);
    const c0 = (index % tiles.columns) * tiles.cells,
      r0 = Math.floor(index / tiles.columns) * tiles.cells;
    const total = side * side + side * 4;
    const position = new Float32Array(total * 3),
      normal = new Int8Array(total * 4);
    let low = Infinity,
      high = -Infinity;
    const put = (i: number, c: number, r: number, sink: number) => {
      const k = (r0 + r) * across + c0 + c;
      const h = heights[k];
      low = Math.min(low, h - sink);
      high = Math.max(high, h);
      position.set([x + c * dx, h - sink, z + r * dz], i * 3);
      const gx = (heights[k + (c0 + c < across - 1 ? 1 : 0)] - heights[k - (c0 + c > 0 ? 1 : 0)]) / (2 * dx),
        gz = (heights[k + (r0 + r < down - 1 ? across : 0)] - heights[k - (r0 + r > 0 ? across : 0)]) / (2 * dz);
      const l = 127 / Math.hypot(gx, 1, gz);
      normal.set([-gx * l, l, -gz * l, 0], i * 4);
    };
    for (let r = 0; r < side; r++) for (let c = 0; c < side; c++) put(r * side + c, c, r, 0);
    for (let k = 0; k < side; k++) {
      put(side * side + k, k, 0, 9);
      put(side * side + side + k, tiles.cells, k, 9);
      put(side * side + side * 2 + k, k, tiles.cells, 9);
      put(side * side + side * 3 + k, 0, k, 9);
    }
    const geometry = keep(new THREE.BufferGeometry());
    geometry.setAttribute("position", new THREE.BufferAttribute(position, 3));
    geometry.setAttribute("normal", new THREE.BufferAttribute(normal, 4, true));
    geometry.setIndex(strides[2]);
    const middle = new THREE.Vector3(x + tiles.width / 2, (low + high) / 2, z + tiles.depth / 2);
    geometry.boundingSphere = new THREE.Sphere(middle.clone(), Math.hypot(tiles.width, tiles.depth, high - low) / 2);
    const sharp = { on: { value: 0 }, map: { value: blank as THREE.Texture } };
    const own = {
      ...shared,
      uSharp: sharp.map,
      uSharpOn: sharp.on,
      uSharpBox: { value: new THREE.Vector4(x, z, tiles.width, tiles.depth) },
    };
    const col = index % tiles.columns,
      row = Math.floor(index / tiles.columns);
    // Inside a map the outermost ground fades into the map's own photograph.
    const rim = !!finer && (!col || !row || col === tiles.columns - 1 || row === tiles.rows - 1);
    const soil = patch(keep(new THREE.MeshLambertMaterial({ transparent: rim })), rim ? "twin-rim" : "twin-ground", own, seen, [
      ["common", `#include <common>\nvarying vec3 vSpot;${photo}${grain}`],
      [
        "map_fragment",
        `diffuseColor.rgb = withGrain(photograph(vSpot.xz), vSpot.xz, distance(cameraPosition, vSpot));${
          rim
            ? `vec2 inside = min(vSpot.xz - uAllBox.xy, uAllBox.xy + uAllBox.zw - vSpot.xz);
        diffuseColor.a = smoothstep(10.0, 300.0, min(inside.x, inside.y));`
            : ""
        }`,
      ],
    ]);
    const mesh = new THREE.Mesh(geometry, soil);
    mesh.receiveShadow = true;
    ground.add(mesh);
    return { index, middle, sharp, state: "none", fine: 0, ground: mesh, buildings: null, trees: null, treeCount: 0 };
  });

  // ── The country beyond ────────────────────────────────────────────────────
  /** From the edge of the ground to the horizon, for an eye near the road. */
  const country = new THREE.Group();
  const land = keep(new THREE.MeshLambertMaterial({ color: 0x5c6244 }));
  {
    const rim: number[] = [];
    for (let c = 0; c < across - 1; c += 4) rim.push(c);
    for (let r = 0; r < down - 1; r += 4) rim.push(r * across + across - 1);
    for (let c = across - 1; c > 0; c -= 4) rim.push((down - 1) * across + c);
    for (let r = down - 1; r > 0; r -= 4) rim.push(r * across);
    const middle = [tiles.west + (tiles.width * tiles.columns) / 2, tiles.north + (tiles.depth * tiles.rows) / 2];
    const level = rim.reduce((sum, k) => sum + heights[k], 0) / rim.length;
    const steps = [0, 0.012, 0.05, 0.14, 0.4, 1];
    const position: number[] = [],
      uv: number[] = [],
      index: number[] = [];
    rim.forEach((k, i) => {
      const x = tiles.west + (k % across) * dx - middle[0],
        z = tiles.north + Math.floor(k / across) * dz - middle[1];
      const out = AROUND / Math.max(Math.abs(x), Math.abs(z));
      steps.forEach((t, s) => {
        const px = x * (1 + (out - 1) * t),
          pz = z * (1 + (out - 1) * t);
        position.push(px + middle[0], heights[k] + (level - heights[k]) * Math.min(1, t * 6), pz + middle[1]);
        uv.push((px / AROUND + 1) / 2, (pz / AROUND + 1) / 2);
        if (s === steps.length - 1) return;
        const a = i * steps.length + s,
          b = ((i + 1) % rim.length) * steps.length + s;
        index.push(a, b, a + 1, b, b + 1, a + 1);
      });
    });
    const geometry = keep(new THREE.BufferGeometry());
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(position, 3));
    geometry.setAttribute("normal", new THREE.Float32BufferAttribute(position.map((_, i) => (i % 3 === 1 ? 1 : 0)), 3));
    geometry.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
    geometry.setIndex(index);
    land.side = THREE.DoubleSide;
    const mesh = new THREE.Mesh(geometry, land);
    mesh.frustumCulled = false;
    country.add(mesh);
    country.visible = false;
  }

  // ── Buildings ─────────────────────────────────────────────────────────────
  {
    const { place, normal, uv, index } = data.buildings;
    list.forEach((tile) => {
      const faces = twin.building_runs[tile.index],
        corners = twin.corner_runs[tile.index];
      if (!faces.count) return;
      const [x, z] = corner(tile.index);
      const geometry = keep(new THREE.BufferGeometry());
      const packed = new THREE.InterleavedBuffer(place.subarray(corners.start * 4, (corners.start + corners.count) * 4), 4);
      geometry.setAttribute("position", new THREE.InterleavedBufferAttribute(packed, 3, 0));
      geometry.setAttribute("aCode", new THREE.InterleavedBufferAttribute(packed, 1, 3));
      geometry.setAttribute("normal", new THREE.BufferAttribute(normal.subarray(corners.start * 4, (corners.start + corners.count) * 4), 4, true));
      geometry.setAttribute("aBay", new THREE.BufferAttribute(uv.subarray(corners.start * 2, (corners.start + corners.count) * 2), 2));
      geometry.setIndex(new THREE.BufferAttribute(index.subarray(faces.start, faces.start + faces.count), 1));
      geometry.boundingSphere = new THREE.Sphere(
        new THREE.Vector3((tiles.width / 2 + 128) * 64, 120 * 64, (tiles.depth / 2 + 128) * 64),
        Math.hypot(tiles.width + 120, tiles.depth + 120, 80) * 32,
      );
      const material = patch(
        keep(new THREE.MeshLambertMaterial()),
        "twin-buildings",
        {
          ...shared,
          uSharp: tile.sharp.map,
          uSharpOn: tile.sharp.on,
          uSharpBox: { value: new THREE.Vector4(x, z, tiles.width, tiles.depth) },
        },
        [
          ["common", "#include <common>\nattribute float aCode; attribute vec2 aBay; varying vec3 vSpot; flat varying int vCode; varying vec2 vBay; uniform float uFlat; uniform sampler2D uHeights; uniform vec4 uAllBox;"],
          [
            "begin_vertex",
            `#include <begin_vertex>
            vSpot = (modelMatrix * vec4(transformed, 1.0)).xyz; vCode = int(aCode + 0.5); vBay = aBay / 128.0 - 16.0;
            if (uFlat > 0.5) transformed.y -= textureLod(uHeights, (vSpot.xz - uAllBox.xy) / uAllBox.zw, 0.0).r * 64.0;`,
          ],
        ],
        [
          ["common", `#include <common>\nvarying vec3 vSpot;uniform float uFlat;${photo}${facades}`],
          ["map_fragment", "wallGlow = 0.0; diffuseColor.rgb = uFlat > 0.5 ? vec3(0.74, 0.72, 0.68) : (vCode & 15) == 15 ? photograph(vSpot.xz) * 1.08 : wall(vBay);"],
          [
            "emissivemap_fragment",
            "totalEmissiveRadiance += mix(vec3(1.0, 0.62, 0.30), vec3(1.0, 0.86, 0.68), float((vCode & 15) == 6)) * wallGlow * uDark;",
          ],
        ],
      );
      const mesh = new THREE.Mesh(geometry, material);
      mesh.position.set(x - 128, -100, z - 128);
      mesh.scale.setScalar(1 / 64);
      mesh.updateMatrix();
      mesh.matrixAutoUpdate = false;
      mesh.castShadow = mesh.receiveShadow = true;
      tile.buildings = mesh;
      buildings.add(mesh);
    });
    buildings.visible = false;
  }

  // ── Trees ─────────────────────────────────────────────────────────────────
  const wood: Uniforms = {
    uFarColour: { value: blank },
    uFarShape: { value: blank },
    uSideColour: { value: blank },
    uSideShape: { value: blank },
    uTreeSize: { value: TREES.map(([high, wide, frame]) => new THREE.Vector4(high, wide, frame, 0)) },
    uSideOn: { value: 0 },
    uGrown: { value: 1 },
    uSkyLight: shared.uSkyLight,
  };
  {
    const quad = new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3);
    const order = new THREE.BufferAttribute(new Uint16Array([0, 1, 2, 0, 2, 3]), 1);
    const { x, z, y, high, wide, kind, red, green, blue } = data.trees;
    const total = x.length;
    const place = new Uint16Array(total * 4),
      size = new Uint8Array(total * 4),
      tint = new Uint8Array(total * 4);
    for (let i = 0; i < total; i++) {
      const k = i * 4;
      // Steps of 16 cm as centimetres; 128 is the average colour of the kind.
      place[k] = x[i] * 16 + 8;
      place[k + 1] = y[i] * 16 + 8;
      place[k + 2] = z[i] * 16 + 8;
      place[k + 3] = (Math.imul(x[i] + 7, 40503) ^ Math.imul(z[i] + 13, 30011)) & 65535;
      size[k] = high[i] * 2;
      size[k + 1] = wide[i] * 2;
      size[k + 2] = kind[i];
      tint[k] = (green[i] + red[i]) * 2;
      tint[k + 1] = green[i] * 2;
      tint[k + 2] = (green[i] + blue[i]) * 2;
    }
    const [places, sizes, tints] = [new THREE.InstancedBufferAttribute(place, 4), new THREE.InstancedBufferAttribute(size, 4), new THREE.InstancedBufferAttribute(tint, 4, true)];
    list.forEach((tile) => {
      const run = twin.tree_runs[tile.index];
      if (!run.count) return;
      const [cx, cz] = corner(tile.index);
      const geometry = keep(new THREE.InstancedBufferGeometry());
      geometry.setAttribute("position", quad);
      geometry.setAttribute("normal", quad);
      geometry.setIndex(order);
      const cut = (a: THREE.InstancedBufferAttribute) =>
        new THREE.InstancedBufferAttribute(a.array.subarray(run.start * 4, (run.start + run.count) * 4), 4, a.normalized);
      geometry.setAttribute("aPlace", cut(places));
      geometry.setAttribute("aSize", cut(sizes));
      geometry.setAttribute("aTint", cut(tints));
      geometry.instanceCount = run.count;
      geometry.boundingSphere = new THREE.Sphere(tile.middle.clone(), Math.hypot(tiles.width, tiles.depth, 90) / 2 + 12);
      const own = { ...wood, uCorner: { value: new THREE.Vector2(cx, cz) } };
      const vertex: [string, string][] = [
        ["common", `#include <common>\n${treeVertex}`],
        ["begin_vertex", "vec3 transformed = treePoint(position.xy);"],
      ];
      const leaves = patch(
        keep(new THREE.MeshLambertMaterial({ alphaToCoverage: true })),
        "twin-trees",
        own,
        vertex,
        [
          ["common", `#include <common>\nuniform vec3 uSkyLight;\n${treeCover}`],
          [
            "map_fragment",
            `vec3 shape = treeShape();
            float cover = clamp((shape.z - 0.45) / max(fwidth(shape.z), 0.0001) + 0.5, 0.0, 1.0);
            if (cover < 0.02) discard;
            diffuseColor = vec4((vSide > 0.5 ? texture2D(uSideColour, vFrame).rgb : texture2D(uFarColour, vFrame).rgb) * vTone, cover);`,
          ],
          [
            "normal_fragment_begin",
            `vec2 bent = shape.xy * 2.0 - 1.0;
            vec3 normal = normalize((viewMatrix * vec4(vRight * bent.x + vUp * bent.y + vWay * sqrt(max(0.05, 1.0 - dot(bent, bent))), 0.0)).xyz);
            vec3 nonPerturbedNormal = normal;`,
          ],
          // Light passes through leaves and bounces about among them.
          ["emissivemap_fragment", "totalEmissiveRadiance += diffuseColor.rgb * uSkyLight * 0.22;"],
        ],
      );
      const mesh = new THREE.Mesh(geometry, leaves);
      mesh.customDepthMaterial = patch(
        keep(new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, side: THREE.DoubleSide })),
        "twin-tree-shadows",
        own,
        vertex,
        [
          ["common", `#include <common>\n${treeCover}`],
          ["map_fragment", "if (treeShape().z < 0.4) discard;"],
        ],
      );
      mesh.castShadow = true;
      tile.trees = mesh;
      tile.treeCount = run.count;
      trees.add(mesh);
    });
    trees.visible = false;
  }

  // ── Road and rails ────────────────────────────────────────────────────────
  type Part = { grass: (() => THREE.Mesh) | null; mesh: THREE.Mesh; middle: THREE.Vector3; map: { value: THREE.Texture }; on: { value: number }; state: Tile["state"] };
  const lift = { value: 0 };
  const parts: Part[] = [];
  {
    const n = lap.parts * lap.stations,
      wide = lap.across.length;
    const { place, height, reach, rail, fence, edge, kerb } = data.road;
    const at = (i: number, offset: number) => {
      const k = (i % n) * 4;
      const o = Math.min(Math.max(offset, -reach[(i % n) * 2] / 7), reach[(i % n) * 2 + 1] / 7);
      return [place[k] + place[k + 2] * o, place[k + 1] + place[k + 3] * o, o];
    };
    const level = (i: number, offset: number) => {
      let q = 0;
      while (q < wide - 2 && lap.across[q + 1] < offset) q++;
      const t = (offset - lap.across[q]) / (lap.across[q + 1] - lap.across[q]);
      const row = (i % n) * wide;
      return (height[row + q] * (1 - t) + height[row + q + 1] * t) / 100;
    };
    for (let p = 0; p < lap.parts; p++) {
      const position: number[] = [],
        uv: number[] = [],
        edges: number[] = [],
        index: number[] = [];
      const fencePlace: number[] = [],
        fenceRail: number[] = [],
        fenceTall: number[] = [],
        fenceIndex: number[] = [];
      for (let j = 0; j <= lap.stations; j++) {
        const i = p * lap.stations + j;
        lap.across.forEach((offset, q) => {
          const [x, z, o] = at(i, offset);
          position.push(x, height[(i % n) * wide + q] / 100, z);
          uv.push(j / lap.stations, (o / lap.half + 1) / 2);
          const e = (i % n) * 2;
          edges.push(edge[e] / 20, edge[e + 1] / 20, kerb[e] / 255, kerb[e + 1] / 255);
          if (j < lap.stations && q < wide - 1) {
            const a = j * wide + q;
            index.push(a, a + 1, a + wide, a + 1, a + wide + 1, a + wide);
          }
        });
        for (const which of [0, 1]) {
          const o = (which ? 1 : -1) * (rail[(i % n) * 2 + which] / 6);
          const [x, z, held] = at(i, o);
          const y = level(i, held),
            tall = fence[(i % n) * 2 + which] / 30;
          const top = tall > 1.8 ? 3.6 : 1.05;
          const s = (i * lap.length) / n;
          const first = fencePlace.length / 3;
          fencePlace.push(x, y - 0.1, z, x, y + top, z);
          fenceRail.push(s, -0.1, 0, s, top, 0);
          fenceTall.push(top, top);
          if (j < lap.stations) fenceIndex.push(first, first + 4, first + 1, first + 1, first + 4, first + 5);
        }
      }
      const geometry = keep(new THREE.BufferGeometry());
      geometry.setAttribute("position", new THREE.Float32BufferAttribute(position, 3));
      geometry.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
      geometry.setAttribute("aEdge", new THREE.Float32BufferAttribute(edges, 4));
      geometry.setIndex(index);
      geometry.computeVertexNormals();
      geometry.computeBoundingSphere();
      const map = { value: blank as THREE.Texture },
        on = { value: 0 };
      const material = patch(
        keep(new THREE.MeshStandardMaterial({ roughness: 0.9, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4 })),
        "twin-road",
        { ...shared, uRoad: map, uRoadOn: on, uLong: { value: lap.length / lap.parts }, uLift: lift, uSharp: { value: blank }, uSharpOn: { value: 0 }, uSharpBox: { value: new THREE.Vector4(0, 0, 1, 1) } },
        [
          ["common", "#include <common>\nuniform float uLift; varying vec3 vSpot; varying vec2 vLap; attribute vec4 aEdge; varying vec4 vEdge;"],
          ["begin_vertex", "#include <begin_vertex>\ntransformed.y += uLift; vSpot = (modelMatrix * vec4(transformed, 1.0)).xyz; vLap = uv; vEdge = aEdge;"],
        ],
        [
          ["common", `#include <common>\nvarying vec3 vSpot; varying vec2 vLap; varying vec4 vEdge; uniform sampler2D uRoad; uniform float uRoadOn; uniform float uLong;${photo}${grain}${asphalt}`],
          [
            "map_fragment",
            `vec3 seen = photograph(vSpot.xz);
            if (uRoadOn > 0.0) seen = mix(seen, texture2D(uRoad, vLap).rgb, uRoadOn);
            float away = distance(cameraPosition, vSpot);
            if (uRoadOn > 0.0) seen = roadSurface(seen, textureLod(uRoad, vLap, 3.6).rgb, vec2(vLap.x * uLong, vLap.y * 64.0 - 32.0), away);
            diffuseColor.rgb = withGrain(seen, vSpot.xz, away);`,
          ],
          [
            "roughnessmap_fragment",
            `float roughnessFactor = mix(0.66, 1.0, smoothstep(-0.2, 0.6, max(-vEdge.x - (vLap.y * 64.0 - 32.0), (vLap.y * 64.0 - 32.0) - vEdge.y)));`,
          ],
        ],
      );
      const mesh = new THREE.Mesh(geometry, material);
      mesh.receiveShadow = true;
      mesh.renderOrder = 1;
      road.add(mesh);
      /** Tufts beside this part of the road, made when somebody first drives there. */
      const grass = () => {
        const spots: number[] = [],
          where: number[] = [];
        let seed = p + 1;
        const next = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
        for (let k = 0; k < 30000; k++) {
          const u = next(),
            o = (6.5 + next() ** 1.5 * 24) * (next() < 0.5 ? -1 : 1);
          const s = u * lap.stations,
            i = Math.floor(s),
            f = s - i;
          const a = at(p * lap.stations + i, o),
            b = at(p * lap.stations + i + 1, o);
          if (Math.abs(a[2] - o) > 0.5) continue;
          const y = level(p * lap.stations + i, o) * (1 - f) + level(p * lap.stations + i + 1, o) * f;
          spots.push(a[0] * (1 - f) + b[0] * f, y - 0.01, a[1] * (1 - f) + b[1] * f, next());
          where.push(u, (o / lap.half + 1) / 2);
        }
        const tuft: number[] = [];
        for (let k = 0; k < 7; k++) {
          const a = k * 2.4,
            r = 0.12 + ((k * 0.37) % 1) * 0.3,
            x = Math.cos(a) * r,
            z = Math.sin(a) * r,
            w = 0.018;
          tuft.push(x - w, 0, z, x + w, 0, z, x * 1.35 + ((k % 3) - 1) * 0.05, 0.6 + ((k * 0.61) % 1) * 0.4, z * 1.35);
        }
        const blades = keep(new THREE.InstancedBufferGeometry());
        blades.setAttribute("position", new THREE.Float32BufferAttribute(tuft, 3));
        blades.setAttribute("normal", new THREE.Float32BufferAttribute(tuft.map((_, i) => (i % 3 === 1 ? 1 : 0)), 3));
        blades.setAttribute("aBlade", new THREE.InstancedBufferAttribute(new Float32Array(spots), 4));
        blades.setAttribute("aAt", new THREE.InstancedBufferAttribute(new Float32Array(where), 2));
        blades.boundingSphere = geometry.boundingSphere;
        const green = patch(
          keep(new THREE.MeshLambertMaterial({ side: THREE.DoubleSide })),
          "twin-grass",
          { ...shared, uRoad: map, uRoadOn: on },
          [
            ["common", `#include <common>\n${grain}${grassVertex}`],
            ["begin_vertex", "vec3 transformed = bladePoint(position);"],
          ],
          [
            ["common", "#include <common>\nvarying vec3 vGrass;"],
            ["map_fragment", "diffuseColor.rgb = vGrass;"],
            ["normal_fragment_begin", "vec3 normal = normalize((viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz); vec3 nonPerturbedNormal = normal;"],
          ],
        );
        const lawn = new THREE.Mesh(blades, green);
        lawn.receiveShadow = true;
        railings.add(lawn);
        return lawn;
      };
      parts.push({ grass: light ? null : grass, mesh, middle: geometry.boundingSphere!.center.clone(), map, on, state: "none" });

      const barrier = keep(new THREE.BufferGeometry());
      barrier.setAttribute("position", new THREE.Float32BufferAttribute(fencePlace, 3));
      barrier.setAttribute("aRail", new THREE.Float32BufferAttribute(fenceRail, 3));
      barrier.setAttribute("aTall", new THREE.Float32BufferAttribute(fenceTall, 1));
      barrier.setIndex(fenceIndex);
      barrier.computeVertexNormals();
      const steel = patch(
        keep(new THREE.MeshLambertMaterial({ side: THREE.DoubleSide, alphaToCoverage: true })),
        "twin-rails",
        {},
        [
          ["common", "#include <common>\nattribute vec3 aRail; attribute float aTall; varying vec3 vRail; varying float vTall;"],
          ["begin_vertex", "#include <begin_vertex>\nvRail = aRail; vTall = aTall;"],
        ],
        [
          ["common", `#include <common>\n${rails}`],
          ["map_fragment", "diffuseColor = railColour(); if (diffuseColor.a < 0.03) discard;"],
        ],
      );
      const railing = new THREE.Mesh(barrier, steel);
      railing.receiveShadow = true;
      railings.add(railing);
    }
    railings.visible = false;
  }

  // ── Pictures, as they are wanted ──────────────────────────────────────────
  const failed = (error: unknown) => alive && console.warn("Circuit model:", error);
  const take = async (name: string, isData: boolean, put: (texture: THREE.Texture) => void) => {
    const texture = await picture(name, isData, anisotropy);
    if (!alive) return texture.dispose();
    keep(texture);
    put(texture);
    onChange();
  };
  const wrap = (t: THREE.Texture) => {
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    return t;
  };
  const ready = Promise.all([
    take("ground", false, (t) => (shared.uAll.value = t)),
    Promise.all([
      take("trees-far-colour", false, (t) => (wood.uFarColour.value = t)),
      take("trees-far-shape", true, (t) => (wood.uFarShape.value = t)),
    ]).then(() => (trees.visible = true)),
    wallLayers().then((t) => {
      if (!alive) return t.dispose();
      shared.uWalls.value = keep(t);
      buildings.visible = true;
    }),
  ]).then(() => alive && onChange());
  ready.catch(failed);
  let closeUp = false;
  /** The pictures only somebody at the roadside needs. */
  function comeClose() {
    if (closeUp) return;
    closeUp = true;
    railings.visible = true;
    take("around", false, (t) => {
      land.map = t;
      land.color.set(0xffffff);
      land.needsUpdate = true;
    }).catch(failed);
    const size = light ? "-small" : "";
    take("grain", true, (t) => {
      shared.uGrain.value = wrap(t);
      shared.uGrainOn.value = 1;
    }).catch(failed);
    Promise.all([
      take(`trees-side-colour${size}`, false, (t) => (wood.uSideColour.value = t)),
      take(`trees-side-shape${size}`, true, (t) => (wood.uSideShape.value = t)),
    ]).then(() => (wood.uSideOn.value = 1), failed);
  }

  let busy = 0;
  const fades = new Set<{ value: number }>();
  /** Fetch what lies nearest first, a few at a time, and let go of what is far. */
  function stream<T extends { state: Tile["state"]; fine?: number }>(
    things: T[],
    distance: (thing: T) => number,
    within: number,
    name: (thing: T) => string,
    slot: (thing: T) => { map: { value: THREE.Texture }; on: { value: number } },
  ) {
    let best: T | null = null,
      least = within;
    for (const thing of things) {
      const d = distance(thing);
      if (thing.state === "ready" && d > within * 1.8) {
        const { map, on } = slot(thing);
        on.value = 0;
        map.value.dispose();
        map.value = blank;
        thing.state = "none";
        if ("fine" in thing) thing.fine = 0;
      } else if (thing.state === "none" && d < least) {
        least = d;
        best = thing;
      }
    }
    if (!best || busy >= 4) return;
    const thing = best;
    thing.state = "loading";
    busy++;
    picture(name(thing), false, anisotropy)
      .then((texture) => {
        if (!alive) return texture.dispose();
        const { map, on } = slot(thing);
        map.value = texture;
        thing.state = "ready";
        fades.add(on);
        onChange();
      })
      .catch(failed)
      .finally(() => busy--);
  }

  /** Closer than the photographs of our own go: ask for a finer one, one at a time. */
  let asking = false;
  function sharpen(eye: THREE.Vector3) {
    const wanted = (tile: Tile) => {
      const d = Math.max(0, eye.distanceTo(tile.middle) - tiles.width * 0.5);
      return d < 420 ? (light ? 1024 : 2048) : d < 1500 && !tiles.sharp.includes(tile.index) ? 1024 : 0;
    };
    let best: Tile | null = null;
    for (const tile of list) {
      const size = wanted(tile);
      if (tile.fine && !size && eye.distanceTo(tile.middle) > 2600) {
        tile.sharp.on.value = 0;
        tile.sharp.map.value.dispose();
        tile.sharp.map.value = blank;
        tile.state = "none";
        tile.fine = 0;
      } else if (size > tile.fine && tile.state !== "loading" && (!best || eye.distanceTo(tile.middle) < eye.distanceTo(best.middle))) best = tile;
    }
    if (!best || asking) return;
    const tile = best,
      size = wanted(tile),
      [x, z] = corner(tile.index);
    const before = tile.state;
    tile.state = "loading";
    asking = true;
    picture(finer!([x, z, x + tiles.width, z + tiles.depth], size), false, anisotropy)
      .then((texture) => {
        if (!alive) return texture.dispose();
        if (tile.sharp.map.value !== blank) tile.sharp.map.value.dispose();
        else fades.add(tile.sharp.on);
        tile.sharp.map.value = texture;
        tile.state = "ready";
        onChange();
      })
      // The photograph already there does; do not ask for this one again.
      .catch(() => (tile.state = before))
      .finally(() => {
        tile.fine = size;
        asking = false;
      });
  }

  const group = new THREE.Group().add(ground, country, buildings, trees, road, railings);
  const sharpTiles = list.filter((t) => tiles.sharp.includes(t.index));
  return {
    group,
    ground,
    road,
    trees,
    buildings,
    railings,
    country,
    heightAt,
    ready,
    lift,
    comeClose,
    /** Stand the buildings on a flat map, in plain plaster, or back on their ground. */
    setFlat(on: boolean) {
      shared.uFlat.value = on ? 1 : 0;
      if (!on || shared.uHeights.value) return;
      const texture = new THREE.DataTexture(
        Uint16Array.from(heights, (h) => THREE.DataUtils.toHalfFloat(h)), across, down, THREE.RedFormat, THREE.HalfFloatType,
      );
      texture.minFilter = texture.magFilter = THREE.LinearFilter;
      texture.needsUpdate = true;
      shared.uHeights.value = keep(texture);
    },
    /** Low edge of the ground, for a block to stand on. */
    grid: { heights, across, down, dx, dz, west: tiles.west, north: tiles.north },
    setNight(dark: number, sky: THREE.Color) {
      shared.uDark.value = dark;
      (shared.uSkyLight.value as THREE.Color).copy(sky);
    },
    /**
     * Before each frame: how fine to draw what, seen from `eye`. True while
     * something is still fading in. `hover` is for an eye that stays about, and
     * so has time for finer photographs.
     */
    update(eye: THREE.Vector3, step: number, reach = FAR, hover = false) {
      const away = (p: THREE.Vector3) => Math.max(0, eye.distanceTo(p) - tiles.width * 0.62);
      for (const tile of list) {
        const d = away(tile.middle);
        const shown = d < reach;
        tile.ground.visible = shown;
        const fine = d < 700 ? 0 : d < 2200 ? 1 : 2;
        const want = strides[Math.min(2, fine + (light ? 1 : 0))];
        if (tile.ground.geometry.index !== want) tile.ground.geometry.setIndex(want);
        if (tile.buildings) tile.buildings.visible = shown;
        if (tile.trees) {
          tile.trees.visible = shown;
          const share = light ? (d < 500 ? 0.8 : 0.4) : 1;
          tile.trees.geometry.instanceCount = Math.ceil(tile.treeCount * share);
        }
      }
      stream(parts, (p) => Math.max(0, eye.distanceTo(p.middle) - 430), light ? 700 : 1500, (p) => `road-${parts.indexOf(p)}`, (p) => p);
      stream(sharpTiles, (t) => away(t.middle), light ? 900 : 2100, (t) => `ground-${t.index}`, (t) => t.sharp);
      if (hover && finer) sharpen(eye);
      if (closeUp)
        for (const part of parts)
          if (part.grass && part.state === "ready" && eye.distanceTo(part.middle) < 560) {
            part.grass();
            part.grass = null;
          }
      for (const on of fades) {
        on.value = Math.min(1, on.value + step * 2.5);
        if (on.value === 1) fades.delete(on);
      }
      return fades.size > 0 || busy > 0 || asking;
    },
    dispose() {
      alive = false;
      for (const thing of rubbish) thing.dispose();
      for (const { sharp } of list) sharp.map.value.dispose();
      for (const { map } of parts) map.value.dispose();
      group.removeFromParent();
    },
  };
}
export type TwinModel = ReturnType<typeof createTwin>;
