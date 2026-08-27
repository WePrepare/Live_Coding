# M7 — Live Coding Surface & Auto-Judge

> **Master plan reference:** §33 · **Phase:** 1 · **Owner:** E2 · **Depends on:** M5 (problems), M6 (session), M13 (scoring) · **Feeds:** M13, M19

---

## 1. In one paragraph

A real editor, a real runtime, and an interviewer who is *watching you type*. The student writes code while talking; we execute it against hidden tests in a sandbox, measure the complexity empirically as well as by reading the AST, and — the part nobody else does — record the **coding trace**: when they paused, when they thrashed, when the approach changed, and whether what they said matched what they were doing. A DSA interview without execution is a quiz. A DSA interview without the trace is a submission. This module produces the thing that makes an interviewer say *"I noticed you switched approach at four minutes — what made you change?"*

---

## 2. Reverse-thinking: the user

### 2.1 The four minutes that decide everything

A coding round is won or lost in the first four minutes, and students consistently get this wrong:

```
What good candidates do          What most students do
────────────────────────────     ─────────────────────────
Ask about constraints            Start typing immediately
State the approach out loud      Type in silence for 6 minutes
Write a signature + tests        Write the whole solution then run
Handle the edge case first       Discover the edge case in the failing test
Narrate while coding             Say "wait" and go quiet
```

**The product's job is to make the gap visible and coachable**, not just to grade the final code. That means the trace is the feature, and the pass/fail is table stakes.

### 2.2 The screen

```
┌──────────────────────────────────────────────────────────────────────┐
│ Priya · Senior Engineer                    DSA round · 12:40 left    │
├──────────────────────────────┬───────────────────────────────────────┤
│                              │  1  def two_sum(nums, target):        │
│  "Given an array of ints     │  2      seen = {}                     │
│   and a target, return the   │  3      for i, n in enumerate(nums):  │
│   indices of two numbers     │  4          if target - n in seen:    │
│   that add to it.            │  5              return [seen[...], i] │
│                              │  6          seen[n] = i               │
│   Talk me through your       │  7                                    │
│   approach before you code." │                                       │
│                              │  Python ▾              [ ▶ Run ]      │
│  ▁▃▅▇▅▃  listening           ├───────────────────────────────────────┤
│                              │  TESTS                                │
│  [ 💬 type instead ]         │  ✓ [2,7,11,15], 9  → [0,1]     12ms   │
│                              │  ✓ [3,2,4], 6      → [1,2]      8ms   │
│                              │  ✗ [], 0           → expected []      │
│                              │      got: IndexError line 5           │
│                              │                                       │
│                              │  [ + add your own test ]              │
└──────────────────────────────┴───────────────────────────────────────┘
```

**Design decisions with reasons:**

- **The interviewer panel is on the left and always visible.** If the editor is full-screen, students forget they're being interviewed and stop talking — which destroys the narration signal and, more importantly, the habit we're trying to build.
- **"Talk me through your approach before you code"** is in the question text itself, every time, because approach-first is the single most coachable behaviour in this round.
- **`+ add your own test`** — students who write their own tests are demonstrating a real signal. Making it one click means we measure who does it. Almost nobody will at first; that's the finding.
- **Failures show the actual error and line**, not "test failed". A vague failure teaches nothing.
- Hidden tests exist, but a **visible subset runs first** so the student can iterate — matching how real coding interviews with a shared editor actually work.

### 2.3 What the student never sees during the round

No score, no "your complexity is O(n²)", no hint unless they ask (or the ladder fires), and **no indication that we're recording keystrokes**. That last one needs care: it *is* disclosed — in the consent screen and in the session setup ("I'll be watching how you work, not just what you submit") — but a live "keystrokes recorded" badge would make people type differently and ruin the signal. Disclosure at the right moment, not a constant reminder.

### 2.4 The payoff — the coding replay in the report

