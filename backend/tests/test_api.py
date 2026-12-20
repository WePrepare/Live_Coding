"""The /v1/coding API end to end: contract gates, access, and the edge cases of spec §9."""
import json
import re
import threading
import time
from pathlib import Path

import pytest

from app import engine as engines
from app.problems import PROBLEMS

from .conftest import needs_docker
from .test_core import GOOD, SLOW

FRONTEND = (Path(__file__).resolve().parents[2] / "frontend" / "index.html").read_text(encoding="utf-8")
P = PROBLEMS["two-sum"]


def new_turn(client, language="python", qid="two-sum", mode="practice", level="intermediate"):
    d = client.post("/v1/coding/turns", json={"question_id": qid, "language": language, "mode": mode, "level": level}).json()
    return d["turn_id"], {"X-Turn-Token": d["token"]}, d


def post(client, tid, h, path, body):
    return client.post(f"/v1/coding/{tid}{path}", json=body, headers=h)


# --------------------------------------------------------------------------- contract gates

def test_every_coding_route_has_a_client_in_the_frontend(client):
    """First moves, rule 4: every route has a client. M01 shipped ten routes nobody could reach."""
    from app.main import app
    missing = []
    for r in app.routes:
        path = getattr(r, "path", "")
        if not path.startswith("/v1/coding"):
            continue
        tail = path.replace("/v1/coding", "").replace("/{turn_id}", "").replace("/{question_id}", "/")
        needle = tail or "${turn.turn_id}`"
        if tail == "/problems/":
            needle = "/problems/${"
        if needle not in FRONTEND:
            missing.append(path)
    assert not missing, missing


def test_frontend_honours_the_editor_rules():
    for rule in ("quickSuggestions: false", "suggestOnTriggerCharacters: false", "accessibilitySupport: \"on\"",
                 "fontSize: 14", "KeyCode.Enter", "Simple editor mode", "it needs a bigger screen", "sendBeacon",
                 'aria-live="polite"', "Timeline as a table", "innerWidth < 768"):
        assert rule in FRONTEND, rule


def test_problem_route_never_ships_hidden_or_adversarial_inputs(client):
    body = json.dumps(client.get("/v1/coding/problems/two-sum").json())
    for t in P.hidden + P.adversarial:
        assert json.dumps(t.args)[1:-1] not in body or t.args in [v.args for v in P.visible]
    assert set(json.loads(body)["signature"]) >= {"python", "java", "cpp", "javascript"}


# --------------------------------------------------------------------------- access (router-level)

def test_every_turn_route_needs_its_token(client):
    tid, h, _ = new_turn(client)
    other_tid, other_h, _ = new_turn(client)
    routes = [("get", ""), ("post", "/run"), ("post", "/submit"), ("post", "/tests"), ("post", "/trace"),
              ("post", "/autosave"), ("post", "/narration"), ("post", "/language"), ("get", "/replay"), ("get", "/complexity")]
    for method, path in routes:
        for headers in ({}, {"X-Turn-Token": "nope"}, other_h):
            r = getattr(client, method)(f"/v1/coding/{tid}{path}", headers=headers, **({"json": {}} if method == "post" else {}))
            assert r.status_code == 403, (method, path, r.status_code)
    assert client.get(f"/v1/coding/{tid}?token={h['X-Turn-Token']}").status_code == 200    # beacon-style query token
    assert client.get("/v1/coding/doesnotexist", headers=h).status_code == 404


def test_live_socket_rejects_a_wrong_token(client):
    from starlette.websockets import WebSocketDisconnect
    tid, _, _ = new_turn(client)
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"/v1/coding/{tid}/live?token=wrong") as ws:
            ws.receive_json()


# --------------------------------------------------------------------------- runs

@needs_docker
def test_streamed_run_sends_each_test_then_the_result(client):
    tid, h, _ = new_turn(client)
    with client.stream("POST", f"/v1/coding/{tid}/run", json={"language": "python", "source": GOOD},
                       headers=h | {"Accept": "application/x-ndjson"}) as r:
        kinds = [json.loads(line)["type"] for line in r.iter_lines() if line]
    assert kinds == ["status", "test", "test", "test", "result"]


