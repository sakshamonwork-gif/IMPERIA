"""Tests for infra/llm/llm_client.py.

All external LLM calls are mocked -- no real API calls.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest


class TestGetLLMClient:
    def test_raises_when_no_provider_configured(self, monkeypatch):
        monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)

        from tradingagents.infra.llm.llm_client import get_llm_client

        with pytest.raises(RuntimeError, match="No LLM provider configured"):
            get_llm_client()

    def test_returns_deepseek_client_when_key_set(self, monkeypatch):
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk_test_key_12345678")
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)

        from tradingagents.infra.llm.llm_client import get_llm_client

        client = get_llm_client()
        assert client.provider == "deepseek"
        assert client._base_url == "https://api.deepseek.com"

    def test_returns_anthropic_client_when_key_set(self, monkeypatch):
        monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk_ant_key_12345678")
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)

        from tradingagents.infra.llm.llm_client import get_llm_client

        client = get_llm_client()
        assert client.provider == "anthropic"

    def test_deepseek_takes_priority_over_anthropic(self, monkeypatch):
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk_test_key_12345678")
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk_ant_key_12345678")

        from tradingagents.infra.llm.llm_client import get_llm_client

        client = get_llm_client()
        assert client.provider == "deepseek"

    def test_deepseek_model_ignores_env_override(self, monkeypatch):
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk_test_key_12345678")
        monkeypatch.setenv("DEEPSEEK_MODEL", "deepseek-custom-model")

        from tradingagents.infra.llm.llm_client import get_llm_client

        client = get_llm_client()
        assert client.model == "deepseek-v4-pro"


class TestLLMClientComplete:
    def test_complete_returns_string(self, monkeypatch):
        import sys

        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk_test_key_12345678")

        from tradingagents.infra.llm.llm_client import LLMClient

        client = LLMClient(
            provider="deepseek",
            api_key="test_key",
            model="deepseek-v4-flash",
            base_url="https://api.deepseek.com",
        )

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = '{"summary": "Test result"}'

        mock_openai_module = MagicMock()
        mock_openai_module.OpenAI.return_value.chat.completions.create.return_value = mock_response

        with patch.dict(sys.modules, {"openai": mock_openai_module}):
            result = client.complete("Test prompt")

        assert result == '{"summary": "Test result"}'

    def test_complete_returns_empty_string_on_failure(self, monkeypatch):
        import sys

        from tradingagents.infra.llm.llm_client import LLMClient

        client = LLMClient(
            provider="deepseek",
            api_key="test_key",
            model="deepseek-v4-flash",
            base_url="https://api.deepseek.com",
        )

        mock_openai_module = MagicMock()
        mock_openai_module.OpenAI.side_effect = Exception("network error")

        with patch.dict(sys.modules, {"openai": mock_openai_module}):
            result = client.complete("Test prompt")

        assert result == ""

    def test_complete_returns_empty_string_on_missing_package(self):
        import sys
        from tradingagents.infra.llm.llm_client import LLMClient

        client = LLMClient(
            provider="openai",
            api_key="test_key",
            model="gpt-4o-mini",
        )

        # Simulate openai not installed
        with patch.dict(sys.modules, {"openai": None}):
            result = client.complete("Test prompt")

        assert result == ""

    def test_complete_unknown_provider_returns_empty(self):
        from tradingagents.infra.llm.llm_client import LLMClient

        client = LLMClient(
            provider="unknown_provider",
            api_key="test_key",
            model="unknown-model",
        )
        result = client.complete("Test prompt")
        assert result == ""

    def test_api_key_never_in_logs(self, monkeypatch, caplog):
        """Verify key value does not appear in log output."""
        import logging
        import sys

        from tradingagents.infra.llm.llm_client import LLMClient

        secret_key = "super_secret_llm_key_12345"
        client = LLMClient(
            provider="openai",
            api_key=secret_key,
            model="gpt-4o-mini",
        )

        mock_openai_module = MagicMock()
        mock_openai_module.OpenAI.side_effect = Exception("fail")

        with caplog.at_level(logging.DEBUG):
            with patch.dict(sys.modules, {"openai": mock_openai_module}):
                client.complete("Test prompt")

        for record in caplog.records:
            assert secret_key not in record.getMessage()


class TestLLMClientCompleteJson:
    def test_extract_json_object_accepts_raw_json(self):
        from tradingagents.infra.llm.llm_client import _extract_json_object

        assert _extract_json_object('{"summary": "Structured result"}') == {"summary": "Structured result"}

    def test_extract_json_object_accepts_fenced_json(self):
        from tradingagents.infra.llm.llm_client import _extract_json_object

        assert _extract_json_object('```json\n{"summary": "Structured result"}\n```') == {
            "summary": "Structured result"
        }

    def test_extract_json_object_accepts_leading_and_trailing_prose(self):
        from tradingagents.infra.llm.llm_client import _extract_json_object

        text = 'Here is the JSON:\n{"summary": "Structured result"}\nThanks.'

        assert _extract_json_object(text) == {"summary": "Structured result"}

    def test_extract_json_object_rejects_malformed_json(self):
        from tradingagents.infra.llm.llm_client import _extract_json_object

        assert _extract_json_object('{"summary": ') is None

    def test_extract_json_object_rejects_empty_response(self):
        from tradingagents.infra.llm.llm_client import _extract_json_object

        assert _extract_json_object("") is None

    def test_complete_json_returns_parsed_object(self):
        import sys

        from tradingagents.infra.llm.llm_client import LLMClient

        client = LLMClient(
            provider="deepseek",
            api_key="test_key",
            model="deepseek-chat",
            base_url="https://api.deepseek.com",
        )

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = '{"summary": "Structured result"}'

        mock_openai_module = MagicMock()
        mock_openai_module.OpenAI.return_value.chat.completions.create.return_value = mock_response

        with patch.dict(sys.modules, {"openai": mock_openai_module}):
            result = client.complete_json(system_prompt="Return JSON.", user_payload={"schema": {"type": "object"}})

        assert result == {"summary": "Structured result"}

    def test_complete_json_empty_response_returns_safe_error(self):
        import sys

        from tradingagents.infra.llm.llm_client import LLMClient

        client = LLMClient(provider="deepseek", api_key="test_key", model="deepseek-chat")
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = ""

        mock_openai_module = MagicMock()
        mock_openai_module.OpenAI.return_value.chat.completions.create.return_value = mock_response

        with patch.dict(sys.modules, {"openai": mock_openai_module}):
            result = client.complete_json(system_prompt="Return JSON.", user_payload={})

        assert result == {"__llm_error__": "empty_response"}

    def test_complete_json_markdown_response_returns_parsed_object(self):
        import sys

        from tradingagents.infra.llm.llm_client import LLMClient

        client = LLMClient(provider="deepseek", api_key="test_key", model="deepseek-chat")
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = '```json\n{"summary": "Nope"}\n```'

        mock_openai_module = MagicMock()
        mock_openai_module.OpenAI.return_value.chat.completions.create.return_value = mock_response

        with patch.dict(sys.modules, {"openai": mock_openai_module}):
            result = client.complete_json(system_prompt="Return JSON.", user_payload={})

        assert result == {"summary": "Nope"}

    def test_complete_json_prose_wrapped_response_returns_parsed_object(self):
        import sys

        from tradingagents.infra.llm.llm_client import LLMClient

        client = LLMClient(provider="deepseek", api_key="test_key", model="deepseek-chat")
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = 'Sure:\n{"summary": "Recovered"}\nDone.'

        mock_openai_module = MagicMock()
        mock_openai_module.OpenAI.return_value.chat.completions.create.return_value = mock_response

        with patch.dict(sys.modules, {"openai": mock_openai_module}):
            result = client.complete_json(system_prompt="Return JSON.", user_payload={})

        assert result == {"summary": "Recovered"}

    def test_complete_json_omits_max_tokens_when_none(self):
        import sys

        from tradingagents.infra.llm.llm_client import LLMClient

        client = LLMClient(provider="deepseek", api_key="test_key", model="deepseek-chat")
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = '{"summary": "No cap"}'

        create = MagicMock(return_value=mock_response)
        mock_openai_module = MagicMock()
        mock_openai_module.OpenAI.return_value.chat.completions.create = create

        with patch.dict(sys.modules, {"openai": mock_openai_module}):
            result = client.complete_json(system_prompt="Return JSON.", user_payload={}, max_tokens=None)

        assert result == {"summary": "No cap"}
        assert "max_tokens" not in create.call_args.kwargs

    def test_deepseek_v4_json_request_enables_reasoning_options(self):
        import sys

        from tradingagents.infra.llm.llm_client import LLMClient

        client = LLMClient(provider="deepseek", api_key="test_key", model="deepseek-v4-pro")
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = '{"summary": "DeepSeek V4"}'

        create = MagicMock(return_value=mock_response)
        mock_openai_module = MagicMock()
        mock_openai_module.OpenAI.return_value.chat.completions.create = create

        with patch.dict(sys.modules, {"openai": mock_openai_module}):
            result = client.complete_json(system_prompt="Return JSON.", user_payload={})

        assert result == {"summary": "DeepSeek V4"}
        assert create.call_args.kwargs["response_format"] == {"type": "json_object"}
        assert create.call_args.kwargs["extra_body"] == {"thinking": {"type": "enabled"}}
        assert create.call_args.kwargs["reasoning_effort"] == "high"

    def test_get_llm_client_prefers_explicit_llm_config(self, monkeypatch):
        monkeypatch.setenv("LLM_PROVIDER", "deepseek")
        monkeypatch.setenv("LLM_API_KEY", "generic_test_key_12345678")
        monkeypatch.setenv("LLM_MODEL", "generic-model")
        monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek_test_key_12345678")

        from tradingagents.infra.llm.llm_client import get_llm_client

        client = get_llm_client()
        assert client.provider == "deepseek"
        assert client.model == "deepseek-v4-pro"
