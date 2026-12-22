import { test } from "node:test";
import assert from "node:assert/strict";
import { coverLayer, drivelineCoverBand, engineCoverPhase } from "../src/three/engineTeardown.ts";

test("engine covers finish the driveline band and open housings force full lift", () => {
  assert.equal(engineCoverPhase(0, false), 0);
  assert.equal(engineCoverPhase(drivelineCoverBand.start, false), 0);
  assert.equal(engineCoverPhase(drivelineCoverBand.end, false), 1);
  assert.equal(engineCoverPhase(1, false), 1);
  assert.equal(engineCoverPhase(0, true), 1);
  assert.equal(engineCoverPhase(0.2, true), 1);
  const mid = engineCoverPhase(0.625, false);
  assert.ok(mid > 0.45 && mid < 0.55, `smoothstep midpoint ${mid}`);
  assert.ok(engineCoverPhase(0.56, false) < engineCoverPhase(0.7, false));
});

test("delayed cover layers are seated at 0, fully clear at 1 and leave in order", () => {
  for (const delay of [0, 0.05, 0.1, 0.25]) {
    assert.equal(coverLayer(0, delay), 0, `delay ${delay}`);
    assert.equal(coverLayer(delay, delay), 0, `delay ${delay}`);
    assert.equal(coverLayer(1, delay), 1, `delay ${delay}`);
  }
  assert.ok(coverLayer(0.5, 0) > coverLayer(0.5, 0.25));
});
