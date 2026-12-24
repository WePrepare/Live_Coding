import assert from "node:assert/strict";

import { bufferKey, createAutosaver, loadBuffer, saveLine } from "../src/autosave.ts";
import type { Timers } from "../src/autosave.ts";

function fakeTimers() {
  const queue: { id: number; fn: () => void; ms: number }[] = [];
  let next = 1;
  const timers: Timers = {
    set(fn, ms) {
      const id = next++;
      queue.push({ id, fn, ms });
      return id;
    },
    clear(h) {
      const i = queue.findIndex((q) => q.id === h);
      if (i >= 0) queue.splice(i, 1);
    },
  };
  return { timers, queue, fire: () => queue.splice(0).forEach((q) => q.fn()) };
}

function store() {
  const m = new Map<string, string>();
  return { m, kv: { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v) } };
}

// Typing schedules one write, not one per keystroke, and the last text wins.
{
  const { m, kv } = store();
  const t = fakeTimers();
  const a = createAutosaver(kv, "k", { intervalMs: 2000, timers: t.timers });
  a.update("a");
  a.update("ab");
  a.update("abc");
  assert.equal(t.queue.length, 1, "one timer however many keystrokes");
  assert.equal(t.queue[0]!.ms, 2000);
  assert.equal(m.get("k"), undefined, "nothing written before the interval");
  t.fire();
  assert.equal(m.get("k"), "abc");
}

// flush writes immediately and cancels the pending timer.
{
  const { m, kv } = store();
  const t = fakeTimers();
  const a = createAutosaver(kv, "k", { timers: t.timers });
  a.update("draft");
  a.flush();
  assert.equal(m.get("k"), "draft");
  assert.equal(t.queue.length, 0);
  a.flush(); // nothing changed: no second write, no error
}

// A throwing store never throws into the editor, and the text is retried.
{
  let fail = true;
  const writes: string[] = [];
  const kv = {
    getItem: () => null,
    setItem: (_k: string, v: string) => {
      if (fail) throw new Error("quota");
      writes.push(v);
    },
  };
  const t = fakeTimers();
  const a = createAutosaver(kv, "k", { timers: t.timers });
  a.update("keep me");
  t.fire();
  assert.deepEqual(writes, []);
  fail = false;
  a.flush();
  assert.deepEqual(writes, ["keep me"]);
}

// loadBuffer returns what was saved, keyed per question and language, and null on a throwing store.
{
  const { kv } = store();
  kv.setItem(bufferKey("q1", "python"), "print(1)");
  assert.equal(loadBuffer(kv, "q1", "python"), "print(1)");
  assert.equal(loadBuffer(kv, "q1", "java"), null);
  assert.equal(
    loadBuffer({ getItem: () => { throw new Error("blocked"); }, setItem: () => {} }, "q1", "python"),
    null,
  );
}

// 24 Dec audit, A83: the label never says "Saved" before the text outlives the tab.
assert.equal(saveLine("idle", null, false), "Saves as you type");
assert.equal(saveLine("saved", null, false), "Saved in this browser");
assert.equal(saveLine("saved", "account", true), "Saved to your account");
assert.match(saveLine("saved", "device", true), /^Saved on this device/);
assert.match(saveLine("saved", "tab", true), /^Only in this tab/);
assert.match(saveLine("failed", null, false), /^Only in this tab/);

console.log("autosave: ok");
