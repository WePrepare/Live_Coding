import assert from "node:assert/strict";

import { createMockJudge, parseArgs, runTests, sameValue } from "../src/runner.ts";
import type { Exec } from "../src/runner.ts";
import type { RunEvent, RunRequest, TestCase } from "../src/types.ts";

const tests: TestCase[] = [
  { id: "h1", name: "hidden", input: "[2,3]", expected: "5", visible: false },
  { id: "v1", name: "one", input: "[1,1]", expected: "2", visible: true },
  { id: "v2", name: "two", input: "[2,2]", expected: "4", visible: true },
  { id: "h2", name: "hidden 2", input: "[5,5]", expected: "10", visible: false },
];
const req = (code: string): RunRequest => ({ code, language: "javascript", entry: "add", tests });
const adder: Exec = async (_c, _e, args) => (args as number[]).reduce((a, b) => a + b, 0);

async function collect(exec: Exec, r: RunRequest): Promise<RunEvent[]> {
  const out: RunEvent[] = [];
  await runTests(exec, r, (e) => out.push(e));
  return out;
}

// Visible tests are streamed first, in order; hidden ones come after and are counted.
{
  const ev = await collect(adder, req(""));
  assert.deepEqual(ev[0], { type: "started", total: 4 });
  const ids = ev.filter((e) => e.type === "test").map((e) => (e as { result: { id: string } }).result.id);
  assert.deepEqual(ids, ["v1", "v2", "h1", "h2"]);
  assert.deepEqual(ev.at(-1), { type: "finished", passed: 4, total: 4, hiddenPassed: 2, hiddenTotal: 2 });
}

// A wrong answer is a fail with the actual value; a throw is an error, and neither stops the run.
{
  const exec: Exec = async (_c, _e, args) => {
    const [a] = args as number[];
    if (a === 2) throw new Error("boom");
    return 0;
  };
  const ev = await collect(exec, req(""));
  const byId = Object.fromEntries(
    ev.filter((e) => e.type === "test").map((e) => [(e as any).result.id, (e as any).result]),
  );
  assert.equal(byId.v1.status, "fail");
  assert.equal(byId.v1.actual, "0");
  assert.equal(byId.v2.status, "error");
  assert.equal(byId.v2.message, "boom");
  assert.equal(ev.at(-1)!.type, "finished");
}

// A bad test input is reported, not thrown.
{
  const bad: TestCase[] = [{ id: "x", name: "bad", input: "not json", expected: "1", visible: true }];
  const ev = await collect(adder, { ...req(""), tests: bad });
  assert.equal((ev[1] as any).result.status, "error");
}

// An aborted run stops emitting and never reports a finish.
{
  const ctrl = new AbortController();
  const out: RunEvent[] = [];
  await runTests(
    async () => {
      ctrl.abort();
      return 0;
    },
    req(""),
    (e) => out.push(e),
    { signal: ctrl.signal },
  );
  assert.equal(out.filter((e) => e.type === "test").length, 1);
  assert.equal(out.some((e) => e.type === "finished"), false);
}

// The mock judge runs JavaScript, and says "unavailable" — rather than failing — for other languages.
{
  const judge = createMockJudge(adder, { pauseMs: 0 });
  const js: RunEvent[] = [];
  await judge.run(req(""), (e) => js.push(e));
  assert.equal(js.at(-1)!.type, "finished");

  const py: RunEvent[] = [];
  await judge.run({ ...req(""), language: "python" }, (e) => py.push(e));
  assert.equal(py.length, 1);
  assert.equal(py[0]!.type, "unavailable");
}

// A timeout ends the run: the rest are skipped, not each waited out for the full limit (an infinite loop
// used to cost seven timeouts, about 17 s), and the hidden tests are not run at all.
{
  let calls = 0;
  const hang: Exec = async () => {
    calls += 1;
    throw Object.assign(new Error("Timed out after 2 s"), { name: "TimeoutError" });
  };
  const ev = await collect(hang, req(""));
  assert.equal(calls, 1, "only the first test is attempted");
  const results = ev.filter((e) => e.type === "test").map((e) => (e as any).result);
  assert.deepEqual(results.map((r) => r.status), ["error", "skipped"]);
  assert.equal(results[1].id, "v2");
  const fin = ev.at(-1) as any;
  assert.equal(fin.type, "finished");
  assert.equal(fin.passed, 0);
  assert.equal(fin.hiddenPassed, 0);
}

// A compile error is reported once, scores nothing, and has no "finished": it is a free retry.
{
  let calls = 0;
  const broken: Exec = async () => {
    calls += 1;
    throw Object.assign(new Error("Unexpected end of input"), { name: "CompileError" });
  };
  const ev = await collect(broken, req(""));
  assert.equal(calls, 1);
  assert.deepEqual(ev, [
    { type: "started", total: 4 },
    { type: "compile_error", message: "Unexpected end of input" },
  ]);
}

assert.equal(sameValue([0, 1], "[0,1]"), true);
assert.equal(sameValue([1, 0], "[0,1]"), false);
assert.equal(sameValue(1, "oops"), false);
assert.deepEqual(parseArgs("[[1,2],3]"), [[1, 2], 3]);
assert.equal(parseArgs("{}"), null);

console.log("runner: ok");
