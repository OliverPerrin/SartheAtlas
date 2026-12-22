import { lazy, Suspense, useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { ArrowUp, ChevronDown, Search, X } from "lucide-react";
import { linkProps } from "../router.ts";
import type { Page } from "../router.ts";
import { reducedMotion, useLeMansTime } from "../motion.ts";
import { DayDial } from "./DayClock.tsx";
import "../Header.css";

export type MenuPage = "field" | "car" | "circuit";
const nav: [Page, string][] = [
  ["field", "The field"],
  ["car", "The cars"],
  ["circuit", "The circuit"],
  ["about", "Sources"],
];
const hasMenu = (page: Page): page is MenuPage =>
  page === "field" || page === "car" || page === "circuit";

// The menus' pictures and lists load the first time somebody reaches for them.
const loadMenus = () => import("./NavMenu.tsx");
const NavPanel = lazy(loadMenus);
const NavSheet = lazy(() => loadMenus().then((m) => ({ default: m.NavSheet })));

export function Brand() {
  return (
    <a className="brand" aria-label="Sarthe Atlas home" {...linkProps("home")}>
      <svg className="brandmark" viewBox="0 0 40 40" aria-hidden="true">
        <circle cx="20" cy="20" r="18.5" />
        <path d="M9 26 L20 12 L31 26" />
        <path d="M14 26 L20 18 L26 26" />
      </svg>
      <strong>Sarthe Atlas</strong>
    </a>
  );
}

export function Header({ page, onSearch }: { page: Page; onSearch: () => void }) {
  const [sheet, setSheet] = useState(false);
  const [open, setOpen] = useState<MenuPage | null>(null);
  const [scrolled, setScrolled] = useState(false);
  const [hidden, setHidden] = useState(false);
  const root = useRef<HTMLElement>(null);
  const bar = useRef<HTMLElement>(null);
  const timer = useRef(0);

  useEffect(() => {
    let last = scrollY;
    const onScroll = () => {
      const y = scrollY;
      setScrolled(y > 24);
      setHidden(y > 320 && y > last + 4 ? true : y < last - 4 ? false : (h) => h);
      last = y;
    };
    onScroll();
    addEventListener("scroll", onScroll, { passive: true });
    return () => removeEventListener("scroll", onScroll);
  }, []);
  // A route change always closes the menus and shows the bar.
  const close = useCallback(() => {
    clearTimeout(timer.current);
    setSheet(false);
    setOpen(null);
  }, []);
  const [shownPage, setShownPage] = useState(page);
  if (shownPage !== page) {
    setShownPage(page);
    setSheet(false);
    setOpen(null);
    setHidden(false);
  }
  useEffect(() => {
    document.documentElement.classList.toggle("menu-open", sheet);
    if (!sheet && !open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      if (open) root.current?.querySelector<HTMLElement>(`[data-menu="${open}"]`)?.focus();
      close();
    };
    const onDown = (event: PointerEvent) => {
      if (open && !root.current?.contains(event.target as Node)) setOpen(null);
    };
    addEventListener("keydown", onKey);
    addEventListener("pointerdown", onDown);
    return () => {
      removeEventListener("keydown", onKey);
      removeEventListener("pointerdown", onDown);
    };
  }, [sheet, open, close]);

  // A line slides under whichever item is open or current.
  const [hovered, setHovered] = useState<Page | null>(null);
  const marked = open ?? hovered ?? page;
  useLayoutEffect(() => {
    const element = bar.current;
    if (!element) return;
    const place = () => {
      const item = element.querySelector<HTMLElement>(`[data-item="${marked}"]`);
      element.style.setProperty("--mark-x", `${item?.offsetLeft ?? 0}px`);
      element.style.setProperty("--mark-w", `${item?.offsetWidth ?? 0}px`);
      element.dataset.marked = item ? "true" : "false";
    };
    place();
    const observer = new ResizeObserver(place);
    observer.observe(element);
    return () => observer.disconnect();
  }, [marked]);

  // A mouse opens a menu by resting on it; touch and keys use the arrow.
  const aim = (next: MenuPage | null, delay: number) => {
    clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setOpen(next), delay);
  };
  useEffect(() => () => clearTimeout(timer.current), []);

  return (
    <>
      <header
        ref={root}
        className={`header${scrolled || sheet ? " scrolled" : ""}${open ? " open" : ""}${hidden && !sheet && !open ? " tucked" : ""}`}
        onPointerEnter={(event) => {
          if (event.pointerType === "mouse") void loadMenus();
        }}
        onPointerLeave={(event) => {
          if (event.pointerType === "mouse") aim(null, 220);
        }}
        onBlur={(event) => {
          if (open && event.relatedTarget && !root.current?.contains(event.relatedTarget as Node)) setOpen(null);
        }}
      >
        <Brand />
        <nav aria-label="Main" className="nav" ref={bar} onPointerLeave={() => setHovered(null)}>
          {nav.map(([id, label]) => (
            <div
              key={id}
              className="nav-item"
              data-item={id}
              onPointerEnter={(event) => {
                if (event.pointerType !== "mouse") return;
                setHovered(id);
                aim(hasMenu(id) ? id : null, open ? 60 : 130);
              }}
            >
              <a
                {...linkProps(id)}
                aria-current={page === id ? "page" : undefined}
                onClickCapture={close}
              >
                {label}
              </a>
              {hasMenu(id) && (
                <button
                  data-menu={id}
                  aria-expanded={open === id}
                  aria-controls="nav-panel"
                  aria-label={`${label} menu`}
                  onClick={() => {
                    clearTimeout(timer.current);
                    setOpen(open === id ? null : id);
                  }}
                  onKeyDown={(event) => {
                    // The menu comes straight after its arrow for the keys too.
                    const into = event.key === "ArrowDown" || (event.key === "Tab" && !event.shiftKey);
                    const first = root.current?.querySelector<HTMLElement>("#nav-panel a, #nav-panel button");
                    if (open !== id || !into || !first) return;
                    event.preventDefault();
                    first.focus();
                  }}
                >
                  <ChevronDown size={14} />
                </button>
              )}
            </div>
          ))}
          <i className="nav-mark" aria-hidden="true" />
        </nav>
        {open && (
          <Suspense fallback={null}>
            <div
              id="nav-panel"
              className="nav-panel"
              onPointerEnter={(event) => {
                if (event.pointerType === "mouse") clearTimeout(timer.current);
              }}
            >
              <NavPanel key={open} page={open} onGo={close} />
            </div>
          </Suspense>
        )}
        <div className="header-tools" onPointerEnter={() => open && aim(null, 60)}>
          <button className="find" onClick={onSearch} aria-label="Search Sarthe Atlas" aria-keyshortcuts="/ Meta+K">
            <Search size={16} />
            <span>Search</span>
            <kbd>/</kbd>
          </button>
          {(page === "circuit" || page === "car") && <DayDial />}
          <button
            className="menu-btn"
            aria-expanded={sheet}
            aria-controls="site-menu"
            aria-label={sheet ? "Close menu" : "Open menu"}
            onPointerDown={() => void loadMenus()}
            onClick={() => setSheet(!sheet)}
          >
            <i aria-hidden="true" />
          </button>
        </div>
      </header>
      {open && <div className="nav-scrim" aria-hidden="true" />}
      {sheet && (
        <Suspense fallback={<div className="site-menu" id="site-menu" />}>
          <NavSheet page={page} onGo={close} onSearch={() => { close(); onSearch(); }} />
        </Suspense>
      )}
    </>
  );
}

