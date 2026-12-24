// Compresses the raw arrays make.py writes into the GLB files the site ships:
// positions as 16-bit, normals and baked occlusion as 8-bit and UVs as 16-bit
// integers (KHR_mesh_quantization), then meshopt compression, then gzip.
//
// Nodes are named "part/material"; the app has its own material table. UVs are
// kept only where a material needs them, and may tile: extras.uv holds
// [u0, v0, width, height] of the stored 0..1 range. The scene's extras.marks
// holds the points the app's labels lead to, by system and word.
//
//   node tools/blender/pack.mjs [--in tools/blender/.build] [--out public/models] [ids...]
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { gzipSync } from "node:zlib";
import { MeshoptEncoder } from "meshoptimizer";

const args = process.argv.slice(2);
const option = (name, fallback) => {
  const i = args.indexOf(`--${name}`);
  return i >= 0 ? args[i + 1] : fallback;
};
const here = new URL(".", import.meta.url).pathname;
const input = resolve(option("in", join(here, ".build")));
const output = resolve(option("out", join(here, "..", "..", "public", "models")));
const ids = args.filter((a, i) => !a.startsWith("--") && !args[i - 1]?.startsWith("--"));

const TEXTURED = new Set(["shell", "sidewall", "belt", "screen", "repeater", "label", "decal", "dash"]);

const short = (v) => Number(v.toFixed(7));

