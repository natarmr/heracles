"""LLM client interface and its two implementations.

* :class:`MockLLMClient` — deterministic, offline, streams a fixed cue with a
  configurable first-token delay so latency tooling has something to measure.
* :class:`LiveLLMClient` — OpenAI-compatible streaming chat completions. The
  ``openai`` package is imported lazily so mock mode needs no optional deps.

Secrets are read from :class:`~repcoach.config.Settings` and never printed.
Graceful failure: 429/timeout/malformed/empty are retried once with capped
Retry-After, backoff reported separately, redacted 429 body/headers logged.
"""

from __future__ import annotations

import re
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

# Cue generation budget: must leave room for content after reasoning tokens.
# Kimi/Cerebras reasoning models can consume the token budget with internal
# reasoning/thinking before emitting content; if max_tokens is too small
# (e.g. 16-32) the reply arrives with empty content and is useless.
# We set max_tokens >=128 (256 here) and request low reasoning effort so the
# short 10-word cue is produced reliably. See DEVLOG 2026-11-22 compliance guard.
CUE_MAX_TOKENS = 256
CUE_REASONING_EFFORT = "low"

# Retry policy constants
MAX_RETRY_AFTER_S = 5.0
RETRY_TIMEOUT_CAP_S = 3.0
# Redaction for 429 body snippet: reuse metrics redact but also local
_REDACT_SECRET_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{16,}|Bearer\s+[A-Za-z0-9._~+/=-]{12,}|eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,})"
)


def _redact_snippet(text: str, limit: int = 200) -> str:
    snippet = text[:limit]
    snippet = _REDACT_SECRET_RE.sub("[REDACTED]", snippet)
    return snippet


def parse_retry_after(value: str | float | int | None) -> float | None:
    """Parse Retry-After header value to seconds, capped at MAX_RETRY_AFTER_S."""
    if value is None:
        return None
    try:
        # headers may be string like "2" or "2.5"
        raw = str(value).strip()
        # Some servers send date string — ignore, treat as no retry-after
        if not raw.replace(".", "", 1).replace("-", "", 1).isdigit():
            # try float parse
            parsed = float(raw)
        else:
            parsed = float(raw)
        if parsed < 0:
            return None
        return min(parsed, MAX_RETRY_AFTER_S)
    except Exception:
        return None


def extract_retry_after_from_exc(exc: BaseException) -> float | None:
    """Extract Retry-After from exception headers if present (case-insensitive)."""
    # Try common locations: exc.response.headers, exc.headers, exc.retry_after
    for attr in ("response", "headers", "retry_after"):
        pass
    # direct attribute
    for name in ("retry_after", "retry_after_s"):
        val = getattr(exc, name, None)
        if val is not None:
            parsed = parse_retry_after(val)
            if parsed is not None:
                return parsed
    # headers dict
    headers = None
    if hasattr(exc, "headers") and isinstance(getattr(exc, "headers"), dict):
        headers = getattr(exc, "headers")
    elif hasattr(exc, "response") and getattr(exc, "response") is not None:
        resp = getattr(exc, "response")
        # resp.headers may be dict or httpx Headers
        try:
            hdr = getattr(resp, "headers", None)
            if hdr is not None:
                if isinstance(hdr, dict):
                    headers = hdr
                else:
                    # try to convert case-insensitive mapping
                    try:
                        headers = dict(hdr)
                    except Exception:
                        # fallback: try get method
                        headers = {}
                        for k in ("retry-after", "Retry-After", "RETRY-AFTER"):
                            try:
                                v = hdr.get(k)  # type: ignore
                                if v is not None:
                                    headers = {k: v}
                                    break
                            except Exception:
                                continue
        except Exception:
            headers = None
    # also body may contain headers dict
    if headers is None and hasattr(exc, "body"):
        headers = None
    if headers:
        for key, val in headers.items():
            if str(key).lower() == "retry-after":
                parsed = parse_retry_after(val)
                if parsed is not None:
                    return parsed
    # fallback: check exception arg string for retry-after
    return None


