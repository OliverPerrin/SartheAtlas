import { versioned } from "./files.ts";

/**
 * The film's sound, kept apart from its picture: browsers only play sound that
 * someone asked for, and nobody else should have to load it. While it is on it
 * follows the film's clock, through winding, looping and hiding.
 */
const base = `${import.meta.env?.BASE_URL ?? "/"}film/`;

let film: HTMLVideoElement | null = null;
let audio: HTMLAudioElement | null = null;
let on = false;
let timer = 0;
/** 1 while the sound catches up with the picture, -1 while it waits for it. */
let catching = 0;
const listeners = new Set<() => void>();

/** Seconds the sound may be off the picture before it jumps; anything less it makes up on the run. */
const SLACK = 0.15;

function follow() {
  if (!audio || !film) return;
  if (!on || film.paused || film.seeking) {
    if (!audio.paused) audio.pause();
    return;
  }
  const length = audio.duration || Infinity;
  let off = audio.currentTime - film.currentTime;
  // Across the join of the loop, the end is next to the beginning.
  if (Math.abs(off) > length / 2) off -= Math.sign(off) * length;
  if (Math.abs(off) > SLACK) audio.currentTime = Math.min(film.currentTime, length - 0.01);
  // It starts a little late, so it runs four in a hundred faster until it is there, and then no more.
  if (Math.abs(off) > 0.04) catching = -Math.sign(off);
  else if (off * catching > -0.005) catching = 0;
  audio.playbackRate = film.playbackRate * (1 + 0.04 * catching);
  // Winding the film breaks off a start that is still loading; only a browser that says no turns it off.
  if (audio.paused)
    audio.play().catch((error: DOMException) => {
      if (error.name !== "AbortError") setFilmSound(false);
    });
}

/** The film says which picture is playing, or that none is any more. */
export function soundFor(video: HTMLVideoElement | null) {
  film = video;
  if (!video) audio?.pause();
}

export function setFilmSound(next: boolean) {
  on = next;
  clearInterval(timer);
  if (on) {
    if (!audio) {
      audio = new Audio();
      const opus = audio.canPlayType('audio/ogg; codecs="opus"');
      audio.src = versioned(`${base}race.${opus ? "opus" : "m4a"}`, import.meta.env?.VITE_FILM_SUM);
      audio.preload = "auto";
      audio.loop = true;
    }
    timer = window.setInterval(follow, 120);
  }
  follow();
  if (!on) audio?.pause();
  listeners.forEach((listener) => listener());
}

export const filmSoundOn = () => on;
export function onFilmSound(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}
