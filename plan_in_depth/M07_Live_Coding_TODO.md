# M07 — TODO · Live Coding Surface & Auto-Judge

> **Completion: 97%** — 17 of 18 functional requirements met, 1 partial (FR-7.13, judge p99 for Java). Code is on `main`. Three acceptance metrics still need things this repo can't produce alone: a 60-problem labelled set, field trace data, and a student survey.
>
> _Method: `(met + ½ × partial) ÷ total`, counted from the spec, 2026-11-03. One measure applied the same way to all nineteen modules so they compare; it counts requirements, not screens or gates._

Task list for taking **M7 — Live Coding Surface & Auto-Judge** to 100% of [M07_Live_Coding.md](M07_Live_Coding.md).

> **This is the branch that holds the plan.** The `todo` branch carries the
> spec and this list and nothing else, so the module's own history stays
> about its code. Sync it here when something lands.

> **Read this first when starting a session on M07.** It is the running state of
> the module: what is done, what is next, and what is deliberately deferred.
> Update it as things land — a stale list is worse than no list, because the
> next session trusts it.

- **Repo:** `Live_Coding` · code on `main` · built on the Livecode app (judge + adaptive helper)
- **Run:** `docker build -t lcs-sandbox:1 sandbox`, then `cd backend && uvicorn app.main:app`
- **Tests:** `cd backend && python -m pytest -q` (185 tests, ~6 min with the docker runner)

Legend: ✅ done · 🟡 partly done · ⬜ not started

---

## 0. Ideas and scouting

Things worth building that did not come from the spec — usually from reading
somebody else's implementation. **New ideas go at the top of this section.**

The rule we keep arriving at: borrow a **technique**, not a **component**. The
platform's contracts — character offsets, per-fact provenance, permanent
evidence — are more demanding than general-purpose tools assume, so integration
usually costs more than reimplementing the one idea we actually wanted.

- **Warm single-use container pool** (from how hosted judges hide cold starts). On the dev host
  a container takes ~4 s to create but `docker exec` takes ~50 ms, so the runner keeps N
  pre-started containers and gives each exactly one run. Keeps §6.3's one-shot rule.
- **Wall clock from a START marker.** The 8 s budget starts when the program prints its first
  line, not when Docker is asked, so a slow daemon never eats the student's time.
- **Calibrate multipliers by the worst stress test, not the median.** A JIT-cold Java call can be
  50× a 0.2 ms C++ call; the median left one Java reference at 0.9× its own limit.

---

## 1. Where the module stands

| | |
|---|---|
| Status | **Built.** Backend, frontend, sandbox image, tests, docs. |
| Spec | Written, and the source of every row below. |
| Scope | 18 functional requirements (12 P0), 8 acceptance metrics (3 release-blocking), 16 edge cases. |
| Measured on | 4-core dev host, Docker 29 (cgroup v2, runc, no gVisor), a slow daemon: ~4 s per container create. |

---

## 2. Functional requirements

Spec §4, verbatim. This is the authoritative list.

