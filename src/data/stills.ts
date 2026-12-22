/** The path-traced pictures of what is under each car; tools/blender/stills.py takes them. */
const base = `${import.meta.env?.BASE_URL ?? "/"}stills/`;

export type StillView = "engine" | "powertrain" | "cockpit" | "pedals" | "running";
export const STILL = { width: 2560, height: 1440 };

export const stillUrl = (car: string, view: string) => `${base}${car}-${view}.avif`;
/** A 960 px copy, for cards. */
export const stillSmall = (car: string, view: string) => `${base}${car}-${view}-small.avif`;
export const stillSet = (car: string, view: string) =>
  `${stillSmall(car, view)} 960w, ${stillUrl(car, view)} ${STILL.width}w`;
