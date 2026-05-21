"""Safe environment variable access for IMPERIA backend.

All functions return None or a default when variables are unset.
They never raise on missing keys -- providers must handle None values.
"""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)


def get_env(key: str, default: str | None = None) -> str | None:
    return os.getenv(key, default)


def get_env_optional(key: str) -> str | None:
    """Return env var or None. Logs a debug note if not set."""
    value = os.getenv(key)
    if not value:
        logger.debug("optional_env_unset key=%s -- provider will degrade gracefully", key)
    return value or None


def get_bool_env(key: str, default: bool = False) -> bool:
    raw = os.getenv(key, "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


def is_demo_mode() -> bool:
    return get_bool_env("IMPERIA_DEMO_MODE", default=False)


def get_llm_provider() -> str:
    return os.getenv("LLM_PROVIDER", "anthropic")


def get_llm_api_key() -> str | None:
    return (
        get_env_optional("LLM_API_KEY")
        or get_env_optional("ANTHROPIC_API_KEY")
        or get_env_optional("OPENAI_API_KEY")
    )


def get_fred_api_key() -> str | None:
    return get_env_optional("FRED_API_KEY")


def get_finnhub_api_key() -> str | None:
    return get_env_optional("FINNHUB_API_KEY")


def get_alpha_vantage_api_key() -> str | None:
    return get_env_optional("ALPHA_VANTAGE_API_KEY")


def get_sqlite_cache_path() -> str:
    return os.getenv(
        "TRADINGAGENTS_SQLITE_CACHE",
        ".tradingagents_data/backend_cache.sqlite3",
    )


def get_cors_origins() -> list[str]:
    raw = os.getenv("TRADINGAGENTS_CORS_ORIGINS", "http://localhost:3000")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]
