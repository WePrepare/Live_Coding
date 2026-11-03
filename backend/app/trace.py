"""The coding trace (FR-7.7, FR-7.11, §6.5, §6.8): edit events in, derived process metrics out.

The client buffers and coalesces EditEvents and flushes them in batches; `coalesce` here runs
again server-side so a client that skipped it can't flood the store.
"""
from __future__ import annotations

import difflib
import re
from typing import Literal

from pydantic import BaseModel, Field

MAX_EVENTS = 20000          # per turn; a 12-minute round produces ~400 after coalescing
PASTE_MIN_CHARS = 40        # §6.8: smaller pastes are ignored
COALESCE_GAP_MS = 2000


class EditEvent(BaseModel):
    t_ms: int = Field(ge=0)                        # ms since round start
    kind: Literal["insert", "delete", "paste", "cursor", "run", "test_add", "undo", "redo"]
    line_start: int = 1
    line_end: int = 1
    chars: int = 0
    paste_size: int | None = None
    paste_source: Literal["internal", "external", "scaffold"] | None = None
    # extensions over the spec's contract, all optional:
    seq: int | None = None                         # client sequence number (trace completeness, AC-7.6)
    buffer_chars: int | None = None                # buffer length after the event (approach-change detection)
    text: str | None = Field(default=None, max_length=20000)   # paste text only; classified, then dropped
    copied_in_editor: bool | None = None           # the pasted text was copied from this editor


class TraceBatch(BaseModel):
    events: list[EditEvent] = Field(default_factory=list, max_length=2000)
    emitted: int | None = None                     # how many events the client has produced so far
    partial: bool = False                          # sent by sendBeacon on unload


def coalesce(events: list[EditEvent]) -> list[EditEvent]:
    """Merge runs of single-line inserts (or deletes) on the same line, each within 2 s of the last."""
    out: list[EditEvent] = []
    last_t = None                      # time of the most recent event merged into out[-1]
    for e in events:
        prev = out[-1] if out else None
        if (prev and last_t is not None and e.kind == prev.kind and e.kind in ("insert", "delete")
                and e.line_start == e.line_end == prev.line_start == prev.line_end
                and e.t_ms - last_t <= COALESCE_GAP_MS):
            prev.chars += e.chars
            prev.buffer_chars = e.buffer_chars if e.buffer_chars is not None else prev.buffer_chars
            last_t = e.t_ms
            continue
        out.append(e.model_copy())
        last_t = e.t_ms
    return out


# --------------------------------------------------------------------------- paste (§6.8)

def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def classify_paste(text: str | None, size: int, scaffolds: list[str], earlier_buffers: list[str],
                   copied_in_editor: bool | None) -> str | None:
    """None (ignored) | scaffold | internal | external."""
    if size < PASTE_MIN_CHARS:
        return None
    if text is None:
        return "internal" if copied_in_editor else "external"
    t = _norm(text)
    for sc in scaffolds:
        n = _norm(sc)
        if t and (t in n or difflib.SequenceMatcher(None, t, n).ratio() >= 0.85):
            return "scaffold"
    if copied_in_editor:
        return "internal"
    for b in earlier_buffers:
        if t and t in _norm(b):
            return "internal"
    return "external"


# --------------------------------------------------------------------------- derived metrics

def read_time_ms(events: list[EditEvent]) -> int | None:
    first = next((e.t_ms for e in events if e.kind in ("insert", "delete", "paste")), None)
    return first


def first_run_ms(events: list[EditEvent], runs: list[dict]) -> int | None:
    ts = [e.t_ms for e in events if e.kind == "run"] + [r["at_ms"] for r in runs if r.get("at_ms") is not None]
    return min(ts) if ts else None


