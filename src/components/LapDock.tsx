import { useEffect, useId, useMemo, useRef, useState } from "react";
import type { CSSProperties } from "react";
import { Gauge, Pause, Play, Video } from "lucide-react";
import type { ClassName } from "../data/cars.ts";
import { speedAt, speedModel } from "../data/lapModel.ts";
import type { LapStore } from "../data/lapStore.ts";
import { lapTargets, sections } from "../data/track.ts";
import type { TrackGeo } from "../data/trackGeo.ts";
import type { ColorMode } from "../three/TrackScene.tsx";
import { namedCorners } from "./TrackMap.tsx";
import { speedColour } from "./speedColour.ts";
import "./LapDock.css";

/** Where a followed car is seen from: a helicopter, a camera towed behind it, or its driver's seat. */
export type Ride = "above" | "behind" | "cockpit";
const RIDES: [Ride, string][] = [
  ["above", "Above"],
  ["behind", "Behind"],
  ["cockpit", "Cockpit"],
];
const STEPS = 420;
const TOP = 345; // km/h at the top of the trace

/**
 * The lap as one line: speed against distance, in the colours of the lap's six
 * parts. It is also the way to move the car: drag anywhere along it.
 */
export default function LapDock({
  track,
  store,
  follow,
  mode,
  onMode,
  playing,
  onPlaying,
  timeScale,
  onTimeScale,
  chasing,
  onChase,
  ride,
  onRide,
  corner,
  onScrub,
}: {
  track: TrackGeo;
  store: LapStore;
  follow: ClassName;
  mode: ColorMode;
  onMode: (mode: ColorMode) => void;
  playing: boolean;
  onPlaying: (playing: boolean) => void;
  timeScale: number;
  onTimeScale: (scale: number) => void;
  chasing: boolean;
  onChase: (chase: boolean) => void;
  /** Where the ride is seen from; null where there is only one way. */
  ride: Ride | null;
  onRide: (ride: Ride) => void;
  corner: string | null;
  onScrub: (fraction: number) => void;
}) {
  const id = useId();
  const model = speedModel(track, follow);
  const trace = useRef<HTMLDivElement>(null);
  const range = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState<number | null>(null);

  // The playhead moves without rendering anything.
  useEffect(() => {
    const move = () => {
      const tick = store.getSnapshot();
      if (!tick || !range.current) return;
      trace.current?.style.setProperty("--f", tick.fraction.toFixed(4));
      range.current.value = String(tick.fraction);
      const part = sections.find((s) => tick.fraction >= s.from && tick.fraction < s.to);
      range.current.setAttribute(
        "aria-valuetext",
        `${((tick.fraction * track.length) / 1000).toFixed(1)} kilometres, ${part?.name ?? ""}, ${Math.round(tick.speed)} kilometres an hour`,
      );
    };
    move();
    return store.subscribe(move);
  }, [store, track]);

  const parts = useMemo(() => {
    const height = (f: number) => 100 - Math.min(1, (speedAt(model, Math.min(f, 0.99999)) * 3.6) / TOP) * 100;
    return sections.map((section) => {
      const from = Math.floor(section.from * STEPS),
        to = Math.ceil(section.to * STEPS);
      const points: string[] = [];
      for (let i = from; i <= to; i++) {
        const f = Math.min(section.to, Math.max(section.from, i / STEPS));
        points.push(`${(f * 1000).toFixed(1)} ${height(f).toFixed(1)}`);
      }
      return {
        section,
        line: `M${points.join("L")}`,
        area: `M${(section.from * 1000).toFixed(1)} 100L${points.join("L")}L${(section.to * 1000).toFixed(1)} 100Z`,
      };
    });
  }, [model]);
  const speeds = useMemo(
    () =>
      Array.from({ length: 71 }, (_, i) => ({
        at: i / 70,
        colour: speedColour(speedAt(model, Math.min(0.99999, i / 70)) * 3.6),
      })),
    [model],
  );
  const corners = useMemo(() => {
    const seen = new Set<string>();
    let last = -1;
    let lastOnPhone = -1;
    return track.corners.flatMap((c) => {
      if (!namedCorners.includes(c.number) || seen.has(c.name)) return [];
      seen.add(c.name);
      const close = c.fraction - last < 0.022;
      const tight = c.fraction - lastOnPhone < 0.07;
      if (!close) last = c.fraction;
      if (!tight) lastOnPhone = c.fraction;
      return [{ ...c, close, tight }];
    });
  }, [track]);

  const drawing = (
    <svg viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">
      {parts.map(({ section, line, area }) => (
        <g key={section.id} style={{ "--c": mode === "speed" ? `url(#${id}speed)` : section.color } as CSSProperties}>
          <path className="dock-area" d={area} />
          <path className="dock-line" d={line} />
        </g>
      ))}
    </svg>
  );
  const overSpeed = over === null ? 0 : Math.round(speedAt(model, over) * 3.6);

  return (
    <div className="dock" role="group" aria-label="Lap playback">
      <button className="dock-play" aria-label={playing ? "Pause the lap" : "Play the lap"} onClick={() => onPlaying(!playing)}>
        {playing ? <Pause size={18} fill="currentColor" /> : <Play size={18} fill="currentColor" />}
      </button>
      <div
        className="dock-trace"
        ref={trace}
        onPointerMove={(event) => {
          const box = event.currentTarget.getBoundingClientRect();
          setOver(Math.min(0.9999, Math.max(0, (event.clientX - box.left) / box.width)));
        }}
        onPointerLeave={() => setOver(null)}
      >
        <svg width="0" height="0" aria-hidden="true">
          <defs>
            <linearGradient id={`${id}speed`} gradientUnits="userSpaceOnUse" x1="0" x2="1000" y1="0" y2="0">
              {speeds.map(({ at, colour }) => (
                <stop key={at} offset={at} stopColor={colour} />
              ))}
            </linearGradient>
          </defs>
        </svg>
        <div className="dock-rest">{drawing}</div>
        <div className="dock-done">{drawing}</div>
        <div className="dock-corners" aria-hidden="true">
          {corners.map((c) => (
            <span
              key={c.number}
              className={`${corner === c.name ? "on" : ""}${c.close ? " close" : ""}${c.tight ? " tight" : ""}`}
              style={{ left: `${c.fraction * 100}%` }}
            >
              {c.number}
            </span>
          ))}
        </div>
        <i className="dock-head" style={{ "--cls": lapTargets[follow].color } as CSSProperties} />
        <input
          ref={range}
          type="range"
          min={0}
          max={0.9999}
          step={0.0005}
          defaultValue={0}
          aria-label="Position on the lap"
          onInput={(event) => onScrub(Number(event.currentTarget.value))}
        />
        {over !== null && (
          <span className="dock-tip" style={{ left: `${Math.min(94, Math.max(6, over * 100))}%` }}>
            <b>{overSpeed} km/h</b> {((over * track.length) / 1000).toFixed(1)} km
          </span>
        )}
      </div>
      <div className={`dock-tools${chasing && ride ? " riding" : ""}`}>
        <div className="seg small" role="group" aria-label="Playback speed">
          {[1, 4, 16].map((scale) => (
            <button
              key={scale}
              aria-pressed={timeScale === scale}
              aria-label={scale === 1 ? "Real time" : `${scale} times real time`}
              onClick={() => onTimeScale(scale)}
            >
              {scale}×
            </button>
          ))}
        </div>
        <button className="btn small dock-colours" aria-pressed={mode === "speed"} onClick={() => onMode(mode === "speed" ? "sections" : "speed")}>
          <Gauge size={16} /> <span>Speed colours</span>
        </button>
        <button className="btn small dock-along" aria-label="Ride along" aria-pressed={chasing} onClick={() => onChase(!chasing)}>
          <Video size={16} /> <span>Ride along</span>
        </button>
        {chasing && ride && (
          <div className="seg small dock-ride" role="group" aria-label="Where to ride">
            {RIDES.map(([id, name]) => (
              <button key={id} aria-pressed={ride === id} onClick={() => onRide(id)}>
                {name}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
