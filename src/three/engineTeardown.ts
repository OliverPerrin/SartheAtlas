// Local cover motion inside the engine group. The parent driveline lift is
// unchanged. Illustrative distances, not manufacturer CAD.
// Phase is 0 at exploded <= 0.5, 1 at exploded >= 0.75, unless housings are open.
export const drivelineCoverBand = { start: 0.5, end: 0.75 } as const;

export function engineCoverPhase(exploded: number, sectioned = false) {
  if (sectioned) return 1;
  const span = drivelineCoverBand.end - drivelineCoverBand.start;
  const x = Math.min(
    1,
    Math.max(0, (exploded - drivelineCoverBand.start) / span),
  );
  return x * x * (3 - 2 * x);
}

// Remap a delayed layer so it is seated at phase 0 and fully clear at phase 1.
export function coverLayer(phase: number, delay: number) {
  const span = 1 - delay;
  const x = Math.min(1, Math.max(0, (phase - delay) / span));
  return x * x * (3 - 2 * x);
}
