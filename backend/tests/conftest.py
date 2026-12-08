import asyncio
import os
import threading

os.environ.setdefault("SANDBOX_POOL", "3")     # set before app.config is imported

import pytest

from app import config, sandbox
from app.llm import llm
from app.sandbox import cleanup_orphans, pool, runner_name

# Tests run only their own code, so without the image they ask for the local runner by name.
if runner_name() == "none":
    config.SANDBOX, sandbox._runner_cache = "local", None

# One long-lived event loop for every direct sandbox call, so the warm container pool and the
# judge queue (both per-loop) are reused across tests instead of rebuilt per asyncio.run().
LOOP = asyncio.new_event_loop()
threading.Thread(target=LOOP.run_forever, daemon=True, name="test-loop").start()


def run(coro, timeout: float = 120):
    return asyncio.run_coroutine_threadsafe(coro, LOOP).result(timeout)


needs_docker = pytest.mark.skipif(runner_name() != "docker",
                                  reason="needs the docker sandbox runner (build sandbox/ and set SANDBOX=auto)")


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """Tests exercise the rule-based fallbacks, whatever is in the environment."""
    monkeypatch.setattr(llm, "client", None)


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
        yield c


def pytest_sessionfinish(session, exitstatus):
    if runner_name() == "docker":
        async def bye():
            await pool().drain()
            await cleanup_orphans(include_own=True)
        try:
            run(bye(), 90)
        except Exception:
            pass