```
  Your 11 minutes, replayed

  0:00 ─┬─ read the problem (38s, no typing)          ✓ good
  0:38 ─┼─ started typing immediately                  ⚠ no approach stated
  2:10 ─┼─ ═══ brute force: nested loops ═══
  4:12 ─┼─ deleted 9 lines, started over               ← approach change
        │    You said nothing here. In a real interview
        │    this 40-second silence is where the panel
        │    loses track of you. Try: "Let me try a
        │    hash map instead."
  4:52 ─┼─ ═══ hash map approach ═══
  8:30 ─┼─ first run — 2 of 3 passed
  9:05 ─┼─ fixed the empty-array case                  ✓ good recovery
 10:40 ─┴─ done

  What you said vs what you did:  38% aligned
  (Most of your talking happened before and after coding,
   not during it. That's the habit to change.)
```

**This screen is the module's reason to exist.** A student can get a pass/fail anywhere. Nobody else shows them the shape of their own thinking.

---

## 3. Reverse-thinking: the developer

### 3.1 The six traps

**Trap 1 — Running untrusted code without a real sandbox.** A student will write `os.system("rm -rf /")` or a fork bomb, either as a joke or by accident. Docker alone is not a sandbox. *Counter: no network, read-only FS, seccomp, memory and PID caps, wall-clock kill, non-root, one-shot container (§6.3). Prefer self-hosted Judge0 which has fought these battles already.*

**Trap 2 — Keystroke capture that lags the editor.** Naive per-keystroke POSTs will jitter the typing experience, which is unforgivable in an editor. *Counter: buffer locally, flush every 2 s or 200 events, `sendBeacon` on unload, and never block the editor thread (§6.5).*

**Trap 3 — Trusting the student's stated complexity.** They'll say O(n) because the loop is single-level, ignoring the `in` on a list inside it. *Counter: two independent estimates — AST-based static analysis and empirical scaling — and treat disagreement as a probe trigger, not an error (§6.6).*

**Trap 4 — Test cases that leak the solution.** Visible tests that enumerate every edge case tell the student what to handle. *Counter: 3 visible sanity tests, hidden suite for scoring, and one adversarial case per problem revealed only in the report.*

**Trap 5 — Alignment scoring done naively.** "Did they say the word 'hashmap' while typing a dict?" is not alignment. *Counter: concept-level temporal alignment between utterance windows and edit regions, with a generous window and an explicit "narration is sparse" state rather than a bad score (§6.7).*

**Trap 6 — Language support sprawl.** Supporting 12 languages means 12 judges, 12 AST analysers, 12 test harnesses. *Counter: Python, Java, C++, JavaScript. That covers >97% of Indian campus usage. Anything else: allow writing, skip execution, score by reading — and say so up front.*

### 3.2 The non-obvious hard parts

1. **Time limits must be per-language.** The same algorithm in Python is 30–80× slower than C++. A single 2-second limit fails correct Python solutions. Per-language multipliers, calibrated by running the reference solution.
2. **"Compile error" is not "wrong".** Java students lose whole rounds to a missing semicolon. Compile errors get a free retry and are scored as process, not correctness.
3. **Empirical complexity needs stable inputs.** Measuring at n=10, 100, 1000 with random data gives noisy curves. Use fixed seeded inputs, 3 repetitions, take the median, and only classify when R² > 0.9.
4. **Paste detection has false positives.** Students legitimately paste their own earlier code, or a function signature we gave them. Distinguish paste-of-provided-scaffold from paste-of-external.
5. **The editor must work on a 4-year-old laptop over campus wifi.** Monaco is heavy. Lazy-load it, and have a `<textarea>` fallback that still runs tests.

---

## 4. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-7.1 | Monaco editor with syntax highlighting for Python, Java, C++, JavaScript | P0 |
| FR-7.2 | Textarea fallback that supports run + tests | P0 |
| FR-7.3 | Execute in an isolated sandbox: no network, resource-capped, non-root | P0 |
| FR-7.4 | Per-language time multipliers calibrated against the reference solution | P0 |
| FR-7.5 | Visible sanity tests (3) + hidden scoring suite + 1 adversarial case | P0 |
| FR-7.6 | Student can add their own test cases | P1 |
| FR-7.7 | Capture the coding trace: edits, pauses, runs, deletions, approach changes | P0 |
| FR-7.8 | Static complexity estimate from AST | P1 |
| FR-7.9 | Empirical complexity estimate from scaled runs | P1 |
| FR-7.10 | Narration alignment between transcript and edit timeline | P1 |
| FR-7.11 | Detect and classify paste events | P0 |
| FR-7.12 | Compile errors get a free retry and are not scored as incorrect | P0 |
| FR-7.13 | Judge p99 ≤ 3 s for a typical solution | P0 |
| FR-7.14 | Never lose code on disconnect (local persistence + server autosave) | P0 |
| FR-7.15 | Coding replay in the report | P1 |
| FR-7.16 | Interviewer can reference the live buffer in its questions | P1 |
| FR-7.17 | Sandbox unavailable → score by reading, marked `execution_unavailable` | P0 |
| FR-7.18 | Zero sandbox escapes | P0 |

