import { versioned } from "./files.ts";

/**
 * Every car has a model in public/models, authored by the Blender scripts in
 * tools/blender. `Body` stays the dimensional skeleton: wheels, internals and
 * callouts are placed from it, here and in Blender alike.
 *
 * `lod` is the reduced exterior for cars seen from the air, `cabin` the
 * structure and cockpit that show through the glass, and `inside` everything
 * under the skin, fetched when the car is first opened.
 */
export type ModelFile = "exterior" | "lod" | "cabin" | "inside";

export const modelUrl = (id: string, file: ModelFile = "exterior") =>
  versioned(`${import.meta.env?.BASE_URL ?? "/"}models/${id}${file === "exterior" ? "" : `.${file}`}.glb.gz`, import.meta.env?.VITE_MODELS_SUM);

/** Where lettering goes, in metres: station from the nose and height. */
export type Decals = {
  /** Number board on the flank: station, height, width, height. */
  board: [number, number, number, number];
  /** Maker's name: station, height, letter height. */
  make: [number, number, number];
  team: [number, number, number];
  /** Drivers' names: station, height; null where the flank has no room. */
  drivers: [number, number] | null;
  safety: [number, number];
  /** Number board on the nose: station, width. */
  nose?: [number, number];
  /** Number on the roof: station, letter height. */
  roof?: [number, number];
};

const own: Record<string, Partial<Decals>> = {
  ferrari: { board: [1.86, 0.34, 0.34, 0.24], make: [3.0, 0.42, 0.12], team: [2.45, 0.43, 0.055], drivers: [2.45, 0.35], safety: [1.42, 0.5], nose: [0.36, 0.4] },
  toyota: { board: [3.53, 0.575, 0.34, 0.25], make: [2.72, 0.44, 0.09], team: [1.82, 0.14, 0.045], drivers: null, safety: [2.86, 0.86], nose: [0.36, 0.42] },
  aston: { board: [3.7, 0.43, 0.28, 0.22], make: [2.75, 0.547, 0.05], team: [1.76, 0.47, 0.032], drivers: [3.2, 0.545], safety: [2.9, 0.79], nose: [0.5, 0.4] },
  cadillac: { board: [3.3, 0.4, 0.26, 0.2], make: [2.45, 0.455, 0.05], team: [4.8, 0.6, 0.034], drivers: null, safety: [2.76, 0.64], nose: [0.5, 0.4] },
  bmw: { board: [1.97, 0.325, 0.24, 0.24], make: [2.62, 0.488, 0.07], team: [2.62, 0.43, 0.045], drivers: [2.62, 0.372], safety: [2.2, 0.45], nose: [0.55, 0.4] },
  genesis: { board: [1.73, 0.305, 0.34, 0.25], make: [2.38, 0.455, 0.12], team: [2.5, 0.33, 0.045], drivers: null, safety: [3.15, 0.77], nose: [0.8, 0.32] },
  alpine: { board: [2.35, 0.375, 0.3, 0.22], make: [2.88, 0.41, 0.075], team: [3.76, 0.6, 0.044], drivers: null, safety: [2.66, 0.61], nose: [0.62, 0.3] },
  peugeot: { board: [1.84, 0.315, 0.3, 0.22], make: [2.33, 0.475, 0.055], team: [2.24, 0.415, 0.032], drivers: null, safety: [2.68, 0.3], nose: [0.46, 0.4] },
  oreca: { board: [1.63, 0.3, 0.34, 0.25], make: [3.2, 0.555, 0.09], team: [2.98, 0.325, 0.045], drivers: [2.98, 0.262], safety: [2.13, 0.33], nose: [0.42, 0.3] },
  "296": { board: [3.2, 0.625, 0.33, 0.25], make: [2.2, 0.47, 0.13], team: [2.2, 0.31, 0.055], drivers: [2.2, 0.235], safety: [2.62, 0.55], roof: [2.4, 0.34] },
  corvette: { board: [2.18, 0.4, 0.33, 0.24], make: [2.1, 0.572, 0.06], team: [1.86, 0.25, 0.05], drivers: [1.86, 0.185], safety: [3.62, 0.8], roof: [2.45, 0.34] },
  mclaren: { board: [3.06, 0.6, 0.34, 0.25], make: [2.05, 0.69, 0.07], team: [2.2, 0.29, 0.05], drivers: [2.2, 0.222], safety: [1.55, 0.67], roof: [2.3, 0.34] },
  vantage: { board: [2.755, 0.5, 0.34, 0.25], make: [2.21, 0.625, 0.085], team: [2.21, 0.515, 0.055], drivers: [2.21, 0.44], safety: [2.5, 0.3], roof: [2.75, 0.34] },
  m4: { board: [1.9, 0.46, 0.34, 0.25], make: [2.62, 0.47, 0.15], team: [2.5, 0.63, 0.07], drivers: [2.6, 0.35], safety: [3.62, 0.86], roof: [2.95, 0.5] },
  mercedes: { board: [2.9, 0.55, 0.34, 0.25], make: [2.36, 0.56, 0.07], team: [2.36, 0.46, 0.05], drivers: [2.36, 0.385], safety: [1.62, 0.715], roof: [2.68, 0.34] },
  ford: { board: [2.02, 0.53, 0.34, 0.25], make: [2.9, 0.5, 0.12], team: [2.88, 0.36, 0.05], drivers: [2.4, 0.775], safety: [1.5, 0.46], roof: [2.62, 0.2] },
  lexus: { board: [1.92, 0.5, 0.34, 0.25], make: [2.46, 0.6, 0.09], team: [2.46, 0.46, 0.06], drivers: [2.46, 0.385], safety: [3.12, 0.68], roof: [2.32, 0.1] },
  porsche: { board: [2.12, 0.4, 0.4, 0.29], make: [2.72, 0.255, 0.085], team: [2.1, 0.6, 0.052], drivers: [2.12, 0.215], safety: [1.62, 0.62], roof: [2.65, 0.5] },
};

