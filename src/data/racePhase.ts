import { useSyncExternalStore } from "react";
import { cssRGB, hourTint, RACE_START, wallClock } from "./sky.ts";

/**
 * The site's one clock: a race hour from 0 (16:00) to 24 (16:00 next day).
 * Everything that changes with the light reads it, either as an hour or as one
 * of the four named lights.
 */
export type Phase = "day" | "dusk" | "night" | "dawn";

export const phases: Phase[] = ["day", "dusk", "night", "dawn"];

export const phaseInfo: Record<Phase, { label: string; hour: number; line: string }> = {
  day: { label: "Day", hour: 0, line: "The start, in full sun" },
  dusk: { label: "Dusk", hour: 5.1, line: "Low sun, lamps on" },
  night: { label: "Night", hour: 10.5, line: "Floodlights and headlamps" },
  dawn: { label: "Dawn", hour: 15, line: "Sun up, nine hours left" },
};

/** Where each light begins and ends, in race hours. */
export const phaseSpans: { phase: Phase; from: number; to: number }[] = [
  { phase: "day", from: 0, to: 4.25 },
  { phase: "dusk", from: 4.25, to: 6.5 },
  { phase: "night", from: 6.5, to: 13.25 },
  { phase: "dawn", from: 13.25, to: 15.5 },
  { phase: "day", from: 15.5, to: 24 },
];

export const phaseOf = (race: number): Phase =>
  phaseSpans.find((span) => race < span.to)?.phase ?? "day";

/** Cars run their lamps all race; these are the phases where they light the road. */
export const isDark = (phase: Phase) => phase === "night" || phase === "dusk";

/** The race hour that matches the time in Le Mans now. */
export function raceHourInLeMans(date = new Date()) {
  const parts = new Intl.DateTimeFormat("en-GB", {
    hour: "numeric",
    minute: "numeric",
    hourCycle: "h23",
    timeZone: "Europe/Paris",
  }).formatToParts(date);
  const part = (type: string) => Number(parts.find((p) => p.type === type)?.value ?? 0);
  return (part("hour") + part("minute") / 60 - RACE_START + 24) % 24;
}

export const phaseInLeMans = (date = new Date()): Phase => phaseOf(raceHourInLeMans(date));

const browser = typeof window !== "undefined";
let hour = browser ? raceHourInLeMans() : 0;
let phase: Phase = phaseOf(hour);
let frame = 0;
/** When someone last moved the clock themselves, and whether they ever have. */
let hand = -Infinity;
const listeners = new Set<() => void>();
const reduced = () => browser && matchMedia("(prefers-reduced-motion: reduce)").matches;

let shown = -1;
function paint() {
  if (typeof document === "undefined") return;
  const root = document.documentElement;
  root.dataset.phase = phase;
  // The interface's tint moves in steps too small to see, so a drag does not
  // restyle the page on every frame.
  const step = Math.round(hour * 6);
  if (step === shown) return;
  shown = step;
  const tint = hourTint(hour);
  root.style.setProperty("--hour", cssRGB(tint));
  root.style.setProperty("--hour-soft", cssRGB(tint, 0.1));
}

function put(next: number) {
  hour = Math.min(24, Math.max(0, next));
  phase = phaseOf(hour);
  paint();
  listeners.forEach((listener) => listener());
}

function stop() {
  cancelAnimationFrame(frame);
  frame = 0;
}

export const raceHour = () => hour;
export const currentPhase = () => phase;
export const handAt = () => hand;

/** Moves the clock at once, as when it is dragged. */
export function setRaceHour(next: number) {
  stop();
  hand = performance.now();
  put(next);
}

/** The clock carried by something that plays: the film. */
export const driveRaceHour = (next: number) => {
  if (!frame) put(next);
};

/** What played has gone. Unless someone chose the hour, it is that of Le Mans again. */
export function releaseRaceHour() {
  stop();
  if (hand === -Infinity) put(raceHourInLeMans());
}

/** Runs the clock to an hour, so the light travels there instead of cutting. */
export function goToRaceHour(next: number) {
  stop();
  const from = hour,
    distance = next - from;
  hand = performance.now();
  if (reduced() || Math.abs(distance) < 0.02) return put(next);
  const time = 900 + Math.min(1, Math.abs(distance) / 12) * 1500;
  const start = performance.now();
  const tick = (now: number) => {
    const t = Math.min(1, (now - start) / time);
    hand = now;
    put(from + distance * (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2));
    frame = t < 1 ? requestAnimationFrame(tick) : 0;
  };
  frame = requestAnimationFrame(tick);
}

/** By day the clock goes to whichever end of the race is nearer. */
export const setPhase = (next: Phase) =>
  goToRaceHour(next === "day" && hour > 12 ? 20 : phaseInfo[next].hour);

/** Lets the hours run by, day into night and round again, until someone sets
 * the clock or `false` stops it. */
export function cycleRace(on: boolean) {
  stop();
  if (!on || reduced()) return;
  let last = performance.now();
  const tick = (now: number) => {
    put((hour + (Math.min(100, now - last) / 1000) * 0.48) % 24);
    last = now;
    frame = requestAnimationFrame(tick);
  };
  frame = requestAnimationFrame(tick);
}

export function onRaceHour(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

paint();

export const usePhase = () =>
  useSyncExternalStore(onRaceHour, () => phase, () => "day" as Phase);
/** The hour, to the minute: for text, not for drawing. */
export const useRaceMinute = () =>
  useSyncExternalStore(onRaceHour, () => Math.round(hour * 60) / 60, () => 0);
export { wallClock };
