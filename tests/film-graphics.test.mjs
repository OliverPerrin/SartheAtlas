import assert from "node:assert/strict";
import { test } from "node:test";
import { captionAt } from "../src/data/filmGraphics.ts";
import graphics from "../src/data/filmGraphics.json" with { type: "json" };
import { entries } from "../src/data/entries.ts";
import { filmHour, FILM_LENGTH } from "../src/data/raceFilm.ts";

test("the captions count from the start to the flag", () => {
  assert.deepEqual([captionAt(0).lap, captionAt(0).left], [1, "24:00"]);
  assert.deepEqual([captionAt(24).lap, captionAt(24).left], [387, "00:00"]);
  assert.equal(captionAt(12.25).left, "11:45");
  let last = 0;
  for (let t = 0; t < FILM_LENGTH; t += 0.1) {
    const { lap } = captionAt(filmHour(t));
    assert.ok(lap >= last);
    last = lap;
  }
});

test("every car named in the film is on the entry list, and gaps are ones cars can race at", () => {
  for (const [name, shot] of Object.entries(graphics)) {
    for (const number of shot.cars) assert.ok(entries.some((e) => e.number === number), `${name}: ${number}`);
    for (const gap of shot.gap ?? []) assert.ok(gap > 0.05 && gap < 5, `${name}: ${gap}`);
  }
});
