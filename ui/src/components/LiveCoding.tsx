/**
 * M07's screen. One component, two layouts:
 *
 *   page      — the question and interviewer on the left, the workspace on the
 *               right. What the standalone app and the shell's /code route show.
 *   embedded  — the workspace alone, under a compact question card, for hosts
 *               that already have an interviewer on screen. The mock interview
 *               (M06) uses this when its interviewer decides to ask the
 *               candidate to code live: it builds a `CodingRequest`, mounts this
 *               (see `LiveCodingDrawer`), and listens to `onEvent`.
 *
 * The editor is never locked while tests run — candidates think while they run.
 */
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode, type Ref } from "react";

import { createMockAssistant } from "../assist";
import { bufferKey, createAutosaver, loadBuffer, saveLine, type KV, type SaveWhere } from "../autosave";
import { APP_THEME_ID, EDITOR_THEMES, loadEditorThemeId, saveEditorThemeId } from "../editorThemes";
import { createMockJudge, workerExec } from "../runner";
import {
  LANGUAGES,
  type CodingEvent,
  type Assistant,
  type Judge,
  type Language,
  type LiveCodingHandle,
  type CodingRequest,
  type TestCase,
  type TestResult,
} from "../types";
import { Icon } from "../ui/Icon";
import { AssistantPanel } from "./AssistantPanel";
import { EditorPane } from "./EditorPane";
import { InterviewerPanel, ProblemPin, QuestionCard } from "./InterviewerPanel";
import { TestPanel, type Phase, type RunSummary } from "./TestPanel";

export interface LiveCodingProps {
  request: CodingRequest;
  layout?: "page" | "embedded";
  judge?: Judge;
  /** The assistant of an AI-assisted round. Ignored unless `request.mode` is `ai_assisted`. */
  assistant?: Assistant;
  /** Replaces the left-hand panel in the page layout. */
  interviewer?: ReactNode;
  onEvent?: (e: CodingEvent) => void;
  storage?: KV;
  handleRef?: Ref<LiveCodingHandle>;
  /** Embedded in a screen that already shows the question (the interview's "Current question" card). */
  hideQuestion?: boolean;
  /**
   * Hand the submission to the host, which decides what it means (the interview sends it to the
   * panel as the answer). Without it, Submit only marks the buffer as submitted.
   */
  onSubmit?: (submission: { language: Language; code: string }) => void;
  submitLabel?: string;
  /** Disable Submit while the host cannot take an answer (the panel is still speaking). */
  submitDisabled?: boolean;
  /**
   * The problem the panel set, kept on screen for the whole round. In an interview the "current question" moves on to
   * follow-ups, but a candidate still needs the problem in front of them, as on a shared document.
   */
  pinnedProblem?: string;
  /** Changes when the host moves to its next question, so "Sent" goes back to the submit label. */
  resetKey?: string;
  /**
   * Lets the candidate answer the interviewer by typing (a `RemoteRound`'s `say`). Shown in the page layout's
   * interviewer card; without it there is no box, as in a mock round that has no backend to hear it.
   */
  onSay?: (text: string) => Promise<boolean>;
}

const BUFFER_EVENT_DEBOUNCE_MS = 1500;

function browserStorage(): KV {
  try {
    // Wrapped, not returned as is: Storage answers any property name with a stored item, so `where` or
    // `retry` on the bare object could be a student's string.
    const ls = window.localStorage;
    return { getItem: (k) => ls.getItem(k), setItem: (k, v) => ls.setItem(k, v) };
  } catch {
    // Blocked storage: an in-memory stand-in keeps the editor working for this visit, and says so (A83).
    const m = new Map<string, string>();
    return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => void m.set(k, v), where: () => "tab" };
  }
}

