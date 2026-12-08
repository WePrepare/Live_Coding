"""Which runner is used. `auto` must never fall back to the unsandboxed local one."""
import pytest

from app import config, sandbox
from app.problems import TestCase

from .conftest import run


@pytest.fixture
def choose(monkeypatch):
    def _choose(setting: str, docker: bool):
        monkeypatch.setattr(config, "SANDBOX", setting)
        monkeypatch.setattr(sandbox, "docker_available", lambda: docker)
        monkeypatch.setattr(sandbox, "_runner_cache", None)
    return _choose


def test_auto_without_the_image_runs_nothing(choose, tmp_path):
    choose("auto", docker=False)
    marker = tmp_path / "ran.txt"
    code = f"open({str(marker)!r}, 'w').close()\ndef f(x):\n    return x\n"

    res = run(sandbox.execute(code, "f", [TestCase(id="t1", args=[1], expected=1)], params=["x"]))

    assert not marker.exists()
    assert sandbox.runner_name() == "none"
    assert not any(sandbox.can_execute(lang) for lang in ("python", "java", "cpp", "javascript"))
    assert "SANDBOX=local" in res.unavailable and not res.tests


def test_local_runner_still_works_when_asked_for(choose):
    choose("local", docker=False)
    assert sandbox.runner_name() == "local"
    assert sandbox.can_execute("python") and not sandbox.can_execute("java")


def test_auto_uses_docker_when_the_image_exists(choose):
    choose("auto", docker=True)
    assert sandbox.runner_name() == "docker"
