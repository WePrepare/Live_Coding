/**
 * The assistant of an AI-assisted round. Rendered only when the round's mode is
 * `ai_assisted` (LiveCoding decides), so a standard round has no trace of it.
 *
 * The candidate is told plainly what this is: the round allows it, and the
 * interviewer can see how it is used. What it proposes goes in only when they
 * press a button, and every press is an event the host can read.
 */
import { useRef, useState } from "react";

import type { AssistMessage, Assistant, CodingEvent, CodingRequest, Language } from "../types";
import { Icon } from "../ui/Icon";

interface Turn {
  id: string;
  role: "candidate" | "assistant";
  text: string;
  code?: string;
  recipe?: string;
  replyId?: string;
  outcome?: "replaced" | "added" | "dismissed";
}

const uid = () => (typeof crypto !== "undefined" && "randomUUID" in crypto ? crypto.randomUUID() : Math.random().toString(36).slice(2));

export function AssistantPanel({
  assistant,
  request,
  language,
  getCode,
  apply,
  emit,
}: {
  assistant: Assistant;
  request: CodingRequest;
  language: Language;
  getCode: () => string;
  /** Put proposed code in the editor; returns what the buffer is afterwards. */
  apply: (code: string, how: "replace" | "append") => string;
  emit: (e: CodingEvent) => void;
}) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const abort = useRef<AbortController | null>(null);

  const ask = async () => {
    const text = draft.trim();
    if (!text || busy) return;
    const promptId = uid();
    const history: AssistMessage[] = turns.map((t) => ({ role: t.role, text: t.text, code: t.code, recipe: t.recipe }));
    setTurns((t) => [...t, { id: promptId, role: "candidate", text }]);
    setDraft("");
    setBusy(true);
    setFailed(false);
    emit({ kind: "assist_prompt", id: promptId, text, at: Date.now() });
    const ctrl = new AbortController();
    abort.current = ctrl;
    try {
      const r = await assistant.ask(
        { prompt: text, code: getCode(), language, question: { title: request.question.title, prompt: request.question.prompt }, history },
        ctrl.signal,
      );
      const replyId = uid();
      emit({ kind: "assist_reply", id: replyId, promptId, hasCode: Boolean(r.code), flawed: r.flawed, at: Date.now() });
      setTurns((t) => [...t, { id: replyId, role: "assistant", text: r.text, code: r.code, recipe: r.recipe, replyId }]);
    } catch (err) {
      if (!(err instanceof DOMException && err.name === "AbortError")) setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  const take = (turn: Turn, how: "replace" | "append") => {
    if (!turn.code || !turn.replyId) return;
    const code = apply(turn.code, how);
    emit({ kind: "assist_accept", replyId: turn.replyId, how, code, at: Date.now() });
    setTurns((all) => all.map((t) => (t.id === turn.id ? { ...t, outcome: how === "replace" ? "replaced" : "added" } : t)));
  };
  const dismiss = (turn: Turn) => {
    if (!turn.replyId) return;
    emit({ kind: "assist_dismiss", replyId: turn.replyId, at: Date.now() });
    setTurns((all) => all.map((t) => (t.id === turn.id ? { ...t, outcome: "dismissed" } : t)));
  };

  return (
    <section aria-label="AI assistant" className="panel overflow-hidden">
      <header className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-5 py-3">
        <h2 className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-faint">
          <span className="inline-block h-1.5 w-1.5 rounded-full bg-brand" /> AI assistant
        </h2>
        <p className="text-xs text-ink-soft">This round allows it, and your interviewer can see how you use it.</p>
      </header>

      <div className="max-h-[260px] min-h-[96px] space-y-3 overflow-y-auto px-5 py-4" aria-live="polite">
        {turns.length === 0 && (
          <p className="text-sm text-ink-faint">Ask for an approach, a hint, or code. You decide what goes into your solution.</p>
        )}
        {turns.map((t) => (
          <div key={t.id} className={t.role === "candidate" ? "flex justify-end" : ""}>
            <div
              className={`max-w-[92%] rounded-2xl px-4 py-2.5 text-[13.5px] leading-relaxed ${
                t.role === "candidate" ? "bg-brand-soft text-ink" : "border border-line bg-surface-sunken text-ink"
              }`}
            >
              <p className="whitespace-pre-wrap">{t.text}</p>
              {t.code && (
                <>
                  <pre className="mt-2 overflow-x-auto rounded-xl border border-line bg-surface p-3 font-mono text-xs leading-5 text-ink">
                    {t.code}
                  </pre>
                  {t.outcome ? (
                    <p className="mt-2 text-xs text-ink-faint">
                      {t.outcome === "replaced" ? "Replaced your code with this." : t.outcome === "added" ? "Added to your code." : "Dismissed."}
                    </p>
                  ) : (
                    <div className="mt-2 flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() => take(t, "replace")}
                        className="h-8 rounded-lg bg-brand px-3 text-xs font-semibold text-on-brand hover:bg-brand-hover"
                      >
                        Replace my code
                      </button>
                      <button
                        type="button"
                        onClick={() => take(t, "append")}
                        className="h-8 rounded-lg border border-line bg-surface px-3 text-xs font-semibold text-ink hover:bg-surface-sunken"
                      >
                        Add to my code
                      </button>
                      <button
                        type="button"
                        onClick={() => dismiss(t)}
                        className="h-8 rounded-lg px-3 text-xs font-medium text-ink-soft hover:bg-surface-sunken"
                      >
                        Dismiss
                      </button>
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        ))}
        {busy && <p className="text-sm text-ink-faint">Thinking…</p>}
        {failed && <p className="text-sm text-ink-soft">The assistant could not answer just now. Try again, or carry on without it.</p>}
      </div>

      <form
        className="flex items-end gap-2 border-t border-line px-4 py-3"
        onSubmit={(e) => {
          e.preventDefault();
          void ask();
        }}
      >
        <label className="sr-only" htmlFor="assist-input">
          Ask the assistant
        </label>
        <textarea
          id="assist-input"
          value={draft}
          rows={1}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              void ask();
            }
          }}
          placeholder="Ask the assistant…"
          className="min-h-9 flex-1 resize-none rounded-lg border border-line bg-surface px-3 py-2 text-sm text-ink outline-none placeholder:text-ink-faint focus:border-brand"
        />
        <button
          type="submit"
          disabled={busy || !draft.trim()}
          className="inline-flex h-9 items-center gap-2 rounded-lg bg-brand px-4 text-sm font-semibold text-on-brand hover:bg-brand-hover disabled:opacity-50"
        >
          <Icon name="send" size={14} /> Ask
        </button>
      </form>
    </section>
  );
}
