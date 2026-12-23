import type { Column, Pack, Run, Twin } from "./twin.gen.ts";

/**
 * The circuit as the national laser scan and photographs recorded it: ground,
 * road, every tree and every building. Made by tools/circuit-twin.
 */
const kinds = {
  u8: Uint8Array,
  i8: Int8Array,
  u16: Uint16Array,
  i16: Int16Array,
  f32: Float32Array,
};
type Bytes<K extends string> = Record<K, Uint8Array>;
type Shorts<K extends string> = Record<K, Uint16Array>;
type Files = {
  ground: Shorts<"height">;
  road: { place: Float32Array; height: Int16Array } & Bytes<"reach" | "rail" | "fence" | "edge" | "kerb">;
  trees: Shorts<"x" | "z" | "y"> & Bytes<"high" | "wide" | "kind" | "green"> & Record<"red" | "blue", Int8Array>;
  buildings: Shorts<"code" | "x" | "z" | "y" | "bay" | "top"> & Bytes<"sides" | "same" | "under" | "level" | "storey">;
};
export type TwinData = Twin & {
  data: Pick<Files, "ground" | "road" | "trees"> & { buildings: ReturnType<typeof raiseBuildings> };
};

export const twinUrl = (name: string) => `${import.meta.env?.BASE_URL ?? "/"}data/twin/${name}`;

/** 0, 1, 2, 3, 4 … stand for 0, -1, 1, -2, 2 … */
const unfolded = (v: number) => (v >>> 1) ^ -(v & 1);

/** Puts a column's bytes back together, and adds up its differences. */
function readColumn(bytes: Uint8Array, { kind, offset, count, steps }: Column) {
  const size = kinds[kind].BYTES_PER_ELEMENT;
  // Typed arrays wrap at their width, as the packer's arithmetic does.
  const cells = new (size === 1 ? Uint8Array : size === 2 ? Uint16Array : Uint32Array)(count);
  if (size === 1) cells.set(bytes.subarray(offset, offset + count));
  else
    for (let b = 0; b < size; b++)
      for (let i = 0, k = offset + b * count; i < count; i++) cells[i] |= bytes[k + i] << (8 * b);
  if (steps) for (let i = 0; i < count; i++) cells[i] = unfolded(cells[i]) + (i < steps ? 0 : cells[i - steps]);
  return new kinds[kind](cells.buffer);
}

export function readColumns(pack: Pack, buffer: ArrayBuffer) {
  if (buffer.byteLength !== pack.bytes) throw new Error(`${pack.file}: ${buffer.byteLength} bytes, not ${pack.bytes}`);
  const bytes = new Uint8Array(buffer);
  return Object.fromEntries(Object.entries(pack.columns).map(([name, column]) => [name, readColumn(bytes, column!)]));
}

/** Makes what the graphics card wants of the four files. */
export function assemble(twin: Twin, files: unknown): TwinData {
  const { ground, road, trees, buildings } = files as Files;
  return { ...twin, data: { ground, road, trees, buildings: raiseBuildings(buildings, twin.corner_runs, twin.building_runs) } };
}

/**
 * Buildings come as flat faces of three or four corners. Most corners repeat
 * one just before them, and are stored as how far back that was; the others are
 * points, which mostly stand over or beside an earlier point.
 */
