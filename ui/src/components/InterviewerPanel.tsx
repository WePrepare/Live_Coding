/**
 * The left-hand panel: the question, and the interviewer, always on screen.
 * Spec §2: if the editor goes full-screen, candidates forget they are being
 * interviewed and stop talking — which destroys the narration signal.
 *
 * `QuestionCard` is also what the embedded layout shows on its own, because in
 * the mock interview the interviewer is M06's own panel, not this one.
 */
import type { CodingRequest } from "../types";
import { Icon } from "../ui/Icon";
import { statementParagraphs } from "../statement";
import { SayBox } from "./SayBox";

/** The problem statement, with its `code` drawn as code and its paragraphs kept. */
function Statement({ text }: { text: string }) {
  return (
    <div className="mt-3 space-y-3 text-[15px] leading-relaxed text-ink-soft">
      {statementParagraphs(text).map((pieces, i) => (
        <p key={i}>
          {pieces.map((piece, j) =>
            piece.code ? (
              <code key={j} className="rounded bg-surface-sunken px-1 py-0.5 font-mono text-[13px] text-ink">
                {piece.text}
              </code>
            ) : (
              <span key={j}>{piece.text}</span>
            ),
          )}
        </p>
      ))}
    </div>
  );
}

export function QuestionCard({ request }: { request: CodingRequest }) {
  const q = request.question;
  const mins = request.timeBudgetSec ? Math.round(request.timeBudgetSec / 60) : null;
  return (
    <section aria-label="Question" className="panel p-5">
      <p className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-faint">
        <span className="inline-block h-1.5 w-1.5 rounded-full bg-brand" />
        Coding question
        {mins && <span className="font-medium normal-case tracking-normal">· about {mins} minutes</span>}
      </p>
      <h2 className="mt-2 text-[22px] font-semibold leading-tight tracking-tight text-ink">{q.title}</h2>
      <Statement text={q.prompt} />

      <div className="mt-4 space-y-2">
        {q.examples.map((ex, i) => (
          <div key={i} className="rounded-xl bg-surface-sunken px-4 py-3">
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-ink-faint">Example {i + 1}</p>
            <p className="mt-1 font-mono text-[12.5px] text-ink">{ex.input}</p>
            <p className="font-mono text-[12.5px] text-ink-soft">→ {ex.output}</p>
          </div>
        ))}
      </div>

      <ul className="mt-4 space-y-1.5">
        {q.constraints.map((c) => (
          <li key={c} className="flex gap-2 text-[13px] text-ink-soft">
            <span className="mt-[7px] h-1 w-1 shrink-0 rounded-full bg-ink-faint" />
            {c}
          </li>
        ))}
      </ul>
    </section>
  );
}

export function InterviewerCard({ reason, onSay }: { reason?: string; onSay?: (text: string) => Promise<boolean> }) {
  return (
    <section aria-label="Your interviewer" className="panel p-5">
      <div className="flex items-center gap-3">
        <span className="grid h-10 w-10 place-items-center rounded-full bg-brand-soft text-brand">
          <Icon name="mic" size={18} />
        </span>
        <div>
          <p className="text-sm font-semibold text-ink">Priya</p>
          <p className="text-xs text-ink-faint">Technical interviewer{onSay ? " · reads what you type below" : ""}</p>
        </div>
      </div>
      <p className="mt-4 rounded-xl border border-brand-line bg-brand-soft px-4 py-3 text-[14px] leading-relaxed text-ink">
        {reason ?? "Talk me through your approach before you write it. I'm more interested in how you think than in a perfect first try."}
      </p>
      {onSay && <SayBox onSay={onSay} />}
    </section>
  );
}

export function InterviewerPanel({ request, onSay }: { request: CodingRequest; onSay?: (text: string) => Promise<boolean> }) {
  return (
    <div className="flex flex-col gap-4">
      <QuestionCard request={request} />
      <InterviewerCard reason={request.reason} onSay={onSay} />
    </div>
  );
}

/**
 * The problem as the panel set it, kept in view while the candidate codes and while follow-ups arrive.
 * Open by default and collapsible, so it never costs the editor its room unless the candidate chooses.
 */
export function ProblemPin({ text }: { text: string }) {
  return (
    <details open className="panel group overflow-hidden" aria-label="The problem">
      <summary className="flex cursor-pointer list-none items-center justify-between gap-3 px-5 py-3 text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-faint">
        <span className="flex items-center gap-2">
          <span className="inline-block h-1.5 w-1.5 rounded-full bg-brand" /> The problem
        </span>
        <Icon name="chevron" size={14} className="transition-transform group-open:rotate-90" />
      </summary>
      <p className="whitespace-pre-wrap border-t border-line px-5 py-4 text-[15px] leading-relaxed text-ink">{text}</p>
    </details>
  );
}
