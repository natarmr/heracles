"""Non-blocking cue generation and speech for a RepCoach frame loop.

Only one cue may wait for generation. A newer rep supersedes an older queued
cue or queued speech, avoiding an unbounded backlog of stale corrections. The
capture thread never joins worker threads or performs network/audio calls.

An active SDK/audio call cannot safely be force-killed in Python. Shutdown is
therefore bounded by the coordinator: late work is marked cancelled and daemon
threads may be left for process exit. Live endpoint request timeouts remain a
real-world validation requirement.
"""

from __future__ import annotations

import logging
import queue
import threading
import time
from dataclasses import dataclass, replace
from typing import Callable

logger = logging.getLogger(__name__)

from .coach import Coach
from .llm import (
    LLMClient,
    MAX_RETRY_AFTER_S,
    RETRY_TIMEOUT_CAP_S,
    _redact_snippet,
    extract_429_details,
    extract_retry_after_from_exc,
    is_429_error,
    is_timeout_error,
)
from .metrics import approximate_tokens
from .session import CueRequest, CueResult
from .speak import Speaker


@dataclass(frozen=True)
class SpeechResult:
    """Speech outcome, correlated to its rep without duplicating the LLM record."""

    rep_index: int
    cue: str = ""
    wait_ms: float = 0.0
    total_ms: float = 0.0
    error: str = ""
    cancelled: bool = False


@dataclass(frozen=True)
class PipelineEvent:
    """One terminal generation or speech event for the frame thread to consume."""

    kind: str
    result: CueResult | SpeechResult


@dataclass(frozen=True)
class _CueWork:
    request: CueRequest
    version: int


@dataclass(frozen=True)
class _SpeechWork:
    request: CueRequest
    cue: str
    version: int
    completed_at_s: float


_SENTINEL = object()


