# M07 · Live Coding and Auto-Judge

A real editor, a real runtime, and an interviewer who watches you type. The student writes code while talking. It runs against hidden tests in a sandbox, its complexity is estimated two ways, and a coding trace records when they paused, when they thrashed, when the approach changed, and whether what they said matched what they did. The report ends with a replay of the round.

Spec: `plan_in_depth/M07_Live_Coding.md` on the `todo` branch, with running status in `M07_Live_Coding_TODO.md`.

It works fully offline. With an `OPENROUTER_API_KEY` or `ANTHROPIC_API_KEY`, hints and code review are written by a model. Without one, every path has a rule-based fallback.

## Run

Needs Python 3.12+ and Docker (for the sandbox). There is no frontend build step.

```bash
docker build -t lcs-sandbox:1 sandbox
cd backend
pip install -r requirements.txt
uvicorn app.main:app
```

The image is built once (about 1 GB: Python, Node, g++ and a JDK). Open http://localhost:8000. With the image present, `SANDBOX=auto` runs all four languages in one-shot containers. Without it, a local subprocess runner handles only Python and other languages are scored by reading. `docker compose up --build` also works, but the app container has no Docker socket, so it uses the Python-only runner (or Judge0 via `JUDGE0_URL`).

## What's in a round

- **Editor.** Monaco with Python, Java, C++ and JavaScript (`Ctrl/Cmd+Enter` runs). If Monaco doesn't load, a plain textarea keeps run, tests and autosave working. Go, Rust, TypeScript and C# can be written but not run, and the student is told up front.
- **Tests.** 3 visible tests run on every Run. Submit runs the hidden suite: edge cases, stress inputs with calibrated time limits, and one adversarial case per problem revealed only in the report. Students can add their own tests, and a test that catches a bug in their own code counts in their favour.
- **Compile errors are free.** They never count as failed runs.
- **Interviewer.** Probes reference the live buffer: "walk me through line 7" after a paste, "what makes the loop on line 4 stop?" after a timeout, or "you said O(n), but this ran 4x slower when I doubled the input".
- **Narration.** Browser speech recognition (or a "type instead" box) sends timestamped utterances, aligned against the edit timeline in 15-second windows.
- **Trace.** Edits are coalesced in the browser and flushed every 2 s or 200 events. Code is saved locally every 2 s and to the server every 10 s, so a reload restores it.
- **Report and replay.** A score out of 100 (correctness 50, efficiency 15, quality 15, process 20), all four test tiers, complexity three ways (static, empirical, and what the student said), and a replay with phases, approach changes, silent stretches and a code scrubber.

No score, complexity or hidden result is shown during the round. Coding rounds are skipped on screens under 768 px.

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

All routes are under `/v1/coding`. Routes with a `{turn_id}` need that turn's token, as the `X-Turn-Token` header or `?token=`. The check is a router-level dependency, so a new route can't forget it.

| Route | Purpose |
|---|---|
| `GET /problems`, `GET /problems/{question_id}?language=` | Problem list, and stubs, visible tests and constraints |
| `POST /turns` | Start a round and get `turn_id`, `token` and the problem |
| `GET /{turn_id}` | Round state for reconnect |
| `POST /{turn_id}/run` | Visible and own tests (`Accept: application/x-ndjson` streams each test) |
| `POST /{turn_id}/submit` | Final submit and report (or `compile_error`, a free retry) |
| `POST /{turn_id}/tests` | Add an own test |
| `POST /{turn_id}/trace`, `/autosave`, `/narration`, `/language` | Edit events, autosave, narration, language switch |
| `GET /{turn_id}/replay`, `/complexity` | Coding trace and complexity estimate (after the round) |
| `WS /{turn_id}/live` | Server push of hints, probes and level |

Also `GET /api/health` (what this deployment can run) and `GET /api/module` (the manifest).

## Sandbox

`backend/app/sandbox.py` has three runners, selected by `SANDBOX`:

| Value | What it is | Languages |
|---|---|---|
| `docker` | A one-shot container per run: no network, read-only root, 64 MB tmpfs, 256 MB memory, pid cap, 1 CPU, uid 10001, no capabilities, default seccomp. Optional gVisor | All 4 |
| `judge0` | Self-hosted Judge0 (implemented, untested here: needs cgroup v1) | All 4 |
| `local` | Subprocess with rlimits, for development only | Python |
| `auto` | `docker` if the image exists, otherwise `local` | |

