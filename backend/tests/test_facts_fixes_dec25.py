"""Faults found while writing the M07 facts (2026-12-25)."""

from __future__ import annotations

import asyncio
import json
import uuid

import httpx
import pytest
from ai_core import identity, service, signed_identity, student_keys
from fastapi.testclient import TestClient

from app import config, engine, helper, m04_report
from app.llm import LLM, llm
from app.main import app
from app.problems import get_problem
from app.session import KEEP_ROUND_S, Session, SessionStore, store

SECRET = "s" * 32
FINAL = {"tiers": {t: {"passed": 1, "total": 1} for t in ("visible", "hidden", "adversarial")}}


@pytest.fixture(autouse=True)
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("M07_M04_BASE_URL", "http://m04.test")
    monkeypatch.setenv("SERVICE_SECRET", "m07-test-secret")
    monkeypatch.setenv("M07_PRACTICE_DB", str(tmp_path / "practice.db"))
    monkeypatch.delenv("STUDENT_KEYS", raising=False)
    monkeypatch.setattr(identity, "AUTH_MODE", "dev")
    identity.set_resolver(None)
    student_keys.forget()
    yield
    identity.set_resolver(None)
    student_keys.forget()


def student(cid: str) -> dict[str, str]:
    return {"X-Role": "student", "X-Candidate-Id": cid}


def test_a_round_is_recorded_when_m04_believes_only_signed_identities():
    """The live server: M04 checks who is asking, and believes a module only with the secret."""
    resolve = signed_identity.make_resolver(SECRET)
    me = str(uuid.uuid4())

    def m04(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/v1/concepts/resolve":
            return httpx.Response(200, json={"resolved": {"hash map": "concept:hashing"}})
        if not identity.may_see(resolve(dict(request.headers)), me):
            return httpx.Response(403, json={"detail": "refused"})
        if path.endswith("/consent"):
            return httpx.Response(200, json=[{"consent_id": str(uuid.uuid4()), "active": True}])
        if path.endswith("/artifacts"):
            return httpx.Response(201, json={"artifact_id": str(uuid.uuid4()), "checksum": "abc"})
        return httpx.Response(200, json=[{"ok": True}])

    out = asyncio.run(m04_report.report(
        candidate_id=me, turn_id="t1", source="def f(): return 1", approach_concepts=["hash_map"], final=FINAL,
        client=httpx.AsyncClient(transport=httpx.MockTransport(m04))))
    assert out["recorded"] is True, out
    assert service.headers() == {service.HEADER: "m07-test-secret"}


def test_erasing_a_student_takes_their_rounds_too():
    me, other = str(uuid.uuid4()), str(uuid.uuid4())
    with TestClient(app) as c:
        mine = c.post("/v1/coding/turns", json={"question_id": "two-sum"}, headers=student(me)).json()
        theirs = c.post("/v1/coding/turns", json={"question_id": "two-sum"}, headers=student(other)).json()
        held = store._mem[mine["turn_id"]]
        assert c.delete(f"/v1/coding/candidate/{me}", headers=student(me)).json()["removed"] == 1
        gone = c.get(f"/v1/coding/{mine['turn_id']}", headers={"X-Turn-Token": mine["token"]})
        kept = c.get(f"/v1/coding/{theirs['turn_id']}", headers={"X-Turn-Token": theirs["token"]})
        assert (gone.status_code, kept.status_code) == (404, 200)
        # A run that was still going when the student erased saves late: nothing comes back.
        asyncio.run(store.save(held))
        assert mine["turn_id"] not in store._mem


def test_erasing_a_student_takes_the_copies_in_redis():
    class Redis:
        def __init__(self):
            self.kept = {}

        async def set(self, key, value, ex=None):
            self.kept[key] = value

        async def get(self, key):
            return self.kept.get(key)

        async def delete(self, key):
            self.kept.pop(key, None)

        async def scan_iter(self, match):
            for key in list(self.kept):
                yield key

    async def go():
        s = SessionStore()
        s._redis = Redis()
        mine = Session("two-sum", "beginner", candidate_id="me")
        theirs = Session("two-sum", "beginner", candidate_id="them")
        await s.save(mine)
        await s.save(theirs)
        s._mem.clear()          # another process, or a restart
        return mine, theirs, await s.erase("me"), list(s._redis.kept)

    mine, theirs, erased, kept = asyncio.run(go())
    assert erased == [mine.id]
    assert kept == [f"lcs:session:{theirs.id}"]


def test_a_round_left_alone_for_a_day_is_dropped():
    with TestClient(app) as c:
        old = c.post("/v1/coding/turns", json={"question_id": "two-sum"}).json()["turn_id"]
        s = store._mem[old]
        s.started_at = s.last_activity = s.started_at - KEEP_ROUND_S - 60
        new = c.post("/v1/coding/turns", json={"question_id": "two-sum"}).json()["turn_id"]
    assert old not in store._mem and old not in engine._engines
    assert new in store._mem and new in engine._engines


def groq(monkeypatch, status=200):
    """llm as the server runs it, on a fake Groq. Returns the keys each call used."""
    used = []

    def answer(request: httpx.Request) -> httpx.Response:
        used.append(request.headers["authorization"].removeprefix("Bearer "))
        if status != 200:
            return httpx.Response(status, text="Rate limit reached: requests per day (RPD)")
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"quality": 9})}}]})

    monkeypatch.setattr(config, "LLM_PROVIDER", "groq")
    monkeypatch.setattr(config, "GROQ_API_KEY", "platform-key")
    monkeypatch.setattr(llm, "provider", "groq")
    assert LLM().enabled
    monkeypatch.setattr(llm, "client", httpx.AsyncClient(transport=httpx.MockTransport(answer)))
    return used


