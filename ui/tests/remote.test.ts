import assert from "node:assert/strict";

import { MAX_SAY_CHARS, openRemoteRound } from "../src/remote.ts";
import type { RunEvent, TestCase } from "../src/types.ts";

const turn = {
  turn_id: "t1",
  token: "tok",
  language: "python",
  executed: true,
  problem: {
    id: "two-sum",
    title: "Two Sum",
    function_name: "two_sum",
    statement: "s",
    constraints_text: "c",
    signature: {},
    examples: [],
    hidden_count: 0,
    languages: [{ id: "python", runnable: true }],
  },
};

type Call = { url: string; init?: RequestInit };

function backend(narration: () => Response | Promise<Response>) {
  const calls: Call[] = [];
  const fetchImpl = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    calls.push({ url, init });
    if (url.endsWith("/turns")) return new Response(JSON.stringify(turn), { status: 201 });
    if (url.endsWith("/narration")) return narration();
    throw new Error(`unexpected ${url}`);
  }) as typeof fetch;
  return { calls, fetchImpl };
}

// A typed line goes to the turn's narration endpoint, as typed, with the token and a time since the round opened.
{
  const { calls, fetchImpl } = backend(() => new Response("{}", { status: 200 }));
  const round = await openRemoteRound("", "two-sum", "python", fetchImpl);
  assert.equal(await round.say("  I would start with a hash map.  "), true);
  const sent = calls.find((c) => c.url.endsWith("/v1/coding/t1/narration"))!;
  assert.equal(sent.init?.method, "POST");
  assert.equal((sent.init?.headers as Record<string, string>)["x-turn-token"], "tok");
  const body = JSON.parse(String(sent.init?.body));
  assert.equal(body.source, "typed");
  assert.equal(body.text, "I would start with a hash map.");
  assert.ok(Number.isInteger(body.t_ms) && body.t_ms >= 0);
}

// An empty line is never sent.
{
  const { calls, fetchImpl } = backend(() => new Response("{}", { status: 200 }));
  const round = await openRemoteRound("", "two-sum", "python", fetchImpl);
  assert.equal(await round.say("   "), false);
  assert.equal(calls.filter((c) => c.url.endsWith("/narration")).length, 0);
}

// A line is cut at what the backend accepts, never refused for length.
{
  const { calls, fetchImpl } = backend(() => new Response("{}", { status: 200 }));
  const round = await openRemoteRound("", "two-sum", "python", fetchImpl);
  assert.equal(await round.say("x".repeat(MAX_SAY_CHARS + 500)), true);
  const body = JSON.parse(String(calls.find((c) => c.url.endsWith("/narration"))!.init?.body));
  assert.equal(body.text.length, MAX_SAY_CHARS);
}

// A refusal or a network failure says so (false) and never throws, so the box can keep the words.
{
  const refused = backend(() => new Response("no", { status: 409 }));
  assert.equal(await (await openRemoteRound("", "two-sum", "python", refused.fetchImpl)).say("hello"), false);
  const down = backend(() => Promise.reject(new TypeError("network")));
  assert.equal(await (await openRemoteRound("", "two-sum", "python", down.fetchImpl)).say("hello"), false);
}

// ── faults found while writing the M07 facts (2026-12-25) ──

const visible = [1, 2, 3].map((n) => ({ id: `v${n}`, args: [[n], 1], expected: [0], note: `case ${n}` }));

/** A backend that keeps rounds as the real one does: scored once, then closed; unknown after a restart. */
function rounds(run: (tests: { id: string }[]) => unknown[]) {
  const held = new Map<string, { tests: { id: string }[]; said: string[]; report?: unknown }>();
  const calls: string[] = [];
  let made = 0;
  let scored = 0;
  const reply = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
  const fetchImpl = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const [, id, what] = /\/v1\/coding\/([^/]+)(?:\/(.+))?$/.exec(String(input))!;
    calls.push(what ?? id);
    const body = JSON.parse(String(init?.body));
    if (id === "turns") {
      made++;
      held.set(`t${made}`, { tests: [], said: [] });
      return reply({ ...turn, turn_id: `t${made}`, problem: { ...turn.problem, examples: visible } }, 201);
    }
    const s = held.get(id);
    if (!s) return reply({ detail: "gone" }, 404);
    if (what === "narration") s.said.push(body.text);
    if (what === "tests") {
      if (body.args.length !== 2) return reply({ detail: "This problem takes 2 input(s) (nums, target); you gave 1." }, 422);
      s.tests.push({ id: `u${s.tests.length + 1}` });
      return reply(s.tests.at(-1));
    }
    if (what === "submit") {
      s.report ??= { total: ++scored };
      return reply({ status: "submitted", report: s.report });
    }
    if (what === "run") {
      if (s.report) return reply({ detail: "submitted" }, 409);
      return new Response(run(s.tests).map((m) => JSON.stringify(m)).join("\n"), { status: 200 });
    }
    return reply({});
  }) as typeof fetch;
  return { held, calls, fetchImpl };
}

