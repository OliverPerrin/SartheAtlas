import { versioned } from "./files.ts";

/**
 * The race in fifteen shots, start to flag: the picture behind the home page.
 * tools/film renders it. Its clock runs straight through each shot, so a time
 * in the film is an hour of the race and back.
 */
export const SHOT = 4.5; // seconds

const shots: { name: string; from: number; to: number }[] = [
  { name: "pits", from: 0, to: 2.2 },
  { name: "chicane", from: 2.2, to: 4.3 },
  { name: "sunset", from: 4.3, to: 5.85 },
  { name: "dusk", from: 5.85, to: 6.9 },
  // Rain at last light, and into the night.
  { name: "tail", from: 6.9, to: 7.7 },
  { name: "glow", from: 7.7, to: 9 },
  { name: "straight", from: 9, to: 11 },
  { name: "floodlit", from: 11, to: 13.2 },
  { name: "dawn", from: 13.2, to: 15.2 },
  { name: "esses", from: 15.2, to: 17.2 },
  // And again in the morning, under a grey sky.
  { name: "spray", from: 17.2, to: 18.2 },
  { name: "screen", from: 18.2, to: 18.9 },
  { name: "wake", from: 18.9, to: 19.5 },
  { name: "above", from: 19.5, to: 20.3 },
  { name: "flag", from: 20.3, to: 24 },
];
export const FILM_LENGTH = shots.length * SHOT;

const indexAt = (hour: number) => Math.max(0, shots.findIndex((shot) => hour < shot.to));

/** Where in the film an hour of the race is. */
export function filmTime(hour: number) {
  if (hour >= 24) return FILM_LENGTH - 0.05;
  const i = indexAt(hour);
  return (i + (hour - shots[i].from) / (shots[i].to - shots[i].from)) * SHOT;
}

/** The hour of the race at a time in the film. */
export function filmHour(time: number) {
  const at = Math.min(shots.length - 1e-6, Math.max(0, time / SHOT));
  const { from, to } = shots[Math.floor(at)];
  return from + (to - from) * (at % 1);
}

const base = `${import.meta.env?.BASE_URL ?? "/"}film/`;
const sum = import.meta.env?.VITE_FILM_SUM;

export type Frame = "wide" | "tall";
export const shotAt = (hour: number) => shots[indexAt(hour >= 24 ? 23.9 : hour)].name;
export const shotStill = (shot: string, frame: Frame) => versioned(`${base}${shot}-${frame}.avif`, sum);
/** One frame of the shot that shows this hour. */
export const filmStill = (hour: number, frame: Frame) => shotStill(shotAt(hour), frame);
export const filmSources = (frame: Frame) => [
  { src: versioned(`${base}race-${frame}.av1.mp4`, sum), type: 'video/mp4; codecs="av01.0.12M.10"' },
  { src: versioned(`${base}race-${frame}.hevc.mp4`, sum), type: 'video/mp4; codecs="hvc1.2.4.L150.B0"' },
  { src: versioned(`${base}race-${frame}.mp4`, sum), type: 'video/mp4; codecs="avc1.640028"' },
];