export function decalsFor(id: string, gt: boolean, L: number): Decals {
  const base: Decals = gt
    ? { board: [L * 0.46, 0.4, 0.4, 0.29], make: [L * 0.5, 0.105, 0.075], team: [L * 0.48, 0.6, 0.06], drivers: [L * 0.48, 0.695], safety: [L * 0.36, 0.62], roof: [L * 0.56, 0.5] }
    : { board: [L * 0.64, 0.42, 0.4, 0.29], make: [L * 0.45, 0.2, 0.12], team: [L * 0.45, 0.36, 0.06], drivers: [L * 0.42, 0.5], safety: [L * 0.33, 0.5], nose: [L * 0.1, 0.32] };
  return { ...base, ...own[id] };
}

/** Colours a car's own parts have, where they differ from the shared table. */
const finishes: Record<string, Record<string, string>> = {
  ferrari: { rim: "#17181b", caliper: "#b01c22", nut: "#c9ced4" },
  toyota: { rim: "#7d7f8c", caliper: "#1b1c1f", nut: "#3a3b40" },
  aston: { rim: "#8f8d86", caliper: "#26272a", nut: "#c9b45a" },
  cadillac: { rim: "#1d1e21", caliper: "#b9bcc0", nut: "#2b2c30" },
  bmw: { rim: "#141517", caliper: "#b3262b", nut: "#d9cfae" },
  genesis: { rim: "#8f9194", caliper: "#1b1c1f", nut: "#c9ced4" },
  alpine: { rim: "#a9abae", caliper: "#1b1c1f", nut: "#b3202a" },
  peugeot: { rim: "#17181a", caliper: "#c9b994", nut: "#8d9094" },
  oreca: { rim: "#4a4b4d", caliper: "#b3202a", nut: "#2b2c2e" },
  "296": { rim: "#b9bcc0", caliper: "#c8201c", nut: "#c8201c" },
  corvette: { rim: "#1b1c1f", caliper: "#b3121b", nut: "#c9ccd1" },
  mclaren: { rim: "#1c1d20", caliper: "#d9661f", nut: "#c9ccd1" },
  vantage: { rim: "#3a3b3d", caliper: "#8d9094", nut: "#c9ccd0" },
  m4: { rim: "#d9dbdc", caliper: "#c9a227", nut: "#c8102e" },
  mercedes: { rim: "#17181a", caliper: "#1f2023", nut: "#b9945a" },
  ford: { rim: "#b9bdc2", caliper: "#1f2023", nut: "#9aa0a6" },
  lexus: { rim: "#c6c9cc", caliper: "#8f9296", nut: "#c4622a" },
  porsche: { rim: "#7d6a55", caliper: "#1a1b1e", nut: "#b3202a" },
};

export const finishFor = (id: string) => finishes[id];
