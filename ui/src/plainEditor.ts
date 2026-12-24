/**
 * The plain editor's indenting (24 Dec audit, A82). The plain textarea is what a student gets when Monaco
 * cannot load. It used to take every Tab and replace the selection with four spaces, so a keyboard user
 * could not leave it and a selected block was lost. Now Tab moves focus unless "Tab indents" is on, and
 * indenting never deletes text: a selection indents (or outdents) every line it touches.
 */
export const INDENT = "    ";

export type Edit = { value: string; start: number; end: number };

function lineStart(value: string, at: number): number {
  return value.lastIndexOf("\n", at - 1) + 1;
}

/** The starts of every line the selection touches (a selection ending at a line's start leaves that line out). */
function lineStarts(value: string, start: number, end: number): number[] {
  const last = end > start && value[end - 1] === "\n" ? end - 1 : end;
  const starts = [lineStart(value, start)];
  for (let i = value.indexOf("\n", starts[0]); i !== -1 && i < last; i = value.indexOf("\n", i + 1)) {
    starts.push(i + 1);
  }
  return starts;
}

/** Tab: no selection inserts four spaces at the caret; a selection indents each line it touches. */
export function indent(value: string, start: number, end: number): Edit {
  if (start === end) {
    return { value: value.slice(0, start) + INDENT + value.slice(end), start: start + INDENT.length, end: start + INDENT.length };
  }
  const starts = lineStarts(value, start, end);
  let out = value;
  for (const at of [...starts].reverse()) out = out.slice(0, at) + INDENT + out.slice(at);
  return { value: out, start: start + INDENT.length, end: end + INDENT.length * starts.length };
}

/** Shift+Tab: removes up to four leading spaces from each line the caret or selection touches. */
export function outdent(value: string, start: number, end: number): Edit {
  const starts = lineStarts(value, start, end);
  let out = value;
  let newStart = start;
  let newEnd = end;
  for (const at of [...starts].reverse()) {
    let n = 0;
    while (n < INDENT.length && out[at + n] === " ") n++;
    if (!n) continue;
    out = out.slice(0, at) + out.slice(at + n);
    // A line removed before the caret moves it left, but never past the line's start.
    if (at < newStart) newStart = Math.max(at, newStart - n);
    if (at < newEnd) newEnd = Math.max(at, newEnd - n);
  }
  return { value: out, start: newStart, end: newEnd };
}
