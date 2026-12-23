/**
 * The race in nine shots, start to flag: the picture behind the home page.
 * tools/film renders it. Its clock runs straight through each shot, so a time
 * in the film is an hour of the race and back.
 */
export const SHOT = 4.5; // seconds

const shots: { name: string; from: number; to: number }[] = [
  { name: "pits", from: 0, to: 2.2 },
  { name: "chicane", from: 2.2, to: 4.3 },
  { name: "sunset", from: 4.3, to: 5.85 },
  { name: "dusk", from: 5.85, to: 7.1 },
  { name: "straight", from: 7.1, to: 10.3 },
  { name: "floodlit", from: 10.3, to: 13.2 },
  { name: "dawn", from: 13.2, to: 15.2 },
  { name: "esses", from: 15.2, to: 19 },
  { name: "flag", from: 19, to: 24 },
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

export type Frame = "wide" | "tall";
export const shotAt = (hour: number) => shots[indexAt(hour >= 24 ? 23.9 : hour)].name;
export const shotStill = (shot: string, frame: Frame) => `${base}${shot}-${frame}.avif`;
/** One frame of the shot that shows this hour. */
export const filmStill = (hour: number, frame: Frame) => shotStill(shotAt(hour), frame);
export const filmSources = (frame: Frame) => [
  { src: `${base}race-${frame}.av1.mp4`, type: 'video/mp4; codecs="av01.0.12M.10"' },
  { src: `${base}race-${frame}.hevc.mp4`, type: 'video/mp4; codecs="hvc1.2.4.L150.B0"' },
  { src: `${base}race-${frame}.mp4`, type: 'video/mp4; codecs="avc1.640028"' },
];
