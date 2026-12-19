"""Check the runtime dependencies needed for platform identity in a clean install."""

import re
from pathlib import Path


def test_identity_dependencies_are_explicit_and_importable():
    requirements = Path(__file__).resolve().parents[1] / "requirements.txt"
    names = {
        re.split(r"[^a-z0-9-]", line.strip().lower(), maxsplit=1)[0]
        for line in requirements.read_text(encoding="utf-8").splitlines()
    }
    assert {"ai-core", "sqlalchemy"} <= names

    from ai_core.signed_identity import install_from_env
    from sqlalchemy import create_engine

    assert callable(install_from_env)
    assert callable(create_engine)
