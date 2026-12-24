import { lazy, Suspense, useEffect, useRef, useState } from "react";
import type { CSSProperties } from "react";
import { ArrowUpRight } from "lucide-react";
import { carById, cars, classInfo, classOrder } from "../data/cars.ts";
import type { Car, ClassName } from "../data/cars.ts";
import { entries, faceOf } from "../data/entries.ts";
import { linkProps } from "../router.ts";
import { STILL, stillSet, stillSmall } from "../data/stills.ts";
import type { StillView } from "../data/stills.ts";
import { reducedMotion, useScrollProgress } from "../motion.ts";
import { photos, photoSrc, photoSrcSet } from "../data/photos.ts";
import type { Photo } from "../data/photos.ts";
import { phaseInfo, phaseOf } from "../data/racePhase.ts";
import { clockText, RACE_START } from "../data/sky.ts";
import DayClock, { HourScale, placeHour } from "../components/DayClock.tsx";
import FilmSound from "../components/FilmSound.tsx";
import RaceCaption from "../components/RaceCaption.tsx";
import RaceFilm from "../components/RaceFilm.tsx";
import "./Home.css";

const FeaturedCar = lazy(() => import("../components/FeaturedCar.tsx"));
const DroneView = lazy(() => import("../components/DroneView.tsx"));

const colour = (cls: ClassName) => ({ "--cls": classInfo[cls].color }) as CSSProperties;
const base = import.meta.env.BASE_URL;
const Go = () => <ArrowUpRight className="go" aria-hidden="true" />;

function PhotoImg({ photo, sizes = "100vw" }: { photo: Photo; sizes?: string }) {
  return (
    <img
      src={photoSrc(photo, 1100)}
      srcSet={photoSrcSet(photo)}
      sizes={sizes}
      width={photo.width}
      height={photo.height}
      alt={photo.alt}
      loading="lazy"
      decoding="async"
      style={{ objectPosition: photo.focus }}
    />
  );
}

/** Who took it, and where, beside every photograph. */
function Credit({ photo, className = "" }: { photo: Photo; className?: string }) {
  return (
    <p className={`credit ${className}`}>
      {photo.caption}, {photo.place.replace(" · ", ", ")}. Photo by{" "}
      <a href={photo.source} target="_blank" rel="noreferrer">
        {photo.author}
      </a>
      ,{" "}
      <a href={photo.licenseUrl} target="_blank" rel="noreferrer">
        {photo.license}
      </a>
    </p>
  );
}

/* ------------------------------------------------ Classes */
const classPhoto: Record<ClassName, Photo> = {
  Hypercar: photos.bmwSide,
  LMP2: photos.prototypes,
  LMGT3: photos.vantage,
};
const inClass = (cls: ClassName) => entries.filter((e) => carById(e.carId)?.category === cls).length;

/** What sets the classes apart, line by line. */
const compared: [string, Record<ClassName, string>][] = [
  [
    "Racing for",
    { Hypercar: "Overall victory", LMP2: "The class win, in equal cars", LMGT3: "The class win, in road-car shapes" },
  ],
  [
    "Chassis",
    {
      Hypercar: "The maker’s own (LMH), or one of four approved (LMDh)",
      LMP2: "Oreca 07",
      LMGT3: "Production GT3, from nine makers",
    },
  ],
  [
    "Engine",
    {
      Hypercar: "The maker’s own, held to about 500 kW",
      LMP2: "Gibson 4.2 L V8",
      LMGT3: "The maker’s own",
    },
  ],
  ["Tyres", { Hypercar: "Michelin", LMP2: "Goodyear", LMGT3: "Goodyear" }],
  ["Entries", { Hypercar: `${inClass("Hypercar")}`, LMP2: `${inClass("LMP2")}`, LMGT3: `${inClass("LMGT3")}` }],
];

