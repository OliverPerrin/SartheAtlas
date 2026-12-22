import { useEffect, useMemo, useRef } from "react";
import type { ReactNode } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import type { Car } from "../data/cars.ts";
import type { SystemId } from "../data/systems.ts";
import { Body } from "./body.ts";
import { layerWeights } from "./layerPlan.ts";
import type { LayerId } from "./layerPlan.ts";
import { PartCtx } from "./primitives.tsx";
import type { V3 } from "./primitives.tsx";
import { shapes } from "./shapes.ts";
import { refreshShadows } from "./shadowRefresh.ts";
import { detachedAmount, usesGarage } from "./teardown.ts";
import { useTeardown } from "./teardownLayout.ts";

export function useBody(car: Car) {
  return useMemo(() => {
    const shape = shapes[car.id];
    return { shape, body: new Body(shape.body) };
  }, [car.id]);
}

export type PartProps = {
  id: SystemId;
  offset: V3;
  exploded: number;
  onSelect: (id: SystemId) => void;
  onHover: (id: SystemId | null) => void;
  children: ReactNode;
  pickable?: boolean;
  /** Which staged lift carries this part. Defaults to the driveline layer. */
  layer?: LayerId;
  /** Extra travel once another layer has been removed, e.g. setting a shell aside. */
  rise?: V3;
  riseLayer?: LayerId;
};

/** One assembly that lights up, lifts away and parks on the garage floor. */
export function Part({
  id,
  offset,
  exploded,
  onSelect,
  onHover,
  children,
  pickable = true,
  layer = "cabin",
  rise,
  riseLayer,
}: PartProps) {
  const ref = useRef<THREE.Group>(null);
  const invalidate = useThree((s) => s.invalidate);
  const gl = useThree((state) => state.gl);
  const target = useMemo(() => new THREE.Vector3(), []);
  const extra = useMemo(() => new THREE.Vector3(), []);
  const teardown = useTeardown();
  const { garage } = teardown;
  useEffect(() => {
    if (ref.current) return garage.add(ref.current, id);
  }, [garage, id]);
  useFrame((_, dt) => {
    if (!ref.current) return;
    let rate = 6;
    if (usesGarage(teardown.mode)) {
      // Garage and build modes: travel between the floor slot and the car,
      // arcing up so parts clear one another on the way.
      const slot = garage.offsetFor(ref.current);
      const away =
        teardown.mode === "garage"
          ? 1
          : detachedAmount(id, teardown.clock.get());
      if (slot) target.set(...slot).multiplyScalar(away);
      else target.set(0, 0, 0);
      target.setY(target.y + Math.sin(Math.PI * away) * (slot ? 0.9 : 0));
      if (teardown.mode === "build") rate = 16;
    } else {
      const layers = layerWeights(exploded);
      target.set(...offset).multiplyScalar(layers[layer]);
      if (rise && riseLayer)
        target.add(extra.set(...rise).multiplyScalar(layers[riseLayer]));
    }
    if (ref.current.position.distanceTo(target) > 0.0005) {
      ref.current.position.lerp(
        target,
        1 - Math.exp(-Math.min(dt, 0.08) * rate),
      );
      refreshShadows(gl);
      invalidate();
    }
  });
  return (
    <PartCtx.Provider value={id}>
      <group
        ref={ref}
        onClick={
          pickable
            ? (e) => {
                e.stopPropagation();
                onSelect(id);
              }
            : undefined
        }
        onPointerOver={
          pickable
            ? (e) => {
                e.stopPropagation();
                onHover(id);
                document.body.style.cursor = "pointer";
              }
            : undefined
        }
        onPointerOut={
          pickable
            ? () => {
                onHover(null);
                document.body.style.cursor = "auto";
              }
            : undefined
        }
      >
        {children}
      </group>
    </PartCtx.Provider>
  );
}

