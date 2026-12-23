/**
 * The plain editor's indenting (src/plainEditor.ts; 24 Dec audit, A82). Run: npm test.
 */
import assert from "node:assert/strict";

import { indent, outdent } from "../src/plainEditor.ts";

// No selection: four spaces at the caret.
assert.deepEqual(indent("ab", 1, 1), { value: "a    b", start: 5, end: 5 });

// A selection is never replaced: every line it touches is indented and the text stays.
const code = "def f():\nreturn 1\nprint(f())";
const sel = indent(code, 9, 28);
assert.equal(sel.value, "def f():\n    return 1\n    print(f())");
assert.equal(sel.value.slice(sel.start, sel.end), "return 1\n    print(f())");

// A selection ending at a line's start leaves that line alone.
assert.equal(indent("a\nb\nc", 0, 2).value, "    a\nb\nc");

// Shift+Tab removes up to four leading spaces, and only spaces.
assert.deepEqual(outdent("      x", 7, 7), { value: "  x", start: 3, end: 3 });
assert.equal(outdent("  a\n\tb\n    c", 0, 12).value, "a\n\tb\nc");
assert.deepEqual(outdent("x", 1, 1), { value: "x", start: 1, end: 1 });

// The caret never moves back past its line's start.
assert.deepEqual(outdent("    x", 2, 2), { value: "x", start: 0, end: 0 });

console.log("plainEditor: ok");
