"""The judge. Independent of the helper: it sees code, test outcomes and how many hints were
used (for the process score), never the hint text itself.

Score out of 100:
  correctness 50  visible + hidden + adversarial tests
  efficiency  15  stress tests (large inputs under a calibrated, per-language time limit)
  quality     15  LLM rubric review (heuristic fallback offline)
  process     20  hint usage, debugging behaviour, own tests

Compile errors are process, not correctness (FR-7.12): they never count as failed runs and a
submit that doesn't compile is a free retry. If the code can't be executed at all, it is scored
by reading and the report says so (FR-7.17, EC-7.6, EC-7.16).
"""
from __future__ import annotations

import re
import time
import uuid
from dataclasses import dataclass, asdict

from ai_core import student_keys

from . import complexity, config
from .analysis import CodeAnalysis, analyze
from .languages import LANGUAGES
from .llm import llm, numbered
from .problems import Problem, TestCase
from .sandbox import ExecutionResult, execute
from .session import Session

WEIGHTS = {"correctness": 50, "efficiency": 15, "quality": 15, "process": 20}
RUNG_PENALTY = {1: 1.0, 2: 2.0, 3: 4.0, 4: 6.0}
MARKER_BONUS = {"wrote_own_test": 1.0, "wrote_failing_test": 1.0, "stated_approach_first": 1.0}
APPROACH_CREDIT = 10.0          # EC-7.14: partial correctness for an approach discussed, after giving up
COMPILE_TYPES = {"SyntaxError", "IndentationError", "TabError", "CompileError", "SignatureMismatch"}


@dataclass
class GradedTest:
    id: str
    tier: str
    status: str            # pass | fail | error | timeout | not_run
    time_ms: float
    note: str
    args: list | None = None       # only filled for visible (and student) tests
    expected: object = None
    got: object = None
    error: dict | None = None
    limit_ms: int | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def _equal(got, expected, mode: str) -> bool:
    if mode == "unordered":
        try:
            return isinstance(got, list) and sorted(got) == sorted(expected)
        except TypeError:
            return False
    if isinstance(expected, bool):
        return isinstance(got, (bool, int)) and got in (0, 1) and bool(got) == expected
    if isinstance(expected, float) or isinstance(got, float):
        try:
            return abs(float(got) - float(expected)) <= 1e-6 * max(1.0, abs(float(expected)))
        except (TypeError, ValueError):
            return False
    return got == expected


def grade(problem: Problem, tests: list[TestCase], ex: ExecutionResult, language: str = "python",
          reveal: bool = False) -> list[GradedTest]:
    out = []
    for t in tests:
        show = reveal or t.tier == "visible"
        if ex.load_error:
            status, raw = "error", None
        else:
            raw = ex.tests.get(t.id)
            if raw is None or raw.status in ("not_run", "skipped"):
                status = "not_run"
            elif raw.status == "timeout":
                status = "timeout"
            elif raw.status == "error":
                status = "error"
            else:
                status = "pass" if _equal(raw.got, t.expected, problem.compare) else "fail"
        g = GradedTest(
            id=t.id, tier=t.tier, status=status,
            time_ms=raw.time_ms if raw else 0.0, note=t.note,
            error=(ex.load_error if ex.load_error else (raw.error if raw else None)),
            limit_ms=problem.limit_ms(t, language) if language in LANGUAGES else None,
        )
        if show:
            g.args, g.expected = t.args, t.expected
            g.got = raw.got if raw else None
        out.append(g)
    return out


# ------------------------------------------------------------------ student tests (FR-7.6, EC-7.10/11)

_TYPECHECK = {
    "int": lambda v: isinstance(v, int) and not isinstance(v, bool) and -2**31 <= v < 2**31,
    "bool": lambda v: isinstance(v, bool),
    "str": lambda v: isinstance(v, str) and all(ord(c) < 256 for c in v),
    "int[]": lambda v: isinstance(v, list) and all(_TYPECHECK["int"](x) for x in v),
    "int[][]": lambda v: isinstance(v, list) and all(_TYPECHECK["int[]"](x) for x in v),
}
_TYPE_WORDS = {"int": "an integer", "bool": "true or false", "str": "a string",
               "int[]": "a list of integers", "int[][]": "a list of integer lists"}


