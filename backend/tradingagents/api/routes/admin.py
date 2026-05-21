"""Admin routes -- provider configuration status.

GET /api/admin/providers

Returns provider names, configured status, and purpose.
NEVER returns key values, partial keys, key lengths, or env file paths.

Research-only admin endpoints.
"""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/providers")
async def get_provider_status() -> dict:
    """Return configuration status for all registered data providers.

    Safe to expose: only reports whether each provider is configured (bool)
    and its purpose string. No key values, lengths, or partial keys are returned.
    """
    from tradingagents.providers.router import get_router

    providers = get_router().provider_status()
    configured_count = sum(1 for p in providers if p.get("configured"))
    return {
        "providers": providers,
        "summary": {
            "total": len(providers),
            "configured": configured_count,
            "unconfigured": len(providers) - configured_count,
        },
        "note": "Key values are never returned. Set IMPERIA_DEMO_MODE=true to run without any API keys.",
        "not_investment_advice": True,
    }
