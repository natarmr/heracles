"""LLM client interface and its two implementations.

* :class:`MockLLMClient` — deterministic, offline, streams a fixed cue with a
  configurable first-token delay so latency tooling has something to measure.
* :class:`LiveLLMClient` — OpenAI-compatible streaming chat completions. The
  ``openai`` package is imported lazily so mock mode needs no optional deps.

Secrets are read from :class:`~repcoach.config.Settings` and never printed.
TODO(impl): add retry/backoff and warm-up request for the live client.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Iterator

from .config import Settings

SYSTEM_PROMPT = (
    "You are a concise weightlifting coach. Reply with ONE spoken cue, "
    "at most 10 words, imperative, no punctuation other than a period."
)

MOCK_CUES = (
    "Drive your knees out, keep your chest tall.",
    "Slow the descent, control the bottom.",
    "Push through your heels, stand tall.",
    "Keep your knees tracking over your toes.",
    "Brace your core, lower with control.",
)


class LLMClient(ABC):
    """Contract: streaming completion, yielding text chunks."""

    @abstractmethod
    def stream(self, prompt: str) -> Iterator[str]:
        """Yield text chunks as they arrive."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Model/client name for logs (never a key)."""


class MockLLMClient(LLMClient):
    """Offline deterministic streamer for development and latency smoke tests."""

    def __init__(self, first_token_delay_s: float = 0.03, inter_token_delay_s: float = 0.008) -> None:
        self.first_token_delay_s = first_token_delay_s
        self.inter_token_delay_s = inter_token_delay_s
        self._call = 0

    @property
    def name(self) -> str:
        return "mock"

    def stream(self, prompt: str) -> Iterator[str]:
        cue = MOCK_CUES[self._call % len(MOCK_CUES)]
        self._call += 1
        words = cue.split(" ")
        time.sleep(self.first_token_delay_s)
        for index, word in enumerate(words):
            yield word if index == 0 else " " + word
            time.sleep(self.inter_token_delay_s)


class LiveLLMClient(LLMClient):
    """Minimal OpenAI-compatible streaming client (Cerebras-compatible)."""

    def __init__(self, settings: Settings) -> None:
        try:
            from openai import OpenAI
        except ImportError as exc:  # pragma: no cover - depends on local install
            raise RuntimeError("openai package required for live LLM mode") from exc
        if not settings.llm_api_key:
            raise RuntimeError("REPCOACH_LLM_API_KEY is empty; use mock mode for offline dev")
        self._model = settings.llm_model
        self._client = OpenAI(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            timeout=settings.llm_timeout_s,
        )

    @property
    def name(self) -> str:
        return self._model

    def stream(self, prompt: str) -> Iterator[str]:
        response = self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            stream=True,
        )
        for chunk in response:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            if delta and delta.content:
                yield delta.content


def create_client(settings: Settings) -> LLMClient:
    """Return the mock or live client selected by settings."""
    if settings.is_mock_llm:
        return MockLLMClient()
    return LiveLLMClient(settings)
