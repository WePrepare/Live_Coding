/**
 * A problem statement is written in a little Markdown: paragraphs split by a blank line and `inline code`.
 * Shown raw, the candidate reads literal backticks ("integers `nums` and an integer `target`"). This splits it
 * into what to draw. It is not a Markdown renderer: anything else is left as the author wrote it, and an
 * unmatched backtick stays a backtick.
 */
export interface Piece {
  code: boolean;
  text: string;
}

/** One paragraph's pieces: plain text and code spans, in order. Empty spans are dropped. */
export function inlinePieces(paragraph: string): Piece[] {
  const out: Piece[] = [];
  const parts = paragraph.split("`");
  // An odd number of backticks leaves the last one unmatched: it is text, not the start of a code span.
  const matched = parts.length % 2 === 1 ? parts.length : parts.length - 1;
  parts.forEach((part, i) => {
    if (i < matched && i % 2 === 1) {
      if (part) out.push({ code: true, text: part });
      return;
    }
    const text = i === 0 || i < matched ? part : "`" + part;
    if (!text) return;
    const last = out[out.length - 1];
    if (last && !last.code) last.text += text;
    else out.push({ code: false, text });
  });
  return out;
}

/** The statement as paragraphs of pieces. */
export function statementParagraphs(statement: string): Piece[][] {
  return statement
    .split(/\n\s*\n/)
    .map((p) => p.trim())
    .filter(Boolean)
    .map(inlinePieces);
}
