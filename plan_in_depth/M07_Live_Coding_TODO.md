# M07 — TODO · Live Coding Surface & Auto-Judge

> **Completion: 0%** — 0 of 18 functional requirements met. **No repository.** The spec is written and, for several modules, reviewed; nothing is built. The requirement count is the spec's own, so this is a measure of scope ahead rather than of progress behind.
>
> _Method: `(met + ½ × partial) ÷ total`, counted from the spec, 2026-08-28. One measure applied the same way to all nineteen modules so they compare; it counts requirements, not screens or gates._

Task list for taking **M7 — Live Coding Surface & Auto-Judge** to 100% of [M07_Live_Coding.md](M07_Live_Coding.md).

> **This is the branch that holds the plan.** The `todo` branch carries the
> spec and this list and nothing else, so the module's own history stays
> about its code. Sync it here when something lands.

> **Read this first when starting a session on M07.** It is the running state of
> the module: what is done, what is next, and what is deliberately deferred.
> Update it as things land — a stale list is worse than no list, because the
> next session trusts it.

- **Repo:** `Live_Coding`

Legend: ✅ done · 🟡 partly done · ⬜ not started

---

## 0. Ideas and scouting

Things worth building that did not come from the spec — usually from reading
somebody else's implementation. **New ideas go at the top of this section.**

The rule we keep arriving at: borrow a **technique**, not a **component**. The
platform's contracts — character offsets, per-fact provenance, permanent
evidence — are more demanding than general-purpose tools assume, so integration
usually costs more than reimplementing the one idea we actually wanted.

_Nothing scouted for this module yet._

---

### Decided 2026-11-03
- **Coding is one surface in three situations**, not three tools: practice (a roadmap through DSA concepts: basics first,
  finishing a concept unlocks the next and opens its questions), the interview (the panel states the problem and the
  workspace opens *in the interview room*, beside the avatars), and **AI-assisted coding as its own mode**, per company
  or round, because only some companies interview that way. Practice and AI-assisted are not built yet.
- **Interview, built but dormant:** the workspace opens only when the open question is itself a coding question; today none can be asked (the bank has no coding items and M06 asks for verbal only), so M06's planner still drops coding rounds. The student cannot open it. Switching it on needs coding items in M05, M06 asking for them, and the planner serving `coding`.
- **AI-assisted, built (frontend):** a separate per-round mode; the assistant, its panel and its events exist only when `mode` is `ai_assisted`. **Open:** who sets it for a real round.
- **Not yet decided:** keeping the mic on while coding so the panel hears the candidate think aloud (M06 turns it off in
  code mode; spoken answers end a turn, so narration needs its own channel).

## 1. Where the module stands

| | |
|---|---|
| Status | **Frontend slice 1 built (2026-11-03)** in `Frontend/frontend_M07_Live_Coding`: the screen on a mock judge, styled with the shell's tokens, mountable as a drawer from the mock interview. No backend, no sandbox, no trace. See its README. |
| Spec | Written, and the source of every row below. |
| Scope | 18 functional requirements (12 of them P0), 8 acceptance metrics (3 release-blocking), 16 edge cases. |

Everything below is ⬜ because nothing is built. That is the honest state and
it is worth writing down rather than leaving three sections saying
_To fill in._ — the point of this list is that the next session can start from
it instead of re-reading a six-hundred-line spec.

---

## 2. Functional requirements

Spec §4, verbatim. This is the authoritative list.

| FR | | Priority |
|---|---|---|
| FR-7.1 | 🟡 Monaco editor with syntax highlighting for Python, Java, C++, JavaScript — built, lazy-loaded from a CDN (self-host later) | P0 |
| FR-7.2 | 🟡 Textarea fallback that supports run + tests — built; falls back after 8 s | P0 |
| FR-7.3 | ⬜ Execute in an isolated sandbox: no network, resource-capped, non-root | P0 |
| FR-7.4 | ⬜ Per-language time multipliers calibrated against the reference solution | P0 |
| FR-7.5 | ⬜ Visible sanity tests (3) + hidden scoring suite + 1 adversarial case | P0 |
| FR-7.6 | ⬜ Student can add their own test cases | P1 |
| FR-7.7 | ⬜ Capture the coding trace: edits, pauses, runs, deletions, approach changes | P0 |
| FR-7.8 | ⬜ Static complexity estimate from AST | P1 |
| FR-7.9 | ⬜ Empirical complexity estimate from scaled runs | P1 |
| FR-7.10 | ⬜ Narration alignment between transcript and edit timeline | P1 |
| FR-7.11 | ⬜ Detect and classify paste events | P0 |
| FR-7.12 | 🟡 Compile errors get a free retry and are not scored as incorrect — built for JavaScript in the browser mock (one message, nothing scored); the real compilers are the backend's | P0 |
| FR-7.13 | ⬜ Judge p99 ≤ 3 s for a typical solution | P0 |
| FR-7.14 | 🟡 Never lose code on disconnect — local autosave built and tested (2 s, flush on hide); server autosave not yet | P0 |
| FR-7.15 | ⬜ Coding replay in the report | P1 |
| FR-7.16 | 🟡 Interviewer can reference the live buffer in its questions — the screen exposes `getBuffer()` and debounced `buffer` events; M06 sends the submitted code as the answer (checked live: the panel followed up on it) but does not consume the live buffer yet | P1 |
| FR-7.17 | 🟡 Sandbox unavailable → score by reading, marked `execution_unavailable` — the screen shows this state; scoring by reading is the backend's | P0 |
| FR-7.18 | ⬜ Zero sandbox escapes | P0 |

