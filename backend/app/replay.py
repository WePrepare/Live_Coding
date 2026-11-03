"""The coding replay (FR-7.15, §2.4): the shape of the student's thinking, for the report.

Builds the CodingTrace (§5) plus a timeline of annotated moments with coaching lines, the
narration alignment, and thinned code snapshots for the scrubber.
"""
from __future__ import annotations

from . import complexity, narration, trace
from .languages import function_name
from .session import Session
from .trace import EditEvent


def _events(session: Session) -> list[EditEvent]:
    return [EditEvent(**e) for e in session.events]


def _mmss(ms: int) -> str:
    s = max(0, ms) // 1000
    return f"{s // 60}:{s % 60:02d}"


def _label(problem):
    def f(source: str, lang: str | None) -> str:
        return complexity.describe_approach(source, problem.function_name, lang or "python", problem.params)
    return f


def coding_trace(session: Session, problem) -> dict:
    ev = _events(session)
    end = max([e.t_ms for e in ev] + [s["t_ms"] for s in session.snapshots] + [session.now_ms() if not session.submitted else 0, 1])
    changes = trace.approach_changes(ev)
    return {
        "turn_id": session.id,
        "events": session.events,
        "runs": session.run_results,
        "phases": trace.phases(changes, end, session.snapshots, _label(problem)),
        "read_time_ms": trace.read_time_ms(ev),
        "first_run_at_ms": trace.first_run_ms(ev, session.run_results),
        "thrash_score": trace.thrash_score(ev),
        "approach_changes": len(changes),
        "approach_change_times": changes,
        "final_source": (session.autosave or {}).get("source") or session.code,
        "end_ms": end,
    }


def build(session: Session, problem) -> dict:
    ct = coding_trace(session, problem)
    ev = _events(session)
    edits = [e.t_ms for e in ev if e.kind in ("insert", "delete", "paste")]
    align = narration.align(session.utterances, edits, session.snapshots, problem.function_name, problem.params)
    silent = trace.silent_stretches(ev, session.utterances)
    align["silent_stretches"] = silent
    completeness = trace.completeness(set(session.received_seqs), session.emitted)
    timeline: list[dict] = []

    def add(t, label, tone="info", note="", kind="moment"):
        timeline.append({"t_ms": int(t), "at": _mmss(int(t)), "label": label, "tone": tone, "note": note, "kind": kind})

    read = ct["read_time_ms"]
    if read is not None:
        if read >= 30000:
            add(0, f"read the problem ({read // 1000}s, no typing)", "good")
        else:
            add(0, f"started typing after {read // 1000}s", "info")
        spoke_first = any(u["t_ms"] < read for u in session.utterances)
        said = " ".join(u["text"] for u in session.utterances if u["t_ms"] < read)
        if not spoke_first:
            add(read, "started typing with no approach stated", "warn",
                "Say the approach out loud before you code: it's the single most coachable habit in this round.")
        elif complexity.concepts_in_text(said):
            add(read, "stated an approach before coding", "good")
    else:
        add(0, "no code written", "warn")

    for ph in ct["phases"]:
        add(ph["start_ms"] + (1 if ph["start_ms"] == 0 else 0), f"═══ {ph['label']} ═══", "phase", kind="phase")

    for i, t in enumerate(ct["approach_change_times"]):
        quiet = not any(t - 20000 <= u["t_ms"] <= t + 20000 for u in session.utterances)
        nxt = ct["phases"][i + 1]["label"] if i + 1 < len(ct["phases"]) else "a new approach"
        note = ""
        if quiet:
            note = (f"You said nothing here. In a real interview a silent rewrite is where the panel loses track "
                    f"of you. Try: \"Let me try {nxt.replace(' approach', '')} instead.\"")
        add(t, "deleted most of the code and started over ← approach change", "warn" if quiet else "info", note)

    prev_fail: set[str] = set()
    for n, r in enumerate(session.run_results):
        visible = [x for x in r["results"] if x.get("tier") == "visible"]
        if not r["compiled"]:
            add(r["at_ms"], "compile error: free retry, no score impact", "info", kind="run")
            continue
        if r.get("execution_unavailable"):
            add(r["at_ms"], "couldn't run: code read instead", "info", kind="run")
            continue
        passed = sum(x["status"] == "pass" for x in visible)
        failing = {x["id"] for x in visible if x["status"] != "pass"}
        if n == 0 or not any(rr["compiled"] for rr in session.run_results[:n]):
            add(r["at_ms"], f"first run: {passed} of {len(visible)} passed", "info", kind="run")
        elif prev_fail and not failing:
            notes = ", ".join(x.get("note", "") for x in visible if x["id"] in prev_fail)
            add(r["at_ms"], f"fixed {notes or 'the failing case'}", "good", "Good recovery.", kind="run")
        if any(x.get("tier") == "student" and x["status"] == "fail" for x in r["results"]):
            add(r["at_ms"], "your own test caught a bug in your code", "good", kind="run")
        prev_fail = failing

    for e in ev:
        if e.kind == "paste" and e.paste_source == "external":
            add(e.t_ms, f"pasted {e.paste_size or e.chars} characters from outside the editor", "warn",
                "Pasting is fine in practice; in an interview, be ready to explain every line.")
        if e.kind == "test_add":
            add(e.t_ms, "added your own test", "good")

    for a, b in silent:
        add(a, f"{(b - a) // 1000}s of coding in silence", "warn")

    end = ct["end_ms"]
    add(end, "gave up" if session.gave_up else "done", "info", kind="end")
    timeline.sort(key=lambda x: (x["t_ms"], x["kind"] != "phase"))

    snaps = session.snapshots
    if len(snaps) > 60:
        step = len(snaps) / 60
        snaps = [snaps[int(i * step)] for i in range(60)] + [snaps[-1]]

    return {
        **{k: v for k, v in ct.items() if k != "events"},
        "event_count": len(session.events),
        "timeline": timeline,
        "alignment": align,
        "alignment_coaching": narration.COACHING[align["state"]],
        "trace_completeness": completeness,
        "partial": session.trace_partial or (completeness is not None and completeness < 0.98),
        "snapshots": snaps,
        "utterances": session.utterances,
        "probes": session.probes,
        "process_notes": session.process_notes,
        "integrity_signals": session.integrity_signals,
        "language": session.language,
        "function": function_name(problem.function_name, session.language),
    }
