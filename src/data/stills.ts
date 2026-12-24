import { versioned } from "./files.ts";

/** The path-traced pictures of what is under each car; tools/blender/stills.py takes them. */
const base = `${import.meta.env?.BASE_URL ?? "/"}stills/`;
const sum = import.meta.env?.VITE_STILLS_SUM;

export type StillView = "engine" | "powertrain" | "cockpit" | "pedals" | "running";
export const STILL = { width: 2560, height: 1440 };

export const stillUrl = (car: string, view: string) => versioned(`${base}${car}-${view}.avif`, sum);
/** A 960 px copy, for cards. */
export const stillSmall = (car: string, view: string) => versioned(`${base}${car}-${view}-small.avif`, sum);
export const stillSet = (car: string, view: string) =>
  `${stillSmall(car, view)} 960w, ${stillUrl(car, view)} ${STILL.width}w`;
