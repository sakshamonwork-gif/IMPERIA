"""Tests for the IMPERIA ticker resolver service."""

from __future__ import annotations

import pytest

from tradingagents.services.ticker_resolver_service import resolve_ticker, TickerResolution


class TestExactTickerResolution:
    def test_aapl_resolves_to_aapl(self):
        result = resolve_ticker("AAPL")
        assert result.resolved_ticker == "AAPL"
        assert result.method == "exact_ticker"
        assert result.confidence == 1.0
        assert result.company_name == "Apple Inc."

    def test_msft_resolves_to_msft(self):
        result = resolve_ticker("MSFT")
        assert result.resolved_ticker == "MSFT"
        assert result.confidence == 1.0

    def test_nvda_resolves_to_nvda(self):
        result = resolve_ticker("NVDA")
        assert result.resolved_ticker == "NVDA"
        assert result.confidence == 1.0

    def test_amd_resolves_to_amd(self):
        result = resolve_ticker("AMD")
        assert result.resolved_ticker == "AMD"
        assert result.confidence == 1.0

    def test_meta_resolves_to_meta(self):
        result = resolve_ticker("META")
        assert result.resolved_ticker == "META"

    def test_lowercase_ticker_resolves(self):
        result = resolve_ticker("aapl")
        assert result.resolved_ticker == "AAPL"

    def test_spy_etf_resolves(self):
        result = resolve_ticker("SPY")
        assert result.resolved_ticker == "SPY"


class TestCompanyNameResolution:
    def test_apple_resolves_to_aapl(self):
        result = resolve_ticker("Apple")
        assert result.resolved_ticker == "AAPL"

    def test_apple_inc_dot_resolves_to_aapl(self):
        result = resolve_ticker("Apple inc.")
        assert result.resolved_ticker == "AAPL"

    def test_microsoft_resolves_to_msft(self):
        result = resolve_ticker("Microsoft")
        assert result.resolved_ticker == "MSFT"

    def test_microsoft_corporation_resolves(self):
        result = resolve_ticker("Microsoft Corporation")
        assert result.resolved_ticker == "MSFT"

    def test_nvidia_resolves_to_nvda(self):
        result = resolve_ticker("NVIDIA")
        assert result.resolved_ticker == "NVDA"

    def test_nvidia_corporation_resolves(self):
        result = resolve_ticker("NVIDIA Corporation")
        assert result.resolved_ticker == "NVDA"

    def test_advanced_micro_devices_resolves_to_amd(self):
        result = resolve_ticker("Advanced Micro Devices")
        assert result.resolved_ticker == "AMD"

    def test_meta_platforms_resolves(self):
        result = resolve_ticker("Meta Platforms")
        assert result.resolved_ticker == "META"

    def test_amazon_resolves(self):
        result = resolve_ticker("Amazon")
        assert result.resolved_ticker == "AMZN"

    def test_google_resolves_to_googl(self):
        result = resolve_ticker("Google")
        assert result.resolved_ticker == "GOOGL"

    def test_tesla_resolves(self):
        result = resolve_ticker("Tesla")
        assert result.resolved_ticker == "TSLA"

    def test_case_insensitive(self):
        result = resolve_ticker("apple")
        assert result.resolved_ticker == "AAPL"

    def test_mixed_case(self):
        result = resolve_ticker("APPLE INC")
        assert result.resolved_ticker == "AAPL"


class TestSuffixStripping:
    def test_aapl_stock_resolves(self):
        result = resolve_ticker("AAPL stock")
        assert result.resolved_ticker == "AAPL"

    def test_nvda_stock_resolves(self):
        result = resolve_ticker("NVIDIA stock")
        assert result.resolved_ticker == "NVDA"

    def test_microsoft_ticker_resolves(self):
        result = resolve_ticker("Microsoft ticker")
        assert result.resolved_ticker == "MSFT"

    def test_aapl_shares_resolves(self):
        result = resolve_ticker("AAPL shares")
        assert result.resolved_ticker == "AAPL"

    def test_aapl_price_resolves(self):
        result = resolve_ticker("AAPL price")
        assert result.resolved_ticker == "AAPL"


class TestResolutionResult:
    def test_result_has_company_name(self):
        result = resolve_ticker("AAPL")
        assert result.company_name is not None
        assert len(result.company_name) > 0

    def test_result_preserves_query_text(self):
        result = resolve_ticker("Apple inc.")
        assert result.query_text == "Apple inc."

    def test_result_has_method(self):
        result = resolve_ticker("AAPL")
        assert result.method in {"exact_ticker", "company_name", "prefix", "unknown"}


class TestLowConfidenceAndUnknown:
    def test_unknown_input_returns_low_confidence(self):
        result = resolve_ticker("XYZ123")
        assert result.confidence < 0.5

    def test_completely_unknown_returns_none_ticker(self):
        result = resolve_ticker("XYZ_UNKNOWN_COMPANY_99")
        assert result.resolved_ticker is None

    def test_empty_string_fails_gracefully(self):
        result = resolve_ticker("")
        assert result.resolved_ticker is None
        assert result.confidence == 0.0
        assert result.method == "unknown"

    def test_whitespace_only_fails_gracefully(self):
        result = resolve_ticker("   ")
        assert result.resolved_ticker is None
