import { useEffect, useMemo, useRef, useState } from "react";
import { classInfo, classOrder } from "../data/cars.ts";
import type { ClassName } from "../data/cars.ts";
import { sections } from "../data/track.ts";
import { useTrack } from "../data/trackGeo.ts";
import type { TrackGeo } from "../data/trackGeo.ts";
import { loadTwin } from "../data/twin.ts";
import { cycleRace, handAt, onRaceHour, usePhase } from "../data/racePhase.ts";
import { createLapFlight } from "../three/lapFlight.ts";
import type { LapFlight } from "../three/lapFlight.ts";
import { DayStrip } from "./DayClock.tsx";
import { createDroneRig } from "./droneRig.ts";
import { useFonts } from "./useFonts.ts";
import "./DroneView.css";

// The other classes start behind the Hypercar, so nothing is ever overtaken
// through another car on the same line.
const GAP: Record<ClassName, number> = { Hypercar: 0, LMP2: -9, LMGT3: -19 };
// The lap opens on the pit straight, a few seconds before the line.
const START = 0.975;
const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const clock = (seconds: number) => {
  const m = Math.floor(seconds / 60);
  const s = seconds - m * 60;
  return `${m}:${s.toFixed(1).padStart(4, "0")}`;
};

function Drone({ track }: { track: TrackGeo }) {
  const host = useRef<HTMLDivElement>(null);
  const flight = useRef<LapFlight | null>(null);
  const wakeUp = useRef(() => {});
  const rig = useMemo(() => createDroneRig(track, GAP), [track]);
  const fontsReady = useFonts();
  const hud = {
    speed: useRef<HTMLElement>(null),
    sector: useRef<HTMLElement>(null),
    km: useRef<HTMLElement>(null),
    lap: useRef<HTMLElement>(null),
    bar: useRef<HTMLDivElement>(null),
  };
  const [follow, setFollow] = useState<ClassName>("Hypercar");
  const followRef = useRef(follow);
  const [status, setStatus] = useState<"loading" | "ready" | "failed">("loading");
  const phase = usePhase();
  useEffect(() => {
    followRef.current = follow;
    // A change of car is a cut, not a pan across the circuit.
    rig.cut();
    wakeUp.current();
  }, [follow, rig]);

  // The scanned circuit and the cars, on a canvas of their own.
  useEffect(() => {
    const box = host.current;
    if (!box || !fontsReady) return;
    let live = true;
    let made: LapFlight | null = null;
    let observer: ResizeObserver | null = null;
    loadTwin()
      .then((data) => {
        if (!live) return;
        const canvas = document.createElement("canvas");
        const light = matchMedia("(max-width: 820px), (pointer: coarse)").matches;
        made = createLapFlight(canvas, track, data, light, () => wakeUp.current());
        box.append(canvas);
        observer = new ResizeObserver(() => {
          made!.resize(Math.max(1, box.clientWidth), Math.max(1, box.clientHeight));
          wakeUp.current();
        });
        observer.observe(box);
        flight.current = made;
        return made.ready.then(() => {
          if (live) setStatus("ready");
        });
      })
      .catch(() => live && setStatus("failed"));
    return () => {
      live = false;
      observer?.disconnect();
      flight.current = null;
      made?.dispose();
      box.replaceChildren();
    };
  }, [track, fontsReady]);

  // The drone: smoothed chase camera plus HUD, only while on screen.
  useEffect(() => {
    const box = host.current;
    if (!box) return;
    let frame = 0,
      previous = 0,
      lastHud = 0,
      t = rig.timeAt("Hypercar", START),
      visible = false;
    const still = reduced();
    const step = (now: number) => {
      frame = 0;
      const dt = previous ? Math.min(0.05, (now - previous) / 1000) : 0;
      previous = now;
      // One second of lap per second of screen time.
      if (!still) t += dt;
      const car = rig.place(t, followRef.current);
      const made = flight.current;
      // On a phone the figures take the lower half, so the car runs above them.
      const low = box.clientWidth <= 720 ? 0 : undefined;
      const more = made?.draw(car, rig.standing(car, made.roadAt), rig.shot(car, still ? 0 : dt, box.clientHeight, low), dt || 0.016);
      if (now - lastHud > 90) {
        lastHud = now;
        const sector =
          sections.find((s) => car.fraction >= s.from && car.fraction < s.to) ??
          sections[sections.length - 1];
        if (hud.speed.current)
          hud.speed.current.textContent = String(Math.round(car.kmh));
        if (hud.sector.current && hud.sector.current.textContent !== sector.name) {
          hud.sector.current.textContent = sector.name;
          hud.sector.current.style.setProperty("--c", sector.color);
        }
        if (hud.km.current)
          hud.km.current.textContent = ((car.fraction * track.length) / 1000).toFixed(2);
        if (hud.lap.current) hud.lap.current.textContent = clock(car.elapsed);
        hud.bar.current?.style.setProperty("--f", car.fraction.toFixed(4));
      }
      if (visible && !document.hidden && (!still || more)) frame = requestAnimationFrame(step);
    };
    const wake = () => {
      cancelAnimationFrame(frame);
      frame = 0;
      previous = 0;
      if (visible && !document.hidden) frame = requestAnimationFrame(step);
    };
    // Something arrived: a flight under way shows it with its next frame.
    wakeUp.current = () => {
      if (!frame) wake();
    };
    const stop = onRaceHour(() => wakeUp.current());
    // Development only: jump the lap to a fraction, for checking corners.
    if (import.meta.env.DEV)
      Object.assign(window, {
        __droneSeek: (fraction: number) => {
          t = rig.timeAt(followRef.current, fraction);
          rig.cut();
          wakeUp.current();
        },
      });
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      wake();
      // Day turns to night over the lap, unless someone has chosen an hour.
      if (handAt() === -Infinity) cycleRace(visible);
    });
    observer.observe(box);
    document.addEventListener("visibilitychange", wake);
    return () => {
      cancelAnimationFrame(frame);
      stop();
      wakeUp.current = () => {};
      observer.disconnect();
      cycleRace(false);
      document.removeEventListener("visibilitychange", wake);
    };
    // HUD refs are stable; the rig changes with the track.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rig, track]);

  return (
    <div className={`drone ${phase}${status === "ready" ? " ready" : ""}`}>
      <div className="drone-map" ref={host} />
      {status !== "ready" && (
        <p className="drone-wait" role="status">
          {status === "failed" ? "The circuit could not load." : "Loading the circuit…"}
        </p>
      )}
      <div className="drone-grade" aria-hidden="true" />
      <div className="drone-hud">
        <div className="seg drone-follow" role="group" aria-label="Car to follow">
          {classOrder.map((cls) => (
            <button
              key={cls}
              aria-pressed={follow === cls}
              style={{ "--cls": classInfo[cls].color } as React.CSSProperties}
              onClick={() => setFollow(cls)}
            >
              <i className="dot" />
              {cls}
            </button>
          ))}
        </div>
        <div className="drone-readout" aria-live="off">
          <strong>
            <b ref={hud.speed}>0</b>
            <small>km/h, modelled</small>
          </strong>
          <span className="drone-sector" ref={hud.sector}>
            {sections[0].name}
          </span>
          <dl className="drone-meta">
            <div>
              <dt>Lap time</dt>
              <dd ref={hud.lap}>0:00.0</dd>
            </div>
            <div>
              <dt>Distance</dt>
              <dd>
                <span ref={hud.km}>0.00</span> of {(track.length / 1000).toFixed(2)} km
              </dd>
            </div>
          </dl>
        </div>
        <DayStrip className="drone-toggle" />
        <div className="drone-bar" ref={hud.bar} aria-hidden="true">
          {sections.map((section) => (
            <i
              key={section.id}
              style={
                {
                  "--c": section.color,
                  flexGrow: section.to - section.from,
                } as React.CSSProperties
              }
            />
          ))}
          <em />
        </div>
        <p className="drone-credit">
          Ground, trees and buildings © IGN LiDAR HD, BD ORTHO, BD TOPO. Track © OpenStreetMap
          contributors. The lap, the driving line and the cars are modelled, not telemetry.
        </p>
      </div>
    </div>
  );
}

export default function DroneView() {
  const { track, error } = useTrack({ context: false });
  if (error)
    return <div className="drone drone-fallback">The aerial view could not load.</div>;
  if (!track) return <div className="drone drone-fallback">Loading the aerial view…</div>;
  return <Drone track={track} />;
}
