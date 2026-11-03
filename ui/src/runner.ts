/**
 * Running a submission and streaming the results.
 *
 * `runTests` is the real orchestration: it runs visible tests first, one at a
 * time, so a candidate watching them go green gets the feedback loop of a real
 * editor, and only then runs the hidden suite and reports it as a count.
 * What actually executes the code is an `Exec`, so this file is identical for
 * the mock in the browser and for the real sandbox later.
 */
import type { Judge, Language, RunEvent, RunRequest, TestCase } from "./types";

/** Executes `entry(...args)` and resolves with the return value. Rejects on a thrown error. */
export type Exec = (code: string, entry: string, args: unknown[]) => Promise<unknown>;

/** Treat arrays as equal regardless of order only when the question says so; here, exact JSON. */
export function sameValue(actual: unknown, expectedJson: string): boolean {
  let expected: unknown;
  try {
    expected = JSON.parse(expectedJson);
  } catch {
    return false;
  }
  return JSON.stringify(actual) === JSON.stringify(expected);
}

export function parseArgs(input: string): unknown[] | null {
  try {
    const v = JSON.parse(input);
    return Array.isArray(v) ? v : null;
  } catch {
    return null;
  }
}

export async function runTests(
  exec: Exec,
  req: RunRequest,
  onEvent: (e: RunEvent) => void,
  opts: { signal?: AbortSignal; pauseMs?: number; now?: () => number; sleep?: (ms: number) => Promise<void> } = {},
): Promise<void> {
  const now = opts.now ?? (() => Date.now());
  const sleep = opts.sleep ?? ((ms: number) => new Promise<void>((r) => setTimeout(r, ms)));
  const pause = opts.pauseMs ?? 0;
  // Visible first, in their authored order; hidden after.
  const ordered: TestCase[] = [...req.tests.filter((t) => t.visible), ...req.tests.filter((t) => !t.visible)];
  onEvent({ type: "started", total: ordered.length });

  let passed = 0;
  let hiddenPassed = 0;
  const hiddenTotal = ordered.filter((t) => !t.visible).length;

  for (let i = 0; i < ordered.length; i++) {
    const t = ordered[i]!;
    if (opts.signal?.aborted) return;
    const args = parseArgs(t.input);
    const began = now();
    if (args === null) {
      onEvent({ type: "test", result: { id: t.id, status: "error", message: "Input is not a JSON list of arguments." } });
      continue;
    }
    try {
      const actual = await exec(req.code, req.entry, args);
      const ok = sameValue(actual, t.expected);
      if (ok) {
        passed += 1;
        if (!t.visible) hiddenPassed += 1;
      }
      onEvent({
        type: "test",
        result: { id: t.id, status: ok ? "pass" : "fail", actual: JSON.stringify(actual), ms: now() - began },
      });
    } catch (err) {
      const name = err instanceof Error ? err.name : "";
      const message = err instanceof Error ? err.message : String(err);
      if (name === "CompileError") {
        // Not a wrong answer: one message, nothing scored, and the candidate may simply run again.
        onEvent({ type: "compile_error", message });
        return;
      }
      onEvent({ type: "test", result: { id: t.id, status: "error", message, ms: now() - began } });
      if (name === "TimeoutError") {
        // The code does not return. Waiting out the limit on every remaining test would take
        // minutes of a candidate's round, so stop here: the rest are skipped, the hidden suite is not run.
        for (const rest of ordered.slice(i + 1).filter((r) => r.visible)) {
          onEvent({ type: "test", result: { id: rest.id, status: "skipped", message: "Not run: the first test timed out." } });
        }
        break;
      }
    }
    if (pause) await sleep(pause);
  }
  onEvent({ type: "finished", passed, total: ordered.length, hiddenPassed, hiddenTotal });
}

/**
 * The in-browser stand-in for the sandbox. Only JavaScript can be executed
 * here; every other language reports `unavailable`, which is the honest state
 * of this build and also exactly what FR-7.17 asks the screen to handle
 * (the code is kept and scored by reading, not marked wrong).
 */
export function createMockJudge(exec: Exec, opts: { pauseMs?: number } = {}): Judge {
  return {
    async run(req, onEvent, signal) {
      const language: Language = req.language;
      if (language !== "javascript") {
        onEvent({
          type: "unavailable",
          reason: "No sandbox is connected in this build, so this language cannot be run yet. Your code is saved and will be read as written.",
        });
        return;
      }
      await runTests(exec, req, onEvent, { signal, pauseMs: opts.pauseMs ?? 350 });
    },
  };
}

/**
 * Runs JavaScript in a throwaway Worker with a wall-clock kill, so a candidate's
 * infinite loop freezes nothing. Browser only; tests inject their own `Exec`.
 */
export function workerExec(timeoutMs = 2000): Exec {
  return (code, entry, args) =>
    new Promise((resolve, reject) => {
      // Parsing is its own step so a syntax error is reported as one (a compile error), not as a
      // runtime failure of every test; and `new Function(code)` only parses, it does not run.
      const src = `
        self.onmessage = (e) => {
          try {
            new Function(e.data.code);
          } catch (err) {
            self.postMessage({ ok: false, kind: "compile", error: String(err && err.message || err) });
            return;
          }
          try {
            const fn = new Function(e.data.code + "\\n;return typeof " + e.data.entry + " === 'function' ? " + e.data.entry + " : undefined;")();
            if (!fn) throw new Error("No function named " + e.data.entry + " was found.");
            self.postMessage({ ok: true, value: fn(...e.data.args) });
          } catch (err) {
            self.postMessage({ ok: false, kind: "runtime", error: String(err && err.message || err) });
          }
        };`;
      const url = URL.createObjectURL(new Blob([src], { type: "text/javascript" }));
      const worker = new Worker(url);
      const done = () => {
        clearTimeout(timer);
        worker.terminate();
        URL.revokeObjectURL(url);
      };
      const named = (name: string, message: string) => Object.assign(new Error(message), { name });
      const timer = setTimeout(() => {
        done();
        reject(named("TimeoutError", "Timed out after " + timeoutMs / 1000 + " s — check for an infinite loop."));
      }, timeoutMs);
      worker.onmessage = (e) => {
        done();
        if (e.data.ok) resolve(e.data.value);
        else reject(named(e.data.kind === "compile" ? "CompileError" : "RuntimeError", e.data.error));
      };
      worker.onerror = (e) => {
        done();
        reject(new Error(e.message || "The code could not be run."));
      };
      worker.postMessage({ code, entry, args });
    });
}
