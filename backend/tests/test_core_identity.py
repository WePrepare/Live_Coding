"""M07 takes the signed-in student from Platform_Core's identity, and so from the shell's signed X-Identity.

A round's access is its turn token, so this is not about who may play. It is about whose M04 history a
finished round is written into: before this, `X-Role` and `X-Candidate-Id` named that student, and anyone
who could reach the port could name anyone (FINDINGS B2).
"""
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

from app import m04_report
from app.main import app, lifespan
from app.session import store

from .conftest import run

SECRET = "m" * 32
SID = str(uuid.uuid4())


def signed(role: str, sub: str, secret: str = SECRET) -> dict[str, str]:
    body = base64.urlsafe_b64encode(json.dumps({"role": role, "sub": sub, "exp": int(time.time()) + 30}).encode()).rstrip(b"=").decode()
    mac = hmac.new(secret.encode(), f"v1.{body}".encode(), hashlib.sha256).digest()
    return {"X-Identity": f"v1.{body}." + base64.urlsafe_b64encode(mac).rstrip(b"=").decode()}


@pytest.fixture(autouse=True)
def clean_identity(monkeypatch):
    monkeypatch.setattr(identity, "AUTH_MODE", "dev")
    monkeypatch.delenv("IDENTITY_SECRET", raising=False)
    monkeypatch.delenv("AI_REQUIRE_SIGNED_IDENTITY", raising=False)
    identity.set_resolver(None)
    yield
    identity.set_resolver(None)


def start_round(c: TestClient, headers: dict[str, str]) -> str | None:
    qid = "two-sum"
    r = c.post("/v1/coding/turns", json={"question_id": qid, "language": "python", "mode": "practice", "level": "intermediate"}, headers=headers)
    assert r.status_code == 200, r.text
    return run(store.get(r.json()["turn_id"])).candidate_id


def test_a_signed_student_owns_the_round(monkeypatch):
    monkeypatch.setenv("IDENTITY_SECRET", SECRET)
    with TestClient(app) as c:
        assert start_round(c, signed("student", SID)) == SID


def test_plain_headers_name_nobody_once_a_secret_is_set(monkeypatch):
    monkeypatch.setenv("IDENTITY_SECRET", SECRET)
    with TestClient(app) as c:
        assert start_round(c, {"X-Role": "student", "X-Candidate-Id": SID}) is None


def test_a_forged_or_staff_identity_owns_nothing(monkeypatch):
    monkeypatch.setenv("IDENTITY_SECRET", SECRET)
    with TestClient(app) as c:
        assert start_round(c, signed("student", SID, "z" * 32)) is None
        assert start_round(c, signed("admin", SID)) is None


def test_an_id_that_is_not_a_uuid_owns_nothing(monkeypatch):
    monkeypatch.setenv("IDENTITY_SECRET", SECRET)
    with TestClient(app) as c:
        assert start_round(c, signed("student", "not-a-uuid")) is None


def test_a_laptop_without_a_secret_still_trusts_headers():
    with TestClient(app) as c:
        assert start_round(c, {"X-Role": "student", "X-Candidate-Id": SID}) == SID


def test_a_module_call_with_the_service_secret_names_its_student(monkeypatch):
    monkeypatch.setenv("IDENTITY_SECRET", SECRET)
    monkeypatch.setenv("SERVICE_SECRET", "svc-secret")
    headers = {"X-Service-Secret": "svc-secret", "X-Role": "student", "X-Candidate-Id": SID}
    with TestClient(app):
        assert m04_report.student_of(headers) == SID


def test_a_deployment_that_requires_it_does_not_boot_without_it(monkeypatch):
    import asyncio

    monkeypatch.setenv("AI_REQUIRE_SIGNED_IDENTITY", "1")

    async def boot():
        async with lifespan(app):
            pass

    with pytest.raises(RuntimeError, match="IDENTITY_SECRET"):
        asyncio.run(boot())