function raiseBuildings(file: Files["buildings"], cornerRuns: Run[], faceRuns: Run[]) {
  const { sides, code, same, under, level, bay, storey, top } = file;
  const corners = same.length;
  const [px, py, pz] = [0, 1, 2].map(() => new Uint16Array(corners));
  const place = new Uint16Array(corners * 4),
    normal = new Int8Array(corners * 4),
    uv = new Uint16Array(corners * 2),
    index = new Uint32Array(faceRuns.reduce((sum, run) => sum + run.count, 0));
  let points = 0,
    spots = 0,
    levels = 0,
    tops = 0,
    face = 0,
    drawn = 0;
  for (const run of cornerRuns) {
    const end = run.start + run.count;
    for (let first = run.start; run.count && first < end; face++) {
      const n = sides[face];
      let nx = 0,
        ny = 0,
        nz = 0;
      for (let i = first; i < first + n; i++) {
        const k = i * 4;
        if (same[i]) place.copyWithin(k, k - same[i] * 4, k - same[i] * 4 + 3);
        else {
          const from = under[points],
            beside = level[points];
          px[points] = from ? px[points - from] : file.x[spots];
          pz[points] = from ? pz[points - from] : file.z[spots++];
          py[points] = beside ? py[points - beside] : file.y[levels++];
          place[k] = px[points];
          place[k + 1] = py[points];
          place[k + 2] = pz[points++];
        }
        place[k + 3] = code[face];
        uv[i * 2] = bay[i];
        uv[i * 2 + 1] = storey[i] ? uv[(i - storey[i]) * 2 + 1] : top[tops++];
      }
      // The face's own direction, summed over its triangles.
      const o = first * 4;
      for (let i = 1; i < n - 1; i++) {
        const a = o + i * 4,
          b = a + 4;
        const ax = place[a] - place[o],
          ay = place[a + 1] - place[o + 1],
          az = place[a + 2] - place[o + 2],
          bx = place[b] - place[o],
          by = place[b + 1] - place[o + 1],
          bz = place[b + 2] - place[o + 2];
        nx += ay * bz - az * by;
        ny += az * bx - ax * bz;
        nz += ax * by - ay * bx;
        index[drawn++] = first - run.start;
        index[drawn++] = first - run.start + i;
        index[drawn++] = first - run.start + i + 1;
      }
      const scale = 127 / (Math.hypot(nx, ny, nz) || 1);
      for (let k = o; k < o + n * 4; k += 4) {
        normal[k] = Math.round(nx * scale);
        normal[k + 1] = Math.round(ny * scale);
        normal[k + 2] = Math.round(nz * scale);
      }
      first += n;
    }
  }
  return { place, normal, uv, index };
}

async function unpack(pack: Pack) {
  const response = await fetch(twinUrl(pack.file));
  if (!response.ok || !response.body) throw new Error(`${pack.file}: ${response.status}`);
  const stream = response.body.pipeThrough(new DecompressionStream("gzip"));
  return readColumns(pack, await new Response(stream).arrayBuffer());
}

let loading: Promise<TwinData> | null = null;
export function loadTwin(): Promise<TwinData> {
  loading ??= (async () => {
    const response = await fetch(twinUrl("twin.json"));
    if (!response.ok) throw new Error(`Circuit model: ${response.status}`);
    const twin = (await response.json()) as Twin;
    const [ground, road, trees, buildings] = await Promise.all(
      [twin.ground, twin.road, twin.trees, twin.buildings].map(unpack),
    );
    return assemble(twin, { ground, road, trees, buildings });
  })();
  loading.catch(() => (loading = null));
  return loading;
}

/**
 * Ground heights in metres above the lap's lowest point, row by row. Each is
 * stored as what it differs from a guess: the plane through its neighbours to
 * the west, north and north-west, kept between the two nearest.
 */
export function groundHeights({ tiles, data }: TwinData) {
  const across = tiles.columns * tiles.cells + 1,
    { height } = data.ground;
  const steps = new Int32Array(height.length);
  for (let i = 0; i < steps.length; i++) {
    const west = i % across ? steps[i - 1] : 0,
      north = i < across ? 0 : steps[i - across],
      corner = i % across && i >= across ? steps[i - across - 1] : 0;
    const guess = Math.min(Math.max(west + north - corner, Math.min(west, north)), Math.max(west, north));
    steps[i] = guess + unfolded(height[i]);
  }
  return Float32Array.from(steps, (v) => v / 25);
}

/** Height of the road's middle at a fraction of the lap. */
export function roadHeight({ lap, data }: TwinData, fraction: number) {
  const n = lap.parts * lap.stations,
    wide = lap.across.length,
    middle = (wide - 1) / 2;
  const s = (((fraction % 1) + 1) % 1) * n;
  const i = Math.floor(s) % n;
  const a = data.road.height[i * wide + middle],
    b = data.road.height[((i + 1) % n) * wide + middle];
  return (a + (b - a) * (s - Math.floor(s))) / 100;
}