def hint_for(candidate_id):
    p = get_problem("two-sum")
    s = Session(p.id, "beginner", candidate_id=candidate_id)
    return asyncio.run(helper.generate(s, p, helper.HintDecision("request", 1), "x = 1", None, None))


def test_a_students_hints_run_on_their_own_key_when_they_saved_one(monkeypatch):
    saved = {"asha": "asha-key"}
    monkeypatch.setattr(student_keys, "_fetch", lambda who: student_keys.Lookup(key=saved.get(who)))
    used = groq(monkeypatch)
    hint_for("asha")
    hint_for("ravi")
    hint_for(None)
    assert used == ["asha-key", "platform-key", "platform-key"]


def test_without_a_key_in_required_mode_the_written_hint_is_given(monkeypatch):
    monkeypatch.setenv("STUDENT_KEYS", "required")
    monkeypatch.setattr(student_keys, "_fetch", lambda who: student_keys.Lookup())
    used = groq(monkeypatch)
    assert hint_for("ravi").endswith(get_problem("two-sum").hints[0]) and used == []


def test_a_used_up_day_is_told_to_the_student(monkeypatch):
    noted = []
    monkeypatch.setattr(student_keys, "_fetch", lambda who: student_keys.Lookup(key="asha-key"))
    monkeypatch.setattr(student_keys, "_post_note", lambda who, kind: noted.append((who, kind)))
    groq(monkeypatch, status=429)
    assert hint_for("asha").endswith(get_problem("two-sum").hints[0])
    import time
    for _ in range(50):
        if noted:
            break
        time.sleep(0.02)
    assert noted == [("asha", "day_limit")]


def test_the_review_of_a_submit_runs_on_the_students_key(monkeypatch):
    from app import judge

    monkeypatch.setattr(student_keys, "_fetch", lambda who: student_keys.Lookup(key="asha-key"))
    used = groq(monkeypatch)
    out = asyncio.run(judge._llm_review(get_problem("two-sum"), "x = 1", "python", None, "asha"))
    assert out is None or out["quality"] == 9
    assert used == ["asha-key"]
