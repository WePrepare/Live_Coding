"""FastAPI entrypoint: serves the frontend, health, and the M07 coding API at /v1/coding."""
from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from ai_core.signed_identity import install_from_env
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse

from . import config, deps
from .api import router
from .languages import LANGUAGES
from .llm import llm
from .problems import PROBLEMS
from .sandbox import can_execute, cleanup_orphans, pool, queue, runner_name

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("lcs")

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend" / "index.html"
MANIFEST = ROOT / "module.json"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # With IDENTITY_SECRET set (the shell's), only the shell's signed X-Identity names the student a
    # round is recorded for; X-Role and X-Candidate-Id no longer do (FINDINGS B2). A deployment sets
    # AI_REQUIRE_SIGNED_IDENTITY=1 so a missing secret stops the boot, here, loudly.
    install_from_env()
    if runner_name() == "docker":
        await cleanup_orphans()
        pool().start()                     # warm single-use containers before the first run
    yield
    if runner_name() == "docker":
        await pool().drain()


app = FastAPI(title="M07 live coding surface & auto-judge", lifespan=lifespan)
app.include_router(router)


@app.get("/")
async def index():
    return FileResponse(FRONTEND)


@app.get("/api/health")
async def health():
    """Liveness plus what this deployment can actually do (§10 failure modes are visible here)."""
    return {"ok": True, "llm": llm.enabled, "provider": llm.provider if llm.enabled else None,
            "sandbox": runner_name(), "helper_model": config.HELPER_MODEL, "judge_model": config.JUDGE_MODEL,
            "executes": {k: can_execute(k) for k in LANGUAGES},
            "judge_queue": {"waiting": queue().ahead(), "running": queue().running, "workers": config.JUDGE_WORKERS},
            "warm_containers": pool().ready.qsize() if runner_name() == "docker" else None,
            "problems": len(PROBLEMS)}


@app.get("/v1/deps")
async def dependencies(force: bool = False):
    """The one path every module serves: which upstreams answer, for the platform System page.
    All are optional (module.json), so a down one never fails a round; see deps.py."""
    return await deps.statuses(force=force)


@app.get("/api/module")
async def module():
    try:
        return JSONResponse(json.loads(MANIFEST.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return JSONResponse({"error": "module.json missing"}, status_code=500)
