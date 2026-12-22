import type { ClassName } from "./cars.ts";

/** Seconds between the three cars on the circuit page, so they start spread
 *  around the lap. Shared by the map, the scale model and the lap scrubber. */
export const lapGaps: Record<ClassName, number> = { Hypercar: 70, LMP2: 35, LMGT3: 0 };
