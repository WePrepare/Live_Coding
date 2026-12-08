/**
 * The DSA map as a climb: one floating island per route, drawn from Blender renders (assets/climb), with the
 * topics, trails and camera drawn live on top so they follow the student's progress.
 *
 * Display only. What is covered, locked or "here" comes from roadmap.ts; picking a topic is reported to the
 * parent, which owns the topic card shown as `children`.
 *
 * The camera has one number, `goal`: 0 is the whole climb, 1..6 are the islands. The wheel, a drag, the arrow
 * keys and the dots all move that number; an animation frame eases the picture towards it.
 */
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";

import "./climb.css";

import islandsJson from "../assets/climb/islands.json";
import foundations from "../assets/climb/foundations.webp";
import linear from "../assets/climb/linear.webp";
import search from "../assets/climb/search.webp";
import trees from "../assets/climb/trees.webp";
import graphs from "../assets/climb/graphs.webp";
import paradigms from "../assets/climb/paradigms.webp";
import bubble from "../assets/climb/bubble.webp";

import { ROUTES, STOPS, countsOf, type Progress, type Stop, type StopState } from "../roadmap";

type Point = [number, number];
interface Art {
  w: number;
  h: number;
  spots: number[][];
  in: number[];
  out: number[];
}

/** Island art and centre (in Blender units) in route order: two staggered rows, climbing to the right. */
const ISLANDS = [
  { art: "foundations", src: foundations, at: [0, 0] },
  { art: "linear", src: linear, at: [13.5, -16] },
  { art: "search", src: search, at: [27, -2] },
  { art: "trees", src: trees, at: [40.5, -18] },
  { art: "graphs", src: graphs, at: [54, -4] },
  { art: "paradigms", src: paradigms, at: [67.5, -20] },
] as const;

/** Page pixels per Blender unit, before the camera. */
const U = 60;
const LAST = ISLANDS.length;
const STAGE_NAMES = ["All routes", ...ROUTES.map((r) => r.name)];

const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));
const smooth = (t: number) => t * t * (3 - 2 * t);

/** A smooth SVG line through the points. */
const curve = (p: Point[]) =>
  p.reduce((d, q, i) => {
    if (!i) return `M${q[0]} ${q[1]}`;
    const a = p[i - 2] ?? p[i - 1];
    const b = p[i - 1];
    const c = p[i + 1] ?? q;
    return `${d}C${b[0] + (q[0] - a[0]) / 7} ${b[1] + (q[1] - a[1]) / 7} ${q[0] - (c[0] - b[0]) / 7} ${q[1] - (c[1] - b[1]) / 7} ${q[0]} ${q[1]}`;
  }, "");

/** Where everything sits. It never changes, so it is worked out once. */
const LAYOUT = ROUTES.map((route, r) => {
  const island = ISLANDS[r];
  const art = (islandsJson as Record<string, Art>)[island.art];
  const stops = STOPS.filter((s) => s.route === route.name);
  const w = art.w * U;
  const h = art.h * U;
  const cx = island.at[0] * U;
  const cy = island.at[1] * U;
  const x = cx - w / 2;
  const y = cy - h / 2;
  const at = (f: number[]): Point => [f[0] * w, f[1] * h];
  const points = stops.map((_, i) => at(art.spots[i] ?? art.out));
  const entry = r > 0 ? at(art.in) : undefined;
  const exit = r < LAST - 1 ? at(art.out) : undefined;
  return { route, stops, src: island.src, w, h, cx, cy, x, y, points, entry, exit, into: at(art.in), outOf: at(art.out) };
});

const BRIDGES = LAYOUT.slice(1).map((to, i) => {
  const from = LAYOUT[i];
  const p: Point = [from.x + from.outOf[0], from.y + from.outOf[1]];
  const q: Point = [to.x + to.into[0], to.y + to.into[1]];
  return `M${p[0]} ${p[1]}C${p[0] + 260} ${p[1] + 150} ${q[0] - 260} ${q[1] + 150} ${q[0]} ${q[1]}`;
});

