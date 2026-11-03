"""The interviewer's live probes (FR-7.16): questions that reference the student's own buffer.

Rule-based and offline: every probe is a template filled from the live code (line numbers and
the text on that line), test outcomes and the trace. Probes are rare on purpose: each kind
fires a bounded number of times per round, and the mid-solve "stuck" check runs only in mock
mode (open decision 3).
"""
from __future__ import annotations

import re
import uuid

from . import complexity
from .languages import LANGUAGES
from .session import Session

LIMITS = {"paste": 2, "timeout": 1, "approach_change": 1, "complexity": 1, "no_attempt": 1,
          "cleared": 1, "language_mismatch": 2, "not_executed": 1, "unavailable": 1, "stuck": 1,
          "compile_error": 1, "own_test_failed": 1}


def _line(source: str, n: int | None) -> str:
    if not n:
        return ""
    lines = source.splitlines()
    return lines[n - 1].strip()[:80] if 0 < n <= len(lines) else ""


def _ref(source: str, n: int | None) -> str:
    text = _line(source, n)
    return f"line {n}" + (f" (`{text}`)" if text else "") if n else "your code"


def _mmss(ms: int) -> str:
    s = ms // 1000
    return f"{s // 60}:{s % 60:02d}"


def make(session: Session, kind: str, text: str, line: int | None = None, actions: list[dict] | None = None) -> dict | None:
    if session.fired.get(kind, 0) >= LIMITS.get(kind, 1):
        return None
    session.fired[kind] = session.fired.get(kind, 0) + 1
    p = {"id": uuid.uuid4().hex[:10], "kind": kind, "text": text, "line": line, "actions": actions or [],
         "t_ms": session.now_ms()}
    session.probes.append(p)
    return p


# --------------------------------------------------------------------------- triggers

def after_run(session: Session, problem, run: dict, source: str, static) -> list[dict]:
    out = []
    if not run["compiled"]:
        ce = run["compile_error"] or {}
        where = f" on line {ce['line']}" if ce.get("line") else ""
        out.append(make(session, "compile_error",
                        f"Compile error{where}. No penalty for that: fix it and run again."))
    elif any(r["status"] == "timeout" for r in run["results"] if r.get("tier") == "visible"):
        loop_line = _loop_line(source, session.language)
        out.append(make(session, "timeout",
                        f"That run didn't finish in time. What makes the loop on {_ref(source, loop_line)} stop?", loop_line))
    if run["compiled"] and _only_comment(source, problem, session.language):
        out.append(make(session, "no_attempt",
                        "There's only the starter code so far. Want to talk me through your approach out loud first?",
                        actions=[{"id": "talk", "label": "Talk it through"}]))
    changes = run.get("approach_changes") or []
    if changes and session.fired.get("approach_change", 0) == 0 and run["compiled"]:
        out.append(make(session, "approach_change",
                        f"I noticed you switched approach at {_mmss(changes[-1])}. What made you change?"))
    for r in run["results"]:
        if r.get("tier") == "student" and r["status"] == "fail":
            out.append(make(session, "own_test_failed",
                            "Your own test caught something. Nice: that's exactly why to write one. What's it telling you?"))
            break
    return [p for p in out if p]


def after_paste(session: Session, source: str, line: int, size: int) -> dict | None:
    # EC-7.7: not an accusation, a probe
    target = line
    lines = source.splitlines()
    for n in range(line, min(len(lines), line + 8) + 1):     # first non-trivial line of the paste
        if len(lines[n - 1].strip()) > 12:
            target = n
            break
    return make(session, "paste", f"Walk me through {_ref(source, target)}: what is it doing?", target)


def after_clear(session: Session) -> dict | None:
    return make(session, "cleared", "Looks like you cleared the editor. Want a hint, or shall we move on?",
                actions=[{"id": "hint", "label": "Give me a hint"}, {"id": "move_on", "label": "Move on"}])


def language_mismatch(session: Session, source: str) -> dict | None:
    detected = detect_language(source)
    if not detected or detected == session.language:
        return None
    a, b = LANGUAGES[detected].label, LANGUAGES[session.language].label
    return make(session, "language_mismatch", f"This looks like {a}, but the editor is set to {b}. Switch to {a}?",
                actions=[{"id": "switch_language", "label": f"Switch to {a}", "language": detected}])


def not_executed(session: Session) -> dict | None:
    label = LANGUAGES[session.language].label
    return make(session, "not_executed", f"I can't run {label} here, so I'll read your code instead and score it that way.")


def unavailable(session: Session) -> dict | None:
    return make(session, "unavailable", "I can't run code right now, so I'll read yours instead. Keep going.")


def complexity_disagreement(session: Session, stated: str, measured: str, ratio: float, source: str,
                            hot_line: int | None) -> dict | None:
    if complexity.agreement(stated, measured) != "student_optimistic":
        return None
    return make(session, "complexity",
                f"You said {stated}, but this ran about {ratio:.1f}x slower when I doubled the input. "
                f"Want to look at {_ref(source, hot_line)} again?", hot_line)


def stuck(session: Session, source: str, last_line: int | None) -> dict | None:
    if session.mode != "mock":
        return None
    return make(session, "stuck", f"You've been on {_ref(source, last_line)} for a while. What are you weighing up?", last_line)


# --------------------------------------------------------------------------- helpers

def _loop_line(source: str, lang: str) -> int | None:
    pat = r"^\s*(while|for)\b" if lang == "python" else r"\b(while|for)\s*\("
    for i, line in enumerate(source.splitlines(), 1):
        if re.search(pat, line):
            if "while" in line:
                return i
    for i, line in enumerate(source.splitlines(), 1):
        if re.search(pat, line):
            return i
    return None


def _only_comment(source: str, problem, lang: str) -> bool:
    from .judge import is_no_attempt
    return is_no_attempt(source, problem, lang)


_SIGNS = {
    "python": [r"^\s*def \w+\s*\(.*\)\s*:", r"^\s*(elif|import|from \w+ import)\b", r":\s*$", r"\bself\b", r"\bNone\b|\bTrue\b|\bFalse\b"],
    "java": [r"\bpublic\s+(static\s+)?[\w<>\[\]]+\s+\w+\s*\(", r"\bnew\s+(int|String|Hash\w*|Array\w*)\b", r"\bString\b",
             r"System\.out", r"\bimport java\."],
    "cpp": [r"#include\s*<", r"\bvector\s*<", r"\bstd::", r"using namespace std", r"\bauto\b.*=", r"\w+::\w+"],
    "javascript": [r"\bfunction\s+\w+\s*\([^)]*\)\s*\{", r"\b(const|let)\s+\w+\s*=", r"=>", r"===|!==", r"console\.log"],
    "go": [r"^\s*func\s+\w+\(", r"^\s*package\s+\w+", r":=", r"\[\]int\b"],
    "rust": [r"^\s*(pub\s+)?fn\s+\w+\(", r"\blet\s+mut\b", r"Vec<", r"->\s*\w+"],
}


def detect_language(source: str) -> str | None:
    """EC-7.5: a confident guess at the language actually written, or None."""
    scores = {lang: sum(1 for p in pats if re.search(p, source, re.M)) for lang, pats in _SIGNS.items()}
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    (top, s1), (_, s2) = ranked[0], ranked[1]
    if s1 >= 2 and s1 >= 2 * max(s2, 0.5):
        return top
    return None
