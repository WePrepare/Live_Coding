import assert from "node:assert/strict";

import { MAX_SAY_CHARS, openRemoteRound } from "../src/remote.ts";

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

console.log("remote tests passed");