def validate_student_test(problem: Problem, args, expected, has_expected: bool) -> str | None:
    """None if valid, else an inline message (EC-7.11: never counts against the student)."""
    if not isinstance(args, list):
        return "Inputs must be a list with one value per parameter, like [[2, 7, 11, 15], 9]."
    if len(args) != len(problem.params):
        names = ", ".join(p for p, _ in problem.params)
        return f"This problem takes {len(problem.params)} input(s) ({names}); you gave {len(args)}."
    for (name, typ), v in zip(problem.params, args):
        if not _TYPECHECK[typ](v):
            return f"`{name}` should be {_TYPE_WORDS[typ]}."
    size = len(str(args))
    if size > 20000:
        return "That input is too large for a custom test (keep it under 20,000 characters)."
    if has_expected and expected is not None and not _TYPECHECK[problem.returns](expected):
        return f"The expected output should be {_TYPE_WORDS[problem.returns]}."
    return None


def grade_student_tests(problem: Problem, tests: list[dict], ex: ExecutionResult) -> list[dict]:
    out = []
    for t in tests:
        raw = None if ex.load_error else ex.tests.get(t["id"])
        if ex.load_error:
            status = "error"
        elif raw is None or raw.status in ("not_run", "skipped"):
            status = "not_run"
        elif raw.status in ("timeout", "error"):
            status = raw.status
        elif t.get("has_expected"):
            status = "pass" if _equal(raw.got, t["expected"], problem.compare) else "fail"
        else:
            status = "ran"
        out.append({"id": t["id"], "tier": "student", "status": status, "args": t["args"],
                    "expected": t.get("expected") if t.get("has_expected") else None,
                    "got": raw.got if raw else None, "time_ms": raw.time_ms if raw else 0.0,
                    "error": ex.load_error or (raw.error if raw else None), "note": "your test"})
    return out


# ------------------------------------------------------------------ run results (§5 RunResult)

def run_result(session: Session, language: str, ex: ExecutionResult, graded: list[GradedTest],
               student: list[dict]) -> dict:
    results = [g.to_dict() for g in graded] + student
    scored = [g for g in graded]
    return {
        "run_id": str(uuid.uuid4()),
        "at_ms": session.now_ms(),
        "language": language,
        "compiled": ex.compiled,
        "compile_error": ex.compile_error,
        "load_error": ex.load_error,
        "results": results,
        "passed": sum(g.status == "pass" for g in scored),
        "total": len(scored),
        "peak_memory_kb": ex.peak_memory_kb,
        "stdout": ex.stdout,
        "stdout_truncated": ex.stdout_truncated,
        "crashed": ex.crashed,
        "execution_unavailable": bool(ex.unavailable),
        "unavailable_reason": ex.unavailable,
        "wall_ms": round(ex.wall_ms),
    }


# ------------------------------------------------------------------ live (every run)

def live_score(session: Session, graded_visible: list[GradedTest]) -> dict:
    total = len(graded_visible) or 1
    passed = sum(1 for g in graded_visible if g.status == "pass")
    return {
        "correctness": round(WEIGHTS["correctness"] * passed / total, 1),
        "process": round(process_score(session), 1),
        "visible_passed": passed,
        "visible_total": len(graded_visible),
        "note": "Projected from visible tests. Hidden, stress and quality are scored on submit.",
    }


def markers(session: Session) -> dict:
    own = [t for t in session.student_tests]
    first_key = next((e["t_ms"] for e in session.events if e["kind"] in ("insert", "delete", "paste")), None)
    said_before = " ".join(u["text"] for u in session.utterances if first_key is None or u["t_ms"] < first_key)
    return {
        "wrote_own_test": bool(own),
        "wrote_failing_test": any(t.get("failed_own_code") for t in own),
        "stated_approach_first": bool(complexity.concepts_in_text(said_before)) if first_key is not None else False,
        "compile_errors": sum(1 for r in session.runs if r.error_type in COMPILE_TYPES),
    }


