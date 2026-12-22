import { useEffect, useId, useRef, useState } from "react";
import type { ReactNode, RefObject } from "react";
import { Pause, Play } from "lucide-react";
import {
  goToRaceHour,
  onRaceHour,
  phaseInfo,
  phaseOf,
  phaseSpans,
  raceHour,
  raceHourInLeMans,
  runRace,
  setRaceHour,
  useRaceMinute,
  useRaceRunning,
} from "../data/racePhase.ts";
import { clockText, cssRGB, dayGradient, hourTint, sunHeight, SUNRISE, SUNSET } from "../data/sky.ts";
import { useLeMansTime } from "../motion.ts";
import { phaseIcon } from "./phaseIcon.ts";
import "./DayClock.css";

/** Where the horizon sits in the drawing, in percent from the top. */
const HORIZON = 68;
const rise = (height: number) =>
  height > 0
    ? HORIZON - (height / 65.3) * (HORIZON - 6)
    : HORIZON - (height / 18.9) * (94 - HORIZON);

const curve = (() => {
  const points = Array.from({ length: 145 }, (_, i) => {
    const race = i / 6;
    return `${((race / 24) * 1000).toFixed(1)} ${rise(sunHeight(race)).toFixed(2)}`;
  });
  return `M${points.join("L")}`;
})();
const gradient = dayGradient();

/** Puts the sun (or, once it has set, the moon) at its place on the path. */
export function placeSun(element: HTMLElement | null, race: number) {
  if (!element) return;
  const height = sunHeight(race);
  element.style.setProperty("--x", `${((race / 24) * 100).toFixed(3)}%`);
  element.style.setProperty("--y", `${rise(height).toFixed(2)}%`);
  element.style.setProperty("--sun", cssRGB(hourTint(race)));
  const body = height > -0.9 ? "sun" : "moon";
  if (element.dataset.body !== body) element.dataset.body = body;
}

/** The sun's height over the circuit across the race, with the sun on it. */
export function SunPath({
  pathRef,
  children,
  className = "",
}: {
  pathRef: RefObject<HTMLDivElement | null>;
  children?: ReactNode;
  className?: string;
}) {
  const id = useId();
  return (
    <div className={`sun-path ${className}`} ref={pathRef}>
      <svg viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">
        <defs>
          <linearGradient id={`${id}up`} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor="#ffe3a3" stopOpacity="0.34" />
            <stop offset="0.68" stopColor="#ff9445" stopOpacity="0.1" />
          </linearGradient>
          <linearGradient id={`${id}down`} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0.68" stopColor="#5a82ff" stopOpacity="0.1" />
            <stop offset="1" stopColor="#5a82ff" stopOpacity="0.4" />
          </linearGradient>
          <clipPath id={`${id}a`}>
            <rect width="1000" height={HORIZON} />
          </clipPath>
          <clipPath id={`${id}b`}>
            <rect y={HORIZON} width="1000" height={100 - HORIZON} />
          </clipPath>
        </defs>
        <path d={`${curve}L1000 ${HORIZON}L0 ${HORIZON}Z`} fill={`url(#${id}up)`} clipPath={`url(#${id}a)`} />
        <path d={`${curve}L1000 ${HORIZON}L0 ${HORIZON}Z`} fill={`url(#${id}down)`} clipPath={`url(#${id}b)`} />
        <path className="sun-path-horizon" d={`M0 ${HORIZON}H1000`} />
        <path className="sun-path-line" d={curve} />
      </svg>
      <i className="sun-body" aria-hidden="true">
        <img src={`${import.meta.env.BASE_URL}hero/moon-small.webp`} alt="" width={96} height={96} />
      </i>
      {children}
    </div>
  );
}

/** The sun follows the site's clock without re-rendering anything. */
export function useSun() {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const move = () => placeSun(ref.current, raceHour());
    move();
    return onRaceHour(move);
  }, []);
  return ref;
}

const keys: Record<string, number> = {
  ArrowRight: 0.25,
  ArrowUp: 0.25,
  ArrowLeft: -0.25,
  ArrowDown: -0.25,
  PageUp: 2,
  PageDown: -2,
};
const spoken = (race: number) => {
  const hours = Math.floor(race),
    minutes = Math.round((race - hours) * 60);
  return `${hours} h ${String(minutes).padStart(2, "0")}`;
};

/** The drawing itself is the control: a range input laid over the path. */
function HourRange({ race }: { race: number }) {
  return (
    <input
      type="range"
      className="sun-range"
      min={0}
      max={24}
      step={0.01}
      value={race}
      aria-label="Time of day"
      aria-valuetext={`${clockText(race)}, ${phaseInfo[phaseOf(race)].label.toLowerCase()}, ${spoken(race)} into the race`}
      onChange={(event) => setRaceHour(Number(event.target.value))}
      onKeyDown={(event) => {
        const step = keys[event.key];
        if (step) setRaceHour(race + step);
        else if (event.key === "Home") setRaceHour(0);
        else if (event.key === "End") setRaceHour(24);
        else return;
        event.preventDefault();
      }}
    />
  );
}