---

## 5. Data contracts

```python
class TestCase(BaseModel):
    id: str
    input: str                 # serialised
    expected: str
    visibility: Literal["visible","hidden","adversarial"]
    timeout_ms: int
    description: str | None    # shown for visible tests only

class CodingProblem(BaseModel):
    question_id: UUID
    signature: dict[str, str]  # language -> starter stub
    tests: list[TestCase]
    reference_solutions: dict[str, str]   # language -> code, used for time calibration
    expected_complexity: str              # "O(n)"
    constraints_text: str
    time_multipliers: dict[str, float]    # python: 8.0, java: 2.0, cpp: 1.0, js: 3.0

class EditEvent(BaseModel):
    t_ms: int                  # ms since round start
    kind: Literal["insert","delete","paste","cursor","run","test_add","undo","redo"]
    line_start: int; line_end: int
    chars: int
    paste_size: int | None
    paste_source: Literal["internal","external","scaffold"] | None

class RunResult(BaseModel):
    run_id: UUID
    at_ms: int
    language: str
    compiled: bool
    compile_error: str | None
    results: list[TestResult]
    passed: int; total: int
    peak_memory_kb: int | None

class ComplexityEstimate(BaseModel):
    static: str | None          # from AST
    static_confidence: float
    empirical: str | None       # from scaling
    empirical_r2: float
    stated: str | None          # what the student said
    agreement: Literal["agree","student_optimistic","student_pessimistic","unknown"]

class NarrationAlignment(BaseModel):
    aligned_windows: int
    total_coding_windows: int
    alignment_ratio: float
    silent_stretches: list[tuple[int,int]]     # ms ranges > 30 s with no speech
    state: Literal["good","sparse","silent","talked_before_only"]

class CodingTrace(BaseModel):
    turn_id: UUID
    events: list[EditEvent]
    runs: list[RunResult]
    phases: list[CodePhase]     # detected approach segments
    read_time_ms: int           # before first keystroke
    first_run_at_ms: int
    thrash_score: float         # edit locality churn
    approach_changes: int
    final_source: str
```

---

## 6. The pipeline in minute detail

### 6.1 Editor setup
Monaco, lazy-loaded (~900 KB gzipped) during the round transition so it's warm before the question appears. Yjs CRDT document backing the buffer — needed now for server-side observation and later for peer/hybrid modes. Autosave to `localStorage` every 2 s and to the server every 10 s (or on any run).

Language default: the student's primary language from their profile (M4), overridable. Starter stub always provided — a blank editor costs 40 seconds of signature-writing that measures nothing.

### 6.2 The execution request
```json
{ "language": "python", "source": "...", "tests": [...],
  "limits": {"cpu_ms": 5000, "wall_ms": 8000, "memory_mb": 256,
             "processes": 32, "output_kb": 64, "stack_mb": 16} }
```
Time limit per test = `base_ms × time_multipliers[language]`, where `base_ms` is calibrated by running the reference solution 5× at problem-authoring time and taking `3 × median`.

### 6.3 The sandbox

**Chosen: self-hosted Judge0** in the worker VPC. It handles the isolate/cgroup work, supports our four languages plus more, and is a known quantity. Configuration:
```
network: none                    seccomp: judge0 default profile
user: nobody (uid 1000)          rootfs: read-only except /tmp (tmpfs, 32MB)
cgroup: cpu 1 core, mem 256MB    pids_limit: 32
wall timeout: enforced by the runner, not by the language
output: truncated at 64KB, stderr captured separately
container: one-shot, destroyed after the run
```
**Alternative if Judge0 proves painful:** a thin runner on gVisor. Do not write a bare-Docker runner and call it a sandbox.

