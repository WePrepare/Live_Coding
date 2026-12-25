"""Session state, the live skill estimator, and an optional Redis-backed store."""
from __future__ import annotations

import json
import secrets
import time
import uuid
from dataclasses import dataclass, field, asdict, fields

from . import config

LEVEL_PRIORS = {"beginner": 0.25, "intermediate": 0.55, "advanced": 0.8}


def band_for(value: float) -> str:
    if value < 0.4:
        return "beginner"
    if value < 0.7:
        return "intermediate"
    return "advanced"


@dataclass
class RunRecord:
    at: float
    passed: int
    total: int
    failing: list[str]
    error_type: str | None
    signature: str


@dataclass
class HintRecord:
    at: float
    rung: int
    trigger: str
    text: str
    signature: str


@dataclass
class Session:
    problem_id: str
    declared_level: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    level_value: float = 0.5
    code: str = ""
    started_at: float = field(default_factory=time.time)
    last_activity: float = field(default_factory=time.time)
    last_structure: str = ""
    runs: list[RunRecord] = field(default_factory=list)
    hints: list[HintRecord] = field(default_factory=list)
    best_visible_passed: int = 0
    first_full_pass_at: float | None = None
    fast_bonus_given: bool = False
    inefficiency_flagged: bool = False
    submitted: bool = False
    final_report: dict | None = None
    level_history: list[tuple[float, float]] = field(default_factory=list)

    # ---- M07 turn state
    language: str = "python"
    mode: str = "practice"                      # practice | mock (open decision 3: live buffer probes)
    candidate_id: str | None = None             # the signed-in student (2026-11-22): M04 reporting
    token: str = field(default_factory=lambda: secrets.token_urlsafe(24))
    events: list[dict] = field(default_factory=list)          # coalesced EditEvents (paste text dropped)
    received_seqs: list[int] = field(default_factory=list)
    emitted: int = 0
    trace_partial: bool = False
    snapshots: list[dict] = field(default_factory=list)       # {t_ms, source, language}: autosaves + runs
    autosave: dict | None = None                              # latest {source, language, t_ms, saved_at}
    run_results: list[dict] = field(default_factory=list)     # RunResult dicts, visible + own tests only
    student_tests: list[dict] = field(default_factory=list)
    utterances: list[dict] = field(default_factory=list)      # {t_ms, dur_ms, text, source}
    probes: list[dict] = field(default_factory=list)
    integrity_signals: list[dict] = field(default_factory=list)   # M18 outbox
    process_notes: list[dict] = field(default_factory=list)
    fired: dict = field(default_factory=dict)                 # probe kind -> count, to keep probes rare
    gave_up: bool = False

    def now_ms(self) -> int:
        return int((time.time() - self.started_at) * 1000)

    def note(self, kind: str, text: str, tone: str = "info") -> None:
        self.process_notes.append({"t_ms": self.now_ms(), "kind": kind, "text": text, "tone": tone})

    def snapshot(self, source: str, language: str, t_ms: int | None = None) -> None:
        if self.snapshots and self.snapshots[-1]["source"] == source and self.snapshots[-1]["language"] == language:
            return
        self.snapshots.append({"t_ms": self.now_ms() if t_ms is None else t_ms, "source": source, "language": language})
        if len(self.snapshots) > 400:                 # keep the first, thin the middle
            self.snapshots = self.snapshots[:1] + self.snapshots[2::2] + self.snapshots[-1:]

    @classmethod
    def from_dict(cls, d: dict) -> "Session":
        known = {f.name for f in fields(cls)}
        data = {k: v for k, v in d.items() if k in known}
        s = cls(**data)
        s.runs = [RunRecord(**r) if isinstance(r, dict) else r for r in s.runs]
        s.hints = [HintRecord(**h) if isinstance(h, dict) else h for h in s.hints]
        s.level_history = [tuple(x) for x in s.level_history]
        return s

    def __post_init__(self):
        if not self.level_history:
            self.level_value = LEVEL_PRIORS.get(self.declared_level, 0.5)
            self.level_history = [(self.started_at, self.level_value)]

    # ------------------------------------------------------------ derived
    @property
    def band(self) -> str:
        return band_for(self.level_value)

    @property
    def elapsed(self) -> float:
        return time.time() - self.started_at

    def last_run(self) -> RunRecord | None:
        return self.runs[-1] if self.runs else None

    def last_hint(self) -> HintRecord | None:
        return self.hints[-1] if self.hints else None

    def streak(self, predicate) -> int:
        """How many of the most recent runs in a row satisfy predicate."""
        n = 0
        for r in reversed(self.runs):
            if not predicate(r):
                break
            n += 1
        return n

    def current_signature(self) -> str:
        r = self.last_run()
        return r.signature if r else "no-run"

    # ------------------------------------------------------------ skill estimator
    def nudge_level(self, delta: float) -> bool:
        """Apply a signal to the skill estimate. Returns True if the band changed."""
        before = self.band
        self.level_value = max(0.05, min(0.95, self.level_value + delta))
        self.level_history.append((time.time(), round(self.level_value, 3)))
        return self.band != before

    def to_json(self) -> str:
        return json.dumps(asdict(self))


