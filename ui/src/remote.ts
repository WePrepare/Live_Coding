/**
 * The screen against M07's real backend (`/v1/coding`, the repo's `main`) instead of the mock judge.
 *
 * The backend owns the round: it makes the turn, holds the problem and its tests, runs the code in its sandbox
 * and keeps the trace. This file is only the translation between its shapes and the screen's: a problem becomes a
 * `CodingQuestion`, a streamed run becomes `RunEvent`s, and the turn's token rides on every call. Nothing here
 * knows a hidden test's contents; the backend never sends them, and a Run does not run them.
 */
import type { CodingRequest, Judge, Language, TestCase, TestStatus } from "./types";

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
  /** The backend's id for the round being worked on. A new one after a submit: see `openRemoteRound`. */
  readonly turnId: string;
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

/** What went wrong, in words: the backend sends `{type, message, line}`, never a sentence. */
export function errorText(e: unknown): string | undefined {
  if (!e) return undefined;
  if (typeof e === "string") return e;
  const { type, message, line } = e as { type?: string; message?: string; line?: number | null };
  const said = [type, message].filter(Boolean).join(": ");
  return said ? said + (line ? ` (line ${line})` : "") : undefined;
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

/**
 * One round on the backend, for as long as the screen is open.
 *
 * The backend's round ends at its submit, and a round it no longer holds (it restarted) is a 404. The candidate
 * carries on either way: the next run or submit of changed code starts a new round for the same problem, with what
 * they told the interviewer and their own tests sent again.
 */
export async function openRemoteRound(
  base: string,
  problemId: string,
  language: Language = "python",
  fetchImpl: typeof fetch = (...a) => fetch(...a),
): Promise<RemoteRound> {
  const api = `${base.replace(/\/$/, "")}/v1/coding`;
  const start = async (lang: Language): Promise<TurnDto> => {
    const res = await fetchImpl(`${api}/turns`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: json({ question_id: problemId, language: lang }),
    });
    if (!res.ok) throw new Error(`The coding service would not start a round (${res.status}).`);
    return (await res.json()) as TurnDto;
  };
  let turn = await start(language);
  let openedAt = Date.now();
  /** The last submission of this round, once it was scored. */
  let done: { language: Language; code: string; result: SubmitResult } | null = null;
  const said: string[] = [];
  /** The candidate's own tests the backend holds: its id for each, and why it refused the rest. */
  const sentTests = new Map<string, string>();
  const refusedTests = new Map<string, string>();

  const post = (path: string, body: unknown, more: { accept?: string; signal?: AbortSignal } = {}) =>
    fetchImpl(`${api}/${turn.turn_id}/${path}`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-turn-token": turn.token, ...(more.accept ? { accept: more.accept } : {}) },
      body: json(body),
      signal: more.signal,
    });
  const restart = async (lang: Language) => {
    turn = await start(lang);
    openedAt = Date.now();
    done = null;
    sentTests.clear();
    refusedTests.clear();
    for (const text of said) await post("narration", { t_ms: 0, text, source: "typed" });
  };
  /** Send the tests the candidate added since the last run, so the run includes them. */
  const sendTests = async (tests: TestCase[]) => {
    for (const t of tests) {
      if (!t.mine || sentTests.has(t.id) || refusedTests.has(t.id)) continue;
      const r = await post("tests", { args: JSON.parse(t.input), expected: JSON.parse(t.expected), has_expected: true });
      const answer = (await r.json().catch(() => ({}))) as { id?: string; detail?: unknown };
      if (r.ok && answer.id) sentTests.set(t.id, answer.id);
      else if (r.status === 422) refusedTests.set(t.id, typeof answer.detail === "string" ? answer.detail : "This test can't be used.");
    }
  };

  const question = questionOf(turn.problem);
  const visibleTotal = question.tests.filter((t) => t.visible).length;
  const runnable = turn.problem.languages.filter((l) => l.runnable).map((l) => l.id as Language);

  const judge: Judge = {
    async run(req, onEvent, signal) {
      let r: Response;
      const run = () => post("run", { language: req.language, source: req.code }, { accept: "application/x-ndjson", signal });
      try {
        if (done) await restart(req.language);
        await sendTests(req.tests);
        r = await run();
        if (r.status === 404) {
          await restart(req.language);
          await sendTests(req.tests);
          r = await run();
        }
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
      const shown = new Set<string>();
      const mine = new Map([...sentTests].map(([screen, backend]) => [backend, screen]));
      const show = (row: Record<string, unknown>, why?: string) => {
        const id = String(row.id);
        shown.add(id);
        const status = statusOf(String(row.status));
        // Their own tests are theirs to read; the count is of the problem's.
        if (status === "pass" && row.tier !== "student") passed++;
        onEvent({
          type: "test",
          result: {
            id: mine.get(id) ?? id,
            status: why ? "error" : status,
            actual: row.got === null || row.got === undefined ? undefined : json(row.got),
            ms: typeof row.time_ms === "number" ? row.time_ms : undefined,
            message: errorText(row.error) ?? why ?? (row.status === "timeout" ? "This took too long and was stopped." : undefined),
          },
        });
      };
      onEvent({ type: "started", total: visibleTotal });
      for (const t of req.tests) {
        const why = refusedTests.get(t.id);
        if (why) onEvent({ type: "test", result: { id: t.id, status: "error", message: why } });
      }
      for await (const raw of lines(r)) {
        const m = raw as { type: string; [k: string]: unknown };
        if (m.type === "test") {
          show(m);
        } else if (m.type === "result") {
          const result = m.result as { compiled?: boolean; compile_error?: unknown; crashed?: string | null; execution_unavailable?: boolean; message?: string; results?: { id: string; status: string; tier?: string; error?: unknown }[] };
          if (result.compiled === false || result.compile_error) {
            onEvent({ type: "compile_error", message: errorText(result.compile_error) ?? "The code did not compile." });
          } else if (result.execution_unavailable) {
            onEvent({ type: "unavailable", reason: result.message ?? "Your code is kept, and is read instead when you submit." });
          } else {
            // Tests that never reported: the code failed before any ran, or the program stopped part-way. Say why on each.
            for (const row of result.results ?? []) {
              if (!shown.has(row.id)) show(row, result.crashed ?? undefined);
            }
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
    get turnId() {
      return turn.turn_id;
    },
    request: {
      origin: "standalone",
      question,
      language,
      timeBudgetSec: (turn.problem.expected_minutes ?? 15) * 60,
    },
    judge,
    runnable,
    async say(text) {
      const line = text.trim().slice(0, MAX_SAY_CHARS);
      if (!line) return false;
      try {
        const r = await post("narration", { t_ms: Math.max(0, Date.now() - openedAt), text: line, source: "typed" });
        if (r.ok) said.push(line);
        return r.ok;
      } catch {
        return false;
      }
    },
    async submit(lang, code) {
      // The same code again is the same answer; changed code is a new attempt, and is scored as one.
      if (done && done.language === lang && done.code === code) return done.result;
      if (done) await restart(lang);
      let r = await post("submit", { language: lang, source: code });
      if (r.status === 404) {
        await restart(lang);
        r = await post("submit", { language: lang, source: code });
      }
      if (!r.ok) throw new Error(`The coding service refused the submit (${r.status}).`);
      const result = (await r.json()) as SubmitResult;
      if (result.status === "submitted") done = { language: lang, code, result };
      return result;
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
