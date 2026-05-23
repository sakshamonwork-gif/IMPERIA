"""Tests for infra/config.py -- Phase 7 has_*() helpers and new env var getters.

No API calls -- pure environment variable logic.
"""

from __future__ import annotations

import pytest


class TestHasHelpers:
    def test_has_fmp_returns_false_when_unset(self, monkeypatch):
        monkeypatch.delenv("FINANCIAL_MODELING_PREP_API_KEY", raising=False)
        monkeypatch.delenv("FMP_API_KEY", raising=False)

        from tradingagents.infra.config import has_fmp

        assert has_fmp() is False

    def test_has_fmp_returns_true_when_real_key_set(self, monkeypatch):
        monkeypatch.setenv("FINANCIAL_MODELING_PREP_API_KEY", "fmp_real_key_abc123")

        from tradingagents.infra.config import has_fmp

        assert has_fmp() is True

    def test_has_fmp_returns_false_for_placeholder(self, monkeypatch):
        monkeypatch.setenv("FINANCIAL_MODELING_PREP_API_KEY", "your_fmp_key_here")
        monkeypatch.delenv("FMP_API_KEY", raising=False)

        from tradingagents.infra.config import has_fmp

        assert has_fmp() is False

    def test_has_fmp_accepts_alias_key(self, monkeypatch):
        monkeypatch.delenv("FINANCIAL_MODELING_PREP_API_KEY", raising=False)
        monkeypatch.setenv("FMP_API_KEY", "fmp_real_key_abc123")

        from tradingagents.infra.config import has_fmp

        assert has_fmp() is True

    def test_has_twelve_data_returns_false_when_unset(self, monkeypatch):
        monkeypatch.delenv("TWELVE_DATA_API_KEY", raising=False)

        from tradingagents.infra.config import has_twelve_data

        assert has_twelve_data() is False

    def test_has_twelve_data_returns_true_when_set(self, monkeypatch):
        monkeypatch.setenv("TWELVE_DATA_API_KEY", "td_real_key_12345678")

        from tradingagents.infra.config import has_twelve_data

        assert has_twelve_data() is True

    def test_has_eodhd_returns_false_when_unset(self, monkeypatch):
        monkeypatch.delenv("EODHD_API_KEY", raising=False)

        from tradingagents.infra.config import has_eodhd

        assert has_eodhd() is False

    def test_has_deepseek_returns_false_when_unset(self, monkeypatch):
        monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
        monkeypatch.delenv("Deepseek_API_KEY", raising=False)

        from tradingagents.infra.config import has_deepseek

        assert has_deepseek() is False

    def test_has_deepseek_returns_true_when_key_set(self, monkeypatch):
        monkeypatch.setenv("DEEPSEEK_API_KEY", "dsk_real_key_12345678")

        from tradingagents.infra.config import has_deepseek

        assert has_deepseek() is True

    def test_has_deepseek_accepts_alias_key(self, monkeypatch):
        monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
        monkeypatch.setenv("Deepseek_API_KEY", "dsk_real_key_12345678")

        from tradingagents.infra.config import has_deepseek

        assert has_deepseek() is True

    def test_has_newsapi_returns_false_when_unset(self, monkeypatch):
        monkeypatch.delenv("NEWS_API_KEY", raising=False)
        monkeypatch.delenv("NEWSAPI_API_KEY", raising=False)

        from tradingagents.infra.config import has_newsapi

        assert has_newsapi() is False

    def test_has_newsdata_returns_false_when_unset(self, monkeypatch):
        monkeypatch.delenv("NEWSDATA_API_KEY", raising=False)

        from tradingagents.infra.config import has_newsdata

        assert has_newsdata() is False

    def test_has_thenewsapi_returns_false_when_unset(self, monkeypatch):
        monkeypatch.delenv("THENEWSAPI_API_TOKEN", raising=False)
        monkeypatch.delenv("THENEWSAPI_API_KEY", raising=False)

        from tradingagents.infra.config import has_thenewsapi

        assert has_thenewsapi() is False

    def test_has_thenewsapi_accepts_key_alias(self, monkeypatch):
        monkeypatch.delenv("THENEWSAPI_API_TOKEN", raising=False)
        monkeypatch.setenv("THENEWSAPI_API_KEY", "thenewsapi_real_key_12345678")

        from tradingagents.infra.config import has_thenewsapi

        assert has_thenewsapi() is True

    def test_has_tavily_returns_false_when_unset(self, monkeypatch):
        monkeypatch.delenv("TAVILY_API_KEY", raising=False)

        from tradingagents.infra.config import has_tavily

        assert has_tavily() is False

    def test_has_marketaux_returns_true_when_set(self, monkeypatch):
        monkeypatch.setenv("MARKETAUX_API_KEY", "marketaux_real_key_12345678")

        from tradingagents.infra.config import has_marketaux

        assert has_marketaux() is True

    def test_has_finnhub_returns_false_when_unset(self, monkeypatch):
        monkeypatch.delenv("FINNHUB_API_KEY", raising=False)

        from tradingagents.infra.config import has_finnhub

        assert has_finnhub() is False

    def test_has_fred_returns_false_when_unset(self, monkeypatch):
        monkeypatch.delenv("FRED_API_KEY", raising=False)

        from tradingagents.infra.config import has_fred

        assert has_fred() is False

    def test_has_fred_returns_true_when_set(self, monkeypatch):
        monkeypatch.setenv("FRED_API_KEY", "fred_real_key_12345678")

        from tradingagents.infra.config import has_fred

        assert has_fred() is True

    def test_has_anthropic_returns_false_when_unset(self, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

        from tradingagents.infra.config import has_anthropic

        assert has_anthropic() is False

    def test_has_openai_returns_false_when_unset(self, monkeypatch):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)

        from tradingagents.infra.config import has_openai

        assert has_openai() is False


