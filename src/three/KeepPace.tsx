import { useEffect, useRef } from "react";
import { useFrame } from "@react-three/fiber";

const FRAMES = 40; // judged together, so that one hitch changes nothing
const SLOW = 1 / 38; // seconds
const FLOOR = 1;

/** Asks for fewer pixels while a moving scene cannot keep up, and for all of them once it rests. */
export function KeepPace({ moving, dpr, full, onDpr }: { moving: boolean; dpr: number; full: number; onDpr: (dpr: number) => void }) {
  const run = useRef({ frames: 0, time: 0 });

  useEffect(() => {
    run.current = { frames: 0, time: 0 };
    if (moving) return () => onDpr(full);
  }, [moving, full, onDpr]);

  useFrame((_, delta) => {
    const r = run.current;
    if (!moving || dpr <= FLOOR || delta > 0.25) return; // a long gap is a hidden tab, not a slow device
    r.frames++;
    r.time += delta;
    if (r.frames < FRAMES) return;
    if (r.time / r.frames > SLOW) onDpr(Math.max(FLOOR, dpr * 0.8));
    r.frames = r.time = 0;
  });
  return null;
}
