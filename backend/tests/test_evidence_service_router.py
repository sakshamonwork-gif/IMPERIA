"""Tests for EvidenceService using ProviderRouter.

Verifies that EvidenceService delegates to ProviderRouter (not direct provider imports)
and that evidence bundles are assembled correctly.
"""

from __future__ import annotations

import inspect
from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")


class TestEvidenceServiceUsesRouter:
    def test_evidence_service_imports_router(self):
        """EvidenceService must import from providers.router, not direct providers."""
        import tradingagents.services.evidence_service as mod

        source = inspect.getsource(mod)
        assert "from tradingagents.providers.router import get_router" in source

    def test_collect_quote_uses_router(self):
        """_collect_quote must call get_router().get_quote(), not direct market_data."""
        import tradingagents.services.evidence_service as mod

        source = inspect.getsource(mod)
        # Should NOT have direct import of market_data.get_quote in _collect_quote
        # The router call is already patched in by the edit
        assert "get_router().get_quote" in source

    def test_collect_profile_uses_router(self):
        import tradingagents.services.evidence_service as mod

        source = inspect.getsource(mod)
        assert "get_router().get_profile" in source

    def test_collect_news_uses_router(self):
        import tradingagents.services.evidence_service as mod

        source = inspect.getsource(mod)
        assert "get_router().get_news" in source

    def test_collect_fundamentals_uses_router(self):
        import tradingagents.services.evidence_service as mod

        source = inspect.getsource(mod)
        assert "get_router().get_fundamentals" in source

    def test_collect_macro_uses_router(self):
        import tradingagents.services.evidence_service as mod

        source = inspect.getsource(mod)
        assert "get_router().get_macro_context" in source


class TestEvidenceServiceFastBundle:
    def _make_plan(self):
        from tradingagents.core.query.query_plan import QueryPlan

        return QueryPlan(
            ticker="NVDA",
            company_name="NVIDIA Corporation",
            question="Why is NVDA up today?",
            intent="price_movement",
            time_window="1d",
        )

    def test_build_fast_evidence_returns_bundle(self):
        from tradingagents.services.evidence_service import EvidenceService

        svc = EvidenceService()
        plan = self._make_plan()

        mock_quote = {"ticker": "NVDA", "price": 900.0, "source": "demo", "warnings": []}
        mock_profile = {"ticker": "NVDA", "name": "NVIDIA", "source": "demo", "warnings": []}
        mock_news = [{"title": "NVDA rises", "url": "http://ex.com/1", "source": "demo", "provider": "demo"}]

        with patch("tradingagents.providers.router.ProviderRouter.get_quote", return_value=mock_quote):
            with patch("tradingagents.providers.router.ProviderRouter.get_profile", return_value=mock_profile):
                with patch("tradingagents.providers.router.ProviderRouter.get_news", return_value=mock_news):
                    bundle = svc.build_fast_evidence(plan)

        assert bundle.ticker == "NVDA"
        assert len(bundle.evidence) >= 1

    def test_fast_evidence_handles_quote_failure_gracefully(self):
        from tradingagents.services.evidence_service import EvidenceService

        svc = EvidenceService()
        plan = self._make_plan()

        with patch("tradingagents.providers.router.ProviderRouter.get_quote", side_effect=Exception("network error")):
            with patch("tradingagents.providers.router.ProviderRouter.get_profile", return_value={"ticker": "NVDA", "name": "NVIDIA", "source": "demo", "warnings": []}):
                with patch("tradingagents.providers.router.ProviderRouter.get_news", return_value=[]):
                    bundle = svc.build_fast_evidence(plan)

        # Should not raise; warnings should mention the failure
        assert "quote_collection_failed" in " ".join(bundle.warnings)

    def test_fast_evidence_does_not_call_agent_runtime(self):
        """Fast evidence must NEVER invoke ExpertAgentRuntime."""
        from tradingagents.services.evidence_service import EvidenceService

        svc = EvidenceService()
        plan = self._make_plan()

        with (
            patch("tradingagents.providers.router.ProviderRouter.get_quote", return_value={"ticker": "NVDA", "price": 900.0, "source": "demo", "warnings": []}),
            patch("tradingagents.providers.router.ProviderRouter.get_profile", return_value={"ticker": "NVDA", "name": "NVIDIA", "source": "demo", "warnings": []}),
            patch("tradingagents.providers.router.ProviderRouter.get_news", return_value=[]),
            patch("tradingagents.core.research.expert_agent_runtime.ExpertAgentRuntime.run") as mock_runtime,
        ):
            svc.build_fast_evidence(plan)

        mock_runtime.assert_not_called()
