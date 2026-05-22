"""LLM client for IMPERIA specialist-agent reasoning.

Provider priority: DeepSeek -> Anthropic -> OpenAI.
Falls back gracefully when no keys are configured.

Used by ExpertAgentRuntime to optionally request structured JSON reasoning
from configured LLM providers.

Research-only. Never generates buy/sell/hold signals.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

_DEEPSEEK_BASE = "https://api.deepseek.com"


class LLMClient:
    """Provider-neutral LLM client.

    Exposes text completion for legacy callers and JSON completion for
    strict specialist-agent reasoning.
    """

    def __init__(self, provider: str, api_key: str, model: str, base_url: str | None = None):
        self.provider = provider
        self._api_key = api_key
        self.model = model
        self._base_url = base_url

    def complete(self, prompt: str, *, max_tokens: int | None = 800) -> str:
        """Send a completion request and return the response text.

        Returns empty string on any failure -- callers should always fall
        back to deterministic output when this returns "".
        """
        try:
            if self.provider in ("deepseek", "openai"):
                return self._complete_openai_compat(prompt, max_tokens=max_tokens)
            if self.provider == "anthropic":
                return self._complete_anthropic(prompt, max_tokens=max_tokens)
            logger.debug("llm_client unknown provider=%s", self.provider)
            return ""
        except Exception as exc:
            logger.debug("llm_client complete failed provider=%s error=%s", self.provider, type(exc).__name__)
            return ""

    def complete_json(
        self,
        *,
        system_prompt: str,
        user_payload: dict[str, Any],
        max_tokens: int | None = None,
        temperature: float = 0.1,
    ) -> dict[str, Any]:
        """Return a parsed JSON object or safe failure metadata.

        Raw model text is intentionally not surfaced to callers on failure.
        """
        try:
            if self.provider in ("deepseek", "openai"):
                raw = self._complete_openai_compat_json(
                    system_prompt=system_prompt,
                    user_payload=user_payload,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
            elif self.provider == "anthropic":
                raw = self._complete_anthropic_json(
                    system_prompt=system_prompt,
                    user_payload=user_payload,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
            else:
                logger.debug("llm_client unknown provider=%s", self.provider)
                return {"__llm_error__": "unknown_provider"}
        except Exception as exc:
            logger.debug("llm_client complete_json failed provider=%s error=%s", self.provider, type(exc).__name__)
            return {"__llm_error__": "request_failed"}

        if not raw or not raw.strip():
            return {"__llm_error__": "empty_response"}

        parsed = _extract_json_object(raw)
        if parsed is None:
            return {"__llm_error__": "malformed_json"}
        return parsed

    def _complete_openai_compat(self, prompt: str, *, max_tokens: int | None) -> str:
        """OpenAI-compatible completion (DeepSeek / OpenAI)."""
        try:
            from openai import OpenAI  # type: ignore[import]
        except ImportError:
            logger.debug("openai package not installed; LLM refinement unavailable")
            return ""

        kwargs: dict[str, Any] = {"api_key": self._api_key}
        if self._base_url:
            kwargs["base_url"] = self._base_url

        client = OpenAI(**kwargs)
        request_kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.3,
        }
        request_kwargs.update(_token_kwargs(max_tokens))
        request_kwargs.update(_deepseek_v4_kwargs(self.provider, self.model))
        response = client.chat.completions.create(**request_kwargs)
        content = response.choices[0].message.content
        return content or ""

    def _complete_openai_compat_json(
        self,
        *,
        system_prompt: str,
        user_payload: dict[str, Any],
        max_tokens: int | None,
        temperature: float,
    ) -> str:
        """OpenAI-compatible JSON completion (DeepSeek / OpenAI)."""
        try:
            from openai import OpenAI  # type: ignore[import]
        except ImportError:
            logger.debug("openai package not installed; LLM refinement unavailable")
            return ""

        kwargs: dict[str, Any] = {"api_key": self._api_key}
        if self._base_url:
            kwargs["base_url"] = self._base_url

        client = OpenAI(**kwargs)
        request_kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": f"{system_prompt}\nReturn valid JSON only."},
                {"role": "user", "content": json.dumps(user_payload, default=str)},
            ],
            "temperature": temperature,
            "response_format": {"type": "json_object"},
        }
        request_kwargs.update(_token_kwargs(max_tokens))
        request_kwargs.update(_deepseek_v4_kwargs(self.provider, self.model))
        response = client.chat.completions.create(**request_kwargs)
        content = response.choices[0].message.content
        return content or ""

    def _complete_anthropic(self, prompt: str, *, max_tokens: int | None) -> str:
        """Anthropic Claude completion."""
        try:
            import anthropic  # type: ignore[import]
        except ImportError:
            logger.debug("anthropic package not installed; LLM refinement unavailable")
            return ""

        client = anthropic.Anthropic(api_key=self._api_key)
        message = client.messages.create(
            model=self.model,
            max_tokens=max_tokens or 800,
            messages=[{"role": "user", "content": prompt}],
        )
        content = message.content[0].text if message.content else ""
        return content or ""

    def _complete_anthropic_json(
        self,
        *,
        system_prompt: str,
        user_payload: dict[str, Any],
        max_tokens: int | None,
        temperature: float,
    ) -> str:
        """Anthropic JSON completion."""
        try:
            import anthropic  # type: ignore[import]
        except ImportError:
            logger.debug("anthropic package not installed; LLM refinement unavailable")
            return ""

        client = anthropic.Anthropic(api_key=self._api_key)
        message = client.messages.create(
            model=self.model,
            max_tokens=max_tokens or 1200,
            temperature=temperature,
            system=f"{system_prompt}\nReturn valid JSON only.",
            messages=[{"role": "user", "content": json.dumps(user_payload, default=str)}],
        )
        content = message.content[0].text if message.content else ""
        return content or ""


def _extract_json_object(text: str) -> dict[str, Any] | None:
    """Extract a JSON object from tolerant model output.

    The model may return a raw object, a fenced object, or a short prose
    preamble followed by JSON. Only dictionaries are accepted.
    """
    cleaned = (text or "").strip()
    if not cleaned:
        return None

    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines:
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()

    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        parsed = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _token_kwargs(max_tokens: int | None) -> dict[str, int]:
    """Build token kwargs; omit the field when the caller asks for provider default."""
    return {"max_tokens": max_tokens} if max_tokens is not None else {}


def _deepseek_v4_kwargs(provider: str, model: str) -> dict[str, Any]:
    """Enable DeepSeek V4 reasoning fields for OpenAI-compatible requests."""
    if provider != "deepseek" or "deepseek-v4" not in model:
        return {}
    return {
        "extra_body": {"thinking": {"type": "enabled"}},
        "reasoning_effort": "high",
    }


def get_llm_client() -> LLMClient:
    """Return a configured LLM client using the best available provider.

    Priority: explicit LLM_* config -> DeepSeek -> Anthropic -> OpenAI.
    Raises RuntimeError if no LLM provider is configured.
    """
    from tradingagents.infra.config import (
        get_deepseek_api_key,
        get_deepseek_model,
        has_deepseek,
        has_anthropic,
        has_openai,
    )

    generic_key = os.getenv("LLM_API_KEY")
    generic_provider = os.getenv("LLM_PROVIDER")
    if generic_key and generic_provider:
        provider = generic_provider.strip().lower()
        model = os.getenv("LLM_MODEL") or (
            get_deepseek_model() if provider == "deepseek" else "gpt-4o-mini"
        )
        base_url = os.getenv("LLM_BASE_URL")
        if provider == "deepseek" and not base_url:
            base_url = _DEEPSEEK_BASE
        logger.debug("llm_client using explicit provider=%s model=%s", provider, model)
        return LLMClient(
            provider=provider,
            api_key=generic_key,
            model=model,
            base_url=base_url or None,
        )

    if has_deepseek():
        key = get_deepseek_api_key()
        model = get_deepseek_model()
        logger.debug("llm_client using deepseek model=%s", model)
        return LLMClient(
            provider="deepseek",
            api_key=key,  # type: ignore[arg-type]
            model=model,
            base_url=_DEEPSEEK_BASE,
        )

    anthropic_key = os.getenv("ANTHROPIC_API_KEY")
    if has_anthropic() and anthropic_key:
        anthropic_model = os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-20241022")
        logger.debug("llm_client using anthropic model=%s", anthropic_model)
        return LLMClient(
            provider="anthropic",
            api_key=anthropic_key,
            model=anthropic_model,
        )

    openai_key = os.getenv("OPENAI_API_KEY")
    if has_openai() and openai_key:
        openai_model = os.getenv("LLM_MODEL", "gpt-4o-mini")
        base_url = os.getenv("LLM_BASE_URL")
        logger.debug("llm_client using openai model=%s", openai_model)
        return LLMClient(
            provider="openai",
            api_key=openai_key,
            model=openai_model,
            base_url=base_url or None,
        )

    raise RuntimeError("No LLM provider configured (set DEEPSEEK_API_KEY, ANTHROPIC_API_KEY, or OPENAI_API_KEY)")
