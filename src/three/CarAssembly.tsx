import { Suspense, useEffect } from "react";
import type { ReactNode } from "react";
import type { Car } from "../data/cars.ts";
import type { Entry } from "../data/entries.ts";
import type { SystemId } from "../data/systems.ts";
import { modelUrl } from "../data/carModels.ts";
import type { Body } from "./body.ts";
import { Callouts } from "./Callouts.tsx";
import { loadCarMesh, marksOf, ModelLoadError, readCarMesh } from "./carGlb.ts";
import type { CarMesh } from "./carGlb.ts";
import { studyDetailPolicy } from "./detailPolicy.ts";
import type { PaintMode } from "./livery.ts";
import { ModelBrake, ModelPaint, ModelSystem, ModelWheel } from "./ModelledCar.tsx";
import { CockpitModel, EngineModel, GearboxModel } from "./ModelledInternals.tsx";
import { NightLights } from "./NightLights.tsx";
import { Part, useBody } from "./Part.tsx";
import { useView } from "./primitives.tsx";
import type { Shape } from "./shapes.ts";
import { usesGarage } from "./teardown.ts";
import { useTeardown } from "./teardownLayout.ts";

export type ModelProps = {
  car: Car;
  entry: Entry;
  paint: PaintMode;
  exploded: number;
  onSelect: (id: SystemId) => void;
  onHover: (id: SystemId | null) => void;
  fontsReady: boolean;
  onDetailReady?: () => void;
  /**
   * Told when parts are waiting on the file with everything under the skin and
   * it did not arrive. Returns what to call once they no longer are.
   */
  onInsideMissing?: () => () => void;
  /** Counts the times the viewer has asked for a missing file again. */
  attempt?: number;
};

type Common = Pick<ModelProps, "exploded" | "onSelect" | "onHover">;

const UNDER_THE_SKIN: readonly SystemId[] = ["engine", "gearbox", "fuel", "hybrid", "cooling", "suspension"];

/** Reads a model file, or hands the scene an error it can explain. */
function read(id: string, file: "exterior" | "cabin") {
  const mesh = readCarMesh(modelUrl(id, file));
  if (!mesh) throw new ModelLoadError(`The ${file} model of ${id} could not be loaded.`);
  return mesh;
}

function DetailReady({ onReady, identity }: { onReady?: () => void; identity: string }) {
  useEffect(() => {
    onReady?.();
  }, [onReady, identity]);
  return null;
}

/** Frees a model's buffers on the graphics card once it is off screen. */
function useRelease(mesh: CarMesh | null) {
  useEffect(
    () => () => {
      for (const geometry of Object.values(mesh ?? {})) geometry.dispose();
    },
    [mesh],
  );
}

/**
 * A car from its model files: the exterior and cabin straight away, and what
 * is under the skin once the viewer opens it up.
 */
export function CarAssembly({
  car,
  entry,
  paint,
  exploded,
  onSelect,
  onHover,
  fontsReady,
  onDetailReady,
  onInsideMissing,
  attempt = 0,
}: ModelProps) {
  const { shape, body } = useBody(car);
  void loadCarMesh(modelUrl(car.id, "cabin"));
  const mesh = read(car.id, "exterior");
  const cabin = read(car.id, "cabin");
  useRelease(mesh);
  useRelease(cabin);
  const view = useView();
  const teardown = useTeardown();
  const detail = studyDetailPolicy({ ...view, teardown: usesGarage(teardown.mode) }, exploded);
  useEffect(() => {
    if (view.hovered && UNDER_THE_SKIN.includes(view.hovered)) void loadCarMesh(modelUrl(car.id, "inside"));
  }, [view.hovered, car.id]);
  const common = { exploded, onSelect, onHover };
  const under = { car, attempt, onMissing: onInsideMissing };
  const labels = (system: SystemId, from?: CarMesh) => (
    <Callouts system={system} body={body} shape={shape} marks={marksOf(from)} />
  );
  // The roof keeps the studio's light out of the cabin while it is on.
  const dim = view.bodyRemoved || view.xray || exploded > 0.1 || usesGarage(teardown.mode) ? 1 : 0.5;
  return (
    <ModelPaint car={car} entry={entry} mode={paint} length={body.spec.length} fontsReady={fontsReady}>
      {!view.bodyRemoved && (
        <Part id="body" offset={[0, 1.8, 0]} layer="bodywork" rise={[0, 2.8, 0]} riseLayer="cooling" {...common} pickable={!view.xray}>
          <ModelSystem mesh={mesh} part="body" car={car} />
          {labels("body")}
        </Part>
      )}
      {/* The wing and lamps leave with the bodywork unless someone asks to
          inspect them. */}
      {(!view.bodyRemoved || view.selected === "wing") && (
        <Part id="wing" offset={[-0.55, 1.45, 0]} layer="bodywork" rise={[-0.2, 2.4, 0]} riseLayer="cooling" {...common}>
          <ModelSystem mesh={mesh} part="wing" car={car} />
          {labels("wing")}
        </Part>
      )}
      {(!view.bodyRemoved || view.selected === "lights") && (
        <Part id="lights" offset={[-0.45, 0.8, 0]} layer="bodywork" rise={[-0.2, 2.4, 0]} riseLayer="cooling" {...common}>
          <ModelSystem mesh={mesh} part="lights" car={car} />
          <NightLights body={body} mesh={mesh} />
          {labels("lights")}
        </Part>
      )}
      <Part id="floor" offset={[0, -0.18, 0]} layer="structure" {...common}>
        <ModelSystem mesh={mesh} part="floor" car={car} />
        {labels("floor")}
      </Part>
      <Part id="chassis" offset={[0, 0.32, 0]} layer="structure" {...common}>
        <ModelSystem mesh={cabin} part="chassis" car={car} dim={dim} />
        {labels("chassis", cabin)}
      </Part>
      <Part id="cockpit" offset={[0.03, 0.72, 0]} layer="cabin" {...common}>
        <CockpitModel car={car} cabin={cabin} accent={entry.livery.accent} dim={dim} />
        {labels("cockpit", cabin)}
        <DetailReady onReady={onDetailReady} identity={`${car.id}/cockpit`} />
      </Part>
      {/* The tailpipes show on a closed car; the rest of the engine joins them. */}
      <Part id="engine" offset={[-0.08, 0.5, 0]} layer="cabin" {...common}>
        <ModelSystem mesh={mesh} part="engine" car={car} />
        {detail.internals && (
          <Inside {...under}>
            {(inside) => (
              <>
                <EngineModel car={car} inside={inside} />
                {labels("engine", inside)}
              </>
            )}
          </Inside>
        )}
      </Part>
      {detail.internals && (
        <Inside {...under}>
          {(inside) => (
            <>
              <Machinery car={car} inside={inside} common={common} labels={labels} />
              <DetailReady onReady={onDetailReady} identity={`${car.id}/mechanical`} />
            </>
          )}
        </Inside>
      )}
      {detail.wheelEnds && (
        <Inside {...under}>
          {(inside) => (
            <>
              {([true, false] as const).flatMap((front) =>
                ([1, -1] as const).map((side) => (
                  <Part key={`${front}${side}`} id="suspension" offset={[0, 0.04, side * 0.32]} layer="cabin" {...common}>
                    <group scale={[1, 1, side]}>
                      <ModelSystem mesh={inside} part={front ? "suspension.front" : "suspension.rear"} system="suspension" car={car} />
                    </group>
                    {front && side === 1 && labels("suspension", inside)}
                  </Part>
                )),
              )}
              <DetailReady onReady={onDetailReady} identity={`${car.id}/suspension`} />
            </>
          )}
        </Inside>
      )}
      <Corners car={car} body={body} shape={shape} mesh={mesh} common={common} wheels={!view.wheelsRemoved} />
    </ModelPaint>
  );
}