def thrash_score(events: list[EditEvent]) -> float:
    """Σ(deletes on lines edited ≥ 3×) / total edits — edit locality churn."""
    edits = [e for e in events if e.kind in ("insert", "delete", "paste")]
    if not edits:
        return 0.0
    counts: dict[int, int] = {}
    for e in edits:
        for ln in range(e.line_start, min(e.line_end, e.line_start + 50) + 1):
            counts[ln] = counts.get(ln, 0) + 1
    churn = sum(1 for e in edits if e.kind == "delete"
                and any(counts.get(ln, 0) >= 3 for ln in range(e.line_start, min(e.line_end, e.line_start + 50) + 1)))
    return round(churn / len(edits), 3)


def approach_changes(events: list[EditEvent], min_buffer: int = 80) -> list[int]:
    """Times (ms) where ≥ 40% of the buffer was deleted within 20 s (§6.5)."""
    out: list[int] = []
    deletes = [e for e in events if e.kind == "delete" and e.buffer_chars is not None]
    i = 0
    while i < len(deletes):
        start = deletes[i]
        before = start.buffer_chars + start.chars
        removed, j = 0, i
        while j < len(deletes) and deletes[j].t_ms - start.t_ms <= 20000:
            removed += deletes[j].chars
            if before >= min_buffer and removed >= 0.4 * before:
                out.append(deletes[j].t_ms)
                break
            j += 1
        else:
            i += 1
            continue
        # skip past this change so one rewrite counts once
        i = j + 1
        while i < len(deletes) and deletes[i].t_ms - out[-1] <= 20000:
            i += 1
    return out


def buffer_cleared(events: list[EditEvent]) -> int | None:
    """EC-7.14: time the buffer went (nearly) empty after having real content."""
    peak = 0
    for e in events:
        if e.buffer_chars is None:
            continue
        peak = max(peak, e.buffer_chars)
        if peak >= 60 and e.buffer_chars <= 5 and e.kind == "delete":
            return e.t_ms
    return None


def phases(changes: list[int], end_ms: int, snapshots: list[dict], label) -> list[dict]:
    """Segment the round at approach changes; label each segment from the code at its end."""
    bounds = [0] + changes + [max(end_ms, (changes[-1] + 1) if changes else 1)]
    snapshots = sorted(snapshots, key=lambda s: s["t_ms"])
    out = []
    for a, b in zip(bounds, bounds[1:]):
        last = b == bounds[-1]
        snap = None
        for s in snapshots:
            if (s["t_ms"] <= b if last else s["t_ms"] < b) and (snap is None or s["t_ms"] >= snap["t_ms"]):
                snap = s
        # for a segment ending in a rewrite, the last snapshot before the big delete describes it
        if snap is not None and b in changes:
            before = [s for s in snapshots if s["t_ms"] < b - 1500]
            snap = before[-1] if before else snap
        out.append({"start_ms": a, "end_ms": b, "label": label(snap["source"], snap.get("language")) if snap else "getting started"})
    return out


def silent_stretches(events: list[EditEvent], utterances: list[dict], min_ms: int = 30000) -> list[tuple[int, int]]:
    """Any ≥ 30 s stretch with edits but no speech."""
    edits = sorted(e.t_ms for e in events if e.kind in ("insert", "delete", "paste"))
    if not edits:
        return []
    speech = sorted((u["t_ms"], u["t_ms"] + u.get("dur_ms", 0)) for u in utterances)
    gaps = []
    cursor = 0
    for s, e in speech + [(10 ** 12, 10 ** 12)]:
        if s > cursor:
            gaps.append((cursor, s))
        cursor = max(cursor, e)
    out = []
    for g0, g1 in gaps:
        inside = [t for t in edits if g0 <= t <= g1]
        if len(inside) >= 2 and inside[-1] - inside[0] >= min_ms:
            out.append((inside[0], inside[-1]))
    return out


def completeness(received_seqs: set[int], emitted: int | None) -> float | None:
    """AC-7.6: events captured / events emitted."""
    if not emitted:
        return None
    return round(min(1.0, len(received_seqs) / emitted), 4)