function pack(base) {
  const { groups, marks } = JSON.parse(readFileSync(`${base}.json`, "utf8"));
  const bin = readFileSync(`${base}.bin`);
  const floats = ([offset, length]) => new Float32Array(bin.buffer.slice(bin.byteOffset + offset, bin.byteOffset + offset + length * 4));
  const out = {
    asset: { version: "2.0", generator: "sarthe-atlas tools/blender" },
    extensionsUsed: ["KHR_mesh_quantization", "EXT_meshopt_compression"],
    extensionsRequired: ["KHR_mesh_quantization", "EXT_meshopt_compression"],
    scene: 0,
    scenes: [{ nodes: [], ...(Object.keys(marks).length ? { extras: { marks } } : {}) }],
    nodes: [],
    meshes: [],
    accessors: [],
    bufferViews: [],
    buffers: [],
  };
  const chunks = [];
  let packed = 0;
  let raw = 0;
  let triangles = 0;
  const view = (encoded, count, stride, mode) => {
    out.bufferViews.push({
      buffer: 1,
      byteOffset: raw,
      byteLength: count * stride,
      ...(mode === "ATTRIBUTES" ? { byteStride: stride } : {}),
      extensions: { EXT_meshopt_compression: { buffer: 0, byteOffset: packed, byteLength: encoded.byteLength, byteStride: stride, count, mode } },
    });
    chunks.push(encoded);
    const padded = (encoded.byteLength + 3) & ~3;
    if (padded > encoded.byteLength) chunks.push(new Uint8Array(padded - encoded.byteLength));
    packed += padded;
    raw += (count * stride + 3) & ~3;
    return out.bufferViews.length - 1;
  };
  const bytes = (typed) => new Uint8Array(typed.buffer, typed.byteOffset, typed.byteLength);
  for (const group of groups) {
    const position = floats(group.position);
    const normal = floats(group.normal);
    const ao = floats(group.ao);
    const material = group.name.split("/").pop();
    const uv = TEXTURED.has(material) ? floats(group.uv) : null;
    const indices = Uint32Array.from(new Uint32Array(bin.buffer.slice(bin.byteOffset + group.index[0], bin.byteOffset + group.index[0] + group.index[1] * 4)));
    const [remap, unique] = MeshoptEncoder.reorderMesh(indices, true, true);
    // Quantise about the mesh's own centre; the node carries the scale back.
    const min = [Infinity, Infinity, Infinity];
    const max = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < position.length; i++) {
      min[i % 3] = Math.min(min[i % 3], position[i]);
      max[i % 3] = Math.max(max[i % 3], position[i]);
    }
    const centre = min.map((v, k) => (v + max[k]) / 2);
    const half = Math.max(1e-6, ...min.map((v, k) => (max[k] - v) / 2));
    let box = null;
    if (uv) {
      const u = [Infinity, Infinity, -Infinity, -Infinity];
      for (let i = 0; i < uv.length; i += 2) {
        u[0] = Math.min(u[0], uv[i]);
        u[1] = Math.min(u[1], uv[i + 1]);
        u[2] = Math.max(u[2], uv[i]);
        u[3] = Math.max(u[3], uv[i + 1]);
      }
      box = [u[0], u[1], Math.max(1e-6, u[2] - u[0]), Math.max(1e-6, u[3] - u[1])];
    }
    const p16 = new Int16Array(unique * 4);
    const n8 = new Int8Array(unique * 4);
    const t16 = uv ? new Uint16Array(unique * 2) : null;
    for (let i = 0; i < remap.length; i++) {
      const to = remap[i];
      if (to === 0xffffffff) continue;
      for (let k = 0; k < 3; k++) {
        p16[to * 4 + k] = Math.round(((position[i * 3 + k] - centre[k]) / half) * 32767);
        n8[to * 4 + k] = Math.round(Math.max(-1, Math.min(1, normal[i * 3 + k])) * 127);
      }
      // Occlusion shares the normal's fourth byte (unsigned).
      n8[to * 4 + 3] = (Math.round(Math.max(0, Math.min(1, ao[i])) * 255) << 24) >> 24;
      if (t16)
        for (let k = 0; k < 2; k++) t16[to * 2 + k] = Math.round(((uv[i * 2 + k] - box[k]) / box[2 + k]) * 65535);
    }
    const attributes = {};
    const add = (name, bufferView, componentType, type, extra = {}) => {
      out.accessors.push({ bufferView, componentType, count: unique, type, normalized: true, ...extra });
      attributes[name] = out.accessors.length - 1;
    };
    const q = (v, k) => Math.round(((v - centre[k]) / half) * 32767);
    add("POSITION", view(MeshoptEncoder.encodeVertexBuffer(bytes(p16), unique, 8), unique, 8, "ATTRIBUTES"), 5122, "VEC3", { min: min.map(q), max: max.map(q) });
    const shading = view(MeshoptEncoder.encodeVertexBuffer(bytes(n8), unique, 4), unique, 4, "ATTRIBUTES");
    add("NORMAL", shading, 5120, "VEC3");
    add("_AO", shading, 5121, "SCALAR", { byteOffset: 3 });
    if (t16) add("TEXCOORD_0", view(MeshoptEncoder.encodeVertexBuffer(bytes(t16), unique, 4), unique, 4, "ATTRIBUTES"), 5123, "VEC2");
    const wide = unique > 65535;
    const index = wide ? indices : Uint16Array.from(indices);
    const size = wide ? 4 : 2;
    out.accessors.push({ bufferView: view(MeshoptEncoder.encodeIndexBuffer(bytes(index), index.length, size), index.length, size, "TRIANGLES"), componentType: wide ? 5125 : 5123, count: index.length, type: "SCALAR" });
    out.meshes.push({ primitives: [{ attributes, indices: out.accessors.length - 1 }] });
    out.nodes.push({ name: group.name, mesh: out.meshes.length - 1, translation: centre.map(short), scale: [half, half, half].map(short), ...(box ? { extras: { uv: box.map(short) } } : {}) });
    out.scenes[0].nodes.push(out.nodes.length - 1);
    triangles += index.length / 3;
  }
  const body = Buffer.concat(chunks);
  out.buffers.push({ byteLength: body.byteLength });
  out.buffers.push({ byteLength: raw, extensions: { EXT_meshopt_compression: { fallback: true } } });
  let text = Buffer.from(JSON.stringify(out));
  if (text.byteLength % 4) text = Buffer.concat([text, Buffer.alloc(4 - (text.byteLength % 4), 0x20)]);
  const header = Buffer.alloc(12);
  header.writeUInt32LE(0x46546c67, 0);
  header.writeUInt32LE(2, 4);
  header.writeUInt32LE(12 + 8 + text.byteLength + 8 + body.byteLength, 8);
  const chunk = (type, length) => {
    const b = Buffer.alloc(8);
    b.writeUInt32LE(length, 0);
    b.writeUInt32LE(type, 4);
    return b;
  };
  return { file: Buffer.concat([header, chunk(0x4e4f534a, text.byteLength), text, chunk(0x004e4942, body.byteLength), body]), triangles };
}

await MeshoptEncoder.ready;
mkdirSync(output, { recursive: true });
for (const name of readdirSync(input).filter((f) => f.endsWith(".json") && existsSync(join(input, f.replace(/json$/, "bin")))).map((f) => f.slice(0, -5)).sort()) {
  if (ids.length && !ids.includes(name.split(".")[0])) continue;
  const { file, triangles } = pack(join(input, name));
  // Meshopt leaves its streams for a general compressor to finish, and hosts do
  // not compress .glb on the way out, so the file ships gzipped.
  const zipped = gzipSync(file, { level: 9 });
  writeFileSync(join(output, `${name}.glb.gz`), zipped);
  console.log(`${name.padEnd(18)} ${String(triangles).padStart(6)} triangles ${(zipped.byteLength / 1024).toFixed(0).padStart(5)} KB`);
}
