"""Judge edge cases: re-calibration (EC-7.3), process markers, compile-error hints."""
import time

from app import problems
from app.judge import final_report, process_score
from app.problems import PROBLEMS
from app.session import HintRecord, RunRecord, Session

from .conftest import needs_docker, run
from .test_core import GOOD, SLOW

P = PROBLEMS["two-sum"]


@needs_docker
def test_optimal_code_that_times_out_is_flagged_for_recalibration_not_penalised(monkeypatch):
    """EC-7.3: correct algorithm, TLE anyway → flag the problem, score on correctness."""
    monkeypatch.setattr(problems, "STRESS_FLOOR_MS", 0.0)
    for t in P.stress:
        monkeypatch.setattr(t, "base_ms", 0.0001)          # a limit no real run can meet
    good = run(final_report(Session("two-sum", "intermediate"), P, GOOD))
    assert good["recalibration_flag"] and good["breakdown"]["efficiency"] == 15
    slow = run(final_report(Session("two-sum", "intermediate"), P, SLOW))
    assert not slow["recalibration_flag"] and slow["breakdown"]["efficiency"] == 0   # O(n^2) is a real miss


def test_proactive_hints_from_compile_errors_are_free_but_requested_ones_count():
    s = Session("two-sum", "beginner")
    s.hints = [HintRecord(time.time(), 1, "error_streak", "x", "err:SyntaxError:3"),
               HintRecord(time.time(), 1, "error_streak", "x", "err:IndexError:2")]
    assert process_score(s) == 19                           # only the runtime-error hint costs
    s.hints.append(HintRecord(time.time(), 2, "request", "x", "err:SyntaxError:3"))
    assert process_score(s) == 17


def test_compile_error_runs_are_not_failed_runs():
    s = Session("two-sum", "beginner")
    s.runs = [RunRecord(time.time(), 0, 3, ["v1", "v2", "v3"], "SyntaxError", "err:SyntaxError:1") for _ in range(30)]
    assert process_score(s) == 20


STARTER = "def two_sum(nums, target):\n    pass\n"


def test_how_you_worked_is_unscored_when_nobody_talked_and_says_why():
    """Row 27 of the 20 Dec live run: silence kept 20/20. No docker: a no-attempt submit, execution handed in."""
    from app.sandbox import ExecutionResult

    s = Session("two-sum", "beginner")
    rep = run(final_report(s, P, STARTER, ex=ExecutionResult()))
    assert rep["breakdown"]["process"] is None and "isn't scored" in rep["process_note"]
    assert rep["max"] == 80 and "process" not in {k for k, v in rep["breakdown"].items() if v is not None}


def test_how_you_worked_is_scored_once_something_was_said():
    from app.sandbox import ExecutionResult

    s = Session("two-sum", "beginner")
    s.utterances = [{"t_ms": 5000, "text": "I would try a hash map", "dur_ms": 2000}]
    rep = run(final_report(s, P, STARTER, ex=ExecutionResult()))
    assert rep["breakdown"]["process"] == 20 and "process_note" not in rep and rep["max"] == 100


def test_own_tests_and_stating_the_approach_earn_process_credit():
    s = Session("two-sum", "beginner")
    s.hints = [HintRecord(time.time(), 3, "request", "x", "no-run")]            # -4
    s.student_tests = [{"id": "u1", "failed_own_code": True}]
    s.events = [{"t_ms": 30000, "kind": "insert", "line_start": 1, "line_end": 1, "chars": 3}]
    s.utterances = [{"t_ms": 5000, "text": "a hash map from value to index", "dur_ms": 2000}]
    assert process_score(s) == 20 - 4 + 3
