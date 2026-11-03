/**
 * M07 — Live Coding · types.
 *
 * `CodingRequest` is the one object that opens a coding round, wherever it
 * comes from: the standalone page builds it from the question bank, and the
 * mock interview (M06) builds it when its interviewer decides to ask the
 * candidate to code live. Everything below hangs off that, so the screen is
 * the same in both places.
 */

export type Language = "python" | "javascript" | "java" | "cpp";

export const LANGUAGES: { id: Language; label: string; monaco: string }[] = [
  { id: "python", label: "Python", monaco: "python" },
  { id: "javascript", label: "JavaScript", monaco: "javascript" },
  { id: "java", label: "Java", monaco: "java" },
  { id: "cpp", label: "C++", monaco: "cpp" },
];

export interface TestCase {
  id: string;
  name: string;
  /** JSON array of arguments, e.g. `[[2,7,11,15],9]`. */
  input: string;
  /** JSON of the expected return value. */
  expected: string;
  /** Visible tests run first and are shown row by row; hidden ones only count. */
  visible: boolean;
  /** Written by the student, not the question author. */
  mine?: boolean;
}

export interface CodingQuestion {
  id: string;
  title: string;
  prompt: string;
  constraints: string[];
  examples: { input: string; output: string }[];
  /** Name of the function the tests call. */
  entry: string;
  starters: Record<Language, string>;
  tests: TestCase[];
}

/** What opens a coding round. */
export interface CodingRequest {
  question: CodingQuestion;
  language?: Language;
  /** Why the interviewer asked, in the interviewer's words; shown to the candidate. */
  reason?: string;
  /** A hint of how long to spend, shown as "about N minutes". Never a countdown. */
  timeBudgetSec?: number;
  origin: "standalone" | "interviewer";
  /**
   * `ai_assisted` is a round of its own, set per company or per round, because only some
   * companies interview that way. Reserved: nothing reads it yet, and the default is
   * `standard`, where the only help the candidate has is the editor with assistance off.
   */
  mode?: "standard" | "ai_assisted";
}

export type TestStatus = "pending" | "running" | "pass" | "fail" | "error" | "skipped";

export interface TestResult {
  id: string;
  status: TestStatus;
  actual?: string;
  ms?: number;
  message?: string;
}

/** What the judge streams back during one run. */
export type RunEvent =
  | { type: "started"; total: number }
  | { type: "test"; result: TestResult }
  | { type: "finished"; passed: number; total: number; hiddenPassed: number; hiddenTotal: number }
  /** The code did not compile / parse. Never scored, and the candidate gets a free retry (FR-7.12). */
  | { type: "compile_error"; message: string }
  | { type: "unavailable"; reason: string };

export interface RunRequest {
  code: string;
  language: Language;
  entry: string;
  tests: TestCase[];
}

export interface Judge {
  run(req: RunRequest, onEvent: (e: RunEvent) => void, signal?: AbortSignal): Promise<void>;
}

/**
 * What the screen reports upward. The mock interview feeds these to its
 * interviewer (so it can talk about what the candidate is doing) and, later,
 * M07's own backend turns them into the coding trace.
 */
export type CodingEvent =
  | { kind: "opened"; questionId: string; language: Language }
  | { kind: "language"; language: Language }
  | { kind: "buffer"; language: Language; code: string; at: number }
  | { kind: "run"; passed: number; total: number; at: number }
  | { kind: "run_unavailable"; reason: string; at: number }
  | { kind: "compile_error"; message: string; at: number }
  // AI-assisted rounds only: how the candidate works with the assistant. The host (the interviewer, and
  // later the evaluator) reads these; `flawed` is for the host and is never shown to the candidate.
  | { kind: "assist_prompt"; id: string; text: string; at: number }
  | { kind: "assist_reply"; id: string; promptId: string; hasCode: boolean; flawed: boolean; at: number }
  | { kind: "assist_accept"; replyId: string; how: "replace" | "append"; code: string; at: number }
  | { kind: "assist_dismiss"; replyId: string; at: number }
  | { kind: "submit"; language: Language; code: string; at: number };

/** One turn of the candidate's conversation with the assistant. */
export interface AssistMessage {
  role: "candidate" | "assistant";
  text: string;
  /** What the assistant proposed, if it proposed code. */
  code?: string;
  /** Which of the assistant's canned patterns produced it (the mock's; a real model has none). */
  recipe?: string;
}

export interface AssistRequest {
  prompt: string;
  code: string;
  language: Language;
  question: { title: string; prompt: string };
  history: AssistMessage[];
}

export interface AssistReply {
  text: string;
  code?: string;
  recipe?: string;
  /** The proposed code is wrong on purpose or by detection, so the host can tell whether the candidate caught it. */
  flawed: boolean;
}

export interface Assistant {
  ask(req: AssistRequest, signal?: AbortSignal): Promise<AssistReply>;
}

/** Imperative access for a host that needs the live buffer on demand (FR-7.16). */
export interface LiveCodingHandle {
  getBuffer(): { language: Language; code: string };
}
