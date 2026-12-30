"""One function to call a chat model. Ollama, OpenAI and Anthropic all accept this request format."""

import hashlib
import json
import os
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()

BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
BOT_MODEL = os.getenv("BOT_MODEL", "qwen2.5:3b")
JUDGE_MODEL = os.getenv("JUDGE_MODEL", "llama3.1:8b")
MAX_TOKENS = 1000  # stops an answer that never ends
CACHE = Path(".cache/llm")


def chat(model, messages, tools=None, temperature=0.7, seed=0, schema=None):
    """Returns {message, tokens_in, tokens_out, seconds}. The same request is only ever sent once."""
    body = {"model": model, "messages": messages, "temperature": temperature, "seed": seed, "max_tokens": MAX_TOKENS}
    if tools:
        body["tools"] = tools
    if schema:
        body["response_format"] = {"type": "json_schema", "json_schema": {"name": "answer", "schema": schema}}

    key = hashlib.sha256(json.dumps([BASE_URL, body], sort_keys=True).encode()).hexdigest()
    cached = CACHE / f"{key}.json"
    if cached.exists():
        return json.loads(cached.read_text(encoding="utf-8"))

    started = time.perf_counter()
    headers = {"Authorization": f"Bearer {os.getenv('LLM_API_KEY') or 'none'}"}
    response = httpx.post(f"{BASE_URL}/chat/completions", json=body, headers=headers, timeout=900)
    response.raise_for_status()
    data = response.json()
    result = {
        "message": data["choices"][0]["message"],
        "tokens_in": data["usage"]["prompt_tokens"],
        "tokens_out": data["usage"]["completion_tokens"],
        "seconds": round(time.perf_counter() - started, 2),
    }
    CACHE.mkdir(parents=True, exist_ok=True)
    cached.write_text(json.dumps(result), encoding="utf-8")
    return result
