import {
  lazy,
  Suspense,
  useCallback,
  useMemo,
  useState,
  useSyncExternalStore,
  useRef,
  useEffect,
} from "react";
import { ArrowUpRight, Box, Eye, EyeOff, Map as MapIcon, X } from "lucide-react";
import { classOrder } from "../data/cars.ts";
import type { ClassName } from "../data/cars.ts";
import { circuit, cornerNotes, lapTargets, sections } from "../data/track.ts";
import { useTrack } from "../data/trackGeo.ts";
import type { TrackGeo } from "../data/trackGeo.ts";
import { lapGaps } from "../data/lapGaps.ts";
import { speedModel, timeAtFraction } from "../data/lapModel.ts";
import { createLapStore } from "../data/lapStore.ts";
import type { LapStore } from "../data/lapStore.ts";
import ElevationProfile from "../components/ElevationProfile.tsx";
import LapDock from "../components/LapDock.tsx";
import type { Ride } from "../components/LapDock.tsx";
import { droneCast } from "../components/droneRig.ts";

const TrackScene = lazy(() =>
  import("../three/TrackScene.tsx").then((module) => ({
    default: module.TrackScene,
  })),
);
const CircuitGeoMap = lazy(() => import("../components/CircuitGeoMap.tsx"));
import type { CamMode, ColorMode } from "../three/TrackScene.tsx";
import TrackMap, { namedCorners } from "../components/TrackMap.tsx";
import "./Pages.css";
import "./Circuit.css";

function fmt(s: number) {
  const m = Math.floor(s / 60);
  const r = s - m * 60;
  return `${m}:${r.toFixed(1).padStart(4, "0")}`;
}

function LapReadout({
  store,
  follow,
  length,
}: {
  store: LapStore;
  follow: ClassName;
  /** Lap length in metres, once the circuit has loaded. */
  length?: number;
}) {
  const tick = useSyncExternalStore(store.subscribe, store.getSnapshot);
  const section = tick
    ? sections.find((s) => tick.fraction >= s.from && tick.fraction < s.to)
    : null;
  return (
    <>
      <div className="hud-speed">
        <strong>{tick ? Math.round(tick.speed) : "0"}</strong>
        <span>km/h, modelled</span>
      </div>
      <div
        className="hud-section"
        style={{ "--sec": section?.color } as React.CSSProperties}
      >
        {section?.name ?? "Start and finish"}
      </div>
      <dl className="hud-rows">
        <div>
          <dt>Lap time</dt>
          <dd>
            {tick ? fmt(tick.elapsed) : "0:00.0"}
            <small> of {tick ? fmt(tick.lap) : fmt(lapTargets[follow].lap)}</small>
          </dd>
        </div>
        <div>
          <dt>Distance</dt>
          <dd>
            {tick && length
              ? ((tick.fraction * length) / 1000).toFixed(2)
              : "0.00"}
            <small> of {length ? (length / 1000).toFixed(2) : circuit.length} km</small>
          </dd>
        </div>
      </dl>
    </>
  );
}

const plateNumber = Object.fromEntries(
  droneCast().map(({ car, entry }) => [car.category, entry.number]),
) as Record<ClassName, string>;

