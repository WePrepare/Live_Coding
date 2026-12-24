# M07 · Live coding surface & auto-judge

A real editor, a real runtime, and an interviewer who is watching you type. The student writes
code while talking; we run it against hidden tests in a sandbox, estimate its complexity two
ways, and record the **coding trace**: when they paused, when they thrashed, when the approach
changed, and whether what they said matched what they did. The report ends with a replay of
the round.

The spec is `plan_in_depth/M07_Live_Coding.md` on the `todo` branch, and its running status
is `M07_Live_Coding_TODO.md` next to it.

Works fully offline. With an `OPENROUTER_API_KEY`, `ANTHROPIC_API_KEY` or `GROQ_API_KEY`, hints are written by
a model and the code is reviewed by one; without a key, every path has a rule-based fallback.

## Contents

- [Run it](#run-it)
- [What's in a round](#whats-in-a-round)
- [API](#api)
- [Sandbox](#sandbox)
- [Configuration](#configuration)
- [Project layout](#project-layout)
- [Tests and scripts](#tests-and-scripts)
- [Adding problems](#adding-problems)
- [Known limits](#known-limits)

## Run it

Requires Python 3.12+ and Docker (for the sandbox). No frontend build step.

```bash
docker build -t lcs-sandbox:1 sandbox          # once: Python, Node, g++, JDK in one image (~1 GB)
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env                       # optional: add a model key
uvicorn app.main:app                             # open http://localhost:8000
```

With the image present, `SANDBOX=auto` (the default) runs all four languages in one-shot
containers. Without it, no code is run and every submission is scored by reading.

To develop without Docker, put `SANDBOX=local` in `.env`. That runs Python in a plain subprocess
with **no sandbox**: the code can read your files and use the network. Use it only where you are
the only user.

`docker compose up --build` still works, but the app container has no Docker socket, so it runs
no code unless you set `SANDBOX_COMPOSE=judge0` and point `JUDGE0_URL` at a Judge0.

## What's in a round

- **Editor.** Monaco with Python, Java, C++ and JavaScript (lazy-loaded, autocomplete off,
  `Ctrl/Cmd+Enter` runs). If Monaco doesn't load, a plain textarea keeps run, tests and
  autosave working. Go, Rust, TypeScript and C# can be written but not run: the student is told
  up front, and the code is scored by reading.
- **Tests.** 3 visible sanity tests run on every Run and stream back one at a time. Submit
  runs the hidden suite: edge cases, large stress inputs with calibrated per-language time
  limits, and one adversarial case per problem that's revealed only in the report. Students
  can add their own tests (validated inline). A test that catches a bug in their own code
  counts in their favour.
- **Compile errors are free.** They never count as failed runs, and a submit that doesn't
  compile is a free retry.
- **Interviewer.** The left panel is always visible. Probes reference the live buffer:
  "walk me through line 7" after an external paste, "what makes the loop on line 4 stop?"
  after a timeout, "you said O(n), but this ran 4× slower when I doubled the input" when the
  stated and measured complexity disagree. The hint helper from the original app is still
  there, sized to the student's live skill estimate.
- **Narration.** The browser's speech recognition (or the "type instead" box) sends
  timestamped utterances, aligned against the edit timeline in 15-second windows.
- **Trace.** Edits are coalesced in the browser, flushed every 2 s or 200 events, on every
  run and when the tab is hidden, with `sendBeacon` on unload. Code is saved to
  `localStorage` every 2 s and to the server every 10 s, so a reload or disconnect restores it.
- **Report and replay.** The score out of 100 (correctness 50, efficiency 15, quality 15,
  process 20), all four test tiers, complexity three ways (static from the AST, empirical from
  scaled runs, what the student said), and the replay: phases ("brute force: nested loops" →
  "hash map approach"), approach changes, silent stretches, how much of what they said matched
  what they did, and a scrubber through the code snapshots.

No score, complexity or hidden result is shown during the round (§2.3). Coding rounds are
skipped on screens narrower than 768 px.

## Company practice sets

The platform’s Live coding page (`/code`) supports company, difficulty and topic
filters. They work together. **Clear filters** restores all 150 problems across 12 topics.
Choose a company in the problem picker to practice its focus patterns. Select
`All companies` to restore the full bank. Sets combine curated exercises with
pattern matches. They don't document questions from actual interviews.

From `backend/`, run `python scripts/derive_pattern_sets.py` to refresh only
`pattern-match` rows in `app/data/company_problems.csv`. Then run
`python scripts/import_company_index.py` to rebuild the index and
`python scripts/import_company_index.py --check` to verify it.

## API

All under `/v1/coding`. Every route with a `{turn_id}` needs that turn's token, as the
`X-Turn-Token` header or `?token=` (for `sendBeacon` and the WebSocket). The check is a
router-level dependency, so a new route can't forget it.

| Route | Purpose |
|---|---|
| `GET /problems` | Problem list (stand-in for M5) |
| `GET /problems/{question_id}?language=` | Stubs for every language, visible tests, constraints |
| `POST /turns` | Start a round (stand-in for M6) → `turn_id`, `token`, problem |
| `GET /{turn_id}` | Round state for reconnect: latest server copy of the buffer |
| `POST /{turn_id}/run` | Visible + own tests → RunResult; `Accept: application/x-ndjson` streams each test |
| `POST /{turn_id}/submit` | Final submit → report (or `compile_error`, free retry) |
| `POST /{turn_id}/tests` | Add an own test (422 with an inline message if malformed) |
| `POST /{turn_id}/trace` | Batched EditEvents (JSON or text/plain for beacons) |
| `POST /{turn_id}/autosave` | `{source, language, t_ms}` |
| `POST /{turn_id}/narration` | `{t_ms, text, dur_ms, source}` |
| `POST /{turn_id}/language` | Switch language |
| `GET /{turn_id}/replay` | Coding trace, phases, runs, alignment, timeline (after the round) |
| `GET /{turn_id}/complexity` | ComplexityEstimate (after the round) |
| `WS /{turn_id}/live` | Server push: hints, probes, level. Client: `code`, `help`, `ping` |

Plus `GET /api/health` (what this deployment can run) and `GET /api/module` (the manifest).

## Sandbox

`backend/app/sandbox.py`, with three runners:

| `SANDBOX` | What it is | Languages |
|---|---|---|
| `docker` | One-shot container per run from `lcs-sandbox:1`: no network, read-only root, 64 MB tmpfs, 256 MB memory, pid cap, 1 CPU, uid 10001, no capabilities, no-new-privileges, default seccomp. Optional gVisor (`SANDBOX_DOCKER_RUNTIME=runsc`). | all 4 |
| `judge0` | Self-hosted Judge0 (implemented, untested here: it needs cgroup v1) | all 4 |
| `local` | Subprocess with rlimits and **no sandbox**, for single-user development only | Python |
| `auto` | `docker` if the image exists, else nothing is run | |

Starting a container takes seconds on some hosts, so the docker runner keeps a small pool
of pre-started containers. **Each one serves exactly one run and is then destroyed.** The
8-second wall clock starts when the program starts, not when Docker is asked.

Programs only ever receive test **arguments**; the backend compares outputs, so expected
answers never enter the sandbox. Student output is captured in-process and capped at 64 KB.

The red-team results are in [`docs/security-redteam.md`](docs/security-redteam.md): 13
attacks, 0 escapes, automated in `tests/test_security.py`.

## Configuration

Environment variables (see `.env.example`); all optional.

| Variable | Default | Purpose |
|---|---|---|
| `OPENROUTER_API_KEY` / `ANTHROPIC_API_KEY` / `GROQ_API_KEY` | empty | Model-written hints and reviews; empty = offline fallbacks |
| `LLM_PROVIDER`, `HELPER_MODEL`, `JUDGE_MODEL` | from the key | Provider and models |
| `SANDBOX` | `auto` | `auto`, `docker`, `judge0` or `local` |
| `SANDBOX_IMAGE` | `lcs-sandbox:1` | Image for the docker runner |
| `SANDBOX_DOCKER_RUNTIME` | empty | e.g. `runsc` for gVisor |
| `SANDBOX_POOL` | `8` | Warm single-use containers |
| `SANDBOX_MEMORY_MB` | `256` | Memory per run |
| `SANDBOX_PIDS` | `64` | Process/thread cap per run |
| `SANDBOX_WALL_MS` | `8000` | Wall-clock kill (EC-7.1) |
| `SANDBOX_STARTUP_S` | `20` | How long a container may take to start (separate from the wall clock) |
| `SCALING_CAP_MS` | `15000` | Cap for the empirical-complexity runs |
| `JUDGE_WORKERS` | `8` | Concurrent runs; more wait in a queue (shown as "N ahead of you") |
| `JUDGE0_URL`, `JUDGE0_TOKEN` | | When `SANDBOX=judge0` |
| `REDIS_URL` | empty | Mirror rounds to Redis so they survive a restart |

## Project layout

```
module.json            M07 manifest: dependencies, each optional with an on_missing message
sandbox/Dockerfile     the four-language sandbox image
docs/                  security red-team results
frontend/index.html    the whole UI: editor, tests, interviewer panel, report + replay
backend/app/
  main.py          FastAPI app, lifespan (sandbox pool), /api/health, /api/module
  api.py           /v1/coding routes + router-level access check
  engine.py        per-turn engine: runs, submit, trace ingest, hints, probes
  sandbox.py       program assembly, docker / judge0 / local runners, warm pool, queue
  codegen.py       starter stubs and test drivers for Python, Java, C++, JavaScript
  languages.py     which languages exist and which are executed
  problems.py      problem bank: typed signatures, 4 test tiers, references in 4 languages
  calibration.json per-problem time limits from the reference solutions
  judge.py         grading, scoring, report
  complexity.py    static (ast / tree-sitter) + empirical complexity, concepts
  trace.py         EditEvent, coalescing, metrics, paste classification
  narration.py     narration alignment
  interviewer.py   live probes that reference the buffer
  replay.py        coding trace + replay timeline for the report
  helper.py        hint policy and generation (unchanged rules)
  session.py       turn state, skill estimator, Redis-mirrored store
  analysis.py      Python AST checks
  llm.py           OpenRouter / Anthropic / Groq wrapper with fallbacks
backend/scripts/
  calibrate.py     re-measure time limits (FR-7.4)
  loadtest.py      judge latency and burst load (AC-7.3)
backend/tests/     pytest
```

## Tests and scripts

```bash
cd backend
python -m pytest -q                 # ~185 tests, ~6 min with the docker runner
python scripts/calibrate.py         # after changing a problem or the sandbox image
python scripts/loadtest.py          # p50/p99 per language; --concurrent 50 for a burst
```

Docker-dependent tests skip when the image isn't built.

## Adding problems

In `backend/app/problems.py`: a typed signature (`int`, `bool`, `str`, `int[]`, `int[][]`), a
Python reference, Java / C++ / JavaScript references in `REFS`, 3 visible, ~4 hidden, 2 stress
and 1 adversarial test, a 4-rung hint ladder, the approach concepts, and an input generator for
the scaling runs. Then run `scripts/calibrate.py` and the test suite:
`test_reference_solutions_never_time_out_in_any_language` must pass.

## Known limits

- **Judge latency depends on the Docker host.** On the development machine (4 cores, a slow
  daemon: about 4 s to create a container), typical-run p99 is 0.6 s for Python, 0.2 s for
  JavaScript, 1.7 s for C++ and 4.3 s for Java. A burst bigger than the warm pool waits for new
  containers (16 at once: p99 24 s).
- **Yjs isn't used yet.** The buffer is a plain string with snapshots; the spec's CRDT is for
  server-side observation and later peer modes, and is deferred (see the TODO).
- **Concepts are a fixed lexicon**, not embeddings: offline and inspectable, but narrower.
- The 150 problems include 6 originals, 14 in `problems_neetcode.py` and 130 in `app/data/practice.json`. The new bank uses next-index arrays for linked lists, parent or level-order arrays for trees and adjacency matrices for graphs. Its Python references live in `app/practice_refs.py` and the other three languages in `app/data/practice_refs.json`. Problems without a calibration entry use default stress limits until calibrated with Docker.

## The React screen (`ui/`)

`ui/` is the same coding screen as a React module, the one the platform shell mounts at `/code`. It has the editor
themes, the test panel and the interviewer card, and it talks to this backend's `/v1/coding` API (`ui/src/remote.ts`):
the backend keeps the problem, the hidden tests and the sandbox; the screen only sends code and shows what comes back.
`frontend/index.html` is unchanged and still works on its own.

It also holds a DSA route map (`/?view=roadmap`) and the interview and AI-assisted variants. See `ui/README.md`.

```bash
cd ui && npm install
npm run dev            # http://localhost:5207 ; /?backend=on&problem=two-sum runs a real round
npm test && npm run typecheck
```

The shell reads it as source from `Live_Coding/ui` (see the shell's `vite.config.ts`).