| FR | | Priority |
|---|---|---|
| FR-7.1 | ✅ Monaco editor with syntax highlighting for Python, Java, C++, JavaScript — lazy-loaded, autocomplete off, Ctrl/Cmd+Enter, high-contrast themes | P0 |
| FR-7.2 | ✅ Textarea fallback that supports run + tests — loads when Monaco fails or takes >10 s; trace and autosave still work | P0 |
| FR-7.3 | ✅ Execute in an isolated sandbox: no network, resource-capped, non-root — docker runner (one-shot containers); Judge0 runner implemented but untested (needs cgroup v1) | P0 |
| FR-7.4 | ✅ Per-language time multipliers calibrated against the reference solution — `scripts/calibrate.py` → `calibration.json` | P0 |
| FR-7.5 | ✅ Visible sanity tests (3) + hidden scoring suite + 1 adversarial case — adversarial revealed only in the report | P0 |
| FR-7.6 | ✅ Student can add their own test cases — validated inline, run on every Run | P1 |
| FR-7.7 | ✅ Capture the coding trace: edits, pauses, runs, deletions, approach changes | P0 |
| FR-7.8 | ✅ Static complexity estimate from AST — Python `ast`, Java/C++/JS tree-sitter | P1 |
| FR-7.9 | ✅ Empirical complexity estimate from scaled runs — n = 100…1600, median, log-log fit, R² > 0.9 gate | P1 |
| FR-7.10 | ✅ Narration alignment between transcript and edit timeline — concept lexicon, not embeddings; coaching only | P1 |
| FR-7.11 | ✅ Detect and classify paste events — scaffold / internal / external; external → M18 outbox + probe | P0 |
| FR-7.12 | ✅ Compile errors get a free retry and are not scored as incorrect | P0 |
| FR-7.13 | 🟡 Judge p99 ≤ 3 s for a typical solution — met for Python (0.61 s), JS (0.22 s), C++ (1.73 s); **Java 4.27 s** on the dev host | P0 |
| FR-7.14 | ✅ Never lose code on disconnect (local persistence + server autosave) — localStorage 2 s, server 10 s, beacon on unload | P0 |
| FR-7.15 | ✅ Coding replay in the report — timeline, phases, coaching lines, alignment, code scrubber, text table | P1 |
| FR-7.16 | ✅ Interviewer can reference the live buffer in its questions — rule-based probes with line numbers and line text | P1 |
| FR-7.17 | ✅ Sandbox unavailable → score by reading, marked `execution_unavailable` | P0 |
| FR-7.18 | ✅ Zero sandbox escapes — 13-attack automated red-team suite, 0 escapes ([docs/security-redteam.md](https://github.com/MNEMOS-PREP/Live_Coding/blob/main/docs/security-redteam.md)) | P0 |

---

## 3. Acceptance gates

Spec §13. A **[GATE]** is release-blocking; the rest are tracked.

| AC | | Target | Measured |
|---|---|---|---|
| AC-7.1 **[GATE]** | ✅ Sandbox escapes | 0 | 0 of 13 automated attacks (`tests/test_security.py`). The whole-team red-team session (§6.3) is still to run. |
| AC-7.2 **[GATE]** | ✅ Code never lost on disconnect | 100% recovery | Reload mid-round restores exactly (browser test); server copy survives the engine being dropped; with `REDIS_URL` it survives a restart. Without Redis a restart loses the server copy, and the browser starts a fresh round with its local copy. |
| AC-7.3 **[GATE]** | 🟡 Judge p99 | ≤ 3 s typical, ≤ 5 s hidden suite | Hidden suite ≤ 3.03 s in all 4 languages ✅. Typical: Python 0.61, JS 0.22, C++ 1.73, Java 4.27 s. A 16-run burst waits for containers (p99 24.5 s) on this host. |
| AC-7.4 | ✅ Correct reference solutions never TLE | 100% across all 4 languages | 24/24 problem × language, min headroom 3× the reference's own median |
| AC-7.5 | 🟡 Complexity classification vs human label | ≥ 0.80 agreement on a 60-problem set | ≥ 0.95 on 40 labelled snippets across 4 languages; the 60-problem set doesn't exist yet |
| AC-7.6 | 🟡 Trace completeness (events captured / events emitted) | ≥ 98% | Measured per round (`trace_completeness`), dedupes retries; 100% in tests. No field data yet. |
| AC-7.7 | ✅ Compile errors scored as correctness failures | 0 | 0 (tests: 7 compile errors → process 20/20, correctness 50/50) |
| AC-7.8 | ⬜ Students who rate the replay "useful" | ≥ 80% | Needs a survey |

---

## 4. Edge cases

Spec §12. All 16 have behaviour and a test.

| EC | | Expected behaviour |
|---|---|---|
| EC-7.1 | ✅ Infinite loop | Wall-clock kill at 8 s; scored as timeout; trace preserved; interviewer asks about termination |
| EC-7.2 | ✅ Compile error | Free retry, no score impact, process note recorded |
| EC-7.3 | ✅ Correct algorithm, TLE in Python | Per-language multiplier should prevent this; if it still TLEs, flag for problem re-calibration and score on correctness |
| EC-7.4 | ✅ Student writes only a comment | Scored as no-attempt; interviewer offers to talk through the approach verbally instead |
| EC-7.5 | ✅ Student solves it in a different language than selected | Detect mismatch, offer to switch, don't fail silently |
| EC-7.6 | ✅ Sandbox down | `execution_unavailable`; score by AST + reasoning; explicitly marked in the report |
| EC-7.7 | ✅ Student pastes the whole solution | Runs normally; paste flagged; probe fires (`explain line 7`) |
| EC-7.8 | ✅ Output flood (10 MB of prints) | Truncated at 64 KB, run marked, no crash |
| EC-7.9 | ✅ Disconnect mid-round | Code restored from localStorage on reconnect; trace tail from beacon |
| EC-7.10 | ✅ Student adds a test that fails their own code | Great signal — recorded as a positive process marker |
| EC-7.11 | ✅ Student adds a malformed test | Validation error shown inline, doesn't count against them |
| EC-7.12 | ✅ Empirical complexity inconclusive (R² < 0.9) | Report says "couldn't measure reliably" — never guess |
| EC-7.13 | ✅ Solution passes visible but fails hidden | Normal; shown in the report with the failing case |
| EC-7.14 | ✅ Student clears the editor and gives up | Offer a hint; if declined, move on gracefully; partial credit for the approach discussed |
| EC-7.15 | ✅ Two runs in flight | Queue; cancel the earlier one |
| EC-7.16 | ✅ Language we don't execute (Rust, Go) | Allowed for writing; "I can't run this one — I'll read it instead", scored by reading, stated up front |

---

## 5. Data model

Spec §5 declares 7 types.

| Type | | |
|---|---|---|
| `TestCase` | ✅ | `problems.py`; `visibility` maps stress into the hidden suite |
| `CodingProblem` | ✅ | `problems.Problem` + `public()`; references in 4 languages |
| `EditEvent` | ✅ | `trace.py` (pydantic); adds optional `seq`, `buffer_chars`, paste `text` (classified, then dropped) |
| `RunResult` | ✅ | `judge.run_result()` |
| `ComplexityEstimate` | ✅ | `judge.complexity_estimate()` |
| `NarrationAlignment` | ✅ | `narration.align()` |
| `CodingTrace` | ✅ | `replay.coding_trace()` |

---

## 6. Deferred — inter-module

Not gaps in this module. Each needs a module that is not built or not wired yet. `module.json`
declares every upstream as optional with an `on_missing` sentence.

| Module | Stand-in today |
|---|---|
| M4 profile (primary language) | Editor starts in Python; student picks |
| M5 problems | Built-in bank of 6 problems |
| M6 session / turns / voice | `POST /v1/coding/turns`; browser speech recognition or typed narration |
| M12 validation | Alignment is coaching only, never scored |
| M13 scoring | This module's judge scores out of 100 |
| M18 integrity | External pastes collect in `integrity_signals` |
| M19 report | Report + replay rendered here |
| `ai_core.identity` | Not in this repo. Access is a per-turn token, checked by a router-level dependency. Swap `enforce_access` when identity exists. |

---

## 7. Next

In order of value:

1. **Java judge latency (FR-7.13 / AC-7.3).** `javac` + JVM start under a 1-CPU cap. Try an AppCDS archive for javac in the image, or a C2-less `-XX:TieredStopAtLevel=1` run, and re-measure with `scripts/loadtest.py`.
2. **Burst load (§11, AC-7.3).** On a Docker host with normal create times (~0.3 s), re-run `scripts/loadtest.py --concurrent 50`. Raise `SANDBOX_POOL` to match.
3. **Team red-team session (§6.3).** The automated suite is the floor, not the session the spec asks for.
4. **Judge0 and gVisor.** Stand up Judge0 on a cgroup-v1 host and run the suite with `SANDBOX=judge0`; install `runsc` and run with `SANDBOX_DOCKER_RUNTIME=runsc`.
5. **AC-7.5 set.** Build the 60-problem labelled complexity set; the 40 snippets in `tests/test_complexity.py` are the start.
6. **Four more problems** to reach the 10 the integration plan names.
7. **Yjs (§6.1, open decision 5)** — deferred, see below.

## 8. Deliberately deferred

- **Yjs CRDT backing the buffer.** The buffer is a single-writer string with timed snapshots,
  which covers server observation for one student. Peer/hybrid modes need the CRDT; adopt it
  then, and don't build a non-CRDT shortcut for collaboration.
- **Embeddings for narration concepts.** A fixed lexicon is offline and inspectable; revisit after M12 validation.
- **LLM-phrased probes.** Probes are templates over the live buffer; a model rephrase can come later behind the same fallback.
- **Syntax highlighting in the textarea fallback** (§10 says "basic highlighting"): plain monospace today.
- **Score forging** by code that reads the run nonce from its own input: an integrity gap, not an escape. See the red-team doc.
