"""Executes untrusted code against test inputs (FR-7.3, FR-7.18, §6.3).

The program only ever receives test *arguments*. It returns what the student's function
produced; correctness is decided in the backend (judge.py), so expected answers for hidden
tests never enter the sandbox.

Runners (config.SANDBOX):
  docker  one-shot container per run from the lcs-sandbox image: no network, read-only root,
          tmpfs /tmp, 256 MB memory, pid cap, 1 CPU, non-root uid, all capabilities dropped,
          no-new-privileges, Docker's default seccomp profile, killed at the wall-clock limit.
          Optional gVisor via SANDBOX_DOCKER_RUNTIME=runsc. All four languages.
  judge0  self-hosted Judge0 (the spec's first choice for production). All four languages.
  local   subprocess with rlimits. Python only. NOT a sandbox: the code has this process's file
          and network access, so it is used only when asked for by name, for development.
  auto    docker if the image is present, else nothing is run (reported as "none").
"""
from __future__ import annotations

import asyncio
import io
import json
import logging
import os
import re
import secrets
import shutil
import sys
import tarfile
import tempfile
import time
import uuid
from dataclasses import dataclass, field

import httpx

from . import codegen, config, winjob
from .languages import LANGUAGES, function_name

log = logging.getLogger("lcs.sandbox")

MAX_READ_BYTES = 8 * 1024 * 1024
INSTANCE = uuid.uuid4().hex[:12]        # labels this process's containers, so cleanup only removes orphans


@dataclass
class RawTestResult:
    id: str
    status: str                # ok | error | timeout | not_run | skipped
    got: object = None
    error: dict | None = None
    time_ms: float = 0.0


@dataclass
class ExecutionResult:
    language: str = "python"
    compiled: bool = True
    compile_error: dict | None = None       # {type, message, line, detail}
    load_error: dict | None = None
    tests: dict[str, RawTestResult] = field(default_factory=dict)
    bench: dict[str, float] = field(default_factory=dict)   # id -> per-call ms
    stdout: str = ""
    stdout_truncated: bool = False
    crashed: str | None = None          # the program died (memory, signal, wall clock)
    unavailable: str | None = None      # we couldn't run it at all (infra down, language not executed)
    peak_memory_kb: int | None = None
    wall_ms: float = 0.0
    queued_ms: float = 0.0
    runner: str = ""


# --------------------------------------------------------------------------- queue (§11)

class JudgeQueue:
    """Bounded worker pool. Callers can ask how many runs are ahead of them."""

    def __init__(self, workers: int):
        self.sem = asyncio.Semaphore(workers)
        self.waiting = 0
        self.running = 0

    def ahead(self) -> int:
        return self.waiting

    async def __aenter__(self):
        self.waiting += 1
        try:
            await self.sem.acquire()
        finally:
            self.waiting -= 1
        self.running += 1

    async def __aexit__(self, *exc):
        self.running -= 1
        self.sem.release()


_queues: dict[int, JudgeQueue] = {}


def queue() -> JudgeQueue:
    """One queue per event loop (the app has one; tests and scripts may run several)."""
    key = id(asyncio.get_running_loop()) if _loop_running() else 0
    if key not in _queues:
        _queues[key] = JudgeQueue(config.JUDGE_WORKERS)
    return _queues[key]


def _loop_running() -> bool:
    try:
        asyncio.get_running_loop()
        return True
    except RuntimeError:
        return False


# --------------------------------------------------------------------------- program assembly

@dataclass
class Program:
    language: str
    files: dict[str, str]
    run_sh: str
    stdin: str
    nonce: str
    sol_lines: int
    on_test: object = None          # callback(dict) for each finished test, to stream results (§6.4)
    _pending: str = ""

    def tap(self, chunk: bytes) -> None:
        if self.on_test is None:
            return
        self._pending += chunk.decode("utf-8", "replace")
        *lines, self._pending = self._pending.split("\n")
        for line in lines:
            if line.startswith(self.nonce) and line[len(self.nonce):].startswith("{"):
                try:
                    obj = json.loads(line[len(self.nonce):])
                except json.JSONDecodeError:
                    continue
                if obj.get("kind") == "test":
                    try:
                        self.on_test(obj)
                    except Exception:
                        log.exception("on_test callback failed")


