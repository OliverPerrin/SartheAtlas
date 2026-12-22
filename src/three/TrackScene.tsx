import { useEffect, useMemo, useRef, useState } from "react";
import type { RefObject } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { OrbitControls } from "@react-three/drei";
import * as THREE from "three";
import type { OrbitControls as OrbitImpl } from "three-stdlib";
import { Compass, Minus, Mountain, Plus } from "lucide-react";
import type { ClassName } from "../data/cars.ts";
import { classOrder } from "../data/cars.ts";
import { loadGround } from "../data/circuitGround.ts";
import type { CircuitGround } from "../data/circuitGround.ts";
import { lapGaps } from "../data/lapGaps.ts";
import { fractionAtTime, speedAt, speedModel } from "../data/lapModel.ts";
import { loadPreparedBuildings } from "../data/preparedBuildings.ts";
import { onRaceHour, phaseOf, raceHour } from "../data/racePhase.ts";
import { clamp, darkness, mix, smooth, sunHeight } from "../data/sky.ts";
import { lapTargets } from "../data/track.ts";
import { pointAt } from "../data/trackGeo.ts";
import type { TrackGeo } from "../data/trackGeo.ts";
import { createPins, settlePins, settlePlates } from "../components/cornerPins.ts";
import { createDroneRig, droneCast } from "../components/droneRig.ts";
import { cornerShift, fitLap, lapFrame } from "../components/frameTrack.ts";
import { speedRGB } from "../components/speedColour.ts";
import { useFonts } from "../components/useFonts.ts";
import { SceneBoundary } from "./CarScene.tsx";
import { createDiorama, ROAD_HALF } from "./diorama.ts";
import type { Diorama } from "./diorama.ts";
import { createLightCars } from "./lightCars.ts";
import type { DroneCarState } from "./lightCars.ts";
import RailButton from "../components/RailButton.tsx";
import "../components/CircuitPins.css";
import "./TrackScene.css";

export type ColorMode = "sections" | "speed";
export type CamMode = "overview" | "follow";
export type Tick = {
  cls: ClassName;
  speed: number;
  fraction: number;
  lap: number;
  elapsed: number;
};

type Props = {
  cameraReset?: number;
  track: TrackGeo;
  mode: ColorMode;
  playing: boolean;
  timeScale: number;
  cam: CamMode;
  follow: ClassName;
  activeCorner: string | null;
  focusFraction?: number | null;
  /** Race time of the lap, shared with the aerial map and the scrubber. */
  clock: RefObject<number>;
  /** Changes whenever somebody moves the lap by hand. */
  seek: number;
  onCorner: (name: string) => void;
  onOverview: () => void;
  onTick: (t: Tick) => void;
  visible: Record<ClassName, boolean>;
};

/** The same lens as the aerial map, so both views frame the lap alike. */
const LENS = (2 * Math.atan(1 / 3) * 180) / Math.PI;
const ROAD_LENS = 58;
export const RELIEF = 3;

type Hands = { zoom: (by: number) => void };