---

## 3. Acceptance gates

Spec §13. A **[GATE]** is release-blocking; the rest are tracked.

| AC | | Target |
|---|---|---|
| AC-7.1 **[GATE]** | ⬜ Sandbox escapes | 0 |
| AC-7.2 **[GATE]** | ⬜ Code never lost on disconnect | 100% recovery |
| AC-7.3 **[GATE]** | ⬜ Judge p99 | ≤ 3 s typical, ≤ 5 s hidden suite |
| AC-7.4 | ⬜ Correct reference solutions never TLE | 100% across all 4 languages |
| AC-7.5 | ⬜ Complexity classification vs human label | ≥ 0.80 agreement on a 60-problem set |
| AC-7.6 | ⬜ Trace completeness (events captured / events emitted) | ≥ 98% |
| AC-7.7 | ⬜ Compile errors scored as correctness failures | 0 |
| AC-7.8 | ⬜ Students who rate the replay "useful" | ≥ 80% |

---

## 4. Edge cases

Spec §12. Listed in full, because several are one afternoon each and are the
difference between a demo and a product.

| EC | | Expected behaviour |
|---|---|---|
| EC-7.1 | ⬜ Infinite loop | Wall-clock kill at 8 s; scored as timeout; trace preserved; interviewer asks about termination |
| EC-7.2 | ⬜ Compile error | Free retry, no score impact, process note recorded |
| EC-7.3 | ⬜ Correct algorithm, TLE in Python | Per-language multiplier should prevent this; if it still TLEs, flag for problem re-calibration and score on correctness |
| EC-7.4 | ⬜ Student writes only a comment | Scored as no-attempt; interviewer offers to talk through the approach verbally instead |
| EC-7.5 | ⬜ Student solves it in a different language than selected | Detect mismatch, offer to switch, don't fail silently |
| EC-7.6 | ⬜ Sandbox down | `execution_unavailable`; score by AST + reasoning; explicitly marked in the report |
| EC-7.7 | ⬜ Student pastes the whole solution | Runs normally; paste flagged; probe fires (`explain line 7`) |
| EC-7.8 | ⬜ Output flood (10 MB of prints) | Truncated at 64 KB, run marked, no crash |
| EC-7.9 | ⬜ Disconnect mid-round | Code restored from localStorage on reconnect; trace tail from beacon |
| EC-7.10 | ⬜ Student adds a test that fails their own code | Great signal — recorded as a positive process marker |
| EC-7.11 | ⬜ Student adds a malformed test | Validation error shown inline, doesn't count against them |
| EC-7.12 | ⬜ Empirical complexity inconclusive (R² < 0.9) | Report says "couldn't measure reliably" — never guess |
| EC-7.13 | ⬜ Solution passes visible but fails hidden | Normal; shown in the report with the failing case |
| EC-7.14 | ⬜ Student clears the editor and gives up | Offer a hint; if declined, move on gracefully; partial credit for the approach discussed |
| EC-7.15 | ⬜ Two runs in flight | Queue; cancel the earlier one |
| EC-7.16 | ⬜ Language we don't execute (Rust, Go) | Allowed for writing; "I can't run this one — I'll read it instead", scored by reading, stated up front |

---

## 5. Data model

Spec §5 declares 7 types. None exist.

| Type | | |
|---|---|---|
| `TestCase` | ⬜ | Not written |
| `CodingProblem` | ⬜ | Not written |
| `EditEvent` | ⬜ | Not written |
| `RunResult` | ⬜ | Not written |
| `ComplexityEstimate` | ⬜ | Not written |
| `NarrationAlignment` | ⬜ | Not written |
| `CodingTrace` | ⬜ | Not written |

---

## 6. Deferred — inter-module

Not gaps in this module. Each needs a module that is not built or not wired
yet, and each is listed so it is not mistaken for an oversight.

The spec names **M12, M13, M18, M19**. Until those are wired, anything
depending on them is blocked rather than unstarted, and the distinction
matters: one is work waiting to be done and the other is work that cannot
begin.

---

## 7. First moves

When work begins, the order that has worked on M01 and M02:

1. **The manifest and the ports.** `module.json` with `depends_on` declaring
   every upstream as OPTIONAL, each with an `on_missing` sentence a student
   can act on. Rule 2: a missing dependency narrows scope, never quality, and
   never silently.
2. **Identity before endpoints.** Router-level `enforce_access` on
   `ai_core.identity`, so no route can be written without it. A per-route
   check is the one somebody omits on the sixteenth endpoint, and the
   sixteenth endpoint is the one that leaks.
3. **The P0 that carries the module's name**, not the easiest one.
4. **Contract gates from the first commit** — every route has a client, every
   hook has a screen, every response field is declared on the frontend. M01
   shipped ten routes nobody could reach before these existed.
5. **A golden corpus before the third extraction fix**, not after. On M02 it
   found four real bugs within an hour of existing.