# ---------------------------------------------------------------- store

#: A round nobody has touched for this long leaves this process's memory. It is a day, so a student
#: can still come back to a round, or its report, the same evening.
KEEP_ROUND_S = 24 * 3600


class SessionStore:
    """In-memory store, mirrored to Redis when REDIS_URL is set (for review/analytics)."""

    def __init__(self):
        self._mem: dict[str, Session] = {}
        self._erased: set[str] = set()          # rounds a student erased: a late save must not bring one back
        self._redis = None
        if config.REDIS_URL:
            try:
                import redis.asyncio as redis
                self._redis = redis.from_url(config.REDIS_URL, decode_responses=True)
            except Exception:
                self._redis = None

    def drop_old(self, now: float | None = None) -> list[str]:
        """Forget rounds idle for KEEP_ROUND_S; returns their ids. They were kept until the process
        stopped, so a server that stays up held every round ever started."""
        limit = (time.time() if now is None else now) - KEEP_ROUND_S
        old = [i for i, s in self._mem.items() if max(s.started_at, s.last_activity) < limit]
        for i in old:
            del self._mem[i]
        return old

    async def erase(self, candidate_id: str) -> list[str]:
        """Every round this student started: their code, what they said and their results."""
        ids = {i for i, s in self._mem.items() if s.candidate_id == candidate_id}
        if self._redis is not None:
            async for key in self._redis.scan_iter("lcs:session:*"):
                raw = await self._redis.get(key)
                if raw and json.loads(raw).get("candidate_id") == candidate_id:
                    ids.add(key.rsplit(":", 1)[-1])
        self._erased |= ids
        for i in ids:
            self._mem.pop(i, None)
            if self._redis is not None:
                await self._redis.delete(f"lcs:session:{i}")
        return sorted(ids)

    async def save(self, s: Session) -> None:
        if s.id in self._erased:
            return
        self._mem[s.id] = s
        if self._redis is not None:
            try:
                await self._redis.set(f"lcs:session:{s.id}", s.to_json(), ex=7 * 24 * 3600)
            except Exception:
                pass

    async def get(self, session_id: str) -> Session | None:
        """The live session, rebuilt from Redis if this process restarted (EC-7.9, AC-7.2)."""
        if session_id in self._mem:
            return self._mem[session_id]
        data = await self.load_raw(session_id)
        if not data:
            return None
        s = Session.from_dict(data)
        self._mem[s.id] = s
        return s

    async def load_raw(self, session_id: str) -> dict | None:
        if session_id in self._mem:
            return json.loads(self._mem[session_id].to_json())
        if self._redis is not None:
            try:
                raw = await self._redis.get(f"lcs:session:{session_id}")
                return json.loads(raw) if raw else None
            except Exception:
                return None
        return None


store = SessionStore()