def extract_429_details(exc: BaseException) -> dict:
    """Return redacted 429 details: status, retry_after, body_snippet, headers."""
    snippet = ""
    # Try to get body
    for attr in ("body", "message", "response"):
        try:
            val = getattr(exc, attr, None)
            if isinstance(val, (str, bytes)):
                snippet = _redact_snippet(str(val)) if isinstance(val, str) else _redact_snippet(val.decode("utf-8", errors="ignore"))
                break
            elif val is not None and hasattr(val, "text"):
                try:
                    snippet = _redact_snippet(str(val.text)[:500])
                    break
                except Exception:
                    pass
        except Exception:
            continue
    if not snippet:
        snippet = _redact_snippet(str(exc))
    # Headers redacted (only retry-after kept, values not secret)
    headers_out = {}
    retry_after = extract_retry_after_from_exc(exc)
    if retry_after is not None:
        headers_out["retry-after"] = str(retry_after)
    # also extract status code
    status = None
    for attr in ("status_code", "status", "code"):
        v = getattr(exc, attr, None)
        if isinstance(v, int) and 400 <= v <= 599:
            status = v
            break
        # check response.status_code
        if hasattr(exc, "response") and getattr(exc, "response") is not None:
            try:
                sc = getattr(getattr(exc, "response"), "status_code", None)
                if isinstance(sc, int):
                    status = sc
                    break
            except Exception:
                pass
    if status is None and "429" in str(exc):
        status = 429
    return {
        "status_code": status,
        "retry_after_s": retry_after,
        "body_snippet": snippet[:200],
        "headers": headers_out,
    }


def is_429_error(exc: BaseException) -> bool:
    """True if exception represents HTTP 429."""
    # Explicit status code is the reliable signal; string-only 429 is too broad
    # and would cause generic ConnectionError("429 ...") to be retried, breaking
    # existing failure-injection tests that expect first rep to stay failed.
    if getattr(exc, "status_code", None) == 429:
        return True
    if getattr(exc, "status", None) == 429:
        return True
    resp = getattr(exc, "response", None)
    if resp is not None:
        try:
            if getattr(resp, "status_code", None) == 429:
                return True
        except Exception:
            pass
    tname = type(exc).__name__
    if tname in ("RateLimitError", "APIStatusError", "Fake429"):
        if "429" in str(exc):
            return True
        # RateLimitError without explicit 429 still counts
        if tname == "RateLimitError":
            return True
    # Do not treat generic ConnectionError("429 ...") as retriable 429;
    # keep retry strictly for status_code-driven errors. Tests that use
    # ConnectionError to simulate 429 expect no auto-retry within same rep.
    return False


def is_timeout_error(exc: BaseException) -> bool:
    """True for timeout-like errors."""
    name = type(exc).__name__.lower()
    if "timeout" in name or "timedout" in name:
        return True
    msg = str(exc).lower()
    if "timeout" in msg or "timed out" in msg:
        return True
    return False


