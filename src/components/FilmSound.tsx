import { useSyncExternalStore } from "react";
import { Volume2, VolumeX } from "lucide-react";
import { filmSoundOn, onFilmSound, setFilmSound } from "../data/filmSound.ts";

/** Turns the film's sound on and off. It is off until somebody asks. */
export default function FilmSound() {
  const on = useSyncExternalStore(onFilmSound, filmSoundOn, () => false);
  const Icon = on ? Volume2 : VolumeX;
  return (
    <button className="film-sound" aria-pressed={on} onClick={() => setFilmSound(!on)}>
      <Icon size={16} strokeWidth={1.5} aria-hidden="true" />
      {on ? "Sound on" : "Turn sound on"}
    </button>
  );
}
