"""Languages the editor offers, and which of them we execute.

Executed (FR-7.1, Trap 6): Python, Java, C++, JavaScript. Anything else may be written
but is scored by reading, and the student is told so up front (EC-7.16).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Language:
    id: str               # our id, also the API value
    label: str
    monaco: str           # Monaco language id
    executed: bool
    multiplier: float     # default time multiplier vs C++ (FR-7.4); calibration overrides per problem
    judge0_id: int | None = None


LANGUAGES: dict[str, Language] = {
    "python": Language("python", "Python", "python", True, 8.0, 71),
    "java": Language("java", "Java", "java", True, 2.0, 62),
    "cpp": Language("cpp", "C++", "cpp", True, 1.0, 54),
    "javascript": Language("javascript", "JavaScript", "javascript", True, 3.0, 63),
    # written, not executed
    "go": Language("go", "Go", "go", False, 1.5),
    "rust": Language("rust", "Rust", "rust", False, 1.0),
    "typescript": Language("typescript", "TypeScript", "typescript", False, 3.0),
    "csharp": Language("csharp", "C#", "csharp", False, 2.0),
}

EXECUTED = [k for k, v in LANGUAGES.items() if v.executed]


def get(lang: str) -> Language | None:
    return LANGUAGES.get(lang)


def camel(snake: str) -> str:
    head, *rest = snake.split("_")
    return head + "".join(w[:1].upper() + w[1:] for w in rest)


def function_name(snake: str, lang: str) -> str:
    """Python keeps snake_case; the C-family languages use camelCase."""
    return snake if lang == "python" else camel(snake)
