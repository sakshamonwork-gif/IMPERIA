"""LLM client for IMPERIA agent prose refinement.

Provider priority: DeepSeek -> Anthropic -> OpenAI.
Falls back gracefully when no keys are configured.

Used exclusively by ExpertAgentRuntime._apply_llm_patch() to optionally
improve prose quality for the research_synthesizer agent.

Research-only. Never generates buy/sell/hold signals.
"""

from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

_DEEPSEEK_BASE = "https://api.deepseek.com"


class LLMClient:
    """Provider-neutral LLM client.

    Exposes a single ``complete(prompt, *, max_tokens)`` method.
    """

    def __init__(self, provider: str, api_key: str, model: str, base_url: str | None = None):
        self.provider = provider
        self._api_key = api_key
        self.model = model
        self._base_url = base_url

    def complete(self, prompt: str, *, max_tokens: int = 800) -> str:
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

    def _complete_openai_compat(self, prompt: str, *, max_tokens: int) -> str:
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
        response = client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens,
            temperature=0.3,
        )
        content = response.choices[0].message.content
        return content or ""

    def _complete_anthropic(self, prompt: str, *, max_tokens: int) -> str:
        """Anthropic Claude completion."""
        try:
            import anthropic  # type: ignore[import]
        except ImportError:
            logger.debug("anthropic package not installed; LLM refinement unavailable")
            return ""

        client = anthropic.Anthropic(api_key=self._api_key)
        message = client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        content = message.content[0].text if message.content else ""
        return content or ""


def get_llm_client() -> LLMClient:
    """Return a configured LLM client using the best available provider.

    Priority: DeepSeek -> Anthropic -> OpenAI.
    Raises RuntimeError if no LLM provider is configured.
    """
    from tradingagents.infra.config import (
        get_deepseek_api_key,
        get_deepseek_model,
        has_deepseek,
        has_anthropic,
        has_openai,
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