@needs_docker
def test_compile_errors_are_free(client):
    """FR-7.12 / AC-7.7: compile errors never count as correctness failures; submit is a free retry."""
    tid, h, _ = new_turn(client)
    for _ in range(6):
        r = post(client, tid, h, "/run", {"language": "python", "source": "def two_sum(nums, target)\n    pass\n"}).json()
        assert r["compiled"] is False and r["compile_error"]["line"] == 1
    sub = post(client, tid, h, "/submit", {"language": "python", "source": "def two_sum(:"}).json()
    assert sub == {"status": "compile_error", "retry": True, "compile_error": sub["compile_error"]}
    rep = post(client, tid, h, "/submit", {"language": "python", "source": GOOD}).json()["report"]
    # Nobody talked, so "how you worked" is unscored; the free compile errors still show.
    assert rep["breakdown"]["process"] is None and rep["compile_errors"] == 7 and rep["breakdown"]["correctness"] == 50


@needs_docker
def test_own_tests_validate_inline_and_a_failing_one_is_a_good_sign(client):
    """FR-7.6, EC-7.10, EC-7.11."""
    tid, h, _ = new_turn(client)
    bad = [([[1, 2]], None, "takes 2 input"), ([["a"], 1], None, "list of integers"), ([[1, 2], 3], "x", "expected output")]
    for args, exp, msg in bad:
        r = post(client, tid, h, "/tests", {"args": args, "expected": exp, "has_expected": exp is not None})
        assert r.status_code == 422 and msg in r.json()["detail"]
    assert post(client, tid, h, "/tests", {"args": [[1, 5, 9], 10], "expected": [0, 2]}).status_code == 200
    buggy = "def two_sum(nums, target):\n    return [0, 1]\n"
    r = post(client, tid, h, "/run", {"language": "python", "source": buggy}).json()
    own = [x for x in r["results"] if x["tier"] == "student"]
    assert own and own[0]["status"] == "fail" and r["total"] == 3          # own tests don't change the score
    rep = post(client, tid, h, "/submit", {"language": "python", "source": GOOD}).json()["report"]
    assert rep["markers"]["wrote_own_test"] and rep["markers"]["wrote_failing_test"]


@needs_docker
def test_two_runs_in_flight_cancel_the_earlier_one(client):
    """EC-7.15."""
    tid, h, _ = new_turn(client)
    slow = "import time\ndef two_sum(nums, target):\n    time.sleep(1.5)\n    return [0, 1]\n"
    out = {}

    def first():
        out["first"] = post(client, tid, h, "/run", {"language": "python", "source": slow}).json()
    th = threading.Thread(target=first)
    th.start()
    time.sleep(0.6)
    out["second"] = post(client, tid, h, "/run", {"language": "python", "source": GOOD}).json()
    th.join(30)
    assert out["first"] == {"cancelled": True}
    assert out["second"]["passed"] == 3


# --------------------------------------------------------------------------- languages we don't run, sandbox down

def test_unsupported_language_is_read_not_run(client):
    """EC-7.16 / FR-7.17: allowed for writing, stated up front, scored by reading."""
    tid, h, d = new_turn(client, language="go")
    assert d["executed"] is False and "I can't run" in d["problem"]["starter_code"]
    r = post(client, tid, h, "/run", {"language": "go", "source": "func twoSum() {}"}).json()
    assert r["execution_unavailable"] and "read your code" in r["message"]
    rep = post(client, tid, h, "/submit", {"language": "go", "source": "func twoSum(nums []int, t int) []int {\n  for i := range nums {\n  }\n  return nil\n}\n"}).json()["report"]
    assert rep["execution_unavailable"] and rep["scored_by"] == "reading"
    assert rep["breakdown"]["correctness"] is None and rep["max"] < 100      # offline: not scored, never guessed


