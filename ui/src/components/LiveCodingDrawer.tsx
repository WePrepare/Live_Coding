/**
 * How the mock interview opens a coding round mid-conversation.
 *
 * M06's interviewer decides to question the candidate on code, emits a
 * `CodingRequest` (the question, why it is asking, a time hint), and renders
 * this beside the conversation. The candidate keeps seeing and hearing the
 * interviewer; closing the drawer returns to the conversation with the buffer
 * kept, and `onEvent` is how the interviewer learns what happened.
 */
import { useEffect, type Ref } from "react";

import type { CodingEvent, CodingRequest, Judge, LiveCodingHandle } from "../types";
import { Icon } from "../ui/Icon";
import { LiveCoding } from "./LiveCoding";

export function LiveCodingDrawer({
  open,
  request,
  onClose,
  onEvent,
  judge,
  handleRef,
}: {
  open: boolean;
  request: CodingRequest | null;
  onClose: () => void;
  onEvent?: (e: CodingEvent) => void;
  judge?: Judge;
  handleRef?: Ref<LiveCodingHandle>;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open || !request) return null;
  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-ink/30" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <aside
        role="dialog"
        aria-label="Live coding"
        className="flex h-full w-[min(940px,96vw)] flex-col border-l border-line bg-canvas shadow-raised"
      >
        <header className="flex items-start justify-between gap-4 border-b border-line bg-surface px-6 py-4">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-faint">Your interviewer asked</p>
            <p className="mt-1 max-w-[60ch] text-[15px] text-ink">
              {request.reason ?? "Let's see how you'd write this. Talk me through it as you go."}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Back to the conversation"
            className="inline-flex h-9 items-center gap-2 rounded-lg border border-line px-3 text-sm font-medium text-ink-soft hover:bg-surface-sunken"
          >
            <Icon name="x" size={14} /> Back to the conversation
          </button>
        </header>
        <div className="min-h-0 flex-1 overflow-y-auto p-6">
          <LiveCoding request={request} layout="embedded" onEvent={onEvent} judge={judge} handleRef={handleRef} />
        </div>
      </aside>
    </div>
  );
}
