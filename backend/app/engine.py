"""Per-turn engine. One per coding turn, shared by the REST routes and the live socket.

REST does the work (run, submit, tests, trace, autosave, narration). The socket at
/v1/coding/{turn_id}/live only pushes what the student didn't ask for — hints, interviewer
probes, level changes — and carries `code` snapshots (idle detection) and `help` requests.

Locking: `self.lock` guards session state. Sandbox runs execute outside it, and hint
generation runs as a background task (rule 5: runs and submits never wait on an LLM hint).
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import time

from fastapi import WebSocket

from . import complexity, config, helper, interviewer, replay
from .analysis import analyze
from .judge import (COMPILE_TYPES, GradedTest, final_report, grade, grade_student_tests, is_no_attempt,
                    run_result, stated_from, validate_student_test)
from .languages import LANGUAGES
from .problems import Problem, TestCase, get_problem
from .sandbox import can_execute, execute
from .session import HintRecord, RunRecord, Session, store
from .trace import TraceBatch, approach_changes, buffer_cleared, classify_paste, coalesce, EditEvent, MAX_EVENTS

log = logging.getLogger("lcs.engine")
MAX_CODE = 20000
MAX_STUDENT_TESTS = 10
STUCK_AFTER_S = 90


def structure_hash(code: str, lang: str, function: str) -> str:
    """Rule 6: activity = a change in code structure, not keystrokes (whitespace/comments don't count)."""
    if lang == "python":
        return analyze(code, function).structure_hash
    stripped = re.sub(r"//.*|/\*[\s\S]*?\*/|\s+", "", code)
    return hashlib.sha1(stripped.encode()).hexdigest()[:12]


class TurnEngine:
    def __init__(self, session: Session, problem: Problem):
        self.session = session
        self.problem = problem
        self.lock = asyncio.Lock()
        self.sockets: set[WebSocket] = set()
        self.hint_task: asyncio.Task | None = None
        self.idle_task: asyncio.Task | None = None
        self.run_task: asyncio.Task | None = None
        self.bench_task: asyncio.Task | None = None
        self.last_visible: list[GradedTest] | None = None
        self.last_edit_line: int | None = None
        self.last_edit_at = time.time()

    # ------------------------------------------------------------ plumbing
    async def push(self, type_: str, **data) -> None:
        dead = []
        for ws in list(self.sockets):
            try:
                await ws.send_json({"type": type_, **data})
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.sockets.discard(ws)

    async def push_probes(self, probes: list[dict | None]) -> None:
        for p in probes:
            if p:
                await self.push("probe", **p)

    async def attach(self, ws: WebSocket) -> None:
        self.sockets.add(ws)
        if self.idle_task is None or self.idle_task.done():
            self.idle_task = asyncio.create_task(self._idle_loop())
        await self._send_level(changed=False)

    def detach(self, ws: WebSocket) -> None:
        self.sockets.discard(ws)

    def close(self) -> None:
        for t in (self.idle_task, self.hint_task, self.bench_task):
            if t and not t.done():
                t.cancel()

    async def save(self) -> None:
        await store.save(self.session)

    # ------------------------------------------------------------ code state
    def _update_code(self, code: str, language: str | None = None) -> None:
        s = self.session
        s.code = (code if isinstance(code, str) else "")[:MAX_CODE]
        if language and language in LANGUAGES:
            s.language = language
        h = structure_hash(s.code, s.language, self.problem.function_name)
        if h != s.last_structure:
            s.last_structure = h
            s.last_activity = time.time()

    async def code_snapshot(self, code: str, language: str | None) -> None:
        """Debounced snapshot from the live socket: idle detection + language mismatch (EC-7.5)."""
        async with self.lock:
            self._update_code(code, language)
            probe = None
            if len(code) > 60 and not is_no_attempt(code, self.problem, self.session.language):
                probe = interviewer.language_mismatch(self.session, code)
            a = analyze(code, self.problem.function_name) if self.session.language == "python" else None
        if a is not None:
            await self.push("analysis", syntax_error=a.syntax_error, has_function=a.has_function,
                            max_loop_depth=a.max_loop_depth)
        await self.push_probes([probe])

    async def set_language(self, language: str) -> dict:
        async with self.lock:
            s = self.session
            s.language = language
            s.note("language", f"switched to {LANGUAGES[language].label}")
            probe = None if can_execute(language) else interviewer.not_executed(s)
        await self.push_probes([probe])
        await self.save()
        return {"language": language, "executed": can_execute(language), "starter_code": self.problem.stub(language)}

    async def autosave(self, source: str, language: str | None, t_ms: int | None) -> dict:
        async with self.lock:
            s = self.session
            self._update_code(source, language)
            s.autosave = {"source": s.code, "language": s.language, "t_ms": t_ms if t_ms is not None else s.now_ms(),
                          "saved_at": time.time()}
            s.snapshot(s.code, s.language, t_ms)
        await self.save()
        return {"saved_at": s.autosave["saved_at"], "chars": len(s.code)}

    # ------------------------------------------------------------ trace (FR-7.7, FR-7.11)
    async def ingest_trace(self, batch: TraceBatch) -> dict:
        probes = []
        async with self.lock:
            s = self.session
            seen = set(s.received_seqs)
            fresh = [e for e in batch.events if e.seq is None or e.seq not in seen]
            scaffolds = list(self.problem.stubs().values()) + [self.problem.signature_text(k) for k in LANGUAGES]
            earlier = [x["source"] for x in s.snapshots]
            for e in fresh:
                if e.seq is not None:
                    seen.add(e.seq)
                if e.kind == "paste":
                    size = e.paste_size or e.chars
                    e.paste_size = size
                    e.paste_source = classify_paste(e.text, size, scaffolds, earlier, e.copied_in_editor)
                    if e.paste_source == "external":
                        # M18 hand-off: one supporting integrity signal, never an accusation
                        s.integrity_signals.append({"kind": "external_paste", "t_ms": e.t_ms, "size": size,
                                                    "lines": [e.line_start, e.line_end], "module": "M18"})
                        if size >= 80:
                            probes.append(interviewer.after_paste(s, s.code, e.line_start, size))
                if e.kind in ("insert", "delete", "paste"):
                    self.last_edit_line = e.line_end
                    self.last_edit_at = time.time()
                e.text = None                       # classified; the text itself is not kept
                e.copied_in_editor = None
            s.received_seqs = sorted(seen)
            if batch.emitted:
                s.emitted = max(s.emitted, batch.emitted)
            merged = coalesce([EditEvent(**x) for x in s.events[-1:]] + fresh) if s.events else coalesce(fresh)
            s.events = (s.events[:-1] if s.events else []) + [m.model_dump(exclude_none=True) for m in merged]
            s.events = s.events[-MAX_EVENTS:]
            if buffer_cleared(fresh) is not None and not s.submitted:
                probes.append(interviewer.after_clear(s))
        await self.push_probes(probes)
        await self.save()
        return {"received": len(fresh), "total": len(self.session.events),
                "completeness": round(len(self.session.received_seqs) / self.session.emitted, 4) if self.session.emitted else None}

    # ------------------------------------------------------------ narration (FR-7.10)
    async def narrate(self, t_ms: int, text: str, dur_ms: int | None, source: str) -> dict:
        async with self.lock:
            s = self.session
            s.utterances.append({"t_ms": t_ms, "dur_ms": dur_ms or len(text.split()) * 400, "text": text[:2000],
                                 "source": source})
            s.utterances = s.utterances[-500:]
        await self.save()
        return {"utterances": len(self.session.utterances)}

    # ------------------------------------------------------------ student tests (FR-7.6)
    async def add_test(self, args, expected, has_expected: bool) -> tuple[dict | None, str | None]:
        err = validate_student_test(self.problem, args, expected, has_expected)
        if err:
            return None, err
        async with self.lock:
            s = self.session
            if len(s.student_tests) >= MAX_STUDENT_TESTS:
                return None, f"You can add up to {MAX_STUDENT_TESTS} of your own tests."
            t = {"id": f"u{len(s.student_tests) + 1}", "args": args, "expected": expected if has_expected else None,
                 "has_expected": has_expected, "added_ms": s.now_ms(), "failed_own_code": False}
            s.student_tests.append(t)
            s.note("own_test", "added an own test case", "good")
        await self.save()
        return t, None

    # ------------------------------------------------------------ run (FR-7.5, §6.4)
    async def run(self, language: str, source: str, on_event=None) -> dict:
        """EC-7.15: a new run cancels the one in flight; the cancelled caller gets {cancelled: true}."""
        prev = self.run_task
        if prev and not prev.done():
            prev.cancel()
        task = asyncio.create_task(self._run(language, source, on_event))
        self.run_task = task
        await asyncio.wait({task})
        if task.cancelled():
            return {"cancelled": True}
        return task.result()

    async def _run(self, language: str, source: str, on_event) -> dict:
        s, p = self.session, self.problem
        if s.submitted:
            return {"error": "This round is already submitted."}
        async with self.lock:
            self._update_code(source, language)
            s.last_activity = time.time()
            s.snapshot(s.code, s.language)
            code, lang = s.code, s.language
            own = [TestCase(t["id"], t["args"], t.get("expected"), tier="student", note="your test")
                   for t in s.student_tests]

        if not can_execute(lang):
            return await self._unavailable_run(lang, code, "language_not_executed" if not LANGUAGES[lang].executed
                                               else "runner")

        expected = {t.id: t for t in p.visible}
        own_by_id = {t["id"]: t for t in s.student_tests}

        def stream(obj):
            if on_event is None:
                return
            t = expected.get(obj["id"])
            item = {"id": obj["id"], "raw_status": obj["status"], "time_ms": obj.get("time_ms")}
            if t is not None:
                from .judge import _equal
                ok = obj["status"] == "ok" and _equal(obj.get("got"), t.expected, p.compare)
                item.update(status="pass" if ok else ("fail" if obj["status"] == "ok" else obj["status"]),
                            note=t.note, args=t.args, expected=t.expected, got=obj.get("got"), error=obj.get("error"),
                            tier="visible")
            else:
                st = own_by_id.get(obj["id"])
                status = obj["status"]
                if status == "ok" and st is not None:
                    from .judge import _equal
                    status = ("pass" if _equal(obj.get("got"), st["expected"], p.compare) else "fail") \
                        if st.get("has_expected") else "ran"
                item.update(tier="student", status=status, note="your test", got=obj.get("got"), error=obj.get("error"),
                            args=st["args"] if st else None, expected=st.get("expected") if st else None)
            on_event({"type": "test", **item})

        if on_event:
            from .sandbox import queue
            ahead = queue().ahead()
            on_event({"type": "status", "state": "running", "ahead": ahead})
        ex = await execute(code, p.function_name, p.visible + own, language=lang, problem=p, on_test=stream)
        if ex.unavailable:
            return await self._unavailable_run(lang, code, ex.unavailable)

        graded = grade(p, p.visible, ex, lang) if ex.compiled else []
        student = grade_student_tests(p, s.student_tests, ex) if ex.compiled else []
        async with self.lock:
            rr = run_result(s, lang, ex, graded, student)
            ev = [EditEvent(**e) for e in s.events]
            rr["approach_changes"] = approach_changes(ev)
            self._record_run(rr, graded, ex)
            for st, res in zip(s.student_tests, student):        # EC-7.10: a test that fails your own code is a good sign
                if res["status"] == "fail" and not st["failed_own_code"]:
                    st["failed_own_code"] = True
                    s.note("own_test_failed", "wrote a test that caught a bug in their own code", "good")
            if not ex.compiled:
                s.note("compile_error", "compile error: free retry, not scored", "info")
            s.run_results.append({k: v for k, v in rr.items() if k != "stdout"} | {"stdout": rr["stdout"][:2000]})
            static = complexity.static_estimate(code, p.function_name, lang, p.params)
            probes = interviewer.after_run(s, p, rr, code, static)
            stated = stated_from(s)
        await self.push_probes(probes)
        await self._after_run_hints(rr, graded, static)
        if ex.compiled and graded and all(g.status == "pass" for g in graded) and stated \
                and not s.fired.get("complexity") and (self.bench_task is None or self.bench_task.done()):
            self.bench_task = asyncio.create_task(self._complexity_probe(code, lang, stated, static))
        await self.save()
        return rr

    async def _unavailable_run(self, lang: str, code: str, why: str) -> dict:
        """FR-7.17 / EC-7.16: we can't run it; say so up front and read it instead."""
        s = self.session
        async with self.lock:
            static = complexity.static_estimate(code, self.problem.function_name, lang, self.problem.params)
            rr = {"run_id": "", "at_ms": s.now_ms(), "language": lang, "compiled": True, "compile_error": None,
                  "load_error": None, "results": [], "passed": 0, "total": len(self.problem.visible),
                  "peak_memory_kb": None, "stdout": "", "stdout_truncated": False, "crashed": None,
                  "execution_unavailable": True, "unavailable_reason": why, "wall_ms": 0,
                  "message": (f"I can't run {LANGUAGES[lang].label}, so I'll read your code instead."
                              if why == "language_not_executed" else "Can't run right now. I'll read your code instead."),
                  "static_hint": static.complexity}
            s.run_results.append(rr)
            s.note("execution_unavailable", rr["message"])
            probe = interviewer.not_executed(s) if why == "language_not_executed" else interviewer.unavailable(s)
        await self.push_probes([probe])
        await self.save()
        return rr

    def _record_run(self, rr: dict, graded: list[GradedTest], ex) -> None:
        """Feeds the helper's trigger policy and the live skill estimate."""
        s, p = self.session, self.problem
        prev = s.last_run()
        total = len(p.visible)
        delta = 0.0
        if not ex.compiled:
            ce = ex.compile_error or {}
            rec = RunRecord(time.time(), 0, total, [t.id for t in p.visible], ce.get("type", "CompileError"),
                            f"err:{ce.get('type')}:{ce.get('line')}")
            delta -= 0.01
        else:
            passed = sum(g.status == "pass" for g in graded)
            failing = [g.id for g in graded if g.status != "pass"]
            err = ex.load_error or next((g.error for g in graded if g.error), None)
            err_type = err.get("type") if err else None
            sig = f"err:{err_type}:{err.get('line')}" if err_type else ("fail:" + ",".join(failing) if failing else "pass")
            rec = RunRecord(time.time(), passed, total, failing, err_type, sig)
            if passed > s.best_visible_passed:
                delta += 0.02 * min(3, passed - s.best_visible_passed)
                s.best_visible_passed = passed
            if passed == total and s.first_full_pass_at is None:
                s.first_full_pass_at = time.time()
                if not s.fast_bonus_given and s.elapsed < p.expected_minutes * 60 * 0.5 and not s.hints:
                    delta += 0.05
                    s.fast_bonus_given = True
        if prev and rec.error_type and prev.error_type == rec.error_type:
            delta -= 0.02
        elif prev and rec.failing and prev.signature == rec.signature:
            delta -= 0.01
        s.runs.append(rec)
        self.last_visible = graded or None
        self._level_changed = s.nudge_level(delta) if delta else False

    async def _after_run_hints(self, rr: dict, graded: list[GradedTest], static) -> None:
        await self._send_level(getattr(self, "_level_changed", False))
        s, p = self.session, self.problem
        rec = s.last_run()
        if rec is None:
            return
        if rec.error_type:
            await self._maybe_hint("error_streak")
        elif rec.failing:
            await self._maybe_hint("fail_streak")
        else:
            exp, got = complexity.rank(p.expected_complexity), complexity.rank(static.complexity)
            if exp is not None and got is not None and got > exp:
                await self._maybe_hint("inefficiency")

    async def _complexity_probe(self, code: str, lang: str, stated: str, static) -> None:
        """'You said O(n) — but this ran 4x slower when I doubled the input' (§6.6)."""
        try:
            from .judge import empirical_complexity
            emp = await empirical_complexity(self.problem, code, lang)
            if emp.state != "measured" or len(emp.points) < 2:
                return
            pts = dict(emp.points)
            ratio = pts.get(1600, 0) / pts[800] if pts.get(800) else 0
            async with self.lock:
                probe = interviewer.complexity_disagreement(self.session, stated, emp.complexity, ratio, code,
                                                            static.hotspot_line)
            await self.push_probes([probe])
        except asyncio.CancelledError:
            pass
        except Exception:
            log.exception("complexity probe failed")

    # ------------------------------------------------------------ submit
    async def submit(self, language: str, source: str, gave_up: bool = False) -> dict:
        s, p = self.session, self.problem
        if s.submitted:
            return {"status": "submitted", "report": s.final_report}
        if self.run_task and not self.run_task.done():
            self.run_task.cancel()
        async with self.lock:
            self._update_code(source, language)
            s.snapshot(s.code, s.language)
            code, lang = s.code, s.language
            s.gave_up = s.gave_up or gave_up
        ex = await execute(code, p.function_name, p.all_tests(), language=lang, problem=p)
        if not ex.compiled and not s.gave_up and not ex.unavailable:
            # FR-7.12 / EC-7.2: a compile error on submit is a free retry
            async with self.lock:
                s.runs.append(RunRecord(time.time(), 0, len(p.visible), [t.id for t in p.visible],
                                        (ex.compile_error or {}).get("type", "CompileError"), "err:compile:submit"))
                s.note("compile_error", "submit didn't compile: free retry", "info")
            await self.save()
            return {"status": "compile_error", "retry": True, "compile_error": ex.compile_error}
        report = await final_report(s, p, code, lang, ex=ex)
        async with self.lock:
            s.submitted = True
            s.final_report = report
        self.close()
        await self.save()
        await self.push("submitted", total=report["total"])
        return {"status": "submitted", "report": report}

    def replay(self) -> dict:
        return replay.build(self.session, self.problem)

    # ------------------------------------------------------------ helper
    async def help(self, message: str, source: str | None) -> None:
        async with self.lock:
            if source is not None:
                self._update_code(source)
            if self.session.submitted:
                return
            changed = self.session.nudge_level(-0.03)
        await self._send_level(changed)
        await self._maybe_hint("request", message)

    async def _maybe_hint(self, trigger: str, message: str = "") -> None:
        if self.hint_task and not self.hint_task.done():
            if trigger == "request":
                await self.push("helper_status", state="busy")
            return
        decision = helper.decide(self.session, trigger)
        if decision is None:
            if trigger == "request":
                await self.push("helper_status", state="idle")
            return
        if decision.trigger == "inefficiency":
            self.session.inefficiency_flagged = True
        await self.push("helper_status", state="thinking")
        self.hint_task = asyncio.create_task(self._deliver_hint(decision, message))

    async def _deliver_hint(self, decision: helper.HintDecision, message: str) -> None:
        s, p = self.session, self.problem
        signature = s.current_signature()
        syntax = analyze(s.code, p.function_name).syntax_error if s.language == "python" else None
        try:
            text = await helper.generate(s, p, decision, s.code, self.last_visible, syntax, message)
        except Exception as e:
            log.exception("hint generation failed: %s", e)
            text = p.hints[decision.rung - 1]
        if s.submitted:
            return
        s.hints.append(HintRecord(time.time(), decision.rung, decision.trigger, text, signature))
        await self.push("hint", rung=decision.rung, rung_name=helper.RUNG_NAMES[decision.rung],
                        trigger=decision.trigger, trigger_label=helper.TRIGGER_LABELS[decision.trigger],
                        text=text, band=s.band, at=time.time())
        await self.push("helper_status", state="idle")
        await self.save()

    async def _idle_loop(self) -> None:
        try:
            while self.sockets and not self.session.submitted:
                await asyncio.sleep(config.IDLE_CHECK_SECONDS)
                await self._maybe_hint("idle")
                if time.time() - self.last_edit_at > STUCK_AFTER_S and self.session.events:
                    async with self.lock:
                        probe = interviewer.stuck(self.session, self.session.code, self.last_edit_line)
                    await self.push_probes([probe])
        except asyncio.CancelledError:
            pass

    async def _send_level(self, changed: bool) -> None:
        s = self.session
        pol = helper.POLICY[s.band]
        await self.push("level", value=round(s.level_value, 3), band=s.band, declared=s.declared_level,
                        changed=changed, max_rung=pol["max_rung"], proactive_idle=pol["idle"])


# ---------------------------------------------------------------- registry

_engines: dict[str, TurnEngine] = {}


async def engine_for(turn_id: str) -> TurnEngine | None:
    eng = _engines.get(turn_id)
    if eng is not None:
        return eng
    s = await store.get(turn_id)
    if s is None:
        return None
    p = get_problem(s.problem_id)
    if p is None:
        return None
    eng = _engines[turn_id] = TurnEngine(s, p)
    return eng


def forget(turn_ids: list[str]) -> None:
    """Drop the engines of rounds the store no longer holds, and stop what they were doing."""
    for turn_id in turn_ids:
        eng = _engines.pop(turn_id, None)
        if eng is not None:
            eng.close()


def register(session: Session, problem: Problem) -> TurnEngine:
    eng = _engines[session.id] = TurnEngine(session, problem)
    return eng