def process_score(session: Session) -> float:
    # Free: the one-shot inefficiency warning, and proactive hints set off by compile errors
    # (EC-7.2: compile errors have no score impact). Hints the student asks for always count.
    def free(h) -> bool:
        if h.trigger == "inefficiency":
            return True
        return h.trigger == "error_streak" and h.signature.split(":")[1:2] and h.signature.split(":")[1] in COMPILE_TYPES
    penalty = sum(RUNG_PENALTY.get(h.rung, 2.0) for h in session.hints if not free(h))
    # compile errors are a free retry: they never count as failed runs (FR-7.12)
    failed_runs = sum(1 for r in session.runs if r.passed < r.total and r.error_type not in COMPILE_TYPES)
    penalty += min(5.0, max(0, failed_runs - 4) * 0.5)
    m = markers(session)
    bonus = sum(v for k, v in MARKER_BONUS.items() if m.get(k))
    return max(0.0, min(WEIGHTS["process"], WEIGHTS["process"] - penalty + bonus))


# ------------------------------------------------------------------ no-attempt (EC-7.4)

def _strip_comments(code: str, lang: str) -> str:
    if lang == "python":
        code = re.sub(r"#.*", "", code)
        code = re.sub(r'("""|\'\'\')[\s\S]*?\1', "", code)
    else:
        code = re.sub(r"//.*|/\*[\s\S]*?\*/", "", code)
    return re.sub(r"\s+", "", code)


def is_no_attempt(code: str, problem: Problem, lang: str) -> bool:
    body = _strip_comments(code, lang)
    if len(body) < 12:
        return True
    if body == _strip_comments(problem.stub(lang), lang):
        return True
    if lang == "python":
        a = analyze(code, problem.function_name)
        return a.syntax_error is None and a.has_function and a.is_stub
    return False


# ------------------------------------------------------------------ final (submit)

def _heuristic_quality(depth: int, a: CodeAnalysis | None) -> dict:
    q = 12.0
    if depth >= 3:
        q -= 3
    elif depth == 2:
        q -= 1.5
    if a is not None:
        if a.function_lines > 40:
            q -= 2
        q -= min(3, a.short_names * 0.5)
    return {
        "quality": max(0, round(q, 1)),
        "strengths": ["Solution runs end to end."],
        "improvements": (["Reduce nested loops; there is likely a single-pass approach."] if depth >= 2 else [])
        + (["Use descriptive variable names."] if a is not None and a.short_names > 2 else []),
        "summary": "Scored with the offline heuristic (no model review was available).",
        "source": "heuristic",
    }


REVIEW_SYSTEM = """You are a strict, fair code reviewer grading a timed coding exercise.
Return ONLY a JSON object, no prose, with keys:
  "quality": integer 0-15 (readability, naming, structure, idiomatic code, edge-case handling),
  "complexity": string, time and space complexity of the submitted code, e.g. "O(n) time, O(n) space",
  "strengths": list of up to 3 short strings,
  "improvements": list of up to 3 short, specific strings,
  "summary": one sentence.
Grade the code that was written, not the code that should have been written. Correctness is scored
separately from tests; only consider it where it reflects code quality (e.g. unhandled edge cases)."""

READ_SYSTEM = """You are grading a timed coding exercise by READING the code: it could not be executed.
Return ONLY a JSON object with keys:
  "likely_correct": number 0-1, your estimate that the code passes a thorough hidden test suite,
  "quality": integer 0-15, "complexity": string like "O(n)",
  "strengths": list of up to 3 short strings, "improvements": list of up to 3 short strings,
  "summary": one sentence that says the code was read, not run."""


async def _llm_review(problem: Problem, code: str, language: str, graded: list[GradedTest] | None,
                      student: str | None = None) -> dict | None:
    if graded is None:
        system, tail = READ_SYSTEM, "The code was not executed."
    else:
        by_tier: dict[str, list[int]] = {}
        for g in graded:
            d = by_tier.setdefault(g.tier, [0, 0])
            d[1] += 1
            d[0] += g.status == "pass"
        failing = [f"{g.tier} '{g.note}': {g.status}" for g in graded if g.status != "pass"]
        system = REVIEW_SYSTEM
        tail = f"Test results by tier (passed/total): {by_tier}\nFailing cases: {failing or 'none'}"
    user = (f"Problem: {problem.title}\n{problem.statement}\n\nExpected complexity: {problem.expected_complexity}\n"
            f"Language: {LANGUAGES[language].label if language in LANGUAGES else language}\n\n"
            f"Submitted code:\n{numbered(code)}\n\n{tail}")
    with student_keys.acting_for(student):
        data = await llm.json(model=config.JUDGE_MODEL, system=system, user=user, max_tokens=500, temperature=0.0)
    if not data or "quality" not in data:
        return None
    try:
        data["quality"] = max(0, min(15, float(data["quality"])))
        if graded is None:
            data["likely_correct"] = max(0.0, min(1.0, float(data.get("likely_correct", 0))))
    except (TypeError, ValueError):
        return None
    data["source"] = "llm"
    return data


