"""Java and C++ compiles take turns: two at once on a small, CPU-throttled host both
ran past the compile limit (measured 2026-12-28). No Docker needed: a small script
stands in for the container and follows each job's own timing."""
from __future__ import annotations

import asyncio
import sys

import pytest

from app import config, sandbox

# Reads the job's files from stdin like the container does, prints the same markers,
# and notes when its "compile" and "run" began and ended.
FAKE_CONTAINER = """
import io, re, sys, tarfile, time
tar = tarfile.open(fileobj=io.BytesIO(sys.stdin.buffer.read()))
read = lambda n: tar.extractfile(n).read().decode()
nonce = re.search(r"@@\\w+@@", read("run.sh")).group(0)
compile_s, run_s, log = read("plan").split("|")
def note(what):
    with open(log, "a") as f:
        f.write(f"{what} {time.time()}\\n")
def say(mark):
    print(nonce + mark, flush=True)
say("START"); note("compile_start"); time.sleep(float(compile_s)); note("compile_end")
say("RUN"); note("run_start"); time.sleep(float(run_s)); note("run_end")
"""


@pytest.fixture
def job(tmp_path, monkeypatch):
    script = tmp_path / "container.py"
    script.write_text(FAKE_CONTAINER)
    monkeypatch.setattr(sandbox, "docker_args", lambda name, detached=False: [sys.executable, str(script)])

    def make(name: str, language: str = "cpp", compile_s: float = 0.6, run_s: float = 0.0):
        nonce = f"@@{name}@@"
        log = tmp_path / f"{name}.log"
        prog = sandbox.Program(language, {"plan": f"{compile_s}|{run_s}|{log}"},
                               f"echo '{nonce}START'\n", "", nonce, 1)

        async def go():
            return await sandbox._run_docker(prog, 30_000, cold=True)

        def times() -> dict[str, float]:
            if not log.exists():
                return {}
            return {k: float(v) for k, v in (line.split() for line in log.read_text().splitlines())}

        return go, times

    return make


def overlap(a: dict, b: dict) -> bool:
    return a["compile_start"] < b["compile_end"] and b["compile_start"] < a["compile_end"]


@pytest.mark.parametrize("language", ["cpp", "java"])
def test_compiled_languages_compile_one_at_a_time(job, language):
    (go_a, a), (go_b, b) = job("a", language), job("b", language)

    async def both():
        await asyncio.gather(go_a(), go_b())

    asyncio.run(both())
    assert not overlap(a(), b())


def test_the_next_compile_starts_while_the_first_program_runs(job):
    (go_a, a), (go_b, b) = job("a", run_s=3.0), job("b")

    async def both():
        await asyncio.gather(go_a(), go_b())

    asyncio.run(both())
    assert not overlap(a(), b())
    first, second = sorted([a(), b()], key=lambda t: t["compile_start"])
    if first["run_end"] - first["run_start"] > 2:          # the long one went first
        assert second["compile_start"] < first["run_end"]


def test_python_does_not_wait_for_a_compile(job):
    (go_c, cpp), (go_p, py) = job("c", compile_s=2.0), job("p", "python", compile_s=0.1)

    async def both():
        compiling = asyncio.create_task(go_c())
        while "compile_start" not in cpp():
            await asyncio.sleep(0.05)
        await go_p()
        await compiling

    asyncio.run(both())
    assert py()["run_end"] < cpp()["compile_end"]


def test_waiting_for_a_turn_does_not_count_against_the_compile_limit(job, monkeypatch):
    monkeypatch.setattr(config, "COMPILE_S", 2.0)
    jobs = [job(n, compile_s=1.3) for n in ("a", "b", "c")]

    async def all_three():
        return await asyncio.gather(*(go() for go, _ in jobs))

    results = asyncio.run(all_three())
    assert all("Compilation took longer" not in out for out, _ in results)


def test_a_cancelled_compile_gives_up_its_turn(job):
    (go_a, a), (go_b, b) = job("a", compile_s=20.0), job("b", compile_s=0.1)

    async def cancel_the_first():
        first = asyncio.create_task(go_a())
        while "compile_start" not in a():
            await asyncio.sleep(0.05)
        second = asyncio.create_task(go_b())
        await asyncio.sleep(0.3)
        assert "compile_start" not in b()                   # still waiting its turn
        first.cancel()
        await asyncio.wait_for(second, 10)

    asyncio.run(cancel_the_first())
    assert "run_end" in b()
