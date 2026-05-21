"""Research job management routes.

POST /api/research                    -- create job (runs synchronously)
GET  /api/research/{research_id}      -- get job status + result
GET  /api/research/{research_id}/stream -- get events list (polling)
"""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException

from tradingagents.api.models import ResearchRequest
from tradingagents.services.research_service import ResearchService

router = APIRouter(prefix="/api/research", tags=["research"])
_RESEARCH_SVC = ResearchService()


@router.post("")
async def create_research_job(request: ResearchRequest):
    """Create and run a Deep Search research job.

    Runs synchronously in Phase 4. Phase 5 will background the execution
    and return a job_id immediately with status="pending".
    """
    question = request.question or f"Deep research on {request.ticker}"
    job = await asyncio.to_thread(
        _RESEARCH_SVC.create_job,
        ticker=request.ticker,
        question=question,
        time_window=request.time_window,
    )
    response: dict = job.to_status_dict()
    if job.result is not None:
        response["result"] = job.result.model_dump()
    return response


@router.get("/{research_id}")
async def get_research_job(research_id: str):
    """Return job status and result (if complete)."""
    job = _RESEARCH_SVC.get_job(research_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Research job {research_id!r} not found.")
    response = job.to_status_dict()
    if job.result is not None:
        response["result"] = job.result.model_dump()
    return response


@router.get("/{research_id}/stream")
async def get_research_events(research_id: str):
    """Return the event list for a research job (polling endpoint).

    Phase 5 SSE attachment:
      - Change return type to StreamingResponse
      - Set media_type="text/event-stream"
      - Yield events as they arrive via asyncio.Queue
    """
    job = _RESEARCH_SVC.get_job(research_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Research job {research_id!r} not found.")
    return {
        "research_id": research_id,
        "status": job.status,
        "events": _RESEARCH_SVC.get_events(research_id),
        "_streaming_note": "Phase 5 will convert this to SSE streaming.",
    }
