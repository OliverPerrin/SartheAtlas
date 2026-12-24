import { useState } from "react";
import type { CSSProperties } from "react";
import { ArrowRight, Box, CircleGauge, Map as MapIcon, Search, Video } from "lucide-react";
import { carById, cars, classInfo, classOrder } from "../data/cars.ts";
import type { Car, ClassName } from "../data/cars.ts";
import { outline } from "../data/circuitOutline.ts";
import { entries, surname } from "../data/entries.ts";
import type { Entry } from "../data/entries.ts";
import { circuit, sections } from "../data/track.ts";
import { linkProps } from "../router.ts";
import type { Page } from "../router.ts";
import type { MenuPage } from "./Chrome.tsx";
import { DayPanel } from "./DayClock.tsx";
import StudyImage from "./StudyImage.tsx";
import "./NavMenu.css";

const colour = (cls: ClassName) => ({ "--cls": classInfo[cls].color }) as CSSProperties;
const byNumber = (a: Entry, b: Entry) => Number(a.number) - Number(b.number) || b.number.length - a.number.length;
const field = classOrder.map((cls) => ({
  cls,
  entries: entries.filter((e) => carById(e.carId)?.category === cls).sort(byNumber),
  cars: cars.filter((car) => car.category === cls),
}));

const views = [
  { view: undefined, Icon: MapIcon, name: "Aerial map", text: "The whole lap on aerial photography" },
  { view: "3d", Icon: Box, name: "Scale model", text: "Terrain, woods and buildings in 3D" },
  { view: "ride", Icon: Video, name: "Ride along", text: "Follow a car for one lap" },
  { view: "cockpit", Icon: CircleGauge, name: "Driver's seat", text: "The same lap from inside the car" },
];

function FieldMenu() {
  const [over, setOver] = useState<Entry | null>(null);
  const car = over && carById(over.carId);
  return (
    <div className="menu-field" onPointerLeave={() => setOver(null)}>
      {field.map(({ cls, entries: list }) => (
        <section key={cls} style={colour(cls)}>
          <a className="menu-class" {...linkProps("field", { class: cls })}>
            <strong>{cls}</strong>
            <span>{list.length} cars</span>
            <ArrowRight size={16} />
          </a>
          <p>{classInfo[cls].tagline}</p>
          <div className="menu-plates">
            {list.map((entry) => (
              <a
                key={entry.number}
                className="plate small"
                aria-label={`Number ${entry.number}, ${entry.team}`}
                onPointerEnter={() => setOver(entry)}
                onFocus={() => setOver(entry)}
                {...linkProps("car", { car: entry.carId, entry: entry.number })}
              >
                {entry.number}
              </a>
            ))}
          </div>
        </section>
      ))}
      <footer className="menu-foot">
        {over && car ? (
          <p className="menu-readout" style={colour(car.category)}>
            <b className="plate small">{over.number}</b>
            <strong>{over.team}</strong>
            <span>
              {car.make} {car.name}
            </span>
            <span>{over.drivers.map(surname).join(", ")}</span>
          </p>
        ) : (
          <p className="menu-readout">
            <span>Pick a number to open that car.</span>
          </p>
        )}
        <a className="text-link" {...linkProps("field")}>
          All {entries.length} entries
        </a>
        <a className="text-link" {...linkProps("field", { view: "cars" })}>
          Compare the {cars.length} designs
        </a>
      </footer>
    </div>
  );
}

function CarTile({ car }: { car: Car }) {
  return (
    <a className="menu-car" style={colour(car.category)} {...linkProps("car", { car: car.id })}>
      <StudyImage side car={car.id} alt="" />
      <small>{car.make}</small>
      <strong>{car.name}</strong>
    </a>
  );
}

