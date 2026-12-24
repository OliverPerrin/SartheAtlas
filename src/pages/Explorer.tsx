import {
  lazy,
  Suspense,
  useCallback,
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
} from "react";
import { currentPhase, isDark } from "../data/racePhase.ts";
import {
  Box,
  Disc3,
  Eye,
  Layers,
  Moon,
  Palette,
  Pause,
  Play,
  Crosshair,
  RotateCcw,
  Ruler,
  ScanEye,
  Sun,
  Maximize,
  Minimize,
  PackageOpen,
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  LayoutGrid,
  Wind,
  Wrench,
} from "lucide-react";
import { carById, cars, classInfo, classOrder } from "../data/cars.ts";
import type { Car, ClassName } from "../data/cars.ts";
import { classPanel, entriesFor, surname } from "../data/entries.ts";
import type { Entry } from "../data/entries.ts";
import { exteriorReferences } from "../data/references.ts";
import {
  platformLabel,
  ruleFor,
  ruleInfo,
  specsFor,
  systems,
  systemsFor,
} from "../data/systems.ts";
import type { Group, Rule, SystemId } from "../data/systems.ts";
import { presets, isInspectionPreset } from "../three/cameraPresets.ts";
import { LAYER_STAGES, stageAt } from "../three/layerPlan.ts";
import {
  createBuildClock,
  isStudioMode,
  liveryApplied,
} from "../three/teardown.ts";
import type { StudioMode } from "../three/teardown.ts";
import type { AirStudy } from "../three/aeroField.ts";
import { TeardownBar } from "../components/TeardownBar.tsx";
import {
  engineeringDetailsFor,
  carEngineeringSummary,
} from "../data/engineeringDetails.ts";
import EngineStill from "../components/EngineStill.tsx";
import EngineeringDetailPanel from "../components/EngineeringDetailPanel.tsx";
import type { Preset } from "../three/cameraPresets.ts";
import type { PaintMode } from "../three/livery.ts";
import { linkProps, navigate } from "../router.ts";
import RailButton from "../components/RailButton.tsx";
import StudyImage from "../components/StudyImage.tsx";
import { useFonts } from "../components/useFonts.ts";
import { useCoarsePointer } from "../components/useCoarsePointer.ts";
import ExteriorViewer from "../ExteriorViewer.tsx";
import ExteriorFilm from "../components/ExteriorFilm.tsx";
import { exteriorTuning, materialRecipeFor } from "../data/exteriorTuning.ts";
import "../Explorer.css";

const CarScene = lazy(() =>
  import("../three/CarScene.tsx").then((module) => ({
    default: module.CarScene,
  })),
);

const internal: SystemId[] = [
  "chassis",
  "engine",
  "hybrid",
  "gearbox",
  "cooling",
  "cockpit",
  "fuel",
  "suspension",
  "brakes",
];
const groups: Group[] = [
  "Aerodynamics",
  "Structure",
  "Powertrain",
  "Chassis",
  "Driver & systems",
];

type Tab = "part" | "car" | "entry";

/** What each view inside the car is of, and whether a wheel would hide it. */
const insideSystem = (view: Preset): SystemId =>
  view === "powertrain" ? "engine" : view === "running" ? "suspension" : "cockpit";
const wheelsOff = (view?: Preset) => view === "running" || view === "powertrain";