**Security review [GATE]:** before Phase 1 exit, run a red-team session with the whole team: fork bombs, `/proc` reads, network attempts, filesystem escapes, memory exhaustion, `while True: pass`, output floods, 10k-deep recursion, and a `LD_PRELOAD` attempt. Document each result.

### 6.4 Test execution flow
```
1. Compile (if applicable). Compile error → return immediately, FREE RETRY, no score impact
2. Run 3 visible tests → stream results to the UI as each completes
3. Run hidden suite → results withheld until the round ends
4. Run adversarial case → withheld, shown in the report
5. If all pass → run the scaling harness for empirical complexity (§6.6)
```
Streaming per-test results matters: a student watching tests go green one at a time gets the same dopamine loop as a real editor, and it keeps them engaged during the 2 seconds of execution.

### 6.5 Trace capture
Client buffers `EditEvent`s in memory; flush on: 2 s idle, 200 events, any run, modality switch, or `visibilitychange`. `navigator.sendBeacon` on unload so a browser close doesn't lose the tail. Events are coalesced client-side (100 single-char inserts on one line → one `insert` with `chars=100`) to keep volume sane: a 12-minute round produces ~400 events after coalescing.

**Derived metrics:**
```python
read_time_ms   = t_first_keystroke                    # >30s is a good sign, not a bad one
thrash_score   = Σ(deletes on lines edited ≥3×) / total_edits
approach_changes = count of (delete ≥ 40% of buffer within 20 s)
phases         = segment the timeline at approach changes; label each by an AST snapshot
                 ("nested loops" → "hash map")
silent_stretch = any ≥30 s window with edits but no speech
```

### 6.6 Complexity estimation

**Static (AST):**
```python
# Python: ast module; Java/C++/JS: tree-sitter
loop_nesting_depth        → O(n^d) baseline
recursive calls per frame → recurrence detection (1 call + halving → log n; 2 calls → 2^n)
containment checks        → `x in list` inside a loop is the classic hidden O(n²)
known library complexities → sort() = n log n, dict/set ops = O(1), list.insert(0) = O(n)
```
Confidence is low by construction — report it as a hypothesis, not a fact.

**Empirical:**
```
n ∈ {100, 200, 400, 800, 1600}     fixed seed, generated by the problem's input generator
3 repetitions each, take median
fit log(t) = k·log(n) + c   →   k ≈ 1 → O(n), k ≈ 2 → O(n²), k ≈ 1.2 → O(n log n)
classify only if R² > 0.9; otherwise "inconclusive"
```
Guard: skip empirical measurement if the solution failed any test, and cap total scaling time at 15 s.

**Agreement** between `stated` and the two estimates is what feeds the probe: *"You said O(n) — but this ran 4× slower when I doubled the input. Want to look at line 5 again?"* That is a genuinely excellent interviewer moment and it comes free from the measurement.

### 6.7 Narration alignment
```
1. Segment the round into 15-second windows
2. Per window: extract concepts from the utterances (embedding + concept mapping)
                extract concepts from the edits (AST diff of that window)
3. aligned = cosine(utterance_concepts, edit_concepts) > 0.45
4. alignment_ratio = aligned_windows / windows_with_edits

state = "good"                if ratio ≥ 0.5
        "sparse"              if 0.2 ≤ ratio < 0.5
        "talked_before_only"  if most speech is before first keystroke
        "silent"              if ratio < 0.2 and total speech < 60 s
```
**Reported as a coaching observation, not a score, until validated (M12 §38.7 protocol).** The `silent` state generates the highest-value coaching line in the whole platform for DSA-round students.

### 6.8 Paste classification
```
paste_size < 40 chars                          → ignore
matches provided scaffold/signature            → "scaffold"
matches text earlier in this buffer            → "internal"
otherwise                                      → "external"  → M18 signal
```
External paste is **not** an accusation — it is one supporting integrity signal (M18) and, more usefully, a probe trigger: *"walk me through line 7"*.

---

## 7. API surface

```
GET  /v1/coding/problems/{question_id}          stub + visible tests + constraints
POST /v1/coding/{turn_id}/run                   {language, source} → RunResult (visible only)
POST /v1/coding/{turn_id}/submit                final submit → full hidden results (withheld)
POST /v1/coding/{turn_id}/tests                 student-added test
POST /v1/coding/{turn_id}/trace                 batched EditEvent[]
POST /v1/coding/{turn_id}/autosave              {source}
GET  /v1/coding/{turn_id}/replay                trace + phases + runs (report)
GET  /v1/coding/{turn_id}/complexity
```

