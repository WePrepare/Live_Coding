/**
 * M07 — Live Coding · public surface.
 *
 * Anything not exported here is private to this module. `LiveCoding` and
 * `LiveCodingDrawer` are exported because two hosts render the same screen:
 * the shell's /code route and the mock interview (M06), when its interviewer
 * decides to question the candidate on code live. Two copies of the screen
 * that decides what a candidate sees while coding is how "the hidden tests stay
 * hidden" stops being true in whichever copy fell behind.
 */

export { LiveCoding } from "./components/LiveCoding";
export type { LiveCodingProps } from "./components/LiveCoding";
export { LiveCodingDrawer } from "./components/LiveCodingDrawer";
export { Roadmap } from "./components/Roadmap";
export type { RoadmapProps } from "./components/Roadmap";
export { STOPS, ROUTES, PROGRAMMES, EMPTY_PROGRESS, statesOf, hereOf, cycleConcept, recordInterview } from "./roadmap";
export type { ConceptState, ProgrammeId, Progress, Stop, StopState } from "./roadmap";
export { listProblems, openRemoteRound } from "./remote";
export type { ProblemSummary, RemoteRound, SubmitResult } from "./remote";
export { createMockJudge, runTests, workerExec } from "./runner";
export { createMockAssistant, summariseAssist } from "./assist";
export type { AssistSummary } from "./assist";
export type { Exec } from "./runner";
export { LANGUAGES } from "./types";
// The draft key, so a host that keeps drafts can say where one is (24 Dec audit, A83).
export { bufferKey } from "./autosave";
export type { SaveWhere } from "./autosave";
export { EDITOR_THEMES } from "./editorThemes";
export type { EditorTheme } from "./editorThemes";
export type {
  AssistMessage,
  AssistReply,
  AssistRequest,
  Assistant,
  CodingEvent,
  CodingQuestion,
  CodingRequest,
  Judge,
  Language,
  LiveCodingHandle,
  RunEvent,
  RunRequest,
  TestCase,
  TestResult,
} from "./types";
