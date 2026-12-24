// AER1 is little endian. The volume covers x ±2.75 m, y 0–1.6 m,
// |z| 0–1.25 m. The same symmetry plane is used for paths and pressure.
export const pressureSize = [110, 32, 25] as const;
const kinds = ["over", "side", "under", "wing", "tip", "inlet", "wheel"] as const;
export type Streamline = {
  kind: (typeof kinds)[number];
  points: Float32Array;
  speed: Float32Array;
  time: Float32Array;
};
export type AirStudy = { lines: Streamline[]; pressure: Uint8Array<ArrayBuffer> };

export function decodeAir(buffer: ArrayBuffer): AirStudy {
  const data = new DataView(buffer);
  const count = data.getUint16(4, true);
  if (data.getUint32(0) !== 0x41455231 || !count || count > 160) throw Error("Invalid tunnel file");
  const lines: Streamline[] = [];
  let at = 6;
  for (let j = 0; j < count; j++) {
    const kind = kinds[data.getUint8(at++)];
    const n = data.getUint16(at, true);
    at += 2;
    if (!kind || n < 2 || n > 400) throw Error("Invalid path");
    const points = new Float32Array(n * 3);
    const speed = new Float32Array(n);
    const time = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const k = i * 3;
      for (let axis = 0; axis < 3; axis++, at += 2) points[k + axis] = data.getInt16(at, true) / 1000;
      speed[i] = data.getUint8(at++) / 100;
      if (!speed[i]) throw Error("Invalid speed");
      if (!i) continue;
      const ds = Math.hypot(
        points[k] - points[k - 3],
        points[k + 1] - points[k - 2],
        points[k + 2] - points[k - 1],
      );
      time[i] = time[i - 1] + (2 * ds) / (speed[i] + speed[i - 1]);
    }
    lines.push({ kind, points, speed, time });
    if (points[2] > 0) {
      const other = points.slice();
      for (let i = 2; i < other.length; i += 3) other[i] *= -1;
      lines.push({ kind, points: other, speed, time });
    }
  }
  const pressure = new Uint8Array(buffer, at);
  if (pressure.length !== pressureSize.reduce((a, b) => a * b, 1)) throw Error("Invalid pressure volume");
  return { lines, pressure };
}

export async function loadAir(id: string, signal: AbortSignal) {
  const response = await fetch(`${import.meta.env?.BASE_URL ?? "/"}air/${id}.air.gz`, { signal });
  if (!response.ok) throw Error("Missing tunnel file");
  const raw = await response.arrayBuffer();
  const bytes = new Uint8Array(raw);
  if (bytes[0] !== 31 || bytes[1] !== 139) return decodeAir(raw);
  const stream = new Blob([raw]).stream().pipeThrough(new DecompressionStream("gzip"));
  return decodeAir(await new Response(stream).arrayBuffer());
}
