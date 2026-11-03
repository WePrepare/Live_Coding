# M07: live coding surface & auto-judge

Browser coding rounds: a sandboxed judge for four languages, a coding trace, complexity
estimates, narration alignment, interviewer probes, and a replay in the report. Built on the
original Livecode app (judge + adaptive helper).

The spec and the running TODO live on the `todo` branch (`plan_in_depth/`). Read the TODO
before starting work, and update it when something lands.

## Stack
- Backend: Python 3.12, FastAPI, WebSockets, pydantic, httpx, `anthropic` SDK (async), Redis (optional), tree-sitter
- Sandbox: one-shot Docker containers from `sandbox/Dockerfile` (`SANDBOX=docker`/`auto`), Judge0 (`judge0`), or a Python-only subprocess (`local`)
- Frontend: single `frontend/index.html`, Monaco from cdnjs, vanilla JS, no build step
- Tests: pytest

## Layout
```
module.json         manifest: depends_on, all optional, each with an on_missing message
sandbox/Dockerfile  the four-language sandbox image (build: docker build -t lcs-sandbox:1 sandbox)
backend/app/
  main.py         FastAPI app, lifespan (warm pool), /api/health, /api/module
  api.py          /v1/coding routes; enforce_access is a router-level dependency
  engine.py       per-turn engine (runs, submit, trace, hints, probes); live socket pushes
  sandbox.py      program assembly, docker/judge0/local runners, warm pool, judge queue
  codegen.py      stubs and drivers per language
  problems.py     problem bank (typed signatures, 4 tiers, references in 4 languages)
  calibration.json  time limits from scripts/calibrate.py
  judge.py        grading, scoring, report
  complexity.py   static + empirical complexity, concept vocabulary
  trace.py / narration.py / interviewer.py / replay.py
  helper.py       hint POLICY and generation
  session.py      turn state + store
backend/scripts/  calibrate.py, loadtest.py
backend/tests/    pytest (docker tests skip without the image)
docs/security-redteam.md
```

## Commands
- Dev server: `cd backend && uvicorn app.main:app` then open http://localhost:8000
- Tests: `cd backend && python -m pytest -q`
- Recalibrate time limits: `cd backend && python scripts/calibrate.py`
- Latency: `cd backend && python scripts/loadtest.py`

## Rules that must never be broken
1. Expected outputs never enter the sandbox. Drivers return raw function output; `judge.grade()` compares in the backend.
2. The judge never sees hint text. It may only use hint count and rung for the process score.
3. The helper never writes a complete solution and never mentions hidden or stress tests.
4. Every LLM call has a non-LLM fallback. The app must work with no API key.
5. Hint generation runs as a background task outside the engine lock; runs and submits never wait on an LLM hint.
6. Activity for idle detection = code structure change, not keystrokes.
7. No frontend build step or framework. Keep `index.html` self-contained.
8. A sandbox container serves exactly one run, then is destroyed. Never reuse one, and never mount the Docker socket into anything students can reach.
9. Compile errors are never correctness failures (FR-7.12). A submit that doesn't compile is a free retry.
10. Nothing scored is shown during the round: no score, complexity or hidden result until the report (§2.3).
11. Every `/v1/coding` route has a caller in `index.html` (`test_every_coding_route_has_a_client_in_the_frontend`).
12. When we can't execute, say so up front and score by reading, marked `execution_unavailable`. Never guess a number we didn't measure.

## Conventions
- Async everywhere on the request path. No blocking calls in the event loop.
- Tune behaviour through `POLICY` (helper.py), `WEIGHTS`/`RUNG_PENALTY`/`MARKER_BONUS` (judge.py), `LIMITS` (interviewer.py) and config, not scattered constants.
- New problems: references in all 4 languages, 3 visible / ~4 hidden / 2 stress / 1 adversarial, hint ladder, approach concepts, a scaling generator; then `scripts/calibrate.py`.
- After any change to sandbox, judge, helper, engine or codegen: run the full test suite.
- UI copy: sentence case, plain verbs, errors say what happened and how to fix it.