export function Footer() {
  const time = useLeMansTime(false);
  return (
    <footer className="footer">
      <div className="footer-grid">
        <div className="footer-about">
          <Brand />
          <p>
            An independent, open-source guide to the cars and circuit of the 24
            Hours of Le Mans. Not affiliated with the ACO, FIA WEC,
            manufacturers or teams.
          </p>
        </div>
        <nav aria-label="Explore">
          <h2>Explore</h2>
          <a {...linkProps("field")}>The field</a>
          <a {...linkProps("car")}>The cars</a>
          <a {...linkProps("circuit")}>The circuit</a>
          <a {...linkProps("car", { car: "ferrari", view: "garage" })}>
            A car in parts
          </a>
        </nav>
        <nav aria-label="Project">
          <h2>Project</h2>
          <a {...linkProps("about")}>Sources and accuracy</a>
          <a href="https://github.com/OliverPerrin/SartheAtlas">
            Source on GitHub
          </a>
          <a href="https://github.com/OliverPerrin/SartheAtlas/blob/main/CONTRIBUTING.md">
            Contribute
          </a>
          <a href="https://github.com/OliverPerrin/SartheAtlas/issues/new/choose">
            Report an issue
          </a>
        </nav>
      </div>
      <div className="footer-legal">
        <span>© {new Date().getFullYear()} Sarthe Atlas, MIT licence</span>
        <span>
          Track © OpenStreetMap contributors. Geography © IGN. Exterior models
          © their creators. The film on the home page is a render; no footage
          was used.
        </span>
        <span className="footer-clock">
          Local time in Le Mans <b>{time ?? "--:--"}</b>
        </span>
        <button
          className="btn ghost small"
          onClick={() =>
            window.scrollTo({ top: 0, behavior: reducedMotion() ? "auto" : "smooth" })
          }
        >
          <ArrowUp size={15} /> Back to top
        </button>
      </div>
    </footer>
  );
}

export function CloseButton({ onClick }: { onClick: () => void }) {
  return (
    <button className="btn ghost icon small" onClick={onClick} aria-label="Close search">
      <X size={16} />
    </button>
  );
}