---

## 8. UI specification

**Components:** `CodeEditor` (Monaco + fallback) · `LanguageSelect` · `TestPanel` (streaming results) · `RunButton` (with disabled/running states) · `ConstraintsCard` · `AddTestDialog` · `CodingReplay` (report) · `ComplexityCard` (report)

**States:**

| Component | Loading | Empty | Error | Running |
|---|---|---|---|---|
| Editor | skeleton + "loading editor…" | stub always present | fallback textarea + banner | read-only during run? **No** — keep it editable |
| TestPanel | — | "Run to see results" | "Couldn't run — trying again" | per-test spinner, results stream in |
| RunButton | — | — | "Run failed — retry" | "Running… (2s)" with a cancel after 8 s |

**Editor UX details that matter:**
- **Never lock the editor during a run.** Students think while tests run.
- Tab = 4 spaces for Python, 4 for Java, configurable. Auto-indent on. Bracket matching on. **Autocomplete OFF** — IDE autocomplete would inflate performance relative to a real whiteboard-ish interview and would corrupt the trace.
- `Ctrl/Cmd+Enter` runs. Students expect this.
- Font ≥ 14px, high-contrast theme in both light and dark.

**Accessibility:** Monaco's screen-reader mode enabled; test results in an ARIA live region; all controls keyboard-reachable; the replay timeline has a text-table equivalent.

**Mobile:** coding rounds are **excluded at plan time** on screens < 768 px — writing code on a phone is not a fair test, and pretending otherwise produces a bad score for a device reason. The plan preview says so: *"Skipping the coding round — it needs a bigger screen."*

---

## 9. Edge cases

| ID | Case | Behaviour |
|---|---|---|
| EC-7.1 | Infinite loop | Wall-clock kill at 8 s; scored as timeout; trace preserved; interviewer asks about termination |
| EC-7.2 | Compile error | Free retry, no score impact, process note recorded |
| EC-7.3 | Correct algorithm, TLE in Python | Per-language multiplier should prevent this; if it still TLEs, flag for problem re-calibration and score on correctness |
| EC-7.4 | Student writes only a comment | Scored as no-attempt; interviewer offers to talk through the approach verbally instead |
| EC-7.5 | Student solves it in a different language than selected | Detect mismatch, offer to switch, don't fail silently |
| EC-7.6 | Sandbox down | `execution_unavailable`; score by AST + reasoning; explicitly marked in the report |
| EC-7.7 | Student pastes the whole solution | Runs normally; paste flagged; probe fires (`explain line 7`) |
| EC-7.8 | Output flood (10 MB of prints) | Truncated at 64 KB, run marked, no crash |
| EC-7.9 | Disconnect mid-round | Code restored from localStorage on reconnect; trace tail from beacon |
| EC-7.10 | Student adds a test that fails their own code | Great signal — recorded as a positive process marker |
| EC-7.11 | Student adds a malformed test | Validation error shown inline, doesn't count against them |
| EC-7.12 | Empirical complexity inconclusive (R² < 0.9) | Report says "couldn't measure reliably" — never guess |
| EC-7.13 | Solution passes visible but fails hidden | Normal; shown in the report with the failing case |
| EC-7.14 | Student clears the editor and gives up | Offer a hint; if declined, move on gracefully; partial credit for the approach discussed |
| EC-7.15 | Two runs in flight | Queue; cancel the earlier one |
| EC-7.16 | Language we don't execute (Rust, Go) | Allowed for writing; "I can't run this one — I'll read it instead", scored by reading, stated up front |

---

## 10. Failure modes & fallbacks

| Failure | Fallback | User sees |
|---|---|---|
| Monaco fails to load | Textarea with basic highlighting | "Simple editor mode" banner; everything still works |
| Judge0 unreachable | Retry ×2 → static scoring path | "Can't run right now — I'll read your code instead" |
| Trace POST fails | Buffer locally, retry, beacon on unload; worst case the trace is partial | Nothing; replay marked "partial" |
| Autosave fails | localStorage still holds it | Nothing until reconnect |
| Empirical scaling times out | Skip, report static only | "complexity: estimated from reading the code" |

