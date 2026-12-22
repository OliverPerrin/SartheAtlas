import { useEffect, useState } from "react";
import { carById, entrySource } from "../data/cars.ts";
import { exteriorReferences } from "../data/references.ts";
import { ruleInfo } from "../data/systems.ts";
import type { Rule } from "../data/systems.ts";
import { linkProps } from "../router.ts";
import { allPhotos } from "../data/photos.ts";
import { reducedMotion } from "../motion.ts";
import "./Pages.css";

const topics = [
  ["entries", "Entries"],
  ["models", "Models"],
  ["inside", "Inside the cars"],
  ["colours", "Colours"],
  ["circuit", "Circuit"],
  ["light", "Light"],
  ["references", "References"],
  ["photographs", "Photographs"],
  ["contribute", "Contribute"],
];

/** The topic under the contents bar, for the mark in it. */
function useOpenTopic() {
  const [open, setOpen] = useState(topics[0][0]);
  useEffect(() => {
    const update = () => {
      const line = innerHeight * 0.3;
      const passed = topics.filter(([id]) => (document.getElementById(id)?.getBoundingClientRect().top ?? 1e9) < line);
      setOpen(passed.at(-1)?.[0] ?? topics[0][0]);
    };
    update();
    addEventListener("scroll", update, { passive: true });
    return () => removeEventListener("scroll", update);
  }, []);
  // On a phone the bar scrolls sideways with it.
  useEffect(() => {
    const bar = document.querySelector<HTMLElement>(".about-nav");
    const link = bar?.querySelector<HTMLElement>(`[href="#${open}"]`);
    if (bar && link) bar.scrollTo({ left: link.offsetLeft - 40, behavior: reducedMotion() ? "instant" : "smooth" });
  }, [open]);
  return open;
}

