"""A student's practice is kept with their account, not in one browser (e2e 2026-12-20, finding 25)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
import uuid

import pytest
from ai_core import identity
from fastapi.testclient import TestClient

from app import practice_state
from app.main import app

SECRET = "p" * 32


def student(cid: str) -> dict[str, str]:
    return {"X-Role": "student", "X-Candidate-Id": cid}


def signed(role: str, sub: str) -> dict[str, str]:
    body = base64.urlsafe_b64encode(
        json.dumps({"role": role, "sub": sub, "exp": int(time.time()) + 30}).encode()
    ).rstrip(b"=").decode()
    mac = hmac.new(SECRET.encode(), f"v1.{body}".encode(), hashlib.sha256).digest()
    return {"X-Identity": f"v1.{body}." + base64.urlsafe_b64encode(mac).rstrip(b"=").decode()}


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("M07_PRACTICE_DB", str(tmp_path / "practice.db"))
    monkeypatch.setattr(identity, "AUTH_MODE", "dev")
    monkeypatch.delenv("IDENTITY_SECRET", raising=False)
    monkeypatch.delenv("AI_REQUIRE_SIGNED_IDENTITY", raising=False)
    identity.set_resolver(None)
    yield
    identity.set_resolver(None)


def test_what_one_browser_kept_another_reads_back():
    me = str(uuid.uuid4())
    with TestClient(app) as c:
        assert c.put("/v1/coding/practice/state/progress", json={"value": '{"two-sum":{"solved":true}}'}, headers=student(me)).status_code == 200
        assert c.put("/v1/coding/practice/state/buf:two-sum:python", json={"value": "def f(): pass"}, headers=student(me)).status_code == 200
        items = c.get("/v1/coding/practice/state", headers=student(me)).json()["items"]
    assert items == {"progress": '{"two-sum":{"solved":true}}', "buf:two-sum:python": "def f(): pass"}


def test_a_later_write_replaces_and_another_student_sees_nothing():
    me, other = str(uuid.uuid4()), str(uuid.uuid4())
    with TestClient(app) as c:
        c.put("/v1/coding/practice/state/progress", json={"value": "1"}, headers=student(me))
        c.put("/v1/coding/practice/state/progress", json={"value": "2"}, headers=student(me))
        assert c.get("/v1/coding/practice/state", headers=student(me)).json()["items"] == {"progress": "2"}
        assert c.get("/v1/coding/practice/state", headers=student(other)).json()["items"] == {}


def test_nobody_signed_in_keeps_nothing():
    with TestClient(app) as c:
        assert c.get("/v1/coding/practice/state").status_code == 401
        assert c.put("/v1/coding/practice/state/progress", json={"value": "1"}).status_code == 401
        staff = {"X-Role": "admin", "X-Candidate-Id": "staff-1"}
        assert c.get("/v1/coding/practice/state", headers=staff).status_code == 401


def test_with_a_secret_set_only_the_shells_signed_identity_names_the_student(monkeypatch):
    monkeypatch.setenv("IDENTITY_SECRET", SECRET)
    me = str(uuid.uuid4())
    with TestClient(app) as c:
        assert c.get("/v1/coding/practice/state", headers=student(me)).status_code == 401
        assert c.put("/v1/coding/practice/state/progress", json={"value": "1"}, headers=signed("student", me)).status_code == 200
        assert c.get("/v1/coding/practice/state", headers=signed("student", me)).json()["items"] == {"progress": "1"}


def test_a_strange_key_or_a_huge_value_is_refused():
    me = str(uuid.uuid4())
    with TestClient(app) as c:
        assert c.put("/v1/coding/practice/state/a%20b", json={"value": "1"}, headers=student(me)).status_code == 422
        big = "x" * (practice_state.MAX_VALUE + 1)
        assert c.put("/v1/coding/practice/state/progress", json={"value": big}, headers=student(me)).status_code == 422


def test_a_student_can_erase_their_own_and_only_their_own():
    me, other = str(uuid.uuid4()), str(uuid.uuid4())
    with TestClient(app) as c:
        c.put("/v1/coding/practice/state/progress", json={"value": "1"}, headers=student(me))
        assert c.delete(f"/v1/coding/candidate/{me}", headers=student(other)).status_code == 403
        done = c.delete(f"/v1/coding/candidate/{me}", headers=student(me)).json()
        assert done == {"erased": me, "removed": 1}
        assert c.get("/v1/coding/practice/state", headers=student(me)).json()["items"] == {}
        assert c.delete(f"/v1/coding/candidate/{me}", headers=student(me)).json()["removed"] == 0
