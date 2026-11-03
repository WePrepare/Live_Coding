/**
 * Test results. Visible tests stream in one at a time while a run is going; the
 * hidden suite is only ever a count, so the candidate cannot fit their code to
 * it. A run that could not execute is shown as exactly that — never as a fail.
 */
import { useState } from "react";

import type { TestCase, TestResult } from "../types";
import { Icon } from "../ui/Icon";

export type Phase = "idle" | "running" | "done" | "unavailable" | "compile_error";

export interface RunSummary {
  passed: number;
  total: number;
  hiddenPassed: number;
  hiddenTotal: number;
}

const STATUS_STYLE: Record<string, string> = {
  pass: "border-quote-line bg-quote text-ink",
  fail: "border-blocked-line bg-blocked text-ink",
  error: "border-blocked-line bg-blocked text-ink",
  running: "border-line-strong bg-surface-sunken text-ink-soft",
  pending: "border-line bg-surface-sunken text-ink-faint",
  skipped: "border-line bg-surface-sunken text-ink-faint",
};

const STATUS_LABEL: Record<string, string> = {
  pass: "Passed",
  fail: "Wrong answer",
  error: "Error",
  running: "Running",
  pending: "Not run",
  skipped: "Skipped",
};

export function TestPanel({
  tests,
  results,
  phase,
  summary,
  hiddenCount,
  unavailableReason,
  compileMessage,
  onAddTest,
}: {
  tests: TestCase[];
  results: Record<string, TestResult>;
  phase: Phase;
  summary: RunSummary | null;
  hiddenCount: number;
  unavailableReason: string | null;
  compileMessage: string | null;
  onAddTest: (input: string, expected: string) => string | null;
}) {
  const [adding, setAdding] = useState(false);
  const [input, setInput] = useState("");
  const [expected, setExpected] = useState("");
  const [error, setError] = useState<string | null>(null);

  const submitTest = () => {
    const problem = onAddTest(input.trim(), expected.trim());
    if (problem) return setError(problem);
    setInput("");
    setExpected("");
    setError(null);
    setAdding(false);
  };

  return (
    <section aria-label="Tests" className="panel overflow-hidden">
      <header className="flex items-center justify-between gap-3 border-b border-line px-5 py-3">
        <div className="flex items-center gap-3">
          <h2 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-faint">Tests</h2>
          {summary && (
            <span className="text-sm font-medium text-ink" aria-live="polite">
              {summary.passed} of {summary.total} passed
            </span>
          )}
          {phase === "running" && (
            <span className="text-sm text-ink-soft" aria-live="polite">
              Running…
            </span>
          )}
        </div>
        <button
          type="button"
          onClick={() => setAdding((v) => !v)}
          aria-expanded={adding}
          className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-line px-3 text-[13px] font-medium text-ink-soft hover:bg-surface-sunken"
        >
          <Icon name="plus" size={14} /> Add your own test
        </button>
      </header>

      {phase === "unavailable" && unavailableReason && (
        <div role="status" className="flex items-start gap-2 border-b border-line bg-surface-sunken px-5 py-3 text-sm text-ink-soft">
          <Icon name="alert" size={16} className="mt-0.5 shrink-0" />
          <span>
            <span className="font-medium text-ink">This run could not execute.</span> {unavailableReason}
          </span>
        </div>
      )}

      {phase === "compile_error" && compileMessage && (
        <div role="alert" className="flex items-start gap-2 border-b border-line bg-surface-sunken px-5 py-3 text-sm text-ink-soft">
          <Icon name="alert" size={16} className="mt-0.5 shrink-0" />
          <span>
            <span className="font-medium text-ink">Your code didn't compile.</span> It doesn't count against you — fix it and run again.
            <code className="mt-1 block font-mono text-xs text-ink">{compileMessage}</code>
          </span>
        </div>
      )}

      {adding && (
        <div className="grid gap-3 border-b border-line bg-surface-sunken px-5 py-4 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
          <label className="text-xs font-medium text-ink-soft">
            Arguments, as a JSON list
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="[[1, 2, 3], 5]"
              className="mt-1 block h-9 w-full rounded-lg border border-line bg-surface px-3 font-mono text-[13px] text-ink outline-none focus:border-brand"
            />
          </label>
          <label className="text-xs font-medium text-ink-soft">
            Expected result, as JSON
            <input
              value={expected}
              onChange={(e) => setExpected(e.target.value)}
              placeholder="[1, 2]"
              className="mt-1 block h-9 w-full rounded-lg border border-line bg-surface px-3 font-mono text-[13px] text-ink outline-none focus:border-brand"
            />
          </label>
          <button
            type="button"
            onClick={submitTest}
            className="h-9 rounded-lg bg-brand px-4 text-sm font-medium text-on-brand hover:bg-brand-hover"
          >
            Add
          </button>
          {error && <p className="text-xs text-ink-soft sm:col-span-3">{error}</p>}
        </div>
      )}

      <ul className="divide-y divide-line">
        {tests.map((t) => {
          const r = results[t.id];
          const status = r?.status ?? (phase === "running" ? "running" : "pending");
          return (
            <li key={t.id} className="grid grid-cols-[auto_1fr_auto] items-center gap-x-4 gap-y-1 px-5 py-3">
              <span
                className={`inline-flex h-6 min-w-[88px] items-center justify-center gap-1 rounded-full border px-2.5 text-[11.5px] font-semibold ${STATUS_STYLE[status]}`}
              >
                {status === "pass" && <Icon name="check" size={12} />}
                {(status === "fail" || status === "error") && <Icon name="x" size={12} />}
                {STATUS_LABEL[status]}
              </span>
              <div className="min-w-0">
                <p className="truncate text-sm font-medium text-ink">
                  {t.name}
                  {t.mine && <span className="ml-2 text-xs font-normal text-ink-faint">yours</span>}
                </p>
                <p className="truncate font-mono text-xs text-ink-faint">
                  {t.input} → {t.expected}
                </p>
                {r?.status === "fail" && (
                  <p className="font-mono text-xs text-ink-soft">You returned {r.actual ?? "nothing"}</p>
                )}
                {r?.status === "error" && r.message && <p className="font-mono text-xs text-ink-soft">{r.message}</p>}
              </div>
              <span className="font-mono text-xs text-ink-faint">{r?.ms !== undefined ? `${r.ms} ms` : ""}</span>
            </li>
          );
        })}
        <li className="flex items-center justify-between px-5 py-3 text-sm">
          <span className="font-medium text-ink">Hidden tests</span>
          <span className="text-ink-soft" aria-live="polite">
            {summary && summary.hiddenTotal > 0
              ? `${summary.hiddenPassed} of ${summary.hiddenTotal} passed`
              : `${hiddenCount} run after these, and are only counted`}
          </span>
        </li>
      </ul>
    </section>
  );
}