def build_program(lang: str, code: str, fn: str, params: list, tests: list[dict], mode: str) -> Program:
    nonce = "@@" + secrets.token_hex(12) + "@@"
    name = function_name(fn, lang)
    if lang == "python":
        stdin = codegen.json_payload(nonce, mode, name, code, tests)
        files = {"harness.py": codegen.PY_HARNESS}
        run = f"ulimit -s 16384\necho '{nonce}RUN'\npython3 -I -S -X utf8 harness.py < input.txt\n"
    elif lang == "javascript":
        stdin = codegen.json_payload(nonce, mode, name, code, tests)
        files = {"harness.js": codegen.JS_HARNESS}
        run = f"ulimit -s 16384\necho '{nonce}RUN'\nnode --stack-size=8000 --max-old-space-size=160 harness.js < input.txt\n"
    elif lang == "java":
        stdin = codegen.line_payload(nonce, mode, tests)
        files = {"Main.java": codegen.java_program(code, fn, params)}
        run = (f"javac -J-Xmx160m -J-XX:+UseSerialGC -J-XX:TieredStopAtLevel=1 -J-XX:CICompilerCount=1 "
               f"-encoding UTF-8 -nowarn -d . Main.java 2> ce.txt || {{ echo '{nonce}COMPILE'; head -c 16000 ce.txt; exit 0; }}\n"
               f"echo '{nonce}RUN'\n"
               "java -Xmx160m -Xss16m -XX:+UseSerialGC -XX:CICompilerCount=2 -XX:-UsePerfData -cp . Main < input.txt\n")
    elif lang == "cpp":
        stdin = codegen.line_payload(nonce, mode, tests)
        files = {"prog.cpp": codegen.cpp_program(code, fn, params)}
        run = (f"g++ -std=c++20 -O2 -pipe -pthread -o prog prog.cpp 2> ce.txt || {{ echo '{nonce}COMPILE'; head -c 16000 ce.txt; exit 0; }}\n"
               f"ulimit -s 16384\necho '{nonce}RUN'\n./prog < input.txt\n")
    else:
        raise ValueError(f"language {lang} is not executed")
    # START: the container is up. RUN: compilation is done and the program starts — the wall
    # clock starts there, so neither a slow docker daemon nor a cold compile eats the student's time.
    body = "\n".join([f"echo '{nonce}START'", run.rstrip("\n"), f"echo '{nonce}EXIT' $?",
                      f"echo '{nonce}MEM' $(cat /sys/fs/cgroup/memory.peak 2>/dev/null || echo 0)"])
    files["input.txt"] = stdin
    return Program(lang, files, body + "\n", stdin, nonce, code.count("\n") + 1)


