/**
 * The screen against M07's real backend (`/v1/coding`, the repo's `main`) instead of the mock judge.
 *
 * The backend owns the round: it makes the turn, holds the problem and its tests, runs the code in its sandbox
 * and keeps the trace. This file is only the translation between its shapes and the screen's: a problem becomes a
 * `CodingQuestion`, a streamed run becomes `RunEvent`s, and the turn's token rides on every call. Nothing here
 * knows a hidden test's contents; the backend never sends them, and a Run does not run them.
 */
import type { CodingRequest, Judge, Language, RunEvent, TestCase, TestStatus } from "./types";

const LANGS: Language[] = ["python", "javascript", "java", "cpp"];

interface ProblemDto {
  id: string;
  title: string;
  function_name: string;
  statement: string;
  constraints_text: string;
  signature: Record<string, string>;
  examples: { id: string; args: unknown; expected: unknown; note?: string }[];
  hidden_count: number;
  expected_minutes?: number;
  languages: { id: string; runnable: boolean }[];
}

interface TurnDto {
  turn_id: string;
  token: string;
  language: string;
  problem: ProblemDto;
  executed: boolean;
}

export interface SubmitResult {
  status: "submitted" | "compile_error" | string;
  retry?: boolean;
  report?: Record<string, unknown>;
}

export interface RemoteRound {
  turnId: string;
  request: CodingRequest;
  judge: Judge;
  /** Sends the final answer; the report (with the hidden results) comes back here, never during a run. */
  submit(language: Language, code: string): Promise<SubmitResult>;
  /** Languages this backend can actually execute; the rest are read, not run. */
  runnable: Language[];
  /**
   * Tell the interviewer something by typing (FR-7.10): what the candidate would have said out loud. It is read
   * the way speech is, as the thinking behind the code, so a candidate without a microphone can still earn
   * "How you worked". Resolves false when it did not reach the backend.
   */
  say(text: string): Promise<boolean>;
}

/** The most the backend accepts in one utterance. */
export const MAX_SAY_CHARS = 2000;

const json = (v: unknown) => JSON.stringify(v);

function statusOf(s: string): TestStatus {
  if (s === "pass") return "pass";
  if (s === "fail") return "fail";
  if (s === "not_run" || s === "skipped") return "skipped";
  return "error";
}

/** Splits a stream of newline-delimited JSON as it arrives. */
async function* lines(res: Response): AsyncGenerator<unknown> {
  const reader = res.body!.getReader();
  const dec = new TextDecoder();
  let buf = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i: number;
    while ((i = buf.indexOf("\n")) >= 0) {
      const line = buf.slice(0, i).trim();
      buf = buf.slice(i + 1);
      if (line) yield JSON.parse(line);
    }
  }
  if (buf.trim()) yield JSON.parse(buf);
}

export function questionOf(p: ProblemDto): CodingRequest["question"] {
  const tests: TestCase[] = p.examples.map((e) => ({
    id: e.id,
    name: e.note ?? e.id,
    input: json(e.args),
    expected: json(e.expected),
    visible: true,
  }));
  // The hidden suite is only a count on screen; these placeholders carry that count and no content.
  for (let i = 0; i < p.hidden_count; i++) tests.push({ id: `hidden-${i}`, name: "Hidden", input: "", expected: "", visible: false });
  const starters = {} as Record<Language, string>;
  for (const l of LANGS) starters[l] = p.signature[l] ?? "";
  return {
    id: p.id,
    title: p.title,
    prompt: p.statement,
    constraints: p.constraints_text.split("·").map((s) => s.trim()).filter(Boolean),
    examples: p.examples.slice(0, 2).map((e) => ({ input: json(e.args), output: json(e.expected) })),
    entry: p.function_name,
    starters,
    tests,
  };
}

