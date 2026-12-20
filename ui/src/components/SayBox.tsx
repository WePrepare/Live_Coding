/**
 * Talk to the interviewer by typing. The interviewer asks the candidate to talk through the approach; a
 * candidate without a microphone, or in a library, would otherwise have no way to answer, and "How you worked"
 * is scored on what was said. Each line is sent as it is written and listed beneath, so the candidate can see
 * it landed.
 */
import { useRef, useState } from "react";

import { Icon } from "../ui/Icon";

const MAX_CHARS = 2000;

export function SayBox({ onSay }: { onSay: (text: string) => Promise<boolean> }) {
  const [text, setText] = useState("");
  const [said, setSaid] = useState<string[]>([]);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(false);
  const box = useRef<HTMLTextAreaElement>(null);

  const send = async () => {
    const line = text.trim();
    if (!line || busy) return;
    setBusy(true);
    setFailed(false);
    const ok = await onSay(line);
    setBusy(false);
    if (ok) {
      setSaid((s) => [...s, line].slice(-5));
      setText("");
      box.current?.focus();
    } else {
      // Kept in the box: nothing the candidate wrote is lost.
      setFailed(true);
    }
  };

  return (
    <div className="mt-4">
      {said.length > 0 && (
        <ul aria-label="What you told Priya" className="mb-3 space-y-1.5">
          {said.map((s, i) => (
            <li key={i} className="rounded-xl bg-surface-sunken px-3 py-2 text-[13px] leading-relaxed text-ink-soft">
              <span className="font-semibold text-ink">You: </span>
              {s}
            </li>
          ))}
        </ul>
      )}
      <label className="block text-xs font-medium text-ink-soft" htmlFor="say-box">
        Prefer to type? Tell Priya what you are thinking.
      </label>
      <textarea
        id="say-box"
        ref={box}
        value={text}
        maxLength={MAX_CHARS}
        rows={3}
        placeholder="I would start with a hash map from value to index, because…"
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            void send();
          }
        }}
        className="mt-1.5 w-full resize-y rounded-xl border border-line bg-surface px-3 py-2 text-[14px] text-ink outline-none focus:border-brand"
      />
      <div className="mt-2 flex items-center justify-between gap-3">
        <p role="status" className="text-xs text-ink-faint">
          {failed ? "That did not reach Priya. Your words are still here: try again." : "Enter sends. Shift+Enter starts a new line."}
        </p>
        <button
          type="button"
          onClick={() => void send()}
          disabled={busy || !text.trim()}
          className="inline-flex h-8 items-center gap-2 rounded-lg border border-line bg-surface px-3 text-[13px] font-semibold text-ink hover:bg-surface-sunken disabled:opacity-50"
        >
          <Icon name="send" size={13} />
          {busy ? "Sending…" : "Tell Priya"}
        </button>
      </div>
    </div>
  );
}
