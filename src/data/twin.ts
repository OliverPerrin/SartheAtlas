import type { Pack, Twin } from "./twin.gen.ts";

/**
 * The circuit as the national laser scan and photographs recorded it: ground,
 * road, every tree and every building. Made by tools/circuit-twin.
 */
const kinds = {
  u8: Uint8Array,
  i8: Int8Array,
  u16: Uint16Array,
  i16: Int16Array,
  u32: Uint32Array,
  f32: Float32Array,
};
type Columns = {
  ground: { height: Int16Array };
  road: { place: Float32Array; height: Int16Array; reach: Uint8Array; rail: Uint8Array; fence: Uint8Array; edge: Uint8Array; kerb: Uint8Array };
  trees: Record<"x" | "z" | "y", Uint16Array> &
    Record<"high" | "wide" | "kind" | "red" | "green" | "blue", Uint8Array>;
  buildings: { place: Uint16Array; normal: Int8Array; uv: Uint16Array; index: Uint32Array };
};
export type TwinData = Twin & { data: Columns };

export const twinUrl = (name: string) => `${import.meta.env?.BASE_URL ?? "/"}data/twin/${name}`;

/** Views of each column in an unpacked file; nothing is copied. */
export function readColumns(pack: Pack, bytes: ArrayBuffer) {
  if (bytes.byteLength !== pack.bytes) throw new Error(`${pack.file}: ${bytes.byteLength} bytes, not ${pack.bytes}`);
  return Object.fromEntries(
    Object.entries(pack.columns).map(([name, column]) => [
      name,
      new kinds[column!.kind](bytes, column!.offset, column!.count),
    ]),
  );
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
    return { ...twin, data: { ground, road, trees, buildings } as unknown as Columns };
  })();
  loading.catch(() => (loading = null));
  return loading;
}

/** Ground heights in metres above the lap's lowest point, row by row. */
export function groundHeights({ tiles, data }: TwinData) {
  const across = tiles.columns * tiles.cells + 1;
  const heights = new Float32Array(data.ground.height.length);
  for (let i = 0, sum = 0; i < heights.length; i++) {
    if (i % across === 0) sum = 0;
    sum += data.ground.height[i];
    heights[i] = sum / 100;
  }
  return heights;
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
