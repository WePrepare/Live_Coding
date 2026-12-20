"""`GET /v1/deps`: which upstream modules answer, for the platform System page.

Every upstream in module.json is optional and says what the student gets without it (`on_missing`), so
nothing here can fail a round: a probe that errors or times out is reported as "down", never raised.

This module does not use Platform Core's registry (its manifest keeps the older shape: "M4", no base_url),
so the response is built here in the same fields the other modules return. A module's address comes from
`<ID>_BASE_URL` (for example `M04_BASE_URL`), else from the platform's reserved port for it. M12 and M19
have no reserved address yet, so they read as "no base_url configured" until one is set.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

MANIFEST = Path(__file__).resolve().parents[2] / "module.json"
#: How long a probe result is trusted, and how long one may take. Same numbers as the other modules.
CACHE_SECONDS = 30
TIMEOUT_SECONDS = 1.5

#: The platform's reserved API ports (8100 + the module number), for the modules that have a backend.
PORTS = {"M04": 8104, "M05": 8105, "M06": 8106, "M13": 8113, "M18": 8118}

NAMES = {
    "M04": "Skill Graph & MNEMOS Memory",
    "M05": "Question Intelligence",
    "M06": "Mock Interview Engine",
    "M12": "Multimodal Analysis Suite",
    "M13": "Evaluation Engine",
    "M18": "Integrity",
    "M19": "Reports",
}

_cache: dict[str, tuple[float, bool, str]] = {}


def canonical(module: str) -> str:
    """`M4` and `M04` are the same module: this manifest writes the short form."""
    m = re.fullmatch(r"M0*(\d+)", module.strip().upper())
    return f"M{int(m.group(1)):02d}" if m else module.strip().upper()


def base_url(module_id: str) -> str:
    env = os.getenv(f"{module_id}_BASE_URL", "").strip()
    if env:
        return env.rstrip("/")
    port = PORTS.get(module_id)
    return f"http://127.0.0.1:{port}" if port else ""


async def _probe(url: str, client: httpx.AsyncClient) -> tuple[bool, str]:
    if not url:
        return False, "no base_url configured"
    try:
        r = await client.get(f"{url}/health")
    except (httpx.HTTPError, OSError) as exc:
        return False, f"unreachable ({type(exc).__name__})"
    if 200 <= r.status_code < 300:
        return True, f"healthy ({r.status_code})"
    return False, f"unhealthy ({r.status_code})"


async def statuses(*, force: bool = False, manifest: Path = MANIFEST) -> list[dict[str, Any]]:
    entries = json.loads(manifest.read_text(encoding="utf-8")).get("depends_on", [])
    now = time.monotonic()
    wanted = []
    for raw in entries:
        mid = canonical(raw["module"])
        cached = _cache.get(mid)
        wanted.append((mid, raw, None if force or not cached or now - cached[0] >= CACHE_SECONDS else cached))

    async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
        fresh = await asyncio.gather(
            *(_probe(base_url(mid), client) if cached is None else asyncio.sleep(0) for mid, _, cached in wanted)
        )

    out = []
    for (mid, raw, cached), result in zip(wanted, fresh):
        if cached is None:
            _cache[mid] = (time.monotonic(), result[0], result[1])
            available, detail = result
        else:
            _, available, detail = cached
        out.append(
            {
                "module_id": mid,
                "name": NAMES.get(mid, mid),
                "available": available,
                "required": bool(raw.get("required", False)),
                "reason": raw.get("what", ""),
                "on_missing": raw.get("on_missing", ""),
                "base_url": base_url(mid),
                "checked_at": datetime.now(timezone.utc).isoformat(),
                "detail": detail,
            }
        )
    return out