export async function openRemoteRound(
  base: string,
  problemId: string,
  language: Language = "python",
  fetchImpl: typeof fetch = (...a) => fetch(...a),
): Promise<RemoteRound> {
  const api = `${base.replace(/\/$/, "")}/v1/coding`;
  const res = await fetchImpl(`${api}/turns`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: json({ question_id: problemId, language }),
  });
  if (!res.ok) throw new Error(`The coding service would not start a round (${res.status}).`);
  const turn = (await res.json()) as TurnDto;
  const headers = { "content-type": "application/json", "x-turn-token": turn.token };
  const question = questionOf(turn.problem);
  const visibleTotal = question.tests.filter((t) => t.visible).length;
  const runnable = turn.problem.languages.filter((l) => l.runnable).map((l) => l.id as Language);
  const openedAt = Date.now();

  const judge: Judge = {
    async run(req, onEvent, signal) {
      let r: Response;
      try {
        r = await fetchImpl(`${api}/${turn.turn_id}/run`, {
          method: "POST",
          headers: { ...headers, accept: "application/x-ndjson" },
          body: json({ language: req.language, source: req.code }),
          signal,
        });
      } catch (e) {
        if ((e as Error).name === "AbortError") return;
        onEvent({ type: "unavailable", reason: "The coding service could not be reached. Your code is kept." });
        return;
      }
      if (!r.ok) {
        onEvent({ type: "unavailable", reason: r.status === 409 ? "This round is already submitted." : `The coding service refused the run (${r.status}).` });
        return;
      }
      let passed = 0;
      onEvent({ type: "started", total: visibleTotal });
      for await (const raw of lines(r)) {
        const m = raw as { type: string; [k: string]: unknown };
        if (m.type === "test") {
          const status = statusOf(String(m.status));
          if (status === "pass") passed++;
          const ev: RunEvent = {
            type: "test",
            result: {
              id: String(m.id),
              status,
              actual: m.got === null || m.got === undefined ? undefined : json(m.got),
              ms: typeof m.time_ms === "number" ? m.time_ms : undefined,
              message: m.error ? String(m.error) : undefined,
            },
          };
          onEvent(ev);
        } else if (m.type === "result") {
          const result = m.result as { compiled?: boolean; compile_error?: { type?: string; message?: string; line?: number } | string | null; load_error?: string | null };
          if (result.compiled === false || result.compile_error) {
            const ce = result.compile_error;
            const text = typeof ce === "string" ? ce : ce ? `${ce.type ?? "Error"}: ${ce.message ?? ""}${ce.line ? ` (line ${ce.line})` : ""}` : "The code did not compile.";
            onEvent({ type: "compile_error", message: text });
          } else {
            // A Run does not touch the hidden suite: it is only run, and only counted, on Submit.
            onEvent({ type: "finished", passed, total: visibleTotal, hiddenPassed: 0, hiddenTotal: 0 });
          }
        } else if (m.type === "error") {
          onEvent({ type: "unavailable", reason: String(m.message ?? "The run failed on the server.") });
        }
      }
    },
  };

  return {
    turnId: turn.turn_id,
    request: {
      origin: "standalone",
      question,
      language,
      timeBudgetSec: (turn.problem.expected_minutes ?? 15) * 60,
    },
    judge,
    runnable,
    async say(text) {
      const said = text.trim().slice(0, MAX_SAY_CHARS);
      if (!said) return false;
      try {
        const r = await fetchImpl(`${api}/${turn.turn_id}/narration`, {
          method: "POST",
          headers,
          body: json({ t_ms: Math.max(0, Date.now() - openedAt), text: said, source: "typed" }),
        });
        return r.ok;
      } catch {
        return false;
      }
    },
    async submit(lang, code) {
      const r = await fetchImpl(`${api}/${turn.turn_id}/submit`, { method: "POST", headers, body: json({ language: lang, source: code }) });
      if (!r.ok) throw new Error(`The coding service refused the submit (${r.status}).`);
      return (await r.json()) as SubmitResult;
    },
  };
}

export interface ProblemSummary {
  topic?: string;
  companies?: string[];
  id: string;
  title: string;
  difficulty: string;
}

/** The problems the backend can set (a stand-in for M05's bank until M05 serves coding questions). */
export async function listProblems(base = "", fetchImpl: typeof fetch = (...a) => fetch(...a)): Promise<ProblemSummary[]> {
  const res = await fetchImpl(`${base.replace(/\/$/, "")}/v1/coding/problems`);
  if (!res.ok) throw new Error(`The coding service did not answer (${res.status}).`);
  return (await res.json()) as ProblemSummary[];
}
