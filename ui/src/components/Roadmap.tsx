/**
 * The DSA route map: routes of stops, every concept inside each stop, what is covered, where the student is.
 * Two views of the same progress: the climb (Climb.tsx), and the list, which also searches every concept.
 * Display over `roadmap.ts`. The host owns the progress and decides what "practise" and "mini interview" start;
 * without `onChange` the concepts are read-only.
 */
import { useEffect, useMemo, useState, type ReactNode } from "react";

import "./roadmap.css";

import { Climb } from "./Climb";
import type { Level } from "../concepts";
import { DETAIL } from "../stopDetail";
import { SYLLABUS } from "../syllabus";
import {
  PROGRAMMES,
  ROUTES,
  STOPS,
  conceptKey,
  countsOf,
  cycleConcept,
  hereOf,
  interviewOf,
  statesOf,
  stopById,
  waitingOn,
  type ProgrammeId,
  type Progress,
  type Stop,
  type StopState,
} from "../roadmap";

export interface RoadmapProps {
  progress: Progress;
  /** Asks the host to update its progress. An updater, not a value, so quick successive clicks each build on the latest. */
  onChange?: (update: (current: Progress) => Progress) => void;
  /** Which Amrita programme the syllabus lines are read from. */
  programme: ProgrammeId;
  onProgramme?: (p: ProgrammeId) => void;
  /** Start the practice set for a stop. */
  onPractise?: (stop: Stop) => void;
  /** Start the mini interview (a focused M06 session) for a stop. */
  onInterview?: (stop: Stop) => void;
  /** The page heading, shown above the list. The climb carries its own. */
  header?: ReactNode;
  /** Something the host has to say about the map, such as how a mini interview went. Shown in both views. */
  notice?: ReactNode;
}

const ROUTE_COLOURS = ["#1d9e75", "#378add", "#ba7517", "#0f6e56", "#7f77dd", "#d85a30"];

const STATE_LABEL: Record<StopState, string> = {
  covered: "Covered",
  current: "In progress",
  ready: "Ready to start",
  locked: "Locked",
};

const LEVEL_FILTERS: { id: Level | ""; label: string }[] = [
  { id: "", label: "All" },
  { id: "basic", label: "Basic" },
  { id: "core", label: "Core" },
  { id: "advanced", label: "Advanced" },
];

function Mark({ text, q }: { text: string; q: string }) {
  const i = q ? text.toLowerCase().indexOf(q) : -1;
  if (i < 0) return <>{text}</>;
  return (
    <>
      {text.slice(0, i)}
      <mark>{text.slice(i, i + q.length)}</mark>
      {text.slice(i + q.length)}
    </>
  );
}

