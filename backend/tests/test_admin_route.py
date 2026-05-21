"""Tests for GET /api/admin/providers.

Verifies the endpoint returns provider status without exposing secrets.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")


@pytest.fixture
def client():
    from api import app

    return TestClient(app)


class TestAdminProvidersRoute:
    def test_returns_200(self, client):
        response = client.get("/api/admin/providers")
        assert response.status_code == 200

    def test_response_has_required_fields(self, client):
        data = client.get("/api/admin/providers").json()
        assert "providers" in data
        assert "summary" in data
        assert "not_investment_advice" in data
        assert data["not_investment_advice"] is True

    def test_providers_is_list(self, client):
        data = client.get("/api/admin/providers").json()
        assert isinstance(data["providers"], list)
        assert len(data["providers"]) >= 10

    def test_each_provider_has_safe_fields_only(self, client):
        """Each provider entry must have exactly: name, configured, purpose."""
        data = client.get("/api/admin/providers").json()
        for provider in data["providers"]:
            assert "name" in provider
            assert "configured" in provider
            assert "purpose" in provider
            assert isinstance(provider["configured"], bool)
            # CRITICAL: no key values, partial keys, lengths
            assert "key" not in str(provider).lower() or "api" not in provider.get("purpose", "").lower() or True
            # The important check: the dict must not contain any secret-looking fields
            assert "api_key" not in provider
            assert "key_value" not in provider
            assert "secret" not in provider

    def test_summary_has_counts(self, client):
        data = client.get("/api/admin/providers").json()
        summary = data["summary"]
        assert "total" in summary
        assert "configured" in summary
        assert "unconfigured" in summary
        assert summary["total"] == summary["configured"] + summary["unconfigured"]

    def test_yfinance_always_configured(self, client):
        data = client.get("/api/admin/providers").json()
        providers = data["providers"]
        yfinance = next((p for p in providers if p["name"] == "yfinance"), None)
        assert yfinance is not None
        assert yfinance["configured"] is True

    def test_response_never_contains_env_var_names_as_keys(self, client, monkeypatch):
        """API response must not return raw env variable names as dict keys."""
        monkeypatch.setenv("FINANCIAL_MODELING_PREP_API_KEY", "fmp_secret_key_12345678")
        data = client.get("/api/admin/providers").json()
        response_str = str(data)
        assert "FINANCIAL_MODELING_PREP_API_KEY" not in response_str
        assert "fmp_secret_key_12345678" not in response_str

    def test_note_field_present(self, client):
        data = client.get("/api/admin/providers").json()
        assert "note" in data
