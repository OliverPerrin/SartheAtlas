import { useEffect, useRef } from "react";
import type { RefObject } from "react";
import { onRaceHour } from "../data/racePhase.ts";
import { createSky, SKY_SHARE } from "./skyPainter.ts";

/** What the sky needs from a map: MapLibre's own camera, read every frame. */
export type SkyCamera = {
  getBearing(): number;
  getPitch(): number;
  on(type: "render" | "resize", listener: () => void): unknown;
  off(type: "render" | "resize", listener: () => void): unknown;
};

/**
 * Sky, sun, moon and stars behind a tilted map, and the haze where its ground
 * ends. Place it in the same box as the map; it follows the map's camera.
 */
export default function SkyLayer({ map }: { map: RefObject<SkyCamera | null> }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const haze = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const m = map.current,
      element = canvas.current,
      box = element?.parentElement;
    if (!m || !element || !box || !haze.current) return;
    const sky = createSky(element, haze.current);
    let width = box.clientWidth,
      height = box.clientHeight;
    const draw = () => sky(m.getBearing(), m.getPitch(), width, height);
    const observer = new ResizeObserver(() => {
      width = box.clientWidth;
      height = box.clientHeight;
      draw();
    });
    observer.observe(box);
    m.on("render", draw);
    const stop = onRaceHour(draw);
    draw();
    return () => {
      observer.disconnect();
      m.off("render", draw);
      stop();
    };
  }, [map]);
  return (
    <>
      <canvas className="sky-layer" ref={canvas} style={{ height: `${SKY_SHARE * 100}%` }} aria-hidden="true" />
      <div className="sky-haze" ref={haze} aria-hidden="true" />
    </>
  );
}
