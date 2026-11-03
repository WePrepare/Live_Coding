"""Narration alignment between what the student said and what they typed (FR-7.10, §6.7).

1. Segment the coding part of the round into 15-second windows.
2. Per window: concepts from utterances (± a 5 s grace either side, Trap 5's "generous window"),
   concepts from the edits (the concept diff between the code before and after the window).
3. aligned = cosine(utterance concepts, edit concepts) > 0.45
4. alignment_ratio = aligned windows / windows with edits

Concept extraction is a fixed lexicon (complexity.CONCEPTS), not embeddings: it runs offline and
is inspectable. Reported as a coaching observation, not a score, until validated (M12).
"""
from __future__ import annotations

import math

from . import complexity

WINDOW_MS = 15000
GRACE_MS = 5000
THRESHOLD = 0.45


GENERIC = {"linear_scan"}


def _specific(c: set[str]) -> set[str]:
    """'a loop over the array' says little once a real technique is named: drop it then."""
    return c - GENERIC if c - GENERIC else c


def _cos(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / math.sqrt(len(a) * len(b))


def words(u: dict) -> int:
    return len(str(u.get("text", "")).split())


def speech_ms(u: dict) -> int:
    return int(u.get("dur_ms") or words(u) * 400)


def align(utterances: list[dict], edit_times: list[int], snapshots: list[dict], function: str,
          params=None) -> dict:
    """Returns a NarrationAlignment-shaped dict."""
    total_speech_ms = sum(speech_ms(u) for u in utterances)
    base = {"aligned_windows": 0, "total_coding_windows": 0, "alignment_ratio": 0.0,
            "silent_stretches": [], "state": "silent", "speech_ms": total_speech_ms, "windows": []}
    if not edit_times:
        base["state"] = "silent" if not utterances else "talked_before_only"
        return base

    first, last = min(edit_times), max(edit_times)
    snaps = sorted(snapshots, key=lambda s: s["t_ms"])

    def code_at(t: int) -> tuple[str, str] | None:
        best = None
        for s in snaps:
            if s["t_ms"] <= t:
                best = s
        return (best["source"], best.get("language", "python")) if best else None

    windows = []
    t = first - first % WINDOW_MS
    while t <= last:
        w0, w1 = t, t + WINDOW_MS
        edits = [x for x in edit_times if w0 <= x < w1]
        if edits:
            before, after = code_at(w0), code_at(w1 + 10000)   # autosave lags the edits by up to 10 s
            c_before = complexity.concepts_in_code(*_args(before, function, params)) if before else set()
            c_after = complexity.concepts_in_code(*_args(after, function, params)) if after else set()
            edit_c = (c_after - c_before) or c_after
            spoken = " ".join(u["text"] for u in utterances
                              if u["t_ms"] + speech_ms(u) >= w0 - GRACE_MS and u["t_ms"] <= w1 + GRACE_MS)
            utt_c = complexity.concepts_in_text(spoken)
            score = _cos(_specific(utt_c), _specific(edit_c))
            windows.append({"start_ms": w0, "end_ms": w1, "edit_concepts": sorted(edit_c),
                            "speech_concepts": sorted(utt_c), "spoke": bool(spoken.strip()),
                            "aligned": score > THRESHOLD, "score": round(score, 2)})
        t = w1

    aligned = sum(w["aligned"] for w in windows)
    ratio = aligned / len(windows) if windows else 0.0
    before_words = sum(words(u) for u in utterances if u["t_ms"] < first)
    all_words = sum(words(u) for u in utterances)

    if not utterances or (ratio < 0.2 and total_speech_ms < 60000 and before_words < 0.6 * max(all_words, 1)):
        state = "silent"
    elif all_words and before_words >= 0.6 * all_words and ratio < 0.5:
        state = "talked_before_only"
    elif ratio >= 0.5:
        state = "good"
    else:
        state = "sparse"
    base.update(aligned_windows=aligned, total_coding_windows=len(windows), alignment_ratio=round(ratio, 3),
                state=state, windows=windows)
    return base


def _args(snap, function, params):
    source, lang = snap
    return source, function, lang, params


COACHING = {
    "good": "You narrated while you coded. That's the habit interviewers reward.",
    "sparse": "You talked some of the time while coding. Aim to say what you're about to write before you write it.",
    "talked_before_only": "Most of your talking happened before you started coding, not during it. That's the habit to change.",
    "silent": "You coded mostly in silence. In a real interview the panel loses track of you here: say what you're trying next, even briefly.",
}