function useVisibleTick<T extends Element = HTMLDivElement>(store: LapStore) {
  const host = useRef<T>(null);
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    if (!host.current) return;
    const observer = new IntersectionObserver(([entry]) =>
      setVisible(entry.isIntersecting),
    );
    observer.observe(host.current);
    return () => observer.disconnect();
  }, []);
  const subscribe = useCallback(
    (listener: () => void) => (visible ? store.subscribe(listener) : () => {}),
    [store, visible],
  );
  const snapshot = useCallback(
    () => (visible ? store.getSnapshot() : null),
    [store, visible],
  );
  return { host, tick: useSyncExternalStore(subscribe, snapshot) };
}
function LiveElevationProfile({
  store,
  focusFraction,
  ...props
}: {
  store: LapStore;
  track: TrackGeo;
  focusFraction: number | null;
  activeCorner: string | null;
  onCorner: (name: string) => void;
  onFraction: (fraction: number) => void;
}) {
  const { host, tick } = useVisibleTick(store);
  return (
    <div ref={host}>
      <ElevationProfile
        {...props}
        activeFraction={focusFraction ?? tick?.fraction ?? null}
      />
    </div>
  );
}
function LiveTrackMap({
  store,
  follow,
  ...props
}: {
  store: LapStore;
  track: TrackGeo;
  follow: ClassName;
  activeCorner?: string;
  onCorner: (name: string) => void;
}) {
  const { host, tick } = useVisibleTick<SVGSVGElement>(store);
  const section = tick
    ? sections.find((s) => tick.fraction >= s.from && tick.fraction < s.to)
    : null;
  return (
    <TrackMap
      viewportRef={host}
      {...props}
      activeSection={section?.id}
      dots={
        tick
          ? [{ fraction: tick.fraction, color: lapTargets[follow].color }]
          : []
      }
    />
  );
}

/** The links that go straight along with a car. */
const rides = (params: URLSearchParams) => ["ride", "cockpit"].includes(params.get("view") ?? "");