function Model({
  diorama,
  pinLayer,
  relief,
  hands,
  ...p
}: Props & {
  diorama: Diorama;
  pinLayer: RefObject<HTMLDivElement | null>;
  relief: number;
  hands: RefObject<Hands | null>;
}) {
  const { camera, size, scene, invalidate, gl } = useThree();
  const controls = useRef<OrbitImpl>(null);
  const latest = useRef(p);
  useEffect(() => {
    latest.current = p;
    invalidate();
  });
  const rig = useMemo(() => createDroneRig(p.track, lapGaps), [p.track]);
  const fontsReady = useFonts();
  const cars = useRef<ReturnType<typeof createLightCars> | null>(null);
  const eye = useRef({
    goal: null as { at: THREE.Vector3; look: THREE.Vector3 } | null,
    placed: false,
    open: p.cam === "follow" ? 1 : 0,
    height: p.cam === "follow" ? 1 : relief,
    heading: null as number | null,
    lit: "",
    shadowAt: new THREE.Vector3(Infinity, 0, 0),
    lastTick: -Infinity,
    seek: -1,
  });

  useEffect(() => {
    scene.fog = diorama.fog;
    gl.shadowMap.enabled = true;
    gl.shadowMap.type = THREE.PCFShadowMap;
    gl.shadowMap.autoUpdate = false;
    return () => {
      scene.fog = null;
    };
  }, [scene, gl, diorama]);
  useEffect(() => onRaceHour(() => invalidate()), [invalidate]);

  // Signs and plates are page elements laid over the picture.
  const signs = useMemo(() => {
    const pins = createPins(p.track, (name) => latest.current.onCorner(name));
    const plates = classOrder.map((cls) => {
      const element = document.createElement("div");
      element.className = "car-pin";
      element.style.setProperty("--cls", lapTargets[cls].color);
      element.innerHTML = '<svg viewBox="-13 -13 26 26"><path d="M0 -11L8 9L0 4.5L-8 9Z"/></svg><b></b>';
      element.querySelector("b")!.textContent = droneCast().find((c) => c.car.category === cls)!.entry.number;
      return element;
    });
    return { pins, plates };
  }, [p.track]);
  useEffect(() => {
    const layer = pinLayer.current;
    const all = [...signs.pins.map((pin) => pin.element), ...signs.plates];
    layer?.append(...all);
    invalidate();
    return () => all.forEach((element) => element.remove());
  }, [signs, pinLayer, invalidate]);

  // The cars themselves, for whenever the eye is close enough to see them.
  useEffect(() => {
    if (!fontsReady) return;
    const made = createLightCars(droneCast(), diorama.group, invalidate);
    cars.current = made;
    invalidate();
    return () => {
      cars.current = null;
      made.dispose();
    };
  }, [fontsReady, diorama, invalidate]);

  // Where the eye should be: over the whole lap, a corner, or a point of it.
  const { cam, activeCorner, focusFraction, cameraReset, track } = p;
  useEffect(() => {
    if (cam === "follow") {
      eye.current.heading = null;
      invalidate();
      return;
    }
    // Square to the block, so its edges lie straight across the screen.
    const lap = lapFrame(size.width, size.height);
    const frame = { ...lap, bearing: lap.bearing ? 90 : 0 };
    const corner = activeCorner ? track.corners.find((c) => c.name === activeCorner) : null;
    const spot = corner ? corner.fraction : focusFraction;
    const turn = (frame.bearing * Math.PI) / 180;
    let look: THREE.Vector3, distance: number, tilt: number;
    if (spot != null) {
      const at = pointAt(track, spot);
      look = new THREE.Vector3(at.x, at.y * relief, at.z);
      distance = 1150;
      tilt = 57;
      // Step back along the ground until the corner stands where it should.
      const up = corner ? (-cornerShift(size.width) / (size.height / 2)) * Math.tan((LENS * Math.PI) / 360) : 0;
      const lean = (tilt * Math.PI) / 180;
      const back = (distance * up) / (Math.cos(lean) - up * Math.sin(lean));
      look.x -= Math.sin(turn) * back;
      look.z += Math.cos(turn) * back;
    } else {
      const fit = fitLap(track, { ...frame, pitch: 50 });
      look = new THREE.Vector3(fit.x, 20 * relief, fit.z);
      distance = (1.5 * size.height) / fit.scale;
      tilt = 50;
    }
    const lean = (tilt * Math.PI) / 180;
    const at = new THREE.Vector3(
      look.x - Math.sin(turn) * Math.sin(lean) * distance,
      look.y + Math.cos(lean) * distance,
      look.z + Math.cos(turn) * Math.sin(lean) * distance,
    );
    const still = !eye.current.placed || matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (still && controls.current) {
      camera.position.copy(at);
      controls.current.target.copy(look);
      controls.current.update();
      eye.current.placed = true;
      eye.current.goal = null;
    } else eye.current.goal = { at, look };
    invalidate();
  }, [cam, activeCorner, focusFraction, cameraReset, track, relief, size.width, size.height, camera, invalidate]);

  useEffect(() => {
    hands.current = {
      zoom: (by) => {
        const target = controls.current?.target;
        if (!target) return;
        const at = camera.position.clone().sub(target);
        at.setLength(clamp(at.length() * by, 60, 16000)).add(target);
        eye.current.goal = { at, look: target.clone() };
        invalidate();
      },
    };
  }, [hands, camera, invalidate]);

  const scratch = useMemo(
    () => ({
      a: new THREE.Vector3(),
      b: new THREE.Vector3(),
      states: classOrder.map(() => ({ x: 0, z: 0, heading: 0, visible: false })) as DroneCarState[],
    }),
    [],
  );
  useFrame((_, step) => {
    const now = performance.now();
    const props = latest.current;
    const e = eye.current;
    const dt = Math.min(step, 0.1);
    if (props.playing) props.clock.current += dt * props.timeScale;
    const riding = props.cam === "follow";
    const lens = camera as THREE.PerspectiveCamera;

    // The height of the model eases to life size when the eye goes down to the road.
    const goalHeight = riding ? 1 : relief;
    const before = e.height;
    e.height += (goalHeight - e.height) * (1 - Math.exp(-dt * 5));
    if (Math.abs(e.height - goalHeight) < 0.004) e.height = goalHeight;
    e.open += ((riding ? 1 : 0) - e.open) * (1 - Math.exp(-dt * 5));
    if (Math.abs(e.open - (riding ? 1 : 0)) < 0.004) e.open = riding ? 1 : 0;
    diorama.relief.scale.y = e.height;
    const moving = before !== e.height || (e.open !== 0 && e.open !== 1);

    // Cars: the same rig, line and clock as the aerial map.
    const frame = rig.place(props.clock.current, props.follow, props.visible);
    const states = rig.states();
    const distance = controls.current ? camera.position.distanceTo(controls.current.target) : 9999;
    const heights: number[] = [];
    classOrder.forEach((cls, i) => {
      const model = speedModel(props.track, cls);
      const f = fractionAtTime(model, props.clock.current + lapGaps[cls], props.track.length);
      const rear = pointAt(props.track, f - 10 / props.track.length),
        front = pointAt(props.track, f + 10 / props.track.length);
      const y = pointAt(props.track, f).y * e.height + diorama.lapUniforms.uLift.value * e.height + 0.05;
      heights.push(y);
      Object.assign(scratch.states[i], states[i], {
        x: frame.x + states[i].x,
        z: frame.z + states[i].z,
        y,
        pitch: Math.atan2((front.y - rear.y) * e.height, Math.hypot(front.x - rear.x, front.z - rear.z)),
        visible: props.visible[cls] && (riding || distance < 2600),
      });
    });
    const me = classOrder.indexOf(props.follow);

    if (riding) {
      // Behind and above the car, looking where the road goes.
      const ahead = pointAt(props.track, frame.fraction + 34 / props.track.length);
      const wanted = Math.atan2(ahead.z - frame.z, ahead.x - frame.x);
      if (e.heading === null || e.seek !== props.seek) e.heading = wanted;
      const off = Math.atan2(Math.sin(wanted - e.heading), Math.cos(wanted - e.heading));
      e.heading += off * (1 - Math.exp(-dt * 4.5));
      const y = heights[me];
      camera.position.set(
        frame.x - Math.cos(e.heading) * 11.5,
        y + 4.1,
        frame.z - Math.sin(e.heading) * 11.5,
      );
      // Never under the brow of a hill behind the car.
      const floor = diorama.heightAt(camera.position.x, camera.position.z) * e.height + 2;
      camera.position.y = Math.max(camera.position.y, floor);
      camera.lookAt(frame.x + Math.cos(e.heading) * 14, y + 1.3, frame.z + Math.sin(e.heading) * 14);
      e.placed = false;
    } else if (e.goal && controls.current) {
      const k = 1 - Math.exp(-dt * 3.4);
      camera.position.lerp(e.goal.at, k);
      controls.current.target.lerp(e.goal.look, k);
      if (camera.position.distanceTo(e.goal.at) < distance * 0.002) e.goal = null;
      controls.current.update();
    }
    e.seek = props.seek;
    const fov = riding ? ROAD_LENS : LENS;
    const near = riding ? 0.6 : clamp(distance * 0.02, 2, 120);
    if (lens.fov !== fov || Math.abs(lens.near / near - 1) > 0.1) {
      lens.fov = fov;
      lens.near = near;
      lens.far = riding ? 12000 : 32000;
      lens.updateProjectionMatrix();
    }
    // On a phone the panels cover the lower part of the picture: move it up.
    const up = riding && size.width <= 820 ? Math.round(size.height * 0.16) : 0;
    if ((lens.view?.enabled ? lens.view.offsetY : 0) !== up || (up && lens.view?.fullHeight !== size.height)) {
      if (up) lens.setViewOffset(size.width, size.height, 0, up, size.width, size.height);
      else lens.clearViewOffset();
    }
    camera.updateMatrixWorld();
    diorama.follow(camera.position);

    // The lap keeps a readable width on screen, down to the width of the road.
    const half = riding ? ROAD_HALF : clamp(distance * 0.0042, ROAD_HALF + 1, 34);
    const u = diorama.lapUniforms;
    u.uHalf.value = half;
    u.uFar.value = riding ? 0 : 1;
    u.uLift.value = riding ? 0.06 : 0.3 + half * 0.05;
    u.uSpeed.value += ((props.mode === "speed" ? 1 : 0) - u.uSpeed.value) * (1 - Math.exp(-dt * 7));
    if (Math.abs(u.uSpeed.value - (props.mode === "speed" ? 1 : 0)) < 0.01)
      u.uSpeed.value = props.mode === "speed" ? 1 : 0;

    // Light and shadow are redrawn only when something they depend on moves.
    const race = raceHour();
    const focus = riding ? scratch.a.set(frame.x, heights[me], frame.z) : undefined;
    const lit = `${race.toFixed(2)} ${riding} ${e.open.toFixed(3)} ${e.height.toFixed(3)}`;
    if (lit !== e.lit || (focus && focus.distanceTo(e.shadowAt) > 90)) {
      e.lit = lit;
      if (focus) e.shadowAt.copy(focus);
      diorama.setLight(race, e.open, focus);
      gl.shadowMap.needsUpdate = true;
    }

    // Drawn oversize from afar, true size from the road.
    const scale = riding ? 1 : mix(1.2, 9, smooth(80, 2600, distance));
    scratch.b.copy(camera.position).sub(scratch.a.set(frame.x, heights[me], frame.z)).normalize();
    cars.current?.update(dt || 0.016, phaseOf(race), scratch.states, scale, scratch.b);

    cars.current?.showBeams(!riding);
    diorama.aimLamps(
      frame.x,
      heights[me],
      frame.z,
      frame.heading,
      riding ? Math.max(0.12 * smooth(-12, 2, -sunHeight(race)), darkness(race)) : 0,
    );

    // Signs and plates.
    const project = (x: number, y: number, z: number) => {
      const v = scratch.a.set(x, y, z).project(camera);
      const down = ((1 - v.y) / 2) * size.height;
      // Nothing under the bar at the foot of the page.
      return v.z > 1 || down > size.height - 30 ? null : { x: ((v.x + 1) / 2) * size.width, y: down };
    };
    const layer = pinLayer.current;
    if (layer) layer.hidden = riding;
    if (!riding) {
      const view = camera.getWorldDirection(scratch.b);
      const turn = Math.atan2(view.x, -view.z),
        lean = Math.abs(view.y);
      const lift = u.uLift.value;
      const foot = (pin: (typeof signs.pins)[number]) => {
        const c = pin.corner;
        return project(c.x, (pointAt(props.track, c.fraction).y + lift) * e.height, c.z);
      };
      for (const pin of signs.pins) {
        const at = foot(pin);
        pin.element.style.display = at ? "" : "none";
        if (at) pin.element.style.transform = `translate(${at.x.toFixed(1)}px,${at.y.toFixed(1)}px)`;
      }
      settlePins(
        signs.pins,
        foot,
        ({ out: [x, z] }) => [
          x * Math.cos(turn) + z * Math.sin(turn),
          (z * Math.cos(turn) - x * Math.sin(turn)) * lean,
        ],
        props.activeCorner,
        { right: size.width > 1180 ? size.width - 300 : size.width - 6, names: size.width > 700 || distance < 4000 },
      );
      const plates: Parameters<typeof settlePlates>[0] = [];
      signs.plates.forEach((element, i) => {
        const state = scratch.states[i];
        const at = props.visible[classOrder[i]] ? project(state.x, state.y ?? 0, state.z) : null;
        element.style.display = at ? "" : "none";
        element.classList.toggle("followed", classOrder[i] === props.follow);
        element.classList.toggle("close", distance < 2000);
        if (!at) return;
        plates.push({ element, at });
        element.style.transform = `translate(${at.x.toFixed(1)}px,${at.y.toFixed(1)}px)`;
        const way = state.heading - turn;
        element.style.setProperty(
          "--heading",
          `${(Math.atan2(Math.sin(way) * lean, Math.cos(way)) + Math.PI / 2).toFixed(3)}rad`,
        );
      });
      settlePlates(plates, signs.pins);
    }
    if (now - e.lastTick > 100 || !props.playing) {
      e.lastTick = now;
      props.onTick({
        cls: frame.cls,
        fraction: frame.fraction,
        speed: frame.kmh,
        lap: frame.lap,
        elapsed: frame.elapsed,
      });
    }
    if (moving || e.goal || u.uSpeed.value % 1 !== 0) invalidate();
  });

  return (
    <>
      <primitive object={diorama.group} />
      <OrbitControls
        ref={controls}
        makeDefault
        enabled={p.cam === "overview"}
        maxPolarAngle={Math.PI * 0.47}
        minDistance={60}
        maxDistance={16000}
        enableDamping
        zoomToCursor
        onStart={() => (eye.current.goal = null)}
        onChange={() => invalidate()}
      />
    </>
  );
}

