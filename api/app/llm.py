"""Multi-provider LLM dispatch for sefaAI.

sefaAI is the AI layer that auto-wires the Sefa filter/logger into a user's EA
and writes run insights. It talks to whichever provider the user configured in
Settings, using the user's OWN API key (the key never reaches the browser and is
never logged).

Supported providers:
- deepseek  (OpenAI-compatible /chat/completions)
- openai    (ChatGPT, OpenAI-compatible /chat/completions)
- anthropic (Claude, /messages)
"""

from __future__ import annotations

import json
from typing import Dict, List, Optional

import httpx

PROVIDERS: Dict[str, Dict[str, object]] = {
    "deepseek": {
        "label": "DeepSeek",
        "base_url": "https://api.deepseek.com",
        "default_model": "deepseek-chat",
        "kind": "openai",
    },
    "openai": {
        "label": "OpenAI (ChatGPT)",
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
        "kind": "openai",
    },
    "anthropic": {
        "label": "Anthropic (Claude)",
        "base_url": "https://api.anthropic.com/v1",
        "default_model": "claude-3-5-sonnet-latest",
        "kind": "anthropic",
    },
}


class LlmError(Exception):
    """A request that failed cleanly enough to show the user."""


def provider_ids() -> List[str]:
    return list(PROVIDERS.keys())


def provider_label(provider_id: str) -> str:
    p = PROVIDERS.get(provider_id)
    return str(p["label"]) if p else provider_id


def default_model(provider_id: str) -> str:
    p = PROVIDERS.get(provider_id)
    return str(p["default_model"]) if p else ""


def mask_key(key: str) -> str:
    """Return a safe, non-reversible mask for display (never the full key)."""
    if not key:
        return ""
    if len(key) <= 8:
        return chr(8226) * len(key)
    return key[:6] + chr(8226) * 6 + key[-4:]


async def chat_json(
    system: str,
    user: str,
    provider: str,
    api_key: str,
    model: str = "",
    *,
    temperature: float = 0.0,
    max_tokens: int = 4096,
) -> Dict[str, object]:
    """Send one system+user turn, returning {"ok": True, "content", "finish_reason"}."""
    p = PROVIDERS.get(provider)
    if p is None:
        return {"ok": False, "reason": "Unknown AI provider: " + str(provider)}
    try:
        if p["kind"] == "anthropic":
            return await _anthropic_chat(system, user, p, api_key, model, temperature, max_tokens)
        return await _openai_chat(system, user, p, api_key, model, temperature, max_tokens)
    except LlmError as exc:
        return {"ok": False, "reason": str(exc)}


async def _openai_chat(
    system: str,
    user: str,
    p: Dict[str, object],
    api_key: str,
    model: str,
    temperature: float,
    max_tokens: int,
) -> Dict[str, object]:
    url = str(p["base_url"]).rstrip("/") + "/chat/completions"
    payload = {
        "model": model or p["default_model"],
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "response_format": {"type": "json_object"},
        "temperature": temperature,
        "stream": False,
        "max_tokens": max_tokens,
    }
    try:
        async with httpx.AsyncClient(timeout=180.0) as client:
            resp = await client.post(
                url,
                json=payload,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            )
    except Exception as exc:  # noqa: BLE001
        raise LlmError(f"sefaAI request failed: {exc}") from exc

    if resp.status_code != 200:
        raise LlmError(f"sefaAI API error {resp.status_code}: {resp.text[:300]}")

    try:
        data = resp.json()
        choice = data["choices"][0]
        return {
            "ok": True,
            "content": choice["message"]["content"],
            "finish_reason": choice.get("finish_reason"),
        }
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise LlmError("sefaAI returned an unexpected response shape.") from exc


async def _anthropic_chat(
    system: str,
    user: str,
    p: Dict[str, object],
    api_key: str,
    model: str,
    temperature: float,
    max_tokens: int,
) -> Dict[str, object]:
    url = str(p["base_url"]).rstrip("/") + "/messages"
    payload = {
        "model": model or p["default_model"],
        "system": system,
        "messages": [{"role": "user", "content": user}],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=180.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
    except Exception as exc:  # noqa: BLE001
        raise LlmError(f"sefaAI request failed: {exc}") from exc

    if resp.status_code != 200:
        raise LlmError(f"sefaAI API error {resp.status_code}: {resp.text[:300]}")

    try:
        data = resp.json()
        text = "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text")
        return {"ok": True, "content": text, "finish_reason": data.get("stop_reason")}
    except (KeyError, TypeError, json.JSONDecodeError) as exc:
        raise LlmError("sefaAI returned an unexpected response shape.") from exc
