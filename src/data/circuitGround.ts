import { projectLngLat } from "./trackGeo.ts";
import type { TrackGeo } from "./trackGeo.ts";

export type WoodKind = "pine" | "broad" | "mixed" | "heath" | "hedge";
type Packed = {
  origin: [number, number];
  box: [number, number, number, number];
  woods: Record<WoodKind, number[][][]>;
  roads: Record<string, number[][]>;
};
export type Line = [number, number][];
export type CircuitGround = {
  /** West, north, east and south edges, metres from the track's origin. */
  box: [number, number, number, number];
  woods: { kind: WoodKind; rings: Line[] }[];
  roads: { width: number; line: Line }[];
};

/** Turns the stored steps back into metres from the track's own origin. */
export function readGround(data: Packed, track: TrackGeo): CircuitGround {
  const [dx, dz] = projectLngLat(track, ...data.origin);
  const unpack = (flat: number[]) => {
    const line: Line = [];
    let x = dx,
      z = dz;
    for (let i = 0; i < flat.length; i += 2) line.push([(x += flat[i]), (z += flat[i + 1])]);
    return line;
  };
  const [west, north, east, south] = data.box;
  return {
    box: [west + dx, north + dz, east + dx, south + dz],
    woods: (Object.entries(data.woods) as [WoodKind, number[][][]][]).flatMap(([kind, list]) =>
      list.map((rings) => ({ kind, rings: rings.map(unpack) })),
    ),
    roads: Object.entries(data.roads).flatMap(([width, lines]) =>
      lines.map((line) => ({ width: Number(width), line: unpack(line) })),
    ),
  };
}

let loading: Promise<Packed> | null = null;
/** Woods and roads round the circuit, made by scripts/circuit-ground.mjs. */
export async function loadGround(track: TrackGeo) {
  loading ??= fetch(`${import.meta.env.BASE_URL}data/circuit-ground.json`).then((response) => {
    if (!response.ok) throw new Error(`Ground data: ${response.status}`);
    return response.json() as Promise<Packed>;
  });
  try {
    return readGround(await loading, track);
  } catch (error) {
    loading = null;
    throw error;
  }
}
