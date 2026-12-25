"""M07 API surface (§7), mounted at /v1/coding.

Access is enforced once, at the router: every route with a {turn_id} requires that turn's
token (header `X-Turn-Token`, or `?token=` for sendBeacon and WebSockets, which can't set
headers). A per-route check is the one somebody omits on the sixteenth endpoint.

Stand-ins for modules that aren't wired yet (see module.json): problem listing (M5) and turn
creation (M6). They are marked as such and are the only routes without a turn token.
"""
from __future__ import annotations

import asyncio
import hmac
import json
import time
from typing import Any, Literal

from fastapi import (APIRouter, BackgroundTasks, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect,
                     WebSocketException)
from starlette.requests import HTTPConnection
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ai_core.identity import Role, principal_from_headers

from . import engine as engines
from . import practice_state
from . import company_index, m04_report
from .languages import LANGUAGES
from .problems import PROBLEMS, get_problem
from .sandbox import can_execute, runner_name
from .session import Session, store
from .trace import TraceBatch

async def enforce_access(conn: HTTPConnection) -> None:
    """Router-level, for HTTP and WebSocket alike: no turn route can be reached without its token.

    Routes without a {turn_id} (problem listing, turn creation) are the M5/M6 stand-ins.
    """
    turn_id = conn.path_params.get("turn_id")
    if turn_id is None:
        return
    is_ws = conn.scope["type"] == "websocket"
    token = conn.headers.get("x-turn-token") or conn.query_params.get("token") or ""
    s = await store.get(turn_id)
    if s is None:
        if is_ws:
            raise WebSocketException(code=4404, reason="unknown round")
        raise HTTPException(404, "That coding round doesn't exist (or has expired).")
    if not hmac.compare_digest(token, s.token):
        if is_ws:
            raise WebSocketException(code=4403, reason="wrong token")
        raise HTTPException(403, "This round belongs to another session. Reload to start a new one.")


router = APIRouter(prefix="/v1/coding", dependencies=[Depends(enforce_access)], tags=["coding"])


async def _engine(turn_id: str) -> engines.TurnEngine:
    eng = await engines.engine_for(turn_id)
    if eng is None:
        raise HTTPException(404, "That coding round doesn't exist (or has expired).")
    return eng


# --------------------------------------------------------------------------- bodies

class TurnCreate(BaseModel):
    question_id: str
    language: str = "python"
    level: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    mode: Literal["practice", "mock"] = "practice"


class SourceBody(BaseModel):
    language: str
    source: str = Field(max_length=20000)


class SubmitBody(SourceBody):
    gave_up: bool = False


class TestBody(BaseModel):
    args: Any
    expected: Any = None
    has_expected: bool = True


class AutosaveBody(BaseModel):
    source: str = Field(max_length=20000)
    language: str | None = None
    t_ms: int | None = None


class NarrationBody(BaseModel):
    t_ms: int = Field(ge=0)
    text: str = Field(min_length=1, max_length=2000)
    dur_ms: int | None = None
    source: Literal["speech", "typed"] = "speech"


class LanguageBody(BaseModel):
    language: str


def _check_language(lang: str) -> None:
    if lang not in LANGUAGES:
        raise HTTPException(422, f"Unknown language '{lang}'. Pick one from the list.")


# --------------------------------------------------------------------------- open routes (M5 / M6 stand-ins)

@router.get("/problems")
async def list_problems(company: str | None = None):
    """All problems, or only one company's practice set (`?company=Amazon`, case-insensitive).
    An unknown company gives an empty list."""
    items = list(PROBLEMS.values())
    if company:
        name = company_index.resolve(company)
        keep = set(company_index.COMPANIES[name]["problems"]) if name else set()
        items = [p for p in items if p.id in keep]
    return [{**p.summary(), "companies": company_index.companies_for(p.id)} for p in items]


@router.get("/companies")
async def list_companies():
    return company_index.listing()


@router.get("/problems/{question_id}")
async def problem(question_id: str, language: str = "python"):
    """Stub + visible tests + constraints. Hidden and adversarial tests never leave the server."""
    p = get_problem(question_id)
    if not p:
        raise HTTPException(404, "Unknown problem.")
    _check_language(language)
    out = p.public(language)
    for lang in out["languages"]:
        lang["runnable"] = can_execute(lang["id"])
    return out


