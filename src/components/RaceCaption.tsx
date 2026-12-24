import { useSyncExternalStore } from "react";
import type { CSSProperties } from "react";
import { classInfo } from "../data/cars.ts";
import { captionAt } from "../data/filmGraphics.ts";
import type { Caption } from "../data/filmGraphics.ts";
import { onRaceHour, raceHour } from "../data/racePhase.ts";
import "./RaceCaption.css";

/** As text, so that the page draws again only when a word of it changes. */
const now = () => JSON.stringify(captionAt(raceHour()));
const atStart = JSON.stringify(captionAt(0));

/**
 * The race's own graphics over its film: the lap, the time to the flag, and the
 * two cars in the picture with the gap between them. Real type over the film,
 * not a part of it, so it is as sharp as the page.
 */
export default function RaceCaption() {
  const caption: Caption = JSON.parse(useSyncExternalStore(onRaceHour, now, () => atStart));
  const { lap, laps, left, cars, gap, replay } = caption;
  return (
    <aside className="race-caption" aria-hidden="true">
      <p className={`race-replay${replay ? " on" : ""}`}>Replay</p>
      <dl>
        <div>
          <dt>Lap</dt>
          <dd>
            {lap}
            <small> / {laps}</small>
          </dd>
        </div>
        <div>
          <dt>To the flag</dt>
          <dd>{left}</dd>
        </div>
      </dl>
      <ol>
        {cars.map((car, i) => (
          <li key={car.number} style={{ "--cls": classInfo[car.cls].color } as CSSProperties}>
            <b>{car.number}</b>
            <span>{car.name}</span>
            {i > 0 && gap && <output>{gap}</output>}
          </li>
        ))}
      </ol>
    </aside>
  );
}
