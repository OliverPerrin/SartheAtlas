import { createContext, useContext, useEffect, useMemo } from "react";
import * as THREE from "three";
import type { Car } from "../data/cars.ts";
import type { SystemId } from "../data/systems.ts";
import { ruleFor, ruleInfo } from "../data/systems.ts";
import type { Preset } from "./cameraPresets.ts";

export type V3 = [number, number, number];

export type ViewState = {
  car: Car;
  selected: SystemId | null;
  hovered: SystemId | null;
  rules: boolean;
  xray: boolean;
  focus: boolean;
  night: boolean;
  bodyRemoved?: boolean;
  wheelsRemoved?: boolean;
  sectioned?: boolean;
  inspection?: boolean;
  exploded?: number;
  preset?: Preset;
};

export const ViewCtx = createContext<ViewState | null>(null);
export const PartCtx = createContext<SystemId>("body");

export function useView() {
  return useContext(ViewCtx)!;
}

// Resolves the look of a part's material from the current view mode.
export function usePartLook(id: SystemId) {
  const v = useView();
  const rule = v.rules ? ruleInfo[ruleFor(v.car, id)].color : null;
  const selected = v.selected === id;
  const hovered = v.hovered === id;
  const ghost = v.focus && v.selected !== null && !selected;
  return { rule, selected, hovered, ghost };
}

// Canvas-drawn text sprite, used for labels in the 3D views.
export function Label({
  text,
  position,
  size = 0.22,
  color = "#ffffff",
  bg = "rgba(8,12,30,0.85)",
  onClick,
  screen = false,
}: {
  text: string;
  position: V3;
  size?: number;
  color?: string;
  bg?: string;
  onClick?: () => void;
  screen?: boolean;
}) {
  const { tex, aspect } = useMemo(() => {
    const c = document.createElement("canvas");
    const ctx = c.getContext("2d")!;
    const font = "700 44px 'DM Sans', Arial, sans-serif";
    ctx.font = font;
    const w = Math.ceil(ctx.measureText(text).width) + 40;
    c.width = w;
    c.height = 72;
    ctx.font = font;
    ctx.fillStyle = bg;
    ctx.beginPath();
    ctx.roundRect(0, 0, w, 72, 14);
    ctx.fill();
    ctx.fillStyle = color;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(text, w / 2, 38);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    return { tex, aspect: w / 72 };
  }, [text, color, bg]);
  useEffect(() => () => tex.dispose(), [tex]);
  return (
    <sprite
      position={position}
      scale={[size * aspect, size, 1]}
      renderOrder={10}
      onClick={
        onClick
          ? (e) => {
              e.stopPropagation();
              onClick();
            }
          : undefined
      }
    >
      <spriteMaterial
        map={tex}
        depthTest={false}
        transparent
        toneMapped={false}
        sizeAttenuation={!screen}
      />
    </sprite>
  );
}
