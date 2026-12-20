/**
 * M07 running alone on :5207.
 *
 * Two screens, chosen by the URL:
 *   /                  the live coding page, as the shell's /code route will show it
 *   /?demo=interview   a stand-in for the mock interview, where the interviewer
 *                      decides to ask for code and the editor opens beside it —
 *                      the same component M06 will mount.
 */
import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

import "@fontsource-variable/inter";
import "@fontsource-variable/geist-mono";
import "./ui/theme.css";

import { LiveCoding } from "./components/LiveCoding";
import { LiveCodingDrawer } from "./components/LiveCodingDrawer";
import { Roadmap } from "./components/Roadmap";
import { EMPTY_PROGRESS, recordInterview, type ProgrammeId, type Progress } from "./roadmap";
import { standaloneRequest } from "./questions";
import { openRemoteRound, type RemoteRound, type SubmitResult } from "./remote";
import type { CodingEvent, CodingRequest } from "./types";
import { AppShell } from "./ui/AppShell";
import { Icon } from "./ui/Icon";

function DemoInterview() {
  const [open, setOpen] = useState(false);
  const [log, setLog] = useState<string[]>([]);
  const request: CodingRequest = {
    ...standaloneRequest,
    origin: "interviewer",
    mode: assistedPage ? "ai_assisted" : "standard",
    reason: "You mentioned you'd use a hash map here. Show me — write it, and talk me through the trade-off as you go.",
  };
  const onEvent = (e: CodingEvent) => {
    if (e.kind === "buffer") return; // debounced copies of the buffer are noise in a demo log
    setLog((l) => [`${e.kind}${"passed" in e ? ` ${e.passed}/${e.total}` : ""}`, ...l].slice(0, 6));
  };

  return (
    <div className="mx-auto grid max-w-[1100px] gap-5 lg:grid-cols-[1fr_300px]">
      <section className="panel p-6">
        <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-faint">Mock interview · Round 2</p>
        <div className="mt-4 space-y-4 text-[15px] leading-relaxed">
          <p className="max-w-[62ch] rounded-2xl bg-surface-sunken px-4 py-3 text-ink-soft">
            <span className="font-semibold text-ink">Priya:</span> So you said you'd look every pair up in a hash map to avoid the
            nested loop. Let's see that in code.
          </p>
          <button
            type="button"
            onClick={() => setOpen(true)}
            className="inline-flex h-10 items-center gap-2 rounded-lg bg-brand px-4 text-sm font-semibold text-on-brand shadow-glow hover:bg-brand-hover"
          >
            <Icon name="code" size={15} /> Open the editor
          </button>
        </div>
      </section>
      <aside className="panel p-5">
        <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-faint">What the interviewer hears</p>
        <ul className="mt-3 space-y-1.5 font-mono text-xs text-ink-soft">
          {log.length === 0 && <li className="text-ink-faint">Nothing yet — open the editor.</li>}
          {log.map((l, i) => (
            <li key={i}>{l}</li>
          ))}
        </ul>
      </aside>
      <LiveCodingDrawer open={open} request={request} onClose={() => setOpen(false)} onEvent={onEvent} />
    </div>
  );
}

// The shell's tokens switch on this attribute; without it light and dark tokens mix.
// Same key and default as the shell (`ai.theme`, light unless chosen), and the same
// `?theme=` link, so the two screens open the same way.
try {
  const asked = new URLSearchParams(window.location.search).get("theme");
  const saved = asked === "dark" || asked === "light" ? asked : localStorage.getItem("ai.theme");
  document.documentElement.dataset.theme = saved === "dark" ? "dark" : "light";
} catch {
  document.documentElement.dataset.theme = "light";
}

const demo = new URLSearchParams(window.location.search).get("demo") === "interview";
// `?assist=on` makes this page an AI-assisted round, so the round that allows the assistant can be seen.
// Without it the page is a standard round and the assistant does not exist.
const assistedPage = new URLSearchParams(window.location.search).get("assist") === "on";

const PROGRESS_KEY = "ai.dsaProgress";

/** The route map on its own. Progress is kept in this browser; the buttons stand in for the practice set and the mini interview. */
function RoadmapPage() {
  const [progress, setProgress] = useState<Progress>(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(PROGRESS_KEY) ?? "null") as Progress | null;
      return saved && saved.concepts && saved.interview ? saved : EMPTY_PROGRESS;
    } catch {
      return EMPTY_PROGRESS;
    }
  });
  const [programme, setProgramme] = useState<ProgrammeId>(() => {
    try {
      return localStorage.getItem("ai.programme") === "aie" ? "aie" : "cse";
    } catch {
      return "cse";
    }
  });
  const pickProgramme = (p: ProgrammeId) => {
    setProgramme(p);
    try {
      localStorage.setItem("ai.programme", p);
    } catch {
      /* private window */
    }
  };
  useEffect(() => {
    try {
      localStorage.setItem(PROGRESS_KEY, JSON.stringify(progress));
    } catch {
      /* private window: the map still works for this visit */
    }
  }, [progress]);
  return (
    <>
      <Roadmap
        progress={progress}
        programme={programme}
        onProgramme={pickProgramme}
        onChange={(update) => setProgress(update)}
        onPractise={() => undefined}
        onInterview={(s) => setProgress((p) => recordInterview(p, s.id, 0.8))}
      />
      <p className="mx-auto mt-4 max-w-[1040px] text-xs text-ink-faint">
        Demo: click a concept to cycle it (to do, learning, done). The interview button records a strong result; Practise does nothing yet.{" "}
        <button type="button" className="underline" onClick={() => setProgress(EMPTY_PROGRESS)}>
          Reset
        </button>
      </p>
    </>
  );
}

/** A real round on M07's backend: `/?backend=on&problem=two-sum`. The backend holds the problem, the tests and the sandbox. */
function RemotePage() {
  const params = new URLSearchParams(window.location.search);
  const [round, setRound] = useState<RemoteRound | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<SubmitResult | null>(null);
  useEffect(() => {
    let alive = true;
    openRemoteRound("", params.get("problem") ?? "two-sum")
      .then((r) => alive && setRound(r))
      .catch((e: Error) => alive && setError(e.message));
    return () => {
      alive = false;
    };
  }, []);
  if (error) return <p className="panel p-6 text-sm text-ink-soft">{error} Start the backend on :8107 and reload.</p>;
  if (!round) return <p className="panel p-6 text-sm text-ink-soft">Starting a round…</p>;
  return (
    <>
      <LiveCoding
        request={round.request}
        judge={round.judge}
        onSay={round.say}
        onSubmit={({ language, code }) => void round.submit(language, code).then(setResult).catch((e: Error) => setError(e.message))}
      />
      {result && (
        <pre className="panel mt-4 overflow-auto p-4 text-xs text-ink-soft" data-testid="report">
          {JSON.stringify({ status: result.status, retry: result.retry, total: (result.report as { total?: number } | undefined)?.total, breakdown: (result.report as { breakdown?: unknown } | undefined)?.breakdown }, null, 2)}
        </pre>
      )}
    </>
  );
}

const view = new URLSearchParams(window.location.search).get("view");

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <AppShell title={view === "roadmap" ? "DSA roadmap" : demo ? "Mock interview" : "Live coding"}>
      {view === "roadmap" ? <RoadmapPage /> : new URLSearchParams(window.location.search).get("backend") ? <RemotePage /> : demo ? <DemoInterview /> : <LiveCoding request={assistedPage ? { ...standaloneRequest, mode: "ai_assisted" } : standaloneRequest} />}
    </AppShell>
  </StrictMode>,
);