async function runOnce(round: Awaited<ReturnType<typeof openRemoteRound>>, code = "x", tests = round.request.question.tests) {
  const events: RunEvent[] = [];
  await round.judge.run({ code, language: "python", entry: "two_sum", tests }, (e) => events.push(e));
  const rows = events.flatMap((e) => (e.type === "test" ? [e.result] : []));
  return { events, rows, last: events.at(-1)! };
}

// A test that raised says what was raised and where, in words.
{
  const b = rounds(() => [
    { type: "test", id: "v1", tier: "visible", status: "error", error: { type: "IndexError", message: "list index out of range", line: 4 } },
    { type: "result", result: { compiled: true, results: [] } },
  ]);
  const { rows } = await runOnce(await openRemoteRound("", "two-sum", "python", b.fetchImpl));
  assert.equal(rows[0].message, "IndexError: list index out of range (line 4)");
}

// Code that fails before any test runs, or stops part-way, gives its reason on the tests that never reported.
{
  const error = { type: "NameError", message: "name 'nus' is not defined", line: 1 };
  const load = rounds(() => [{ type: "result", result: { compiled: true, load_error: error, results: visible.map((v) => ({ id: v.id, tier: "visible", status: "error", error })) } }]);
  const a = await runOnce(await openRemoteRound("", "two-sum", "python", load.fetchImpl));
  assert.deepEqual(a.rows.map((r) => r.message), Array(3).fill("NameError: name 'nus' is not defined (line 1)"));
  assert.deepEqual(a.last, { type: "finished", passed: 0, total: 3, hiddenPassed: 0, hiddenTotal: 0 });

  const crash = rounds(() => [
    { type: "test", id: "v1", tier: "visible", status: "pass", got: [0] },
    { type: "result", result: { compiled: true, crashed: "Your program stopped: segmentation fault.", results: visible.map((v, i) => ({ id: v.id, tier: "visible", status: i ? "not_run" : "pass" })) } },
  ]);
  const c = await runOnce(await openRemoteRound("", "two-sum", "python", crash.fetchImpl));
  assert.deepEqual(c.rows.map((r) => [r.id, r.status, r.message]), [
    ["v1", "pass", undefined],
    ["v2", "error", "Your program stopped: segmentation fault."],
    ["v3", "error", "Your program stopped: segmentation fault."],
  ]);
}

// Code that can't be run here is said to be read, not shown as "0 of 3 passed".
{
  const b = rounds(() => [{ type: "result", result: { compiled: true, execution_unavailable: true, message: "Can't run right now. I'll read your code instead.", results: [] } }]);
  const { last } = await runOnce(await openRemoteRound("", "two-sum", "python", b.fetchImpl));
  assert.deepEqual(last, { type: "unavailable", reason: "Can't run right now. I'll read your code instead." });
}

// The candidate's own tests go to the backend once, come back under their own row, and don't change the count.
{
  const b = rounds((tests) => [
    ...visible.map((v) => ({ type: "test", id: v.id, tier: "visible", status: "pass" })),
    ...tests.map((t) => ({ type: "test", id: t.id, tier: "student", status: "pass" })),
    { type: "result", result: { compiled: true, results: [] } },
  ]);
  const round = await openRemoteRound("", "two-sum", "python", b.fetchImpl);
  const own = (id: string, input: string): TestCase => ({ id, name: id, input, expected: "[0, 1]", visible: true, mine: true });
  const tests = [...round.request.question.tests, own("m1", "[[1], 2]"), own("m2", "[1]")];
  for (let i = 0; i < 2; i++) {
    const { rows, last } = await runOnce(round, "x", tests);
    assert.equal(rows.find((r) => r.id === "m1")?.status, "pass");
    assert.match(rows.find((r) => r.id === "m2")!.message!, /takes 2 input/);
    assert.equal((last as { passed: number }).passed, 3);
  }
  assert.equal(b.calls.filter((c) => c === "tests").length, 2, "each test is sent once, not on every run");
}

// Changed code after a submit is a new attempt with a new score; the same code again is the same answer.
{
  const b = rounds(() => [{ type: "result", result: { compiled: true, results: [] } }]);
  const round = await openRemoteRound("", "two-sum", "python", b.fetchImpl);
  await round.say("a hash map");
  assert.deepEqual((await round.submit("python", "first")).report, { total: 1 });
  assert.deepEqual((await round.submit("python", "first")).report, { total: 1 });
  assert.deepEqual((await round.submit("python", "better")).report, { total: 2 });
  assert.equal(round.turnId, "t2");
  assert.deepEqual(b.held.get("t2")!.said, ["a hash map"], "what they said still counts");
  assert.equal((await runOnce(round, "third")).last.type, "finished", "a run after a submit works too");
}

// The backend restarted: the round is gone, and the candidate's next run or submit carries on in a new one.
{
  const b = rounds(() => [{ type: "result", result: { compiled: true, results: [] } }]);
  const round = await openRemoteRound("", "two-sum", "python", b.fetchImpl);
  b.held.clear();
  assert.equal((await runOnce(round)).last.type, "finished");
  b.held.clear();
  assert.equal((await round.submit("python", "x")).status, "submitted");
}

console.log("remote tests passed");