function Classes() {
  return (
    <section className="classes" aria-labelledby="classes-title">
      <h2 id="classes-title" className="wide-title">
        Three classes, one track
      </h2>
      <div className="class-photos">
        {classOrder.map((cls) => (
          <a key={cls} style={colour(cls)} {...linkProps("field", { class: cls })}>
            <PhotoImg photo={classPhoto[cls]} sizes="(max-width: 820px) 100vw, 46vw" />
            <h3>
              {cls}
              <Go />
            </h3>
          </a>
        ))}
      </div>
      <table className="class-table">
        <thead>
          <tr>
            <td />
            {classOrder.map((cls) => (
              <th key={cls} scope="col" style={colour(cls)}>
                {cls}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {compared.map(([name, values]) => (
            <tr key={name}>
              <th scope="row">{name}</th>
              {classOrder.map((cls) => (
                <td key={cls} data-class={cls} style={colour(cls)}>
                  {values[cls]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="credit class-credits">
        Photographs:{" "}
        {classOrder.map((cls, i) => (
          <span key={cls}>
            {i > 0 && "; "}
            {classPhoto[cls].caption}, by{" "}
            <a href={classPhoto[cls].source} target="_blank" rel="noreferrer">
              {classPhoto[cls].author}
            </a>{" "}
            ({classPhoto[cls].license})
          </span>
        ))}
        .
      </p>
    </section>
  );
}

/* ------------------------------------------------ The cars */
const powertrain = (car: Car) =>
  `${car.engine.litres.toFixed(1)} L ${car.engine.config === "F" ? "flat-" : car.engine.config}${car.engine.cylinders}${car.hybrid ? ", hybrid" : ""}`;
const portrait = (car: string) => `${base}studies/wide-${car}.avif`;
const portraitSet = (car: string) => `${base}studies/wide-${car}-small.avif 1280w, ${portrait(car)} 2560w`;

/** Every design in the same studio: its name puts it on the floor. */
function Showroom() {
  const [id, setId] = useState("ferrari");
  // The last car stays on the floor until the next one's picture is in.
  const [shown, setShown] = useState("ferrari");
  const [turning, setTurning] = useState(false);
  const car = carById(id)!;
  const number = faceOf[id];
  const entry = entries.find((e) => e.number === number)!;
  const pick = (next: string) => {
    setTurning(false);
    setId(next);
  };
  return (
    <section className="showroom" aria-labelledby="showroom-title">
      <h2 id="showroom-title" className="wide-title">
        All {cars.length} cars, inside and out
      </h2>
      <div className="floor">
        {[...new Set([shown, id])].map((name) => (
          <img
            key={name}
            className={name === shown || name === id ? "on" : ""}
            src={portrait(name)}
            srcSet={portraitSet(name)}
            sizes="100vw"
            width={2560}
            height={1100}
            alt={name === id ? `${car.make} ${car.name}, number ${number}` : ""}
            loading="lazy"
            decoding="async"
            onLoad={() => name === id && setShown(name)}
          />
        ))}
        {turning && (
          <div className="floor-live">
            <Suspense fallback={<p>Loading the 3D model…</p>}>
              <FeaturedCar key={number} car={car} entry={entry} />
            </Suspense>
          </div>
        )}
      </div>
      <div className="floor-card">
        <div>
          <span className="cls-tag" style={colour(car.category)}>
            {car.category}
          </span>
          <h3>
            {car.make} {car.name}
          </h3>
          <p>{powertrain(car)}</p>
        </div>
        <div className="floor-go">
          <a className="btn primary" {...linkProps("car", { car: id, entry: number })}>
            Open this car
            <Go />
          </a>
          <button className="text-link" aria-pressed={turning} onClick={() => setTurning(!turning)}>
            {turning ? "Back to the picture" : "Turn it around"}
          </button>
        </div>
      </div>
      <div className="floor-names" role="group" aria-label="Choose a car">
        {classOrder.map((cls) => (
          <div key={cls} style={colour(cls)}>
            {cars
              .filter((c) => c.category === cls)
              .map((c) => (
                <button key={c.id} aria-pressed={c.id === id} onClick={() => pick(c.id)}>
                  {c.make} {c.name}
                </button>
              ))}
          </div>
        ))}
      </div>
    </section>
  );
}

/* ------------------------------------------------ Under the skin */
const opened: { car: string; view: StillView; title: string; text: string }[] = [
  {
    car: "aston",
    view: "engine",
    title: "The Valkyrie’s V12",
    text: "Six and a half litres and no turbocharger: the only V12 in the field.",
  },
  {
    car: "ferrari",
    view: "cockpit",
    title: "The driver’s seat of a 499P",
    text: "Wheel, display and switches, with the battery alongside.",
  },
  {
    car: "porsche",
    view: "powertrain",
    title: "A flat six, behind the axle",
    text: "The 911 is the only car here with its engine in the tail.",
  },
];

function Opened() {
  return (
    <section className="opened" aria-labelledby="opened-title">
      <h2 id="opened-title" className="wide-title">
        Under the bodywork
      </h2>
      {opened.map((o, i) => (
        <a key={o.car} {...linkProps("car", { car: o.car, inside: o.view === "engine" ? "powertrain" : o.view })}>
          <span className="opened-still">
            <img
              src={stillSmall(o.car, o.view)}
              srcSet={stillSet(o.car, o.view)}
              sizes={i ? "(max-width: 820px) 100vw, 50vw" : "100vw"}
              {...STILL}
              alt=""
              loading="lazy"
              decoding="async"
            />
          </span>
          <h3>{o.title}</h3>
          <p>{o.text}</p>
        </a>
      ))}
      <nav className="opened-more" aria-label="Ways to look inside">
        <a className="text-link" {...linkProps("field", { view: "engines" })}>
          All {cars.length} engines
          <Go />
        </a>
        <a className="text-link" {...linkProps("car", { car: "ferrari", view: "garage" })}>
          A car laid out in parts
          <Go />
        </a>
        <a className="text-link" {...linkProps("car", { car: "ferrari", view: "build" })}>
          Watch one being built
          <Go />
        </a>
        <a className="text-link" {...linkProps("car", { car: "ferrari", view: "tunnel" })}>
          The wind tunnel
          <Go />
        </a>
      </nav>
    </section>
  );
}

/* ------------------------------------------------ Twenty-four hours */
/** `clock` is local time in hours since the midnight before the start. */
const chapters: { photo: Photo; clock: number; title: string; text: string }[] = [
  {
    photo: photos.fordChicane,
    clock: 16,
    title: "Hot tyres, full tanks.",
    text: "The race starts in daylight. Stints run long, brakes run hot, and the Ford Chicane waits at the end of every lap.",
  },
  {
    photo: photos.bmwSpeed,
    clock: 20.25,
    title: "The light starts to go.",
    text: "Shadows stretch across the Sarthe. Drivers chase the last of the sun before the long night.",
  },
  {
    photo: photos.underLights,
    clock: 22.25,
    title: "Headlights and nerve.",
    text: "Hours of darkness, traffic in three classes, and closing speeds that reward trust in the lights ahead.",
  },
  {
    photo: photos.pitLaneNight,
    clock: 24.5,
    title: "The pit lane stays awake.",
    text: "Fuel, tyres and a new driver in well under a minute, again and again until morning.",
  },
  {
    photo: photos.brakesNight,
    clock: 27,
    title: "Brake discs glow orange.",
    text: "From over 330 km/h to a hundred for each chicane. After dark you can see the carbon brakes working.",
  },
  {
    photo: photos.dawnWheel,
    clock: 29.5,
    title: "First light, ten hours left.",
    text: "The sky pales over the grandstands. Tired crews and cold tyres make dawn the hour for mistakes.",
  },
  {
    photo: photos.finish,
    clock: 38,
    title: "The clock runs out.",
    text: "Twenty-four hours later the chequered flag falls. Everything in this atlas is about getting there.",
  },
];

/**
 * Seven photographs in one frame. Scrolling runs the race clock under them,
 * and each gives way to the next when its hour comes.
 */
function Hours() {
  const body = useRef<HTMLElement>(null);
  const line = useRef<HTMLDivElement>(null);
  const time = useRef<HTMLElement>(null);
  const light = useRef<HTMLElement>(null);
  const [now, setNow] = useState(0);
  // A photograph is fetched when the one before it comes up.
  const [reached, setReached] = useState(-1);
  useEffect(() => {
    const element = body.current;
    if (!element) return;
    let frame = 0;
    const update = () => {
      frame = 0;
      const box = element.getBoundingClientRect();
      if (box.top < innerHeight * 1.5) setReached((r) => Math.max(r, 0));
      const along = Math.min(0.9999, Math.max(0, -box.top / Math.max(1, box.height - innerHeight))) * chapters.length;
      const i = Math.floor(along);
      const from = chapters[i].clock,
        to = chapters[i + 1]?.clock ?? 40;
      // It holds each photograph's hour, then runs on just before the next.
      const run = Math.max(0, (along - i - 0.7) / 0.3);
      const race = Math.min(24, from + (to - from) * run * run * (3 - 2 * run) - RACE_START);
      setNow(i);
      setReached((r) => (box.top < innerHeight ? Math.max(r, i + 1) : r));
      placeHour(line.current, race);
      if (time.current) time.current.textContent = clockText(race);
      if (light.current) light.current.textContent = phaseInfo[phaseOf(race)].label;
    };
    const queue = () => {
      if (!frame) frame = requestAnimationFrame(update);
    };
    update();
    addEventListener("scroll", queue, { passive: true });
    addEventListener("resize", queue);
    return () => {
      cancelAnimationFrame(frame);
      removeEventListener("scroll", queue);
      removeEventListener("resize", queue);
    };
  }, []);
  const go = (i: number) => {
    const element = body.current!;
    const box = element.getBoundingClientRect();
    scrollTo({
      top: scrollY + box.top + ((i + 0.08) / chapters.length) * (box.height - innerHeight),
      behavior: reducedMotion() ? "instant" : "smooth",
    });
  };
  return (
    <section className="hours" ref={body} aria-label="Twenty-four hours in seven photographs">
      <div className="hours-frame">
        {chapters.map((chapter, i) => (
          <figure key={chapter.photo.id} className={i === now ? "on" : ""} aria-hidden={i !== now}>
            {i <= reached && <PhotoImg photo={chapter.photo} />}
            <figcaption>
              <h2>{chapter.title}</h2>
              <p>{chapter.text}</p>
              <Credit photo={chapter.photo} />
            </figcaption>
          </figure>
        ))}
        <div className="hours-clock">
          <p className="day-read">
            <strong ref={time}>16:00</strong>
            <span ref={light}>Day</span>
          </p>
          <div className="hour-line" ref={line}>
            <HourScale />
            {chapters.map((chapter, i) => (
              <button
                key={chapter.photo.id}
                aria-label={`${clockText(chapter.clock - RACE_START)}: ${chapter.title}`}
                aria-current={i === now}
                style={{ left: `${((chapter.clock - RACE_START) / 24) * 100}%` }}
                onClick={() => go(i)}
              />
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------ The page */
export default function Home() {
  const heroRef = useScrollProgress<HTMLElement>("exit");
  const droneSlot = useRef<HTMLDivElement>(null);
  const [droneOn, setDroneOn] = useState(false);
  useEffect(() => {
    const element = droneSlot.current;
    if (!element) return;
    if (typeof IntersectionObserver === "undefined") {
      queueMicrotask(() => setDroneOn(true));
      return;
    }
    const observer = new IntersectionObserver(
      ([record]) => {
        if (record.isIntersecting) {
          setDroneOn(true);
          observer.disconnect();
        }
      },
      { rootMargin: "600px" },
    );
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  return (
    <main className="home">
      <section className="hero" ref={heroRef} aria-labelledby="hero-title">
        <div className="hero-media">
          <RaceFilm />
        </div>
        <div className="hero-shade" aria-hidden="true" />
        <div className="hero-copy">
          <h1 id="hero-title">The 24 Hours of Le Mans, taken apart.</h1>
          <p>
            All {cars.length} cars opened up in 3D, all {entries.length} entries, and a lap of the 13.6 km circuit from
            the air.
          </p>
          <div className="hero-cta">
            <a className="btn primary" {...linkProps("car", { car: "ferrari", entry: "50" })}>
              Explore the cars
              <Go />
            </a>
            <a className="text-link" href="#drone">
              Watch a lap
            </a>
          </div>
        </div>
        <div className="race-side">
          <RaceCaption />
          <FilmSound />
        </div>
        <DayClock />
      </section>
      <Classes />
      <Showroom />
      <Opened />
      <Hours />
      <section className="drone-section" id="drone" aria-labelledby="drone-title">
        <div className="drone-slot" ref={droneSlot}>
          {droneOn && (
            <Suspense fallback={null}>
              <DroneView />
            </Suspense>
          )}
        </div>
        <div className="drone-head">
          <h2 id="drone-title">A lap from the air</h2>
          <a className="text-link" {...linkProps("circuit")}>
            Open the circuit map
            <Go />
          </a>
        </div>
      </section>
    </main>
  );
}
