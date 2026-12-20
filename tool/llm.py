"""LLM client for the autonomous agent.

Backends:
    opencode           - no API: the host agent reasons (default, zero-key)
    openai_compatible  - any OpenAI-style /chat/completions endpoint
                         (OpenAI, Groq, Ollama, LM Studio, vLLM)
    anthropic          - Anthropic Messages API
"""
import json

import requests


def _post_json(url, headers, payload):
    r = requests.post(url, headers=headers, json=payload, timeout=120)
    if r.status_code >= 400:
        raise RuntimeError(f"LLM error {r.status_code}: {r.text[:400]}")
    return r.json()


def _openai_compatible(cfg, messages, max_tokens=1024):
    base = (cfg.get("base_url") or "").rstrip("/")
    url = base if base.endswith("/chat/completions") else f"{base}/chat/completions"
    headers = {"Content-Type": "application/json"}
    api_key = cfg.get("api_key") or ""
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": cfg.get("model", "gpt-4o-mini"),
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": 0.7,
    }
    data = _post_json(url, headers, payload)
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError):
        raise RuntimeError(f"unexpected response: {json.dumps(data)[:400]}")


def _anthropic(cfg, messages, max_tokens=1024):
    base = (cfg.get("base_url") or "https://api.anthropic.com").rstrip("/")
    url = base if base.endswith("/v1/messages") else f"{base}/v1/messages"
    headers = {
        "x-api-key": cfg.get("api_key") or "",
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json",
    }
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    conv = [m for m in messages if m["role"] in ("user", "assistant")]
    payload = {
        "model": cfg.get("model", "claude-3-5-sonnet-latest"),
        "max_tokens": max_tokens,
        "messages": conv,
    }
    if system:
        payload["system"] = system
    data = _post_json(url, headers, payload)
    try:
        return "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text")
    except (KeyError, IndexError):
        raise RuntimeError(f"unexpected response: {json.dumps(data)[:400]}")


def complete(cfg, messages, max_tokens=1024):
    """Return a reply string from the configured LLM."""
    provider = (cfg.get("provider") or "opencode").lower()
    if provider == "opencode":
        raise RuntimeError(
            "provider 'opencode' is host-driven; run this in an agent host or set "
            "llm.provider to 'openai_compatible' or 'anthropic'."
        )
    if provider in ("openai", "openai_compatible", "openai-compatible", "groq", "ollama"):
        return _openai_compatible(cfg, messages, max_tokens)
    if provider in ("anthropic", "claude"):
        return _anthropic(cfg, messages, max_tokens)
    raise RuntimeError(f"unknown llm.provider: {provider!r}")
