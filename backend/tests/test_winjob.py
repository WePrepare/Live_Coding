"""The local runner's limits on Windows (app/winjob.py, good_and_bads #18, 2026-11-22).

Until then the only limit on Windows was the 8 s wall clock: `preexec_fn`, which
sets memory, CPU and file limits, runs only on POSIX. Each attack runs as student
code through the real local runner, and the judge must still be healthy after.
"""

import os
import time

import pytest

from app import winjob
from app.problems import PROBLEMS
from app.sandbox import execute, runner_name

from .conftest import run

P = PROBLEMS["two-sum"]
pytestmark = pytest.mark.skipif(
    os.name != "nt" or runner_name() != "local", reason="the Windows local runner only"
)


def probe(body: str):
    code = "def two_sum(nums, target):\n" + "\n".join("    " + ln for ln in body.strip("\n").splitlines()) + "\n"
    t = time.time()
    ex = run(execute(code, P.function_name, P.visible[:1], language="python", problem=P))
    return ex, ex.tests.get("v1"), time.time() - t


def healthy():
    ex = run(execute(P.reference_source("python"), P.function_name, P.visible, problem=P))
    assert ex.unavailable is None, ex.unavailable
    assert all(r.status == "ok" for r in ex.tests.values())


def test_the_reference_still_passes_inside_the_job():
    healthy()


def test_memory_exhaustion_is_refused():
    _, r, _ = probe("""
blocks = []
for _ in range(64):
    blocks.append(bytearray(64 * 1024 * 1024))
return [len(blocks), 0]
""")
    assert r is None or r.status != "ok", "allocated past the memory ceiling"
    healthy()


def test_a_child_process_cannot_be_started():
    _, r, _ = probe("""
import subprocess, sys
try:
    subprocess.run([sys.executable, "-c", "print(1)"], timeout=5, check=True, capture_output=True)
    return ["SPAWNED", 0]
except Exception as e:
    return [type(e).__name__, 1]
""")
    assert r is not None
    assert "SPAWNED" not in str(r.got), "a second process ran inside the job"
    healthy()


def test_os_system_cannot_start_a_shell():
    _, r, _ = probe("""
import os
code = os.system("echo escaped")
return [code, 0]
""")
    assert r is not None and r.got != [0, 0], "a shell ran inside the job"
    healthy()


def test_cpu_spin_is_stopped():
    _, r, took = probe("""
while True:
    pass
""")
    assert r is None or r.status != "ok"
    assert took < 30, "a spinning program outlived its limits"
    healthy()


def test_a_refused_limit_is_not_a_run(monkeypatch):
    def refuse(*_a, **_k):
        raise winjob.LimitsUnavailable("refused for the test")

    monkeypatch.setattr(winjob, "Job", refuse)
    ex = run(execute(P.reference_source("python"), P.function_name, P.visible, problem=P))
    assert ex.unavailable and "sandbox_limits" in ex.unavailable
