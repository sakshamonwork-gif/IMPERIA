"""End-to-end Deep Search orchestration invariant tests.

Proves the full pipeline:
  ChatService -> DeepResearchService -> ExpertAgentRuntime -> 14 agents
  -> research_synthesizer -> evidence_auditor -> DeepResearchResponse

These tests are the hardest invariant: if any of them fail,
Deep Search has been weakened and must be fixed before shipping.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tradingagents.schemas.research import DeepResearchResponse
from tradingagents.services.chat_service import ChatService
from tradingagents.services.deep_research_service import DeepResearchService
from tradingagents.services.research_service import ResearchService


@pytest.fixture(autouse=True)
def demo_and_no_llm(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "none")


_REQUIRED_AGENTS = [
    "price_action", "news_event", "market_context", "sentiment",
    "fundamentals", "earnings", "sec_filings", "valuation",
    "insider_institutional", "research_factors", "risk",
    "balanced_thesis", "research_synthesizer", "evidence_auditor",
]


class TestChatServiceDeepPipeline:
    def test_deep_pipeline_produces_deep_research_response(self):
        svc = ChatService()
        result = svc.ask(question="Deep research on AAPL", ticker="AAPL", mode="deep")
        assert isinstance(result, DeepResearchResponse)

    def test_all_14_agents_in_deep_response(self):
        svc = ChatService()
        result = svc.ask(question="Full report on NVDA", ticker="NVDA", mode="deep")
        assert isinstance(result, DeepResearchResponse)
        for agent_id in _REQUIRED_AGENTS:
            assert agent_id in result.agent_outputs, f"Missing: {agent_id}"

    def test_evidence_auditor_always_last(self):
        svc = ChatService()
        result = svc.ask(question="Deep research on MSFT", ticker="MSFT", mode="deep")
        assert isinstance(result, DeepResearchResponse)
        started = [
            e.agent_id for e in result.agent_trace
            if e.event == "agent_started" and e.agent_id is not None
        ]
        if started:
            assert started[-1] == "evidence_auditor"

    def test_synthesizer_runs_before_auditor(self):
        svc = ChatService()
        result = svc.ask(question="Full research on AAPL", ticker="AAPL", mode="deep")
        assert isinstance(result, DeepResearchResponse)
        started = [
            e.agent_id for e in result.agent_trace
            if e.event == "agent_started" and e.agent_id is not None
        ]
        if "research_synthesizer" in started and "evidence_auditor" in started:
            synth_idx = started.index("research_synthesizer")
            audit_idx = started.index("evidence_auditor")
            assert synth_idx < audit_idx

    def test_not_investment_advice_in_top_level(self):
        svc = ChatService()
        result = svc.ask(question="Deep research on AAPL", ticker="AAPL", mode="deep")
        assert result.not_investment_advice is True

    def test_deep_response_is_not_generic_llm_string(self):
        """The response must be a structured DeepResearchResponse, not a plain string."""
        svc = ChatService()
        result = svc.ask(question="Deep research on NVDA", ticker="NVDA", mode="deep")
        assert isinstance(result, DeepResearchResponse)
        assert not isinstance(result, str)
        assert result.agent_outputs is not None
        assert len(result.agent_outputs) >= 14


class TestResearchServicePipeline:
    def test_research_job_completes_with_result(self):
        svc = ResearchService()
        job = svc.create_job(ticker="AAPL", question="Deep research on AAPL")
        assert job.status == "completed"
        assert job.result is not None

    def test_research_job_result_is_deep_response(self):
        svc = ResearchService()
        job = svc.create_job(ticker="NVDA", question="Full report on NVDA")
        assert isinstance(job.result, DeepResearchResponse)

    def test_research_job_has_events(self):
        svc = ResearchService()
        job = svc.create_job(ticker="AAPL", question="Deep research on AAPL")
        assert len(job.events) > 0

    def test_research_job_events_include_queued(self):
        svc = ResearchService()
        job = svc.create_job(ticker="AAPL", question="Deep research on AAPL")
        event_names = [e.get("event") for e in job.events]
        assert "queued" in event_names

    def test_research_job_events_include_completed(self):
        svc = ResearchService()
        job = svc.create_job(ticker="AAPL", question="Deep research on AAPL")
        event_names = [e.get("event") for e in job.events]
        assert "completed" in event_names

    def test_research_job_retrievable_by_id(self):
        svc = ResearchService()
        job = svc.create_job(ticker="MSFT", question="Deep research on MSFT")
        retrieved = svc.get_job(job.job_id)
        assert retrieved is not None
        assert retrieved.job_id == job.job_id

    def test_get_events_returns_list(self):
        svc = ResearchService()
        job = svc.create_job(ticker="AAPL", question="Deep AAPL research")
        events = svc.get_events(job.job_id)
        assert isinstance(events, list)
        assert len(events) > 0


class TestApiDeepPipeline:
    @pytest.fixture
    def client(self, monkeypatch):
        monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
        monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "none")
        import api
        return TestClient(api.app)

    def test_post_chat_deep_has_all_agents(self, client):
        resp = client.post("/api/chat", json={
            "question": "Deep research on AAPL",
            "ticker": "AAPL",
            "mode": "deep",
        })
        assert resp.status_code == 200
        data = resp.json()
        for agent_id in _REQUIRED_AGENTS:
            assert agent_id in data.get("agent_outputs", {}), f"Missing: {agent_id}"

    def test_post_research_job_has_agent_trace(self, client):
        resp = client.post("/api/research", json={
            "ticker": "NVDA",
            "question": "Full NVDA report",
        })
        assert resp.status_code == 200
        data = resp.json()
        result = data.get("result", {})
        assert "agent_trace" in result
        assert len(result["agent_trace"]) > 0

    def test_final_report_has_task_research_synthesis(self, client):
        resp = client.post("/api/chat", json={
            "question": "Deep research on AAPL",
            "ticker": "AAPL",
            "mode": "deep",
        })
        data = resp.json()
        # final report must come from research_synthesizer, not a generic call
        synth_output = data.get("agent_outputs", {}).get("research_synthesizer", {})
        assert synth_output.get("task") in {"research_synthesis", ""}, \
            "Final report must originate from Research Synthesizer Agent"

    def test_evidence_auditor_output_in_api_response(self, client):
        resp = client.post("/api/chat", json={
            "question": "Full research on NVDA",
            "ticker": "NVDA",
            "mode": "deep",
        })
        data = resp.json()
        assert "evidence_auditor" in data.get("agent_outputs", {}), \
            "Evidence Auditor output must always be present in Deep Search response"