class CoachingPipeline:
    """Run cue inference and speech away from the frame-processing thread."""

    def __init__(
        self,
        settings,
        llm: LLMClient,
        speaker: Speaker,
        coach: Coach | None = None,
        clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        self.settings = settings
        self.llm = llm
        self.speaker = speaker
        self.coach = coach if coach is not None else Coach(settings)
        self.clock = clock
        self._cue_queue: queue.Queue[object] = queue.Queue(maxsize=1)
        # A bounded speech queue is enough: new reps evict its previous item.
        self._speech_queue: queue.Queue[object] = queue.Queue(maxsize=1)
        self._events: queue.Queue[PipelineEvent] = queue.Queue()
        self._lock = threading.Lock()
        self._version = 0
        self._closing = False
        self._active_rep = 0
        self._active_speech_rep = 0
        self._generation_done = threading.Event()
        self._speech_done = threading.Event()
        # No work is in flight at startup. Leaving these unset would make a
        # clean finish() wait the full timeout for work that was never queued.
        self._generation_done.set()
        self._speech_done.set()
        self._generation_thread = threading.Thread(
            target=self._generation_loop, name="repcoach-cue", daemon=True
        )
        self._speech_thread = threading.Thread(
            target=self._speech_loop, name="repcoach-speech", daemon=True
        )
        self._generation_thread.start()
        self._speech_thread.start()

    def submit(self, request: CueRequest) -> None:
        """Queue a cue without blocking; supersede older not-yet-started work."""
        with self._lock:
            if self._closing:
                self._publish("generation", self._cancelled(request, "session_closed"))
                return
            self._version += 1
            version = self._version
            self._active_rep = request.rep_index
        previous = self._take_nowait(self._cue_queue)
        if isinstance(previous, _CueWork):
            self._publish(
                "generation", self._cancelled(previous.request, "superseded_before_generation")
            )
        previous_speech = self._take_nowait(self._speech_queue)
        if isinstance(previous_speech, _SpeechWork):
            self._publish(
                "speech", SpeechResult(
                    rep_index=previous_speech.request.rep_index,
                    cue=previous_speech.cue,
                    cancelled=True,
                    error="superseded_before_speech",
                )
            )
            self._set_speech_idle_if_empty()
        self._cue_queue.put_nowait(_CueWork(request, version))

    def drain(self) -> list[PipelineEvent]:
        """Return available terminal events without waiting."""
        items: list[PipelineEvent] = []
        while True:
            try:
                items.append(self._events.get_nowait())
            except queue.Empty:
                return items

    def finish(self, timeout: float = 1.0) -> list[PipelineEvent]:
        """Stop new work, cancel queued tasks, and wait only up to ``timeout``.

        Queued speech must still produce a cancellation event. If generation is
        already running at shutdown, its late result is not mistaken for an
        audible cue: its worker publishes a cancelled outcome before exiting.
        """
        with self._lock:
            if self._closing:
                return self.drain()
            self._closing = True
            self._version += 1
            active_generation = self._active_rep
            active_speech = self._active_speech_rep
        previous = self._take_nowait(self._cue_queue)
        if isinstance(previous, _CueWork):
            self._publish("generation", self._cancelled(previous.request, "cancelled_at_shutdown"))
        speech = self._take_nowait(self._speech_queue)
        if isinstance(speech, _SpeechWork):
            self._publish("speech", SpeechResult(
                rep_index=speech.request.rep_index, cue=speech.cue,
                cancelled=True, error="cancelled_at_shutdown",
            ))
            self._set_speech_idle_if_empty()
        deadline = time.monotonic() + max(0.0, timeout)
        if not self._generation_done.is_set():
            self._generation_done.wait(max(0.0, deadline - time.monotonic()))
            if not self._generation_done.is_set() and active_generation:
                self._publish("generation", CueResult(
                    rep_index=active_generation,
                    frame_number=0,
                    timestamp_ms=0,
                    cancelled=True,
                    error="shutdown_timeout_generation",
                ))
        if not self._speech_done.is_set():
            self._speech_done.wait(max(0.0, deadline - time.monotonic()))
            if not self._speech_done.is_set() and active_speech:
                self._publish("speech", SpeechResult(
                    rep_index=active_speech,
                    cancelled=True,
                    error="shutdown_timeout_speech",
                ))
        # A sentinel cannot fill a bounded queue while an active call is stuck,
        # and daemon workers need no join after session shutdown.
        if self._generation_done.is_set():
            self._offer_nowait(self._cue_queue, _SENTINEL)
        if self._speech_done.is_set():
            self._offer_nowait(self._speech_queue, _SENTINEL)
        try:
            self.speaker.close()
        except Exception as exc:
            self._publish("speech", SpeechResult(
                rep_index=active_speech,
                error=f"speaker_close_{type(exc).__name__}: {exc}",
            ))
        return self.drain()

    def _cancelled(self, request: CueRequest, reason: str) -> CueResult:
        return CueResult(
            rep_index=request.rep_index,
            frame_number=request.frame_number,
            timestamp_ms=request.timestamp_ms,
            model=self.llm.name,
            cancelled=True,
            error=reason,
        )

    def _publish(self, kind: str, result: CueResult | SpeechResult) -> None:
        self._events.put(PipelineEvent(kind, result))

    def _generation_loop(self) -> None:
        while True:
            item = self._cue_queue.get()
            if item is _SENTINEL:
                return
            assert isinstance(item, _CueWork)
            with self._lock:
                current = not self._closing and item.version == self._version
                self._active_rep = item.request.rep_index
                self._generation_done.clear()
            if not current:
                self._generation_done.set()
                continue
            result = self._generate(item.request)
            with self._lock:
                current = not self._closing and item.version == self._version
            if not current:
                self._publish("generation", replace(
                    result, cancelled=True, error="superseded_or_shutdown_before_delivery"
                ))
                self._generation_done.set()
                continue
            self._publish("generation", result)
            if result.complete:
                completed_at_s = self.clock()
                with self._lock:
                    self._speech_done.clear()
                old_speech = self._take_nowait(self._speech_queue)
                if isinstance(old_speech, _SpeechWork):
                    self._publish("speech", SpeechResult(
                        rep_index=old_speech.request.rep_index,
                        cue=old_speech.cue,
                        cancelled=True,
                        error="superseded_before_speech",
                    ))
                self._speech_queue.put_nowait(_SpeechWork(
                    item.request, result.cue, item.version, completed_at_s
                ))
            self._generation_done.set()

    def _generate(self, request: CueRequest) -> CueResult:
        started_s = self.clock()
        first_s: float | None = None
        chunks: list[str] = []
        error = ""
        backoff_ms: float = 0.0
        retry_after_s: float | None = None
        body_snippet: str = ""
        headers: dict = {}
        status_code: int | None = None
        # Retry at most once for 429/timeout, respect Retry-After cap 5s, short timeout
        attempts = 0
        # short timeout is informational for LiveLLMClient; for generic clients we just retry stream
        short_timeout = min(float(getattr(self.settings, "llm_timeout_s", 5.0)), RETRY_TIMEOUT_CAP_S)
        while attempts < 2:
            try:
                # On retry, we already slept; now attempt again
                first_in_attempt: float | None = None
                for chunk in self.llm.stream(request.prompt):
                    if not isinstance(chunk, str):
                        raise ValueError(f"malformed_chunk:{type(chunk).__name__}")
                    if first_s is None and first_in_attempt is None:
                        first_in_attempt = self.clock()
                    chunks.append(chunk)
                if first_in_attempt is not None and first_s is None:
                    first_s = first_in_attempt
                break
            except BaseException as exc:  # noqa: BLE001
                is_429 = is_429_error(exc)
                is_timeout = is_timeout_error(exc)
                details = extract_429_details(exc) if is_429 else {}
                if is_429:
                    status_code = details.get("status_code")
                    body_snippet = details.get("body_snippet", "")
                    headers = details.get("headers", {})
                    retry_after_s = details.get("retry_after_s")
                # Decide to retry once for 429/timeout only
                if attempts == 0 and (is_429 or is_timeout):
                    parsed_retry = extract_retry_after_from_exc(exc)
                    if parsed_retry is None:
                        # default small backoff if no header
                        parsed_retry = 0.2 if is_timeout else 0.25
                    capped = min(parsed_retry, MAX_RETRY_AFTER_S)
                    retry_after_s = capped
                    backoff_ms = capped * 1000.0
                    # live client internally also respects short timeout; we sleep capped here
                    # Use time.sleep (real) not clock, so it does not skew monotonic measurements beyond backoff tracking
                    time.sleep(capped)
                    attempts += 1
                    # do not treat first attempt error as final; continue loop
                    continue
                # Non-retriable or second failure
                error = f"{type(exc).__name__}: {exc}"
                if is_429 and not body_snippet:
                    # ensure snippet captured even if details missed
                    try:
                        body_snippet = _redact_snippet(str(exc))[:200]
                    except Exception:
                        body_snippet = ""
                if is_429 and not headers and retry_after_s is None:
                    headers = {}
                break
        ended_s = self.clock()
        cue = self.coach.clip_cue("".join(chunks))
        # Backoff is reported separately; generation excludes it
        backoff_s = backoff_ms / 1000.0
        generation_s = max(0.0, ended_s - started_s - backoff_s)
        ttft_s = max(0.0, first_s - started_s - backoff_s) if first_s is not None else 0.0
        # Clamp negative due to clock skew
        if ttft_s < 0:
            ttft_s = 0.0
        tokens = approximate_tokens(cue) if cue else 0
        if not error and not cue:
            # Empty content typically means reasoning/thinking consumed the token
            # budget and no cue text was emitted (e.g. low max_tokens with high
            # reasoning effort). Treat as failure so caller sees degraded state.
            # Keep stable "empty_cue" for existing tests; the warning line carries
            # the reasoning-budget explanation required for operator diagnosis.
            error = "empty_cue"
            logger.warning(
                "empty_content: reasoning consumed token budget for rep %s frame %s (no cue) — "
                "increase max_tokens (>=128) or use low reasoning effort",
                request.rep_index,
                request.frame_number,
            )
        # If 429 body snippet captured, append to error for log visibility (redacted)
        if body_snippet and "429" in error:
            # keep error concise but ensure body snippet is available via extra field
            pass
        frame_to_ttft_s = max(0.0, started_s - request.observed_at_s + ttft_s)
        result = CueResult(
            rep_index=request.rep_index,
            frame_number=request.frame_number,
            timestamp_ms=request.timestamp_ms,
            cue=cue,
            ttft_ms=ttft_s * 1000,
            generation_ms=generation_s * 1000,
            frame_to_ttft_ms=frame_to_ttft_s * 1000,
            tokens=tokens,
            tokens_per_sec=tokens / generation_s if generation_s else 0.0,
            error=error,
            model=self.llm.name,
        )
        # Attach graceful-degradation telemetry as dynamic attrs (frozen dataclass workaround)
        try:
            object.__setattr__(result, "backoff_ms", float(backoff_ms))
            object.__setattr__(result, "retry_after_s", retry_after_s)
            object.__setattr__(result, "error_body_snippet", body_snippet[:200])
            object.__setattr__(result, "error_headers", dict(headers))
            object.__setattr__(result, "status_code", status_code)
            object.__setattr__(result, "short_timeout_s", short_timeout)
        except Exception:
            pass
        return result

    def _speech_loop(self) -> None:
        while True:
            item = self._speech_queue.get()
            if item is _SENTINEL:
                return
            assert isinstance(item, _SpeechWork)
            with self._lock:
                current = not self._closing and item.version == self._version
                self._active_speech_rep = item.request.rep_index
            if not current:
                self._set_speech_idle_if_empty()
                continue
            started_s = self.clock()
            error = ""
            try:
                self.speaker.say(item.cue)
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
            ended_s = self.clock()
            self._publish("speech", SpeechResult(
                rep_index=item.request.rep_index,
                cue=item.cue,
                wait_ms=max(0.0, started_s - item.completed_at_s) * 1000,
                total_ms=max(0.0, ended_s - started_s) * 1000,
                error=error,
            ))
            self._set_speech_idle_if_empty()

    def _set_speech_idle_if_empty(self) -> None:
        if self._speech_queue.empty():
            self._speech_done.set()

    @staticmethod
    def _take_nowait(target: queue.Queue) -> object | None:
        try:
            return target.get_nowait()
        except queue.Empty:
            return None

    @staticmethod
    def _offer_nowait(target: queue.Queue, item: object) -> None:
        try:
            target.put_nowait(item)
        except queue.Full:
            pass
