"""Smoke tests: sandbox, judge and helper policy. Run from backend/: python -m pytest -q"""
import time

from app import helper
from app.judge import final_report, grade
from app.problems import PROBLEMS
from app.sandbox import execute
from app.session import HintRecord, RunRecord, Session

from .conftest import run

P = PROBLEMS["two-sum"]
GOOD = ("def two_sum(nums, target):\n    seen = {}\n    for i, x in enumerate(nums):\n"
        "        if target - x in seen:\n            return [seen[target - x], i]\n        seen[x] = i\n")
SLOW = ("def two_sum(nums, target):\n    for i in range(len(nums)):\n        for j in range(i + 1, len(nums)):\n"
        "            if nums[i] + nums[j] == target:\n                return [i, j]\n")


def test_reference_solutions_pass_everything():
    for p in PROBLEMS.values():
        ex = run(execute(p.reference_source("python"), p.function_name, p.all_tests(), problem=p))
        assert all(g.status == "pass" for g in grade(p, p.all_tests(), ex)), p.id


def test_slow_solution_times_out_on_stress_only():
    ex = run(execute(SLOW, P.function_name, P.all_tests(), problem=P))
    graded = grade(P, P.all_tests(), ex)
    assert all(g.status == "pass" for g in graded if g.tier != "stress")
    assert all(g.status == "timeout" for g in graded if g.tier == "stress")


def test_syntax_error_is_a_compile_error_and_top_level_loop_is_killed():
    ex = run(execute("def two_sum(:\n", P.function_name, P.visible, problem=P))
    assert not ex.compiled and ex.compile_error["type"] == "SyntaxError" and ex.compile_error["line"] == 1
    t = time.time()
    ex = run(execute("while True: pass", P.function_name, P.visible, problem=P))
    assert ex.load_error["type"] == "TimeoutError" and time.time() - t < 8


def test_final_report_scores():
    s = Session("two-sum", "intermediate")
    good = run(final_report(s, P, GOOD))
    slow = run(final_report(s, P, SLOW))
    assert good["breakdown"]["correctness"] == 50 and good["breakdown"]["efficiency"] == 15
    assert slow["breakdown"]["efficiency"] == 0 and slow["total"] < good["total"]


def test_helper_policy_by_level():
    for level, streak_needed in (("beginner", 2), ("intermediate", 3), ("advanced", 5)):
        s = Session("two-sum", level)
        for i in range(streak_needed - 1):
            s.runs.append(RunRecord(time.time(), 1, 3, ["v2", "v3"], None, "fail:v2,v3"))
            assert helper.decide(s, "fail_streak") is None
        s.runs.append(RunRecord(time.time(), 1, 3, ["v2", "v3"], None, "fail:v2,v3"))
        assert helper.decide(s, "fail_streak") is not None, level


def test_explicit_requests_escalate_but_respect_cap():
    s = Session("two-sum", "advanced")
    rungs = []
    for _ in range(4):
        d = helper.decide(s, "request")
        rungs.append(d.rung)
        s.hints.append(HintRecord(time.time(), d.rung, "request", "x", s.current_signature()))
    assert rungs == [1, 2, 2, 2]