/** Soft clouds at three depths, placed the same way on every visit. */
const clouds = (count: number, depth: number, scale: number, seed: number) =>
  Array.from({ length: count }, (_, i) => {
    const r = (k: number) => {
      const v = Math.sin(seed * 97 + i * 13.7 + k * 31.3) * 43758.5;
      return v - Math.floor(v);
    };
    return { x: r(1) * 9000 - 1500, y: r(2) * 2400 - 1600, depth, s: scale * (0.7 + r(4) * 0.8), delay: -r(3) * 18 };
  });
const FAR_CLOUDS = [...clouds(12, 0.18, 0.55, 1), ...clouds(10, 0.42, 0.95, 2)];
const NEAR_CLOUDS = clouds(5, 1.35, 1.5, 3);

export interface ClimbProps {
  progress: Progress;
  states: Record<string, StopState>;
  here: Stop | undefined;
  /** The topic whose card is open, if any. The camera keeps its island in view beside the card. */
  openId: string | null;
  onOpen: (id: string) => void;
  colours: string[];
  inSyllabus: (id: string) => boolean;
  /** Controls laid over the top right corner. */
  actions?: ReactNode;
  /** The open topic's card. */
  children?: ReactNode;
}

export function Climb({ progress, states, here, openId, onOpen, colours, inSyllabus, actions, children }: ClimbProps) {
  const root = useRef<HTMLDivElement>(null);
  const scene = useRef<HTMLDivElement>(null);
  const world = useRef<HTMLDivElement>(null);
  const near = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const cloudEls = useRef<(HTMLDivElement | null)[]>([]);
  const tagEls = useRef<(HTMLButtonElement | null)[]>([]);
  const goal = useRef(0);
  const shown = useRef(0);
  const touched = useRef(false);

  const [focus, setFocus] = useState(-1);
  const [arrived, setArrived] = useState<ReadonlySet<number>>(new Set());
  const [far, setFar] = useState(true);

  const openRoute = openId ? LAYOUT.findIndex((l) => l.stops.some((s) => s.id === openId)) : -1;
  const hereRoute = here ? LAYOUT.findIndex((l) => l.stops.some((s) => s.id === here.id)) : -1;

  // The frame loop reads these without being restarted by them.
  const live = useRef({ openRoute, openId, focus, colours });
  live.current = { openRoute, openId, focus, colours };

  const fly = (i: number) => {
    touched.current = true;
    goal.current = clamp(i, 0, LAST);
  };

  // A card opened from a search or from another island brings that island with it.
  useEffect(() => {
    if (openRoute >= 0) fly(openRoute + 1);
  }, [openRoute, openId]);

  // Show the whole climb for a moment, then go to where the student is.
  const startAt = useRef(hereRoute);
  startAt.current = hereRoute;
  useEffect(() => {
    const timer = setTimeout(() => {
      if (!touched.current) goal.current = (startAt.current < 0 ? 0 : startAt.current) + 1;
    }, 1600);
    return () => clearTimeout(timer);
  }, []);

  // The stage takes the whole content area: it reaches into the padding the page's <main> keeps around its
  // content, and down to the bottom of the window. Narrow screens keep the bottom padding, where the tab bar is.
  useLayoutEffect(() => {
    const el = root.current!;
    const host = el.parentElement!;
    const main = el.closest("main");
    const size = () => {
      let keep = 0;
      if (main) {
        const pad = getComputedStyle(main);
        const box = main.getBoundingClientRect();
        const inner = host.getBoundingClientRect();
        const wide = window.innerWidth >= 1024;
        keep = wide ? 0 : parseFloat(pad.paddingBottom);
        el.style.margin = `-${pad.paddingTop} -${box.right - inner.right}px -${wide ? pad.paddingBottom : "0px"} -${inner.left - box.left}px`;
        el.style.borderRadius = "0";
      }
      const top = el.getBoundingClientRect().top + window.scrollY;
      el.style.height = `${Math.max(460, window.innerHeight - top - keep)}px`;
    };
    size();
    const again = window.setTimeout(size, 300); // once the page's arriving animation is over
    window.addEventListener("resize", size);
    return () => {
      window.clearTimeout(again);
      window.removeEventListener("resize", size);
    };
  }, []);

  // Wheel, drag and keys.
  useEffect(() => {
    const el = scene.current!;
    let settle = 0;
    let dragY: number | null = null;
    const rest = () => {
      window.clearTimeout(settle);
      settle = window.setTimeout(() => (goal.current = Math.round(goal.current)), 280);
    };
    const move = (by: number) => {
      touched.current = true;
      goal.current = clamp(goal.current + by, 0, LAST);
      rest();
    };
    const wheel = (e: WheelEvent) => {
      if (e.ctrlKey) return; // browser zoom
      const dy = e.deltaMode === 1 ? e.deltaY * 32 : e.deltaY;
      const next = clamp(goal.current + dy / 600, 0, LAST);
      if (next === goal.current) return; // at an end: let the page scroll
      e.preventDefault();
      move(dy / 600);
    };
    const down = (e: PointerEvent) => {
      if (e.pointerType !== "mouse") dragY = e.clientY;
    };
    const drag = (e: PointerEvent) => {
      if (dragY === null) return;
      move((dragY - e.clientY) / 300);
      dragY = e.clientY;
    };
    const up = () => (dragY = null);
    el.addEventListener("wheel", wheel, { passive: false });
    el.addEventListener("pointerdown", down);
    el.addEventListener("pointermove", drag);
    el.addEventListener("pointerup", up);
    el.addEventListener("pointercancel", up);
    return () => {
      window.clearTimeout(settle);
      el.removeEventListener("wheel", wheel);
      el.removeEventListener("pointerdown", down);
      el.removeEventListener("pointermove", drag);
      el.removeEventListener("pointerup", up);
      el.removeEventListener("pointercancel", up);
    };
  }, []);

  // The camera.
  useEffect(() => {
    const el = root.current!;
    const ctx = canvas.current!.getContext("2d");
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const leaves = Array.from({ length: 40 }, () => ({ x: Math.random(), y: Math.random(), s: 3 + Math.random() * 6, v: 0.01 + Math.random() * 0.025, p: Math.random() * 7 }));
    const left = Math.min(...LAYOUT.map((l) => l.x));
    const right = Math.max(...LAYOUT.map((l) => l.x + l.w));
    const top = Math.min(...LAYOUT.map((l) => l.y));
    const bottom = Math.max(...LAYOUT.map((l) => l.y + l.h));

    let cam: { x: number; y: number; s: number; shift: number } | null = null;
    let last = 0;
    let wasFar = true;
    let raf = 0;
    const seen = new Set<number>();

    const frame = (now: number) => {
      raf = requestAnimationFrame(frame);
      const W = el.clientWidth;
      const H = el.clientHeight;
      if (!W || !H) return;
      const dt = Math.min(0.12, (now - last) / 1000 || 0.016);
      last = now;

      // Room for the topic card, when one is open and the screen is wide enough to sit beside it.
      const card = live.current.openRoute >= 0 && W > 760 ? Math.min(420, W * 0.44) : 0;
      const room = W - card;
      const overview = { x: (left + right) / 2, y: (top + bottom) / 2, s: Math.min((room - 80) / (right - left), (H - 130) / (bottom - top)) };
      // An island fills the stage; only the tip of its rock may run off the bottom.
      const view = [overview, ...LAYOUT.map((l) => ({ x: l.cx, y: l.cy - l.h * 0.05, s: Math.min((room - 90) / l.w, H / (l.h * 0.86)) }))];

      // With a card open the stage is narrower, so move in on the chosen topic rather than shrink its island.
      const open = live.current.openRoute;
      if (card && open >= 0) {
        const l = LAYOUT[open];
        const spot = l.points[l.stops.findIndex((s) => s.id === live.current.openId)];
        if (spot) view[open + 1] = { x: l.x + spot[0], y: view[open + 1].y, s: view[open + 1].s * 1.4 };
      }

      shown.current = still ? goal.current : shown.current + (goal.current - shown.current) * (1 - Math.exp(-dt * 5));
      const p = clamp(shown.current, 0, LAST);
      const i = Math.min(LAST - 1, Math.floor(p));
      const t = smooth(clamp((p - i - 0.12) / 0.76, 0, 1));
      const a = view[i];
      const b = view[i + 1];
      const lift = i ? 1 - 0.34 * Math.sin(Math.PI * t) : 1; // pull back a little between islands
      const to = { x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t, s: Math.exp(Math.log(a.s) * (1 - t) + Math.log(b.s) * t) * lift, shift: card };

      if (!cam || still) cam = { ...to };
      const k = 1 - Math.exp(-dt * 8);
      cam.x += (to.x - cam.x) * k;
      cam.y += (to.y - cam.y) * k;
      cam.s += (to.s - cam.s) * k;
      cam.shift += (to.shift - cam.shift) * k;

      const midX = (W - cam.shift) / 2;
      world.current!.style.transform = `translate(${midX - cam.x * cam.s}px, ${H / 2 - cam.y * cam.s}px) scale(${cam.s})`;
      [...FAR_CLOUDS, ...NEAR_CLOUDS].forEach((c, n) => {
        const e = cloudEls.current[n];
        if (e) e.style.transform = `translate(${(c.x - cam!.x * c.depth) * 0.45 + W * 0.2}px, ${(c.y - cam!.y * c.depth) * 0.45 + H * 0.45}px) scale(${c.s})`;
      });
      near.current!.style.opacity = String(still ? 0 : Math.sin(Math.PI * t));

      const at = p < 0.5 ? -1 : Math.min(LAST - 1, Math.round(p) - 1);
      if (at !== live.current.focus) {
        live.current.focus = at;
        setFocus(at);
      }
      if (at >= 0 && !seen.has(at) && cam.s > view[at + 1].s * 0.72) {
        seen.add(at);
        setArrived(new Set(seen));
      }
      const isFar = cam.s < view[0].s * 2;
      if (isFar !== wasFar) {
        wasFar = isFar;
        setFar(isFar);
      }
      if (isFar) LAYOUT.forEach((l, n) => tagEls.current[n]?.style.setProperty("transform", `translate(${l.cx}px, ${l.y - 20}px) translate(-50%, -50%) scale(${1 / cam!.s})`));

      if (ctx) {
        const c = ctx.canvas;
        if (c.width !== W || c.height !== H) {
          c.width = W;
          c.height = H;
        }
        ctx.clearRect(0, 0, W, H);
        if (!still) {
          const time = now / 1000;
          ctx.fillStyle = at < 0 ? "#1d9e75" : live.current.colours[at];
          ctx.globalAlpha = 0.28;
          for (const l of leaves) {
            const x = ((l.x + time * l.v * 0.5) % 1) * W;
            const y = ((l.y + time * l.v * 0.22 + Math.sin(time + l.p) * 0.012 + 1) % 1) * H;
            ctx.beginPath();
            ctx.ellipse(x, y, l.s, l.s * 0.45, time * 0.8 + l.p, 0, 7);
            ctx.fill();
          }
        }
      }
    };
    raf = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(raf);
  }, []);

  // A burst of confetti when a topic turns covered while the student is looking.
  const before = useRef(states);
  const mounted = useRef(performance.now());
  useEffect(() => {
    const was = before.current;
    before.current = states;
    if (was === states || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    LAYOUT.forEach((l, r) =>
      l.stops.forEach((s, i) => {
        if (states[s.id] !== "covered" || was[s.id] === "covered") return;
        const x = l.x + l.points[i][0];
        const y = l.y + l.points[i][1];
        const burst = () => {
          if (!world.current) return;
          for (let n = 0; n < 46; n++) {
            const c = document.createElement("i");
            c.className = "cl-confetti";
            c.style.background = [colours[r], "#e2ac3f", "#176b52", "#ffffff"][n % 4];
            world.current!.append(c);
            const a = Math.random() * 6.283;
            const d = 70 + Math.random() * 170;
            c.animate(
              [
                { transform: `translate(${x}px, ${y}px)`, opacity: 1 },
                { transform: `translate(${x + Math.cos(a) * d}px, ${y + Math.sin(a) * d * 0.6 - 120}px) rotate(${a * 90}deg)`, opacity: 1, offset: 0.55 },
                { transform: `translate(${x + Math.cos(a) * d * 1.25}px, ${y + Math.sin(a) * d * 0.6 + 90}px) rotate(${a * 190}deg)`, opacity: 0 },
              ],
              { duration: 1100 + Math.random() * 400, easing: "cubic-bezier(0.23, 1, 0.32, 1)" },
            ).onfinish = () => c.remove();
          }
        };
        // A result read on arrival waits for the camera to reach the student first.
        window.setTimeout(burst, Math.max(0, 3200 - (performance.now() - mounted.current)));
      }),
    );
  }, [states, colours]);

  const marker = useMemo(() => {
    for (const l of LAYOUT) {
      const i = l.stops.findIndex((s) => s.id === here?.id);
      if (i >= 0) return { x: l.x + l.points[i][0], y: l.y + l.points[i][1] };
    }
    return undefined;
  }, [here]);

  const onScreen = focus < 0 ? STOPS : LAYOUT[focus].stops;
  const coveredCount = onScreen.filter((s) => states[s.id] === "covered").length;
  const concepts = onScreen.reduce(
    (sum, s) => {
      const c = countsOf(s, progress);
      return { done: sum.done + c.done, total: sum.total + c.total };
    },
    { done: 0, total: 0 },
  );
  const accent = focus < 0 ? "#176b52" : colours[focus];

  return (
    <div ref={root} className={`cl${openId ? " cl-open" : ""}`} style={{ "--cl-accent": accent, "--cl-sky": focus < 0 ? "#e6f1ea" : `color-mix(in srgb, ${accent} 13%, #ffffff)` } as CSSProperties}>
      <div
        ref={scene}
        className="cl-scene"
        role="group"
        aria-label="DSA route map. Scroll or use the arrow keys to move between routes."
        tabIndex={0}
        onKeyDown={(e) => {
          const by = e.key === "ArrowDown" || e.key === "ArrowRight" ? 1 : e.key === "ArrowUp" || e.key === "ArrowLeft" ? -1 : 0;
          if (!by) return;
          e.preventDefault();
          fly(Math.round(goal.current) + by);
        }}
      >
        <canvas ref={canvas} className="cl-leaves" aria-hidden />
        <div className="cl-clouds" aria-hidden>
          {FAR_CLOUDS.map((c, n) => (
            <div key={n} ref={(e) => void (cloudEls.current[n] = e)} className="cl-cloud">
              <i style={{ animationDelay: `${c.delay}s` }} />
            </div>
          ))}
        </div>

        <div ref={world} className={`cl-world${far ? " cl-far" : ""}`}>
          {BRIDGES.map((d, n) => (
            <svg key={n} className={`cl-bridge${LAYOUT[n].stops.every((s) => states[s.id] === "covered") ? " done" : ""}`} width="1" height="1" aria-hidden>
              <path className="cl-rope" d={d} />
              <path className="cl-beads" d={d} />
            </svg>
          ))}

          {LAYOUT.map((l, r) => {
            // The trail is filled as far as the topic after the last covered one in an unbroken run.
            const run = l.stops.findIndex((s) => states[s.id] !== "covered");
            const through = run < 0;
            const reached = through ? l.stops.length : run === 0 ? 0 : run + 1;
            const filled: Point[] = reached ? [...(l.entry ? [l.entry] : []), ...l.points.slice(0, reached), ...(through && l.exit ? [l.exit] : [])] : [];
            const trail = curve([...(l.entry ? [l.entry] : []), ...l.points, ...(l.exit ? [l.exit] : [])]);
            const style = { left: l.x, top: l.y, width: l.w, height: l.h, "--rc": colours[r], "--lip": `color-mix(in srgb, ${colours[r]} 45%, #ffffff)` } as CSSProperties;
            const delay = `${-r * 1.15}s`;
            return (
              <section key={l.route.id} className={`cl-island${arrived.has(r) ? " in" : ""}`} style={style} aria-label={l.route.name}>
                <div className="cl-shadow" style={{ animationDelay: delay }} />
                <div className="cl-float" style={{ animationDelay: delay }}>
                  <img src={l.src} alt="" draggable={false} />
                  <svg viewBox={`0 0 ${l.w} ${l.h}`} aria-hidden>
                    <path className="cl-trail-base" d={trail} />
                    <path className="cl-trail-dots" d={trail} />
                    {filled.length > 1 && (
                      <>
                        <path className="cl-trail-done" d={curve(filled)} pathLength={1} />
                        <circle className="cl-spark" r={9}>
                          <animateMotion dur="3.2s" repeatCount="indefinite" path={curve(filled)} />
                        </circle>
                      </>
                    )}
                  </svg>
                  {l.stops.map((s, i) => {
                    const c = countsOf(s, progress);
                    const st = states[s.id];
                    const isHere = s.id === here?.id;
                    const word = st === "covered" ? "covered" : isHere ? "you are here" : st === "locked" ? "locked" : st === "current" ? "in progress" : "ready to start";
                    return (
                      <button
                        key={s.id}
                        type="button"
                        className={`cl-node s-${st}${isHere ? " here" : ""}${s.id === openId ? " picked" : ""}`}
                        style={{ left: l.points[i][0], top: l.points[i][1], "--i": i, "--p": (c.done / c.total) * 100 } as CSSProperties}
                        aria-label={`${s.name}, ${word}, ${c.done} of ${c.total} concepts done`}
                        aria-pressed={s.id === openId}
                        onClick={() => onOpen(s.id)}
                        onFocus={() => {
                          if (live.current.focus !== r) fly(r + 1);
                        }}
                      >
                        <span className="cl-hit" />
                        <span className="cl-halo" />
                        <span className="cl-coin">
                          <svg viewBox="0 0 24 24">
                            <path d="M5 12.5 10 17l9-10" />
                          </svg>
                        </span>
                        {inSyllabus(s.id) && <span className="cl-syl" title="In your syllabus" />}
                        <span className="cl-label">
                          {s.name}
                          <small>
                            {c.done}/{c.total}
                          </small>
                        </span>
                      </button>
                    );
                  })}
                </div>
              </section>
            );
          })}

          {LAYOUT.map((l, r) => (
            <button key={l.route.id} ref={(e) => void (tagEls.current[r] = e)} type="button" className="cl-tag" style={{ color: colours[r] }} tabIndex={far ? 0 : -1} onClick={() => fly(r + 1)}>
              {l.route.name}
            </button>
          ))}

          {marker && (
            <div className="cl-bubble" style={{ transform: `translate(${marker.x - 58}px, ${marker.y - 160}px)` }}>
              <img src={bubble} alt="" />
            </div>
          )}
        </div>

        <div ref={near} className="cl-clouds cl-near" aria-hidden>
          {NEAR_CLOUDS.map((c, n) => (
            <div key={n} ref={(e) => void (cloudEls.current[FAR_CLOUDS.length + n] = e)} className="cl-cloud">
              <i style={{ animationDelay: `${c.delay}s` }} />
            </div>
          ))}
        </div>
      </div>

      <header className="cl-title">
        <h1>DSA roadmap</h1>
        <p>
          <b>{STAGE_NAMES[focus + 1]}</b>
          <span>
            {coveredCount} of {onScreen.length} topics covered · {concepts.done} of {concepts.total} concepts
          </span>
        </p>
        <div className="cl-bar" role="progressbar" aria-label="Concepts done" aria-valuemin={0} aria-valuemax={concepts.total} aria-valuenow={concepts.done}>
          <i style={{ transform: `scaleX(${concepts.total ? concepts.done / concepts.total : 0})` }} />
        </div>
      </header>

      {actions && <div className="cl-actions">{actions}</div>}

      <nav className="cl-rail" aria-label="Routes">
        {STAGE_NAMES.map((name, n) => (
          <button key={name} type="button" style={{ "--rc": n ? colours[n - 1] : "#8a948d" } as CSSProperties} aria-current={n === focus + 1 || undefined} aria-label={name} onClick={() => fly(n)}>
            <span>{name}</span>
            <i />
          </button>
        ))}
      </nav>

      {children}
    </div>
  );
}
