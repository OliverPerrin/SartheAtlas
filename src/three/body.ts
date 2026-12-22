import * as THREE from "three";
import { BodyProfile } from "../data/bodyProfile.ts";
export { V } from "../data/bodyProfile.ts";
export type { BodySpec, Keys } from "../data/bodyProfile.ts";

/**
 * A car reduced to its dimensions: a smooth hull of roughly the right shape.
 * The modelled exteriors are built to it, and the internals, lights, airflow
 * and callouts are placed from it.
 */
export class Body extends BodyProfile {
  // Surface point for placing details. side = 1 (+z) or -1 (−z).
  pointAt(t: number, v: number, side = 1) {
    const s = this.section(t);
    let i = 0;
    while (i < s.length - 2 && s[i + 1][2] < v) i++;
    const a = s[i],
      b = s[i + 1];
    const k = (v - a[2]) / Math.max(1e-6, b[2] - a[2]);
    const z = a[0] + (b[0] - a[0]) * k;
    const y = a[1] + (b[1] - a[1]) * k;
    return new THREE.Vector3(this.x(t), y, z * side);
  }
  // A point just off the skin, along the true surface normal.
  surfaceAt(t: number, v: number, side = 1, lift = 0.003) {
    const point = this.pointAt(t, v, side);
    const dt = this.pointAt(Math.min(1, t + 0.003), v, side).sub(
      this.pointAt(Math.max(0, t - 0.003), v, side),
    );
    const dv = this.pointAt(t, Math.min(1, v + 0.008), side).sub(
      this.pointAt(t, Math.max(0, v - 0.008), side),
    );
    const normal = dv.cross(dt).normalize().multiplyScalar(side);
    return point.addScaledVector(normal, lift);
  }
}