def test_sandbox_down_scores_by_reading(client, monkeypatch):
    """EC-7.6: execution_unavailable, explicitly marked in the report."""
    from app import sandbox

    async def down(prog, wall_ms, *a, **k):
        return "", "connection refused"
    monkeypatch.setattr(sandbox, "_run_docker", down)
    monkeypatch.setattr(sandbox, "_run_local", down)
    monkeypatch.setattr(sandbox, "_run_judge0", down)
    tid, h, _ = new_turn(client)
    r = post(client, tid, h, "/run", {"language": "python", "source": GOOD}).json()
    assert r["execution_unavailable"] and r["message"].startswith("Can't run right now")
    rep = post(client, tid, h, "/submit", {"language": "python", "source": GOOD}).json()["report"]
    assert rep["execution_unavailable"] and rep["scored_by"] == "reading" and rep["unavailable_reason"] == "connection refused"


# --------------------------------------------------------------------------- trace, probes, recovery

def until(ws, type_, limit=50):
    for _ in range(limit):
        m = ws.receive_json()
        if m["type"] == type_:
            return m
    raise AssertionError(f"no {type_}")


def test_external_paste_is_flagged_and_probed(client):
    """EC-7.7 / FR-7.11: runs normally, paste flagged (M18), probe fires."""
    tid, h, d = new_turn(client)
    post(client, tid, h, "/autosave", {"source": P.stub("python"), "language": "python", "t_ms": 1000})
    with client.websocket_connect(f"/v1/coding/{tid}/live?token={d['token']}") as ws:
        until(ws, "level")
        pasted = GOOD
        batch = {"events": [{"t_ms": 5000, "kind": "paste", "line_start": 1, "line_end": 6, "chars": len(pasted),
                             "paste_size": len(pasted), "text": pasted, "seq": 0, "buffer_chars": len(pasted)}], "emitted": 1}
        r = client.post(f"/v1/coding/{tid}/trace", content=json.dumps(batch), headers=h).json()
        assert r["completeness"] == 1.0
        probe = until(ws, "probe")
        assert probe["kind"] == "paste" and re.search(r"line \d+", probe["text"])
    eng = engines._engines[tid]
    assert eng.session.integrity_signals[0]["module"] == "M18"
    assert "text" not in eng.session.events[0]                         # classified, then dropped


def test_scaffold_paste_is_not_a_signal(client):
    tid, h, _ = new_turn(client)
    stub = P.stub("python")
    batch = {"events": [{"t_ms": 500, "kind": "paste", "line_start": 1, "line_end": 3, "chars": len(stub) + 40,
                         "paste_size": len(stub) + 40, "text": stub + "\n" * 40, "seq": 0}], "emitted": 1}
    client.post(f"/v1/coding/{tid}/trace", content=json.dumps(batch), headers=h)
    assert engines._engines[tid].session.integrity_signals == []


def test_language_mismatch_is_offered_not_failed(client):
    """EC-7.5."""
    tid, h, d = new_turn(client)
    java = P.reference_source("java")
    with client.websocket_connect(f"/v1/coding/{tid}/live?token={d['token']}") as ws:
        until(ws, "level")
        ws.send_json({"type": "code", "code": java, "language": "python"})
        probe = until(ws, "probe")
    assert probe["kind"] == "language_mismatch" and probe["actions"][0]["language"] == "java"


def test_clearing_the_editor_offers_a_hint_or_moving_on(client):
    """EC-7.14: offer a hint; if declined, move on gracefully with partial credit for the approach."""
    tid, h, d = new_turn(client)
    post(client, tid, h, "/narration", {"t_ms": 3000, "text": "I'd keep a hash map from each value to its index"})
    with client.websocket_connect(f"/v1/coding/{tid}/live?token={d['token']}") as ws:
        until(ws, "level")
        batch = {"events": [{"t_ms": 9000, "kind": "insert", "line_start": 1, "line_end": 4, "chars": 150, "seq": 0, "buffer_chars": 150},
                            {"t_ms": 30000, "kind": "delete", "line_start": 1, "line_end": 4, "chars": 150, "seq": 1, "buffer_chars": 0}],
                 "emitted": 2}
        client.post(f"/v1/coding/{tid}/trace", content=json.dumps(batch), headers=h)
        probe = until(ws, "probe")
    assert probe["kind"] == "cleared" and {a["id"] for a in probe["actions"]} == {"hint", "move_on"}
    rep = post(client, tid, h, "/submit", {"language": "python", "source": "", "gave_up": True}).json()["report"]
    assert rep["gave_up"] and rep["approach_credit"] == 10 and rep["breakdown"]["correctness"] == 10