/** The path as a control: drag the sun, or pick a light by name. */
export function DayTimeline({ ticks = 2 }: { ticks?: 2 | 4 | 6 }) {
  const sun = useSun();
  const race = useRaceMinute();
  return (
    <div className="day-timeline">
      <SunPath pathRef={sun}>
        <span className="sun-mark" style={{ left: `${(SUNSET / 24) * 100}%` }}>
          <b>{clockText(SUNSET)}</b> <span>sunset</span>
        </span>
        <span className="sun-mark rise" style={{ left: `${(SUNRISE / 24) * 100}%` }}>
          <b>{clockText(SUNRISE)}</b> <span>sunrise</span>
        </span>
        <HourRange race={race} />
      </SunPath>
      <div className="day-zones" role="group" aria-label="Jump to a light" style={{ background: gradient }}>
        {phaseSpans.map((span, i) => {
          const Icon = phaseIcon[span.phase];
          const { label } = phaseInfo[span.phase];
          const at = i === 4 ? 20 : phaseInfo[span.phase].hour;
          return (
            <button
              key={i}
              className={`zone-${span.phase}`}
              style={{ left: `${(span.from / 24) * 100}%`, width: `${((span.to - span.from) / 24) * 100}%` }}
              aria-pressed={race >= span.from && race < span.to}
              aria-label={`${label}, ${clockText(at)}`}
              title={`${label}, ${clockText(at)}`}
              onClick={() => goToRaceHour(at)}
            >
              <Icon size={14} aria-hidden="true" />
              <span>{label}</span>
            </button>
          );
        })}
      </div>
      <div className="day-ticks" aria-hidden="true">
        {Array.from({ length: 24 / ticks + 1 }, (_, i) => (
          <span key={i} style={{ left: `${((i * ticks) / 24) * 100}%` }}>
            {clockText(i * ticks).slice(0, 2)}
          </span>
        ))}
      </div>
    </div>
  );
}

function RunButton({ className = "" }: { className?: string }) {
  const running = useRaceRunning();
  return (
    <button
      className={`day-run ${className}`}
      aria-label={running ? "Stop the clock" : "Run the 24 hours"}
      onClick={() => runRace(!running)}
    >
      {running ? <Pause size={18} fill="currentColor" /> : <Play size={18} fill="currentColor" />}
      <span>{running ? "Stop the clock" : "Run the 24 hours"}</span>
    </button>
  );
}

function NowButton() {
  const time = useLeMansTime(false);
  return (
    <button className="day-now" onClick={() => goToRaceHour(raceHourInLeMans())}>
      <i aria-hidden="true" />
      <span>Now in Le Mans</span> <b>{time ?? "--:--"}</b>
    </button>
  );
}

/** The large instrument under the hero. */
export default function DayClock() {
  const race = useRaceMinute();
  const phase = phaseOf(race);
  return (
    <section className="day-clock" aria-label="The light through the race">
      <div className="day-read">
        <strong>{clockText(race)}</strong>
        <span>
          <b>{phaseInfo[phase].label}</b> {spoken(race)} into the race
        </span>
      </div>
      <DayTimeline />
      <div className="day-actions">
        <RunButton />
        <NowButton />
      </div>
    </section>
  );
}

/** One line of it, for pictures that take their light from the clock. */
export function DayStrip({ className = "" }: { className?: string }) {
  const sun = useSun();
  const race = useRaceMinute();
  const running = useRaceRunning();
  const phase = phaseOf(race);
  return (
    <div className={`day-strip ${className}`} role="group" aria-label="Time of day">
      <button aria-label={running ? "Stop the clock" : "Run the 24 hours"} onClick={() => runRace(!running)}>
        {running ? <Pause size={15} fill="currentColor" /> : <Play size={15} fill="currentColor" />}
      </button>
      <SunPath pathRef={sun}>
        <HourRange race={race} />
      </SunPath>
      <p>
        <b>{clockText(race)}</b> {phaseInfo[phase].label}
      </p>
    </div>
  );
}

/** The same clock in the header: a small dial that opens the timeline. */
export function DayDial({ className = "" }: { className?: string }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const sun = useSun();
  const race = useRaceMinute();
  const phase = phaseOf(race);
  useEffect(() => {
    if (!open) return;
    const onDown = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setOpen(false);
      root.current?.querySelector("button")?.focus();
    };
    addEventListener("pointerdown", onDown);
    addEventListener("keydown", onKey);
    return () => {
      removeEventListener("pointerdown", onDown);
      removeEventListener("keydown", onKey);
    };
  }, [open]);
  return (
    <div className={`day-dial ${className}`} ref={root}>
      <button
        className="day-dial-button"
        aria-expanded={open}
        aria-label={`Time of day: ${clockText(race)}, ${phaseInfo[phase].label.toLowerCase()}`}
        onClick={() => setOpen(!open)}
      >
        <SunPath pathRef={sun} className="mini" />
        <b>{clockText(race)}</b>
      </button>
      {open && (
        <div className="day-pop">
          <DayPanel />
        </div>
      )}
    </div>
  );
}

/** Clock, timeline and actions in one column, for the header and the menu. */
export function DayPanel() {
  const race = useRaceMinute();
  const phase = phaseOf(race);
  return (
    <div className="day-panel">
      <div className="day-read">
        <strong>{clockText(race)}</strong>
        <span>
          <b>{phaseInfo[phase].label}</b> {phaseInfo[phase].line}
        </span>
      </div>
      <DayTimeline ticks={4} />
      <div className="day-actions">
        <RunButton />
        <NowButton />
      </div>
    </div>
  );
}
