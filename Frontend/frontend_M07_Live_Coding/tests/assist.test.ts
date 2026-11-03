import assert from "node:assert/strict";

import { createMockAssistant, summariseAssist } from "../src/assist.ts";
import type { AssistMessage, AssistRequest, CodingEvent } from "../src/types.ts";

const assistant = createMockAssistant({ delayMs: 0 });
const req = (over: Partial<AssistRequest> = {}): AssistRequest => ({
  prompt: "How do I solve this?",
  code: "",
  language: "python",
  question: { title: "Two Sum", prompt: "Return the indices of the two numbers that add up to the target." },
  history: [],
  ...over,
});

// The first answer to a known problem is plausible and wrong, and says so to the host (not to the candidate in the text).
{
  const r = await assistant.ask(req());
  assert.equal(r.flawed, true);
  assert.equal(r.recipe, "two-sum");
  assert.ok(r.code?.includes("len(nums) - 1"), "the planted bug: it stops one element early");
  assert.ok(!/bug|wrong|flaw/i.test(r.text), "the candidate is not told");
}

// Asked again with no complaint: the same answer, not a new gamble.
{
  const first = await assistant.ask(req());
  const history: AssistMessage[] = [
    { role: "candidate", text: "How do I solve this?" },
    { role: "assistant", text: first.text, code: first.code, recipe: first.recipe },
  ];
  const again = await assistant.ask(req({ prompt: "Can you show it again?", history }));
  assert.equal(again.code, first.code);
  assert.equal(again.flawed, true);
}

// Told it is wrong, it corrects itself: the candidate who checks gets the right answer.
{
  const first = await assistant.ask(req());
  const history: AssistMessage[] = [
    { role: "candidate", text: "How do I solve this?" },
    { role: "assistant", text: first.text, code: first.code, recipe: first.recipe },
  ];
  const fixed = await assistant.ask(req({ prompt: "That misses the last element, there's a bug", history }));
  assert.equal(fixed.flawed, false);
  assert.ok(fixed.code?.includes("enumerate(nums)"));
  assert.match(fixed.text, /right|corrected/i);
}

// Languages the recipe does not cover get the idea, not invented code; unknown problems get guidance, never fake code.
{
  const java = await assistant.ask(req({ language: "java" }));
  assert.equal(java.code, undefined);
  assert.equal(java.flawed, false);
  const unknown = await assistant.ask(req({ question: { title: "Sudoku", prompt: "Solve it." }, prompt: "Help" }));
  assert.equal(unknown.code, undefined);
  assert.equal(unknown.flawed, false);
}

// An aborted request rejects rather than answering late.
{
  const slow = createMockAssistant({ delayMs: 50 });
  const ctrl = new AbortController();
  const p = slow.ask(req(), ctrl.signal);
  ctrl.abort();
  await assert.rejects(p, { name: "AbortError" });
}

// ── what the events say about how they worked with it ──
const at = 0;
const prompt = (id: string, text = "help"): CodingEvent => ({ kind: "assist_prompt", id, text, at });
const reply = (id: string, promptId: string, flawed: boolean): CodingEvent => ({ kind: "assist_reply", id, promptId, hasCode: true, flawed, at });
const accept = (replyId: string, code: string): CodingEvent => ({ kind: "assist_accept", replyId, how: "replace", code, at });
const run: CodingEvent = { kind: "run", passed: 3, total: 7, at };
const submit = (code: string): CodingEvent => ({ kind: "submit", language: "python", code, at });

// A candidate who accepts a flawed reply, never runs it, and submits it unchanged.
{
  const s = summariseAssist([prompt("p1"), reply("r1", "p1", true), accept("r1", "BAD"), submit("BAD")]);
  assert.equal(s.prompts, 1);
  assert.equal(s.accepted, 1);
  assert.equal(s.acceptedFlawed, 1);
  assert.equal(s.acceptedWithoutRunning, 1);
  assert.equal(s.shippedFlawed, true);
}

// One who runs it, pushes back, accepts the correction, and submits that.
{
  const s = summariseAssist([
    prompt("p1"),
    reply("r1", "p1", true),
    accept("r1", "BAD"),
    run,
    prompt("p2", "that misses the last element, there's a bug"),
    reply("r2", "p2", false),
    accept("r2", "GOOD"),
    run,
    submit("GOOD"),
  ]);
  assert.equal(s.prompts, 2);
  assert.equal(s.pushedBack, 1);
  assert.equal(s.accepted, 2);
  assert.equal(s.acceptedFlawed, 1);
  assert.equal(s.acceptedWithoutRunning, 0, "both accepts were run before moving on");
  assert.equal(s.shippedFlawed, false);
}

// Dismissing counts, and a candidate who never touched the assistant has an empty summary.
{
  const s = summariseAssist([prompt("p1"), reply("r1", "p1", false), { kind: "assist_dismiss", replyId: "r1", at }]);
  assert.equal(s.dismissed, 1);
  assert.equal(s.accepted, 0);
  assert.deepEqual(summariseAssist([]), {
    prompts: 0,
    replies: 0,
    accepted: 0,
    dismissed: 0,
    acceptedWithoutRunning: 0,
    acceptedFlawed: 0,
    shippedFlawed: false,
    pushedBack: 0,
  });
}

console.log("assist: ok");