type InsideProps = {
  car: Car;
  attempt: number;
  onMissing?: () => () => void;
  children: (inside: CarMesh) => ReactNode;
};

/**
 * Whatever needs the file with everything under the skin, once it is here. The
 * car stays up without it, and each new attempt starts afresh.
 */
function Inside({ attempt, ...props }: InsideProps) {
  return (
    <Suspense key={attempt} fallback={null}>
      <Loaded {...props} />
    </Suspense>
  );
}

function Loaded({ car, onMissing, children }: Omit<InsideProps, "attempt">) {
  const inside = readCarMesh(modelUrl(car.id, "inside"));
  useRelease(inside);
  useEffect(() => (inside ? undefined : onMissing?.()), [inside, onMissing]);
  return inside && children(inside);
}

function Machinery({
  car,
  inside,
  common,
  labels,
}: {
  car: Car;
  inside: CarMesh;
  common: Common;
  labels: (system: SystemId, from?: CarMesh) => ReactNode;
}) {
  const gt = car.category === "LMGT3";
  return (
    <>
      <Part id="fuel" offset={[0, 0.5, 0]} layer="cabin" {...common}>
        <ModelSystem mesh={inside} part="fuel" car={car} />
        {labels("fuel", inside)}
      </Part>
      <Part id="gearbox" offset={[-0.48, 0.34, 0]} layer="cabin" {...common}>
        <GearboxModel car={car} inside={inside} />
        {labels("gearbox", inside)}
      </Part>
      {car.hybrid && (
        <Part id="hybrid" offset={car.hybrid.kind === "LMH front axle" ? [0.45, 0.38, 0] : [-0.15, 0.34, 0]} layer="cabin" {...common}>
          <ModelSystem mesh={inside} part="hybrid" car={car} />
          {labels("hybrid", inside)}
        </Part>
      )}
      {/* One radiator in a GT's nose; a prototype has a set in each sidepod. */}
      {(gt ? [1] : [1, -1]).map((side) => (
        <Part key={side} id="cooling" offset={gt ? [0.55, 0.22, 0] : [0.06, 0.22, side * 0.55]} layer="cooling" {...common}>
          <group scale={[1, 1, side]}>
            <ModelSystem mesh={inside} part="cooling" car={car} />
          </group>
          {side === 1 && labels("cooling", inside)}
        </Part>
      ))}
    </>
  );
}

function Corners({
  car,
  body,
  shape,
  mesh,
  common,
  wheels,
}: {
  car: Car;
  body: Body;
  shape: Shape;
  mesh: CarMesh;
  common: Common;
  wheels: boolean;
}) {
  return [body.frontX, body.rearX].flatMap((x, i) =>
    ([1, -1] as const).map((side) => {
      const at: [number, number, number] = [x, body.spec.wheelR, side * body.wheelZ];
      const labelled = i === 0 && side === 1;
      return (
        <group key={`${i}${side}`}>
          <Part id="brakes" offset={[0, 0.06, side * 0.5]} layer="cabin" {...common}>
            <ModelBrake car={car} mesh={mesh} position={at} side={side} />
            {labelled && <Callouts system="brakes" body={body} shape={shape} />}
          </Part>
          {wheels && (
            <Part id="wheels" offset={[0, 0.04, side * 0.72]} layer="bodywork" {...common}>
              <group position={at}>
                <ModelWheel car={car} mesh={mesh} side={side} />
              </group>
              {labelled && <Callouts system="wheels" body={body} shape={shape} />}
            </Part>
          )}
        </group>
      );
    }),
  );
}