export default function Explorer({ params }: { params: URLSearchParams }) {
  const car: Car = carById(params.get("car")) ?? cars[0];
  const list = entriesFor(car.id);
  const entry: Entry =
    list.find((e) => e.number === params.get("entry")) ?? list[0];
  const fonts = useFonts();
  const touch = useCoarsePointer();
  const ref = exteriorReferences[car.id];
  const startExploded = Math.min(1, Math.max(0, Number(params.get("x")) || 0));
  // A link may open the car straight on one of the views inside it.
  const inside = presets.find((p) => p.id === params.get("inside") && isInspectionPreset(p.id))?.id;
  const startStudio: StudioMode = isStudioMode(params.get("view"))
    ? (params.get("view") as StudioMode)
    : "cutaway";
  // The site's own model opens first; the hosted reference is asked for by name.
  const startHosted = Boolean(ref) && params.get("view") === "hosted";
  const [studio, setStudio] = useState<StudioMode>(startStudio);
  const [pressure, setPressure] = useState(false);
  const [study, setStudy] = useState<{ id: string; air: AirStudy | null }>();
  const [request, retry] = useState(0);
  const [clock] = useState(() => {
    const created = createBuildClock(startStudio === "build" ? 0 : 1);
    if (startStudio === "build") created.play();
    return created;
  });
  const livery = useSyncExternalStore(clock.subscribe, () =>
    liveryApplied(clock.get()),
  );
  const [selected, setSelected] = useState<SystemId | null>(inside ? insideSystem(inside) : null);
  const [hovered, setHovered] = useState<SystemId | null>(null);
  const [exploded, setExploded] = useState(startExploded);
  const [xray, setXray] = useState(false);
  const [bodyRemoved, setBodyRemoved] = useState(!!inside);
  const [wheelsRemoved, setWheelsRemoved] = useState(wheelsOff(inside));
  const [sectioned, setSectioned] = useState(false);
  const [rules, setRules] = useState(false);
  const [focus, setFocus] = useState(false);
  const [dims, setDims] = useState(false);
  const [spin, setSpin] = useState(false);
  // A path-traced still is standing in for the live car.
  const [still, setStill] = useState(false);
  // Start in the light chosen elsewhere on the site.
  const [night, setNight] = useState(() => !inside && isDark(currentPhase()));
  const [preset, setPreset] = useState<Preset>(inside ?? "three");
  const [nonce, setNonce] = useState(0);
  const [paint, setPaint] = useState<PaintMode>("livery");
  const [tab, setTab] = useState<Tab>(startHosted ? "car" : "part");
  const [exterior, setExterior] = useState(startHosted);
  const tunnelId = !exterior && studio === "tunnel" ? car.id : undefined;
  const air = study && study.id === tunnelId ? study.air : undefined;
  useEffect(() => {
    if (!tunnelId) return;
    const abort = new AbortController();
    import("../three/aeroField.ts")
      .then(({ loadAir }) => loadAir(tunnelId, abort.signal))
      .then((field) => {
        if (!abort.signal.aborted) setStudy({ id: tunnelId, air: field });
      })
      .catch(() => {
        if (!abort.signal.aborted) setStudy({ id: tunnelId, air: null });
      });
    return () => abort.abort();
  }, [tunnelId, request]);
  const [showArtistFilm, setShowArtistFilm] = useState(false);
  const showingFilm = exterior && Boolean(ref?.film) && showArtistFilm;
  const [fullscreen, setFullscreen] = useState(false);
  const stageRef = useRef<HTMLElement>(null);
  const openCar = useRef<HTMLLIElement>(null);
  // Keep the open car in sight in the garage, sideways on a phone.
  useEffect(() => {
    const row = openCar.current;
    const shelf = row?.parentElement;
    if (!row || !shelf) return;
    shelf.scrollTo({
      left: row.offsetLeft - (shelf.clientWidth - row.offsetWidth) / 2,
      top: row.offsetTop - (shelf.clientHeight - row.offsetHeight) / 2,
    });
  }, [car.id]);

  useEffect(() => {
    const update = () =>
      setFullscreen(document.fullscreenElement === stageRef.current);
    document.addEventListener("fullscreenchange", update);
    return () => document.removeEventListener("fullscreenchange", update);
  }, []);

  const toggleFullscreen = async () => {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await stageRef.current?.requestFullscreen();
  };

  useEffect(
    () => () => {
      document.body.style.cursor = "";
    },
    [],
  );

  const go = (c: Car, e?: Entry) => {
    if (e) setExterior(false);
    navigate(
      "car",
      { car: c.id, entry: e?.number, view: exterior && !e ? "hosted" : tunnelId ? "tunnel" : undefined },
      true,
    );
  };

  const switchViewer = (detailed: boolean) => {
    setExterior(detailed);
    if (detailed) setShowArtistFilm(false);
    setTab(detailed ? "car" : "part");
    navigate(
      "car",
      {
        car: car.id,
        entry: params.get("entry") ?? undefined,
        view: detailed ? "hosted" : undefined,
      },
      true,
    );
  };

  const urlView = params.get("view");
  useEffect(() => {
    if (studio === "cutaway" && isStudioMode(urlView) && urlView !== "cutaway")
      navigate(
        "car",
        { car: car.id, entry: params.get("entry") ?? undefined },
        true,
      );
  }, [studio, urlView, car.id, params]);

  const enterStudio = (mode: StudioMode) => {
    if (exterior) setTab("part");
    setStudio(mode);
    if (mode === "tunnel") setRules(false);
    setExterior(false);
    setSpin(false);
    setExploded(0);
    setXray(false);
    setBodyRemoved(false);
    setWheelsRemoved(false);
    setSectioned(false);
    setFocus(false);
    setDims(false);
    setSelected(null);
    setPreset("three");
    setNonce((n) => n + 1);
    if (mode === "build") {
      clock.set(0);
      clock.play();
    } else clock.pause();
    navigate(
      "car",
      {
        car: car.id,
        entry: params.get("entry") ?? undefined,
        view: mode === "cutaway" ? undefined : mode,
      },
      true,
    );
  };

  const select = (id: SystemId) => {
    setSelected(id);
    setTab("part");
    setExterior(false);
    if (internal.includes(id) && exploded < 0.3 && !bodyRemoved) setXray(true);
    if (id === "body") {
      setXray(false);
      setBodyRemoved(false);
    }
    if (id === "wheels") setWheelsRemoved(false);
  };
  const chooseView = useCallback((view: Preset) => {
    setStudio("cutaway");
    setExterior(false);
    setPreset(view);
    setNonce((n) => n + 1);
    setSpin(false);
    stageRef.current?.scrollIntoView({
      block: "start",
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "instant"
        : "smooth",
    });
    if (isInspectionPreset(view)) {
      // Keep the layer the visitor is already on: the inspection cameras read
      // the same stage weights as the parts, so switching view mid-teardown
      // must not silently re-assemble the car.
      setBodyRemoved(true);
      setNight(false);
      setSpin(false);
      setDims(false);
      setSectioned(false);
      setWheelsRemoved(wheelsOff(view));
      setXray(false);
      setRules(false);
      setFocus(false);
      setSelected(insideSystem(view));
      setTab("part");
    }
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target;
      if (
        target instanceof HTMLElement &&
        (target.closest("input, select, textarea, [contenteditable=true]") ||
          e.metaKey ||
          e.ctrlKey ||
          e.altKey)
      )
        return;
      if (e.repeat) return;
      const k = e.key.toLowerCase();
      const index = k === "0" ? 9 : Number(k) - 1;
      if (/^[0-9]$/.test(k) && index >= 0 && index < presets.length) {
        chooseView(presets[index].id);
      } else if (["x", "r", "d", "t", "e"].includes(k)) {
        if (tunnelId) return;
        setExterior(false);
        if (k === "x") setXray((v) => !v);
        else if (k === "r") setRules((v) => !v);
        else if (k === "d") setDims((v) => !v);
        else if (k === "t") setSpin((v) => !v);
        else
          setExploded((v) => {
            const next = LAYER_STAGES.find((s) => s.at > v + 0.001);
            return next ? next.at : 0;
          });
      } else if (k === "escape") {
        setSelected(null);
        setFocus(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [chooseView, tunnelId]);

  const sys = selected ? systems.find((s) => s.id === selected)! : null;
  const available = systemsFor(car);
  const rulesUsed = [
    ...new Set(available.map((s) => ruleFor(car, s.id))),
  ] as Rule[];
  const hoverName = hovered
    ? systems.find((s) => s.id === hovered)?.name
    : null;
  const cls = classInfo[car.category];
  const stage = stageAt(exploded);

  const hostedNote = showingFilm ? ref.film?.note : ref?.note;
  const modes: { id: StudioMode | "hosted"; label: string; Icon: typeof Box }[] = [
    { id: "cutaway", label: "Cutaway", Icon: Box },
    { id: "garage", label: "Laid out", Icon: LayoutGrid },
    { id: "build", label: "Build", Icon: Wrench },
    { id: "tunnel", label: "Wind tunnel", Icon: Wind },
    ...(ref ? [{ id: "hosted" as const, label: "Reference", Icon: Eye }] : []),
  ];
  const mode = exterior ? "hosted" : studio;
  const step = (by: number) => {
    const at = available.findIndex((s) => s.id === selected);
    select(available[(at + by + available.length) % available.length].id);
  };
  const reset = () => {
    setExterior(false);
    setSpin(false);
    setNight(false);
    setPaint("livery");
    setHovered(null);
    setExploded(0);
    setXray(false);
    setBodyRemoved(false);
    setWheelsRemoved(false);
    setSectioned(false);
    setRules(false);
    setFocus(false);
    setDims(false);
    setSelected(null);
    setPreset("three");
    setNonce((n) => n + 1);
  };

  return (
    <main
      className={`explorer ${exterior ? "exterior-mode" : "study-mode"}`}
      style={
        {
          "--cls": cls.color,
          "--panel-cls": classPanel[car.category],
          "--livery": entry.livery.base,
          "--livery-2": entry.livery.accent,
        } as React.CSSProperties
      }
    >
      <aside className="ex-garage" aria-label="Choose a car">
        <div className="tabs full" role="group" aria-label="Class">
          {classOrder.map((c: ClassName) => (
            <button
              key={c}
              aria-pressed={car.category === c}
              style={{ "--cls": classInfo[c].color } as React.CSSProperties}
              onClick={() => go(cars.find((x) => x.category === c)!)}
            >
              {c}
              <small>{cars.filter((x) => x.category === c).length}</small>
            </button>
          ))}
        </div>
        <ul className="garage">
          {cars
            .filter((c) => c.category === car.category)
            .map((c) => {
              const open = c.id === car.id;
              return (
                <li key={c.id} className={open ? "on" : ""} ref={open ? openCar : undefined}>
                  <button className="garage-car" onClick={() => go(c)} aria-current={open}>
                    <StudyImage
                      side
                      car={open ? undefined : c.id}
                      entry={open ? entry.number : undefined}
                      alt=""
                    />
                    <span>
                      <small>{c.make}</small>
                      {c.name}
                    </span>
                  </button>
                  {open && list.length > 1 && (
                    <div className="garage-numbers" role="group" aria-label="Race entry">
                      {list.map((e) => (
                        <button
                          key={e.number}
                          className="plate small"
                          aria-pressed={e.number === entry.number}
                          aria-label={`Number ${e.number}, ${e.team}`}
                          title={e.team}
                          onClick={() => go(car, e)}
                        >
                          {e.number}
                        </button>
                      ))}
                    </div>
                  )}
                </li>
              );
            })}
        </ul>
      </aside>

      <section
        ref={stageRef}
        className={`ex-stage ${fullscreen ? "is-fullscreen" : ""}`}
        aria-label={`3D model of the ${car.make} ${car.name}`}
      >
        <div className="stage-bar">
          <div className="tabs" role="group" aria-label="How to show the car">
            {modes.map(({ id, label, Icon }) => (
              <button
                key={id}
                aria-pressed={mode === id}
                onClick={() => {
                  if (id === mode) return;
                  if (id === "hosted") switchViewer(true);
                  else enterStudio(id);
                }}
              >
                <Icon size={16} aria-hidden="true" />
                {label}
              </button>
            ))}
          </div>
          {document.fullscreenEnabled && (
            <button
              className="btn ghost icon small"
              onClick={() => {
                void toggleFullscreen().catch(() => {});
              }}
              aria-label={fullscreen ? "Exit fullscreen" : "Enter fullscreen"}
              title={fullscreen ? "Exit fullscreen" : "Fullscreen"}
            >
              {fullscreen ? <Minimize size={17} /> : <Maximize size={17} />}
            </button>
          )}
        </div>
        <div className="stage-title">
          <h1>
            {!exterior && <span className="plate">{entry.number}</span>}
            <span>
              {car.make} {car.name}
            </span>
          </h1>
          <p>
            {exterior && ref
              ? showingFilm
                ? "Artist's studio film of the 2026 race car, by OpticalDreamSoft"
                : `Hosted model in its own livery. ${ref.assetLabel}`
              : `${entry.team}, ${platformLabel(car)}`}
          </p>
          {exterior && ref?.film && (
            <button
              className="btn small"
              aria-pressed={showArtistFilm}
              onClick={() => setShowArtistFilm(!showArtistFilm)}
            >
              {showArtistFilm ? "Back to the 3D exterior" : "Watch the artist's film"}
            </button>
          )}
        </div>
        <div className="stage-canvas">
          {exterior && ref ? (
            <div className="embed-wrap">
              {showingFilm && ref.film ? (
                <ExteriorFilm film={ref.film} />
              ) : (
                <ExteriorViewer
                  key={ref.id}
                  id={ref.id}
                  title={`${car.make} ${car.name} reference exterior on Sketchfab`}
                  poster={ref.poster}
                  materialOverrides={materialRecipeFor(ref.id)}
                  {...exteriorTuning[ref.id]}
                  onFallback={() => switchViewer(false)}
                />
              )}
              <div className="embed-credit">
                Model hosted by{" "}
                <a
                  href={
                    (showingFilm ? ref.film?.sourceUrl : undefined) ??
                    ref.sourceUrl ??
                    `https://sketchfab.com/3d-models/${ref.id}`
                  }
                  target="_blank"
                  rel="noreferrer"
                >
                  {showingFilm ? ref.film?.author : ref.author}
                </a>
                . {hostedNote}
              </div>
            </div>
          ) : (
            <Suspense fallback={<div className="study-loading">Preparing the 3D view…</div>}>
              <CarScene
                car={car}
                entry={entry}
                paint={studio === "garage" || (studio === "build" && !livery) ? "clay" : paint}
                studio={studio}
                compact={!!tunnelId && touch}
                air={air ?? undefined}
                pressure={pressure}
                clock={clock}
                selected={tunnelId ? null : selected}
                hovered={tunnelId ? null : hovered}
                onSelect={select}
                onHover={setHovered}
                exploded={tunnelId ? 0 : exploded}
                xray={!tunnelId && xray}
                bodyRemoved={!tunnelId && bodyRemoved}
                wheelsRemoved={!tunnelId && wheelsRemoved}
                sectioned={sectioned}
                rules={rules}
                focus={focus}
                dims={dims}
                spin={spin}
                onInteraction={() => setSpin(false)}
                onStill={setStill}
                preset={preset}
                presetNonce={nonce}
                // Parts on the floor are looked at under the workshop's lights.
                night={!tunnelId && night && studio !== "garage" && studio !== "build"}
                fontsReady={fonts}
              />
            </Suspense>
          )}
          {hoverName && !exterior && !tunnelId && <div className="hover-chip">{hoverName}</div>}
          {still && !exterior && <div className="still-note">Path-traced render. Drag to look around.</div>}
          {rules && !exterior && (
            <div className="legend" aria-label="Rule colour legend">
              {rulesUsed.map((r) => (
                <span key={r} title={ruleInfo[r].text}>
                  <i style={{ background: ruleInfo[r].color }} />
                  {ruleInfo[r].label}
                </span>
              ))}
            </div>
          )}
          {!exterior && studio === "cutaway" && (
            <div className="stage-rail" role="toolbar" aria-label="View options">
              <RailButton label="Remove bodywork" on={bodyRemoved} onClick={() => setBodyRemoved(!bodyRemoved)}>
                <Layers size={17} />
              </RailButton>
              <RailButton label="Remove wheels" on={wheelsRemoved} onClick={() => setWheelsRemoved(!wheelsRemoved)}>
                <Disc3 size={17} />
              </RailButton>
              <RailButton label="Open housings" on={sectioned} onClick={() => setSectioned(!sectioned)}>
                <PackageOpen size={17} />
              </RailButton>
              <RailButton label="X-ray" kbd="X" on={xray} onClick={() => setXray(!xray)}>
                <ScanEye size={17} />
              </RailButton>
              <RailButton
                label={selected ? "Isolate the part" : "Isolate a part: pick one first"}
                on={focus}
                disabled={!selected}
                onClick={() => setFocus(!focus)}
              >
                <Crosshair size={17} />
              </RailButton>
              <RailButton label="Rule colours" kbd="R" on={rules} onClick={() => setRules(!rules)}>
                <Palette size={17} />
              </RailButton>
              <RailButton label="Dimensions" kbd="D" on={dims} onClick={() => setDims(!dims)}>
                <Ruler size={17} />
              </RailButton>
              <RailButton label="Turntable" kbd="T" on={spin} onClick={() => setSpin(!spin)}>
                {spin ? <Pause size={17} /> : <Play size={17} />}
              </RailButton>
              <RailButton label="Night, lamps on" on={night} onClick={() => setNight(!night)}>
                {night ? <Moon size={17} /> : <Sun size={17} />}
              </RailButton>
              <RailButton label="Reset the view" onClick={reset}>
                <RotateCcw size={17} />
              </RailButton>
            </div>
          )}
        </div>
        {!exterior && studio === "cutaway" && (
          <div className="views" role="toolbar" aria-label="Camera views">
            {[presets.filter((p) => !isInspectionPreset(p.id)), presets.filter((p) => isInspectionPreset(p.id))].map(
              (group, i) => (
                <div key={i} role="group" aria-label={i ? "Inside the car" : "Around the car"}>
                  {group.map((p) => (
                    <button
                      key={p.id}
                      onClick={() => chooseView(p.id)}
                      title={`${p.label} view (${p.id === "running" ? 0 : presets.findIndex((view) => view.id === p.id) + 1})`}
                      aria-label={`${p.label} camera view`}
                      aria-pressed={preset === p.id}
                    >
                      {p.label}
                    </button>
                  ))}
                </div>
              ),
            )}
          </div>
        )}
        {!exterior && (
          <div className="stage-bottom">
            {studio === "tunnel" ? (
              <div className="tunnel-controls">
                <div role="group" aria-label="Wind tunnel view" className="tunnel-switch">
                  <button aria-pressed={!pressure} onClick={() => setPressure(false)}>Air</button>
                  <button aria-pressed={pressure} onClick={() => setPressure(true)}>Pressure</button>
                </div>
                {air && pressure && (
                  <div className="flow-legend" aria-label="Surface pressure relative to the incoming air">
                    <span>Lower</span><i /><span>Higher</span>
                  </div>
                )}
                <div className="tunnel-note" role="status">
                  {air === null ? (
                    <>The wind tunnel data couldn’t load.{" "}
                      <button onClick={() => { setStudy(undefined); retry((n) => n + 1); }}>Try again</button>
                    </>
                  ) : !air ? "Loading the airflow…" : (
                    <>
                      {pressure
                        ? "Blue shows where pressure falls below the incoming air. Amber shows where it rises."
                        : "The smoke follows the average flow. Watch it speed up over the roof and slow in the wake."}
                      <details>
                        <summary>How we worked it out</summary>
                        <p>Drag to look underneath. We simulated air around this model in 2.5 cm cells, with a moving road
                          and turning wheels.
                          We mirrored one side and averaged the flow over time. Small gaps, cooling ducts and crosswinds
                          are left out. For stability we treated the air as more viscous than it is on track. This is our own study, independent of the teams.</p>
                      </details>
                    </>
                  )}
                </div>
              </div>
            ) : studio !== "cutaway" ? (
              <TeardownBar mode={studio} car={car} clock={clock} onBuild={() => enterStudio("build")} />
            ) : (
              <>
                <div className="lift" style={{ "--f": exploded } as React.CSSProperties}>
                  <input
                    type="range"
                    min={0}
                    max={1}
                    step={0.01}
                    value={exploded}
                    onChange={(e) => {
                      setExploded(Number(e.target.value));
                      setExterior(false);
                    }}
                    aria-label="Lift layers"
                    aria-valuetext={`Stage ${stage.stage} of ${LAYER_STAGES.length - 1}: ${stage.label}. ${stage.detail}`}
                  />
                  <div className="lift-stops" role="group" aria-label="Lift stages">
                    {LAYER_STAGES.map((s) => (
                      <button
                        key={s.stage}
                        style={{ "--at": s.at } as React.CSSProperties}
                        className={exploded >= s.at - 0.005 ? "past" : ""}
                        aria-pressed={Math.abs(exploded - s.at) < 0.005}
                        title={s.detail}
                        onClick={() => {
                          setExploded(s.at);
                          setExterior(false);
                        }}
                      >
                        {s.short}
                      </button>
                    ))}
                  </div>
                </div>
                <div className="finish" role="group" aria-label="Finish">
                  {(
                    [
                      ["livery", "Livery"],
                      ["carbon", "Carbon"],
                      ["clay", "Clay"],
                    ] as [PaintMode, string][]
                  ).map(([m, l]) => (
                    <button
                      key={m}
                      aria-pressed={paint === m}
                      onClick={() => {
                        setPaint(m);
                        setExterior(false);
                      }}
                    >
                      <i className={m} />
                      {l}
                    </button>
                  ))}
                </div>
              </>
            )}
          </div>
        )}
      </section>

      <aside className="ex-right" aria-label="Details">
        <div className="tabs full" role="group" aria-label="Information panel">
          {(
            [
              ["part", "Systems"],
              ["car", "The car"],
              ["entry", `Crew #${entry.number}`],
            ] as [Tab, string][]
          ).map(([t, l]) => (
            <button key={t} aria-pressed={tab === t} onClick={() => setTab(t)}>
              {l}
            </button>
          ))}
        </div>
        {tab === "part" &&
          (sys ? (
            <div className="detail">
              <div className="detail-nav">
                <button
                  className="btn ghost small"
                  onClick={() => {
                    setSelected(null);
                    setFocus(false);
                  }}
                >
                  <ArrowLeft size={16} /> All systems
                </button>
                <button className="btn ghost icon small" aria-label="Previous system" onClick={() => step(-1)}>
                  <ChevronLeft size={18} />
                </button>
                <button className="btn ghost icon small" aria-label="Next system" onClick={() => step(1)}>
                  <ChevronRight size={18} />
                </button>
              </div>
              <h2>{sys.name}</h2>
              <span
                className="rule-badge"
                style={{ "--rule": ruleInfo[ruleFor(car, sys.id)].color } as React.CSSProperties}
              >
                <i />
                {ruleInfo[ruleFor(car, sys.id)].label}
              </span>
              {sys.id === "engine" && <EngineStill key={car.id} car={car} />}
              {engineeringDetailsFor(car, sys.id) && (
                <EngineeringDetailPanel
                  detail={engineeringDetailsFor(car, sys.id)!}
                  systemId={sys.id}
                  sectioned={sectioned}
                />
              )}
              {specsFor(car, sys.id).length > 0 && (
                <dl className="specs">
                  {specsFor(car, sys.id).map(([k, v]) => (
                    <div key={k}>
                      <dt>{k}</dt>
                      <dd>{v}</dd>
                    </div>
                  ))}
                </dl>
              )}
              <p className="rule-text">{ruleInfo[ruleFor(car, sys.id)].text}</p>
            </div>
          ) : (
            <div className="detail">
              <p>
                {touch
                  ? "Tap any part of the car, or pick a system, to see how it works. Drag to turn the car and pinch to zoom."
                  : "Click any part of the car, or pick a system, to see how it works. Drag to turn the car and scroll to zoom."}
              </p>
              <div className="parts">
                {groups.map((g) => {
                  const items = available.filter((s) => s.group === g);
                  if (!items.length) return null;
                  return (
                    <section key={g}>
                      <h3>{g}</h3>
                      {items.map((s) => (
                        <button
                          key={s.id}
                          className={hovered === s.id ? "hover" : ""}
                          onClick={() => select(s.id)}
                          onMouseEnter={() => setHovered(s.id)}
                          onMouseLeave={() => setHovered(null)}
                        >
                          {rules && <i style={{ background: ruleInfo[ruleFor(car, s.id)].color }} />}
                          {s.name}
                          <ChevronRight size={16} aria-hidden="true" />
                        </button>
                      ))}
                    </section>
                  );
                })}
              </div>
              <p className="viewer-provenance">
                Modelled by hand to published dimensions, by eye from the
                credited exterior and photographs, not from team drawings.
                Bodywork is close to the real car; what is under it follows
                the published layout, with parts that teams keep private filled
                in from common practice.
              </p>
              {!touch && (
                <dl className="shortcuts" aria-label="Keyboard shortcuts">
                  {(
                    [
                      ["1 to 0", "Camera views"],
                      ["E", "Lift a layer"],
                      ["X", "X-ray"],
                      ["R", "Rule colours"],
                      ["D", "Dimensions"],
                      ["T", "Turntable"],
                      ["Esc", "Deselect"],
                    ] as [string, string][]
                  ).map(([key, what]) => (
                    <div key={key}>
                      <dt>
                        <kbd>{key}</kbd>
                      </dt>
                      <dd>{what}</dd>
                    </div>
                  ))}
                </dl>
              )}
            </div>
          ))}
        {tab === "car" && (
          <div className="detail">
            <h2>
              {car.make} {car.name}
            </h2>
            <span className="kicker">
              {car.category}, racing since {car.debut}
            </span>
            {exterior && ref && (
              <div className="note">
                <span>About the visible model</span>
                <p>{hostedNote}</p>
                <small>
                  The technical specifications below describe the selected car
                  family. The exterior keeps its own finish and livery.
                </small>
              </div>
            )}
            <p>{car.summary}</p>
            <dl className="specs">
              {(
                [
                  ["Ruleset", platformLabel(car)],
                  ["Engine", car.engine.label],
                  ["Hybrid", car.hybrid ? car.hybrid.label : "None"],
                  ["Gearbox", car.gearbox],
                  ["Chassis", car.chassis],
                  ["Drive", car.drive],
                  ["Tyres", car.tyres],
                ] as [string, string][]
              ).map(([k, v]) => (
                <div key={k}>
                  <dt>{k}</dt>
                  <dd>{v}</dd>
                </div>
              ))}
            </dl>
            <div className="note">
              <span>How to spot it</span>
              <ul>
                {car.identify.map((i) => (
                  <li key={i}>{i}</li>
                ))}
              </ul>
            </div>
            {!exterior && (
              <div className="engineering-car-summary">
                <h3>Engineering architecture</h3>
                <p>{carEngineeringSummary(car).architecture}</p>
                <p>{carEngineeringSummary(car).suspension}</p>
                <small>{carEngineeringSummary(car).caveat}</small>
              </div>
            )}
            <a className="text-link" href={car.source} target="_blank" rel="noreferrer">
              Source for this car
            </a>
          </div>
        )}
        {tab === "entry" && (
          <div className="detail">
            <h2>{entry.team}</h2>
            <span className="kicker">
              {entry.nation}, {car.category}
              {entry.proAm ? " Pro-Am" : ""}
            </span>
            <ol className="crew">
              {entry.drivers.map((d) => (
                <li key={d}>{d}</li>
              ))}
            </ol>
            <div className="palette" aria-label="Colours of this study">
              {[entry.livery.base, entry.livery.second, entry.livery.accent].map((c, i) => (
                <div key={i}>
                  <i style={{ background: c }} />
                  <code>{c}</code>
                </div>
              ))}
            </div>
            <p className="viewer-provenance">
              Crew from the provisional entry list V2 (5 May 2026). The colour
              scheme is a study based on this entry, not official artwork.
            </p>
          </div>
        )}
      </aside>

      <section className="entries-strip" aria-label={`${car.make} ${car.name} entries`}>
        <div className="strip-head">
          <h2>
            {list.length} {list.length === 1 ? "entry" : "entries"} for the {car.make} {car.name}
          </h2>
          <a className="text-link" {...linkProps("field", { class: car.category })}>
            See the whole {car.category} field
          </a>
        </div>
        <div className="strip">
          {list.map((e) => (
            <button
              key={e.number}
              className="strip-card"
              onClick={() => {
                go(car, e);
                stageRef.current?.scrollIntoView({ block: "center" });
              }}
              aria-pressed={e.number === entry.number}
            >
              <StudyImage entry={e.number} alt="" />
              <span className="plate small">{e.number}</span>
              <strong>{e.team}</strong>
              <span className="strip-crew">{e.drivers.map(surname).join(", ")}</span>
            </button>
          ))}
        </div>
      </section>
    </main>
  );
}