@router.post("/turns")
async def create_turn(body: TurnCreate, request: Request):
    """Starts a coding turn. On the platform M6 owns this; here it is the local stand-in.

    The signed-in student, when the shell sends one, is kept on the round so a submit can
    be recorded in M04 (m04_report.py, 2026-11-22). Anonymous rounds work as before."""
    p = get_problem(body.question_id)
    if not p:
        raise HTTPException(404, "Unknown problem.")
    _check_language(body.language)
    engines.forget(store.drop_old())
    s = Session(problem_id=p.id, declared_level=body.level, code=p.stub(body.language),
                language=body.language, mode=body.mode,
                candidate_id=m04_report.student_of(dict(request.headers)))
    s.last_structure = engines.structure_hash(s.code, s.language, p.function_name)
    s.snapshot(s.code, s.language, 0)
    engines.register(s, p)
    await store.save(s)
    pub = p.public(body.language)
    for lang in pub["languages"]:
        lang["runnable"] = can_execute(lang["id"])
    return {"turn_id": s.id, "token": s.token, "started_at": s.started_at, "language": s.language, "mode": s.mode,
            "problem": pub, "runner": runner_name(), "executed": can_execute(s.language)}


# --------------------------------------------------------------------------- turn routes

# --------------------------------------------------------------------------- the student's practice
# Progress and drafts from the shell's coding page, kept with the account (e2e 2026-12-20, finding
# 25): the page used to keep them in one browser's localStorage only. Who is asking is the shell's
# signed identity, never a header a browser can set.


def _student(request: Request) -> str:
    principal = principal_from_headers(dict(request.headers))
    if principal is None or principal.role is not Role.student or not principal.candidate_id:
        raise HTTPException(401, "Sign in as a student to keep your practice.")
    return principal.candidate_id


class StateValue(BaseModel):
    value: str = Field(max_length=practice_state.MAX_VALUE)


@router.get("/practice/state")
def get_practice_state(request: Request) -> dict:
    """Everything the coding page kept for the signed-in student, key by key."""
    return {"items": practice_state.read_all(_student(request))}


@router.put("/practice/state/{key}")
def put_practice_state(key: str, body: StateValue, request: Request) -> dict:
    student = _student(request)
    if not practice_state.KEY.match(key):
        raise HTTPException(422, "That can't be kept.")
    try:
        practice_state.write(student, key, body.value)
    except practice_state.Full:
        raise HTTPException(409, "Too much kept already; clear some drafts first.") from None
    return {"saved": key}


@router.delete("/candidate/{candidate_id}", tags=["rights"])
async def erase_candidate(candidate_id: str, request: Request) -> dict:
    """Settings \u203a Your data: the student's kept progress and drafts go, and every round they
    started (its code, what they said and its result)."""
    principal = principal_from_headers(dict(request.headers))
    if principal is None or not (principal.is_self(candidate_id) or principal.role is Role.admin):
        raise HTTPException(403, "You can only erase your own practice.")
    rounds = await store.erase(candidate_id)
    engines.forget(rounds)
    return {"erased": candidate_id, "removed": practice_state.erase(candidate_id) + len(rounds)}


@router.get("/{turn_id}")
async def turn_state(turn_id: str):
    """For reconnect (EC-7.9): the server's copy of the buffer and where the round stands."""
    eng = await _engine(turn_id)
    s = eng.session
    return {"turn_id": s.id, "problem_id": s.problem_id, "language": s.language, "mode": s.mode,
            "started_at": s.started_at, "elapsed_ms": s.now_ms(), "submitted": s.submitted,
            "autosave": s.autosave, "source": (s.autosave or {}).get("source") or s.code,
            "student_tests": s.student_tests, "received_seqs": len(s.received_seqs),
            "report": s.final_report if s.submitted else None}


@router.post("/{turn_id}/run")
async def run(turn_id: str, body: SourceBody, request: Request):
    """Visible tests + the student's own tests. `Accept: application/x-ndjson` streams each
    test result as it completes (§6.4); otherwise one RunResult."""
    _check_language(body.language)
    eng = await _engine(turn_id)
    if eng.session.submitted:
        raise HTTPException(409, "This round is already submitted.")
    if "application/x-ndjson" not in request.headers.get("accept", ""):
        return await eng.run(body.language, body.source)

    q: asyncio.Queue = asyncio.Queue()

    async def work():
        try:
            rr = await eng.run(body.language, body.source, on_event=q.put_nowait)
            q.put_nowait({"type": "cancelled"} if rr.get("cancelled") else {"type": "result", "result": rr})
        except Exception as e:  # pragma: no cover - surfaced to the client as a line
            q.put_nowait({"type": "error", "message": f"Run failed on the server: {e}"})
        q.put_nowait(None)

    task = asyncio.create_task(work())

    async def lines():
        try:
            while (item := await q.get()) is not None:
                yield json.dumps(item, default=str) + "\n"
        finally:
            if not task.done():
                await asyncio.wait({task}, timeout=0)

    return StreamingResponse(lines(), media_type="application/x-ndjson")