export function TrackScene(p: Props) {
  const host = useRef<HTMLDivElement>(null);
  const pinLayer = useRef<HTMLDivElement>(null);
  const hands = useRef<Hands | null>(null);
  const [active, setActive] = useState(true);
  const [exaggerated, setExaggerated] = useState(true);
  useEffect(() => {
    if (!host.current) return;
    let inView = true;
    const update = () => setActive(inView && !document.hidden);
    const observer = new IntersectionObserver(([entry]) => {
      inView = entry.isIntersecting;
      update();
    });
    observer.observe(host.current);
    document.addEventListener("visibilitychange", update);
    update();
    return () => {
      observer.disconnect();
      document.removeEventListener("visibilitychange", update);
    };
  }, []);

  const [ground, setGround] = useState<CircuitGround | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let live = true;
    loadGround(p.track).then(
      (data) => live && setGround(data),
      () => live && setFailed(true),
    );
    return () => {
      live = false;
    };
  }, [p.track]);
  const [diorama, setDiorama] = useState<Diorama | null>(null);
  const [buildings, setBuildings] = useState<"loading" | "ready" | "unavailable">("loading");
  useEffect(() => {
    if (!ground) return;
    let live = true;
    const model = speedModel(p.track, "Hypercar");
    const phone = matchMedia("(max-width: 820px), (pointer: coarse)").matches;
    const made = createDiorama(
      p.track,
      ground,
      (f) => speedRGB(speedAt(model, Math.min(f, 0.99999)) * 3.6),
      phone,
    );
    queueMicrotask(() => live && setDiorama(made));
    if (p.track.context?.layers?.buildings)
      loadPreparedBuildings(p.track).then(
        (data) => {
          if (!live) return;
          made.addBuildings(data);
          setBuildings("ready");
        },
        () => live && setBuildings("unavailable"),
      );
    else queueMicrotask(() => live && setBuildings("unavailable"));
    return () => {
      live = false;
      setDiorama(null);
      made.dispose();
    };
  }, [ground, p.track]);

  const relief = exaggerated ? RELIEF : 1;
  const riding = p.cam === "follow";
  return (
    <SceneBoundary note="This browser could not start WebGL, which the scale model needs. The lap and the elevation profile below still work.">
      <div
        className="model-wrap"
        ref={host}
        data-context-status={p.track.contextStatus}
        data-buildings-status={buildings}
        data-model-ready={Boolean(diorama)}
        data-riding={riding}
      >
        {diorama && (
          <Canvas
            aria-label="Scale model of the circuit: ground, woods, roads and buildings"
            dpr={[1, 1.75]}
            shadows
            frameloop={active && p.playing ? "always" : "demand"}
            camera={{ position: [-6000, 9000, 0], fov: LENS, near: 20, far: 32000 }}
            gl={{ antialias: true, alpha: true }}
          >
            <Model
              {...p}
              playing={active && p.playing}
              diorama={diorama}
              pinLayer={pinLayer}
              relief={relief}
              hands={hands}
            />
          </Canvas>
        )}
        <div className="model-shade" aria-hidden="true" />
        <div className="model-pins" ref={pinLayer} />
        {!diorama && (
          <div className="model-loading" role="status">
            {failed ? "The scale model could not load. The aerial map still works." : "Building the scale model…"}
          </div>
        )}
        {!riding && (
          <div className="stage-rail" role="group" aria-label="Model view">
            <RailButton label="Zoom in" onClick={() => hands.current?.zoom(0.62)}>
              <Plus size={18} />
            </RailButton>
            <RailButton label="Zoom out" onClick={() => hands.current?.zoom(1.6)}>
              <Minus size={18} />
            </RailButton>
            <RailButton label="Show the whole circuit" onClick={p.onOverview}>
              <Compass size={18} />
            </RailButton>
            <RailButton label="Heights ×3" on={exaggerated} onClick={() => setExaggerated(!exaggerated)}>
              <Mountain size={17} />
            </RailButton>
          </div>
        )}
        <p className="model-note">
          <span>
            {riding
              ? "Modelled driving line, road drawn 14 m wide."
              : `${exaggerated ? "Heights ×3." : "True heights."} Trees fill the mapped woods. Track drawn wide.`}
          </span>
          <span>
            © <a href="https://geoservices.ign.fr/bdtopo" target="_blank" rel="noreferrer">IGN</a> RGE ALTI, BD TOPO. Track ©{" "}
            <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">
              OpenStreetMap contributors
            </a>
          </span>
        </p>
      </div>
    </SceneBoundary>
  );
}