export function LiveCoding({
  request,
  layout = "page",
  judge,
  assistant,
  interviewer,
  onEvent,
  storage,
  handleRef,
  hideQuestion = false,
  onSubmit,
  submitLabel = "Submit",
  submitDisabled = false,
  resetKey,
  pinnedProblem,
  onSay,
}: LiveCodingProps) {
  const q = request.question;
  // A question spoken in an interview carries no tests yet: the editor then has no Run and no test panel,
  // rather than a Run button that can only ever say nothing.
  const hasTests = q.tests.length > 0;
  // Assistance is a mode of the round, not a setting of the screen: unless the round says `ai_assisted`
  // there is no assistant, no panel and nothing about it in the events.
  const assisted = request.mode === "ai_assisted";
  const kv = useMemo(() => storage ?? browserStorage(), [storage]);
  const theJudge = useMemo(() => judge ?? createMockJudge(workerExec()), [judge]);
  const theAssistant = useMemo(() => (assisted ? (assistant ?? createMockAssistant()) : null), [assisted, assistant]);

  const [language, setLanguage] = useState<Language>(request.language ?? "python");
  const [code, setCode] = useState(() => loadBuffer(kv, q.id, request.language ?? "python") ?? q.starters[request.language ?? "python"]);
  const [saved, setSaved] = useState<"idle" | "saved" | "failed">("idle");
  const [where, setWhere] = useState<SaveWhere | null>(null);
  const [copied, setCopied] = useState(false);
  const [phase, setPhase] = useState<Phase>("idle");
  const [results, setResults] = useState<Record<string, TestResult>>({});
  const [summary, setSummary] = useState<RunSummary | null>(null);
  const [unavailable, setUnavailable] = useState<string | null>(null);
  const [compileMessage, setCompileMessage] = useState<string | null>(null);
  const [mine, setMine] = useState<TestCase[]>([]);
  const [submitted, setSubmitted] = useState(false);
  const [themeId, setThemeId] = useState(() => loadEditorThemeId(kv));
  const chooseTheme = (id: string) => {
    setThemeId(id);
    saveEditorThemeId(kv, id);
  };

  useEffect(() => setSubmitted(false), [resetKey]);

  const codeRef = useRef(code);
  const languageRef = useRef(language);
  codeRef.current = code;
  languageRef.current = language;
  const emit = useRef(onEvent);
  emit.current = onEvent;
  const abortRef = useRef<AbortController | null>(null);
  /** The code the test results on screen are about. */
  const ranRef = useRef<string | null>(null);

  const saver = useMemo(
    () => createAutosaver(kv, bufferKey(q.id, language), { onSaved: (ok) => setSaved(ok ? "saved" : "failed") }),
    [kv, q.id, language],
  );
  useEffect(() => () => saver.stop(), [saver]);

  // Where this draft is kept, from the host's store when it knows (24 Dec audit, A83).
  const draftKey = bufferKey(q.id, language);
  useEffect(() => {
    const read = () => setWhere(kv.where ? kv.where(draftKey) : null);
    read();
    return kv.subscribe?.(read);
  }, [kv, draftKey, saved]);
  const onlyHere = saved === "failed" || (saved !== "idle" && where === "tab");
  // Closing the tab with the only copy in it asks first.
  useEffect(() => {
    if (!onlyHere) return undefined;
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = "";
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [onlyHere]);
  const copyCode = () => {
    void navigator.clipboard?.writeText(codeRef.current).then(() => setCopied(true), () => setCopied(false));
  };
  const retrySave = () => {
    setCopied(false);
    saver.update(codeRef.current);
    saver.flush();
    kv.retry?.();
  };

  // Hosts can ask for the live buffer at any moment (the interviewer references it in its questions).
  useEffect(() => {
    if (!handleRef) return undefined;
    const handle: LiveCodingHandle = { getBuffer: () => ({ language: languageRef.current, code: codeRef.current }) };
    if (typeof handleRef === "function") {
      handleRef(handle);
      return () => {
        handleRef(null);
      };
    }
    handleRef.current = handle;
    return () => {
      handleRef.current = null;
    };
  }, [handleRef]);

  // Never lose code on a tab switch or close.
  useEffect(() => {
    const onHide = () => {
      if (document.visibilityState === "hidden") saver.flush();
    };
    document.addEventListener("visibilitychange", onHide);
    window.addEventListener("pagehide", saver.flush);
    return () => {
      document.removeEventListener("visibilitychange", onHide);
      window.removeEventListener("pagehide", saver.flush);
    };
  }, [saver]);

  useEffect(() => {
    emit.current?.({ kind: "opened", questionId: q.id, language: languageRef.current });
    // once per question
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q.id]);

  // A debounced copy of the buffer for the host, so a typing candidate never floods it.
  useEffect(() => {
    const t = setTimeout(() => emit.current?.({ kind: "buffer", language, code, at: Date.now() }), BUFFER_EVENT_DEBOUNCE_MS);
    return () => clearTimeout(t);
  }, [code, language]);

  const onCode = useCallback(
    (next: string) => {
      setCode(next);
      setSubmitted(false);
      saver.update(next);
    },
    [saver],
  );

  const changeLanguage = (next: Language) => {
    saver.flush();
    setLanguage(next);
    setCode(loadBuffer(kv, q.id, next) ?? q.starters[next]);
    clearResults();
    emit.current?.({ kind: "language", language: next });
  };

  const allTests = useMemo(() => [...q.tests, ...mine], [q.tests, mine]);
  const shownTests = useMemo(() => allTests.filter((t) => t.visible), [allTests]);
  const hiddenCount = allTests.filter((t) => !t.visible).length;

  const clearResults = () => {
    setResults({});
    setSummary(null);
    setUnavailable(null);
    setCompileMessage(null);
    setPhase("idle");
  };

  const run = async () => {
    saver.flush();
    ranRef.current = codeRef.current;
    abortRef.current?.abort();
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    setPhase("running");
    setResults({});
    setSummary(null);
    setUnavailable(null);
    setCompileMessage(null);
    await theJudge.run(
      { code: codeRef.current, language, entry: q.entry, tests: allTests },
      (e) => {
        if (ctrl.signal.aborted) return;
        if (e.type === "test") setResults((r) => ({ ...r, [e.result.id]: e.result }));
        if (e.type === "finished") {
          setSummary({ passed: e.passed, total: e.total, hiddenPassed: e.hiddenPassed, hiddenTotal: e.hiddenTotal });
          setPhase("done");
          emit.current?.({ kind: "run", passed: e.passed, total: e.total, at: Date.now() });
        }
        if (e.type === "compile_error") {
          setCompileMessage(e.message);
          setPhase("compile_error");
          emit.current?.({ kind: "compile_error", message: e.message, at: Date.now() });
        }
        if (e.type === "unavailable") {
          setUnavailable(e.reason);
          setPhase("unavailable");
          emit.current?.({ kind: "run_unavailable", reason: e.reason, at: Date.now() });
        }
      },
      ctrl.signal,
    );
  };

  const addTest = (input: string, expected: string): string | null => {
    try {
      if (!Array.isArray(JSON.parse(input))) return "Arguments must be a JSON list, like [[1, 2], 3].";
    } catch {
      return "Arguments are not valid JSON.";
    }
    try {
      JSON.parse(expected);
    } catch {
      return "The expected result is not valid JSON.";
    }
    setMine((m) => [...m, { id: `m${m.length + 1}`, name: `Your test ${m.length + 1}`, input, expected, visible: true, mine: true }]);
    return null;
  };

  /** Put what the assistant proposed into the editor, and say what the buffer is now. */
  const applyAssist = (proposed: string, how: "replace" | "append"): string => {
    const next = how === "replace" ? proposed : codeRef.current.replace(/\s+$/, "") + "\n\n" + proposed;
    onCode(next);
    return next;
  };

  const submit = () => {
    saver.flush();
    // Results of an older version of the code are not about what is being sent: "Wrong answer" stayed on screen
    // beside a solved submission (24 Dec trial check). A run of this same code keeps its results.
    if (ranRef.current !== null && ranRef.current !== codeRef.current) {
      abortRef.current?.abort();
      clearResults();
    }
    setSubmitted(true);
    emit.current?.({ kind: "submit", language, code: codeRef.current, at: Date.now() });
    onSubmit?.({ language, code: codeRef.current });
  };

  const workspace = (
    <div className="flex min-w-0 flex-col gap-4">
      <section
        aria-label="Editor"
        className={`panel flex min-h-[340px] flex-col overflow-hidden ${hasTests ? "h-[46vh]" : "h-[62vh] max-h-[640px]"}`}
      >
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-2.5">
          <div className="flex items-center gap-3">
            <label className="flex items-center gap-2 text-xs font-medium text-ink-soft">
              <Icon name="code" size={15} />
              <span className="sr-only">Language</span>
              <select
                value={language}
                onChange={(e) => changeLanguage(e.target.value as Language)}
                className="h-8 rounded-lg border border-line bg-surface px-2.5 text-[13px] font-medium text-ink outline-none focus:border-brand"
              >
                {LANGUAGES.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex items-center gap-2 text-xs font-medium text-ink-soft">
              <span className="sr-only">Editor theme</span>
              <select
                value={themeId}
                onChange={(e) => chooseTheme(e.target.value)}
                title="Editor theme"
                className="h-8 rounded-lg border border-line bg-surface px-2.5 text-[13px] font-medium text-ink outline-none focus:border-brand"
              >
                <option value={APP_THEME_ID}>Match the app</option>
                <optgroup label="Dark">
                  {EDITOR_THEMES.filter((t) => t.dark).map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.label}
                    </option>
                  ))}
                </optgroup>
                <optgroup label="Light">
                  {EDITOR_THEMES.filter((t) => !t.dark).map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.label}
                    </option>
                  ))}
                </optgroup>
              </select>
            </label>
            {onlyHere ? (
              <span role="alert" className="flex flex-wrap items-center gap-2 text-xs text-ink">
                {saveLine(saved, where, !!kv.retry)}
                <button type="button" onClick={copyCode} className="rounded-full border border-line px-2.5 py-0.5 font-medium text-ink hover:bg-surface-sunken">
                  {copied ? "Copied" : "Copy code"}
                </button>
                <button type="button" onClick={retrySave} className="rounded-full border border-line px-2.5 py-0.5 font-medium text-ink hover:bg-surface-sunken">
                  Retry save
                </button>
              </span>
            ) : (
              <span className="hidden text-xs text-ink-faint sm:inline" aria-live="polite">
                {saveLine(saved, where, !!kv.retry)}
              </span>
            )}
          </div>
          <div className="flex items-center gap-2">
            {hasTests && (
              <button
                type="button"
                onClick={run}
                disabled={phase === "running"}
                className="inline-flex h-9 items-center gap-2 rounded-lg bg-brand px-4 text-sm font-semibold text-on-brand shadow-glow hover:bg-brand-hover disabled:opacity-60"
              >
                <Icon name="play" size={14} />
                {phase === "running" ? "Running…" : "Run tests"}
              </button>
            )}
            <button
              type="button"
              onClick={submit}
              disabled={submitDisabled}
              className={
                hasTests
                  ? "inline-flex h-9 items-center gap-2 rounded-lg border border-line bg-surface px-4 text-sm font-semibold text-ink hover:bg-surface-sunken disabled:opacity-50"
                  : "inline-flex h-9 items-center gap-2 rounded-lg bg-brand px-4 text-sm font-semibold text-on-brand shadow-glow hover:bg-brand-hover disabled:opacity-50"
              }
            >
              <Icon name={submitted ? "check" : "send"} size={14} />
              {submitted ? "Sent" : submitLabel}
            </button>
          </div>
        </header>
        <div className="min-h-0 flex-1">
          <EditorPane path={`${q.id}.${language}`} language={language} value={code} onChange={onCode} themeId={themeId} />
        </div>
      </section>

      {theAssistant && (
        <AssistantPanel
          assistant={theAssistant}
          request={request}
          language={language}
          getCode={() => codeRef.current}
          apply={applyAssist}
          emit={(e) => emit.current?.(e)}
        />
      )}

      {hasTests && (
        <TestPanel
          tests={shownTests}
          results={results}
          phase={phase}
          summary={summary}
          hiddenCount={hiddenCount}
          unavailableReason={unavailable}
          compileMessage={compileMessage}
          onAddTest={addTest}
        />
      )}
    </div>
  );

  if (layout === "embedded") {
    return (
      <div className="flex flex-col gap-4">
        {!hideQuestion && <QuestionCard request={request} />}
        {pinnedProblem && <ProblemPin text={pinnedProblem} />}
        {workspace}
      </div>
    );
  }
  return (
    <div className="grid items-start gap-5 lg:grid-cols-[minmax(300px,360px)_1fr]">
      {interviewer ?? <InterviewerPanel request={request} onSay={onSay} />}
      {workspace}
    </div>
  );
}
