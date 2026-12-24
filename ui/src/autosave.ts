/**
 * Never lose code (FR-7.14).
 *
 * The buffer is written to storage at most every `intervalMs` while the
 * candidate types, and immediately on `flush()` (a run, a submit, the tab
 * hiding). Timers are injected so the behaviour is testable without waiting.
 */

export interface KV {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  /**
   * Where a key's latest text is kept, when the host knows (24 Dec audit, A83): "account" once the
   * student's account has it, "device" in this browser's storage, "tab" in memory only.
   */
  where?(key: string): SaveWhere;
  /** Called whenever `where` may have changed. Returns the unsubscribe. */
  subscribe?(listener: () => void): () => void;
  /** Send again what the account has not confirmed. */
  retry?(): void;
}

export type SaveWhere = "account" | "device" | "tab";

/** What the screen says about a draft: never "Saved" before the text is kept somewhere that outlives the tab. */
export function saveLine(saved: "idle" | "saved" | "failed", where: SaveWhere | null, hasAccount: boolean): string {
  if (saved === "failed" || where === "tab") return "Only in this tab: copy your code before you leave";
  if (saved === "idle") return "Saves as you type";
  if (where === "account") return "Saved to your account";
  return hasAccount ? "Saved on this device · your account catches up" : "Saved in this browser";
}

export const bufferKey = (questionId: string, language: string) => `m07:buffer:${questionId}:${language}`;

export function loadBuffer(kv: KV, questionId: string, language: string): string | null {
  try {
    return kv.getItem(bufferKey(questionId, language));
  } catch {
    // Private windows and full quotas throw; a lost draft must not break the editor.
    return null;
  }
}

export interface Autosaver {
  /** Record the latest text; it is written within `intervalMs`. */
  update(text: string): void;
  /** Write now if anything changed since the last write. */
  flush(): void;
  stop(): void;
}

export interface Timers {
  set(fn: () => void, ms: number): unknown;
  clear(handle: unknown): void;
}

const realTimers: Timers = {
  set: (fn, ms) => setTimeout(fn, ms),
  clear: (h) => clearTimeout(h as ReturnType<typeof setTimeout>),
};

export function createAutosaver(
  kv: KV,
  key: string,
  opts: { intervalMs?: number; timers?: Timers; onSaved?: (ok: boolean) => void } = {},
): Autosaver {
  const intervalMs = opts.intervalMs ?? 2000;
  const timers = opts.timers ?? realTimers;
  let pending: string | null = null;
  let handle: unknown = null;

  const write = () => {
    if (handle !== null) {
      timers.clear(handle);
      handle = null;
    }
    if (pending === null) return;
    const text = pending;
    pending = null;
    try {
      kv.setItem(key, text);
      opts.onSaved?.(true);
    } catch {
      // Keep the text so the next flush retries instead of dropping it.
      pending = text;
      opts.onSaved?.(false);
    }
  };

  return {
    update(text) {
      pending = text;
      if (handle === null) handle = timers.set(write, intervalMs);
    },
    flush: write,
    stop() {
      write();
    },
  };
}