def _tar(files: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for name, text in files.items():
            data = text.encode("utf-8")
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o644
            info.mtime = int(time.time())
            tf.addfile(info, io.BytesIO(data))
    return buf.getvalue()


# --------------------------------------------------------------------------- output parsing

_JAVA_ERR = re.compile(r"^Main\.java:(\d+): error: (.*)$", re.M)
_CPP_ERR = re.compile(r"^(solution|driver)\.cpp:(\d+):(?:\d+:)? (?:fatal )?error: (.*)$", re.M)


def _compile_error(lang: str, text: str, sol_lines: int, signature: str) -> dict:
    text = text.strip()
    if lang == "java":
        m = _JAVA_ERR.search(text)
        if m:
            line = int(m.group(1))
            if line <= sol_lines:
                return {"type": "CompileError", "message": m.group(2)[:300], "line": line, "detail": text[:4000]}
            return _signature_error(signature, m.group(2), text)
    if lang == "cpp":
        m = _CPP_ERR.search(text)
        if m:
            if m.group(1) == "solution":
                return {"type": "CompileError", "message": m.group(3)[:300], "line": int(m.group(2)), "detail": text[:4000]}
            return _signature_error(signature, m.group(3), text)
    first = next((ln for ln in text.splitlines() if "error" in ln.lower()), text.splitlines()[0] if text else "")
    return {"type": "CompileError", "message": first[:300] or "The compiler rejected the code.", "line": None,
            "detail": text[:4000]}


def _signature_error(signature: str, msg: str, text: str) -> dict:
    return {"type": "SignatureMismatch", "line": None, "detail": text[:4000],
            "message": f"Keep the method signature from the starter code: {signature}. The test driver couldn't call it ({msg[:160]})."}


_SIGNALS = {9: "it was killed (usually the 256 MB memory limit)", 11: "segmentation fault: often an out-of-range index or a null pointer",
            6: "it aborted (a failed assertion or an uncaught exception)", 8: "arithmetic error (division by zero?)"}


def parse_output(prog: Program, raw: str, tests: list[dict], signature: str) -> ExecutionResult:
    res = ExecutionResult(language=prog.language)
    nonce = prog.nonce
    saw_done = False
    exit_code: int | None = None
    lines = raw.split("\n")
    for i, line in enumerate(lines):
        if not line.startswith(nonce):
            continue
        rest = line[len(nonce):]
        if rest == "COMPILE":
            res.compiled = False
            res.compile_error = _compile_error(prog.language, "\n".join(lines[i + 1:]).split(nonce)[0], prog.sol_lines, signature)
            break
        if rest.startswith("EXIT"):
            try:
                exit_code = int(rest.split()[1])
            except (IndexError, ValueError):
                pass
            continue
        if rest.startswith("MEM"):
            try:
                res.peak_memory_kb = int(rest.split()[1]) // 1024 or None
            except (IndexError, ValueError):
                pass
            continue
        try:
            obj = json.loads(rest)
        except json.JSONDecodeError:
            continue
        kind = obj.get("kind")
        if kind == "compile_error":
            res.compiled = False
            e = obj.get("error") or {}
            res.compile_error = {"type": e.get("type", "SyntaxError"), "message": e.get("message", ""),
                                 "line": e.get("line"), "detail": ""}
        elif kind == "load_error":
            res.load_error = obj.get("error")
        elif kind == "test":
            res.tests[obj["id"]] = RawTestResult(id=obj["id"], status=obj["status"], got=obj.get("got"),
                                                 error=obj.get("error"), time_ms=float(obj.get("time_ms") or 0))
        elif kind == "bench":
            res.bench[obj["id"]] = float(obj["per_call_ms"])
        elif kind == "done":
            saw_done = True
            res.stdout = obj.get("stdout", "")
            res.stdout_truncated = int(obj.get("stdout_bytes") or 0) > len(res.stdout.encode("utf-8", "replace")) + 8
    if res.compiled and not res.load_error:
        for t in tests:
            if t["id"] not in res.tests and t["id"] not in res.bench:
                res.tests[t["id"]] = RawTestResult(id=t["id"], status="not_run")
        if not saw_done:
            if exit_code is not None and exit_code > 128:
                sig = exit_code - 128
                res.crashed = f"Your program stopped: {_SIGNALS.get(sig, f'signal {sig}')}."
            else:
                res.crashed = "Your program ended before finishing the tests (crash, memory limit, or time limit)."
    return res


def _wall_ms(tests: list[dict], mode: str, lang: str) -> int:
    if mode == "bench":
        return config.SCALING_CAP_MS
    return int(min(config.WALL_MS, 1500 + sum(t["limit_ms"] for t in tests)))


# --------------------------------------------------------------------------- docker

def docker_available() -> bool:
    if not shutil.which("docker"):
        return False
    import subprocess
    try:
        r = subprocess.run(["docker", "image", "inspect", config.SANDBOX_IMAGE], capture_output=True, timeout=10)
        return r.returncode == 0
    except Exception:
        return False


def docker_args(name: str, detached: bool = False) -> list[str]:
    a = ["docker", "run", "--rm", "--name", name, "--label", "lcs-sandbox=1", "--label", f"lcs-owner={INSTANCE}",
         "--network", "none",
         "--read-only", "--tmpfs", "/tmp:rw,exec,nosuid,nodev,size=64m",
         "--memory", f"{config.SANDBOX_MEMORY_MB}m", "--memory-swap", f"{config.SANDBOX_MEMORY_MB}m",
         "--pids-limit", str(config.SANDBOX_PIDS), "--cpus", "1",
         "--user", "10001:10001", "--cap-drop", "ALL",
         "--security-opt", "no-new-privileges",
         "--ulimit", "nofile=256:256", "--ulimit", "core=0",
         "--ipc", "none", "--hostname", "sandbox", "--workdir", "/tmp",
         "--env", "HOME=/tmp", "--env", "LANG=C.UTF-8"]
    if config.SANDBOX_DOCKER_RUNTIME:
        a += ["--runtime", config.SANDBOX_DOCKER_RUNTIME]
    if detached:
        # a pool container idles until it is handed exactly one run, then it is destroyed
        return a[:2] + ["-d"] + a[2:] + [config.SANDBOX_IMAGE, "sleep", str(config.SANDBOX_POOL_TTL_S)]
    return a[:2] + ["-i"] + a[2:] + [config.SANDBOX_IMAGE, "sh", "-c", RUN_CMD]


RUN_CMD = "cd /tmp && tar -xf - && sh run.sh"


_background: set[asyncio.Task] = set()


def _bg(coro) -> None:
    """Fire-and-forget, but tracked so shutdown can wait for kills to finish."""
    t = asyncio.get_running_loop().create_task(coro)
    _background.add(t)
    t.add_done_callback(_background.discard)


class WarmPool:
    """Pre-started, single-use containers (§11: judge p99).

    Starting a container costs seconds on some hosts; `docker exec` into a running one costs
    ~50 ms. Each pooled container serves exactly one run and is then killed and removed, so
    the one-shot guarantee of §6.3 holds. Containers expire on their own (`sleep TTL`) if the
    backend dies.
    """

    def __init__(self, size: int):
        self.size = size
        self.ready: asyncio.Queue[tuple[str, float]] = asyncio.Queue()
        self.spawn_gate = asyncio.Semaphore(2)
        self.spawning = 0
        self.started = False

    def start(self) -> None:
        if self.started or self.size <= 0:
            return
        self.started = True
        for _ in range(self.size):
            self._spawn_soon()

    def _spawn_soon(self) -> None:
        if self.size <= 0:
            return
        self.spawning += 1
        _bg(self._spawn())

    async def _spawn(self) -> None:
        name = "lcs-pool-" + uuid.uuid4().hex[:12]
        try:
            async with self.spawn_gate:                     # don't swamp the docker daemon
                p = await asyncio.create_subprocess_exec(*docker_args(name, detached=True),
                                                         stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
                _, err = await asyncio.wait_for(p.communicate(), 90)
            if p.returncode == 0:
                await self.ready.put((name, time.time()))
            else:
                log.warning("pool container failed to start: %s", err.decode()[:200])
        except Exception as e:
            log.warning("pool container failed to start: %r", e)
        finally:
            self.spawning -= 1

    async def take(self) -> str | None:
        """A ready container, or None (the caller then cold-starts one).

        If the pool is empty but replacements are on their way, waiting for one is faster than a
        cold start competing with them for the daemon.
        """
        self.start()
        deadline = time.time() + config.SANDBOX_POOL_WAIT_S
        while True:
            try:
                name, born = (self.ready.get_nowait() if not self.ready.empty() or not self.spawning
                              else await asyncio.wait_for(self.ready.get(), max(0.05, deadline - time.time())))
            except (asyncio.QueueEmpty, asyncio.TimeoutError):
                return None
            self._spawn_soon()                                   # replace it straight away
            if time.time() - born < config.SANDBOX_POOL_TTL_S - 60:
                return name
            _bg(_docker_kill(name, None))

    async def drain(self) -> None:
        self.size = 0
        if _background:
            await asyncio.wait(list(_background), timeout=30)
        while not self.ready.empty():
            name, _ = self.ready.get_nowait()
            await _docker_kill(name, None)


_pools: dict[int, WarmPool] = {}


async def cleanup_orphans(include_own: bool = False) -> None:
    """Remove sandbox containers left over from previous backend processes (label-scoped)."""
    try:
        p = await asyncio.create_subprocess_exec("docker", "ps", "-a", "--filter", "label=lcs-sandbox=1",
                                                 "--format", '{{.ID}} {{.Label "lcs-owner"}}',
                                                 stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        out, _ = await asyncio.wait_for(p.communicate(), 20)
        ids = [cid for cid, _, owner in (ln.partition(" ") for ln in out.decode().splitlines())
               if include_own or owner != INSTANCE]
        if ids:
            r = await asyncio.create_subprocess_exec("docker", "rm", "-f", *ids, stdout=asyncio.subprocess.DEVNULL,
                                                     stderr=asyncio.subprocess.DEVNULL)
            await asyncio.wait_for(r.wait(), 60)
    except Exception as e:
        log.warning("orphan cleanup failed: %s", e)


def pool() -> WarmPool:
    key = id(asyncio.get_running_loop()) if _loop_running() else 0
    if key not in _pools:
        _pools[key] = WarmPool(config.SANDBOX_POOL)
    return _pools[key]


_compile_turns: dict[int, asyncio.Semaphore] = {}


def _compile_turn() -> asyncio.Semaphore:
    """Who may compile now, per event loop. Compiles that share a small, CPU-throttled host
    all slow down together and run past COMPILE_S, so the rest wait here, before their
    container starts and before their compile clock does."""
    key = id(asyncio.get_running_loop())
    if key not in _compile_turns:
        _compile_turns[key] = asyncio.Semaphore(config.COMPILE_WORKERS)
    return _compile_turns[key]


async def _run_docker(prog: Program, wall_ms: int, cold: bool = False) -> tuple[str, str | None]:
    """Returns (stdout, infra_error). The container is killed at the wall-clock limit and after every run."""
    turn = _compile_turn() if prog.language in ("java", "cpp") else None
    if turn is not None:
        await turn.acquire()
    held = turn is not None

    def give_up_turn() -> None:
        nonlocal held
        if held:
            held = False
            turn.release()

    try:
        return await _run_container(prog, wall_ms, cold, give_up_turn)
    finally:
        give_up_turn()


async def _run_container(prog: Program, wall_ms: int, cold: bool, compiled) -> tuple[str, str | None]:
    """One run in one container. `compiled` is called once compiling is over."""
    warm = None if cold else await pool().take()
    name = warm or "lcs-" + uuid.uuid4().hex[:16]
    files = dict(prog.files)
    files["run.sh"] = prog.run_sh
    data = _tar(files)
    cmd = ["docker", "exec", "-i", name, "sh", "-c", RUN_CMD] if warm else docker_args(name)
    proc = await asyncio.create_subprocess_exec(
        *cmd, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    buf = bytearray()
    err = bytearray()

    async def pump():
        proc.stdin.write(data)
        await proc.stdin.drain()
        proc.stdin.close()

        async def read_err():
            while chunk := await proc.stderr.read(65536):
                if len(err) < 65536:
                    err.extend(chunk)
        et = asyncio.create_task(read_err())
        while chunk := await proc.stdout.read(65536):
            if len(buf) < MAX_READ_BYTES:
                buf.extend(chunk)
                prog.tap(chunk)
        await et
        await proc.wait()

    start_marker = (prog.nonce + "START").encode()
    run_marker = (prog.nonce + "RUN").encode()
    compile_marker = (prog.nonce + "COMPILE").encode()
    started, running = asyncio.Event(), asyncio.Event()
    real_tap = prog.tap

    def tap(chunk: bytes) -> None:
        if not started.is_set() and start_marker in buf:
            started.set()
        if not running.is_set() and (run_marker in buf or compile_marker in buf):
            running.set()
        real_tap(chunk)
    prog.tap = tap

    killed = False
    task = asyncio.create_task(pump())

    async def phase(event: asyncio.Event, timeout: float) -> bool:
        waiter = asyncio.create_task(event.wait())
        await asyncio.wait({task, waiter}, timeout=timeout, return_when=asyncio.FIRST_COMPLETED)
        waiter.cancel()
        return event.is_set() or task.done()

    try:
        # 1) container start-up: its own allowance, so a slow docker daemon never eats the program's budget
        if not await phase(started, config.SANDBOX_STARTUP_S):
            task.cancel()
            _bg(_docker_stop_now(name))
            _bg(_docker_kill(name, proc))
            return "", f"the sandbox container didn't start within {config.SANDBOX_STARTUP_S:.0f}s"
        # 1b) compilation (Java / C++): its own limit, reported as a compile problem
        if not await phase(running, config.COMPILE_S):
            task.cancel()
            await _docker_stop_now(name)
            _bg(_docker_kill(name, proc))
            return (f"{prog.nonce}COMPILE\nCompilation took longer than {config.COMPILE_S:.0f} seconds. "
                    "Very large templates or constant expressions can do this; simplify and try again."), None
        compiled()
        # 2) the program itself: killed at the wall-clock limit (EC-7.1)
        if not task.done():
            await asyncio.wait_for(asyncio.shield(task), timeout=wall_ms / 1000)
        else:
            task.result()
    except (asyncio.TimeoutError, BrokenPipeError, ConnectionResetError):
        killed = True
    except asyncio.CancelledError:        # EC-7.15: a newer run replaced this one
        task.cancel()
        _bg(_docker_stop_now(name))
        _bg(_docker_kill(name, proc))
        raise
    # one-shot: the container never serves a second run; teardown happens in the background
    if killed:
        task.cancel()
        await _docker_stop_now(name)
        try:
            proc.kill()
        except Exception:
            pass
        _bg(_docker_kill(name, None))
    elif warm:
        _bg(_docker_kill(name, None))
    out = buf.decode("utf-8", "replace")
    if killed:
        return out + f"\n{prog.nonce}WALL\n", None
    if proc.returncode in (1, 125, 126, 127) and prog.nonce not in out:
        msg = err.decode("utf-8", "replace")
        if warm and ("No such container" in msg or "is not running" in msg):
            return await _run_container(prog, wall_ms, True, compiled)  # the warm container vanished: start one
        return out, f"docker failed ({proc.returncode}): {msg[:300]}"
    return out, None


async def _docker_stop_now(name: str) -> None:
    """Kill every process in the container at once (~50 ms via exec), so a runaway program stops
    burning CPU while the slower `docker rm -f` happens in the background."""
    try:
        k = await asyncio.create_subprocess_exec("docker", "exec", name, "sh", "-c", "kill -9 -1",
                                                 stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        await asyncio.wait_for(k.wait(), 5)
    except Exception:
        pass


async def _docker_kill(name: str, proc) -> None:
    try:
        k = await asyncio.create_subprocess_exec("docker", "rm", "-f", name, stdout=asyncio.subprocess.DEVNULL,
                                                 stderr=asyncio.subprocess.DEVNULL)
        await asyncio.wait_for(k.wait(), 30)
    except Exception:
        pass
    if proc is None:
        return
    try:
        proc.kill()
    except Exception:
        pass
    try:
        await asyncio.wait_for(proc.wait(), 10)
    except Exception:
        pass


# --------------------------------------------------------------------------- local (python only)

def _limits():
    import resource
    mem = config.SANDBOX_MEMORY_MB * 1024 * 1024 * 2      # address space, not RSS
    resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
    cpu = int(config.WALL_MS / 1000) + 1
    resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
    os.setsid()


def _interpreter() -> str:
    """The Python that runs a student's program. On Windows a venv's python.exe
    is a launcher that starts the real interpreter as a CHILD process, which the
    job's one-process limit (winjob.py) rightly refuses; the harness needs only
    the standard library (-I -S), so the base interpreter runs it directly."""
    if os.name == "nt":
        base = getattr(sys, "_base_executable", None)
        if base and os.path.exists(base):
            return base
    return sys.executable


async def _run_local(prog: Program, wall_ms: int) -> tuple[str, str | None]:
    buf = bytearray()
    timed_out = False
    with tempfile.TemporaryDirectory(prefix="lcs-") as tmp:
        with open(os.path.join(tmp, "harness.py"), "w") as f:
            f.write(codegen.PY_HARNESS)
        proc = await asyncio.create_subprocess_exec(
            _interpreter(), "-I", "-S", os.path.join(tmp, "harness.py"),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, cwd=tmp,
            env={"PATH": "/usr/bin:/bin", "PYTHONIOENCODING": "utf-8"},
            preexec_fn=_limits if os.name == "posix" else None,
        )
        # Windows has no preexec_fn: the same ceilings come from a Job Object
        # (winjob.py, 2026-11-22). Put in place before the payload is written —
        # the harness reads all of stdin before it runs a line of the student's
        # code, so none of it runs outside the limits. Refused, not run, if the
        # kernel will not take them.
        job = None
        if winjob.available():
            try:
                job = winjob.Job(
                    proc.pid,
                    memory_bytes=config.SANDBOX_MEMORY_MB * 1024 * 1024 * 2,
                    cpu_seconds=int(config.WALL_MS / 1000) + 1,
                )
            except winjob.LimitsUnavailable as exc:
                proc.kill()
                await proc.wait()
                return "", f"sandbox_limits: {exc}"

        async def feed_and_read():
            proc.stdin.write(prog.stdin.encode())
            await proc.stdin.drain()
            proc.stdin.close()
            while chunk := await proc.stdout.read(65536):
                if len(buf) < MAX_READ_BYTES:
                    buf.extend(chunk)
                    prog.tap(chunk)
            await proc.wait()

        try:
            await asyncio.wait_for(feed_and_read(), timeout=wall_ms / 1000)
        except (asyncio.TimeoutError, BrokenPipeError, ConnectionResetError) as e:
            timed_out = isinstance(e, asyncio.TimeoutError)
        finally:
            if proc.returncode is None:
                try:
                    os.killpg(proc.pid, 9)
                except Exception:
                    proc.kill()
                await proc.wait()
            if job is not None:
                job.close()
    out = buf.decode("utf-8", "replace")
    return (out + f"\n{prog.nonce}WALL\n") if timed_out else out, None


# --------------------------------------------------------------------------- judge0

JUDGE0_STATUS_TLE = 5
JUDGE0_STATUS_CE = 6


async def _run_judge0(prog: Program, wall_ms: int) -> tuple[str, str | None]:
    lang = LANGUAGES[prog.language]
    source = {"python": codegen.PY_HARNESS, "javascript": codegen.JS_HARNESS}.get(prog.language)
    if source is None:
        source = next(v for k, v in prog.files.items() if k != "input.txt")
    wall = wall_ms / 1000
    body = {
        "source_code": source,
        "language_id": lang.judge0_id,
        "stdin": prog.stdin,
        "cpu_time_limit": wall,
        "wall_time_limit": wall + 1,
        "memory_limit": config.SANDBOX_MEMORY_MB * 1024,
        "max_processes_and_or_threads": config.SANDBOX_PIDS,
        "enable_network": False,
        "redirect_stderr_to_stdout": False,
    }
    if prog.language == "cpp":
        body["compiler_options"] = "-std=c++20 -O2 -pthread"
    headers = {"X-Auth-Token": config.JUDGE0_TOKEN} if config.JUDGE0_TOKEN else {}
    url = f"{config.JUDGE0_URL.rstrip('/')}/submissions?base64_encoded=false&wait=true"
    try:
        async with httpx.AsyncClient(timeout=wall + 20) as client:
            r = await client.post(url, json=body, headers=headers)
            r.raise_for_status()
            data = r.json()
    except Exception as e:  # infra failure, not the student's fault
        return "", f"Judge0 unreachable: {e}"
    status = (data.get("status") or {}).get("id")
    out = data.get("stdout") or ""
    if status == JUDGE0_STATUS_CE:
        return f"{prog.nonce}COMPILE\n{data.get('compile_output') or ''}", None
    if data.get("memory"):
        out += f"\n{prog.nonce}MEM {int(data['memory']) * 1024}\n"
    if status == JUDGE0_STATUS_TLE:
        out += f"\n{prog.nonce}WALL\n"
    return out, None


# --------------------------------------------------------------------------- entry point

_runner_cache: str | None = None


def runner_name() -> str:
    global _runner_cache
    if _runner_cache is None:
        mode = config.SANDBOX
        if mode == "auto":
            mode = "docker" if docker_available() else "none"
            if mode == "none":
                log.warning("no %s image, so no code will be run (see README, Sandbox)", config.SANDBOX_IMAGE)
        _runner_cache = mode
    return _runner_cache


def can_execute(lang: str) -> bool:
    spec = LANGUAGES.get(lang)
    if not spec or not spec.executed or runner_name() == "none":
        return False
    return runner_name() != "local" or lang == "python"


async def execute(code: str, function: str, tests: list, *, language: str = "python", params: list | None = None,
                  problem=None, mode: str = "tests", signature: str = "", on_test=None) -> ExecutionResult:
    """Run `code` against `tests` (TestCase objects) and return raw outcomes.

    Infra failures are retried twice (§10) before reporting `unavailable`.
    """
    if problem is not None:
        params = problem.params
        signature = signature or problem.signature_text(language)
    params = params or []
    if not can_execute(language):
        spec = LANGUAGES.get(language)
        why = ("language_not_executed" if spec and not spec.executed
               else "This server can't run code: the Docker sandbox image isn't available. Build it, or on your "
                    "own machine only set SANDBOX=local." if runner_name() == "none"
               else f"This server can't run {spec.label if spec else language} (sandbox runner: {runner_name()}).")
        return ExecutionResult(language=language, unavailable=why, runner=runner_name())

    wire = []
    for t in tests:
        limit = problem.limit_ms(t, language) if problem is not None and mode == "tests" else \
            int(getattr(t, "limit_ms", 0) or (config.SCALING_CALL_MS if mode == "bench" else 2000))
        wire.append({"id": t.id, "args": t.args, "limit_ms": limit})
    prog = build_program(language, code, function, params, wire, mode)
    prog.on_test = on_test
    wall = _wall_ms(wire, mode, language)
    run = {"docker": _run_docker, "local": _run_local, "judge0": _run_judge0}[runner_name()]

    t_q = time.perf_counter()
    async with queue():
        queued = (time.perf_counter() - t_q) * 1000
        t0 = time.perf_counter()
        infra = None
        for attempt in range(3):
            out, infra = await run(prog, wall)
            if infra is None:
                break
            log.warning("sandbox attempt %d failed: %s", attempt + 1, infra)
            await asyncio.sleep(0.2 * (attempt + 1))
        elapsed = (time.perf_counter() - t0) * 1000
    if infra is not None:
        return ExecutionResult(language=language, unavailable=infra, runner=runner_name(), wall_ms=elapsed)

    res = parse_output(prog, out, wire, signature)
    res.runner, res.wall_ms, res.queued_ms = runner_name(), elapsed, queued
    if f"{prog.nonce}WALL" in out:
        for r in res.tests.values():
            if r.status in ("not_run", "skipped"):
                r.status = "timeout"
        res.crashed = None
    # a call that returned but took longer than its limit still counts as a timeout
    limits = {w["id"]: w["limit_ms"] for w in wire}
    for r in res.tests.values():
        if r.status == "ok" and r.time_ms > limits.get(r.id, 1e12):
            r.status = "timeout"
    return res
