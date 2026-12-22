import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import type { RefObject } from "react";
import * as maplibregl from "maplibre-gl";
import mapWorkerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import type { Map as GeoMap, GeoJSONSource, Marker } from "maplibre-gl";
import type {
  FeatureCollection,
  LineString,
  Polygon,
  MultiPolygon,
} from "geojson";
import { Building2, Compass, Flag, Layers, Minus, Mountain, Plus, X } from "lucide-react";
import { classOrder } from "../data/cars.ts";
import type { ClassName } from "../data/cars.ts";
import { lapTargets, sections } from "../data/track.ts";
import { speedAt } from "../data/lapModel.ts";
import { pointAt } from "../data/trackGeo.ts";
import type { TrackGeo } from "../data/trackGeo.ts";
import { usePhase } from "../data/racePhase.ts";
import type { Phase } from "../data/racePhase.ts";
import { usePitLane } from "../data/pitLane.ts";
import { lapGaps } from "../data/lapGaps.ts";
import type { CamMode, ColorMode, Tick } from "../three/TrackScene.tsx";
import { createPins, settlePins, settlePlates } from "./cornerPins.ts";
import type { Pin } from "./cornerPins.ts";
import { speedColour } from "./speedColour.ts";
import { cornerShift, frameTrack, lapFrame } from "./frameTrack.ts";
import SkyLayer from "./SkyLayer.tsx";
import {
  createDroneRig,
  droneCast,
  droneLighting,
  droneLit,
  groundWidth,
  lightDroneMap,
} from "./droneRig.ts";
import { useFonts } from "./useFonts.ts";
import RailButton from "./RailButton.tsx";
import "maplibre-gl/dist/maplibre-gl.css";
import "./CircuitPins.css";
import "./CircuitGeoMap.css";

maplibregl.setWorkerUrl(mapWorkerUrl);

type GeoBuilding = {
  id?: string;
  name?: string;
  nature?: string;
  height?: number | null;
  heightSource?: string;
  [key: string]: unknown;
};
type CircuitContext = {
  buildings?: FeatureCollection<Polygon | MultiPolygon, GeoBuilding>;
  terrain?: {
    tiles?: string[];
    encoding?: "mapbox" | "terrarium";
    tileSize?: number;
    minzoom?: number;
    maxzoom?: number;
    bounds?: [number, number, number, number];
  };
  layers?: { buildings?: string; roads?: string; landuse?: string };
  counts?: { buildings?: number };
  sources?: unknown;
};
type Props = {
  track: TrackGeo;
  playing: boolean;
  timeScale: number;
  follow: ClassName;
  visible: Record<ClassName, boolean>;
  mode: ColorMode;
  cam: CamMode;
  cameraReset: number;
  activeCorner: string | null;
  /** Race time of the lap, shared with the scale model and the scrubber. */
  clock: RefObject<number>;
  /** Changes whenever somebody moves the lap by hand. */
  seek: number;
  focusFraction?: number | null;
  onCorner: (name: string) => void;
  onOverview: () => void;
  onMapFocus: () => void;
  pitFocused: boolean;
  onPitLaneClose: () => void;
  onTick: (tick: Tick) => void;
};

const imageryTile = (layer: string) =>
  `https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=${layer}&STYLE=normal&FORMAT=image/jpeg&TILEMATRIXSET=PM&TILEMATRIX={z}&TILECOL={x}&TILEROW={y}`;
const PHOTO = imageryTile("HR.ORTHOIMAGERY.ORTHOPHOTOS");
const PLAN =
  "https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2&STYLE=normal&FORMAT=image/png&TILEMATRIXSET=PM&TILEMATRIX={z}&TILECOL={x}&TILEROW={y}";