function CarMenu() {
  return (
    <div className="menu-cars">
      {field.map(({ cls, cars: list }) => (
        <section key={cls} style={{ ...colour(cls), "--n": list.length } as CSSProperties}>
          <h2 className="cls-tag">{cls}</h2>
          <div>
            {list.map((car) => (
              <CarTile key={car.id} car={car} />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

/** The lap as a drawing: each part in its colour, each corner a link. */
function LapDrawing({ over, onOver }: { over: string | null; onOver?: (name: string | null) => void }) {
  return (
    <svg className="menu-lap" viewBox={`-30 -30 ${outline.width + 60} ${outline.height + 60}`} aria-hidden="true">
      {outline.parts.map((part) => (
        <path key={`${part.id}-case`} className="menu-lap-case" d={part.d} />
      ))}
      {outline.parts.map((part) => (
        <path key={part.id} d={part.d} stroke={sections.find((s) => s.id === part.id)?.color} />
      ))}
      {outline.corners.map((corner) => (
        <circle
          key={corner.number}
          className={over === corner.name ? "on" : ""}
          cx={corner.x}
          cy={corner.y}
          r={over === corner.name ? 15 : 9}
          onPointerEnter={() => onOver?.(corner.name)}
        />
      ))}
    </svg>
  );
}

function CircuitMenu() {
  const [over, setOver] = useState<string | null>(null);
  return (
    <div className="menu-circuit" onPointerLeave={() => setOver(null)}>
      <div className="menu-views">
        {views.map(({ view, Icon, name, text }) => (
          <a key={name} {...linkProps("circuit", { view })}>
            <Icon size={20} />
            <strong>{name}</strong>
            <span>{text}</span>
          </a>
        ))}
        <p>
          {circuit.length} km, {circuit.corners} corners, two-thirds public road.
        </p>
      </div>
      <LapDrawing over={over} onOver={setOver} />
      <ol className="menu-corners">
        {outline.corners.map((corner) => (
          <li key={corner.number}>
            <a
              className={over === corner.name ? "on" : ""}
              onPointerEnter={() => setOver(corner.name)}
              onFocus={() => setOver(corner.name)}
              {...linkProps("circuit", { corner: corner.name })}
            >
              <b>{corner.number}</b>
              {corner.name}
            </a>
          </li>
        ))}
      </ol>
    </div>
  );
}

/** The menu under one item of the bar. */
export default function NavPanel({ page, onGo }: { page: MenuPage; onGo: () => void }) {
  return (
    <div
      className="menu"
      onClick={(event) => {
        if ((event.target as Element).closest("a")) onGo();
      }}
    >
      {page === "field" ? <FieldMenu /> : page === "car" ? <CarMenu /> : <CircuitMenu />}
    </div>
  );
}

/** Everything the bar holds, as one page for small screens. */
export function NavSheet({ page, onGo, onSearch }: { page: Page; onGo: () => void; onSearch: () => void }) {
  const here = (id: Page) => (page === id ? "page" : undefined);
  return (
    <div
      id="site-menu"
      className="site-menu"
      onClick={(event) => {
        if ((event.target as Element).closest("a")) onGo();
      }}
    >
      <button className="sheet-find" onClick={onSearch}>
        <Search size={18} /> Search cars, teams, drivers, corners
      </button>
      <nav aria-label="Site menu">
        <section>
          <a className="sheet-title" aria-current={here("car")} {...linkProps("car")}>
            The cars
          </a>
          <div className="sheet-cars">
            {cars.map((car) => (
              <CarTile key={car.id} car={car} />
            ))}
          </div>
        </section>
        <section>
          <a className="sheet-title" aria-current={here("field")} {...linkProps("field")}>
            The field
          </a>
          <div className="sheet-chips">
            {field.map(({ cls, entries: list }) => (
              <a key={cls} style={colour(cls)} {...linkProps("field", { class: cls })}>
                <strong>{cls}</strong> {list.length}
              </a>
            ))}
          </div>
        </section>
        <section>
          <a className="sheet-title" aria-current={here("circuit")} {...linkProps("circuit")}>
            The circuit
          </a>
          <LapDrawing over={null} />
          <div className="sheet-chips">
            {views.map(({ view, Icon, name }) => (
              <a key={name} {...linkProps("circuit", { view })}>
                <Icon size={15} /> <strong>{name}</strong>
              </a>
            ))}
          </div>
        </section>
        <section className="sheet-row">
          <a className="sheet-title" aria-current={here("home")} {...linkProps("home")}>
            Home
          </a>
          <a className="sheet-title" aria-current={here("about")} {...linkProps("about")}>
            Sources
          </a>
        </section>
      </nav>
      {page !== "car" && page !== "home" && <DayPanel />}
    </div>
  );
}
