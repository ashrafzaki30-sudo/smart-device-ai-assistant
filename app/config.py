"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    return int(raw) if raw else default


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    return float(raw) if raw else default


@dataclass
class Settings:
    """Runtime settings for Smart Device AI Assistant."""

    app_name: str = os.getenv("APP_NAME", "").strip() or "Smart Device Maintenance & Video Translator"
    app_version: str = os.getenv("APP_VERSION", "").strip() or "2.0.0"
    public_base_url: str = os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/")

    # Optional Bearer token protecting /mcp and /api/* endpoints.
    # If empty, auth is disabled (only recommended for local dev).
    api_auth_token: str = os.getenv("API_AUTH_TOKEN", "").strip()

    # LLM configuration (OpenAI-compatible or Gemini)
    llm_provider: str = os.getenv("LLM_PROVIDER", "").strip().lower() or "openai_compatible"
    llm_api_key: str = (
        os.getenv("LLM_API_KEY")
        or os.getenv("OPENAI_API_KEY")
        or os.getenv("GROQ_API_KEY")
        or os.getenv("GEMINI_API_KEY")
        or ""
    ).strip()
    llm_base_url: str = os.getenv("LLM_BASE_URL", "").strip().rstrip("/")
    llm_model: str = os.getenv("LLM_MODEL", "").strip()

    # Speech-to-Text (Whisper-compatible) configuration
    stt_api_key: str = (
        os.getenv("STT_API_KEY")
        or os.getenv("GROQ_API_KEY")
        or os.getenv("OPENAI_API_KEY")
        or ""
    ).strip()
    stt_base_url: str = os.getenv("STT_BASE_URL", "").strip().rstrip("/")
    stt_model: str = os.getenv("STT_MODEL", "").strip()

    max_media_mb: int = _env_int("MAX_MEDIA_MB", 25)
    request_timeout_seconds: float = _env_float("REQUEST_TIMEOUT_SECONDS", 60.0)
    max_jobs_retained: int = _env_int("MAX_JOBS_RETAINED", 100)

    def resolved_llm_base_url(self) -> str:
        if self.llm_base_url:
            return self.llm_base_url
        if self.llm_provider == "gemini":
            return "https://generativelanguage.googleapis.com/v1beta/openai"
        if os.getenv("GROQ_API_KEY") and not os.getenv("OPENAI_API_KEY"):
            return "https://api.groq.com/openai/v1"
        return "https://api.openai.com/v1"

    def resolved_llm_model(self) -> str:
        if self.llm_model:
            return self.llm_model
        if self.llm_provider == "gemini":
            return "gemini-2.5-flash"
        if os.getenv("GROQ_API_KEY") and not os.getenv("OPENAI_API_KEY"):
            return "llama-3.3-70b-versatile"
        return "gpt-4o-mini"

    def resolved_stt_base_url(self) -> str:
        if self.stt_base_url:
            return self.stt_base_url
        if os.getenv("GROQ_API_KEY") and not os.getenv("OPENAI_API_KEY"):
            return "https://api.groq.com/openai/v1"
        return "https://api.openai.com/v1"

    def resolved_stt_model(self) -> str:
        if self.stt_model:
            return self.stt_model
        if "groq.com" in self.resolved_stt_base_url():
            return "whisper-large-v3-turbo"
        return "whisper-1"


settings = Settings()
