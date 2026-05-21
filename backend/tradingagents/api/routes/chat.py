"""Chat API routes.

POST /api/chat         -- synchronous; returns FastAnswerResponse or DeepResearchResponse
POST /api/chat/stream  -- polling endpoint; returns event list
"""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from tradingagents.api.models import ChatRequest
from tradingagents.services.chat_service import ChatService

router = APIRouter(prefix="/api/chat", tags=["chat"])
_CHAT_SVC = ChatService()


@router.post("")
async def chat(request: ChatRequest):
    """Process a research question.

    Returns FastAnswerResponse (mode=fast) or DeepResearchResponse (mode=deep).
    """
    import asyncio
    result = await asyncio.to_thread(
        _CHAT_SVC.ask,
        question=request.question,
        ticker=request.ticker,
        mode=request.mode,
        time_window=request.time_window,
    )
    return result.model_dump()


@router.post("/stream")
async def chat_stream(request: ChatRequest):
    """Polling endpoint for chat with event list.

    Returns the same response as /api/chat plus an events list.

    Phase 5 will convert this to a true SSE streaming endpoint.
    """
    import asyncio
    events: list[dict] = []

    def on_event(event_name: str, payload: dict):
        events.append({"event": event_name, **{k: v for k, v in payload.items() if k != "event"}})

    result = await asyncio.to_thread(
        _CHAT_SVC.ask,
        question=request.question,
        ticker=request.ticker,
        mode=request.mode,
        time_window=request.time_window,
        emit_event=on_event if request.mode in {"deep", "deep_search"} else None,
    )
    data = result.model_dump()
    data["_events"] = events
    data["_streaming_note"] = "Phase 5 will convert this to SSE streaming."
    return data