export default function Circuit({ params }: { params: URLSearchParams }) {
  const { track, error } = useTrack();
  const [geographic, setGeographic] = useState(params.get("view") !== "3d");
  const [focusFraction, setFocusFraction] = useState<number | null>(null);
  const [mode, setMode] = useState<ColorMode>("sections");
  const [playing, setPlaying] = useState(
    () => !window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
  // Real time: one second of lap per second on screen.
  const [timeScale, setTimeScale] = useState(1);
  const [cameraReset, setCameraReset] = useState(0);
  const [cam, setCam] = useState<CamMode>(rides(params) ? "follow" : "overview");
  // Along with a car: over it, right behind it or in the driver's seat.
  const [ride, setRide] = useState<Ride>(params.get("view") === "cockpit" ? "cockpit" : "behind");
  const [follow, setFollow] = useState<ClassName>("Hypercar");
  const [corner, setCorner] = useState<string | null>(params.get("corner"));
  const [pitFocused, setPitFocused] = useState(false);
  // One race clock for both views and the scrubber, so a car keeps its place
  // when the view changes.
  const clock = useRef(0);
  const [seek, setSeek] = useState(0);
  // The site menu links to a view or a corner while this page is open.
  const [shown, setShown] = useState(params);
  if (shown !== params) {
    setShown(params);
    setGeographic(params.get("view") !== "3d");
    setCam(rides(params) ? "follow" : "overview");
    if (rides(params)) setRide(params.get("view") === "cockpit" ? "cockpit" : "behind");
    setCorner(params.get("corner"));
    setPitFocused(false);
    setFocusFraction(null);
  }
  const [telemetry] = useState(createLapStore);
  const sectionId = useSyncExternalStore(
    telemetry.subscribe,
    telemetry.getSection,
  );
  const [visible, setVisible] = useState<Record<ClassName, boolean>>({
    Hypercar: true,
    LMP2: true,
    LMGT3: true,
  });
  const chooseClass = (cls: ClassName) => {
    setFollow(cls);
    setVisible((current) => ({ ...current, [cls]: true }));
    telemetry.publish(null);
  };
  const onTick = telemetry.publish;
  const scrub = (fraction: number) => {
    if (!track) return;
    clock.current = timeAtFraction(speedModel(track, follow), fraction) - lapGaps[follow];
    setSeek((n) => n + 1);
  };
  const show = (map: boolean) => {
    setGeographic(map);
    setPitFocused(false);
    setCam("overview");
  };
  const focusMap = useCallback(() => {
    setPitFocused(true);
    setCam("overview");
    setCorner(null);
    setFocusFraction(null);
    setPlaying(false);
  }, []);
  const resetView = () => {
    setPitFocused(false);
    setCam("overview");
    setCorner(null);
    setFocusFraction(null);
    setCameraReset((value) => value + 1);
  };
  const pickCorner = (name: string | null) => {
    setPitFocused(false);
    setCorner(name);
    if (name) {
      setFocusFraction(null);
      setCam("overview");
      window.scrollTo({
        top: 0,
        behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
          ? "instant"
          : "smooth",
      });
    }
  };
  const cornerData = useMemo(
    () => track?.corners.find((c) => c.name === corner),
    [track, corner],
  );
  const cornerList = useMemo(() => {
    if (!track) return [];
    const seen = new Set<string>();
    return track.corners.filter((c) => {
      if (!namedCorners.includes(c.number) || seen.has(c.name)) return false;
      seen.add(c.name);
      return true;
    });
  }, [track]);

  return (
    <main className="circuit">
      <section
        className={`circuit-stage${cam === "follow" ? " chasing" : ""}${geographic ? "" : " model"}`}
      >
        {error && (
          <div className="scene-error" role="alert">
            The circuit data could not load.
            <button
              className="btn ghost"
              onClick={() => window.location.reload()}
            >
              Reload circuit
            </button>
          </div>
        )}
        {!track && !error && (
          <div className="scene-error">Loading the circuit…</div>
        )}
        {track && (
          <Suspense
            fallback={
              <div className="scene-error">Preparing the circuit view…</div>
            }
          >
            {geographic ? (
              <CircuitGeoMap
                track={track}
                playing={playing}
                timeScale={timeScale}
                follow={follow}
                visible={visible}
                mode={mode}
                cam={cam}
                ride={ride}
                clock={clock}
                seek={seek}
                cameraReset={cameraReset}
                activeCorner={corner}
                focusFraction={focusFraction}
                onCorner={pickCorner}
                onOverview={resetView}
                onMapFocus={focusMap}
                pitFocused={pitFocused}
                onPitLaneClose={() => setPitFocused(false)}
                onTick={onTick}
              />
            ) : (
              <TrackScene
                track={track}
                cameraReset={cameraReset}
                mode={mode}
                clock={clock}
                seek={seek}
                playing={playing}
                timeScale={timeScale}
                cam={cam}
                follow={follow}
                activeCorner={corner}
                focusFraction={focusFraction}
                onCorner={pickCorner}
                onOverview={resetView}
                onTick={onTick}
                visible={visible}
              />
            )}
          </Suspense>
        )}
        <div className="circuit-title">
          <h1>Circuit de la Sarthe</h1>
          <p>
            {circuit.length} km, {circuit.corners} corners, two-thirds public
            road
          </p>
          <div className="seg" role="group" aria-label="Circuit view">
            <button aria-pressed={geographic} onClick={() => show(true)}>
              <MapIcon size={15} /> Aerial map
            </button>
            <button aria-pressed={!geographic} onClick={() => show(false)}>
              <Box size={15} /> Scale model
            </button>
          </div>
        </div>

        <div className="hud" aria-live="off">
          <ul className="hud-class" aria-label="Car to follow">
            {classOrder.map((c) => (
              <li
                key={c}
                className={follow === c ? "on" : ""}
                style={{ "--cls": lapTargets[c].color } as React.CSSProperties}
              >
                <button aria-pressed={follow === c} onClick={() => chooseClass(c)}>
                  <b className="plate small">{plateNumber[c]}</b>
                  <span>{c}</span>
                </button>
                <button
                  className="hud-eye"
                  aria-label={`Show the ${c} car`}
                  title={visible[c] ? `Hide the ${c} car` : `Show the ${c} car`}
                  aria-pressed={visible[c]}
                  onClick={() => setVisible((current) => ({ ...current, [c]: !current[c] }))}
                >
                  {visible[c] ? <Eye size={16} /> : <EyeOff size={16} />}
                </button>
              </li>
            ))}
          </ul>
          <LapReadout store={telemetry} follow={follow} length={track?.length} />
        </div>

        {track && (
          <LapDock
            track={track}
            store={telemetry}
            follow={follow}
            mode={mode}
            onMode={setMode}
            playing={playing}
            onPlaying={setPlaying}
            timeScale={timeScale}
            onTimeScale={setTimeScale}
            chasing={cam === "follow"}
            onChase={(chase) => {
              setPitFocused(false);
              setCorner(null);
              setCam(chase ? "follow" : "overview");
            }}
            ride={geographic ? ride : null}
            onRide={setRide}
            corner={corner}
            onScrub={scrub}
          />
        )}
        {cornerData && (
          <div
            className="corner-card"
            role="region"
            aria-label={`${cornerData.name} corner guide`}
          >
            <button
              className="btn ghost small icon close"
              aria-label="Close the corner guide"
              onClick={() => pickCorner(null)}
            >
              <X size={16} />
            </button>
            <h2>
              <b>{cornerData.number}</b> {cornerData.name}
            </h2>
            <span className="label">{cornerData.direction === "left" ? "Left-hander" : "Right-hander"}</span>
            {cornerData.official && cornerData.official !== cornerData.name && (
              <em>{cornerData.official}</em>
            )}
            <p>{cornerNotes[cornerData.name] ?? "A key point of the lap."}</p>
          </div>
        )}
      </section>

      {track && (
        <section className="circuit-elevation">
          <LiveElevationProfile
            store={telemetry}
            track={track}
            focusFraction={focusFraction}
            activeCorner={corner}
            onCorner={pickCorner}
            onFraction={(fraction) => {
              setPitFocused(false);
              setFocusFraction(fraction);
              scrub(fraction);
              setPlaying(false);
              setCam("overview");
              setCorner(null);
            }}
          />
        </section>
      )}

      <section className="circuit-guide">
        <div className="guide-map">
          <h2>Six parts of one lap</h2>
          <p className="guide-intro">
            From the first braking zone to the final chicane. Select a numbered
            corner to see where it sits in the lap. The dashed gold line is the
            pit lane; choose Pit lane on the aerial map to look at it closely.
          </p>
          {track && (
            <LiveTrackMap
              store={telemetry}
              track={track}
              activeCorner={corner ?? undefined}
              onCorner={pickCorner}
              follow={follow}
            />
          )}
          <p className="muted">
            Corner positions: OpenStreetMap via track-atlas. The cars follow an
            illustrative driving line kept within about three metres of the
            mapped centreline. Their speed comes from a lap model of grip,
            downforce, power, drag and braking for each class, trimmed to a
            typical race lap (
            {classOrder.map((c) => `${c} ${fmt(lapTargets[c].lap)}`).join(", ")}
            ). It is not telemetry. Ground, trees and buildings come from IGN's
            laser scan and aerial photographs.{" "}
            <a
              href="https://www.openstreetmap.org/copyright"
              target="_blank"
              rel="noreferrer"
            >
              © OpenStreetMap contributors <ArrowUpRight size={12} />
            </a>
          </p>
        </div>
        <div className="guide-sections">
          {sections.map((s, i) => (
            <article
              key={s.id}
              className={sectionId === s.id ? "on" : ""}
              style={{ "--sec": s.color } as React.CSSProperties}
            >
              <span className="sec-no">{i + 1}</span>
              <div>
                <h3>{s.name}</h3>
                <p>{s.text}</p>
              </div>
            </article>
          ))}
          <h3 className="corners-title">Corners</h3>
          <div className="corner-chips">
            {cornerList.map((c) => (
              <button
                key={c.number}
                aria-pressed={corner === c.name}
                onClick={() => pickCorner(c.name)}
              >
                <span>{c.number}</span>
                {c.name}
              </button>
            ))}
          </div>
        </div>
      </section>
    </main>
  );
}
