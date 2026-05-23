"""Tests for tradingagents.utils.formatting -- centralized number formatting."""

from __future__ import annotations

import math

from tradingagents.utils.formatting import (
    clean_summary,
    direction_enum,
    direction_word,
    fmt_large_value,
    fmt_margin,
    fmt_number,
    fmt_pct,
    fmt_price,
    fmt_ratio,
    magnitude_enum,
)


class TestFmtPrice:
    def test_basic(self) -> None:
        assert fmt_price(215.709991) == "$215.71"

    def test_zero(self) -> None:
        assert fmt_price(0) == "$0.00"

    def test_negative(self) -> None:
        assert fmt_price(-5.5) == "$-5.50"

    def test_none(self) -> None:
        assert fmt_price(None) == "--"

    def test_nan(self) -> None:
        assert fmt_price(float("nan")) == "--"

    def test_large(self) -> None:
        assert fmt_price(1234.56) == "$1,234.56"

    def test_int(self) -> None:
        assert fmt_price(100) == "$100.00"


class TestFmtPct:
    def test_positive_signed(self) -> None:
        assert fmt_pct(1.73) == "+1.73%"

    def test_negative_signed(self) -> None:
        assert fmt_pct(-1.731123945657316) == "-1.73%"

    def test_unsigned(self) -> None:
        assert fmt_pct(1.73, signed=False) == "1.73%"

    def test_zero(self) -> None:
        assert fmt_pct(0) == "+0.00%"

    def test_none(self) -> None:
        assert fmt_pct(None) == "--"

    def test_nan(self) -> None:
        assert fmt_pct(float("nan")) == "--"


class TestFmtLargeValue:
    def test_trillion(self) -> None:
        assert fmt_large_value(5224954068992) == "$5.22T"

    def test_billion(self) -> None:
        assert fmt_large_value(1_230_000_000) == "$1.23B"

    def test_million(self) -> None:
        assert fmt_large_value(45_600_000) == "$45.60M"

    def test_thousand(self) -> None:
        assert fmt_large_value(1234) == "$1.23K"

    def test_small(self) -> None:
        assert fmt_large_value(99) == "$99.00"

    def test_none(self) -> None:
        assert fmt_large_value(None) == "--"

    def test_negative(self) -> None:
        assert fmt_large_value(-1e9) == "-$1.00B"

    def test_zero(self) -> None:
        assert fmt_large_value(0) == "$0.00"


class TestFmtMargin:
    def test_decimal_ratio(self) -> None:
        assert fmt_margin(0.62966) == "63.0%"

    def test_already_percentage(self) -> None:
        assert fmt_margin(62.966) == "63.0%"

    def test_negative_decimal(self) -> None:
        assert fmt_margin(-0.05) == "-5.0%"

    def test_none(self) -> None:
        assert fmt_margin(None) == "--"


class TestFmtRatio:
    def test_basic(self) -> None:
        assert fmt_ratio(33.08589) == "33.1x"

    def test_custom_suffix(self) -> None:
        assert fmt_ratio(1.5, suffix="") == "1.5"

    def test_none(self) -> None:
        assert fmt_ratio(None) == "--"


class TestFmtNumber:
    def test_basic(self) -> None:
        assert fmt_number(1234567.89) == "1,234,567.89"

    def test_none(self) -> None:
        assert fmt_number(None) == "--"


class TestDirectionWord:
    def test_up(self) -> None:
        assert direction_word(1.5) == "up"

    def test_down(self) -> None:
        assert direction_word(-2.3) == "down"

    def test_flat(self) -> None:
        assert direction_word(0.005) == "flat"

    def test_none(self) -> None:
        assert direction_word(None) == "flat"


class TestDirectionEnum:
    def test_bullish(self) -> None:
        assert direction_enum(1.5) == "bullish"

    def test_bearish(self) -> None:
        assert direction_enum(-0.5) == "bearish"

    def test_neutral(self) -> None:
        assert direction_enum(0.0) == "neutral"


class TestMagnitudeEnum:
    def test_large(self) -> None:
        assert magnitude_enum(5.0) == "large"

    def test_moderate(self) -> None:
        assert magnitude_enum(1.5) == "moderate"

    def test_small(self) -> None:
        assert magnitude_enum(0.5) == "small"

    def test_none(self) -> None:
        assert magnitude_enum(None) == "small"


class TestCleanSummary:
    def test_basic(self) -> None:
        assert clean_summary("Hello World") == "Hello World"

    def test_truncate(self) -> None:
        result = clean_summary("A" * 200, max_len=50)
        assert len(result) == 50
        assert result.endswith("...")

    def test_empty(self) -> None:
        assert clean_summary("") == ""

    def test_none(self) -> None:
        assert clean_summary(None) == ""
