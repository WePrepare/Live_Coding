"""Groq as a model provider: the hosted platform gives every module a Groq key, no OpenRouter or Anthropic one."""
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

import httpx

from app import config
from app.llm import LLM

BACKEND = Path(__file__).resolve().parents[1]


def settings(**env):
    """app.config as a fresh process reads it with only these model settings."""
    blank = dict.fromkeys(("OPENROUTER_API_KEY", "ANTHROPIC_API_KEY", "GROQ_API_KEY",
                           "LLM_PROVIDER", "HELPER_MODEL", "JUDGE_MODEL"), "")
    code = ("import json; from app import config; from app.llm import llm; print(json.dumps("
            "[config.LLM_PROVIDER, config.HELPER_MODEL, config.JUDGE_MODEL, llm.enabled]))")
    out = subprocess.run([sys.executable, "-c", code], cwd=BACKEND, env={**os.environ, **blank, **env},
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_a_groq_key_alone_turns_the_model_on():
    assert settings(GROQ_API_KEY="gsk-test") == ["groq", "openai/gpt-oss-20b", "openai/gpt-oss-120b", True]


def test_openrouter_and_anthropic_keys_still_come_first():
    assert settings(GROQ_API_KEY="g", OPENROUTER_API_KEY="o")[0] == "openrouter"
    assert settings(GROQ_API_KEY="g", ANTHROPIC_API_KEY="a")[0] == "anthropic"


def test_groq_call_leaves_room_for_reasoning_and_sends_no_openrouter_fields(monkeypatch):
    seen = {}

    def handler(request):
        seen.update(url=str(request.url), auth=request.headers["authorization"], body=json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": " Check line 3. "}}]})

    monkeypatch.setattr(config, "LLM_PROVIDER", "groq")
    monkeypatch.setattr(config, "GROQ_API_KEY", "gsk-test", raising=False)
    model = LLM()
    assert model.enabled
    model.client = httpx.AsyncClient(transport=httpx.MockTransport(handler), headers=model.client.headers)
    text = asyncio.run(model.text(model="openai/gpt-oss-20b", system="s", user="u", max_tokens=300))

    assert text == "Check line 3."
    assert seen["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert seen["auth"] == "Bearer gsk-test"
    assert seen["body"]["max_tokens"] == 2300 and seen["body"]["reasoning_effort"] == "low"
    assert "reasoning" not in seen["body"]
