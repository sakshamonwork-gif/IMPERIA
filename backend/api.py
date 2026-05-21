"""IMPERIA-clean backend -- FastAPI entrypoint.

Run with:
    uvicorn api:app --reload
"""

from __future__ import annotations

import os

from dotenv import load_dotenv
from fastapi import FastAPI

load_dotenv()

app = FastAPI(
    title="IMPERIA Finance Intelligence API",
    description="Research-only US equity intelligence -- Fast Answer and Deep Search.",
    version="0.1.0",
)


@app.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "app": "IMPERIA-clean",
        "research_only": True,
    }