@router.post("/{turn_id}/submit")
async def submit(turn_id: str, body: SubmitBody, background: BackgroundTasks):
    """Final submit. Hidden results go to the report only (open decision 2). A compile error
    returns {status: compile_error, retry: true} and the round stays open (FR-7.12)."""
    _check_language(body.language)
    eng = await _engine(turn_id)
    was_submitted = eng.session.submitted
    out = await eng.submit(body.language, body.source, gave_up=body.gave_up)
    # The round on the student's record (good_and_bads #17), once, after the
    # response: M04 being down never touches the result.
    if out.get("status") == "submitted" and not was_submitted:
        background.add_task(
            m04_report.report,
            candidate_id=eng.session.candidate_id,
            turn_id=eng.session.id,
            source=body.source,
            approach_concepts=list(eng.problem.approach_concepts),
            final=out.get("report") or {},
        )
    return out


@router.post("/{turn_id}/tests")
async def add_test(turn_id: str, body: TestBody):
    eng = await _engine(turn_id)
    t, err = await eng.add_test(body.args, body.expected, body.has_expected)
    if err:
        raise HTTPException(422, err)          # EC-7.11: shown inline, never counted against them
    return t


@router.post("/{turn_id}/trace")
async def trace(turn_id: str, request: Request):
    """Batched EditEvents. Accepts text/plain too, because sendBeacon can't set a JSON content type."""
    eng = await _engine(turn_id)
    try:
        batch = TraceBatch.model_validate_json(await request.body())
    except Exception as e:
        raise HTTPException(422, f"Trace batch didn't validate: {str(e)[:200]}")
    return await eng.ingest_trace(batch)


@router.post("/{turn_id}/autosave")
async def autosave(turn_id: str, body: AutosaveBody):
    if body.language:
        _check_language(body.language)
    eng = await _engine(turn_id)
    return await eng.autosave(body.source, body.language, body.t_ms)


@router.post("/{turn_id}/narration")
async def narration(turn_id: str, body: NarrationBody):
    """Utterances with timestamps. On the platform these come from M6's voice pipeline."""
    eng = await _engine(turn_id)
    return await eng.narrate(body.t_ms, body.text, body.dur_ms, body.source)


@router.post("/{turn_id}/language")
async def language(turn_id: str, body: LanguageBody):
    _check_language(body.language)
    eng = await _engine(turn_id)
    return await eng.set_language(body.language)


@router.get("/{turn_id}/replay")
async def get_replay(turn_id: str):
    """Trace + phases + runs (report). Not available during the round (§2.3)."""
    eng = await _engine(turn_id)
    if not eng.session.submitted:
        raise HTTPException(409, "The replay is ready once the round ends.")
    return eng.replay()


@router.get("/{turn_id}/complexity")
async def get_complexity(turn_id: str):
    eng = await _engine(turn_id)
    if not eng.session.submitted:
        raise HTTPException(409, "Complexity is part of the report, after the round ends.")
    return (eng.session.final_report or {}).get("complexity_estimate")


@router.websocket("/{turn_id}/live")
async def live(ws: WebSocket, turn_id: str):
    """Server push: hints, probes, level. Client: {type: code|help|ping}."""
    eng = await _engine(turn_id)          # the token was checked by enforce_access
    await ws.accept()
    await eng.attach(ws)
    try:
        while True:
            try:
                msg = await ws.receive_json()
            except (ValueError, KeyError):
                msg = None
            if not isinstance(msg, dict):
                await ws.send_json({"type": "error", "message": "Send a JSON object with a 'type'."})
                continue
            kind = msg.get("type")
            if kind == "code":
                await eng.code_snapshot(str(msg.get("code", ""))[:20000], msg.get("language"))
            elif kind == "help":
                await eng.help(str(msg.get("message", ""))[:500], msg.get("code"))
            elif kind == "ping":
                await ws.send_json({"type": "pong", "t": time.time()})
            else:
                await ws.send_json({"type": "error", "message": f"Unknown event '{kind}'."})
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        eng.detach(ws)