const hourTints: Record<Phase, { colour: string; photo: number }> = {
  day: { colour: "#0b0e12", photo: 1 },
  dusk: { colour: "#5a2410", photo: 0.8 },
  night: { colour: "#0c1a58", photo: 0.55 },
  dawn: { colour: "#4a3358", photo: 0.8 },
};
/** Panels along the foot of the page, as in the stylesheets. */
const phoneLayout = () => matchMedia("(max-width: 820px)").matches;
/** Degrees, when the map is tilted. */
const TILT = 46;
const EMPTY: FeatureCollection = { type: "FeatureCollection", features: [] };
function geoAt(track: TrackGeo, fraction: number): [number, number] {
  const p = pointAt(track, fraction);
  return [p.longitude, p.latitude];
}
function minimizeAttribution(m: GeoMap) {
  m.getContainer()
    .querySelector<HTMLElement>(
      ".maplibregl-ctrl-attrib.maplibregl-compact-show > summary",
    )
    ?.click();
}
export default function CircuitGeoMap(props: Props) {
  const host = useRef<HTMLDivElement>(null);
  const map = useRef<GeoMap | null>(null);
  const latest = useRef(props);
  useLayoutEffect(() => {
    latest.current = props;
  }, [props]);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [terrainReady, setTerrainReady] = useState(false);
  const [contextFailed, setContextFailed] = useState(false);
  const context = props.track.context as CircuitContext | undefined;
  const buildingsCount =
    context?.counts?.buildings ?? context?.buildings?.features.length ?? 0;
  const buildingsRequested = useRef(false);
  const [photography, setPhotography] = useState(true);
  const [tilted, setTilted] = useState(true);
  const [buildingsVisible, setBuildingsVisible] = useState(false);
  const [exaggeration, setExaggeration] = useState(1);
  const { pitLane, error: pitLaneFailed } = usePitLane();
  const pitFocused = props.pitFocused;
  const pitInspection = useRef(false);
  const pitPart = useRef<"whole" | "entry" | "lane" | "exit">("whole");
  useLayoutEffect(() => {
    pitInspection.current = pitFocused;
  }, [pitFocused]);
  const carMarkers = useRef<Partial<Record<ClassName, Marker>>>({});
  const pins = useRef<Pin[]>([]);
  const arrange = useRef<() => void>(() => {});
  const { clock } = props;
  const rig = useMemo(
    () => createDroneRig(props.track, lapGaps),
    [props.track],
  );
  const models = rig.models;
  const fontsReady = useFonts();
  // The chase cam is the same drone as the home page lap.
  const chasing = props.cam === "follow";
  const [droneReady, setDroneReady] = useState(false);
  const sitePhase = usePhase();
  const phase: Phase = sitePhase;
  const phaseRef = useRef(phase);
  const drone = useRef(false);
  useLayoutEffect(() => {
    phaseRef.current = phase;
    drone.current = droneReady;
  }, [phase, droneReady]);
  const road = useMemo<FeatureCollection<LineString>>(() => {
    const features: FeatureCollection<LineString>["features"] = [];
    const count = props.track.points.length;
    // Long enough runs remain visible when the full circuit is fitted; individual
    // 10 m segments otherwise disappear under low-zoom tile simplification.
    for (let start = 0; start < count; start += 10) {
      const end = Math.min(count, start + 10);
      const middle = Math.min(count - 1, Math.floor((start + end) / 2));
      const fraction = props.track.cum[middle] / props.track.length;
      const section =
        sections.find(
          (section) => fraction >= section.from && fraction < section.to,
        ) ?? sections[0];
      const speed = speedAt(models[props.follow], fraction) * 3.6;
      features.push({
        type: "Feature",
        geometry: {
          type: "LineString",
          coordinates: Array.from(
            { length: end - start + 1 },
            (_, i) => props.track.lngLat[(start + i) % count],
          ),
        },
        properties: { section: section.color, speed: speedColour(speed) },
      });
    }
    return { type: "FeatureCollection", features };
  }, [props.track, props.follow, models]);
  const currentRoad = useRef(road);
  const installedRoad = useRef<typeof road | null>(null);
  useLayoutEffect(() => {
    currentRoad.current = road;
  }, [road]);

  const fitCircuit = useCallback(() => {
    const m = map.current,
      box = host.current;
    if (!m || !box) return;
    const frame = lapFrame(box.clientWidth, box.clientHeight);
    m.easeTo({
      ...frameTrack(props.track, tilted ? frame : { ...frame, pitch: 0 }),
      duration: 900,
    });
  }, [props.track, tilted]);
  const fit = useRef(fitCircuit);
  useLayoutEffect(() => {
    fit.current = fitCircuit;
  }, [fitCircuit]);
  /** Flies to the chosen corner, if there is one. */
  const showCorner = useRef(() => {});
  useLayoutEffect(() => {
    showCorner.current = () => {
      const m = map.current;
      const corner = props.track.corners.find((corner) => corner.name === props.activeCorner);
      if (!m || !corner) return;
      minimizeAttribution(m);
      m.flyTo({
        center: geoAt(props.track, corner.fraction),
        zoom: 16.5,
        pitch: tilted ? 55 : 0,
        offset: [0, cornerShift(m.getContainer().clientWidth)],
        duration: 900,
      });
    };
  }, [props.activeCorner, props.track, tilted]);
  const onMapFocus = props.onMapFocus;
  /** Points the camera at the chosen part of the pit lane and changes nothing else. */
  const framePit = useCallback(
    (pitch: number) => {
      const m = map.current;
      if (!m || !pitLane) return;
      const narrow = phoneLayout();
      const center = {
        whole: null,
        entry: pitLane.coordinates[0],
        lane: pitLane.serviceCentre,
        exit: pitLane.coordinates.at(-1),
      }[pitPart.current];
      if (center)
        m.flyTo({
          center,
          zoom: 17.5,
          bearing: 0,
          pitch,
          offset: narrow ? [-18, -135] : [-90, -35],
          duration: 700,
        });
      // Panels leave a phone a wide, low gap, so the lane lies on its side there.
      else
        m.fitBounds(pitLane.bounds, {
          padding: narrow
            ? { top: 165, bottom: 436, left: 44, right: 96 }
            : { top: 120, bottom: 170, left: 420, right: 310 },
          bearing: narrow ? 90 : 0,
          pitch,
          duration: 900,
          maxZoom: 17,
        });
    },
    [pitLane],
  );
  const inspectPitLane = useCallback(() => {
    if (!pitLane || !map.current) return;
    onMapFocus();
    minimizeAttribution(map.current);
    pitInspection.current = true;
    pitPart.current = "whole";
    setTilted(false);
    map.current.setPitch(0);
    framePit(0);
  }, [pitLane, onMapFocus, framePit]);
  const inspectPit = useRef(inspectPitLane);
  const aimPit = useRef(() => {});
  useLayoutEffect(() => {
    inspectPit.current = inspectPitLane;
    // The tilt asked for, not the one a running move has reached.
    aimPit.current = () => framePit(tilted ? TILT : 0);
  }, [inspectPitLane, framePit, tilted]);
  const inspectPitDetail = (part: "entry" | "lane" | "exit") => {
    if (!pitLane || !map.current) return;
    onMapFocus();
    minimizeAttribution(map.current);
    pitPart.current = part;
    framePit(tilted ? TILT : 0);
  };

  useEffect(() => {
    if (!host.current) return;
    let live = true;
    queueMicrotask(() => {
      if (live) {
        setReady(false);
        setTerrainReady(false);
        setContextFailed(false);
        buildingsRequested.current = false;
        if (host.current) host.current.dataset.buildingsRequested = "false";
      }
    });
    let m: GeoMap;
    try {
      m = new maplibregl.Map({
        container: host.current,
        center: [0.2256, 47.9375],
        zoom: 13,
        pitch: 46,
        bearing: lapFrame(host.current.clientWidth, host.current.clientHeight).bearing,
        maxPitch: 82,
        pixelRatio: Math.min(window.devicePixelRatio || 1, 1.5),
        minZoom: 10,
        maxZoom: 21,
        attributionControl: false,
        style: {
          version: 8,
          sources: {
            orthophoto: {
              type: "raster",
              tiles: [PHOTO],
              tileSize: 256,
              maxzoom: 19,
              attribution:
                '<a href="https://geoservices.ign.fr/bdortho" target="_blank">© IGN · BD ORTHO</a>',
            },
            plan: {
              type: "raster",
              tiles: [PLAN],
              tileSize: 256,
              maxzoom: 19,
              attribution:
                '<a href="https://geoservices.ign.fr" target="_blank">© IGN · Plan IGN</a>',
            },
          },
          layers: [
            {
              id: "background",
              type: "background",
              paint: {
                "background-color": "#0b0e12",
                "background-color-transition": { duration: 900, delay: 0 },
              },
            },
            {
              id: "photography",
              type: "raster",
              source: "orthophoto",
              paint: {
                "raster-fade-duration": 180,
                "raster-opacity-transition": { duration: 900, delay: 0 },
                "raster-brightness-max-transition": { duration: 900, delay: 0 },
                "raster-saturation-transition": { duration: 900, delay: 0 },
                "raster-contrast-transition": { duration: 900, delay: 0 },
              },
            },
            {
              id: "plan",
              type: "raster",
              source: "plan",
              layout: { visibility: "none" },
            },
          ],
        },
      });
    } catch {
      queueMicrotask(() => {
        if (live)
          setError(
            "This browser could not start WebGL, which the map needs. The lap and the elevation profile below still work.",
          );
      });
      return;
    }
    map.current = m;
    m.addControl(
      new maplibregl.AttributionControl({
        compact: false,
        customAttribution:
          '<a href="https://geoservices.ign.fr/rgealti" target="_blank">Terrain © IGN RGE ALTI</a> · <a href="https://geoservices.ign.fr/bdtopo" target="_blank">Buildings © IGN BD TOPO</a> · <a href="https://www.openstreetmap.org/copyright" target="_blank">Track © OpenStreetMap contributors</a>',
      }),
      "bottom-right",
    );
    m.addControl(new maplibregl.ScaleControl({ maxWidth: 110, unit: "metric" }), "bottom-right");
    m.on("error", (event) => {
      if (!live) return;
      if (host.current)
        host.current.dataset.mapError =
          event.error?.message?.slice(0, 300) ?? "Map source error";
      if (event.error?.message?.includes("WebGL"))
        setError(
          "The map renderer stopped. Reload to restore the geographic view.",
        );
    });
    let lastSourceCheck = 0;
    let terrainVerified = false;
    m.on("render", () => {
      if (!live || !host.current) return;
      const now = performance.now();
      if (now - lastSourceCheck < 500) return;
      lastSourceCheck = now;
      host.current.dataset.mapZoom = m.getZoom().toFixed(2);
      host.current.dataset.mapCenter = JSON.stringify(m.getCenter().toArray());
      host.current.dataset.demLoaded = m.getSource("elevation")
        ? String(m.isSourceLoaded("elevation"))
        : "absent";
      if (m.getLayer("route"))
        host.current.dataset.routeRenderedCount = String(
          m.queryRenderedFeatures({ layers: ["route"] }).length,
        );
      if (m.getTerrain()) {
        const elevation = m.queryTerrainElevation(m.getCenter());
        host.current.dataset.terrainValue = String(elevation);
        if (elevation != null && Number.isFinite(elevation) && elevation > 0) {
          host.current.dataset.groundElevation = (
            elevation / (m.getTerrain()?.exaggeration ?? 1)
          ).toFixed(2);
          if (!terrainVerified) {
            terrainVerified = true;
            setTerrainReady(true);
            const selection = latest.current;
            if (
              !pitInspection.current &&
              selection.cam === "overview" &&
              !selection.activeCorner &&
              selection.focusFraction == null
            )
              fit.current();
          }
        }
      }
    });
    let started = false;
    m.on("style.load", () => {
      if (!live) return;
      started = true;
      m.addSource("route", { type: "geojson", data: currentRoad.current });
      installedRoad.current = currentRoad.current;
      const round = { "line-join": "round", "line-cap": "round" } as const;
      m.addLayer({
        id: "route-glow",
        type: "line",
        source: "route",
        paint: {
          "line-color": ["get", "section"],
          "line-width": ["interpolate", ["linear"], ["zoom"], 12, 14, 14, 26, 17, 40],
          "line-blur": ["interpolate", ["linear"], ["zoom"], 12, 12, 14, 22, 17, 34],
          "line-opacity-transition": { duration: 900, delay: 0 },
        },
        layout: round,
      });
      m.addLayer({
        id: "route-halo",
        type: "line",
        source: "route",
        paint: {
          "line-color": "#07080c",
          "line-width": ["interpolate", ["linear"], ["zoom"], 12, 6.5, 14, 11, 17, 15],
        },
        layout: round,
      });
      m.addLayer({
        id: "route",
        type: "line",
        source: "route",
        paint: {
          "line-color": ["get", "section"],
          "line-width": ["interpolate", ["linear"], ["zoom"], 12, 3.4, 14, 6, 17, 7],
        },
        layout: round,
      });
      // The drone's own layers: the lit circuit after dark and the trail the
      // followed car leaves. Both stay invisible outside the chase.
      m.addSource("ring", {
        type: "geojson",
        data: {
          type: "Feature",
          properties: {},
          geometry: {
            type: "LineString",
            coordinates: [...props.track.lngLat, props.track.lngLat[0]],
          },
        },
      });
      m.addSource("trail", { type: "geojson", lineMetrics: true, data: EMPTY });
      m.addLayer(
        {
          id: "chase-glow",
          type: "line",
          source: "ring",
          layout: { "line-join": "round", "line-cap": "round" },
          paint: {
            "line-color": "#ffc98f",
            "line-width": groundWidth(26) as never,
            "line-blur": groundWidth(18) as never,
            "line-opacity": 0,
            "line-opacity-transition": { duration: 900, delay: 0 },
          },
        },
        "route-halo",
      );
      m.addLayer({
        id: "trail-glow",
        type: "line",
        source: "trail",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-width": 16,
          "line-blur": 10,
          "line-gradient": [
            "interpolate",
            ["linear"],
            ["line-progress"],
            0,
            "rgba(255,30,60,0)",
            1,
            "rgba(255,30,60,0.75)",
          ],
        },
      });
      m.addLayer({
        id: "trail",
        type: "line",
        source: "trail",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-width": 3.5,
          "line-gradient": [
            "interpolate",
            ["linear"],
            ["line-progress"],
            0,
            "rgba(255,255,255,0)",
            1,
            "rgba(255,240,240,0.95)",
          ],
        },
      });
      m.addSource("pit-lane", { type: "geojson", data: EMPTY });
      m.addLayer({
        id: "pit-lane-halo",
        type: "line",
        source: "pit-lane",
        filter: ["==", ["get", "role"], "pit_lane"],
        paint: { "line-color": "#102126", "line-width": 5.5 },
        layout: { "line-join": "round", "line-cap": "round" },
      });
      m.addLayer({
        id: "pit-lane-route",
        type: "line",
        source: "pit-lane",
        filter: ["==", ["get", "role"], "pit_lane"],
        paint: {
          "line-color": "#ffe0a2",
          "line-width": 2.5,
          "line-dasharray": [2.4, 1.4],
        },
        layout: { "line-join": "round", "line-cap": "round" },
      });
      m.addSource("buildings", { type: "geojson", data: EMPTY });
      m.addLayer({
        id: "building-footprints",
        type: "fill",
        source: "buildings",
        paint: { "fill-color": "#e5ded0", "fill-opacity": 0.22 },
        layout: { visibility: "none" },
      });
      m.addLayer({
        id: "buildings-3d",
        type: "fill-extrusion",
        source: "buildings",
        filter: [">", ["coalesce", ["get", "height"], 0], 0],
        paint: {
          "fill-extrusion-color": "#d5d3c9",
          "fill-extrusion-height": ["coalesce", ["get", "height"], 0],
          "fill-extrusion-base": 0,
          "fill-extrusion-opacity": 0.8,
        },
        layout: { visibility: "none" },
      });
      pins.current = createPins(props.track, (name) => latest.current.onCorner(name));
      for (const pin of pins.current)
        new maplibregl.Marker({ element: pin.element, anchor: "top-left" })
          .setLngLat(geoAt(props.track, pin.corner.fraction))
          .addTo(m);
      arrange.current = () => {
        const p = latest.current;
        if (p.cam === "follow" || !host.current) return;
        const turn = (m.getBearing() * Math.PI) / 180;
        const lean = Math.cos((m.getPitch() * Math.PI) / 180);
        const width = host.current.clientWidth;
        settlePins(
          pins.current,
          (pin) => m.project([pin.corner.longitude, pin.corner.latitude]),
          ({ out: [x, z] }) => [
            x * Math.cos(turn) + z * Math.sin(turn),
            (z * Math.cos(turn) - x * Math.sin(turn)) * lean,
          ],
          p.activeCorner,
          { right: width > 820 ? width - 300 : width - 6, names: width > 700 || m.getZoom() > 14.2 },
        );
        settlePlates(
          classOrder.flatMap((cls) => {
            const marker = carMarkers.current[cls];
            const element = marker?.getElement();
            return marker && element?.style.display !== "none"
              ? [{ element: element!, at: m.project(marker.getLngLat()) }]
              : [];
          }),
          pins.current,
        );
      };
      m.on("move", () => arrange.current());
      m.on("resize", () => arrange.current());
      for (const cls of classOrder) {
        const element = document.createElement("div");
        element.className = "car-pin";
        element.style.setProperty("--cls", lapTargets[cls].color);
        element.setAttribute("aria-label", `${cls} car, modelled lap`);
        element.innerHTML = '<svg viewBox="-13 -13 26 26"><path d="M0 -11L8 9L0 4.5L-8 9Z"/></svg><b></b>';
        element.querySelector("b")!.textContent = droneCast().find((c) => c.car.category === cls)!.entry.number;
        carMarkers.current[cls] = new maplibregl.Marker({ element, anchor: "top-left" })
          .setLngLat(geoAt(props.track, 0))
          .addTo(m);
      }
      m.on("click", ["building-footprints", "buildings-3d"], (event) => {
        const feature = event.features?.[0];
        if (!feature) return;
        const properties = feature.properties ?? {};
        const content = document.createElement("div");
        const name = document.createElement("strong");
        name.textContent = String(
          properties.name ||
            properties.type ||
            properties.nature ||
            "Mapped building",
        );
        const info = document.createElement("p");
        const height = Number(properties.height);
        info.textContent =
          height > 0
            ? `Height: ${height.toFixed(1)} m · ${String(properties.heightSource || "IGN BD TOPO")}`
            : "Mapped footprint · height unavailable";
        content.append(name, info);
        new maplibregl.Popup({ closeButton: true, maxWidth: "260px" })
          .setLngLat(event.lngLat)
          .setDOMContent(content)
          .addTo(m);
      });
      setReady(true);
      fit.current();
      // useTrack already downloaded and parsed the context. Reuse its terrain
      // metadata; the optional 14 MB building layer stays untouched until enabled.
      const context = props.track.context as CircuitContext | undefined;
      const terrain = context?.terrain;
      if (terrain?.tiles?.length) {
        m.addSource("elevation", {
          type: "raster-dem",
          tiles: terrain.tiles.map((tile) =>
            tile.startsWith("http")
              ? tile
              : `${location.origin}${import.meta.env.BASE_URL}${tile.replace(/^\//, "")}`,
          ),
          encoding: terrain.encoding ?? "mapbox",
          tileSize: terrain.tileSize ?? 256,
          minzoom: terrain.minzoom,
          maxzoom: terrain.maxzoom,
          bounds: terrain.bounds,
        });
        m.setTerrain({ source: "elevation", exaggeration: 1 });
      } else {
        setContextFailed(true);
      }
    });
    let resizeFit: number | undefined;
    let width = host.current.clientWidth;
    const observer = new ResizeObserver(() => {
      m.resize();
      window.clearTimeout(resizeFit);
      resizeFit = window.setTimeout(() => {
        if (!live) return;
        const turned = m.getContainer().clientWidth !== width;
        width = m.getContainer().clientWidth;
        const p = latest.current;
        if (!started || p.cam !== "overview") return;
        if (!p.activeCorner && !pitInspection.current) {
          if (p.focusFraction == null) fit.current();
          return;
        }
        // A phone turned on its side moves the panels, so aim again. A change of
        // height alone is only the browser's own bars coming and going.
        if (!turned) return;
        if (p.activeCorner) showCorner.current();
        else aimPit.current();
      }, 250);
    });
    observer.observe(host.current);
    return () => {
      live = false;
      observer.disconnect();
      window.clearTimeout(resizeFit);
      pins.current = [];
      carMarkers.current = {};
      m.remove();
      map.current = null;
    };
  }, [props.track]);

  useEffect(() => {
    const m = map.current;
    if (!ready || !m || !buildingsVisible || buildingsRequested.current) return;
    if (context?.layers?.buildings) {
      const url = context.layers.buildings;
      (m.getSource("buildings") as GeoJSONSource).setData(
        url.startsWith("http")
          ? url
          : `${location.origin}${import.meta.env.BASE_URL}${url.replace(/^\//, "")}`,
      );
      buildingsRequested.current = true;
      if (host.current) host.current.dataset.buildingsRequested = "true";
    } else if (context?.buildings) {
      (m.getSource("buildings") as GeoJSONSource).setData(context.buildings);
      buildingsRequested.current = true;
      if (host.current) host.current.dataset.buildingsRequested = "true";
    }
  }, [ready, buildingsVisible, context]);

  useEffect(() => {
    const m = map.current;
    if (!ready || !m || !pitLane) return;
    (m.getSource("pit-lane") as GeoJSONSource).setData(pitLane.data);
    const markers = pitLane.data.features.flatMap((feature) => {
      if (
        feature.geometry.type !== "Point" ||
        !["pit_entry", "pit_exit"].includes(feature.properties.role)
      )
        return [];
      const button = document.createElement("button");
      button.className = "geo-pit-marker";
      button.textContent =
        feature.properties.role === "pit_entry" ? "PIT IN" : "PIT OUT";
      button.setAttribute(
        "aria-label",
        feature.properties.role === "pit_entry"
          ? "Inspect pit entry"
          : "Inspect pit exit",
      );
      button.addEventListener("click", () => inspectPit.current());
      return [
        new maplibregl.Marker({ element: button, anchor: "bottom" })
          .setLngLat(feature.geometry.coordinates as [number, number])
          .addTo(m),
      ];
    });
    const updateMarkers = () => {
      for (const marker of markers)
        marker.getElement().hidden = m.getZoom() < 14 && !pitInspection.current;
    };
    m.on("zoom", updateMarkers);
    updateMarkers();
    return () => {
      m.off("zoom", updateMarkers);
      markers.forEach((marker) => marker.remove());
    };
  }, [ready, pitLane]);

  useEffect(() => {
    const m = map.current;
    if (!ready || !m) return;
    if (installedRoad.current !== road) {
      (m.getSource("route") as GeoJSONSource).setData(road);
      installedRoad.current = road;
    }
  }, [ready, road]);
  useEffect(() => {
    const m = map.current;
    if (!ready || !m) return;
    for (const layer of ["route", "route-glow"])
      m.setPaintProperty(layer, "line-color", ["get", props.mode === "speed" ? "speed" : "section"]);
  }, [ready, props.mode]);
  useEffect(() => {
    const m = map.current;
    if (!ready || !m) return;
    m.setLayoutProperty(
      "photography",
      "visibility",
      photography ? "visible" : "none",
    );
    m.setLayoutProperty("plan", "visibility", photography ? "none" : "visible");
    lightDroneMap(m, "photography", phase);
    // The photograph is a little see-through, so the hour's colour tints it.
    m.setPaintProperty("background", "background-color", hourTints[phase].colour);
    m.setPaintProperty("photography", "raster-opacity", hourTints[phase].photo);
    if (!chasing) {
      // From high up the photograph is the ground the lap is drawn on, so it
      // steps back; closer in it comes up to full strength.
      const look = droneLighting[phase];
      const near = (far: number, close: number) =>
        ["interpolate", ["linear"], ["zoom"], 13.8, far, 16.2, close] as never;
      m.setPaintProperty("photography", "raster-brightness-max", near(look.brightness * 0.8, look.brightness));
      m.setPaintProperty("photography", "raster-saturation", near(look.saturation - 0.25, look.saturation));
    }
    // In the chase the mapped centreline steps back: the cars drive their own
    // line, and a coloured stripe down the middle reads as a road marking.
    const line = (full: number) =>
      (chasing ? 0.3 * full : ["interpolate", ["linear"], ["zoom"], 16, full, 18, 0.45 * full]) as never;
    m.setPaintProperty("route", "line-opacity", line(1));
    m.setPaintProperty("route-halo", "line-opacity", chasing ? 0 : line(0.8));
    m.setPaintProperty("route-glow", "line-opacity", chasing ? 0 : line(0.3 + 0.35 * droneLit(phase)));
    m.setPaintProperty(
      "chase-glow",
      "line-opacity",
      chasing ? droneLit(phase) * 0.2 : 0,
    );
    m.triggerRepaint();
  }, [photography, ready, chasing, phase]);
  // The drone flies over the flat photograph, as on the home page: the 3D cars
  // are placed at ground level, which terrain relief would lift away from.
  useEffect(() => {
    const m = map.current;
    if (!ready || !m) return;
    if (chasing) {
      if (m.getTerrain()) m.setTerrain(null);
    } else if (terrainReady && m.getTerrain()?.exaggeration !== exaggeration)
      m.setTerrain({ source: "elevation", exaggeration });
  }, [ready, chasing, terrainReady, exaggeration]);
  useEffect(() => {
    const m = map.current;
    if (!ready || !m || !chasing) return;
    rig.cut();
    return () => {
      (m.getSource("trail") as GeoJSONSource | undefined)?.setData(EMPTY);
      const p = latest.current;
      if (!p.activeCorner && p.focusFraction == null && !pitInspection.current)
        fit.current();
    };
  }, [ready, chasing, rig]);
  useEffect(() => {
    rig.cut();
  }, [rig, props.follow, props.seek]);
  // The 3D cars load only when the chase is first asked for.
  useEffect(() => {
    const m = map.current;
    if (!ready || !m || !chasing || !fontsReady) return;
    let live = true;
    let layer: (maplibregl.CustomLayerInterface & { dispose(): void }) | null =
      null;
    import("../three/droneCars.ts").then(({ createDroneCars }) => {
      if (!live || map.current !== m) return;
      layer = createDroneCars(
        droneCast(),
        rig.states,
        () => phaseRef.current,
        rig.origin,
        rig.scale,
      );
      m.addLayer(layer);
      m.triggerRepaint();
      setDroneReady(true);
    });
    return () => {
      live = false;
      setDroneReady(false);
      if (!layer || map.current !== m) return;
      if (m.getLayer(layer.id)) m.removeLayer(layer.id);
      else layer.dispose();
    };
  }, [ready, chasing, fontsReady, rig]);
  useEffect(() => {
    const m = map.current;
    if (!ready || !m) return;
    m.setLayoutProperty(
      "buildings-3d",
      "visibility",
      buildingsVisible && tilted ? "visible" : "none",
    );
    m.setLayoutProperty(
      "building-footprints",
      "visibility",
      buildingsVisible ? "visible" : "none",
    );
    const targetPitch = tilted ? TILT : 0;
    if (
      latest.current.cam !== "follow" &&
      Math.abs(m.getPitch() - targetPitch) > 0.05
    )
      m.easeTo({ pitch: targetPitch, duration: 700 });
  }, [ready, tilted, buildingsVisible]);
  useEffect(() => {
    if (ready) fit.current();
  }, [props.cameraReset, ready]);
  useEffect(() => {
    if (!ready || !map.current) return;
    arrange.current();
    showCorner.current();
  }, [props.activeCorner, props.track, ready, tilted]);
  useEffect(() => {
    if (!ready || !map.current || props.focusFraction == null) return;
    map.current.easeTo({
      center: geoAt(props.track, props.focusFraction),
      zoom: Math.max(15, map.current.getZoom()),
      duration: 500,
    });
  }, [props.focusFraction, props.track, ready]);

  useEffect(() => {
    if (!ready || !host.current) return;
    let frame = 0,
      previous = 0,
      lastTick = -Infinity;
    let inView = false;
    const animate = (now: number) => {
      frame = 0;
      if (document.hidden || !inView) return;
      const dt = previous ? Math.min(0.1, (now - previous) / 1000) : 0;
      previous = now;
      const p = latest.current;
      if (p.playing) clock.current += dt * p.timeScale;
      const chase = p.cam === "follow";
      const due = now - lastTick > 100;
      if (chase || due) {
        const car = rig.place(clock.current, p.follow, p.visible);
        if (chase && map.current && host.current) {
          // On a phone the panels cover the lower part of the picture.
          rig.chase(map.current, car, dt, host.current.clientHeight, host.current.clientWidth > 820 ? 0.13 : 0);
          if (due)
            (
              map.current.getSource("trail") as GeoJSONSource | undefined
            )?.setData({
              type: "Feature",
              properties: {},
              geometry: { type: "LineString", coordinates: rig.trail(car) },
            });
        }
        if (due) {
          const points = rig.points();
          classOrder.forEach((cls, i) => {
            const marker = carMarkers.current[cls];
            if (!marker || !map.current) return;
            const element = marker.getElement();
            // Once the 3D cars are in, the flat markers step aside.
            const shown = p.visible[cls] && !(chase && drone.current);
            element.style.display = shown ? "" : "none";
            element.classList.toggle("followed", cls === p.follow);
            if (!shown) return;
            marker.setLngLat([points[i].longitude, points[i].latitude]);
            // Headings run from east towards south; the arrow points up.
            const turn = points[i].heading - (map.current.getBearing() * Math.PI) / 180;
            element.style.setProperty(
              "--heading",
              `${(Math.atan2(Math.sin(turn) * Math.cos((map.current.getPitch() * Math.PI) / 180), Math.cos(turn)) + Math.PI / 2).toFixed(3)}rad`,
            );
          });
          arrange.current();
          p.onTick({
            cls: car.cls,
            fraction: car.fraction,
            speed: car.kmh,
            lap: car.lap,
            elapsed: car.elapsed,
          });
          lastTick = now;
        }
      }
      if (p.playing) frame = requestAnimationFrame(animate);
    };
    const wake = () => {
      cancelAnimationFrame(frame);
      previous = 0;
      lastTick = -Infinity;
      if (!document.hidden && inView) frame = requestAnimationFrame(animate);
    };
    // Development only: jump the lap to a fraction and reach the map, for
    // checking corners and the driving line against the imagery.
    if (import.meta.env.DEV)
      Object.assign(window, {
        __geoMap: map.current,
        __lapSeek: (fraction: number) => {
          clock.current = rig.timeAt(latest.current.follow, fraction);
          rig.cut();
        },
      });
    // Intersection callbacks replace a layout read on every animation frame.
    const observer = new IntersectionObserver(([entry]) => {
      inView = entry.isIntersecting;
      wake();
    });
    observer.observe(host.current);
    document.addEventListener("visibilitychange", wake);
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      document.removeEventListener("visibilitychange", wake);
    };
  }, [
    ready,
    rig,
    props.playing,
    props.follow,
    props.visible,
    props.cam,
    props.seek,
    clock,
    droneReady,
  ]);

  return (
    <div
      className="geo-map-wrap"
      data-map-ready={ready}
      data-terrain-ready={terrainReady}
      data-pit-focused={pitFocused}
      data-chasing={chasing}
      data-drone-ready={droneReady}
    >
      {ready && <SkyLayer map={map} />}
      <div
        className="geo-map-canvas"
        ref={host}
        aria-label="Georeferenced aerial map of Circuit de la Sarthe"
      />
      <div className="geo-shade" aria-hidden="true" />
      {!ready && !error && (
        <div className="geo-map-loading">Loading IGN aerial imagery…</div>
      )}
      {error && (
        <div className="scene-error" role="alert">
          <p>{error}</p>
          <button className="btn" onClick={() => location.reload()}>
            Reload map
          </button>
        </div>
      )}
      <div className="stage-rail" role="group" aria-label="Map view">
        <RailButton label="Zoom in" onClick={() => map.current?.zoomIn()}>
          <Plus size={18} />
        </RailButton>
        <RailButton label="Zoom out" onClick={() => map.current?.zoomOut()}>
          <Minus size={18} />
        </RailButton>
        <RailButton label="Show the whole circuit" onClick={props.onOverview}>
          <Compass size={18} />
        </RailButton>
        <RailButton label={tilted ? "Look straight down" : "Tilt the map"} onClick={() => setTilted(!tilted)}>
          <b>{tilted ? "2D" : "3D"}</b>
        </RailButton>
        <RailButton
          label={pitLaneFailed ? "The mapped pit lane is unavailable" : "Pit lane"}
          on={pitFocused}
          disabled={!pitLane}
          onClick={pitFocused ? props.onPitLaneClose : inspectPitLane}
        >
          <Flag size={17} />
        </RailButton>
        <details className="stage-layers">
          <summary aria-label="Map layers" title="Map layers">
            <Layers size={18} />
          </summary>
          <div>
            <div className="seg small full" role="group" aria-label="Base map">
              <button aria-pressed={photography} onClick={() => setPhotography(true)}>
                Aerial photo
              </button>
              <button aria-pressed={!photography} onClick={() => setPhotography(false)}>
                IGN map
              </button>
            </div>
            <label>
              <Building2 size={16} />
              <span>
                Buildings
                {buildingsCount > 0 && <small>{buildingsCount.toLocaleString("en")} mapped</small>}
              </span>
              <input
                type="checkbox"
                className="switch"
                checked={buildingsVisible}
                disabled={!buildingsCount}
                onChange={(event) => setBuildingsVisible(event.target.checked)}
              />
            </label>
            <label>
              <Mountain size={16} />
              <span>
                Heights ×3
                <small>{terrainReady ? "Exaggerates the ground" : "Loading the terrain"}</small>
              </span>
              <input
                type="checkbox"
                className="switch"
                checked={exaggeration !== 1}
                disabled={!terrainReady}
                onChange={(event) => setExaggeration(event.target.checked ? 3 : 1)}
              />
            </label>
          </div>
        </details>
      </div>
      {pitFocused && pitLane && (
        <div
          className="geo-pit-guide"
          role="region"
          aria-label="Pit lane guide"
        >
          <button
            className="btn ghost small icon geo-pit-close"
            aria-label="Close pit lane guide"
            onClick={props.onPitLaneClose}
          >
            <X size={15} />
          </button>
          <h2>The pit lane</h2>
          <p>
            <i /> Mapped route, about {(pitLane.lengthMetres / 1000).toFixed(2)} km
          </p>
          <div
            className="geo-pit-views"
            role="group"
            aria-label="Pit lane close-ups"
          >
            <button className="btn small" onClick={() => inspectPitDetail("entry")}>
              Entry
            </button>
            <button
              className="btn small"
              disabled={!pitLane.serviceCentre}
              onClick={() => inspectPitDetail("lane")}
            >
              Lane
            </button>
            <button className="btn small" onClick={() => inspectPitDetail("exit")}>
              Exit
            </button>
            <button className="btn small" onClick={inspectPitLane}>
              Whole lane
            </button>
          </div>
          <p className="geo-pit-description">
            Follow the lane past the garages, through the mapped underpass and
            back onto the circuit.
          </p>
          <a
            href="https://www.openstreetmap.org/copyright"
            target="_blank"
            rel="noreferrer"
          >
            © OpenStreetMap contributors
          </a>
        </div>
      )}
      <p className="geo-source-caption">
        {photography ? "IGN aerial photography, 20 cm." : "IGN map."}{" "}
        {chasing
          ? "Flat photograph with a modelled driving line."
          : terrainReady
            ? `IGN terrain${exaggeration === 1 ? "" : `, heights ×${exaggeration}`}.`
            : contextFailed
              ? "Terrain could not load."
              : "Loading terrain…"}
        {buildingsVisible && " Mapped building footprints."}
      </p>
    </div>
  );
}