async def empirical_complexity(problem: Problem, code: str, language: str) -> complexity.EmpiricalEstimate:
    """§6.6: fixed-seed inputs at n = 100..1600, median of repeated calls, capped at 15 s."""
    tests = problem.scaling_inputs()
    ex = await execute(code, problem.function_name, tests, language=language, problem=problem, mode="bench")
    if ex.unavailable:
        return complexity.EmpiricalEstimate(None, None, 0.0, [], "skipped", "sandbox unavailable")
    pts = [(int(t.id[1:]), ex.bench[t.id]) for t in tests if t.id in ex.bench]
    est = complexity.empirical_from_points(pts)
    if len(pts) < len(tests) and est.state == "inconclusive":
        est.reason = "scaling runs hit the time cap"
    return est


def complexity_estimate(static: complexity.StaticEstimate, emp: complexity.EmpiricalEstimate | None,
                        stated: str | None) -> dict:
    """§5 ComplexityEstimate."""
    measured = emp.complexity if emp and emp.state == "measured" else static.complexity
    return {
        "static": static.complexity,
        "static_confidence": static.confidence,
        "static_reasons": static.reasons,
        "hotspot_line": static.hotspot_line,
        "empirical": emp.complexity if emp and emp.state == "measured" else None,
        "empirical_r2": emp.r2 if emp else 0.0,
        "empirical_k": emp.k if emp else None,
        "empirical_state": emp.state if emp else "skipped",
        "empirical_reason": emp.reason if emp else "not run",
        "empirical_points": emp.points if emp else [],
        "stated": stated,
        "agreement": complexity.agreement(stated, measured),
    }


def stated_from(session: Session) -> str | None:
    return complexity.stated_complexity(" ".join(u["text"] for u in session.utterances))


