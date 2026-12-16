"""Async LLM client supporting OpenAI-compatible and Gemini endpoints."""

from __future__ import annotations

import json
import re
from typing import Any
import httpx

from app.config import settings
from app.errors import ServiceNotConfiguredError, UpstreamServiceError


def _strip_json_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


async def chat_json(system_prompt: str, user_prompt: str, temperature: float = 0.2) -> dict[str, Any]:
    """Send a chat completion request and parse a JSON object response."""
    if not settings.llm_api_key:
        raise ServiceNotConfiguredError(
            "LLM provider is not configured. Set LLM_API_KEY (or OPENAI_API_KEY / GROQ_API_KEY / GEMINI_API_KEY)."
        )

    url = f"{settings.resolved_llm_base_url()}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.llm_api_key}",
        "Content-Type": "application/json",
    }
    payload: dict[str, Any] = {
        "model": settings.resolved_llm_model(),
        "temperature": temperature,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    try:
        async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
            resp = await client.post(url, headers=headers, json=payload)
    except httpx.TimeoutException as exc:
        raise UpstreamServiceError(f"LLM request timed out: {exc}", status_code=504) from exc
    except httpx.HTTPError as exc:
        raise UpstreamServiceError(f"LLM connection failed: {exc}") from exc

    if resp.status_code >= 400:
        detail = resp.text[:400]
        raise UpstreamServiceError(f"LLM provider returned HTTP {resp.status_code}: {detail}")

    try:
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        parsed = json.loads(_strip_json_fences(content))
        if not isinstance(parsed, dict):
            raise ValueError("LLM response JSON is not an object")
        return parsed
    except (KeyError, IndexError, ValueError, TypeError) as exc:
        raise UpstreamServiceError(f"Failed to parse structured JSON from LLM: {exc}") from exc
