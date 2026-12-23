import { useEffect, useRef, useState } from "react";
import { Sunrise, Sunset } from "lucide-react";
import {
  goToRaceHour,
  onRaceHour,
  phaseInfo,
  phaseOf,
  raceHour,
  raceHourInLeMans,
  setRaceHour,
  useRaceMinute,
} from "../data/racePhase.ts";
import { clockText, dayGradient, SUNRISE, SUNSET } from "../data/sky.ts";
import { phaseIcon } from "./phaseIcon.ts";
import "./DayClock.css";

const gradient = dayGradient();
const at = (race: number) => `${((race / 24) * 100).toFixed(3)}%`;
/** Every hour has a tick. Every fourth is named, or on a phone every sixth. */
const hours = Array.from({ length: 25 }, (_, i) => i);

/** Puts the needle of a line at an hour. */
export function placeHour(element: HTMLElement | null, race: number) {
  element?.style.setProperty("--x", at(race));
}

/** The needle follows the site's clock without re-rendering anything. */
function useNeedle() {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const move = () => placeHour(ref.current, raceHour());
    move();
    return onRaceHour(move);
  }, []);
  return ref;
}

/** "Night, hour 7 of 24": the hour being run, so the first one is 1. */
const running = (race: number) => `${phaseInfo[phaseOf(race)].label}, hour ${Math.min(24, Math.floor(race) + 1)} of 24`;

/** The 24 hours as a line in the colours of the sky, with ticks and a needle. */
export function HourScale() {
  return (
    <>
      <i className="hour-sky" style={{ background: gradient }} />
      {hours.map((hour) => (
        <i key={hour} className={hour % 4 ? "hour-tick" : "hour-tick long"} style={{ left: at(hour) }} />
      ))}
      <i className="hour-needle" />
    </>
  );
}

const keys: Record<string, number> = {
  ArrowRight: 0.25,
  ArrowUp: 0.25,
  ArrowLeft: -0.25,
  ArrowDown: -0.25,
  PageUp: 2,
  PageDown: -2,
};

/** The same line as a control: press or drag anywhere on it. */
export function HourLine({ named = true }: { named?: boolean }) {
  const line = useNeedle();
  const race = useRaceMinute();
  return (
    <div className={`hour-line${named ? " named" : ""}`} ref={line}>
      <HourScale />
      <output className="hour-tip" aria-hidden="true">
        {clockText(race)}
      </output>
      <input
        type="range"
        min={0}
        max={24}
        step={0.01}
        value={race}
        aria-label="Time of day"
        aria-valuetext={`${clockText(race)}, ${running(race).toLowerCase()}`}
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
      {named && (
        <div className="hour-names" aria-hidden="true">
          {hours
            .filter((hour) => hour % 4 === 0 || hour % 6 === 0)
            .map((hour) => (
              <span key={hour} data-every={hour % 4 ? "6" : hour % 6 ? "4" : "all"} style={{ left: at(hour) }}>
                {clockText(hour).slice(0, 2)}
              </span>
            ))}
          <span className="hour-sun" style={{ left: at(SUNSET) }}>
            <Sunset size={14} strokeWidth={1.5} />
          </span>
          <span className="hour-sun" style={{ left: at(SUNRISE) }}>
            <Sunrise size={14} strokeWidth={1.5} />
          </span>
        </div>
      )}
    </div>
  );
}

/** The race clock across the foot of the hero. */
export default function DayClock() {
  const race = useRaceMinute();
  return (
    <section className="day-clock" aria-label="Race clock">
      <p className="day-read">
        <strong>{clockText(race)}</strong>
        <span>{running(race)}</span>
      </p>
      <HourLine />
      <LocalTime />
    </section>
  );
}

function LocalTime() {
  return (
    <button className="day-now" onClick={() => goToRaceHour(raceHourInLeMans())}>
      Jump to local time
    </button>
  );
}

/** One line of it, for pictures that take their light from the clock. */
export function DayStrip({ className = "" }: { className?: string }) {
  const race = useRaceMinute();
  return (
    <div className={`day-strip ${className}`} role="group" aria-label="Time of day">
      <p>
        <b>{clockText(race)}</b> {phaseInfo[phaseOf(race)].label}
      </p>
      <HourLine named={false} />
    </div>
  );
}

/** The time in the bar; it opens the line. */
export function DayDial() {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const race = useRaceMinute();
  const phase = phaseOf(race);
  const Icon = phaseIcon[phase];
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
    <div className="day-dial" ref={root}>
      <button
        className="day-dial-button"
        aria-expanded={open}
        aria-label={`Time of day: ${clockText(race)}, ${phaseInfo[phase].label.toLowerCase()}`}
        onClick={() => setOpen(!open)}
      >
        <Icon size={16} strokeWidth={1.75} aria-hidden="true" />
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

/** Clock, line and link in one column, for the bar and the menu. */
export function DayPanel() {
  const race = useRaceMinute();
  return (
    <div className="day-panel">
      <p className="day-read">
        <strong>{clockText(race)}</strong>
        <span>{running(race)}</span>
      </p>
      <HourLine />
      <LocalTime />
    </div>
  );
}
