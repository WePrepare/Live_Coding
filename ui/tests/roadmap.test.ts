import assert from "node:assert/strict";

import { TOPICS } from "../src/concepts.ts";
import { DETAIL } from "../src/stopDetail.ts";
import { SYLLABUS } from "../src/syllabus.ts";
import {
  DONE_TO_INTERVIEW,
  EMPTY_PROGRESS,
  INTERVIEW_TO_COVER,
  STOPS,
  conceptKey,
  countsOf,
  cycleConcept,
  hereOf,
  interviewOf,
  interviewScore,
  recordInterview,
  statesOf,
  stopById,
  waitingOn,
  type Progress,
  type Stop,
} from "../src/roadmap.ts";

/** Marks every concept of the given stops done, with a strong interview, as a student who finished them. */
function covered(ids: string[], extra: Progress = EMPTY_PROGRESS): Progress {
  const p: Progress = { concepts: { ...extra.concepts }, interview: { ...extra.interview } };
  for (const id of ids) {
    const s = stopById(id)!;
    s.groups.forEach((g, gi) => g.concepts.forEach((_, ci) => (p.concepts[conceptKey(id, gi, ci)] = 2)));
    p.interview[id] = 0.8;
  }
  return p;
}

/** Marks only the basic and core concepts done, leaving the advanced ones. */
function requiredOnly(id: string): Progress {
  const s = stopById(id)!;
  const p: Progress = { concepts: {}, interview: { [id]: 0.8 } };
  s.groups.forEach((g, gi) => g.concepts.forEach((c, ci) => c.level !== "advanced" && (p.concepts[conceptKey(id, gi, ci)] = 2)));
  return p;
}

// The map is sound: ids unique, every prerequisite exists, nothing waits in a cycle.
{
  const ids = new Set(STOPS.map((s) => s.id));
  assert.equal(ids.size, STOPS.length);
  for (const s of STOPS) for (const a of s.after) assert.ok(ids.has(a), `${s.id} waits on unknown ${a}`);
  const done = new Set<string>();
  for (let i = 0; i < STOPS.length; i++) for (const s of STOPS) if (s.after.every((a) => done.has(a))) done.add(s.id);
  assert.equal(done.size, STOPS.length, "a cycle would leave a stop that can never open");
}

// Every topic is filled in: groups, concepts with unique names inside the topic, and a way to be covered.
{
  assert.equal(TOPICS.length, STOPS.length);
  for (const t of TOPICS) {
    assert.ok(t.groups.length > 0, `${t.id} has no groups`);
    const names = new Set<string>();
    for (const g of t.groups) {
      assert.ok(g.concepts.length > 0, `${t.id}/${g.name} is empty`);
      for (const c of g.concepts) {
        assert.ok(c.name.length > 0);
        assert.ok(!names.has(c.name), `${t.id}: "${c.name}" listed twice`);
        names.add(c.name);
      }
    }
    assert.ok(countsOf(t, EMPTY_PROGRESS).required > 0, `${t.id} needs at least one basic or core concept`);
  }
  const total = TOPICS.reduce((n, t) => n + countsOf(t, EMPTY_PROGRESS).total, 0);
  assert.ok(total > 500, `the map should hold the whole of DSA, got ${total} concepts`);
}

// A new student: the first stop is ready, everything else is locked.
{
  const st = statesOf(EMPTY_PROGRESS);
  assert.equal(st.arrays, "ready");
  assert.equal(st.strings, "locked");
  assert.equal(hereOf(st)?.id, "arrays");
}

// Covering a stop opens the next; a started stop is current and is where the student is.
{
  const p = covered(["arrays"]);
  p.concepts[conceptKey("strings", 0, 0)] = 1;
  const st = statesOf(p);
  assert.equal(st.arrays, "covered");
  assert.equal(st.strings, "current");
  assert.equal(hereOf(st)?.id, "strings");
}

// Covering needs the concepts AND a strong interview; advanced concepts are not required.
{
  const all: Progress = covered(["arrays"]);
  assert.equal(statesOf(all).arrays, "covered");
  assert.equal(statesOf(requiredOnly("arrays")).arrays, "covered", "advanced concepts never hold the next stop shut");
  const noInterview: Progress = { concepts: all.concepts, interview: {} };
  assert.equal(statesOf(noInterview).arrays, "current", "concepts alone are not enough");
  const weak: Progress = { concepts: all.concepts, interview: { arrays: INTERVIEW_TO_COVER - 0.1 } };
  assert.equal(statesOf(weak).arrays, "current", "a weak interview does not cover it");
  const partial: Progress = { concepts: { ...all.concepts }, interview: all.interview };
  const firstCore = stopById("arrays")!.groups[0].concepts.findIndex((c) => c.level !== "advanced");
  delete partial.concepts[conceptKey("arrays", 0, firstCore)];
  assert.equal(statesOf(partial).arrays, "current", "one required concept missing keeps it open");
}

