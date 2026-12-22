import { useRef, useState } from "react";
import { Expand, X } from "lucide-react";
import type { Car } from "../data/cars.ts";
import { STILL, stillSmall, stillUrl } from "../data/stills.ts";
import "./EngineStill.css";

/** The engine by itself on a stand, with a full-size view of it. */
export default function EngineStill({ car }: { car: Car }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [opened, setOpened] = useState(false);
  const alt = `The ${car.engine.label} of the ${car.make} ${car.name} on an engine stand`;
  return (
    <figure className="engine-still">
      <button
        aria-label="See the engine full size"
        onClick={() => {
          setOpened(true);
          dialog.current?.showModal();
        }}
      >
        <img src={stillSmall(car.id, "engine")} width={960} height={540} alt={alt} loading="lazy" decoding="async" />
        <Expand size={16} aria-hidden="true" />
      </button>
      <figcaption>The engine out of the car. A path-traced render of this site’s own model.</figcaption>
      <dialog
        ref={dialog}
        className="engine-full"
        aria-label={`${car.make} ${car.name} engine`}
        onClick={(event) => event.target === event.currentTarget && event.currentTarget.close()}
      >
        {opened && <img src={stillUrl(car.id, "engine")} {...STILL} alt={alt} />}
        <p>
          <strong>{car.engine.label}</strong> {car.make} {car.name}
        </p>
        <button className="btn icon" aria-label="Close" onClick={() => dialog.current?.close()}>
          <X size={20} />
        </button>
      </dialog>
    </figure>
  );
}
