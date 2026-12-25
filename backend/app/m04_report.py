"""A submitted coding round, on the student's record in M04 (good_and_bads #17, 2026-11-22).

Until then /code ran and judged code and told no other module: a solved problem
reached neither the skill graph nor History. Now, once a round is submitted by
a signed-in student who has given practice consent, M07 does what every scoring
module does (M13's path):

1. registers the submitted source as an artifact (the evidence it cites),
2. resolves the problem's approach concepts through M04's own resolver
   ("hash map", "binary search" -> concept ids: no table of ours to drift),
3. writes one `code_submitted` observation per resolved concept.

M07's problems carry no calibrated item parameters, so M04 records these as
evidence and counts them toward "tested" but keeps them out of the ability
estimate (M04 EC-4.17) — the honest place for an uncalibrated problem.

Best effort, after the response: M04 down, no consent, or no student means the
round simply is not recorded, and the student's result is never touched.
"""

from __future__ import annotations

import logging
import os
import uuid
from typing import Any

import httpx
from ai_core.identity import Role, principal_from_headers

log = logging.getLogger("lcs.m04")

#: PORTS.txt: M04's API. `M07_M04_BASE_URL=off` turns the reporting off.
DEFAULT_BASE = "http://127.0.0.1:8104"
#: The first approach concept is the problem's own; the rest count less, as
#: M05's secondary concepts do.
PRIMARY_WEIGHT, SECONDARY_WEIGHT = 1.0, 0.5
NAMESPACE = uuid.UUID("7d1c2a5e-07c0-4d0e-9a3a-0c0de5ab0b07")


def base_url() -> str | None:
    raw = os.getenv("M07_M04_BASE_URL", DEFAULT_BASE).strip()
    if not raw or raw.lower() in {"off", "0", "false", "none"}:
        return None
    return raw.rstrip("/")


def student_of(headers: dict[str, str]) -> str | None:
    """The signed-in student a round belongs to: only a student, and only an id M04 could hold.

    Resolved by Platform_Core's identity. With `IDENTITY_SECRET` set (the shell's) that is the
    shell's signed `X-Identity`, and `X-Role` / `X-Candidate-Id` from a browser name nobody; a
    module calling with the service secret is still believed (FINDINGS B2).
    """
    principal = principal_from_headers(dict(headers))
    if principal is None or principal.role is not Role.student:
        return None
    try:
        return str(uuid.UUID((principal.candidate_id or "").strip()))
    except ValueError:
        return None


def round_ids(turn_id: str) -> tuple[str, str]:
    """M04 keys evidence by UUIDs; a round id is not one. Derived, so a retry
    of the same round is the same artifact and the same observation."""
    turn = uuid.uuid5(NAMESPACE, f"turn:{turn_id}")
    session = uuid.uuid5(NAMESPACE, f"session:{turn_id}")
    return str(session), str(turn)


def pass_share(report: dict[str, Any]) -> float:
    """The share of the graded tests that passed: visible, hidden and
    adversarial, the tiers the correctness score is made of."""
    tiers = report.get("tiers") or {}
    passed = sum(int((tiers.get(t) or {}).get("passed") or 0) for t in ("visible", "hidden", "adversarial"))
    total = sum(int((tiers.get(t) or {}).get("total") or 0) for t in ("visible", "hidden", "adversarial"))
    return round(passed / total, 4) if total else 0.0


def _service_headers() -> dict[str, str]:
    from ai_core import service  # the platform's shared secret, as every module sends it

    return service.headers()


async def report(
    *,
    candidate_id: str | None,
    turn_id: str,
    source: str,
    approach_concepts: list[str],
    final: dict[str, Any],
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Record one submitted round in M04. Returns what happened, for the log
    and the tests; never raises."""
    base = base_url()
    if base is None:
        return {"recorded": False, "why": "reporting is off"}
    if not candidate_id:
        return {"recorded": False, "why": "no signed-in student"}
    if not source.strip() or not approach_concepts:
        return {"recorded": False, "why": "nothing to record"}
    own = client is None
    client = client or httpx.AsyncClient(timeout=5.0)
    try:
        # The student is named, and the secret says a module is asking for them: where the shell's
        # signed identity is on, M04 believes the first only with the second, and the secret alone
        # opens nobody's record (2026-12-25: every round was refused at the consent read, and none
        # reached the student's record).
        student = {**_service_headers(), "X-Role": "student", "X-Candidate-Id": candidate_id}
        consent = await client.get(
            f"{base}/v1/candidates/{candidate_id}/consent", params={"purpose": "practice"}, headers=student
        )
        consent.raise_for_status()
        active = [c for c in consent.json() if c.get("active")]
        if not active:
            return {"recorded": False, "why": "no practice consent"}
        consent_id = active[0]["consent_id"]

        labels = [c.replace("_", " ") for c in approach_concepts]
        resolved = await client.post(f"{base}/v1/concepts/resolve", json={"labels": labels}, headers=student)
        resolved.raise_for_status()
        mapping = resolved.json().get("resolved") or {}
        concepts = list(dict.fromkeys(cid for label in labels if (cid := mapping.get(label))))
        if not concepts:
            return {"recorded": False, "why": f"no M04 concept for {labels}"}

        session_id, turn = round_ids(turn_id)
        artifact = await client.post(
            f"{base}/v1/candidates/{candidate_id}/artifacts",
            json={
                "candidate_id": candidate_id,
                "session_id": session_id,
                "turn_id": turn,
                "artifact_type": "code",
                "content": source,
            },
            headers=student,
        )
        artifact.raise_for_status()
        made = artifact.json()
        evidence = {
            "kind": "artifact",
            "session_id": session_id,
            "turn_id": turn,
            "artifact_id": made["artifact_id"],
            "checksum": made["checksum"],
        }
        outcome = pass_share(final)
        observations = [
            {
                "candidate_id": candidate_id,
                "concept_id": concept,
                "concept_weight": PRIMARY_WEIGHT if i == 0 else SECONDARY_WEIGHT,
                "session_id": session_id,
                "turn_id": turn,
                "evidence": [evidence],
                "kind": "code_submitted",
                "response_model": "none",
                "outcome": outcome,
                "consent_id": consent_id,
            }
            for i, concept in enumerate(concepts)
        ]
        written = await client.post(
            f"{base}/v1/candidates/{candidate_id}/observations",
            json={"observations": observations},
            headers=student,
        )
        written.raise_for_status()
        return {"recorded": True, "concepts": concepts, "outcome": outcome}
    except Exception as exc:  # noqa: BLE001 - M04 is not the student's result
        log.info("M07: round %s not recorded in M04: %s", turn_id, exc)
        return {"recorded": False, "why": f"M04: {exc}"}
    finally:
        if own:
            await client.aclose()