def test_comment_only_is_no_attempt(client):
    """EC-7.4."""
    tid, h, _ = new_turn(client)
    rep = post(client, tid, h, "/submit", {"language": "python",
                                           "source": "def two_sum(nums, target):\n    # use a dict here\n    pass\n"}).json()["report"]
    assert rep["no_attempt"] and rep["breakdown"]["correctness"] == 0


def test_disconnect_recovery_returns_the_latest_server_copy(client):
    """EC-7.9 / AC-7.2: the server's autosave survives the engine being dropped (process restart)."""
    tid, h, _ = new_turn(client)
    post(client, tid, h, "/autosave", {"source": GOOD, "language": "python", "t_ms": 42000})
    engines._engines.pop(tid)                                       # the engine is gone; the store isn't
    st = client.get(f"/v1/coding/{tid}", headers=h).json()
    assert st["source"] == GOOD and st["autosave"]["t_ms"] == 42000 and not st["submitted"]


def test_trace_dedupes_and_reports_completeness(client):
    """AC-7.6: captured / emitted, and retries never double-count."""
    tid, h, _ = new_turn(client)
    evs = [{"t_ms": i * 3000, "kind": "insert", "line_start": i + 1, "line_end": i + 1, "chars": 5, "seq": i} for i in range(10)]
    client.post(f"/v1/coding/{tid}/trace", content=json.dumps({"events": evs[:6], "emitted": 6}), headers=h)
    r = client.post(f"/v1/coding/{tid}/trace", content=json.dumps({"events": evs[4:9], "emitted": 10}), headers=h).json()
    assert r["completeness"] == 0.9                                 # seq 9 never arrived
    assert len(engines._engines[tid].session.events) == 9


def test_replay_and_complexity_wait_for_the_round_to_end(client):
    tid, h, _ = new_turn(client)
    assert client.get(f"/v1/coding/{tid}/replay", headers=h).status_code == 409
    assert client.get(f"/v1/coding/{tid}/complexity", headers=h).status_code == 409


@needs_docker
def test_replay_shows_the_approach_change_and_the_silence(client):
    """FR-7.15 manual-QA scenario: brute force, then a silent rewrite to a hash map."""
    tid, h, _ = new_turn(client)
    post(client, tid, h, "/autosave", {"source": SLOW, "language": "python", "t_ms": 100000})
    evs = [{"t_ms": 40000, "kind": "insert", "line_start": 1, "line_end": 5, "chars": 160, "seq": 0, "buffer_chars": 200},
           {"t_ms": 250000, "kind": "delete", "line_start": 2, "line_end": 5, "chars": 150, "seq": 1, "buffer_chars": 50},
           {"t_ms": 290000, "kind": "insert", "line_start": 2, "line_end": 6, "chars": 140, "seq": 2, "buffer_chars": 190}]
    client.post(f"/v1/coding/{tid}/trace", content=json.dumps({"events": evs, "emitted": 3}), headers=h)
    post(client, tid, h, "/autosave", {"source": GOOD, "language": "python", "t_ms": 300000})
    post(client, tid, h, "/submit", {"language": "python", "source": GOOD})
    rp = client.get(f"/v1/coding/{tid}/replay", headers=h).json()
    labels = [e["label"] for e in rp["timeline"]]
    assert "read the problem (40s, no typing)" in labels
    assert "started typing with no approach stated" in labels
    assert any("approach change" in x for x in labels)
    change = next(e for e in rp["timeline"] if "approach change" in e["label"])
    assert "You said nothing here" in change["note"]
    assert [p["label"] for p in rp["phases"]] == ["brute force: nested loops", "hash map approach"]
    assert rp["alignment"]["state"] == "silent" and rp["trace_completeness"] == 1.0
    cx = client.get(f"/v1/coding/{tid}/complexity", headers=h).json()
    assert cx["static"] == "O(n)" and cx["agreement"] == "unknown"
