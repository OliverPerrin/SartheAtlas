import { useState } from "react";
import type { Car } from "../data/cars.ts";
import type { Entry } from "../data/entries.ts";
import { isDark, usePhase } from "../data/racePhase.ts";
import { CarScene } from "../three/CarScene.tsx";
import { useFonts } from "./useFonts.ts";

const ignore = () => {};
// As in the wide stills (tools/film/portraits.py), so the car takes over from its picture.
const WIDE_POSE: [number, number, number] = [3.55, 1.06, 4.02];

/** The home page's turntable: one car, closed, turning until it is dragged. */
export default function FeaturedCar({ car, entry }: { car: Car; entry: Entry }) {
  const fonts = useFonts();
  const night = isDark(usePhase());
  const [spin, setSpin] = useState(
    () => !window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
  const [wide] = useState(() => window.matchMedia("(min-width: 901px)").matches);
  return (
    <CarScene
      car={car}
      entry={entry}
      paint="livery"
      selected={null}
      hovered={null}
      onSelect={ignore}
      onHover={ignore}
      exploded={0}
      xray={false}
      rules={false}
      focus={false}
      dims={false}
      spin={spin}
      onInteraction={() => setSpin(false)}
      preset="three"
      presetNonce={0}
      night={night}
      fontsReady={fonts}
      zoom={false}
      pose={wide ? WIDE_POSE : undefined}
      backdrop={night ? undefined : "#17171a"}
    />
  );
}
