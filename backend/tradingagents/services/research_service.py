"""ResearchService -- job lifecycle management for Deep Search requests.

In Phase 4, jobs are stored in-memory and run synchronously.
Phase 5 will add async execution and SSE streaming.

Event polling is used instead of SSE for now:
  POST /api/research     -> creates job, runs pipeline, stores result
  GET  /api/research/id  -> returns job (status + result if complete)
  GET  /api/research/id/stream -> returns events list so far (polling)

SSE attachment is documented below in ResearchService._make_emit_callback().
"""

from __future__ import annotations

import logging
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from tradingagents.schemas.research import DeepResearchResponse
from tradingagents.services.deep_research_service import DeepResearchService

logger = logging.getLogger(__name__)

_DEEP_SVC = DeepResearchService()


@dataclass
class ResearchJob:
    """In-memory representation of a single research job."""

    job_id: str
    ticker: str
    question: str
    time_window: str
    status: str = "pending"       # pending | running | completed | failed
    events: list[dict[str, Any]] = field(default_factory=list)
    result: DeepResearchResponse | None = None
    error: str | None = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str | None = None

    def to_status_dict(self) -> dict[str, Any]:
        """Return a lightweight status dict (no full result)."""
        return {
            "job_id": self.job_id,
            "status": self.status,
            "ticker": self.ticker,
            "question": self.question,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
            "event_count": len(self.events),
            "error": self.error,
        }


# In-memory job store (process-lifetime)
_JOB_STORE: dict[str, ResearchJob] = {}
_STORE_LOCK = threading.Lock()


class ResearchService:
    """Manages Deep Search job lifecycle."""

    def __init__(self) -> None:
        self._svc = _DEEP_SVC

    def create_job(
        self,
        ticker: str,
        question: str,
        time_window: str = "1mo",
        company_name: str = "",
        intent: str = "deep_research",
    ) -> ResearchJob:
        """Create and synchronously run a Deep Search job.

        The job runs in the calling thread. Phase 5 will move this to
        a background thread / async executor for non-blocking execution.

        Returns:
            Completed (or failed) ResearchJob.
        """
        job_id = str(uuid.uuid4())
        job = ResearchJob(
            job_id=job_id,
            ticker=ticker,
            question=question,
            time_window=time_window,
            status="running",
        )
        with _STORE_LOCK:
            _JOB_STORE[job_id] = job

        # Emit progress into the job's event list
        def on_event(event_name: str, payload: dict[str, Any]) -> None:
            job.events.append({
                "event": event_name,
                **{k: v for k, v in payload.items() if k != "event"},
            })

        try:
            job.events.append({"event": "queued", "job_id": job_id})
            job.events.append({"event": "running", "ticker": ticker})
            result = self._svc.run(
                question=question,
                ticker=ticker,
                company_name=company_name,
                intent=intent,
                time_window=time_window,
                research_id=job_id,
                emit_event=on_event,
            )
            job.result = result
            job.status = "completed"
            job.completed_at = datetime.now(timezone.utc).isoformat()
            job.events.append({"event": "completed", "job_id": job_id})
        except Exception as exc:
            logger.exception("research_job_failed job_id=%s ticker=%s", job_id, ticker)
            job.status = "failed"
            job.error = type(exc).__name__
            job.completed_at = datetime.now(timezone.utc).isoformat()
            job.events.append({"event": "failed", "error": type(exc).__name__})

        return job

    def get_job(self, job_id: str) -> ResearchJob | None:
        """Return job by ID, or None if not found."""
        with _STORE_LOCK:
            return _JOB_STORE.get(job_id)

    def get_events(self, job_id: str) -> list[dict[str, Any]]:
        """Return event list for a job (polling endpoint).

        For SSE attachment in Phase 5:
          - This method becomes an async generator
          - Each dict becomes a Server-Sent Event data payload
          - The route uses StreamingResponse with media_type="text/event-stream"
        """
        job = self.get_job(job_id)
        if job is None:
            return []
        return list(job.events)

    def list_jobs(self) -> list[dict[str, Any]]:
        """Return status summaries for all jobs (no full results)."""
        with _STORE_LOCK:
            return [j.to_status_dict() for j in _JOB_STORE.values()]
