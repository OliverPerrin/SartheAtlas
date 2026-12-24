import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { filmHour, filmSources, filmTime, shotAt, shotStill } from "../data/raceFilm.ts";
import type { Frame } from "../data/raceFilm.ts";
import { soundFor } from "../data/filmSound.ts";
import {
  driveRaceHour,
  handAt,
  onRaceHour,
  raceHour,
  releaseRaceHour,
} from "../data/racePhase.ts";
import "./RaceFilm.css";

const TALL = "(max-aspect-ratio: 19/20)";
const media = (query: string) => ({
  subscribe: (listener: () => void) => {
    const list = matchMedia(query);
    list.addEventListener("change", listener);
    return () => list.removeEventListener("change", listener);
  },
  read: () => matchMedia(query).matches,
});
const tallScreen = media(TALL);
const lessMotion = media("(prefers-reduced-motion: reduce)");
const savesData = () =>
  !!(navigator as Navigator & { connection?: { saveData?: boolean } }).connection?.saveData;

/** How long after the timeline was last touched the film plays on, in ms. */
const REST = 650;

/**
 * The race, playing round and round behind the page. It carries the site's
 * clock with it; dragging the clock winds the film, and it plays on from there.
 * A still of the same hour stands in until it can play, and stays for anyone
 * who asked for less motion or less data.
 */
export default function RaceFilm() {
  const tall = useSyncExternalStore(tallScreen.subscribe, tallScreen.read, () => false);
  const still = useSyncExternalStore(lessMotion.subscribe, lessMotion.read, () => false);
  const frame: Frame = tall ? "tall" : "wide";
  const shot = useSyncExternalStore(onRaceHour, () => shotAt(raceHour()), () => "pits");
  const video = useRef<HTMLVideoElement>(null);
  const [wanted, setWanted] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [paused, setPaused] = useState(false);
  const hold = useRef(false);

  // The page comes first: the film is asked for once everything else is in.
  useEffect(() => {
    if (still || savesData()) return;
    let timer = 0;
    const ask = () => {
      timer = window.setTimeout(() => setWanted(true), 150);
    };
    if (document.readyState === "complete") ask();
    else addEventListener("load", ask, { once: true });
    return () => {
      clearTimeout(timer);
      removeEventListener("load", ask);
    };
  }, [still]);

  const film = wanted && !still;
  useEffect(() => {
    const element = video.current;
    if (!film || !element) return;
    let raf = 0,
      visible = true,
      started = false,
      wound = 0;
    const begin = () => {
      if (!started) element.currentTime = filmTime(raceHour());
      started = true;
    };
    if (element.readyState >= 1) begin();
    else element.addEventListener("loadedmetadata", begin, { once: true });

    const play = () => {
      // Refused in some battery savers: the stills carry on by themselves.
      if (element.paused && !hold.current) element.play().catch(() => setPlaying(false));
    };
    const tick = () => {
      raf = requestAnimationFrame(tick);
      if (!started) return;
      const touched = handAt();
      if (touched > wound || performance.now() - touched < REST) {
        // Someone has the clock: wind to where they put it.
        wound = touched;
        if (!element.paused) element.pause();
        const to = filmTime(raceHour());
        if (!element.seeking && Math.abs(element.currentTime - to) > 0.03) element.currentTime = to;
      } else if (element.paused) {
        if (!element.seeking) play();
      } else if (!element.seeking && element.readyState > 2) driveRaceHour(filmHour(element.currentTime));
    };
    const wake = () => {
      cancelAnimationFrame(raf);
      if (visible && !document.hidden) {
        // The clock may have moved on without the film.
        if (started) element.currentTime = filmTime(raceHour());
        raf = requestAnimationFrame(tick);
      } else element.pause();
    };
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      wake();
    });
    observer.observe(element);
    soundFor(element);
    document.addEventListener("visibilitychange", wake);
    return () => {
      cancelAnimationFrame(raf);
      observer.disconnect();
      soundFor(null);
      document.removeEventListener("visibilitychange", wake);
      element.removeEventListener("loadedmetadata", begin);
      element.pause();
    };
  }, [film, frame]);

  useEffect(() => releaseRaceHour, []);

  // The stills of the hours seen so far stay, so going back to one is instant.
  const [seen, setSeen] = useState<string[]>([shot]);
  if (!playing && !seen.includes(shot)) setSeen([...seen, shot]);
  const toggle = () => {
    hold.current = !paused;
    setPaused(!paused);
    if (hold.current) video.current?.pause();
  };
  return (
    <>
      {seen.map((name) => (
        <picture key={name} className={`film-still${name === shot || playing ? " on" : ""}`}>
          <source media={TALL} srcSet={shotStill(name, "tall")} />
          <img
            src={shotStill(name, "wide")}
            width={1920}
            height={1080}
            alt={name === shot ? "Hypercars, LMP2 and GT3 cars racing at Le Mans." : ""}
            fetchPriority={name === seen[0] ? "high" : "low"}
            decoding="async"
          />
        </picture>
      ))}
      {film && (
        <video
          key={frame}
          ref={video}
          className={`film${playing ? " on" : ""}`}
          muted
          loop
          playsInline
          disablePictureInPicture
          disableRemotePlayback
          preload="auto"
          aria-hidden="true"
          tabIndex={-1}
          onPlaying={() => setPlaying(true)}
          onError={() => setPlaying(false)}
        >
          {filmSources(frame).map((source) => (
            <source key={source.src} {...source} />
          ))}
        </video>
      )}
      {film && (
        <button className="film-hold" onClick={toggle}>
          {paused ? "Play the film" : "Pause the film"}
        </button>
      )}
    </>
  );
}
