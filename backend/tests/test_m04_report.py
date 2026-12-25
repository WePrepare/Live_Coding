"""A submitted round on the student's record in M04 (app/m04_report.py, good_and_bads #17).

Driven against a fake M04 (httpx.MockTransport): what is asked, in what order,
with which headers — and that nothing is written without a student, without
consent, or without a concept M04 knows.
"""

import asyncio
import json
import uuid

import httpx
import pytest

from app import m04_report

STUDENT = str(uuid.uuid4())
FINAL = {"tiers": {"visible": {"passed": 3, "total": 3}, "hidden": {"passed": 4, "total": 5},
                   "adversarial": {"passed": 1, "total": 2}, "stress": {"passed": 0, "total": 4}}}


@pytest.fixture(autouse=True)
def _on(monkeypatch):
    monkeypatch.setenv("M07_M04_BASE_URL", "http://m04.test")
    monkeypatch.setenv("SERVICE_SECRET", "m07-test-secret")


def fake_m04(consents=None, resolved=None, fail=None):
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        path = request.url.path
        if fail and fail in path:
            return httpx.Response(503, json={"detail": "down"})
        if path.endswith("/consent"):
            return httpx.Response(200, json=consents if consents is not None else [
                {"consent_id": str(uuid.uuid4()), "active": True, "purpose": "practice"}])
        if path == "/v1/concepts/resolve":
            labels = json.loads(request.content)["labels"]
            table = resolved if resolved is not None else {"hash map": "concept:hashing"}
            return httpx.Response(200, json={"resolved": {lb: table.get(lb) for lb in labels}})
        if path.endswith("/artifacts"):
            return httpx.Response(201, json={"artifact_id": str(uuid.uuid4()), "checksum": "abc", "created": True})
        if path.endswith("/observations"):
            return httpx.Response(200, json=[{"ok": True}])
        return httpx.Response(404)

    return httpx.AsyncClient(transport=httpx.MockTransport(handle)), seen


def go(client, **kw):
    args = dict(candidate_id=STUDENT, turn_id="abc123", source="def two_sum(nums, target): ...",
                approach_concepts=["hash_map", "linear_scan"], final=FINAL)
    args.update(kw)
    return asyncio.run(m04_report.report(client=client, **args))


def test_a_submitted_round_is_recorded():
    client, seen = fake_m04()
    out = go(client)
    assert out == {"recorded": True, "concepts": ["concept:hashing"], "outcome": round(8 / 10, 4)}
    paths = [r.url.path for r in seen]
    assert paths == [f"/v1/candidates/{STUDENT}/consent", "/v1/concepts/resolve",
                     f"/v1/candidates/{STUDENT}/artifacts", f"/v1/candidates/{STUDENT}/observations"]
    # Every call names the student and carries the platform's secret: M04 wants both (2026-12-25).
    for r in seen:
        assert r.headers["x-candidate-id"] == STUDENT and r.headers["x-role"] == "student"
        assert r.headers["x-service-secret"] == "m07-test-secret"
    obs = json.loads(seen[3].content)["observations"]
    assert [o["kind"] for o in obs] == ["code_submitted"]
    assert obs[0]["response_model"] == "none", "uncalibrated: evidence, not an ability estimate"
    assert obs[0]["evidence"][0]["kind"] == "artifact"
    artifact = json.loads(seen[2].content)
    assert artifact["artifact_type"] == "code" and artifact["content"].startswith("def two_sum")


def test_the_same_round_is_the_same_record():
    assert m04_report.round_ids("abc123") == m04_report.round_ids("abc123")
    assert m04_report.round_ids("abc123") != m04_report.round_ids("xyz789")


def test_nothing_without_a_student_or_consent_or_a_concept():
    client, seen = fake_m04()
    assert go(client, candidate_id=None)["recorded"] is False and seen == []
    client, seen = fake_m04(consents=[])
    assert go(client)["why"] == "no practice consent"
    assert not any(r.url.path.endswith("/observations") for r in seen)
    client, seen = fake_m04(resolved={})
    assert go(client)["recorded"] is False
    assert not any(r.url.path.endswith("/artifacts") for r in seen)


def test_m04_down_is_not_an_error():
    client, _ = fake_m04(fail="/observations")
    out = go(client)
    assert out["recorded"] is False and "M04" in out["why"]


def test_off_switch(monkeypatch):
    monkeypatch.setenv("M07_M04_BASE_URL", "off")
    client, seen = fake_m04()
    assert go(client) == {"recorded": False, "why": "reporting is off"} and seen == []


def test_only_a_student_and_only_a_real_id():
    sid = str(uuid.uuid4())
    assert m04_report.student_of({"X-Role": "student", "X-Candidate-Id": sid}) == sid
    assert m04_report.student_of({"X-Role": "admin", "X-Candidate-Id": sid}) is None
    assert m04_report.student_of({"X-Role": "student", "X-Candidate-Id": "not-a-uuid"}) is None
    assert m04_report.student_of({}) is None