export function Roadmap({ progress, onChange, programme, onProgramme, onPractise, onInterview, header, notice }: RoadmapProps) {
  const states = useMemo(() => statesOf(progress), [progress]);
  const here = hereOf(states);
  const [picked, setPicked] = useState<string | null>(null);
  const [level, setLevel] = useState<Level | "">("");
  const [query, setQuery] = useState("");
  // A phone is too narrow to read an island's topics, so it starts on the list.
  const [view, setView] = useState<"climb" | "list">(() => (typeof window !== "undefined" && window.innerWidth < 600 ? "list" : "climb"));
  /** The topic whose card is open over the climb. */
  const [open, setOpen] = useState<string | null>(null);
  useEffect(() => {
    if (!open) return;
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(null);
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [open]);
  const q = query.trim().toLowerCase();
  const stop = stopById(picked ?? here?.id ?? STOPS[0].id)!;
  const state = states[stop.id];
  const counts = countsOf(stop, progress);
  const iv = interviewOf(stop, progress);
  const detail = DETAIL[stop.id];
  const syllabus = detail?.syllabus[programme] ?? [];
  const taught = SYLLABUS[programme][stop.id];
  const inSyllabus = (id: string) => (DETAIL[id]?.syllabus[programme]?.length ?? 0) > 0;
  const rc = ROUTE_COLOURS[ROUTES.findIndex((r) => r.name === stop.route)] ?? ROUTE_COLOURS[0];

  const totals = useMemo(() => {
    let done = 0;
    let all = 0;
    for (const s of STOPS) {
      const c = countsOf(s, progress);
      done += c.done;
      all += c.total;
    }
    return { done, all };
  }, [progress]);

  const matchesQuery = (s: Stop) => !q || s.name.toLowerCase().includes(q) || s.groups.some((g) => g.concepts.some((c) => c.name.toLowerCase().includes(q)));

  const hits = useMemo(() => {
    if (!q) return [];
    const out: { stop: Stop; group: string; name: string }[] = [];
    for (const s of STOPS)
      for (const g of s.groups)
        for (const c of g.concepts) if (c.name.toLowerCase().includes(q) && (!level || c.level === level)) out.push({ stop: s, group: g.name, name: c.name });
    return out;
  }, [q, level]);

  const choose = (id: string) => {
    setPicked(id);
    setQuery("");
  };

  const viewSwitch = (
    <div className="rm-seg" role="group" aria-label="View">
      {(["climb", "list"] as const).map((v) => (
        <button key={v} type="button" aria-pressed={v === view} onClick={() => setView(v)}>
          {v === "climb" ? "Climb" : "List"}
        </button>
      ))}
    </div>
  );

  const filters = (
    <>
      {onProgramme && (
        <div className="rm-seg" role="group" aria-label="Programme">
          {PROGRAMMES.map((p) => (
            <button key={p.id} type="button" aria-pressed={p.id === programme} onClick={() => onProgramme(p.id)}>
              {p.name}
            </button>
          ))}
        </div>
      )}
      <div className="rm-seg" role="group" aria-label="Depth">
        {LEVEL_FILTERS.map((f) => (
          <button key={f.id} type="button" aria-pressed={f.id === level} onClick={() => setLevel(f.id)}>
            {f.label}
          </button>
        ))}
      </div>
    </>
  );

  const card = (
    <section className="rm-card" style={{ ["--rc" as string]: rc }} aria-live="polite">
      <div className="rm-ch">
        <div className="rm-cring" style={{ ["--p" as string]: (counts.done / counts.total) * 100 }}>
          <b>{Math.round((counts.done / counts.total) * 100)}%</b>
        </div>
        <div>
          <h2 className="rm-ct">{stop.name}</h2>
          <div className="rm-tags">
            <span className="rm-tag">{STATE_LABEL[state]}</span>
            <span className="rm-tag">
              {counts.done} of {counts.total} concepts
            </span>
            <span className={`rm-tag${inSyllabus(stop.id) ? " syl" : ""}`}>
              {inSyllabus(stop.id) ? (taught ? `In your syllabus · semester ${taught.sem}` : "In your syllabus") : "Interview prep"}
            </span>
          </div>
        </div>
      </div>

      {state === "locked" && (
        <p style={{ fontSize: 13, color: "var(--color-ink-soft)", margin: "0 0 12px" }}>Opens after {waitingOn(stop, states).join(" and ")} is covered.</p>
      )}

      <div className="rm-grid">
        {stop.groups.map((g, gi) => {
          const all = g.concepts.map((c, ci) => ({ c, key: conceptKey(stop.id, gi, ci) }));
          const shown = all.filter((x) => !level || x.c.level === level);
          if (!shown.length) return null;
          const done = all.filter((x) => progress.concepts[x.key] === 2).length;
          return (
            <div key={g.name} className="rm-g">
              <div className="rm-gt">
                {g.name}
                <small>
                  {done} of {all.length}
                </small>
              </div>
              <div className="rm-gbar">
                <div style={{ width: `${(done / all.length) * 100}%` }} />
              </div>
              <div className="rm-pills">
                {shown.map(({ c, key }) => {
                  const v = progress.concepts[key] ?? 0;
                  return (
                    <button
                      key={key}
                      type="button"
                      disabled={!onChange}
                      className={`rm-c ${c.level}${v === 2 ? " d" : v === 1 ? " l" : ""}`}
                      title={c.level[0].toUpperCase() + c.level.slice(1)}
                      aria-label={`${c.name}, ${c.level}, ${v === 2 ? "done" : v === 1 ? "learning" : "to do"}`}
                      onClick={() => onChange?.((current) => cycleConcept(current, key))}
                    >
                      <i />
                      {c.name}
                    </button>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>

      {syllabus.length > 0 && (
        <div className="rm-sec">
          <h3>From your syllabus</h3>
          <ul>
            {syllabus.map((t) => (
              <li key={t.from}>
                <b>{t.from}</b> — {t.items.join("; ")}
              </li>
            ))}
          </ul>
        </div>
      )}
      {detail && (
        <div className="rm-sec">
          <h3>Practice set</h3>
          <ol>
            {detail.practice.map((p) => (
              <li key={p.title}>
                {p.title}
                <span className="lv">{p.level}</span>
              </li>
            ))}
          </ol>
        </div>
      )}
      {detail && (
        <div className="rm-sec">
          <h3>The mini interview asks</h3>
          <ul>
            {detail.viva.map((v) => (
              <li key={v}>{v}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="rm-btns">
        {onPractise && (
          <button type="button" className="pri" disabled={state === "locked"} onClick={() => onPractise(stop)}>
            Practise this topic
          </button>
        )}
        {onInterview && (
          <button type="button" disabled={!iv.open || state === "covered"} onClick={() => onInterview(stop)}>
            {iv.weak ? "Mini interview: try again" : "Mini interview"}
          </button>
        )}
      </div>
      {onInterview && !iv.open && <p style={{ fontSize: 12, color: "var(--color-ink-faint)", margin: "8px 0 0" }}>The mini interview opens after 3 concepts are done.</p>}
      {iv.weak && <p style={{ fontSize: 12, color: "var(--color-ink-soft)", margin: "8px 0 0" }}>Not quite there yet. Have another go when you are ready.</p>}
    </section>
  );

  if (view === "climb") {
    return (
      <div className="rm">
        <Climb
          progress={progress}
          states={states}
          here={here}
          openId={open}
          onOpen={(id) => {
            setPicked(id);
            setOpen(id);
          }}
          colours={ROUTE_COLOURS}
          inSyllabus={inSyllabus}
          actions={!open && viewSwitch}
        >
          {notice && <div className="cl-notice">{notice}</div>}
          {open && (
            <aside className="cl-drawer" aria-label={stop.name}>
              <button type="button" className="cl-close" aria-label="Close" onClick={() => setOpen(null)}>
                ×
              </button>
              <div className="rm-top" style={{ padding: "12px 16px 0", marginBottom: 0, paddingRight: 52 }}>
                {filters}
              </div>
              {card}
            </aside>
          )}
        </Climb>
      </div>
    );
  }

  return (
    <div className="rm mx-auto max-w-[1040px]">
      {header}
      {notice && <div className="mb-3">{notice}</div>}
      <div className="rm-top">
        {viewSwitch}
        {filters}
        <input className="rm-q" type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search every concept: rotation, lazy, Kahn" aria-label="Search concepts" />
      </div>

      <div className="rm-hero">
        <div>
          <b>{Math.round((totals.done / totals.all) * 100)}% of DSA covered</b>
          <small>
            {totals.done} of {totals.all} concepts across {STOPS.length} topics
          </small>
        </div>
        <div className="rm-hbar" role="progressbar" aria-label="Concepts done" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round((totals.done / totals.all) * 100)}>
          <div style={{ width: `${(totals.done / totals.all) * 100}%` }} />
        </div>
      </div>

      <div role="group" aria-label="DSA route map">
        {ROUTES.map((route, ri) => {
          const stops = STOPS.filter((s) => s.route === route.name);
          return (
            <div key={route.id} className="rm-row" style={{ ["--rc" as string]: ROUTE_COLOURS[ri] }}>
              <div className="rm-rname">{route.name}</div>
              <div className="rm-track">
                <div className="rm-line">
                  {stops.map((s, si) => {
                    const st = states[s.id];
                    const c = countsOf(s, progress);
                    const prevCovered = si === 0 ? ri === 0 || states.time_complexity === "covered" : states[stops[si - 1].id] === "covered";
                    return (
                      <button
                        key={s.id}
                        type="button"
                        className={`rm-stop s-${st}${prevCovered && st !== "locked" ? " on" : ""}${s.id === stop.id ? " sel" : ""}${matchesQuery(s) ? "" : " dim"}`}
                        aria-label={`${s.name}, ${STATE_LABEL[st]}, ${c.done} of ${c.total} concepts done`}
                        aria-pressed={s.id === stop.id}
                        onClick={() => choose(s.id)}
                      >
                        {st === "current" && s.id === here?.id && <span className="rm-pin">you are here</span>}
                        {inSyllabus(s.id) && <span className="rm-syl" title="In your syllabus" />}
                        <span className="rm-ring" style={{ ["--p" as string]: (c.done / c.total) * 100 }}>
                          <span>{st === "covered" ? "✓" : ""}</span>
                        </span>
                        <span className="rm-lbl">{s.name}</span>
                        <span className="rm-cnt">
                          {c.done}/{c.total}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          );
        })}
      </div>
      <div className="rm-legend" aria-hidden>
        <span>● covered</span>
        <span>◐ in progress</span>
        <span>○ ready</span>
        <span>◌ locked</span>
        <span style={{ color: "var(--color-brand)" }}>● in your syllabus</span>
      </div>

      {q ? (
        <section className="rm-card" aria-live="polite">
          <div style={{ fontSize: 15, fontWeight: 500, marginBottom: 6 }}>
            {hits.length} concept{hits.length === 1 ? "" : "s"} match “{query.trim()}”
          </div>
          {hits.slice(0, 12).map((h) => (
            <button key={`${h.stop.id}:${h.group}:${h.name}`} type="button" className="rm-hit" onClick={() => choose(h.stop.id)}>
              <Mark text={h.name} q={q} /> <span>· {h.stop.name} › {h.group}</span>
            </button>
          ))}
          {hits.length > 12 && <p style={{ fontSize: 12, color: "var(--color-ink-faint)", margin: "8px 0 0" }}>and {hits.length - 12} more</p>}
        </section>
      ) : (
        card
      )}
    </div>
  );
}
