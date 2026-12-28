"""Central configuration, read from environment variables (see .env.example)."""
import os
from pathlib import Path


def _load_dotenv() -> None:
    """Read the repo's .env for local dev (docker compose passes it in itself). Real env vars win."""
    path = Path(__file__).resolve().parents[2] / ".env"
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and key and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))


_load_dotenv()


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, "").strip() or default   # an empty value means "use the default"


ANTHROPIC_API_KEY = _env("ANTHROPIC_API_KEY")
OPENROUTER_API_KEY = _env("OPENROUTER_API_KEY")
OPENROUTER_URL = _env("OPENROUTER_URL", "https://openrouter.ai/api/v1/chat/completions")
OPENROUTER_REASONING = _env("OPENROUTER_REASONING", "0") == "1"
GROQ_API_KEY = _env("GROQ_API_KEY")
GROQ_URL = _env("GROQ_URL", "https://api.groq.com/openai/v1/chat/completions")

# "openrouter" | "anthropic" | "groq" | "" (offline). Defaults to whichever key is set, in that order.
LLM_PROVIDER = _env("LLM_PROVIDER") or ("openrouter" if OPENROUTER_API_KEY else "anthropic" if ANTHROPIC_API_KEY
                                       else "groq" if GROQ_API_KEY else "")

if LLM_PROVIDER == "openrouter":
    HELPER_MODEL = _env("HELPER_MODEL", "nvidia/nemotron-3.5-lightning:free")
    JUDGE_MODEL = _env("JUDGE_MODEL", "nvidia/nemotron-3.5-lightning:free")
elif LLM_PROVIDER == "groq":
    HELPER_MODEL = _env("HELPER_MODEL", "openai/gpt-oss-20b")
    JUDGE_MODEL = _env("JUDGE_MODEL", "openai/gpt-oss-120b")
else:
    HELPER_MODEL = _env("HELPER_MODEL", "claude-haiku-4-5-20251001")   # fast, cheap: live hints
    JUDGE_MODEL = _env("JUDGE_MODEL", "claude-sonnet-5-5")              # stronger: final review

REDIS_URL = _env("REDIS_URL")                 # empty -> in-memory store only

# "auto" | "docker" | "judge0" | "local". auto = docker when the sandbox image exists, else no code is run.
# "local" is not a sandbox: set it only on a machine where you are the only user.
SANDBOX = _env("SANDBOX", "auto")
SANDBOX_IMAGE = _env("SANDBOX_IMAGE", "lcs-sandbox:1")
SANDBOX_DOCKER_RUNTIME = _env("SANDBOX_DOCKER_RUNTIME")      # e.g. "runsc" for gVisor
JUDGE0_URL = _env("JUDGE0_URL", "http://localhost:2358")
JUDGE0_TOKEN = _env("JUDGE0_TOKEN")

# §6.2 limits
SANDBOX_MEMORY_MB = int(_env("SANDBOX_MEMORY_MB", "256"))
SANDBOX_PIDS = int(_env("SANDBOX_PIDS", "64"))
WALL_MS = int(_env("SANDBOX_WALL_MS", "8000"))               # EC-7.1: wall-clock kill at 8 s
SCALING_CAP_MS = int(_env("SCALING_CAP_MS", "15000"))        # §6.6: empirical scaling capped at 15 s
SCALING_CALL_MS = 2000
JUDGE_WORKERS = int(_env("JUDGE_WORKERS", "8"))              # §11: 8 judge workers
COMPILE_WORKERS = int(_env("SANDBOX_COMPILE_WORKERS", "1"))  # javac / g++ at once; raise it on a host with spare CPU
SANDBOX_POOL = int(_env("SANDBOX_POOL", "8"))                # warm single-use containers (docker runner)
SANDBOX_POOL_TTL_S = 1800
SANDBOX_STARTUP_S = float(_env("SANDBOX_STARTUP_S", "20"))  # container start-up, separate from WALL_MS
COMPILE_S = float(_env("SANDBOX_COMPILE_S", "15"))           # javac / g++ limit, separate from WALL_MS
SANDBOX_POOL_WAIT_S = 30.0                                   # a starved run waits for a warm container

IDLE_CHECK_SECONDS = 5