export default function About() {
  const open = useOpenTopic();
  return (
    <main className="content about">
      <div className="page-head">
        <h1>Sources and accuracy</h1>
        <p className="lead">
          Sarthe Atlas is an independent guide. This page says where each piece
          of information comes from, and which parts of the 3D models are
          approximations.
        </p>
      </div>
      <dl className="accuracy-summary">
        <div>
          <dt>Taken from public sources</dt>
          <dd>
            Entry details, powertrain layouts and circuit geometry. Each one
            links to its source below.
          </dd>
        </div>
        <div>
          <dt>Modelled by Sarthe Atlas</dt>
          <dd>
            Surface detail, colour studies, component positions and lap speeds.
            They are there to explain, not to measure.
          </dd>
        </div>
      </dl>
      <nav className="tabs about-nav" aria-label="On this page">
        {topics.map(([id, label]) => (
          <a
            key={id}
            href={`#${id}`}
            aria-current={open === id ? "true" : undefined}
            onClick={(event) => {
              event.preventDefault();
              document.getElementById(id)?.scrollIntoView({
                behavior: reducedMotion() ? "instant" : "smooth",
              });
            }}
          >
            {label}
          </a>
        ))}
      </nav>
      <div className="about-grid">
        <article id="entries">
          <h2>62 entries, dated 5 May 2026</h2>
          <p>
            Car numbers, teams, crews and nationalities follow the FIA WEC
            provisional entry list V2. It is a snapshot: driver changes and
            reserve entries after that date are not reflected.
          </p>
          <a href={entrySource} target="_blank" rel="noreferrer">
            Read the FIA WEC entry list (PDF)
          </a>
        </article>
        <article id="models">
          <h2>Our own models, with references beside them</h2>
          <p>
            Every car opens as a model made for this site, inside and out, in
            the colours of the entry you pick. A detailed exterior by another
            maker, hosted on Sketchfab, is one click away for comparison. Its
            year, variant and uploader remain labelled; it can depict an
            earlier car or a related track variant.
          </p>
          <p>
            Opened up, our models contain detailed cockpit controls,
            hydraulic and electrical routing, engine and transmission hardware,
            cooling circuits and wheel-end assemblies. Manufacturer sources
            establish the architecture; component positions and dimensions are
            illustrative. Selecting a system opens its component roles,
            interfaces and technical sources.
          </p>
        </article>
        <article id="inside">
          <h2>Architecture and assembly detail</h2>
          <p>
            Engine configuration (cylinder count, V angle, turbocharging,
            position), hybrid axle, gearbox and chassis supplier come from
            public sources for each car. Internal positions and shapes are representative engineering
            studies, not verified manufacturer assemblies.
          </p>
          <div className="legend-list">
            {(Object.keys(ruleInfo) as Rule[]).map((r) => (
              <div key={r}>
                <i style={{ background: ruleInfo[r].color }} />
                <div>
                  <strong>{ruleInfo[r].label}</strong>
                  <p>{ruleInfo[r].text}</p>
                </div>
              </div>
            ))}
          </div>
        </article>
        <article id="colours">
          <h2>Colour studies for every entry</h2>
          <p>
            Each entry gets a colour scheme based on its team colours, with its
            race number, class-colour number panel, team name and crew painted
            on in the style of the real cars. Sponsor logos are not reproduced.
          </p>
        </article>
        <article id="circuit">
          <h2>Aerial imagery and measured ground</h2>
          <p>
            The circuit outline and corner positions come from OpenStreetMap via
            track-atlas. IGN orthorectified aerial photographs show the circuit
            and its surroundings. RGE ALTI supplies ground elevation; BD TOPO
            supplies 15,950 building footprints and source-reported heights. Six
            connected OpenStreetMap ways trace the pit entry, service lane and
            exit. The map uses true vertical scale by default. The optional 3×
            relief view exaggerates it for inspection.
          </p>
          <p>
            The scale model stands on the same ground, at true height or three
            times over, with woods, hedges, roads and buildings from BD TOPO.
            The trees fill the mapped woods; nobody counted them. The track is
            drawn wider than it is so that you can see it from afar, and the
            lit windows after dark are decoration.
          </p>
          <p>
            The elevation profile measures ground, which can differ from raised
            road and bridge decks. Buildings are simplified footprint volumes;
            unknown heights remain flat. Imagery is an aerial mosaic with an
            unverified capture date. Animated class speeds are an illustrative
            lap model, not telemetry.
          </p>
          <a
            href="https://github.com/tobi/track-atlas"
            target="_blank"
            rel="noreferrer"
          >
            track-atlas
          </a>
          <a
            href="https://www.openstreetmap.org/copyright"
            target="_blank"
            rel="noreferrer"
          >
            © OpenStreetMap contributors, ODbL
          </a>
          <a href={`${import.meta.env.BASE_URL}data/sarthe.geojson`} download>
            Download the circuit geometry
          </a>
          <a href="https://geoservices.ign.fr" target="_blank" rel="noreferrer">
            © IGN: RGE ALTI, BD TOPO, BD ORTHO
          </a>
          <a
            href="https://github.com/etalab/licence-ouverte/blob/master/LO.md"
            target="_blank"
            rel="noreferrer"
          >
            IGN data, Open Licence 2.0
          </a>
        </article>
        <article id="light">
          <h2>The light through the 24 hours</h2>
          <p>
            The scene on the home page is rendered from the site&rsquo;s own car
            models, on a track, bridge and woodland made for the picture. It is a picture of
            Le Mans, not a survey of a real corner. Each lamp and each position
            of the sun was rendered on its own, and your browser mixes them for
            the hour you choose.
          </p>
          <p>
            The sun&rsquo;s height, sunset and sunrise are calculated for the
            circuit in mid-June. The moon is part of the picture: its face is a
            NASA map made from Lunar Reconnaissance Orbiter data, but its phase
            and path do not belong to a particular race.
          </p>
          <a href="https://science.nasa.gov/svs/cgi-moon-kit/" target="_blank" rel="noreferrer">
            CGI Moon Kit, NASA&rsquo;s Scientific Visualization Studio
          </a>
        </article>
        <article id="references">
          <h2>18 hosted exterior references</h2>
          <p>
            Every car family has a detailed external reference. These remain on
            their original host and retain their own rights. Some uploads have
            unverified upstream provenance; no source mesh files are
            redistributed. Preview images are renders of the models, rather than
            photographs.
          </p>
          <p>
            The visible exterior keeps its own livery. Selecting a race entry
            opens a separate colour study rather than pretending the source
            model reproduces that entry. Aston’s interactive exterior depicts
            the related Valkyrie LM track variant; an optional original-artist
            film shows a 2026 race model.
          </p>
          {Object.entries(exteriorReferences).map(([id, r]) => {
            const c = carById(id);
            return (
              <a
                key={id}
                href={`https://sketchfab.com/3d-models/${r.id}`}
                target="_blank"
                rel="noreferrer"
              >
                {c?.make} {c?.name}, by {r.author}
              </a>
            );
          })}
        </article>
        <article id="photographs">
          <h2>Real photographs, credited</h2>
          <p>
            The photographs on the home page, and three kept from an earlier
            version of it, come from Wikimedia Commons under Creative Commons licences. They are resized
            and recompressed copies; nothing else is altered. Several were taken
            at Petit Le Mans or Daytona rather than Le Mans, and every caption
            says where. Most show earlier seasons rather than 2026 entries.
          </p>
          {allPhotos.map((photo) => (
            <a key={photo.id} href={photo.source} target="_blank" rel="noreferrer">
              {photo.caption}, {photo.place.replace(" · ", ", ")}. {photo.author},{" "}
              {photo.license}
            </a>
          ))}
        </article>
        <article id="contribute">
          <h2>Help improve the atlas</h2>
          <p>
            Explore the code, report a problem or contribute a source-backed
            correction. Documentation, accessibility and rendering improvements
            are welcome too.
          </p>
          <p>
            Original code is MIT-licensed. Geographic data and creator-hosted
            models retain their separate terms; the code license does not grant
            rights to third-party assets or trademarks.
          </p>
          <a href="https://github.com/OliverPerrin/SartheAtlas">
            View the source
          </a>
          <a href="https://github.com/OliverPerrin/SartheAtlas/blob/main/CONTRIBUTING.md">
            Contribution guide
          </a>
          <a href="https://github.com/OliverPerrin/SartheAtlas/issues/new/choose">
            Report a bug or source correction
          </a>
          <a href="https://github.com/OliverPerrin/SartheAtlas/blob/main/THIRD_PARTY_NOTICES.md">
            Licences and third-party notices
          </a>
        </article>
      </div>
      <div className="about-next">
        <h2>See the engineering for yourself</h2>
        <a className="btn primary" {...linkProps("field", { view: "cars" })}>
          Explore the cars
        </a>
      </div>
      <p className="source-note">
        Independent educational project. Not affiliated with the ACO, FIA, FIA
        WEC, IMSA, manufacturers or teams. Names are used only to identify the
        cars. Code is MIT-licensed; the circuit outline is ODbL and IGN
        geography is provided under Open Licence 2.0.
      </p>
    </main>
  );
}
