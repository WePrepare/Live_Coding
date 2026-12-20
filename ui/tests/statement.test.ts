import assert from "node:assert/strict";

import { inlinePieces, statementParagraphs } from "../src/statement.ts";

// The sentence from the 20 Dec live run: backticks become code, not literal characters.
assert.deepEqual(inlinePieces("Given an array of integers `nums` and an integer `target`, return the indices."), [
  { code: false, text: "Given an array of integers " },
  { code: true, text: "nums" },
  { code: false, text: " and an integer " },
  { code: true, text: "target" },
  { code: false, text: ", return the indices." },
]);

// No backticks: one plain piece.
assert.deepEqual(inlinePieces("Return the sum."), [{ code: false, text: "Return the sum." }]);

// An unmatched backtick stays as written, and nothing after it is swallowed into a code span.
assert.deepEqual(inlinePieces("Use `x and then stop"), [{ code: false, text: "Use `x and then stop" }]);
assert.deepEqual(inlinePieces("`a` and `b"), [
  { code: true, text: "a" },
  { code: false, text: " and `b" },
]);

// An empty pair of backticks draws nothing.
assert.deepEqual(inlinePieces("a``b"), [{ code: false, text: "ab" }]);

// Blank lines split paragraphs; empty ones are dropped.
assert.equal(statementParagraphs("First.\n\n\nSecond with `code`.\n\n").length, 2);
assert.deepEqual(statementParagraphs(""), []);

console.log("statement tests passed");
