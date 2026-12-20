"""`GET /v1/deps`: the one path every module serves, asked by the platform System page."""
import pytest
from fastapi.testclient import TestClient

from app import deps
from app.main import app

IDS = {"M04", "M05", "M06", "M12", "M13", "M18", "M19"}


@pytest.fixture(autouse=True)
def _nothing_is_running(monkeypatch):
    """Point every upstream at a closed local port, and start each test with no cached probes."""
    for module_id in IDS:
        monkeypatch.setenv(f"{module_id}_BASE_URL", "http://127.0.0.1:9")
    deps._cache.clear()
    yield
    deps._cache.clear()


def test_short_and_long_module_ids_are_the_same_module():
    assert deps.canonical("M4") == "M04"
    assert deps.canonical("M04") == "M04"
    assert deps.canonical("M18") == "M18"


def test_every_upstream_is_listed_optional_and_down_without_failing():
    with TestClient(app) as client:
        r = client.get("/v1/deps")
    assert r.status_code == 200, r.text
    rows = {d["module_id"]: d for d in r.json()}
    assert set(rows) == IDS
    assert all(d["required"] is False for d in rows.values())
    assert all(d["available"] is False and d["detail"].startswith("unreachable") for d in rows.values())
    # What the student gets without each one is stated, from the manifest.
    assert all(d["on_missing"] for d in rows.values())


def test_an_upstream_with_no_address_says_so(monkeypatch):
    monkeypatch.delenv("M19_BASE_URL")
    with TestClient(app) as client:
        rows = {d["module_id"]: d for d in client.get("/v1/deps").json()}
    assert rows["M19"]["detail"] == "no base_url configured"