A small pool of pre-started containers hides start-up time. Each serves exactly one run and is then destroyed, and the 8-second wall clock starts when the program starts. Programs only receive test arguments, and the backend compares outputs, so expected answers never enter the sandbox. Output is capped at 64 KB. Red-team results are in [`docs/security-redteam.md`](docs/security-redteam.md): 13 attacks, 0 escapes.

## Configuration

All optional (see `.env.example`).

| Variable | Default | Purpose |
|---|---|---|
| `OPENROUTER_API_KEY`, `ANTHROPIC_API_KEY` | empty | Model-written hints and reviews |
| `LLM_PROVIDER`, `HELPER_MODEL`, `JUDGE_MODEL` | from the key | Provider and models |
| `SANDBOX` | `auto` | `auto`, `docker`, `judge0` or `local` |
| `SANDBOX_IMAGE` | `lcs-sandbox:1` | Image for the docker runner |
| `SANDBOX_DOCKER_RUNTIME` | empty | For example `runsc` for gVisor |
| `SANDBOX_POOL` | 8 | Warm single-use containers |
| `SANDBOX_MEMORY_MB` | 256 | Memory per run |
| `SANDBOX_PIDS` | 64 | Process cap per run |
| `SANDBOX_WALL_MS` | 8000 | Wall-clock kill |
| `SANDBOX_STARTUP_S` | 20 | Allowed container start time |
| `SCALING_CAP_MS` | 15000 | Cap for empirical-complexity runs |
| `JUDGE_WORKERS` | 8 | Concurrent runs (more wait in a queue) |
| `JUDGE0_URL`, `JUDGE0_TOKEN` | | When `SANDBOX=judge0` |
| `REDIS_URL` | empty | Mirror rounds to Redis so they survive a restart |

## Layout

```
module.json          manifest: dependencies, each optional with an on_missing message
sandbox/Dockerfile   the four-language sandbox image
docs/                security red-team results
frontend/index.html  the whole UI
ui/                  the React version the platform shell mounts at /code
backend/app/
  main.py            FastAPI app, sandbox pool, /api/health, /api/module
  api.py             /v1/coding routes and access check
  engine.py          per-turn engine: runs, submit, trace, hints, probes
  sandbox.py         docker, judge0 and local runners, warm pool, queue
  codegen.py         starter stubs and test drivers
  problems.py        problem bank
  judge.py           grading, scoring, report
  complexity.py      static and empirical complexity
  trace.py           edit events, metrics, paste classification
  narration.py       narration alignment
  interviewer.py     live probes
  replay.py          coding trace and replay timeline
  helper.py          hint policy and generation
  session.py         turn state, skill estimator
  llm.py             OpenRouter and Anthropic wrapper with fallbacks
backend/scripts/     calibrate.py (time limits), loadtest.py (latency and bursts)
backend/tests/
```

## Test

```bash
cd backend && python -m pytest -q
```

About 185 tests, roughly 6 minutes with the docker runner. Docker-dependent tests skip when the image isn't built. Run `python scripts/calibrate.py` after changing a problem or the sandbox image.

## React screen (`ui/`)

The same coding screen as a React module, mounted by the platform shell at `/code`. It talks to this backend's `/v1/coding` API: the backend keeps the problem, hidden tests and sandbox, and the screen only sends code and shows results. It also holds a DSA route map and the interview and AI-assisted variants. See `ui/README.md`.

```bash
cd ui && npm install && npm run dev
```

It runs on http://localhost:5207. `frontend/index.html` still works on its own.

## Adding a problem

In `backend/app/problems.py`: a typed signature, a Python reference, Java, C++ and JavaScript references in `REFS`, 3 visible, about 4 hidden, 2 stress and 1 adversarial test, a 4-rung hint ladder, the approach concepts, and an input generator for scaling runs. Then run `scripts/calibrate.py` and the tests. `test_reference_solutions_never_time_out_in_any_language` must pass.

## Known limits

- Judge latency depends on the Docker host. On the development machine, typical-run p99 is 0.6 s for Python, 0.2 s for JavaScript, 1.7 s for C++ and 4.3 s for Java. A burst larger than the warm pool waits for new containers (16 at once: p99 24 s).
- Yjs isn't used yet. The buffer is a plain string with snapshots.
- Concepts are a fixed lexicon, not embeddings.
- The 150 problems include 6 originals, 14 in `problems_neetcode.py` and 130 in `app/data/practice.json`. The new bank uses next-index arrays for linked lists, parent or level-order arrays for trees and adjacency matrices for graphs. Its Python references live in `app/practice_refs.py` and the other three languages in `app/data/practice_refs.json`. Problems without a calibration entry use default stress limits until calibrated with Docker.