class TestGetters:
    def test_get_deepseek_model_defaults(self, monkeypatch):
        monkeypatch.delenv("DEEPSEEK_MODEL", raising=False)

        from tradingagents.infra.config import get_deepseek_model

        assert get_deepseek_model() == "deepseek-v4-pro"

    def test_get_deepseek_fast_model_defaults(self, monkeypatch):
        monkeypatch.delenv("DEEPSEEK_FAST_MODEL", raising=False)

        from tradingagents.infra.config import get_deepseek_fast_model

        assert get_deepseek_fast_model() == "deepseek-v4-pro"

    def test_get_deepseek_model_ignores_env_override(self, monkeypatch):
        monkeypatch.setenv("DEEPSEEK_MODEL", "my-custom-model")

        from tradingagents.infra.config import get_deepseek_model

        assert get_deepseek_model() == "deepseek-v4-pro"

    def test_get_fmp_api_key_returns_none_when_unset(self, monkeypatch):
        monkeypatch.delenv("FINANCIAL_MODELING_PREP_API_KEY", raising=False)
        monkeypatch.delenv("FMP_API_KEY", raising=False)

        from tradingagents.infra.config import get_fmp_api_key

        assert get_fmp_api_key() is None

    def test_get_fmp_api_key_accepts_alias(self, monkeypatch):
        monkeypatch.delenv("FINANCIAL_MODELING_PREP_API_KEY", raising=False)
        monkeypatch.setenv("FMP_API_KEY", "alias_fmp_key_12345678")

        from tradingagents.infra.config import get_fmp_api_key

        assert get_fmp_api_key() == "alias_fmp_key_12345678"

    def test_get_newsapi_key_returns_none_when_unset(self, monkeypatch):
        monkeypatch.delenv("NEWS_API_KEY", raising=False)
        monkeypatch.delenv("NEWSAPI_API_KEY", raising=False)

        from tradingagents.infra.config import get_newsapi_key

        assert get_newsapi_key() is None

    def test_get_tavily_api_key_returns_none_when_unset(self, monkeypatch):
        monkeypatch.delenv("TAVILY_API_KEY", raising=False)

        from tradingagents.infra.config import get_tavily_api_key

        assert get_tavily_api_key() is None


class TestIsRealKey:
    """Tests for the _is_real_key sentinel detection."""

    def test_none_is_not_real(self):
        from tradingagents.infra.config import _is_real_key

        assert _is_real_key(None) is False

    def test_empty_string_is_not_real(self):
        from tradingagents.infra.config import _is_real_key

        assert _is_real_key("") is False

    def test_your_prefix_is_not_real(self):
        from tradingagents.infra.config import _is_real_key

        assert _is_real_key("your_key_here") is False

    def test_placeholder_prefix_is_not_real(self):
        from tradingagents.infra.config import _is_real_key

        assert _is_real_key("sk-placeholder-12345") is False

    def test_real_looking_key_is_real(self):
        from tradingagents.infra.config import _is_real_key

        assert _is_real_key("sk_real_key_abcdef12345") is True
