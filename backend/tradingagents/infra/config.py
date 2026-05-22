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


def get_fmp_api_key() -> str | None:
    return get_env_optional("FINANCIAL_MODELING_PREP_API_KEY") or get_env_optional("FMP_API_KEY")


def get_twelve_data_api_key() -> str | None:
    return get_env_optional("TWELVE_DATA_API_KEY")


def get_eodhd_api_key() -> str | None:
    return get_env_optional("EODHD_API_KEY")


def get_newsapi_key() -> str | None:
    # Accept both NEWS_API_KEY and NEWSAPI_API_KEY spellings
    return get_env_optional("NEWS_API_KEY") or get_env_optional("NEWSAPI_API_KEY")


def get_newsdata_key() -> str | None:
    return get_env_optional("NEWSDATA_API_KEY")


def get_thenewsapi_token() -> str | None:
    return get_env_optional("THENEWSAPI_API_TOKEN") or get_env_optional("THENEWSAPI_API_KEY")


def get_marketaux_api_key() -> str | None:
    return get_env_optional("MARKETAUX_API_KEY")


def get_tavily_api_key() -> str | None:
    return get_env_optional("TAVILY_API_KEY")


def get_deepseek_api_key() -> str | None:
    return (
        get_env_optional("DEEPSEEK_API_KEY")
        or get_env_optional("Deepseek_API_KEY")
    )


def get_deepseek_model() -> str:
    return os.getenv("DEEPSEEK_MODEL", "deepseek-v4-pro")


def get_deepseek_fast_model() -> str:
    return os.getenv("DEEPSEEK_FAST_MODEL", "deepseek-v4-pro")


# ── has_*() helpers -- return True if a key is non-empty and not a placeholder ──

def _is_real_key(value: str | None) -> bool:
    if not value:
        return False
    v = value.strip()
    return bool(v) and not v.startswith("your_") and not v.startswith("sk-placeholder")


def has_fmp() -> bool:
    return _is_real_key(get_fmp_api_key())


def has_twelve_data() -> bool:
    return _is_real_key(get_twelve_data_api_key())


def has_eodhd() -> bool:
    return _is_real_key(get_eodhd_api_key())


def has_deepseek() -> bool:
    return _is_real_key(get_deepseek_api_key())


def has_newsapi() -> bool:
    return _is_real_key(get_newsapi_key())


def has_newsdata() -> bool:
    return _is_real_key(get_newsdata_key())


def has_thenewsapi() -> bool:
    return _is_real_key(get_thenewsapi_token())


def has_tavily() -> bool:
    return _is_real_key(get_tavily_api_key())


def has_marketaux() -> bool:
    return _is_real_key(get_marketaux_api_key())


def has_finnhub() -> bool:
    return _is_real_key(get_finnhub_api_key())


def has_fred() -> bool:
    return _is_real_key(get_fred_api_key())


def has_alpha_vantage() -> bool:
    return _is_real_key(get_alpha_vantage_api_key())


def has_anthropic() -> bool:
    return _is_real_key(get_env_optional("ANTHROPIC_API_KEY"))


def has_openai() -> bool:
    return _is_real_key(get_env_optional("OPENAI_API_KEY"))


def get_sqlite_cache_path() -> str:
    return os.getenv(
        "TRADINGAGENTS_SQLITE_CACHE",
        ".tradingagents_data/backend_cache.sqlite3",
    )


def get_cors_origins() -> list[str]:
    raw = os.getenv("TRADINGAGENTS_CORS_ORIGINS", "http://localhost:3000")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]
