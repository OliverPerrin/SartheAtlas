import graphics from "./filmGraphics.json" with { type: "json" };
import { carById } from "./cars.ts";
import type { ClassName } from "./cars.ts";
import { entries } from "./entries.ts";
import { filmTime, SHOT, shotAt } from "./raceFilm.ts";

/**
 * What the captions over the film say at an hour of the race. tools/film/graphics.py
 * measures who leads each shot and by how much from the cars' own places.
 */
type Shot = { cars: string[]; gap?: number[]; replay?: boolean };
const shots = graphics as Record<string, Shot>;

/** Laps the winners covered in 2025, the length of a race without long stops. */
const LAPS = 387;

export type Caption = {
  lap: number;
  laps: number;
  /** Hours and minutes to the flag, "07:42". */
  left: string;
  cars: { number: string; name: string; cls: ClassName }[];
  /** Seconds between the two cars, "+0.34". */
  gap?: string;
  replay: boolean;
};

const two = (value: number) => String(value).padStart(2, "0");

export function captionAt(hour: number): Caption {
  const race = Math.min(24, Math.max(0, hour));
  const minutes = Math.ceil((24 - race) * 60 - 1e-6);
  const shot = shots[shotAt(race)];
  const cars = (shot?.cars ?? []).flatMap((number) => {
    const entry = entries.find((e) => e.number === number);
    const car = entry && carById(entry.carId);
    return car ? [{ number, name: `${car.make} ${car.name}`, cls: car.category }] : [];
  });
  let gap: string | undefined;
  if (shot?.gap && cars.length > 1) {
    // Halves of a second, straight from one to the next.
    const at = Math.min((filmTime(race) % SHOT) * 2, shot.gap.length - 1);
    const i = Math.min(Math.floor(at), shot.gap.length - 2);
    gap = `+${(shot.gap[i] + (shot.gap[i + 1] - shot.gap[i]) * (at - i)).toFixed(2)}`;
  }
  return {
    lap: Math.min(LAPS, Math.floor((race / 24) * LAPS) + 1),
    laps: LAPS,
    left: `${two(Math.floor(minutes / 60))}:${two(minutes % 60)}`,
    cars,
    gap,
    replay: !!shot?.replay,
  };
}