---

## 11. Performance & cost budget

| Operation | p50 | p99 |
|---|---|---|
| Editor load (cold) | 700 ms | 1.8 s |
| Run: 3 visible tests (Python) | 900 ms | 3.0 s |
| Run: hidden suite (12 tests) | 1.6 s | 4.5 s |
| Empirical scaling (5 sizes × 3 reps) | 6 s | 15 s (capped) |
| Trace flush | 40 ms | 150 ms |

**Cost:** compute only (self-hosted judge). Concurrency plan: 8 judge workers handles ~40 concurrent coding rounds; queue with a visible position if it saturates (*"running — 2 ahead of you"* is honest and rare).

---

## 12. Test plan

**Unit** — AST complexity on 40 labelled snippets · empirical fit on synthetic timing curves · paste classifier on 30 cases · trace coalescing · alignment scorer on 20 hand-labelled transcript+edit pairs.

**Security [GATE]** — the red-team suite from §6.3, automated in CI where possible. Any escape is a P0.

**Integration** — 30 real solutions across 4 languages × 10 problems; assert correct pass/fail, no timeouts on correct solutions, complexity classification accuracy.

**Load** — 50 concurrent runs; assert p99 < 5 s and no queue starvation.

**Manual QA** (10 min): write a brute force, then refactor mid-round → confirm the replay shows the approach change · trigger a compile error → confirm free retry · disconnect and reconnect → confirm code is intact · run with an infinite loop → confirm clean timeout.

---

## 13. Metrics & acceptance gates

| ID | Metric | Target |
|---|---|---|
| AC-7.1 **[GATE]** | Sandbox escapes | 0 |
| AC-7.2 **[GATE]** | Code never lost on disconnect | 100% recovery |
| AC-7.3 **[GATE]** | Judge p99 | ≤ 3 s typical, ≤ 5 s hidden suite |
| AC-7.4 | Correct reference solutions never TLE | 100% across all 4 languages |
| AC-7.5 | Complexity classification vs human label | ≥ 0.80 agreement on a 60-problem set |
| AC-7.6 | Trace completeness (events captured / events emitted) | ≥ 98% |
| AC-7.7 | Compile errors scored as correctness failures | 0 |
| AC-7.8 | Students who rate the replay "useful" | ≥ 80% |

---

## 14. Build order

| Day | Task |
|---|---|
| 1 | Judge0 self-hosted, hardened config, health checks |
| 2 | Execution API + per-language limits + reference-solution calibration script |
| 3 | Security red-team suite + fixes |
| 4 | Monaco integration, stubs, language select, textarea fallback |
| 5 | Test panel with streaming results + student-added tests |
| 6 | Autosave (local + server) + disconnect recovery |
| 7 | Trace capture, coalescing, beacon, server ingest |
| 8 | Phase detection + thrash + read-time metrics |
| 9 | Static complexity (Python + Java first) |
| 10 | Empirical scaling harness |
| 11 | Narration alignment |
| 12 | Paste classification + M18 hand-off |
| 13 | Coding replay UI in the report |
| 14 | Load test, a11y pass, mobile exclusion logic |

---

## 15. Open decisions

1. **Autocomplete on or off?** Off, per §8. But real interviews increasingly happen in a real IDE. Proposal: revisit in Year 2 with an "IDE mode" flag and score the two separately.
2. **Do we show hidden test results at the end of the round or only in the report?** Proposal: **report only** — showing them at the round end invites a "just one more try" loop that breaks the interview frame.
3. **Should the interviewer be able to see the buffer live and comment mid-solve?** It's the most realistic behaviour and the most likely to feel intrusive. Proposal: enabled in Mock/Final Boss at most once per problem, on a real trigger (stuck > 90 s with no edits), off in Practice.
4. **Language multipliers** need per-problem calibration, which is authoring overhead. Proposal: automate it — the authoring tool runs the reference solutions and fills the multipliers.
5. **Peer/collaborative coding** (two students, one buffer) is a Year-2 feature but the Yjs choice keeps the door open. Confirm nobody builds a non-CRDT shortcut in Phase 1.
