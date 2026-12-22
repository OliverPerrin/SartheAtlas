import { faceOf } from "../data/entries.ts";
import "./StudyImage.css";

const base = import.meta.env.BASE_URL;

/**
 * A studio portrait of a car (tools/film/portraits.py): path-traced from the
 * site's own model, on a black that runs into the page. `side` is the car in
 * profile with nothing behind it, every one at the same scale.
 */
export default function StudyImage({
  car,
  entry,
  side = false,
  alt,
  className = "",
  priority = false,
}: {
  /** A design: shown by the entry that stands for it. */
  car?: string;
  /** Race number. */
  entry?: string;
  side?: boolean;
  alt: string;
  className?: string;
  priority?: boolean;
}) {
  const number = entry ?? faceOf[car ?? ""];
  return (
    <span className={`study-image${side ? " side" : ""} ${className}`}>
      <img
        src={`${base}studies/${side ? "side" : "entry"}-${number}.avif`}
        width={side ? 960 : 1200}
        height={side ? 285 : 750}
        alt={alt}
        loading={priority ? "eager" : "lazy"}
        decoding="async"
      />
    </span>
  );
}