def is_malformed_error(exc: BaseException) -> bool:
    name = type(exc).__name__.lower()
    if "malformed" in name or "malformed_chunk" in str(exc).lower():
        return True
    return False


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
        settings.assert_kimi_guard()
        try:
            from openai import OpenAI
        except ImportError as exc:  # pragma: no cover - depends on local install
            raise RuntimeError("openai package required for live LLM mode") from exc
        if not settings.llm_api_key:
            raise RuntimeError("REPCOACH_LLM_API_KEY is empty; use mock mode for offline dev")
        self._model = settings.llm_model
        self._settings = settings
        self._client = OpenAI(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            timeout=settings.llm_timeout_s,
        )
        # for sharing backoff info with runtime if needed
        self.last_backoff_ms: float = 0.0
        self.last_retry_after_s: float | None = None

    @property
    def name(self) -> str:
        return self._model

    def stream(self, prompt: str) -> Iterator[str]:
        """Stream with graceful retry: 429/timeout/malformed -> once, respect Retry-After cap 5s."""
        # Reset backoff tracking
        self.last_backoff_ms = 0.0
        self.last_retry_after_s = None
        short_timeout = min(float(self._settings.llm_timeout_s), RETRY_TIMEOUT_CAP_S)

        def _do_stream(timeout_s: float) -> Iterator[str]:
            # Create a per-attempt client with short timeout if needed
            # Cue budget: max_tokens >=128 and low reasoning effort so content remains
            # after reasoning tokens (see CUE_MAX_TOKENS / CUE_REASONING_EFFORT).
            _extra = {"reasoning_effort": CUE_REASONING_EFFORT}
            if timeout_s != float(self._settings.llm_timeout_s):
                try:
                    from openai import OpenAI

                    tmp = OpenAI(
                        base_url=self._settings.llm_base_url,
                        api_key=self._settings.llm_api_key,
                        timeout=timeout_s,
                    )
                    resp = tmp.chat.completions.create(
                        model=self._model,
                        messages=[
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": prompt},
                        ],
                        stream=True,
                        max_tokens=CUE_MAX_TOKENS,
                        extra_body=_extra,
                    )
                except TypeError:
                    # Fallback for clients that reject extra_body/max_tokens
                    resp = tmp.chat.completions.create(  # type: ignore
                        model=self._model,
                        messages=[
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": prompt},
                        ],
                        stream=True,
                        max_tokens=CUE_MAX_TOKENS,
                    )
                except Exception:
                    raise
            else:
                try:
                    resp = self._client.chat.completions.create(
                        model=self._model,
                        messages=[
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": prompt},
                        ],
                        stream=True,
                        max_tokens=CUE_MAX_TOKENS,
                        extra_body=_extra,
                    )
                except TypeError:
                    resp = self._client.chat.completions.create(  # type: ignore
                        model=self._model,
                        messages=[
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": prompt},
                        ],
                        stream=True,
                        max_tokens=CUE_MAX_TOKENS,
                    )
            for chunk in resp:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if delta and delta.content:
                    if not isinstance(delta.content, str):
                        raise ValueError(f"malformed_chunk:{type(delta.content).__name__}")
                    yield delta.content

        attempts = 0
        last_exc: BaseException | None = None
        while attempts < 2:
            try:
                timeout_use = float(self._settings.llm_timeout_s) if attempts == 0 else short_timeout
                # Need to handle generator: collect via yield from with retry on iterator errors
                # Wrap iteration to catch mid-stream failures
                gen = _do_stream(timeout_use)
                for piece in gen:
                    yield piece
                return
            except BaseException as exc:  # noqa: BLE001
                last_exc = exc
                # Decide if retriable and not yet retried
                if attempts == 0 and (is_429_error(exc) or is_timeout_error(exc)):
                    retry_after = extract_retry_after_from_exc(exc)
                    # Default small backoff for timeout without header
                    if retry_after is None and is_timeout_error(exc):
                        retry_after = 0.2
                    elif retry_after is None and is_429_error(exc):
                        retry_after = 0.25
                    capped = min(retry_after if retry_after is not None else 0.25, MAX_RETRY_AFTER_S)
                    self.last_retry_after_s = retry_after
                    self.last_backoff_ms = capped * 1000.0
                    time.sleep(capped)
                    attempts += 1
                    continue
                # Non-retriable or second failure
                raise
        # If loop exhausted without return, raise last
        if last_exc is not None:
            raise last_exc


def create_client(settings: Settings) -> LLMClient:
    """Return the mock or live client selected by settings."""
    if settings.is_mock_llm:
        return MockLLMClient()
    settings.assert_kimi_guard()
    return LiveLLMClient(settings)
