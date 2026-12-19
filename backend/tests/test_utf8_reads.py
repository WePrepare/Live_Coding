"""Every file the app reads or writes as text names UTF-8 (2026-12-20).

Without an encoding, Python uses the machine's locale: cp1252 on Windows, where the
first non-ASCII byte failed (frontend/index.html stopped this suite from collecting).
The server runs UTF-8, so only a laptop broke; this keeps it that way.
"""

import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"


def test_every_read_text_and_write_text_names_its_encoding():
    missing = []
    for path in sorted(APP.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in ("read_text", "write_text")
                and not any(k.arg == "encoding" for k in node.keywords)
            ):
                missing.append(f"{path.relative_to(APP).as_posix()}:{node.lineno}")
    assert missing == []