// Routes branch off once Complexity is covered; inside a route each stop follows the one before.
{
  const before = ["arrays", "strings"];
  let st = statesOf(covered(before));
  assert.equal(st.stacks, "locked");
  assert.deepEqual(waitingOn(stopById("stacks")!, st), ["Complexity"]);
  st = statesOf(covered([...before, "time_complexity"]));
  assert.equal(st.stacks, "ready");
  assert.equal(st.sorting, "ready");
  assert.equal(st.queues, "locked", "a stop follows the one before it on its route");
}

// The interview opens after three concepts are done; a result before that is ignored; the best score is kept.
{
  assert.equal(interviewOf(stopById("arrays")!, EMPTY_PROGRESS).open, false);
  assert.deepEqual(recordInterview(EMPTY_PROGRESS, "arrays", 0.9), EMPTY_PROGRESS, "no interview before it is open");
  let p = EMPTY_PROGRESS;
  for (let i = 0; i < DONE_TO_INTERVIEW; i++) p = { ...p, concepts: { ...p.concepts, [conceptKey("arrays", 0, i)]: 2 } };
  assert.equal(interviewOf(stopById("arrays")!, p).open, true);
  p = recordInterview(p, "arrays", 0.4);
  assert.equal(interviewOf(stopById("arrays")!, p).weak, true);
  p = recordInterview(p, "arrays", 0.7);
  assert.equal(p.interview.arrays, 0.7);
  p = recordInterview(p, "arrays", 0.2);
  assert.equal(p.interview.arrays, 0.7, "a worse retry does not take the earlier result away");
}

// Concepts cycle to do, learning, done, and round again, without touching the input.
{
  const k = conceptKey("arrays", 0, 0);
  const a = cycleConcept(EMPTY_PROGRESS, k);
  assert.equal(a.concepts[k], 1);
  assert.equal(cycleConcept(a, k).concepts[k], 2);
  assert.equal(cycleConcept(cycleConcept(a, k), k).concepts[k], 0);
  assert.equal(EMPTY_PROGRESS.concepts[k], undefined);
}

// Everything covered: nowhere left to be.
{
  assert.equal(hereOf(statesOf(covered(STOPS.map((s: Stop) => s.id)))), undefined);
}

// Every stop has a full detail: five problems easy to hard, questions for the mini interview, only known stops.
{
  const order = { easy: 0, medium: 1, hard: 2 };
  const ids = new Set(STOPS.map((s) => s.id));
  for (const id of Object.keys(DETAIL)) assert.ok(ids.has(id), `detail for unknown stop ${id}`);
  for (const s of STOPS) {
    const d = DETAIL[s.id];
    assert.ok(d, `${s.id} has no detail`);
    assert.equal(d.practice.length, 5, `${s.id}: a practice set is five problems`);
    const lv = d.practice.map((q) => order[q.level]);
    assert.deepEqual(lv, [...lv].sort(), `${s.id}: practice runs easy to hard`);
    assert.equal(d.practice[0].level, "easy");
    assert.equal(d.practice[4].level, "hard");
    assert.ok(d.viva.length >= 3, `${s.id}: the mini interview needs questions`);
  }
}

// The two programmes differ where their syllabi do; the map must not claim a course a programme does not have.
{
  for (const prog of ["cse", "aie"] as const) for (const id of Object.keys(SYLLABUS[prog])) assert.ok(stopById(id), `${prog}: syllabus names unknown stop ${id}`);
  assert.equal(SYLLABUS.cse.stacks?.sem, 3, "CSE meets data structures in semester 3");
  assert.equal(SYLLABUS.aie.stacks?.sem, 2, "CSE AI meets them a semester earlier");
  assert.equal(DETAIL.minimum_spanning_tree.syllabus.aie, undefined, "not in the AI syllabus");
  assert.ok((DETAIL.minimum_spanning_tree.syllabus.cse ?? []).length > 0);
  assert.ok((DETAIL.tries.syllabus.aie ?? []).length > 0 && DETAIL.tries.syllabus.cse === undefined, "tries are taught in AI only");
}

// The mini interview's score comes from how each question ended.
{
  assert.equal(interviewScore({ correct: 3, partial: 2 }), 0.8);
  assert.equal(interviewScore({ correct: 1, incorrect: 1, vague: 1, unanswered: 1, unsupported: 1 }), 0.2);
  assert.equal(interviewScore({}), undefined, "nothing judged is not a fail");
  assert.equal(interviewScore({ not_judged: 4, not_reached: 2 }), undefined, "nor is an interview left early");
  assert.equal(interviewScore({ correct: 2, not_reached: 3 }), 1, "questions never judged do not count against it");

  // A strong score on a stop whose required concepts are done covers it and moves the student on.
  const done = covered(["arrays"]);
  delete done.interview.arrays;
  assert.equal(statesOf(done).arrays, "current");
  const passed = recordInterview(done, "arrays", interviewScore({ correct: 2, partial: 1, incorrect: 1 })!);
  assert.equal(statesOf(passed).arrays, "covered");
  assert.equal(hereOf(statesOf(passed))?.id, "strings");
  assert.equal(statesOf(recordInterview(done, "arrays", INTERVIEW_TO_COVER - 0.1)).arrays, "current");
}

console.log("roadmap ok");