async def final_report(session: Session, problem: Problem, code: str, language: str | None = None,
                       *, ex: ExecutionResult | None = None) -> dict:
    language = language or session.language
    tests = problem.all_tests()
    if ex is None:
        ex = await execute(code, problem.function_name, tests, language=language, problem=problem)
    static = complexity.static_estimate(code, problem.function_name, language, problem.params)
    stated = stated_from(session)
    no_attempt = is_no_attempt(code, problem, language)
    a = analyze(code, problem.function_name) if language == "python" else None
    m = markers(session)
    # "How you worked" starts at full marks and only loses points, so a student who never said a word
    # would keep 20/20 for a talk that never happened. Unscored instead, and the report says why; the
    # hints and runs it would have counted are still listed.
    talked = bool(session.utterances)
    process = process_score(session) if talked else None

    report: dict = {
        "max": 100, "weights": WEIGHTS, "language": language,
        "expected_complexity": problem.expected_complexity, "optimal_complexity": problem.expected_complexity,
        "hints_used": [{"rung": h.rung, "trigger": h.trigger} for h in session.hints],
        "runs": len(session.runs), "compile_errors": m["compile_errors"],
        "time_seconds": round(time.time() - session.started_at),
        "final_level": session.band, "declared_level": session.declared_level,
        "no_attempt": no_attempt, "gave_up": session.gave_up, "markers": m,
        "sandbox_error": ex.crashed, "execution_unavailable": bool(ex.unavailable),
        "unavailable_reason": ex.unavailable, "recalibration_flag": False, "approach_credit": 0.0,
    }

    unavailable = bool(ex.unavailable) or not ex.compiled
    if no_attempt:
        review = {"quality": 0, "strengths": [], "improvements": ["Write a first version, even a brute force, then improve it."],
                  "summary": "No attempt was submitted: only the starter code or comments.", "source": "rule"}
        correctness = efficiency = 0.0
        graded: list[GradedTest] = []
        emp = None
        scored_by = "rule"
    elif unavailable:
        # FR-7.17: score by reading. Correctness only when a model read the code; otherwise unmeasured.
        review = await _llm_review(problem, code, language, None, session.candidate_id)
        emp = None
        graded = []
        scored_by = "reading"
        if review:
            correctness = round(WEIGHTS["correctness"] * review["likely_correct"], 1)
            exp_rank, st_rank = complexity.rank(problem.expected_complexity), complexity.rank(static.complexity)
            efficiency = WEIGHTS["efficiency"] * (1.0 if st_rank is not None and exp_rank is not None and st_rank <= exp_rank else 0.4)
        else:
            correctness = efficiency = None
            review = _heuristic_quality(static.loop_depth, a)
            review["summary"] = ("Your code couldn't be run, and no model was available to read it, so correctness "
                                 "and efficiency are not scored.")
        if not ex.compiled:
            review.setdefault("improvements", []).insert(0, "The final code didn't compile: " + (ex.compile_error or {}).get("message", ""))
    else:
        scored_by = "tests"
        graded = grade(problem, tests, ex, language, reveal=True)
        core = [g for g in graded if g.tier in ("visible", "hidden", "adversarial")]
        stress = [g for g in graded if g.tier == "stress"]
        all_pass = all(g.status == "pass" for g in graded)
        emp = await empirical_complexity(problem, code, language) if all_pass else \
            complexity.EmpiricalEstimate(None, None, 0.0, [], "skipped", "skipped because a test failed")
        # EC-7.3: a stress timeout on code whose complexity matches the target is a calibration problem
        exp_rank = complexity.rank(problem.expected_complexity)
        best_known = emp.complexity if emp.state == "measured" else static.complexity
        if any(g.status == "timeout" for g in stress) and best_known and complexity.rank(best_known) is not None \
                and exp_rank is not None and complexity.rank(best_known) <= exp_rank \
                and all(g.status == "pass" for g in core):
            report["recalibration_flag"] = True
            for g in stress:
                if g.status == "timeout":
                    g.status = "pass"
                    g.note += " (timed out, but the approach is optimal: flagged for re-calibration)"
        correctness = WEIGHTS["correctness"] * sum(g.status == "pass" for g in core) / (len(core) or 1)
        efficiency = WEIGHTS["efficiency"] * sum(g.status == "pass" for g in stress) / (len(stress) or 1)
        review = await _llm_review(problem, code, language, graded, session.candidate_id) or _heuristic_quality(static.loop_depth, a)

    # EC-7.14: gave up, but discussed a sound approach -> partial credit
    if session.gave_up and not (correctness or 0) >= APPROACH_CREDIT:
        said = complexity.concepts_in_text(" ".join(u["text"] for u in session.utterances))
        if set(problem.approach_concepts) & said:
            report["approach_credit"] = APPROACH_CREDIT
            correctness = APPROACH_CREDIT

    breakdown = {
        "correctness": None if correctness is None else round(correctness, 1),
        "efficiency": None if efficiency is None else round(efficiency, 1),
        "quality": round(float(review["quality"]), 1),
        "process": None if process is None else round(process, 1),
    }
    if process is None:
        report["process_note"] = ("How you worked isn't scored: nothing was said to the interviewer, so there was "
                                  "no thinking to read. Talk through your approach next time and it will count.")
    measured = {k: v for k, v in breakdown.items() if v is not None}
    report["max"] = sum(WEIGHTS[k] for k in measured)
    report["total"] = round(sum(measured.values()), 1)
    report["breakdown"] = breakdown
    report["scored_by"] = scored_by

    def tier_summary(tier):
        items = [g for g in graded if g.tier == tier]
        cases = []
        for g in items:
            c = {"note": g.note, "status": g.status, "time_ms": g.time_ms, "limit_ms": g.limit_ms}
            if tier == "adversarial":            # revealed only in the report (Trap 4)
                c.update(args=g.args, expected=g.expected, got=g.got, error=g.error)
            elif g.status != "pass" and g.error:
                c["error"] = g.error
            cases.append(c)
        return {"passed": sum(g.status == "pass" for g in items), "total": len(items), "cases": cases}

    report["tiers"] = {t: tier_summary(t) for t in ("visible", "hidden", "stress", "adversarial")}
    report["complexity_estimate"] = complexity_estimate(static, emp, stated)
    report["complexity"] = review.get("complexity") or (report["complexity_estimate"]["empirical"]
                                                         or static.complexity or "unknown")
    report["strengths"] = review.get("strengths", [])
    report["improvements"] = review.get("improvements", [])
    report["summary"] = review.get("summary", "")
    report["review_source"] = review.get("source", "")
    return report
