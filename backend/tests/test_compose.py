import re
from pathlib import Path

COMPOSE = (Path(__file__).resolve().parents[2] / "docker-compose.yml").read_text(encoding="utf-8")


def test_the_app_port_is_published_on_loopback_only():
    assert '"127.0.0.1:8000:8000"' in COMPOSE
    assert not re.findall(r'^\s*-\s*"?\d+:\d+"?\s*$', COMPOSE, re.M)
