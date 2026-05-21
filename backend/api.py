"""IMPERIA-clean backend -- FastAPI entrypoint.

Run with:
    uvicorn api:app --reload --port 8000

Research-only API. Never exposes secrets, advice language, or portfolio data.
"""

from __future__ import annotations

import os

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

load_dotenv()

app = FastAPI(
    title="IMPERIA Finance Intelligence API",
    description=(
        "Research-only US equity intelligence. "
        "Fast Answer and Deep Search modes. "
        "Every response includes not_investment_advice=true."
    ),
    version="0.4.0",
)

# ---------------------------------------------------------------------------
# CORS -- safe local defaults; override via TRADINGAGENTS_CORS_ORIGINS env var
# ---------------------------------------------------------------------------

_DEFAULT_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:3001",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:3001",
]

_cors_env = os.getenv("TRADINGAGENTS_CORS_ORIGINS", "")
_allowed_origins: list[str] = (
    [o.strip() for o in _cors_env.split(",") if o.strip()]
    if _cors_env
    else _DEFAULT_ORIGINS
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

# ---------------------------------------------------------------------------
# Error handler -- never expose stack traces or secrets
# ---------------------------------------------------------------------------

@app.exception_handler(Exception)
async def generic_error_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={
            "error": type(exc).__name__,
            "message": "An internal error occurred. No secret values are included.",
            "not_investment_advice": True,
        },
    )


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/health", tags=["health"])
async def health() -> dict:
    return {
        "status": "ok",
        "app": "IMPERIA-clean",
        "version": "0.4.0",
        "research_only": True,
        "not_investment_advice": True,
    }


# ---------------------------------------------------------------------------
# Route registration
# ---------------------------------------------------------------------------

from tradingagents.api.routes import (  # noqa: E402
    admin,
    chat,
    compare,
    market,
    research,
    screener,
    stock,
    watchlist,
)

app.include_router(chat.router)
app.include_router(research.router)
app.include_router(stock.router)
app.include_router(market.router)
app.include_router(compare.router)
app.include_router(screener.router)
app.include_router(watchlist.router)
app.include_router(admin.router)
